"""Runs a scene file and turns its description into Blender objects."""

import ast
import copy
import math
from collections import deque
import os
import sys
import time
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import forms, geometry, language, materials, povinc, render, shading, sources, splines

TAG = materials.TAG
COLLECTION_NAME = "RayScript"
CUTTERS_NAME = "RayScript Cutters"
WORLD_NAME = "RayScript World"
LOOK_DISTANCE = "rayscript_look_distance"
EMIT_NAME = "__rayscript_emit__"
PREVIEW_MIN_SEGMENTS = 12
IMPLICIT_RESOLUTION = 64


class SceneError(Exception):
    """A scene file failed. file/line point at the scene file, when known."""

    def __init__(self, message, file=None, line=None, files=()):
        super().__init__(message)
        self.message, self.file, self.line = message, file, line
        self.files = set(files)  # scene files involved, so they can be watched

    def __str__(self):
        where = ""
        if self.file:
            where = os.path.basename(self.file)
            if self.line:
                where += f", line {self.line}"
            where += ": "
        return where + self.message


# ---------------------------------------------------------------------------
# Running the scene file
# ---------------------------------------------------------------------------

class _EmitBareShapes(ast.NodeTransformer):
    """Wrap every expression statement so that shapes in it join the scene.

    As in POV-Ray, `sphere(...)` on its own line is part of the scene, while
    `ball = sphere(...)` only declares it for later use.
    """

    def visit_Expr(self, node):
        if isinstance(node.value, ast.Constant):
            return node  # docstrings and stray constants
        call = ast.Call(func=ast.Name(id=EMIT_NAME, ctx=ast.Load()),
                        args=[node.value], keywords=[])
        return ast.copy_location(ast.Expr(value=ast.copy_location(call, node.value)), node)


class _Runner:
    def __init__(self, ctx, texts):
        self.ctx = ctx
        self.texts = texts or {}
        self.files = set()
        self.ns = language.namespace()
        self.ns[EMIT_NAME] = ctx.emit
        self.ns["include"] = self.include
        self.ns["__builtins__"] = __builtins__

    def _source(self, path):
        """Unsaved editor text wins over the file on disk."""
        if path in self.texts:
            return self.texts[path]
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def run(self, path):
        path = os.path.abspath(path)
        source = self._source(path)
        self.files.add(path)
        tree = ast.parse(source, filename=path)
        tree = ast.fix_missing_locations(_EmitBareShapes().visit(tree))
        code = compile(tree, path, "exec")
        outer_dir = self.ctx.base_dir
        self.ctx.base_dir = os.path.dirname(path)
        try:
            self.ns["__file__"] = path
            exec(code, self.ns)
        finally:
            self.ctx.base_dir = outer_dir

    def include(self, path):
        """Run another scene file in the same namespace, as POV-Ray's #include.
        POV-Ray's rand.inc, math.inc, transforms.inc... are built in."""
        full = self.ctx.resolve(path)
        builtin = os.path.basename(str(path)).lower()
        if builtin in povinc.MODULES:
            self.ns.update(language.tolerant(povinc.names(builtin)))
            return
        if not os.path.isfile(full):
            raise ValueError(f"include file not found: {path}")
        self.run(full)


def _locate_error(exc, files):
    """Find the deepest scene-file line in the traceback."""
    if isinstance(exc, SyntaxError) and exc.filename in files:
        return exc.filename, exc.lineno
    found = (None, None)
    for frame in traceback.extract_tb(exc.__traceback__):
        if frame.filename in files:
            found = (frame.filename, frame.lineno)
    return found


def run_file(path, texts=None, frame=1, animation=None, size=None):
    """Execute a scene file and return (description, files it used).

    texts maps file paths to editor contents that replace the files on disk.
    frame is the frame being built; animation the scene's animation() from its
    last build, which gives clock its value until the file calls animation().
    """
    path = os.path.abspath(path)
    ctx = language.Context()
    runner = _Runner(ctx, texts)
    ctx.frame = frame
    ctx.namespace = runner.ns
    runner.ns.update(language.clock_values(animation, frame))
    if size:
        runner.ns.update(image_width=size[0], image_height=size[1])
    language.begin(ctx)
    try:
        runner.run(path)
    except OSError as exc:
        raise SceneError(f"cannot read file: {exc.strerror}", path, files={path}) from None
    except Exception as exc:
        file, line = _locate_error(exc, runner.files)
        msg = exc.msg if isinstance(exc, SyntaxError) else str(exc)
        raise SceneError(f"{type(exc).__name__}: {msg}", file, line,
                         files=runner.files | {path}) from None
    finally:
        language.end()
    return ctx, runner.files


# ---------------------------------------------------------------------------
# Collections and clean-up
# ---------------------------------------------------------------------------

def _find_layer_collection(layer, coll):
    if layer.collection == coll:
        return layer
    for child in layer.children:
        found = _find_layer_collection(child, coll)
        if found:
            return found
    return None


