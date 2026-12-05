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
OUTLINE_CELLS = 5 / 192        # the 2D art's silhouette line, which the owner's art set
LOOSE_OUTLINE_CELLS = 4 / 192  # loose parts, as save_loose drew them
SEAM_CELLS = 2 / 192           # inner part lines: a darker tone of the part, not a black line
SEAM_TONE = 0.62
OUTLINE = (24, 22, 20)
FIRE_HOT, FIRE_DEEP = (255, 200, 110), (214, 92, 36)   # must match draw_sprites.INTAKE_GREEN and CompHopperFeed.IntakeColor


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
        # Loose parts (CompLooseParts): objects added while `layer` is set go in that layer, which
        # renders separately; the building itself is everything with no layer.
        self.layer = None
        self.layers = {}
        # Pieces added while `part` is set count as one part: no seams drawn between them (bolts on
        # a cap, a gauge's dial on its stalk).
        self.part = None
        self._parts = {}
        # Glow halos, as the 2D art's c.glow: objects added while `glow` is (colour, reach in
        # cells, strength) bleed that colour over their surroundings after the render.
        self.glow = None
        self._glows = {}
        # Booleans waiting to be applied: (target, cutter).
        self._cuts = []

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
            # Painted, used metal: a faint mottle of grime, and dirt gathered in the corners
            # (ambient occlusion), the way the 2D art darkened crevices and scuffed its tops.
            tc = nt.nodes.new("ShaderNodeTexCoord")
            nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 7.0
            nz.inputs["Detail"].default_value = 6.0
            nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.inputs["Distance"].default_value = 0.08
            ao.inputs["Color"].default_value = lin(rgb)
            grime = nt.nodes.new("ShaderNodeMapRange")
            grime.inputs["From Min"].default_value = 0.3
            grime.inputs["From Max"].default_value = 0.7
            grime.inputs["To Min"].default_value = 0.95
            grime.inputs["To Max"].default_value = 1.04
            nt.links.new(nz.outputs["Fac"], grime.inputs["Value"])
            dirt = nt.nodes.new("ShaderNodeMapRange")
            dirt.inputs["To Min"].default_value = 0.55
            dirt.inputs["To Max"].default_value = 1.0
            nt.links.new(ao.outputs["AO"], dirt.inputs["Value"])
            m1 = nt.nodes.new("ShaderNodeMath")
            m1.operation = "MULTIPLY"
            nt.links.new(grime.outputs[0], m1.inputs[0])
            nt.links.new(dirt.outputs[0], m1.inputs[1])
            mix = nt.nodes.new("ShaderNodeVectorMath")
            mix.operation = "SCALE"
            mix.inputs[0].default_value = lin(rgb)[:3]
            nt.links.new(m1.outputs[0], mix.inputs["Scale"])
            nt.links.new(mix.outputs[0], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = rough
            # Matte and painted, as VFE's machines are: barely any shine, metal or not.
            b.inputs["Metallic"].default_value = min(metal, 0.15)
            b.inputs["Roughness"].default_value = max(rough, 0.7)
            if "Specular IOR Level" in b.inputs:
                b.inputs["Specular IOR Level"].default_value = 0.15
        self.mats[key] = m
        return m

    def fire_mat(self, hot=FIRE_HOT, deep=FIRE_DEEP):
        """Burning coals: unlit, a ramp from hot at the top of the screen to deep at the bottom as
        the 2D fire window had, broken up by a coarse noise so it reads as a bed of embers."""
        key = ("fire", hot, deep)
        if key in self.mats:
            return self.mats[key]
        m = bpy.data.materials.new("fire")
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nz = nt.nodes.new("ShaderNodeTexVoronoi")
        nz.inputs["Scale"].default_value = 28.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        nt.links.new(nz.outputs["Distance"], add.inputs[0])
        add.inputs[1].default_value = 0.35
        nt.links.new(sep.outputs["Y"], add.inputs[2])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.elements[0].position = 0.0
        cr.elements[0].color = lin(tuple(int(v * 0.55) for v in deep))
        cr.elements[1].position = 1.0
        cr.elements[1].color = lin(hot)
        mid = cr.elements.new(0.3)
        mid.color = lin(deep)
        nt.links.new(add.outputs[0], ramp.inputs[0])
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs[1].default_value = 1.0
        nt.links.new(ramp.outputs[0], e.inputs[0])
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(e.outputs[0], o.inputs[0])
        self.mats[key] = m
        return m

    def light(self, a, f, z, rgb, watts, radius=0.05):
        """A point light in machine space - the fire lighting its own grate and pit."""
        ld = bpy.data.lights.new("lamp", "POINT")
        ld.energy = watts
        ld.color = lin(rgb)[:3]
        ld.shadow_soft_size = radius
        ob = bpy.data.objects.new("lamp", ld)
        self.sc.collection.objects.link(ob)
        ob.location = (self.view @ Matrix.Translation((a, f, z))).to_translation()
        return ob

    def cut(self, targets, a0, f0, a1, f1, z0, z1):
        """Cuts a box-shaped hole (a pit, a recess) out of the target objects."""
        bpy.ops.mesh.primitive_cube_add(size=1)
        ob = bpy.context.object
        ob.scale = (abs(a1 - a0), abs(f1 - f0), abs(z1 - z0))
        ob.location = ((a0 + a1) / 2, (f0 + f1) / 2, (z0 + z1) / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        ob.data.transform(self.view @ ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        ob.hide_render = True
        ob["cutter"] = True
        for t in targets:
            mod = t.modifiers.new("cut", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = ob
            mod.solver = "EXACT"
        return ob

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
        if self.glow:
            self._glows[ob.name] = self.glow
        if self.layer:
            self.layers.setdefault(self.layer, []).append(ob)
        n = len([o for o in bpy.data.objects if o.type == "MESH"])
        if self.part is not None:
            n = self._parts.setdefault(self.part, n)
        ob.pass_index = n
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

    def plate(self, a0, f0, a1, f1, z0, z1, mat, chamfer=0.0, bevel=0.02):
        """A box with its corners chamfered off in plan - a skid, a welded plate."""
        import bmesh
        c = chamfer
        pts = [(a0 + c, f0), (a1 - c, f0), (a1, f0 + c), (a1, f1 - c), (a1 - c, f1), (a0 + c, f1),
               (a0, f1 - c), (a0, f0 + c)] if c > 0 else [(a0, f0), (a1, f0), (a1, f1), (a0, f1)]
        bm = bmesh.new()
        bot = [bm.verts.new((x, y, z0)) for x, y in pts]
        top = [bm.verts.new((x, y, z1)) for x, y in pts]
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
        n = len(pts)
        for i in range(n):
            bm.faces.new((bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new("plate")
        bm.to_mesh(mesh)
        bm.free()
        ob = bpy.data.objects.new("plate", mesh)
        self.sc.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.selected_objects:
            o.select_set(False)
        ob.select_set(True)
        return self._place(ob, mat, bevel)

    def dome(self, a, f, z, r, h, mat):
        """A shallow dome cap: a half sphere squashed to height h, base at z."""
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(a, f, z), segments=40, ring_count=20)
        ob = bpy.context.object
        ob.scale = (r, r, h)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bpy.ops.object.shade_smooth()
        return self._place(ob, mat, 0.0)

    def drum(self, a0, a1, f, z, r, mat, along="a", bevel=0.02):
        """A cylinder lying on its side, axis along a (or f), centre line at height z."""
        L = abs(a1 - a0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=L)
        ob = bpy.context.object
        if along == "a":
            ob.rotation_euler = (0, math.radians(90), 0)
            ob.location = ((a0 + a1) / 2, f, z)
        else:
            ob.rotation_euler = (math.radians(90), 0, 0)
            ob.location = (f, (a0 + a1) / 2, z)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=False)
        return self._place(ob, mat, bevel)

    def cable(self, pts, r, mat):
        """A sagging cable or bent pipe through the given (a, f, z) points."""
        cu = bpy.data.curves.new("cable", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = r
        cu.bevel_resolution = 4
        sp = cu.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for i, (a, f, z) in enumerate(pts):
            sp.points[i].co = (a, f, z, 1)
        sp.use_endpoint_u = True
        sp.order_u = min(4, len(pts))
        ob = bpy.data.objects.new("cable", cu)
        self.sc.collection.objects.link(ob)
        for o in bpy.context.selected_objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target="MESH")
        ob = bpy.context.object
        bpy.ops.object.shade_smooth()
        return self._place(ob, mat, 0.0)

    def render(self, path):
        """Renders, then inks it as VFE does: a solid black outline round the silhouette and dark
        seams where separate parts meet. The parts are found by a second, one-sample render with
        every object painted its own flat ID colour (unanti-aliased); the seams are where that ID
        changes inside the silhouette."""
        import os
        import numpy as np
        sc = self.sc
        for obs in self.layers.values():
            for ob in obs:
                ob.hide_render = True
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        self._building = None
        self._ink(path, OUTLINE_CELLS)

    def render_mask(self, path):
        """The building at one sample, only to learn where it's drawn (for a layer's soft edges);
        the file is removed."""
        import os
        sc = self.sc
        saved = sc.cycles.samples, sc.cycles.use_denoising
        sc.cycles.samples, sc.cycles.use_denoising = 1, False
        self.render(path)
        sc.cycles.samples, sc.cycles.use_denoising = saved
        os.remove(path)

    def render_layer(self, name, path):
        """One loose-part layer alone, on the building's canvas: the building's own parts hold
        it out where they stand in front of it, so it lines up when CompLooseParts shakes it.
        A lighter outline than the building's - these are cables and gauges."""
        sc = self.sc
        mine = set(self.layers.get(name, []))
        for ob in sc.objects:
            if ob.type != "MESH" or ob.get("cutter"):
                continue
            ob.hide_render = False
            ob.is_holdout = ob not in mine and not any(ob in v for v in self.layers.values())
            if ob not in mine and any(ob in v for v in self.layers.values()):
                ob.hide_render = True
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        for ob in sc.objects:
            ob.is_holdout = False
        self._ink(path, LOOSE_OUTLINE_CELLS, over=self._building)

    def _ink(self, path, outline_cells, over=None):
        """`over`: for a loose layer, the building's own drawn area. Inside it the layer gets the
        same soft edge as any part of the machine - its own edge a darker tone - and the hard
        outline only where it hangs out past the building, against the ground."""
        import os
        import numpy as np
        sc = self.sc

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
        # Float EXR: an 8- or 16-bit PNG would round neighbouring indices together.
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_depth = "32"
        vl.material_override = idmat
        id_path = path[:-4] + ".id.exr"
        sc.render.filepath = id_path
        bpy.ops.render.render(write_still=True)
        vl.material_override = None
        sc.render.image_settings.file_format = "PNG"
        (sc.cycles.samples, sc.cycles.use_denoising, sc.render.filter_size,
         sc.view_settings.view_transform, sc.render.image_settings.color_depth) = saved

        img = bpy.data.images.load(path)
        idi = bpy.data.images.load(id_path)
        idi.colorspace_settings.name = "Non-Color"
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        ids = np.array(idi.pixels[:], dtype=np.float32).reshape(h, w, 4)
        oid = np.rint(ids[:, :, 0] * 1024).astype(np.int32)
        inside = px[:, :, 3] > 0.5

        def shift(a, dy, dx, fill):
            """a moved by (dy, dx), with `fill` coming in at the edges (np.roll would wrap)."""
            out = np.full_like(a, fill)
            H, W = a.shape
            out[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = \
                a[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
            return out

        def grow(mask, r):
            g = mask.copy()
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r + 1:
                        g |= shift(mask, dy, dx, False)
            return g

        # Seams: a part's edge where the neighbouring pixel belongs to another part.
        edge = np.zeros_like(inside)
        for dy, dx in ((0, 1), (1, 0)):
            other = shift(oid, dy, dx, -1)
            diff = (oid != other) & inside & shift(inside, dy, dx, False)
            edge |= diff
        seam_r = max(1, round(SEAM_CELLS * CELL / 2))
        seam = grow(edge, seam_r - 1) & inside if seam_r > 1 else edge
        px[seam, 0:3] *= SEAM_TONE

        # Glow halos: the glowing parts' colour bled over what's round them, inside the shape.
        def blur(a, r):
            for _ in range(3):
                c = np.cumsum(np.pad(a, ((0, 0), (r + 1, r)), mode="edge"), axis=1)
                a = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
                c = np.cumsum(np.pad(a, ((r + 1, r), (0, 0)), mode="edge"), axis=0)
                a = (c[2 * r + 1:, :] - c[:-2 * r - 1, :]) / (2 * r + 1)
            return a
        by_glow = {}
        for ob in sc.objects:
            g = self._glows.get(ob.name)
            if g and ob.type == "MESH" and not ob.hide_render:
                by_glow.setdefault(g, []).append(ob.pass_index)
        for (rgb, reach, strength), idx in by_glow.items():
            src = np.isin(oid, idx) & inside
            if not src.any():
                continue
            r = max(1, round(reach * CELL / 3))
            halo = np.clip(blur(src.astype(np.float32), r) * strength, 0, 1)
            halo[src] = 0
            halo[~inside] = 0
            col = np.array(rgb, dtype=np.float32) / 255.0
            px[:, :, 0:3] = px[:, :, 0:3] * (1 - halo[:, :, None]) + col * halo[:, :, None]
        # The silhouette outline, drawn outward from the shape.
        r = max(1, round(outline_cells * CELL))
        ring = grow(inside, r) & ~inside
        if over is not None:
            ring &= ~over
            # Soft edge over the machine: the part's own rim, a seam tone darker.
            rim = inside & grow(~inside, max(1, round(SEAM_CELLS * CELL)))
            rim &= grow(over, 1)
            px[rim, 0:3] *= SEAM_TONE
        px[ring, 0:3] = np.array(OUTLINE, dtype=np.float32) / 255.0
        px[ring, 3] = 1.0
        img.pixels[:] = px.ravel()
        if over is None:
            self._building = px[:, :, 3] > 0.5
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        os.remove(id_path)
