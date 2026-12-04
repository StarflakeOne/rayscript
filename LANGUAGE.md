# RayScript scene language

A RayScript scene is a Python file that reads like POV-Ray. Everything Python has works: variables, loops, functions, maths and imports. Give this file to an AI along with a request, and it can write scenes for you.

## The basics

- **Coordinates** are POV-Ray's: **x** to the right, **y** up, **z** into the screen. Positions and sizes are tuples such as `(0, 1, 0)`.
- **Angles** are in degrees.
- **A shape on its own line is part of the scene.** A shape assigned to a name is only declared, as with POV-Ray's `#declare`, and can be used later:

```python
sphere((0, 1, 0), 1)              # in the scene
ball = sphere((0, 1, 0), 0.5)     # declared, not in the scene
ball.translate((2, 0, 0))         # a moved copy, in the scene
```

  Lists of shapes on their own line are added too: `[sphere((i, 0, 0), 0.3) for i in range(5)]`. Inside your own functions, return shapes instead of leaving them on their own line.

## Shapes

| Shape | |
|---|---|
| `sphere(center, radius)` | |
| `box(corner1, corner2)` | Two opposite corners |
| `cylinder(base, cap, radius, open=False)` | `open=True` leaves out the end caps |
| `cone(base, base_radius, cap, cap_radius, open=False)` | A radius of 0 makes a point |
| `torus(major, minor)` | Around the y axis, centred on the origin |
| `ovus(bottom_radius, top_radius, radius=None, distance=None)` | An egg, as POV-Ray's ovus: a sphere at the origin and a smaller one `distance` above it (default `bottom_radius`), joined smoothly by a curve of `radius` (default twice `bottom_radius`) |
| `lemon(base, base_radius, cap, cap_radius, inner_radius)` | A lemon, as POV-Ray's: the inside of a spindle torus of `inner_radius` between flat ends at `base` and `cap` |
| `plane(normal, distance)` | Infinite; the inside is the side away from the normal |
| `disc(center, normal, radius, hole_radius=0)` | A flat disc, with a hole if `hole_radius` is given |
| `polygon(p1, p2, p3, ...)` | A flat polygon through 3D points in one plane |
| `triangle(a, b, c)` | |
| `mesh2(vertices, faces)` | A mesh: a list of points and a list of faces (lists of point numbers, from 0) |
| `prism(height1, height2, points, spline="linear", sweep="linear")` | A shape drawn with `(x, z)` points, swept along y. Repeating the first point closes a part; later parts become holes. `sweep="conic"` narrows it towards the origin |
| `lathe(points, spline="linear")` | A profile of `(radius, height)` points spun around the y axis |
| `sor(points, open=False)` | A smooth curve through `(radius, height)` points spun around the y axis; the first and last points only shape the curve. Closed at both ends unless `open=True` |
| `sphere_sweep(points, spline="linear")` | A tube through `(x, y, z, radius)` points, with round ends |
| `superellipsoid(e=1, n=1)` | From a sphere `(1, 1)` to a rounded box (small values) to a star (above 2), inside the cube from -1 to 1 |
| `height_field(source, resolution=256, water_level=0)` | A landscape over x and z from 0 to 1, heights from 0 to 1: from an image (brighter is higher) or a function `f(x, z)` |
| `text(string, thickness=0.2, font=None)` | Text standing in the x-y plane from x = 0 on the baseline, about 1 unit tall, from z = 0 to `thickness`. `font` is a TTF or OTF file; without it, Blender's own font |

`spline` is `"linear"`, `"quadratic"`, `"cubic"` or `"bezier"` (groups of 4 points), as in POV-Ray; `sphere_sweep` also takes `"b_spline"`. For `cubic`, the first and last points only shape the curve.

### Shapes from functions

