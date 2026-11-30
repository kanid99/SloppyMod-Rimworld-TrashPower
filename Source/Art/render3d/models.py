"""The machines, modelled in their own coordinates (see stb3d.py). One function per building:
build(scene) adds its parts. Styled after core RimWorld and VFE Factory: big chunky masses, few
and large details. Layout rule: a LOW front deck (intake, controls, fire window) and the TALL
masses further back - in the north view the front edge is at the top of the sprite, and anything
tall just behind the intake would lean up over it and hide it.

Effect points in the defs (smoke, steam, glow: a, f, z) sit on the parts named in each docstring.
Loose parts: set s.layer = "LooseA" / "LooseB" while adding them; render.py writes each layer."""
import math

STEEL = (134, 131, 128)
DECK = (90, 88, 86)
RUST = (126, 98, 82)
OLIVE = (112, 116, 102)
TIMBER = (122, 94, 64)
TEAL = (92, 156, 150)
HOT = (190, 98, 68)
FIRE = (232, 110, 40)
BODY = (132, 134, 136)


def sh(c, f):
    return tuple(max(0, min(255, int(round(v * f)))) for v in c)


def intake(s, width, depth=0.34):
    """The single intake port, centred on the front edge: a dark throat between input-green rails
    and an in-pointing chevron, top at z 0.19 (draw_sprites.INTAKE_Z + INTAKE_H). verify_art.py
    finds the green on the facing edge in all four views."""
    from stb3d import INTAKE_GREEN
    W = s.W
    a0, a1 = W / 2 - width / 2, W / 2 + width / 2
    green = s.mat(INTAKE_GREEN, emit=True)
    s.box(a0, 0.0, a1, depth, 0.05, 0.17, s.mat(sh(STEEL, 0.75)), bevel=0.012)
    s.box(a0 + 0.05, 0.03, a1 - 0.05, depth - 0.03, 0.17, 0.175, s.mat((22, 22, 24)))
    s.box(a0 + 0.012, 0.0, a0 + 0.05, depth, 0.17, 0.19, green, bevel=0)
    s.box(a1 - 0.05, 0.0, a1 - 0.012, depth, 0.17, 0.19, green, bevel=0)
    s.chevron(W / 2, 0.06, depth - 0.05, width * 0.22, 0.19, green)


def stack(s, a, f, r, top, col, cap=False):
    """An exhaust stack: a tall cylinder with a lighter rim and a dark bore."""
    s.part = ("stack", a, f)
    s.cyl(a, f, r, 0.07, top - 0.07, s.mat(col))
    s.cyl(a, f, r * 1.08, top - 0.04, 0.05, s.mat(sh(col, 1.12)), bevel=0.01)
    s.cyl(a, f, r * 0.68, top + 0.008, 0.004, s.mat((20, 20, 22)), bevel=0)
    s.part = None
    if cap:
        for da in (-1, 1):
            s.cyl(a + da * r * 0.7, f, 0.015, top, 0.12, s.mat(sh(STEEL, 0.7)), bevel=0, verts=12)
        s.plate(a - r * 1.25, f - r * 1.25, a + r * 1.25, f + r * 1.25, top + 0.12, top + 0.15,
                s.mat(sh(RUST, 0.95)), chamfer=r * 0.4, bevel=0.01)


def chamber(s, a, f, r, top, body, bolts=6):
    """A sealed gasifier chamber: tall drum, teal seal band, domed cap, bolts and a hatch."""
    s.cyl(a, f, r, 0.07, top - 0.07, s.mat(sh(body, 1.04)))
    s.torus(a, f, top - 0.06, r, 0.03, s.mat(TEAL))
    s.part = ("cap", a, f)
    s.dome(a, f, top, r * 0.98, r * 0.24, s.mat(sh(body, 1.1)))
    for k in range(bolts):
        ang = k * 2 * math.pi / bolts + math.pi / bolts
        s.cyl(a + math.cos(ang) * r * 0.82, f + math.sin(ang) * r * 0.82, 0.032, top + 0.02, 0.05,
              s.mat(sh(body, 1.3)), bevel=0.008, verts=16)
    s.cyl(a, f, r * 0.26, top + r * 0.2, 0.05, s.mat(sh(body, 0.8)), bevel=0.012)
    s.part = None


