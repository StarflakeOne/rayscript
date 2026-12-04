"""POV-Ray's built-in functions that Python doesn't have under the same name."""

import math

import numpy as np

from mathutils import Matrix, Vector


def _v(value):
    return Vector(tuple(value))


def frange(start, end, step=1):
    """start, start + step, ... up to and including end, as POV-Ray's #for."""
    if step == 0:
        raise ValueError("frange step must not be 0")
    out, i = [], 0
    while True:
        value = start + i * step
        if (step > 0 and value > end + 1e-9) or (step < 0 and value < end - 1e-9):
            return out
        out.append(int(value) if isinstance(start, int) and isinstance(step, int) else value)
        i += 1


def select(a, b, c, d=None):
    """b if a < 0, otherwise c (with d: c if a == 0, d if a > 0)."""
    if isinstance(a, np.ndarray):
        if d is None:
            return np.where(a < 0, b, c)
        return np.where(a < 0, b, np.where(a == 0, c, d))
    if d is None:
        return b if a < 0 else c
    return b if a < 0 else (c if a == 0 else d)


def vlength(v):
    return _v(v).length


def vnormalize(v):
    return _v(v).normalized()


def vdot(a, b):
    return _v(a).dot(_v(b))


def vcross(a, b):
    return _v(a).cross(_v(b))


def vrotate(v, angles):
    """v rotated by angles in degrees, around x, then y, then z."""
    rx, ry, rz = (math.radians(a) for a in angles)
    m = Matrix.Rotation(rz, 3, 'Z') @ Matrix.Rotation(ry, 3, 'Y') @ Matrix.Rotation(rx, 3, 'X')
    return m @ _v(v)


def vaxis_rotate(v, axis, angle):
    """v rotated angle degrees around axis."""
    return Matrix.Rotation(math.radians(angle), 3, _v(axis).normalized()) @ _v(v)


def color_parts(value, size):
    """A POV-Ray colour with filter/transmit as a tuple of size numbers (a number fills all)."""
    if isinstance(value, (int, float)):
        return (float(value),) * size
    parts = tuple(float(c) for c in value)
    return parts + (0.0,) * (size - len(parts))


class Missing:
    """A name from a POV-Ray include file that RayScript doesn't have.
    Shapes made from it are left out; as a texture it gives the default look."""

    def __init__(self, name):
        self.name = name

    def __getattr__(self, _attr):
        return lambda *a, **k: self

    def __call__(self, *a, **k):
        return self

    def __getitem__(self, _key):
        return self

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

    # Maths with a missing value gives a missing value; it counts as 0 and false.
    def _same(self, *_a):
        return self

    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = _same
    __truediv__ = __rtruediv__ = __floordiv__ = __rfloordiv__ = _same
    __mod__ = __rmod__ = __pow__ = __rpow__ = __matmul__ = __rmatmul__ = _same
    __neg__ = __pos__ = __abs__ = _same

    def _false(self, _other):
        return False

    __lt__ = __le__ = __gt__ = __ge__ = _false

    def __bool__(self):
        return False

    def __int__(self):
        return 0

    __index__ = __int__

    def __float__(self):
        return 0.0

    def __repr__(self):
        return f"<missing {self.name}>"


def ln(value):
    return np.log(value) if isinstance(value, np.ndarray) else math.log(value)


def mod(a, b):
    """The remainder of a / b with the sign of a, as POV-Ray's mod."""
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return np.fmod(a, b)
    return math.fmod(a, b)


def pov_dimensions(array):
    """POV-Ray's dimensions(): how many dimensions an array has."""
    n = 0
    while isinstance(array, list):
        n += 1
        array = array[0] if array else None
    return n


def pov_str(value, length=0, precision=-1):
    from .povinc import pov_str as s
    return s(value, length, precision)


def vstr(count, v, sep, length=0, precision=-1):
    from .povinc import vstr as s
    return s(count, v, sep, length, precision)


FUNCTIONS = {
    "Missing": Missing, "clock": 0.0, "color_parts": color_parts, "frange": frange,
    "ln": ln, "mod": mod, "select": select,
    "vaxis_rotate": vaxis_rotate, "vcross": vcross, "vdot": vdot, "vlength": vlength,
    "vnormalize": vnormalize, "vrotate": vrotate,
    "pov_dimensions": pov_dimensions, "pov_str": pov_str, "vstr": vstr,
}
