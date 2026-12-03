# Release Notes

## 0.3.1

The manual, and more example scenes.

- **MANUAL.md**: getting started, the workflow, Blender in five minutes, a tutorial in six steps, a tour of the language with pictures, the examples, a guide for POV-Ray users, writing scenes with AI and troubleshooting.
- **Manual** button in the panel.
- **New examples**: abstract.py, die.py, daylight.py, depth_of_field.py and panorama.py.
- **Fix**: the fisheye camera's circle is now round whatever the image size.

## 0.3.0

Rendering from the scene file, all of POV-Ray's camera types, depth of field, skies, fog and POV-Ray-style lights.

### Rendering
- **render()** in the scene file: size, samples, denoising, transparent background and the output file.
- **Render** in the panel renders and saves the image: to the scene's output, or next to the scene file.
- Cycles on the GPU without setting anything up: RayScript switches on the first GPU it finds if none is.

### Camera
- **Types**: perspective, orthographic, fisheye, spherical (360°) and panoramic.
- **Depth of field** with aperture and focal_point, as in POV-Ray.
- **Copy Camera** copies the camera's current position as a camera() line to paste into the scene file.

### Lights
- **falloff**: quadratic (as in reality), linear or none (as POV-Ray's lights), per light or for all lights with settings().
- **shadowless** lights.
- POV-Ray's **no_shadow**, **no_image** and **no_reflection** on every shape and CSG.

### Background
- **sky_sphere()**: gradient skies, as POV-Ray's sky_sphere.
- **sky()**: a real daylight sky with the sun where you want it.
- **fog()**: things fade into the fog with distance, as in POV-Ray.

### Next
- POV-Ray's textures: patterns, color_map, normal, finish, interior and media, and the colours and textures of colors.inc and textures.inc (0.4.0).

## 0.2.0

Write and see the scene side by side: building on save, a live preview while typing, a RayScript workspace and models from files and from the .blend file.

### Building
- **Build on Save**: the scene is rebuilt when the scene file, or a file it includes, is saved, from Blender or from any other editor.
- **Live Preview**: while you type in Blender's Text Editor, a quick preview is built each time you pause. Saving builds at full quality.
- Choosing a scene file builds it right away.

### Workspace and Text Editor
- **Open Workspace** makes a **RayScript** workspace with the scene file in the Text Editor next to the rendered camera view.
- **Cmd+S** / **Ctrl+S** in the Text Editor saves the scene file and builds.
- **Ctrl+Space** completes RayScript's functions and the names in the file, with their arguments.
- The Text Editor's footer shows the last build or the error, and building or saving selects the line with the error.

### Language
- **mesh()**: models from glTF, OBJ, PLY and STL files, with their materials.
- **blender_object()**: objects modelled in the .blend file, with their modifiers.
- Both work like shapes: transformations, materials and CSG.
- Paths in include, environment and mesh are relative to the file they are written in.

## 0.1.0

The first version: scenes written as POV-Ray-style Python, built in Blender with a button.

### Language
- **Shapes**: sphere, box, cylinder, cone, torus and plane (infinite, as in POV-Ray), in POV-Ray's coordinates and with angles in degrees.
- **CSG**: union, merge, difference and intersection, nested as deep as you like. A cut surface takes the cutter's material, as in POV-Ray.
- **Transformations**: scale, rotate and translate as keyword arguments, or as methods applied in the order written.
- **Declarations**: a shape on its own line is in the scene; a shape assigned to a name is only declared and can be used again, as with POV-Ray's `#declare`.
- **Materials**: matte, plastic, metal (ten named metals or any colour), glass, emissive and a general material; colours as numbers or hex strings; the checker pattern.
- **Camera, lights and background**: a camera with look_at and field of view; point lights, spotlights, area lights and sun; a background colour or an HDRI.
- **Other**: include, seed and rand as in POV-Ray, vectors with x, y and z, and Python's maths without importing.
- **LANGUAGE.md** describes it all, for you and for an AI.

### Blender
- **Panel** in the 3D Viewport's sidebar: pick the scene file, **Build Scene**, and clear. Errors show the file, line and message, and leave the scene as it was.
- Everything built goes into the **RayScript** collection and is replaced by the next build.
