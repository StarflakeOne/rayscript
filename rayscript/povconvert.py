"""Converts POV-Ray scene files (.pov, .inc) into RayScript scene files.

The result is readable Python: #declare becomes a variable, #macro a function,
#while and #for loops, and objects RayScript calls. Anything RayScript can't do
yet becomes a "# Not supported yet" comment on the line it came from, and the
rest of the scene still works; what is converted only nearly so gets an
"# Approximated" comment.
"""

import keyword
import os
import re

from . import povinc

POV_LIGHT_POWER = 39.478  # 4 pi^2: a falloff-free light this strong lights white to 1
GENERATED = "# Converted from {name} by RayScript."
RENDER_LINE = "render()  # set after conversion"

# Include files whose names RayScript already has, or that need nothing.
BUILT_IN_INCLUDES = {"colors.inc", "shapes.inc", "textures.inc"}
# Built in, but POV-Ray's own file is used when its include folder is found:
# RayScript's textures.inc is a selection made to look good in Cycles.
LIBRARY_FIRST = {"textures.inc"}
STANDARD_INCLUDES = {
    "arrays.inc", "chars.inc", "consts.inc", "debug.inc", "finish.inc", "functions.inc",
    "glass.inc", "glass_old.inc", "golds.inc", "logo.inc", "math.inc", "metals.inc",
    "rad_def.inc", "rand.inc", "screen.inc", "shapes.inc", "shapes2.inc", "shapes3.inc",
    "shapesq.inc", "skies.inc", "stage1.inc", "stars.inc", "stdinc.inc", "stoneold.inc",
    "stones.inc", "stones1.inc", "stones2.inc", "strings.inc", "sunpos.inc",
    "textures.inc", "transforms.inc", "woodmaps.inc", "woods.inc", "colors.inc",
}

SHAPES = {"bicubic_patch", "blob", "box", "cone", "cubic", "cylinder", "disc", "height_field",
          "isosurface", "julia_fractal", "lathe", "lemon", "mesh", "mesh2", "ovus", "parametric", "plane",
          "poly", "polygon", "polynomial", "prism", "quadric", "quartic", "smooth_triangle",
          "sor", "sphere", "sphere_sweep", "superellipsoid", "text", "torus", "triangle"}
CSG = {"difference", "intersection", "merge", "union"}
FINISH_WORDS = {"ambient", "brilliance", "conserve_energy", "crand", "diffuse", "emission",
                "fresnel", "irid", "metallic", "phong", "phong_size", "reflection",
                "reflection_exponent", "refraction", "roughness", "specular", "subsurface"}
UNSUPPORTED_SHAPES = {"torus_knot"}
PATTERNS = {"agate", "aoi", "boxed", "bozo", "brick", "bumps", "cells", "checker", "crackle",
            "cylindrical", "dents", "facets", "gradient", "granite", "hexagon", "image_map",
            "leopard", "mandel", "marble", "onion", "planar", "quilted", "radial", "ripples",
            "slope", "spherical", "spiral1", "spiral2", "spotted", "tiling", "waves", "wood",
            "wrinkles"}
PATTERN_FALLBACKS = {"average": "bozo", "density_file": "bozo", "dents_old": "dents",
                     "function": "bozo", "noise_generator": "bozo", "object": "bozo",
                     "pavement": "tiling", "pigment_pattern": "bozo", "wave": "ripples"}
FUNCTIONS = {"sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "pow", "exp",
             "log", "ln", "abs", "min", "max", "mod", "floor", "ceil", "degrees",
             "radians", "vlength", "vnormalize", "vcross", "vdot", "vrotate", "vaxis_rotate",
             "rand", "seed", "select", "int", "chr", "sinh", "cosh", "tanh", "asinh",
             "acosh", "atanh"}
COMPONENTS = {"x": 0, "u": 0, "red": 0, "y": 1, "v": 1, "green": 1, "z": 2, "blue": 2,
              "t": 3, "filter": 3, "transmit": 4, "gray": None}
CONSTANTS = {"pi": "pi", "true": "True", "yes": "True", "on": "True", "false": "False",
             "no": "False", "off": "False", "clock": "clock", "image_width": "image_width",
             "image_height": "image_height", "x": "x", "y": "y", "z": "z", "t": "vec(0, 0, 0, 1)",
             "u": "(1, 0)", "v": "(0, 1)", "clock_on": "clock_on", "frame_number": "frame_number",
             "initial_frame": "initial_frame", "final_frame": "final_frame", "initial_clock": "initial_clock",
             "final_clock": "final_clock", "clock_delta": "clock_delta", "version": "3.7"}
SPLINE_WORDS = {"linear_spline": "linear", "quadratic_spline": "quadratic",
                "cubic_spline": "cubic", "bezier_spline": "bezier", "b_spline": "b_spline",
                "natural_spline": "cubic"}


class PovError(Exception):
    def __init__(self, message, line=None):
        super().__init__(message)
        self.message, self.line = message, line


# ---------------------------------------------------------------------------
# Lexer
# ---------------------------------------------------------------------------

_TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<comment>//[^\n]*|/\*.*?\*/)
  | (?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<str>"(?:[^"\\\n]|\\.)*")
  | (?P<dir>\#\s*[A-Za-z_]+)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op><=|>=|!=|[{}()\[\]<>,;=+\-*/?:!&|.])
""", re.S | re.X)


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind, self.value, self.line = kind, value, line

    def __repr__(self):
        return f"{self.kind}:{self.value}@{self.line}"


def tokenize(text):
    tokens, pos, line = [], 0, 1
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise PovError(f"unexpected character {text[pos]!r}", line)
        kind = m.lastgroup
        value = m.group()
        if kind == "dir":
            tokens.append(Token("dir", "#" + value[1:].strip(), line))
        elif kind not in ("space", "comment"):
            tokens.append(Token(kind, value, line))
        line += value.count("\n")
        pos = m.end()
    tokens.append(Token("eof", "", line))
    return tokens


def py_name(name):
    return name + "_" if keyword.iskeyword(name) or name in ("None", "True", "False") else name


# ---------------------------------------------------------------------------
# Texture parts collected from an object or a texture block
# ---------------------------------------------------------------------------

class _Look:
    def __init__(self):
        self.name = None        # a declared texture or material
        self.pigment = None
        self.normal = None
        self.finish = None
        self.interior = None
        self.filter = None
        self.transmit = None
        self.moves = []         # transformations of the texture, in order
        self.layers = []        # textures on top of this one

    def empty(self):
        return not any((self.name, self.pigment, self.normal, self.finish, self.interior,
                        self.filter, self.transmit))

    def expr(self):
        changes = [(k, getattr(self, k)) for k in ("normal", "finish", "interior", "filter",
                                                     "transmit") if getattr(self, k)]
        if self.name and not self.pigment:
            # A declared texture or material, perhaps with changes
            expr = self.name if not changes else (
                f"texture({self.name}, " + ", ".join(f"{k}={v}" for k, v in changes) + ")")
        else:
            args = [self.pigment or "White"] + [f"{k}={v}" for k, v in changes]
            expr = f"texture({', '.join(args)})"
        for op, value in self.moves:
            expr += f".{op}({value})"
        if self.layers:
            expr += f".layered({', '.join(self.layers)})"
        return expr


# ---------------------------------------------------------------------------
# Converter
# ---------------------------------------------------------------------------

def _pov_str(value):
    """str() as the converted code uses it, for working out #include names."""
    return value if isinstance(value, str) else repr(value)


class Converter:
    def __init__(self, text, source_name, include_resolver=None, include_names=None,
                 output=None):
        self.tokens = tokenize(text)
        self.pos = 0
        self.lines = []
        self.indent = 0
        self.collect = []         # inside an object macro: append shapes to _shapes
        self.macros = {}          # name -> "shapes" or "value"
        self.source_name = source_name
        self.include_resolver = include_resolver or (lambda name: None)
        self.includes = []        # (pov include path, converted .py name)
        self.include_names = include_names or (lambda path: set())
        self.output = output      # where an included file's conversion goes
        self.folder = None        # the folder of the file being converted
        self.imported = set()     # names declared by the included files
        self.unsupported = 0
        self.fn_params = []       # variables of the function being converted
        self.constants = {}       # #declared numbers and strings, for #include names
        self.ini = {}             # animation and size from the scene's .ini file
        self.gamma = None         # global_settings' assumed_gamma
        self.radiosity = False    # global_settings has radiosity

    # -- token helpers --------------------------------------------------------

    def peek(self, offset=0):
        return self.tokens[min(self.pos + offset, len(self.tokens) - 1)]

    def next(self):
        t = self.tokens[self.pos]
        if t.kind != "eof":
            self.pos += 1
        return t

    def at(self, *values):
        t = self.peek()
        return t.kind in ("id", "op", "dir") and t.value in values

    def accept(self, *values):
        if self.at(*values):
            return self.next()
        return None

    def expect(self, value):
        t = self.next()
        if t.value != value:
            raise PovError(f"expected '{value}' but found '{t.value or 'end of file'}'", t.line)
        return t

    def skip_block(self):
        """Skip a { ... } block (or nothing if there is none)."""
        if not self.accept("{"):
            return
        depth = 1
        while depth:
            t = self.next()
            if t.kind == "eof":
                raise PovError("missing '}'", t.line)
            if t.value == "{":
                depth += 1
            elif t.value == "}":
                depth -= 1

    def inline_directive(self):
        """Directives inside a block. #if, #ifdef and #ifndef take the branch their
        condition picks when it is known while converting (numbers and #declares
        of numbers or strings), else their first branch."""
        t = self.peek()
        if t.kind != "dir":
            return False
        self.next()
        if t.value in ("#if", "#ifdef", "#ifndef"):
            self.inline_if(t)
        elif t.value == "#while":
            self.paren_expr()
            self.approximate("#while inside a block (read once)", t.line)
        elif t.value in ("#else", "#elseif"):
            self.skip_branch(to_end=True)  # the branch taken has ended
        elif t.value == "#end":
            pass
        elif t.value in ("#declare", "#local"):
            self.declare(t.line)
        else:
            while self.peek().line == t.line and self.peek().kind != "eof":
                if self.next().value == ";":
                    break
        return True

    def inline_condition(self, t):
        """True or False if the condition of #if, #ifdef or #ifndef (just read) is
        known, else None."""
        if t.value in ("#if", "#elseif"):
            value = self.constant(self.paren_expr())
            return None if value is None else bool(value)
        self.expect("(")
        name = self.next().value
        while not self.accept(")"):
            self.next()
        known = name in self.constants or py_name(name) in self.declared_names() \
            or py_name(name) in self.imported
        return known if t.value == "#ifdef" else not known

    def inline_if(self, t):
        cond = self.inline_condition(t)
        while cond is False:
            stop = self.skip_branch()
            if stop is None or stop.value == "#end":
                return  # no branch taken
            if stop.value == "#else":
                return  # read the #else branch
            cond = self.inline_condition(stop)  # #elseif
        if cond is None:
            self.approximate(f"{t.value} inside a block (using its first branch)", t.line)

    def skip_branch(self, to_end=False):
        """Skips to this #if's next #else, #elseif or #end (only #end if to_end),
        and returns that directive."""
        depth = 0
        while True:
            n = self.next()
            if n.kind == "eof":
                return None
            if n.value in ("#if", "#ifdef", "#ifndef", "#while", "#for", "#switch", "#macro"):
                depth += 1
            elif n.value == "#end":
                if depth == 0:
                    return n
                depth -= 1
            elif depth == 0 and not to_end and n.value in ("#else", "#elseif"):
                return n

    def skip_parens(self):
        self.expect("(")
        depth = 1
        while depth:
            v = self.next().value
            depth += {"(": 1, ")": -1}.get(v, 0)

    def emit(self, text):
        self.lines.append("    " * self.indent + text)

    def note(self, what, line):
        self.unsupported += 1
        self.emit(f"# Not supported yet: {what} (line {line})")

    def approximate(self, what, line):
        """Something converted, but not exactly as POV-Ray has it."""
        self.emit(f"# Approximated: {what} (line {line})")

    # -- top level ------------------------------------------------------------

    def convert(self):
        name = self.source_name
        self.emit(GENERATED.format(name=name))
        self.emit("# Edits here are replaced the next time the .pov file is converted.")
        if name.lower().endswith(".pov"):
            self.emit("")
            self.emit("# POV-Ray's lights, finish and colours")
            self.emit('settings(falloff="none")')
            self.emit("default(finish=finish(ambient=0.1, diffuse=0.6), interior=interior(ior=1))")
            self.emit(RENDER_LINE)
            self.emit("background(Black, lighting=False)")
        self.emit("")
        header = len(self.lines)
        self.statements(())
        if name.lower().endswith(".pov"):
            # Without assumed_gamma 1 POV-Ray writes colours without gamma; without
            # radiosity, light doesn't bounce between surfaces.
            look = "standard" if self.gamma == 1.0 else "raw"
            args = [f'look="{look}"'] + ([] if self.radiosity else ["indirect=False"])
            ini = self.ini
            if "width" in ini and "height" in ini:
                args = [str(ini["width"]), str(ini["height"])] + args
            lines = [f"render({', '.join(args)})"]
            if "final_frame" in ini:
                first = int(ini.get("initial_frame", 1))
                frames = int(ini["final_frame"]) - first + 1
                clock = (ini.get("initial_clock", 0.0), ini.get("final_clock", 1.0))
                extra = ", cyclic=True" if ini.get("cyclic_animation") else ""
                lines.append(f"animation({frames}, first={first}, clock={clock}{extra})"
                             f"  # from {ini['file']}")
            i = self.lines.index(RENDER_LINE)
            self.lines[i:i + 1] = lines
        missing = self.missing_names()
        if missing:
            block = ["# Names from POV-Ray include files that RayScript doesn't have yet;",
                     "# they are left out of the scene:"]
            block += [f'{n} = Missing("{n}")' for n in missing] + [""]
            self.lines[header:header] = block
        return "\n".join(self.lines) + "\n"

    def declared_names(self):
        """Names this file declares (variables and functions)."""
        names = set()
        assign = re.compile(r"^(?:def\s+(\w+)|(\w+)(?:\[.*\])?\s*=[^=])")
        for line in self.lines:
            m = assign.match(line.strip())
            if m:
                names.add(next(g for g in m.groups() if g))
        return names | self.imported

    def missing_names(self):
        """Names used but never declared here and unknown to RayScript."""
        from .language import namespace
        known = (set(namespace()) | set(CONSTANTS) | set(FUNCTIONS) | self.imported
                 | {"_shapes", "include"})
        declared, used = set(), set()
        assign = re.compile(r"^\s*(?:def\s+(\w+)|for\s+(\w+)\s+in|(\w+)(?:\[.*\])?\s*=[^=])")
        for line in self.lines:
            if line.lstrip().startswith("#"):
                continue
            m = assign.match(line)
            if m:
                declared.add(next(g for g in m.groups() if g))
            if line.lstrip().startswith("def "):
                inside = line[line.index("(") + 1:line.rindex(")")]
                declared.update(p.strip() for p in inside.split(",") if p.strip())
            code = re.sub(r'"(?:[^"\\]|\\.)*"', "", line).split("#")[0]
            for m in re.finditer(r"(?<![.\w])([A-Za-z_]\w*)", code):
                if not re.match(r"\s*=(?!=)", code[m.end():]):  # not an assignment
                    used.add(m.group(1))
        keywords = {"if", "else", "elif", "while", "for", "in", "def", "return", "and", "or",
                    "not", "True", "False", "None", "pass", "int", "float", "str", "len",
                    "sum", "tuple", "range", "globals", "ord", "chr", "abs", "min", "max",
                    "round", "pow", "c", "_"}
        return sorted(n for n in used - declared - known - keywords
                      if not n.startswith("__") and not keyword.iskeyword(n))

    def statements(self, stop):
        start = len(self.lines)
        while True:
            t = self.peek()
            if t.kind == "eof" or (t.kind == "dir" and t.value in stop):
                break
            self.statement()
        if len(self.lines) == start:
            self.emit("pass")

    def statement(self):
        t = self.peek()
        if t.kind == "dir":
            return self.directive()
        v = t.value
        if self.accept(";"):
            return None
        if v in SHAPES or v in CSG or v == "object":
            expr = self.object()
            if expr:
                self.add_shape(expr)
            return None
        if v in UNSUPPORTED_SHAPES:
            self.next()
            self.skip_block()
            return self.note(v, t.line)
        handler = {
            "camera": self.camera, "light_source": self.light_source,
            "background": self.background, "sky_sphere": self.sky_sphere, "fog": self.fog,
            "rainbow": self.rainbow,
            "global_settings": self.global_settings,
        }.get(v)
        if handler:
            self.next()
            return handler(t.line)
        if t.kind == "id" and self.peek(1).value == "(" and v in self.macros:
            expr = self.expression()
            if self.macros[v] == "shapes" or not self.collect:
                self.add_shape(expr)
            else:
                self.emit(f"return {expr}")
            return None
        if self.collect and t.kind in ("id", "num", "op"):
            # A macro ending in a value: return it.
            self.emit(f"return {self.expression()}")
            return None
        self.next()
        if self.at("{"):
            self.skip_block()
        return self.note(v, t.line)

    def add_shape(self, expr):
        if self.collect and self.collect[-1]:
            self.emit(f"_shapes.append({expr})")
        else:
            self.emit(expr)

    # -- directives -----------------------------------------------------------

    def directive(self):
        t = self.next()
        d = t.value
        if d in ("#declare", "#local"):
            return self.declare(t.line)
        if d == "#macro":
            return self.macro()
        if d == "#while":
            cond = self.paren_expr()
            self.emit(f"while {cond}:")
            return self.block(("#end",), end=True)
        if d == "#for":
            self.expect("(")
            var = py_name(self.next().value)
            self.expect(",")
            a = self.expression()
            self.expect(",")
            b = self.expression()
            step = None
            if self.accept(","):
                step = self.expression()
            self.expect(")")
            args = f"{a}, {b}" + (f", {step}" if step else "")
            self.emit(f"for {var} in frange({args}):")
            return self.block(("#end",), end=True)
        if d in ("#if", "#ifdef", "#ifndef"):
            if d == "#if":
                cond = self.paren_expr()
            else:
                self.expect("(")
                name = py_name(self.next().value)
                index = ""
                while self.accept("["):
                    index += f"[int({self.expression()})]"
                    self.expect("]")
                self.expect(")")
                if index:  # an array element: defined when it has been set
                    cond = f"{name}{index} {'is not' if d == '#ifdef' else 'is'} None"
                else:
                    cond = f"{'' if d == '#ifdef' else 'not '}'{name}' in globals()"
            self.emit(f"if {cond}:")
            self.block(("#else", "#elseif", "#end"))
            while True:
                t = self.next()
                if t.value == "#end":
                    break
                if t.value == "#elseif":
                    self.emit(f"elif {self.paren_expr()}:")
                    self.block(("#else", "#elseif", "#end"))
                else:
                    self.emit("else:")
                    self.block(("#end",))
            return None
        if d == "#switch":
            return self.switch()
        if d == "#include":
            return self.include(t.line)
        if d == "#default":
            return self.default(t.line)
        if d in ("#version", "#debug", "#warning", "#error", "#undef", "#render",
                 "#statistics", "#fclose", "#fopen", "#read", "#write"):
            # Consume the rest of the directive (up to ';' or the next line).
            line = t.line
            while self.peek().line == line and self.peek().kind != "eof":
                if self.next().value == ";":
                    break
            return None
        if d == "#break":
            return None
        raise PovError(f"unexpected {d}", t.line)

    def block(self, stop, end=False):
        self.indent += 1
        self.statements(stop)
        self.indent -= 1
        if end:
            self.expect("#end")

    def paren_expr(self):
        self.expect("(")
        e = self.expression()
        self.expect(")")
        return e

    def declare(self, line):
        while self.at("deprecated", "once"):  # #declare deprecated once "message" Name = ...
            self.next()
            if self.peek().kind == "str":
                self.next()
        name = py_name(self.next().value)
        target = name
        while self.accept("["):
            target = f"{target}[int({self.expression()})]"
            self.expect("]")
        self.expect("=")
        value = self.value()
        self.accept(";")
        if value is not None:
            self.emit(f"{target} = {value}")
            if target == name:
                known = self.constant(value)
                if known is None:
                    self.constants.pop(name, None)
                else:
                    self.constants[name] = known

    def constant(self, expr):
        """The value of an expression made of numbers, strings and known
        #declares, or None."""
        try:
            result = eval(expr, {"__builtins__": {}, "str": _pov_str, "int": int,
                                 "float": float, "len": len}, dict(self.constants))
        except Exception:
            return None
        return result if isinstance(result, (int, float, str)) else None

    def value(self):
        """The right-hand side of #declare: an object, texture part, array or expression."""
        t = self.peek()
        v = t.value
        if v in SHAPES or v in CSG or v == "object":
            return self.object()
        if v in UNSUPPORTED_SHAPES:
            self.next()
            self.skip_block()
            self.note(v, t.line)
            return "union(sphere((0, 0, 0), 0.001), no_image=True, no_shadow=True)"
        if v in ("texture", "material"):
            self.next()
            look = _Look()
            (self.texture_block if v == "texture" else self.material_block)(look)
            if v == "texture":
                self.texture_layers(look)
            return look.expr()
        if v == "pigment":
            self.next()
            expr, _, _ = self.pigment_block()
            return expr
        if v == "normal":
            self.next()
            return self.normal_block()
        if v == "finish":
            self.next()
            return self.finish_block()
        if v == "interior":
            self.next()
            return self.interior_block()
        if v == "media":
            self.next()
            return self.media_block()
        if v in ("color", "colour", "rgb", "rgbf", "rgbt", "rgbft", "srgb", "srgbf", "srgbt",
                 "srgbft"):
            rgb, filt, trans = self.color()
            if filt or trans:  # a see-through colour keeps its filter and transmit
                return f"pov_color({rgb}, {filt or 0}, {trans or 0})"
            return rgb
        if v == "array":
            return self.array()
        if v == "function":
            self.next()
            return self.function()
        if v in ("color_map", "colour_map"):
            self.next()
            return self.color_map()
        if v == "transform":
            self.next()
            return self.transform_value()
        if v == "spline":
            self.next()
            return self.spline_block(t.line)
        if v in ("pigment_map", "normal_map", "texture_map"):
            self.next()
            return self.blend_map(v)
        if v in ("fog", "rainbow", "sky_sphere"):
            # A declared one: a function that sets it, called where it is used.
            self.next()
            mark = len(self.lines)
            {"fog": self.fog, "rainbow": self.rainbow, "sky_sphere": self.sky_sphere}[v](t.line)
            made = [line.strip() for line in self.lines[mark:]]
            del self.lines[mark:]
            for line in made:
                if line.startswith("#"):
                    self.emit(line)
            calls = [line for line in made if not line.startswith("#")]
            return f"lambda: ({', '.join(calls)},)" if calls else "lambda: None"
        if v in ("camera", "light_source", "density", "slope_map", "density_map"):
            self.next()
            if self.at("{"):
                self.skip_block()
            self.note(f"#declare of {v}", t.line)
            return "None"
        return self.expression()

    def function(self, params=("x", "y", "z")):
        """POV-Ray's function { ... } (after the word function) as a Python lambda."""
        if self.at("("):
            self.expect("(")
            params = []
            while not self.at(")"):
                params.append(self.next().value)
                self.accept(",")
            self.expect(")")
        self.expect("{")
        if self.at("pattern", "pigment"):
            self.next()
            self.skip_block()
            self.expect("}")
            self.note("a function made from a pattern", self.peek().line)
            return "lambda *a: 0.0"
        self.fn_params.append(set(params))
        try:
            body = self.expression()
        finally:
            self.fn_params.pop()
        self.expect("}")
        return f"lambda {', '.join(py_name(p) for p in params)}: {body}"

    def array(self):
        self.expect("array")
        sizes = []
        while self.accept("["):
            sizes.append(self.expression())
            self.expect("]")
        if self.at("{"):
            return self.array_init()
        expr = "None"
        for size in reversed(sizes):
            expr = f"[{expr} for _ in range(int({size}))]"
        return expr

    def array_init(self):
        self.expect("{")
        items = []
        while not self.at("}"):
            items.append(self.array_init() if self.at("{") else self.value())
            self.accept(",")
        self.expect("}")
        return f"[{', '.join(items)}]"

    def macro(self):
        name = py_name(self.next().value)
        self.expect("(")
        params = []
        while not self.at(")"):
            params.append(py_name(self.next().value))
            self.accept(",")
        self.expect(")")
        kind = self.macro_kind()
        self.macros[name] = kind
        self.emit(f"def {name}({', '.join(params)}):")
        start, mark, notes, line = self.pos, len(self.lines), self.unsupported, self.peek().line
        self.indent += 1
        try:
            if kind == "shapes":
                self.emit("_shapes = []")
            self.collect.append(kind == "shapes")
            try:
                self.statements(("#end",))
            finally:
                self.collect.pop()
            if kind == "shapes":
                self.emit("return _shapes")
        except PovError:
            # A macro RayScript can't follow (one that gives part of a pattern...):
            # it gives a missing value, and the rest of the file still converts.
            del self.lines[mark:]
            self.unsupported = notes
            self.pos = start
            self.skip_to_end()
            self.note(f"the macro {name}", line)
            self.emit(f'return Missing("{name}")')
        self.indent -= 1
        self.expect("#end")
        self.emit("")

    def skip_to_end(self):
        """Skip to the #end that closes the directive we are in (not past it)."""
        depth = 0
        while True:
            t = self.peek()
            if t.kind == "eof":
                return
            if t.kind == "dir" and t.value in ("#macro", "#while", "#for", "#if", "#ifdef",
                                               "#ifndef", "#switch"):
                depth += 1
            elif t.kind == "dir" and t.value == "#end":
                if depth == 0:
                    return
                depth -= 1
            self.next()

    def macro_kind(self):
        """Look ahead: does the macro make objects or give a value?"""
        depth = 0
        i = self.pos
        while i < len(self.tokens):
            t = self.tokens[i]
            if t.kind == "dir" and t.value in ("#macro", "#while", "#for", "#if", "#ifdef",
                                               "#ifndef", "#switch"):
                depth += 1
            elif t.kind == "dir" and t.value == "#end":
                if depth == 0:
                    return "value"
                depth -= 1
            elif t.value in SHAPES or t.value in CSG or t.value in ("object", "light_source"):
                return "shapes"
            elif t.value in self.macros and self.macros[t.value] == "shapes":
                return "shapes"
            i += 1
        return "value"

    def switch(self):
        subject = self.paren_expr()
        first = True
        while True:
            t = self.next()
            if t.value == "#end":
                break
            if t.value == "#case":
                cond = f"{subject} == {self.paren_expr()}"
            elif t.value == "#range":
                self.expect("(")
                lo = self.expression()
                self.expect(",")
                hi = self.expression()
                self.expect(")")
                cond = f"{lo} <= {subject} <= {hi}"
            elif t.value == "#else":
                cond = None
            else:
                raise PovError(f"unexpected {t.value} in #switch", t.line)
            self.emit("else:" if cond is None else f"{'if' if first else 'elif'} {cond}:")
            first = False
            self.block(("#case", "#range", "#else", "#end", "#break"))
            self.accept("#break")

    def include(self, line):
        if self.peek().kind == "str":
            name = self.next().value.strip('"')
        else:  # a name worked out from #declares, such as concat(Name, ".inc")
            expr = self.expression()
            name = self.constant(expr)
            if not isinstance(name, str):
                self.note(f"#include {expr} (the file name can't be worked out)", line)
                return
        base = os.path.basename(name).lower()
        if base in povinc.MODULES:
            self.emit(f'include("{base}")  # built into RayScript')
            self.imported |= set(povinc.names(base))
            return
        path = self.include_resolver(name)
        if base in BUILT_IN_INCLUDES and not (base in LIBRARY_FIRST and path):
            self.emit(f"# {name}: built into RayScript")
            return
        if path:
            py = converted_name(path)
            self.includes.append((path, py))
            self.imported |= self.include_names(path)
            if self.output and self.folder:
                target = self.output(path)
                rel = os.path.relpath(target, self.folder)
                # Beside the scene: a relative path; in the cache: a full one.
                py = (target if rel.startswith("..") or os.path.isabs(rel) else rel)
                py = py.replace("\\", "/")
            self.emit(f'include("{py}")')
        elif base in STANDARD_INCLUDES:
            self.emit(f"# {name}: POV-Ray's standard include; names from it may be missing")
        else:
            self.note(f'#include "{name}" (file not found)', line)

    def default(self, line):
        self.expect("{")
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            if t.value == "finish":
                self.emit(f"default(finish={self.finish_block()})")
            elif t.value == "texture":
                look = _Look()
                self.texture_block(look)
                if look.finish:
                    self.emit(f"default(finish={look.finish})")
            else:
                self.skip_block()

    # -- expressions ------------------------------------------------------------

    def item(self):
        """One value in a list where commas are optional: '<' and '>' only make vectors."""
        return self.expression(no_gt="all")

    def expression(self, no_gt=False):
        cond = self.or_expr(no_gt)
        if self.accept("?"):
            a = self.expression(no_gt)
            self.expect(":")
            b = self.expression(no_gt)
            return f"({a} if {cond} else {b})"
        return cond

    def or_expr(self, no_gt):
        e = self.and_expr(no_gt)
        while self.accept("|"):
            e = f"({e} or {self.and_expr(no_gt)})"
        return e

    def and_expr(self, no_gt):
        e = self.cmp_expr(no_gt)
        while self.accept("&"):
            e = f"({e} and {self.cmp_expr(no_gt)})"
        return e

    def cmp_expr(self, no_gt):
        e = self.add_expr(no_gt)
        if no_gt == "all":
            return e
        ops = ("=", "!=", "<", "<=", ">=") + (() if no_gt else (">",))
        while self.at(*ops):
            op = self.next().value
            e = f"({e} {'==' if op == '=' else op} {self.add_expr(no_gt)})"
        return e

    def add_expr(self, no_gt):
        e = self.mul_expr(no_gt)
        while self.at("+", "-"):
            op = self.next().value
            e = f"{e} {op} {self.mul_expr(no_gt)}"
        return e

    def mul_expr(self, no_gt):
        e = self.unary(no_gt)
        while self.at("*", "/"):
            op = self.next().value
            e = f"{e} {op} {self.unary(no_gt)}"
        return e

    def unary(self, no_gt):
        if self.accept("-"):
            return f"-{self.unary(no_gt)}"
        if self.accept("+"):
            return self.unary(no_gt)
        if self.accept("!"):
            return f"(not {self.unary(no_gt)})"
        return self.postfix(no_gt)

    def postfix(self, no_gt):
        e = self.primary(no_gt)
        while self.at(".") and self.peek(1).kind == "id":
            self.next()
            comp = self.next().value
            index = COMPONENTS.get(comp)
            e = f"{e}[{index}]" if index is not None else f"(sum({e}[:3]) / 3)"
        return e

    def args(self):
        self.expect("(")
        out = []
        while not self.at(")"):
            out.append(self.expression())
            self.accept(",")
        self.expect(")")
        return out

    def primary(self, no_gt):
        t = self.peek()
        if t.kind == "num":
            self.next()
            return t.value if not t.value.startswith(".") else "0" + t.value
        if t.kind == "str":
            self.next()
            return t.value
        if self.accept("("):
            e = self.expression()
            self.expect(")")
            return f"({e})"
        if self.accept("<"):
            parts = [self.expression(no_gt=True)]
            while not self.accept(">"):  # commas are optional, as in POV-Ray: < -1 0 0 >
                self.accept(",")
                parts.append(self.expression(no_gt=True))
            return f"({', '.join(parts)})" if len(parts) == 2 else f"vec({', '.join(parts)})"
        if t.value in ("color", "colour", "rgb", "rgbf", "rgbt", "rgbft", "srgb", "srgbf",
                       "srgbt", "srgbft", "red", "green", "blue"):
            rgb, _, _ = self.color()
            return rgb
        if t.value == "function":  # a function as a value, as a macro can give
            self.next()
            return self.function()
        if t.kind == "id" and self.peek(1).value == "{" and t.value not in self.macros:
            # A block RayScript can't use as a value here (a pigment_pattern...)
            self.next()
            self.skip_block()
            self.note(f"{t.value} {{ }} as a value", t.line)
            return f'Missing("{t.value}")'
        if t.value in ("pigment", "texture", "normal", "finish", "interior", "material") \
                and self.peek(1).value == "{":
            return self.value()
        if t.kind != "id":
            raise PovError(f"unexpected '{t.value or 'end of file'}' in an expression", t.line)
        self.next()
        name = t.value
        if self.at("("):
            args = self.args()
            return self.call(name, args, t.line)
        if self.at("["):
            index = []
            while self.accept("["):
                index.append(f"[int({self.expression()})]")
                self.expect("]")
            return py_name(name) + "".join(index)
        if self.fn_params and name in self.fn_params[-1]:
            return py_name(name)  # a function's own variable, such as x or u
        if name in CONSTANTS:
            return CONSTANTS[name]
        return py_name(name)

    def call(self, name, args, line):
        joined = ", ".join(args)
        if name in self.macros or name not in FUNCTIONS and name not in (
                "sqr", "div", "str", "concat", "strlen", "val", "defined", "dimension_size",
                "vstr", "substr", "strupr", "strlwr", "asc", "bitwise_and", "bitwise_or",
                "bitwise_xor", "inside", "trace", "max_extent", "min_extent", "file_exists",
                "dimensions", "now"):
            return f"{py_name(name)}({joined})"
        if name == "sqr":
            return f"({args[0]}) ** 2"
        if name == "div":
            return f"int(({args[0]}) / ({args[1]}))"
        if name == "str":
            return f"pov_str({joined})" if len(args) > 1 else f"str({args[0]})"
        if name == "vstr":
            return f"vstr({joined})"
        if name == "dimensions":
            return f"pov_dimensions({args[0]})"
        if name == "concat":
            return " + ".join(f"str({a})" for a in args)
        if name == "strlen":
            return f"len({args[0]})"
        if name == "val":
            return f"float({args[0]})"
        if name == "asc":
            return f"ord({args[0]})"
        if name in ("strupr", "strlwr"):
            return f"str({args[0]}).{'upper' if name == 'strupr' else 'lower'}()"
        if name == "substr":
            return f"str({args[0]})[int({args[1]}) - 1:int({args[1]}) - 1 + int({args[2]})]"
        if name == "dimension_size":
            return f"len({args[0]})"
        if name == "file_exists":
            return "False"
        if name in FUNCTIONS:
            return f"{name}({joined})"
        self.note(f"the function {name}()", line)
        return "0"

    def color(self):
        """A colour: returns (rgb expression, filter expression, transmit expression)."""
        self.accept("color", "colour")
        t = self.peek()
        filt = trans = None
        if t.value in ("rgb", "rgbf", "rgbt", "rgbft", "srgb", "srgbf", "srgbt", "srgbft"):
            self.next()
            kind = t.value.lstrip("s")
            e = self.add_expr(False)
            if kind == "rgb":
                rgb = e
            else:
                size = len(kind)  # rgbf, rgbt: 4 numbers; rgbft: 5
                parts = f"color_parts({e}, {size})"
                rgb = f"{parts}[:3]"
                if kind in ("rgbf", "rgbft"):
                    filt = f"{parts}[3]"
                if kind == "rgbt":
                    trans = f"{parts}[3]"
                if kind == "rgbft":
                    trans = f"{parts}[4]"
            if t.value.startswith("s"):
                rgb = f"tuple(c ** 2.2 for c in {rgb})"
        elif t.value in ("red", "green", "blue", "filter", "transmit"):
            parts = {"red": "0", "green": "0", "blue": "0"}
            while self.at("red", "green", "blue", "filter", "transmit"):
                key = self.next().value
                value = self.unary(False)
                if key == "filter":
                    filt = value
                elif key == "transmit":
                    trans = value
                else:
                    parts[key] = value
            rgb = f"({parts['red']}, {parts['green']}, {parts['blue']})"
        else:
            rgb = self.add_expr(False)
        while self.at("filter", "transmit"):
            key = self.next().value
            value = self.unary(False)
            if key == "filter":
                filt = value
            else:
                trans = value
        return rgb, filt, trans

    # -- objects ------------------------------------------------------------------

    def vector(self):
        return self.expression()

    def object(self):
        """An object as a RayScript expression, or None if it isn't supported."""
        t = self.next()
        kind = t.value
        self.expect("{")
        expr = self.shape_head(kind, t.line)
        transforms, look, flags, extra = [], _Look(), [], []
        while not self.accept("}"):
            if self.inline_directive():
                continue
            m = self.peek()
            if m.kind == "eof":
                raise PovError("missing '}'", t.line)
            if self.modifier(transforms, look, flags, extra, kind):
                continue
            # An unknown word: skip it and what belongs to it.
            self.next()
            if self.at("{"):
                self.skip_block()
            self.note(f"{m.value} in {kind}", m.line)
        inverse = "inverse" in flags
        flags = [f for f in flags if f != "inverse"]
        self.last_inverse = inverse
        if expr is None:
            return None
        if inverse and kind == "plane":
            expr = re.sub(r"^plane\((.*), ([^,]*)\)$", r"plane(-vec(\1), -(\2))", expr)
            self.last_inverse = False
        elif inverse and kind != "plane":
            self.note(f"inverse on a {kind} outside an intersection", t.line)
        # In an intersection, an inverted child cuts instead: A and not B = A minus B.
        tagged = [e if isinstance(e, tuple) else (None, e) for e in extra]
        cutters = [c for tag, c in tagged if tag == "inverse"]
        clips = [c for tag, c in tagged if tag == "clip"]
        extra = [e for e in extra if not isinstance(e, tuple)]
        if extra:
            expr = expr[:-1] + (", " if not expr.endswith("()") else "") + ", ".join(extra) + ")"
        if cutters:
            expr = f"difference({expr}, {', '.join(cutters)})"
            kind = "difference"
        kwargs = []
        if not look.empty():
            kwargs.append(f"material={look.expr()}")
        kwargs += [f"{f}=True" for f in flags]
        if kwargs:
            if kind == "object" or expr.endswith("]"):
                expr = f"union({expr}, {', '.join(kwargs)})"
            else:
                expr = expr[:-1] + (", " if not expr.endswith("()") else "") + ", ".join(kwargs) + ")"
        if clips:
            # The cuts show the shape's own texture.
            if not look.empty():
                clips = [f"union({c}, material={look.expr()})" for c in clips]
            expr = f"intersection({expr}, {', '.join(clips)})"
        for op, value in transforms:
            expr += f".{op}({value})"
        return expr

    def spline_block(self, line):
        """spline { [kind] time, value ... } as spline([(time, value), ...], kind)."""
        self.expect("{")
        kind, points, base = "linear", [], None
        kinds = {"linear_spline": "linear", "quadratic_spline": "quadratic",
                 "cubic_spline": "cubic", "natural_spline": "natural"}
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.peek()
            if t.value in kinds:
                self.next()
                kind = kinds[t.value]
                continue
            if t.value in ("tension", "continuity", "bias", "sor_spline", "akima_spline",
                           "tcb_spline"):
                self.next()
                if self.peek().kind == "num":
                    self.next()
                self.note(f"{t.value} in spline (using a cubic spline)", line)
                kind = "cubic"
                continue
            if t.kind == "id" and self.peek(1).value not in (",", "(") and not points:
                base = py_name(self.next().value)  # a copy of a declared spline
                continue
            time = self.expression()
            self.accept(",")
            value = self.expression()
            self.accept(",")
            points.append(f"({time}, {value})")
        if base and not points:
            return base
        if base:
            self.note("a spline that extends another", line)
        return f'spline([{", ".join(points)}], kind="{kind}")'

    def transform_value(self):
        """After the word transform: a { block } or a declared transform (or a
        macro giving one), as a RayScript transform()."""
        if not self.at("{"):
            return self.expression()
        self.expect("{")
        expr = "transform()"
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.peek()
            v = t.value
            if v in ("translate", "rotate", "scale"):
                self.next()
                expr += f".{v}({self.vector()})"
            elif v == "matrix":
                self.next()
                expr += f".transform(matrix({self.expression()}))"
            elif v == "transform":
                self.next()
                expr += f".transform({self.transform_value()})"
            elif v == "inverse":
                self.next()
                expr += ".inverse()"
            elif t.kind == "id":
                expr += f".transform({self.expression()})"
            else:
                self.next()
                self.note(f"{v} in transform", t.line)
        return expr

    def modifier(self, transforms, look, flags, extra, kind):
        t = self.peek()
        v = t.value
        if v in ("translate", "rotate", "scale"):
            self.next()
            transforms.append((v, self.vector()))
        elif v == "matrix":
            self.next()
            transforms.append(("transform", f"matrix({self.expression()})"))
        elif v == "transform":
            self.next()
            transforms.append(("transform", self.transform_value()))
        elif v == "texture":
            self.next()
            self.texture_block(look)
            self.texture_layers(look)
        elif v == "material":
            self.next()
            self.material_block(look)
        elif v == "pigment":
            self.next()
            look.pigment, f, tr = self.pigment_block()
            look.filter = look.filter or f
            look.transmit = look.transmit or tr
        elif v == "normal":
            self.next()
            look.normal = self.normal_block()
        elif v == "finish":
            self.next()
            look.finish = self.finish_block()
        elif v == "interior":
            self.next()
            look.interior = self.interior_block()
        elif v in ("no_shadow", "no_image", "no_reflection"):
            self.next()
            flags.append(v)
        elif v == "open":
            self.next()
            if kind in ("cylinder", "cone", "sor"):
                extra.append("open=True")
        elif v in ("hollow", "sturm", "smooth", "double_illuminate", "no_radiosity",
                   "inverse", "split_union", "cutaway_textures", "uv_mapping", "hierarchy"):
            self.next()
            if self.at("on", "off", "true", "false", "yes", "no") or self.peek().kind == "num":
                self.next()
            if v == "inverse":
                flags.append("inverse")
        elif v in ("bounded_by", "photons", "radiosity", "interior_texture", "uv_vectors") or (
                kind == "parametric" and v in ("contained_by", "precompute", "max_gradient",
                                               "accuracy")):
            if v in ("precompute", "max_gradient", "accuracy"):
                self.next()
                self.expression()
                while self.accept(","):
                    self.expression()
                return True
            self.next()
            self.skip_block()
        elif v == "clipped_by":
            self.next()
            self.expect("{")
            while not self.accept("}"):
                if self.inline_directive():
                    continue
                if self.accept("bounded_by"):
                    continue  # clipped_by { bounded_by }: by the bounds, which aren't read
                child = self.object()
                if child:
                    extra.append(("clip", child))
            # POV-Ray leaves the clipped shape open; here the cut is closed.
            self.approximate("clipped_by (as an intersection, so the cut is closed)", t.line)
        elif v == "light_source":
            self.next()
            self.light_source(t.line)
        elif kind in CSG and (v in SHAPES or v in CSG or v == "object"):
            child = self.object()
            if child and kind == "intersection" and self.last_inverse:
                extra.append(("inverse", child))
            elif child:
                extra.append(child)
        elif kind in CSG and v in UNSUPPORTED_SHAPES:
            self.next()
            self.skip_block()
            self.note(v, t.line)
        elif kind in CSG and t.kind == "id" and v in self.macros:
            extra.append(self.expression())
        else:
            return False
        return True

    def more(self):
        """Another item follows (POV-Ray's commas are optional before a vector)."""
        return bool(self.accept(",")) or self.at("<")

    def shape_head(self, kind, line):
        """The shape's own values, up to its modifiers."""
        e = self.item
        if kind == "sphere":
            c = e(); self.accept(","); r = e()
            return f"sphere({c}, {r})"
        if kind == "box":
            a = e(); self.accept(","); b = e()
            return f"box({a}, {b})"
        if kind == "cylinder":
            a = e(); self.accept(","); b = e(); self.accept(","); r = e()
            return f"cylinder({a}, {b}, {r})"
        if kind == "cone":
            a = e(); self.accept(","); ra = e(); self.accept(",")
            b = e(); self.accept(","); rb = e()
            return f"cone({a}, {ra}, {b}, {rb})"
        if kind == "torus":
            big = e(); self.accept(","); small = e()
            return f"torus({big}, {small})"
        if kind == "ovus":
            bottom = e(); self.accept(","); top = e()
            extra = ""
            while self.at("radius", "distance", "precision"):
                w = self.next().value
                value = e()
                if w in ("radius", "distance"):
                    extra += f", {w}={value}"
            return f"ovus({bottom}, {top}{extra})"
        if kind == "lemon":
            parts = [e()]
            for _ in range(4):
                self.accept(",")
                parts.append(e())
            return f"lemon({', '.join(parts)})"
        if kind == "plane":
            n = e(); self.accept(","); d = e()
            return f"plane({n}, {d})"
        if kind == "disc":
            c = e(); self.accept(","); n = e(); self.accept(","); r = e()
            hole = ""
            if self.accept(","):
                hole = f", {e()}"
            return f"disc({c}, {n}, {r}{hole})"
        if kind in ("triangle", "smooth_triangle"):
            pts = [e()]
            while self.more():
                pts.append(e())
            if kind == "smooth_triangle":
                pts = pts[0::2]
            return f"triangle({', '.join(pts)})"
        if kind == "polygon":
            e(); self.accept(",")
            pts = [e()]
            while self.more():
                pts.append(e())
            return f"polygon({', '.join(self.to_3d(p) for p in pts)})"
        if kind == "prism":
            sweep, spline = "linear", "linear"
            while self.at(*SPLINE_WORDS, "linear_sweep", "conic_sweep"):
                w = self.next().value
                if w.endswith("_sweep"):
                    sweep = w[:-6]
                else:
                    spline = SPLINE_WORDS[w]
            h1 = e(); self.accept(","); h2 = e(); self.accept(","); e()
            pts = []
            while self.more():
                pts.append(e())
            args = f"{h1}, {h2}, [{', '.join(pts)}]"
            if spline != "linear":
                args += f', spline="{spline}"'
            if sweep != "linear":
                args += f', sweep="{sweep}"'
            return f"prism({args})"
        if kind in ("lathe", "sor"):
            spline = "linear"
            while self.at(*SPLINE_WORDS):
                spline = SPLINE_WORDS[self.next().value]
            e()
            pts = []
            while self.more():
                pts.append(e())
            if kind == "sor":
                return f"sor([{', '.join(pts)}])"
            return f"lathe([{', '.join(pts)}]" + (f', spline="{spline}")' if spline != "linear" else ")")
        if kind == "sphere_sweep":
            spline = "linear"
            while self.at(*SPLINE_WORDS):
                spline = SPLINE_WORDS[self.next().value]
            e()
            pts = []
            while self.more():
                c = e(); self.accept(","); r = e()
                pts.append(f"(*{c}, {r})")
            if self.accept("tolerance"):
                e()
            return f"sphere_sweep([{', '.join(pts)}]" + (f', spline="{spline}")' if spline != "linear" else ")")
        if kind == "superellipsoid":
            v = e()
            return f"superellipsoid(*{v})"
        if kind == "height_field":
            if self.at("function"):
                self.next()
                self.skip_block()
                self.note("height_field with a function", line)
                return None
            self.accept("gif", "tga", "pot", "png", "pgm", "ppm", "jpeg", "tiff", "exr",
                        "hdr", "sys", "iff")
            path = self.next().value
            args = [path]
            while self.at("smooth", "water_level"):
                if self.next().value == "water_level":
                    args.append(f"water_level={e()}")
            return f"height_field({', '.join(args)})"
        if kind == "text":
            self.accept("ttf", "internal")
            font = self.next().value
            string = e(); self.accept(",")
            thickness = e(); self.accept(",")
            e()  # offset
            return f"text({string}, thickness={thickness}, font={font})"
        if kind == "isosurface":
            return self.isosurface()
        if kind == "parametric":
            fns = []
            while self.accept("function"):
                fns.append(self.function(("u", "v")))
                self.accept(",")
            a = e(); self.accept(","); b = e()
            return f"parametric({', '.join(fns)}, ({a}[0], {b}[0]), ({a}[1], {b}[1]))"
        if kind == "blob":
            return self.blob()
        if kind == "julia_fractal":
            c = e()
            n = "8"
            while self.at("quaternion", "hypercomplex", "sqr", "cube", "exp", "reciprocal",
                          "sin", "asin", "sinh", "asinh", "cos", "acos", "cosh", "acosh",
                          "tan", "atan", "tanh", "atanh", "ln", "pwr", "max_iteration",
                          "precision", "slice", "distance_estimator"):
                w = self.next().value
                if w == "max_iteration":
                    n = e()
                elif w == "precision":
                    e()
                elif w == "slice":
                    e(); self.accept(","); e()
                elif w == "pwr":
                    self.expect("("); e(); self.accept(","); e(); self.expect(")")
                elif w not in ("quaternion", "sqr"):
                    self.note(f"julia_fractal {w}", line)
            return f"julia_fractal({c}, max_iteration={n})"
        if kind in ("poly", "cubic", "quartic"):
            order = {"cubic": "3", "quartic": "4"}.get(kind)
            if order is None:
                order = e(); self.accept(",")
            coeffs = e()
            return f"poly({order}, {coeffs})"
        if kind == "polynomial":
            order = int(float(e())); self.accept(",")
            from .implicit import poly_terms
            terms = poly_terms(order)
            coeffs = ["0"] * len(terms)
            while self.accept("xyz"):
                self.expect("(")
                ijk = []
                while not self.at(")"):
                    ijk.append(int(float(self.next().value)))
                    self.accept(",")
                self.expect(")")
                self.expect(":")
                coeffs[terms.index(tuple(ijk))] = e()
                self.accept(",")
            return f"poly({order}, [{', '.join(coeffs)}])"
        if kind == "quadric":
            a = e(); self.accept(","); b = e(); self.accept(","); c = e(); self.accept(",")
            j = e()
            return (f"isosurface(lambda x, y, z: ({a})[0] * x * x + ({a})[1] * y * y + "
                    f"({a})[2] * z * z + ({b})[0] * x * y + ({b})[1] * x * z + "
                    f"({b})[2] * y * z + ({c})[0] * x + ({c})[1] * y + ({c})[2] * z + {j}, "
                    f"contained_by=box(-10, 10))")
        if kind == "bicubic_patch":
            pts = []
            while not self.at("<") and self.peek().kind != "eof":
                w = self.next().value
                if w in ("type", "flatness", "u_steps", "v_steps"):
                    e()
                self.accept(",")
            pts.append(e())
            while self.more():
                pts.append(e())
            return f"bicubic_patch([{', '.join(pts)}])"
        if kind == "mesh":
            return self.mesh_triangles()
        if kind == "mesh2":
            return self.mesh2()
        if kind in CSG:
            return f"{kind}()"
        if kind == "object":
            t = self.peek()
            if t.value in SHAPES or t.value in CSG or t.value == "object":
                return self.object() or None
            if t.value in UNSUPPORTED_SHAPES:
                self.next()
                self.skip_block()
                self.note(t.value, t.line)
                return None
            return self.expression()
        raise PovError(f"unknown object {kind}", line)

    def isosurface(self):
        fn, args = "lambda x, y, z: 0", []
        while not self.at("}") and self.peek().kind != "eof":
            if self.inline_directive():
                continue
            t = self.peek()
            v = t.value
            if v == "function":
                self.next()
                fn = self.function()
            elif v == "contained_by":
                self.next()
                self.expect("{")
                inner = self.next().value
                self.expect("{")
                box = inner == "box"
                a = self.item(); self.accept(","); b = self.item()
                self.expect("}")
                self.expect("}")
                args.append(f"contained_by={'box' if box else 'sphere'}({a}, {b})")
            elif v == "threshold":
                self.next()
                args.append(f"threshold={self.expression()}")
            elif v in ("accuracy", "max_gradient", "max_trace", "evaluate"):
                self.next()
                self.expression()
                if v == "evaluate":
                    self.accept(","); self.expression(); self.accept(","); self.expression()
            elif v in ("open", "all_intersections"):
                self.next()
            else:
                break
        return f"isosurface({', '.join([fn] + args)})"

    def blob(self):
        parts, threshold = [], None
        while not self.at("}") and self.peek().kind != "eof":
            if self.inline_directive():
                continue
            v = self.peek().value
            if v == "threshold":
                self.next()
                threshold = self.expression()
            elif v in ("sphere", "cylinder"):
                self.next()
                self.expect("{")
                a = self.item(); self.accept(",")
                if v == "cylinder":
                    b = self.item(); self.accept(",")
                r = self.item(); self.accept(",")
                self.accept("strength")
                st = self.item()
                while not self.accept("}"):  # textures and moves of a part: left out
                    self.next()
                    self.skip_block()
                parts.append(f"blob_sphere({a}, {r}, {st})" if v == "sphere"
                             else f"blob_cylinder({a}, {b}, {r}, {st})")
            elif v == "component":
                self.next()
                st = self.item(); self.accept(",")
                r = self.item(); self.accept(",")
                c = self.item()
                parts.append(f"blob_sphere({c}, {r}, {st})")
            elif v in ("sturm", "hierarchy"):
                self.next()
                if self.at("on", "off", "true", "false"):
                    self.next()
            else:
                break
        args = parts + ([f"threshold={threshold}"] if threshold else [])
        return f"blob({', '.join(args)})"

    def to_3d(self, p):
        """POV-Ray's polygon takes 2D points in the x-y plane, too."""
        if p.startswith("(") and p.count(",") == 1:
            return f"(*{p}, 0)"
        return p

    def mesh_triangles(self):
        tris = []
        while self.at("triangle", "smooth_triangle"):
            kind = self.next().value
            self.expect("{")
            pts = [self.item()]
            while self.more():
                pts.append(self.item())
            if kind == "smooth_triangle":
                pts = pts[0::2]
            while not self.accept("}"):
                self.next()
                self.skip_block()
            tris.append(pts)
        verts = [p for tri in tris for p in tri]
        faces = [f"({3 * i}, {3 * i + 1}, {3 * i + 2})" for i in range(len(tris))]
        return f"mesh2([{', '.join(verts)}], [{', '.join(faces)}])"

    def mesh2(self):
        verts, faces = "[]", "[]"
        while self.at("vertex_vectors", "normal_vectors", "uv_vectors", "texture_list",
                      "face_indices", "normal_indices", "uv_indices", "inside_vector"):
            part = self.next().value
            if part == "inside_vector":
                self.expression()
                continue
            self.expect("{")
            if part in ("vertex_vectors", "face_indices"):
                self.item()
                items = []
                while self.more():
                    items.append(self.item())
                    if part == "face_indices" and self.peek().kind == "num":
                        self.item()  # texture index
                if part == "vertex_vectors":
                    verts = f"[{', '.join(items)}]"
                else:
                    faces = f"[{', '.join(items)}]"
                self.expect("}")
            else:
                depth = 1
                while depth:
                    t = self.next()
                    depth += {"{": 1, "}": -1}.get(t.value, 0)
        return f"mesh2({verts}, {faces})"

    # -- texture blocks ---------------------------------------------------------------

    def texture_block(self, look):
        self.expect("{")
        self.texture_body(look, "}")

    def texture_body(self, look, end):
        while not self.accept(end):
            if self.inline_directive():
                continue
            t = self.peek()
            v = t.value
            if (v in PATTERNS or v in PATTERN_FALLBACKS) and not look.pigment and not look.name:
                # texture { pattern texture_map { ... } }
                look.name, _, _ = self.pigment_body(end)
                return
            self.next()
            if v == "pigment":
                look.pigment, f, tr = self.pigment_block()
                look.filter = look.filter or f
                look.transmit = look.transmit or tr
            elif v == "normal":
                look.normal = self.normal_block()
            elif v == "finish":
                look.finish = self.finish_block()
            elif v in ("translate", "rotate", "scale"):
                look.moves.append((v, self.expression()))
            elif v == "interior":
                look.interior = self.interior_block()
            elif t.kind == "id" and not self.at("{"):
                look.name = py_name(v)
            else:
                self.skip_block()
                self.note(f"{v} in texture", t.line)

    def texture_layers(self, look):
        """Textures layered on top of the first, as .layered(...)."""
        while self.at("texture") and self.peek(1).value == "{":
            self.next()
            top = _Look()
            self.texture_block(top)
            look.layers.append(top.expr())

    def material_block(self, look):
        self.expect("{")
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            if t.value == "texture":
                self.texture_block(look)
            elif t.value == "interior":
                look.interior = self.interior_block()
            elif t.kind == "id" and not self.at("{"):
                look.name = py_name(t.value)
            else:
                self.skip_block()

    def pattern_mods(self, kw):
        """Modifiers of a pattern; returns True if one was read."""
        t = self.peek()
        v = t.value
        if v in ("color_map", "colour_map"):
            self.next()
            kw["color_map"] = self.color_map()
        elif v in ("turbulence", "octaves", "omega", "lambda", "frequency", "phase"):
            self.next()
            value = self.expression()
            if v == "turbulence" and value.startswith("vec("):
                value = f"{value}[0]"
            kw["lambda_" if v == "lambda" else v] = value
        elif v in ("scale", "rotate", "translate"):
            self.next()
            kw.setdefault("_moves", []).append((v, self.expression()))  # in the order written
        elif v == "warp":
            self.next()
            self.warp(kw, t.line)
        elif v == "agate_turb":
            self.next()
            kw["turbulence"] = self.expression()
        elif v in ("ramp_wave", "triangle_wave", "sine_wave", "scallop_wave", "cubic_wave",
                   "poly_wave", "noise_generator"):
            self.next()
            if self.peek().kind == "num":
                self.next()
        elif v in ("pigment_map", "normal_map", "texture_map"):
            self.next()
            kw["_texture_map" if v == "texture_map" else v] = self.blend_map(v)
        elif v in ("slope_map", "density_map", "quick_color", "quick_colour"):
            self.next()
            if v.startswith("quick_col"):
                self.color()
            else:
                self.skip_block()
        else:
            return False
        return True

    def blend_map(self, kind):
        """pigment_map, normal_map or texture_map { [pos entry] ... }, as a list of
        (position, entry) pairs."""
        self.expect("{")
        if self.peek().kind == "id" and not self.at("["):  # a declared map
            name = py_name(self.next().value)
            self.expect("}")
            return name
        stops = []
        while not self.accept("}"):
            if not self.accept("["):
                self.next()
                continue
            pos = self.expression()
            self.accept(",")
            if kind == "pigment_map":
                entry = self.pigment_body("]")[0]
            elif kind == "normal_map":
                entry = self.normal_body("]") or "None"
            else:
                look = _Look()
                self.texture_body(look, "]")
                entry = look.expr()
            stops.append(f"({pos}, {entry})")
        return f"[{', '.join(stops)}]"

    def pattern_args(self, name):
        """The numbers or vectors right after some patterns' names, as arguments."""
        if name in ("mandel", "spiral1", "spiral2", "tiling", "pavement"):
            if self.peek().kind == "num" or self.at("-", "("):
                value = self.expression()
                return [] if name == "pavement" else [value]
        if name == "slope":
            if self.at("{"):
                self.expect("{")
                d = self.expression()
                while not self.accept("}"):
                    self.next()
                return [d]
            if self.at("<") or (self.peek().kind == "id" and self.peek().value in ("x", "y", "z")):
                return [self.expression()]
        return []

    def warp(self, kw, line):
        """warp { turbulence ... } as the pattern's turbulence, and warp { repeat }.
        Other warps aren't supported."""
        self.expect("{")
        kind = None
        while not self.accept("}"):
            t = self.next()
            w = t.value
            if w in ("turbulence", "octaves", "omega", "lambda"):
                value = self.expression()
                if w == "turbulence":
                    kind = kind or "turbulence"
                    if value.startswith("vec("):
                        value = f"{value}[0]"
                    if "turbulence" in kw:
                        value = f"max({kw['turbulence']}, {value})"
                kw["lambda_" if w == "lambda" else w] = value
            elif w == "repeat" and kind is None:
                kind = w
                kw["repeat"] = self.expression()
            elif kind == "repeat" and w in ("offset", "flip"):
                kw[f"repeat_{w}"] = self.expression()
            elif t.kind == "id" and kind is None:
                kind = w
                if w not in ("black_hole", "displace", "cylindrical", "spherical",
                             "toroidal", "planar", "cubic"):
                    continue
                self.note(f"warp {{ {w} }}", line)
                depth = 1  # skip the rest of this warp
                while depth:
                    n = self.next()
                    if n.kind == "eof":
                        break
                    depth += {"{": 1, "}": -1}.get(n.value, 0)
                return

    @staticmethod
    def pattern_call(name, first, kw):
        moves = kw.pop("_moves", [])
        args = list(first)
        args += [f"{k}={v}" for k, v in kw.items()]
        expr = f"{name}({', '.join(args)})"
        for op, value in moves:
            expr += f'.moved("{op}", {value})'
        return expr

    def pigment_block(self):
        self.expect("{")
        return self.pigment_body("}")

    def pigment_body(self, end):
        """What is inside pigment { }, up to end ("}", or "]" in a pigment_map)."""
        expr, filt, trans, kw, name, first = None, None, None, {}, None, []
        quick = None
        while not self.accept(end):
            if self.inline_directive():
                continue
            t = self.peek()
            v = t.value
            if v in ("quick_color", "quick_colour"):
                self.next()
                quick = self.color()[0]  # POV-Ray's preview colour: used if nothing else
                continue
            if expr is None and name is None and (v in PATTERNS or v in PATTERN_FALLBACKS):
                self.next()
                if v in PATTERN_FALLBACKS:
                    self.approximate(f"the {v} pattern (as {PATTERN_FALLBACKS[v]})", t.line)
                    v = PATTERN_FALLBACKS[v]
                    if self.at("{"):
                        self.skip_block()
                name = v
                first = self.pattern_args(v)
                if v == "checker" or v == "brick" or v == "hexagon":
                    colors = []
                    while self.at("color", "colour", "rgb", "rgbf", "rgbt", "rgbft") or (
                            self.peek().kind == "id" and self.peek().value not in (
                                "scale", "rotate", "translate", "turbulence", "brick_size",
                                "mortar", "color_map", "colour_map", "pigment_map",
                                "warp")) and len(colors) < (3 if v == "hexagon" else 2):
                        colors.append(self.color()[0])
                        self.accept(",")
                    first = colors
                elif v == "gradient":
                    first = [self.expression()]
                elif v == "image_map":
                    self.expect("{")
                    self.accept("gif", "tga", "iff", "ppm", "pgm", "png", "jpeg", "tiff",
                                "sys", "exr", "hdr")
                    first = [self.next().value]
                    while not self.accept("}"):
                        w = self.next().value
                        if w == "map_type":
                            mt = self.expression()
                            kw["map_type"] = {"0": '"planar"', "1": '"spherical"',
                                              "2": '"cylindrical"'}.get(mt, '"planar"')
                        elif w == "interpolate":
                            self.expression()
                        elif w in ("filter", "transmit"):
                            if self.peek().value == "all":
                                self.next()
                            self.expression()
                        elif w == "once":
                            pass
                continue
            if name == "brick" and v in ("brick_size", "mortar"):
                self.next()
                value = self.expression()
                kw[v] = f"({value})[:2]" if v == "brick_size" else value
                continue
            if name and self.pattern_mods(kw):
                continue
            if expr is not None and name is None and self.pattern_mods(kw):
                continue  # a declared pigment with changes
            if expr is None and name is None and t.kind == "id" and v in ("scale", "rotate", "translate"):
                self.next()
                self.expression()
                continue
            if expr is None and name is None:
                expr, filt, trans = self.color()
                continue
            self.next()
            if self.at("{"):
                self.skip_block()
            self.note(f"{v} in pigment", t.line)
        blended = kw.pop("_texture_map", None)
        if name and blended:
            # The texture's own transformations move its textures with the pattern.
            moves = kw.pop("_moves", [])
            expr = f"texture_map({self.pattern_call(name, first, kw)}, {blended})"
            return expr + "".join(f".{op}({value})" for op, value in moves), None, None
        if name:
            expr = self.pattern_call(name, first, kw)
        elif expr is not None and kw:  # a declared pigment with changes, and its moves
            expr = self.pattern_call("pigment", [expr], kw)
        return expr or quick or "White", filt, trans

    def color_map(self):
        self.expect("{")
        if self.peek().kind == "id" and not self.at("["):  # color_map { M_Declared }
            name = py_name(self.next().value)
            self.expect("}")
            return name
        stops = []
        while not self.accept("}"):
            if not self.accept("["):
                self.next()
                continue
            positions = [self.expression()]
            if not self.at("color", "colour", "rgb", "rgbf", "rgbt", "rgbft", "red",
                           "green", "blue") and self.peek().kind in ("num", "op") and not self.at("<"):
                self.accept(",")
                positions.append(self.expression())
            self.accept(",")
            parts = [self.color()]
            if len(positions) == 2:
                self.accept(",")
                parts.append(self.color())
            self.expect("]")
            for p, (rgb, filt, trans) in zip(positions, parts):
                if filt or trans:
                    stops.append(f"({p}, {rgb}, {filt or 0}, {trans or 0})")
                else:
                    stops.append(f"({p}, {rgb})")
        return f"[{', '.join(stops)}]"

    def normal_block(self):
        self.expect("{")
        return self.normal_body("}")

    def normal_body(self, end):
        """What is inside normal { }, up to end ("}", or "]" in a normal_map)."""
        name, amount, kw, declared = None, None, {}, None
        while not self.accept(end):
            if self.inline_directive():
                continue
            t = self.peek()
            v = t.value
            if name is None and declared is None and (v in PATTERNS or v in PATTERN_FALLBACKS):
                self.next()
                name = PATTERN_FALLBACKS.get(v, v)
                first = self.pattern_args(name)
                if first:
                    kw[{"slope": "direction", "tiling": "kind", "mandel": "iterations"}.get(
                        name, "arms")] = first[0]
                if v == "gradient":
                    kw["axis"] = self.expression()
                if self.peek().kind == "num" or self.at("-", "("):
                    amount = self.expression()
                continue
            if name and self.pattern_mods(kw):
                continue
            if name == "facets" and v in ("size", "coords"):
                self.next()
                value = self.expression()
                if v == "size":
                    kw["size"] = value
                continue
            if v in ("bump_size", "accuracy"):
                self.next()
                value = self.expression()
                if v == "bump_size":
                    amount = value
                continue
            if t.kind == "id" and name is None and declared is None:
                self.next()
                declared = py_name(v)
                continue
            self.next()
            if self.at("{"):
                self.skip_block()
            self.note(f"{v} in normal", t.line)
        if declared and not name:
            return declared
        if not name:
            return None
        kw = {k: v for k, v in kw.items() if k != "color_map"}
        if name in ("bumps", "dents", "facets", "wrinkles", "ripples", "waves"):
            return self.pattern_call(name, [amount or "0.5"], kw)
        if amount:
            kw["amount"] = amount
        return self.pattern_call(name, [], kw)

    def finish_block(self):
        self.expect("{")
        args, declared, brilliance = {}, None, None
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            v = t.value
            if v in ("ambient", "emission"):
                args["ambient"] = self.amount()
            elif v in ("diffuse", "phong", "phong_size", "specular", "metallic", "brilliance"):
                if v == "metallic" and not (self.peek().kind == "num" or self.at("(", "-")
                                            or (self.peek().kind == "id"
                                                and self.peek().value not in FINISH_WORDS)):
                    args["tinted"] = "1"
                    continue
                self.accept("albedo")
                value = self.expression()
                if self.accept(","):
                    self.expression()  # diffuse back side
                if v == "brilliance":
                    brilliance = value
                else:
                    # POV-Ray's metallic tints highlights and reflections; it isn't a metal.
                    args["tinted" if v == "metallic" else v] = value
            elif v == "roughness":
                args["_roughness"] = self.expression()
            elif v == "reflection":
                if self.accept("{"):
                    values, fresnel = [], False
                    while not self.accept("}"):
                        if self.at("fresnel", "metallic"):
                            w = self.next().value
                            fresnel = fresnel or w == "fresnel"
                            if self.peek().kind == "num":
                                self.next()
                            if w == "metallic":
                                args["tinted"] = "1"
                            continue
                        if self.at("falloff", "exponent"):
                            self.next()
                            self.expression()
                            continue
                        values.append(self.amount())
                        self.accept(",")
                    if values:
                        # With fresnel, surfaces reflect more at grazing angles, as
                        # Cycles' surfaces (and glass) already do: keep the minimum.
                        args["reflection"] = values[0] if fresnel else values[-1]
                else:
                    args["reflection"] = self.amount()
            elif v == "irid":
                self.expect("{")
                thickness = "0.4"
                while not self.accept("}"):
                    w = self.next().value
                    if w == "thickness":
                        thickness = self.expression()
                    elif w == "turbulence":
                        self.expression()
                    elif self.tokens[self.pos - 1].kind == "num":
                        pass
                args["irid"] = thickness
            elif v in ("crand", "conserve_energy"):
                if self.peek().kind == "num":
                    self.next()
            elif v == "subsurface":
                self.skip_block()
                args["subsurface"] = "0.5"
            elif t.kind == "id" and declared is None and not args and not self.at("{"):
                declared = py_name(v)
            else:
                if self.at("{"):
                    self.skip_block()
                self.note(f"{v} in finish", t.line)
        rough = args.pop("_roughness", None)
        if rough is not None:
            args["roughness"] = f"pov_highlight_roughness(1 / ({rough}))"
        if "specular" in args:
            # POV-Ray's specular is a Blinn highlight of exponent 1 / roughness.
            args["specular"] = (f"pov_highlight_level({args['specular']}, "
                                f"1 / ({rough or '0.05'}))")
            args.setdefault("roughness", f"pov_highlight_roughness(1 / ({rough or '0.05'}))")
        if brilliance is not None:
            args["brilliance"] = brilliance
        if declared and not args:
            return declared
        parts = ([declared] if declared else []) + [f"{k}={v}" for k, v in args.items()]
        return "finish(" + ", ".join(parts) + ")"

    def amount(self):
        """A number, or a colour whose brightest part is used."""
        if self.at("color", "colour", "rgb", "rgbf", "rgbt", "rgbft", "red", "green", "blue") \
                or self.at("<"):
            return f"max({self.color()[0]})"
        return self.expression()

    def interior_block(self):
        self.expect("{")
        args, media, base = {}, [], None
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            v = t.value
            if v in ("ior", "fade_distance", "dispersion"):
                args[v] = self.expression()
            elif v == "fade_color" or v == "fade_colour":
                args["fade_color"] = self.color()[0]
            elif v in ("fade_power", "dispersion_samples", "caustics"):
                self.expression()
            elif v == "media":
                media.append(self.media_block())
            elif t.kind == "id" and not self.at("{") and base is None:
                base = py_name(v)
            else:
                self.skip_block()
        if media:
            args["media"] = media[0] if len(media) == 1 else f"[{', '.join(media)}]"
        if base and not args:
            return base
        parts = ([base] if base else []) + [f"{k}={v}" for k, v in args.items()]
        return "interior(" + ", ".join(parts) + ")"

    def media_block(self):
        self.expect("{")
        args = {}
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            v = t.value
            if v in ("emission", "absorption"):
                args[v] = self.color()[0]
            elif v == "scattering":
                self.expect("{")
                self.expression()
                self.accept(",")
                args["scattering"] = self.color()[0]
                while not self.accept("}"):
                    w = self.next().value
                    if w == "eccentricity":
                        args["eccentricity"] = self.expression()
                    elif w == "extinction":
                        self.expression()
            elif v == "density":
                self.expect("{")
                name, kw = None, {}
                while not self.accept("}"):
                    d = self.peek()
                    if name is None and (d.value in PATTERNS or d.value in PATTERN_FALLBACKS):
                        self.next()
                        name = PATTERN_FALLBACKS.get(d.value, d.value)
                        if d.value == "gradient":
                            kw["axis"] = self.expression()
                        continue
                    if self.pattern_mods(kw):
                        continue
                    self.next()
                    if self.at("{"):
                        self.skip_block()
                if name and "density" not in args:
                    kw.pop("color_map", None)
                    args["density"] = self.pattern_call(name, [], kw)
            elif v in ("method", "intervals", "samples", "confidence", "variance", "ratio",
                       "jitter", "aa_level", "aa_threshold"):
                self.expression()
                if self.accept(","):
                    self.expression()
            elif v in ("translate", "rotate", "scale"):
                self.expression()
            else:
                if self.at("{"):
                    self.skip_block()
                self.note(f"{v} in media", t.line)
        return "media(" + ", ".join(f"{k}={v}" for k, v in args.items()) + ")"

    # -- camera, lights, background ----------------------------------------------------

    def camera(self, line):
        self.expect("{")
        kind, loc, look, angle, sky, aperture, focal = "perspective", "vec(0, 0, 0)", None, None, None, None, None
        direction, right, up = None, None, None
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            v = t.value
            if v in ("perspective", "orthographic", "fisheye", "spherical", "panoramic",
                     "ultra_wide_angle", "omnimax", "cylinder", "mesh_camera", "user_defined"):
                if v in ("ultra_wide_angle", "omnimax"):
                    v = "fisheye"
                if v == "cylinder":
                    self.expression()
                    v = "panoramic"
                if v in ("mesh_camera", "user_defined"):
                    self.skip_block()
                    self.note(f"{v} camera", t.line)
                    continue
                kind = v
            elif v == "location":
                loc = self.expression()
            elif v == "look_at":
                look = self.expression()
            elif v == "angle":
                angle = self.expression()
                if self.peek().kind == "num":
                    self.expression()  # vertical angle
            elif v == "sky":
                sky = self.expression()
            elif v == "direction":
                direction = self.expression()
            elif v == "right":
                right = self.expression()
            elif v == "up":
                up = self.expression()
            elif v == "aperture":
                aperture = self.expression()
            elif v == "focal_point":
                focal = self.expression()
            elif v in ("blur_samples", "variance", "confidence"):
                self.expression()
                if self.accept(","):
                    self.expression()
            elif v == "translate":
                d = self.expression()
                loc = f"vec({loc}) + vec({d})"
                look = f"vec({look}) + vec({d})" if look else None
            elif v == "rotate":
                r = self.expression()
                loc = f"vrotate({loc}, {r})"
                look = f"vrotate({look}, {r})" if look else None
            elif v == "normal":
                self.skip_block()
            elif t.kind == "id" and not self.at("{"):
                self.note(f"the declared camera {v}", t.line)
            else:
                self.skip_block()
                self.note(f"{v} in camera", t.line)
        args = [f"location={loc}"]
        args.append(f"look_at={look}" if look else f"look_at=vec({loc}) + vec({direction or '(0, 0, 1)'})")
        if kind != "perspective":
            args.append(f'type="{kind}"')
        if angle:
            args.append(f"angle={angle}")
        elif kind == "perspective" and (direction or right):
            args.append(f"angle=degrees(2 * atan(vlength({right or '(1.33, 0, 0)'}) / "
                        f"(2 * vlength({direction or '(0, 0, 1)'}))))")
        if kind == "perspective" and "image_width" not in (right or "") and \
                "image_height" not in (right or ""):
            # POV-Ray fits right and up to any image shape; keeping the height keeps
            # what the scene shows from top to bottom.
            h = angle or (f"degrees(2 * atan(vlength({right or '(1.33, 0, 0)'}) / "
                          f"(2 * vlength({direction or '(0, 0, 1)'}))))" if direction or right
                          else "67.38")
            args.append(f"vertical_angle=degrees(2 * atan(tan(radians({h}) / 2) * "
                        f"vlength({up or '(0, 1, 0)'}) / vlength({right or '(1.33, 0, 0)'})))")
        if sky:
            args.append(f"sky={sky}")
        if aperture:
            args.append(f"aperture={aperture}")
            if focal:
                args.append(f"focal_point={focal}")
        self.emit(f"camera({', '.join(args)})")

    def light_source(self, line):
        self.expect("{")
        loc = self.expression()
        self.accept(",")
        color = "White"
        if not self.at("}") and not self.at("spotlight", "parallel", "area_light", "shadowless",
                                              "translate", "rotate", "point_at"):
            color = self.color()[0]
        kind, point_at, radius, falloff, size = "point", None, None, None, None
        shadowless, fade_d, fade_p, looks_like = False, None, None, None
        transforms = []
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            v = t.value
            if v in ("spotlight", "cylinder"):
                kind = "spot"
            elif v == "parallel":
                kind = "parallel"
            elif v == "point_at":
                point_at = self.expression()
            elif v == "radius":
                radius = self.expression()
            elif v == "falloff":
                falloff = self.expression()
            elif v == "area_light":
                a = self.expression(); self.accept(",")
                b = self.expression(); self.accept(",")
                self.expression(); self.accept(",")
                self.expression()
                size = f"max(vlength({a}), vlength({b})) / 2"
            elif v in ("adaptive", "tightness", "area_illumination", "fade_power",
                       "fade_distance", "jitter", "circular", "orient", "media_interaction",
                       "media_attenuation"):
                if v in ("jitter", "circular", "orient", "media_interaction", "media_attenuation",
                         "area_illumination"):
                    if self.at("on", "off", "true", "false", "yes", "no"):
                        self.next()
                    continue
                value = self.expression()
                if v == "fade_distance":
                    fade_d = value
                elif v == "fade_power":
                    fade_p = value
            elif v == "shadowless":
                shadowless = True
            elif v == "looks_like":
                self.expect("{")
                inner = None
                while not self.accept("}"):
                    if self.at(*SHAPES, *CSG, "object"):
                        inner = self.object()
                    else:
                        self.next()
                looks_like = inner
            elif v in ("translate", "rotate"):
                transforms.append((v, self.expression()))
            elif v == "projected_through":
                self.skip_block()
            else:
                if self.at("{"):
                    self.skip_block()
                self.note(f"{v} in light_source", t.line)
        for op, value in transforms:
            if op == "translate":
                loc = f"vec({loc}) + vec({value})"
            else:
                loc = f"vrotate({loc}, {value})"
        extra = ", shadowless=True" if shadowless else ""
        if kind == "parallel":
            self.emit(f"sun({loc}, {point_at or '(0, 0, 0)'}, color={color}, strength=pi{extra})")
            return
        power = f"{POV_LIGHT_POWER}"
        falloff_kw = ""
        if fade_d and fade_p:
            if fade_p.strip() in ("1", "1.0"):
                falloff_kw, power = ', falloff="linear"', f"{POV_LIGHT_POWER} * 2 * ({fade_d})"
            elif fade_p.strip() in ("2", "2.0"):
                falloff_kw, power = ', falloff="quadratic"', f"{POV_LIGHT_POWER} * 2 * ({fade_d}) ** 2"
        size_kw = f", size={size}" if size else ""
        if kind == "spot":
            f = falloff or "70"
            r = radius or "30"
            self.emit(f"spotlight({loc}, {point_at or '(0, 0, 0)'}, color={color}, power={power}, "
                      f"angle=2 * ({f}), blend=max(({f}) - ({r}), 0) / ({f}){size_kw}{falloff_kw}{extra})")
        else:
            self.emit(f"light({loc}, color={color}, power={power}{size_kw}{falloff_kw}{extra})")
        if looks_like:
            self.add_shape(f"union({looks_like}, no_shadow=True).translate({loc})")

    def background(self, line):
        self.expect("{")
        rgb, _, _ = self.color()
        self.expect("}")
        self.emit(f"background({rgb}, lighting=False)")

    def declared_use(self):
        """sky_sphere { S_Name }, fog { F_Name } or rainbow { R_Name }: calls the
        declared one (and skips what follows it). True if it was one."""
        t = self.peek()
        if t.kind != "id" or t.value in ("pigment", "distance", "color", "colour", "rgb",
                                         "fog_type", "angle", "width", "direction",
                                         "color_map", "colour_map", "emission"):
            return False
        self.next()
        self.emit(f"{py_name(t.value)}()")
        depth = 1  # skip the rest of the block
        while depth:
            n = self.next()
            if n.kind == "eof":
                break
            depth += {"{": 1, "}": -1}.get(n.value, 0)
        return True

    def rainbow(self, line):
        self.expect("{")
        if self.declared_use():
            return
        args, direction = {}, "vec(0, 0, 1)"
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            w = t.value
            if w == "direction":
                direction = self.expression()
            elif w in ("angle", "width"):
                args[w] = self.expression()
            elif w in ("color_map", "colour_map"):
                self.pos -= 1
                self.next()
                args["color_map"] = self.color_map()
            elif w in ("distance", "jitter", "up", "arc_angle", "falloff_angle"):
                self.expression()
                if w in ("arc_angle", "falloff_angle"):
                    self.approximate(f"rainbow {w} (a full ring)", t.line)
            else:
                if self.at("{"):
                    self.skip_block()
                self.note(f"{w} in rainbow", t.line)
        rest = "".join(f", {k}={v}" for k, v in args.items())
        self.emit(f"rainbow({direction}{rest})")

    def sky_sphere(self, line):
        self.expect("{")
        if self.declared_use():
            return
        emitted = False
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            if t.value == "pigment" and not emitted:
                expr, _, _ = self.pigment_block()
                m = re.match(r"gradient\((y|vec\(0, 1, 0\)), color_map=(\[.*\])", expr)
                if m:
                    self.emit(f"sky_sphere({m.group(2)}, lighting=False)")
                else:
                    self.note("this sky_sphere pigment (using its main colour)", t.line)
                    cm = re.search(r"color_map=\[\((.*?), (.*?)\)", expr)
                    color = cm.group(2) if cm else ("White" if "(" in expr else expr)
                    self.emit(f"background({color}, lighting=False)")
                emitted = True
            elif t.value == "pigment":
                self.pigment_block()
            elif t.value in ("translate", "rotate", "scale"):
                self.expression()
            elif t.value == "emission":
                self.color()
            else:
                self.skip_block()

    def fog(self, line):
        self.expect("{")
        if self.declared_use():
            return
        distance, color, kind, extra = "10", "Gray50", "1", {}
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            if t.value == "distance":
                distance = self.expression()
            elif t.value in ("color", "colour", "rgb", "rgbf", "rgbt", "rgbft"):
                self.pos -= 1
                color = self.color()[0]
            elif t.value == "fog_type":
                kind = self.expression()
            elif t.value in ("fog_offset", "fog_alt", "up"):
                extra[{"fog_offset": "ground", "fog_alt": "altitude"}.get(t.value, "up")] = \
                    self.expression()
            elif t.value in ("turbulence", "turb_depth", "omega", "lambda", "octaves"):
                self.expression()
                if t.value == "turbulence":
                    self.note("fog turbulence", t.line)
            else:
                self.skip_block()
        if kind.strip() == "2":
            extra.setdefault("ground", "0")
            rest = "".join(f", {k}={v}" for k, v in extra.items())
        else:
            rest = ""
        self.emit(f"fog({distance}, color={color}{rest})")

    def global_settings(self, line):
        self.expect("{")
        while not self.accept("}"):
            if self.inline_directive():
                continue
            t = self.next()
            if t.value == "assumed_gamma":
                value = self.constant(self.expression())
                self.gamma = float(value) if isinstance(value, (int, float)) else None
                continue
            if t.value == "radiosity":
                self.radiosity = True
            if t.value in ("radiosity", "photons", "subsurface", "mm_per_unit"):
                if self.at("{"):
                    self.skip_block()
                else:
                    self.expression()
                if t.value == "radiosity":
                    self.emit("# radiosity: Cycles always lights the scene with global illumination")
                elif t.value == "photons":
                    self.approximate("photons (glass and see-through shapes let light into "
                                     "their shadows instead)", t.line)
                continue
            if self.at("{"):
                self.skip_block()
            elif t.value in ("charset",):
                self.next()
            elif self.peek().kind != "eof" and not self.at("}"):
                self.amount()


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def converted_name(path):
    """scene.pov -> scene_pov.py, parts.inc -> parts_inc.py."""
    stem, ext = os.path.splitext(os.path.basename(path))
    return f"{stem}_{ext.lstrip('.').lower()}.py"


_INI_KEYS = {"initial_frame": int, "final_frame": int, "initial_clock": float,
             "final_clock": float, "cyclic_animation": bool, "width": int, "height": int}
_INI_SWITCHES = (("+kfi", "initial_frame"), ("+kff", "final_frame"), ("+ki", "initial_clock"),
                 ("+kf", "final_clock"), ("+w", "width"), ("+h", "height"))


def read_ini(pov_path):
    """Animation and image size from the .ini file beside a .pov (same name),
    as POV-Ray reads them: Final_Frame=60 or +KFF60 and the like."""
    stem = os.path.splitext(pov_path)[0]
    ini = next((stem + ext for ext in (".ini", ".INI", ".Ini") if os.path.isfile(stem + ext)),
               None)
    if not ini:
        return {}
    out = {}
    try:
        with open(ini, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return {}
    for raw in lines:
        line = raw.split(";")[0].strip()
        if "=" in line:
            key, _, value = line.partition("=")
            key = key.strip().lower()
            if key in _INI_KEYS:
                value = value.strip().lower()
                try:
                    out[key] = (value in ("on", "true", "yes", "1") if _INI_KEYS[key] is bool
                                else _INI_KEYS[key](float(value)))
                except ValueError:
                    pass
            continue
        for word in line.split():
            w = word.lower()
            if w in ("+kc", "kc"):
                out["cyclic_animation"] = True
                continue
            for prefix, key in _INI_SWITCHES:
                if w.startswith(prefix):
                    try:
                        out[key] = _INI_KEYS[key](float(w[len(prefix):]))
                    except ValueError:
                        pass
                    break
    if out:
        out["file"] = os.path.basename(ini)
    return out


def convert_file(path, texts=None, done=None, names=None, library=(), cache=None):
    """Convert a .pov file (and the .inc files it includes) to .py files beside them.

    texts maps paths to unsaved editor contents. Returns (main .py path, all
    POV-Ray files read) and raises PovError with .file set on errors.
    """
    texts = texts or {}
    done = done if done is not None else {}
    names = names if names is not None else {}  # path -> names the file declares
    path = os.path.abspath(path)
    if path in done:
        return done[path], set(done)
    folder = os.path.dirname(path)
    try:
        if path in texts:
            source = texts[path]
        else:
            with open(path, encoding="utf-8", errors="replace") as fh:
                source = fh.read()
    except OSError as exc:
        error = PovError(f"cannot read file: {exc.strerror}")
        error.file = path
        raise error from None

    def resolve(name):
        # Beside the file first, then POV-Ray's include folders (its Library_Path).
        for base in (folder, *library):
            full = os.path.normpath(os.path.join(base, name))
            if os.path.isfile(full):
                return full
        return None

    def include_names(inc):
        # Convert an included file first, so its names aren't taken as missing.
        convert_file(inc, texts, done, names, library, cache)
        return names.get(inc, set())

    def output(source):
        """Where a file's conversion goes: beside it, or in the cache for files
        from POV-Ray's include folders (which may not be writable)."""
        src_dir = os.path.dirname(source)
        if cache and any(os.path.normpath(src_dir).startswith(os.path.normpath(lib))
                         for lib in library):
            os.makedirs(cache, exist_ok=True)
            return os.path.join(cache, converted_name(source))
        return os.path.join(src_dir, converted_name(source))

    out = output(path)
    done[path] = out
    names[path] = set()
    try:
        conv = Converter(source, os.path.basename(path), resolve, include_names, output)
        conv.folder = os.path.dirname(out)
        if path.lower().endswith(".pov"):
            conv.ini = read_ini(path)
        code = conv.convert()
    except PovError as exc:
        exc.file = path
        raise
    names[path] = conv.declared_names()
    old = None
    if os.path.isfile(out):
        with open(out, encoding="utf-8") as fh:
            old = fh.read()
    if old != code:  # don't touch the file (and its time) when nothing changed
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(code)
    return out, set(done)