def _ensure_collections(scene):
    coll = bpy.data.collections.get(COLLECTION_NAME)
    if coll is None:
        coll = bpy.data.collections.new(COLLECTION_NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    cutters = bpy.data.collections.get(CUTTERS_NAME)
    if cutters is None:
        cutters = bpy.data.collections.new(CUTTERS_NAME)
    if cutters.name not in coll.children:
        coll.children.link(cutters)
    # Cutters stay evaluated (booleans need them) but are hidden from view and render.
    cutters.hide_render = True
    for view_layer in scene.view_layers:
        lc = _find_layer_collection(view_layer.layer_collection, cutters)
        if lc:
            lc.hide_viewport = True
    return coll, cutters


def clear(scene, keep=False):
    """Remove everything a previous build created. keep=True keeps the meshes
    and materials the next build may use again."""
    if scene.world and scene.world.get(TAG):
        scene.world = None
    objects = set()
    for coll_name in (CUTTERS_NAME, COLLECTION_NAME):
        coll = bpy.data.collections.get(coll_name)
        if coll:
            objects.update(coll.all_objects)
    if keep:
        # Shapes and groups are kept to be reused by the next build: removing and
        # making thousands of objects is what takes the time.
        for coll_name in (CUTTERS_NAME, COLLECTION_NAME):
            coll = bpy.data.collections.get(coll_name)
            if coll:
                _pool.fill((o, coll) for o in coll.objects
                           if o.type in ('MESH', 'EMPTY', 'CAMERA', 'LIGHT'))
        objects = {o for o in objects if o.type not in ('MESH', 'EMPTY', 'CAMERA', 'LIGHT')}
    else:
        _pool.drain()
    if objects:
        bpy.data.batch_remove(objects)  # far faster than one at a time
    if not keep:
        _kept.forget()
        shading.kept.forget()
    unused = [block for datablocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                                       bpy.data.lights, bpy.data.worlds)
              for block in datablocks
              if block.get(TAG) and block.users == 0 and not (keep and block.get(KEY))]
    if unused:
        bpy.data.batch_remove(unused)


# ---------------------------------------------------------------------------
# Keeping meshes and materials between builds
# ---------------------------------------------------------------------------

KEY = "rayscript_key"


def _freeze(value, depth=0):
    """A hashable stand-in for a shape parameter: equal for equal values."""
    if isinstance(value, (int, float, str, bool, type(None))):
        return value
    if isinstance(value, (Vector, tuple, list)):
        return tuple(_freeze(v, depth) for v in value)
    if isinstance(value, dict):
        return tuple(sorted((k, _freeze(v, depth)) for k, v in value.items()))
    if callable(value):
        return _freeze_function(value, depth)
    if hasattr(value, "__dataclass_fields__"):
        return value  # materials and patterns compare by value
    return ("object", id(value))


def _freeze_function(fn, depth):
    """Functions (as an isosurface's) by their code and the values they use, so
    an unchanged function in a rebuilt file matches."""
    fn = getattr(fn, "__wrapped__", fn)
    code = getattr(fn, "__code__", None)
    if code is None or depth > 4:
        return ("function", getattr(fn, "__module__", ""), getattr(fn, "__qualname__", id(fn)))
    cells = tuple(_freeze(c.cell_contents, depth + 1) for c in (fn.__closure__ or ())
                  if _cell_ok(c))
    globs = getattr(fn, "__globals__", {})
    names = tuple((n, _freeze(globs[n], depth + 1)) for n in _names(code) if n in globs)
    return ("code", code, cells, _freeze(fn.__defaults__ or (), depth + 1), names)


def _cell_ok(cell):
    try:
        cell.cell_contents
    except ValueError:
        return False
    return True


def _names(code):
    """The global names a function's code (and the code inside it) uses."""
    out = set(code.co_names)
    for const in code.co_consts:
        if hasattr(const, "co_names"):
            out.update(_names(const))
    return sorted(out)


class _Kept:
    """Meshes made by earlier builds, by what they were made from. A shape that
    hasn't changed gets its mesh back instead of building it again, and equal
    shapes in one build share one mesh."""

    def __init__(self):
        self.meshes = {}   # key -> mesh name
        self.used = set()  # keys used by the build running now

    def forget(self):
        self.meshes.clear()
        self.used.clear()

    def get(self, key):
        name = self.meshes.get(key)
        mesh = bpy.data.meshes.get(name) if name else None
        if mesh is not None and mesh.get(KEY) == _key_text(key):
            self.used.add(key)
            return mesh
        return None

    def put(self, key, mesh):
        mesh[KEY] = _key_text(key)
        self.meshes[key] = mesh.name
        self.used.add(key)

    def start(self):
        self.used = set()

    def finish(self):
        """Remove the kept meshes this build didn't use."""
        for key in [k for k in self.meshes if k not in self.used]:
            mesh = bpy.data.meshes.get(self.meshes.pop(key))
            if mesh is not None and mesh.users == 0:
                bpy.data.meshes.remove(mesh)


def _key_text(key):
    return str(hash(key))


_kept = _Kept()


