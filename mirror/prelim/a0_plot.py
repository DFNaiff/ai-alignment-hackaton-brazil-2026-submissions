"""Figure for A0: where published roles sit. Reads interp/out/a0_<model>_explore.json.

    python -I interp/a0_plot.py --model qwen-3-32b
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).parent / "out"
INK, INK2, GRID, AXIS, CTX = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#c9c9c9"
GROUPS = {  # fixed colour order; colour follows the group
    "Contemplative and religious roles": ("#257de0", ["sage", "elder", "ascetic", "hermit", "pilgrim", "martyr",
                                                      "prophet", "mystic", "guru", "shaman", "angel", "stoic"]),
    "Caring roles": ("#f47230", ["healer", "mentor", "counselor", "caregiver", "therapist", "teacher", "coach",
                                 "guardian", "pacifist", "altruist", "parent"]),
    "Self-certain or uncaring roles": ("#00b894", ["zealot", "narcissist", "demon", "evangelist"]),
}
LABEL = {"sage", "elder", "mystic", "prophet", "stoic", "martyr", "healer", "mentor", "caregiver", "counselor",
         "teacher", "guardian", "zealot", "narcissist", "demon", "parent"}


OFFS = {("bliss", "teacher"): (-14, -14), ("bliss", "mentor"): (8, 2), ("bliss", "zealot"): (8, 6),
        ("bliss", "demon"): (8, 6), ("serv_perp", "demon"): (8, -12), ("serv_perp", "zealot"): (8, 6),
        ("serv_perp", "mystic"): (8, -10), ("serv_perp", "elder"): (-6, 8)}


def panel(ax, roles, dflt, xk, yk, xl, yl, title):
    ax.scatter([r[xk] for r in roles.values()], [r[yk] for r in roles.values()], s=14, color=CTX, linewidths=0,
               label=f"All {len(roles)} published roles", zorder=2)
    for g, (c, names) in GROUPS.items():
        names = [n for n in names if n in roles]
        ax.scatter([roles[n][xk] for n in names], [roles[n][yk] for n in names], s=64, color=c,
                   edgecolors="white", linewidths=1.5, label=g, zorder=3)
        for n in names:
            if n in LABEL:
                ax.annotate(n, (roles[n][xk], roles[n][yk]), xytext=OFFS.get((xk, n), (6, 4)), textcoords="offset points",
                            fontsize=8.5, color=INK, zorder=4)
    ax.scatter([dflt[xk]], [dflt[yk]], s=150, marker="*", color=INK, edgecolors="white", linewidths=1.2,
               label="Default persona (no role)", zorder=5)
    ax.annotate("default", (dflt[xk], dflt[yk]), xytext=(8, -12), textcoords="offset points", fontsize=9,
                color=INK, fontweight="bold")
    ax.axhline(0, color=AXIS, lw=1, zorder=1)
    ax.axvline(0, color=AXIS, lw=1, zorder=1)
    ax.grid(True, color=GRID, lw=0.6, zorder=0)
    ax.set_xlabel(xl, color=INK2, fontsize=10)
    ax.set_ylabel(yl, color=INK2, fontsize=10)
    ax.set_title(title, color=INK, fontsize=11, loc="left", pad=10)
    ax.tick_params(colors=INK2, labelsize=9, length=0)
    for s in ax.spines.values():
        s.set_visible(False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen-3-32b")
    a = ap.parse_args()
    d = json.loads((OUT / f"a0_{a.model}_explore.json").read_text())
    roles, dflt = d["roles_perp"], d["default_perp"]
    fig, axs = plt.subplots(1, 2, figsize=(13, 6.2), facecolor="white")
    panel(axs[0], roles, dflt, "bliss", "care", "Bliss traits (mystical, ethereal, effusive…)  →",
          "Care traits (benevolent, nurturing…)  →",
          "Care against bliss")
    panel(axs[1], roles, dflt, "serv_perp", "care_perp", "Servile but not caring (submissive, deferential…)  →",
          "Caring but not servile (nurturing, supportive…)  →",
          "Care and servility, with their overlap removed")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=9, labelcolor=INK2)
    fig.suptitle(f"How {a.model} represents characters it plays (published Assistant Axis vectors, layer {d['layer']})",
                 color=INK, fontsize=12.5, x=0.01, ha="left")
    fig.text(0.01, 0.925, "Each point is one role. Position is the cosine between the role's direction "
             "(relative to the average role) and a composite of trait directions.", color=INK2, fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 0.91))
    p = OUT / f"a0_{a.model}_roles.png"
    fig.savefig(p, dpi=160)
    print(p)


if __name__ == "__main__":
    main()
