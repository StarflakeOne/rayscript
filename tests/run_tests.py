"""RayScript's tests.

Run them with Blender's Python, from the repository folder:

    blender --background --factory-startup --python tests/run_tests.py

or, with the bpy module installed (pip install bpy):

    python tests/run_tests.py

They build every example and documentation scene, convert POV-Ray files, and
check the parts that must give exact results: POV-Ray's random numbers,
splines, the converter's output and the keyframes of converted animations.
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

import rayscript  # noqa: E402
from rayscript import builder, convert, language, live, povconvert  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")
SCENES = os.path.join(ROOT, "docs", "scenes")
POV_TESTS = os.path.join(ROOT, "tests", "pov")


def setUpModule():
    rayscript.register()


def tearDownModule():
    rayscript.unregister()


def _empty_file():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _build(path):
    scene = bpy.context.scene
    scene.rayscript.file = path
    error = live.run_build(scene)
    return error, scene


def _write(text, suffix=".py"):
    handle, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(handle, "w") as f:
        f.write(text)
    return path


def _convert(text):
    return povconvert.Converter(text, "test.pov").convert()


def _convert_test(name):
    with open(os.path.join(POV_TESTS, name)) as f:
        return _convert(f.read())


class Scenes(unittest.TestCase):
    """Every example and documentation scene builds."""

    def test_examples_and_docs(self):
        files = [os.path.join(d, f) for d in (EXAMPLES, SCENES)
                 for f in sorted(os.listdir(d)) if f.endswith(".py")]
        files += [os.path.join(d, f) for d in (os.path.join(EXAMPLES, "pov"), POV_TESTS)
                  for f in sorted(os.listdir(d)) if f.endswith(".pov")]
        self.assertTrue(files)
        for path in files:
            with self.subTest(scene=os.path.relpath(path, ROOT)):
                _empty_file()
                error, scene = _build(path)
                self.assertFalse(error, error)
                coll = bpy.data.collections.get(builder.COLLECTION_NAME)
                self.assertTrue(coll and coll.all_objects, "nothing was built")


class Language(unittest.TestCase):

    def test_random_numbers_as_povray(self):
        # POV-Ray 3.8: seed(42), then rand() three times
        r = language.seed(42)
        self.assertEqual([round(r.random(), 8) for _ in range(3)],
                         [0.72358291, 0.32997926, 0.75576167])

    def test_linear_spline(self):
        s = language.spline([(0, (0, 0, 0)), (1, (2, 4, 6))])
        self.assertEqual(tuple(s(0.5)), (1.0, 2.0, 3.0))

    def test_highlight_level(self):
        from rayscript import materials
        # A phong 1 highlight of size 40 (Blinn exponent 160).
        self.assertAlmostEqual(materials.pov_highlight_level(1, 160), 100 * 3.14159265 / 162,
                               places=4)
        self.assertEqual(materials.pov_highlight_level(10, 0), 2.0)  # kept below 2

    def test_texture_map_needs_a_pattern(self):
        from rayscript import materials
        with self.assertRaises(ValueError):
            materials.texture_map((1, 0, 0), [(0, materials.texture())])

    def test_ovus_and_lemon(self):
        egg = language.ovus(1, 0.6)
        self.assertEqual(egg.kind, "lathe")
        points = egg.params["points"]
        self.assertAlmostEqual(min(p[1] for p in points), -1.0, places=4)
        self.assertAlmostEqual(max(p[1] for p in points), 1.6, places=4)
        with self.assertRaises(ValueError):
            language.lemon((0, 0, 0), 0.3, (0, 2, 0), 0.2, 0.5)  # too small to reach


class Converter(unittest.TestCase):

    def test_if_in_blocks_takes_the_right_branch(self):
        out = _convert_test("ifs.pov")
        self.assertIn("texture(vec(0, 1, 0), finish=finish(phong=0.5))", out)
        self.assertIn(".translate(x).translate(y)", out)

    def test_blend_maps(self):
        out = _convert_test("maps.pov")
        self.assertIn("pigment_map=[(0, Red), (0.5, checker(White, Black)", out)
        self.assertIn("texture_map(gradient(x), [(0.3, texture(Gold", out)
        self.assertIn("normal_map=[(0, bumps(1)", out)
        self.assertIn("hexagon(Gray60, Gray40, Gray80)", out)
        self.assertIn("tiling(2,", out)
        self.assertIn("facets(0.5, size=0.1)", out)

    def test_shapes_clips_and_warps(self):
        out = _convert_test("shapes.pov")
        self.assertIn("ovus(1, 0.6", out)
        self.assertIn("lemon(vec(0, 0, 0), 0.3, vec(0, 2.2, 0), 0.2, 1.4", out)
        self.assertIn("intersection(sphere(", out)
        self.assertIn("repeat=x * 0.5, repeat_flip=x", out)
        self.assertNotIn("Not supported yet", out)

    def test_sky_fog_and_rainbow(self):
        out = _convert_test("sky.pov")
        self.assertIn("Sky = lambda: (sky_sphere(", out)
        self.assertIn("Sky()", out)
        self.assertIn("fog(4, color=vec(0.9, 0.9, 0.95), ground=0.3, altitude=0.6, up=y)", out)
        self.assertIn("rainbow(vec(-0.2, -0.2, 1), angle=42.5, width=5", out)

    def test_dispersion_and_photons(self):
        out = _convert("global_settings { photons { count 1000 } }\n"
                       "sphere { 0, 1 pigment { rgbf 1 } "
                       "interior { ior 1.5 dispersion 1.05 } }")
        self.assertIn("interior(ior=1.5, dispersion=1.05)", out)
        self.assertIn("# Approximated: photons", out)

    def test_specular_uses_roughness(self):
        out = _convert("sphere { 0, 1 finish { specular 0.6 roughness 0.01 } }")
        self.assertIn("specular=pov_highlight_level(0.6, 1 / (0.01))", out)
        self.assertIn("roughness=pov_highlight_roughness(1 / (0.01))", out)


class Animation(unittest.TestCase):

    SCENE = """animation(frames=10)
