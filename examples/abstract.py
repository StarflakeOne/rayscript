# Abstract: a carved golden cube holding a glass core, wrapped in a rainbow helix,
# on a glossy floor with chrome rings and scattered blocks.

import colorsys

camera(location=(0, 7, -16), look_at=(0, 2.6, 0), angle=52)
background((0.03, 0.035, 0.06))
area_light((-5, 9, -6), (0, 2, 0), power=3000, size=4)
area_light((0, 14, 4), (0, 2, 0), color=(0.7, 0.8, 1.0), power=2500, size=6)
light((6, 5, -3), color=(1.0, 0.85, 0.7), power=700, size=0.5)
light((0, 7, 6), color=(0.6, 0.75, 1.0), power=900, size=1)

# Glossy dark floor
plane((0, 1, 0), 0, material=material("#14161c", roughness=0.12))

# Centerpiece: a cube carved by a sphere and three cylinders, tilted onto a corner
carved = difference(
    box((-1, -1, -1), (1, 1, 1)),
    sphere((0, 0, 0), 1.32),
    cylinder((-2, 0, 0), (2, 0, 0), 0.55),
    cylinder((0, -2, 0), (0, 2, 0), 0.55),
    cylinder((0, 0, -2), (0, 0, 2), 0.55),
    material=metal("gold", roughness=0.08),
)
carved.rotate((0, 45, 0)).rotate((35.26, 0, 0)).translate((0, 2.4, 0))
sphere((0, 2.4, 0), 0.85, material=glass((0.85, 0.95, 1.0)))

def vivid(h):
    """Saturated colour for hue h (0-1), converted to linear values."""
    return tuple(c ** 2.2 for c in colorsys.hsv_to_rgb(h, 0.85, 1.0))


# Rainbow helix of spheres; every sixth one glows
turns, count = 3, 72
for i in range(count):
    t = i / count
    a = 2 * pi * turns * t
    c = vivid(t)
    look = emissive(c, strength=8) if i % 6 == 0 else plastic(c, roughness=0.2)
    sphere((4.3 * cos(a), 0.3 + 5.5 * t, 4.3 * sin(a)), 0.14 + 0.12 * t, material=look)

# A ring of chrome tori, each tilted a little more than the last
for i in range(10):
    a = 360 * i / 10
    torus(0.45, 0.06, material=metal("chrome", roughness=0.05),
          rotate=(90, a, i * 18), translate=(6 * cos(radians(a)), 0.55, 6 * sin(radians(a))))

# Scattered blocks
r = seed(2026)
for i in range(45):
    a = 2 * pi * rand(r)
    d = 7.5 + 4 * rand(r)
    s = 0.15 + 0.3 * rand(r)
    shade = colorsys.hsv_to_rgb(0.55 + 0.15 * rand(r), 0.5, 0.35 + 0.5 * rand(r))
    box((-s, 0, -s), (s, 2 * s, s), material=matte(shade),
        rotate=(0, 360 * rand(r), 0), translate=(d * cos(a), 0, d * sin(a) + 3))
