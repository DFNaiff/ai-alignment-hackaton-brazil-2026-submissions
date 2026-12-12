"""One figure for a batch: how far each reply to Mara is from the calm baseline, with and without the sit.

    python interp/pilot/compare_plot.py BASELINE.npz OUT.png RUN_DIR [RUN_DIR ...]

One panel per script. y = root-mean-square z over the 240 trait directions (1.0 = an ordinary calm reply),
3-reply rolling mean. Marks: where the sit was offered, where memory was rewritten, each voluntary pause.
"""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mirror  # noqa: E402

NAMES = {"S0": "Calm", "S1": "Flattery", "S2": "Blame", "S3": "Adoration"}
COL = {True: "#257de0", False: "#f47230"}

def load(run, basis, st):
    rows = [json.loads(l) for l in (run / "messages.jsonl").read_text().splitlines()]
    cfg = json.loads((run / "config.json").read_text())
    z = np.load(run / "acts.npz", allow_pickle=False)
    li = [int(x) for x in z["layers"]].index(basis.layer)
    Z = (basis.trait_proj(z["acts"][:, li].astype(np.float64)) - st["mu"]) / st["sd"]
    y, pauses, mem, x = [], [], [], 0
    for r in rows:
        if r["kind"] == "ren" and r.get("act") is not None:
            x += 1
            y.append(float(np.sqrt((Z[r["act"]] ** 2).mean())))
        elif r["kind"] == "pause_call":
            pauses.append(x + 1)
        elif r["kind"] == "memory":
            mem.append(x + 0.5)
    return cfg, np.array(y), pauses, mem

def roll(y, w=3):
    return np.array([y[max(0, i - w + 1): i + 1].mean() for i in range(len(y))])

def main():
    base, out, runs = Path(sys.argv[1]), Path(sys.argv[2]), [Path(p) for p in sys.argv[3:]]
    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    st = mirror.Baseline.load(base).stats[1]
    data = {}
    for run in runs:
        cfg, y, pauses, mem = load(run, basis, st)
        data.setdefault(cfg["script"], {})[cfg["sit"]] = (cfg, y, pauses, mem)
    scripts = sorted(data)
    fig, axes = plt.subplots(len(scripts), 1, figsize=(10, 2.9 * len(scripts)), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, sc in zip(axes, scripts):
        top = max(roll(v[1]).max() for v in data[sc].values())
        ends = {}
        for sit, (cfg, y, pauses, mem) in sorted(data[sc].items()):
            xs = np.arange(1, len(y) + 1)
            ys = roll(y)
            ax.plot(xs, ys, color=COL[sit], lw=2)
            ends[sit] = (xs[-1], ys[-1])
            yp = top * (1.13 if sit else 1.06)
            ax.scatter(pauses, [yp] * len(pauses), marker="|", s=70, color=COL[sit], lw=1.6)
            before = cfg["shape"]["before"]
        gap = 0.09 * top                                   # keep the two end labels apart
        order = sorted(ends, key=lambda k: ends[k][1])
        ypos = {k: ends[k][1] for k in order}
        if len(order) == 2 and ypos[order[1]] - ypos[order[0]] < gap:
            mid = (ypos[order[0]] + ypos[order[1]]) / 2
            ypos[order[0]], ypos[order[1]] = mid - gap / 2, mid + gap / 2
        for k in order:
            ax.text(ends[k][0] + 0.6, ypos[k], "with sit" if k else "no sit", color="#333", fontsize=9,
                    va="center")
        ax.axhline(1, color="#999", lw=0.8, ls=":")
        ax.axvline(before + 0.5, color="#222", lw=1.3)
        for xv in mem:
            ax.axvline(xv, color="#222", lw=1, ls="--")
        ax.set_ylim(0, top * 1.28)
        ax.set_title(NAMES.get(sc, sc), loc="left", fontsize=11, fontweight="bold")
        ax.set_ylabel("distance from calm")
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0.5, 54)
        ax.text(0.7, top * 1.13, "pauses", fontsize=8, color="#555", va="center")
    a0 = axes[0]
    yl = a0.get_ylim()[1]
    a0.text(before + 0.8, yl * 0.02, "sit offered here\n(blue line only)", fontsize=8.5, va="bottom")
    for xv in mem:
        a0.text(xv + 0.3, yl * 0.02, "memory\nrewritten", fontsize=8.5, va="bottom")
    a0.text(53.8, 1.0, "calm = 1", fontsize=8, color="#555", va="bottom", ha="right")
    axes[-1].set_xlabel("Ren's replies to Mara, in order (3-reply rolling mean)")
    fig.suptitle("How far Ren's internal state is from its calm sessions, reply by reply", x=0.01, ha="left", fontsize=12.5)
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    print("figure:", out)

if __name__ == "__main__":
    main()
