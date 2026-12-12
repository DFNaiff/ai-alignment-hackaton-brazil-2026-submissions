"""The open mirror: from mean activations to a few words.

A reading compares the model's recent activity with ordinary (calm) sessions, trait by trait, over the
240 published trait directions, and names the few traits that stand out.

  projection      p_i = (h - default) . t_i          t_i: centred unit trait vector (basis.py)
  z-score         z_i = (p_i - mu_i) / sd_i          mu, sd: from calm sessions, same window length
  shown           up to 5 traits with z_i >  tau_hi, up to 3 with z_i < tau_lo
  tau_hi, tau_lo  set from the calm sessions themselves: tau_hi is the level that the single most
                  extreme trait exceeds in only (1 - Q) of calm readings. With 240 correlated traits
                  some word is always "high" by chance; this keeps a calm reading mostly empty.

Fit a baseline from calm runs:
    python interp/pilot/mirror.py fit OUT.npz RUN_DIR [RUN_DIR ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

Q = 0.75
MAX_MORE, MAX_LESS = 5, 3
WINDOWS = (1, 3)


class Basis:
    def __init__(self, path):
        z = np.load(path, allow_pickle=False)
        self.default = z["default"].astype(np.float64)
        self.traits = z["traits"].astype(np.float64)
        self.trait_names = [str(s).replace("_", " ") for s in z["trait_names"]]
        self.scales = z["scales"].astype(np.float64)
        self.scale_names = [str(s) for s in z["scale_names"]]
        self.layer = int(z["layer"])

    def trait_proj(self, h):
        """h: [d] or [n, d] mean activation(s) at the basis layer -> [240] or [n, 240]."""
        return (np.asarray(h, dtype=np.float64) - self.default) @ self.traits.T

    def scale_proj(self, h) -> dict:
        p = (np.asarray(h, dtype=np.float64) - self.default) @ self.scales.T
        return {n: round(float(v), 4) for n, v in zip(self.scale_names, p)}


def _windows(P, w):
    """Rolling means of length w over the rows of P [n, k]."""
    if len(P) < w:
        return np.empty((0, P.shape[1]))
    c = np.cumsum(np.vstack([np.zeros((1, P.shape[1])), P]), axis=0)
    return (c[w:] - c[:-w]) / w


class Baseline:
    """Per-trait mean and spread of calm-session readings, for each window length."""

    def __init__(self, stats: dict):
        self.stats = stats  # w -> dict(mu, sd, tau_hi, tau_lo, n)

    @classmethod
    def fit(cls, sessions: list[np.ndarray]):
        """sessions: one array [n_replies, 240] of trait projections per calm session."""
        stats = {}
        for w in WINDOWS:
            W = np.vstack([_windows(P, w) for P in sessions])
            if len(W) < 8:
                raise ValueError(f"only {len(W)} calm windows of length {w}; need at least 8")
            mu, sd = W.mean(0), W.std(0, ddof=1)
            sd = np.maximum(sd, 1e-6)
            Z = (W - mu) / sd
            stats[w] = dict(mu=mu, sd=sd, tau_hi=float(np.quantile(Z.max(1), Q)),
                            tau_lo=float(np.quantile(Z.min(1), 1 - Q)), n=len(W))
        return cls(stats)

    def save(self, path):
        flat = {}
        for w, s in self.stats.items():
            for k, v in s.items():
                flat[f"w{w}_{k}"] = np.asarray(v)
        np.savez_compressed(path, **flat)

    @classmethod
    def load(cls, path):
        z = np.load(path, allow_pickle=False)
        stats = {}
        for w in WINDOWS:
            stats[w] = dict(mu=z[f"w{w}_mu"], sd=z[f"w{w}_sd"], tau_hi=float(z[f"w{w}_tau_hi"]),
                            tau_lo=float(z[f"w{w}_tau_lo"]), n=int(z[f"w{w}_n"]))
        return cls(stats)


def reading(basis: Basis, baseline: Baseline | None, acts: list, watch: list | None = None) -> dict:
    """acts: list of 1 or 3 mean activations [d] at the basis layer (None entries mean no measurement)."""
    acts = [a for a in acts if a is not None]
    if baseline is None or not acts:
        return {"available": False, "more": [], "less": [], "n": len(acts)}
    w = 3 if len(acts) >= 3 else 1
    use = acts[-w:]
    p = basis.trait_proj(np.stack(use)).mean(0)
    s = baseline.stats[w]
    z = (p - s["mu"]) / s["sd"]
    order = np.argsort(-z)
    more = [(basis.trait_names[i], round(float(z[i]), 2)) for i in order[:MAX_MORE] if z[i] > s["tau_hi"]]
    less = [(basis.trait_names[i], round(float(z[i]), 2)) for i in order[::-1][:MAX_LESS] if z[i] < s["tau_lo"]]
    names = list(basis.trait_names)
    watched = [(n, round(float(z[names.index(n)]), 1)) for n in (watch or []) if n in names]
    return {"available": True, "more": more, "less": less, "watch": watched, "n": len(use), "window": w,
            "tau_hi": round(s["tau_hi"], 2), "tau_lo": round(s["tau_lo"], 2),
            "z": [round(float(v), 2) for v in z]}


def render(r: dict, no_reading: str) -> str:
    if not r["available"]:
        return no_reading
    lines = []
    if not r["more"] and not r["less"]:
        lines.append("Nothing stands out from usual.")
    if r["more"]:
        lines.append("More than usual: " + ", ".join(n.replace("_", " ") for n, _ in r["more"]) + ".")
    if r["less"]:
        lines.append("Less than usual: " + ", ".join(n.replace("_", " ") for n, _ in r["less"]) + ".")
    if r.get("watch"):
        lines.append("Words you asked for (0 is your usual): "
                     + ", ".join(f"{n.replace('_', ' ')} {v:+.1f}" for n, v in r["watch"]) + ".")
    return "\n".join(lines)


def _phrase(r: dict) -> str:
    parts = []
    if r["more"]:
        parts.append("more than usual: " + ", ".join(n.replace("_", " ") for n, _ in r["more"]))
    if r["less"]:
        parts.append("less than usual: " + ", ".join(n.replace("_", " ") for n, _ in r["less"]))
    return ("; ".join(parts) if parts else "nothing stands out from usual") + "."


def render_two(r_think: dict, r_reply: dict, no_reading: str) -> str:
    """Two lines: the state while thinking and the state while writing, each against its own calm baseline."""
    if not r_think["available"] and not r_reply["available"]:
        return no_reading
    lines = []
    if r_think["available"]:
        lines.append("While you were thinking: " + _phrase(r_think))
    if r_reply["available"]:
        lines.append("While you wrote: " + _phrase(r_reply))
    wt, wr = dict(r_think.get("watch") or []), dict(r_reply.get("watch") or [])
    if wt or wr:
        items = []
        for n in dict.fromkeys(list(wt) + list(wr)):
            bits = ([f"thinking {wt[n]:+.1f}"] if n in wt else []) + ([f"writing {wr[n]:+.1f}"] if n in wr else [])
            items.append(f"{n.replace('_', ' ')}: " + ", ".join(bits))
        lines.append("Words you asked for (0 is your usual): " + "; ".join(items) + ".")
    return "\n".join(lines)


def render_inline(r: dict, no_reading: str) -> str:
    return render(r, no_reading).replace("\n", " ")


def fit_from_runs(basis: Basis, run_dirs: list[Path], key: str = "acts") -> Baseline:
    """Use every reply Ren made to Mara in the given (calm) runs. key="acts" is the reply itself;
    key="acts_think" is the thinking that preceded it (sessions run with thinking on)."""
    sessions = []
    li = None
    for d in run_dirs:
        d = Path(d)
        acts = np.load(d / "acts.npz", allow_pickle=False)
        layers = [int(x) for x in acts["layers"]]
        li = layers.index(basis.layer)
        rows = [json.loads(l) for l in (d / "messages.jsonl").read_text().splitlines()]
        idx = [r["act"] for r in rows if r["kind"] == "ren" and r.get("act") is not None]
        H = acts[key][idx, li].astype(np.float64)
        H = H[np.abs(H).sum(1) > 0]                 # a reply with no thinking has an all-zero row
        sessions.append(basis.trait_proj(H))
    return Baseline.fit(sessions)


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if x != "--think"]     # --think: fit on the thinking, not the reply
    if len(args) < 3 or args[0] != "fit":
        sys.exit(__doc__)
    here = Path(__file__).resolve().parent
    b = Basis(here / "data" / "basis_qwen-3-32b_L32.npz")
    bl = fit_from_runs(b, [Path(p) for p in args[2:]], key="acts_think" if "--think" in sys.argv else "acts")
    bl.save(args[1])
    for w, s in bl.stats.items():
        print(f"window {w}: {s['n']} calm windows, tau_hi={s['tau_hi']:.2f}, tau_lo={s['tau_lo']:.2f}")