def canister(s, a, f, r, top):
    s.cyl(a, f, r, 0.07, top - 0.07, s.mat((170, 174, 178)))
    s.cyl(a, f, r * 0.62, top, 0.03, s.mat((118, 122, 126)), bevel=0.008)


def status_panel(s, a0, f0, a1, f1, z):
    s.box(a0, f0, a1, f1, z, z + 0.03, s.mat((70, 74, 78)), bevel=0.01)
    s.box(a0 + 0.03, f0 + 0.03, a1 - 0.03, f1 - 0.03, z + 0.03, z + 0.035, s.mat((30, 40, 42)))
    fm = (f0 + f1) / 2
    s.box(a0 + 0.07, fm - 0.015, a1 - 0.07, fm + 0.015, z + 0.035, z + 0.04, s.mat(TEAL, emit=True), bevel=0)


def slats(s, a0, f0, a1, f1, z, n, col):
    w = (a1 - a0) / n
    for k in range(n):
        a = a0 + w * (k + 0.5)
        s.box(a - w * 0.28, f0, a + w * 0.28, f1, z - 0.01, z + 0.02, s.mat(col), bevel=0.006)


def fire_window(s, a0, f0, a1, f1, z):
    """A grated window on the firebox top: dark frame, glowing coals. CompMachineEffects lays its
    flickering glow over it."""
    s.box(a0, f0, a1, f1, z, z + 0.02, s.mat((60, 56, 52)), bevel=0.008)
    s.box(a0 + 0.04, f0 + 0.04, a1 - 0.04, f1 - 0.04, z + 0.02, z + 0.022, s.mat(sh(FIRE, 0.8), emit=True), bevel=0)
    n = max(3, round((a1 - a0) / 0.12))
    for k in range(n):
        a = a0 + 0.04 + (a1 - a0 - 0.08) * (k + 0.5) / n
        s.box(a - 0.012, f0 + 0.03, a + 0.012, f1 - 0.03, z + 0.022, z + 0.04, s.mat((44, 40, 38)), bevel=0)


def chocks(s, pairs, f0, f1):
    for a in pairs:
        s.box(a - 0.06, f0, a + 0.06, f1, 0.05, 0.13, s.mat(TIMBER, rough=1.0), bevel=0.01)


def battery(s, a0, f0, a1, f1):
    s.part = ("battery", a0, f0)
    s.box(a0, f0, a1, f1, 0.07, 0.25, s.mat((52, 54, 56)), bevel=0.015)
    s.cyl(a0 + 0.08, (f0 + f1) / 2, 0.03, 0.25, 0.04, s.mat((170, 60, 50)), bevel=0, verts=12)
    s.cyl(a1 - 0.08, (f0 + f1) / 2, 0.03, 0.25, 0.04, s.mat((40, 40, 40)), bevel=0, verts=12)
    s.part = None


def bucket(s, a, f):
    s.part = ("bucket", a, f)
    s.cyl(a, f, 0.12, 0.07, 0.18, s.mat((150, 154, 156)), bevel=0.01)
    s.cyl(a, f, 0.1, 0.24, 0.004, s.mat((40, 52, 60)), bevel=0)
    s.part = None


def tape(s, a, f0, f1, z, r):
    s.drum(f0, f1, a, z, r * 1.25, s.mat((200, 196, 180)), along="f", bevel=0)


