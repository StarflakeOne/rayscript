"""POV-Ray's standard include files with macros, written for RayScript.

rand.inc, math.inc, transforms.inc, strings.inc, consts.inc, arrays.inc and
functions.inc are built in: include("rand.inc") (or a converted #include)
makes their names available. They behave as POV-Ray's documented macros.
"""

import math

import numpy as np

from . import implicit, povfuncs


def _vec(*values):
    from .language import vec
    return vec(*values)


def _v3(value):
    if isinstance(value, (int, float)):
        return _vec(value, value, value)
    return _vec(*tuple(value)[:3])


# ---------------------------------------------------------------------------
# rand.inc
# ---------------------------------------------------------------------------

def _rand_inc():
    from .language import seed

    gauss = {"next": None}

    def SRand(rs):
        return 2.0 * rs.random() - 1.0

    def RRand(mn, mx, rs):
        return rs.random() * (mx - mn) + mn

    def VRand(rs):
        return _vec(rs.random(), rs.random(), rs.random())

    def VRand_In_Box(mn, mx, rs):
        a, b = _v3(mn), _v3(mx)
        return _vec(*(RRand(a[i], b[i], rs) for i in range(3)))

    def VRand_On_Sphere(rs):
        while True:
            v = _vec(SRand(rs), SRand(rs), SRand(rs))
            n = v.length
            if 1e-6 < n <= 1.0:
                return v / n

    def VRand_In_Sphere(rs):
        while True:
            v = _vec(SRand(rs), SRand(rs), SRand(rs))
            if v.length <= 1.0:
                return v

    def Prob(p, rs):
        return rs.random() < p

    def Rand_Gauss(mu, sigma, rs):
        if gauss["next"] is None:
            a = rs.random() * 2 * math.pi
            r = math.sqrt(-2 * math.log(1 - rs.random()))
            z, gauss["next"] = math.cos(a) * r, math.sin(a) * r
        else:
            z, gauss["next"] = gauss["next"], None
        return mu + z * sigma

    def Rand_Normal(mu, sigma, rs):
        return rs.gauss(mu, sigma)

    def Rand_Cauchy(mu, sigma, rs):
        return mu + sigma * math.tan(math.pi * (rs.random() - 0.5))

    def Rand_Gamma(alpha, beta, rs):
        if alpha <= 0 or beta <= 0:
            raise ValueError("Rand_Gamma: Alpha and Beta must be greater than 0")
        return rs.gammavariate(alpha, 1.0) * beta

    def Rand_Beta(alpha, beta, rs):
        return rs.betavariate(alpha, beta)

    def Rand_Chi_Square(n, rs):
        return Rand_Gamma(2, 0.5 * int(n), rs)

    def Rand_Student(n, rs):
        return Rand_Gauss(0, 1, rs) / math.sqrt(Rand_Chi_Square(n, rs) / n)

    def Rand_F_Dist(n, m, rs):
        return (m * Rand_Chi_Square(m, rs)) / (n * Rand_Chi_Square(n, rs))

    def Rand_Triangle(mn, mx, mode, rs):
        return rs.triangular(mn, mx, mode)

    def Rand_Erlang(mu, k, rs):
        prod = 1.0
        for _ in range(int(k)):
            prod *= 1.0 - rs.random()
        return -mu * math.log(prod)

    def Rand_Exp(lam, rs):
        return -math.log(1.0 - rs.random()) / lam

    def Rand_Lognormal(mu, sigma, rs):
        return math.exp(Rand_Gauss(mu, sigma, rs))

    def Rand_Pareto(alpha, rs):
        return 1.0 / pow(1.0 - rs.random(), 1.0 / alpha)

    def Rand_Weibull(alpha, beta, rs):
        return alpha * pow(-math.log(1.0 - rs.random()), 1.0 / beta)

    def Rand_Bernoulli(p, rs):
        return p >= rs.random()

    def Rand_Binomial(n, p, rs):
        return sum(1 for _ in range(int(n)) if rs.random() <= p)

    def Rand_Geo(p, rs):
        return math.ceil(math.log(1.0 - rs.random()) / math.log(1.0 - p))

    def Rand_Poisson(mu, rs):
        limit, prod, k = math.exp(-mu), rs.random(), 0
        while prod >= limit:
            prod *= rs.random()
            k += 1
        return k

    def Rand_Spline(spl, rs):
        while True:
            value = rs.random()
            if spl(value)[1] >= rs.random():
                return value

    def VRand_In_Obj(obj, rs):
        return povfuncs.Missing("VRand_In_Obj")

    names = {k: v for k, v in locals().items() if k[0].isupper() and callable(v)}
    names.update(RdmA=seed(574647), RdmB=seed(324879), RdmC=seed(296735), RdmD=seed(978452))
    return names


