camera(location=(0, 1.8, -8), look_at=(0, 1, 2), angle=60)
plane((0, 1, 0), 0, material=matte((0.6, 0.6, 0.6)))
for i in range(6):
    sphere(((i - 2.5) * 1.5, 0.6, i * 3), 0.6, material=plastic("#d83a2e"))
