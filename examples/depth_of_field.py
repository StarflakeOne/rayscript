# Depth of field: a row of pawns, with only the third one sharp.

r = seed(5)


def pawn(color):
    return union(
        cylinder((0, 0, 0), (0, 0.15, 0), 0.45),
        cone((0, 0.15, 0), 0.38, (0, 0.95, 0), 0.14),
        torus(0.16, 0.05, translate=(0, 0.95, 0)),
        sphere((0, 1.22, 0), 0.26),
        material=plastic(color, roughness=0.15),
    )


focus = (0.6, 0.6, 1.2)
camera(location=(-1.2, 1.2, -3.5), look_at=focus, angle=45, aperture=0.12, focal_point=focus)
render(1920, 1080, samples=256)
area_light((-3, 5, -3), (0, 0, 2), power=1200, size=3)
sky_sphere([(0, (0.95, 0.9, 0.85)), (1, (0.55, 0.65, 0.8))])

plane((0, 1, 0), 0, material=matte(checker("#efe6d8", "#3b3027", size=0.8)))
for i in range(8):
    shade = "#f2efe8" if i % 2 else "#2b2622"
    pawn(shade).translate((-0.6 + i * 0.6, 0, -1.2 + i * 1.2 + 0.2 * rand(r)))
