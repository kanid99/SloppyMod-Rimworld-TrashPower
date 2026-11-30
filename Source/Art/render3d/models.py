"""The machines, modelled in their own coordinates (see stb3d.py). One function per building:
build(scene) adds its parts. Layouts follow the 2D art they replace, so the C#'s effect points
(smoke, steam, glow) and the intake still sit on the right parts."""

STEEL = (134, 131, 128)
TEAL = (92, 156, 150)
HOT = (190, 98, 68)


def intake(s, width, depth, body):
    """The single intake port, centred on the front edge: a dark throat between input-green rails
    and an in-pointing chevron, top at z 0.19 (draw_sprites.INTAKE_Z + INTAKE_H)."""
    from stb3d import INTAKE_GREEN
    W = s.W
    a0, a1 = W / 2 - width / 2, W / 2 + width / 2
    green = s.mat(INTAKE_GREEN, emit=True)
    s.box(a0, 0.0, a1, depth, 0.05, 0.17, s.mat(tuple(int(c * 0.7) for c in body)), bevel=0.012)
    s.box(a0 + 0.05, 0.03, a1 - 0.05, depth - 0.03, 0.17, 0.175, s.mat((22, 22, 24), rough=0.95, metal=0))
    s.box(a0 + 0.012, 0.0, a0 + 0.05, depth, 0.17, 0.19, green, bevel=0)
    s.box(a1 - 0.05, 0.0, a1 - 0.012, depth, 0.17, 0.19, green, bevel=0)
    s.chevron(W / 2, 0.06, depth - 0.05, width * 0.22, 0.19, green)


def skid(s, w, d, col, z=0.07, inset=0.04):
    s.box(inset, inset, w - inset, d - inset, 0.0, z, s.mat(col, rough=0.7, metal=0.5), bevel=0.03)


def gasifier(s):
    """2x2. One insulated housing; a sealed gasifier chamber with a teal seal ring and a bolt
    circle; three filter canisters along the back; the turbine exhaust stack at the back left
    (smoke and steam rise from its top, a 0.36 f 1.7 z 0.57); a status panel and pilot lamp."""
    body = (138, 140, 142)
    skid(s, 2, 2, tuple(int(c * 0.62) for c in body))
    intake(s, 0.62, 0.34, body)
    housing = s.mat(body, rough=0.45, metal=0.55)
    s.box(0.16, 0.44, 1.84, 1.5, 0.07, 0.39, housing, bevel=0.06)
    # Vent slats on the housing top, front right.
    # Few and big, so they read zoomed out.
    slat = s.mat((96, 98, 100), rough=0.6)
    for k in range(4):
        a = 1.3 + 0.46 * (k + 0.5) / 4
        s.box(a - 0.03, 0.5, a + 0.03, 0.72, 0.385, 0.405, slat, bevel=0.006)
    # Status panel: dark glass, a teal trace and a teal frame glow.
    s.box(1.28, 0.8, 1.74, 1.08, 0.39, 0.42, s.mat((70, 74, 78)), bevel=0.01)
    s.box(1.3, 0.82, 1.72, 1.06, 0.42, 0.425, s.mat((30, 40, 42), rough=0.15, metal=0.0))
    s.box(1.34, 0.93, 1.68, 0.95, 0.425, 0.43, s.mat(TEAL, emit=True), bevel=0)
    s.sphere(1.51, 1.26, 0.43, 0.035, s.mat((120, 214, 170), emit=True))
    # Gasifier chamber.
    s.cyl(0.72, 1.0, 0.38, 0.39, 0.14, s.mat(tuple(min(255, int(c * 1.05)) for c in body), rough=0.4, metal=0.6))
    s.torus(0.72, 1.0, 0.535, 0.3, 0.018, s.mat(TEAL, rough=0.3, metal=0.2))
    bolt = s.mat((168, 170, 172), rough=0.3, metal=0.8)
    import math
    for k in range(6):
        ang = k * math.pi / 3 + math.pi / 6
        s.cyl(0.72 + math.cos(ang) * 0.34, 1.0 + math.sin(ang) * 0.34, 0.03, 0.53, 0.025, bolt, bevel=0.006, verts=16)
    s.cyl(0.72, 1.0, 0.1, 0.53, 0.03, s.mat(tuple(int(c * 0.82) for c in body)), bevel=0.01)
    # Filter bank: three identical canisters.
    can = s.mat((176, 180, 184), rough=0.35, metal=0.6)
    for a in (1.12, 1.4, 1.68):
        s.cyl(a, 1.34, 0.12, 0.39, 0.2, can)
        s.cyl(a, 1.34, 0.07, 0.59, 0.015, s.mat((120, 124, 128)), bevel=0)
    # Turbine exhaust stack and the manifold along the back.
    s.cyl(0.36, 1.7, 0.15, 0.07, 0.5, s.mat(body, rough=0.5, metal=0.6))
    # Its mouth: a dark bore in a lighter rim.
    s.cyl(0.36, 1.7, 0.155, 0.565, 0.012, s.mat((110, 112, 114), rough=0.5, metal=0.6), bevel=0.004)
    s.cyl(0.36, 1.7, 0.105, 0.577, 0.004, s.mat((22, 22, 24), rough=1.0, metal=0), bevel=0)
    s.pipe(0.6, 1.66, 1.86, 1.66, 0.12, 0.045, s.mat((150, 156, 164), rough=0.35, metal=0.7))
    s.pipe(0.6, 1.82, 1.86, 1.82, 0.11, 0.035, s.mat(TEAL, rough=0.4, metal=0.3))


# name: (function, width, depth, margin, texture path without _rot)
MODELS = {
    "gasifier": (gasifier, 2, 2, 0.5, "Things/Building/Power/STB_TrashbrickGasifier"),
}
