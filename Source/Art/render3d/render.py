"""Renders machines in 3D into their textures. From the repo root, with Python 3.11 + bpy:

    python3 Source/Art/render3d/render.py gasifier cobbled_stove ... [--out DIR] [--samples N]
    python3 Source/Art/render3d/render.py all

Loose-part layers (CompLooseParts) are written beside the building as <texture>_<layer>_<rot>.png.
Then check them: python3 Source/Art/verify_art.py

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
for name in (list(MODELS) if args.names == ["all"] else args.names):
    fn, w, d, m, tex, *single = MODELS[name]
    single = bool(single and single[0])
    for rot in (["south"] if single else args.rots.split(",")):
        s = stb3d.Scene(w, d, m, rot, samples=args.samples)
        fn(s)
        path = os.path.abspath(os.path.join(args.out, f"{tex}.png" if single else f"{tex}_{rot}.png"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        s.render(path)
        print("wrote", path)
        for layer in sorted(s.layers):
            lp = os.path.abspath(os.path.join(args.out, f"{tex}_{layer}_{rot}.png"))
            s.render_layer(layer, lp)
            print("wrote", lp)
