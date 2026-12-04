"""Where POV-Ray's include files are, and where their conversions go.

RayScript has rand.inc, math.inc, transforms.inc, strings.inc, consts.inc,
arrays.inc, functions.inc, colors.inc, shapes.inc and textures.inc built in.
POV-Ray's texture libraries (metals.inc, woods.inc, stones.inc, glass.inc...)
come from an installed POV-Ray: the folder in RayScript's preferences, or
one found in the usual places.
"""

import glob
import os
import tempfile

import bpy

# Usual places of POV-Ray's include folder, newest version first after sorting.
_PATTERNS = (
    "/opt/homebrew/share/povray-*/include",
    "/usr/local/share/povray-*/include",
    "/usr/share/povray-*/include",
    "/Applications/POV-Ray*/include",
    "/Applications/POV-Ray*/*/include",
    "~/Library/Application Support/POV-Ray/*/include",
    "~/.povray/*/include",
    "~/Documents/POV-Ray/v*/include",
    "C:/Program Files/POV-Ray/v*/include",
    "C:/Program Files (x86)/POV-Ray/v*/include",
)


def _preferences():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def found_folders():
    """POV-Ray include folders found in the usual places, newest first."""
    out = []
    for pattern in _PATTERNS:
        for path in sorted(glob.glob(os.path.expanduser(pattern)), reverse=True):
            if os.path.isfile(os.path.join(path, "metals.inc")) and path not in out:
                out.append(path)
    return out


def include_folders():
    """The folders POV-Ray's #include looks in after the scene's own folder."""
    prefs = _preferences()
    chosen = bpy.path.abspath(prefs.pov_include_folder) if prefs and prefs.pov_include_folder else ""
    if chosen and os.path.isdir(chosen):
        return [chosen]
    found = found_folders()
    return found[:1]


def cache_folder():
    """Where conversions of POV-Ray's include files are kept."""
    try:
        return bpy.utils.extension_path_user(__package__, path="pov_include", create=True)
    except (ValueError, AttributeError):
        path = os.path.join(tempfile.gettempdir(), "rayscript_pov_include")
        os.makedirs(path, exist_ok=True)
        return path
