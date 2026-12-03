# Daylight: a colonnade of arches in late-afternoon sun, lit only by sky().

camera(location=(-7, 3, -10), look_at=(1, 2.2, 2), angle=55)
render(1920, 1080, samples=256)
sky(sun=(-1.2, 0.35, 1))

plane((0, 1, 0), 0, material=matte("#c9b79c"))

stone = matte("#e8dcc6")
for i in range(7):
    z = i * 3.2
    # One arch: a block with a round-topped opening cut through it
    difference(
        box((-0.6, 0, -1.6), (0.6, 4.4, 1.6)),
        box((-1, 0, -1.0), (1, 2.6, 1.0)),
        cylinder((-1, 2.6, 0), (1, 2.6, 0), 1.0),
        material=stone,
        translate=(2.5, 0, z),
    )
    # A column on the other side
    cylinder((-2.5, 0, z), (-2.5, 4, z), 0.35, material=stone)
    box((-3, 4, z - 0.5), (-2, 4.3, z + 0.5), material=stone)

# A brass sphere catching the light
sphere((0, 0.8, 4), 0.8, material=metal("brass", roughness=0.2))