# ---------------------------------------------------------------------------
# math.inc
# ---------------------------------------------------------------------------

def _math_inc():
    from .language import vec

    def _n(v):
        v = _v3(v)
        n = v.length
        return v / n if n else v

    def even(x):
        return 1 if math.fmod(x, 2) == 0 else 0

    def odd(x):
        return 0 if math.fmod(x, 2) == 0 else 1

    def sgn(x):
        return -1 if x < 0 else (1 if x > 0 else 0)

    def clip(x, lo, hi):
        return min(hi, max(x, lo))

    def clamp(x, lo, hi):
        r = math.fmod(x - lo, hi - lo)
        return r + (hi if r < 0 else lo)

    def adj_range(x, lo, hi):
        return x * (hi - lo) + lo

    def adj_range2(x, lo, hi, new_lo, new_hi):
        return ((x - lo) / (hi - lo)) * (new_hi - new_lo) + new_lo

    def Interpolate(gc, gs, ge, ts, te, method):
        t = (gc - gs) / (ge - gs)
        if method != 0:
            return ts + (te - ts) * pow(t, method)
        f = (1 - math.cos(t * math.pi)) * 0.5
        return ts * (1 - f) + te * f

    def Mean(a):
        return sum(a) / len(a)

    def Std_Dev(a, m):
        return math.sqrt(sum((v - m) ** 2 for v in a) / len(a))

    def VSqr(v):
        v = _v3(v)
        return v * v

    def VPow(v, p):
        v = _v3(v)
        return vec(pow(v[0], p), pow(v[1], p), pow(v[2], p))

    def VEq(a, b):
        return tuple(_v3(a)) == tuple(_v3(b))

    def VZero(v):
        return all(c == 0 for c in _v3(v))

    def VCos_Angle(a, b):
        return _n(a).dot(_n(b))

    def VAngle(a, b):
        return math.acos(min(1.0, _n(a).dot(_n(b))))

    def VAngleD(a, b):
        return math.degrees(VAngle(a, b))

    def VRotation(a, b, axis):
        angle = math.acos(min(_n(a).dot(_n(b)), 1.0))
        return -angle if _v3(axis).dot(_v3(a).cross(_v3(b))) < 0 else angle

    def VRotationD(a, b, axis):
        return math.degrees(VRotation(a, b, axis))

    def VDist(a, b):
        return (_v3(a) - _v3(b)).length

    def VPerp_To_Vector(v):
        v = _v3(v)
        if v.length == 0:
            return vec(0, 0, 0)
        smallest = min(abs(v[0]), abs(v[1]), abs(v[2]))
        axis = (0, 0, 1) if abs(v[2]) == smallest else (0, 1, 0) if abs(v[1]) == smallest else (1, 0, 0)
        return _n(v.cross(vec(*axis)))

    def VPerp_To_Plane(a, b):
        return _n(_v3(a).cross(_v3(b)))

    def VPerp_Adjust(v, axis):
        axis = _v3(axis)
        return _n(axis.cross(_v3(v)).cross(axis))

    def VProject_Plane(v, axis):
        a = _n(axis)
        v = _v3(v)
        return v - a * v.dot(a)

    def VProject_Axis(v, axis):
        axis = _v3(axis)
        return axis * (_v3(v).dot(axis) / axis.dot(axis))

    def VMin(v):
        return min(_v3(v))

    def VMax(v):
        return max(_v3(v))

    def VWith_Len(v, length):
        return _n(v) * length

    def vGradient(fn, p, eps=1e-5):
        p = _v3(p)
        return vec(*((fn(*(p + vec(*[eps if j == i else 0 for j in range(3)])))
                      - fn(*(p - vec(*[eps if j == i else 0 for j in range(3)])))) / (2 * eps)
                     for i in range(3)))

    def Gradient_Length(fn, p):
        return vGradient(fn, p).length

    def Gradient_Directional(fn, p, direction):
        return vGradient(fn, p).dot(_n(direction))

    names = {k: v for k, v in locals().items() if not k.startswith("_") and callable(v)
             and k not in ("vec",)}
    names.update(
        sind=lambda a: math.sin(math.radians(a)), cosd=lambda a: math.cos(math.radians(a)),
        tand=lambda a: math.tan(math.radians(a)), asind=lambda v: math.degrees(math.asin(v)),
        acosd=lambda v: math.degrees(math.acos(v)), atand=lambda v: math.degrees(math.atan(v)),
        atan2d=lambda a, b: math.degrees(math.atan2(a, b)),
        max3=lambda a, b, c: max(a, b, c), min3=lambda a, b, c: min(a, b, c),
        f_sqr=lambda v: v * v)
    return names


