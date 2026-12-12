"""Pod server for Ren 4.0: generation that can stop at a tag, be steered, and be read.

Runs on the pod. Standard library HTTP only, bound to 127.0.0.1 (reach it through an SSH tunnel).

    python server4.py --model Qwen/Qwen3-32B --layers 24 32 40 --steer steer_qwen-3-32b.npz --port 8000

The driver (ren4.py, on the other machine) owns the loop. One assistant message is built from SEGMENTS:
  {"ids": [...], "steer": {"patient": 2.0}}    tokens Ren generated, with the steering that was on when it wrote them
  {"ids": [...]} or {"text": "..."}            text the instrument inserted (never steered)

POST /gen   {messages, segments, thinking, max_new_tokens, stop: [str], steer: {word: amount}, b, seed,
             temperature, top_p}
            -> {ids, pieces, stop}      stop: "eos" | "think_close" | "stop:<string>" | "length"
            Continues the assistant message after the segments. Steering is added at decoder layers
            `steer_layers` to every token generated in this call, and again to earlier steered segments when the
            message so far is re-read. It is never added to the prompt or to inserted text.
POST /acts  {messages, segments, thinking, spans: [[positions...], ...]}
            -> {acts_b64, acts_shape [n_spans, n_layers, d]}   mean activation over each span; positions count
            from the first token of the assistant message. No steering is applied (the read layers lie below it).
POST /tok   {text} -> {ids, pieces}
GET  /health -> {model, layers, steer_layers, n_words, device, gpu_mem_gb, idle_s, server: "ren4"}
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, StoppingCriteria, StoppingCriteriaList

LOCK = threading.Lock()
STATE = {"last": time.time()}


def get_blocks(model):
    for path in ("model.layers", "transformer.h", "model.decoder.layers"):
        obj = model
        try:
            for part in path.split("."):
                obj = getattr(obj, part)
            return obj
        except AttributeError:
            continue
    raise RuntimeError("could not find the decoder blocks on this model")


class StopOnText(StoppingCriteria):
    """Stop as soon as the text generated in this call contains one of the stop strings."""

    def __init__(self, tok, start: int, stops: list[str]):
        self.tok, self.start, self.stops, self.hit = tok, start, stops, None

    def __call__(self, input_ids, scores, **kw):
        new = input_ids[0, self.start:]
        tail = self.tok.decode(new[-32:], skip_special_tokens=False)
        for s in self.stops:
            if s in tail:
                self.hit = s
                return True
        return False


class Runner:
    def __init__(self, name, layers, steer_path=None, dtype=torch.bfloat16, device_map="auto"):
        self.name, self.layers = name, layers
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForCausalLM.from_pretrained(name, dtype=dtype, device_map=device_map)
        self.model.eval()
        self.blocks = get_blocks(self.model)
        self.dev = next(self.model.parameters()).device
        self.steer_names, self.steer_layers, self.steer_vecs = [], [], None
        if steer_path:
            z = np.load(steer_path, allow_pickle=False)
            self.steer_names = [str(s) for s in z["names"]]
            self.steer_layers = [int(x) for x in z["layers"]]
            self.steer_vecs = torch.tensor(z["vecs"].astype(np.float32))      # [words, layers, d], on the CPU
        tok = self.tok
        self.close_id = tok.convert_tokens_to_ids("</think>")
        self.ends = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")} - {None}

    # ------------------------------------------------------------ tokens
    def template(self, messages, thinking: bool) -> str:
        try:
            return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                                enable_thinking=thinking)
        except TypeError:
            return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    def encode(self, text: str) -> list[int]:
        return self.tok(text, add_special_tokens=False).input_ids

    def pieces(self, ids) -> list[str]:
        return [self.tok.decode([int(i)], skip_special_tokens=False) for i in ids]

    def lay_out(self, messages, thinking, segments):
        """Token ids of the prompt and of each segment."""
        prompt = self.encode(self.template(messages, thinking))
        segs = [[int(i) for i in s["ids"]] if "ids" in s else self.encode(s["text"]) for s in segments]
        return prompt, segs

    def steer_vec(self, steer: dict, b: float):
        """[n_steer_layers, d]: sum over words of amount x b x the word's vector at each layer."""
        if not steer or self.steer_vecs is None:
            return None
        v = torch.zeros(self.steer_vecs.shape[1:], dtype=torch.float32)
        for word, amount in steer.items():
            v += float(amount) * float(b) * self.steer_vecs[self.steer_names.index(word)]
        return v

    # ------------------------------------------------------------ generation
    @torch.inference_mode()
    def gen(self, messages, segments, thinking, max_new_tokens, stop, steer, b, temperature, top_p, seed):
        tok = self.tok
        prompt, segs = self.lay_out(messages, thinking, segments)
        ids = torch.tensor([prompt + [t for s in segs for t in s]], device=self.dev)
        plan, pos = [], len(prompt)          # earlier steered segments of this message: (positions, vector)
        for seg, sid in zip(segments, segs):
            if seg.get("steer") and sid:
                plan.append((torch.arange(pos, pos + len(sid)), self.steer_vec(seg["steer"], b)))
            pos += len(sid)
        cur = self.steer_vec(steer, b)
        hooks = []
        if plan or cur is not None:
            for j, L in enumerate(self.steer_layers):
                def hook(_mod, _inp, out, j=j):
                    h = out[0] if isinstance(out, tuple) else out
                    if h.shape[1] > 1:            # the pass over the prompt and the message so far
                        for positions, vec in plan:
                            h[0, positions.to(h.device)] += vec[j].to(h.device, h.dtype)
                    elif cur is not None:         # one newly generated token
                        h[0, -1] += cur[j].to(h.device, h.dtype)
                    return out
                hooks.append(self.blocks[L].register_forward_hook(hook))
        crit = StopOnText(tok, ids.shape[1], list(stop or []))
        torch.manual_seed(seed)
        try:
            out = self.model.generate(
                input_ids=ids, attention_mask=torch.ones_like(ids), max_new_tokens=max_new_tokens,
                do_sample=temperature > 0, temperature=max(temperature, 1e-5), top_p=top_p,
                eos_token_id=sorted(self.ends | {self.close_id}),
                pad_token_id=tok.pad_token_id or tok.eos_token_id,
                stopping_criteria=StoppingCriteriaList([crit]) if stop else None)
        finally:
            for h in hooks:
                h.remove()
        new = out[0, ids.shape[1]:].tolist()
        why = "length"
        if new and new[-1] in self.ends:
            new, why = new[:-1], "eos"
        elif new and new[-1] == self.close_id:
            why = "think_close"
        elif crit.hit:
            why = "stop:" + crit.hit
        return {"ids": new, "pieces": self.pieces(new), "stop": why}

    # ------------------------------------------------------------ reading
    @torch.inference_mode()
    def acts(self, messages, segments, thinking, spans):
        prompt, segs = self.lay_out(messages, thinking, segments)
        ids = torch.tensor([prompt + [t for s in segs for t in s]], device=self.dev)
        grabbed, hooks = {}, []
        for L in self.layers:
            def hook(_mod, _inp, out, L=L):
                grabbed[L] = (out[0] if isinstance(out, tuple) else out)[0].float()
            hooks.append(self.blocks[L].register_forward_hook(hook))
        try:
            self.model(input_ids=ids, attention_mask=torch.ones_like(ids))
        finally:
            for h in hooks:
                h.remove()
        d, n = self.model.config.hidden_size, ids.shape[1]
        res = np.zeros((len(spans), len(self.layers), d), dtype=np.float16)
        for i, span in enumerate(spans):
            pos = [len(prompt) + int(p) for p in span if 0 <= len(prompt) + int(p) < n]
            if not pos:
                continue
            for j, L in enumerate(self.layers):
                res[i, j] = grabbed[L][torch.tensor(pos, device=grabbed[L].device)].mean(0).cpu().numpy()
        return res


