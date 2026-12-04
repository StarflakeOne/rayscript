camera(location=(0, 6, -12.5), look_at=(0, 0.8, 0.5), angle=50)
area_light((-5, 9, -7), (0, 1, 0), power=3500, size=5)
background((0.2, 0.22, 0.26))
plane(y, 0, material=matte(Gray60))
look = plastic("#e0a030")
lathe([(0.0, 0), (0.6, 0), (0.7, 0.3), (0.4, 1.0), (0.5, 1.6), (0.0, 1.6)], material=look, translate=(-5, 0, 2))
sor([(0.0, -0.2), (0.5, 0), (0.7, 0.6), (0.3, 1.2), (0.5, 1.7), (0.6, 2.0)], material=look, translate=(-2.5, 0, 2))
star = [(0.9 * cos(radians(90 + 36 * i)) * (1 if i % 2 == 0 else 0.45),
         0.9 * sin(radians(90 + 36 * i)) * (1 if i % 2 == 0 else 0.45)) for i in range(10)]
prism(0, 0.4, star + [star[0]], material=look, translate=(0, 0, 2))
superellipsoid(0.25, 0.25, material=look, scale=0.7, translate=(2.5, 0.7, 2))
superellipsoid(2.5, 2.5, material=look, scale=0.8, translate=(5, 0.8, 2))
sphere_sweep([(-0.8, 0.3, 0, 0.15), (-0.4, 1.2, 0.3, 0.2), (0.4, 0.4, -0.3, 0.25), (0.8, 1.3, 0, 0.15), (1.0, 0.5, 0, 0.1)],
             spline="b_spline", material=look, translate=(-5, 0, -1.5))
disc((0, 0.02, 0), y, 0.8, 0.3, material=look, translate=(-2.5, 0, -1.5))
polygon((0, 0, 0), (0.8, 1.4, 0), (1.6, 0, 0), material=look, translate=(-0.8, 0, -1.5))
height_field(lambda x, z: 0.5 + 0.5 * sin(6 * x) * cos(6 * z), material=look, scale=(1.6, 0.6, 1.6), translate=(1.7, 0.01, -2.3))
text("Text", thickness=0.25, material=look, scale=0.8, translate=(3.8, 0, -1.6))
