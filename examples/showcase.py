# RayScript showcase: shapes, CSG, materials, loops and randomness.

camera(location=(0, 3.5, -9), look_at=(0, 1, 0), angle=55)
light(location=(-6, 10, -8), power=4000, size=1)
area_light((6, 6, -4), (0, 1, 0), power=800, size=3)
background((0.05, 0.06, 0.08))

# Floor
plane((0, 1, 0), 0, material=checker((0.9, 0.9, 0.9), (0.15, 0.15, 0.15), size=1))

# A copper block with a hole drilled through on every axis
difference(
    box((-1, 0, -1), (1, 2, 1)),
    cylinder((0, 1, -2), (0, 1, 2), 0.6),
    cylinder((-2, 1, 0), (2, 1, 0), 0.6),
    cylinder((0, -1, 0), (0, 3, 0), 0.6),
    material=metal("copper", roughness=0.2),
    translate=(-2.5, 0, 0),
)

# Rounded die: intersection of a cube and a sphere
intersection(
    box((-0.8, 0, -0.8), (0.8, 1.6, 0.8)),
    sphere((0, 0.8, 0), 1.08),
    material=plastic("#d83a2e"),
    rotate=(0, 30, 0),
)

# Glass torus standing on its edge
torus(0.9, 0.3, material=glass(), rotate=(90, 0, 0), translate=(2.5, 1.2, 0))

# A ring of small spheres with random colours
r = seed(7)
for i in range(16):
    a = 2 * pi * i / 16
    sphere((5.5 * cos(a), 0.25, 5.5 * sin(a) + 3), 0.25,
           material=plastic((rand(r), rand(r), rand(r))))

# Declared once, used three times
post = union(
    cylinder((0, 0, 0), (0, 1.5, 0), 0.12),
    sphere((0, 1.5, 0), 0.2),
    material=metal("gold"),
)
for px in (-1, 0, 1):
    post.translate((px * 1.2, 0, 2.5))