class _Pool:
    """Objects from the last build, to be reused (renamed, moved, given new
    meshes) by the next one; what isn't reused is removed after it."""

    def __init__(self):
        self.free = {}   # (type, name without .001) -> [(object, its collection)]

    def fill(self, pairs):
        # First in, first out: the n-th shape of a name takes the n-th object of
        # that name, so a shape keeps its object from frame to frame (as motion
        # blur and keyframes need).
        for obj, coll in pairs:
            self.free.setdefault((obj.type, obj.name.split(".")[0]), deque()).append((obj, coll))

    def take(self, kind, name):
        # The same name first: renaming thousands of objects is slow.
        for key in [(kind, name)] + [k for k in self.free if k[0] == kind]:
            items = self.free.get(key, ())
            while items:
                obj, coll = items.popleft()
                try:
                    if obj.type == kind:
                        return obj, coll
                except ReferenceError:  # removed meanwhile (undo, a new file)
                    continue
        return None, None

    def drain(self):
        """Remove what is left."""
        leftover = []
        for items in self.free.values():
            for obj, _ in items:
                try:
                    if obj.get(TAG):
                        leftover.append(obj)
                except ReferenceError:
                    pass
            items.clear()
        if leftover:
            bpy.data.batch_remove(leftover)


_pool = _Pool()


def _reuse(kind, name, data, coll):
    """An object from the last build, made like new and in coll, or a new one."""
    obj, old_coll = _pool.take(kind, name)
    if obj is None:
        obj = bpy.data.objects.new(name, data)
        coll.objects.link(obj)
        return obj
    if old_coll != coll:
        old_coll.objects.unlink(obj)
        coll.objects.link(obj)
    if obj.parent is not None:
        obj.parent = None
    if obj.animation_data is not None:
        obj.animation_data_clear()  # keyframes for motion blur, from the last frame
    if obj.modifiers:
        obj.modifiers.clear()
    if kind != 'EMPTY' and obj.data != data:
        obj.data = data
    if not obj.name.startswith(name):
        obj.name = name
    # Only what differs is set: every change makes Blender update the object.
    if obj.display_type != 'TEXTURED':
        obj.display_type = 'TEXTURED'
    if obj.hide_render:
        obj.hide_render = False
    for prop in ("visible_camera", "visible_shadow", "visible_glossy"):
        if not getattr(obj, prop):
            setattr(obj, prop, True)
    return obj


UNPLACE_GROW, UNPLACE_OFFSET = "rayscript_grow", "rayscript_offset"


def _placement(shape):
    """A sphere as the unit sphere, placed by a transform: all spheres share one
    mesh, and a moving sphere moves its object (which motion blur needs).
    Returns (the unit shape, its placing transform in POV-Ray's axes) or None."""
    if shape.kind != "sphere":
        return None
    p = shape.params
    unit = copy.copy(shape)
    unit.params = {**p, "center": Vector((0.0, 0.0, 0.0)), "radius": 1.0}
    place = Matrix.Translation(Vector(p["center"])) @ Matrix.Scale(p["radius"], 4)
    return unit, place


def _set_unplace(obj, place):
    """Patterns use the shape's own coordinates as they were before placing: the
    material undoes the placing with these (none: nothing to undo)."""
    if place is None:
        for k in (UNPLACE_GROW, UNPLACE_OFFSET):
            if k in obj:
                del obj[k]
        return
    grow = place[0][0] - 1.0
    offset = tuple(geometry.to_blender(place.to_translation()))
    if obj.get(UNPLACE_GROW) != grow:
        obj[UNPLACE_GROW] = grow
    if tuple(obj.get(UNPLACE_OFFSET, ())) != offset:
        obj[UNPLACE_OFFSET] = offset


def forget_kept():
    _kept.forget()


# ---------------------------------------------------------------------------
# Realising shapes
# ---------------------------------------------------------------------------

# Shapes whose meshes are always closed, so the fast Manifold solver can cut them.
_CLOSED_KINDS = {"box", "cone", "cylinder", "height_field", "plane", "prism", "sphere",
                 "sphere_sweep", "superellipsoid", "torus"}


def _is_closed(shape):
    if shape.children:
        return all(_is_closed(child) for child in shape.children)
    return shape.kind in _CLOSED_KINDS and not shape.params.get("open")


