"""Material descriptions: POV-Ray's texture (pigment, normal, finish, interior)
and the quick presets (matte, plastic, metal, glass, emissive).

These are plain, hashable descriptions; shading.py turns them into Cycles
materials, one per distinct description.
"""

import math
from dataclasses import dataclass, field, replace

from .patterns import WHITE, Pattern, PovColor, parse_color, parse_pigment

TAG = "rayscript"

# Linear base colours of common metals (reflectance at normal incidence).
METALS = {
    "aluminium": (0.913, 0.922, 0.924),
    "brass": (0.910, 0.778, 0.423),
    "chrome": (0.550, 0.556, 0.554),
    "copper": (0.955, 0.638, 0.538),
    "gold": (1.000, 0.766, 0.336),
    "iron": (0.562, 0.565, 0.578),
    "nickel": (0.660, 0.609, 0.526),
    "platinum": (0.672, 0.637, 0.585),
    "silver": (0.972, 0.960, 0.915),
    "titanium": (0.542, 0.497, 0.449),
}

DEFAULT_COLOR = (0.8, 0.8, 0.8)


# ---------------------------------------------------------------------------
# Finish, interior, media
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Finish:
    """How the surface takes light, as POV-Ray's finish."""
    ambient: float = 0.0        # glows in its own colour
    diffuse: float = 1.0        # how much of the colour is reflected diffusely
    roughness: float = 0.5      # 0 mirror-sharp highlights, 1 dull
    specular: float = 0.5       # highlight strength (Blender's Specular IOR Level)
    reflection: float = 0.0     # mirror on top, as POV-Ray's reflection
    reflection_roughness: float = 0.0
    metallic: float = 0.0       # 1: the colour tints reflections, as metal
    tinted: float = 0.0         # highlights and reflections take the colour (POV-Ray's metallic)
    coat: float = 0.0           # clear lacquer
    irid: float = 0.0           # thin-film thickness 0-1 (0-1000 nm): soap bubble colours
    subsurface: float = 0.0     # light enters and scatters, as wax and skin
    subsurface_radius: float = 0.1
    sheen: float = 0.0          # soft rim, as velvet


def _amount(value):
    """A number, or a colour as its average: POV-Ray allows colours for
    ambient, diffuse and reflection."""
    if isinstance(value, (int, float)):
        return float(value)
    parts = [float(c) for c in tuple(value)[:3]]
    return sum(parts) / len(parts)


def pov_highlight_roughness(size):
    """Blender's roughness for a POV-Ray highlight of this size (phong_size, or
    1 / roughness): the same width of highlight."""
    alpha = (2.0 / (max(size, 0.0) + 2.0)) ** 0.5   # the microfacet width
    return min(max(alpha ** 0.5, 0.02), 1.0)          # Blender's roughness is its root


def pov_highlight_level(amount, exponent):
    """Blender's Specular IOR Level for a POV-Ray highlight of this amount and
    Blinn exponent: as bright at its peak. A microfacet highlight peaks at
    F0 (n + 2) / 8 pi, and F0 is 0.08 x the level. Kept below 2, since a
    stronger level also mirrors the surroundings, which POV-Ray's highlights don't."""
    level = max(float(amount), 0.0) * 100.0 * math.pi / (max(float(exponent), 0.0) + 2.0)
    return min(level, 2.0)


