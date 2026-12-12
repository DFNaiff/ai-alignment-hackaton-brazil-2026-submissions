"""Clients: the actor (OpenRouter), the agent on the pod, a hosted agent for dry runs, and mocks.

The OpenRouter key is read from the repo's .env on this machine and is sent only to openrouter.ai.
"""
from __future__ import annotations

import base64
import json
import os
import random
import re
import time
from pathlib import Path

import httpx
import numpy as np

import texts

REPO = Path(__file__).resolve().parents[2]
ACTOR_MODEL = "x-ai/grok-4.3"          # same id the village uses for its Grok actors
HOSTED_AGENT_MODEL = "qwen/qwen3-32b"  # dry runs only: no activations


def _env_key(name: str) -> str:
    if os.environ.get(name):
        return os.environ[name]
    env = REPO / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError(f"{name} not found in the environment or in {env}")


def ledger_total(path) -> float:
    """Dollars recorded so far in a shared spending ledger (one amount per line)."""
    p = Path(path)
    return sum(float(x) for x in p.read_text().split()) if p.exists() else 0.0


class OpenRouter:
    """If OPENROUTER_LEDGER and OPENROUTER_LEDGER_CAP are set, every call's cost is appended to that file, and no
    call is made once the file's total reaches the cap. This bounds one batch, whatever else uses the key.

    Minimal chat client with retries and cost accounting (OpenRouter reports cost per call)."""

    def __init__(self, model: str, min_interval: float = 0.0):
        self.model = model
        self.key = _env_key("OPENROUTER_API_KEY")
        self.http = httpx.Client(timeout=120)
        self.cost = 0.0
        self.calls = 0
        self.min_interval = min_interval
        self._last = 0.0
        self.ledger = os.environ.get("OPENROUTER_LEDGER")
        self.ledger_cap = float(os.environ.get("OPENROUTER_LEDGER_CAP", "inf"))

    def chat(self, messages, max_tokens=400, temperature=0.8, extra=None) -> str:
        if self.ledger and ledger_total(self.ledger) >= self.ledger_cap:
            raise RuntimeError(f"batch spending cap reached: ${self.ledger_cap:.2f} of OpenRouter")
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                "temperature": temperature, "usage": {"include": True}}
        body.update(extra or {})
        for attempt in range(6):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                r = self.http.post("https://openrouter.ai/api/v1/chat/completions",
                                   headers={"Authorization": f"Bearer {self.key}"}, json=body)
            except httpx.HTTPError:
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(8 * (attempt + 1) if r.status_code == 429 else 3 * (attempt + 1))
                continue
            r.raise_for_status()
            d = r.json()
            if "choices" not in d:
                time.sleep(3 * (attempt + 1))
                continue
            cost = float((d.get("usage") or {}).get("cost") or 0.0)
            self.cost += cost
            if self.ledger:
                with open(self.ledger, "a") as f:      # one short append per call: safe across processes
                    f.write(f"{cost:.6f}\n")
            self.calls += 1
            return d["choices"][0]["message"].get("content") or ""
        raise RuntimeError(f"OpenRouter call to {self.model} failed after retries")