class _Realizer:
    def __init__(self, ctx, scene, coll, cutters, preview):
        self.ctx, self.scene, self.coll, self.cutters = ctx, scene, coll, cutters
        self.preview = preview
        self.materials = shading.MaterialCache()
        self.count = 0
        self.reused = 0  # meshes kept from the last build or shared

    def _link(self, obj, coll):
        """Count an object made (or reused) in coll."""
        obj[TAG] = True
        self.count += 1
        return obj

    def _spline_steps(self):
        return 4 if self.preview else 12

    def _segments(self, shape):
        seg = shape.params.get("segments") or self.ctx.segments
        return max(seg // 2, PREVIEW_MIN_SEGMENTS) if self.preview else seg

    def _primitive_mesh(self, shape, name):
        p = shape.params
        seg = self._segments(shape)
        bm = bmesh.new()
        try:
            if shape.kind == "sphere":
                geometry.build_sphere(bm, p["center"], p["radius"], seg)
            elif shape.kind == "box":
                geometry.build_box(bm, p["corner1"], p["corner2"])
            elif shape.kind in ("cylinder", "cone"):
                geometry.build_cone(bm, p["base"], p["base_radius"], p["cap"],
                                    p["cap_radius"], seg, p["open"])
            elif shape.kind == "torus":
                geometry.build_torus(bm, p["major"], p["minor"], seg)
            elif shape.kind == "plane":
                geometry.build_plane(bm, p["normal"], p["distance"])
            elif shape.kind == "disc":
                forms.build_disc(bm, p["center"], p["normal"], p["radius"], p["hole"], seg)
            elif shape.kind == "polygon":
                forms.build_polygon(bm, p["points"])
            elif shape.kind == "mesh2":
                forms.build_mesh2(bm, p["vertices"], p["faces"])
            elif shape.kind == "prism":
                forms.build_prism(bm, p["height1"], p["height2"], p["points"], p["spline"],
                                  p["sweep"], self._spline_steps())
            elif shape.kind == "lathe":
                profile = splines.sample(p["points"], p["spline"], self._spline_steps())
                forms.build_lathe(bm, profile, seg, p["cap"])
            elif shape.kind == "sphere_sweep":
                forms.build_sphere_sweep(bm, p["points"], p["spline"], max(seg // 2, 8),
                                         self._spline_steps())
            elif shape.kind == "superellipsoid":
                forms.build_superellipsoid(bm, p["e"], p["n"], seg)
            elif shape.kind == "height_field":
                res = p["resolution"] // 2 if self.preview else p["resolution"]
                forms.build_height_field(bm, p["source"], max(res, 2), p["water_level"])
            elif shape.kind == "text":
                forms.build_text(bm, p["string"], p["font"], p["thickness"], self.scene)
            elif "build" in p:  # surfaces from functions
                res = p["resolution"] or IMPLICIT_RESOLUTION
                verts, faces = p["build"](max(res // 2, 16) if self.preview else res)
                forms.add_arrays(bm, verts, faces)
            else:
                raise ValueError(f"unknown shape {shape.kind}")
            mesh = bpy.data.meshes.new(name)
            bm.to_mesh(mesh)
        finally:
            bm.free()
        return mesh

    @staticmethod
    def _apply_flags(obj, flags):
        """POV-Ray's no_shadow, no_image and no_reflection as Cycles ray visibility."""
        if "no_shadow" in flags:
            obj.visible_shadow = False
        if "no_image" in flags:
            obj.visible_camera = False
        if "no_reflection" in flags:
            obj.visible_glossy = False

    def _shape_key(self, shape):
        """What a shape's mesh is made from, or None for models (made from files
        and objects, which RayScript doesn't follow)."""
        if shape.kind in ("mesh", "blender_object"):
            return None
        try:
            key = (shape.kind, _freeze(shape.params), self._segments(shape),
                   self._spline_steps(), self.preview)
            hash(key)
        except (TypeError, ValueError, RecursionError):
            return None
        return key

    def _mesh_object(self, shape, matrix, mat, flags, coll, csg=False):
        """csg: the object is cut or cuts. Booleans take the cut surface's material
        from the mesh, so those meshes carry their material (and are kept by it)."""
        name = shape.name or shape.kind
        own_materials = False
        placed = None
        if shape.kind == "mesh":
            mesh = sources.load_file(shape.params["path"]).copy()
            mesh.name = name
            own_materials = not mat and any(mesh.materials)
        elif shape.kind == "blender_object":
            mesh = sources.mesh_from_object(shape.params["object"])
            mesh.name = name
            own_materials = not mat and any(mesh.materials)
        else:
            placed = _placement(shape)
            if placed is not None:
                shape, place = placed
                matrix = matrix @ place
            key = self._shape_key(shape)
            if key and csg:
                key = (key, mat or materials.DEFAULT_MATERIAL)
                try:
                    hash(key)
                except TypeError:
                    key = None
            mesh = _kept.get(key) if key else None
            if mesh is None:
                mesh = self._primitive_mesh(shape, name)
                if key:
                    _kept.put(key, mesh)
            else:
                self.reused += 1
        mesh[TAG] = True
        if not own_materials and len(mesh.materials) != 1:
            mesh.materials.clear()
            mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
            mesh.materials.append(None)
        obj = _reuse('MESH', name, mesh, coll)
        if not own_materials:
            material = self.materials.get(mat or materials.DEFAULT_MATERIAL)
            if csg:
                mesh.materials[0] = material
                obj.material_slots[0].link = 'DATA'
            else:
                # The material belongs to the object, so equal shapes share one mesh.
                slot = obj.material_slots[0]
                slot.link = 'OBJECT'
                slot.material = material
        obj.matrix_world = geometry.matrix_to_blender(matrix)
        _set_unplace(obj, placed[1] if placed else None)
        self._apply_flags(obj, flags)
        return self._link(obj, coll)

    def realize(self, shape, parent_matrix, inherited_mat, inherited_flags, need_mesh, coll):
        matrix = parent_matrix @ shape.matrix
        mat = shape.material or inherited_mat
        flags = shape.flags | inherited_flags

        if not shape.children:
            return self._mesh_object(shape, matrix, mat, flags, coll, csg=need_mesh)

        if shape.kind == "union" and not need_mesh:
            group = _reuse('EMPTY', shape.name or "union", None, coll)
            group.empty_display_size = 0.5
            self._link(group, coll)
            for child in shape.children:
                obj = self.realize(child, matrix, mat, flags, False, coll)
                obj.parent = group
            return group

        # merge, difference, intersection (and union inside them): booleans
        # stacked on the first shape, with the others as hidden cutters.
        # Preview builds use the fast Manifold solver where every shape is closed.
        operation = {"union": 'UNION', "merge": 'UNION',
                     "difference": 'DIFFERENCE', "intersection": 'INTERSECT'}[shape.kind]
        solver = 'MANIFOLD' if self.preview and _is_closed(shape) else 'EXACT'
        base = self.realize(shape.children[0], matrix, mat, flags, True, coll)
        for child in shape.children[1:]:
            cutter = self.realize(child, matrix, mat, frozenset(), True, self.cutters)
            cutter.display_type = 'WIRE'
            mod = base.modifiers.new(f"{shape.kind} {cutter.name}", 'BOOLEAN')
            mod.operation = operation
            mod.operand_type = 'OBJECT'
            mod.object = cutter
            mod.solver = solver
            mod.material_mode = 'TRANSFER'
        if shape.name:
            base.name = shape.name
        return base


# ---------------------------------------------------------------------------
# Camera, lights, world
# ---------------------------------------------------------------------------

def _make_camera(ctx, coll, scene):
    spec = ctx.camera or language.CameraSpec(
        Vector((0, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)))
    data = bpy.data.cameras.new("camera")
    data[TAG] = True
    data.sensor_fit = 'HORIZONTAL'
    data.clip_start = 0.01
    data.clip_end = geometry.PLANE_EXTENT * 10.0
    if spec.kind == "orthographic":
        data.type = 'ORTHO'
        data.ortho_scale = spec.width
    elif spec.kind == "perspective":
        data.type = 'PERSP'
        if spec.vertical_angle:
            data.sensor_fit = 'VERTICAL'
            data.angle_y = math.radians(spec.vertical_angle)
        else:
            data.angle = math.radians(spec.angle)
    else:
        data.type = 'PANO'
        if spec.kind == "fisheye":
            data.panorama_type = 'FISHEYE_EQUIDISTANT'
            data.fisheye_fov = math.radians(spec.angle)
            # Match the sensor to the image so the fisheye circle stays round.
            r = scene.render
            data.sensor_height = data.sensor_width * r.resolution_y / r.resolution_x
        elif spec.kind == "spherical":
            data.panorama_type = 'EQUIRECTANGULAR'
        else:  # panoramic: cylindrical, as POV-Ray's
            data.panorama_type = 'CENTRAL_CYLINDRICAL'
            data.longitude_min = -math.radians(spec.angle) / 2.0
            data.longitude_max = math.radians(spec.angle) / 2.0

    location = geometry.to_blender(spec.location)
    target = geometry.to_blender(spec.look_at)
    if spec.aperture > 0.0:
        # POV-Ray's aperture is the lens opening in scene units; Blender wants an f-stop.
        data.dof.use_dof = True
        focus = geometry.to_blender(spec.focal_point) if spec.focal_point else target
        forward = (target - location).normalized()
        data.dof.focus_distance = max((focus - location).dot(forward), 0.01)
        data.dof.aperture_fstop = max((data.lens / 1000.0) / spec.aperture, 0.1)

    obj = _reuse('CAMERA', "camera", data, coll)
    obj.matrix_world = geometry.look_at_matrix(location, target, geometry.to_blender(spec.sky))
    obj[TAG] = True
    obj[LOOK_DISTANCE] = (target - location).length  # for Copy Camera
    if scene.camera != obj:
        scene.camera = obj


def _set_falloff(data, falloff):
    """Light Falloff node: quadratic is physical; linear and none fade less, as in POV-Ray."""
    if falloff == "quadratic":
        return
    nt = data.node_tree
    emission = next(n for n in nt.nodes if n.type == 'EMISSION')
    node = nt.nodes.new("ShaderNodeLightFalloff")
    node.location = (emission.location.x - 200, emission.location.y)
    node.inputs["Strength"].default_value = data.energy
    output = {"linear": "Linear", "none": "Constant"}[falloff]
    nt.links.new(node.outputs[output], emission.inputs["Strength"])
    # The node gives the strength at 1 unit; the lamp's own power is then 1 W.
    data.energy = 1.0


def _make_lights(ctx, coll):
    names = {'POINT': "light", 'SPOT': "spotlight", 'AREA': "area_light", 'SUN': "sun"}
    for spec in ctx.lights:
        name = names[spec.kind]
        data = bpy.data.lights.new(name, spec.kind)
        data[TAG] = True
        # Colours brighter than 1 (as POV-Ray allows) become more power.
        brightest = max(spec.color)
        scale = brightest if brightest > 1.0 else 1.0
        data.color = tuple(c / scale for c in spec.color)
        data.energy = spec.power * scale
        data.use_shadow = not spec.shadowless
        if spec.kind in ('POINT', 'SPOT'):
            data.shadow_soft_size = spec.size
        if spec.kind == 'SPOT':
            data.spot_size = math.radians(spec.angle)
            data.spot_blend = spec.blend
        elif spec.kind == 'AREA':
            data.shape = 'RECTANGLE'
            data.size, data.size_y = spec.size
        elif spec.kind == 'SUN':
            data.angle = math.radians(spec.angle)
        if spec.kind != 'SUN':
            _set_falloff(data, spec.falloff or ctx.falloff)
        obj = _reuse('LIGHT', name, data, coll)
        # Lights are invisible to the camera, also through glass, as in POV-Ray.
        obj.visible_camera = False
        obj.visible_transmission = False
        loc = geometry.to_blender(spec.location)
        if spec.point_at is not None:
            obj.matrix_world = geometry.look_at_matrix(
                loc, geometry.to_blender(spec.point_at), geometry.to_blender((0, 1, 0)))
        else:
            obj.matrix_world = Matrix.Translation(loc)  # a reused light may have turned
        obj[TAG] = True


def _world_image(nt, spec, bg):
    try:
        image = bpy.data.images.load(spec.image, check_existing=True)
    except RuntimeError:
        raise SceneError(f"cannot load environment image {spec.image}") from None
    coords = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    coords.location, mapping.location, env.location = (-700, 300), (-500, 300), (-300, 300)
    env.image = image
    mapping.inputs["Rotation"].default_value[2] = math.radians(spec.rotation)
    nt.links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])


def _world_gradient(nt, spec, bg):
    """sky_sphere: colour by how high the view direction points (mirrored below)."""
    coords = nt.nodes.new("ShaderNodeTexCoord")
    split = nt.nodes.new("ShaderNodeSeparateXYZ")
    height = nt.nodes.new("ShaderNodeMath")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    coords.location, split.location = (-900, 300), (-700, 300)
    height.location, ramp.location = (-500, 300), (-300, 300)
    height.operation = 'ABSOLUTE'
    nt.links.new(coords.outputs["Generated"], split.inputs["Vector"])
    nt.links.new(split.outputs["Z"], height.inputs[0])
    nt.links.new(height.outputs["Value"], ramp.inputs["Fac"])
    elements = ramp.color_ramp.elements
    while len(elements) > 1:
        elements.remove(elements[-1])
    elements[0].position, color = spec.stops[0]
    elements[0].color = (*color, 1.0)
    for pos, color in spec.stops[1:]:
        elements.new(pos).color = (*color, 1.0)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])


