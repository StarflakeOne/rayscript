"""RayScript: POV-Ray-style scenes written in Python, built and rendered in Blender."""

from . import ui


def register():
    ui.register()


def unregister():
    ui.unregister()
