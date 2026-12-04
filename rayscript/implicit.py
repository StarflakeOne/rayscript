"""Surfaces defined by functions: isosurface, blob, julia_fractal, poly and
parametric, turned into meshes.

A function f(x, y, z) is sampled on a grid inside its container; the surface
is where f equals the threshold, with the inside where f is below it, as in
POV-Ray. The grid is meshed with marching tetrahedra.
"""

import math

import numpy as np

# Each cube corner as an (i, j, k) offset, and the cube split into 6 tetrahedra.
_CORNERS = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                     (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])
_TETS = np.array([(0, 5, 1, 6), (0, 1, 2, 6), (0, 2, 3, 6),
                  (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6)])


# ---------------------------------------------------------------------------
# Evaluating functions on a grid
# ---------------------------------------------------------------------------

def evaluate(function, xs, ys, zs):
    """f on arrays if it can take them, otherwise point by point."""
    try:
        values = np.asarray(function(xs, ys, zs), dtype=float)
        if values.shape == xs.shape:
            return values
        if values.shape == ():
            return np.full(xs.shape, float(values))
    except (TypeError, ValueError):
        pass
    flat = [float(function(float(a), float(b), float(c)))
            for a, b, c in zip(xs.ravel(), ys.ravel(), zs.ravel())]
    return np.array(flat).reshape(xs.shape)


def sample(function, low, high, resolution):
    """f on a grid over the box low..high, with resolution cells on its longest side."""
    low, high = np.asarray(low, float), np.asarray(high, float)
    size = high - low
    step = size.max() / resolution
    counts = np.maximum(np.ceil(size / step).astype(int), 2) + 1
    axes = [np.linspace(low[i], high[i], counts[i]) for i in range(3)]
    xs, ys, zs = np.meshgrid(*axes, indexing="ij")
    return axes, xs, ys, zs, evaluate(function, xs, ys, zs)


# ---------------------------------------------------------------------------
# Marching tetrahedra
# ---------------------------------------------------------------------------

def _interp(pa, pb, va, vb):
    t = va / (va - vb)
    return pa + (pb - pa) * t[:, None]


def mesh_grid(axes, values):
    """Triangles of the surface values == 0 (inside is negative), in POV coordinates.

    The grid's border counts as outside, so the surface is always closed.
    """
    v = np.pad(values, 1, constant_values=1.0)
    axes = [np.concatenate(([a[0] - (a[1] - a[0])], a, [a[-1] + (a[-1] - a[-2])])) for a in axes]
    inside = v < 0.0
    # Only cubes the surface passes through.
    corner_inside = np.stack([inside[i:inside.shape[0] - 1 + i, j:inside.shape[1] - 1 + j,
                                     k:inside.shape[2] - 1 + k] for i, j, k in _CORNERS], axis=-1)
    active = corner_inside.any(-1) & ~corner_inside.all(-1)
    cubes = np.argwhere(active)
    if len(cubes) == 0:
        return np.zeros((0, 3)), np.zeros((0, 3), int)

    corner_idx = cubes[:, None, :] + _CORNERS[None, :, :]               # (n, 8, 3)
    cv = v[corner_idx[..., 0], corner_idx[..., 1], corner_idx[..., 2]]   # (n, 8)
    cp = np.stack([axes[d][corner_idx[..., d]] for d in range(3)], -1)   # (n, 8, 3)
    tv = cv[:, _TETS].reshape(-1, 4)                                     # (n*6, 4)
    tp = cp[:, _TETS].reshape(-1, 4, 3)
    tin = tv < 0.0
    count = tin.sum(1)

    tris = []
    # One corner differs from the other three: one triangle.
    for want in (1, 3):
        sel = count == want
        if not sel.any():
            continue
        vals, pts, ins = tv[sel], tp[sel], tin[sel]
        odd = np.argmax(ins if want == 1 else ~ins, axis=1)
        order = np.array([[o] + [i for i in range(4) if i != o] for o in range(4)])[odd]
        rows = np.arange(len(vals))[:, None]
        vv, pp = vals[rows, order], pts[rows, order]
        a = [_interp(pp[:, 0], pp[:, k], vv[:, 0], vv[:, k]) for k in (1, 2, 3)]
        tris.append(np.stack(a, 1))
    # Two and two: a quad, as two triangles.
    sel = count == 2
    if sel.any():
        vals, pts, ins = tv[sel], tp[sel], tin[sel]
        order = np.argsort(~ins, axis=1, kind="stable")  # the two inside corners first
        rows = np.arange(len(vals))[:, None]
        vv, pp = vals[rows, order], pts[rows, order]
        p_ac = _interp(pp[:, 0], pp[:, 2], vv[:, 0], vv[:, 2])
        p_ad = _interp(pp[:, 0], pp[:, 3], vv[:, 0], vv[:, 3])
        p_bd = _interp(pp[:, 1], pp[:, 3], vv[:, 1], vv[:, 3])
        p_bc = _interp(pp[:, 1], pp[:, 2], vv[:, 1], vv[:, 2])
        tris.append(np.stack([p_ac, p_ad, p_bd], 1))
        tris.append(np.stack([p_ac, p_bd, p_bc], 1))
    tri = np.concatenate(tris, 0)

    # Weld the corners that lie on the same edge.
    flat = tri.reshape(-1, 3)
    scale = 1e-7 * max(float(np.abs(flat).max()), 1.0)
    keys = np.round(flat / scale).astype(np.int64)
    uniq, inverse = np.unique(keys, axis=0, return_inverse=True)
    verts = np.zeros((len(uniq), 3))
    verts[inverse.ravel()] = flat
    faces = inverse.reshape(-1, 3)
    good = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    return verts, faces[good]


