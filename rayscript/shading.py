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
        # Later transformations are undone first: the point goes back through them.
        for op, value in reversed(p.transforms):
            m = self.node("ShaderNodeMapping", -9, vector_type='TEXTURE')
            self.link(point, m.inputs["Vector"])
            if op == "scale":
                m.inputs["Scale"].default_value = value
            elif op == "rotate":
                m.inputs["Rotation"].default_value = tuple(math.radians(a) for a in value)
            else:
                m.inputs["Location"].default_value = value
            point = m.outputs["Vector"]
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
            # POV-Ray's granite: six octaves of |0.5 - noise|, each half as strong.
            total = 0.0
            for octave in range(6):
                f = 2.0 ** octave
                term = self.math('ABSOLUTE', self.math(
                    'SUBTRACT', 0.5, self._noise(point, scale=4.0 * f)))
                total = term if octave == 0 else self.math(
                    'ADD', total, self.math('DIVIDE', term, f))
            return total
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
        """A colour socket (or a plain colour) for a colour or a pattern. After
        it, last_filter and last_transmit are the pattern's filter and transmit
        sockets when its colour map has see-through stops (else None)."""
        self.last_filter = self.last_transmit = None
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
        if pigment.clear_map:
            # Filter and transmit along the same map, in the alpha of two more ramps.
            self.last_filter = self._amount_ramp(pigment, 1)
            self.last_transmit = self._amount_ramp(pigment, 2)
        return ramp.outputs["Color"]

    def _amount_ramp(self, pigment, index):
        values = [stop[index] for stop in pigment.clear_map]
        if not any(values):
            return None
        ramp = self.node("ShaderNodeValToRGB", -3)
        self.link(self.pattern_value(pigment), ramp.inputs["Fac"])
        ramp.color_ramp.interpolation = 'CONSTANT' if pigment.constant else 'LINEAR'
        elements = ramp.color_ramp.elements
        while len(elements) > 1:
            elements.remove(elements[-1])
        elements[0].position = pigment.clear_map[0][0]
        elements[0].color = (1.0, 1.0, 1.0, values[0])
        for stop, v in zip(pigment.clear_map[1:], values[1:]):
            elements.new(stop[0]).color = (1.0, 1.0, 1.0, v)
        return ramp.outputs["Alpha"]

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

def _amounts(g, spec):
    """(filter, transmit) of a texture: its own plus its colour map's, each a
    number or a socket. Call right after g.pigment(spec.pigment)."""
    out = []
    for fixed, socket in ((spec.filter, g.last_filter), (spec.transmit, g.last_transmit)):
        if socket is None:
            out.append(min(fixed, 1.0))
        else:
            total = g.math('ADD', socket, fixed)
            total.node.use_clamp = True
            out.append(total)
    return tuple(out)


