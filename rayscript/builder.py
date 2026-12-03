"""Runs a scene file and turns its description into Blender objects."""

import ast
import math
import os
import sys
import time
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import geometry, language, materials, sources

TAG = materials.TAG
COLLECTION_NAME = "RayScript"
CUTTERS_NAME = "RayScript Cutters"
WORLD_NAME = "RayScript World"
EMIT_NAME = "__rayscript_emit__"
PREVIEW_MIN_SEGMENTS = 12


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
        """Run another scene file in the same namespace, as POV-Ray's #include."""
        full = self.ctx.resolve(path)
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


def run_file(path, texts=None):
    """Execute a scene file and return (description, files it used).

    texts maps file paths to editor contents that replace the files on disk.
    """
    path = os.path.abspath(path)
    ctx = language.Context()
    runner = _Runner(ctx, texts)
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


def clear(scene):
    """Remove everything a previous build created."""
    if scene.world and scene.world.get(TAG):
        scene.world = None
    for coll_name in (CUTTERS_NAME, COLLECTION_NAME):
        coll = bpy.data.collections.get(coll_name)
        if coll:
            for obj in list(coll.all_objects):
                bpy.data.objects.remove(obj, do_unlink=True)
    for datablocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                       bpy.data.lights, bpy.data.worlds):
        for block in list(datablocks):
            if block.get(TAG) and block.users == 0:
                datablocks.remove(block)


# ---------------------------------------------------------------------------
# Realising shapes
# ---------------------------------------------------------------------------

# Shapes whose meshes are always closed, so the fast Manifold solver can cut them.
_CLOSED_KINDS = {"box", "cone", "cylinder", "plane", "sphere", "torus"}


def _is_closed(shape):
    if shape.children:
        return all(_is_closed(child) for child in shape.children)
    return shape.kind in _CLOSED_KINDS and not shape.params.get("open")


class _Realizer:
    def __init__(self, ctx, coll, cutters, preview):
        self.ctx, self.coll, self.cutters = ctx, coll, cutters
        self.preview = preview
        self.materials = materials.MaterialCache()
        self.count = 0

    def _link(self, obj, coll):
        obj[TAG] = True
        coll.objects.link(obj)
        self.count += 1
        return obj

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
            else:
                raise ValueError(f"unknown shape {shape.kind}")
            mesh = bpy.data.meshes.new(name)
            bm.to_mesh(mesh)
        finally:
            bm.free()
        return mesh

    def _mesh_object(self, shape, matrix, mat, coll):
        name = shape.name or shape.kind
        if shape.kind == "mesh":
            mesh = sources.load_file(shape.params["path"]).copy()
            mesh.name = name
        elif shape.kind == "blender_object":
            mesh = sources.mesh_from_object(shape.params["object"])
            mesh.name = name
        else:
            mesh = self._primitive_mesh(shape, name)
        mesh[TAG] = True
        # Models keep their own materials unless the scene gives one.
        if mat or not any(mesh.materials):
            mesh.materials.clear()
            mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
            mesh.materials.append(self.materials.get(mat or materials.DEFAULT_MATERIAL))
        obj = bpy.data.objects.new(name, mesh)
        obj.matrix_world = geometry.matrix_to_blender(matrix)
        return self._link(obj, coll)

    def realize(self, shape, parent_matrix, inherited_mat, need_mesh, coll):
        matrix = parent_matrix @ shape.matrix
        mat = shape.material or inherited_mat

        if not shape.children:
            return self._mesh_object(shape, matrix, mat, coll)

        if shape.kind == "union" and not need_mesh:
            group = bpy.data.objects.new(shape.name or "union", None)
            group.empty_display_size = 0.5
            self._link(group, coll)
            for child in shape.children:
                obj = self.realize(child, matrix, mat, False, coll)
                obj.parent = group
            return group

        # merge, difference, intersection (and union inside them): booleans
        # stacked on the first shape, with the others as hidden cutters.
        # Preview builds use the fast Manifold solver where every shape is closed.
        operation = {"union": 'UNION', "merge": 'UNION',
                     "difference": 'DIFFERENCE', "intersection": 'INTERSECT'}[shape.kind]
        solver = 'MANIFOLD' if self.preview and _is_closed(shape) else 'EXACT'
        base = self.realize(shape.children[0], matrix, mat, True, coll)
        for child in shape.children[1:]:
            cutter = self.realize(child, matrix, mat, True, self.cutters)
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
        Vector((0, 0, 0)), Vector((0, 0, 1)),
        language.DEFAULT_CAMERA_ANGLE, Vector((0, 1, 0)))
    data = bpy.data.cameras.new("camera")
    data[TAG] = True
    data.sensor_fit = 'HORIZONTAL'
    data.angle = math.radians(spec.angle)
    data.clip_start = 0.01
    data.clip_end = geometry.PLANE_EXTENT * 10.0
    obj = bpy.data.objects.new("camera", data)
    obj.matrix_world = geometry.look_at_matrix(
        geometry.to_blender(spec.location), geometry.to_blender(spec.look_at),
        geometry.to_blender(spec.sky))
    obj[TAG] = True
    coll.objects.link(obj)
    scene.camera = obj


def _make_lights(ctx, coll):
    names = {'POINT': "light", 'SPOT': "spotlight", 'AREA': "area_light", 'SUN': "sun"}
    for spec in ctx.lights:
        name = names[spec.kind]
        data = bpy.data.lights.new(name, spec.kind)
        data[TAG] = True
        data.color = spec.color
        data.energy = spec.power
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
        obj = bpy.data.objects.new(name, data)
        loc = geometry.to_blender(spec.location)
        if spec.point_at is not None:
            obj.matrix_world = geometry.look_at_matrix(
                loc, geometry.to_blender(spec.point_at), geometry.to_blender((0, 1, 0)))
        else:
            obj.location = loc
        obj[TAG] = True
        coll.objects.link(obj)


def _make_world(ctx, scene):
    spec = ctx.world or language.WorldSpec()
    world = bpy.data.worlds.new(WORLD_NAME)
    world[TAG] = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    bg.inputs["Strength"].default_value = spec.strength
    if spec.image:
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
    else:
        bg.inputs["Color"].default_value = (*spec.color, 1.0)
    scene.world = world


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

class BuildResult:
    def __init__(self, count, seconds, files):
        self.count, self.seconds, self.files = count, seconds, files


def build(path, scene, texts=None, preview=False):
    """Run the scene file and rebuild the scene.

    texts maps file paths to unsaved editor contents. preview builds faster at
    lower quality. Raises SceneError and leaves the previous scene in place if
    the file fails.
    """
    start = time.perf_counter()
    ctx, files = run_file(path, texts)
    clear(scene)
    coll, cutters = _ensure_collections(scene)
    try:
        realizer = _Realizer(ctx, coll, cutters, preview)
        for shape in ctx.shapes:
            realizer.realize(shape, Matrix.Identity(4), None, False, coll)
        _make_camera(ctx, coll, scene)
        _make_lights(ctx, coll)
        _make_world(ctx, scene)
    except SceneError:
        raise
    except Exception as exc:
        print(traceback.format_exc(), file=sys.stderr)
        raise SceneError(f"{type(exc).__name__}: {exc}", path, files=files) from None
    return BuildResult(realizer.count, time.perf_counter() - start, files)
