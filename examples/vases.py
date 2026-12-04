# Vases: lathe and sor make turned shapes from a profile of (radius, height) points.

camera(location=(0, 3.4, -9.5), look_at=(0, 1.3, 0), angle=45)
render(1920, 1080, samples=256)
area_light((-4, 7, -5), (0, 1, 0), power=2000, size=4)
light((5, 3, -3), power=300, size=0.5)
sky_sphere([(0, (0.85, 0.8, 0.75)), (1, (0.35, 0.4, 0.5))])
plane(y, 0, material=texture(Gray80, finish=finish(reflection=0.15, roughness=0.3)))
plane((0, 0, -1), -6, material=matte(Wheat))

# A smooth glass vase: sor runs a curve through the points
sor([(0.0, -0.2), (0.6, 0.0), (0.9, 0.6), (0.55, 1.6), (0.35, 2.2), (0.5, 2.7), (0.6, 2.9)],
    material=glass((0.75, 0.9, 1.0), fade_distance=1.5, fade_color=(0.2, 0.5, 0.8)),
    translate=(-2.5, 0, 0))

# A turned wooden bowl: a lathe with straight segments, hollowed with CSG
difference(
    lathe([(0, 0), (0.9, 0), (1.3, 0.5), (1.4, 0.9), (0, 0.9)]),
    lathe([(0, 0.15), (0.8, 0.15), (1.2, 0.55), (1.3, 1.0), (0, 1.0)]),
    material=Cherry_Wood,
)

# A copper jug with a smooth cubic profile and a handle made with sphere_sweep
union(
    lathe([(0.0, -0.1), (0.0, 0.0), (0.55, 0.05), (0.7, 0.6), (0.45, 1.3), (0.4, 1.8),
           (0.5, 2.0), (0.55, 2.1)], spline="cubic"),
    sphere_sweep([(0.3, 1.7, 0, 0.06), (0.4, 1.6, 0, 0.06), (0.85, 1.55, 0, 0.06),
                  (1.0, 1.1, 0, 0.06), (0.75, 0.6, 0, 0.06), (0.55, 0.5, 0, 0.06)],
                 spline="cubic"),
    material=texture(Copper, normal=dents(0.3, scale=0.05), finish=finish(metallic=1,
                                                                         roughness=0.2)),
    translate=(2.4, 0, 0),
)
