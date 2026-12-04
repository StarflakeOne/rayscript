# Textures gallery: every ready-made texture with POV-Ray's names.

names = ["Aluminum", "Blood_Marble", "Brass_Metal", "Bronze_Metal", "Brown_Agate",
         "Brushed_Aluminum", "Candy_Cane", "Cherry_Wood", "Chrome_Metal", "Cloud_Sky",
         "Copper_Metal", "Dark_Wood", "Glass", "Glass2", "Glass3", "Gold_Metal", "Green_Glass",
         "Jade", "Mirror", "Pine_Wood", "Pink_Granite", "Polished_Chrome", "Red_Marble",
         "Rubber", "Ruby_Glass", "Sapphire_Agate", "Silver_Metal", "Tan_Wood", "Water",
         "White_Marble"]

camera(location=(0, 10, -13.5), look_at=(0, 0, 0.6), angle=55)
render(1920, 1080, samples=256)
area_light((-6, 10, -6), (0, 0, 0), power=4000, size=6)
sky_sphere([(0, White), (1, (0.4, 0.5, 0.7))])
plane(y, 0, material=texture(checker(Gray70, Gray40, size=0.5)))

for i, n in enumerate(names):
    col, row = i % 6, i // 6
    sphere(((col - 2.5) * 2.1, 0.8, (2 - row) * 2.1), 0.8, material=globals()[n], name=n)
