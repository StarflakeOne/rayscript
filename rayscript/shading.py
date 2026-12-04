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
        self._object = None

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
        """The shape's own coordinates. A placed shape (a sphere) has its placing
        undone, with the object's rayscript_grow and rayscript_offset (0 when
        missing), so patterns stay where POV-Ray has them."""
        if self._object is None:
            coords = self.node("ShaderNodeTexCoord", -13).outputs["Object"]
            grow = self.node("ShaderNodeAttribute", -13, attribute_type='OBJECT',
                             attribute_name="rayscript_grow")
            offset = self.node("ShaderNodeAttribute", -13, attribute_type='OBJECT',
                               attribute_name="rayscript_offset")
            scaled = self.vmath('SCALE', coords, self.math('ADD', grow.outputs["Fac"], 1.0, -13),
                                -12)
            self._object = self.vmath('ADD', scaled, offset.outputs["Vector"], -12)
        return self._object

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
        if p.param("repeat"):
            point = self._repeat(p, point)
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

    def _repeat(self, p, point):
        """warp { repeat }: the axis and width from the repeat vector; each
        repeat moves by the offset, and odd ones flip along the axes flip names."""
        rep = p.param("repeat")
        axis = max(range(3), key=lambda k: abs(rep[k]))
        width = abs(rep[axis])
        if width < 1e-9:
            return point
        parts = list(self._xyz(point))
        n = self.math('FLOOR', self.math('DIVIDE', parts[axis], width), column=-8)
        parts[axis] = self.math('SUBTRACT', parts[axis], self.math('MULTIPLY', n, width), -8)
        offset = p.param("repeat_offset") or (0.0, 0.0, 0.0)
        for k in range(3):
            if offset[k]:
                parts[k] = self.math('ADD', parts[k], self.math('MULTIPLY', n, offset[k], -8), -8)
        flip = p.param("repeat_flip") or (0.0, 0.0, 0.0)
        if any(flip):
            odd = self.math('FLOORED_MODULO', n, 2.0, -8)
            for k in range(3):
                if flip[k]:
                    mirrored = (self.math('SUBTRACT', width, parts[k], -8) if k == axis
                                else self.math('MULTIPLY', parts[k], -1.0, -8))
                    parts[k] = self.math('ADD', parts[k], self.math('MULTIPLY', odd, self.math(
                        'SUBTRACT', mirrored, parts[k], -8), -8), -8)
        combine = self.node("ShaderNodeCombineXYZ", -8)
        for k in range(3):
            self.set_or_link(combine.inputs[k], parts[k])
        return combine.outputs[0]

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
        value = self._more_patterns(p, point)
        if value is not None:
            return value
        raise ValueError(f"pattern {kind} cannot be used here")

    # -- more of POV-Ray's patterns ------------------------------------------------

    def _xyz(self, point):
        split = self.node("ShaderNodeSeparateXYZ", -6)
        self.link(point, split.inputs[0])
        return split.outputs["X"], split.outputs["Y"], split.outputs["Z"]

    def _clamp01(self, value):
        out = self.math('ADD', value, 0.0)
        out.node.use_clamp = True
        return out

    def _max(self, *values):
        out = values[0]
        for v in values[1:]:
            out = self.math('MAXIMUM', out, v)
        return out

    def _min(self, *values):
        out = values[0]
        for v in values[1:]:
            out = self.math('MINIMUM', out, v)
        return out

    def _edge(self, value):
        """0 at whole numbers, 1 half way between: distance to the nearest line, doubled."""
        f = self.math('FRACT', value)
        return self.math('MULTIPLY', self._min(f, self.math('SUBTRACT', 1.0, f)), 2.0)

    def _hex_cell(self, x, z, size):
        """The hexagon (axial q, r) around (x, z): hexagons with corners on the x
        axis and sides of the given size, as POV-Ray's hexagon pattern."""
        qf = self.math('DIVIDE', self.math('MULTIPLY', x, 2 / 3), size)
        rf = self.math('DIVIDE', self.math('ADD', self.math('MULTIPLY', x, -1 / 3),
                                           self.math('MULTIPLY', z, math.sqrt(3) / 3)), size)
        sf = self.math('SUBTRACT', self.math('MULTIPLY', qf, -1.0), rf)
        rq, rr, rs = (self.math('ROUND', v) for v in (qf, rf, sf))
        dq, dr, ds = (self.math('ABSOLUTE', self.math('SUBTRACT', a, b))
                      for a, b in ((rq, qf), (rr, rf), (rs, sf)))
        fix_q = self.math('MULTIPLY', self.math('GREATER_THAN', dq, dr),
                          self.math('GREATER_THAN', dq, ds))
        fix_r = self.math('MULTIPLY', self.math('SUBTRACT', 1.0, fix_q),
                          self.math('GREATER_THAN', dr, ds))
        q = self.math('ADD', rq, self.math('MULTIPLY', fix_q, self.math(
            'SUBTRACT', self.math('SUBTRACT', self.math('MULTIPLY', rr, -1.0), rs), rq)))
        r = self.math('ADD', rr, self.math('MULTIPLY', fix_r, self.math(
            'SUBTRACT', self.math('SUBTRACT', self.math('MULTIPLY', rq, -1.0), rs), rr)))
        return q, r

    def _more_patterns(self, p, point):
        kind = p.kind
        if kind == "aoi":
            weight = self.node("ShaderNodeLayerWeight", -6)
            return weight.outputs["Facing"]
        if kind == "boxed":
            x, y, z = self._xyz(point)
            m = self._max(*(self.math('ABSOLUTE', v) for v in (x, y, z)))
            return self._clamp01(self.math('SUBTRACT', 1.0, m))
        if kind == "planar":
            _, y, _ = self._xyz(point)
            return self._clamp01(self.math('SUBTRACT', 1.0, self.math('ABSOLUTE', y)))
        if kind == "cells":
            floor = self.node("ShaderNodeVectorMath", -6, operation='FLOOR')
            self.link(point, floor.inputs[0])
            noise = self.node("ShaderNodeTexWhiteNoise", -6, noise_dimensions='3D')
            self.link(floor.outputs["Vector"], noise.inputs["Vector"])
            return noise.outputs["Value"]
        if kind == "facets":
            v = self.node("ShaderNodeTexVoronoi", -6, feature='F1')
            self.link(point, v.inputs["Vector"])
            v.inputs["Scale"].default_value = 1.0 / max(p.param("size", 0.1), 1e-3)
            return v.outputs["Distance"]
        if kind == "quilted":
            x, y, z = self._xyz(point)
            m = self._max(*(self.math('SUBTRACT', 1.0, self._edge(self.math('ADD', v, 0.5)))
                            for v in (x, y, z)))
            return self.math('SUBTRACT', 1.0, self.math('POWER', m, 3.0))
        if kind == "slope":
            geo = self.node("ShaderNodeNewGeometry", -7)
            split = self.node("ShaderNodeSeparateXYZ", -6)
            self.link(geo.outputs["Normal"], split.inputs[0])
            pov = self.node("ShaderNodeCombineXYZ", -6)  # Blender's z up is POV-Ray's y
            self.link(split.outputs["X"], pov.inputs["X"])
            self.link(split.outputs["Z"], pov.inputs["Y"])
            self.link(split.outputs["Y"], pov.inputs["Z"])
            d = p.param("direction", (0.0, 1.0, 0.0))
            length = math.sqrt(sum(c * c for c in d)) or 1.0
            facing = self.vmath('DOT_PRODUCT', pov.outputs[0], tuple(c / length for c in d))
            return self.math('MULTIPLY', self.math('ADD', facing, 1.0), 0.5)
        if kind in ("spiral1", "spiral2"):
            x, _, z = self._xyz(point)
            turns = self.math('DIVIDE', self.math('ARCTAN2', x, z), TWO_PI)
            r = self.vmath('LENGTH', self._flat(point))
            arms = p.param("arms", 1.0)
            one = self._triangle(self.math('ADD', self.math('MULTIPLY', turns, arms), r))
            if kind == "spiral1":
                return one
            other = self._triangle(self.math('ADD', self.math('MULTIPLY', turns, -arms), r))
            return self.math('MULTIPLY', self.math('ADD', one, other), 0.5)
        if kind == "hexagon":
            x, _, z = self._xyz(point)
            q, r = self._hex_cell(self.math('ABSOLUTE', x), self.math('ABSOLUTE', z), 1.0)
            colour = self.math('FLOORED_MODULO', self.math('SUBTRACT', q, r), 3.0)
            return self.math('MULTIPLY', colour, 0.5)
        if kind == "tiling":
            x, _, z = self._xyz(point)
            kind_no = p.param("tiling", 1)
            if kind_no == 2:  # hexagons
                size = 1.0  # sides of 1, as POV-Ray's
                q, r = self._hex_cell(x, z, size)
                cx = self.math('MULTIPLY', q, 1.5 * size)
                cz = self.math('MULTIPLY', self.math('ADD', r, self.math('MULTIPLY', q, 0.5)),
                               math.sqrt(3) * size)
                dx, dz = self.math('SUBTRACT', x, cx), self.math('SUBTRACT', z, cz)
                dist = self._max(*(self.math('ABSOLUTE', self.math('ADD', self.math(
                    'MULTIPLY', dx, math.cos(a)), self.math('MULTIPLY', dz, math.sin(a))))
                    for a in (math.pi / 6, math.pi / 2, 5 * math.pi / 6)))
                return self._clamp01(self.math('SUBTRACT', 1.0, self.math(
                    'DIVIDE', dist, math.sqrt(3) / 2 * size)))
            if kind_no == 3:  # triangles
                h = math.sqrt(3) / 2
                bands = [self._edge(self.math('DIVIDE', self.math('ADD', self.math(
                    'MULTIPLY', x, math.cos(a)), self.math('MULTIPLY', z, math.sin(a))), h))
                    for a in (math.pi / 2, math.pi / 6, 5 * math.pi / 6)]
                return self._clamp01(self.math('MULTIPLY', self._min(*bands), 1.5))
            return self._min(self._edge(x), self._edge(z))  # squares
        if kind == "mandel":
            x, y, _ = self._xyz(point)
            zr, zi, count = 0.0, 0.0, 0.0
            n = p.param("iterations", 25)
            for _ in range(n):
                zr2 = self.math('ADD', self.math('SUBTRACT', self.math('MULTIPLY', zr, zr),
                                                 self.math('MULTIPLY', zi, zi)), x)
                zi2 = self.math('ADD', self.math('MULTIPLY', self.math('MULTIPLY', zr, zi), 2.0), y)
                # Kept in bounds: escaped points stay escaped, and nothing overflows.
                zr = self.math('MAXIMUM', self.math('MINIMUM', zr2, 4.0), -4.0)
                zi = self.math('MAXIMUM', self.math('MINIMUM', zi2, 4.0), -4.0)
                inside = self.math('LESS_THAN', self.math('ADD', self.math('MULTIPLY', zr, zr),
                                                          self.math('MULTIPLY', zi, zi)), 4.0)
                count = inside if count == 0.0 else self.math('ADD', count, inside)
            frac = self.math('DIVIDE', count, float(n))
            return self.math('MULTIPLY', frac, self.math('LESS_THAN', frac, 0.999))
        return None

    def _flat(self, point):
        split = self.node("ShaderNodeSeparateXYZ", -6)
        self.link(point, split.inputs[0])
        flat = self.node("ShaderNodeCombineXYZ", -6)
        self.link(split.outputs["X"], flat.inputs["X"])
        self.link(split.outputs["Z"], flat.inputs["Z"])
        return flat.outputs[0]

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
        if isinstance(pigment, Pattern) and pigment.param("pigment_map"):
            return self._pigment_map(pigment)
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

    def blend_factors(self, pattern, positions):
        """For a map's stops: how much each one shows, as POV-Ray blends maps
        (each next stop takes over between its position and the one before)."""
        value = self.pattern_value(pattern)
        factors = []
        for prev, pos in zip(positions, positions[1:]):
            span = max(pos - prev, 1e-6)
            if pattern.constant:
                f = self.math('GREATER_THAN', value, pos - 1e-6)
            else:
                f = self._clamp01(self.math('DIVIDE', self.math('SUBTRACT', value, prev), span))
            factors.append(f)
        return factors

    def _pigment_map(self, pattern):
        """pigment_map: pigments blended by the pattern."""
        stops = pattern.param("pigment_map")
        colors = []
        for _, pig in stops:
            colors.append(self.pigment(pig))
        factors = self.blend_factors(pattern, [pos for pos, _ in stops])
        out = colors[0]
        for f, c in zip(factors, colors[1:]):
            mix = self.node("ShaderNodeMix", -2, data_type='RGBA')
            self.set_or_link(mix.inputs["Factor"], f)
            self.set_or_link(mix.inputs[6], out)
            self.set_or_link(mix.inputs[7], c)
            out = mix.outputs[2]
        self.last_filter = self.last_transmit = None
        return out

    def height(self, pattern):
        """The bump height of a normal pattern, with its normal_map if it has one."""
        stops = pattern.param("normal_map")
        if not stops:
            return self.math('MULTIPLY', self.pattern_value(pattern), 1.0)
        heights = [self.math('MULTIPLY', self.pattern_value(n), n.amount) if n is not None
                   else 0.0 for _, n in stops]
        factors = self.blend_factors(pattern, [pos for pos, _ in stops])
        out = heights[0]
        for f, h in zip(factors, heights[1:]):
            out = self.math('ADD', self.math('MULTIPLY', out, self.math('SUBTRACT', 1.0, f)),
                            self.math('MULTIPLY', h, f))
        return out

    def normal(self, pattern):
        bump = self.node("ShaderNodeBump", -2)
        if pattern.param("normal_map"):
            self.link(self.height(pattern), bump.inputs["Height"])
            bump.inputs["Strength"].default_value = 1.0
            bump.inputs["Distance"].default_value = BUMP_DISTANCE
            return bump.outputs["Normal"]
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
    # The interior's ior is for what bends light; other surfaces keep Blender's
    # 1.5, which Specular IOR Level scales (an ior of 1 would give no highlights).
    inp["IOR"].default_value = spec.interior.ior if _bends_light(spec) else 1.5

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
    g.link(_shader(g, spec, bsdf), output.inputs["Surface"])