def finish(base=None, *, ambient=None, diffuse=None, roughness=None, specular=None,
           phong=None, phong_size=40.0, reflection=None, reflection_roughness=None,
           metallic=None, tinted=None, coat=None, irid=None, subsurface=None,
           subsurface_radius=None, sheen=None, brilliance=None):
    """POV-Ray's finish. phong and phong_size set highlights as POV-Ray does;
    roughness and specular set them directly. brilliance above 1 makes the
    light fall off faster towards the edges, which darkens the diffuse colour.
    Given another finish first, it changes only what is given."""
    # As POV-Ray's #default, default(finish=...) gives what a finish leaves out.
    start = base if isinstance(base, Finish) else (_default_finish or Finish())
    if phong is not None:
        # Phong measures the reflected ray against the light: twice the angle of
        # a Blinn highlight, so it matches a Blinn exponent four times its size.
        if roughness is None:
            roughness = pov_highlight_roughness(4.0 * float(phong_size))
        if specular is None:
            specular = pov_highlight_level(phong, 4.0 * float(phong_size))

    def pick(value, current, convert=float):
        return current if value is None else convert(value)

    out = Finish(
        ambient=pick(ambient, start.ambient, _amount),
        diffuse=pick(diffuse, start.diffuse, _amount),
        roughness=pick(roughness, start.roughness),
        specular=pick(specular, start.specular),
        reflection=pick(reflection, start.reflection,
                        lambda v: min(max(_amount(v), 0.0), 1.0)),
        reflection_roughness=pick(reflection_roughness, start.reflection_roughness),
        metallic=pick(metallic, start.metallic,
                      lambda v: float(bool(v)) if isinstance(v, bool) else float(v)),
        tinted=pick(tinted, start.tinted, lambda v: min(max(float(v), 0.0), 1.0)),
        coat=pick(coat, start.coat), irid=pick(irid, start.irid),
        subsurface=pick(subsurface, start.subsurface),
        subsurface_radius=pick(subsurface_radius, start.subsurface_radius),
        sheen=pick(sheen, start.sheen))
    if brilliance is not None and float(brilliance) > 1.0:
        # cos^b keeps 2 / (b + 1) of a plain diffuse surface's light.
        out = replace(out, diffuse=out.diffuse * 2.0 / (float(brilliance) + 1.0))
    return out


@dataclass(frozen=True)
class Media:
    """Something inside a shape: smoke, fog, fire, as POV-Ray's media."""
    absorption: tuple = (0.0, 0.0, 0.0)
    scattering: tuple = (0.0, 0.0, 0.0)
    emission: tuple = (0.0, 0.0, 0.0)
    eccentricity: float = 0.0
    density: object = 1.0       # a number or a Pattern


def media(*, absorption=None, scattering=None, emission=None, eccentricity=0.0, density=1.0):
    """POV-Ray's media. absorption: the colour taken away (a red absorption leaves
    cyan); scattering: the colour light bounces off; emission: the colour it glows.
    density: a number or a pattern."""
    if not isinstance(density, Pattern):
        density = float(density)
    zero = (0.0, 0.0, 0.0)
    return Media(
        absorption=parse_color(absorption) if absorption is not None else zero,
        scattering=parse_color(scattering) if scattering is not None else zero,
        emission=parse_color(emission) if emission is not None else zero,
        eccentricity=min(max(float(eccentricity), -0.99), 0.99), density=density)


@dataclass(frozen=True)
class Interior:
    """What happens inside a transparent shape, as POV-Ray's interior."""
    ior: float = 1.45
    fade_distance: float = 0.0  # 0: no fading
    fade_color: tuple = (0.0, 0.0, 0.0)
    media: tuple = ()
    explicit: bool = False      # given with interior(): its ior also bends see-through light
    dispersion: float = 1.0     # above 1: violet bends this much more than red


def interior(base=None, *, ior=None, fade_distance=None, fade_color=None, media=None,
             dispersion=None):
    """POV-Ray's interior. fade_distance and fade_color tint thick glass;
    media is one media() or a list of them; dispersion above 1 splits light into
    colours, as a prism (the ratio of violet's ior to red's). Given another
    interior first, it changes only what is given."""
    if isinstance(media, Media):
        media = (media,)
    start = base if isinstance(base, Interior) else Interior()
    return Interior(
        ior=start.ior if ior is None else float(ior),
        fade_distance=start.fade_distance if fade_distance is None
        else max(float(fade_distance), 0.0),
        fade_color=start.fade_color if fade_color is None else parse_color(fade_color),
        media=start.media if media is None else tuple(media), explicit=True,
        dispersion=start.dispersion if dispersion is None else max(float(dispersion), 1.0))


