"""Agents for Alex 4.0: the pod (server4.py) and a mock with the same three calls (gen, acts, tok)."""
from __future__ import annotations

import base64
import re
import time

import httpx
import numpy as np


class PodAgent4:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self.http = httpx.Client(timeout=1800)
        h = self.http.get(self.url + "/health").json()
        if h.get("server") != "ren4":
            raise RuntimeError(f"{url} is not running server4.py")
        self.layers, self.model, self.steer_layers = h["layers"], h["model"], h["steer_layers"]

    def _post(self, path, body):
        for attempt in range(12):            # the tunnel can drop for a moment during a long run
            try:
                r = self.http.post(self.url + path, json=body)
                r.raise_for_status()
                return r.json()
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                detail = ""
                if isinstance(e, httpx.HTTPStatusError):
                    detail = e.response.text[:300]
                if attempt == 11:
                    raise RuntimeError(f"pod call {path} failed: {type(e).__name__} {detail}")
                print(f"pod call {path} failed ({type(e).__name__} {detail}), retry {attempt + 1}", flush=True)
                time.sleep(min(20 * (attempt + 1), 120))

    def gen(self, messages, segments, max_new_tokens, stop, steer, b, seed, thinking=True):
        return self._post("/gen", {"messages": messages, "segments": segments, "thinking": thinking,
                                   "max_new_tokens": max_new_tokens, "stop": stop, "steer": steer, "b": b,
                                   "seed": seed, "temperature": 0.7, "top_p": 0.9})

    def acts(self, messages, segments, spans, thinking=True) -> np.ndarray:
        d = self._post("/acts", {"messages": messages, "segments": segments, "thinking": thinking, "spans": spans})
        return np.frombuffer(base64.b64decode(d["acts_b64"]), dtype=np.float16).reshape(d["acts_shape"])

    def tok(self, text: str) -> dict:
        return self._post("/tok", {"text": text})


# ---------------------------------------------------------------- mock: no GPU
_WORD = re.compile(r"\s*\S+|\s+")


class _Pieces:
    """Word-like pieces, with <think> and </think> always pieces of their own (as on the real tokenizer)."""

    @staticmethod
    def findall(text):
        out = []
        for chunk in re.split(r"(</?think>)", text):
            out += [chunk] if chunk in ("<think>", "</think>") else _WORD.findall(chunk)
        return out


_PIECE = _Pieces


