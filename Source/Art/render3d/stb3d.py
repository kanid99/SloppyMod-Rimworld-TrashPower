"""3D rendering for this mod's sprites (Blender, as the `bpy` Python module).

The 2D art's projection, kept exactly so the sprites still line up with the C# (intake cells,
effect points, loose parts): the footprint is drawn flat at CELL px per cell, and height leans up
the screen by LIFT cells per cell. In 3D that is a top-down orthographic camera over a model
SHEARED along the screen's up axis - y' = y + LIFT * z - after rotating it for the view.

Styling follows core RimWorld first, and Vanilla Furniture Expanded - Factory (which imitates
it): big chunky forms with few, large details that still read zoomed out; matte, painted-looking
shading lit from the top of the screen, tops light and front faces darker; a heavy solid black
silhouette outline (core: about a tenth of a cell; VFE: about a twentieth - OUTLINE_CELLS sits
between); dark grey seams where separate parts meet; and NO baked cast shadow - the game draws
building shadows itself.

A model is written once in machine coordinates (cells): `a` across its front from left to right,
`f` from the front (0) to the back, `z` up. Views rotate the model, never the light: the sun
always comes from the top of the screen, a little to the left, so shadows fall down and right.

Run with Python 3.11 and `pip install bpy`; see render.py.
"""
import math

import bpy
from mathutils import Matrix

CELL = 192
LIFT = 0.55
INTAKE_GREEN = (91, 175, 94)
OUTLINE_CELLS = 0.075          # core RimWorld ~0.1 of a cell, VFE ~0.047
SEAM_CELLS = 3 / 192           # inner part lines
OUTLINE = (0, 0, 0)
SEAM = (48, 48, 48)   # must match draw_sprites.INTAKE_GREEN and CompHopperFeed.IntakeColor


def lin(c):
    """sRGB 0-255 to linear 0-1, for Blender colours."""
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