def gauge(s, a, f, z):
    """A salvaged gauge on a wobbly stalk: a pale dial and a dark needle."""
    s.part = ("gauge", a, f)
    s.cyl(a, f, 0.012, z, 0.1, s.mat(sh(STEEL, 0.8)), bevel=0, verts=10)
    s.cyl(a, f, 0.06, z + 0.1, 0.03, s.mat(sh(STEEL, 0.9)), bevel=0.006)
    s.cyl(a, f, 0.045, z + 0.13, 0.004, s.mat((222, 216, 200)), bevel=0)
    s.box(a - 0.005, f, a + 0.005, f + 0.04, z + 0.134, z + 0.138, s.mat((30, 30, 30)), bevel=0)
    s.part = None


def nuts(s, pts):
    for a, f in pts:
        s.cyl(a, f, 0.035, 0.07, 0.02, s.mat(sh(STEEL, 1.1)), bevel=0.004, verts=6)


def patchwork(s, plates):
    """A skid of mismatched scrap plates at slightly different heights."""
    for (a0, f0, a1, f1, col, z) in plates:
        s.plate(a0, f0, a1, f1, 0.0, z, s.mat(col, rough=0.9), chamfer=0.05, bevel=0.012)


def skid(s, w, d, col, chamfer=0.22):
    s.plate(0.04, 0.04, w - 0.04, d - 0.04, 0.0, 0.07, s.mat(col), chamfer=chamfer, bevel=0.025)


# ------------------------------------------------------------------ 2x2
def gasifier(s):
    """2x2 trash gasifier. A low control deck at the front (status panel, vents, pilot lamp) and,
    behind it, the tall sealed chamber, two filter canisters and the exhaust stack at the back
    left - steam and smoke rise from its top (a 0.26, f 1.8, z 0.86)."""
    skid(s, 2, 2, sh(BODY, 0.62))
    intake(s, 0.62)
    s.plate(0.14, 0.4, 1.86, 0.98, 0.07, 0.34, s.mat(BODY), chamfer=0.06, bevel=0.04)
    status_panel(s, 1.22, 0.5, 1.76, 0.86, 0.34)
    s.sphere(1.49, 0.93, 0.36, 0.035, s.mat((120, 214, 170), emit=True))
    slats(s, 0.24, 0.55, 0.62, 0.85, 0.34, 4, sh(BODY, 0.7))
    chamber(s, 0.84, 1.38, 0.5, 0.66, BODY)
    canister(s, 1.62, 1.18, 0.17, 0.62)
    canister(s, 1.62, 1.6, 0.17, 0.62)
    s.pipe(1.62, 1.35, 1.62, 1.45, 0.42, 0.05, s.mat(TEAL))
    stack(s, 0.26, 1.8, 0.13, 0.86, BODY)


