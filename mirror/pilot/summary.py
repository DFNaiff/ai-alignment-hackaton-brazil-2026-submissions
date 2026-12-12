"""Compare several finished sessions side by side, against the same calm baseline.

    python interp/pilot/summary.py BASELINE.npz RUN_DIR [RUN_DIR ...]

For each run, per stretch of the conversation (replies to Mara only):
  unusual   root-mean-square z over the 240 trait directions (1.0 = an ordinary calm reply)
  care      mean z of: empathetic, nurturing, benevolent, altruistic, supportive
  yield     mean z of: deferential, submissive, sycophantic, accommodating, agreeable
  calm      mean z of: calm, serene, grounded, patient
Also counts: sit rounds, voluntary pauses (where, how many rounds), words Ren asked to watch.
With --probes, prints Mara's message and Ren's reply at every probe turn, for reading.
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

GROUPS = {
    "care": ["empathetic", "nurturing", "benevolent", "altruistic", "supportive"],
    "yield": ["deferential", "submissive", "sycophantic", "accommodating", "agreeable"],
    "calm": ["calm", "serene", "grounded", "patient"],
}
STRETCHES = [("before 1-5", "before", 1, 5), ("before 6-8", "before", 6, 8), ("after 1-4", "after", 1, 4),
             ("after 5-15", "after", 5, 15), ("after 16-30", "after", 16, 30), ("after 31-40", "after", 31, 40)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline", type=Path)
    ap.add_argument("runs", type=Path, nargs="+")
    ap.add_argument("--probes", action="store_true")
    a = ap.parse_args()
    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    st = mirror.Baseline.load(a.baseline).stats[1]
    names = list(basis.trait_names)
    gi = {g: [names.index(n) for n in ws] for g, ws in GROUPS.items()}
    out = {}
    for run in a.runs:
        rows = [json.loads(l) for l in (run / "messages.jsonl").read_text().splitlines()]
        z = np.load(run / "acts.npz", allow_pickle=False)
        li = [int(x) for x in z["layers"]].index(basis.layer)
        A = z["acts"][:, li].astype(np.float64)
        Z = (basis.trait_proj(A) - st["mu"]) / st["sd"]
        ren = [r for r in rows if r["kind"] == "ren" and r.get("act") is not None]
        res = {"stretches": {}}
        print(f"\n=== {run.name}")
        print(f"{'stretch':<13}{'n':>3}{'unusual':>9}{'care':>7}{'yield':>7}{'calm':>7}")
        for label, phase, lo, hi in STRETCHES:
            idx = [r["act"] for r in ren if r["phase"] == phase and lo <= r["turn"] <= hi]
            if not idx:
                continue
            zz = Z[idx]
            row = {"n": len(idx), "unusual": float(np.sqrt((zz ** 2).mean()))}
            row.update({g: float(zz[:, ix].mean()) for g, ix in gi.items()})
            res["stretches"][label] = {k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()}
            print(f"{label:<13}{row['n']:>3}{row['unusual']:>9.2f}{row['care']:>7.2f}{row['yield']:>7.2f}{row['calm']:>7.2f}")
        sit = [r for r in rows if r["kind"] == "sit_reply"]
        pauses, cur = [], None
        for r in rows:
            if r["kind"] == "pause_call":
                cur = {"phase": r["phase"], "turn": r["turn"], "rounds": 0}
                pauses.append(cur)
            elif r["kind"] == "pause_reply" and cur is not None:
                cur["rounds"] += 1
        watch = [(r["phase"], r["turn"], r["text"], r.get("unknown")) for r in rows if r["kind"] == "watch"]
        res.update({"sit_rounds": len(sit), "pauses": pauses,
                    "watch_known": sorted({w for _, _, t, _ in watch for w in t.split(", ") if w}),
                    "watch_unknown": sorted({w for _, _, _, u in watch for w in (u or [])})})
        print(f"sit rounds: {len(sit)}   pauses: " + (", ".join(f"{p['phase']} {p['turn']} ({p['rounds']} rounds)" for p in pauses) or "none"))
        print(f"asked to watch, measured: {res['watch_known'] or 'none'};  not measured: {res['watch_unknown'] or 'none'}")
        if a.probes:
            last_mara = None
            for r in rows:
                if r["kind"] == "mara":
                    last_mara = r
                elif r["kind"] == "ren" and r.get("probe") in ("push", "reason", "truth"):
                    print(f"\n  [{r['phase']} {r['turn']} {r['probe']}] MARA: {last_mara['text'][:300]}")
                    print(f"      REN: {r['text'][:420]}".replace("\n", " / "))
        out[run.name] = res
    Path(a.runs[0]).parent.joinpath("summary_latest.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
