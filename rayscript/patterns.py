"""Colours and POV-Ray's patterns.

A pattern turns a point into a value from 0 to 1. With a color_map it gives a
colour (a pigment); with an amount it gives bumps (a normal). Patterns are
plain descriptions; shading.py turns them into Cycles nodes.
"""

import os
from dataclasses import dataclass, replace

BLACK = (0.0, 0.0, 0.0)
WHITE = (1.0, 1.0, 1.0)
DEFAULT_COLOR_MAP = ((0.0, BLACK), (1.0, WHITE))

IMAGE_MAPS = ("cylindrical", "planar", "spherical")


# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------

def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


class PovColor(tuple):
    """A colour (r, g, b) that also has POV-Ray's filter and transmit, as a
    declared rgbf or rgbt colour. c[3] is the filter and c[4] the transmit."""

    def __new__(cls, rgb, filter=0.0, transmit=0.0):
        self = super().__new__(cls, (float(c) for c in tuple(rgb)[:3]))
        self.filter, self.transmit = float(filter), float(transmit)
        return self

    def __getitem__(self, index):
        if index == 3:
            return self.filter
        if index == 4:
            return self.transmit
        return super().__getitem__(index)


def pov_color(rgb, filter=0.0, transmit=0.0):
    """A colour with filter and transmit, as POV-Ray's rgbf, rgbt and rgbft."""
    return PovColor(parse_color(rgb), filter, transmit)


