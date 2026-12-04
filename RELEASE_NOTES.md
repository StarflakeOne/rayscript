# Release Notes

## 0.9.0

Motion blur, keyframes when converting, a test suite, and most of what the POV-Ray converter still lacked.

### Animation
- **render(motion_blur=...)**: moving shapes, lights and the camera blur while the shutter is open, given in frames.
- **Convert to Blender** turns an animation into keyframes: the copies move, turn and change size as the shapes did, and the camera and lights keep their changes.
- Shapes keep their objects from frame to frame, also the camera and lights.

### POV-Ray files
- **pigment_map**, **normal_map** and **texture_map**: pigments, normals and whole textures blended by a pattern, also declared maps.
- **Patterns** that were replaced by others before: hexagon, cells, facets, mandel, quilted, slope, spiral1, spiral2, tiling (pavement as tiling), boxed, planar and aoi.
- **#if**, **#elseif**, **#ifdef** and **#ifndef** inside blocks take the branch their condition picks, when it is known while converting.
- **clipped_by**, as an intersection (the cut is closed, where POV-Ray leaves it open).
- **warp { repeat }**, with offset and flip.
- **lemon** and **ovus**.
- **Ground fog** (fog_type 2), also over the sky at the horizon; **rainbow**; declared **sky_sphere**, **fog** and **rainbow**.
- **dispersion**: glass splits light into colours.
- **photons**: noted as approximated; see-through shapes already let light into their shadows.
- Highlights as bright and as wide as POV-Ray's: phong, specular and roughness, which were too dim and too wide before.
- What is converted only nearly so gets an "# Approximated" comment.

### Language
- **texture_map()**, and **pigment_map** and **normal_map** on patterns.
- **hexagon()**, **cells()**, **facets()**, **mandel()**, **quilted()**, **slope()**, **spiral1()**, **spiral2()**, **tiling()**, **boxed()**, **planar()** and **aoi()**.
- **repeat**, **repeat_offset** and **repeat_flip** on patterns.
- **lemon()** and **ovus()**.
- **fog(ground=..., altitude=...)** for ground fog, and **rainbow()**.
- **interior(dispersion=...)**.
- Highlights from finish(phong=...) are brighter and narrower, as POV-Ray's, and every surface has highlights again in converted scenes.
- Spheres share one mesh, also when their centres and sizes differ.

### Tests
- **tests/run_tests.py** builds every example and documentation scene, converts POV-Ray files and checks the converter's output, POV-Ray's random numbers, motion blur and keyframes.

### Examples
- **carousel.py**: an animation with motion blur.
- **pov/terrace.pov**: eggs, lemons, blended textures and pigments, dispersion, ground fog and a rainbow.

### Next
- 1.0.0: a gallery of examples, and a last pass over the panel, the manual and the error messages.

## 0.8.0

Speed, Convert to Blender, and Remove from File and Uninstall.

### Speed
- **Shared meshes**: a shape made once and placed many times shares one mesh with all its copies, so thousands of copies build in a moment.
- **Rebuilding only what changed**: a rebuild reuses the meshes, materials and objects of every shape that hasn't changed, also shapes made from functions. Editing one shape in a big scene builds only that shape again, and animations build each frame much faster.
- Removing a build with many objects is much faster.

### Convert to Blender
- **Convert to Blender** in the panel copies the built scene into a collection of ordinary Blender objects, materials, camera, lights and world, to edit by hand. RayScript never rebuilds them.
- **Apply CSG** makes each cut shape one mesh, or keeps the cuts as Boolean modifiers with the cutting shapes visible to move.
- **Remesh Function Shapes** rebuilds isosurfaces, blobs and the like with quads.

### Preferences
- **Remove from File** takes everything RayScript made out of the open file: its builds, their materials, its workspace and its settings. Converted scenes stay.
- **Uninstall** removes RayScript from Blender, from its own preferences.

### Examples
- **forest.py**: an island with hundreds of trees made from three shared shapes.

### Next
- 1.0.0: a gallery of examples, and a last pass over the panel, the manual and the error messages.

## 0.7.0

