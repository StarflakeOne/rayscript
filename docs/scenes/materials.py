camera(location=(0, 2.8, -10), look_at=(0, 0.7, 0), angle=55)
area_light((-4, 8, -6), (0, 1, 0), power=2500, size=4)
sky_sphere([(0, (0.8, 0.8, 0.8)), (1, (0.25, 0.35, 0.6))])
plane((0, 1, 0), 0, material=matte(checker((0.7, 0.7, 0.7), (0.4, 0.4, 0.4), size=0.5)))

looks = [matte("#3a7bd5"), plastic("#d83a2e"), metal("gold"), metal("chrome", roughness=0.03),
         glass(), emissive("#ffcc66", strength=4), material(checker("#ffffff", "#202020", size=0.25))]
for i, look in enumerate(looks):
    sphere(((i - 3) * 1.4, 0.65, 0), 0.6, material=look)
