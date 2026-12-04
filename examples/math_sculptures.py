# Math sculptures: surfaces made from functions — an isosurface, a quaternion
# Julia fractal and a parametric seashell, each on its own pedestal.

camera(location=(0, 3.6, -9.5), look_at=(0, 1.6, 0), angle=45)
render(1920, 1080, samples=256)
area_light((-5, 8, -6), (0, 1, 0), power=2500, size=4)
light((6, 4, -3), color=(1.0, 0.85, 0.7), power=500, size=1)
sky_sphere([(0, (0.55, 0.5, 0.48)), (1, (0.15, 0.17, 0.22))])
plane(y, 0, material=texture(Gray30, finish=finish(reflection=0.2, roughness=0.25)))

pedestal = superellipsoid(0.1, 0.1, scale=(0.7, 0.35, 0.7), material=White_Marble)


# A twisted, noisy torus: the surface where the function is 0
def twisted(x, y, z):
    a = 0.8 * y  # turn a little more with height
    u, w = x * cos(a) - z * sin(a), x * sin(a) + z * cos(a)
    return f_torus(u, y, w, 0.7, 0.28) + 0.06 * f_noise3d(x * 5, y * 5, z * 5)


pedestal.translate((-3, 0.35, 0))
isosurface(twisted, contained_by=box((-1.1, -1.1, -1.1), (1.1, 1.1, 1.1)), resolution=96,
           material=texture(Copper, finish=finish(metallic=1, roughness=0.2)),
           rotate=(70, 0, 0), translate=(-3, 1.75, 0))

pedestal.translate((0, 0.35, 0))
julia_fractal((-0.083, 0.0, -0.83, -0.025), max_iteration=8, resolution=128,
              material=texture(Gold, finish=finish(metallic=1, roughness=0.15)),
              scale=0.75, translate=(0, 1.75, 0))

pedestal.translate((3, 0.35, 0))
parametric(lambda u, v: (0.15 + 0.15 * u) * (1.2 + cos(v)) * cos(2 * pi * u * 2.2),
           lambda u, v: 1.4 * u + (0.15 + 0.15 * u) * sin(v) * 0.8,
           lambda u, v: (0.15 + 0.15 * u) * (1.2 + cos(v)) * sin(2 * pi * u * 2.2),
           (0, 1), (0, 2 * pi), resolution=128,
           material=texture((0.95, 0.85, 0.75), finish=finish(subsurface=0.4, coat=0.6)),
           translate=(3, 0.85, 0))