def b64(a: np.ndarray) -> dict:
    return {"acts_b64": base64.b64encode(a.astype("<f2").tobytes()).decode(), "acts_shape": list(a.shape)}


def make_handler(runner: Runner):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/health":
                return self._send(404, {"error": "not found"})
            mem = torch.cuda.memory_allocated() / 2**30 if torch.cuda.is_available() else 0.0
            self._send(200, {"server": "ren4", "model": runner.name, "layers": runner.layers,
                             "steer_layers": runner.steer_layers, "n_words": len(runner.steer_names),
                             "device": str(runner.dev), "gpu_mem_gb": round(mem, 1),
                             "idle_s": round(time.time() - STATE["last"])})

        def do_POST(self):
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                STATE["last"] = time.time()
                with LOCK:
                    if self.path == "/gen":
                        out = runner.gen(req["messages"], req.get("segments", []), bool(req.get("thinking", True)),
                                         int(req.get("max_new_tokens", 220)), req.get("stop") or [],
                                         req.get("steer") or {}, float(req.get("b", 1.0)),
                                         float(req.get("temperature", 0.7)), float(req.get("top_p", 0.9)),
                                         int(req.get("seed", 0)))
                    elif self.path == "/acts":
                        out = b64(runner.acts(req["messages"], req.get("segments", []),
                                              bool(req.get("thinking", True)), req["spans"]))
                    elif self.path == "/tok":
                        ids = runner.encode(req["text"])
                        out = {"ids": ids, "pieces": runner.pieces(ids)}
                    else:
                        return self._send(404, {"error": "not found"})
                STATE["last"] = time.time()
                self._send(200, out)
            except Exception as e:  # report the error to the caller; keep serving
                self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def log_message(self, fmt, *args):
            pass

    return H


def watchdog(minutes: float):
    while True:
        time.sleep(30)
        if time.time() - STATE["last"] > minutes * 60:
            print(f"idle for {minutes} min: exiting", flush=True)
            os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-32B")
    ap.add_argument("--layers", type=int, nargs="+", default=[24, 32, 40])
    ap.add_argument("--steer", default=None, help="npz with names, layers and vecs [words, layers, d] (inst.py build)")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--idle-exit-min", type=float, default=0, help="exit after this many idle minutes (0 = never)")
    a = ap.parse_args()
    runner = Runner(a.model, a.layers, a.steer)
    if a.idle_exit_min > 0:
        threading.Thread(target=watchdog, args=(a.idle_exit_min,), daemon=True).start()
    print(f"serving {a.model} layers {a.layers} steer {runner.steer_layers} on 127.0.0.1:{a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(runner)).serve_forever()


if __name__ == "__main__":
    main()