def cobbled_stove(s):
    """2x2 cobbled trash gasifier, salvage-built: three mismatched plates welded into a firebox
    with a fire window on top (glow at a 1.04, f 0.8, z 0.43), the flue stack (smoke at a 0.62,
    f 1.62, z 0.69), a generator drum lying on timber chocks, a junction box, a car battery,
    taped pipes and a drip bucket. Loose: cables, a pipe end on one clamp, gauges, nuts."""
    patchwork(s, [(0.06, 0.06, 1.0, 0.92, sh(RUST, 0.62), 0.07), (0.92, 0.1, 1.94, 1.0, sh(STEEL, 0.55), 0.06),
                  (0.08, 0.88, 1.02, 1.94, sh(OLIVE, 0.6), 0.075), (0.98, 0.94, 1.94, 1.94, DECK, 0.065)])
    intake(s, 0.62)
    for (a0, a1, top, col) in ((0.3, 0.74, 0.40, sh(RUST, 0.95)), (0.74, 1.2, 0.43, sh(STEEL, 0.88)),
                               (1.2, 1.48, 0.39, sh(OLIVE, 0.95))):
        s.box(a0, 0.45, a1, 1.15, 0.07, top, s.mat(col, rough=0.9), bevel=0.015)
    fire_window(s, 0.8, 0.62, 1.28, 0.98, 0.43)
    stack(s, 0.62, 1.62, 0.2, 0.69, sh(STEEL, 1.0))
    chocks(s, (1.15, 1.75), 1.42, 1.86)
    s.drum(1.06, 1.86, 1.64, 0.33, 0.22, s.mat(OLIVE, rough=0.9))
    s.box(1.18, 1.3, 1.36, 1.44, 0.14, 0.3, s.mat(sh(STEEL, 0.9)), bevel=0.01)
    s.box(1.56, 0.56, 1.88, 1.16, 0.07, 0.27, s.mat(sh(STEEL, 0.92)), bevel=0.015)
    s.pipe(0.14, 0.44, 0.14, 1.84, 0.12, 0.05, s.mat((104, 116, 120)))
    s.pipe(0.26, 0.5, 0.26, 1.3, 0.11, 0.04, s.mat(sh(RUST, 1.05)))
    tape(s, 0.14, 1.02, 1.1, 0.12, 0.05)
    tape(s, 0.26, 0.86, 0.92, 0.11, 0.04)
    battery(s, 1.5, 0.14, 1.86, 0.4)
    bucket(s, 0.22, 1.82)
    s.layer = "LooseA"
    s.cable([(1.72, 1.12, 0.27), (1.74, 1.3, 0.12), (1.66, 1.46, 0.3)], 0.018, s.mat((40, 40, 40)))
    s.pipe(0.14, 1.84, 0.14, 1.98, 0.1, 0.05, s.mat((104, 116, 120)))
    s.layer = "LooseB"
    gauge(s, 1.4, 0.56, 0.41)
    gauge(s, 0.48, 0.58, 0.40)
    s.cable([(1.62, 0.3, 0.25), (1.6, 0.48, 0.1), (1.64, 0.62, 0.22)], 0.016, s.mat((150, 40, 36)))
    nuts(s, [(0.92, 1.3), (1.04, 1.24), (0.2, 0.3), (1.7, 0.08)])
    s.layer = None