# ---------------------------------------------------------------------------
# transforms.inc
# ---------------------------------------------------------------------------

def _transforms_inc():
    from .language import Transform, matrix, transform, vec

    m = _math_inc()

    def Shear_Trans(a, b, c):
        a, b, c = _v3(a), _v3(b), _v3(c)
        return matrix(*a, *b, *c, 0, 0, 0)

    def Matrix_Trans(a, b, c, d):
        a, b, c, d = _v3(a), _v3(b), _v3(c), _v3(d)
        return matrix(*a, *b, *c, *d)

    def Point_At_Trans(y_axis):
        y_ = _v3(y_axis).normalized()
        x_ = m["VPerp_To_Vector"](y_)
        return Shear_Trans(x_, y_, x_.cross(y_))

    def Axial_Scale_Trans(axis, amount):
        p = Point_At_Trans(axis)
        return p.inverse().scale((1, amount, 1)).transform(p)

    def Axis_Rotate_Trans(axis, angle):
        from .povfuncs import vaxis_rotate
        vx = _v3(vaxis_rotate((1, 0, 0), axis, angle))
        vy = _v3(vaxis_rotate((0, 1, 0), axis, angle))
        vz = _v3(vaxis_rotate((0, 0, 1), axis, angle))
        return matrix(*vx, *vy, *vz, 0, 0, 0)

    def Rotate_Around_Trans(rotation, point):
        p = _v3(point)
        return transform().translate(-p).rotate(rotation).translate(p)

    def Reorient_Trans(axis1, axis2):
        x1, x2 = _v3(axis1).normalized(), _v3(axis2).normalized()
        yy = x1.cross(x2)
        if yy.length > 0:
            vy = yy.normalized()
            z1, z2 = x1.cross(vy).normalized(), x2.cross(vy).normalized()
            return (matrix(x1[0], vy[0], z1[0], x1[1], vy[1], z1[1], x1[2], vy[2], z1[2], 0, 0, 0)
                    .transform(matrix(*x2, *vy, *z2, 0, 0, 0)))
        if (x1 - x2).length == 0:
            return transform()
        return Axis_Rotate_Trans(m["VPerp_To_Vector"](x2), 180)

    def Center_Trans(obj, axis):
        lo, hi = _extents(obj)
        if lo is None:
            return povfuncs.Missing("Center_Trans")
        return transform().translate(-_v3(axis) * ((hi - lo) / 2 + lo))

    def Align_Trans(obj, axis, pt):
        lo, hi = _extents(obj)
        if lo is None:
            return povfuncs.Missing("Align_Trans")
        axis, t = _v3(axis), transform()
        for i in range(3):
            unit = vec(*[1 if j == i else 0 for j in range(3)])
            if axis[i] < -0.5:
                t = t.translate(unit * (pt - lo[i]))
            elif axis[i] > 0.5:
                t = t.translate(unit * (pt - hi[i]))
        return t

    def Spline_Trans(spline, time, sky, foresight, banking):
        loc = _v3(spline(time))
        nxt = _v3(spline(time + foresight))
        prv = _v3(spline(time - foresight))
        forward = (nxt - loc).normalized()
        right = m["VPerp_To_Plane"](sky, forward)
        up = m["VPerp_To_Plane"](forward, right)
        bank = math.degrees(math.atan2(m["VRotation"](
            m["VProject_Plane"](nxt - loc, sky), m["VProject_Plane"](loc - prv, sky), up)
            * banking, 1))
        return transform().rotate((0, 0, bank)).transform(Matrix_Trans(right, up, forward, loc))

    def vtransform(v, t):
        return t.apply(v)

    def vinv_transform(v, t):
        return t.inverse().apply(v)

    del Transform
    return {k: v for k, v in locals().items() if k not in ("m", "matrix", "transform", "vec")
            and callable(v)}