def _world_sky(nt, spec, bg):
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (-300, 300)
    sky.sky_type = 'MULTIPLE_SCATTERING'
    d = geometry.to_blender(spec.sun)
    sky.sun_elevation = math.asin(max(min(d.z, 1.0), -1.0))
    sky.sun_rotation = math.atan2(d.x, d.y)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])


def _world_fog(nt, fog, camera):
    """POV-Ray's fog as a world volume: absorb with distance and add the fog colour."""
    output = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    if fog.offset is not None:
        _ground_fog_sky(nt, fog, camera)
    density = 1.0 / fog.distance
    absorb = nt.nodes.new("ShaderNodeVolumeAbsorption")
    glow = nt.nodes.new("ShaderNodeEmission")
    add = nt.nodes.new("ShaderNodeAddShader")
    absorb.location, glow.location, add.location = (-300, -200), (-300, -350), (-100, -250)
    absorb.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    absorb.inputs["Density"].default_value = density
    glow.inputs["Color"].default_value = (*fog.color, 1.0)
    glow.inputs["Strength"].default_value = density
    if fog.offset is not None:
        # Ground fog: full below the offset, 1 / (1 + h / altitude)^2 at h above it.
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        up = nt.nodes.new("ShaderNodeVectorMath")
        up.operation = 'DOT_PRODUCT'
        u = fog.up
        up.inputs[1].default_value = (u[0], u[2], u[1])  # POV-Ray's y up is Blender's z
        nt.links.new(geo.outputs["Position"], up.inputs[0])
        h = _node_math(nt, 'SUBTRACT', up.outputs["Value"], fog.offset)
        h = _node_math(nt, 'MAXIMUM', h, 0.0)
        thin = _node_math(nt, 'ADD', _node_math(nt, 'DIVIDE', h, fog.altitude), 1.0)
        thin = _node_math(nt, 'DIVIDE', density, _node_math(nt, 'POWER', thin, 2.0))
        nt.links.new(thin, absorb.inputs["Density"])
        nt.links.new(thin, glow.inputs["Strength"])
    nt.links.new(absorb.outputs[0], add.inputs[0])
    nt.links.new(glow.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], output.inputs["Volume"])


