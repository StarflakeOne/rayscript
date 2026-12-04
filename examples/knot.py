# Knot: a trefoil knot as one smooth sphere_sweep, on superellipsoid tiles.

camera(location=(0, 6.5, -9.5), look_at=(0, 0.8, 0), angle=45)
render(1920, 1080, samples=256)
area_light((-4, 8, -4), (0, 1, 0), power=2500, size=4)
sky_sphere([(0, (0.8, 0.75, 0.7)), (1, (0.2, 0.25, 0.35))])

# Points around the knot, each with a radius
pts = []
for i in range(48):
    t = 2 * pi * i / 48
    pts.append((0.5 * (sin(t) + 2 * sin(2 * t)), 1.4 + 0.5 * -sin(3 * t),
                0.5 * (cos(t) - 2 * cos(2 * t)), 0.18))
pts += pts[:3]  # wrap around so the b_spline closes smoothly
sphere_sweep(pts, spline="b_spline", material=texture(Firebrick, finish=finish(coat=1, roughness=0.2)))

# Rounded tiles: superellipsoids with small exponents are boxes with soft edges
for i in range(-3, 4):
    for j in range(-2, 3):
        superellipsoid(0.15, 0.15, material=plastic(Gray75 if (i + j) % 2 else Gray35),
                       scale=(0.48, 0.08, 0.48), translate=(i, 0.08, j))
