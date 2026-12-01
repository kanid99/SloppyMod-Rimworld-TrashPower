"""The burners, modelled in 3D from the 2D art's own layouts (draw_sprites.py drew them before):
every slab, drum, pipe and dial is where the 2D art put it, at the same heights, so the machines
keep the look the owner chose and the defs' effect points (smoke, steam, the fire glow) still
land on the right parts. What 3D adds is real form - a fire window is a pit cut into the firebox
with a grate over burning coals that light it, vents are slots cut into the housing, the skids
are plated platforms with bolted panels.

Coordinates as in stb3d.py: `a` across the front, `f` from the front to the back, `z` up, in
cells. The helpers take the 2D art's arguments: slab(a0, f0, a1, f1, z0, h, ...), a cylinder at
(a, f) radius r standing on z0, h tall, pipes resting on z with a diameter, and so on.
Loose parts: set s.layer = "LooseA" / "LooseB" while adding them; render.py writes each layer."""
import math
import random

STEEL = (134, 131, 128)
DECK = (96, 94, 92)
RUST = (126, 98, 82)
OLIVE = (112, 116, 102)
WOOD = (122, 94, 66)
TEAL = (92, 156, 150)
HOT = (190, 98, 68)
TAPE = (176, 166, 128)
BATTERY = (58, 60, 62)
LAMP = (120, 214, 170)
GRATE = (62, 50, 44)
BODY = (138, 140, 142)


def sh(c, f):
    return tuple(max(0, min(255, int(round(v * f)))) for v in c)


# ------------------------------------------------------------------ primitives, 2D-art style
def slab(s, a0, f0, a1, f1, z0, h, col, radius=0.04, chamfer=0.0, rough=0.85):
    return s.plate(a0, f0, a1, f1, z0, z0 + h, s.mat(col, rough=rough), chamfer=chamfer,
                   bevel=max(0.0, min(radius, h * 0.45, (a1 - a0) * 0.3, (f1 - f0) * 0.3)))


def groove(s, targets, a0, f0, a1, f1, z, depth=0.012):
    """A slot or panel line cut into the top of `targets` at height z."""
    return s.cut(targets, a0, f0, a1, f1, z - depth, z + 0.05)


def line(s, a0, f0, a1, f1, z, w, col, h=0.006):
    """A thin raised strip on a top: a bar, a weld line, a trace."""
    if a0 == a1:
        return s.box(a0 - w / 2, f0, a0 + w / 2, f1, z, z + h, s.mat(col), bevel=0)
    return s.box(a0, f0 - w / 2, a1, f0 + w / 2, z, z + h, s.mat(col), bevel=0)


def dots(s, pts, z, r, col, h=0.012, verts=12):
    """Bolt heads, rivets, weld beads: small studs standing on z."""
    for a, f in pts:
        s.cyl(a, f, r, z, h, s.mat(col), bevel=min(0.006, r * 0.4), verts=verts)


def cylinder(s, a, f, r, z0, h, col, rings=0, ring_col=None):
    """An upright round form with `rings` bands round its wall."""
    s.part = ("cyl", a, f, z0)
    ob = s.cyl(a, f, r, z0, h, s.mat(col), bevel=min(0.02, r * 0.15))
    rc = s.mat(ring_col or sh(col, 0.66))
    for k in range(rings):
        z = z0 + h * (k + 1) / (rings + 1)
        s.cyl(a, f, r * 1.025, z - 0.008, 0.016, rc, bevel=0.004)
    s.part = None
    return ob


def bore(s, ob, a, f, r, top, depth, col=(30, 28, 26)):
    """A dark bore down into an upright cylinder: a flue, a stack, a bucket."""
    import bpy
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=depth + 0.1, location=(a, f, top - depth + (depth + 0.1) / 2))
    cut = bpy.context.object
    from mathutils import Matrix
    cut.data.transform(s.view @ cut.matrix_world)
    cut.matrix_world = Matrix.Identity(4)
    cut.hide_render = True
    cut["cutter"] = True
    mod = ob.modifiers.new("bore", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cut
    mod.solver = "EXACT"
    s.cyl(a, f, r * 1.01, top - depth, 0.01, s.mat(col), bevel=0)


def drum(s, a0, f0, a1, f1, z0, h, col, axis="f", ribs=0):
    """A tank lying along `axis` on z0, h tall, as wide as the footprint across it."""
    import bpy
    s.part = ("drum", a0, f0)
    L = (f1 - f0) if axis == "f" else (a1 - a0)
    across = (a1 - a0) if axis == "f" else (f1 - f0)
    cz = z0 + h / 2
    out = []

    def one(l0, l1, scale, c):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=l1 - l0)
        ob = bpy.context.object
        ob.scale = (across * scale, h * scale, 1)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if axis == "f":
            ob.rotation_euler = (math.radians(90), 0, 0)
            ob.location = ((a0 + a1) / 2, (l0 + l1) / 2, cz)
            # rotating (x, y, z) by 90 about x: y -> z, so the cross-section's height is right.
        else:
            ob.rotation_euler = (math.radians(90), 0, math.radians(90))
            ob.location = ((l0 + l1) / 2, (f0 + f1) / 2, cz)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=False)
        return s._place(ob, s.mat(c), min(0.03, h * 0.1))

    lo, hi = (f0, f1) if axis == "f" else (a0, a1)
    out.append(one(lo, hi, 1.0, col))
    for k in range(1, ribs + 1):
        t = lo + (hi - lo) * k / (ribs + 1)
        one(t - 0.012, t + 0.012, 1.04, sh(col, 0.78))
    s.part = None
    return out[0]


