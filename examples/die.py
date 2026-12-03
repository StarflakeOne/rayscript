# A gold die with silver pips.
# The pips are spheres cut out of the die; a cut surface takes the cutter's
# material, so each dimple comes out silver by itself.

camera(location=(3, 4, -6), look_at=(0, 1, 0), angle=40)
area_light((-4, 7, -5), (0, 1, 0), power=1500, size=3)
light((5, 4, -2), power=400, size=0.5)
background((0.08, 0.09, 0.11))
plane((0, 1, 0), 0, material=matte((0.3, 0.3, 0.32)))

# Pip positions on a face, in steps of half the face
PIPS = {
    1: [(0, 0)],
    2: [(-1, -1), (1, 1)],
    3: [(-1, -1), (0, 0), (1, 1)],
    4: [(-1, -1), (-1, 1), (1, -1), (1, 1)],
    5: [(-1, -1), (-1, 1), (0, 0), (1, -1), (1, 1)],
    6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)],
}
# Which way each face points; opposite faces add up to 7
FACES = {1: (0, 1, 0), 6: (0, -1, 0), 2: (0, 0, -1), 5: (0, 0, 1), 3: (1, 0, 0), 4: (-1, 0, 0)}

silver = metal("silver", roughness=0.1)


def pips(number):
    n = vec(FACES[number])
    u = vec(1, 0, 0) if abs(n.x) < 0.5 else vec(0, 0, 1)  # across the face
    v = n.cross(u)                                         # and the other way
    return [sphere(n * 1.07 + (u * a + v * b) * 0.5, 0.17, material=silver)
            for a, b in PIPS[number]]


die = difference(
    intersection(box((-1, -1, -1), (1, 1, 1)), sphere((0, 0, 0), 1.38)),  # rounded cube
    [pips(number) for number in PIPS],
    material=metal("gold", roughness=0.15),
)
die.rotate((0, 25, 0)).translate((0, 1, 0))
