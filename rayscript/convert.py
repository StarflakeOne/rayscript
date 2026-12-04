"""Convert to Blender, and Remove from File.

Convert to Blender copies the built scene into a collection of ordinary Blender
objects that RayScript leaves alone, so it can be edited by hand. Remove from
File takes everything RayScript made out of the open file.
"""

import os

import bpy

from . import builder, shading

TAG = builder.TAG
KEY = builder.KEY
# Shapes made from functions, which Remesh can rebuild with quads.
FUNCTION_SHAPES = ("bicubic_patch", "blob", "isosurface", "julia_fractal", "parametric", "poly")


def _untag(block):
    for key in (TAG, KEY):
        if key in block:
            del block[key]


def _unique_collection_name(base):
    name, n = base, 1
    while bpy.data.collections.get(name):
        n += 1
        name = f"{base} {n}"
    return name


def to_blender(context, apply_csg=True, remesh=False):
    """Copy the built scene into a new collection of plain Blender objects, then
    remove RayScript's build. Returns the new collection's name."""
    scene = context.scene
    source = bpy.data.collections.get(builder.COLLECTION_NAME)
    if source is None or not source.all_objects:
        raise ValueError("Build the scene first")
    stem = os.path.splitext(os.path.basename(scene.rayscript.file))[0] or "RayScript Scene"
    if stem.endswith("_pov"):
        stem = stem[:-4]
    target = bpy.data.collections.new(_unique_collection_name(stem))
    scene.collection.children.link(target)
    cutter_target = None

    # Copies of the materials, with no tie to RayScript
    materials = {}

    def material_copy(mat):
        if mat is None or not mat.get(TAG):
            return mat
        if mat.name not in materials:
            new = mat.copy()
            _untag(new)
            new.name = mat.name.replace("RayScript ", "")
            materials[mat.name] = new
        return materials[mat.name]

    cutters = bpy.data.collections.get(builder.CUTTERS_NAME)
    cutter_names = {o.name for o in cutters.all_objects} if cutters else set()
    copies = {}
    for obj in source.all_objects:
        new = obj.copy()
        if obj.data is not None:
            new.data = obj.data.copy()
            _untag(new.data)
            if hasattr(new.data, "materials"):
                for i, mat in enumerate(new.data.materials):
                    new.data.materials[i] = material_copy(mat)
        for slot in new.material_slots:
            if slot.link == 'OBJECT':
                slot.material = material_copy(slot.material)
        _untag(new)
        copies[obj.name] = new
        if obj.name in cutter_names:
            if cutter_target is None:
                cutter_target = bpy.data.collections.new(f"{target.name} Cutters")
                target.children.link(cutter_target)
            cutter_target.objects.link(new)
        else:
            target.objects.link(new)
    for name, new in copies.items():
        old = bpy.data.objects[name]
        if old.parent is not None:
            new.parent = copies.get(old.parent.name)
            new.matrix_parent_inverse = old.matrix_parent_inverse.copy()
        for mod in new.modifiers:
            if mod.type == 'BOOLEAN' and mod.object is not None:
                mod.object = copies.get(mod.object.name, mod.object)
        if old == scene.camera:
            scene.camera = new

    if builder.is_animated(scene):
        _keyframe(scene, source, {o.as_pointer(): copies[o.name] for o in source.all_objects})

    # The world, without RayScript's tag
    if scene.world is not None and scene.world.get(TAG):
        world = scene.world.copy()
        _untag(world)
        world.name = "World"
        scene.world = world

    context.view_layer.update()
    depsgraph = context.evaluated_depsgraph_get()
    if apply_csg:
        for new in copies.values():
            if any(m.type == 'BOOLEAN' for m in new.modifiers):
                mesh = bpy.data.meshes.new_from_object(new.evaluated_get(depsgraph))
                new.modifiers.clear()
                new.data = mesh
        if cutter_target is not None:
            for name in [n for n, o in copies.items() if n in cutter_names]:
                bpy.data.objects.remove(copies.pop(name), do_unlink=True)
            bpy.data.collections.remove(cutter_target)
    elif cutter_target is not None:
        for obj in cutter_target.objects:
            obj.display_type = 'WIRE'
            obj.hide_render = True
    if remesh:
        for new in copies.values():
            if new.type == 'MESH' and new.name.split(".")[0] in FUNCTION_SHAPES:
                _remesh(context, new)

    # RayScript's own build goes; the scene file stays, to build again any time.
    builder.clear(scene)
    if builder.ANIMATION_KEY in scene:
        del scene[builder.ANIMATION_KEY]
    settings = scene.rayscript
    settings.build_on_save = False
    settings.live_preview = False
    return target.name


