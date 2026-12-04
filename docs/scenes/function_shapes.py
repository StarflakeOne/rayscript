camera(location=(0, 6, -12.5), look_at=(0, 0.8, 0.5), angle=50)
area_light((-5, 9, -7), (0, 1, 0), power=3500, size=5)
background((0.2, 0.22, 0.26))
plane(y, 0, material=matte(Gray60))
look = plastic("#e0a030")

# Back row: isosurface, blob, julia_fractal
isosurface(lambda x, y, z: f_sphere(x, y, z, 0.8) + 0.25 * f_noise3d(x * 4, y * 4, z * 4),
           threshold=0.1, contained_by=box((-1.2, -1.2, -1.2), (1.2, 1.2, 1.2)),
           material=look, translate=(-4, 1, 2))
blob(blob_sphere((-0.4, 0, 0), 0.9), blob_sphere((0.5, 0.3, 0), 0.8),
     blob_cylinder((-0.6, -0.5, 0), (0.6, 0.7, 0), 0.4),
     material=look, translate=(0, 1, 2))
julia_fractal((-0.083, 0.0, -0.83, -0.025), max_iteration=8, resolution=96,
              material=look, scale=0.8, translate=(4, 1, 2))

# Front row: poly (a quartic tanglecube), parametric, bicubic_patch
poly(4, [1, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
         1, 0, 0, 0, 0, -5, 0, 0, 0, 0, 1, 0, -5, 0, 11.8],
     contained_by=box((-2.5, -2.5, -2.5), (2.5, 2.5, 2.5)),
     material=look, scale=0.26, translate=(-4, 0.62, -1.8))
parametric(lambda u, v: cos(u) * (2 + cos(v)) / 3,
           lambda u, v: sin(v) / 3,
           lambda u, v: sin(u) * (2 + cos(v)) / 3,
           (0, 2 * pi), (0, 2 * pi), material=look, translate=(0, 0.4, -1.5))
bicubic_patch([(0, 0, 0), (1, 0.6, 0), (2, 0.6, 0), (3, 0, 0),
               (0, 0.6, 1), (1, 1.8, 1), (2, 1.8, 1), (3, 0.6, 1),
               (0, 0.6, 2), (1, 1.8, 2), (2, 1.8, 2), (3, 0.6, 2),
               (0, 0, 3), (1, 0.6, 3), (2, 0.6, 3), (3, 0, 3)],
              material=look, scale=0.6, translate=(3.1, 0.02, -2.4))