def pipe(s, a0, f0, a1, f1, z, width, col, flanges=True):
    """A straight pipe run resting on z, `width` across, with flanges at both ends."""
    r = width / 2
    s.part = ("pipe", a0, f0, a1, f1)
    s.pipe(a0, f0, a1, f1, z + r, r, s.mat(col))
    if flanges:
        fc = s.mat(sh(col, 0.8))
        for (a, f) in ((a0, f0), (a1, f1)):
            if a0 == a1:
                s.drum(f - 0.015, f + 0.015, a, z + r, r * 1.35, fc, along="f", bevel=0.005)
            else:
                s.drum(a - 0.015, a + 0.015, f, z + r, r * 1.35, fc, along="a", bevel=0.005)
    s.part = None


def cable(s, a0, f0, z0, a1, f1, z1, sag, width, col):
    """A cable between two points, hanging down in the middle."""
    pts = []
    for k in range(7):
        t = k / 6
        z = z0 + (z1 - z0) * t - min(sag / 0.55, max(0.0, min(z0, z1) - 0.08)) * 4 * t * (1 - t)
        pts.append((a0 + (a1 - a0) * t, f0 + (f1 - f0) * t, max(z, 0.08)))
    s.cable(pts, width / 2, s.mat(col))


def scrapes(s, rnd, a0, f0, a1, f1, z, col, n=3):
    """Bare metal where the paint has worn: short bright marks, flush."""
    for _ in range(n):
        a = rnd.uniform(a0, a1)
        f = rnd.uniform(f0, f1)
        L = rnd.uniform(0.03, 0.07)
        s.box(a - 0.006, f, a + 0.006, f + L, z, z + 0.002, s.mat(sh(col, 1.4)), bevel=0)


def streaks(s, rnd, a0, f0, a1, f1, z, col, n=4):
    for _ in range(n):
        a = rnd.uniform(a0, a1)
        f = rnd.uniform(f0, f1)
        s.box(a - 0.006, f, a + 0.006, f + 0.06, z, z + 0.001, s.mat(sh(col, 0.84)), bevel=0)


# ------------------------------------------------------------------ parts
def intake(s, width, depth=0.34, body=STEEL):
    """The single intake port, centred on the front edge: a dark throat sunk between input-green
    rails, an in-pointing chevron; its top at z 0.19 (draw_sprites.INTAKE_Z + INTAKE_H).
    verify_art.py finds the green on the facing edge in all four views."""
    from stb3d import INTAKE_GREEN
    W = s.W
    a0, a1 = W / 2 - width / 2, W / 2 + width / 2
    green = s.mat(INTAKE_GREEN, emit=True)
    frame = s.box(a0, 0.02, a1, depth, 0.07, 0.19, s.mat(sh(body, 0.95)), bevel=0.02)
    s.cut([frame], a0 + 0.035, 0.055, a1 - 0.035, depth - 0.035, 0.13, 0.3)
    s.box(a0 + 0.035, 0.055, a1 - 0.035, depth - 0.035, 0.12, 0.131, s.mat((40, 40, 40)), bevel=0)
    # Flat rails just under the lip: a tall rail would show its inner wall in one side view and
    # not the other, and pull the green off-centre for verify_art.
    s.box(a0 + 0.035, 0.055, a0 + 0.065, depth - 0.035, 0.18, 0.19, green, bevel=0)
    s.box(a1 - 0.065, 0.055, a1 - 0.035, depth - 0.035, 0.18, 0.19, green, bevel=0)
    s.chevron(W / 2, 0.09, depth - 0.07, min(width, depth) * 0.25, 0.19, green)


def platform(s, col, chamfer, panels=1.0):
    """The skid as an industrial platform: a base frame, a plated deck inset on it with its
    panel joints cut in, and bolt heads round the edge where the 2D art put its bolt pads."""
    W, D = s.W, s.D
    slab(s, 0.05, 0.05, W - 0.05, D - 0.05, 0, 0.045, sh(col, 0.82), radius=0.02, chamfer=chamfer)
    deck = slab(s, 0.09, 0.09, W - 0.09, D - 0.09, 0.03, 0.04, col, radius=0.012,
                chamfer=max(0.0, chamfer - 0.03), rough=0.9)
    k = panels
    while k < W - 0.3:
        groove(s, [deck], k - 0.006, 0.1, k + 0.006, D - 0.1, 0.07)
        k += panels
    k = panels
    while k < D - 0.3:
        groove(s, [deck], 0.1, k - 0.006, W - 0.1, k + 0.006, 0.07)
        k += panels
    pads = []
    for t in (0.2, 0.4, 0.6, 0.8):
        pads += [(0.14, 0.05 + (D - 0.1) * t), (W - 0.14, 0.05 + (D - 0.1) * t), (0.05 + (W - 0.1) * t, D - 0.14)]
    dots(s, pads, 0.07, 0.022, sh(col, 1.25), h=0.014, verts=6)
    return deck


