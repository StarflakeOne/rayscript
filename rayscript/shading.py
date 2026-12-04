"""Cycles materials from RayScript's material descriptions."""

import math

import bpy

from .materials import TAG
from .patterns import Pattern

TWO_PI = 2.0 * math.pi
BUMP_DISTANCE = 0.05


class _Graph:
    """Adds nodes to one material's node tree, laid out in columns."""

    def __init__(self, nt):
        self.nt = nt
        self._column = {}
        self._pov = None

    # -- basics ---------------------------------------------------------------

    def node(self, kind, column=-4, **props):
        n = self.nt.nodes.new(kind)
        row = self._column.get(column, 0)
        self._column[column] = row + 1
        n.location = (column * 220, 300 - row * 180)
        for key, value in props.items():
            setattr(n, key, value)
        return n

    def link(self, out, inp):
        self.nt.links.new(out, inp)

    def set_or_link(self, inp, value):
        """Connect a socket, or set a plain value (number or colour)."""
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value, inp)
        elif isinstance(value, tuple) and len(value) == 3 and len(inp.default_value) == 4:
            inp.default_value = (*value, 1.0)
        else:
            inp.default_value = value

    def math(self, op, a, b=0.0, column=-5):
        n = self.node("ShaderNodeMath", column, operation=op)
        self.set_or_link(n.inputs[0], a)
        self.set_or_link(n.inputs[1], b)
        return n.outputs[0]

    def vmath(self, op, a, b=None, column=-6):
        n = self.node("ShaderNodeVectorMath", column, operation=op)
        self.set_or_link(n.inputs[0], a)
        if b is not None:
            if op == 'SCALE':
                self.set_or_link(n.inputs["Scale"], b)
            else:
                self.set_or_link(n.inputs[1], b)
        return n.outputs["Value" if op in ('DOT_PRODUCT', 'LENGTH') else "Vector"]

    # -- coordinates ------------------------------------------------------------

    def object_coords(self):
        return self.node("ShaderNodeTexCoord", -12).outputs["Object"]

    def pov_coords(self):
        """Object coordinates in POV-Ray's axes (y up)."""
        if self._pov is None:
            split = self.node("ShaderNodeSeparateXYZ", -11)
            join = self.node("ShaderNodeCombineXYZ", -10)
            self.link(self.object_coords(), split.inputs[0])
            self.link(split.outputs["X"], join.inputs["X"])
            self.link(split.outputs["Z"], join.inputs["Y"])
            self.link(split.outputs["Y"], join.inputs["Z"])
            self._pov = join.outputs[0]
        return self._pov

    def pattern_point(self, p):
        """The point a pattern is evaluated at: its transform, then turbulence."""
        point = self.pov_coords()
        if p.scale != (1.0, 1.0, 1.0) or p.rotate != (0.0, 0.0, 0.0) or p.translate != (0.0, 0.0, 0.0):
            m = self.node("ShaderNodeMapping", -9, vector_type='TEXTURE')
            self.link(point, m.inputs["Vector"])
            m.inputs["Location"].default_value = p.translate
            m.inputs["Rotation"].default_value = tuple(math.radians(a) for a in p.rotate)
            m.inputs["Scale"].default_value = p.scale
            point = m.outputs["Vector"]
        if p.turbulence > 0.0:
            noise = self.node("ShaderNodeTexNoise", -8)
            self.link(point, noise.inputs["Vector"])
            noise.inputs["Scale"].default_value = 1.0
            noise.inputs["Detail"].default_value = min(p.octaves - 1, 15)
            noise.inputs["Roughness"].default_value = p.omega
            noise.inputs["Lacunarity"].default_value = p.lambda_
            offset = self.vmath('SUBTRACT', noise.outputs["Color"], (0.5, 0.5, 0.5), -7)
            offset = self.vmath('SCALE', offset, 2.0 * p.turbulence, -7)
            point = self.vmath('ADD', point, offset, -7)
        return point

    # -- patterns ---------------------------------------------------------------

    def _noise(self, point, scale=1.0, detail=0.0, roughness=0.5):
        n = self.node("ShaderNodeTexNoise", -6)
        self.link(point, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        return n.outputs["Factor"]

    def _triangle(self, value):
        """0 to 1 and back over one unit, as POV-Ray's triangle wave."""
        return self.math('MULTIPLY', self.math('PINGPONG', value, 0.5), 2.0)

    def _component(self, point, axis):
        split = self.node("ShaderNodeSeparateXYZ", -6)
        self.link(point, split.inputs[0])
        return split.outputs[axis]

    def pattern_value(self, p):
        """A 0-1 value socket for the pattern."""
        point = self.pattern_point(p)
        kind = p.kind
        if kind == "gradient":
            return self.math('FRACT', self.vmath('DOT_PRODUCT', point, p.param("axis")))
        if kind == "marble":
            return self._triangle(self._component(point, "X"))
        if kind == "wood":
            split = self.node("ShaderNodeSeparateXYZ", -6)
            self.link(point, split.inputs[0])
            flat = self.node("ShaderNodeCombineXYZ", -6)
            self.link(split.outputs["X"], flat.inputs["X"])
            self.link(split.outputs["Y"], flat.inputs["Y"])
            return self._triangle(self.vmath('LENGTH', flat.outputs[0]))
        if kind == "spherical":
            return self.math('MAXIMUM', self.math('SUBTRACT', 1.0, self.vmath('LENGTH', point)), 0.0)
        if kind == "cylindrical":
            split = self.node("ShaderNodeSeparateXYZ", -6)
            self.link(point, split.inputs[0])
            flat = self.node("ShaderNodeCombineXYZ", -6)
            self.link(split.outputs["X"], flat.inputs["X"])
            self.link(split.outputs["Z"], flat.inputs["Z"])
            distance = self.vmath('LENGTH', flat.outputs[0])
            return self.math('MAXIMUM', self.math('SUBTRACT', 1.0, distance), 0.0)
        if kind == "onion":
            return self.math('FRACT', self.vmath('LENGTH', point))
        if kind == "radial":
            angle = self.math('ARCTAN2', self._component(point, "X"), self._component(point, "Z"))
            turns = self.math('ADD', self.math('DIVIDE', angle, TWO_PI), 0.5)
            return self.math('FRACT', self.math('MULTIPLY', turns, p.param("frequency", 1.0)))
        if kind == "leopard":
            total = self.math('ADD', self.math('SINE', self._component(point, "X")),
                              self.math('SINE', self._component(point, "Y")))
            total = self.math('DIVIDE', self.math('ADD', total, self.math(
                'SINE', self._component(point, "Z"))), 3.0)
            return self.math('MULTIPLY', total, total)
        if kind in ("bozo", "bumps"):
            return self._noise(point)
        if kind == "granite":
            return self._noise(point, scale=4.0, detail=8.0, roughness=0.65)
        if kind == "wrinkles":
            return self._noise(point, scale=1.0, detail=10.0, roughness=0.7)
        if kind == "dents":
            return self.math('POWER', self._noise(point, scale=1.0, detail=2.0), 3.0)
        if kind == "agate":
            return self._triangle(self.math('MULTIPLY', self._noise(point, 1.0, 6.0, 0.6), 6.0))
        if kind == "crackle":
            v = self.node("ShaderNodeTexVoronoi", -6, feature='DISTANCE_TO_EDGE')
            self.link(point, v.inputs["Vector"])
            v.inputs["Scale"].default_value = 1.0
            return self.math('MINIMUM', self.math('MULTIPLY', v.outputs["Distance"], 4.0), 1.0)
        if kind in ("ripples", "waves"):
            phase = self.math('ADD', self.math('MULTIPLY', self.vmath('LENGTH', point),
                                               p.param("frequency", 1.0)), p.param("phase", 0.0))
            wave = self.math('SINE' if kind == "ripples" else 'COSINE',
                             self.math('MULTIPLY', phase, TWO_PI))
            return self.math('ADD', self.math('MULTIPLY', wave, 0.5), 0.5)
        if kind == "checker":
            c = self.node("ShaderNodeTexChecker", -6)
            self.link(point, c.inputs["Vector"])
            c.inputs["Color1"].default_value = (1, 1, 1, 1)
            c.inputs["Color2"].default_value = (0, 0, 0, 1)
            # Blender's cells are 1/scale wide; POV-Ray's checker cells are 1 unit.
            c.inputs["Scale"].default_value = 1.0 / p.param("size", 1.0)
            return c.outputs["Factor"]
        if kind == "brick":
            b = self.node("ShaderNodeTexBrick", -6)
            self.link(point, b.inputs["Vector"])
            b.inputs["Scale"].default_value = 1.0
            b.inputs["Brick Width"].default_value = p.param("brick_width")
            b.inputs["Row Height"].default_value = p.param("brick_height")
            b.inputs["Mortar Size"].default_value = p.param("mortar")
            return b.outputs["Factor"]
        raise ValueError(f"pattern {kind} cannot be used here")

    def _image(self, p):
        image = bpy.data.images.load(p.param("path"), check_existing=True)
        tex = self.node("ShaderNodeTexImage", -4, image=image)
        tex.interpolation = 'Linear' if p.param("interpolate", True) else 'Closest'
        map_type = p.param("map_type", "planar")
        if map_type == "planar":
            tex.extension = 'REPEAT'
            self.link(self.pattern_point(p), tex.inputs["Vector"])
        else:
            # Blender's own coordinates (z up) wrap the image around POV-Ray's y axis.
            tex.projection = 'SPHERE' if map_type == "spherical" else 'TUBE'
            self.link(self.object_coords(), tex.inputs["Vector"])
        return tex.outputs["Color"]

    def pigment(self, pigment):
        """A colour socket (or a plain colour) for a colour or a pattern."""
        if not isinstance(pigment, Pattern):
            return pigment
        if pigment.kind == "image_map":
            return self._image(pigment)
        ramp = self.node("ShaderNodeValToRGB", -3)
        self.link(self.pattern_value(pigment), ramp.inputs["Fac"])
        ramp.color_ramp.interpolation = 'CONSTANT' if pigment.constant else 'LINEAR'
        elements = ramp.color_ramp.elements
        while len(elements) > 1:
            elements.remove(elements[-1])
        first_pos, first_color = pigment.color_map[0]
        elements[0].position = first_pos
        elements[0].color = (*first_color, 1.0)
        for pos, color in pigment.color_map[1:]:
            elements.new(pos).color = (*color, 1.0)
        return ramp.outputs["Color"]

    def normal(self, pattern):
        bump = self.node("ShaderNodeBump", -2)
        self.link(self.pattern_value(pattern), bump.inputs["Height"])
        bump.inputs["Strength"].default_value = min(max(pattern.amount, 0.0), 1.0)
        bump.inputs["Distance"].default_value = BUMP_DISTANCE * max(pattern.amount, 1.0)
        return bump.outputs["Normal"]

    def density(self, value, scale):
        """A density socket or number: a pattern's value (or a number) times scale."""
        if isinstance(value, Pattern):
            return self.math('MULTIPLY', self.pattern_value(value), scale, -2)
        return value * scale


# ---------------------------------------------------------------------------
# Building a material
# ---------------------------------------------------------------------------

def _surface(g, spec, output):
    nt = g.nt
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.location = (0, 300)
    f = spec.finish
    inp = bsdf.inputs

    color = g.pigment(spec.pigment)
    base = color
    if f.diffuse != 1.0:
        base = g.vmath('SCALE', color, f.diffuse, -1) if not isinstance(color, tuple) \
            else tuple(c * f.diffuse for c in color)
    g.set_or_link(inp["Base Color"], base)

    inp["Roughness"].default_value = f.roughness
    inp["Specular IOR Level"].default_value = f.specular
    inp["Metallic"].default_value = f.metallic
    inp["Coat Weight"].default_value = f.coat
    inp["Sheen Weight"].default_value = f.sheen
    inp["Subsurface Weight"].default_value = f.subsurface
    inp["Subsurface Scale"].default_value = f.subsurface_radius
    inp["Thin Film Thickness"].default_value = f.irid * 1000.0
    inp["IOR"].default_value = spec.interior.ior
    inp["Transmission Weight"].default_value = spec.filter
    inp["Alpha"].default_value = 1.0 - spec.transmit

    if spec.emission_strength > 0.0:
        inp["Emission Color"].default_value = (*spec.emission, 1.0)
        inp["Emission Strength"].default_value = spec.emission_strength
    elif f.ambient > 0.0:
        g.set_or_link(inp["Emission Color"], color)
        inp["Emission Strength"].default_value = f.ambient

    normal = g.normal(spec.normal) if spec.normal is not None else None
    if normal is not None:
        g.link(normal, inp["Normal"])
        g.link(normal, inp["Coat Normal"])

    shader = bsdf.outputs[0]
    if f.reflection > 0.0:
        glossy = g.node("ShaderNodeBsdfGlossy", 0)
        g.set_or_link(glossy.inputs["Color"], color if f.metallic else (1.0, 1.0, 1.0))
        glossy.inputs["Roughness"].default_value = f.reflection_roughness
        if normal is not None:
            g.link(normal, glossy.inputs["Normal"])
        mix = g.node("ShaderNodeMixShader", 1)
        mix.inputs["Fac"].default_value = f.reflection
        g.link(shader, mix.inputs[1])
        g.link(glossy.outputs[0], mix.inputs[2])
        shader = mix.outputs[0]
    g.link(shader, output.inputs["Surface"])


def _add(g, shaders):
    total = shaders[0]
    for s in shaders[1:]:
        add = g.node("ShaderNodeAddShader", 1)
        g.link(total, add.inputs[0])
        g.link(s, add.inputs[1])
        total = add.outputs[0]
    return total


def _volume(g, spec, output):
    shaders = []
    inner = spec.interior
    if inner.fade_distance > 0.0:
        a = g.node("ShaderNodeVolumeAbsorption", -1)
        a.inputs["Color"].default_value = (*inner.fade_color, 1.0)
        a.inputs["Density"].default_value = 1.0 / inner.fade_distance
        shaders.append(a.outputs[0])
    for m in inner.media:
        k = max(m.absorption)
        if k > 0.0:
            # POV-Ray gives the colour taken away; Blender the colour let through.
            a = g.node("ShaderNodeVolumeAbsorption", -1)
            a.inputs["Color"].default_value = (*(1.0 - c / k for c in m.absorption), 1.0)
            g.set_or_link(a.inputs["Density"], g.density(m.density, k))
            shaders.append(a.outputs[0])
        k = max(m.scattering)
        if k > 0.0:
            s = g.node("ShaderNodeVolumeScatter", -1)
            s.inputs["Color"].default_value = (*(c / k for c in m.scattering), 1.0)
            s.inputs["Anisotropy"].default_value = m.eccentricity
            g.set_or_link(s.inputs["Density"], g.density(m.density, k))
            shaders.append(s.outputs[0])
        if max(m.emission) > 0.0:
            e = g.node("ShaderNodeEmission", -1)
            e.inputs["Color"].default_value = (*m.emission, 1.0)
            g.set_or_link(e.inputs["Strength"], g.density(m.density, 1.0))
            shaders.append(e.outputs[0])
    if shaders:
        g.link(_add(g, shaders), output.inputs["Volume"])


def create_blender_material(spec):
    mat = bpy.data.materials.new(f"RayScript {spec.label}")
    mat[TAG] = True
    g = _Graph(mat.node_tree)
    output = next(n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
    output.location = (400, 300)
    _surface(g, spec, output)
    _volume(g, spec, output)

    f = spec.finish
    mat.diffuse_color = (*spec.viewport_color, 1.0 - spec.transmit)
    mat.roughness = f.roughness
    mat.metallic = f.metallic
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
