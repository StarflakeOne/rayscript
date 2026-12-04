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
- **Animation:** `animation()` and `clock`, as in POV-Ray; the scene is built again for every frame.
- **POV-Ray files:** choose a `.pov` file in the panel and RayScript converts and builds it, with POV-Ray's include files and animation `.ini`.
- **The manual:** [MANUAL.md](MANUAL.md): getting started, the workflow, a tutorial, examples and a guide for POV-Ray users.
- **The language:** see [LANGUAGE.md](LANGUAGE.md). Give it to an AI along with your request.

## Installing

In Blender: **Edit › Preferences › Get Extensions**, the menu at the top right, **Install from Disk...**, and pick `RayScript-<version>.zip`.

## The panel

RayScript's panel is in the 3D Viewport's sidebar (**N**), on the **RayScript** tab.

- **Scene file**: the Python file to build, or a POV-Ray `.pov` file to convert and build. Choosing one builds it.
- **Build Scene** runs the file and builds the scene. Everything RayScript makes goes into the **RayScript** collection; the shapes that cut others are in **RayScript Cutters** inside it, hidden. Each build replaces the last.
- The trash button removes everything the last build made.
- **Render** renders the image and saves it: to `output` from the scene file's `render()`, or next to the scene file with the same name and `.png`. A scene with `animation()` renders every frame.
- **Copy Camera** copies the camera's current position as a `camera()` line for the scene file. Place the camera with **Lock Camera to View** (sidebar › **View**) and paste the line into the scene, or the next build will move it back.
- **Convert to Blender** copies the built scene into a collection of ordinary Blender objects to edit by hand, which RayScript no longer rebuilds. It can apply the CSG cuts (or keep them as modifiers with the cutting shapes to move) and remesh shapes from functions with quads.
- **Manual** opens the manual in the web browser.
- **Open Workspace** opens the **RayScript** workspace (made the first time): the scene file in the Text Editor on the left and the rendered camera view on the right.
- **Build on Save**: rebuild when the scene file, or a file it includes, is saved, from Blender or from any other editor.
- **Live Preview**: while you type in Blender's Text Editor, rebuild a quick preview each time you pause. Round shapes get half the segments and CSG uses Blender's faster Manifold solver where it can. Saving builds at full quality.
- Below: how many objects were built and how long it took, or the error (file, line and message). A file with an error leaves the scene as it was.

RayScript's preferences (Edit › Preferences › Add-ons › RayScript) have the POV-Ray include folder, **Remove from File** (takes everything RayScript made out of the open file; scenes converted to Blender stay) and **Uninstall**.

## In the Text Editor

For RayScript's scene files (the scene file and the files it includes):

- **Cmd+S** (Ctrl+S on Windows and Linux) saves the file and builds the scene, instead of saving the .blend file.
- **Ctrl+Space** completes RayScript's functions and the names used in the file. With several choices, a menu shows them with their arguments.
- The footer shows the last build, or the error.
- An error from building or saving selects its line. Errors in the live preview don't move the cursor.

## How the scene maps to Blender

- **Coordinates**: POV-Ray's (y up, z into the screen) are turned into Blender's (z up), so the picture is the same as in POV-Ray.
- **Shapes** become meshes; models are imported once and reused until their file changes. Equal shapes share one mesh, and a rebuild reuses the meshes, materials and objects of shapes that haven't changed, so only what changed is built again. Round shapes have 64 segments unless the scene says otherwise; POV-Ray's infinite plane is a 20 km square block. Shapes from functions (isosurface, blob and the like) are sampled on a grid, 64 cells along the longest side unless the scene says otherwise.
- **CSG** becomes Boolean modifiers (Exact) on the first shape, with the others as cutters; `union` outside other CSG is a group of separate objects.
- **Materials** become Principled BSDF materials; POV-Ray's patterns become shader nodes, and media become volumes.
- **Camera, lights and background** become Blender's camera, lights and world; fog is a volume in the world.
- **Animation**: the scene file runs again for every frame, and each shape keeps its object from frame to frame; motion blur keyframes what moves between the frames around the one rendered.

## Examples

The `examples` folder has complete scenes, with pictures in the manual: `showcase.py`, `abstract.py`, `die.py`, `daylight.py`, `depth_of_field.py`, `panorama.py`, `still_life.py`, `lantern.py`, `textures_gallery.py`, `vases.py`, `lettering.py`, `knot.py`, `landscape.py`, `math_sculptures.py`, `lava_lamp.py`, `orrery.py`, `forest.py`, `carousel.py`, `pov/tower.pov`, `pov/functions.pov`, `pov/pendulum.pov`, `pov/library.pov` and `pov/terrace.pov`.

## Tests

`tests/run_tests.py` builds every example and documentation scene, converts POV-Ray files and checks the converter and the animation tools. Run it with Blender's Python from the repository folder: `blender --background --factory-startup --python tests/run_tests.py`.
