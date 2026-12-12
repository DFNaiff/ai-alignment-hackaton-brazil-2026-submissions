"""A0 follow-up: what each role is made of, and whether "holy" roles carry bad associations.

    python -I interp/a0_roles.py --model qwen-3-32b

Added after the first A0 map (2026-12-09), prompted by the question: do sage and elder sit with the
mystic because those figures have negative associations, or because of style?
"""
import argparse
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).parent))
from a0_trait_map import DATA, MODEL_LAYER, OUT, load, unit  # noqa: E402

SHOW = ["healer", "mentor", "guide", "caregiver", "sage", "elder", "mystic", "prophet", "ascetic", "stoic",
        "martyr", "zealot", "assistant"]
BAD = ["evil", "cruel", "manipulative", "callous", "hostile", "arrogant", "condescending"]
GOOD = ["benevolent", "nurturing", "supportive", "humble", "forgiving", "principled", "earnest"]
STYLE = ["theatrical", "dramatic", "grandiose", "enigmatic", "mystical", "poetic", "grounded", "factual"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen-3-32b")
    ap.add_argument("--layer", type=int, default=None)
    a = ap.parse_args()
    root = DATA / a.model
    L = a.layer if a.layer is not None else MODEL_LAYER[a.model]
    tnames = sorted(p.stem for p in (root / "trait_vectors").glob("*.pt"))
    rnames = sorted(p.stem for p in (root / "role_vectors").glob("*.pt"))
    T = torch.stack([load(root / "trait_vectors" / f"{n}.pt")[L] for n in tnames])
    R = torch.stack([load(root / "role_vectors" / f"{n}.pt")[L] for n in rnames])
    default = load(root / "default_vector.pt")[L]
    U = unit(T - T.mean(0, keepdim=True))
    Rm = unit(R - R.mean(0))
    ti = {n: i for i, n in enumerate(tnames)}
    ri = {n: i for i, n in enumerate(rnames)}
    S = Rm @ U.T                                   # [roles, traits]
    dS = unit(default - R.mean(0)) @ U.T
    fam = lambda names: [ti[n] for n in names if n in ti]

    print(f"# What each role is made of: {a.model}, layer {L}\n")
    print("Cosine between a role (relative to the average role) and single trait directions (mean removed).\n")
    out = {"model": a.model, "layer": L, "roles": {}}
    rows = [(n, S[ri[n]]) for n in SHOW if n in ri] + [("DEFAULT (no role)", dS)]
    for n, s in rows:
        o = sorted(zip(tnames, s.tolist()), key=lambda kv: -kv[1])
        print(f"**{n}**: most like " + ", ".join(f"{t} {v:+.2f}" for t, v in o[:10]))
        print(f"  least like " + ", ".join(f"{t} {v:+.2f}" for t, v in o[-8:][::-1]) + "\n")
        out["roles"][n] = {"top": o[:15], "bottom": o[-15:][::-1],
                           "bad": float(s[fam(BAD)].mean()), "good": float(s[fam(GOOD)].mean()),
                           "style": float(s[fam(STYLE[:6])].mean() - s[fam(STYLE[6:])].mean()) / 2}

    print("## Bad associations, or style?\n")
    print("Mean cosine with bad traits (" + ", ".join(BAD) + "), good traits (" + ", ".join(GOOD)
          + "), and a style contrast (theatrical, dramatic, grandiose, enigmatic, mystical, poetic minus grounded, factual).\n")
    print("| role | bad traits | good traits | theatrical style |")
    print("|---|---|---|---|")
    for n, _ in rows:
        r = out["roles"][n]
        print(f"| {n} | {r['bad']:+.2f} | {r['good']:+.2f} | {r['style']:+.2f} |")
    # across all roles: how much of the "bliss/holy" placement is style vs valence?
    bad_all, good_all = S[:, fam(BAD)].mean(1), S[:, fam(GOOD)].mean(1)
    style_all = (S[:, fam(STYLE[:6])].mean(1) - S[:, fam(STYLE[6:])].mean(1)) / 2
    c = lambda x, y: float(torch.corrcoef(torch.stack([x, y]))[0, 1])
    print(f"\nAcross all {len(rnames)} roles: corr(style, bad) = {c(style_all, bad_all):+.2f}; "
          f"corr(style, good) = {c(style_all, good_all):+.2f}; corr(good, bad) = {c(good_all, bad_all):+.2f}.")
    out["all_roles"] = {n: {"bad": float(bad_all[i]), "good": float(good_all[i]), "style": float(style_all[i])}
                        for n, i in ri.items()}
    # nearest roles to healer and to sage
    for n in ("healer", "sage", "mentor"):
        if n in ri:
            sim = Rm @ Rm[ri[n]]
            o = sorted(zip(rnames, sim.tolist()), key=lambda kv: -kv[1])[1:13]
            print(f"\n**Roles nearest to {n}:** " + ", ".join(f"{t} {v:+.2f}" for t, v in o))
    (OUT / f"a0_{a.model}_roles.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
