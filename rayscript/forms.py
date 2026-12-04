"""Mesh builders for POV-Ray's more elaborate shapes.

Each builder makes vertices and faces in POV-Ray's coordinates; _to_bmesh
converts them to Blender's and fixes the normals.
"""

import math

import bmesh
import bpy
from mathutils import Vector

from . import splines
from .geometry import to_blender


def _to_bmesh(bm, verts, faces):
    made = [bm.verts.new(to_blender(v)) for v in verts]
    for f in faces:
        try:
            bm.faces.new([made[i] for i in f])
        except ValueError:
            pass  # a repeated face (e.g. at a pole) is not needed
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def add_arrays(bm, verts, faces):
    """Add a mesh given as arrays of POV-space points and faces (from implicit.py)."""
    if len(faces) == 0:
        raise ValueError("the surface is empty: nothing is inside it within its container")
    mesh = bpy.data.meshes.new("RayScript surface")
    try:
        mesh.from_pydata([tuple(to_blender(v)) for v in verts], [],
                         [tuple(int(i) for i in f) for f in faces])
        bm.from_mesh(mesh)
    finally:
        bpy.data.meshes.remove(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True


def _smooth(bm, angle=40.0):
    """Smooth faces, except where neighbouring faces meet at a sharp angle."""
    limit = math.radians(angle)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = all(e.calc_face_angle(0.0) < limit for e in f.edges if len(e.link_faces) == 2)


# ---------------------------------------------------------------------------
# Flat shapes
# ---------------------------------------------------------------------------

def _frame(normal):
    n = Vector(normal).normalized()
    u = n.cross(Vector((0, 1, 0)) if abs(n.y) < 0.9 else Vector((1, 0, 0))).normalized()
    return n, u, n.cross(u)


def build_disc(bm, center, normal, radius, hole, segments):
    c = Vector(center)
    _, u, v = _frame(normal)
    ring = [c + (u * math.cos(a) + v * math.sin(a)) * radius
            for a in (2 * math.pi * i / segments for i in range(segments))]
    if hole > 0.0:
        inner = [c + (u * math.cos(a) + v * math.sin(a)) * hole
                 for a in (2 * math.pi * i / segments for i in range(segments))]
        faces = [(i, (i + 1) % segments, segments + (i + 1) % segments, segments + i)
                 for i in range(segments)]
        _to_bmesh(bm, ring + inner, faces)
    else:
        _to_bmesh(bm, ring, [tuple(range(segments))])


def build_polygon(bm, points):
    _to_bmesh(bm, points, [tuple(range(len(points)))])


def build_mesh2(bm, verts, faces):
    _to_bmesh(bm, verts, faces)


# ---------------------------------------------------------------------------
# Prism (POV-Ray's prism: a shape in the x-z plane swept along y)
# ---------------------------------------------------------------------------

def _loops(points):
    """POV-Ray closes a sub-shape when a point repeats its first point."""
    loops, current = [], []
    for p in points:
        current.append(p)
        if len(current) > 2 and abs(p[0] - current[0][0]) < 1e-9 and abs(p[1] - current[0][1]) < 1e-9:
            loops.append(current[:-1])
            current = []
    if len(current) >= 3:
        loops.append(current)
    return loops


def build_prism(bm, height1, height2, points, spline, sweep, steps):
    outline = _loops(splines.sample(points, spline, steps) if spline != "linear" else points)
    if not outline:
        raise ValueError("prism needs at least 3 points")
    # Fill the outline in 2D (holes included), then lift it into a solid.
    flat = bmesh.new()
    try:
        edges = []
        for loop in outline:
            vs = [flat.verts.new((x, z, 0.0)) for x, z in loop]
            edges += [flat.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
        bmesh.ops.triangle_fill(flat, use_beauty=True, use_dissolve=True, edges=edges)
        base_verts = [(v.co.x, v.co.y) for v in flat.verts]
        index = {v: i for i, v in enumerate(flat.verts)}
        caps = [tuple(index[v] for v in f.verts) for f in flat.faces]
        rims = [(index[e.verts[0]], index[e.verts[1]]) for e in flat.edges if e.is_boundary]
    finally:
        flat.free()

    def lift(xz, y):
        x, z = xz
        if sweep == "conic":  # POV-Ray's conic_sweep: the shape scales with height
            return (x * y, y, z * y)
        return (x, y, z)

    n = len(base_verts)
    verts = [lift(p, height1) for p in base_verts] + [lift(p, height2) for p in base_verts]
    faces = [tuple(reversed(c)) for c in caps] + [tuple(i + n for i in c) for c in caps]
    faces += [(a, b, b + n, a + n) for a, b in rims]
    _to_bmesh(bm, verts, faces)
    _smooth(bm)


# ---------------------------------------------------------------------------
# Surfaces of revolution (lathe, sor) and superellipsoid
# ---------------------------------------------------------------------------

def build_lathe(bm, profile, segments, cap):
    """Spin an (r, y) profile around the y axis."""
    rings = []
    for r, y in profile:
        rings.append([(r * math.cos(2 * math.pi * k / segments), y,
                       r * math.sin(2 * math.pi * k / segments)) for k in range(segments)])
    verts = [v for ring in rings for v in ring]
    faces = []
    for i in range(len(rings) - 1):
        a, b = i * segments, (i + 1) * segments
        faces += [(a + k, a + (k + 1) % segments, b + (k + 1) % segments, b + k)
                  for k in range(segments)]
    if cap:
        faces.append(tuple(range(segments)))
        last = (len(rings) - 1) * segments
        faces.append(tuple(range(last, last + segments)))
    _to_bmesh(bm, verts, faces)
    _smooth(bm)


def _spow(value, exponent):
    return math.copysign(abs(value) ** exponent, value)


def build_superellipsoid(bm, e, n, segments):
    """POV-Ray's superellipsoid: e shapes it around z, n from pole to pole."""
    rings = max(segments // 2, 4)
    verts, faces = [], []
    for i in range(rings + 1):
        lat = -math.pi / 2 + math.pi * i / rings
        for k in range(segments):
            lon = 2 * math.pi * k / segments
            c = _spow(math.cos(lat), n)
            verts.append((c * _spow(math.cos(lon), e), c * _spow(math.sin(lon), e),
                          _spow(math.sin(lat), n)))
    for i in range(rings):
        a, b = i * segments, (i + 1) * segments
        faces += [(a + k, a + (k + 1) % segments, b + (k + 1) % segments, b + k)
                  for k in range(segments)]
    _to_bmesh(bm, verts, faces)
    _smooth(bm, 30.0)


# ---------------------------------------------------------------------------
# sphere_sweep: a tube of varying radius along a path, with round ends
# ---------------------------------------------------------------------------

def build_sphere_sweep(bm, points, spline, segments, steps):
    path = splines.sample(points, spline, steps)
    centres = [Vector(p[:3]) for p in path]
    radii = [p[3] for p in path]
    if len(centres) < 2:
        raise ValueError("sphere_sweep needs at least 2 points")
    tangents = []
    for i in range(len(centres)):
        a = centres[max(i - 1, 0)]
        b = centres[min(i + 1, len(centres) - 1)]
        t = b - a
        tangents.append(t.normalized() if t.length > 1e-12 else Vector((0, 1, 0)))
    # Parallel transport keeps the rings from twisting.
    _, normal, _ = _frame(tangents[0])
    frames = []
    for t in tangents:
        normal = (normal - t * normal.dot(t)).normalized()
        frames.append((normal, t.cross(normal)))

    ring_count = max(segments // 4, 3)  # rings in each rounded end
    profile = []
    t0, (n0, b0) = tangents[0], frames[0]
    for j in range(ring_count, 0, -1):
        a = math.pi / 2 * j / ring_count
        profile.append((centres[0] - t0 * radii[0] * math.sin(a), radii[0] * math.cos(a), n0, b0))
    for c, r, (nn, bb) in zip(centres, radii, frames):
        profile.append((c, r, nn, bb))
    t1, (n1, b1) = tangents[-1], frames[-1]
    for j in range(1, ring_count + 1):
        a = math.pi / 2 * j / ring_count
        profile.append((centres[-1] + t1 * radii[-1] * math.sin(a), radii[-1] * math.cos(a), n1, b1))

    verts, faces = [], []
    for c, r, nn, bb in profile:
        verts += [tuple(c + (nn * math.cos(2 * math.pi * k / segments)
                             + bb * math.sin(2 * math.pi * k / segments)) * r)
                  for k in range(segments)]
    for i in range(len(profile) - 1):
        a, b = i * segments, (i + 1) * segments
        faces += [(a + k, a + (k + 1) % segments, b + (k + 1) % segments, b + k)
                  for k in range(segments)]
    _to_bmesh(bm, verts, faces)
    _smooth(bm)


# ---------------------------------------------------------------------------
# height_field: heights from an image or a function over the unit square
# ---------------------------------------------------------------------------

def _image_heights(path, resolution):
    image = bpy.data.images.load(path, check_existing=True)
    w, h = image.size
    if w < 2 or h < 2:
        raise ValueError("height_field image is too small")
    pixels = list(image.pixels[:])
    channels = image.channels
    step = max(1, max(w, h) // resolution)
    cols = list(range(0, w, step))
    rows = list(range(0, h, step))

    def at(px, py):
        i = (py * w + px) * channels
        return sum(pixels[i:i + 3]) / 3.0 if channels >= 3 else pixels[i]

    # Blender's image rows start at the bottom: the bottom row lies at z = 0.
    return [[at(px, py) for px in cols] for py in rows]


def build_height_field(bm, source, resolution, water_level):
    if callable(source):
        n = resolution
        grid = [[float(source(i / (n - 1), j / (n - 1))) for i in range(n)] for j in range(n)]
    else:
        grid = _image_heights(source, resolution)
    rows, cols = len(grid), len(grid[0])
    verts = []
    for j in range(rows):
        for i in range(cols):
            y = max(min(grid[j][i], 1.0), water_level)
            verts.append((i / (cols - 1), y, j / (rows - 1)))
    faces = [(j * cols + i, j * cols + i + 1, (j + 1) * cols + i + 1, (j + 1) * cols + i)
             for j in range(rows - 1) for i in range(cols - 1)]
    # Close it into a solid with walls and a floor, so it works in CSG.
    base = len(verts)
    border = ([(0, i) for i in range(cols)] + [(j, cols - 1) for j in range(1, rows)]
              + [(rows - 1, i) for i in range(cols - 2, -1, -1)]
              + [(j, 0) for j in range(rows - 2, 0, -1)])
    for j, i in border:
        verts.append((i / (cols - 1), 0.0, j / (rows - 1)))
    m = len(border)
    for k in range(m):
        j0, i0 = border[k]
        j1, i1 = border[(k + 1) % m]
        faces.append((j0 * cols + i0, j1 * cols + i1, base + (k + 1) % m, base + k))
    faces.append(tuple(range(base + m - 1, base - 1, -1)))
    _to_bmesh(bm, verts, faces)
    for f in bm.faces:
        f.smooth = len(f.verts) == 4


# ---------------------------------------------------------------------------
# text
# ---------------------------------------------------------------------------

def build_text(bm, string, font_path, thickness, scene):
    """Text in the x-y plane from x = 0 along the baseline, from z = 0 to thickness."""
    curve = bpy.data.curves.new("RayScript text", 'FONT')
    curve.body = string
    curve.size = 1.0
    curve.extrude = thickness / 2.0
    if font_path:
        curve.font = bpy.data.fonts.load(font_path, check_existing=True)
    obj = bpy.data.objects.new("RayScript text", curve)
    scene.collection.objects.link(obj)
    try:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)
    finally:
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)
    try:
        # Blender's text: x-y plane, depth along z centred on 0. POV-Ray's text
        # stands in its x-y plane with depth from z = 0 to thickness.
        verts = [(v.co.x, v.co.y, v.co.z + thickness / 2.0) for v in mesh.vertices]
        faces = [tuple(p.vertices) for p in mesh.polygons]
    finally:
        bpy.data.meshes.remove(mesh)
    if not faces:
        raise ValueError("text has nothing to show")
    _to_bmesh(bm, verts, faces)
    _smooth(bm, 30.0)
