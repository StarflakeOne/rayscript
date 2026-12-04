# RayScript carousel: an animation with motion blur. The roundabout turns once
# per loop and its riders bob up and down on their poles; render(motion_blur=...)
# blurs everything that moves while the shutter is open.
# Press Render to render every frame, or play the timeline for a preview.

animation(36, fps=24, cyclic=True)   # clock goes 0 -> 1 and loops
render(motion_blur=0.5)               # the shutter open half a frame, as a film camera

turn = 360 * clock

camera(location=(0, 3.0, -10.5), look_at=(0, 1.5, 0), angle=48)
area_light((-5, 9, -7), (0, 0, 0), power=2500, size=4)
light((4, 5, -3), color=(1.0, 0.85, 0.65), power=500, size=0.5)
background((0.1, 0.11, 0.14))
plane(y, 0, material=matte((0.35, 0.33, 0.3)))

# The platform and canopy turn; stripes show the turning (and its blur).
stripes = radial(color_map=[(0, (0.75, 0.1, 0.1)), (0.5, (0.75, 0.1, 0.1)),
                            (0.5, (0.95, 0.9, 0.8)), (1, (0.95, 0.9, 0.8))],
                 frequency=12)
cylinder((0, 0, 0), (0, 0.3, 0), 2.6, material=texture(stripes)).rotate((0, turn, 0))
cone((0, 3.0, 0), 2.9, (0, 3.9, 0), 0.1, material=texture(stripes)).rotate((0, turn, 0))
cylinder((0, 0.3, 0), (0, 3.0, 0), 0.25, material=metal("gold", roughness=0.2))

# Six riders, each on its own pole (the pole runs through its rider), bobbing
# up and down twice per turn, each a sixth of a turn after the last.
colors = ["#e8c547", "#3f78c8", "#5fae5a", "#d9733b", "#9b5fc0", "#e8e2d4"]
for i, color in enumerate(colors):
    bob = 0.35 * sin(radians(2 * turn + i * 120))
    cylinder((2.0, 0.3, 0), (2.0, 3.0, 0), 0.04, material=metal("brass", roughness=0.25)
             ).rotate((0, turn + i * 60, 0))
    sphere((2.0, 1.4 + bob, 0), 0.35, material=plastic(color)).rotate((0, turn + i * 60, 0))
