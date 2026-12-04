# RayScript Manual

RayScript lets you write a 3D scene as a short Python file, the way you would in POV-Ray, and builds it in Blender to render with Cycles. This manual takes you from the first sphere to finished renders. The full list of everything the language can do is in [LANGUAGE.md](LANGUAGE.md).

1. [Getting started](#1-getting-started)
2. [The workflow](#2-the-workflow)
3. [Blender in five minutes](#3-blender-in-five-minutes)
4. [Tutorial: a scene in six steps](#4-tutorial-a-scene-in-six-steps)
5. [A tour of the language](#5-a-tour-of-the-language)
6. [Examples](#6-examples)
7. [For POV-Ray users](#7-for-pov-ray-users)
8. [Writing scenes with AI](#8-writing-scenes-with-ai)
9. [Troubleshooting](#9-troubleshooting)

## 1. Getting started

**Install:** in Blender 5.2 or later, **Edit › Preferences › Get Extensions**, the menu at the top right, **Install from Disk...**, and pick the RayScript zip.

**Your first scene:** make a text file called `first.py` with this in it:

```python
camera(location=(0, 2, -5), look_at=(0, 1, 0))
light((4, 6, -5), power=1500)

sphere((0, 1, 0), 1)
```

In Blender, press **N** over the 3D Viewport to open the sidebar and pick the **RayScript** tab. Choose `first.py` in the file field; RayScript builds it right away. Press **Open Workspace** to get the file and the rendered view side by side.

## 2. The workflow

### The panel

| | |
|---|---|
| **Scene file** | The Python file to build. Choosing one builds it |
| **Build Scene** | Runs the file and rebuilds everything. The trash button removes what RayScript built |
| **Render** | Renders the image and saves it: where the scene's `render()` says, or next to the scene file as `<name>.png`. An animation renders every frame |
| **Copy Camera** | Copies the camera's position as a `camera()` line, ready to paste into the scene |
| **Convert to Blender** | Copies the built scene into ordinary Blender objects to edit by hand (see below) |
| **Open Workspace** | The scene file in the Text Editor on the left, the rendered camera view on the right |
| **Manual** | Opens this manual |
| **Build on Save** | Rebuild when the scene file, or a file it includes, is saved, from Blender or any other editor |
| **Live Preview** | While you type in Blender's Text Editor, rebuild a quick preview each time you pause |

Below the buttons RayScript shows how many objects it built and how long it took, or the error.

RayScript's preferences (Edit → Preferences → Add-ons → RayScript) have the **POV-Ray Include Folder**, for POV-Ray's texture libraries (see chapter 7); left empty, RayScript looks where POV-Ray is usually installed. Below it, **Remove from File** takes everything RayScript made out of the open file (its builds, their materials, its workspace and settings; scenes converted to Blender stay), and **Uninstall** removes RayScript from Blender.

### Writing in Blender's Text Editor

- **Cmd+S** (Ctrl+S on Windows and Linux) saves the scene file and builds at full quality.
- **Ctrl+Space** completes what you are typing: RayScript's functions (with their arguments) and the names in your file.
- The footer shows the last build or the error.
- An error selects its line when you build or save. Errors while you type leave the cursor alone; the last good scene stays until the file works again.

Live preview builds round shapes with half the segments and uses Blender's faster Manifold solver for CSG, so very big scenes stay responsive. Saving builds at full quality.

### Writing in another editor

Any editor works: VS Code, BBEdit, Sublime Text. Each time you save, RayScript rebuilds. Edit the file in one place at a time: Blender's Text Editor keeps its own copy until you reload it.

### Rendering

Press **Render** in the panel (or F12). RayScript always uses Cycles, on the GPU when there is one: Metal on Mac; OptiX, CUDA or HIP on Windows and Linux. Put the size, samples and output file in the scene, so they travel with it:

```python
render(1920, 1080, samples=256, output="renders/first.png")
```

### Placing the camera with the mouse

1. In the sidebar's **View** tab, turn on **Lock › Camera to View**.
2. Press **Numpad 0** to look through the camera, and move around: the camera follows.
3. Press **Copy Camera** in the RayScript panel and paste the line over the scene's `camera()`.

Without step 3, the next build puts the camera back where the scene file says.

### Converting to Blender

RayScript builds its shapes for rendering: each build replaces the last, CSG is made with hidden cutting shapes, and shapes from functions are fine triangles. To go on by hand in Blender, press **Convert to Blender**. The built scene is copied into a new collection named after the scene file, as ordinary Blender objects, materials, camera, lights and world, and RayScript's own build is removed. RayScript never touches the copy again; **Build on Save** and **Live Preview** are turned off, and the scene file stays, to build again any time.

- **Apply CSG** (on): each cut shape becomes one mesh. Off: the cuts stay as Boolean modifiers, and the cutting shapes are in their own collection, shown as wires, to move.
- **Remesh Function Shapes** (off): isosurfaces, blobs and the other shapes from functions are rebuilt with quads, which are easier to edit.

An animation is converted with keyframes: every frame is built once more, and each copy gets a keyframe at every frame where it moves, turns or changes size, as do the camera's lens and the lights' power and colour. Play the timeline to see the converted animation, without RayScript. Shapes that change form (not just place) keep the form of the frame on screen.

## 3. Blender in five minutes

You only need a few things in Blender; the scene file does the modelling.

| | |
|---|---|
| Middle mouse drag | Orbit the view |
| Shift + middle mouse | Pan |
| Scroll | Zoom |
| Two-finger drag / Shift + two fingers / pinch | Orbit / pan / zoom on a trackpad |
| Numpad 0 | Look through the camera |
| Numpad . (period) | Zoom to the selected object |
| Z | Switch view: Solid, Material Preview, Rendered |
| N | Sidebar, where RayScript is |
| F12 | Render; Esc closes the render window |

No numpad? Turn on **Edit › Preferences › Input › Emulate Numpad** and use the number row.

The tabs at the top (Layout, Modeling, Rendering...) are just window layouts. Layout is the standard one; **Open Workspace** adds RayScript's.

Everything RayScript builds is in the **RayScript** collection in the Outliner. Shapes used to cut others are in **RayScript Cutters**, hidden. Changes you make to them by hand disappear at the next build: change the scene file instead.

## 4. Tutorial: a scene in six steps

**Step 1.** A camera, a light and a sphere. Without a background, the world is black, as in POV-Ray.

```python
camera(location=(0, 2, -5), look_at=(0, 1, 0))
light((4, 6, -5), power=1500)

sphere((0, 1, 0), 1)
```

![Step 1](docs/images/tutorial_1.png)

**Step 2.** A checkered floor and a background colour. `plane((0, 1, 0), 0)` is the floor: a plane facing up, at height 0.

```python
background((0.12, 0.14, 0.18))
plane((0, 1, 0), 0, material=matte(checker((0.85, 0.85, 0.85), (0.25, 0.25, 0.25))))
```

![Step 2](docs/images/tutorial_2.png)

**Step 3.** A material. Every shape takes `material=`.

```python
sphere((0, 1, 0), 1, material=metal("gold", roughness=0.1))
```

![Step 3](docs/images/tutorial_3.png)

**Step 4.** CSG: a box with two holes drilled through it, turned and moved into place. `difference()` keeps the first shape and cuts the others away.

```python
difference(
    box((-0.6, 0, -0.6), (0.6, 1.2, 0.6)),
    cylinder((0, 0.6, -1), (0, 0.6, 1), 0.35),
    cylinder((-1, 0.6, 0), (1, 0.6, 0), 0.35),
    material=plastic("#2f7dd1"),
    rotate=(0, 30, 0),
    translate=(-2.6, 0, 0.5),
)
```

![Step 4](docs/images/tutorial_4.png)

**Step 5.** A loop. It is plain Python, so `for`, maths and your own functions work as POV-Ray's `#while` and `#macro` do.

```python
for i in range(12):
    a = 2 * pi * i / 12
    sphere((1.4 * cos(a), 0.25, 1.4 * sin(a)), 0.25, material=glass())
```

![Step 5](docs/images/tutorial_5.png)

**Step 6.** Finishing touches: a soft area light instead of the point light, a gradient sky and a little depth of field.

```python
camera(location=(0, 2, -5), look_at=(0, 1, 0), aperture=0.08)
area_light((4, 6, -5), (0, 1, 0), power=2500, size=3)
sky_sphere([(0, (0.85, 0.8, 0.75)), (0.5, (0.35, 0.5, 0.8)), (1, (0.1, 0.2, 0.5))])
```

![Step 6](docs/images/tutorial_6.png)

All six steps are in [docs/scenes](docs/scenes).

## 5. A tour of the language

The details of every function are in [LANGUAGE.md](LANGUAGE.md). This is what they look like.

### Coordinates and the scene

RayScript uses POV-Ray's coordinates: **x** to the right, **y** up, **z** into the screen. Angles are in degrees.

A shape on its own line is part of the scene. A shape given a name is only declared, as with POV-Ray's `#declare`, and is used later:

```python
post = union(cylinder((0, 0, 0), (0, 1.5, 0), 0.1), sphere((0, 1.5, 0), 0.2))
for x in range(5):
    post.translate((x, 0, 0))
```

### Shapes

`sphere`, `box`, `cylinder`, `cone`, `torus` and `plane`, plus models with `mesh("file.obj")` and objects from the .blend file with `blender_object("Name")`.

![Shapes](docs/images/shapes.png)

### More shapes

`lathe`, `sor`, `prism`, `superellipsoid`, `sphere_sweep`, `disc`, `polygon`, `height_field` and `text`, as in POV-Ray. `mesh2` builds a mesh from points and faces.

![More shapes](docs/images/more_shapes.png)

### Shapes from functions

`isosurface`, `blob`, `julia_fractal`, `poly`, `parametric` and `bicubic_patch`: surfaces described by maths, as in POV-Ray. An isosurface is any function you write in Python; RayScript samples it on a grid and builds a mesh, so `resolution` trades detail for speed. Back row: a noisy isosurface, a blob and a Julia fractal. Front row: a quartic poly, a parametric torus and a bicubic patch.

![Shapes from functions](docs/images/function_shapes.png)

### CSG

`union`, `merge`, `difference` and `intersection`, here on the same box and sphere. `merge` removes the inner surfaces, which matters for glass. A cut surface takes the material of the shape that cut it, as in POV-Ray.

![CSG](docs/images/csg.png)

### Materials

The quick presets: `matte`, `plastic`, `metal`, `glass`, `emissive` and the general `material`, with colours as `(r, g, b)`, hex strings or POV-Ray's colour names (`Red`, `MidnightBlue`, `Wheat`...).

![Materials](docs/images/materials.png)

### Textures, as in POV-Ray

`texture(pigment, normal=..., finish=..., interior=...)` has POV-Ray's four parts. A pigment can be a colour or a pattern with a `color_map`:

```python
texture(marble([(0, White), (0.8, White), (1, Gray30)], turbulence=0.8),
        finish=finish(phong=1, reflection=0.1))
```

![Patterns](docs/images/patterns.png)

The same patterns make bumps when used as `normal=`; `amount` sets how strong:

![Normals](docs/images/normals.png)

`finish()` sets how the surface takes light; `filter`, `transmit` and `interior()` make it transparent; `media()` fills a shape with smoke, fire or fog:

![Finishes, interiors and media](docs/images/finishes.png)

And ready-made textures by the names of POV-Ray's `textures.inc`:

![Ready-made textures](docs/images/textures.png)

### Cameras

`camera(type=...)`: perspective, orthographic, fisheye and spherical (a 360° image). There is also panoramic (cylindrical), and depth of field with `aperture` and `focal_point`.

![Cameras](docs/images/cameras.png)

### Backgrounds

`background()`, `sky_sphere()`, `sky()` with a real sun, and `fog()` on top of any of them. `environment()` uses an HDRI image.

![Backgrounds](docs/images/backgrounds.png)

### Lights

`light`, `spotlight`, `area_light` and `sun`. Lights fade with distance as in reality unless you give `falloff="none"`, which makes them behave as POV-Ray's lights do. Shapes can be left out of shadows, the camera or reflections with `no_shadow`, `no_image` and `no_reflection`.

### Many shapes

A shape made once and placed many times, with `.scale()`, `.rotate()` and `.translate()`, shares one mesh with all its copies, so thousands of them build in a moment. Rebuilds reuse the meshes, materials and objects of everything that hasn't changed: editing one shape in a big scene builds only that shape again. The forest example has some 1,400 objects from 14 meshes, and rebuilds in a fraction of a second.

![A forest of shared shapes](docs/images/example_forest.png)

### Animation

`animation(96)` makes the scene an animation of 96 frames, and `clock` goes from 0 to 1 over them, as in POV-Ray. RayScript runs the scene file again for every frame, so anything can move, turn, grow or change colour with `clock`. `spline()` gives smooth paths: `path = spline([(0, (-3, 1, 0)), (0.5, (0, 2, 1)), (1, (3, 1, 0))], kind="natural")`, then `sphere(path(clock), 0.5)`.

Play Blender's timeline to see a quick preview of each frame. **Render** renders all of them, as numbered images or, with `render(output="film.mp4")`, as a video. `render(motion_blur=0.5)` blurs what moves, as a camera with its shutter open for half a frame. Below: four frames of the orrery example.

![Four frames of an animation](docs/images/animation_frames.png)

## 6. Examples

The [examples](examples) folder has complete scenes. Each one shows something RayScript can do.

| | |
|---|---|
| ![Showcase](docs/images/example_showcase.png) | **showcase.py**: shapes, CSG, materials, a loop and randomness |
| ![Abstract](docs/images/example_abstract.png) | **abstract.py**: a carved golden cube, a rainbow helix, chrome rings and scattered blocks |
| ![Die](docs/images/example_die.png) | **die.py**: a gold die with silver pips, made by cutting spheres out of a rounded cube |
| ![Daylight](docs/images/example_daylight.png) | **daylight.py**: arches in the afternoon sun, lit only by `sky()` |
| ![Depth of field](docs/images/example_depth_of_field.png) | **depth_of_field.py**: pawns made with a function, only one in focus |
| ![Panorama](docs/images/example_panorama.png) | **panorama.py**: a 360° image with a spherical camera, glowing lights and fog |
| ![Still life](docs/images/example_still_life.png) | **still_life.py**: marble, jade, hammered copper, tinted glass and wood |
| ![Lantern](docs/images/example_lantern.png) | **lantern.py**: a flame made of media in a glass lantern, on a foggy night |
| ![Textures gallery](docs/images/example_textures_gallery.png) | **textures_gallery.py**: every ready-made texture |
| ![Vases](docs/images/example_vases.png) | **vases.py**: sor, lathe and sphere_sweep: a glass vase, a turned bowl and a copper jug |
| ![Lettering](docs/images/example_lettering.png) | **lettering.py**: 3D text and a prism star |
| ![Knot](docs/images/example_knot.png) | **knot.py**: a trefoil knot as one sphere_sweep, on superellipsoid tiles |
| ![Landscape](docs/images/example_landscape.png) | **landscape.py**: a height_field from a function, with water and sky |
| ![Math sculptures](docs/images/example_math_sculptures.png) | **math_sculptures.py**: an isosurface, a Julia fractal and a parametric spiral on marble plinths |
| ![Lava lamp](docs/images/example_lava_lamp.png) | **lava_lamp.py**: glowing blobs in a lava lamp, rendered upright |
| ![Tower](docs/images/example_tower.png) | **pov/tower.pov**: a POV-Ray file, converted by RayScript |
| ![Functions](docs/images/example_functions.png) | **pov/functions.pov**: POV-Ray's isosurface, blob, julia_fractal and quartic, converted |
| ![Orrery](docs/images/example_orrery.png) | **orrery.py**: an animation: planets circle a glowing sun, a comet and the camera follow splines |
| ![Forest](docs/images/example_forest.png) | **forest.py**: an island of hundreds of trees from three shapes, sharing their meshes |
| ![Pendulum](docs/images/example_pendulum.png) | **pov/pendulum.pov**: a pendulum wave, animated by POV-Ray's clock, with its pendulum.ini |
| ![Library](docs/images/example_library.png) | **pov/library.pov**: POV-Ray's metals, golds, woods, stones and glass (needs POV-Ray's include folder) |
| ![Carousel](docs/images/example_carousel.png) | **carousel.py**: an animation with motion blur: a turning roundabout with bobbing riders |
| ![Terrace](docs/images/example_terrace.png) | **pov/terrace.pov**: eggs and lemons (ovus, lemon), a vase blended from gold to marble (texture_map), glass that splits light (dispersion), ground fog and a rainbow |

## 7. For POV-Ray users

### Converting .pov files

Choose a `.pov` file in the panel's file field. RayScript converts it to `<name>_pov.py` beside it (and each `.inc` file it includes to `<name>_inc.py`), then builds that. Saving the `.pov` converts and builds it again, so you can keep working in POV-Ray's language; or continue in the converted file, which is plain RayScript.

The converter keeps the scene's structure: `#declare` becomes a variable, `#macro` a function, `#while` and `#for` loops, `#if` and `#switch` conditions. Converted scenes follow POV-Ray's rules: lights without falloff, POV-Ray's default finish, no light bouncing between surfaces unless the scene has `radiosity`, and colours written without gamma unless it has `assumed_gamma 1.0`. `seed()` and `rand()` give POV-Ray's own numbers, so random scenes come out the same.

**What to expect.** A converted scene is not identical to POV-Ray's picture, but it is a good start to build on. Shapes, camera, layout, colours and textures come out as in POV-Ray; POV-Ray and Cycles light scenes differently, so glass, metal reflections and soft light differ somewhat. Photons are approximated: see-through shapes let light into their shadows instead of focusing it. Below, POV-Ray on the left and RayScript on the right, rendered from the same files.

![POV-Ray and RayScript side by side](docs/images/pov_compare.png)

**Include files.** RayScript has `colors.inc`, `shapes.inc`, `textures.inc`, `rand.inc`, `math.inc`, `transforms.inc`, `strings.inc`, `consts.inc`, `arrays.inc` and `functions.inc` built in. POV-Ray's texture libraries (`metals.inc`, `golds.inc`, `woods.inc`, `stones.inc`, `glass.inc`, `skies.inc`...) are converted from POV-Ray's own include folder: install POV-Ray, or choose its include folder in RayScript's preferences. When that folder is there, RayScript also uses POV-Ray's own `textures.inc`. The conversions are kept, not written into POV-Ray's folder.

**Animation.** A `<name>.ini` file beside the `.pov` (as POV-Ray uses) gives the frames, clock and image size: `Initial_Frame`, `Final_Frame`, `Initial_Clock`, `Final_Clock`, `Cyclic_Animation`, `Width` and `Height`, or the same as `+KFF48` switches. `clock`, `frame_number` and `spline { }` work as in POV-Ray.

What isn't supported yet becomes a `# Not supported yet` comment on the line it came from, and the rest of the scene still builds; what is converted only nearly so gets an `# Approximated` comment. Names from include files RayScript can't find are listed at the top of the converted file, and everything made from them is left out of the scene: a shape whose size or position depends on one, a loop that counts to one. A texture made from one gives the default look. Things to know:

- `isosurface`, `parametric` (with `function { }`), `blob`, `julia_fractal`, `poly`, `cubic`, `quartic`, `quadric`, `bicubic_patch`, `lemon` and `ovus` are converted.
- `matrix`, `transform { }` and declared transforms work. `inverse` works on planes and inside `intersection` (where it cuts). `clipped_by` becomes an intersection, so the cut is closed where POV-Ray leaves it open.
- `warp { turbulence }` and `warp { repeat }` work; other warps (`black_hole`, `cylindrical`...) don't yet.
- Layered textures, `pigment_map`, `normal_map` and `texture_map` work.
- Ground fog, `rainbow`, `dispersion` and declared `sky_sphere`, `fog` and `rainbow` work.
- `#include` works with a file name worked out from `#declare`s, such as `#include concat(Name, ".inc")`.
- `#if`, `#ifdef` and `#ifndef` inside a block (a camera, a texture...) take the right branch when their condition is known while converting (numbers, and `#declare`s of numbers and strings); otherwise the first branch.
- `torus_knot` isn't in POV-Ray itself, so it isn't converted. A few patterns (`average`, `object`, `function`...) use a similar one, with a comment. Macros it can't follow give a missing value, with a comment.

![A converted POV-Ray file](docs/images/example_tower.png)

### Writing RayScript yourself

| POV-Ray | RayScript |
|---|---|
| `sphere { <0,1,0>, 1 }` | `sphere((0, 1, 0), 1)` |
| `box { <-1,0,-1>, <1,2,1> }` | `box((-1, 0, -1), (1, 2, 1))` |
| `cylinder { <0,0,0>, <0,2,0>, 0.5 open }` | `cylinder((0, 0, 0), (0, 2, 0), 0.5, open=True)` |
| `plane { y, 0 }` | `plane((0, 1, 0), 0)` or `plane(y, 0)` |
| `difference { A B }` | `difference(A, B)` |
| `object { Thing translate <1,0,0> }` | `thing.translate((1, 0, 0))` |
| `#declare Thing = ...;` | `thing = ...` |
| `#local`, `#macro M(a) ... #end` | `def m(a): return ...` |
| `#while (I < 10) ... #end` | `for i in range(10):` |
| `#include "parts.inc"` | `include("parts.py")` |
| `#declare R = seed(42); rand(R)` | `r = seed(42)` then `rand(r)` |
| `texture { pigment { color rgb <1,0,0> } }` | `material=texture((1, 0, 0))` |
| `pigment { checker color White color Black }` | `checker(White, Black)` |
| `pigment { marble turbulence 0.8 color_map { [0 White] [1 Gray30] } scale 0.5 }` | `marble([(0, White), (1, Gray30)], turbulence=0.8, scale=0.5)` |
| `normal { bumps 0.4 scale 0.1 }` | `normal=bumps(0.4, scale=0.1)` |
| `finish { phong 1 reflection 0.2 }` | `finish=finish(phong=1, reflection=0.2)` |
| `pigment { color rgbf <1,1,1,0.9> }` | `texture(White, filter=0.9)` |
| `interior { ior 1.5 fade_distance 1 fade_color Green }` | `interior=interior(ior=1.5, fade_distance=1, fade_color=Green)` |
| `media { emission <1,0.5,0> density { bozo } }` | `media(emission=(1, 0.5, 0), density=bozo())` |
| `#include "colors.inc"`, `"textures.inc"` | Nothing to include: `Red`, `Gold_Metal`, `Jade` and the rest are always there |
| `light_source { <4,6,-5> color White }` | `light((4, 6, -5), power=…)`, or `falloff="none"` for POV-Ray-like brightness |
| `camera { location <0,2,-5> look_at <0,1,0> angle 50 }` | `camera(location=(0, 2, -5), look_at=(0, 1, 0), angle=50)` |
| `camera { fisheye angle 180 ... }` | `camera(..., type="fisheye", angle=180)` |
| `sky_sphere { pigment { gradient y color_map {...} } }` | `sky_sphere([(0, colour), (1, colour)])` |
| `fog { distance 20 color ... }` | `fog(20, color=...)` |
| `no_shadow`, `no_image`, `no_reflection` | `no_shadow=True`, `no_image=True`, `no_reflection=True` |
| `lathe { linear_spline 4, <0,0>, <1,0>, <1,1>, <0,1> }` | `lathe([(0, 0), (1, 0), (1, 1), (0, 1)])` |
| `prism { 0, 1, 4, <0,0>, <1,0>, <0,1>, <0,0> }` | `prism(0, 1, [(0, 0), (1, 0), (0, 1), (0, 0)])` |
| `text { ttf "font.ttf" "Hi" 0.2, 0 }` | `text("Hi", thickness=0.2, font="font.ttf")` |
| `#for (I, 0, 10, 2)` | `for i in frange(0, 10, 2):` |
| `#default { finish { ambient 0.1 } }` | `default(finish=finish(ambient=0.1))` |
| `+W1920 +H1080` | `render(1920, 1080)` |

Differences to keep in mind:

- **Lights fade with distance** by default, as in reality. Use `falloff="none"` (or `settings(falloff="none")` for all lights) for POV-Ray's behaviour.
- **Round shapes are meshes**, smooth but not mathematically exact. `segments=` (or `settings(segments=...)`) sets how fine they are.
- **There is no `radiosity` or `photons`**: Cycles lights everything with global illumination on its own.
- **The default material is light gray**, not POV-Ray's black.
- **The ready-made textures** have POV-Ray's names and look like them, but they are RayScript's own versions for Cycles.
- **Lights are invisible**, as in POV-Ray: you see what they light, not the lamp itself. For a visible lamp, put an `emissive` shape where the light is.

## 8. Writing scenes with AI

RayScript is made for AI: scenes are short, plain Python, and an AI writes them correctly much more easily than Blender's own Python.

1. Give the AI [LANGUAGE.md](LANGUAGE.md) (paste it in or attach it). It describes the whole language.
2. Describe what you want: the objects, materials, light and mood, and how you want it framed.
3. Ask for one complete scene file. Paste it into your scene file and save.

Good to ask for:
- "Use loops and functions instead of repeating shapes."
- "Put the camera and render() at the top."
- "Use seed() and rand() for randomness, so it looks the same every time."

If the build fails, give the AI the error line from the panel; it says which line and what is wrong.

## 9. Troubleshooting

| Problem | What to do |
|---|---|
| The RayScript tab isn't there | Press N over the 3D Viewport, not another editor. Check the extension is on in **Preferences › Get Extensions** |
| Nothing happens when I save | Turn on **Build on Save**, and check the panel's scene file is the file you are editing |
| `NameError: name 'xyz' is not defined` | A misspelt function or a variable used before it is set |
| `SyntaxError` | Often a missing `)` or `,` on that line or the one before it |
| A shape doesn't appear | It is probably assigned to a name (`ball = sphere(...)`): that only declares it. Put it on its own line, or use it in CSG |
| A CSG cut looks wrong | The cutting shapes must overlap the first shape. Models with holes in their surface cut badly |
| The render is too dark | Raise `power`, or try `falloff="none"` for lights far away. Without a background the world is black |
| The render is noisy | More samples in `render()`, or keep `denoise=True` (the default in Blender) |
| The camera jumps back after I move it | Use **Copy Camera** and paste the line into the scene |
| Live preview is slow | Turn **Live Preview** off for big scenes and save to build |
