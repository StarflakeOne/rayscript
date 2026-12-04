"""The RayScript scene language: POV-Ray-style functions for Python scene files.

Calling these functions only describes the scene. The builder turns the
description into Blender objects once the whole file has run without errors,
so a broken file never leaves a half-built scene behind.

All coordinates are in POV-Ray's system (y up, z into the screen) and all
angles are in degrees.
"""

import functools
import math
import os
import random
import types

import bpy
from mathutils import Matrix, Vector

from . import (colors_inc, implicit, materials, patterns, povfuncs, sources, splines,
               textures_inc)

MESH_FILE_TYPES = (".glb", ".gltf", ".obj", ".ply", ".stl")
SOURCE_OBJECT_TYPES = {'CURVE', 'FONT', 'MESH', 'META', 'SURFACE'}

DEFAULT_SEGMENTS = 64
DEFAULT_CAMERA_ANGLE = 67.38  # POV-Ray's default horizontal field of view


# ---------------------------------------------------------------------------
# Build context
# ---------------------------------------------------------------------------

class Context:
    """Everything one run of a scene file describes."""

    def __init__(self):
        self.shapes = []
        self.lights = []
        self.camera = None
        self.world = None
        self.fog = None
        self.rainbow = None
        self.render = None
        self.segments = DEFAULT_SEGMENTS
        self.falloff = "quadratic"
        self.base_dir = ""  # folder of the scene file running right now
        self.animation = None  # AnimationSpec from animation()
        self.frame = 1         # the frame being built
        self.namespace = None  # the scene file's names, for clock and frame_number

    def resolve(self, path):
        """A path relative to the scene file that is running."""
        return os.path.normpath(os.path.join(self.base_dir, os.path.expanduser(str(path))))

    def emit(self, value):
        """Add bare-statement shapes (and lists of them) to the scene."""
        if isinstance(value, Shape):
            self.shapes.append(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                self.emit(item)
        return value


_ctx = None


def _current():
    if _ctx is None:
        raise RuntimeError("RayScript functions can only be used in a scene file")
    return _ctx


def resolve_path(path):
    """A path relative to the scene file that is running."""
    return _current().resolve(path)


def begin(ctx):
    global _ctx
    _ctx = ctx
    materials.set_default_finish(None)
    materials.set_default_interior(None)


def end():
    global _ctx
    _ctx = None


# ---------------------------------------------------------------------------
# Value helpers
# ---------------------------------------------------------------------------

def vec3(value, what="vector"):
    if isinstance(value, (int, float)):
        return Vector((value, value, value))  # POV-Ray: a number means <n, n, n>
    try:
        x, y, z = (float(c) for c in value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be three numbers, got {value!r}") from None
    return Vector((x, y, z))


def _positive(value, what):
    value = float(value)
    if value <= 0.0:
        raise ValueError(f"{what} must be greater than 0, got {value}")
    return value


def _segments(value):
    if value is None:
        return None
    value = int(value)
    if value < 3:
        raise ValueError(f"segments must be at least 3, got {value}")
    return value


# Arguments about the look: a missing one gives the default look instead of
# leaving the whole shape out.
_LOOK_ARGS = {"finish", "interior", "material", "media", "normal"}


def _has_missing(value, depth=0):
    if isinstance(value, povfuncs.Missing):
        return True
    if depth < 3 and isinstance(value, (list, tuple)):
        return any(_has_missing(v, depth + 1) for v in value)
    return False


def _skip_missing(fn):
    """Leave out what is made from a name RayScript doesn't have (from a POV-Ray
    include file) instead of failing: the result is missing as well."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if _has_missing(args) or any(_has_missing(v) for k, v in kwargs.items()
                                     if k not in _LOOK_ARGS):
            return povfuncs.Missing(fn.__name__)
        return fn(*args, **kwargs)
    return wrapper


def _material(value):
    if value is None or isinstance(value, materials.Material):
        return value
    if isinstance(value, povfuncs.Missing):
        return None
    # A bare colour or pattern is a shortcut for material(color).
    return materials.material(value)


def _rotation_matrix(angles):
    rx, ry, rz = (math.radians(a) for a in vec3(angles, "rotate"))
    # POV-Ray rotates around x, then y, then z.
    return (Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y')
            @ Matrix.Rotation(rx, 4, 'X'))


def _scale_matrix(amount):
    if isinstance(amount, (int, float)):
        s = Vector((amount, amount, amount))
    else:
        s = vec3(amount, "scale")
    if any(abs(c) < 1e-12 for c in s):
        raise ValueError("scale must not be 0 on any axis")
    return Matrix.Diagonal((*s, 1.0))


def _pov_matrix(values):
    """POV-Ray's matrix <12 numbers>: three rows for x, y and z, then the move."""
    v = [float(c) for c in values]
    if len(v) != 12:
        raise ValueError("matrix needs 12 numbers")
    return Matrix(((v[0], v[3], v[6], v[9]),
                   (v[1], v[4], v[7], v[10]),
                   (v[2], v[5], v[8], v[11]),
                   (0.0, 0.0, 0.0, 1.0)))


class Transform:
    """A transformation to keep and reuse, as POV-Ray's transform { }.
    Build it with transform().scale(...).rotate(...).translate(...)."""

    def __init__(self, matrix=None):
        self.matrix = matrix.copy() if matrix is not None else Matrix.Identity(4)

    def _then(self, m):
        return Transform(m @ self.matrix)

    def translate(self, offset):
        return self._then(Matrix.Translation(vec3(offset, "translate")))

    def rotate(self, angles):
        return self._then(_rotation_matrix(angles))

    def scale(self, amount):
        return self._then(_scale_matrix(amount))

    def matrix_(self, values):
        return self._then(_pov_matrix(values))

    def transform(self, other):
        return self._then(_transform_of(other).matrix)

    def inverse(self):
        return Transform(self.matrix.inverted_safe())

    def apply(self, point):
        """A point moved by this transformation (POV-Ray's vtransform)."""
        p = self.matrix @ Vector((*vec3(point, "point"), 1.0))
        return PovVector(p[:3])

    def __repr__(self):
        return "<transform>"


def _transform_of(value):
    if isinstance(value, Transform):
        return value
    raise ValueError(f"expected a transform, got {value!r}")


def transform(*steps, scale=None, rotate=None, translate=None, matrix=None, inverse=False):
    """A transformation: the given transforms in order, then scale, rotate,
    translate and matrix. inverse=True undoes it."""
    t = Transform()
    for step in steps:
        t = t.transform(step)
    if scale is not None:
        t = t.scale(scale)
    if rotate is not None:
        t = t.rotate(rotate)
    if translate is not None:
        t = t.translate(translate)
    if matrix is not None:
        t = t.matrix_(matrix)
    return t.inverse() if inverse else t


def matrix(*values):
    """POV-Ray's matrix: 12 numbers, as a transform."""
    if len(values) == 1:
        values = tuple(values[0])
    return Transform(_pov_matrix(values))


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

class Shape:
    """A primitive or CSG node. Transform methods return a transformed copy."""

    def __init__(self, kind, params=None, children=()):
        self.kind = kind
        self.params = params or {}
        self.children = tuple(children)
        self.matrix = Matrix.Identity(4)
        self.material = None
        self.name = None
        self.flags = frozenset()  # POV-Ray's no_shadow, no_image, no_reflection

    def _copy(self):
        s = Shape(self.kind, self.params, self.children)
        s.matrix = self.matrix.copy()
        s.material = self.material
        s.name = self.name
        s.flags = self.flags
        return s

    def translate(self, offset):
        if _has_missing(offset):
            return povfuncs.Missing('translate')
        s = self._copy()
        s.matrix = Matrix.Translation(vec3(offset, "translate")) @ s.matrix
        return s

    def rotate(self, angles):
        if _has_missing(angles):
            return povfuncs.Missing('rotate')
        s = self._copy()
        s.matrix = _rotation_matrix(angles) @ s.matrix
        return s

    def scale(self, amount):
        if _has_missing(amount):
            return povfuncs.Missing('scale')
        s = self._copy()
        s.matrix = _scale_matrix(amount) @ s.matrix
        return s

    def transform(self, t):
        """Apply a transform() or matrix(), as POV-Ray's transform and matrix."""
        if _has_missing(t):
            return povfuncs.Missing('transform')
        s = self._copy()
        s.matrix = _transform_of(t).matrix @ s.matrix
        return s

    def with_material(self, mat):
        s = self._copy()
        s.material = _material(mat)
        return s

    def named(self, name):
        s = self._copy()
        s.name = str(name)
        return s

    def __repr__(self):
        return f"<RayScript {self.kind}>"


def _finish(shape, material, name, scale, rotate, translate, flags):
    """Apply the keyword arguments every shape takes."""
    shape.material = _material(material)
    shape.name = name
    no_shadow, no_image, no_reflection = flags
    shape.flags = frozenset(f for f, on in (("no_shadow", no_shadow), ("no_image", no_image),
                                            ("no_reflection", no_reflection)) if on)
    if scale is not None:
        shape.matrix = _scale_matrix(scale) @ shape.matrix
    if rotate is not None:
        shape.matrix = _rotation_matrix(rotate) @ shape.matrix
    if translate is not None:
        shape.matrix = Matrix.Translation(vec3(translate, "translate")) @ shape.matrix
    return shape


def sphere(center, radius, *, segments=None, material=None, name=None,
           scale=None, rotate=None, translate=None,
           no_shadow=False, no_image=False, no_reflection=False):
    s = Shape("sphere", {"center": vec3(center, "center"),
                         "radius": _positive(radius, "radius"),
                         "segments": _segments(segments)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def box(corner1, corner2, *, material=None, name=None,
        scale=None, rotate=None, translate=None,
        no_shadow=False, no_image=False, no_reflection=False):
    a, b = vec3(corner1, "corner1"), vec3(corner2, "corner2")
    if any(abs(a[i] - b[i]) < 1e-12 for i in range(3)):
        raise ValueError("box corners must differ on every axis")
    s = Shape("box", {"corner1": a, "corner2": b})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def cylinder(base, cap, radius, *, open=False, segments=None, material=None, name=None,
             scale=None, rotate=None, translate=None,
             no_shadow=False, no_image=False, no_reflection=False):
    r = _positive(radius, "radius")
    s = _cone_shape("cylinder", base, r, cap, r, open, segments)
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def cone(base, base_radius, cap, cap_radius, *, open=False, segments=None, material=None,
         name=None, scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    s = _cone_shape("cone", base, base_radius, cap, cap_radius, open, segments)
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def _cone_shape(kind, base, base_radius, cap, cap_radius, open_ends, segments):
    a, b = vec3(base, "base"), vec3(cap, "cap")
    if (a - b).length < 1e-12:
        raise ValueError("base and cap must differ")
    r1, r2 = float(base_radius), float(cap_radius)
    if r1 < 0 or r2 < 0 or (r1 == 0 and r2 == 0):
        raise ValueError("cone radii must be 0 or more, and not both 0")
    return Shape(kind, {"base": a, "base_radius": r1, "cap": b, "cap_radius": r2,
                        "open": bool(open_ends), "segments": _segments(segments)})


def torus(major, minor, *, segments=None, material=None, name=None,
          scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """Torus around the y axis, centred on the origin (as in POV-Ray)."""
    s = Shape("torus", {"major": _positive(major, "major radius"),
                        "minor": _positive(minor, "minor radius"),
                        "segments": _segments(segments)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def plane(normal, distance, *, material=None, name=None,
          scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    n = vec3(normal, "normal")
    if n.length < 1e-12:
        raise ValueError("plane normal must not be zero")
    s = Shape("plane", {"normal": n, "distance": float(distance)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def _points(points, size, what):
    out = []
    for p in points:
        try:
            values = tuple(float(c) for c in p)
        except (TypeError, ValueError):
            raise ValueError(f"{what} points must be {size} numbers each") from None
        if len(values) != size:
            raise ValueError(f"{what} points must be {size} numbers each, got {p!r}")
        out.append(values)
    return tuple(out)


def _spline(kind):
    if kind not in splines.SPLINES:
        raise ValueError(f"spline must be one of {', '.join(splines.SPLINES)}")
    return kind


def disc(center, normal, radius, hole_radius=0.0, *, segments=None, material=None, name=None,
         scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    """A flat disc (with a hole, if hole_radius is given) facing normal."""
    n = vec3(normal, "normal")
    if n.length < 1e-12:
        raise ValueError("disc normal must not be zero")
    s = Shape("disc", {"center": vec3(center, "center"), "normal": n,
                       "radius": _positive(radius, "radius"),
                       "hole": max(float(hole_radius), 0.0), "segments": _segments(segments)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def polygon(*points, material=None, name=None, scale=None, rotate=None, translate=None,
            no_shadow=False, no_image=False, no_reflection=False):
    """A flat polygon through 3D points (all in one plane)."""
    if len(points) == 1 and not isinstance(points[0][0], (int, float)):
        points = points[0]
    pts = _points(points, 3, "polygon")
    if len(pts) < 3:
        raise ValueError("polygon needs at least 3 points")
    s = Shape("polygon", {"points": pts})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def triangle(a, b, c, *, material=None, name=None, scale=None, rotate=None, translate=None,
             no_shadow=False, no_image=False, no_reflection=False):
    return polygon(a, b, c, material=material, name=name, scale=scale, rotate=rotate,
                   translate=translate, no_shadow=no_shadow, no_image=no_image,
                   no_reflection=no_reflection)


def mesh2(vertices, faces, *, material=None, name=None, scale=None, rotate=None,
          translate=None, no_shadow=False, no_image=False, no_reflection=False):
    """A mesh from a list of vertices and faces (lists of vertex indices), as POV-Ray's mesh2."""
    verts = _points(vertices, 3, "mesh2 vertex")
    face_list = []
    for f in faces:
        idx = tuple(int(i) for i in f)
        if len(idx) < 3 or any(i < 0 or i >= len(verts) for i in idx):
            raise ValueError(f"mesh2 face {f!r} must have 3 or more valid vertex indices")
        face_list.append(idx)
    s = Shape("mesh2", {"vertices": verts, "faces": tuple(face_list)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def prism(height1, height2, points, *, spline="linear", sweep="linear", material=None,
          name=None, scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """A shape drawn in the x-z plane with (x, z) points, swept along y from height1
    to height2. Repeating the first point closes a part; later parts become holes.
    sweep="conic" shrinks it towards the origin, as POV-Ray's conic_sweep."""
    if sweep not in ("conic", "linear"):
        raise ValueError("sweep must be linear or conic")
    if abs(float(height1) - float(height2)) < 1e-12:
        raise ValueError("prism heights must differ")
    s = Shape("prism", {"height1": float(height1), "height2": float(height2),
                        "points": _points(points, 2, "prism"), "spline": _spline(spline),
                        "sweep": sweep})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def lathe(points, *, spline="linear", segments=None, material=None, name=None,
          scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """A profile of (radius, height) points spun around the y axis, as on a lathe."""
    s = Shape("lathe", {"points": _points(points, 2, "lathe"), "spline": _spline(spline),
                        "segments": _segments(segments), "cap": False})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def _arc(center, radius, start, end, steps):
    """Points along a circle in the (radius, height) plane, from angle start to end."""
    return [(center[0] + radius * math.cos(start + (end - start) * i / steps),
             center[1] + radius * math.sin(start + (end - start) * i / steps))
            for i in range(steps + 1)]


def _spindle_center(p1, p2, radius):
    """The centre, on the axis side, of the circle of this radius through two
    profile points: the arc between them bulges outwards."""
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    half = math.hypot(dx, dy) / 2
    if radius < half:
        raise ValueError("the inner radius is too small to reach between the ends")
    along = math.sqrt(radius * radius - half * half)
    nx, ny = dy / (2 * half), -dx / (2 * half)   # a normal of the chord
    if nx > 0:
        nx, ny = -nx, -ny                          # towards the axis
    return (mx + nx * along, my + ny * along)


def _along(shape, base, cap):
    """A shape made along +y from the origin, turned to run from base to cap."""
    b, c = Vector(vec3(base, "base")), Vector(vec3(cap, "cap"))
    v = (c - b).normalized()
    u = v.orthogonal().normalized()
    w = u.cross(v)
    return shape.transform(matrix(*u, *v, *w, *b))


def lemon(base, base_radius, cap, cap_radius, inner_radius, *, segments=None,
          material=None, name=None, scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """POV-Ray's lemon: the inside of a spindle torus of inner_radius between
    two flat ends, from base (of base_radius) to cap (of cap_radius)."""
    rb, rc = max(float(base_radius), 0.0), max(float(cap_radius), 0.0)
    length = (Vector(vec3(cap, "cap")) - Vector(vec3(base, "base"))).length
    if length < 1e-9:
        raise ValueError("lemon: base and cap must differ")
    p1, p2 = (rb, 0.0), (rc, length)
    radius = _positive(inner_radius, "inner radius")
    cx, cy = _spindle_center(p1, p2, radius)
    a1, a2 = math.atan2(p1[1] - cy, p1[0] - cx), math.atan2(p2[1] - cy, p2[0] - cx)
    profile = [(0.0, 0.0)] + _arc((cx, cy), radius, a1, a2, 48) + [(0.0, length)]
    profile = [(max(r, 0.0), h) for r, h in profile]
    shape = lathe(profile, segments=segments)
    shape = _along(shape, base, cap)
    return _finish(shape, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def ovus(bottom_radius, top_radius, *, radius=None, distance=None, segments=None, material=None, name=None,
         scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    """POV-Ray's ovus: an egg of two spheres, the bottom one at the origin and the
    top one distance above it (by default bottom_radius), joined smoothly.
    radius: of the joining curve (by default twice the bottom radius, kept
    larger than both spheres)."""
    rb = _positive(bottom_radius, "bottom radius")
    rt = _positive(top_radius, "top radius")
    d = _positive(distance, "distance") if distance is not None else rb
    big = max(float(radius) if radius is not None else 2.0 * rb, max(rb, rt) * 1.01)
    c = (d * d + (big - rb) ** 2 - (big - rt) ** 2) / (2 * d)
    a = math.sqrt(max((big - rb) ** 2 - c * c, 0.0))
    center = (-a, c)
    # Where the joining circle touches each sphere: on the line from its centre
    # through the sphere's centre.
    t1 = math.atan2(0.0 - c, a)      # towards the bottom sphere's centre
    t2 = math.atan2(d - c, a)        # towards the top one
    b_start = math.atan2(c + big * math.sin(t1), center[0] + big * math.cos(t1))
    profile = _arc((0.0, 0.0), rb, -math.pi / 2, b_start, 24)
    profile += _arc(center, big, t1, t2, 32)[1:]
    top_end = math.atan2(c + big * math.sin(t2) - d, center[0] + big * math.cos(t2))
    profile += _arc((0.0, d), rt, top_end, math.pi / 2, 24)[1:]
    profile = [(max(r, 0.0), h) for r, h in profile]
    shape = lathe(profile, segments=segments)
    return _finish(shape, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def sor(points, *, open=False, segments=None, material=None, name=None,
        scale=None, rotate=None, translate=None,
        no_shadow=False, no_image=False, no_reflection=False):
    """POV-Ray's surface of revolution: a smooth curve through (radius, height) points
    spun around the y axis. The first and last points only shape the curve."""
    s = Shape("lathe", {"points": _points(points, 2, "sor"), "spline": "cubic",
                        "segments": _segments(segments), "cap": not open})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def sphere_sweep(points, *, spline="linear", segments=None, material=None, name=None,
                 scale=None, rotate=None, translate=None,
                 no_shadow=False, no_image=False, no_reflection=False):
    """A tube through (x, y, z, radius) points with round ends.
    spline: linear, cubic or b_spline, as in POV-Ray."""
    s = Shape("sphere_sweep", {"points": _points(points, 4, "sphere_sweep"),
                               "spline": _spline(spline), "segments": _segments(segments)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def superellipsoid(e=1.0, n=1.0, *, segments=None, material=None, name=None,
                   scale=None, rotate=None, translate=None,
                   no_shadow=False, no_image=False, no_reflection=False):
    """From a sphere (1, 1) to a rounded box (small values) to a star (above 2),
    filling the cube from -1 to 1, as POV-Ray's superellipsoid { <e, n> }."""
    s = Shape("superellipsoid", {"e": _positive(e, "e"), "n": _positive(n, "n"),
                                 "segments": _segments(segments)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def height_field(source, *, resolution=256, water_level=0.0, material=None, name=None,
                 scale=None, rotate=None, translate=None,
                 no_shadow=False, no_image=False, no_reflection=False):
    """A landscape over x and z from 0 to 1, heights from 0 to 1: from an image
    (brighter is higher, path relative to the scene file) or a function f(x, z)."""
    if callable(source):
        src = source
    else:
        src = _current().resolve(source)
        if not os.path.isfile(src):
            raise ValueError(f"height_field image not found: {source}")
    s = Shape("height_field", {"source": src, "resolution": max(int(resolution), 2),
                               "water_level": float(water_level)})
    return _finish(s, material, name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def text(string, *, thickness=0.2, font=None, material=None, name=None,
         scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    """Text standing in the x-y plane, starting at x = 0 on the baseline, about 1 unit
    tall, from z = 0 to thickness. font: a font file (TTF/OTF) relative to the scene
    file; without one, Blender's own font."""
    path = None
    if font is not None:
        path = _current().resolve(font)
        if not os.path.isfile(path):
            raise ValueError(f"font not found: {font}")
    s = Shape("text", {"string": str(string), "thickness": _positive(thickness, "thickness"),
                       "font": path})
    return _finish(s, material, name or "text", scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


# ---------------------------------------------------------------------------
# Surfaces from functions (meshed when the scene is built)
# ---------------------------------------------------------------------------

def _container(contained_by):
    """(low, high, sphere) from a box() or sphere() as POV-Ray's contained_by."""
    if contained_by is None:
        return (-1, -1, -1), (1, 1, 1), None
    if not isinstance(contained_by, Shape) or contained_by.kind not in ("box", "sphere") \
            or contained_by.matrix != Matrix.Identity(4):
        raise ValueError("contained_by must be a box() or sphere() without transformations")
    p = contained_by.params
    if contained_by.kind == "box":
        a, b = p["corner1"], p["corner2"]
        return tuple(min(a[i], b[i]) for i in range(3)), tuple(max(a[i], b[i]) for i in range(3)), None
    c, r = p["center"], p["radius"]
    return tuple(c[i] - r for i in range(3)), tuple(c[i] + r for i in range(3)), (tuple(c), r)


def _resolution(value):
    if value is None:
        return None
    value = int(value)
    if value < 8:
        raise ValueError("resolution must be at least 8")
    return value


def _implicit(kind, build, resolution, material, name, scale, rotate, translate, flags):
    s = Shape(kind, {"build": build, "resolution": _resolution(resolution)})
    return _finish(s, material, name, scale, rotate, translate, flags)


def isosurface(function, *, contained_by=None, threshold=0.0, resolution=None, material=None,
               name=None, scale=None, rotate=None, translate=None,
               no_shadow=False, no_image=False, no_reflection=False):
    """The surface where function(x, y, z) equals threshold, inside where it is
    below, within contained_by (a box or sphere; default the box from -1 to 1).
    resolution: grid cells along the longest side (default 64)."""
    if not callable(function):
        raise ValueError("isosurface needs a function f(x, y, z)")
    low, high, sphere_ = _container(contained_by)
    t = float(threshold)
    build = lambda res: implicit.isosurface(function, t, low, high, res, sphere_)  # noqa: E731
    return _implicit("isosurface", build, resolution, material, name, scale, rotate, translate,
                     (no_shadow, no_image, no_reflection))


def blob_sphere(center, radius, strength=1.0):
    """A part of a blob(): a sphere of influence."""
    return ("sphere", tuple(vec3(center, "center")), None, _positive(radius, "radius"),
            float(strength))


def blob_cylinder(base, cap, radius, strength=1.0):
    """A part of a blob(): a cylinder of influence with round ends."""
    a, b = tuple(vec3(base, "base")), tuple(vec3(cap, "cap"))
    if a == b:
        raise ValueError("base and cap must differ")
    return ("cylinder", a, b, _positive(radius, "radius"), float(strength))


def blob(*components, threshold=0.6, resolution=None, material=None, name=None, scale=None,
         rotate=None, translate=None, no_shadow=False, no_image=False, no_reflection=False):
    """Parts that melt together, as POV-Ray's blob. Give blob_sphere() and
    blob_cylinder() parts (or lists of them); a negative strength pulls in."""
    parts = []
    for c in components:
        parts.extend(c if isinstance(c, list) else [c])
    if not parts:
        raise ValueError("blob needs at least one blob_sphere() or blob_cylinder()")
    t = float(threshold)
    build = lambda res: implicit.blob(parts, t, res)  # noqa: E731
    return _implicit("blob", build, resolution, material, name, scale, rotate, translate,
                     (no_shadow, no_image, no_reflection))


def julia_fractal(c, *, max_iteration=8, slice_w=0.0, resolution=None, material=None,
                  name=None, scale=None, rotate=None, translate=None,
                  no_shadow=False, no_image=False, no_reflection=False):
    """A 3D slice of a quaternion Julia set for the 4-number c, as POV-Ray's
    julia_fractal. It fits in the box from -2 to 2."""
    try:
        cq = tuple(float(v) for v in c)
    except TypeError:
        raise ValueError("julia_fractal needs c as 4 numbers") from None
    if len(cq) != 4:
        raise ValueError("julia_fractal needs c as 4 numbers")
    n = max(int(max_iteration), 1)
    w = float(slice_w)
    build = lambda res: implicit.julia(cq, n, res, w)  # noqa: E731
    return _implicit("julia_fractal", build, resolution, material, name, scale, rotate,
                     translate, (no_shadow, no_image, no_reflection))


def poly(order, coefficients, *, contained_by=None, resolution=None, material=None, name=None,
         scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    """A polynomial surface with POV-Ray's coefficients for poly (cubic: order 3,
    quartic: order 4). Inside is where it is below 0."""
    order = int(order)
    terms = implicit.poly_terms(order)
    coeffs = [float(c) for c in coefficients]
    if len(coeffs) != len(terms):
        raise ValueError(f"poly of order {order} needs {len(terms)} coefficients, got {len(coeffs)}")
    return isosurface(implicit.polynomial_function(dict(zip(terms, coeffs))),
                      contained_by=contained_by or box((-2, -2, -2), (2, 2, 2)),
                      resolution=resolution, material=material, name=name or "poly",
                      scale=scale, rotate=rotate, translate=translate, no_shadow=no_shadow,
                      no_image=no_image, no_reflection=no_reflection)


def parametric(fx, fy, fz, u_range=(0, 1), v_range=(0, 1), *, resolution=None, material=None,
               name=None, scale=None, rotate=None, translate=None,
               no_shadow=False, no_image=False, no_reflection=False):
    """A surface whose points are (fx(u, v), fy(u, v), fz(u, v)) for u and v in their ranges."""
    if not all(callable(f) for f in (fx, fy, fz)):
        raise ValueError("parametric needs three functions of u and v")
    ur = tuple(float(c) for c in u_range)
    vr = tuple(float(c) for c in v_range)
    build = lambda res: implicit.parametric(fx, fy, fz, ur, vr, res)  # noqa: E731
    return _implicit("parametric", build, resolution, material, name, scale, rotate, translate,
                     (no_shadow, no_image, no_reflection))


def bicubic_patch(points, *, resolution=None, material=None, name=None, scale=None,
                  rotate=None, translate=None,
                  no_shadow=False, no_image=False, no_reflection=False):
    """A curved patch shaped by 16 control points (4 rows of 4), as POV-Ray's bicubic_patch."""
    pts = [tuple(vec3(p, "point")) for p in points]
    if len(pts) != 16:
        raise ValueError("bicubic_patch needs 16 points")
    build = lambda res: implicit.bicubic(pts, max(res // 4, 4))  # noqa: E731
    return _implicit("bicubic_patch", build, resolution, material, name, scale, rotate,
                     translate, (no_shadow, no_image, no_reflection))


def mesh(path, *, material=None, name=None, scale=None, rotate=None, translate=None,
         no_shadow=False, no_image=False, no_reflection=False):
    """A model from a file (glTF, OBJ, PLY, STL), path relative to the scene file.

    Without a material the model keeps the materials from the file.
    """
    full = _current().resolve(path)
    if not full.lower().endswith(MESH_FILE_TYPES):
        raise ValueError(f"mesh files must be {', '.join(MESH_FILE_TYPES)}: {path}")
    if not os.path.isfile(full):
        raise ValueError(f"mesh file not found: {path}")
    sources.load_file(full)  # import now, so a broken file is reported on this line
    s = Shape("mesh", {"path": full})
    return _finish(s, material, name or os.path.splitext(os.path.basename(full))[0],
                   scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


def blender_object(object_name, *, material=None, name=None,
                   scale=None, rotate=None, translate=None,
                   no_shadow=False, no_image=False, no_reflection=False):
    """An object modelled in the .blend file, where it was placed, with its modifiers.

    Without a material it keeps its own materials.
    """
    obj = bpy.data.objects.get(str(object_name))
    if obj is None:
        raise ValueError(f"no object named {object_name!r} in the .blend file")
    if obj.get(materials.TAG):
        raise ValueError(f"{object_name!r} is made by RayScript and cannot be used as a source")
    if obj.type not in SOURCE_OBJECT_TYPES:
        raise ValueError(f"{object_name!r} is a {obj.type.lower()}, not something with a surface")
    s = Shape("blender_object", {"object": obj.name})
    return _finish(s, material, name or obj.name, scale, rotate, translate,
                   (no_shadow, no_image, no_reflection))


# ---------------------------------------------------------------------------
# CSG
# ---------------------------------------------------------------------------

def _flatten(items):
    out = []
    for item in items:
        if isinstance(item, povfuncs.Missing):
            continue
        if isinstance(item, Shape):
            out.append(item)
        elif isinstance(item, (list, tuple)):
            out.extend(_flatten(item))
        else:
            raise ValueError(f"expected a shape, got {item!r}")
    return out


def _csg(kind, shapes, minimum, material, name, scale, rotate, translate, flags):
    children = _flatten(shapes)
    missing = [s for s in shapes if isinstance(s, povfuncs.Missing)]
    # Names RayScript doesn't have: leave out what can't be made without them.
    if missing and (not children or kind == "intersection"
                    or (kind == "difference" and isinstance(shapes[0], povfuncs.Missing))):
        return povfuncs.Missing(kind)
    if len(children) < minimum:
        raise ValueError(f"{kind} needs at least {minimum} shape(s)")
    s = Shape(kind, children=children)
    return _finish(s, material, name, scale, rotate, translate, flags)


def union(*shapes, material=None, name=None, scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """Group shapes; inner surfaces are kept, as in POV-Ray."""
    return _csg("union", shapes, 1, material, name, scale, rotate, translate,
                (no_shadow, no_image, no_reflection))


def merge(*shapes, material=None, name=None, scale=None, rotate=None, translate=None,
          no_shadow=False, no_image=False, no_reflection=False):
    """Union with the inner surfaces removed (matters for glass)."""
    return _csg("merge", shapes, 1, material, name, scale, rotate, translate,
                (no_shadow, no_image, no_reflection))


def difference(*shapes, material=None, name=None, scale=None, rotate=None, translate=None,
               no_shadow=False, no_image=False, no_reflection=False):
    """The first shape with all following shapes cut away."""
    return _csg("difference", shapes, 1, material, name, scale, rotate, translate,
                (no_shadow, no_image, no_reflection))


def intersection(*shapes, material=None, name=None, scale=None, rotate=None, translate=None,
                 no_shadow=False, no_image=False, no_reflection=False):
    """Only the space inside all shapes."""
    return _csg("intersection", shapes, 1, material, name, scale, rotate, translate,
                (no_shadow, no_image, no_reflection))


# ---------------------------------------------------------------------------
# Camera, lights, background
# ---------------------------------------------------------------------------

CAMERA_TYPES = ("fisheye", "orthographic", "panoramic", "perspective", "spherical")
FALLOFFS = ("linear", "none", "quadratic")
IMAGE_TYPES = {".exr": 'OPEN_EXR', ".jpeg": 'JPEG', ".jpg": 'JPEG', ".png": 'PNG',
               ".tif": 'TIFF', ".tiff": 'TIFF', ".webp": 'WEBP'}
VIDEO_TYPES = {".mkv": 'MKV', ".mov": 'QUICKTIME', ".mp4": 'MPEG4'}  # H.264 video


class CameraSpec:
    def __init__(self, location, look_at, sky, kind="perspective", angle=DEFAULT_CAMERA_ANGLE,
                 width=None, aperture=0.0, focal_point=None):
        self.location, self.look_at, self.sky = location, look_at, sky
        self.kind, self.angle, self.width = kind, angle, width
        self.aperture, self.focal_point = aperture, focal_point
        self.vertical_angle = None


class LightSpec:
    def __init__(self, kind, location, point_at, color, power, size, angle=None, blend=None,
                 falloff=None, shadowless=False):
        self.kind, self.location, self.point_at = kind, location, point_at
        self.color, self.power, self.size = color, power, size
        self.angle, self.blend = angle, blend
        self.falloff, self.shadowless = falloff, shadowless


class WorldSpec:
    """kind: 'color', 'image', 'gradient' (sky_sphere) or 'sky'."""

    def __init__(self, kind="color", color=(0.0, 0.0, 0.0), strength=1.0, image=None,
                 rotation=0.0, stops=(), sun=None, lighting=True):
        self.kind, self.color, self.strength = kind, color, strength
        self.image, self.rotation, self.stops, self.sun = image, rotation, stops, sun
        self.lighting = lighting  # False: only seen, as POV-Ray's background without radiosity


class FogSpec:
    def __init__(self, distance, color, offset=None, altitude=1.0, up=(0.0, 1.0, 0.0)):
        self.distance, self.color = distance, color
        self.offset, self.altitude, self.up = offset, altitude, up  # ground fog when offset


class RainbowSpec:
    def __init__(self, direction, angle, width, stops):
        self.direction, self.angle, self.width, self.stops = direction, angle, width, stops


class RenderSpec:
    def __init__(self, width, height, samples, denoise, transparent, output, look,
                 indirect=True, motion_blur=0.0):
        self.width, self.height, self.samples = width, height, samples
        self.denoise, self.transparent, self.output = denoise, transparent, output
        self.look, self.indirect, self.motion_blur = look, indirect, motion_blur


def _light_color(color):
    if isinstance(color, patterns.Pattern):
        raise ValueError("this colour must be a colour, not a pattern")
    return patterns.parse_color(color)


def _falloff(value):
    if value is not None and value not in FALLOFFS:
        raise ValueError(f"falloff must be one of {', '.join(FALLOFFS)}")
    return value


def _aim(location, target, what):
    loc, aim = vec3(location, "location"), vec3(target, what)
    if (loc - aim).length < 1e-12:
        raise ValueError(f"{what} must differ from location")
    return loc, aim


def camera(location=(0, 0, 0), look_at=(0, 0, 1), *, type="perspective", angle=None,
           vertical_angle=None, width=None, sky=(0, 1, 0), aperture=0.0, focal_point=None):
    """The scene's camera; the last call wins.

    type: perspective, orthographic, fisheye, spherical or panoramic.
    angle: horizontal field of view (perspective, panoramic) or the fisheye's angle.
    vertical_angle: the perspective camera's field of view from top to bottom
    instead, so every image shape shows the same height.
    width: how much an orthographic camera sees across.
    aperture and focal_point give depth of field, as in POV-Ray.
    """
    if type not in CAMERA_TYPES:
        raise ValueError(f"camera type must be one of {', '.join(CAMERA_TYPES)}")
    if angle is None:
        angle = {"fisheye": 180.0, "panoramic": 180.0}.get(type, DEFAULT_CAMERA_ANGLE)
    angle = float(angle)
    limit = 360.0 if type in ("fisheye", "panoramic") else 180.0
    if not 0.0 < angle < limit + 1e-9:
        raise ValueError(f"camera angle must be between 0 and {limit:g} degrees")
    if type == "orthographic":
        width = _positive(width if width is not None else 10.0, "width")
    loc, target = _aim(location, look_at, "look_at")
    aperture = float(aperture)
    if aperture < 0:
        raise ValueError("aperture must be 0 or more")
    focus = vec3(focal_point, "focal_point") if focal_point is not None else None
    spec = CameraSpec(loc, target, vec3(sky, "sky"), type, angle, width, aperture, focus)
    if vertical_angle is not None and type == "perspective":
        spec.vertical_angle = float(vertical_angle)
        if not 0.0 < spec.vertical_angle < 180.0:
            raise ValueError("vertical_angle must be between 0 and 180 degrees")
    _current().camera = spec


def light(location, *, color=(1, 1, 1), power=1000.0, size=0.0, falloff=None,
          shadowless=False):
    """Point light. power is in watts; size softens the shadows."""
    _current().lights.append(LightSpec(
        "POINT", vec3(location, "location"), None, _light_color(color),
        float(power), max(float(size), 0.0), falloff=_falloff(falloff),
        shadowless=bool(shadowless)))


def spotlight(location, point_at, *, color=(1, 1, 1), power=1000.0, angle=45.0,
              blend=0.15, size=0.0, falloff=None, shadowless=False):
    """Spotlight. angle is the full cone angle; blend softens its edge (0-1)."""
    loc, target = _aim(location, point_at, "point_at")
    if not 0.0 < float(angle) <= 180.0:
        raise ValueError("spotlight angle must be between 0 and 180 degrees")
    _current().lights.append(LightSpec(
        "SPOT", loc, target, _light_color(color), float(power), max(float(size), 0.0),
        float(angle), min(max(float(blend), 0.0), 1.0), _falloff(falloff), bool(shadowless)))


def area_light(location, point_at, *, color=(1, 1, 1), power=1000.0, size=1.0,
               falloff=None, shadowless=False):
    """Rectangular area light facing point_at. size is a number or (width, height)."""
    loc, target = _aim(location, point_at, "point_at")
    if isinstance(size, (int, float)):
        dims = (_positive(size, "size"),) * 2
    else:
        w, h = size
        dims = (_positive(w, "width"), _positive(h, "height"))
    _current().lights.append(LightSpec(
        "AREA", loc, target, _light_color(color), float(power), dims,
        falloff=_falloff(falloff), shadowless=bool(shadowless)))


def sun(location, point_at=(0, 0, 0), *, color=(1, 1, 1), strength=3.0, angle=0.5,
        shadowless=False):
    """Parallel light shining from location towards point_at. angle softens shadows."""
    loc, target = _aim(location, point_at, "point_at")
    _current().lights.append(LightSpec(
        "SUN", loc, target, _light_color(color), float(strength), 0.0,
        max(float(angle), 0.0), shadowless=bool(shadowless)))


def background(color, *, strength=1.0, lighting=True):
    """Flat background colour. Default is black. It also lights the scene
    unless lighting=False (as POV-Ray's background, which is only seen)."""
    _current().world = WorldSpec("color", color=_light_color(color), strength=float(strength),
                                 lighting=bool(lighting))


def environment(path, *, strength=1.0, rotation=0.0):
    """Image (HDRI) background, path relative to the scene file. rotation is in degrees."""
    image = _current().resolve(path)
    if not os.path.isfile(image):
        raise ValueError(f"environment image not found: {path}")
    _current().world = WorldSpec("image", strength=float(strength), image=image,
                                 rotation=float(rotation))


def sky_sphere(color_map, *, strength=1.0, lighting=True):
    """Gradient sky as POV-Ray's sky_sphere with gradient y.

    color_map: [(height, colour), ...] with height 0 at the horizon and 1 straight up.
    Below the horizon the sky is mirrored. lighting=False: only seen, not lighting
    the scene, as in POV-Ray without radiosity.
    """
    stops = []
    for item in color_map:
        try:
            pos, color = item
        except (TypeError, ValueError):
            raise ValueError("color_map entries must be (height, colour)") from None
        stops.append((min(max(float(pos), 0.0), 1.0), _light_color(color)))
    if not stops:
        raise ValueError("color_map needs at least one colour")
    _current().world = WorldSpec("gradient", strength=float(strength), stops=tuple(sorted(stops)),
                                 lighting=bool(lighting))


def sky(sun=(1, 1, 1), *, strength=0.15):
    """Physically based daylight sky with a sun disc. sun points towards the sun."""
    d = vec3(sun, "sun")
    if d.length < 1e-12:
        raise ValueError("sun direction must not be zero")
    _current().world = WorldSpec("sky", strength=float(strength), sun=d.normalized())


def fog(distance, *, color=(0.8, 0.8, 0.8), ground=None, altitude=1.0, up=(0, 1, 0)):
    """POV-Ray's fog: things fade towards color with distance (about 63% at distance).
    ground: a height, for ground fog (POV-Ray's fog_type 2 with fog_offset): full
    below it and thinning above, to a quarter at altitude above it."""
    u = vec3(up, "up")
    if u.length < 1e-12:
        raise ValueError("up must not be zero")
    _current().fog = FogSpec(_positive(distance, "distance"), _light_color(color),
                             None if ground is None else float(ground),
                             _positive(altitude, "altitude"), tuple(u.normalized()))


def rainbow(direction, *, angle=42.0, width=5.0, color_map=None):
    """POV-Ray's rainbow: a ring of colour in the sky, angle degrees around the
    direction the light travels (from the sun, through the viewer). color_map
    runs across its width, from inside to outside; a fourth number in a colour
    is how much it lets through (transmit)."""
    d = vec3(direction, "direction")
    if d.length < 1e-12:
        raise ValueError("direction must not be zero")
    stops = []
    for item in color_map or [(0.0, (1, 0, 0, 0.5)), (0.25, (1, 1, 0, 0.5)),
                              (0.5, (0, 1, 0, 0.5)), (0.75, (0, 0, 1, 0.5)),
                              (1.0, (1, 0, 1, 0.5))]:
        try:
            pos, color, *amounts = item   # (position, colour[, filter, transmit])
        except (TypeError, ValueError):
            raise ValueError("color_map entries must be (position, colour)") from None
        if amounts:
            rgb, through = tuple(float(c) for c in tuple(color)[:3]), max(map(float, amounts))
        elif isinstance(color, patterns.PovColor):
            rgb, through = tuple(color), max(color.filter, color.transmit)
        elif isinstance(color, (int, float)):
            rgb, through = (float(color),) * 3, 0.0
        else:
            parts = tuple(float(c) for c in color)
            rgb, through = parts[:3], (parts[3] if len(parts) > 3 else 0.0)
        stops.append((min(max(float(pos), 0.0), 1.0), rgb, min(max(through, 0.0), 1.0)))
    if not stops:
        raise ValueError("color_map needs at least one colour")
    _current().rainbow = RainbowSpec(tuple(d.normalized()), float(angle),
                                     _positive(width, "width"), tuple(sorted(stops)))


LOOKS = {"agx": 'AgX', "filmic": 'Filmic', "raw": 'Raw', "standard": 'Standard'}


def render(width=None, height=None, *, samples=None, denoise=None, transparent=None,
           output=None, look=None, indirect=True, motion_blur=0.0):
    """Render settings. output is the image file, relative to the scene file;
    for an animation, frames are numbered after its name, or it is a video
    (.mp4, .mov or .mkv).
    look: "agx" (Blender's default, soft highlights), "filmic", "standard"
    (plain colours, as POV-Ray) or "raw" (no gamma, as POV-Ray scenes without
    assumed_gamma). indirect=False: no light bouncing between surfaces, as
    POV-Ray without radiosity. motion_blur: in an animation, how long the
    shutter is open, in frames (0.5 is a film camera's); moving shapes, lights
    and the camera blur. Other settings not given keep their values in Blender.
    """
    if look is not None and look not in LOOKS:
        raise ValueError(f"look must be one of {', '.join(LOOKS)}")
    out = None
    if output is not None:
        out = _current().resolve(output)
        if os.path.splitext(out)[1].lower() not in IMAGE_TYPES | VIDEO_TYPES:
            raise ValueError("output must end in "
                             f"{', '.join(sorted(IMAGE_TYPES | VIDEO_TYPES))}")
    ctx = _current()
    if ctx.namespace is not None:  # POV-Ray's image_width and image_height from here on
        if width is not None:
            ctx.namespace["image_width"] = int(width)
        if height is not None:
            ctx.namespace["image_height"] = int(height)
    ctx.render = RenderSpec(
        int(_positive(width, "width")) if width is not None else None,
        int(_positive(height, "height")) if height is not None else None,
        int(_positive(samples, "samples")) if samples is not None else None,
        None if denoise is None else bool(denoise),
        None if transparent is None else bool(transparent),
        out, look, bool(indirect), max(float(motion_blur), 0.0))


class AnimationSpec:
    def __init__(self, first, last, fps, clock, cyclic):
        self.first, self.last, self.fps = first, last, fps
        self.clock, self.cyclic = clock, cyclic

    def clock_at(self, frame):
        """POV-Ray's clock for a frame: from the first clock value to the last."""
        start, end = self.clock
        steps = self.last - self.first + (1 if self.cyclic else 0)
        if steps <= 0:
            return start
        return start + (frame - self.first) * (end - start) / steps


def clock_values(spec, frame):
    """The names POV-Ray gives a scene for one frame."""
    if spec is None:
        return {"clock": 0.0, "clock_delta": 0.0, "clock_on": False, "frame_number": 0,
                "initial_clock": 0.0, "final_clock": 0.0, "initial_frame": 0,
                "final_frame": 0}
    frame = min(max(int(frame), spec.first), spec.last)
    return {"clock": spec.clock_at(frame),
            "clock_delta": spec.clock_at(spec.first + 1) - spec.clock_at(spec.first),
            "clock_on": True, "frame_number": frame,
            "initial_clock": spec.clock[0], "final_clock": spec.clock[1],
            "initial_frame": spec.first, "final_frame": spec.last}


def animation(frames, *, fps=24, clock=(0.0, 1.0), first=1, cyclic=False):
    """Make the scene an animation of frames frames, as POV-Ray's animation
    options. clock goes from clock[0] on the first frame to clock[1] on the
    last (cyclic=True: the last frame stops one step short, for loops).
    frame_number counts from first."""
    frames = int(frames)
    if frames < 1:
        raise ValueError("frames must be at least 1")
    try:
        start, end = (float(c) for c in clock)
    except (TypeError, ValueError):
        raise ValueError("clock must be two numbers: (start, end)") from None
    ctx = _current()
    ctx.animation = AnimationSpec(int(first), int(first) + frames - 1,
                                  _positive(fps, "fps"), (start, end), bool(cyclic))
    if ctx.namespace is not None:  # clock and frame_number from here on
        ctx.namespace.update(clock_values(ctx.animation, ctx.frame))


class Spline:
    """A path through values at given times, as POV-Ray's spline { }: call it
    with a time to get the value there."""

    def __init__(self, times, values, kind):
        self.times, self.values, self.kind = times, values, kind
        if kind == "natural":
            self._second = _natural_second_derivatives(times, values)

    def __call__(self, t):
        ts, vs, kind = self.times, self.values, self.kind
        lo = 1 if kind in ("cubic", "quadratic") and len(ts) > 3 else 0
        hi = len(ts) - 2 if kind == "cubic" and len(ts) > 3 else len(ts) - 1
        t = min(max(float(t), ts[lo]), ts[hi])
        i = lo
        while i < hi - 1 and t > ts[i + 1]:
            i += 1
        t0, t1 = ts[i], ts[i + 1]
        u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
        a, b = vs[i], vs[i + 1]
        if kind == "linear" or len(ts) < 3:
            out = [x + (y - x) * u for x, y in zip(a, b)]
        elif kind == "natural":
            h = t1 - t0
            m0, m1 = self._second[i], self._second[i + 1]
            ua, ub = 1.0 - u, u
            out = [ua * x + ub * y + ((ua ** 3 - ua) * p + (ub ** 3 - ub) * q) * h * h / 6.0
                   for x, y, p, q in zip(a, b, m0, m1)]
        elif kind == "quadratic":
            prev = vs[i - 1] if i > 0 else a
            m = [(p + x) / 2 for p, x in zip(prev, a)]
            n = [(x + y) / 2 for x, y in zip(a, b)]
            out = [(1 - u) ** 2 * p + 2 * (1 - u) * u * x + u * u * q for p, x, q in zip(m, a, n)]
            out = [x + (y - x) * u for x, y in zip(a, b)] if i == 0 else out
        else:  # cubic: through every point but the first and last, which shape it
            p0 = vs[i - 1] if i > 0 else a
            p3 = vs[i + 2] if i + 2 < len(vs) else b
            u2, u3 = u * u, u * u * u
            out = [0.5 * (2 * x + (-p + y) * u + (2 * p - 5 * x + 4 * y - q) * u2
                          + (-p + 3 * x - 3 * y + q) * u3) for p, x, y, q in zip(p0, a, b, p3)]
        return out[0] if self._scalar else PovVector(out)


def _natural_second_derivatives(ts, vs):
    n, dims = len(ts), len(vs[0])
    out = [[0.0] * dims for _ in range(n)]
    for d in range(dims):
        y = [v[d] for v in vs]
        u, m = [0.0] * n, [0.0] * n
        for i in range(1, n - 1):
            sig = (ts[i] - ts[i - 1]) / (ts[i + 1] - ts[i - 1])
            p = sig * m[i - 1] + 2.0
            m[i] = (sig - 1.0) / p
            dy = ((y[i + 1] - y[i]) / (ts[i + 1] - ts[i])
                  - (y[i] - y[i - 1]) / (ts[i] - ts[i - 1]))
            u[i] = (6.0 * dy / (ts[i + 1] - ts[i - 1]) - sig * u[i - 1]) / p
        for i in range(n - 2, -1, -1):
            m[i] = m[i] * m[i + 1] + u[i]
        for i in range(n):
            out[i][d] = m[i]
    return out


SPLINE_KINDS = ("cubic", "linear", "natural", "quadratic")


def spline(points, kind="linear"):
    """A path through (time, value) points, as POV-Ray's spline: s = spline(...)
    then s(t). Values are numbers or vectors. kind: linear, quadratic, cubic
    (the first and last points only shape it) or natural (smooth through all)."""
    if kind not in SPLINE_KINDS:
        raise ValueError(f"kind must be one of {', '.join(SPLINE_KINDS)}")
    pts = sorted(((float(t), v) for t, v in points), key=lambda p: p[0])
    if len(pts) < 2:
        raise ValueError("a spline needs at least 2 points")
    scalar = all(isinstance(v, (int, float)) for _, v in pts)
    values = [(float(v),) if scalar else tuple(float(c) for c in v) for _, v in pts]
    s = Spline([t for t, _ in pts], values, kind)
    s._scalar = scalar
    return s


def default(*, finish=None, interior=None):
    """POV-Ray's #default: the finish (and interior) of every texture() that
    doesn't give one; a finish() gets what it leaves out from the default."""
    if finish is not None and not isinstance(finish, materials.Finish):
        raise ValueError("default finish must be a finish()")
    if interior is not None and not isinstance(interior, materials.Interior):
        raise ValueError("default interior must be an interior()")
    if finish is not None:
        materials.set_default_finish(finish)
    if interior is not None:
        materials.set_default_interior(interior)


def settings(*, segments=None, falloff=None):
    """Global options.

    segments: mesh resolution of round shapes (default 64).
    falloff: how all lights fade with distance unless they say otherwise:
    quadratic (as in reality, default), linear or none (as POV-Ray's default lights).
    """
    if segments is not None:
        _current().segments = _segments(segments)
    if falloff is not None:
        _current().falloff = _falloff(falloff)


# ---------------------------------------------------------------------------
# Randomness (as POV-Ray's seed/rand)
# ---------------------------------------------------------------------------

class _PovRandom(random.Random):
    """POV-Ray's random stream, so seed(n) and rand() give the same numbers as
    in POV-Ray."""

    def __init__(self, n):
        self._next = int(n) & 0xFFFFFFFF
        super().__init__(0)

    def seed(self, *args, **kwargs):
        pass  # the stream starts at its own seed

    def random(self):
        self._next = (self._next * 1812433253 + 12345) & 0xFFFFFFFF
        return self._next / 0xFFFFFFFF


def seed(n):
    """A random stream; the same seed gives the same numbers on every build,
    the same as POV-Ray's seed() and rand()."""
    return _PovRandom(n)


def rand(stream):
    """Next number in [0, 1) from a stream made by seed()."""
    return stream.random()


class PovVector(Vector):
    """A vector that does maths as in POV-Ray: a number counts as that number
    on every axis, and * and / work axis by axis."""

    def _other(self, other):
        if isinstance(other, (int, float)):
            return Vector((float(other),) * len(self))
        if isinstance(other, (tuple, list, Vector)) and len(other) == len(self):
            return Vector(other)
        return None

    def _pair(self, other, op):
        o = self._other(other)
        if o is None:
            return NotImplemented
        return PovVector(op(a, b) for a, b in zip(self, o))

    def __add__(self, other):
        return self._pair(other, lambda a, b: a + b)

    def __radd__(self, other):
        return self._pair(other, lambda a, b: b + a)

    def __sub__(self, other):
        return self._pair(other, lambda a, b: a - b)

    def __rsub__(self, other):
        return self._pair(other, lambda a, b: b - a)

    def __mul__(self, other):
        return self._pair(other, lambda a, b: a * b)

    def __rmul__(self, other):
        return self._pair(other, lambda a, b: b * a)

    def __truediv__(self, other):
        return self._pair(other, lambda a, b: a / b)

    def __rtruediv__(self, other):
        return self._pair(other, lambda a, b: b / a)

    def __neg__(self):
        return PovVector(-a for a in self)

    def __pos__(self):
        return PovVector(self)


def vec(*values):
    """A vector that supports arithmetic: vec(1, 2, 3) or vec((1, 2, 3))."""
    if len(values) == 1:
        values = values[0]
        if isinstance(values, povfuncs.Missing):
            return values
        values = tuple(values)
    if _has_missing(values):
        return povfuncs.Missing("vec")
    return PovVector(values)


# ---------------------------------------------------------------------------
# Namespace for scene files
# ---------------------------------------------------------------------------

def namespace():
    """Names available in a scene file (Python built-ins are there as well)."""
    ns = {
        # Shapes and CSG
        "bicubic_patch": bicubic_patch, "blender_object": blender_object, "blob": blob,
        "blob_cylinder": blob_cylinder, "blob_sphere": blob_sphere, "box": box, "cone": cone,
        "cylinder": cylinder, "difference": difference, "disc": disc,
        "height_field": height_field, "intersection": intersection, "isosurface": isosurface,
        "julia_fractal": julia_fractal, "lathe": lathe, "lemon": lemon, "ovus": ovus, "parametric": parametric,
        "poly": poly,
        "merge": merge, "mesh": mesh, "mesh2": mesh2, "plane": plane, "polygon": polygon,
        "prism": prism, "sor": sor, "sphere": sphere, "sphere_sweep": sphere_sweep,
        "superellipsoid": superellipsoid, "text": text, "torus": torus,
        "triangle": triangle, "union": union,
        # Camera, lights, background, settings
        "area_light": area_light, "background": background, "camera": camera,
        "default": default, "environment": environment, "fog": fog, "rainbow": rainbow, "light": light, "render": render,
        "settings": settings, "sky": sky, "sky_sphere": sky_sphere,
        "spotlight": spotlight, "sun": sun,
        # Materials
        "emissive": materials.emissive, "finish": materials.finish,
        "glass": materials.glass, "interior": materials.interior,
        "material": materials.material, "matte": materials.matte, "media": materials.media,
        "metal": materials.metal, "plastic": materials.plastic, "texture": materials.texture, "texture_map": materials.texture_map,
        "pov_highlight_level": materials.pov_highlight_level,
        "pov_highlight_roughness": materials.pov_highlight_roughness,
        # Randomness and vectors (x, y, z as in POV-Ray)
        "rand": rand, "seed": seed, "vec": vec,
        "matrix": matrix, "transform": transform,
        "animation": animation, "spline": spline,
        "x": PovVector((1, 0, 0)), "y": PovVector((0, 1, 0)), "z": PovVector((0, 0, 1)),
    }
    ns.update(patterns.PATTERNS)          # agate, bozo, ..., wood
    ns.update(povfuncs.FUNCTIONS)         # frange, vrotate, select, ... as in POV-Ray
    ns.update(colors_inc.COLORS)          # Red, White, Gray50, ... as in colors.inc
    ns.update(textures_inc.TEXTURES)      # Gold_Metal, Glass3, Jade, ... as in textures.inc
    from . import shapes_inc
    ns.update(shapes_inc.shapes())        # Cube, Cylinder_Y, Hyperboloid_Y, ... as in shapes.inc
    ns["pi"], ns["tau"] = math.pi, math.tau
    ns.update(implicit.function_namespace())  # sin, cos, ..., min, max, f_noise3d: also on grids
    ns.update(clock_values(None, 0))      # clock, frame_number... set for each frame
    ns.update(image_width=640, image_height=480)  # set from the render size for each build
    return tolerant(ns)


def tolerant(ns):
    """Names whose functions leave out what is made from a missing name."""
    # CSG leaves out missing parts itself; Missing is the placeholder.
    keep = {"difference", "intersection", "merge", "union", "Missing", "vec"}
    for name, value in ns.items():
        if name not in keep and isinstance(value, types.FunctionType):
            ns[name] = _skip_missing(value)
    return ns