| Shape | |
|---|---|
| `isosurface(function, contained_by=None, threshold=0)` | The surface where `function(x, y, z)` equals `threshold`; inside is where it is below. `contained_by` is a `box()` or `sphere()` (default the box from -1 to 1) |
| `blob(part, part, ..., threshold=0.6)` | Parts that melt together. Parts are `blob_sphere(center, radius, strength=1)` and `blob_cylinder(base, cap, radius, strength=1)`; a negative strength pulls in |
| `julia_fractal(c, max_iteration=8, slice_w=0)` | A 3D slice of a quaternion Julia set for the four numbers `c`, inside the box from -2 to 2 |
| `poly(order, coefficients, contained_by=None)` | A polynomial surface with POV-Ray's coefficients (10 for order 2, 20 for order 3, 35 for order 4, in POV-Ray's order); inside is where it is below 0. Default container: the box from -2 to 2 |
| `parametric(fx, fy, fz, u_range=(0, 1), v_range=(0, 1))` | The points `(fx(u, v), fy(u, v), fz(u, v))` for u and v in their ranges |
| `bicubic_patch(points)` | A curved patch shaped by 16 control points, 4 rows of 4 |

Each takes `resolution`: grid cells along the longest side (default 64; the live preview uses half). Higher is smoother and slower. Functions are ordinary Python: a `lambda` or a `def`.

POV-Ray's built-in functions for isosurfaces are there: `f_sphere(x, y, z, radius)`, `f_torus(x, y, z, major, minor)`, `f_rounded_box(x, y, z, radius, sx, sy, sz)` and `f_noise3d(x, y, z)` (noise from 0 to 1). `sin`, `cos`, `sqrt`, `abs`, `select`, `mod` and the rest work on whole grids at once, so isosurfaces build fast.

```python
isosurface(lambda x, y, z: f_sphere(x, y, z, 0.8) + 0.25 * f_noise3d(4 * x, 4 * y, 4 * z),
           threshold=0.1, contained_by=box(-1.2, 1.2), material=plastic(Orange))
```

### shapes.inc

POV-Ray's `shapes.inc` shapes are there too: `Cube`, `Sphere`, `Disk_X/Y/Z`, `Cylinder_X/Y/Z`, `Cone_X/Y/Z`, `Paraboloid_X/Y/Z`, `Hyperboloid_X/Y/Z` and `Plane_XY/XZ/YZ`. The infinite ones reach 1000 units, so they work in CSG as in POV-Ray.

## Models

| | |
|---|---|
| `mesh(path)` | A model from a file: glTF (`.glb`, `.gltf`), OBJ, PLY or STL. The path is relative to the scene file |
| `blender_object(name)` | An object modelled in the .blend file, with its modifiers, where it was placed |

Models work like shapes: they take the keyword arguments below and can be used in CSG. Without a material they keep their own materials. A model that is not closed (has holes in its surface) may cut badly in CSG.

Objects used with `blender_object` are still part of the .blend file and render as well. Hide them by turning off the eye and camera icons of their collection; RayScript still reads them.

## Many copies

Make a shape once and place copies with `.scale()`, `.rotate()` and `.translate()`: they share one mesh, so thousands of them are quick to build and render.

```python
tree = union(cylinder((0, 0, 0), (0, 1, 0), 0.1), cone((0, 0.8, 0), 0.6, (0, 2.5, 0), 0))
r = seed(1)
for i in range(1000):
    tree.translate((rand(r) * 50, 0, rand(r) * 50))
```

## Keyword arguments

Every shape also takes these keyword arguments:

- `material=` a material (see below), or just a colour.
- `scale=` a number or `(x, y, z)`; `rotate=(x, y, z)`; `translate=(x, y, z)`. They are applied in that order: scale, rotate, translate.
- `segments=` how smooth round shapes are (sphere, cylinder, cone, torus). Default 64.
- `name=` the object's name in Blender.

These work on models too, except `segments`.

## Transformations

Shapes have methods that return a transformed copy, applied in the order written, as in POV-Ray:

```python
box((-1, 0, -1), (1, 1, 1)).rotate((0, 45, 0)).translate((3, 0, 0))
```

