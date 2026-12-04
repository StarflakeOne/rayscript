# Lava lamp: glowing blobs melting together inside a glass lamp.

camera(location=(0, 2.4, -7.5), look_at=(0, 1.9, 0), angle=40)
render(1080, 1920, samples=384)
background((0.02, 0.015, 0.03))
light((-3, 5, -4), color=(0.5, 0.6, 1.0), power=300, size=1)
plane(y, 0, material=texture((0.08, 0.06, 0.07), finish=finish(reflection=0.2, roughness=0.2)))

metal_dark = texture((0.15, 0.12, 0.1), finish=finish(metallic=1, roughness=0.3))

# The lava: blob parts melt together where they come close
r = seed(11)
parts = [blob_sphere((0, 0.25, 0), 0.6, 1.2)]  # the pool at the bottom
for i in range(7):
    parts.append(blob_sphere((0.35 * (rand(r) - 0.5), 0.6 + 2.4 * rand(r), 0.35 * (rand(r) - 0.5)),
                             0.3 + 0.25 * rand(r), 1))

union(
    lathe([(0.0, 0.0), (0.65, 0.0), (0.45, 0.7)], material=metal_dark),       # base
    sor([(0.4, 0.4), (0.42, 0.7), (0.7, 1.6), (0.42, 3.4), (0.3, 3.9), (0.28, 4.1)],
        open=True, material=glass((1.0, 0.95, 0.9))),                         # glass
    cone((0, 3.6, 0), 0.32, (0, 4.3, 0), 0.12, material=metal_dark),          # cap
    blob(parts, threshold=0.5, resolution=96,
         material=emissive((1.0, 0.35, 0.08), strength=4), translate=(0, 0.75, 0)),
)