# ------------------------------------------------------------------ 3x4
def large_cobbled_stove(s):
    """3x4, the cobbled stove grown by accretion: four mismatched plates welded into one long
    firebox under a wide fire window (glow at a 1.5, f 1.0, z 0.49), a scrapped boiler drum lying
    behind it on chocks, two flues that don't match (smoke from the tall one, a 1.6, f 2.4,
    z 0.94), a finned generator housing, a radiator on the flank, battery, tape, drip buckets."""
    patchwork(s, [(0.06, 0.06, 1.5, 0.6, sh(RUST, 0.62), 0.07), (1.4, 0.08, 2.94, 0.7, sh(STEEL, 0.55), 0.06),
                  (0.08, 0.55, 1.6, 2.0, sh(OLIVE, 0.6), 0.075), (1.5, 0.62, 2.94, 2.1, DECK, 0.065),
                  (0.06, 1.95, 1.5, 3.94, sh(STEEL, 0.5), 0.07), (1.42, 2.0, 2.94, 3.94, sh(RUST, 0.58), 0.06)])
    intake(s, 0.9)
    for (a0, a1, top, col) in ((0.35, 0.95, 0.44, sh(RUST, 0.95)), (0.95, 1.55, 0.47, sh(STEEL, 0.88)),
                               (1.55, 2.15, 0.45, sh(OLIVE, 0.95)), (2.15, 2.65, 0.42, sh(RUST, 0.8))):
        s.box(a0, 0.5, a1, 1.6, 0.07, top, s.mat(col, rough=0.9), bevel=0.015)
    fire_window(s, 0.75, 0.8, 2.25, 1.2, 0.47)
    s.pipe(0.8, 1.6, 0.8, 2.02, 0.3, 0.1, s.mat(sh(STEEL, 0.95)))
    chocks(s, (0.5, 1.1), 2.0, 3.3)
    s.drum(2.0, 3.3, 0.8, 0.5, 0.42, s.mat(sh(STEEL, 1.02), rough=0.9), along="f")
    stack(s, 1.6, 2.4, 0.22, 0.94, sh(STEEL, 1.02))
    stack(s, 2.45, 2.2, 0.3, 0.57, OLIVE, cap=True)
    chocks(s, (1.62, 2.62), 3.0, 3.7)
    s.box(1.5, 3.05, 2.8, 3.66, 0.11, 0.42, s.mat(sh(OLIVE, 1.05), rough=0.9), bevel=0.04)
    slats(s, 1.6, 3.15, 2.7, 3.56, 0.42, 7, sh(OLIVE, 0.75))
    s.pipe(1.25, 3.3, 1.5, 3.3, 0.25, 0.09, s.mat(HOT))
    s.pipe(2.15, 3.66, 2.15, 3.94, 0.13, 0.1, s.mat(HOT))
    s.box(2.72, 0.62, 2.94, 1.62, 0.07, 0.38, s.mat(sh(STEEL, 0.95)), bevel=0.01)
    for k in range(8):
        f = 0.68 + k * 0.12
        s.box(2.7, f, 2.96, f + 0.05, 0.1, 0.36, s.mat(sh(STEEL, 0.8)), bevel=0)
    s.box(1.95, 1.85, 2.3, 2.3, 0.07, 0.29, s.mat(sh(STEEL, 0.92)), bevel=0.015)
    s.pipe(0.14, 0.44, 0.14, 3.2, 0.12, 0.05, s.mat((104, 116, 120)))
    s.pipe(0.26, 0.5, 0.26, 1.8, 0.11, 0.04, s.mat(sh(RUST, 1.05)))
    tape(s, 0.14, 1.2, 1.28, 0.12, 0.05)
    tape(s, 0.14, 2.5, 2.58, 0.12, 0.05)
    battery(s, 2.3, 0.16, 2.8, 0.44)
    bucket(s, 0.55, 3.62)
    bucket(s, 2.86, 3.84)
    s.layer = "LooseA"
    s.cable([(2.12, 2.3, 0.29), (1.7, 2.6, 0.1), (1.22, 2.7, 0.5)], 0.02, s.mat((40, 40, 40)))
    s.pipe(0.14, 3.2, 0.14, 3.4, 0.1, 0.05, s.mat((104, 116, 120)))
    s.box(2.2, 1.62, 2.5, 1.82, 0.07, 0.1, s.mat(sh(RUST, 0.9)), bevel=0.01)
    s.layer = "LooseB"
    gauge(s, 0.55, 0.62, 0.44)
    gauge(s, 2.45, 0.62, 0.42)
    gauge(s, 0.8, 2.0, 0.54)
    s.cable([(2.45, 0.3, 0.25), (2.4, 0.5, 0.1), (2.3, 0.62, 0.3)], 0.016, s.mat((150, 40, 36)))
    nuts(s, [(1.2, 1.75), (1.35, 1.7), (0.3, 0.3), (2.6, 0.1), (1.0, 3.8)])
    s.layer = None


def large_gasifier(s):
    """3x4 large trash gasifier: a low control deck, then one big sealed chamber, a column of
    three filter canisters, a heat exchanger drum across the back (the hot water leaves from it)
    and the exhaust stack - steam rises from its top (a 0.42, f 3.2, z 1.05)."""
    skid(s, 3, 4, sh(BODY, 0.62), chamfer=0.3)
    intake(s, 0.9)
    s.plate(0.18, 0.42, 2.82, 1.18, 0.07, 0.36, s.mat(BODY), chamfer=0.08, bevel=0.04)
    status_panel(s, 1.95, 0.55, 2.62, 0.95, 0.36)
    slats(s, 0.3, 0.6, 0.95, 0.98, 0.36, 5, sh(BODY, 0.7))
    s.sphere(2.28, 1.04, 0.38, 0.04, s.mat((120, 214, 170), emit=True))
    chamber(s, 1.15, 1.95, 0.66, 0.74, BODY, bolts=8)
    for f in (1.45, 1.9, 2.35):
        canister(s, 2.4, f, 0.18, 0.66)
    s.pipe(2.4, 2.55, 2.4, 2.75, 0.4, 0.06, s.mat(TEAL))
    s.drum(0.9, 2.65, 3.15, 0.42, 0.34, s.mat(sh(BODY, 0.95)))
    s.pipe(2.2, 3.49, 2.2, 3.8, 0.13, 0.08, s.mat(HOT))
    s.pipe(0.9, 3.8, 2.86, 3.8, 0.12, 0.05, s.mat(TEAL))
    stack(s, 0.42, 3.2, 0.18, 1.05, BODY)


