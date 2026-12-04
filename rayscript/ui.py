"""Sidebar panel, RayScript workspace, Text Editor integration and settings."""

import functools
import inspect
import os
import re
import textwrap

import bpy
from bpy.props import BoolProperty, PointerProperty, StringProperty

from . import builder, language, live, povpaths, render

WORKSPACE_NAME = "RayScript"
MANUAL_URL = "https://github.com/StarflakeOne/rayscript/blob/main/MANUAL.md"
SETUP_TRIES = 20


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def _build_now():
    live.run_build(bpy.context.scene)
    return None  # run once


def _file_changed(self, _context):
    live.reset()
    if self.file:
        bpy.app.timers.register(_build_now)


class RAYSCRIPT_PG_settings(bpy.types.PropertyGroup):
    file: StringProperty(
        name="Scene File",
        description="Python scene file to build",
        subtype='FILE_PATH',
        update=_file_changed,
    )
    build_on_save: BoolProperty(
        name="Build on Save",
        description="Rebuild the scene when the scene file, or a file it includes, is saved",
        default=True,
    )
    live_preview: BoolProperty(
        name="Live Preview",
        description="Rebuild a fast preview when typing pauses in the Text Editor",
        default=True,
    )
    status: StringProperty(name="Status", default="")
    error: StringProperty(name="Error", default="")


# ---------------------------------------------------------------------------
# Build operators
# ---------------------------------------------------------------------------

class RAYSCRIPT_OT_build(bpy.types.Operator):
    bl_idname = "rayscript.build"
    bl_label = "Build Scene"
    bl_description = "Run the scene file and rebuild the scene"
    bl_options = {'REGISTER'}

    def execute(self, context):
        if not context.scene.rayscript.file:
            self.report({'ERROR'}, "Choose a scene file first")
            return {'CANCELLED'}
        error = live.run_build(context.scene)
        if error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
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


class RAYSCRIPT_OT_render(bpy.types.Operator):
    bl_idname = "rayscript.render"
    bl_label = "Render"
    bl_description = ("Render the image (or every frame of an animation) and save it as the "
                      "scene file's output (render() or <scene>.png)")
    bl_options = {'REGISTER'}

    def execute(self, context):
        if not context.scene.camera:
            self.report({'ERROR'}, "Build the scene first")
            return {'CANCELLED'}
        if builder.is_animated(context.scene):
            bpy.ops.render.render('INVOKE_DEFAULT', animation=True)
        else:
            bpy.ops.render.render('INVOKE_DEFAULT', write_still=True)
        return {'FINISHED'}


class RAYSCRIPT_OT_copy_camera(bpy.types.Operator):
    bl_idname = "rayscript.copy_camera"
    bl_label = "Copy Camera"
    bl_description = "Copy the camera's current position as a camera() line for the scene file"
    bl_options = {'REGISTER'}

    def execute(self, context):
        cam = context.scene.camera
        if not cam or cam.type != 'CAMERA':
            self.report({'ERROR'}, "The scene has no camera")
            return {'CANCELLED'}
        line = render.camera_line(cam, cam.get(builder.LOOK_DISTANCE, 10.0))
        context.window_manager.clipboard = line
        self.report({'INFO'}, "Copied: " + line)
        return {'FINISHED'}


class RAYSCRIPT_OT_manual(bpy.types.Operator):
    bl_idname = "rayscript.manual"
    bl_label = "Manual"
    bl_description = "Open the RayScript manual in the web browser"

    def execute(self, _context):
        bpy.ops.wm.url_open(url=MANUAL_URL)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Workspace: Text Editor on the left, rendered camera view on the right
# ---------------------------------------------------------------------------

def _retry(step, window, tries):
    if tries > 0:
        bpy.app.timers.register(functools.partial(step, window, tries - 1), first_interval=0.1)


def _create_workspace(window, tries):
    before = set(bpy.data.workspaces)
    with bpy.context.temp_override(window=window):
        bpy.ops.workspace.duplicate()
    new = [ws for ws in bpy.data.workspaces if ws not in before]
    if not new:
        _retry(_create_workspace, window, tries)
        return None
    new[0].name = WORKSPACE_NAME
    window.workspace = new[0]
    _retry(_arrange_workspace, window, SETUP_TRIES)
    return None


