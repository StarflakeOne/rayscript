# Release Notes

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

### Next
- Rebuilding when the scene file is saved (0.2.0), then rendering with Cycles on the GPU (0.3.0).
