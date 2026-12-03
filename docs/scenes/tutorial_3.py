camera(location=(0, 2, -5), look_at=(0, 1, 0))
light((4, 6, -5), power=1500)
background((0.12, 0.14, 0.18))

plane((0, 1, 0), 0, material=matte(checker((0.85, 0.85, 0.85), (0.25, 0.25, 0.25))))
sphere((0, 1, 0), 1, material=metal("gold", roughness=0.1))