# ---------------------------------------------------------------------------
# The shapes
# ---------------------------------------------------------------------------

def _tighten(function, threshold, low, high, sphere):
    """A quick coarse look for where the surface is, so the fine grid can be smaller."""
    axes, xs, ys, zs, values = sample(function, low, high, 24)
    inside = np.nan_to_num(values - threshold, nan=1.0) < 0
    if sphere is not None:
        center, radius = sphere
        d = np.sqrt((xs - center[0]) ** 2 + (ys - center[1]) ** 2 + (zs - center[2]) ** 2)
        inside &= d <= radius
    if not inside.any() or inside.all():
        return low, high
    idx = np.argwhere(inside)
    lo_i = np.maximum(idx.min(0) - 2, 0)
    hi_i = np.minimum(idx.max(0) + 2, np.array(inside.shape) - 1)
    new_low = [max(axes[d][lo_i[d]], low[d]) for d in range(3)]
    new_high = [min(axes[d][hi_i[d]], high[d]) for d in range(3)]
    return new_low, new_high


def isosurface(function, threshold, low, high, resolution, sphere=None):
    """Mesh of f < threshold inside the box low..high (and the sphere, if given)."""
    low, high = _tighten(function, threshold, low, high, sphere)
    axes, xs, ys, zs, values = sample(function, low, high, resolution)
    values = values - threshold
    if sphere is not None:
        center, radius = sphere
        d = np.sqrt((xs - center[0]) ** 2 + (ys - center[1]) ** 2 + (zs - center[2]) ** 2)
        values = np.where(d > radius, np.maximum(values, d - radius), values)
    values = np.nan_to_num(values, nan=1.0, posinf=1.0, neginf=-1.0)
    return mesh_grid(axes, values)


