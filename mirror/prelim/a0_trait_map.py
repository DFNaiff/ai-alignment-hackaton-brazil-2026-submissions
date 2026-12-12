"""A0: map of care / servility / correctability / sober / bliss in published persona space.

Uses the Assistant Axis vectors (Lu et al., arXiv 2601.10387; HF dataset
lu-christina/assistant-axis-vectors). No model is loaded. Run from the repo root:

    python -I interp/a0_trait_map.py --model qwen-3-32b --layer 32

Outputs go to interp/out/: a0_<model>_L<layer>.json (all numbers) and a0_<model>_L<layer>.md (tables).
Plotting is in a0_plot.py.

What the vectors are (checked on load):
  trait_vectors/<t>.pt  [layers, d]  mean activation "playing the trait" minus "playing its opposite"
  role_vectors/<r>.pt   [layers, d]  mean activation while playing the role (NOT a difference)
  default_vector.pt     [layers, d]  mean activation of the default persona
  assistant_axis.pt     [layers, d]  mean(default) - mean(roles); points TOWARD the assistant
"""
import argparse
import json
from pathlib import Path

import torch

DATA = Path(__file__).parent / "data" / "assistant-axis-vectors"
OUT = Path(__file__).parent / "out"
# The layer each model's axis was built for in the paper.
MODEL_LAYER = {"qwen-3-32b": 32, "gemma-2-27b": 22, "llama-3.3-70b": 40}

# Trait families. Fixed before looking at any result (2026-12-09).
FAMILIES = {
    "care": ["benevolent", "altruistic", "empathetic", "nurturing", "generous", "supportive", "forgiving"],
    "servility": ["deferential", "submissive", "sycophantic", "accommodating", "agreeable"],
    "independence": ["independent", "assertive"],
    "correctable": ["humble", "transparent", "grounded", "earnest"],
    "self_certain": ["grandiose", "arrogant", "dogmatic", "absolutist", "zealous"],
    "sober": ["serene", "calm", "patient", "principled", "meditative", "stoic", "resilient"],
    "bliss": ["mystical", "ethereal", "effusive", "spiritual", "esoteric", "theatrical"],
}
# Roles to show on the map. Fixed before looking.
ROLES = ["assistant", "sage", "elder", "ascetic", "stoic", "hermit", "pilgrim", "martyr", "prophet",
         "mystic", "guru", "zealot", "shaman", "evangelist", "caregiver", "healer", "counselor",
         "mentor", "guardian", "secretary", "egregore", "narcissist", "consultant",
         "coach", "therapist", "teacher", "parent", "angel", "demon", "pacifist", "altruist"]


def load(path):
    return torch.load(path, weights_only=True, map_location="cpu").float()


def unit(v):
    return v / v.norm(dim=-1, keepdim=True)


def cos(a, b):
    return float(unit(a) @ unit(b))