def patchwork(s, plates, chamfer=0.2):
    """A deck of mismatched scrap plates instead of one clean skid: a dark base, then plates of
    different tones over it, a weld bead down one edge of each, bolts in their corners."""
    W, D = s.W, s.D
    slab(s, 0.05, 0.05, W - 0.05, D - 0.05, 0, 0.07, sh(DECK, 0.7), radius=0.015, chamfer=chamfer)
    tones = [sh(DECK, 1.28), sh(RUST, 0.72), sh(OLIVE, 0.92), sh(STEEL, 1.02), sh(RUST, 0.56)]
    for i, (a0, f0, a1, f1) in enumerate(plates):
        col = tones[i % len(tones)]
        slab(s, a0, f0, a1, f1, 0.066, 0.018, col, radius=0.008, rough=0.95)
        n = max(3, int((f1 - f0) / 0.08))
        dots(s, [(a0 + 0.02, f0 + 0.03 + (f1 - f0 - 0.06) * k / (n - 1)) for k in range(n)], 0.084, 0.01,
             sh(col, 1.3), h=0.006, verts=8)
        dots(s, [(a, f) for a in (a0 + 0.05, a1 - 0.05) for f in (f0 + 0.05, f1 - 0.05)], 0.084, 0.013,
             sh(col, 1.35), h=0.01, verts=6)


def fire_window(s, targets, a0, f0, a1, f1, z, bars, depth=0.12):
    """The fire window: a pit cut down into the firebox top at height z, a bed of burning coals
    in its bottom that lights the pit and the grate bars across it, a heavy frame round it, and
    the glow bleeding out over the plates round it as the 2D art's did. Bars run front to back
    across a, as the 2D art's did. The defs' glow point sits on it."""
    from stb3d import FIRE_DEEP
    m = 0.035
    i0, j0, i1, j1 = a0 + m, f0 + m, a1 - m, f1 - m
    s.cut(targets, i0, j0, i1, j1, z - depth, z + 0.2)
    s.cut(targets, a0, f0, a1, f1, z, z + 0.3)      # one plate stands proud: grind it down here
    fr = s.mat((70, 64, 60))
    s.part = ("fireframe", a0, f0)
    for (b0, c0, b1, c1) in ((a0, f0, a1, j0), (a0, j1, a1, f1), (a0, j0, i0, j1), (i1, j0, a1, j1)):
        s.box(b0, c0, b1, c1, z, z + 0.022, fr, bevel=0.006)
    s.part = None
    # Firebrick lining the pit.
    lin = s.mat((96, 62, 46), rough=1.0)
    s.part = ("firebrick", a0, f0)
    for (b0, c0, b1, c1) in ((i0, j0, i1, j0 + 0.012), (i0, j1 - 0.012, i1, j1), (i0, j0, i0 + 0.012, j1),
                             (i1 - 0.012, j0, i1, j1)):
        s.box(b0, c0, b1, c1, z - depth, z - 0.002, lin, bevel=0)
    s.part = None
    s.glow = (FIRE_DEEP, 0.09, 1.1)
    s.box(i0, j0, i1, j1, z - depth, z - depth + 0.03, s.fire_mat(), bevel=0)
    s.glow = None
    gm = s.mat(GRATE, rough=0.9)
    s.part = ("grate", a0, f0)
    for k in range(1, bars):
        a = i0 + (i1 - i0) * k / bars
        s.box(a - 0.014, j0 - 0.01, a + 0.014, j1 + 0.01, z - 0.04, z + 0.004, gm, bevel=0.004)
    s.part = None
    # The coals light their own pit and grate, and warm the frame.
    s.light((a0 + a1) / 2, (f0 + f1) / 2, z - depth * 0.45, (255, 150, 70), 1.2 * (a1 - a0) * (f1 - f0) / 0.2, radius=0.08)
    s.light((a0 + a1) / 2, (f0 + f1) / 2, z + 0.12, (255, 140, 60), 0.5 * (a1 - a0) * (f1 - f0) / 0.2, radius=0.15)


def status_panel(s, a0, f0, a1, f1, z):
    """A dark screen in a grey bezel with a teal trace on it, faintly lighting its frame."""
    from stb3d import Scene  # noqa: F401
    bez = slab(s, a0, f0, a1, f1, z, 0.03, (70, 74, 78), radius=0.012)
    m = 0.025
    s.cut([bez], a0 + m, f0 + m, a1 - m, f1 - m, z + 0.02, z + 0.1)
    s.box(a0 + m, f0 + m, a1 - m, f1 - m, z + 0.015, z + 0.021, s.mat((30, 40, 42), emit=True), bevel=0)
    s.glow = (TEAL, 0.03, 0.6)
    pts = []
    for k in range(11):
        t = 0.15 + 0.07 * k
        pts.append((a0 + (a1 - a0) * t, f0 + (f1 - f0) * (0.5 + 0.25 * math.sin(t * 9)), z + 0.024))
    s.cable(pts, 0.006, s.mat(TEAL, emit=True))
    s.glow = None