- `.translate(offset)`, `.rotate(angles)`, `.scale(amount)`
- `.with_material(material)` gives a copy with another material.
- `.named(name)` gives a copy with another name.

Rotations turn around x first, then y, then z.

## CSG

| | |
|---|---|
| `union(a, b, ...)` | All shapes together; inner surfaces are kept |
| `merge(a, b, ...)` | All shapes as one solid; inner surfaces removed (use for glass) |
| `difference(a, b, ...)` | `a` with all the others cut away |
| `intersection(a, b, ...)` | Only the space inside all of them |

They take the same keyword arguments as shapes. A material given to a CSG goes to the shapes inside it that have none. A cut surface takes the material of the shape that cut it, as in POV-Ray. Lists can be passed too: `union([sphere((i, 0, 0), 0.4) for i in range(10)])`.

## Materials

Every shape takes `material=`. There are quick presets, POV-Ray's full `texture()`, and ready-made textures by POV-Ray's names. Without a material a shape is light gray.

### Quick presets

| | |
|---|---|
| `matte(color)` | Rough, no shine |
| `plastic(color, roughness=0.25)` | Shiny coat |
| `metal(kind, roughness=0.15)` | `kind` is a name or a colour |
| `glass(color=(1, 1, 1), ior=1.5, roughness=0, fade_distance=0, fade_color=(0, 0, 0))` | Clear or tinted; `fade_*` tints it more where it is thick |
| `emissive(color, strength=5)` | Glows and lights the scene |
| `material(color, roughness=0.5, metallic=0, transmission=0, ior=1.45, coat=0, emission=None, emission_strength=1, alpha=1)` | Everything else, in Blender's terms |

Metal names: aluminium, brass, chrome, copper, gold, iron, nickel, platinum, silver, titanium. All presets also take `normal=`.

### Colours

`(r, g, b)` from 0 to 1 (linear, as in POV-Ray), a single number for gray, or a hex string such as `"#3a7bd5"` (sRGB, as in web colours).

All of POV-Ray's `colors.inc` colours are there by name, with the same values: `Red`, `White`, `Gray50`, `MidnightBlue`, `Firebrick`, `Wheat`, `SkyBlue` and so on.

### texture()

POV-Ray's texture, with its four parts:

```python
texture(
    pigment=marble([(0, White), (0.8, White), (1, Gray30)], turbulence=0.8),
    normal=bumps(0.3, scale=0.1),
    finish=finish(phong=1, reflection=0.1),
    interior=interior(ior=1.5),
)
```