_default_finish = None    # set by default(finish=...) in a scene file
_default_interior = None  # set by default(interior=...)


def set_default_finish(value):
    global _default_finish
    _default_finish = value


def set_default_interior(value):
    global _default_interior
    _default_interior = value


# ---------------------------------------------------------------------------
# Material
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Material:
    label: str
    pigment: object = DEFAULT_COLOR     # a colour or a Pattern
    normal: object = None               # a Pattern or None
    finish: Finish = field(default_factory=Finish)
    interior: Interior = field(default_factory=Interior)
    filter: float = 0.0                 # transparent, tinted by the pigment (glass)
    transmit: float = 0.0               # transparent, untinted (see-through)
    emission: tuple = (0.0, 0.0, 0.0)
    emission_strength: float = 0.0
    layers: tuple = ()                  # textures on top, as POV-Ray's layered textures
    blend: tuple = ()                   # (pattern, ((position, texture), ...)): a texture_map

    @property
    def viewport_color(self):
        if self.blend:
            return self.blend[1][0][1].viewport_color
        p = self.pigment
        return p.first_color if isinstance(p, Pattern) else p

    def _moved(self, op, value):
        """The texture's patterns transformed, as transformations in a POV-Ray texture."""
        pig = self.pigment.moved(op, value) if isinstance(self.pigment, Pattern) else self.pigment
        nor = self.normal.moved(op, value) if isinstance(self.normal, Pattern) else self.normal
        layers = tuple(layer._moved(op, value) for layer in self.layers)
        blend = ()
        if self.blend:
            pattern, stops = self.blend
            blend = (pattern.moved(op, value),
                     tuple((pos, t._moved(op, value)) for pos, t in stops))
        return replace(self, pigment=pig, normal=nor, layers=layers, blend=blend)

    def layered(self, *tops):
        """This texture with others on top: where a top texture is see-through
        (filter or transmit in its colour map), the ones below show."""
        out = []
        for t in tops:
            if type(t).__name__ == "Missing":
                continue  # from a name RayScript doesn't have: left out
            if not isinstance(t, Material):
                raise ValueError("layers must be textures")
            out += [replace(t, layers=())] + list(t.layers)
        return replace(self, layers=self.layers + tuple(out))

    def scale(self, amount):
        return self._moved("scale", amount)

    def rotate(self, angles):
        return self._moved("rotate", angles)

    def translate(self, offset):
        return self._moved("translate", offset)


def texture_map(pattern, stops, *, name=None):
    """POV-Ray's texture_map: whole textures blended by a pattern, as
    texture_map(gradient(y), [(0, Gold_Metal), (1, White_Marble)])."""
    if not isinstance(pattern, Pattern):
        raise ValueError("texture_map needs a pattern first, such as gradient(y)")
    out = []
    for item in stops:
        try:
            pos, tex = item
        except (TypeError, ValueError):
            raise ValueError("texture_map entries must be (position, texture)") from None
        if type(tex).__name__ == "Missing":
            tex = texture()
        if not isinstance(tex, Material):
            raise ValueError("texture_map entries must be textures")
        out.append((min(max(float(pos), 0.0), 1.0), tex))
    if not out:
        raise ValueError("texture_map needs at least one entry")
    out.sort(key=lambda e: e[0])
    if len(out) == 1:
        return out[0][1]
    return replace(out[0][1], label=name or "texture_map", layers=(), blend=(pattern, tuple(out)))