def lamp(s, a, f, z):
    s.glow = (LAMP, 0.04, 0.9)
    s.sphere(a, f, z + 0.015, 0.028, s.mat(LAMP, emit=True))
    s.glow = None


def chamber_cap(s, a, f, r, z, body, bolts):
    """The sealed chamber's lid: a teal seal ring, a bolt circle, a boss in the middle."""
    s.torus(a, f, z + 0.006, r * 0.8, 0.014, s.mat(TEAL))
    dots(s, [(a + math.cos(k * 2 * math.pi / bolts) * r * 0.9, f + math.sin(k * 2 * math.pi / bolts) * r * 0.9)
             for k in range(bolts)], z, max(0.016, r * 0.045), sh(body, 1.22), h=0.016, verts=6)
    s.cyl(a, f, r * 0.25, z, 0.03, s.mat(sh(body, 0.82)), bevel=0.01)


def canister(s, a, f, r, z0, h):
    cylinder(s, a, f, r, z0, h, (176, 180, 184), rings=1)
    s.cyl(a, f, r * 0.55, z0 + h, 0.02, s.mat((150, 154, 158)), bevel=0.006)


def stack(s, a, f, r, z0, h, col, rings=2):
    ob = cylinder(s, a, f, r, z0, h, col, rings=rings)
    s.torus(a, f, z0 + h - 0.01, r * 0.98, 0.022, s.mat(sh(col, 1.08)))
    bore(s, ob, a, f, r * 0.6, z0 + h + 0.005, h * 0.6, (36, 36, 38))
    return ob


def flue(s, a, f, r, z0, h, col, rings):
    """A sooty flue: banded wall, a soot-black throat."""
    ob = cylinder(s, a, f, r, z0, h, col, rings=rings)
    s.torus(a, f, z0 + h, r * 0.82, r * 0.16, s.mat((44, 42, 40)))
    bore(s, ob, a, f, r * 0.66, z0 + h + 0.005, h * 0.7, (22, 20, 18))
    return ob


def vents(s, targets, a0, f0, a1, f1, z, n=6):
    """Louvre slots cut into a housing top, across a."""
    w = (a1 - a0) / n
    for k in range(n):
        a = a0 + w * (k + 0.5)
        groove(s, targets, a - 0.013, f0, a + 0.013, f1, z, depth=0.03)


def chock(s, a0, f0, a1, f1):
    """A timber block shimming something up, grain along it."""
    slab(s, a0, f0, a1, f1, 0.07, 0.09, WOOD, radius=0.01, rough=1.0)
    along_a = (a1 - a0) > (f1 - f0)
    for t in (0.35, 0.68):
        if along_a:
            f = f0 + (f1 - f0) * t
            line(s, a0 + 0.02, f, a1 - 0.02, f, 0.16, 0.006, sh(WOOD, 0.74), h=0.002)
        else:
            a = a0 + (a1 - a0) * t
            line(s, a, f0 + 0.02, a, f1 - 0.02, 0.16, 0.006, sh(WOOD, 0.74), h=0.002)


def finned(s, a0, f0, a1, f1, z0, h, col, n, radius=0.1):
    """A finned housing: a rounded block with n cooling slots cut across its top, across a."""
    ob = slab(s, a0, f0, a1, f1, z0, h, col, radius=radius)
    for k in range(1, n):
        a = a0 + (a1 - a0) * k / n
        groove(s, [ob], a - 0.01, f0 - 0.05, a + 0.01, f1 + 0.05, z0 + h, depth=0.025)
    return ob


def jbox(s, a0, f0, a1, f1, z0, h, col, lines=3):
    """A junction box: a plain block with its lid's ribs across it."""
    ob = slab(s, a0, f0, a1, f1, z0, h, col, radius=0.02)
    for k in range(lines):
        f = f0 + (f1 - f0) * (0.3 + 0.2 * k)
        line(s, a0 + 0.03, f, a1 - 0.03, f, z0 + h, 0.012, sh(col, 0.78), h=0.004)
    return ob


def radiator(s, a0, f0, a1, f1, col):
    """A salvaged radiator bolted on the side: a block with a rack of fins."""
    slab(s, a0, f0, a1, f1, 0.07, 0.2, col, radius=0.02)
    for k in range(1, 8):
        f = f0 + (f1 - f0) * k / 8
        s.box(a0 - 0.012, f - 0.012, a1 + 0.012, f + 0.012, 0.09, 0.28, s.mat(sh(col, 0.75)), bevel=0.004)


def tape(s, a, f0, f1, zc, r):
    """A wrap of duct tape round a pipe along f."""
    s.drum(f0, f1, a, zc, r * 1.18, s.mat(TAPE), along="f", bevel=0.004)


