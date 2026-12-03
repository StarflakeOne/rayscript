# RayScript

RayScript is a Blender add-on for writing scenes as code, the way POV-Ray does. A scene is a Python file that reads like POV-Ray (camera, lights, shapes, CSG, materials), and RayScript builds it in Blender to render with Cycles. Since scene files are plain Python, loops, randomness and maths work as POV-Ray's macros do, and an AI can write them for you.

```python
camera(location=(0, 3, -7), look_at=(0, 1, 0))
light(location=(4, 8, -6), power=1500)
plane((0, 1, 0), 0, material=checker((0.9, 0.9, 0.9), (0.2, 0.2, 0.2)))

difference(
    sphere((0, 1, 0), 1),
    cylinder((0, 1, -2), (0, 1, 2), 0.4),
    material=metal("silver"),
)
```

- **Needs:** Blender 5.2 LTS or later.
- **Platforms:** macOS, Windows and Linux.
- **The language:** see [LANGUAGE.md](LANGUAGE.md). Give it to an AI along with your request.

## Installing

In Blender: **Edit › Preferences › Get Extensions**, the menu at the top right, **Install from Disk...**, and pick `RayScript-<version>.zip`.

## The panel

RayScript's panel is in the 3D Viewport's sidebar (**N**), on the **RayScript** tab.

- **Scene file**: the Python file to build.
- **Build Scene** runs the file and builds the scene. Everything RayScript makes goes into the **RayScript** collection; the shapes that cut others are in **RayScript Cutters** inside it, hidden. Each build replaces the last.
- The trash button removes everything the last build made.
- Below the buttons: how many objects were built and how long it took, or the error (file, line and message). A file with an error leaves the scene as it was.

Set the viewport to **Rendered** to see the scene in Cycles.

## How the scene maps to Blender

- **Coordinates**: POV-Ray's (y up, z into the screen) are turned into Blender's (z up), so the picture is the same as in POV-Ray.
- **Shapes** become meshes. Round shapes have 64 segments unless the scene says otherwise; POV-Ray's infinite plane is a 20 km square block.
- **CSG** becomes Boolean modifiers (Exact) on the first shape, with the others as cutters; `union` outside other CSG is a group of separate objects.
- **Materials** become Principled BSDF materials.
- **Camera, lights and background** become Blender's camera, lights and world.

## Example

`examples/showcase.py` shows shapes, CSG, materials, a loop and randomness.
