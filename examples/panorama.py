# Panorama: a 360-degree image from inside a ring of glowing pillars.
# Open the rendered image in a 360 viewer, or use it as an HDRI with environment().

camera(location=(0, 1.3, 0), look_at=(0, 1.3, 1), type="spherical")
render(2048, 1024, samples=256)
sky_sphere([(0, (0.05, 0.04, 0.1)), (0.3, (0.12, 0.08, 0.25)), (1, (0.01, 0.01, 0.03))])
fog(80, color=(0.12, 0.08, 0.2))

plane((0, 1, 0), 0, material=material("#101018", roughness=0.08))

count = 16
for i in range(count):
    a = 2 * pi * i / count
    x, z = 3.5 * cos(a), 3.5 * sin(a)
    hue = i / count
    glow = (0.5 + 0.5 * cos(2 * pi * hue), 0.5 + 0.5 * cos(2 * pi * (hue - 1 / 3)),
            0.5 + 0.5 * cos(2 * pi * (hue - 2 / 3)))
    cylinder((x, 0, z), (x, 2.6, z), 0.18, material=metal("chrome", roughness=0.1))
    sphere((x, 2.9, z), 0.28, material=emissive(glow, strength=4))

torus(1.6, 0.06, material=emissive((1, 0.8, 0.5), strength=6), translate=(0, 0.06, 0))

