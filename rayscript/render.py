"""Cycles on the GPU, and the Render and Copy Camera actions."""

import math

import bpy

from . import geometry

# GPU back-ends in order of preference; only those built into Blender can be chosen.
GPU_TYPES = ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI')


def _cycles_preferences():
    addon = bpy.context.preferences.addons.get("cycles")
    return addon.preferences if addon else None


def _enable_gpu(prefs):
    """Pick the first GPU back-end that has devices and switch them on."""
    for kind in GPU_TYPES:
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue  # not available in this Blender
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for device in gpus:
                device.use = True
            return True
    prefs.compute_device_type = 'NONE'
    return False


def use_gpu(scene):
    """Render with Cycles, on the GPU when there is one."""
    scene.render.engine = 'CYCLES'
    prefs = _cycles_preferences()
    has_gpu = bool(prefs) and (prefs.has_active_device() or _enable_gpu(prefs))
    scene.cycles.device = 'GPU' if has_gpu else 'CPU'


# ---------------------------------------------------------------------------
# Copy Camera
# ---------------------------------------------------------------------------

def _num(value):
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _vec(v):
    return f"({_num(v[0])}, {_num(v[1])}, {_num(v[2])})"


def camera_line(cam_obj, look_distance):
    """A camera() line in POV-Ray coordinates for where the camera is now."""
    data = cam_obj.data
    m = cam_obj.matrix_world
    location = m.translation
    forward = -m.col[2].xyz.normalized()
    up = m.col[1].xyz.normalized()
    look_at = location + forward * look_distance

    args = [f"location={_vec(geometry.to_pov(location))}",
            f"look_at={_vec(geometry.to_pov(look_at))}"]
    if data.type == 'ORTHO':
        args += ['type="orthographic"', f"width={_num(data.ortho_scale)}"]
    elif data.type == 'PANO':
        kind = {'FISHEYE_EQUIDISTANT': "fisheye", 'FISHEYE_EQUISOLID': "fisheye",
                'EQUIRECTANGULAR': "spherical",
                'CENTRAL_CYLINDRICAL': "panoramic"}.get(data.panorama_type, "spherical")
        args.append(f'type="{kind}"')
        if kind == "fisheye":
            args.append(f"angle={_num(math.degrees(data.fisheye_fov))}")
        elif kind == "panoramic":
            args.append(f"angle={_num(math.degrees(data.longitude_max - data.longitude_min))}")
    else:
        args.append(f"angle={_num(math.degrees(data.angle_x))}")

    right = m.col[0].xyz
    if abs(right.z) > 1e-3:  # the camera is rolled: keep its up direction
        args.append(f"sky={_vec(geometry.to_pov(up))}")
    if data.dof.use_dof:
        aperture = (data.lens / 1000.0) / max(data.dof.aperture_fstop, 1e-6)
        focus = location + forward * data.dof.focus_distance
        args += [f"aperture={_num(aperture)}",
                 f"focal_point={_vec(geometry.to_pov(focus))}"]
    return f"camera({', '.join(args)})"