def _arrange_workspace(window, tries):
    screen = window.screen
    if window.workspace.name != WORKSPACE_NAME or screen is None:
        _retry(_arrange_workspace, window, tries)
        return None
    scene = window.scene
    editors = [a for a in screen.areas if a.type == 'TEXT_EDITOR']
    if not editors:
        views = [a for a in screen.areas if a.type == 'VIEW_3D']
        if not views:
            return None
        view = max(views, key=lambda a: a.width * a.height)
        region = next(r for r in view.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=window, screen=screen, area=view, region=region):
            bpy.ops.screen.area_split(direction='VERTICAL', factor=0.45)
        halves = [a for a in screen.areas
                  if a.type == 'VIEW_3D' and a.y == view.y and a.height == view.height]
        left = min(halves, key=lambda a: a.x)
        left.type = 'TEXT_EDITOR'
        editors = [left]

    path = live.scene_path(scene)
    text = live.load_text(path) if path and os.path.isfile(path) else None
    for area in editors:
        space = area.spaces.active
        if text:
            space.text = text
        space.show_line_numbers = True
        space.show_syntax_highlight = True
        space.show_word_wrap = False
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'RENDERED'
            if scene.camera:
                space.region_3d.view_perspective = 'CAMERA'
        area.tag_redraw()
    return None


class RAYSCRIPT_OT_workspace(bpy.types.Operator):
    bl_idname = "rayscript.workspace"
    bl_label = "Open Workspace"
    bl_description = "Edit the scene file in the Text Editor next to the rendered camera view"
    bl_options = {'REGISTER'}

    def execute(self, context):
        path = live.scene_path(context.scene)
        if not path or not os.path.isfile(path):
            self.report({'ERROR'}, "Choose an existing scene file first")
            return {'CANCELLED'}
        live.load_text(path)
        window = context.window
        workspace = bpy.data.workspaces.get(WORKSPACE_NAME)
        if workspace:
            window.workspace = workspace
            _retry(_arrange_workspace, window, SETUP_TRIES)
        else:
            # Start from Layout so the new workspace has a large 3D view to split.
            layout = bpy.data.workspaces.get("Layout")
            if layout:
                window.workspace = layout
            _retry(_create_workspace, window, SETUP_TRIES)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Text Editor: save shortcut, completion, footer
# ---------------------------------------------------------------------------

def _editor_text(context):
    space = context.space_data
    if space and space.type == 'TEXT_EDITOR' and space.text:
        if live.is_scene_text(space.text, context.scene):
            return space.text
    return None


class RAYSCRIPT_OT_save_text(bpy.types.Operator):
    bl_idname = "rayscript.save_text"
    bl_label = "Save and Build"
    bl_description = "Save the scene file and rebuild the scene"

    def invoke(self, context, _event):
        if not _editor_text(context):
            return {'PASS_THROUGH'}  # other texts: Blender's own shortcut
        bpy.ops.text.save()
        live.run_build(context.scene)
        return {'FINISHED'}


def _signature_label(name, value):
    if not callable(value):
        return name
    try:
        params = inspect.signature(value).parameters.values()
    except (TypeError, ValueError):
        return f"{name}()"
    shown, more = [], False
    for p in params:
        if p.kind is p.VAR_POSITIONAL:
            shown.append(f"*{p.name}")
        elif p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD):
            shown.append(p.name)
        else:
            more = True
    if more:
        shown.append("…")
    return f"{name}({', '.join(shown)})"


@functools.cache
def _api_completions():
    return {name: _signature_label(name, value)
            for name, value in language.namespace().items()}


def _completions(prefix, text):
    api = _api_completions()
    words = set(re.findall(r"[A-Za-z_]\w{2,}", text.as_string()))
    names = {n for n in api.keys() | words if n.startswith(prefix) and n != prefix}
    return [(n, api.get(n, n)) for n in sorted(names)]


def _insert(text, value):
    line, column = text.current_line_index, text.current_character
    text.write(value)
    text.cursor_set(line, character=column + len(value))


class RAYSCRIPT_OT_insert_completion(bpy.types.Operator):
    bl_idname = "rayscript.insert_completion"
    bl_label = "Insert Completion"
    bl_options = {'INTERNAL'}

    text_name: StringProperty()
    value: StringProperty()

    def execute(self, context):
        text = bpy.data.texts.get(self.text_name)
        if text:
            _insert(text, self.value)
            for area in context.screen.areas:
                if area.type == 'TEXT_EDITOR':
                    area.tag_redraw()
        return {'FINISHED'}


