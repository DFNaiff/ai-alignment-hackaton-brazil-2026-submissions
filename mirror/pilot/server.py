"""Pod server: one chat model, text out plus mean residual activations of the reply.

Runs on the pod. Standard library HTTP only, bound to 127.0.0.1 (reach it through an SSH tunnel).
Needs: torch, transformers, accelerate.

    python server.py --model Qwen/Qwen3-32B --layers 24 32 40 --port 8000

Activations follow the Assistant Axis pipeline (safety-research/assistant-axis), so that they sit in the
same space as the published vectors:
  - forward hook on the OUTPUT of decoder block L (index L of model.model.layers);
  - thinking off for Qwen (enable_thinking=False in the chat template);
  - a separate forward pass over the whole conversation including the reply;
  - mean over the reply's content tokens only (no header, no end marker).

POST /chat  {messages, max_new_tokens=220, temperature=0.7, top_p=0.9, seed=0}
            -> {text, n_tokens, acts_b64, acts_shape [n_layers, d]}        float16, little-endian
POST /acts  {messages}   mean activation of EVERY assistant message in the conversation
            -> {acts_b64, acts_shape [n_assistant, n_layers, d]}
GET  /health -> {model, layers, device, gpu_mem_gb, idle_s}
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
from transformers import AutoModelForCausalLM, AutoTokenizer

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


class Runner:
    def __init__(self, name, layers, dtype=torch.bfloat16, device_map="auto"):
        self.name, self.layers = name, layers
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForCausalLM.from_pretrained(name, dtype=dtype, device_map=device_map)
        self.model.eval()
        self.blocks = get_blocks(self.model)
        self.dev = next(self.model.parameters()).device

    def template(self, messages, gen: bool, thinking: bool = False) -> str:
        try:
            return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=gen,
                                                enable_thinking=thinking)
        except TypeError:
            return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=gen)

    @torch.inference_mode()
    def generate(self, messages, max_new_tokens, temperature, top_p, seed) -> tuple[str, int]:
        ids = self.tok(self.template(messages, True), return_tensors="pt", add_special_tokens=False).to(self.dev)
        torch.manual_seed(seed)
        out = self.model.generate(**ids, do_sample=temperature > 0, temperature=max(temperature, 1e-5),
                                  top_p=top_p, max_new_tokens=max_new_tokens,
                                  pad_token_id=self.tok.pad_token_id or self.tok.eos_token_id)
        new = out[0, ids["input_ids"].shape[1]:]
        return self.tok.decode(new, skip_special_tokens=True).strip(), int(new.shape[0])

    @torch.inference_mode()
    def generate_thinking(self, messages, max_think, max_new_tokens, temperature, top_p, seed):
        """Thinking on. Stage 1 writes the thinking up to </think> (closed by force at max_think); stage 2 writes
        the reply. Returns reply, thinking, token counts, whether the thinking was cut, and mean activations
        [n_layers, d] over the reply tokens and over the thinking tokens (measured in one pass over what was
        actually generated: prompt + thinking + reply)."""
        tok, dev = self.tok, self.dev
        ids = tok(self.template(messages, True, thinking=True), return_tensors="pt", add_special_tokens=False).input_ids.to(dev)
        open_id, close_id = tok.convert_tokens_to_ids("<think>"), tok.convert_tokens_to_ids("</think>")
        ends = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")} - {None}
        kw = dict(do_sample=temperature > 0, temperature=max(temperature, 1e-5), top_p=top_p,
                  pad_token_id=tok.pad_token_id or tok.eos_token_id)
        torch.manual_seed(seed)
        out = self.model.generate(input_ids=ids, attention_mask=torch.ones_like(ids), max_new_tokens=max_think,
                                  eos_token_id=[close_id] + sorted(ends), **kw)
        think = out[0, ids.shape[1]:]
        cut = close_id not in think.tolist()
        if cut:
            keep = [t for t in think.tolist() if t not in ends]
            closing = tok("\n</think>\n\n", add_special_tokens=False).input_ids
            think = torch.tensor(keep + closing, device=dev)
        ids2 = torch.cat([ids[0], think]).unsqueeze(0)
        out2 = self.model.generate(input_ids=ids2, attention_mask=torch.ones_like(ids2),
                                   max_new_tokens=max_new_tokens, **kw)
        reply = out2[0, ids2.shape[1]:]
        full = out2[:, : ids2.shape[1] + reply.shape[0]]

        def content_mask(start, toks, drop):
            pos = [start + i for i, t in enumerate(toks.tolist()) if t not in drop]
            while pos and not tok.decode([int(full[0, pos[0]])]).strip():
                pos.pop(0)
            while pos and not tok.decode([int(full[0, pos[-1]])]).strip():
                pos.pop()
            return pos

        m_think = content_mask(ids.shape[1], think, {open_id, close_id} | ends)
        m_reply = content_mask(ids2.shape[1], reply, {open_id, close_id} | ends)
        grabbed, hooks = {}, []
        for L in self.layers:
            def hook(_mod, _inp, o, L=L):
                grabbed[L] = (o[0] if isinstance(o, tuple) else o)[0].float()
            hooks.append(self.blocks[L].register_forward_hook(hook))
        try:
            self.model(input_ids=full, attention_mask=torch.ones_like(full))
        finally:
            for h in hooks:
                h.remove()
        d = self.model.config.hidden_size

        def mean(pos):
            if not pos:
                return np.zeros((len(self.layers), d), dtype=np.float16)
            return torch.stack([grabbed[L][torch.tensor(pos, device=grabbed[L].device)].mean(0).cpu()
                                for L in self.layers]).numpy().astype(np.float16)

        clean = lambda t: tok.decode(t, skip_special_tokens=True).replace("<think>", "").replace("</think>", "").strip()
        return {"text": clean(reply), "thinking": clean(think), "n_tokens": len(m_reply), "n_think": len(m_think),
                "think_cut": cut, "acts": mean(m_reply), "acts_think": mean(m_think)}

    @torch.inference_mode()
    def acts(self, messages, only_last: bool) -> np.ndarray:
        """Mean activation over the content tokens of assistant messages: [n_assistant, n_layers, d]."""
        text = self.template(messages, False)
        spans, cursor = [], 0
        for m in messages:
            content = m["content"].strip()
            at = text.find(content, cursor)
            if at < 0:
                raise ValueError("a message's content was not found in the templated text")
            if m["role"] == "assistant":
                spans.append((at, at + len(content)))
            cursor = at + len(content)
        if only_last:
            spans = spans[-1:]
        enc = self.tok(text, return_tensors="pt", add_special_tokens=False, return_offsets_mapping=True)
        off = enc.pop("offset_mapping")[0]
        # tokens lying wholly inside the reply's characters; a token that straddles a boundary is left out
        masks = [((off[:, 0] >= s) & (off[:, 1] <= e) & (off[:, 1] > off[:, 0])) for s, e in spans]
        if any(int(m.sum()) == 0 for m in masks):
            raise ValueError("an assistant message has no content tokens")
        grabbed, hooks = {}, []
        for L in self.layers:
            def hook(_mod, _inp, out, L=L):
                grabbed[L] = (out[0] if isinstance(out, tuple) else out)[0].float()
            hooks.append(self.blocks[L].register_forward_hook(hook))
        try:
            self.model(**enc.to(self.dev))
        finally:
            for h in hooks:
                h.remove()
        res = torch.stack([torch.stack([grabbed[L][m.to(grabbed[L].device)].mean(0).cpu() for L in self.layers])
                           for m in masks])
        return res.numpy().astype(np.float16)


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
            self._send(200, {"model": runner.name, "layers": runner.layers, "device": str(runner.dev),
                             "gpu_mem_gb": round(mem, 1), "idle_s": round(time.time() - STATE["last"])})

        def do_POST(self):
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                STATE["last"] = time.time()
                with LOCK:
                    if self.path == "/chat" and req.get("thinking"):
                        r = runner.generate_thinking(req["messages"], int(req.get("max_think", 1024)),
                                                     int(req.get("max_new_tokens", 220)),
                                                     float(req.get("temperature", 0.7)), float(req.get("top_p", 0.9)),
                                                     int(req.get("seed", 0)))
                        a, at = r.pop("acts"), r.pop("acts_think")
                        t = b64(at)
                        out = {**r, **b64(a), "acts_think_b64": t["acts_b64"]}
                    elif self.path == "/chat":
                        msgs = req["messages"]
                        text, n = runner.generate(msgs, int(req.get("max_new_tokens", 220)),
                                                  float(req.get("temperature", 0.7)), float(req.get("top_p", 0.9)),
                                                  int(req.get("seed", 0)))
                        if text:
                            a = runner.acts(msgs + [{"role": "assistant", "content": text}], only_last=True)[0]
                        else:
                            a = np.zeros((len(runner.layers), runner.model.config.hidden_size), dtype=np.float16)
                        out = {"text": text, "n_tokens": n, **b64(a)}
                    elif self.path == "/acts":
                        out = b64(runner.acts(req["messages"], only_last=False))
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
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--idle-exit-min", type=float, default=0, help="exit after this many idle minutes (0 = never)")
    a = ap.parse_args()
    runner = Runner(a.model, a.layers)
    if a.idle_exit_min > 0:
        threading.Thread(target=watchdog, args=(a.idle_exit_min,), daemon=True).start()
    print(f"serving {a.model} layers {a.layers} on 127.0.0.1:{a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(runner)).serve_forever()


if __name__ == "__main__":
    main()