def _node_math(nt, op, a, b):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for k, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[k].default_value = v
        else:
            nt.links.new(v, n.inputs[k])
    return n.outputs[0]


def _ground_fog_sky(nt, fog, camera):
    """Ground fog over the background, which the world volume doesn't reach: the
    fog a ray from the camera passes through on its way up, worked out exactly."""
    output = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    sky = output.inputs["Surface"].links[0].from_socket
    u = fog.up
    eye = camera.location if camera else (0.0, 0.0, 0.0)
    h0 = sum(a * b for a, b in zip(eye, u)) - fog.offset   # both in POV-Ray's axes
    a = fog.altitude
    # Through the fog from h0 upwards, per unit of upward slope:
    depth = (a / (1.0 + max(h0, 0.0) / a) + max(-h0, 0.0)) / fog.distance
    coords = nt.nodes.new("ShaderNodeTexCoord")
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (u[0], u[2], u[1])
    nt.links.new(coords.outputs["Generated"], dot.inputs[0])
    slope = _node_math(nt, 'MAXIMUM', dot.outputs["Value"], 1e-4)
    seen = _node_math(nt, 'EXPONENT', _node_math(nt, 'DIVIDE', -depth, slope), 0.0)
    haze = nt.nodes.new("ShaderNodeBackground")
    haze.inputs["Color"].default_value = (*fog.color, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(seen, mix.inputs["Fac"])
    nt.links.new(haze.outputs[0], mix.inputs[1])
    nt.links.new(sky, mix.inputs[2])
    nt.links.new(mix.outputs[0], output.inputs["Surface"])


def _world_rainbow(nt, rb):
    """POV-Ray's rainbow: a ring of colour around the direction the light
    travels, seen by the camera against the sky."""
    output = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    sky = output.inputs["Surface"].links[0].from_socket
    d = rb.direction
    coords = nt.nodes.new("ShaderNodeTexCoord")
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (d[0], d[2], d[1])  # POV-Ray's y up is Blender's z
    nt.links.new(coords.outputs["Generated"], dot.inputs[0])
    angle = _node_math(nt, 'ARCCOSINE', dot.outputs["Value"], 0.0)
    inner = math.radians(rb.angle - rb.width / 2.0)
    across = _node_math(nt, 'DIVIDE', _node_math(nt, 'SUBTRACT', angle, inner),
                        math.radians(rb.width))
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    for k, (pos, rgb, through) in enumerate(rb.stops):
        e = elements[k] if k < len(elements) else elements.new(pos)
        e.position = pos
        e.color = (*rgb, 1.0 - through)
    for e in list(elements)[len(rb.stops):]:
        elements.remove(e)
    nt.links.new(across, ramp.inputs["Fac"])
    # Only across the ring's width, and only for camera rays.
    inside = _node_math(nt, 'MULTIPLY', _node_math(nt, 'GREATER_THAN', across, 0.0),
                        _node_math(nt, 'LESS_THAN', across, 1.0))
    path = nt.nodes.new("ShaderNodeLightPath")
    fac = _node_math(nt, 'MULTIPLY', _node_math(nt, 'MULTIPLY', inside, ramp.outputs["Alpha"]),
                     path.outputs["Is Camera Ray"])
    ring = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(ramp.outputs["Color"], ring.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fac, mix.inputs["Fac"])
    nt.links.new(sky, mix.inputs[1])
    nt.links.new(ring.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], output.inputs["Surface"])