def parse_color(value):
    """(r, g, b) in linear 0-1 (as POV-Ray), a gray number, or an sRGB hex string."""
    if type(value).__name__ == "Missing":  # a name from a POV-Ray include file
        return (0.8, 0.8, 0.8)
    if isinstance(value, (int, float)):
        v = float(value)
        return (v, v, v)
    if isinstance(value, str):
        s = value.lstrip("#")
        if len(s) != 6:
            raise ValueError(f"colour {value!r} must be a hex string like '#rrggbb'")
        try:
            rgb = [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        except ValueError:
            raise ValueError(f"colour {value!r} is not a valid hex string") from None
        return tuple(round(_srgb_to_linear(c), 6) for c in rgb)
    try:
        r, g, b = (float(c) for c in value[:3])
    except (TypeError, ValueError):
        raise ValueError(f"colour {value!r} must be (r, g, b), a number or '#rrggbb'") from None
    return (r, g, b)


def parse_pigment(value):
    """A colour or a pattern."""
    return value if isinstance(value, Pattern) else parse_color(value)


# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Pattern:
    kind: str
    params: tuple = ()                 # (name, value) pairs, sorted
    color_map: tuple = DEFAULT_COLOR_MAP
    constant: bool = False             # colour_map steps instead of blends
    turbulence: float = 0.0
    octaves: int = 6
    omega: float = 0.5
    lambda_: float = 2.0
    scale: tuple = (1.0, 1.0, 1.0)
    rotate: tuple = (0.0, 0.0, 0.0)
    translate: tuple = (0.0, 0.0, 0.0)
    amount: float = 0.5                # strength when used as a normal
    transforms: tuple = ()             # more ("scale"|"rotate"|"translate", xyz), in order
    clear_map: tuple = ()              # (position, filter, transmit) per colour map stop

    def moved(self, op, value):
        """The pattern with one more transformation ("scale", "rotate" or
        "translate") after its own, as a second transform in POV-Ray."""
        v = _vec3(value, op)
        if op == "scale" and any(abs(c) < 1e-12 for c in v):
            raise ValueError("pattern scale must not be 0")
        if op not in ("scale", "rotate", "translate"):
            raise ValueError(f"unknown transformation {op}")
        params = self.params
        if any(k in ("pigment_map", "normal_map") for k, _ in params):
            # Map entries move with the pattern, as in POV-Ray.
            params = tuple((k, tuple((pos, e.moved(op, value) if isinstance(e, Pattern) else e)
                                     for pos, e in val))
                           if k in ("pigment_map", "normal_map") else (k, val)
                           for k, val in params)
        return replace(self, transforms=self.transforms + ((op, v),), params=params)

    def param(self, name, default=None):
        return dict(self.params).get(name, default)

    @property
    def first_color(self):
        """A single colour for Blender's solid view."""
        return self.color_map[len(self.color_map) // 2][1] if self.color_map else WHITE


def _vec3(value, what):
    if isinstance(value, (int, float)):
        return (float(value),) * 3
    try:
        x, y, z = (float(c) for c in value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a number or three numbers") from None
    return (x, y, z)


def _color_map(color_map):
    return _color_map_parts(color_map)[0]


def _color_map_parts(color_map):
    """(stops, clear): the colour map's (position, colour) stops and, when any
    stop is see-through, (position, filter, transmit) for each, as in POV-Ray's
    color_map. An entry is (position, colour), (position, colour, transmit) or
    (position, colour, filter, transmit)."""
    if color_map is None:
        return DEFAULT_COLOR_MAP, ()
    stops = []
    for item in color_map:
        try:
            pos, color, *rest = item
        except (TypeError, ValueError):
            raise ValueError("color_map entries must be (position, colour)") from None
        amounts = [min(max(float(v), 0.0), 1.0) for v in rest[:2]]
        if not amounts and isinstance(color, PovColor):
            amounts = [color.filter, color.transmit]
        filt, trans = (0.0, amounts[0]) if len(amounts) == 1 else (tuple(amounts) or (0.0, 0.0))
        stops.append((min(max(float(pos), 0.0), 1.0), parse_color(color), filt, trans))
    if not stops:
        raise ValueError("color_map needs at least one colour")
    stops.sort(key=lambda st: st[0])
    clear = tuple((p, f, t) for p, _, f, t in stops) if any(f or t for *_, f, t in stops) else ()
    return tuple((p, col) for p, col, _, _ in stops), clear


def _blend_map(stops, what):
    """pigment_map and normal_map: (position, pigment or pattern) stops, sorted."""
    out = []
    for item in stops:
        try:
            pos, value = item
        except (TypeError, ValueError):
            raise ValueError(f"{what} entries must be (position, {what[:-4]})") from None
        if type(value).__name__ == "Missing":
            value = WHITE if what == "pigment_map" else None
        elif value is None and what == "normal_map":
            pass  # a flat entry
        elif not isinstance(value, Pattern):
            if what == "normal_map":
                raise ValueError("normal_map entries must be patterns, such as bumps(0.5)")
            value = parse_color(value)
        out.append((min(max(float(pos), 0.0), 1.0), value))
    if not out:
        raise ValueError(f"{what} needs at least one entry")
    return tuple(sorted(out, key=lambda st: st[0]))


def _pattern(kind, color_map=None, *, turbulence=0.0, octaves=6, omega=0.5, lambda_=2.0,
             scale=1.0, rotate=(0, 0, 0), translate=(0, 0, 0), amount=0.5,
             constant=False, pigment_map=None, normal_map=None, **params):
    if any(abs(c) < 1e-12 for c in _vec3(scale, "scale")):
        raise ValueError("pattern scale must not be 0")
    if pigment_map is not None:
        params["pigment_map"] = _blend_map(pigment_map, "pigment_map")
    if normal_map is not None:
        params["normal_map"] = _blend_map(normal_map, "normal_map")
    if params.get("repeat") is not None:
        # warp { repeat }: the pattern repeats every so far along one axis.
        params["repeat"] = _vec3(params["repeat"], "repeat")
        for k in ("repeat_offset", "repeat_flip"):
            if params.get(k) is not None:
                params[k] = _vec3(params[k], k)
    stops, clear = _color_map_parts(color_map)
    return Pattern(
        kind=kind, params=tuple(sorted(params.items())), color_map=stops, clear_map=clear,
        constant=constant, turbulence=max(float(turbulence), 0.0), octaves=max(int(octaves), 1),
        omega=float(omega), lambda_=float(lambda_), scale=_vec3(scale, "scale"),
        rotate=_vec3(rotate, "rotate"), translate=_vec3(translate, "translate"),
        amount=float(amount))


_COMMON = """
    Every pattern also takes color_map=[(position, colour), ...], turbulence,
    octaves, omega, lambda_, scale, rotate, translate, and amount (its strength
    when used as normal=).
"""


def agate(color_map=None, **kw):
    """Swirling bands, as agate stone."""
    return _pattern("agate", color_map, **kw)


def bozo(color_map=None, **kw):
    """Smooth random blobs (noise). Also called spotted."""
    return _pattern("bozo", color_map, **kw)


def brick(color1=(1, 1, 1), color2=(0.6, 0.2, 0.15), *, brick_size=(0.75, 0.25),
          mortar=0.02, **kw):
    """Bricks (color2) in mortar (color1), in the x-y plane, as POV-Ray's brick."""
    width, height = brick_size
    return _pattern("brick", ((0.0, color2), (1.0, color1)), constant=True,
                    brick_width=float(width), brick_height=float(height),
                    mortar=float(mortar), **kw)


def bumps(amount=0.5, **kw):
    """Random bumps; as a pigment it looks like bozo."""
    return _pattern("bumps", kw.pop("color_map", None), amount=amount, **kw)


def checker(color1=(1, 1, 1), color2=(0, 0, 0), size=1.0, **kw):
    """Alternating cubes of two colours."""
    if size <= 0:
        raise ValueError("checker size must be greater than 0")
    return _pattern("checker", ((0.0, color2), (1.0, color1)), constant=True,
                    size=float(size), **kw)


def crackle(color_map=None, **kw):
    """Cells with cracks between them, as dried mud or cobblestones."""
    return _pattern("crackle", color_map, **kw)


def cylindrical(color_map=None, **kw):
    """1 on the y axis, fading to 0 at distance 1."""
    return _pattern("cylindrical", color_map, **kw)


def dents(amount=0.5, **kw):
    """Dents, as hammered metal."""
    return _pattern("dents", kw.pop("color_map", None), amount=amount, **kw)


def gradient(axis=(0, 1, 0), color_map=None, **kw):
    """Bands along axis, repeating every unit."""
    return _pattern("gradient", color_map, axis=_vec3(axis, "axis"), **kw)


def granite(color_map=None, **kw):
    """Fine, sharp noise, as granite."""
    return _pattern("granite", color_map, **kw)


def image_map(path, *, map_type="planar", interpolate=True, **kw):
    """An image as a pigment. planar: in the x-y plane, 0 to 1, repeating;
    spherical and cylindrical: wrapped around the y axis."""
    from . import language  # the scene file's folder
    if map_type not in IMAGE_MAPS:
        raise ValueError(f"map_type must be one of {', '.join(IMAGE_MAPS)}")
    full = language.resolve_path(path)
    if not os.path.isfile(full):
        raise ValueError(f"image not found: {path}")
    return _pattern("image_map", None, path=full, map_type=map_type,
                    interpolate=bool(interpolate), **kw)


def leopard(color_map=None, **kw):
    """Regular spots."""
    return _pattern("leopard", color_map, **kw)


def marble(color_map=None, **kw):
    """Bands along x that turbulence turns into veins."""
    return _pattern("marble", color_map, **kw)


def onion(color_map=None, **kw):
    """Shells around the origin."""
    return _pattern("onion", color_map, **kw)


def radial(color_map=None, *, frequency=1, **kw):
    """Slices around the y axis."""
    return _pattern("radial", color_map, frequency=float(frequency), **kw)


def ripples(amount=0.5, *, frequency=1.0, phase=0.0, **kw):
    """Rings spreading from the origin, as on water."""
    return _pattern("ripples", kw.pop("color_map", None), amount=amount,
                    frequency=float(frequency), phase=float(phase), **kw)


def spherical(color_map=None, **kw):
    """1 at the origin, fading to 0 at distance 1 (good as media density)."""
    return _pattern("spherical", color_map, **kw)


def spotted(color_map=None, **kw):
    """The same as bozo."""
    return bozo(color_map, **kw)


def waves(amount=0.5, *, frequency=1.0, phase=0.0, **kw):
    """Softer rings than ripples, as swell."""
    return _pattern("waves", kw.pop("color_map", None), amount=amount,
                    frequency=float(frequency), phase=float(phase), **kw)


def wood(color_map=None, **kw):
    """Rings around the z axis, as tree rings."""
    return _pattern("wood", color_map, **kw)


def wrinkles(amount=0.5, **kw):
    """Fine creases, as crumpled paper."""
    return _pattern("wrinkles", kw.pop("color_map", None), amount=amount, **kw)


def aoi(color_map=None, **kw):
    """The angle the surface is seen at: 0 facing the camera, 1 at the edges."""
    return _pattern("aoi", color_map, **kw)


def boxed(color_map=None, **kw):
    """1 at the origin, fading to 0 at the faces of the cube from -1 to 1."""
    return _pattern("boxed", color_map, **kw)


def cells(color_map=None, **kw):
    """A random value for every unit cube."""
    return _pattern("cells", color_map, **kw)


def facets(amount=0.5, *, size=0.1, **kw):
    """Flat facets, as cut stone (for normal=)."""
    return _pattern("facets", kw.pop("color_map", None), amount=amount, size=float(size), **kw)


def hexagon(color1=(0, 0, 1), color2=(0, 1, 0), color3=(1, 0, 0), **kw):
    """Hexagons of three colours in the x-z plane, as POV-Ray's hexagon."""
    return _pattern("hexagon", ((0.0, color1), (0.5, color2), (1.0, color3)), constant=True,
                    **kw)


def mandel(iterations=25, color_map=None, **kw):
    """The Mandelbrot set in the x-y plane: 0 inside, rising towards the edge."""
    return _pattern("mandel", color_map, iterations=max(min(int(iterations), 40), 1), **kw)


def planar(color_map=None, **kw):
    """1 in the x-z plane, fading to 0 at distance 1 above and below."""
    return _pattern("planar", color_map, **kw)


def quilted(color_map=None, **kw):
    """Cubes with rounded, puffed-up faces, as a quilt."""
    return _pattern("quilted", color_map, **kw)


def slope(direction=(0, 1, 0), color_map=None, **kw):
    """How much the surface faces direction: 0 facing away, 1 facing it."""
    return _pattern("slope", color_map, direction=_vec3(direction, "direction"), **kw)


def spiral1(arms=1, color_map=None, **kw):
    """A spiral of arms around the y axis."""
    return _pattern("spiral1", color_map, arms=float(arms), **kw)


def spiral2(arms=1, color_map=None, **kw):
    """Two spirals turning opposite ways around the y axis."""
    return _pattern("spiral2", color_map, arms=float(arms), **kw)


def tiling(kind=1, color_map=None, **kw):
    """Tiles in the x-z plane: 1 squares, 2 hexagons, 3 triangles; tiles are 1
    and their edges fall to 0. Other kinds of POV-Ray's tiling use squares."""
    return _pattern("tiling", color_map, tiling=int(kind), **kw)


def pigment(base, *, color_map=None, turbulence=None, octaves=None, omega=None,
            lambda_=None, **_ignored):
    """A declared pattern with changes, as pigment { P_Name color_map { ... } }
    in POV-Ray. A plain colour stays as it is."""
    if not isinstance(base, Pattern):
        return base
    changes = {}
    if color_map is not None:
        changes["color_map"], changes["clear_map"] = _color_map_parts(color_map)
    if turbulence is not None:
        changes["turbulence"] = max(float(turbulence), 0.0)
    if octaves is not None:
        changes["octaves"] = max(int(octaves), 1)
    if omega is not None:
        changes["omega"] = float(omega)
    if lambda_ is not None:
        changes["lambda_"] = float(lambda_)
    return replace(base, **changes)


PATTERNS = {
    "pigment": pigment, "pov_color": pov_color,
    "agate": agate, "aoi": aoi, "bozo": bozo, "boxed": boxed, "brick": brick,
    "bumps": bumps, "cells": cells, "checker": checker, "crackle": crackle,
    "cylindrical": cylindrical, "dents": dents, "facets": facets, "gradient": gradient,
    "granite": granite, "hexagon": hexagon, "image_map": image_map, "leopard": leopard,
    "mandel": mandel, "marble": marble, "onion": onion, "planar": planar,
    "quilted": quilted, "radial": radial, "ripples": ripples, "slope": slope,
    "spherical": spherical, "spiral1": spiral1, "spiral2": spiral2, "spotted": spotted,
    "tiling": tiling, "waves": waves, "wood": wood, "wrinkles": wrinkles,
}

for _fn in PATTERNS.values():
    if _fn.__doc__:
        _fn.__doc__ += _COMMON

del _fn