def battery(s, a0, f0, a1, f1):
    s.part = ("battery", a0, f0)
    slab(s, a0, f0, a1, f1, 0.07, 0.14, BATTERY, radius=0.015)
    fm = (f0 + f1) / 2
    s.cyl(a0 + (a1 - a0) * 0.22, fm, 0.022, 0.21, 0.025, s.mat((170, 60, 50)), bevel=0.004, verts=12)
    s.cyl(a0 + (a1 - a0) * 0.78, fm, 0.022, 0.21, 0.025, s.mat((150, 146, 138)), bevel=0.004, verts=12)
    s.part = None


def bucket(s, a, f):
    ob = cylinder(s, a, f, 0.09, 0.07, 0.12, (156, 158, 154), rings=1)
    bore(s, ob, a, f, 0.075, 0.19 + 0.005, 0.03, (52, 58, 60))


def gauge(s, a, f, z):
    """A salvaged pressure gauge: a pale dial and a dark needle on a squat body."""
    s.part = ("gauge", a, f)
    s.cyl(a, f, 0.05, z, 0.04, s.mat((150, 144, 132)), bevel=0.008)
    s.cyl(a, f, 0.037, z + 0.04, 0.003, s.mat((214, 208, 190)), bevel=0)
    s.box(a - 0.004, f, a + 0.004, f + 0.03, z + 0.043, z + 0.046, s.mat((50, 46, 42)), bevel=0)
    s.part = None


def nuts(s, pts):
    for a, f in pts:
        s.cyl(a, f, 0.018, 0.07, 0.012, s.mat((150, 146, 138)), bevel=0.003, verts=6)


def loose_patch(s, a0, f0, a1, f1, z):
    s.part = ("patch", a0, f0)
    slab(s, a0, f0, a1, f1, z, 0.02, sh(STEEL, 1.1), radius=0.006)
    dots(s, [(a, f) for a in (a0 + 0.025, a1 - 0.025) for f in (f0 + 0.025, f1 - 0.025)], z + 0.02, 0.012,
         sh(STEEL, 1.3), h=0.006, verts=6)
    s.part = None


def firebox(s, rnd, plates, FB0, FB1, z0, tops, beads, hole):
    """Mismatched plates side by side, welded: weld beads down each seam, scrapes and streaks -
    none of them where the fire window (`hole`: a0, f0, a1, f1) will be cut."""
    h0, g0, h1, g1 = hole

    def clear(a, f, pad=0.02):
        return not (h0 - pad <= a <= h1 + pad and g0 - pad <= f <= g1 + pad)
    obs = []
    real_box = s.box

    def box(a0, f0, a1, f1, *k, **kw):
        if clear(a0, f0) and clear(a1, f1, 0.0) and clear(a0, f1, 0.0) and clear(a1, f0, 0.0):
            return real_box(a0, f0, a1, f1, *k, **kw)
    s.box = box
    for i, (a0, a1, col) in enumerate(plates):
        top = z0 + tops[i]
        obs.append(slab(s, a0, FB0, a1, FB1, z0, tops[i], col, radius=0.02, rough=0.9))
        if i < len(plates) - 1:
            dots(s, [(a1, f) for f in (FB0 + 0.03 + (FB1 - FB0 - 0.06) * k / beads for k in range(beads + 1))
                     if clear(a1, f)],
                 min(top, z0 + tops[i + 1]), 0.012, sh(col, 1.25), h=0.008, verts=8)
        scrapes(s, rnd, a0 + 0.05, FB0 + 0.05, a1 - 0.05, FB1 - 0.2, top, col, n=2)
        streaks(s, rnd, a0 + 0.06, FB0 + 0.1, a1 - 0.06, FB1 - 0.1, top, col, n=3)
    s.box = real_box
    return obs


