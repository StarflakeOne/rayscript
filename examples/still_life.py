# Still life: POV-Ray's textures on a wooden table — marble, jade, hammered
# copper, tinted glass and a bumpy orange.

camera(location=(0, 3.2, -6.5), look_at=(0, 1.1, 0), angle=45)
render(1920, 1080, samples=256)
area_light((-4, 6, -4), (0, 1, 0), power=900, size=3)
light((5, 4, -2), color=(1.0, 0.9, 0.8), power=250, size=0.5)
sky_sphere([(0, (0.6, 0.55, 0.5)), (1, (0.25, 0.3, 0.4))])

# Table top and a wall behind it
box((-4, 0, -2.5), (4, 0.3, 2.5), material=Cherry_Wood)
plane((0, 0, -1), -4, material=matte((0.45, 0.4, 0.33)))

# White marble pedestal with a jade sphere on top
cylinder((-2, 0.3, 0.6), (-2, 1.3, 0.6), 0.45, material=White_Marble)
sphere((-2, 1.75, 0.6), 0.45, material=Jade)

# Hammered copper bowl: a sphere hollowed out and cut flat on top
difference(
    sphere((0, 1.0, 0), 0.9),
    sphere((0, 1.0, 0), 0.82),
    box((-1, 1.25, -1), (1, 2, 1)),
    material=texture(Copper, normal=dents(0.6, scale=0.08),
                     finish=finish(metallic=1, roughness=0.3)),
    translate=(0, 0.2, 0),  # the outer sphere's bottom rests on the table top
)

# An orange in the bowl
sphere((0.1, 0.92, 0.05), 0.3,
       material=texture(Orange, normal=bumps(0.4, scale=0.02), finish=finish(roughness=0.4)))

# Tinted glass bottle: a merged body and neck, tinted more where the glass is thick
merge(
    cylinder((1.9, 0.3, 0.4), (1.9, 1.5, 0.4), 0.42),
    sphere((1.9, 1.5, 0.4), 0.42),
    cylinder((1.9, 1.5, 0.4), (1.9, 2.4, 0.4), 0.13),
    material=glass((0.9, 1.0, 0.9), fade_distance=0.8, fade_color=(0.2, 0.6, 0.3)),
)