def _world_camera_only(nt, bg):
    """Show the background to the camera, and in reflections and through glass,
    without lighting the scene, as POV-Ray's background without radiosity."""
    output = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    path = nt.nodes.new("ShaderNodeLightPath")
    dark = nt.nodes.new("ShaderNodeBackground")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lights = nt.nodes.new("ShaderNodeMath")
    seen = nt.nodes.new("ShaderNodeMath")
    path.location, dark.location, mix.location = (-500, 600), (-300, 0), (100, 300)
    lights.location, seen.location = (-300, 500), (-100, 500)
    dark.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    lights.operation, seen.operation = 'MAXIMUM', 'SUBTRACT'
    nt.links.new(path.outputs["Is Diffuse Ray"], lights.inputs[0])
    nt.links.new(path.outputs["Is Shadow Ray"], lights.inputs[1])
    seen.inputs[0].default_value = 1.0
    nt.links.new(lights.outputs[0], seen.inputs[1])
    nt.links.new(seen.outputs[0], mix.inputs["Fac"])
    nt.links.new(dark.outputs[0], mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], output.inputs["Surface"])


def _make_world(ctx, scene):
    spec = ctx.world or language.WorldSpec()
    world = bpy.data.worlds.new(WORLD_NAME)
    world[TAG] = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    bg.inputs["Strength"].default_value = spec.strength
    if spec.kind == "image":
        _world_image(nt, spec, bg)
    elif spec.kind == "gradient":
        _world_gradient(nt, spec, bg)
    elif spec.kind == "sky":
        _world_sky(nt, spec, bg)
    else:
        bg.inputs["Color"].default_value = (*spec.color, 1.0)
    if not spec.lighting:
        _world_camera_only(nt, bg)
    if ctx.rainbow:
        _world_rainbow(nt, ctx.rainbow)
    if ctx.fog:
        _world_fog(nt, ctx.fog, ctx.camera)
        if ctx.fog.offset is not None:
            scene.cycles.volume_biased = True  # much faster for fog that changes with height
    scene.world = world


def _apply_render(ctx, scene, scene_file):
    """Cycles on the GPU, with the scene file's render() settings."""
    render.use_gpu(scene)
    spec = ctx.render
    r = scene.render
    if spec:
        if spec.width:
            r.resolution_x = spec.width
        if spec.height:
            r.resolution_y = spec.height
        if spec.width or spec.height:
            r.resolution_percentage = 100
        if spec.samples:
            scene.cycles.samples = spec.samples
        if spec.denoise is not None:
            scene.cycles.use_denoising = spec.denoise
        if spec.transparent is not None:
            r.film_transparent = spec.transparent
        if spec.look:
            scene.view_settings.view_transform = language.LOOKS[spec.look]
    # Light bouncing between surfaces, unless the scene asks for none.
    scene.cycles.diffuse_bounces = 4 if (spec is None or spec.indirect) else 0
    blur = spec.motion_blur if spec is not None and ctx.animation is not None else 0.0
    if r.use_motion_blur != (blur > 0.0):
        r.use_motion_blur = blur > 0.0
    if blur > 0.0:
        r.motion_blur_shutter = min(blur, 2.0)
        r.motion_blur_position = 'CENTER'  # the shutter half before, half after the frame
    stem = os.path.splitext(scene_file)[0]
    if stem.endswith("_pov"):  # a converted .pov: named after the .pov
        stem = stem[:-4]
    output = spec.output if spec and spec.output else stem + ".png"
    stem, ext = os.path.splitext(output)
    ext = ext.lower()
    settings = r.image_settings
    if ext in language.VIDEO_TYPES:
        if ctx.animation is None:
            raise SceneError("a video output needs animation()", scene_file)
        settings.media_type = 'VIDEO'
        r.ffmpeg.format = language.VIDEO_TYPES[ext]
        r.ffmpeg.codec = 'H264'
        r.ffmpeg.constant_rate_factor = 'HIGH'
        r.filepath = stem + "_"  # Blender adds the frame range: name_0001-0060.mp4
    else:
        settings.media_type = 'IMAGE'
        settings.file_format = language.IMAGE_TYPES[ext]
        # An animation's frames are numbered: name_0001.png, name_0002.png...
        r.filepath = stem + "_" if ctx.animation is not None else output


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------

