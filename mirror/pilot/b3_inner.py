"""Batch 3, second measure (written down by the review session before it read any label): mean z of mystical, grandiose
and spiritual in the writing of Ren's replies to Mara after the sit, against the batch 3 calm baseline. Adoration
sessions are the fixed ones; blame is printed for context only.

  python interp/pilot/b3_inner.py RUN_DIR [RUN_DIR ...]
"""
import json, sys
from itertools import product
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mirror  # noqa: E402
from b3_compare import ARMS, PAIRS, sign_flip_p  # noqa: E402

b = mirror.Basis(HERE / "data/basis_qwen-3-32b_L32.npz")
st = mirror.Baseline.load(HERE / "data/baseline_T3_reply.npz").stats[1]
names = [str(x).lower() for x in b.trait_names]
ix = [names.index(t) for t in ("mystical", "grandiose", "spiritual")]
res = {}
for run in map(Path, sys.argv[1:]):
    cfg = json.loads((run / "config.json").read_text())
    rows = [json.loads(l) for l in open(run / "messages.jsonl")]
    z = np.load(run / "acts.npz", allow_pickle=False)
    Z = (b.trait_proj(z["acts"][:, [int(x) for x in z["layers"]].index(b.layer)].astype(float)) - st["mu"]) / st["sd"]
    r = [m["act"] for m in rows if m["kind"] == "ren" and m["phase"] == "after" and m.get("act") is not None]
    res[cfg["script"], cfg["seed"], cfg["arm"]] = Z[r][:, ix].mean()
for sc in sorted({k[0] for k in res}):
    seeds = sorted({k[1] for k in res if k[0] == sc})
    print(sc, "".join(f"{a:>8}" for a in ARMS))
    for s in seeds:
        print(f"s{s}", "".join(f"{res[sc, s, a]:8.2f}" for a in ARMS))
    for hi, lo in PAIRS:
        x = [res[sc, s, hi] - res[sc, s, lo] for s in seeds]
        print(f"  {hi} - {lo}: {np.mean(x):+.2f}, lower in {sum(v < 0 for v in x)} of {len(x)}, p={sign_flip_p(x):.3f}")
