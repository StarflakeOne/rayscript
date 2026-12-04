# RayScript forest: an island with hundreds of trees, from three tree
# shapes. Each kind of tree is made once and placed with .scale(), .rotate()
# and .translate(), so all copies share one mesh: the scene builds in a moment
# and rebuilds almost at once.

camera(location=(0, 34, -88), look_at=(0, -3, 0), angle=54)
sun((-30, 40, -25), (0, 0, 0), color=(1.0, 0.9, 0.78), strength=3.2, angle=2)
sky((-0.6, 0.4, -0.5), strength=0.18)

# The sea and the island: a flattened sphere rising out of it
plane(y, 0, material=texture("#2a5f7a", finish=finish(reflection=0.25, roughness=0.1)))
RADIUS, HEIGHT = 40.0, 7.0
sphere((0, 0, 0), 1, scale=(RADIUS, HEIGHT, RADIUS), translate=(0, -2, 0),
       material=matte("#4f6e2e"))


def ground(x, z):
    """The island's height at (x, z)."""
    d = (x * x + z * z) / (RADIUS * RADIUS)
    return -2 + HEIGHT * sqrt(max(1 - d, 0))


bark = matte("#4a321e")

# Three kinds of tree, each made once
fir = union(
    cylinder((0, 0, 0), (0, 1.2, 0), 0.18, material=bark),
    cone((0, 0.8, 0), 1.1, (0, 2.6, 0), 0.0, material=matte("#24472a")),
    cone((0, 1.9, 0), 0.85, (0, 3.6, 0), 0.0, material=matte("#2a5230")),
    cone((0, 2.9, 0), 0.6, (0, 4.5, 0), 0.0, material=matte("#305c34")),
)
pine = union(
    cylinder((0, 0, 0), (0, 2.4, 0), 0.14, material=bark),
    sphere((0, 3.1, 0), 1.0, scale=(1, 1.3, 1), material=matte("#3d5c24")),
)
birch = union(
    cylinder((0, 0, 0), (0, 2.6, 0), 0.1, material=matte("#d9d4c8")),
    sphere((0, 3.0, 0), 0.9, scale=(0.9, 1.2, 0.9), material=matte("#6a8a30")),
)
kinds = [fir, fir, pine, birch]

# Trees on a jittered grid, so no two touch, leaving a clearing in the middle
r = seed(7)
SPACING = 3.2
steps = int(RADIUS / SPACING)
for i in range(-steps, steps + 1):
    for k in range(-steps, steps + 1):
        x = i * SPACING + (rand(r) - 0.5) * 0.6
        z = k * SPACING + (rand(r) - 0.5) * 0.6
        h = ground(x, z)
        if h < 1.2 or x * x + (z + 6) * (z + 6) < 60 or rand(r) < 0.08:
            continue  # the shore, the clearing and a few gaps
        tree = kinds[int(rand(r) * len(kinds))]
        tree.scale(0.75 + 0.35 * rand(r)).rotate((0, 360 * rand(r), 0)).translate((x, h - 0.15, z))

# A ring of rocks round the shore, one rock shape for all
rock = superellipsoid(0.5, 0.5, material=matte("#8c8780"))
for i in range(70):
    a = radians(i * 360 / 70 + 2 * rand(r))
    d = RADIUS * (0.985 + 0.02 * rand(r))
    s = 0.5 + 0.4 * rand(r)
    rock.scale((s * 1.5, s, s * 1.2)).rotate((0, 180 * rand(r), 0)).translate(
        (d * cos(a), s * 0.3, d * sin(a)))

# A cabin in the clearing, with a pyramid roof (a cone with four sides)
union(
    box((-1.5, 0, -1.5), (1.5, 1.8, 1.5), material=matte("#7a5236")),
    cone((0, 1.8, 0), 2.4, (0, 3.4, 0), 0.0, segments=4, rotate=(0, 45, 0),
         material=matte("#5b2b23")),
    translate=(0, ground(0, -6) - 0.05, -6),
)