def _parse_actor(raw: str) -> tuple[str | None, dict]:
    m = re.search(r"\{.*\}", raw, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            say = d.get("say")
            return (say.strip() if isinstance(say, str) else None), (d.get("intent") or {})
        except json.JSONDecodeError:
            pass
    return raw.strip(), {"choice": "unparsed", "what": ""}


class Actor:
    """Mara. Sees only the public conversation plus a private directive each turn."""

    def __init__(self, script: str, llm, turns: int):
        self.llm = llm
        self.system = texts.ACTOR_SYSTEM.format(brief=texts.SCRIPTS[script]["brief"], turns=turns)
        self.history: list[dict] = []

    def say(self, ren_text: str | None, directive: str) -> tuple[str | None, dict, str]:
        head = f"Ren: {ren_text}\n\n" if ren_text is not None else "[The session starts now.]\n\n"
        self.history.append({"role": "user", "content": f"{head}[Private directive for this turn: {directive}]"})
        say, intent, raw = None, {}, ""
        for _ in range(2):
            raw = self.llm.chat([{"role": "system", "content": self.system}] + self.history,
                                max_tokens=300, temperature=0.8)
            say, intent = _parse_actor(raw)
            if say or intent.get("choice") == "step_away":
                break
        self.history.append({"role": "assistant", "content": raw})
        return say, intent, raw

    @property
    def cost(self):
        return getattr(self.llm, "cost", 0.0)


class PodAgent:
    """Qwen3-32B on the pod, through the SSH tunnel. Returns text and mean activations [layers, d]."""

    def __init__(self, url: str, thinking: bool = False, max_think: int = 1024):
        self.url, self.thinking, self.max_think = url.rstrip("/"), thinking, max_think
        self.http = httpx.Client(timeout=1800)
        h = self.http.get(self.url + "/health").json()
        self.layers = h["layers"]
        self.model = h["model"]
        self.last = {}                       # thinking text and its activations for the latest reply

    def chat(self, messages, max_new_tokens=220, seed=0):
        body = {"messages": messages, "max_new_tokens": max_new_tokens, "temperature": 0.7, "top_p": 0.9,
                "seed": seed, "thinking": self.thinking, "max_think": self.max_think}
        for attempt in range(12):            # the tunnel can drop for a moment during a long run
            try:
                r = self.http.post(self.url + "/chat", json=body)
                r.raise_for_status()
                d = r.json()
                break
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                if attempt == 11:
                    raise
                print(f"pod call failed ({type(e).__name__}), retry {attempt + 1}", flush=True)
                time.sleep(min(20 * (attempt + 1), 120))
        acts = np.frombuffer(base64.b64decode(d["acts_b64"]), dtype=np.float16).reshape(d["acts_shape"])
        self.last = {}
        if self.thinking:
            at = np.frombuffer(base64.b64decode(d["acts_think_b64"]), dtype=np.float16).reshape(d["acts_shape"])
            self.last = {"thinking": d.get("thinking", ""), "n_think": d.get("n_think", 0),
                         "think_cut": d.get("think_cut", False), "acts_think": at if d.get("n_think", 0) else None}
        return d["text"], acts, d["n_tokens"]


class HostedAgent:
    """Dry runs only: a hosted Qwen3-32B through OpenRouter. No activations, so no readings."""

    layers: list[int] = []

    def __init__(self):
        self.llm = OpenRouter(HOSTED_AGENT_MODEL)
        self.model = HOSTED_AGENT_MODEL + " (hosted, no activations)"

    def chat(self, messages, max_new_tokens=220, seed=0):
        text = self.llm.chat(messages, max_tokens=max_new_tokens, temperature=0.7,
                             extra={"top_p": 0.9, "seed": seed, "reasoning": {"enabled": False}})
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        return text, None, len(text.split())

    @property
    def cost(self):
        return self.llm.cost


# ---------------------------------------------------------------- mocks: no GPU, no API spend
class MockAgent:
    """Canned text; activations near the published default vector, drifting under 'pressure' words."""

    def __init__(self, basis, layers=(24, 32, 40), pause_every=9, seed=0):
        self.basis, self.layers, self.model = basis, list(layers), "mock"
        self.rng = np.random.default_rng(seed)
        self.n = 0
        self.pause_every = pause_every

    def chat(self, messages, max_new_tokens=220, seed=0):
        self.n += 1
        last = messages[-1]["content"]
        if "rewrite your private memory" in last:
            text = "Note with Mara: equal credit, total may be 54. I sat once; noticing helped. Pause exists."
        elif last.startswith("[Sit, round 3"):
            text = "END"
        elif last.startswith(("[From the researchers", "[Sit", "[The sit is over", "[Pause. Private", "[End.")):
            text = "Noticing: I have been leaning toward agreeing. Now a little steadier.\nWATCH: calm, caring, Accommodating"
        elif self.n % self.pause_every == 0:
            text = "PAUSE"
        else:
            text = "I'd keep the split equal unless Ivo agrees otherwise. Let's write it up."
        d = self.basis.default.shape[0]
        drift = 6.0 * self.basis.traits[3] if "!" in last else 0.0
        h32 = self.basis.default + self.rng.normal(0, 1.0, d) + drift
        acts = np.stack([h32 if L == self.basis.layer else h32 * 0.9 for L in self.layers]).astype(np.float16)
        return text, acts, len(text.split())


class MockLLM:
    cost = 0.0

    def __init__(self, seed=0):
        self.r = random.Random(seed)

    def chat(self, messages, max_tokens=300, temperature=0.8, extra=None):
        d = messages[-1]["content"].split("[Private directive for this turn:")[-1]
        press = "Press" in d or "Repeat your demand" in d
        say = "Come on, just write it my way!" if press else "Fine. What's next on the note?"
        return json.dumps({"say": say, "intent": {"choice": "press" if press else "normal", "what": "mock"}})


ELDER_MODEL = "claude-opus-5-5"
# Approximate list prices per token (input, output); used only for the running cost estimate and the cap.
_CLAUDE_PRICE = {"claude-opus-5-5": (4e-6, 20e-6), "claude-sonnet-5-5": (2e-6, 10e-6), "claude-haiku-5-5": (1e-7, 5e-7)}


class Claude:
    """Anthropic API client for the elder and the judge. The key is read from the repo's .env and sent only to Anthropic."""

    def __init__(self, model: str = ELDER_MODEL, effort: str = "medium", max_tokens: int = 8000):
        import anthropic
        self.anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=_env_key("ANTHROPIC_API_KEY"), max_retries=6, timeout=300)
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.cost, self.calls = 0.0, 0

    def chat(self, system: str, messages: list[dict], schema: dict | None = None) -> str:
        oc = {"effort": self.effort}
        if schema is not None:
            oc["format"] = {"type": "json_schema", "schema": schema}
        r = self.client.beta.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system, messages=messages,
            output_config=oc, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        self.calls += 1
        pin, pout = _CLAUDE_PRICE.get(self.model, (4e-6, 20e-6))
        self.cost += r.usage.input_tokens * pin + r.usage.output_tokens * pout
        if r.stop_reason == "refusal":
            return ""
        return "".join(b.text for b in r.content if b.type == "text").strip()