def _keyframe(scene, source, copies):
    """An animation's frames as keyframes: every frame is built again, and what
    moves (shapes, the camera, lights) and what lights change get a keyframe at
    each frame. Shapes keep their objects from build to build, so each copy
    follows its own shape. Shapes that change form keep the current frame's."""
    from . import live
    start = scene.frame_current
    tracks = {}   # copy -> [(frame, matrix, lens, energy, color)]
    live._frame_building = True  # built here, not by the frame handler
    try:
        for f in range(scene.frame_start, scene.frame_end + 1):
            scene.frame_set(f)
            error = live.run_build(scene)
            if error:
                raise ValueError(f"Frame {f}: {error}")
            for obj in source.all_objects:
                new = copies.get(obj.as_pointer())
                if new is None:
                    continue
                data = obj.data
                tracks.setdefault(new, []).append((
                    f, obj.matrix_basis.copy(),
                    data.lens if obj.type == 'CAMERA' else None,
                    data.energy if obj.type == 'LIGHT' else None,
                    tuple(data.color) if obj.type == 'LIGHT' else None))
        scene.frame_set(start)
    finally:
        live._frame_building = False
    for new, steps in tracks.items():
        first = steps[0]
        if any(s[1] != first[1] for s in steps):
            new.rotation_mode = 'XYZ'
            euler = None
            for f, m, *_ in steps:
                loc, _, size = m.decompose()
                # Each turn continues from the last, so spinning shapes don't jump.
                euler = m.to_euler('XYZ', euler) if euler else m.to_euler('XYZ')
                new.location, new.rotation_euler, new.scale = loc, euler, size
                for path in ("location", "rotation_euler", "scale"):
                    new.keyframe_insert(path, frame=f)
        for k, path in ((2, "lens"), (3, "energy"), (4, "color")):
            if first[k] is not None and any(s[k] != first[k] for s in steps):
                for s in steps:
                    setattr(new.data, path, s[k])
                    new.data.keyframe_insert(path, frame=s[0])
    scene.frame_set(start)  # the keyframed values of the current frame


def _remesh(context, obj):
    """Rebuild a mesh with quads (Blender's voxel remesh), keeping its look."""
    size = max(obj.dimensions) or 1.0
    mod = obj.modifiers.new("Remesh", 'REMESH')
    mod.mode = 'VOXEL'
    mod.voxel_size = size / 160.0
    mod.use_smooth_shade = True
    context.view_layer.update()
    depsgraph = context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    obj.modifiers.clear()
    mats = list(obj.data.materials)
    obj.data = mesh
    if not mesh.materials:
        for mat in mats:
            mesh.materials.append(mat)


def remove_from_file(context, workspace_name):
    """Take everything RayScript made out of the open file: its builds, their
    meshes, materials, cameras, lights and worlds, its workspace and its scene
    settings. Scenes converted to Blender stay."""
    for scene in bpy.data.scenes:
        builder.clear(scene)
        for key in (builder.ANIMATION_KEY,):
            if key in scene:
                del scene[key]
        settings = getattr(scene, "rayscript", None)
        if settings is not None:
            settings.build_on_save = False
            settings.live_preview = False
            settings.file = ""
            settings.status = ""
            settings.error = ""
    for name in (builder.CUTTERS_NAME, builder.COLLECTION_NAME):
        coll = bpy.data.collections.get(name)
        if coll is not None:
            bpy.data.collections.remove(coll)
    for datablocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                       bpy.data.lights, bpy.data.worlds, bpy.data.curves):
        for block in list(datablocks):
            if block.get(TAG):
                datablocks.remove(block)
    builder.forget_kept()
    shading.kept.forget()

    workspace = bpy.data.workspaces.get(workspace_name)
    window = context.window or (context.window_manager.windows[0]
                                if context.window_manager.windows else None)
    if workspace is None or window is None:
        return
    if window.workspace == workspace:
        other = next((w for w in bpy.data.workspaces if w != workspace), None)
        if other is None:
            return
        window.workspace = other  # takes effect after this operator, so delete then

    def delete():
        ws = bpy.data.workspaces.get(workspace_name)
        if ws is not None and window.workspace != ws:
            with bpy.context.temp_override(window=window, workspace=ws):
                bpy.ops.workspace.delete()
        return None

    bpy.app.timers.register(delete, first_interval=0.2)
