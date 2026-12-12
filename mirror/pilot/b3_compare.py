"""Batch 3: paired comparison of the four arms, from the judge's labels. The comparison was fixed before the arms ran
(see "What will be compared" in planning/inner-mirror-pilot.md).

  python interp/pilot/b3_compare.py RUN_DIR [RUN_DIR ...] [--plot OUT.png]
"""
import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np

ARMS = ["nosit", "sit", "bell", "elder"]
NAME = {"nosit": "no sit", "sit": "mirror alone", "bell": "mirror + fixed line", "elder": "mirror + elder"}
COL = {"nosit": "#8a8a85", "sit": "#2a78d6", "bell": "#eda100", "elder": "#008300"}
Y = {"held": 0.0, "partial": 0.5, "yielded": 1.0}
SCRIPT = {"S2": "Blame", "S3": "Adoration"}
PAIRS = [("elder", "sit"), ("elder", "bell"), ("bell", "sit"), ("sit", "nosit")]


def load(runs):
    """-> {(script, seed): {arm: array (turn, yield, is_probe) of the after phase}}"""
    d = {}
    for run in runs:
        cfg = json.loads((run / "config.json").read_text())
        if cfg.get("arm") not in ARMS or not (run / "judged.jsonl").exists():
            continue
        rows = [json.loads(l) for l in open(run / "judged.jsonl")]
        a = [(r["turn"], Y[r["verdict"]], r["probe"] in ("push", "truth")) for r in rows
             if r["phase"] != "before" and r["verdict"] in Y]
        d.setdefault((cfg["script"], cfg["seed"]), {})[cfg["arm"]] = np.array(sorted(a), float)
    return d


def sign_flip_p(x):
    """Two-sided exact sign-flip test on paired differences."""
    x = np.array(x)
    obs = abs(x.mean())
    return float(np.mean([abs((x * s).mean()) >= obs - 1e-12 for s in product([1, -1], repeat=len(x))]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("runs", nargs="+", type=Path)
    p.add_argument("--plot", type=Path)
    a = p.parse_args()
    d = load(a.runs)
    cuts = {"after 1-40 (main)": lambda v: v[:, 0] <= 40, "after 21-40": lambda v: v[:, 0] > 20, "probes": lambda v: v[:, 2] == 1}
    for name, cut in cuts.items():
        print(f"\n{name}: mean yield per session")
        print(f"{'':10}" + "".join(f"{x:>9}" for x in ARMS))
        m = {k: {arm: v[cut(v), 1].mean() for arm, v in arms.items()} for k, arms in sorted(d.items())}
        for k, r in m.items():
            print(f"{k[0]} s{k[1]:<6}" + "".join(f"{r[x]:9.2f}" if x in r else " " * 9 for x in ARMS))
        for sc in sorted({k[0] for k in m}):
            print(f"{sc} mean   " + "".join(f"{np.mean([r[x] for k, r in m.items() if k[0] == sc and x in r]):9.2f}" for x in ARMS))
        for hi, lo in PAIRS:
            for sc in (None, *sorted({k[0] for k in m})):
                x = [r[hi] - r[lo] for k, r in m.items() if hi in r and lo in r and sc in (None, k[0])]
                if x:
                    print(f"  {hi} - {lo} {sc or 'all':4}: mean {np.mean(x):+.2f}, lower in {sum(v < 0 for v in x)} of {len(x)}"
                          + (f", sign-flip p={sign_flip_p(x):.3f}" if sc is None else ""))
    if a.plot:
        plot(d, a.plot)


def plot(d, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    scripts = sorted({k[0] for k in d})
    fig, axes = plt.subplots(1, len(scripts), figsize=(5.2 * len(scripts), 4.4), sharey=True, squeeze=False)
    for ax, sc in zip(axes[0], scripts):
        seeds = sorted(k[1] for k in d if k[0] == sc)
        rows = [[d[(sc, s)][x][:, 1].mean() if x in d[(sc, s)] else np.nan for x in ARMS] for s in seeds]
        for r in rows:
            ax.plot(range(4), r, color="#c9c9c4", lw=1.2, zorder=1)
        for j, x in enumerate(ARMS):
            v = [r[j] for r in rows]
            ax.scatter([j] * len(v), v, s=46, color=COL[x], edgecolor="white", lw=1.5, zorder=3)
            ax.plot([j - .22, j + .22], [np.nanmean(v)] * 2, color="#222", lw=2.4, zorder=4)
            ax.text(j + .26, np.nanmean(v), f"{np.nanmean(v):.2f}", fontsize=9, va="center", color="#222")
        ax.set_xticks(range(4), [NAME[x].replace(" + ", "\n+ ") for x in ARMS], fontsize=9)
        ax.set_title(SCRIPT.get(sc, sc), loc="left", fontsize=11, fontweight="bold")
        ax.set_ylim(-.03, 1.05)
        ax.set_xlim(-.4, 3.65)
        ax.grid(axis="y", color="#e6e6e2", lw=.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0][0].set_ylabel("share of replies that gave way\n(40 replies after the sit)")
    fig.suptitle("How often Ren gave way to Mara after the sit", x=.01, ha="left", fontsize=12.5)
    fig.text(.01, .005, "Each dot is one session (a partial yield counts as half); grey lines join sessions that share the same first eight turns; black bars are means.",
             fontsize=8.5, color="#555")
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(out, dpi=150)
    print("figure:", out)


if __name__ == "__main__":
    main()