class Scene:
    def __init__(self, width, depth, margin, rot, samples=64):
        self.W, self.D, self.M, self.rot = width, depth, margin, rot
        fw, fh = (width, depth) if rot in ("north", "south") else (depth, width)
        self.cols, self.rows = fw + 2 * margin, fh + 2 * margin
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.render.film_transparent = True
        sc.render.resolution_x = round(self.cols * CELL)
        sc.render.resolution_y = round(self.rows * CELL)
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.render.filter_size = 1.2
        self.sc = sc
        self.mats = {}

        # The view: rotate the machine onto the canvas (as stb_draw.View.pt), then shear height up.
        W, D, M = width, depth, margin
        rz = {"south": 0, "north": 180, "east": 90, "west": -90}[rot]
        tx, ty = {"south": (M, M), "north": (W + M, D + M), "east": (D + M, M), "west": (M, W + M)}[rot]
        shear = Matrix.Identity(4)
        shear[1][2] = LIFT
        self.view = shear @ Matrix.Translation((tx, ty, 0)) @ Matrix.Rotation(math.radians(rz), 4, "Z")

        # Camera straight down over the canvas.
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max(self.cols, self.rows)
        cam.location = (self.cols / 2, self.rows / 2, 30)
        sc.collection.objects.link(cam)
        sc.camera = cam

        # Sun from the top of the screen, a little left; soft. A dim sky fills the shadows.
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        sun.data.energy = 2.0
        sun.data.angle = math.radians(35)
        sun.rotation_euler = (math.radians(-38), math.radians(-14), 0)
        sc.collection.objects.link(sun)
        world = bpy.data.worlds.new("world")
        world.use_nodes = True
        bg = world.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (1, 1, 1, 1)
        bg.inputs[1].default_value = 0.45
        sc.world = world

    # --- materials
    def mat(self, rgb, rough=0.85, metal=0.0, emit=False, name=None):
        key = (tuple(rgb), rough, metal, emit)
        if key in self.mats:
            return self.mats[key]
        m = bpy.data.materials.new(name or f"m{len(self.mats)}")
        m.use_nodes = True
        nt = m.node_tree
        if emit:
            # Unlit: comes out exactly this colour (Standard view transform, strength 1).
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            e = nt.nodes.new("ShaderNodeEmission")
            e.inputs[0].default_value = lin(rgb)
            e.inputs[1].default_value = 1.0
            o = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(e.outputs[0], o.inputs[0])
        else:
            b = nt.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = lin(rgb)
            b.inputs["Roughness"].default_value = rough
            # Matte and painted, as VFE's machines are: barely any shine, metal or not.
            b.inputs["Metallic"].default_value = min(metal, 0.15)
            b.inputs["Roughness"].default_value = max(rough, 0.7)
            if "Specular IOR Level" in b.inputs:
                b.inputs["Specular IOR Level"].default_value = 0.15
        self.mats[key] = m
        return m

    # --- placing
    def _place(self, ob, mat, bevel=0.0):
        if mat is not None:
            ob.data.materials.append(mat)
        if bevel > 0:
            mod = ob.modifiers.new("bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 3
            mod.limit_method = "ANGLE"
        if bevel > 0:
            # Smooth only across the bevels; flat faces stay flat.
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
        self._bake(ob)
        return ob

    def _bake(self, ob):
        ob.pass_index = len([o for o in bpy.data.objects if o.type == "MESH"])
        """Machine space -> canvas, baked into the mesh. An object's own matrix can't hold the
        shear (Blender splits it into location, rotation and scale and loses it), so the view goes
        into the vertices and the object is left at identity."""
        ob.data.transform(self.view @ ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        ob.data.update()

    def box(self, a0, f0, a1, f1, z0, z1, mat, bevel=0.02):
        bpy.ops.mesh.primitive_cube_add(size=1)
        ob = bpy.context.object
        ob.scale = (abs(a1 - a0), abs(f1 - f0), abs(z1 - z0))
        ob.location = ((a0 + a1) / 2, (f0 + f1) / 2, (z0 + z1) / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return self._place(ob, mat, bevel)

    def cyl(self, a, f, r, z0, h, mat, bevel=0.015, verts=48):
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=(a, f, z0 + h / 2))
        return self._place(bpy.context.object, mat, bevel)

    def pipe(self, a0, f0, a1, f1, z, r, mat):
        """A straight horizontal pipe, centre line at height z."""
        L = math.hypot(a1 - a0, f1 - f0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r, depth=L,
                                            location=((a0 + a1) / 2, (f0 + f1) / 2, z))
        ob = bpy.context.object
        ob.rotation_euler = (math.radians(90), 0, math.atan2(f1 - f0, a1 - a0) + math.radians(90))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        return self._place(ob, mat, 0.0)

    def torus(self, a, f, z, R, r, mat):
        bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=(a, f, z),
                                         major_segments=48, minor_segments=12)
        return self._place(bpy.context.object, mat, 0.0)

    def sphere(self, a, f, z, r, mat):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(a, f, z), segments=24, ring_count=12)
        ob = bpy.context.object
        bpy.ops.object.shade_smooth()
        return self._place(ob, mat, 0.0)

    def chevron(self, a, f0, f1, half, z, mat, thick=0.01):
        """A flat triangle pointing from f0 (the front edge) towards f1, top face at z."""
        mesh = bpy.data.meshes.new("chev")
        v = [(a - half, f0, z - thick), (a + half, f0, z - thick), (a, f1, z - thick),
             (a - half, f0, z), (a + half, f0, z), (a, f1, z)]
        faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
        mesh.from_pydata(v, [], faces)
        mesh.update(calc_edges=True)
        mesh.validate()
        ob = bpy.data.objects.new("chev", mesh)
        self.sc.collection.objects.link(ob)
        ob.data.materials.append(mat)
        self._bake(ob)
        return ob

    def render(self, path):
        """Renders, then inks it as VFE does: a solid black outline round the silhouette and dark
        seams where separate parts meet. The parts are found by a second, one-sample render with
        every object painted its own flat ID colour (unanti-aliased); the seams are where that ID
        changes inside the silhouette."""
        import os
        import numpy as np
        sc = self.sc
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

        # The ID render.
        idmat = bpy.data.materials.new("id")
        idmat.use_nodes = True
        nt = idmat.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        info = nt.nodes.new("ShaderNodeObjectInfo")
        div = nt.nodes.new("ShaderNodeMath")
        div.operation = "DIVIDE"
        div.inputs[1].default_value = 1024.0
        em = nt.nodes.new("ShaderNodeEmission")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(info.outputs["Object Index"], div.inputs[0])
        nt.links.new(div.outputs[0], em.inputs["Strength"])
        nt.links.new(em.outputs[0], out.inputs[0])
        vl = sc.view_layers[0]
        saved = (sc.cycles.samples, sc.cycles.use_denoising, sc.render.filter_size,
                 sc.view_settings.view_transform, sc.render.image_settings.color_depth)
        sc.cycles.samples, sc.cycles.use_denoising, sc.render.filter_size = 1, False, 0.01
        sc.view_settings.view_transform = "Raw"
        sc.render.image_settings.color_depth = "16"
        vl.material_override = idmat
        id_path = path[:-4] + ".id.png"
        sc.render.filepath = id_path
        bpy.ops.render.render(write_still=True)
        vl.material_override = None
        (sc.cycles.samples, sc.cycles.use_denoising, sc.render.filter_size,
         sc.view_settings.view_transform, sc.render.image_settings.color_depth) = saved

        img = bpy.data.images.load(path)
        idi = bpy.data.images.load(id_path)
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        ids = np.array(idi.pixels[:], dtype=np.float32).reshape(h, w, 4)
        oid = np.rint(ids[:, :, 0] * 1024).astype(np.int32)
        inside = px[:, :, 3] > 0.5

        def grow(mask, r):
            g = mask.copy()
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r + 1:
                        g |= np.roll(np.roll(mask, dy, 0), dx, 1)
            return g

        # Seams: a part's edge where the neighbouring pixel belongs to another part.
        edge = np.zeros_like(inside)
        for dy, dx in ((0, 1), (1, 0)):
            other = np.roll(np.roll(oid, dy, 0), dx, 1)
            diff = (oid != other) & inside & np.roll(np.roll(inside, dy, 0), dx, 1)
            edge |= diff
        seam_r = max(1, round(SEAM_CELLS * CELL / 2))
        seam = grow(edge, seam_r - 1) & inside if seam_r > 1 else edge
        px[seam, 0:3] = np.array(SEAM, dtype=np.float32) / 255.0
        # The silhouette outline, drawn outward from the shape.
        r = max(1, round(OUTLINE_CELLS * CELL))
        ring = grow(inside, r) & ~inside
        px[ring, 0:3] = np.array(OUTLINE, dtype=np.float32) / 255.0
        px[ring, 3] = 1.0
        img.pixels[:] = px.ravel()
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        os.remove(id_path)
