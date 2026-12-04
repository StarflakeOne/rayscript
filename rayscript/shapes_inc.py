"""Shapes from POV-Ray's shapes.inc.

POV-Ray's infinite quadrics (cylinders, cones, paraboloids, hyperboloids) are
cut off far away, so they work in CSG as they do in POV-Ray.
"""

import math

from . import language

FAR = 1000.0      # how far the "infinite" shapes reach
CURVE_REACH = 100.0
STEPS = 96


def _revolved(points):
    """A closed solid spun around y from (radius, height) points."""
    return language.Shape("lathe", {"points": tuple(points), "spline": "linear",
                                    "segments": None, "cap": True})


def _turned(shape, axis):
    """Shapes are made along y; turn them to lie along x or z."""
    if axis == "x":
        return shape.rotate((0, 0, -90))
    if axis == "z":
        return shape.rotate((90, 0, 0))
    return shape


def _hyperboloid():
    ys = [-CURVE_REACH + 2 * CURVE_REACH * i / STEPS for i in range(STEPS + 1)]
    return _revolved([(math.sqrt(1 + y * y), y) for y in ys])


def _paraboloid():
    ys = [CURVE_REACH * (i / STEPS) ** 2 for i in range(STEPS + 1)]
    return _revolved([(math.sqrt(y), y) for y in ys])


def _double_cone():
    return language.union(language.cone((0, 0, 0), 0, (0, FAR, 0), FAR),
                          language.cone((0, 0, 0), 0, (0, -FAR, 0), FAR))


def shapes():
    out = {
        "Cube": language.box((-1, -1, -1), (1, 1, 1)),
        "Sphere": language.sphere((0, 0, 0), 1),
        "Ellipsoid": language.sphere((0, 0, 0), 1),
        "Plane_XY": language.plane((0, 0, 1), 0),
        "Plane_XZ": language.plane((0, 1, 0), 0),
        "Plane_YZ": language.plane((1, 0, 0), 0),
        "Hyperboloid": _hyperboloid(),
        "Paraboloid": _paraboloid(),
    }
    for axis in "XYZ":
        a = axis.lower()
        out[f"Cylinder_{axis}"] = _turned(language.cylinder((0, -FAR, 0), (0, FAR, 0), 1), a)
        out[f"Disk_{axis}"] = _turned(language.cylinder((0, -1, 0), (0, 1, 0), 1), a)
        out[f"Cone_{axis}"] = _turned(_double_cone(), a)
        out[f"QCone_{axis}"] = out[f"Cone_{axis}"]
        out[f"Hyperboloid_{axis}"] = _turned(_hyperboloid(), a)
        out[f"Paraboloid_{axis}"] = _turned(_paraboloid(), a)
    return out
