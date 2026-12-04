# Lettering: 3D text and a star made with prism, in POV-Ray's x-y plane.

camera(location=(2.6, 1.6, -6.5), look_at=(2.6, 0.5, 0), angle=50)
render(1920, 1080, samples=256)
area_light((-2, 5, -4), (2, 0, 0), power=1500, size=3)
light((6, 2, -3), color=(1, 0.8, 0.6), power=400, size=0.5)
background((0.05, 0.06, 0.09))
plane(y, 0, material=texture(Gray20, finish=finish(reflection=0.35, roughness=0.15)))

text("RayScript", thickness=0.3, material=Gold_Metal, translate=(0, 0.25, 0))

# A five-pointed star: prism points are (x, z); rotate it up to stand like the text
points = []
for i in range(10):
    a = radians(90 + 36 * i)
    r = 0.5 if i % 2 == 0 else 0.2
    points.append((r * cos(a), r * sin(a)))
prism(0, 0.15, points + [points[0]], material=Ruby_Glass,
      rotate=(-90, 0, 0), translate=(4.9, 0.6, 0.1))
