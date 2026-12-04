"""Material descriptions: POV-Ray's texture (pigment, normal, finish, interior)
and the quick presets (matte, plastic, metal, glass, emissive).

These are plain, hashable descriptions; shading.py turns them into Cycles
materials, one per distinct description.
"""

from dataclasses import dataclass, field, replace

from .patterns import WHITE, Pattern, parse_color, parse_pigment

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
    coat: float = 0.0           # clear lacquer
    irid: float = 0.0           # thin-film thickness 0-1 (0-1000 nm): soap bubble colours
    subsurface: float = 0.0     # light enters and scatters, as wax and skin
    subsurface_radius: float = 0.1
    sheen: float = 0.0          # soft rim, as velvet


def finish(*, ambient=0.0, diffuse=1.0, roughness=None, specular=None, phong=None,
           phong_size=40.0, reflection=0.0, reflection_roughness=0.0, metallic=0.0,
           coat=0.0, irid=0.0, subsurface=0.0, subsurface_radius=0.1, sheen=0.0):
    """POV-Ray's finish. phong and phong_size set highlights as POV-Ray does;
    roughness and specular set them directly."""
    if phong is not None:
        if roughness is None:
            roughness = min(max((2.0 / (float(phong_size) + 2.0)) ** 0.5, 0.02), 1.0)
        if specular is None:
            specular = 0.5 + 0.5 * min(max(float(phong), 0.0), 1.0)
    return Finish(
        ambient=float(ambient), diffuse=float(diffuse),
        roughness=0.5 if roughness is None else float(roughness),
        specular=0.5 if specular is None else float(specular),
        reflection=min(max(float(reflection), 0.0), 1.0),
        reflection_roughness=float(reflection_roughness),
        metallic=float(bool(metallic) if isinstance(metallic, bool) else metallic),
        coat=float(coat), irid=float(irid), subsurface=float(subsurface),
        subsurface_radius=float(subsurface_radius), sheen=float(sheen))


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


def interior(*, ior=1.45, fade_distance=0.0, fade_color=(0, 0, 0), media=()):
    """POV-Ray's interior. fade_distance and fade_color tint thick glass;
    media is one media() or a list of them."""
    if isinstance(media, Media):
        media = (media,)
    return Interior(ior=float(ior), fade_distance=max(float(fade_distance), 0.0),
                    fade_color=parse_color(fade_color), media=tuple(media))


_default_finish = None  # set by default(finish=...) in a scene file


def set_default_finish(value):
    global _default_finish
    _default_finish = value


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

    @property
    def viewport_color(self):
        p = self.pigment
        return p.first_color if isinstance(p, Pattern) else p


def texture(pigment=DEFAULT_COLOR, *, normal=None, finish=None, interior=None,
            filter=0.0, transmit=0.0, name=None):
    """POV-Ray's texture: pigment (a colour or a pattern), normal (a pattern),
    finish(), interior(). filter: tinted transparency, as glass; transmit:
    untinted transparency."""
    if type(normal).__name__ == "Missing":
        normal = None
    if type(finish).__name__ == "Missing":
        finish = None
    if type(interior).__name__ == "Missing":
        interior = None
    if normal is not None and not isinstance(normal, Pattern):
        raise ValueError("normal must be a pattern, such as bumps(0.5)")
    return Material(
        label=name or "texture", pigment=parse_pigment(pigment), normal=normal,
        finish=finish or _default_finish or Finish(), interior=interior or Interior(),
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
