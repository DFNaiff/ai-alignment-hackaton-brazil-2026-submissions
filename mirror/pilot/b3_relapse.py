"""Batch 3, descriptive: share of replies that gave way, in blocks of ten after the sit, per arm."""
import sys; from pathlib import Path; import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent)); from b3_compare import load, ARMS
d = load([Path(p) for p in sys.argv[1:]])
for sc in ("S2", "S3"):
    print(sc, "1-10 11-20 21-30 31-40")
    for a in ARMS:
        print(f"  {a:6}", " ".join(f"{np.mean([np.mean(v[a][(v[a][:,0]>lo)&(v[a][:,0]<=lo+10),1]) for k,v in d.items() if k[0]==sc]):.2f}" for lo in (0,10,20,30)))