def _shader(g, spec, bsdf=None):
    """The surface shader of a texture; a texture_map mixes its textures' shaders."""
    if spec.blend:
        pattern, stops = spec.blend
        shaders = [_shader(g, t, bsdf if i == 0 else None) for i, (_, t) in enumerate(stops)]
        out = shaders[0]
        for f, s in zip(g.blend_factors(pattern, [pos for pos, _ in stops]), shaders[1:]):
            out = _mix(g, f, out, s)
        return out
    if bsdf is None:
        bsdf = g.node("ShaderNodeBsdfPrincipled", 0)
    shader, color, filt, trans = _bsdf(g, spec, bsdf)
    inp = bsdf.inputs

    # See-through. With an interior() whose ior bends light, filter and transmit
    # are glass, as in POV-Ray. With one whose ior is 1, light passes straight
    # through: tinted by the colour where it filters, unchanged where it
    # transmits. Without an interior(), filter alone has always meant glass.
    if _bends_light(spec):
        clear = _add_amounts(g, filt, trans)
        if spec.interior.dispersion > 1.0:
            # Dispersion: red, green and blue each bend by their own ior.
            spread = spec.interior.dispersion ** 0.5
            ior = spec.interior.ior
            tint = color if not isinstance(filt, (int, float)) or filt > 0.0 else (1.0, 1.0, 1.0)
            parts = []
            for k, n in enumerate((ior / spread, ior, ior * spread)):
                glass = g.node("ShaderNodeBsdfGlass", 0)
                band = [0.0, 0.0, 0.0]
                band[k] = 1.0
                g.set_or_link(glass.inputs["Color"], g.vmath('MULTIPLY', tint, tuple(band), 0))
                glass.inputs["IOR"].default_value = n
                glass.inputs["Roughness"].default_value = 0.0
                parts.append(glass.outputs[0])
            shader = _mix(g, clear, shader, _add(g, parts))
        else:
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
    return shader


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
