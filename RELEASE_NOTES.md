# Release Notes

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

### Next
- Rendering with Cycles on the GPU, depth of field, an orthographic camera and POV-Ray-style lights without falloff (0.3.0).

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
