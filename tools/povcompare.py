"""Render .pov files with POV-Ray and with RayScript, side by side.

Run with Blender's Python (bpy as a module, or blender --background --python):

    python tools/povcompare.py --povray /path/to/povray --size 480x270 scene.pov ...

Each scene.pov gives scene_compare.png beside it: POV-Ray on the left,
RayScript (Cycles) on the right. It is how the converter is checked against
POV-Ray before each release.
"""

import argparse
import os
import subprocess
import sys

import bpy
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rayscript  # noqa: E402
from rayscript import builder, live  # noqa: E402


def render_povray(povray, pov, out, width, height, library):
    args = [povray, f"+I{os.path.basename(pov)}", f"+O{out}", f"+W{width}", f"+H{height}",
            "+A0.3", "-D", "-V"]
    args += [f"+L{lib}" for lib in library]
    subprocess.run(args, cwd=os.path.dirname(pov), stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=False)
    return os.path.isfile(out)


def render_rayscript(pov, out, width, height, samples):
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    scene.rayscript.file = pov
    error = live.run_build(scene)
    if error:
        print(f"{os.path.basename(pov)}: {error}")
        return False
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    if builder.is_animated(scene):
        scene.frame_set(scene.frame_start)
    r.filepath = out
    r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    return os.path.isfile(out)


def side_by_side(left, right, out):
    a = Image.open(left).convert("RGB") if left else None
    b = Image.open(right).convert("RGB") if right else None
    w, h = (a or b).size
    sheet = Image.new("RGB", (w * 2 + 10, h + 24), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (img, label) in enumerate(((a, "POV-Ray"), (b, "RayScript"))):
        if img:
            sheet.paste(img.resize((w, h)), (i * (w + 10), 24))
        draw.text((i * (w + 10) + 4, 5), label, fill="black")
    sheet.save(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--povray", default="povray")
    parser.add_argument("--size", default="480x270")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--library", action="append", default=[])
    parser.add_argument("files", nargs="+")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opts = parser.parse_args(argv)
    width, height = (int(v) for v in opts.size.split("x"))
    rayscript.register()
    for pov in opts.files:
        pov = os.path.abspath(pov)
        stem = os.path.splitext(pov)[0]
        left = stem + "_povray.png"
        right = stem + "_rayscript.png"
        ok_left = render_povray(opts.povray, pov, left, width, height, opts.library)
        ok_right = render_rayscript(pov, right, width, height, opts.samples)
        side_by_side(left if ok_left else None, right if ok_right else None,
                     stem + "_compare.png")
        print(f"{os.path.basename(pov)}: POV-Ray {'ok' if ok_left else 'failed'}, "
              f"RayScript {'ok' if ok_right else 'failed'}")


if __name__ == "__main__":
    main()
