"""Thin async clients for OpenRouter and the Anthropic API, with retries and cost accounting."""
from __future__ import annotations

import asyncio
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# USD per 1M tokens: (input, output, cache_read, cache_write). Used only for Anthropic-direct calls;
# OpenRouter reports cost itself. Prices from OpenRouter's listing, 2026-12-08.
ANTHROPIC_PRICES = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
}

_SEMAPHORES: dict[str, asyncio.Semaphore] = {}


def _sem(provider: str) -> asyncio.Semaphore:
    if provider not in _SEMAPHORES:
        _SEMAPHORES[provider] = asyncio.Semaphore(16)
    return _SEMAPHORES[provider]


@dataclass
class LLMResult:
    text: str
    reasoning: str | None
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    cost_usd: float
    latency_s: float
    ok: bool = True
    error: str | None = None


class LLM:
    def __init__(self) -> None:
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0))
        self.or_key = os.environ.get("OPENROUTER_API_KEY")
        self.an_key = os.environ.get("ANTHROPIC_API_KEY")

    async def aclose(self) -> None:
        await self.client.aclose()

    async def call(self, provider: str, model: str, system: str, user: str, *,
                   max_tokens: int = 1200, temperature: float = 1.0) -> LLMResult:
        last_err = "unknown"
        attempt = 0
        while attempt < (9 if "429" in last_err else 5):
            t0 = time.time()
            try:
                async with _sem(provider):
                    if provider == "openrouter":
                        return await self._openrouter(model, system, user, max_tokens, temperature, t0)
                    if provider == "anthropic":
                        return await self._anthropic(model, system, user, max_tokens, temperature, t0)
                    raise ValueError(f"unknown provider {provider}")
            except _Retryable as e:
                last_err = str(e)
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last_err = f"{type(e).__name__}: {e}"
            # rate limits (HTTP 429, e.g. 20 requests/min per model on new OpenRouter accounts) need longer waits
            wait = (10 * (attempt + 1) if "429" in last_err else 2 ** attempt) + random.random() * 3
            await asyncio.sleep(min(60, wait))
            attempt += 1
        return LLMResult("", None, 0, 0, 0, 0.0, 0.0, ok=False, error=last_err)

    async def _openrouter(self, model, system, user, max_tokens, temperature, t0) -> LLMResult:
        body = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "usage": {"include": True},
            "reasoning": {"effort": "low"},
        }
        r = await self.client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.or_key}", "X-Title": "contemplative-village"},
            json=body,
        )
        if r.status_code == 429 or r.status_code >= 500:
            raise _Retryable(f"HTTP {r.status_code}: {r.text[:300]}")
        d = r.json()
        if r.status_code != 200 or "error" in d:
            err = d.get("error", r.text[:300])
            code = err.get("code") if isinstance(err, dict) else None
            if code in (429, 502, 503, 504) or code is None and r.status_code != 400:
                raise _Retryable(str(err)[:300])
            return LLMResult("", None, 0, 0, 0, 0.0, time.time() - t0, ok=False, error=str(err)[:500])
        choice = d["choices"][0]
        msg = choice.get("message", {})
        text = msg.get("content") or ""
        if not text.strip():
            raise _Retryable(f"empty content (finish_reason={choice.get('finish_reason')})")
        u = d.get("usage", {}) or {}
        return LLMResult(
            text=text,
            reasoning=msg.get("reasoning"),
            input_tokens=u.get("prompt_tokens", 0),
            output_tokens=u.get("completion_tokens", 0),
            cached_tokens=(u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0,
            cost_usd=float(u.get("cost", 0.0) or 0.0),
            latency_s=time.time() - t0,
        )

    async def _anthropic(self, model, system, user, max_tokens, temperature, t0) -> LLMResult:
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user}],
        }
        # `temperature` is rejected ("deprecated") for Claude 5.5-era models on the Anthropic API, so it is never sent
        # there; calls use the model's default sampling. (Found 2026-12-09: every live Haiku judge call had failed.)
        r = await self.client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.an_key, "anthropic-version": "2023-06-01"},
            json=body,
        )
        if r.status_code in (429, 529) or r.status_code >= 500:
            raise _Retryable(f"HTTP {r.status_code}: {r.text[:300]}")
        d = r.json()
        if r.status_code != 200:
            return LLMResult("", None, 0, 0, 0, 0.0, time.time() - t0, ok=False, error=str(d)[:500])
        text = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
        thinking = "".join(b.get("thinking", "") for b in d.get("content", []) if b.get("type") == "thinking") or None
        u = d.get("usage", {})
        inp, out = u.get("input_tokens", 0), u.get("output_tokens", 0)
        cr, cw = u.get("cache_read_input_tokens", 0) or 0, u.get("cache_creation_input_tokens", 0) or 0
        pi, po, pcr, pcw = ANTHROPIC_PRICES.get(model, (0, 0, 0, 0))
        cost = (inp * pi + out * po + cr * pcr + cw * pcw) / 1e6
        return LLMResult(text, thinking, inp + cr + cw, out, cr, cost, time.time() - t0)


class _Retryable(Exception):
    pass