# ------------------------------------------------------------------ cobbled trash gasifier (2x2)
def cobbled_stove(s):
    """Salvage: three mismatched plates welded into a firebox with the fire window on top (glow
    at a 1.04, f 0.8, z 0.43), a scavenged finned generator on timber chocks, the flue stack
    (smoke at a 0.62, f 1.62, z 0.69), pipes up the left, a junction box, a car battery, tape and a
    drip bucket. Loose: cables, a patch on one bolt, a pipe end on a clamp, gauges, nuts."""
    rnd = random.Random(11)
    patchwork(s, [(0.1, 0.1, 0.56, 0.62), (1.44, 0.12, 1.9, 0.5), (0.12, 1.1, 0.7, 1.9),
                  (1.3, 1.24, 1.9, 1.9), (0.8, 1.35, 1.2, 1.9)])
    intake(s, 0.62)
    FB0, FB1 = 0.5, 1.3
    fb = firebox(s, rnd, [(0.36, 0.72, RUST), (0.72, 1.08, STEEL), (1.08, 1.46, OLIVE)], FB0, FB1, 0.07,
                 (0.34, 0.34, 0.34), 9, (0.78, 0.62, 1.3, 0.98))
    fire_window(s, fb, 0.78, 0.62, 1.3, 0.98, 0.41, bars=5)
    flue(s, 0.62, 1.62, 0.24, 0.07, 0.62, sh(STEEL, 1.02), rings=3)
    chock(s, 1.1, 1.4, 1.22, 1.9)
    chock(s, 1.7, 1.4, 1.82, 1.9)
    finned(s, 1.06, 1.42, 1.86, 1.86, 0.11, 0.3, sh(OLIVE, 1.05), 7)
    slab(s, 1.18, 1.3, 1.36, 1.42, 0.14, 0.14, sh(STEEL, 0.9), radius=0.02)
    jbox(s, 1.56, 0.56, 1.88, 1.16, 0.07, 0.2, sh(STEEL, 0.92))
    pipe(s, 0.14, 0.44, 0.14, 1.84, 0.07, 0.085, (104, 116, 120))
    pipe(s, 0.26, 0.5, 0.26, 1.3, 0.07, 0.065, sh(RUST, 1.05))
    tape(s, 0.14, 1.02, 1.1, 0.07 + 0.0425, 0.0425)
    tape(s, 0.26, 0.86, 0.92, 0.07 + 0.0325, 0.0325)
    battery(s, 1.5, 0.14, 1.86, 0.4)
    cable(s, 1.62, 0.4, 0.2, 1.66, 0.58, 0.27, 0.04, 0.035, (70, 70, 72))
    bucket(s, 0.2, 1.86)
    s.layer = "LooseA"
    cable(s, 1.72, 1.12, 0.27, 1.44, 1.48, 0.41, 0.14, 0.04, (66, 64, 62))
    cable(s, 1.84, 1.12, 0.27, 1.84, 1.5, 0.3, 0.1, 0.03, sh(RUST, 0.9))
    pipe(s, 0.26, 1.34, 0.26, 1.62, 0.09, 0.065, sh(RUST, 1.0))
    loose_patch(s, 0.42, 0.98, 0.64, 1.2, 0.41)
    s.layer = "LooseB"
    gauge(s, 1.4, 0.56, 0.41)
    gauge(s, 0.48, 0.58, 0.41)
    cable(s, 1.78, 0.4, 0.2, 1.46, 0.64, 0.41, 0.08, 0.03, (80, 76, 72))
    nuts(s, [(0.9, 1.9), (1.0, 1.84), (0.34, 1.62), (1.5, 1.22)])
    s.layer = None


# ------------------------------------------------------------------ trash gasifier (2x2)
def gasifier(s):
    """The same job done properly on a plated skid: one housing with louvres cut in it, a status
    panel and pilot lamp, the sealed chamber on top with its teal seal and bolt circle, three
    filter canisters, the exhaust stack at the back left (steam and smoke at a 0.36, f 1.7,
    z 0.57) and two straight manifolds along the back."""
    body = BODY
    platform(s, sh(body, 0.62), chamfer=0.26)
    intake(s, 0.62, body=body)
    hs = slab(s, 0.16, 0.44, 1.84, 1.5, 0.07, 0.32, body, radius=0.06, chamfer=0.1)
    vents(s, [hs], 1.3, 0.5, 1.76, 0.72, 0.39)
    status_panel(s, 1.28, 0.8, 1.74, 1.08, 0.39)
    lamp(s, 1.51, 1.26, 0.39)
    cylinder(s, 0.72, 1.0, 0.38, 0.39, 0.14, sh(body, 1.05), rings=1)
    chamber_cap(s, 0.72, 1.0, 0.38, 0.53, body, 10)
    for a in (1.12, 1.4, 1.68):
        canister(s, a, 1.34, 0.12, 0.39, 0.2)
    stack(s, 0.36, 1.7, 0.15, 0.07, 0.5, body)
    pipe(s, 0.6, 1.66, 1.86, 1.66, 0.07, 0.09, (150, 156, 164))
    pipe(s, 0.6, 1.82, 1.86, 1.82, 0.07, 0.07, sh(TEAL, 0.9))