def texture(pigment=DEFAULT_COLOR, *, normal=None, finish=None, interior=None,
            filter=None, transmit=None, name=None):
    """POV-Ray's texture: pigment (a colour or a pattern), normal (a pattern),
    finish(), interior(). filter: tinted transparency, as glass; transmit:
    untinted transparency. Given a texture instead of a pigment, it changes
    only what is given, as texture { T_Name finish { ... } } in POV-Ray."""
    if type(normal).__name__ == "Missing":
        normal = None
    if type(finish).__name__ == "Missing":
        finish = None
    if type(interior).__name__ == "Missing":
        interior = None
    if normal is not None and not isinstance(normal, Pattern):
        raise ValueError("normal must be a pattern, such as bumps(0.5)")
    if isinstance(pigment, Material):
        changes = {k: v for k, v in (("normal", normal), ("finish", finish),
                                     ("interior", interior)) if v is not None}
        if filter is not None:
            changes["filter"] = min(max(float(filter), 0.0), 1.0)
        if transmit is not None:
            changes["transmit"] = min(max(float(transmit), 0.0), 1.0)
        if name:
            changes["label"] = name
        return replace(pigment, **changes)
    if isinstance(pigment, PovColor):  # a declared see-through colour
        filter = pigment.filter if filter is None else filter
        transmit = pigment.transmit if transmit is None else transmit
    filter = filter or 0.0
    transmit = transmit or 0.0
    return Material(
        label=name or "texture", pigment=parse_pigment(pigment), normal=normal,
        finish=finish or _default_finish or Finish(),
        interior=interior or _default_interior or Interior(),
        filter=min(max(float(filter), 0.0), 1.0), transmit=min(max(float(transmit), 0.0), 1.0))


def material(color=DEFAULT_COLOR, *, roughness=0.5, metallic=0.0, transmission=0.0,
             ior=1.45, coat=0.0, emission=None, emission_strength=1.0, alpha=1.0,
             normal=None, name=None):
    """General material in Blender's terms; texture() is the POV-Ray way."""
    em = parse_color(emission) if emission is not None else (0.0, 0.0, 0.0)
    m = texture(color, normal=normal,
                finish=Finish(roughness=float(roughness), metallic=float(metallic),
                              coat=float(coat)),
                interior=Interior(ior=float(ior)), filter=transmission,
                transmit=1.0 - float(alpha), name=name or "material")
    return replace(m, emission=em,
                   emission_strength=float(emission_strength) if emission is not None else 0.0)


def matte(color=DEFAULT_COLOR, *, normal=None, name=None):
    return material(color, roughness=0.9, normal=normal, name=name or "matte")


def plastic(color=DEFAULT_COLOR, *, roughness=0.25, normal=None, name=None):
    return material(color, roughness=roughness, coat=0.5, normal=normal, name=name or "plastic")


def metal(kind="silver", *, roughness=0.15, normal=None, name=None):
    """A metal by name (see METALS) or by colour."""
    if isinstance(kind, str) and not kind.startswith("#"):
        key = kind.lower()
        if key not in METALS:
            raise ValueError(f"unknown metal {kind!r}; choose from {', '.join(sorted(METALS))}")
        color, label = METALS[key], f"metal {key}"
    else:
        color, label = kind, "metal"
    return material(color, roughness=roughness, metallic=1.0, normal=normal, name=name or label)


def glass(color=WHITE, *, ior=1.5, roughness=0.0, fade_distance=0.0, fade_color=(0, 0, 0),
          normal=None, name=None):
    """Clear or tinted glass. fade_distance and fade_color tint it more where it is thick."""
    return texture(color, normal=normal, finish=Finish(roughness=float(roughness)),
                   interior=interior(ior=ior, fade_distance=fade_distance, fade_color=fade_color),
                   filter=1.0, name=name or "glass")


def emissive(color=WHITE, *, strength=5.0, name=None):
    m = material((0.0, 0.0, 0.0), roughness=1.0, emission=color, name=name or "emissive")
    return replace(m, emission_strength=float(strength))


DEFAULT_MATERIAL = Material(label="default")