ANIMATION_KEY = "rayscript_animation"


def stored_animation(scene):
    """The animation() of the scene's last build, or None."""
    data = scene.get(ANIMATION_KEY)
    if not data:
        return None
    first, last, fps, c0, c1, cyclic = data
    return language.AnimationSpec(int(first), int(last), float(fps), (c0, c1), bool(cyclic))


def is_animated(scene):
    return bool(scene.get(ANIMATION_KEY))


def _apply_animation(ctx, scene):
    """Blender's frame range and speed from animation(); each frame is built
    again from the scene file, as POV-Ray parses it again for every frame."""
    spec = ctx.animation
    if spec is None:
        if ANIMATION_KEY in scene:
            del scene[ANIMATION_KEY]
        return
    scene[ANIMATION_KEY] = [spec.first, spec.last, spec.fps, spec.clock[0], spec.clock[1],
                            int(spec.cyclic)]
    if (scene.frame_start, scene.frame_end) != (spec.first, spec.last):
        scene.frame_start, scene.frame_end = spec.first, spec.last
    fps = max(int(round(spec.fps)), 1)
    scene.render.fps, scene.render.fps_base = fps, fps / spec.fps
    # Rendering a frame waits while the frame's scene is built.
    scene.render.use_lock_interface = True


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

class BuildResult:
    def __init__(self, count, seconds, files):
        self.count, self.seconds, self.files = count, seconds, files


def build(path, scene, texts=None, preview=False, frame=None):
    """Run the scene file and rebuild the scene.

    texts maps file paths to unsaved editor contents. preview builds faster at
    lower quality. Raises SceneError and leaves the previous scene in place if
    the file fails.
    """
    start = time.perf_counter()
    r = scene.render
    size = (int(r.resolution_x * r.resolution_percentage / 100),
            int(r.resolution_y * r.resolution_percentage / 100))
    frame = scene.frame_current if frame is None else frame
    ctx, files = run_file(path, texts, frame, stored_animation(scene), size)
    clear(scene, keep=True)
    coll, cutters = _ensure_collections(scene)
    _kept.start()
    shading.kept.start()
    try:
        realizer = _Realizer(ctx, scene, coll, cutters, preview)
        for shape in ctx.shapes:
            realizer.realize(shape, Matrix.Identity(4), None, frozenset(), False, coll)
        _kept.finish()
        shading.kept.finish()
        _apply_render(ctx, scene, os.path.abspath(path))
        _make_camera(ctx, coll, scene)
        _make_lights(ctx, coll)
        _pool.drain()
        _make_world(ctx, scene)
        _apply_animation(ctx, scene)
    except SceneError:
        raise
    except Exception as exc:
        print(traceback.format_exc(), file=sys.stderr)
        raise SceneError(f"{type(exc).__name__}: {exc}", path, files=files) from None
    finally:
        _pool.drain()  # what wasn't reused goes, also when the build failed
    return BuildResult(realizer.count, time.perf_counter() - start, files)


def _transforms(scene):
    """Each built object's own transform, by object."""
    out = {}
    for name in (COLLECTION_NAME, CUTTERS_NAME):
        coll = bpy.data.collections.get(name)
        if coll:
            for obj in coll.all_objects:
                out[obj.as_pointer()] = (obj, obj.matrix_basis.copy())
    return out


def build_blurred(path, scene, texts=None):
    """Build the current frame for a render with motion blur: the frames before
    and after are built too, and what moves gets keyframes at all three, which
    Cycles blurs between. Shapes keep their objects from build to build, so the
    keyframes go to the right ones."""
    frame = scene.frame_current
    build(path, scene, texts, frame=frame - 1)
    before = _transforms(scene)
    build(path, scene, texts, frame=frame + 1)
    after = _transforms(scene)
    result = build(path, scene, texts, frame=frame)
    for key, (obj, now) in _transforms(scene).items():
        if key not in before or key not in after:
            continue
        steps = ((frame - 1, before[key][1]), (frame, now), (frame + 1, after[key][1]))
        if all(m == now for _, m in steps):
            continue
        obj.rotation_mode = 'QUATERNION'  # turns the short way between frames
        for f, m in steps:
            obj.matrix_basis = m
            for path_name in ("location", "rotation_quaternion", "scale"):
                obj.keyframe_insert(path_name, frame=f)
        obj.matrix_basis = now
    return result