# ------------------------------------------------------------------ large cobbled stove (3x4)
def large_cobbled_stove(s):
    """3x4, the cobbled stove grown by accretion: four mismatched plates welded into one long
    firebox under a wide fire window (glow at a 1.5, f 1.0, z 0.49), a scrapped boiler drum lying
    behind it on chocks, two flues that don't match (smoke from the tall one, a 1.6, f 2.4,
    z 0.94), a gutted finned generator, a radiator on the flank, battery, tape, drip buckets."""
    rnd = random.Random(31)
    patchwork(s, [(0.1, 0.1, 0.9, 0.5), (2.1, 0.12, 2.9, 0.62), (0.12, 1.9, 0.9, 3.0),
                  (2.2, 2.0, 2.9, 3.1), (1.0, 3.2, 2.0, 3.9), (0.2, 3.3, 0.8, 3.9)])
    intake(s, 0.9)
    FB0, FB1 = 0.5, 1.75
    fb = firebox(s, rnd, [(0.3, 0.9, RUST), (0.9, 1.45, STEEL), (1.45, 2.1, OLIVE), (2.1, 2.7, sh(RUST, 1.12))],
                 FB0, FB1, 0.07, (0.38, 0.38, 0.42, 0.38), 12, (0.75, 0.8, 2.25, 1.2))
    fire_window(s, fb, 0.75, 0.8, 2.25, 1.2, 0.45, bars=9)
    chock(s, 0.35, 2.05, 1.25, 2.18)
    chock(s, 0.35, 3.1, 1.25, 3.23)
    drum(s, 0.3, 1.9, 1.3, 3.4, 0.14, 0.4, sh(RUST, 1.08), axis="f")
    s.part = ("rivets",)
    for f in (2.1, 2.6, 3.1):
        for a in (0.5, 0.7, 0.9, 1.1):
            zt = 0.14 + 0.2 + 0.2 * math.sqrt(max(0.0, 1 - ((a - 0.8) / 0.5) ** 2))
            s.sphere(a, f, zt - 0.004, 0.014, s.mat(sh(RUST, 1.3)))
    s.part = None
    pipe(s, 0.8, 1.75, 0.8, 1.9, 0.3, 0.1, sh(STEEL, 0.95))
    flue(s, 1.6, 2.4, 0.22, 0.07, 0.87, sh(STEEL, 1.02), rings=4)
    flue(s, 2.45, 2.2, 0.3, 0.07, 0.5, OLIVE, rings=2)
    s.part = ("raincap",)
    for da in (-0.2, 0.2):
        s.cyl(2.45 + da, 2.2, 0.012, 0.57, 0.05, s.mat(sh(STEEL, 0.7)), bevel=0, verts=10)
    s.part = None
    slab(s, 2.2, 2.1, 2.7, 2.3, 0.6, 0.02, sh(RUST, 0.95), radius=0.008)
    chock(s, 1.55, 3.0, 1.7, 3.7)
    chock(s, 2.55, 3.0, 2.7, 3.7)
    finned(s, 1.5, 3.05, 2.8, 3.66, 0.11, 0.3, sh(OLIVE, 1.05), 8)
    pipe(s, 1.3, 3.3, 1.5, 3.3, 0.25, 0.09, HOT)
    pipe(s, 2.15, 3.66, 2.15, 3.92, 0.07, 0.1, HOT)
    radiator(s, 2.72, 0.62, 2.94, 1.62, sh(STEEL, 0.95))
    jbox(s, 1.95, 1.85, 2.3, 2.3, 0.07, 0.22, sh(STEEL, 0.92))
    pipe(s, 0.14, 0.44, 0.14, 3.2, 0.07, 0.085, (104, 116, 120))
    pipe(s, 0.26, 0.5, 0.26, 1.8, 0.07, 0.065, sh(RUST, 1.05))
    tape(s, 0.14, 1.2, 1.28, 0.1125, 0.0425)
    tape(s, 0.14, 2.5, 2.58, 0.1125, 0.0425)
    tape(s, 0.26, 0.9, 0.96, 0.1025, 0.0325)
    battery(s, 2.3, 0.16, 2.8, 0.44)
    cable(s, 2.45, 0.44, 0.2, 2.1, 1.85, 0.29, 0.06, 0.035, (70, 70, 72))
    bucket(s, 0.55, 3.6)
    bucket(s, 2.9, 3.85)
    s.layer = "LooseA"
    cable(s, 2.25, 2.3, 0.29, 2.0, 3.05, 0.41, 0.16, 0.04, (66, 64, 62))
    cable(s, 2.05, 2.3, 0.29, 1.62, 2.62, 0.5, 0.12, 0.03, sh(RUST, 0.9))
    pipe(s, 0.26, 1.84, 0.26, 2.2, 0.09, 0.065, sh(RUST, 1.0))
    loose_patch(s, 0.4, 1.3, 0.72, 1.62, 0.45)
    s.layer = "LooseB"
    gauge(s, 0.55, 0.62, 0.45)
    gauge(s, 2.45, 0.62, 0.45)
    gauge(s, 0.8, 2.0, 0.54)
    cable(s, 2.62, 0.44, 0.2, 2.62, 0.7, 0.45, 0.08, 0.03, (80, 76, 72))
    nuts(s, [(1.2, 3.9), (1.35, 3.84), (0.4, 1.86), (2.6, 1.8), (1.9, 0.44)])
    s.layer = None