def _add_amounts(g, a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return min(a + b, 1.0)
    total = g.math('ADD', a, b)
    total.node.use_clamp = True
    return total


def _gray(g, amount):
    """A number (or float socket) as a grey colour."""
    if isinstance(amount, (int, float)):
        return (amount, amount, amount)
    combine = g.node("ShaderNodeCombineXYZ", -1)
    for k in range(3):
        g.link(amount, combine.inputs[k])
    return combine.outputs[0]


def _times(g, color, amount, column=-1):
    """A colour (socket or tuple) times a number or a float socket."""
    if isinstance(color, tuple) and isinstance(amount, (int, float)):
        return tuple(c * amount for c in color)
    return g.vmath('SCALE', color, amount, column)


def _composite(g, spec):
    """POV-Ray's layered textures: each layer lights its own colour; where it
    filters, the layers below show through tinted by its colour, and where it
    transmits they show unchanged. Diffuse and ambient light add up linearly,
    so the layers combine into one diffuse colour and one glow colour.
    Returns (diffuse colour, glow colour, filter, transmit, top texture)."""
    color = g.pigment(spec.pigment)
    filt, trans = _amounts(g, spec)
    diffuse = _times(g, color, spec.finish.diffuse)
    glow = _times(g, color, spec.finish.ambient)
    top = spec
    for layer in spec.layers:
        c = g.pigment(layer.pigment)
        f, t = _amounts(g, layer)
        opacity = g.math('SUBTRACT', 1.0, _add_amounts(g, f, t))
        # What passes from below: tinted by filter, plain by transmit.
        tint = g.vmath('ADD', _times(g, c, f), _gray(g, t), -1)
        diffuse = g.vmath('ADD', g.vmath('MULTIPLY', diffuse, tint, -1),
                          _times(g, c, g.math('MULTIPLY', opacity, layer.finish.diffuse)), -1)
        glow = g.vmath('ADD', g.vmath('MULTIPLY', glow, tint, -1),
                       _times(g, c, g.math('MULTIPLY', opacity, layer.finish.ambient)), -1)
        top = layer
    return diffuse, glow, filt, trans, top


def _bsdf(g, spec, bsdf):
    """The Principled BSDF of a texture (with its layers). Returns
    (shader socket, colour, filter, transmit)."""
    inp = bsdf.inputs
    if spec.layers:
        base, glow, filt, trans, top = _composite(g, spec)
        color = base
        g.set_or_link(inp["Base Color"], base)
        g.set_or_link(inp["Emission Color"], glow)
        inp["Emission Strength"].default_value = 1.0
        f = top.finish
        normal_spec = next((t.normal for t in reversed((spec,) + spec.layers)
                            if t.normal is not None), None)
    else:
        f = spec.finish
        color = g.pigment(spec.pigment)
        filt, trans = _amounts(g, spec)
        # Glass that bends light is tinted by its own colour, however little it
        # scatters light.
        g.set_or_link(inp["Base Color"], _times(g, color, f.diffuse)
                      if f.diffuse != 1.0 and not _is_glass(spec) else color)
        if spec.emission_strength > 0.0:
            inp["Emission Color"].default_value = (*spec.emission, 1.0)
            inp["Emission Strength"].default_value = spec.emission_strength
        elif f.ambient > 0.0:
            g.set_or_link(inp["Emission Color"], color)
            inp["Emission Strength"].default_value = f.ambient
        normal_spec = spec.normal

    inp["Roughness"].default_value = f.roughness
    inp["Specular IOR Level"].default_value = f.specular
    inp["Metallic"].default_value = f.metallic
    if f.tinted > 0.0:  # POV-Ray's metallic: highlights in the surface colour
        g.set_or_link(inp["Specular Tint"], color)
    inp["Coat Weight"].default_value = f.coat
    inp["Sheen Weight"].default_value = f.sheen
    inp["Subsurface Weight"].default_value = f.subsurface
    inp["Subsurface Scale"].default_value = f.subsurface_radius
    inp["Thin Film Thickness"].default_value = f.irid * 1000.0
    inp["IOR"].default_value = spec.interior.ior

    normal = g.normal(normal_spec) if normal_spec is not None else None
    if normal is not None:
        g.link(normal, inp["Normal"])
        g.link(normal, inp["Coat Normal"])

    shader = bsdf.outputs[0]
    if f.reflection > 0.0:
        # POV-Ray adds the reflection on top of the surface's own light.
        glossy = g.node("ShaderNodeBsdfGlossy", 0)
        tint = color if (f.metallic or f.tinted) else (1.0, 1.0, 1.0)
        g.set_or_link(glossy.inputs["Color"], _times(g, tint, f.reflection, 0))
        glossy.inputs["Roughness"].default_value = f.reflection_roughness
        if normal is not None:
            g.link(normal, glossy.inputs["Normal"])
        add = g.node("ShaderNodeAddShader", 1)
        g.link(shader, add.inputs[0])
        g.link(glossy.outputs[0], add.inputs[1])
        shader = add.outputs[0]
    return shader, color, filt, trans


def _bends_light(spec):
    """An interior() whose ior bends light: see-through parts are glass."""
    inner = spec.interior
    return inner.explicit and abs(inner.ior - 1.0) > 1e-6


def _is_glass(spec):
    # Without an interior(), filter alone has always meant glass in RayScript.
    return _bends_light(spec) or (not spec.interior.explicit and spec.filter > 0.0)


def _mix(g, fac, a, b):
    mix = g.node("ShaderNodeMixShader", 2)
    g.set_or_link(mix.inputs["Fac"], fac)
    g.link(a, mix.inputs[1])
    g.link(b, mix.inputs[2])
    return mix.outputs[0]


def _surface(g, spec, output):
    bsdf = next(n for n in g.nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.location = (0, 300)
    shader, color, filt, trans = _bsdf(g, spec, bsdf)
    inp = bsdf.inputs

    # See-through. With an interior() whose ior bends light, filter and transmit
    # are glass, as in POV-Ray. With one whose ior is 1, light passes straight
    # through: tinted by the colour where it filters, unchanged where it
    # transmits. Without an interior(), filter alone has always meant glass.
    if _bends_light(spec):
        clear = _add_amounts(g, filt, trans)
        g.set_or_link(inp["Transmission Weight"], clear)
        # POV-Ray's roughness sizes highlights; it never frosts what is seen through.
        inp["Roughness"].default_value = min(inp["Roughness"].default_value, 0.05)
        # POV-Ray lets light through see-through shapes into their shadows.
        transparent = g.node("ShaderNodeBsdfTransparent", 1)
        tinted = not isinstance(filt, (int, float)) or filt > 0.0
        g.set_or_link(transparent.inputs["Color"], color if tinted else (1.0, 1.0, 1.0))
        path = g.node("ShaderNodeLightPath", 0)
        through = g.math('MULTIPLY', path.outputs["Is Shadow Ray"], clear, 1)
        shader = _mix(g, through, shader, transparent.outputs[0])
    elif _is_glass(spec):
        g.set_or_link(inp["Transmission Weight"], filt)
        g.set_or_link(inp["Alpha"], 1.0 - trans if isinstance(trans, (int, float))
                      else g.math('SUBTRACT', 1.0, trans))
    else:
        clear = _add_amounts(g, filt, trans)
        if not (isinstance(clear, (int, float)) and clear <= 0.0):
            # The surface shows by 1 - (filter + transmit); what is behind comes
            # through by colour x filter + transmit.
            blocked = g.node("ShaderNodeBsdfTransparent", 1)
            blocked.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
            surface = _mix(g, clear, shader, blocked.outputs[0])
            passed = g.node("ShaderNodeBsdfTransparent", 1)
            g.set_or_link(passed.inputs["Color"],
                          g.vmath('ADD', _times(g, color, filt), _gray(g, trans), 1))
            add = g.node("ShaderNodeAddShader", 2)
            g.link(surface, add.inputs[0])
            g.link(passed.outputs[0], add.inputs[1])
            shader = add.outputs[0]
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


KEY = "rayscript_key"


class _KeptMaterials:
    """Materials made by earlier builds, by their description: an unchanged
    material is used again instead of being built again."""

    def __init__(self):
        self.names = {}   # description -> material name
        self.used = set()

    def forget(self):
        self.names.clear()
        self.used.clear()

    def start(self):
        self.used = set()

    def finish(self):
        for spec in [s for s in self.names if s not in self.used]:
            mat = bpy.data.materials.get(self.names.pop(spec))
            if mat is not None and mat.users == 0:
                bpy.data.materials.remove(mat)


kept = _KeptMaterials()


class MaterialCache:
    """One Blender material per distinct description, kept between builds."""

    def get(self, spec):
        try:
            hash(spec)
        except TypeError:  # a description RayScript can't compare: made each time
            return create_blender_material(spec)
        name = kept.names.get(spec)
        mat = bpy.data.materials.get(name) if name else None
        if mat is None or mat.get(KEY) != str(hash(spec)):
            mat = create_blender_material(spec)
            mat[KEY] = str(hash(spec))
            kept.names[spec] = mat.name
        kept.used.add(spec)
        return mat
