"""Meshes from outside the scene language: model files and objects in the .blend file."""

import os

import bmesh
import bpy

CACHE_KEY = "rayscript_cache"

# path -> (modification time, mesh name). Imported once, copied on every build.
_file_cache = {}

_IMPORTERS = {
    ".glb": lambda path: bpy.ops.import_scene.gltf(filepath=path),
    ".gltf": lambda path: bpy.ops.import_scene.gltf(filepath=path),
    ".obj": lambda path: bpy.ops.wm.obj_import(filepath=path),
    ".ply": lambda path: bpy.ops.wm.ply_import(filepath=path),
    ".stl": lambda path: bpy.ops.wm.stl_import(filepath=path),
}


def _run_importer(path):
    importer = _IMPORTERS[os.path.splitext(path)[1].lower()]
    windows = bpy.context.window_manager.windows
    if windows:
        with bpy.context.temp_override(window=windows[0]):
            importer(path)
    else:
        importer(path)


def _merge(objects, name):
    """Join mesh objects into one mesh in world space, keeping their materials."""
    bm = bmesh.new()
    slots = []
    try:
        for obj in objects:
            if obj.type != 'MESH':
                continue
            tmp = obj.data.copy()
            tmp.transform(obj.matrix_world)
            offset = len(slots)
            slots.extend(tmp.materials)
            first = len(bm.faces)
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
            bm.faces.ensure_lookup_table()
            for face in bm.faces[first:]:
                face.material_index += offset
        if not bm.faces:
            raise ValueError("the file has no surfaces")
        merged = bpy.data.meshes.new(name)
        bm.to_mesh(merged)
    finally:
        bm.free()
    for mat in slots:
        merged.materials.append(mat)
    return merged


def _import_file(path):
    before = set(bpy.data.objects)
    try:
        _run_importer(path)
    except RuntimeError as exc:
        raise ValueError(f"cannot import {os.path.basename(path)}: {exc}") from None
    new = [obj for obj in bpy.data.objects if obj not in before]
    try:
        merged = _merge(new, f"RayScript import {os.path.basename(path)}")
    finally:
        for obj in new:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if isinstance(data, bpy.types.Mesh) and data.users == 0:
                bpy.data.meshes.remove(data)
    merged[CACHE_KEY] = path
    return merged


def load_file(path):
    """The file's geometry (in Blender space) and materials, imported once per change.

    Shared between builds; copy it before use.
    """
    mtime = os.path.getmtime(path)
    cached = _file_cache.get(path)
    master = bpy.data.meshes.get(cached[1]) if cached and cached[0] == mtime else None
    if master is None:
        master = _import_file(path)
        _file_cache[path] = (mtime, master.name)
    return master


def mesh_from_object(name):
    """A new mesh from an object in the .blend file, with modifiers, in world space."""
    obj = bpy.data.objects[name]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    try:
        mesh = bpy.data.meshes.new_from_object(
            obj.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
    except RuntimeError:
        # Not evaluated (for example in an excluded collection): use it without modifiers.
        mesh = bpy.data.meshes.new_from_object(obj)
    mesh.transform(obj.matrix_world)
    if not mesh.polygons:
        bpy.data.meshes.remove(mesh)
        raise ValueError(f"{name!r} has no surfaces")
    return mesh
