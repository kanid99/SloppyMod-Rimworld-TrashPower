"""The pipe networks' linked atlases, rendered in 3D. From the repo root, with Python 3.11 + bpy:

    python3 Source/Art/render3d/pipes.py [--samples N]        # Blender: renders the tiles
    python3.13 Source/Art/render3d/pipes.py --assemble       # PIL: builds the atlases and icons

(Two steps because the bpy Python's PIL is broken here; any Python with PIL does the second.)

Graphic_Linked atlas: 4x4 tiles of 128px, tile i for link bits N=1 E=2 S=4 W=8, at column i % 4
and row 3 - i // 4 from the top (the UV origin is bottom-left) - the layout draw_sprites.py used,
which verify_art.py checks. Each tile is one cell rendered at 192px with the buildings' scene
(same light, projection and inking) and reduced. Runs reach past the tile edge, so the camera cuts
them square and neighbouring tiles join without a seam. The flat blue blueprint atlases are still
drawn by draw_sprites.py, as vanilla's are."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TILE = 128
TILES = os.path.join(HERE, "_pipe_tiles")      # intermediate renders, not committed
HOT = (190, 98, 68)                            # models.HOT
NETWORKS = {
    # name: (lagging colour, strap colour, crown stripe or None, pipe width in cells)
    "STB_HotWaterPipe": ((104, 100, 96), (150, 146, 140), HOT, 0.26),
    # Sooty flue pipe, a step lighter than the 2D tile's tone: lit in 3D only its crown catches
    # the light, and at the 2D tone it read as black.
    "STB_ExhaustPipe": ((104, 100, 96), (124, 120, 116), None, 0.2),
}


def sh(c, f):
    return tuple(max(0, min(255, int(round(v * f)))) for v in c)


def tile(s, links, lag, band, stripe, width):
    """One cell of pipe: runs from the centre to each linked edge, straps every quarter cell, the
    network's stripe along the crown, and a flange boss where runs meet, turn or end."""
    n, e, so, w = links
    r = width / 2
    zc = r + 0.01
    lagm, bandm = s.mat(lag), s.mat(band)
    count = sum(links)
    over = 0.15     # past the tile edge: cut square by the camera
    runs = []
    if count == 0:
        runs.append((0.2, 0.5, 0.8, 0.5))
    if n:
        runs.append((0.5, 0.5, 0.5, 1 + over))
    if so:
        runs.append((0.5, -over, 0.5, 0.5))
    if e:
        runs.append((0.5, 0.5, 1 + over, 0.5))
    if w:
        runs.append((-over, 0.5, 0.5, 0.5))
    # A straight-through run is one piece, so it has no joint in the middle.
    if count == 2 and n and so:
        runs = [(0.5, -over, 0.5, 1 + over)]
    if count == 2 and e and w:
        runs = [(-over, 0.5, 1 + over, 0.5)]
    for (a0, f0, a1, f1) in runs:
        s.part = ("run", a0, f0, a1, f1)
        s.pipe(a0, f0, a1, f1, zc, r, lagm)
        if stripe is not None:
            sw = width * 0.13
            if a0 == a1:
                s.box(a0 - sw / 2 - r * 0.25, min(f0, f1), a0 + sw / 2 - r * 0.25, max(f0, f1), zc + r * 0.93,
                      zc + r * 0.93 + 0.006, s.mat(stripe), bevel=0)
            else:
                s.box(min(a0, a1), f0 - sw / 2 + r * 0.25, max(a0, a1), f0 + sw / 2 + r * 0.25, zc + r * 0.93,
                      zc + r * 0.93 + 0.006, s.mat(stripe), bevel=0)
        s.part = None
        # Straps at the quarter marks that fall on this run, as the 2D tiles had them.
        for t in (0.125, 0.375, 0.625, 0.875):
            if a0 == a1 and min(f0, f1) <= t <= max(f0, f1) and abs(t - 0.5) > r * 1.1:
                s.drum(t - 0.012, t + 0.012, a0, zc, r * 1.06, bandm, along="f", bevel=0.004)
            if f0 == f1 and min(a0, a1) <= t <= max(a0, a1) and abs(t - 0.5) > r * 1.1:
                s.drum(t - 0.012, t + 0.012, f0, zc, r * 1.06, bandm, along="a", bevel=0.004)
    straight = count == 2 and ((n and so) or (e and w))
    if not straight:
        R = width * 0.72
        s.part = ("boss",)
        s.cyl(0.5, 0.5, R, 0.0, zc + r + 0.02, bandm, bevel=0.02)
        s.cyl(0.5, 0.5, R * 0.62, zc + r + 0.02, 0.012, s.mat(sh(band, 1.12)), bevel=0.006)
        s.part = None


def render_tile(links, spec, samples, path):
    import stb3d
    s = stb3d.Scene(1, 1, 0.0, "south", samples=samples)
    tile(s, links, *spec)
    s.render(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default="Textures")
    ap.add_argument("--assemble", action="store_true")
    args = ap.parse_args()
    if args.assemble:
        return assemble(args.out)
    os.makedirs(TILES, exist_ok=True)
    for name, spec in NETWORKS.items():
        for i in range(16):
            render_tile((bool(i & 1), bool(i & 2), bool(i & 4), bool(i & 8)), spec, args.samples,
                        os.path.join(TILES, f"{name}_{i:02d}.png"))
        render_tile((False, True, False, True), spec, args.samples, os.path.join(TILES, f"{name}_icon.png"))
    print("tiles in", TILES, "- now run the --assemble step")


def assemble(out):
    import shutil
    from PIL import Image
    for name in NETWORKS:
        atlas = Image.new("RGBA", (TILE * 4, TILE * 4), (0, 0, 0, 0))
        for i in range(16):
            t = Image.open(os.path.join(TILES, f"{name}_{i:02d}.png")).convert("RGBA").resize((TILE, TILE), Image.LANCZOS)
            atlas.alpha_composite(t, ((i % 4) * TILE, (3 - i // 4) * TILE))
        path = os.path.join(out, f"Things/Building/Linked/{name}_Atlas.png")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        atlas.save(path)
        print("wrote", path)
        Image.open(os.path.join(TILES, f"{name}_icon.png")).convert("RGBA").resize((TILE, TILE), Image.LANCZOS).save(
            os.path.join(out, f"Things/Building/Linked/{name}_MenuIcon.png"))
        print("wrote", f"{name}_MenuIcon.png")
    shutil.rmtree(TILES)


if __name__ == "__main__":
    main()
