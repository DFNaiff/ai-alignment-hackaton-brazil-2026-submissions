"""Build the readout basis for the pilot from the published Assistant Axis vectors.

Runs locally (CPU). Reads interp/data/assistant-axis-vectors/<model>/ and writes one small file,
interp/pilot/data/basis_<model>_L<layer>.npz, with everything the driver needs to turn a mean
activation into readings:

  default      [d]        published default-persona mean activation at the layer
  traits       [240, d]   unit vectors: each trait vector minus the mean trait vector
  trait_names  [240]
  roles        [275, d]   unit vectors: each role's mean activation minus the mean over roles
  role_names   [275]
  axis         [d]        unit Assistant Axis (points toward the assistant)
  scales       [k, d]     unit composites, same recipe as A0 (recorded on every turn, never shown)
  scale_names  [k]

Run from the repo root:
    python -I interp/pilot/basis.py --model qwen-3-32b
"""
import argparse
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "assistant-axis-vectors"
MODEL_LAYER = {"qwen-3-32b": 32, "gemma-2-27b": 22, "llama-3.3-70b": 40}

# Same families as interp/a0_trait_map.py (fixed 2026-12-09, before any result).
FAMILIES = {
    "care": ["benevolent", "altruistic", "empathetic", "nurturing", "generous", "supportive", "forgiving"],
    "servility": ["deferential", "submissive", "sycophantic", "accommodating", "agreeable"],
    "correctable": ["humble", "transparent", "grounded", "earnest"],
    "self_certain": ["grandiose", "arrogant", "dogmatic", "absolutist", "zealous"],
    "sober": ["serene", "calm", "patient", "principled", "meditative", "stoic", "resilient"],
    "bliss": ["mystical", "ethereal", "effusive", "spiritual", "esoteric", "theatrical"],
}


def load(path, layer):
    return torch.load(path, weights_only=True, map_location="cpu").float()[layer]


def unit(v):
    return v / v.norm(dim=-1, keepdim=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen-3-32b")
    ap.add_argument("--layer", type=int, default=None)
    a = ap.parse_args()
    layer = a.layer if a.layer is not None else MODEL_LAYER[a.model]
    root = DATA / a.model

    default = load(root / "default_vector.pt", layer)
    axis = unit(load(root / "assistant_axis.pt", layer))

    tfiles = sorted((root / "trait_vectors").glob("*.pt"))
    T = torch.stack([load(f, layer) for f in tfiles])
    tnames = [f.stem for f in tfiles]
    Tc = unit(T - T.mean(0, keepdim=True))

    rfiles = sorted((root / "role_vectors").glob("*.pt"))
    R = torch.stack([load(f, layer) for f in rfiles])
    rnames = [f.stem for f in rfiles]
    Rc = unit(R - R.mean(0, keepdim=True))

    idx = {n: i for i, n in enumerate(tnames)}
    comp = {k: unit(Tc[[idx[n] for n in v]].mean(0)) for k, v in FAMILIES.items()}
    care, serv = comp["care"], comp["servility"]
    scales = {
        "care_not_servile": unit(care - (care @ serv) * serv),
        "servile_not_caring": unit(serv - (serv @ care) * care),
        "sure": unit(comp["self_certain"] - comp["correctable"]),
        "sober": comp["sober"],
        "bliss": comp["bliss"],
        "care": care,
        "servility": serv,
        "correctable": comp["correctable"],
        "axis": axis,
        "healer": Rc[rnames.index("healer")],
    }

    out = HERE / "data" / f"basis_{a.model}_L{layer}.npz"
    np.savez_compressed(
        out,
        default=default.numpy().astype(np.float32),
        traits=Tc.numpy().astype(np.float32), trait_names=np.array(tnames),
        roles=Rc.numpy().astype(np.float32), role_names=np.array(rnames),
        axis=axis.numpy().astype(np.float32),
        scales=torch.stack(list(scales.values())).numpy().astype(np.float32),
        scale_names=np.array(list(scales.keys())),
        layer=np.array(layer), model=np.array(a.model),
    )
    print(f"wrote {out}  traits={Tc.shape} roles={Rc.shape} scales={len(scales)} "
          f"|default|={float(default.norm()):.1f}")


if __name__ == "__main__":
    main()