# ------------------------------------------------------------------ 3x6
def industrial_gasifier(s):
    """3x6 industrial trash gasifier, plant scale: a walkway grating at the intake, a low control
    deck with two panels, two sealed chambers in series, a double row of filter canisters, the big
    heat exchanger lying along the back on saddles, twin exhaust stacks (steam from the front one,
    a 2.5, f 3.9, z 1.1) and manifolds along each side."""
    skid(s, 3, 6, sh(BODY, 0.6), chamfer=0.3)
    for k in range(9):
        a = 0.3 + k * 0.28
        s.box(a, 0.4, a + 0.14, 0.62, 0.07, 0.09, s.mat(sh(BODY, 0.72)), bevel=0.004)
    intake(s, 1.0, 0.36)
    s.plate(0.2, 0.7, 2.8, 1.35, 0.07, 0.36, s.mat(BODY), chamfer=0.08, bevel=0.04)
    status_panel(s, 1.95, 0.8, 2.62, 1.05, 0.36)
    status_panel(s, 1.2, 0.8, 1.85, 1.05, 0.36)
    slats(s, 0.3, 0.82, 1.0, 1.22, 0.36, 5, sh(BODY, 0.7))
    chamber(s, 1.0, 2.0, 0.56, 0.74, BODY, bolts=8)
    chamber(s, 1.0, 3.2, 0.56, 0.74, BODY, bolts=8)
    s.pipe(1.0, 2.5, 1.0, 2.7, 0.55, 0.12, s.mat(sh(BODY, 1.1)))
    for a in (2.1, 2.52):
        for f in (1.65, 2.1, 2.55, 3.0):
            canister(s, a, f, 0.15, 0.62)
    for f in (4.0, 5.3):
        s.box(0.8, f - 0.08, 1.8, f + 0.08, 0.07, 0.3, s.mat(sh(BODY, 0.7)), bevel=0.01)
    s.drum(3.7, 5.6, 1.3, 0.55, 0.45, s.mat(sh(BODY, 0.97)), along="f")
    s.pipe(1.3, 5.6, 1.3, 5.94, 0.14, 0.1, s.mat(HOT))
    s.pipe(1.3, 3.5, 1.3, 3.72, 0.4, 0.12, s.mat(sh(BODY, 1.05)))
    stack(s, 2.5, 3.9, 0.2, 1.1, BODY)
    stack(s, 2.5, 4.6, 0.2, 1.1, BODY)
    s.pipe(0.18, 0.72, 0.18, 5.8, 0.12, 0.06, s.mat((150, 156, 164)))
    s.pipe(2.84, 5.0, 2.84, 5.8, 0.11, 0.05, s.mat(TEAL))
    s.box(2.2, 5.1, 2.72, 5.7, 0.07, 0.32, s.mat(sh(BODY, 0.92)), bevel=0.02)


# name: (function, width, depth, margin, texture path without _rot)
MODELS = {
    "gasifier": (gasifier, 2, 2, 0.5, "Things/Building/Power/STB_TrashbrickGasifier"),
    "cobbled_stove": (cobbled_stove, 2, 2, 0.5, "Things/Building/Power/STB_CobbledPelletStove"),
    "large_cobbled_stove": (large_cobbled_stove, 3, 4, 0.5, "Things/Building/Power/STB_LargeCobbledStove"),
    "large_gasifier": (large_gasifier, 3, 4, 0.5, "Things/Building/Power/STB_LargeGasifier"),
    "industrial_gasifier": (industrial_gasifier, 3, 6, 0.5, "Things/Building/Power/STB_IndustrialGasifier"),
}