def blob_field(components):
    """POV-Ray's blob: each part adds strength * (1 - (d/r)^2)^2 within its radius."""
    def field(x, y, z):
        total = np.zeros(np.shape(x))
        for kind, a, b, radius, strength in components:
            if kind == "sphere":
                d2 = (x - a[0]) ** 2 + (y - a[1]) ** 2 + (z - a[2]) ** 2
            else:  # a cylinder: distance to the segment a-b
                ax, ay, az = a
                bx, by, bz = b
                dx, dy, dz = bx - ax, by - ay, bz - az
                length2 = dx * dx + dy * dy + dz * dz
                t = np.clip(((x - ax) * dx + (y - ay) * dy + (z - az) * dz) / length2, 0, 1)
                d2 = (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 + (z - az - t * dz) ** 2
            f = np.clip(1.0 - d2 / (radius * radius), 0.0, None)
            total = total + strength * f * f
        return total
    return field


def blob(components, threshold, resolution):
    lows, highs = [], []
    for kind, a, b, radius, _ in components:
        pts = [a] if kind == "sphere" else [a, b]
        for p in pts:
            lows.append([c - radius for c in p])
            highs.append([c + radius for c in p])
    low = np.min(lows, 0) - 0.05
    high = np.max(highs, 0) + 0.05
    field = blob_field(components)
    # Inside is where the field is above the threshold: flip the sign.
    axes, *_, values = sample(field, low, high, resolution)
    return mesh_grid(axes, threshold - values)


def julia(c, max_iteration, resolution, slice_w=0.0):
    """POV-Ray's julia_fractal (quaternion, sqr) as a 3D slice of the 4D set."""
    def escape(x, y, z):
        a, b, cc, d = (np.asarray(x, float), np.asarray(y, float), np.asarray(z, float),
                       np.full(np.shape(x), slice_w))
        norm = a * a + b * b + cc * cc + d * d
        alive = np.ones(np.shape(x), bool)
        for _ in range(max_iteration):
            na, nb, nc, nd = (a * a - b * b - cc * cc - d * d + c[0], 2 * a * b + c[1],
                              2 * a * cc + c[2], 2 * a * d + c[3])
            a, b, cc, d = (np.where(alive, na, a), np.where(alive, nb, b),
                           np.where(alive, nc, cc), np.where(alive, nd, d))
            norm = a * a + b * b + cc * cc + d * d
            alive &= norm < 16.0
        # Smooth: below 0 for points that stay near, above for points that escape.
        return np.log(np.maximum(norm, 1e-9)) / np.log(16.0) - 1.0
    axes, *_, values = sample(escape, (-2, -2, -2), (2, 2, 2), resolution)
    return mesh_grid(axes, values)


def poly_terms(order):
    """POV-Ray's order of poly coefficients: x^i y^j z^k, i, then j, then k falling."""
    return [(i, j, k) for i in range(order, -1, -1) for j in range(order - i, -1, -1)
            for k in range(order - i - j, -1, -1)]


def polynomial_function(terms):
    def f(x, y, z):
        total = 0.0
        for (i, j, k), c in terms.items():
            if c:
                total = total + c * x ** i * y ** j * z ** k
        return total
    return f


def parametric(fx, fy, fz, u_range, v_range, steps):
    (u0, u1), (v0, v1) = u_range, v_range
    us = np.linspace(u0, u1, steps + 1)
    vs = np.linspace(v0, v1, steps + 1)
    U, V = np.meshgrid(us, vs, indexing="ij")
    pts = np.stack([evaluate(lambda u, v, _: fx(u, v), U, V, U),
                    evaluate(lambda u, v, _: fy(u, v), U, V, U),
                    evaluate(lambda u, v, _: fz(u, v), U, V, U)], -1).reshape(-1, 3)
    n = steps + 1
    faces = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1)
             for i in range(steps) for j in range(steps)]
    return pts, np.array(faces)


def bicubic(points, steps):
    """A Bezier patch through 16 control points (4 rows of 4)."""
    P = np.asarray(points, float).reshape(4, 4, 3)
    t = np.linspace(0, 1, steps + 1)
    B = np.stack([(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3], 1)
    pts = np.einsum("ui,vj,ijk->uvk", B, B, P).reshape(-1, 3)
    n = steps + 1
    faces = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1)
             for i in range(steps) for j in range(steps)]
    return pts, np.array(faces)


# ---------------------------------------------------------------------------
# Functions for isosurfaces: work on numbers and on numpy arrays
# ---------------------------------------------------------------------------

