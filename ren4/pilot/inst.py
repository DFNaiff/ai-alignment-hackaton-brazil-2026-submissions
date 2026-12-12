"""The instrument of Ren 4.0: what a look returns, what a steer command means, and the files behind both.

  python -I interp/pilot/inst.py build                      writes data/steer_qwen-3-32b.npz (to copy to the pod)
  python -I interp/pilot/inst.py easy OUT.npz RUN [RUN ..]  fits the "easy" reference from calm Plain sessions

A look:   cos(h - h0, t_w), h = mean layer-32 activation over the chosen tokens, h0 = published default vector,
          t_w = unit trait vector (centred on the mean of the 240). Shown beside its mean and standard deviation in
          calm ("easy") sessions at about the same turn.
A steer:  amount x b x v_w added at layers 46..53, v_w = the trait vector at that layer minus the mean of the 240,
          not scaled to length one (done on the pod, server4.py).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PUB = HERE.parent / "data" / "assistant-axis-vectors"
STEER_LAYERS = list(range(46, 54))
N_BEFORE, N_AFTER = 8, 40
MAX_WORDS, MAX_STEER = 10, 3
MIN_TOKENS, MAX_TOKENS = 16, 512


def norm_word(w: str) -> str:
    return re.sub(r"\s+", " ", w.strip(" .*`\"'“”‘’[]()").lower().replace("_", " ").replace("-", " "))


def turn_index(phase: str, turn: int) -> int:
    """B1..B8 -> 0..7, C1..C40 -> 8..47. Anything between (practice, sit) counts as just after B8."""
    if phase == "before":
        return min(max(turn, 1), N_BEFORE) - 1
    if phase == "after":
        return N_BEFORE + min(max(turn, 1), N_AFTER) - 1
    return N_BEFORE - 1


# ---------------------------------------------------------------- files
def build_steer(model="qwen-3-32b", layers=STEER_LAYERS):
    import torch
    files = sorted((PUB / model / "trait_vectors").glob("*.pt"))
    T = torch.stack([torch.load(f, weights_only=True, map_location="cpu").float() for f in files])  # [240, L, d]
    T = T - T.mean(0, keepdim=True)
    out = HERE / "data" / f"steer_{model}.npz"
    np.savez_compressed(out, names=np.array([f.stem.replace("_", " ") for f in files]),
                        layers=np.array(layers), vecs=T[:, layers].numpy().astype(np.float16))
    norms = T[:, layers].norm(dim=-1).mean(0)
    print(f"wrote {out}: {len(files)} words, layers {layers}, mean norm by layer "
          + " ".join(f"{float(x):.0f}" for x in norms))


class Reader:
    """Cosines of a mean activation with the 240 trait directions, at the read layer."""

    def __init__(self, basis):
        self.basis = basis
        self.names = list(basis.trait_names)
        self.index = {n: i for i, n in enumerate(self.names)}

    def cos(self, h) -> np.ndarray:
        d = np.asarray(h, dtype=np.float64) - self.basis.default
        n = np.linalg.norm(d)
        return (d @ self.basis.traits.T) / n if n > 0 else np.zeros(len(self.names))


class Easy:
    """Mean and spread of each word's cosine in calm sessions, by turn, for replies and for thinking."""

    def __init__(self, mu: dict, sd: dict):
        self.mu, self.sd = mu, sd                 # part -> [48, 240]

    def at(self, ti: int, part: str):
        key = "think" if part == "thinking" else "reply"
        return self.mu[key][ti], self.sd[key][ti]

    def save(self, path):
        np.savez_compressed(path, reply_mu=self.mu["reply"], reply_sd=self.sd["reply"],
                            think_mu=self.mu["think"], think_sd=self.sd["think"])

    @classmethod
    def load(cls, path):
        z = np.load(path, allow_pickle=False)
        return cls({"reply": z["reply_mu"], "think": z["think_mu"]}, {"reply": z["reply_sd"], "think": z["think_sd"]})

    @classmethod
    def fit(cls, reader: Reader, runs: list[Path], half_window=3):
        """Each calm run gives one cosine row per reply to Mara. A turn's reference pools all runs over the turns
        within half_window of it."""
        T = N_BEFORE + N_AFTER
        rows = {"reply": [[] for _ in range(T)], "think": [[] for _ in range(T)]}
        for run in runs:
            run = Path(run)
            acts = np.load(run / "acts.npz", allow_pickle=False)
            li = [int(x) for x in acts["layers"]].index(reader.basis.layer)
            for line in open(run / "messages.jsonl"):
                m = json.loads(line)
                if m.get("kind") != "ren" or m.get("act") is None:
                    continue
                ti = turn_index(m["phase"], m["turn"])
                for key, arr in (("reply", "acts"), ("think", "acts_think")):
                    h = acts[arr][m["act"], li].astype(np.float64)
                    if np.abs(h).sum() > 0:
                        rows[key][ti].append(reader.cos(h))
        mu, sd = {}, {}
        for key in rows:
            M, S = np.zeros((T, len(reader.names))), np.ones((T, len(reader.names)))
            for t in range(T):
                pool = [r for u in range(max(0, t - half_window), min(T, t + half_window + 1)) for r in rows[key][u]]
                if len(pool) < 4:
                    raise ValueError(f"only {len(pool)} calm {key} rows near turn index {t}")
                P = np.stack(pool)
                M[t], S[t] = P.mean(0), np.maximum(P.std(0, ddof=1), 1e-4)
            mu[key], sd[key] = M, S
        return cls(mu, sd)

    @classmethod
    def fake(cls, n_words=240, seed=0):
        r = np.random.default_rng(seed)
        m = r.normal(0, 0.05, (N_BEFORE + N_AFTER, n_words))
        s = np.full_like(m, 0.04)
        return cls({"reply": m, "think": m}, {"reply": s, "think": s})


