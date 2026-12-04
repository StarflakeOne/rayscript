# Landscape: a height_field made from a function, with water and a daylight sky.

camera(location=(0, 3.2, -6), look_at=(0, 0.6, 2), angle=60)
render(1920, 1080, samples=256)
sky(sun=(-1, 0.5, 0.4))
fog(400, color=(0.7, 0.78, 0.9))


def hills(x, z):
    """Heights from 0 to 1 over the unit square."""
    h = 0.45 + 0.25 * sin(6 * x) * cos(5 * z) + 0.15 * sin(17 * x + 3) * sin(13 * z)
    return h + 0.3 * exp(-((x - 0.5) ** 2 + (z - 0.7) ** 2) * 18)


height_field(hills, resolution=300, scale=(12, 2.2, 12), translate=(-6, -0.3, -4),
             material=texture(gradient(y, [(0.0, (0.08, 0.16, 0.03)), (0.5, (0.12, 0.22, 0.04)),
                                           (0.7, (0.25, 0.2, 0.12)), (0.85, (0.9, 0.9, 0.92)),
                                           (1.0, (0.95, 0.95, 0.97))]),
                              normal=granite(amount=0.2, scale=0.3)))

# Water (the texture above is measured before scaling, from 0 to 1 in height)
plane(y, 0.35, material=texture((0.2, 0.35, 0.4), normal=ripples(0.15, frequency=8),
                                finish=finish(reflection=0.5, roughness=0.05)))
