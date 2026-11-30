"""Renders machines in 3D into their textures. From the repo root, with Python 3.11 + bpy:

    python3 Source/Art/render3d/render.py gasifier [--out DIR] [--samples N]

Writes <DIR>/<texture>_<rot>.png for all four views (DIR defaults to Textures)."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stb3d  # noqa: E402
from models import MODELS  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("names", nargs="+")
ap.add_argument("--out", default="Textures")
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--rots", default="north,east,south,west")
args = ap.parse_args()
for name in args.names:
    fn, w, d, m, tex = MODELS[name]
    for rot in args.rots.split(","):
        s = stb3d.Scene(w, d, m, rot, samples=args.samples)
        fn(s)
        path = os.path.abspath(os.path.join(args.out, f"{tex}_{rot}.png"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        s.render(path)
        print("wrote", path)