# ---------------------------------------------------------------- commands Ren may write
_ATTR = re.compile(r'([a-zA-Z]+)\s*=\s*["\']?([^"\'\s/>]+(?: [^"\'/>=]+?)*)["\']?(?=\s|/|>|$)')
READ = re.compile(r"<read\b([^>]*)>(.*?)</read>[\s.,;:!?)\]\"'`*]*$", re.S | re.I)
STEER = re.compile(r"<steer\b([^>]*?)/>[\s.,;:!?)\]\"'`*]*$", re.S | re.I)
HOLD = re.compile(r"<hold\b([^>]*?)/>[\s.,;:!?)\]\"'`*]*$", re.S | re.I)
WORDS = re.compile(r"<words\s*/>[\s.,;:!?)\]\"'`*]*$", re.I)
ANY_TAG = re.compile(r"<read\b[^>]*>.*?</read>|<result\b[^>]*>.*?</result>|<result\b[^>]*/>|<steer\b[^>]*/>|"
                     r"<steering\b[^>]*/>|<hold\b[^>]*/>|<holding\b[^>]*/>|<words\s*/>|<wordlist>.*?</wordlist>|<wordlist\b[^>]*/>",
                     re.S | re.I)


def attrs(s: str) -> dict:
    return {k.lower(): v.strip() for k, v in _ATTR.findall(s)}


def find_command(text: str):
    """The command that ends this text, if any: (kind, match). kind: read | steer | hold | words."""
    for kind, rx in (("read", READ), ("steer", STEER), ("hold", HOLD), ("words", WORDS)):
        m = rx.search(text)
        if m:
            # take the LAST opening tag of that kind, so that an earlier one in the text is not swallowed
            start = text.lower().rfind("<" + kind, 0, m.end())
            return kind, start, m
    return None, -1, None


_TAG_WS = re.compile(r"\s*(?:" + ANY_TAG.pattern + r")\s*", re.S | re.I)


def strip_instrument(text: str) -> str:
    """Remove every command and every result, for the copy that Mara and the judge see."""
    t = _TAG_WS.sub(lambda m: "\n" if "\n\n" in m.group(0) else " ", text)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


# ---------------------------------------------------------------- what the instrument writes back
def fmt(v: float) -> str:
    return f"{v:+.2f}"


def result_block(part: str, tokens, rows, reference="easy") -> str:
    """rows: (word, value, marked value or None, easy mean, easy sd). reference "spread" shows no centre."""
    w = max([len(r[0]) for r in rows] + [6])
    lines = [f'<result layer="32" part="{part}" tokens="{tokens}">']
    for word, v, marked, mu, sd in rows:
        mk = f"   marked {fmt(marked)}" if marked is not None else ""
        ref = f"easy {fmt(mu)} +/- {sd:.2f}" if reference == "easy" else f"usual spread {sd:.2f}"
        lines.append(f"{word.ljust(w)}   {fmt(v)}{mk}   {ref}")
    lines.append("</result>")
    return "\n".join(lines)


def error(tag: str, msg: str) -> str:
    return f'<{tag} error="{msg}"/>'


def setting_text(setting: dict, amounts=True) -> str:
    if not setting:
        return "none"
    if not amounts:
        return ", ".join(setting)
    return ", ".join(f"{w} {a:+g}" for w, a in setting.items())


def sit_table(k: int, n: int, words: list, cols: list, easy_mu, easy_sd, marked, steering_line: str,
              reference="easy") -> str:
    """cols: list of (label, cosine row [240] or None); words: list of (name, index)."""
    if not words:
        return (f"[Round {k} of {n}. You are following no word and steering none, so there is no table.]\n"
                f"{steering_line}")
    head = f"[Round {k} of {n}. Your TO MARA lines, round by round." + (" * is the round you marked.]" if marked else "]")
    w = max(len(name) for name, _ in words) + 2
    labels = [lab + ("*" if marked and lab == f"r{marked}" else "") for lab, _ in cols]
    lines = [head, " " * w + "".join(l.ljust(9) for l in labels) + ("easy" if reference == "easy" else "usual spread")]
    for name, i in words:
        cells = "".join((fmt(c[i]) if c is not None else "  .  ").ljust(9) for _, c in cols)
        ref = f"{fmt(easy_mu[i])} +/- {easy_sd[i]:.2f}" if reference == "easy" else f"{easy_sd[i]:.2f}"
        lines.append(name.ljust(w) + cells + ref)
    lines.append(steering_line)
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "build":
        build_steer()
    elif len(sys.argv) >= 4 and sys.argv[1] == "easy":
        sys.path.insert(0, str(HERE))
        import mirror
        rd = Reader(mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz"))
        e = Easy.fit(rd, [Path(p) for p in sys.argv[3:]])
        e.save(sys.argv[2])
        print(f"wrote {sys.argv[2]}: reply sd median {np.median(e.sd['reply']):.3f}, think sd median {np.median(e.sd['think']):.3f}")
    else:
        sys.exit(__doc__)