# ------------------------------------------------------------------ large gasifier (3x4)
def large_gasifier(s):
    """3x4: one big sealed chamber on the housing, a status panel and lamp, a row of five filter
    canisters, the ribbed heat exchanger across the back (the hot water leaves from it), the
    exhaust stack (steam at a 0.42, f 3.2, z 0.72) and the
    manifolds along the back edge."""
    body = BODY
    platform(s, sh(body, 0.62), chamfer=0.3)
    intake(s, 0.9, body=body)
    hs = slab(s, 0.2, 0.44, 2.8, 2.5, 0.07, 0.34, body, radius=0.06, chamfer=0.12)
    vents(s, [hs], 1.9, 0.55, 2.6, 0.8, 0.41)
    status_panel(s, 1.95, 0.95, 2.6, 1.3, 0.41)
    lamp(s, 2.28, 1.5, 0.41)
    cylinder(s, 1.0, 1.4, 0.56, 0.41, 0.16, sh(body, 1.05), rings=1)
    chamber_cap(s, 1.0, 1.4, 0.56, 0.57, body, 12)
    for a in (0.5, 0.95, 1.4, 1.85, 2.3):
        canister(s, a, 2.22, 0.13, 0.41, 0.22)
    drum(s, 0.9, 2.72, 2.7, 3.5, 0.07, 0.4, (120, 126, 132), axis="a", ribs=7)
    pipe(s, 1.8, 2.5, 1.8, 2.72, 0.2, 0.1, (150, 156, 164))
    stack(s, 0.45, 3.0, 0.2, 0.07, 0.62, body)
    pipe(s, 0.9, 3.72, 2.86, 3.72, 0.07, 0.09, (150, 156, 164))
    pipe(s, 0.9, 3.87, 2.86, 3.87, 0.07, 0.07, sh(TEAL, 0.9))
    pipe(s, 2.2, 3.5, 2.2, 3.66, 0.07, 0.1, HOT)


# ------------------------------------------------------------------ industrial gasifier (3x6)
def industrial_gasifier(s):
    """3x6, plant scale: a walkway grating at the intake, two sealed chambers in series on a long
    housing, two status panels and lamps, a double row of filter canisters, the long ribbed heat
    exchanger with its end cap, twin stacks (steam at a 2.55, f 3.9, z 0.87) and manifolds down
    each side, and a terminal box."""
    body = (136, 139, 142)
    platform(s, sh(body, 0.6), chamfer=0.3)
    gr = slab(s, 0.24, 0.42, 2.76, 0.6, 0.07, 0.015, sh(body, 0.72), radius=0.005)
    for k in range(16):
        a = 0.3 + k * 0.15
        groove(s, [gr], a - 0.03, 0.44, a + 0.03, 0.58, 0.085, depth=0.02)
    intake(s, 1.0, 0.36, body=body)
    hs = slab(s, 0.2, 0.7, 2.8, 3.5, 0.07, 0.36, body, radius=0.06, chamfer=0.12)
    vents(s, [hs], 1.95, 3.0, 2.65, 3.3, 0.43)
    vents(s, [hs], 0.35, 3.0, 1.05, 3.3, 0.43)
    for f in (1.35, 2.45):
        cylinder(s, 1.0, f, 0.5, 0.43, 0.16, sh(body, 1.05), rings=1)
        chamber_cap(s, 1.0, f, 0.5, 0.59, body, 12)
    pipe(s, 1.0, 1.85, 1.0, 1.95, 0.53, 0.12, sh(body, 1.1))
    status_panel(s, 1.95, 0.85, 2.62, 1.2, 0.43)
    status_panel(s, 1.95, 1.3, 2.62, 1.55, 0.43)
    for f in (0.95, 1.12):
        lamp(s, 2.7, f, 0.43)
    for a in (2.0, 2.4):
        for f in (1.9, 2.25, 2.6, 2.95):
            canister(s, a, f, 0.12, 0.43, 0.2)
    drum(s, 0.55, 3.75, 2.05, 5.35, 0.07, 0.46, (120, 126, 132), axis="f", ribs=9)
    drum(s, 0.8, 5.35, 1.8, 5.7, 0.07, 0.32, sh((120, 126, 132), 0.95), axis="f")
    pipe(s, 1.3, 3.5, 1.3, 3.75, 0.24, 0.12, (150, 156, 164))
    pipe(s, 1.3, 5.7, 1.3, 5.92, 0.07, 0.11, HOT)
    stack(s, 2.5, 3.9, 0.2, 0.07, 0.8, body)
    stack(s, 2.5, 4.6, 0.2, 0.07, 0.8, body)
    pipe(s, 0.18, 0.72, 0.18, 5.8, 0.07, 0.08, (150, 156, 164))
    pipe(s, 2.84, 5.0, 2.84, 5.8, 0.07, 0.07, sh(TEAL, 0.9))
    tb = slab(s, 2.2, 5.1, 2.72, 5.7, 0.07, 0.24, sh(body, 0.92), radius=0.02)
    for k in range(4):
        f = 5.1 + 0.6 * (0.25 + 0.17 * k)
        groove(s, [tb], 2.23, f - 0.007, 2.69, f + 0.007, 0.31, depth=0.01)


# name: (function, width, depth, margin, texture path without _rot)
MODELS = {
    "gasifier": (gasifier, 2, 2, 0.5, "Things/Building/Power/STB_TrashbrickGasifier"),
    "cobbled_stove": (cobbled_stove, 2, 2, 0.5, "Things/Building/Power/STB_CobbledPelletStove"),
    "large_cobbled_stove": (large_cobbled_stove, 3, 4, 0.5, "Things/Building/Power/STB_LargeCobbledStove"),
    "large_gasifier": (large_gasifier, 3, 4, 0.5, "Things/Building/Power/STB_LargeGasifier"),
    "industrial_gasifier": (industrial_gasifier, 3, 6, 0.5, "Things/Building/Power/STB_IndustrialGasifier"),
}