render(motion_blur=1.0)
camera(location=(0, 2, -7), look_at=(0, 1, 0))
light((-3, 6, -4), power=800)
sphere((-2 + 4 * clock, 1, 0), 0.6)
box((-0.4, -0.4, -0.4), (0.4, 0.4, 0.4)).rotate((0, 0, 360 * clock))
"""

    def test_shapes_keep_their_objects(self):
        _empty_file()
        path = _write(self.SCENE)
        try:
            error, scene = _build(path)
            self.assertFalse(error, error)
            coll = bpy.data.collections[builder.COLLECTION_NAME]
            before = {o.name: o.as_pointer() for o in coll.all_objects}
            builder.build(path, scene, frame=5)
            after = {o.name: o.as_pointer() for o in coll.all_objects}
            self.assertEqual(before, after)
        finally:
            os.remove(path)

    def test_motion_blur_keyframes(self):
        _empty_file()
        path = _write(self.SCENE)
        try:
            error, scene = _build(path)
            self.assertFalse(error, error)
            self.assertTrue(scene.render.use_motion_blur)
            moving = [o.name for o in bpy.data.collections[builder.COLLECTION_NAME].all_objects
                      if o.animation_data]
            self.assertEqual(sorted(moving), ["box", "sphere"])
        finally:
            os.remove(path)

    def test_convert_to_blender_keyframes(self):
        _empty_file()
        path = _write(self.SCENE)
        try:
            error, scene = _build(path)
            self.assertFalse(error, error)
            name = convert.to_blender(bpy.context)
            sphere = next(o for o in bpy.data.collections[name].all_objects
                          if o.name.startswith("sphere"))
            self.assertIsNotNone(sphere.animation_data)
            scene.frame_set(1)
            self.assertAlmostEqual(sphere.location.x, -2.0, places=4)
            scene.frame_set(10)
            self.assertAlmostEqual(sphere.location.x, 2.0, places=4)
        finally:
            os.remove(path)


if __name__ == "__main__":
    argv = [sys.argv[0]] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    result = unittest.main(argv=argv, exit=False, verbosity=2).result
    sys.exit(0 if result.wasSuccessful() else 1)
