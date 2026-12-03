"""Sidebar panel, settings and operators."""

import os
import textwrap

import bpy
from bpy.props import PointerProperty, StringProperty

from . import builder


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

class RAYSCRIPT_PG_settings(bpy.types.PropertyGroup):
    file: StringProperty(
        name="Scene File",
        description="Python scene file to build",
        subtype='FILE_PATH',
    )
    status: StringProperty(name="Status", default="")
    error: StringProperty(name="Error", default="")


def scene_path(settings):
    return os.path.abspath(bpy.path.abspath(settings.file)) if settings.file else ""


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class RAYSCRIPT_OT_build(bpy.types.Operator):
    bl_idname = "rayscript.build"
    bl_label = "Build Scene"
    bl_description = "Run the scene file and rebuild the scene"
    bl_options = {'REGISTER'}

    def execute(self, context):
        settings = context.scene.rayscript
        path = scene_path(settings)
        if not path:
            self.report({'ERROR'}, "Choose a scene file first")
            return {'CANCELLED'}
        try:
            count, seconds = builder.build(path, context.scene)
        except builder.SceneError as exc:
            settings.error = str(exc)
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        settings.error = ""
        settings.status = f"{count} objects in {seconds * 1000:.0f} ms"
        return {'FINISHED'}


class RAYSCRIPT_OT_clear(bpy.types.Operator):
    bl_idname = "rayscript.clear"
    bl_label = "Clear Scene"
    bl_description = "Remove everything the last build created"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        builder.clear(context.scene)
        settings = context.scene.rayscript
        settings.status = ""
        settings.error = ""
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------

class RAYSCRIPT_PT_main(bpy.types.Panel):
    bl_idname = "RAYSCRIPT_PT_main"
    bl_label = "RayScript"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "RayScript"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.rayscript

        layout.prop(settings, "file", text="")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator(RAYSCRIPT_OT_build.bl_idname, icon='FILE_REFRESH')
        row.operator(RAYSCRIPT_OT_clear.bl_idname, text="", icon='TRASH')

        if settings.error:
            box = layout.box()
            box.alert = True
            col = box.column(align=True)
            width = max(int(context.region.width / 7), 20)
            for i, line in enumerate(textwrap.wrap(settings.error, width)):
                col.label(text=line, icon='ERROR' if i == 0 else 'BLANK1')
        elif settings.status:
            layout.label(text=settings.status, icon='CHECKMARK')


classes = (
    RAYSCRIPT_PG_settings,
    RAYSCRIPT_OT_build,
    RAYSCRIPT_OT_clear,
    RAYSCRIPT_PT_main,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.rayscript = PointerProperty(type=RAYSCRIPT_PG_settings)


def unregister():
    del bpy.types.Scene.rayscript
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
