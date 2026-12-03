area_light((-4, 8, -6), (0, 1, 0), power=2500, size=4)
sky_sphere([(0, (0.85, 0.8, 0.75)), (1, (0.2, 0.35, 0.7))])
plane((0, 1, 0), 0, material=matte(checker((0.85, 0.85, 0.85), (0.3, 0.3, 0.3))))
for i in range(5):
    for j in range(5):
        box((-0.3, 0, -0.3), (0.3, 0.6 + 0.3 * ((i + j) % 3), 0.3),
            material=plastic("#e0a030" if (i + j) % 2 else "#3a7bd5"),
            translate=((i - 2) * 1.6, 0, (j - 2) * 1.6))
