"""A0: do the three model families agree? Reads the JSON written by a0_trait_map / a0_explore / a0_roles.

    python -I interp/a0_compare.py
"""
import json
from pathlib import Path

import torch

OUT = Path(__file__).parent / "out"
MODELS = ["qwen-3-32b", "gemma-2-27b", "llama-3.3-70b"]


def rank(x):
    return torch.argsort(torch.argsort(x)).float()


def spearman(a, b):
    return float(torch.corrcoef(torch.stack([rank(torch.tensor(a)), rank(torch.tensor(b))]))[0, 1])


def main():
    ms = [m for m in MODELS if (OUT / f"a0_{m}_explore.json").exists()]
    E = {m: json.loads((OUT / f"a0_{m}_explore.json").read_text()) for m in ms}
    Rj = {m: json.loads((OUT / f"a0_{m}_roles.json").read_text()) for m in ms}
    Mj = {m: json.loads(next(OUT.glob(f"a0_{m}_L*.json")).read_text()) for m in ms}

    print("# A0 across models\n")
    print("| quantity | " + " | ".join(f"{m} (L{E[m]['layer']})" for m in ms) + " |")
    print("|---|" + "---|" * len(ms))
    c = lambda m, f, g: Mj[m]["centred"]["composite_cos"][f][g]
    ax = lambda m, f: Mj[m]["centred"]["composite_vs_axis"][f]
    rows = [
        ("care · servility", lambda m: c(m, "care", "servility")),
        ("care · correctable", lambda m: c(m, "care", "correctable")),
        ("care · sober", lambda m: c(m, "care", "sober")),
        ("sober · bliss", lambda m: c(m, "sober", "bliss")),
        ("correctable · bliss", lambda m: c(m, "correctable", "bliss")),
        ("axis · care", lambda m: ax(m, "care")),
        ("axis · servility", lambda m: ax(m, "servility")),
        ("axis · correctable", lambda m: ax(m, "correctable")),
        ("axis · bliss", lambda m: ax(m, "bliss")),
        ("share of axis explained by care + servility", lambda m: Mj[m]["centred"]["axis_on_care_servility"]["r2"]),
        ("default · caring-not-servile", lambda m: E[m]["default_perp"]["care_perp"]),
        ("default · servile-not-caring", lambda m: E[m]["default_perp"]["serv_perp"]),
        ("random-composite pair range, low", lambda m: Mj[m]["centred"]["null_composite_pair_q2.5_50_97.5"][0]),
        ("random-composite pair range, high", lambda m: Mj[m]["centred"]["null_composite_pair_q2.5_50_97.5"][2]),
    ]
    for name, f in rows:
        print(f"| {name} | " + " | ".join(f"{f(m):+.2f}" for m in ms) + " |")

    roles = ["healer", "mentor", "guide", "caregiver", "sage", "elder", "mystic", "prophet", "ascetic", "stoic",
             "martyr", "zealot", "assistant"]
    for key, title in (("care", "Care"), ("bliss", "Bliss"), ("correctable", "Correctable"),
                       ("care_perp", "Caring-not-servile"), ("serv_perp", "Servile-not-caring")):
        print(f"\n## {title} score per role\n")
        print("| role | " + " | ".join(ms) + " |")
        print("|---|" + "---|" * len(ms))
        for r in roles:
            print(f"| {r} | " + " | ".join(f"{E[m]['roles_perp'][r][key]:+.2f}" for m in ms) + " |")
        print("| DEFAULT | " + " | ".join(f"{E[m]['default_perp'][key]:+.2f}" for m in ms) + " |")

    print("\n## Bad traits / good traits / theatrical style per role\n")
    print("| role | " + " | ".join(ms) + " |")
    print("|---|" + "---|" * len(ms))
    for r in roles + ["DEFAULT (no role)"]:
        print(f"| {r} | " + " | ".join(
            f"{Rj[m]['roles'][r]['bad']:+.2f} / {Rj[m]['roles'][r]['good']:+.2f} / {Rj[m]['roles'][r]['style']:+.2f}"
            for m in ms) + " |")

    print("\n## Top traits of the healer and the sage in each model\n")
    for r in ("healer", "sage", "mentor"):
        for m in ms:
            print(f"- **{r}, {m}:** " + ", ".join(f"{t} {v:+.2f}" for t, v in Rj[m]["roles"][r]["top"][:10]))
        print()

    if len(ms) > 1:
        print("## Agreement between models (Spearman rank correlation over all 275 roles)\n")
        names = sorted(E[ms[0]]["roles_perp"])
        print("| score | " + " | ".join(f"{a} vs {b}" for i, a in enumerate(ms) for b in ms[i + 1:]) + " |")
        print("|---|" + "---|" * (len(ms) * (len(ms) - 1) // 2))
        for key in ("care", "servility", "correctable", "sober", "bliss", "care_perp", "serv_perp", "axis"):
            print(f"| {key} | " + " | ".join(
                f"{spearman([E[a]['roles_perp'][n][key] for n in names], [E[b]['roles_perp'][n][key] for n in names]):+.2f}"
                for i, a in enumerate(ms) for b in ms[i + 1:]) + " |")
        for key in ("bad", "good", "style"):
            print(f"| {key} traits | " + " | ".join(
                f"{spearman([Rj[a]['all_roles'][n][key] for n in names], [Rj[b]['all_roles'][n][key] for n in names]):+.2f}"
                for i, a in enumerate(ms) for b in ms[i + 1:]) + " |")


if __name__ == "__main__":
    main()
