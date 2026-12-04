camera(location=(0, 4.2, -13.5), look_at=(0, 0.9, 0), angle=50)
area_light((-4, 8, -6), (0, 1, 0), power=2500, size=4)
background((0.2, 0.22, 0.26))
plane((0, 1, 0), 0, material=matte((0.75, 0.75, 0.75)))


def pair():
    return [box((-0.8, 0, -0.8), (0.8, 1.6, 0.8)),
            sphere((0.6, 1.4, -0.6), 0.8, material=plastic("#3a7bd5"))]


union(pair(), material=plastic("#e0a030"), translate=(-5.1, 0, 0))
merge(box((-0.8, 0, -0.8), (0.8, 1.6, 0.8)), sphere((0.6, 1.4, -0.6), 0.8),
      material=glass((0.8, 0.95, 1.0)), translate=(-1.7, 0, 0))
difference(pair(), material=plastic("#e0a030"), translate=(1.7, 0, 0))
intersection(pair(), material=plastic("#e0a030"), translate=(5.1, 0, 0))
