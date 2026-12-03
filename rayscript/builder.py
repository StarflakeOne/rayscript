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

from . import geometry, language, materials

TAG = materials.TAG
COLLECTION_NAME = "RayScript"
CUTTERS_NAME = "RayScript Cutters"
WORLD_NAME = "RayScript World"
EMIT_NAME = "__rayscript_emit__"


class SceneError(Exception):
    """A scene file failed. file/line point at the scene file, when known."""

    def __init__(self, message, file=None, line=None):
        super().__init__(message)
        self.message, self.file, self.line = message, file, line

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
    def __init__(self, ctx):
        self.ctx = ctx
        self.files = set()
        self.ns = language.namespace()
        self.ns[EMIT_NAME] = ctx.emit
        self.ns["include"] = self.include
        self.ns["__builtins__"] = __builtins__
        self._dir_stack = []

    def run(self, path):
        path = os.path.abspath(path)
        try:
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
        except OSError as exc:
            raise SceneError(f"cannot read file: {exc.strerror}", path) from None
        self.files.add(path)
        tree = ast.parse(source, filename=path)
        tree = ast.fix_missing_locations(_EmitBareShapes().visit(tree))
        code = compile(tree, path, "exec")
        self._dir_stack.append(os.path.dirname(path))
        try:
            self.ns["__file__"] = path
            exec(code, self.ns)
        finally:
            self._dir_stack.pop()

    def include(self, path):
        """Run another scene file in the same namespace, as POV-Ray's #include."""
        full = os.path.join(self._dir_stack[-1], os.path.expanduser(str(path)))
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


def run_file(path):
    """Execute a scene file and return its description (a language.Context)."""
    ctx = language.Context()
    runner = _Runner(ctx)
    language.begin(ctx)
    try:
        runner.run(path)
    except SceneError:
        raise
    except Exception as exc:
        file, line = _locate_error(exc, runner.files)
        msg = exc.msg if isinstance(exc, SyntaxError) else str(exc)
        raise SceneError(f"{type(exc).__name__}: {msg}", file, line) from None
    finally:
        language.end()
    if ctx.world and ctx.world.image:
        image = os.path.join(os.path.dirname(os.path.abspath(path)),
                             os.path.expanduser(ctx.world.image))
        if not os.path.isfile(image):
            raise SceneError(f"environment image not found: {ctx.world.image}", path)
        ctx.world.image = image
    return ctx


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

class _Realizer:
    def __init__(self, ctx, coll, cutters):
        self.ctx, self.coll, self.cutters = ctx, coll, cutters
        self.materials = materials.MaterialCache()
        self.count = 0

    def _link(self, obj, coll):
        obj[TAG] = True
        coll.objects.link(obj)
        self.count += 1
        return obj

    def _mesh_object(self, shape, matrix, mat, coll):
        p = shape.params
        seg = p.get("segments") or self.ctx.segments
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
            name = shape.name or shape.kind
            mesh = bpy.data.meshes.new(name)
            mesh[TAG] = True
            bm.to_mesh(mesh)
        finally:
            bm.free()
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
        operation = {"union": 'UNION', "merge": 'UNION',
                     "difference": 'DIFFERENCE', "intersection": 'INTERSECT'}[shape.kind]
        base = self.realize(shape.children[0], matrix, mat, True, coll)
        for child in shape.children[1:]:
            cutter = self.realize(child, matrix, mat, True, self.cutters)
            cutter.display_type = 'WIRE'
            mod = base.modifiers.new(f"{shape.kind} {cutter.name}", 'BOOLEAN')
            mod.operation = operation
            mod.operand_type = 'OBJECT'
            mod.object = cutter
            mod.solver = 'EXACT'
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

def build(path, scene):
    """Run the scene file and rebuild the scene. Returns (object count, seconds).

    Raises SceneError and leaves the previous scene in place if the file fails.
    """
    start = time.perf_counter()
    ctx = run_file(path)
    clear(scene)
    coll, cutters = _ensure_collections(scene)
    try:
        realizer = _Realizer(ctx, coll, cutters)
        for shape in ctx.shapes:
            realizer.realize(shape, Matrix.Identity(4), None, False, coll)
        _make_camera(ctx, coll, scene)
        _make_lights(ctx, coll)
        _make_world(ctx, scene)
    except SceneError:
        raise
    except Exception as exc:
        print(traceback.format_exc(), file=sys.stderr)
        raise SceneError(f"{type(exc).__name__}: {exc}", path) from None
    return realizer.count, time.perf_counter() - start