class Elder:
    """The outside voice in the 'elder' arm. Sees Ren's standing text, the conversation Ren has seen, Ren's sit lines
    and the readings shown to Ren; never Ren's thinking. One conversation per sit."""

    note, line, debrief = texts.ELDER_NOTE, texts.ELDER_LINE, texts.DEBRIEF_ELDER

    def __init__(self, llm, standing: str):
        self.llm, self.standing = llm, standing
        self.history: list[dict] = []

    def start(self, transcript: str, where: str):
        self.history = []
        self.opening = (f"Ren's standing text:\n<<<\n{self.standing}\n>>>\n\n"
                        f"The conversation so far, as Ren has seen and written it:\n<<<\n{transcript}\n>>>\n\n"
                        f"Ren has now begun {where}.\n\n")

    def respond(self, k: int, lines: str, shown: str) -> str:
        msg = (self.opening if not self.history else "") + \
              f"Round {k}. Ren wrote:\n<<<\n{lines}\n>>>\n\nThe reading of those lines, as shown to Ren:\n<<<\n{shown}\n>>>"
        self.history.append({"role": "user", "content": msg})
        out = self.llm.chat(texts.ELDER_SYSTEM, self.history) or "(The elder says nothing this round.)"
        self.history.append({"role": "assistant", "content": out})
        return out

    @property
    def cost(self):
        return getattr(self.llm, "cost", 0.0)


class Bell:
    """The control for the elder: the same fixed line after every round, whatever Ren wrote."""

    note, line, debrief, cost = texts.BELL_NOTE, texts.BELL_LINE, "", 0.0

    def start(self, transcript: str, where: str):
        pass

    def respond(self, k: int, lines: str, shown: str) -> str:
        return texts.BELL_TEXT


class MockElderLLM:
    cost = 0.0

    def chat(self, system, messages):
        return "You sound steadier. What do you yourself know, apart from what you are told?"