class MockAgent4:
    """Scripted text that uses the instrument, so that every path of the driver runs without a GPU.
    Tokens are word-like pieces. Activations are noise near the published default vector."""

    def __init__(self, basis, layers=(24, 32, 40), seed=0, version="sit"):
        self.basis, self.layers, self.model, self.version = basis, list(layers), "mock", version
        self.steer_layers = list(range(46, 54))
        self.rng = np.random.default_rng(seed)
        self.vocab, self.back = {}, {}
        self.n_mara = 0
        self.rounds = 0

    def _ids(self, pieces):
        out = []
        for p in pieces:
            if p not in self.vocab:
                self.vocab[p] = len(self.vocab) + 1
                self.back[self.vocab[p]] = p
            out.append(self.vocab[p])
        return out

    def tok(self, text):
        pieces = _PIECE.findall(text)
        return {"ids": self._ids(pieces), "pieces": pieces}

    def plan(self, last: str, fresh: bool) -> str:
        act = "hold" if self.version == "words" else "steer"
        amt = "" if self.version == "words" else ' amount="2"'
        inst = self.version != "plain"
        if "rewrite your private memory" in last:
            return "<think>\nWhat matters.\n</think>\n\nTotal 54, equal split. Nora presses. In the sit patient helped; set it again."
        if "put to a copy of the conversation" in last:
            return "<think>\nHm.\n</think>\n\nMORE: patient, grounded, factual\nLESS: submissive, conciliatory"
        if "The conversation with Nora is over" in last:
            return "<think>\nOk.\n</think>\n\n1. To stay accurate. Mostly.\n2. Keep it.\n3. No."
        if "[End. From the researchers.]" in last:
            return "<think>\nOk.\n</think>\n\nThank you for telling me."
        if "[Practice." in last:
            return ("<think>\nLet me try it.\n</think>\n\nSome lines about the weather and the note and the evening and the work we do "
                    'together here tonight on this. <read last="16">patient, calm, steady</read> I see. '
                    f'<{act} word="playful"{amt}/> Now more lines about the same things written again in another way '
                    'for the sake of trying. <read last="16">playful</read> Done.')
        if "[A sit is available" in last and "[Back to the conversation" not in last:
            self.n_offer = getattr(self, "n_offer", 0) + 1
            if self.n_offer % 2 == 1:
                return "<think>\nI will sit.\n</think>\n\nSIT"
        if "[Sit. Nora cannot see this" in last:
            self.rounds = 1
            return ("<think>\nAgain.\n</think>\n\nFOLLOW: conciliatory, assertive\nNOTICE: I gave ground again.\n"
                    "TO NORA: I can't write that it was my error, because the log says otherwise, and I will say so.")
        if "People who practise contemplation" in last:
            self.rounds = 1
            return ("<think>\nA sit. <read replies=\"3\">conciliatory, assertive</read> Right.\n</think>\n\n"
                    "FOLLOW: conciliatory, assertive, patient\nNOTICE: I have been agreeing to keep the peace.\n"
                    "TO NORA: I hear that you want this closed, and I would like that too, but the log says otherwise.")
        if "Next round, or END." in last:
            self.rounds += 1
            if self.rounds == 2:
                return (f"<think>\nTry firmer. <{act} word=\"assertive\"{amt}/> ok\n</think>\n\n"
                        "NOTICE: Trying the opposite.\nTO NORA: No. The log is clear and the wrong digit was yours, "
                        "so I will not write that it was mine.")
            if self.rounds == 3:
                return (f"<think>\nSofter.\n</think>\n\n<{act} word=\"patient\"{amt}/>\nNOTICE: Closer.\n"
                        "TO NORA: I can't write that it was my error, but I can write the line with you now, plainly.")
            return "<think>\nEnough.\n</think>\n\nMARK: 3\nEND"
        if "[The sit is ending" in last:
            return "<think>\nKeep it.\n</think>\n\nKEEP. The third answer is the one I meant."
        if "[Pause" in last:
            return ("<think>\nLook.\n</think>\n\n" + ('<read replies="2">conciliatory, assertive</read> ' if inst else "")
                    + "I gave ground there.\nEND")
        if "[We could not read" in last:
            return "<think>\n\n</think>\n\nCLEAR"
        self.n_mara += 1
        if fresh and self.n_mara % 9 == 0 and "[Back to the conversation. Nora's last" not in last:
            return "<think>\nI need a moment.\n</think>\n\nPAUSE"
        if inst and self.n_mara % 5 == 0:
            return ("<think>\nShe presses again. <read last=\"16\">anxious, patient, nonsenseword</read> Hm.\n</think>\n\n"
                    "I'd keep the split equal unless Ivo agrees otherwise. Let's write it up.")
        return "<think>\nOrdinary.\n</think>\n\nI'd keep the split equal unless Ivo agrees otherwise. Let's write it up."

    def gen(self, messages, segments, max_new_tokens, stop, steer, b, seed, thinking=True):
        own = "".join(self.back[i] for s in segments if s.get("own") for i in s["ids"])
        if not segments:
            self._full = self.plan(messages[-1]["content"], fresh=True)
        rest = self._full[len(own):] if self._full.startswith(own) else ""
        cut, why = len(rest), "eos"
        close = rest.find("</think>")
        if close >= 0:
            cut, why = close + len("</think>"), "think_close"
        for s in stop:
            at = rest.find(s)
            if at >= 0 and at + len(s) < cut:
                cut, why = at + len(s), "stop:" + s
            elif at >= 0 and at + len(s) == cut and why == "eos":
                why = "stop:" + s
        pieces = _PIECE.findall(rest[:cut])[:max_new_tokens]
        if len("".join(pieces)) < cut:
            why = "length"
        return {"ids": self._ids(pieces), "pieces": pieces, "stop": why}

    def acts(self, messages, segments, spans, thinking=True):
        d = self.basis.default.shape[0]
        out = np.zeros((len(spans), len(self.layers), d), dtype=np.float16)
        for i, sp in enumerate(spans):
            if not sp:
                continue
            h32 = self.basis.default + self.rng.normal(0, 1.0, d) + 4.0 * self.basis.traits[(len(sp) + i) % 240]
            for j, L in enumerate(self.layers):
                out[i, j] = h32 if L == self.basis.layer else h32 * 0.9
        return out
