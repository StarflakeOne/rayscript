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
| `plane(normal, distance)` | Infinite; the inside is the side away from the normal |

## Models

| | |
|---|---|
| `mesh(path)` | A model from a file: glTF (`.glb`, `.gltf`), OBJ, PLY or STL. The path is relative to the scene file |
| `blender_object(name)` | An object modelled in the .blend file, with its modifiers, where it was placed |

Models work like shapes: they take the keyword arguments below and can be used in CSG. Without a material they keep their own materials. A model that is not closed (has holes in its surface) may cut badly in CSG.

Objects used with `blender_object` are still part of the .blend file and render as well. Hide them by turning off the eye and camera icons of their collection; RayScript still reads them.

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

| | |
|---|---|
| `matte(color)` | Rough, no shine |
| `plastic(color, roughness=0.25)` | Shiny coat |
| `metal(kind, roughness=0.15)` | `kind` is a name or a colour |
| `glass(color=(1, 1, 1), ior=1.5, roughness=0)` | Clear or tinted |
| `emissive(color, strength=5)` | Glows and lights the scene |
| `material(color, roughness=0.5, metallic=0, transmission=0, ior=1.45, coat=0, emission=None, emission_strength=1, alpha=1)` | Everything else |

Metal names: aluminium, brass, chrome, copper, gold, iron, nickel, platinum, silver, titanium.

**Colours** are `(r, g, b)` from 0 to 1 (linear, as in POV-Ray), a single number for gray, or a hex string such as `"#3a7bd5"` (sRGB, as in web colours).

**Patterns**: `checker(color1, color2, size=1)` can be used wherever a colour goes, as in `matte(checker((1, 1, 1), (0, 0, 0)))`. Without a material a shape is light gray.

## Camera

```python
camera(location=(0, 2, -6), look_at=(0, 1, 0), angle=67.38, sky=(0, 1, 0))
```

`angle` is the horizontal field of view in degrees; `sky` is which way is up. The last `camera()` in the file is used.

## Lights

| | |
|---|---|
| `light(location, color=(1, 1, 1), power=1000, size=0)` | Point light. `size` softens the shadows |
| `spotlight(location, point_at, power=1000, angle=45, blend=0.15, size=0)` | `angle` is the full cone; `blend` softens its edge (0 to 1) |
| `area_light(location, point_at, power=1000, size=1)` | Rectangle facing `point_at`; `size` is a number or `(width, height)` |
| `sun(location, point_at=(0, 0, 0), strength=3, angle=0.5)` | Parallel light from `location` towards `point_at` |

`power` is in watts, as in Blender; light gets weaker with distance. All lights take `color=`.

## Background

- `background(color, strength=1)` a flat colour, which also lights the scene a little. Without a background it is black, as in POV-Ray.
- `environment(path, strength=1, rotation=0)` an image (an HDRI) around the scene, with the path relative to the scene file.

## Other

- `settings(segments=64)` the default smoothness of round shapes.
- `include("other.py")` runs another scene file here (relative to this one), as POV-Ray's `#include`. Its names become available.
- `r = seed(42)` and `rand(r)` give numbers from 0 to 1, the same on every build, as POV-Ray's `seed` and `rand`.
- `vec(1, 2, 3)` is a vector you can do maths with; `x`, `y` and `z` are the unit vectors, as in POV-Ray: `translate=2 * y`.
- `pi`, `sin`, `cos`, `tan`, `sqrt`, `radians` and the rest of Python's `math` are there without importing.

## Errors

If a scene file has an error, the scene is left as it was. The panel and the Text Editor's footer show the file, line and message, and when you build or save, the Text Editor selects that line.
