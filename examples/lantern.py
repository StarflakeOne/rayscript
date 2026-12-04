# Lantern: a glass lantern with a flame made of media, on a foggy night.

camera(location=(0, 1.5, -6.4), look_at=(0, 1.2, 0), angle=45)
render(1920, 1080, samples=384)
sky_sphere([(0, (0.03, 0.04, 0.08)), (1, (0.0, 0.0, 0.01))])
fog(14, color=(0.04, 0.05, 0.09))
light((-3, 5, -2), color=(0.5, 0.6, 1.0), power=150, size=2)

plane(y, 0, material=texture(Gray30, normal=crackle(amount=0.6, scale=0.4),
                             finish=finish(roughness=0.6)))

iron = texture(Gray15, finish=finish(metallic=1, roughness=0.4))

# Frame: base, roof and four posts
cylinder((0, 0, 0), (0, 0.12, 0), 0.6, material=iron)
union(cone((0, 1.9, 0), 0.65, (0, 2.3, 0), 0.05),               # roof with a ring on top
      torus(0.08, 0.025, rotate=(90, 0, 0), translate=(0, 2.38, 0)), material=iron)
for a in (45, 135, 225, 315):
    cylinder((0.5 * cos(radians(a)), 0.12, 0.5 * sin(radians(a))),
             (0.5 * cos(radians(a)), 1.9, 0.5 * sin(radians(a))), 0.035, material=iron)

# Glass chimney
difference(
    cylinder((0, 0.12, 0), (0, 1.9, 0), 0.45),
    cylinder((0, 0, 0), (0, 2, 0), 0.43),
    material=glass((1.0, 0.97, 0.9)),
)

# The flame: glowing media inside an invisible ellipsoid, shaped by a noise pattern
flame = texture(White, transmit=1, interior=interior(media=media(
    emission=(2.5, 0.8, 0.15), density=bozo([(0.3, 0), (1, 1)], scale=0.25, turbulence=0.5))))
sphere((0, 0, 0), 1, material=flame, scale=(0.12, 0.3, 0.12), translate=(0, 0.75, 0))

# The light the flame gives
light((0, 0.8, 0), color=(1.0, 0.6, 0.25), power=60, size=0.1)

# Wick and candle
cylinder((0, 0.12, 0), (0, 0.45, 0), 0.12, material=texture((0.95, 0.92, 0.85),
                                                           finish=finish(subsurface=0.8)))