| Argument | |
|---|---|
| `pigment` | A colour or a pattern |
| `normal` | A pattern used as bumps; its `amount` is how strong |
| `finish` | `finish(...)`, below |
| `interior` | `interior(...)`, below |
| `filter` | 0 to 1: transparent and tinted by the pigment, as glass (POV-Ray's `filter`) |
| `transmit` | 0 to 1: transparent without tint (POV-Ray's `transmit`) |

With an `interior()` whose `ior` isn't 1, what is see-through bends light, as glass; with `ior=1` light passes straight through, as in POV-Ray. Light comes through see-through shapes into their shadows.

`texture_map(pattern, [(position, texture), ...])` blends whole textures by a pattern, as POV-Ray's `texture_map`: `texture_map(gradient(y), [(0.45, T_Gold), (0.55, White_Marble)])`.

Given a texture first, `texture()` changes only what is given: `texture(T_Gold, finish=finish(reflection=0.5))`, as `texture { T_Gold finish { ... } }`. `.scale()`, `.rotate()` and `.translate()` move a texture's patterns, and `.layered(top, ...)` puts textures on top of it, as POV-Ray's layered textures: where a top texture's colour map is see-through, the ones below show.

### Patterns

A pattern gives a value from 0 to 1 at each point. As a pigment, its `color_map` turns that into colour; as a normal, it gives bumps. A `color_map` entry can be `(position, colour, transmit)` or `(position, colour, filter, transmit)` to make that part see-through, and `pov_color(colour, filter, transmit)` is a colour that keeps its filter and transmit, as POV-Ray's `rgbf` and `rgbt`. `pigment(P_Name, color_map=...)` changes a pattern's colour map or turbulence, and `.moved("scale", 2)` adds one more transformation after its own.

| Pattern | |
|---|---|
| `agate()` | Swirling bands |
| `aoi()` | How squarely a surface faces the viewer: 1 straight on, 0 at the edges |
| `boxed()` | 1 at the origin, fading to 0 at the faces of the cube from -1 to 1 |
| `bozo()`, `spotted()` | Smooth random blobs |
| `brick(color1, color2, brick_size=(0.75, 0.25), mortar=0.02)` | Bricks (`color2`) in mortar (`color1`), in the x-y plane |
| `bumps(amount)` | Random bumps |
| `cells()` | Unit cubes, each one random value |
| `checker(color1, color2, size=1)` | Alternating cubes |
| `crackle()` | Cells with cracks between them |
| `dents(amount)` | Dents, as hammered metal |
| `facets(amount, size=0.1)` | Flat facets, as cut stone (a normal) |
| `gradient(axis)` | Bands along `axis`, repeating every unit |
| `granite()` | Fine, sharp noise |
| `hexagon(color1, color2, color3)` | Hexagons of side 1 in three colours, in the x-z plane |
| `image_map(path, map_type="planar")` | An image: `"planar"` (x-y plane, 0 to 1, repeating), `"spherical"` or `"cylindrical"` (around the y axis) |
| `leopard()` | Regular spots |
| `mandel(iterations=25)` | The Mandelbrot set, in the x-y plane |
| `marble()` | Bands along x; with turbulence, veins |
| `onion()` | Shells around the origin |
| `planar()` | 1 in the x-z plane, fading to 0 at distance 1 |
| `quilted()` | Cubes with soft, padded edges |
| `spherical()`, `cylindrical()` | 1 at the origin (or on the y axis), fading to 0 at distance 1; good as media density |
| `radial(frequency=1)` | Slices around the y axis |
| `ripples(amount, frequency=1, phase=0)` | Rings, as on water |
| `slope(direction=(0, 1, 0))` | How much a surface faces `direction`: 1 facing it, 0 facing away |
| `spiral1(arms=1)`, `spiral2(arms=1)` | Spirals around the y axis; `spiral2` crosses two of them |
| `tiling(kind=1)` | Tiles with dark joints in the x-z plane: 1 squares, 2 hexagons, 3 triangles |
| `waves(amount, frequency=1, phase=0)` | Softer rings |
| `wood()` | Rings around the z axis |
| `wrinkles(amount)` | Fine creases |

Every pattern also takes:

- `color_map=[(position, colour), ...]`, positions from 0 to 1. The default goes from black to white.
- `turbulence=` stirs the pattern up, with `octaves=6`, `omega=0.5` and `lambda_=2` as in POV-Ray (`lambda` is a Python word, hence the `_`).
- `scale=`, `rotate=` and `translate=` move the pattern on the shape.
- `amount=` how strong it is as a normal.
- `pigment_map=[(position, pigment), ...]` blends whole pigments (colours or patterns) by this pattern instead of colours, and `normal_map=[(position, pattern), ...]` blends normals, as POV-Ray's maps: `gradient(y, pigment_map=[(0.2, checker(White, Black)), (0.8, Red)])`.
- `repeat=(2, 0, 0)` repeats the pattern every 2 units along x, as POV-Ray's `warp { repeat }`; `repeat_offset=` moves each repeat, and `repeat_flip=(1, 0, 0)` mirrors every other one along the axes given.

Patterns are measured from the origin in the shape's own coordinates, as in POV-Ray, and move with the shape when it is moved.

### finish()

| Argument | |
|---|---|
| `ambient` | Glows in its own colour |
| `diffuse` | How much of the colour is reflected (1 = all) |
| `phong`, `phong_size` | Highlights, as bright and as wide as POV-Ray's |
| `roughness`, `specular` | Highlights in Blender's terms: roughness 0 (sharp) to 1 (dull), specular strength |
| `reflection`, `reflection_roughness` | A mirror added on top, as POV-Ray's reflection |
| `metallic` | 1: a metal, whose colour tints its reflections |
| `tinted` | Highlights and reflections take the colour, as POV-Ray's `metallic` |
| `brilliance` | Above 1, light falls off faster towards the edges, as in POV-Ray |

Given a finish first, `finish()` changes only what is given: `finish(F_Metal, reflection=0.5)`.
| `coat` | Clear lacquer |
| `irid` | Soap-bubble colours: the thickness of the film, 0 to 1 |
| `subsurface`, `subsurface_radius` | Light goes in and scatters, as in wax, marble and skin |
| `sheen` | A soft rim, as velvet |

### interior() and media()

`interior(ior=1.45, fade_distance=0, fade_color=(0, 0, 0), media=..., dispersion=1)`: what happens inside a transparent shape. Given an interior first, it changes only what is given. `fade_distance` and `fade_color` tint thick glass; `media` is one `media()` or a list of them. `dispersion` above 1 splits light into colours, as a prism: how much more violet bends than red (try 1.02 to 1.1).

`media(absorption=..., scattering=..., emission=..., eccentricity=0, density=1)`: smoke, fog and fire inside a shape, as POV-Ray's media.

- `absorption`: the colour taken away (red absorption leaves cyan).
- `scattering`: light bounces off it, as smoke. `eccentricity` (-1 to 1) sends it backwards or forwards.
- `emission`: it glows.
- `density`: a number, or a pattern for clouds and flames.

Give the shape a fully transparent surface so the media shows, as POV-Ray's `hollow` with `rgbt 1`:

```python
sphere((0, 1, 0), 1, material=texture(White, transmit=1,
    interior=interior(media=media(emission=(2, 0.6, 0.1), density=bozo(scale=0.3)))))
```

### Ready-made textures

Named after POV-Ray's `textures.inc`, made to look like them in Cycles:

Aluminum, Blood_Marble, Brass_Metal, Bronze_Metal, Brown_Agate, Brushed_Aluminum, Candy_Cane, Cherry_Wood, Chrome_Metal, Cloud_Sky, Copper_Metal, Dark_Wood, Glass, Glass2, Glass3, Gold_Metal, Green_Glass, Jade, Mirror, Pine_Wood, Pink_Granite, Polished_Chrome, Red_Marble, Rubber, Ruby_Glass, Sapphire_Agate, Silver_Metal, Tan_Wood, Water, White_Marble.

```python
sphere((0, 1, 0), 1, material=Jade)
```

## Camera

```python
camera(location=(0, 2, -6), look_at=(0, 1, 0), angle=67.38, sky=(0, 1, 0))
```

The last `camera()` in the file is used.

| Argument | |
|---|---|
| `type` | `"perspective"` (default), `"orthographic"`, `"fisheye"`, `"spherical"` (all around, for 360° images) or `"panoramic"` (cylindrical) |
| `angle` | Horizontal field of view in degrees (perspective, panoramic), or how wide a fisheye sees (default 180) |
| `vertical_angle` | The perspective camera's field of view from top to bottom instead, so every image shape shows the same height |
| `width` | How much an orthographic camera sees across (default 10) |
| `sky` | Which way is up (default `(0, 1, 0)`) |
| `aperture` | Depth of field, as in POV-Ray: the size of the lens opening. 0 (default) is sharp everywhere; larger blurs more |
| `focal_point` | The point in focus (default `look_at`) |

**Copy Camera** in the panel gives the camera's current position as a `camera()` line, so you can place the camera in Blender and paste it into the scene file.

## Lights

| | |
|---|---|
| `light(location, power=1000, size=0)` | Point light. `size` softens the shadows |
| `spotlight(location, point_at, power=1000, angle=45, blend=0.15, size=0)` | `angle` is the full cone; `blend` softens its edge (0 to 1) |
| `area_light(location, point_at, power=1000, size=1)` | Rectangle facing `point_at`; `size` is a number or `(width, height)` |
| `sun(location, point_at=(0, 0, 0), strength=3, angle=0.5)` | Parallel light from `location` towards `point_at` |

`power` is in watts, as in Blender. All lights take `color=` and `shadowless=True` (lights without shadows, as in POV-Ray). Lights other than the sun also take `falloff=`:

- `"quadratic"` (default): light gets weaker with distance, as in reality.
- `"linear"`: weaker more slowly.
- `"none"`: as bright everywhere, as POV-Ray's lights are by default.

All three are equally bright 1 unit from the light, so `"none"` needs much less power: try 20 to 100. `settings(falloff="none")` makes it the default for every light.

## Shapes in light and reflections

Every shape and CSG takes these, as in POV-Ray:

- `no_shadow=True` casts no shadow.
- `no_image=True` is invisible to the camera, but still casts shadows and shows in reflections.
- `no_reflection=True` doesn't show in reflections.

## Background

The last of these in the file is used. Without any, the background is black, as in POV-Ray.

- `background(color, strength=1, lighting=True)` a flat colour, which also lights the scene a little. `lighting=False` only shows it, as POV-Ray's background does.
- `sky_sphere(color_map, strength=1, lighting=True)` a gradient sky, as POV-Ray's `sky_sphere` with `gradient y`. `color_map` is a list of `(height, colour)`, with height 0 at the horizon and 1 straight up: `sky_sphere([(0, (0.9, 0.8, 0.7)), (1, (0.1, 0.2, 0.6))])`.
- `sky(sun=(1, 1, 1), strength=0.15)` a real daylight sky with the sun in the direction `sun`. It lights the scene by itself.
- `environment(path, strength=1, rotation=0)` an image (an HDRI) around the scene, with the path relative to the scene file.

`fog(distance, color=(0.8, 0.8, 0.8))` fades things towards the fog colour with distance, as POV-Ray's fog: at `distance`, about two thirds is fog. It works with any background but makes renders slower. `fog(distance, ground=0, altitude=0.5)` is ground fog, as POV-Ray's `fog_type 2`: full below the height `ground`, thinning above it to a quarter at `altitude` above (`up=` says which way is up). It also hazes the sky at the horizon, and renders slower still.

`rainbow(direction, angle=42, width=5, color_map=...)` puts a rainbow in the sky, as POV-Ray's: a ring `angle` degrees around `direction`, the way the light travels (from the sun, past the viewer). `color_map` runs across its `width`, inside to outside; a fourth number in a colour, or `pov_color()`, is how much sky shows through.

## Rendering

```python
render(1920, 1080, samples=256, denoise=True, transparent=False, output="renders/scene.png")
```

`motion_blur=` blurs what moves in an animation: how long the shutter is open, in frames (0.5 is a film camera's). Shapes, lights and the camera blur; each frame is then built three times (before, at and after it), so builds take longer.

`look=` sets how colours are shown: `"agx"` (Blender's default, soft highlights), `"filmic"`, `"standard"` (plain colours, as POV-Ray) or `"raw"` (no gamma, as POV-Ray scenes without `assumed_gamma`). `indirect=False` turns off light bouncing between surfaces, as POV-Ray without radiosity.

All arguments can be left out; what isn't given keeps its value in Blender. `output` is relative to the scene file, and its ending picks the format: `.png`, `.jpg`, `.exr`, `.tif` or `.webp`, or for an animation `.mp4`, `.mov` or `.mkv` (H.264 video). Without it, **Render** saves next to the scene file with the same name and `.png`; an animation's frames are numbered, as `scene_0001.png`. `transparent=True` leaves the background transparent.

## Animation

```python
animation(48, fps=24)                      # 48 frames; clock goes from 0 to 1
sphere((0, 1, 0), 0.5).translate((4 * clock, 0, 0))
```

`animation(frames, fps=24, clock=(0, 1), first=1, cyclic=False)` makes the scene an animation, as POV-Ray's animation options. The scene file is run again for every frame, as POV-Ray parses its scene again, with these names set for that frame:

| Name | |
|---|---|
| `clock` | From `clock[0]` on the first frame to `clock[1]` on the last. With `cyclic=True` the last frame stops one step short, so a loop doesn't show the same picture twice |
| `frame_number` | The frame, counting from `first` |
| `clock_delta` | How much `clock` grows from one frame to the next |
| `initial_clock`, `final_clock`, `initial_frame`, `final_frame` | The animation's limits |
| `clock_on` | `True` in an animation |

Play the timeline to see a quick preview of each frame. **Render** renders every frame. Without `animation()`, `clock` is 0.

`spline(points, kind="linear")` is a path through `(time, value)` points, as POV-Ray's `spline`: `path = spline([(0, (0, 1, 0)), (1, (4, 2, 1))], kind="natural")`, then `path(clock)`. Values are numbers or vectors. `kind` is `"linear"`, `"quadratic"`, `"cubic"` (the first and last points only shape the curve) or `"natural"` (smooth through every point).

RayScript always renders with Cycles, on the GPU when there is one (Metal on Mac; OptiX, CUDA or HIP on Windows and Linux).

## Other

- `settings(segments=64, falloff="quadratic")` the default smoothness of round shapes and the default falloff of lights.
- `default(finish=finish(...), interior=interior(...))` the finish and interior of every `texture()` that doesn't give one, as POV-Ray's `#default`. A `finish()` takes what it leaves out from the default finish.
- `transform(scale=..., rotate=..., translate=...)` keeps a transformation to reuse, as POV-Ray's `transform { }`: `t = transform().scale(2).rotate((0, 45, 0))`, then `shape.transform(t)`. `matrix(12 numbers)` is POV-Ray's `matrix`, and `t.inverse()` undoes a transform.
- `include("other.py")` runs another scene file here (relative to this one), as POV-Ray's `#include`. Its names become available.
- `r = seed(42)` and `rand(r)` give numbers from 0 to 1, the same on every build and the same as POV-Ray's `seed` and `rand`.
- `vec(1, 2, 3)` is a vector you can do maths with; `x`, `y` and `z` are the unit vectors, as in POV-Ray: `translate=2 * y`. As in POV-Ray, a number counts as that number on every axis (`1 - vec(0.2, 0.5, 0.8)`), and `*` and `/` work axis by axis; use `vdot` for the dot product.
- `pi`, `sin`, `cos`, `tan`, `sqrt`, `radians` and the rest of Python's `math` are there without importing.
- POV-Ray's functions: `frange(start, end, step=1)` (as `#for`, end included), `vrotate(v, angles)`, `vaxis_rotate(v, axis, angle)`, `vlength`, `vnormalize`, `vdot`, `vcross`, `select(a, b, c, d)`, `mod` and `ln`.
- A single number where a vector is expected means that number on every axis, as in POV-Ray: `scale=2`, `box(0, 1)`.

## POV-Ray's include files

`include("rand.inc")` gives the names of POV-Ray's `rand.inc` (RRand, SRand, VRand, Rand_Gauss and the other distributions), and the same works for `math.inc`, `transforms.inc` (Shear_Trans, Reorient_Trans, Point_At_Trans, Spline_Trans...), `strings.inc`, `consts.inc`, `arrays.inc` and `functions.inc`: RayScript has them built in. Colours from `colors.inc`, the textures of `textures.inc` and the shapes of `shapes.inc` are always there.

## POV-Ray files

Choose a `.pov` file in the panel and RayScript converts it to a `_pov.py` file beside it, then builds that. Saving the `.pov` converts it again. POV-Ray's texture libraries (`metals.inc`, `woods.inc`, `stones.inc`, `glass.inc`...) come from POV-Ray's own include folder: the one in RayScript's preferences, or one found where POV-Ray is usually installed. See the manual for what is converted.

## Errors

If a scene file has an error, the scene is left as it was. The panel and the Text Editor's footer show the file, line and message, and when you build or save, the Text Editor selects that line.
