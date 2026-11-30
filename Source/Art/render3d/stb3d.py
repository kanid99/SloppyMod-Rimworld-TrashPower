"""3D rendering for this mod's sprites (Blender, as the `bpy` Python module).

The 2D art's projection, kept exactly so the sprites still line up with the C# (intake cells,
effect points, loose parts): the footprint is drawn flat at CELL px per cell, and height leans up
the screen by LIFT cells per cell. In 3D that is a top-down orthographic camera over a model
SHEARED along the screen's up axis - y' = y + LIFT * z - after rotating it for the view.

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
INTAKE_GREEN = (91, 175, 94)   # must match draw_sprites.INTAKE_GREEN and CompHopperFeed.IntakeColor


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
        sun.data.energy = 2.3
        sun.data.angle = math.radians(10)
        sun.rotation_euler = (math.radians(-38), math.radians(-14), 0)
        sc.collection.objects.link(sun)
        world = bpy.data.worlds.new("world")
        world.use_nodes = True
        bg = world.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (0.55, 0.57, 0.6, 1)
        bg.inputs[1].default_value = 0.42
        sc.world = world

        # Shadow catcher: transparent ground that keeps only the shadows.
        bpy.ops.mesh.primitive_plane_add(size=1)
        g = bpy.context.object
        g.scale = (self.cols * 3, self.rows * 3, 1)
        g.location = (self.cols / 2, self.rows / 2, 0)
        g.is_shadow_catcher = True
        self.ground = g

    # --- materials
    def mat(self, rgb, rough=0.55, metal=0.4, emit=False, name=None):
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
            b.inputs["Metallic"].default_value = metal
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

    def render(self, path, outline_px=2):
        """Renders, then outlines the silhouette: a quick second render of the model alone gives
        its coverage; grown by outline_px, the ring outside it is drawn near-black (14,14,14),
        over the soft shadow, as the 2D art's silhouette was."""
        import numpy as np
        sc = self.sc
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if outline_px <= 0:
            return
        samples, denoise = sc.cycles.samples, sc.cycles.use_denoising
        sc.cycles.samples, sc.cycles.use_denoising = 1, False
        self.ground.hide_render = True
        mask_path = path[:-4] + ".mask.png"
        sc.render.filepath = mask_path
        bpy.ops.render.render(write_still=True)
        self.ground.hide_render = False
        sc.cycles.samples, sc.cycles.use_denoising = samples, denoise

        img = bpy.data.images.load(path)
        msk = bpy.data.images.load(mask_path)
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        m = np.array(msk.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, 3] > 0.5
        grown = m.copy()
        r = outline_px
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy > r * r + 1:
                    continue
                grown |= np.roll(np.roll(m, dy, 0), dx, 1)
        ring = grown & ~m
        dark = 14 / 255.0
        dark_lin = dark / 12.92 if dark <= 0.04045 else ((dark + 0.055) / 1.055) ** 2.4
        # Image pixels from a saved PNG are sRGB-encoded floats (non-linear); keep it simple.
        px[ring, 0:3] = dark
        px[ring, 3] = 1.0
        img.pixels[:] = px.ravel()
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        import os
        os.remove(mask_path)