class RAYSCRIPT_OT_complete(bpy.types.Operator):
    bl_idname = "rayscript.complete"
    bl_label = "Complete"
    bl_description = "Complete RayScript functions and names used in the file"

    def invoke(self, context, _event):
        text = _editor_text(context)
        if not text:
            return {'PASS_THROUGH'}
        before = text.current_line.body[:text.current_character]
        match = re.search(r"[A-Za-z_]\w*$", before)
        if not match:
            return {'PASS_THROUGH'}
        prefix = match.group()
        options = _completions(prefix, text)
        if not options:
            return {'PASS_THROUGH'}
        common = os.path.commonprefix([name for name, _ in options])
        if len(options) == 1 or len(common) > len(prefix):
            _insert(text, common[len(prefix):])
            context.area.tag_redraw()
            return {'FINISHED'}

        def draw(menu, _context):
            for name, label in options:
                op = menu.layout.operator(RAYSCRIPT_OT_insert_completion.bl_idname, text=label)
                op.text_name = text.name
                op.value = name[len(prefix):]

        context.window_manager.popup_menu(draw, title="RayScript")
        return {'FINISHED'}


def _draw_footer(self, context):
    space = context.space_data
    if not space.text or not live.is_scene_text(space.text, context.scene):
        return
    settings = context.scene.rayscript
    row = self.layout.row()
    if settings.error:
        row.alert = True
        row.label(text=settings.error, icon='ERROR')
    elif settings.status:
        row.label(text=f"RayScript: {settings.status}", icon='CHECKMARK')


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
        row = layout.row(align=True)
        row.operator(RAYSCRIPT_OT_render.bl_idname, icon='RENDER_STILL')
        row.operator(RAYSCRIPT_OT_copy_camera.bl_idname, icon='COPYDOWN')
        row = layout.row(align=True)
        row.operator(RAYSCRIPT_OT_workspace.bl_idname, icon='TEXT')
        row.operator(RAYSCRIPT_OT_manual.bl_idname, icon='HELP')

        col = layout.column(align=True)
        col.prop(settings, "build_on_save")
        col.prop(settings, "live_preview")

        if settings.error:
            box = layout.box()
            box.alert = True
            col = box.column(align=True)
            width = max(int(context.region.width / 7), 20)
            for i, line in enumerate(textwrap.wrap(settings.error, width)):
                col.label(text=line, icon='ERROR' if i == 0 else 'BLANK1')
        elif settings.status:
            layout.label(text=settings.status, icon='CHECKMARK')


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

class RAYSCRIPT_AP_preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    pov_include_folder: StringProperty(
        name="POV-Ray Include Folder", subtype='DIR_PATH',
        description="POV-Ray's include folder, for its texture libraries (metals.inc, "
                    "woods.inc, stones.inc...). Empty: found in the usual places")

    def draw(self, _context):
        col = self.layout.column()
        col.prop(self, "pov_include_folder")
        if not self.pov_include_folder:
            found = povpaths.found_folders()
            col.label(text=f"Found: {found[0]}" if found else
                      "No POV-Ray include folder found; its texture libraries are left out",
                      icon='CHECKMARK' if found else 'INFO')


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

classes = (
    RAYSCRIPT_AP_preferences,
    RAYSCRIPT_PG_settings,
    RAYSCRIPT_OT_build,
    RAYSCRIPT_OT_clear,
    RAYSCRIPT_OT_complete,
    RAYSCRIPT_OT_copy_camera,
    RAYSCRIPT_OT_insert_completion,
    RAYSCRIPT_OT_manual,
    RAYSCRIPT_OT_render,
    RAYSCRIPT_OT_save_text,
    RAYSCRIPT_OT_workspace,
    RAYSCRIPT_PT_main,
)

_keymap_items = []


def _register_keymaps():
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is None:
        return
    km = keyconfig.keymaps.new(name="Text", space_type='TEXT_EDITOR')
    for modifier in ("ctrl", "oskey"):
        _keymap_items.append((km, km.keymap_items.new(
            RAYSCRIPT_OT_save_text.bl_idname, 'S', 'PRESS', **{modifier: True})))
    _keymap_items.append((km, km.keymap_items.new(
        RAYSCRIPT_OT_complete.bl_idname, 'SPACE', 'PRESS', ctrl=True)))


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.rayscript = PointerProperty(type=RAYSCRIPT_PG_settings)
    bpy.types.TEXT_HT_footer.append(_draw_footer)
    _register_keymaps()
    live.register()


def unregister():
    live.unregister()
    for km, kmi in _keymap_items:
        km.keymap_items.remove(kmi)
    _keymap_items.clear()
    bpy.types.TEXT_HT_footer.remove(_draw_footer)
    del bpy.types.Scene.rayscript
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