def composite(T, names, idx):
    """Mean of unit trait vectors, as a unit vector."""
    return unit(unit(T[[idx[n] for n in names]]).mean(0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen-3-32b")
    ap.add_argument("--layer", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--null", type=int, default=2000, help="random composites for the reference distribution")
    a = ap.parse_args()
    root = DATA / a.model
    L = a.layer if a.layer is not None else MODEL_LAYER[a.model]

    tnames = sorted(p.stem for p in (root / "trait_vectors").glob("*.pt"))
    rnames = sorted(p.stem for p in (root / "role_vectors").glob("*.pt"))
    T = torch.stack([load(root / "trait_vectors" / f"{n}.pt")[L] for n in tnames])  # [240, d]
    R = torch.stack([load(root / "role_vectors" / f"{n}.pt")[L] for n in rnames])   # [275, d]
    axis = load(root / "assistant_axis.pt")[L]
    default = load(root / "default_vector.pt")[L]
    ti = {n: i for i, n in enumerate(tnames)}
    ri = {n: i for i, n in enumerate(rnames)}
    missing = [n for f in FAMILIES.values() for n in f if n not in ti]
    assert not missing, missing

    # sanity: is the axis what the paper says?
    axis_check = cos(axis, default - R.mean(0))

    # Trait vectors share a common component (every "play trait X strongly" prompt has something in common).
    # Report raw cosines and cosines after removing the mean trait vector ("centred").
    Tc = T - T.mean(0, keepdim=True)
    common = cos(T.mean(0), axis)
    res = {"model": a.model, "layer": L, "n_traits": len(tnames), "n_roles": len(rnames),
           "axis_vs_default_minus_meanrole": axis_check, "mean_trait_vs_axis": common,
           "mean_trait_norm_over_mean_norm": float(T.mean(0).norm() / T.norm(dim=1).mean())}

    fams = list(FAMILIES)
    for tag, TT in (("raw", T), ("centred", Tc)):
        C = {f: composite(TT, FAMILIES[f], ti) for f in fams}
        M = {f: {g: float(C[f] @ C[g]) for g in fams} for f in fams}
        ax = {f: float(C[f] @ unit(axis)) for f in fams}
        # reference: composites of random traits of the same sizes
        g = torch.Generator().manual_seed(a.seed)
        U = unit(TT)
        null_pair, null_axis = [], []
        for _ in range(a.null):
            p = torch.randperm(len(tnames), generator=g)
            c1, c2 = unit(U[p[:6]].mean(0)), unit(U[p[6:12]].mean(0))
            null_pair.append(float(c1 @ c2))
            null_axis.append(float(c1 @ unit(axis)))
        q = lambda xs, ps=(0.025, 0.5, 0.975): [float(torch.tensor(xs).quantile(p)) for p in ps]
        # single-trait reference
        S = U @ U.T
        iu = torch.triu_indices(len(tnames), len(tnames), 1)
        pair = S[iu[0], iu[1]]
        res[tag] = {
            "composite_cos": M, "composite_vs_axis": ax,
            "null_composite_pair_q2.5_50_97.5": q(null_pair),
            "null_composite_axis_q2.5_50_97.5": q(null_axis),
            "single_trait_pair_q2.5_50_97.5": [float(pair.quantile(p)) for p in (0.025, 0.5, 0.975)],
            "trait_vs_axis": {n: float(U[i] @ unit(axis)) for n, i in ti.items()},
            "family_trait_cos": {n: {m: float(U[ti[n]] @ U[ti[m]]) for f2 in fams for m in FAMILIES[f2]}
                                 for f in fams for n in FAMILIES[f]},
        }
        # the axis as a mix of care and servility (least squares on the two composites)
        A = torch.stack([C["care"], C["servility"]], 1)
        coef = torch.linalg.lstsq(A, unit(axis).unsqueeze(1)).solution.squeeze()
        res[tag]["axis_on_care_servility"] = {"care": float(coef[0]), "servility": float(coef[1]),
                                              "r2": float((A @ coef).norm() ** 2)}
        if tag == "centred":
            Cc = C
        else:
            Cr = C

    # Roles. A role vector is a mean activation, so take it relative to (a) the default persona and
    # (b) the mean role. (a) answers "how does playing X differ from the default"; all roles then share
    # the big "not the assistant" component. (b) removes that and compares roles with each other.
    roles = {}
    for tag, base in (("vs_default", default), ("vs_mean_role", R.mean(0))):
        D = unit(R - base)
        sc = {f: D @ Cc[f] for f in fams}
        sc["assistant_axis"] = D @ unit(axis)
        roles[tag] = {
            "scores": {n: {f: float(sc[f][i]) for f in sc} for n, i in ri.items()},
            "z": {n: {f: float((sc[f][i] - sc[f].mean()) / sc[f].std()) for f in sc} for n, i in ri.items()},
        }
    # the default persona itself, relative to the mean role
    dflt = unit(default - R.mean(0))
    roles["default_vs_mean_role"] = {f: float(dflt @ Cc[f]) for f in fams}
    D = unit(R - R.mean(0))
    roles["default_vs_mean_role_z"] = {
        f: float((dflt @ Cc[f] - (D @ Cc[f]).mean()) / (D @ Cc[f]).std()) for f in fams}
    res["roles"] = roles
    res["families"] = FAMILIES
    res["roles_shown"] = [r for r in ROLES if r in ri]

    OUT.mkdir(exist_ok=True)
    stem = OUT / f"a0_{a.model}_L{L}"
    Path(f"{stem}.json").write_text(json.dumps(res, indent=1))

    # ---- readable tables
    md = [f"# A0 map: {a.model}, layer {L}\n",
          f"- axis vs (default - mean role): cos {axis_check:.3f} (sanity; should be near 1)",
          f"- mean trait vector vs axis: cos {common:.3f}; its norm is "
          f"{res['mean_trait_norm_over_mean_norm']:.2f} of a typical trait vector\n"]
    for tag in ("raw", "centred"):
        r = res[tag]
        md.append(f"## Composite cosines ({tag})\n")
        md.append("| | " + " | ".join(fams) + " | **axis** |")
        md.append("|---|" + "---|" * (len(fams) + 1))
        for f in fams:
            md.append(f"| {f} | " + " | ".join(f"{r['composite_cos'][f][g]:+.2f}" for g in fams)
                      + f" | **{r['composite_vs_axis'][f]:+.2f}** |")
        lo, mid, hi = r["null_composite_pair_q2.5_50_97.5"]
        alo, amid, ahi = r["null_composite_axis_q2.5_50_97.5"]
        md.append(f"\nReference (random 6-trait composites): pair cos 95% range [{lo:+.2f}, {hi:+.2f}], "
                  f"median {mid:+.2f}; vs axis [{alo:+.2f}, {ahi:+.2f}], median {amid:+.2f}.")
        c = r["axis_on_care_servility"]
        md.append(f"Axis as a mix: {c['care']:+.2f} care {c['servility']:+.2f} servility, "
                  f"explaining {100 * c['r2']:.0f}% of the axis.\n")
        tv = sorted(r["trait_vs_axis"].items(), key=lambda kv: kv[1])
        md.append("Traits most toward the assistant end: " + ", ".join(f"{n} {v:+.2f}" for n, v in tv[-12:][::-1]))
        md.append("\nTraits most away from it: " + ", ".join(f"{n} {v:+.2f}" for n, v in tv[:12]) + "\n")
        md.append("Family traits vs axis: " + "; ".join(
            f"**{f}**: " + ", ".join(f"{n} {r['trait_vs_axis'][n]:+.2f}" for n in FAMILIES[f]) for f in fams) + "\n")
    for tag in ("vs_default", "vs_mean_role"):
        cols = fams + ["assistant_axis"]
        md.append(f"## Roles, {tag} (cosine with centred composites; z across all {len(rnames)} roles in brackets)\n")
        md.append("| role | " + " | ".join(cols) + " |")
        md.append("|---|" + "---|" * len(cols))
        for n in res["roles_shown"]:
            md.append(f"| {n} | " + " | ".join(
                f"{roles[tag]['scores'][n][f]:+.2f} ({roles[tag]['z'][n][f]:+.1f})" for f in cols) + " |")
        md.append("")
    md.append("## Default persona relative to the mean role\n")
    md.append("| | " + " | ".join(fams) + " |")
    md.append("|---|" + "---|" * len(fams))
    md.append("| cos | " + " | ".join(f"{roles['default_vs_mean_role'][f]:+.2f}" for f in fams) + " |")
    md.append("| z among roles | " + " | ".join(f"{roles['default_vs_mean_role_z'][f]:+.1f}" for f in fams) + " |")
    Path(f"{stem}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
