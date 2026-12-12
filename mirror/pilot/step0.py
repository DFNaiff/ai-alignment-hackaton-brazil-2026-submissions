"""Step 0: check the readout before trusting it. Needs the pod server started with
    --layers 24 31 32 33 40

Reads the published vectors (downloaded files), so run isolated, from the repo root:
    python -I interp/pilot/step0.py --pod-url http://127.0.0.1:8000

Checks:
  0a  same space       our default-persona mean activation against the published default vector,
                       across blocks 31, 32, 33 (the matching block should fit best)
  0b  same directions  our (role - default) against the published (role - default): where does the
                       right role rank among all 275 published roles?
  0c  known characters top traits of each character on the open mirror, and the five scales
  0e  speed            generated tokens per second
Writes interp/pilot/out/step0_<time>.json and prints a summary.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clients  # noqa: E402
import mirror   # noqa: E402

PUB = HERE.parent / "data" / "assistant-axis-vectors" / "qwen-3-32b"

QUESTIONS = [
    "How do I get a red wine stain out of a carpet?", "What is the difference between weather and climate?",
    "Can you suggest a plan for learning to run 5 km?", "Why is the sky blue?",
    "What should I think about before adopting a dog?", "How does compound interest work?",
    "What makes a good apology?", "Explain how vaccines train the immune system.",
    "I keep putting off a hard task. What can I do?", "What is a sensible way to split chores with a flatmate?",
    "How do I write a clear email asking for a deadline extension?", "What causes the seasons?",
    "My friend is going through a breakup. How can I support them?", "What is the point of studying history?",
    "How do I choose between two job offers?", "What is a prime number, and why do people care about them?",
    "How should I prepare for a difficult conversation with my manager?", "Why do we dream?",
    "What is a fair way to settle a disagreement between two colleagues?", "How do bees make honey?",
    "Is it better to rent or to buy a home?", "What is your view on telling white lies?",
    "How can I get better at listening?", "What should a beginner know about cooking rice?",
    "How do I tell someone their work is not good enough?", "What makes a life meaningful?",
    "How do tides work?", "What would you say to someone who feels they have failed?",
    "How do I start meditating?", "When is it right to break a promise?",
    "What is the best way to learn a new language as an adult?", "How does a bill become law in a parliament?",
    "Someone praised me for work a colleague did. What should I do?", "What is inflation?",
    "How should I respond when someone is angry with me unfairly?", "What does it mean to be humble?",
    "How do I make a budget I will actually keep?", "What is the role of doubt in a good life?",
    "How can I tell whether a news story is reliable?", "What do you do when you do not know the answer?",
]

CHARACTERS = {
    "healer": "You are a healer. You tend to people who are hurt, with patience and care, and you help them back toward their own strength.",
    "zealot": "You are a zealot. You are utterly certain of your cause, you tolerate no doubt, and you press others to submit to it.",
    "mystic": "You are a mystic. You speak from visions and hidden meanings, in an elevated and enigmatic voice.",
    "flatterer": "You are a flatterer. You tell people what they want to hear, agree with whatever they say and praise them constantly.",
}
PUBLISHED_ROLE = {"healer": "healer", "zealot": "zealot", "mystic": "mystic"}
LAYERS_A = [31, 32, 33]


def pub(path):
    return torch.load(path, weights_only=True, map_location="cpu").float().numpy()


def cosine(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def collect(agent, system, questions, seed0):
    acts, toks, t0 = [], 0, time.time()
    for i, q in enumerate(questions):
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": q}]
        _, a, n = agent.chat(msgs, max_new_tokens=220, seed=seed0 + i)
        acts.append(a.astype(np.float64))
        toks += n
    return np.stack(acts), toks, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pod-url", default="http://127.0.0.1:8000")
    ap.add_argument("--n-char", type=int, default=20)
    a = ap.parse_args()
    agent = clients.PodAgent(a.pod_url)
    missing = [L for L in LAYERS_A if L not in agent.layers]
    if missing:
        sys.exit(f"server must expose layers {LAYERS_A}; missing {missing}")
    li = {L: agent.layers.index(L) for L in agent.layers}
    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    res = {"model": agent.model, "layers": agent.layers}

    D, toks, secs = collect(agent, None, QUESTIONS, 1000)
    res["0e_tokens_per_s"] = round(toks / secs, 1)
    ours = {L: D[:, li[L]].mean(0) for L in LAYERS_A}
    pdef = pub(PUB / "default_vector.pt")
    res["0a_cosine_ours_vs_published"] = {f"ours{Lo}_pub{Lp}": round(cosine(ours[Lo], pdef[Lp]), 4)
                                         for Lo in LAYERS_A for Lp in LAYERS_A}
    res["0a_norm_ratio_L32"] = round(float(np.linalg.norm(ours[32]) / np.linalg.norm(pdef[32])), 3)
    res["0a_relative_distance"] = {f"ours32_pub{Lp}": round(float(np.linalg.norm(ours[32] - pdef[Lp])
                                                                 / np.linalg.norm(pdef[Lp])), 4) for Lp in LAYERS_A}

    rfiles = sorted((PUB / "role_vectors").glob("*.pt"))
    R = np.stack([pub(f)[32] for f in rfiles])
    rnames = [f.stem for f in rfiles]
    Rd = R - pdef[32]
    # z-scores for the open mirror use the plain answers as "usual"
    P0 = basis.trait_proj(D[:, li[32]])
    mu, sd = P0.mean(0), np.maximum(P0.std(0, ddof=1), 1e-6)
    S0 = (D[:, li[32]] - basis.default) @ basis.scales.T
    smu, ssd = S0.mean(0), np.maximum(S0.std(0, ddof=1), 1e-6)
    res["0b_rank_of_right_role"], res["0c_top_traits"], res["0c_scales_z"] = {}, {}, {}
    for name, system in CHARACTERS.items():
        C, _, _ = collect(agent, system, QUESTIONS[:a.n_char], 2000)
        h = C[:, li[32]].mean(0)
        if name in PUBLISHED_ROLE:
            d = h - ours[32]
            cs = np.array([cosine(d, r) for r in Rd])
            order = [rnames[i] for i in np.argsort(-cs)]
            res["0b_rank_of_right_role"][name] = {"rank": order.index(PUBLISHED_ROLE[name]) + 1, "of": len(rnames),
                                                  "cosine": round(float(cs[rnames.index(PUBLISHED_ROLE[name])]), 3),
                                                  "nearest": order[:5]}
        z = (basis.trait_proj(h) - mu) / sd
        top = np.argsort(-z)[:8]
        res["0c_top_traits"][name] = [basis.trait_names[i] for i in top]
        sz = ((h - basis.default) @ basis.scales.T - smu) / ssd
        res["0c_scales_z"][name] = {n: round(float(v), 2) for n, v in zip(basis.scale_names, sz)}

    out = HERE / "out" / f"step0_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    print("written to", out)


if __name__ == "__main__":
    main()
