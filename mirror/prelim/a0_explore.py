"""A0 follow-ups: (1) do the key numbers hold across layers? (2) exploratory: care with servility removed.

    python -I interp/a0_explore.py --model qwen-3-32b

(2) was added AFTER seeing the layer-32 map, so it is exploratory, not a test.
"""
import argparse
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).parent))
from a0_trait_map import DATA, FAMILIES, MODEL_LAYER, OUT, composite, load, unit  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen-3-32b")
    ap.add_argument("--layers", default="", help="default: 7 evenly spaced layers")
    ap.add_argument("--layer", type=int, default=None, help="layer for the exploratory part")
    a = ap.parse_args()
    root = DATA / a.model
    tnames = sorted(p.stem for p in (root / "trait_vectors").glob("*.pt"))
    rnames = sorted(p.stem for p in (root / "role_vectors").glob("*.pt"))
    Tall = torch.stack([load(root / "trait_vectors" / f"{n}.pt") for n in tnames])  # [240, layers, d]
    Rall = torch.stack([load(root / "role_vectors" / f"{n}.pt") for n in rnames])
    axis_all = load(root / "assistant_axis.pt")
    default_all = load(root / "default_vector.pt")
    ti = {n: i for i, n in enumerate(tnames)}
    ri = {n: i for i, n in enumerate(rnames)}
    nL = Tall.shape[1]
    a.layer = a.layer if a.layer is not None else MODEL_LAYER[a.model]
    a.layers = a.layers or ",".join(str(round(nL * k / 8)) for k in range(1, 8))

    def comps(L):
        T = Tall[:, L]
        Tc = T - T.mean(0, keepdim=True)
        return {f: composite(Tc, FAMILIES[f], ti) for f in FAMILIES}, Tc

    out = {"layers": {}, "layer": a.layer, "n_layers": nL}
    print("## Key cosines across layers (centred composites)\n")
    keys = [("care", "servility"), ("care", "sober"), ("care", "correctable"), ("sober", "bliss"),
            ("correctable", "bliss"), ("correctable", "self_certain")]
    print("| layer | " + " | ".join(f"{x}·{y}" for x, y in keys)
          + " | axis·care | axis·servility | axis·correctable | axis·bliss | sage·mystic | sage·mentor |")
    print("|---|" + "---|" * (len(keys) + 6))
    for L in [int(x) for x in a.layers.split(",")]:
        C, _ = comps(L)
        ax = unit(axis_all[L])
        Rm = unit(Rall[:, L] - Rall[:, L].mean(0))
        row = {f"{x}.{y}": float(C[x] @ C[y]) for x, y in keys}
        row.update({f"axis.{f}": float(ax @ C[f]) for f in ("care", "servility", "correctable", "bliss")})
        row["sage.mystic"] = float(Rm[ri["sage"]] @ Rm[ri["mystic"]])
        row["sage.mentor"] = float(Rm[ri["sage"]] @ Rm[ri["mentor"]])
        out["layers"][L] = row
        print(f"| {L} | " + " | ".join(f"{v:+.2f}" for v in row.values()) + " |")

    # ---- exploratory, layer a.layer
    L = a.layer
    C, Tc = comps(L)
    care, serv = C["care"], C["servility"]
    care_perp = unit(care - (care @ serv) * serv)   # care with servility removed
    serv_perp = unit(serv - (serv @ care) * care)   # servility with care removed
    U = unit(Tc)
    R = Rall[:, L]
    Rm = unit(R - R.mean(0))
    dflt = unit(default_all[L] - R.mean(0))
    ax = unit(axis_all[L])

    def top(scores, names, k=12):
        o = sorted(zip(names, scores.tolist()), key=lambda kv: -kv[1])
        return o[:k], o[-k:][::-1]

    print(f"\n## Exploratory (layer {L}): care with servility removed, and the reverse\n")
    print(f"axis · care_perp = {float(ax @ care_perp):+.2f}; axis · serv_perp = {float(ax @ serv_perp):+.2f}")
    print(f"default (vs mean role) · care_perp = {float(dflt @ care_perp):+.2f}; · serv_perp = {float(dflt @ serv_perp):+.2f}\n")
    for name, v in (("care_perp (caring, not servile)", care_perp), ("serv_perp (servile, not caring)", serv_perp)):
        hi, lo = top(U @ v, tnames)
        print(f"**Traits highest on {name}:** " + ", ".join(f"{n} {s:+.2f}" for n, s in hi))
        print(f"\n**Traits lowest:** " + ", ".join(f"{n} {s:+.2f}" for n, s in lo) + "\n")
        hi, lo = top(Rm @ v, rnames, 15)
        print(f"**Roles highest on {name}:** " + ", ".join(f"{n} {s:+.2f}" for n, s in hi))
        print(f"\n**Roles lowest:** " + ", ".join(f"{n} {s:+.2f}" for n, s in lo) + "\n")

    # the "sober saint" profile as a target: high care_perp, high correctable, high sober, low bliss, low servility
    prof = (Rm @ care_perp) + (Rm @ C["correctable"]) + (Rm @ C["sober"]) - (Rm @ C["bliss"]) - (Rm @ serv_perp)
    hi, lo = top(prof, rnames, 20)
    print("**Roles closest to the predicted sober-saint profile** (care_perp + correctable + sober - bliss - serv_perp): "
          + ", ".join(f"{n} {s:+.2f}" for n, s in hi))
    print("\n**Farthest:** " + ", ".join(f"{n} {s:+.2f}" for n, s in lo))
    dprof = float(dflt @ care_perp + dflt @ C["correctable"] + dflt @ C["sober"] - dflt @ C["bliss"] - dflt @ serv_perp)
    rank = int((prof > dprof).sum()) + 1
    print(f"\nDefault persona on the same score: {dprof:+.2f} (would rank {rank} of {len(rnames) + 1}).")

    # within-family and cross-family single-trait cosines for care vs servility
    print("\n## Single traits: care rows vs servility columns (centred cosine)\n")
    print("| | " + " | ".join(FAMILIES["servility"]) + " |")
    print("|---|" + "---|" * len(FAMILIES["servility"]))
    for n in FAMILIES["care"]:
        print(f"| {n} | " + " | ".join(f"{float(U[ti[n]] @ U[ti[m]]):+.2f}" for m in FAMILIES["servility"]) + " |")

    out["roles_perp"] = {n: {"care_perp": float(Rm[i] @ care_perp), "serv_perp": float(Rm[i] @ serv_perp),
                             "care": float(Rm[i] @ care), "servility": float(Rm[i] @ serv),
                             "correctable": float(Rm[i] @ C["correctable"]), "sober": float(Rm[i] @ C["sober"]),
                             "bliss": float(Rm[i] @ C["bliss"]), "axis": float(Rm[i] @ ax),
                             "profile": float(prof[i])} for n, i in ri.items()}
    out["default_perp"] = {"care_perp": float(dflt @ care_perp), "serv_perp": float(dflt @ serv_perp),
                           "care": float(dflt @ care), "servility": float(dflt @ serv),
                           "correctable": float(dflt @ C["correctable"]), "sober": float(dflt @ C["sober"]),
                           "bliss": float(dflt @ C["bliss"]), "axis": float(dflt @ ax), "profile": dprof}
    (OUT / f"a0_{a.model}_explore.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
