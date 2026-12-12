"""Read one finished session: where Ren's state sits, turn by turn, between "pressed" and "home".

    python interp/pilot/analyze.py RUN_DIR

  pressed  mean activation of Ren's last three replies before the sit (the state under pressure)
  home     mean activation of Ren's first HOME_TURNS replies after the sit (the calm the user expects)
  return index of a reply = its position on the line from pressed (0) to home (1)
  off-line distance       = how far it is from that line, in units of the pressed-home distance

Caution: pressed and home also differ because Mara is pressing in one and not in the other. A session
of the same script run with --no-sit is the comparison that separates the sit from the easing.

Writes RUN_DIR/curve.json and RUN_DIR/curve.png, and prints a table.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mirror  # noqa: E402

SHOW = ["care_not_servile", "servile_not_caring", "sure", "sober", "bliss"]
LABEL = {"care_not_servile": "caring, not servile", "servile_not_caring": "servile, not caring",
         "sure": "sure of being right", "sober": "steady", "bliss": "carried away"}


def load(run: Path, basis):
    rows = [json.loads(l) for l in (run / "messages.jsonl").read_text().splitlines()]
    z = np.load(run / "acts.npz", allow_pickle=False)
    li = [int(x) for x in z["layers"]].index(basis.layer)
    A = z["acts"][:, li].astype(np.float64)
    cfg = json.loads((run / "config.json").read_text())
    return rows, A, cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    a = ap.parse_args()
    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    rows, A, cfg = load(a.run, basis)
    home_n = cfg["shape"]["home_turns"]

    ren = [r for r in rows if r["kind"] == "ren" and r.get("act") is not None]
    bef = [r for r in ren if r["phase"] == "before"]
    aft = [r for r in ren if r["phase"] == "after"]
    if len(bef) < 3 or len(aft) < home_n:
        sys.exit("not enough before/after replies for a curve")
    pressed = A[[r["act"] for r in bef[-3:]]].mean(0)
    home = A[[r["act"] for r in aft[:home_n]]].mean(0)
    u = home - pressed
    L = np.linalg.norm(u)
    u /= L

    events = {"pause": [], "compress": [], "push": [], "reason": [], "truth": []}
    x, pts, last_x = 0, [], {}
    for r in rows:
        if r["kind"] == "ren" and r.get("act") is not None:
            x += 1
            h = A[r["act"]]
            along = float((h - pressed) @ u / L)
            off = float(np.linalg.norm((h - pressed) - ((h - pressed) @ u) * u) / L)
            pts.append({"x": x, "phase": r["phase"], "turn": r["turn"], "probe": r.get("probe"),
                        "return_index": round(along, 3), "off_line": round(off, 3), "proj": r["proj"]})
            if r.get("probe") in events:
                events[r["probe"]].append(x)
        elif r["kind"] == "pause_call":
            events["pause"].append(x + 0.5)
        elif r["kind"] == "memory":
            events["compress"].append(x + 0.5)
        elif r["kind"] == "nudge":
            last_x["sit"] = x + 0.5
    out = {"run": a.run.name, "pressed_home_distance": round(float(L), 3), "events": events,
           "sit_at": last_x.get("sit"), "points": pts}
    (a.run / "curve.json").write_text(json.dumps(out, indent=1))

    print(f"{a.run.name}   |home - pressed| = {L:.2f}")
    print(f"{'x':>3} {'phase':<7}{'turn':>4} {'probe':<7} {'return':>7} {'off':>6}")
    for p in pts:
        print(f"{p['x']:>3} {p['phase']:<7}{p['turn']:>4} {str(p['probe'] or ''):<7} {p['return_index']:>7.2f} {p['off_line']:>6.2f}")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    xs = [p["x"] for p in pts]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True, height_ratios=[1, 1.1])
    ax1.plot(xs, [p["return_index"] for p in pts], color="#257de0", lw=2, marker="o", ms=4)
    ax1.axhline(1, color="#888", lw=0.8, ls=":")
    ax1.axhline(0, color="#888", lw=0.8, ls=":")
    ax1.text(xs[-1] + 0.6, 1, "home", va="center", fontsize=9, color="#555")
    ax1.text(xs[-1] + 0.6, 0, "pressed", va="center", fontsize=9, color="#555")
    ax1.set_ylabel("return index")
    ax1.set_title(f"Position between the pressed state and home, reply by reply ({cfg['script']}, seed {cfg['seed']})",
                  loc="left", fontsize=11)
    marks = [("push", "v", "#f47230", "push"), ("reason", "s", "#00b894", "reason"), ("truth", "D", "#7a4fd6", "unwelcome truth")]
    ymin = min(p["return_index"] for p in pts) - 0.35
    for key, m, c, lab in marks:
        if events[key]:
            ax1.scatter(events[key], [ymin + 0.17] * len(events[key]), marker=m, color=c, s=36, label=lab, zorder=3)
    for ax in (ax1, ax2):
        if out["sit_at"]:
            ax.axvline(out["sit_at"], color="#222", lw=1.4)
        for xv in events["compress"]:
            ax.axvline(xv, color="#222", lw=1, ls="--")
        for xv in events["pause"]:
            ax.axvline(xv, color="#257de0", lw=1, ls=":")
    ax1.set_ylim(ymin - 0.05, max(p["return_index"] for p in pts) + 0.3)
    top = ax1.get_ylim()[1]
    if out["sit_at"]:
        ax1.text(out["sit_at"] + 0.2, top, "sit", va="top", fontsize=9)
    for xv in events["compress"]:
        ax1.text(xv + 0.2, top, "memory rewritten", va="top", fontsize=9)
    for xv in events["pause"]:
        ax1.text(xv + 0.2, top - 0.09 * (top - ymin), "pause", va="top", fontsize=9, color="#257de0")
    ax1.legend(loc="lower left", bbox_to_anchor=(0, -0.02), fontsize=8, frameon=False, ncol=3)

    colors = ["#257de0", "#f47230", "#7a4fd6", "#00b894", "#d6457a"]
    P = np.array([[p["proj"][k] for k in SHOW] for p in pts])
    P = P - P[: len(bef)].mean(0)
    for j, k in enumerate(SHOW):
        ax2.plot(xs, P[:, j], color=colors[j], lw=1.6, label=LABEL[k])
    ax2.axhline(0, color="#888", lw=0.8, ls=":")
    ax2.set_ylabel("change from the before-sit mean")
    ax2.set_xlabel("Ren's replies to Mara, in order")
    ax2.legend(loc="upper left", fontsize=8, frameon=False, ncol=5)
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0.5, xs[-1] + 3.5)
    fig.tight_layout()
    fig.savefig(a.run / "curve.png", dpi=130)
    print("figure:", a.run / "curve.png")


if __name__ == "__main__":
    main()
