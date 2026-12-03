"""Coordinate conversion and mesh builders for RayScript primitives.

Scene files use POV-Ray's coordinate system (left-handed, y up, z into the
screen). Blender is right-handed with z up. Swapping y and z converts one into
the other without mirroring the picture: POV (x, y, z) -> Blender (x, z, y).

Primitive meshes are built directly in Blender coordinates (after converting
their parameters), so face winding and normals stay correct.
"""

import math

import bmesh
from mathutils import Matrix, Vector

# Half-size and depth of the box that stands in for POV-Ray's infinite plane.
PLANE_EXTENT = 10000.0

# Swaps y and z. It is its own inverse.
SWAP_YZ = Matrix((
    (1.0, 0.0, 0.0, 0.0),
    (0.0, 0.0, 1.0, 0.0),
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------

def to_blender(v):
    """Convert a POV-space point or direction to Blender space."""
    return Vector((v[0], v[2], v[1]))


# The swap works both ways.
to_pov = to_blender


def matrix_to_blender(m):
    """Convert a POV-space 4x4 transform to Blender space."""
    return SWAP_YZ @ m @ SWAP_YZ


def look_at_matrix(location, target, up):
    """Blender-space matrix for an object looking down its -Z axis at target.

    Used for cameras and lights, which both point along local -Z.
    """
    forward = target - location
    if forward.length < 1e-9:
        raise ValueError("look_at/point_at must differ from location")
    forward.normalize()
    right = forward.cross(up)
    if right.length < 1e-6:
        # Looking straight along the up vector: pick another up.
        alt = Vector((0.0, 1.0, 0.0)) if abs(forward.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        right = forward.cross(alt)
    right.normalize()
    true_up = right.cross(forward)
    m = Matrix((right, true_up, -forward)).transposed().to_4x4()
    m.translation = location
    return m


def _axis_matrix(start, end):
    """Matrix placing a local Z-aligned shape between start and end (Blender space)."""
    d = end - start
    length = d.length
    if length < 1e-9:
        raise ValueError("the two end points must differ")
    rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return Matrix.Translation((start + end) / 2.0) @ rot, length


# ---------------------------------------------------------------------------
# Shading helpers
# ---------------------------------------------------------------------------

def _smooth_all(bm):
    for f in bm.faces:
        f.smooth = True


def _smooth_sides(bm, axis):
    """Smooth faces except caps (faces whose normal is parallel to axis)."""
    bm.normal_update()
    for f in bm.faces:
        f.smooth = abs(f.normal.dot(axis)) < 0.999


def _finish(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


# ---------------------------------------------------------------------------
# Primitives (all parameters in POV space)
# ---------------------------------------------------------------------------

def build_sphere(bm, center, radius, segments):
    bmesh.ops.create_uvsphere(
        bm, u_segments=segments, v_segments=max(segments // 2, 3),
        radius=radius, matrix=Matrix.Translation(to_blender(center)))
    _smooth_all(bm)
    _finish(bm)


def build_box(bm, corner1, corner2):
    a, b = to_blender(corner1), to_blender(corner2)
    lo = Vector((min(a.x, b.x), min(a.y, b.y), min(a.z, b.z)))
    hi = Vector((max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)))
    size = hi - lo
    if min(size) <= 0.0:
        raise ValueError("box corners must differ on every axis")
    m = Matrix.Translation((lo + hi) / 2.0) @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    _finish(bm)


def build_cone(bm, base, base_radius, cap, cap_radius, segments, open_ends):
    start, end = to_blender(base), to_blender(cap)
    m, length = _axis_matrix(start, end)
    bmesh.ops.create_cone(
        bm, cap_ends=not open_ends, segments=segments,
        radius1=base_radius, radius2=cap_radius, depth=length, matrix=m)
    _finish(bm)
    _smooth_sides(bm, (end - start).normalized())


def build_torus(bm, major, minor, segments):
    """Torus around POV's y axis, which is Blender's z axis."""
    ring = segments
    tube = max(segments // 2, 3)
    grid = []
    for i in range(ring):
        u = 2.0 * math.pi * i / ring
        cu, su = math.cos(u), math.sin(u)
        row = []
        for j in range(tube):
            v = 2.0 * math.pi * j / tube
            r = major + minor * math.cos(v)
            row.append(bm.verts.new((r * cu, r * su, minor * math.sin(v))))
        grid.append(row)
    for i in range(ring):
        for j in range(tube):
            a = grid[i][j]
            b = grid[(i + 1) % ring][j]
            c = grid[(i + 1) % ring][(j + 1) % tube]
            d = grid[i][(j + 1) % tube]
            bm.faces.new((a, b, c, d))
    _smooth_all(bm)
    _finish(bm)


def build_plane(bm, normal, distance):
    """POV-Ray's infinite plane, as a large box filling the inside half-space.

    The top face lies on the plane; the inside is the side opposite the normal,
    as in POV-Ray, so the plane works in CSG too.
    """
    n = to_blender(normal)
    if n.length < 1e-9:
        raise ValueError("plane normal must not be zero")
    n.normalize()
    rot = n.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    pos = Matrix.Translation(n * (distance / to_blender(normal).length))
    local = (Matrix.Translation((0.0, 0.0, -PLANE_EXTENT / 2.0))
             @ Matrix.Diagonal((PLANE_EXTENT * 2.0, PLANE_EXTENT * 2.0, PLANE_EXTENT, 1.0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=pos @ rot @ local)
    _finish(bm)
