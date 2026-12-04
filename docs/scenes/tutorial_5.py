camera(location=(0, 2, -5), look_at=(0, 1, 0))
light((4, 6, -5), power=1500)
background((0.12, 0.14, 0.18))

plane((0, 1, 0), 0, material=matte(checker((0.85, 0.85, 0.85), (0.25, 0.25, 0.25))))
sphere((0, 1, 0), 1, material=metal("gold", roughness=0.1))

difference(
    box((-0.6, 0, -0.6), (0.6, 1.2, 0.6)),
    cylinder((0, 0.6, -1), (0, 0.6, 1), 0.35),
    cylinder((-1, 0.6, 0), (1, 0.6, 0), 0.35),
    material=plastic("#2f7dd1"),
    rotate=(0, 30, 0),
    translate=(-2.6, 0, 0.5),
)

# A ring of small glass balls around the gold one
for i in range(12):
    a = 2 * pi * i / 12
    sphere((1.4 * cos(a), 0.25, 1.4 * sin(a)), 0.25, material=glass())