Animation, POV-Ray's include files, and converted scenes much closer to POV-Ray.

### Animation
- **animation()**: frames, fps, clock range and cyclic loops, as POV-Ray's animation options.
- **clock**, **frame_number**, **clock_delta** and the other animation names, as in POV-Ray. The scene file runs again for every frame.
- **spline()**: linear, quadratic, cubic and natural paths through timed points, as POV-Ray's spline.
- Playing the timeline previews each frame; **Render** renders every frame, as numbered images or as an .mp4, .mov or .mkv video.

### POV-Ray files
- **Built-in include files**: rand.inc, math.inc, transforms.inc, strings.inc, consts.inc, arrays.inc and functions.inc.
- **POV-Ray's texture libraries** (metals.inc, golds.inc, woods.inc, stones.inc, glass.inc and the rest) are converted from POV-Ray's own include folder: found where POV-Ray is installed, or chosen in RayScript's new preferences.
- **Animation**: a .ini file beside the .pov gives the frames, clock and image size; clock and spline { } are converted.
- **transform { }**, **matrix**, declared transforms, **warp { turbulence }**, layered textures, declared colour maps, interiors and finishes with changes, and see-through rgbf and rgbt colours.
- Closer to POV-Ray's look: its random numbers, its camera framing, its gamma and lighting rules, glass that bends light only with an ior, reflections added on top, its highlight sizes, brilliance, metallic highlights and granite.
- Macros and blocks the converter can't follow no longer stop the conversion.

### Language
- **transform()** and **matrix()**, and .transform() on shapes.
- **texture()**, **finish()** and **interior()** take a declared one to change; textures can be moved and layered.
- Colour maps with filter and transmit, and **pov_color()**.
- **camera(vertical_angle=...)**, **render(look="raw", indirect=False)** and **image_width** and **image_height**.
- default(finish=...) now fills in what a finish leaves out, as POV-Ray's #default.
- **seed()** and **rand()** give POV-Ray's own numbers. Scenes that use them come out differently than before.
- Glass lets light through into its shadows, and reflection is added on top of the surface, as in POV-Ray.

### Examples
- **orrery.py**: an animation with splines.
- **pov/pendulum.pov** with pendulum.ini: a POV-Ray animation.
- **pov/library.pov**: POV-Ray's texture libraries.
- The manual has a POV-Ray comparison and an animation section.

### Next
- Speed: instancing and rebuilding only what changed, Convert to Blender, and Uninstall and Remove from File in the preferences (0.8.0).

## 0.6.1

More POV-Ray files convert and build.

### POV-Ray files
- A name from an include file RayScript doesn't have no longer stops the build: maths with it gives a missing value, and what is made from it is left out. A texture made from one gives the default look.
- Names declared in a scene's own include files are no longer taken as missing.
- **#include** with a file name worked out from #declares, such as concat(Name, ".inc").
- Colours take a whole expression, as in rgb <0.9, 0.9, 0.9> * 1.9 or srgb 1 - Color.
- A color_map with filter or transmit makes the pattern see-through.
- reflection { min, max fresnel } keeps the minimum; Cycles' surfaces already reflect more at grazing angles.

### Language
- Vectors do maths as in POV-Ray: a number counts as that number on every axis, and * and / work axis by axis. vdot gives the dot product.

### Next
- Animation, POV-Ray's standard include files (rand.inc, math.inc, transforms.inc, metals.inc, woods.inc...) and warp (0.7.0).

## 0.6.0

Shapes from functions, and every example and manual picture checked and redone.

### Shapes
- **isosurface**: the surface of any function you write, inside a box or sphere, with a threshold.
- **blob**: spheres and cylinders that melt together, with negative strength to pull in.
- **julia_fractal**: a 3D slice of a quaternion Julia set.
- **poly**: polynomial surfaces of order 2 to 4 with POV-Ray's coefficients.
- **parametric**: a surface from three functions of u and v.
- **bicubic_patch**: a curved patch from 16 control points.
- Each takes **resolution**; the live preview builds them at half.

### Language
- POV-Ray's **f_sphere**, **f_torus**, **f_rounded_box** and **f_noise3d** for isosurfaces.
- Maths functions work on whole grids at once, so isosurfaces build fast.

