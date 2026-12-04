"""Building: on demand, when scene files are saved, and while typing (live preview).

One timer watches the scene file and everything it includes. A change on disk
gives a full-quality build. A change in Blender's Text Editor gives a fast
preview build once typing pauses.
"""

import os
import time
import traceback

import bpy

from . import builder, povconvert, povpaths

POLL_SECONDS = 0.25
IDLE_SECONDS = 0.5


class _State:
    def __init__(self):
        self.path = ""          # scene file the state belongs to
        self.mtimes = {}        # watched file -> modification time at last build
        self.built_texts = {}   # watched file -> editor text at last build
        self.seen_texts = {}    # watched file -> editor text at last poll
        self.changed_at = None  # when the editor text last changed


_state = _State()


# ---------------------------------------------------------------------------
# Paths and texts
# ---------------------------------------------------------------------------

def scene_path(scene):
    file = scene.rayscript.file
    return os.path.normpath(os.path.abspath(bpy.path.abspath(file))) if file else ""


def _text_path(text):
    if not text.filepath:
        return ""
    return os.path.normpath(os.path.abspath(bpy.path.abspath(text.filepath)))


def editor_texts():
    """Unsaved Text Editor contents of files on disk (saved ones are read from disk)."""
    return {path: text.as_string() for text in bpy.data.texts
            if text.is_dirty and (path := _text_path(text))}


def text_for(path):
    for text in bpy.data.texts:
        if _text_path(text) == path:
            return text
    return None


def is_scene_text(text, scene):
    path = _text_path(text) if text else ""
    return bool(path) and (path in _state.mtimes or path == scene_path(scene))


def load_text(path):
    """The Text Editor text for a file, loading it if needed."""
    return text_for(path) or bpy.data.texts.load(path)


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------

def _remember(files, texts):
    _state.mtimes = {f: _mtime(f) for f in files}
    _state.built_texts = {f: texts.get(f) for f in files}
    _state.seen_texts = dict(_state.built_texts)
    _state.changed_at = None


def _show_error_line(error):
    text = text_for(error.file) if error.file else None
    if text and error.line and error.line <= len(text.lines):
        index = error.line - 1
        text.cursor_set(index)
        text.select_set(index, 0, index, len(text.lines[index].body))


def _redraw():
    wm = bpy.context.window_manager
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type in {'TEXT_EDITOR', 'VIEW_3D'}:
                area.tag_redraw()


def run_build(scene, preview=False):
    """Build from the editor texts (or the files on disk). Returns the error, if any.

    Preview builds never move the Text Editor's cursor, so typing is not disturbed.
    """
    settings = scene.rayscript
    path = scene_path(scene)
    _state.path = path
    texts = editor_texts()
    pov_files = set()
    try:
        target = path
        if path.lower().endswith((".pov", ".inc")):
            # POV-Ray files are converted to a .py beside them, which is then built.
            try:
                target, pov_files = povconvert.convert_file(
                    path, texts, library=povpaths.include_folders(),
                    cache=povpaths.cache_folder())
            except povconvert.PovError as exc:
                raise builder.SceneError(exc.message, getattr(exc, "file", path), exc.line,
                                         files={path}) from None
        result = builder.build(target, scene, texts, preview)
        if not preview and scene.render.use_motion_blur and builder.is_animated(scene):
            # Motion blur (known after the first build): the frames around this one too.
            result = builder.build_blurred(target, scene, texts)
        _remember_full(scene, preview)
    except builder.SceneError as exc:
        settings.error = str(exc)
        _remember((exc.files or {path}) | pov_files, texts)
        if not preview:
            _show_error_line(exc)
        _redraw()
        return exc
    settings.error = ""
    label = "Preview: " if preview else ""
    settings.status = f"{label}{result.count} objects in {result.seconds * 1000:.0f} ms"
    _remember(result.files | pov_files, texts)
    _redraw()
    return None


def _remember_full(scene, preview):
    global _full_frame
    _full_frame = None if preview else (scene.name, scene.frame_current)


def reset():
    global _state, _full_frame
    _state = _State()
    _full_frame = None


# ---------------------------------------------------------------------------
# Watching
# ---------------------------------------------------------------------------

def _tick():
    if bpy.app.is_job_running('RENDER'):
        return  # never change the scene while it renders
    scene = bpy.context.scene
    settings = scene.rayscript if scene else None
    if not settings or not settings.file:
        return
    path = scene_path(scene)
    if path != _state.path:
        reset()
        _state.path = path
        _remember({path}, editor_texts())
        return

    if settings.build_on_save:
        if any(_mtime(f) != m for f, m in _state.mtimes.items()):
            run_build(scene)
            return

    if settings.live_preview:
        texts = editor_texts()
        now = time.monotonic()
        for f in _state.mtimes:
            current = texts.get(f)
            if current != _state.seen_texts.get(f):
                _state.seen_texts[f] = current
                _state.changed_at = now
        pending = any(_state.seen_texts.get(f) != _state.built_texts.get(f)
                      for f in _state.mtimes)
        if pending and _state.changed_at is not None and now - _state.changed_at >= IDLE_SECONDS:
            run_build(scene, preview=True)


def _timer():
    try:
        _tick()
    except Exception:
        # A failing timer would be unregistered by Blender; keep watching.
        traceback.print_exc()
    return POLL_SECONDS


@bpy.app.handlers.persistent
def _on_load(_dummy):
    reset()


_frame_building = False
_full_frame = None  # (scene, frame) of the last full-quality build


@bpy.app.handlers.persistent
def _on_frame(scene, _depsgraph=None):
    """Build the frame of an animated scene, as POV-Ray parses its scene again
    for every frame: a quick preview while playing, full quality to render."""
    global _frame_building
    if _frame_building or not scene.rayscript.file or not builder.is_animated(scene):
        return
    if scene.frame_subframe != 0.0:
        return  # motion blur's in-between times: the keyframes give them
    if _full_frame == (scene.name, scene.frame_current):
        return  # built at full quality already (the renderer coming back to it)
    _frame_building = True
    try:
        run_build(scene, preview=not bpy.app.is_job_running('RENDER'))
    except Exception:
        traceback.print_exc()
    finally:
        _frame_building = False


def register():
    bpy.app.timers.register(_timer, first_interval=POLL_SECONDS, persistent=True)
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.handlers.frame_change_pre.append(_on_frame)


def unregister():
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if _on_frame in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_on_frame)
