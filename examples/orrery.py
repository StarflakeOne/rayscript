# RayScript orrery: an animation. Planets circle a glowing sun at their own
# speeds, a comet follows a spline, and the camera drifts along another.
# Press Render to render every frame, or play the timeline for a preview.

animation(96, fps=24, cyclic=True)   # clock goes 0 -> 1 and loops

turn = 360 * clock

# The camera rides a slow spline round the scene and comes back to where it started.
camera_path = spline([(0.00, (-9, 7.5, -13)), (0.25, (-3, 8.5, -15.5)),
                      (0.50, (5, 7.8, -14)), (0.75, (1, 7.0, -13.5)),
                      (1.00, (-9, 7.5, -13))], kind="natural")
camera(location=camera_path(clock), look_at=(0, -0.4, -0.2), angle=52)

light((0, 1.2, 0), color=(1.0, 0.85, 0.6), power=900, size=0.6)   # the sun lights the planets
area_light((-6, 10, -6), (0, 0, 0), power=600, size=4)
background((0.02, 0.02, 0.05))

# A brass base with an engraved ring
cylinder((0, -0.35, 0), (0, -0.1, 0), 6.2, material=metal("brass", roughness=0.25))
difference(
    cylinder((0, -0.1, 0), (0, 0, 0), 5.9),
    torus(5.4, 0.04, translate=(0, 0, 0)),
    material=metal("brass", roughness=0.35),
)
cylinder((0, 0, 0), (0, 0.6, 0), 0.08, material=metal("brass", roughness=0.2))

# The sun
sphere((0, 1.2, 0), 0.6, material=emissive((1.0, 0.7, 0.3), strength=12))

# Planets: (orbit radius, size, colour, turns per loop, arm height)
planets = [
    (1.6, 0.18, "#b8b0a8", 4, 0.55),
    (2.4, 0.28, "#d9a05b", 3, 0.75),
    (3.3, 0.30, "#3f78c8", 2, 0.95),
    (4.4, 0.42, "#c9873f", 1, 1.15),
    (5.3, 0.24, "#8fb7c9", -1, 0.85),
]
for i, (radius, size, color, turns, height) in enumerate(planets):
    angle = turns * turn + i * 72
    # The arm: a brass rod out from the centre, and a post up to the planet
    union(
        cylinder((0, 0.3 + 0.05 * i, 0), (radius, 0.3 + 0.05 * i, 0), 0.025),
        cylinder((radius, 0.3 + 0.05 * i, 0), (radius, height, 0), 0.025),
        sphere((radius, height, 0), size, material=plastic(color, roughness=0.3)),
        material=metal("brass", roughness=0.2),
        rotate=(0, angle, 0),
    )

# A ring round the big planet
torus(0.62, 0.035, material=metal("gold", roughness=0.2),
      rotate=(20, 0, 0), translate=(4.4, 1.15, 0)).rotate((0, turn + 3 * 72, 0))

# A comet on an egg-shaped spline loop, with a glass tail of shrinking spheres
comet = spline([(0.00, (4.6, 2.4, 0)), (0.25, (0, 2.8, 3.2)), (0.50, (-4.6, 2.0, 0)),
                (0.75, (0, 1.7, -3.2)), (1.00, (4.6, 2.4, 0))], kind="natural")
for k in range(8):
    t = (clock - k * 0.012) % 1.0
    sphere(comet(t), 0.12 * (1 - k / 9),
           material=emissive((0.6, 0.85, 1.0), strength=6 - 0.6 * k))