### POV-Ray files
- The converter handles **isosurface**, **parametric**, **function { }**, **blob**, **julia_fractal**, **poly**, **cubic**, **quartic**, **quadric** and **bicubic_patch**.

### Examples and manual
- Every example and manual scene checked: nothing cut off by the frame, and no shapes running into each other unless meant to. Cameras and positions adjusted, and all pictures rendered again.
- New examples: **math_sculptures.py**, **lava_lamp.py** and **pov/functions.pov**.
- New manual picture of the shapes from functions.

### Next
- Animation: clock, frame number, splines for paths and rendering animations (0.7.0).

## 0.5.0

The POV-Ray converter, and POV-Ray's other shapes.

### POV-Ray files
- **Converter**: choose a .pov file in the panel; RayScript converts it (and the .inc files it includes) to readable RayScript beside it and builds it. Saving the .pov converts it again.
- #declare, #local, #macro, #while, #for, #if, #ifdef, #switch, arrays and POV-Ray's expressions and functions.
- Objects, CSG, transformations, textures, pigments, normals, finish, interior, media, cameras, all kinds of lights, background, sky_sphere, fog and #default.
- POV-Ray's look: lights without falloff, its default finish and plain colours.
- What isn't supported yet becomes a comment on its line; names from include files RayScript doesn't have are left out, and the rest of the scene still builds.

### Shapes
- **lathe**, **sor**, **prism** (with holes and conic sweep), **sphere_sweep**, **superellipsoid**, **height_field** (from an image or a function), **text** (any font), **disc**, **polygon**, **triangle** and **mesh2**.
- POV-Ray's splines: linear, quadratic, cubic, bezier and b_spline.
- **shapes.inc**: Cube, Sphere, Disk, Cylinder, Cone, Paraboloid, Hyperboloid and Plane along each axis.

### Language
- POV-Ray's functions: frange, vrotate, vaxis_rotate, vlength, vnormalize, vdot, vcross, select, mod and ln.
- A single number where a vector goes means that number on every axis, as in POV-Ray.
- **spherical** and **cylindrical** patterns.
- **default(finish=...)**, as POV-Ray's #default.
- background() and sky_sphere() take lighting=False: seen but not lighting the scene, as in POV-Ray.
- render() takes look: agx, filmic or standard.
- Light colours brighter than 1 make the light stronger, as in POV-Ray.

### Examples
- vases.py, lettering.py, knot.py, landscape.py and pov/tower.pov.

### Next
- isosurface, parametric, blob, julia_fractal, poly and bicubic_patch (0.6.0).

## 0.4.0

POV-Ray's textures: pigments with patterns, normals, finish, interior and media, plus POV-Ray's colour and texture names.

### Textures
- **texture()** with POV-Ray's pigment, normal, finish and interior, and filter and transmit for transparency.
- **18 patterns**: agate, bozo/spotted, brick, bumps, checker, crackle, dents, gradient, granite, image_map, leopard, marble, onion, radial, ripples, waves, wood and wrinkles, each with color_map, turbulence and its own scale, rotate and translate.
- **Normals**: any pattern as bumps, with amount.
- **finish()**: ambient, diffuse, phong, specular, roughness, reflection, metallic, coat, irid (soap-bubble colours), subsurface and sheen.
- **interior()**: ior, and fade_distance and fade_color for glass that is tinted where it is thick.
- **media()**: absorption, scattering and emission inside shapes, with a pattern as density: smoke, fog and fire.

### Names from POV-Ray
- **All of colors.inc's colours** by name: Red, White, Gray50, MidnightBlue and the rest, with the same values.
- **30 ready-made textures** with the names of textures.inc: Gold_Metal, Chrome_Metal, Glass3, Ruby_Glass, Water, Jade, White_Marble, Cherry_Wood, Sapphire_Agate and more.

### Other
- Lights are invisible to the camera, also through glass, as in POV-Ray.
- glass() takes fade_distance and fade_color, and every preset takes normal=.
- **New examples**: still_life.py, lantern.py and textures_gallery.py.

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
