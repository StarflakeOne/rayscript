"""POV-Ray's splines, sampled into points.

linear_spline, quadratic_spline, cubic_spline and bezier_spline follow
POV-Ray's rules for lathe, prism and sor; b_spline is used by sphere_sweep.
Points are tuples of any length (2D profiles, 3D paths, 4D path + radius).
"""

SPLINES = ("b_spline", "bezier", "cubic", "linear", "quadratic")


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return tuple(u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


def _catmull_rom(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2
                        + (-a + 3 * b - 3 * c + d) * t3) for a, b, c, d in zip(p0, p1, p2, p3))


def _quadratic(p0, p1, p2, t):
    # Passes through p1 and p2, with p0 shaping the curve (POV-Ray's quadratic_spline).
    m = _lerp(p0, p1, 0.5)
    n = _lerp(p1, p2, 0.5)
    u = 1.0 - t
    return tuple(u * u * x + 2 * u * t * y + t * t * z for x, y, z in zip(m, p1, n))


def _b_spline(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    b0 = (1 - t) ** 3 / 6.0
    b1 = (3 * t3 - 6 * t2 + 4) / 6.0
    b2 = (-3 * t3 + 3 * t2 + 3 * t + 1) / 6.0
    b3 = t3 / 6.0
    return tuple(b0 * a + b1 * b + b2 * c + b3 * d for a, b, c, d in zip(p0, p1, p2, p3))


def sample(points, kind="linear", steps=8):
    """Points along the spline. Linear splines return the points themselves."""
    pts = [tuple(float(c) for c in p) for p in points]
    if kind not in SPLINES:
        raise ValueError(f"spline must be one of {', '.join(SPLINES)}")
    if kind == "linear":
        if len(pts) < 2:
            raise ValueError("a linear spline needs at least 2 points")
        return pts
    out = []
    if kind == "bezier":
        if len(pts) < 4 or len(pts) % 4:
            raise ValueError("a bezier spline needs groups of 4 points")
        for i in range(0, len(pts), 4):
            seg = pts[i:i + 4]
            out.extend(_bezier(*seg, s / steps) for s in range(steps + (i + 4 == len(pts))))
        return out
    if kind == "quadratic":
        if len(pts) < 3:
            raise ValueError("a quadratic spline needs at least 3 points")
        for i in range(1, len(pts) - 1):
            last = i == len(pts) - 2
            out.extend(_quadratic(pts[i - 1], pts[i], pts[i + 1], s / steps)
                       for s in range(steps + last))
        return out
    if len(pts) < 4:
        raise ValueError(f"a {kind} spline needs at least 4 points")
    curve = _catmull_rom if kind == "cubic" else _b_spline
    for i in range(1, len(pts) - 2):
        last = i == len(pts) - 3
        out.extend(curve(pts[i - 1], pts[i], pts[i + 1], pts[i + 2], s / steps)
                   for s in range(steps + last))
    return out
