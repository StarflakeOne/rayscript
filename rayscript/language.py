"""The RayScript scene language: POV-Ray-style functions for Python scene files.

Calling these functions only describes the scene. The builder turns the
description into Blender objects once the whole file has run without errors,
so a broken file never leaves a half-built scene behind.

All coordinates are in POV-Ray's system (y up, z into the screen) and all
angles are in degrees.
"""

import math
import os
import random

import bpy
from mathutils import Matrix, Vector

from . import colors_inc, materials, patterns, povfuncs, sources, splines, textures_inc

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
        self.render = None
        self.segments = DEFAULT_SEGMENTS
        self.falloff = "quadratic"
        self.base_dir = ""  # folder of the scene file running right now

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
        s = self._copy()
        s.matrix = Matrix.Translation(vec3(offset, "translate")) @ s.matrix
        return s

    def rotate(self, angles):
        s = self._copy()
        s.matrix = _rotation_matrix(angles) @ s.matrix
        return s

    def scale(self, amount):
        s = self._copy()
        s.matrix = _scale_matrix(amount) @ s.matrix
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


class CameraSpec:
    def __init__(self, location, look_at, sky, kind="perspective", angle=DEFAULT_CAMERA_ANGLE,
                 width=None, aperture=0.0, focal_point=None):
        self.location, self.look_at, self.sky = location, look_at, sky
        self.kind, self.angle, self.width = kind, angle, width
        self.aperture, self.focal_point = aperture, focal_point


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
    def __init__(self, distance, color):
        self.distance, self.color = distance, color


class RenderSpec:
    def __init__(self, width, height, samples, denoise, transparent, output, look):
        self.width, self.height, self.samples = width, height, samples
        self.denoise, self.transparent, self.output = denoise, transparent, output
        self.look = look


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
           width=None, sky=(0, 1, 0), aperture=0.0, focal_point=None):
    """The scene's camera; the last call wins.

    type: perspective, orthographic, fisheye, spherical or panoramic.
    angle: horizontal field of view (perspective, panoramic) or the fisheye's angle.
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
    _current().camera = CameraSpec(loc, target, vec3(sky, "sky"), type, angle, width,
                                   aperture, focus)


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


def fog(distance, *, color=(0.8, 0.8, 0.8)):
    """POV-Ray's fog: things fade towards color with distance (about 63% at distance)."""
    _current().fog = FogSpec(_positive(distance, "distance"), _light_color(color))


LOOKS = {"agx": 'AgX', "filmic": 'Filmic', "standard": 'Standard'}


def render(width=None, height=None, *, samples=None, denoise=None, transparent=None,
           output=None, look=None):
    """Render settings. output is the image file, relative to the scene file.
    look: "agx" (Blender's default, soft highlights), "filmic" or "standard"
    (plain colours, as POV-Ray). Settings not given keep their values in Blender.
    """
    if look is not None and look not in LOOKS:
        raise ValueError(f"look must be one of {', '.join(LOOKS)}")
    out = None
    if output is not None:
        out = _current().resolve(output)
        if os.path.splitext(out)[1].lower() not in IMAGE_TYPES:
            raise ValueError(f"output must end in {', '.join(sorted(IMAGE_TYPES))}")
    _current().render = RenderSpec(
        int(_positive(width, "width")) if width is not None else None,
        int(_positive(height, "height")) if height is not None else None,
        int(_positive(samples, "samples")) if samples is not None else None,
        None if denoise is None else bool(denoise),
        None if transparent is None else bool(transparent),
        out, look)


def default(*, finish=None):
    """POV-Ray's #default: the finish for every texture() that doesn't give one."""
    if finish is not None and not isinstance(finish, materials.Finish):
        raise ValueError("default finish must be a finish()")
    materials.set_default_finish(finish)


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

def seed(n):
    """A random stream; the same seed gives the same numbers on every build."""
    return random.Random(n)


def rand(stream):
    """Next number in [0, 1) from a stream made by seed()."""
    return stream.random()


def vec(*values):
    """A vector that supports arithmetic: vec(1, 2, 3) or vec((1, 2, 3))."""
    if len(values) == 1:
        values = tuple(values[0])
    return Vector(values)


# ---------------------------------------------------------------------------
# Namespace for scene files
# ---------------------------------------------------------------------------

def namespace():
    """Names available in a scene file (Python built-ins are there as well)."""
    ns = {
        # Shapes and CSG
        "blender_object": blender_object, "box": box, "cone": cone,
        "cylinder": cylinder, "difference": difference, "disc": disc,
        "height_field": height_field, "intersection": intersection, "lathe": lathe,
        "merge": merge, "mesh": mesh, "mesh2": mesh2, "plane": plane, "polygon": polygon,
        "prism": prism, "sor": sor, "sphere": sphere, "sphere_sweep": sphere_sweep,
        "superellipsoid": superellipsoid, "text": text, "torus": torus,
        "triangle": triangle, "union": union,
        # Camera, lights, background, settings
        "area_light": area_light, "background": background, "camera": camera,
        "default": default, "environment": environment, "fog": fog, "light": light, "render": render,
        "settings": settings, "sky": sky, "sky_sphere": sky_sphere,
        "spotlight": spotlight, "sun": sun,
        # Materials
        "emissive": materials.emissive, "finish": materials.finish,
        "glass": materials.glass, "interior": materials.interior,
        "material": materials.material, "matte": materials.matte, "media": materials.media,
        "metal": materials.metal, "plastic": materials.plastic, "texture": materials.texture,
        # Randomness and vectors (x, y, z as in POV-Ray)
        "rand": rand, "seed": seed, "vec": vec,
        "x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1)),
    }
    ns.update(patterns.PATTERNS)          # agate, bozo, ..., wood
    ns.update(povfuncs.FUNCTIONS)         # frange, vrotate, select, ... as in POV-Ray
    ns.update(colors_inc.COLORS)          # Red, White, Gray50, ... as in colors.inc
    ns.update(textures_inc.TEXTURES)      # Gold_Metal, Glass3, Jade, ... as in textures.inc
    from . import shapes_inc
    ns.update(shapes_inc.shapes())        # Cube, Cylinder_Y, Hyperboloid_Y, ... as in shapes.inc
    for fn in ("acos", "asin", "atan", "atan2", "ceil", "cos", "degrees", "exp", "floor",
               "hypot", "log", "pi", "radians", "sin", "sqrt", "tan", "tau"):
        ns[fn] = getattr(math, fn)
    return ns