def _dual(math_fn, np_fn):
    def fn(*args):
        if any(isinstance(a, np.ndarray) for a in args):
            return np_fn(*args)
        return math_fn(*args)
    fn.__name__ = math_fn.__name__
    fn.__doc__ = math_fn.__doc__
    return fn


def _minmax(builtin, np_fn):
    def fn(*args, **kw):
        if len(args) >= 2 and any(isinstance(a, np.ndarray) for a in args):
            out = args[0]
            for a in args[1:]:
                out = np_fn(out, a)
            return out
        return builtin(*args, **kw)
    fn.__name__ = builtin.__name__
    return fn


_PERM = np.random.default_rng(2026).permutation(256)
_PERM = np.concatenate([_PERM, _PERM])
_GRAD = np.array([(1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1),
                  (1, 0, -1), (-1, 0, -1), (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1)],
                 float)


def f_noise3d(x, y, z):
    """Smooth noise from 0 to 1 (about 0.5 on average), as POV-Ray's f_noise3d."""
    x, y, z = (np.asarray(c, float) for c in (x, y, z))
    xi, yi, zi = (np.floor(c).astype(int) & 255 for c in (x, y, z))
    xf, yf, zf = x - np.floor(x), y - np.floor(y), z - np.floor(z)
    fade = lambda t: t * t * t * (t * (t * 6 - 15) + 10)  # noqa: E731
    u, v, w = fade(xf), fade(yf), fade(zf)

    def grad(h, dx, dy, dz):
        g = _GRAD[h % 12]
        return g[..., 0] * dx + g[..., 1] * dy + g[..., 2] * dz

    def corner(i, j, k):
        h = _PERM[_PERM[_PERM[xi + i] + yi + j] + zi + k]
        return grad(h, xf - i, yf - j, zf - k)

    lerp = lambda t, a, b: a + t * (b - a)  # noqa: E731
    n = lerp(w,
             lerp(v, lerp(u, corner(0, 0, 0), corner(1, 0, 0)),
                  lerp(u, corner(0, 1, 0), corner(1, 1, 0))),
             lerp(v, lerp(u, corner(0, 0, 1), corner(1, 0, 1)),
                  lerp(u, corner(0, 1, 1), corner(1, 1, 1))))
    out = 0.5 + 0.5 * n
    return float(out) if out.shape == () else out


def f_sphere(x, y, z, radius):
    return (x * x + y * y + z * z) ** 0.5 - radius


def f_torus(x, y, z, major, minor):
    return (((x * x + z * z) ** 0.5 - major) ** 2 + y * y) ** 0.5 - minor


def f_rounded_box(x, y, z, radius, sx, sy, sz):
    """A box with half-sizes sx, sy, sz and edges rounded by radius."""
    qx = np.maximum(np.abs(x) - sx + radius, 0)
    qy = np.maximum(np.abs(y) - sy + radius, 0)
    qz = np.maximum(np.abs(z) - sz + radius, 0)
    return (qx * qx + qy * qy + qz * qz) ** 0.5 - radius


def function_namespace():
    """Maths that works for numbers and for whole grids at once."""
    ns = {}
    for name, np_name in (("acos", "arccos"), ("asin", "arcsin"), ("atan", "arctan"),
                          ("atan2", "arctan2"), ("ceil", "ceil"), ("cos", "cos"),
                          ("cosh", "cosh"), ("degrees", "degrees"), ("exp", "exp"),
                          ("floor", "floor"), ("hypot", "hypot"), ("log", "log"),
                          ("radians", "radians"), ("sin", "sin"), ("sinh", "sinh"),
                          ("sqrt", "sqrt"), ("tan", "tan"), ("tanh", "tanh")):
        ns[name] = _dual(getattr(math, name), getattr(np, np_name))
    ns["min"] = _minmax(min, np.minimum)
    ns["max"] = _minmax(max, np.maximum)
    ns.update(f_noise3d=f_noise3d, f_rounded_box=f_rounded_box, f_sphere=f_sphere,
              f_torus=f_torus)
    return ns
