"""Material descriptions and their Cycles shaders (Principled BSDF)."""

from dataclasses import dataclass

import bpy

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
# Colours and patterns
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Checker:
    """POV-Ray's checker pattern: alternating cubes of two colours."""
    color1: tuple
    color2: tuple
    size: float


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def parse_color(value):
    """Accept (r, g, b) in linear 0-1, a gray number, or an sRGB hex string."""
    if isinstance(value, Checker):
        return value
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


def checker(color1=(1.0, 1.0, 1.0), color2=(0.0, 0.0, 0.0), size=1.0):
    """Checker pattern, usable wherever a colour is expected."""
    if size <= 0:
        raise ValueError("checker size must be greater than 0")
    return Checker(parse_color(color1), parse_color(color2), float(size))


# ---------------------------------------------------------------------------
# Material descriptions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Material:
    """A Principled BSDF setup. Equal descriptions share one Blender material."""
    label: str
    color: object = DEFAULT_COLOR
    roughness: float = 0.5
    metallic: float = 0.0
    transmission: float = 0.0
    ior: float = 1.45
    coat: float = 0.0
    emission: tuple = (0.0, 0.0, 0.0)
    emission_strength: float = 0.0
    alpha: float = 1.0


def material(color=DEFAULT_COLOR, *, roughness=0.5, metallic=0.0, transmission=0.0,
             ior=1.45, coat=0.0, emission=None, emission_strength=1.0, alpha=1.0,
             name=None):
    """General material; the named presets below are shortcuts for it."""
    em = parse_color(emission) if emission is not None else (0.0, 0.0, 0.0)
    if isinstance(em, Checker):
        raise ValueError("emission must be a colour, not a pattern")
    return Material(
        label=name or "material", color=parse_color(color),
        roughness=float(roughness), metallic=float(metallic),
        transmission=float(transmission), ior=float(ior), coat=float(coat),
        emission=em, emission_strength=float(emission_strength) if emission is not None else 0.0,
        alpha=float(alpha))


def matte(color=DEFAULT_COLOR, *, name=None):
    return material(color, roughness=0.9, name=name or "matte")


def plastic(color=DEFAULT_COLOR, *, roughness=0.25, name=None):
    return material(color, roughness=roughness, coat=0.5, name=name or "plastic")


def metal(kind="silver", *, roughness=0.15, name=None):
    """A metal by name (see METALS) or by colour."""
    if isinstance(kind, str) and not kind.startswith("#"):
        key = kind.lower()
        if key not in METALS:
            raise ValueError(f"unknown metal {kind!r}; choose from {', '.join(sorted(METALS))}")
        color, label = METALS[key], f"metal {key}"
    else:
        color, label = kind, "metal"
    return material(color, roughness=roughness, metallic=1.0, name=name or label)


def glass(color=(1.0, 1.0, 1.0), *, ior=1.5, roughness=0.0, name=None):
    return material(color, roughness=roughness, transmission=1.0, ior=ior,
                    name=name or "glass")


def emissive(color=(1.0, 1.0, 1.0), *, strength=5.0, name=None):
    return material((0.0, 0.0, 0.0), roughness=1.0, emission=color,
                    emission_strength=strength, name=name or "emissive")


DEFAULT_MATERIAL = Material(label="default")


# ---------------------------------------------------------------------------
# Blender materials
# ---------------------------------------------------------------------------

def _viewport_color(color):
    return color.color1 if isinstance(color, Checker) else color


def create_blender_material(spec):
    mat = bpy.data.materials.new(f"RayScript {spec.label}")
    mat[TAG] = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    inp = bsdf.inputs

    if isinstance(spec.color, Checker):
        coords = nt.nodes.new("ShaderNodeTexCoord")
        tex = nt.nodes.new("ShaderNodeTexChecker")
        coords.location = (bsdf.location.x - 500, bsdf.location.y)
        tex.location = (bsdf.location.x - 300, bsdf.location.y)
        tex.inputs["Color1"].default_value = (*spec.color.color1, 1.0)
        tex.inputs["Color2"].default_value = (*spec.color.color2, 1.0)
        # Blender's cells are 1/scale wide; POV-Ray's checker cells are 1 unit.
        tex.inputs["Scale"].default_value = 1.0 / spec.color.size
        nt.links.new(coords.outputs["Object"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], inp["Base Color"])
    else:
        inp["Base Color"].default_value = (*spec.color, 1.0)

    inp["Roughness"].default_value = spec.roughness
    inp["Metallic"].default_value = spec.metallic
    inp["Transmission Weight"].default_value = spec.transmission
    inp["IOR"].default_value = spec.ior
    inp["Coat Weight"].default_value = spec.coat
    inp["Emission Color"].default_value = (*spec.emission, 1.0)
    inp["Emission Strength"].default_value = spec.emission_strength
    inp["Alpha"].default_value = spec.alpha

    mat.diffuse_color = (*_viewport_color(spec.color), spec.alpha)
    mat.roughness = spec.roughness
    mat.metallic = spec.metallic
    return mat


class MaterialCache:
    """One Blender material per distinct description during a build."""

    def __init__(self):
        self._made = {}

    def get(self, spec):
        mat = self._made.get(spec)
        if mat is None:
            mat = create_blender_material(spec)
            self._made[spec] = mat
        return mat