def _extents(obj):
    """The box around a shape (lo, hi), or (None, None) if RayScript can't tell."""
    from mathutils import Vector
    from .language import Shape, vec
    if not isinstance(obj, Shape):
        return None, None
    box = _local_box(obj)
    if box is None:
        return None, None
    lo, hi = box
    corners = [obj.matrix @ Vector((x, y, z, 1.0))
               for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return (vec(*(min(c[i] for c in corners) for i in range(3))),
            vec(*(max(c[i] for c in corners) for i in range(3))))


def _local_box(obj):
    p, k = obj.params, obj.kind
    if k == "sphere":
        c, r = p["center"], p["radius"]
        return [c[i] - r for i in range(3)], [c[i] + r for i in range(3)]
    if k == "box":
        a, b = p["corner1"], p["corner2"]
        return [min(a[i], b[i]) for i in range(3)], [max(a[i], b[i]) for i in range(3)]
    if k in ("cylinder", "cone"):
        a, b = p.get("base"), p.get("cap")
        r = max(p.get("radius", 0), p.get("base_radius", 0), p.get("cap_radius", 0))
        if a is None or b is None:
            return None
        return ([min(a[i], b[i]) - r for i in range(3)], [max(a[i], b[i]) + r for i in range(3)])
    if k == "torus":
        r = p["major"] + p["minor"]
        return [-r, -p["minor"], -r], [r, p["minor"], r]
    if k in ("union", "merge") and obj.children:
        boxes = [_extents(c) for c in obj.children]
        if any(b[0] is None for b in boxes):
            return None
        return ([min(b[0][i] for b in boxes) for i in range(3)],
                [max(b[1][i] for b in boxes) for i in range(3)])
    if k in ("intersection", "difference") and obj.children:
        return _extents(obj.children[0]) if k == "difference" else None
    return None


# ---------------------------------------------------------------------------
# strings.inc and str()/vstr()
# ---------------------------------------------------------------------------

def pov_str(value, length=0, precision=-1):
    """POV-Ray's str(A, L, P): at least |L| characters (zeros when L < 0),
    P digits after the point (6 when P < 0)."""
    digits = 6 if precision < 0 else int(precision)
    text = f"{float(value):.{digits}f}"
    width = abs(int(length))
    if length < 0:
        sign = "-" if text.startswith("-") else ""
        return sign + text.lstrip("-").rjust(width - len(sign), "0")
    return text.rjust(width)


def vstr(count, v, sep, length=0, precision=-1):
    """POV-Ray's vstr(N, V, Separator, L, P)."""
    v = tuple(v) if not isinstance(v, (int, float)) else (v,) * int(count)
    return str(sep).join(pov_str(c, length, precision) for c in v[:int(count)])


def _strings_inc():
    def Str(a):
        return pov_str(a, 0, -1)

    def VStr2D(v):
        return f"<{vstr(2, v, ',', 0, -1)}>"

    def VStr(v):
        return f"<{vstr(3, v, ',', 0, -1)}>"

    def Vstr2D(v, length, precision):
        return f"<{vstr(2, v, ',', length, precision)}>"

    def Vstr(v, length, precision):
        return f"<{vstr(3, v, ',', length, precision)}>"

    def CRGBStr(c, length, precision):
        c = tuple(c)
        return "color rgb <   " + ", ".join(pov_str(v, length, precision) for v in c[:3]) + ">"

    def CRGBFTStr(c, length, precision):
        c = tuple(c) + (0, 0)
        return "color rgbft < " + ", ".join(pov_str(v, length, precision) for v in c[:5]) + ">"

    def Triangle_Str(a, b, c):
        return "triangle {" + ",".join(f"<{vstr(3, p, ',', 0, -1)}>" for p in (a, b, c)) + "}"

    def Smooth_Triangle_Str(a, na, b, nb, c, nc):
        return ("smooth_triangle {"
                + ",".join(f"<{vstr(3, p, ',', 0, -1)}>" for p in (a, na, b, nb, c, nc)) + "}")

    def Parse_String(_text):
        return povfuncs.Missing("Parse_String")

    return {k: v for k, v in locals().items() if callable(v)}


# ---------------------------------------------------------------------------
# consts.inc
# ---------------------------------------------------------------------------

def _consts_inc():
    from .language import vec
    names = {
        "e": math.e, "o": vec(0, 0, 0), "xy": vec(1, 1, 0), "yz": vec(0, 1, 1),
        "xz": vec(1, 0, 1),
        "Plane_Map": 0, "Sphere_Map": 1, "Cylinder_Map": 2, "Torus_Map": 5,
        "Bi": 2, "Norm": 4, "Uniform_Fog": 1, "Ground_Fog": 2,
        "Hex_Blur1": 7, "Hex_Blur2": 19, "Hex_Blur3": 37,
        "ISOTROPIC_SCATTERING": 1, "MIE_HAZY_SCATTERING": 2, "MIE_MURKY_SCATTERING": 3,
        "RAYLEIGH_SCATTERING": 4, "HENYEY_GREENSTEIN_SCATTERING": 5,
    }
    # Refractive indices (physical values) and their dispersion.
    names.update({
        "Air_Ior": 1.000292, "Water_Ior": 1.33, "Ice_Ior": 1.31, "Crown_Glass_Ior": 1.51,
        "Flint_Glass_Ior": 1.71, "Flint_Glass_Light_Ior": 1.575,
        "Flint_Glass_Medium_Ior": 1.62, "Flint_Glass_Heavy_Ior": 1.65,
        "Quartz_Glass_Ior": 1.458, "Quartz_Ior": 1.546, "Diamond_Ior": 2.42,
        "Plexiglas_Ior": 1.5, "Fluorite_Ior": 1.434, "Gypsum_Ior": 1.525, "Salt_Ior": 1.544,
        "Citrine_Ior": 1.55, "Amethyst_Ior": 1.55, "Beryl_Ior": 1.575,
        "Aquamarine_Ior": 1.58, "Emerald_Ior": 1.58, "Topaz_Ior": 1.62, "Apatite_Ior": 1.64,
        "Tourmaline_Ior": 1.64, "Corundum_Ior": 1.765, "Ruby_Ior": 1.765,
        "Sapphire_Ior": 1.765, "Quartz_Glass_Dispersion": 1.012, "Water_Dispersion": 1.007,
        "Diamond_Dispersion": 1.035, "Sapphire_Dispersion": 1.015,
    })
    # Camera angles: FoV_N gives the camera angle of N degrees.
    for deg in range(15, 166, 15):
        names[f"FoV_{deg}"] = deg
    return names


# ---------------------------------------------------------------------------
# arrays.inc
# ---------------------------------------------------------------------------

def _arrays_inc():
    def Rand_Array_Item(array, stream):
        return array[int(stream.random() * 0.9999999 * len(array))]

    def Resize_Array(array, size):
        size = int(size)
        array[:] = (list(array) + [None] * size)[:size]
        return array

    def Reverse_Array(array):
        array.reverse()
        return array

    def Sort_Array(array):
        array.sort()
        return array

    def Sort_Partial_Array(array, first, last):
        first, last = int(first), int(last)
        array[first:last + 1] = sorted(array[first:last + 1])
        return array

    return {k: v for k, v in locals().items() if callable(v)}


# ---------------------------------------------------------------------------
# functions.inc: the surfaces and patterns RayScript knows
# ---------------------------------------------------------------------------

def _frac(v):
    return v - np.floor(v) if isinstance(v, np.ndarray) else v - math.floor(v)


def _functions_inc():
    sqrt, atan2, acos = (implicit.function_namespace()[n] for n in ("sqrt", "atan2", "acos"))
    noise = implicit.f_noise3d

    def clip01(v):
        return np.clip(v, 0.0, 1.0) if isinstance(v, np.ndarray) else min(max(v, 0.0), 1.0)

    def f_r(x, y, z):
        return sqrt(x * x + y * y + z * z)

    def f_th(x, y, z):
        return atan2(x, z)

    def f_ph(x, y, z):
        r = f_r(x, y, z)
        return acos(y / np.maximum(r, 1e-12) if isinstance(r, np.ndarray) else y / max(r, 1e-12))

    def f_snoise3d(x, y, z):
        return 2 * noise(x, y, z) - 1

    def f_dents(x, y, z):
        return noise(x, y, z) ** 3

    def f_gradientX(x, y, z):
        return _frac(x)

    def f_gradientY(x, y, z):
        return _frac(y)

    def f_gradientZ(x, y, z):
        return _frac(z)

    def f_spherical(x, y, z):
        return clip01(1 - f_r(x, y, z))

    def f_cylindrical(x, y, z):
        return clip01(1 - sqrt(x * x + z * z))

    def f_planar(x, y, z):
        return clip01(1 - abs(y))

    def f_boxed(x, y, z):
        m = np.maximum(np.maximum(abs(x), abs(y)), abs(z)) if isinstance(x, np.ndarray) \
            else max(abs(x), abs(y), abs(z))
        return clip01(1 - m)

    def f_onion(x, y, z):
        return _frac(f_r(x, y, z))

    def f_wood(x, y, z):
        return _frac(sqrt(x * x + y * y))

    def f_radial(x, y, z):
        return _frac(atan2(x, z) / (2 * math.pi) + 0.5)

    def f_checker(x, y, z):
        s = (np.floor(x) + np.floor(y) + np.floor(z)) if isinstance(x, np.ndarray) \
            else (math.floor(x) + math.floor(y) + math.floor(z))
        return s % 2

    def f_leopard(x, y, z):
        s = implicit.function_namespace()["sin"]
        return ((s(x) + s(y) + s(z)) / 3) ** 2

    def f_ripples(x, y, z):
        c = implicit.function_namespace()["cos"]
        return 0.5 + 0.5 * c(2 * math.pi * f_r(x, y, z))

    def f_waves(x, y, z):
        return f_ripples(x, y, z)

    def f_granite(x, y, z):
        total, scale = 0.0, 1.0
        for _ in range(6):
            total = total + abs(noise(x * 4 * scale, y * 4 * scale, z * 4 * scale) - 0.5) / scale
            scale *= 2
        return clip01(total)

    def f_marble(x, y, z):
        t = _frac(x + 0.5 * f_snoise3d(x, y, z))
        return 1 - abs(2 * t - 1)

    def f_agate(x, y, z):
        s = implicit.function_namespace()["sin"]
        return 0.5 + 0.5 * s(2 * math.pi * (z + 2 * noise(x, y, z)))

    def f_wrinkles(x, y, z):
        return f_granite(x / 4, y / 4, z / 4)

    def f_sine_wave(v, frequency, phase):
        s = implicit.function_namespace()["sin"]
        return s(v * frequency * 2 * math.pi + phase)

    names = {k: v for k, v in locals().items() if k.startswith("f_")}
    names.update(f_noise3d=noise, f_bozo=noise, f_bumps=noise, f_spotted=noise,
                 f_sphere=implicit.f_sphere, f_torus=implicit.f_torus,
                 f_rounded_box=implicit.f_rounded_box)
    return names


MODULES = {
    "arrays.inc": _arrays_inc, "consts.inc": _consts_inc, "functions.inc": _functions_inc,
    "math.inc": _math_inc, "rand.inc": _rand_inc, "strings.inc": _strings_inc,
    "transforms.inc": _transforms_inc,
}

# Include files that include others, as in POV-Ray.
_REQUIRES = {"rand.inc": ("consts.inc",), "transforms.inc": ("consts.inc", "math.inc"),
             "math.inc": ("consts.inc", "functions.inc")}


def names(name):
    """The names an include file gives (with the files it includes)."""
    name = name.lower()
    out = {}
    for req in _REQUIRES.get(name, ()):
        out.update(names(req))
    out.update(MODULES[name]())
    return out
