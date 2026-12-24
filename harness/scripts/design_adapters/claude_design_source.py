"""Shared rules for Claude Design screens stored in `UX/claude-design/` (used by the freeze and layout scripts and
`check-ui-contract.py`).

A stored screen may contain plain markup, shared components (`<dc-import>`) and a trivial logic class that only
passes props through. Everything else is refused, so rendering an approved screen never runs its own code.
"""

import hashlib
import json
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

MANIFEST = "manifest.json"
RUNTIME = "support.js"
RUNTIME_CANVAS_PATH = "artifact-type/dc-runtime.js"
SCREEN_SUFFIX = ".dc.html"
SAFE_PATH = re.compile(r"(?!.*\.\.)[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*")
REFUSED_TAGS = {"x-import", "iframe", "object", "embed", "video", "audio", "canvas", "base", "foreignobject",
                "animate", "animatetransform", "animatemotion", "set", "select", "portal"}

COLOR_NAMES = set("""aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown
burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod
darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray
lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid
mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen
paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown royalblue
saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen""".split())
COLOR = re.compile(r"#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\([^()]*\)|(?<![\w-])[a-z]+(?![\w(-])", re.I)
COLORED = re.compile(r"--.*|(?:.*-)?color|background(?:-image)?|border(?:-(?:top|right|bottom|left|block|inline)(?:-(?:start|end))?)?"
                     r"|border-image|outline|box-shadow|text-shadow|text-decoration|fill|stroke|filter|column-rule", re.I)
COLOR_ATTRIBUTES = {"fill", "stroke", "stop-color", "flood-color", "lighting-color", "color", "bgcolor"}

LITERAL = r"(?:-?\d+(?:\.\d+)?|true|false|null|'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\")"
ENTRY = rf"\s*[A-Za-z_$][\w$]*\s*:\s*(?:this\.props\.[A-Za-z_$][\w$]*(?:\s*\?\?\s*{LITERAL})?|{LITERAL})\s*"
LOGIC = re.compile(rf"\s*class\s+Component\s+extends\s+DCLogic\s*\{{\s*(?:renderVals\s*\(\s*\)\s*\{{\s*return\s*"
                   rf"\{{(?:{ENTRY}(?:,{ENTRY})*,?)?\s*\}}\s*;?\s*\}}\s*)?\}}\s*;?\s*")


class DesignError(Exception):
    """The stored design is missing something, was changed, or uses a feature that is not supported."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class Stored:
    """The copied files of `UX/claude-design/`. `read` returns one only while it still matches the manifest."""

    def __init__(self, root):
        self.root, self.manifest = root.resolve(), load_manifest(root)
        self.hashes = {name: entry["sha256"] for name, entry in self.manifest["files"].items()}
        self.hashes |= {font["file"]: font["sha256"] for font in self.manifest["fonts"]}

    def read(self, path):
        file = (self.root / path).resolve()
        if path not in self.hashes or not file.is_relative_to(self.root) or not file.is_file():
            raise DesignError(f"{path} is used by the screen but is not stored; copy it with claude_design_freeze.py")
        data = file.read_bytes()
        if sha256(data) != self.hashes[path]:
            raise DesignError(f"{path} was changed after it was copied; edit the canvas and copy it again")
        return data


def load_manifest(folder):
    path = folder / MANIFEST
    if not path.is_file():
        raise DesignError(f"{path} is missing; copy the screens with claude_design_freeze.py first")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest["version"] != 1 or not isinstance(manifest["files"], dict) or not isinstance(manifest["fonts"], list):
            raise ValueError("expected version 1 with files and fonts")
    except (ValueError, KeyError, TypeError) as error:
        raise DesignError(f"{path} is not a valid manifest: {error}") from error
    return manifest


class _Scan(HTMLParser):
    def __init__(self, name):
        super().__init__(convert_charrefs=True)
        self.name, self.uses, self.imports, self.fonts, self.preview = name, set(), [], [], None
        self.runtime = self.logic = False
        self.colors, self.tokens, self.variables = [], {}, set()
        self._capture, self._text = None, ""

    def refuse(self, what):
        raise DesignError(f"{self.name} line {self.getpos()[0]}: {what} is not supported in an approved screen "
                          "(plain markup and shared components only)")

    def link(self, target):
        """Record a file the page loads; anything outside the folder is refused, except Google Fonts styles."""
        parts = urlsplit(target)
        if parts.scheme == "data":
            return
        if parts.scheme or parts.netloc:
            self.refuse(f"loading {target}")
        path = parts.path[2:] if parts.path.startswith("./") else parts.path.removeprefix("/")
        if not SAFE_PATH.fullmatch(path):
            self.refuse(f"file path {target!r}")
        self.uses.add(path)

    def handle_starttag(self, tag, attributes):
        attrs = {key: value or "" for key, value in attributes}
        if tag in REFUSED_TAGS:
            self.refuse(f"<{tag}>")
        for key, value in attrs.items():
            if key.startswith("on"):
                self.refuse(f"event handler {key}")
            if value.strip().lower().startswith("javascript:"):
                self.refuse("a javascript: link")
        if tag == "script":
            if attrs.get("src") == f"./{RUNTIME}" and len(attrs) == 1:
                self.runtime = True
                self.uses.add(RUNTIME)
            elif attrs.get("type") == "text/x-dc" and "data-dc-script" in attrs and "src" not in attrs:
                self.logic, self._capture, self._text = True, "script", ""
                try:
                    self.preview = json.loads(attrs.get("data-props") or "{}").get("$preview")
                except (ValueError, AttributeError):
                    self.refuse("a data-props value that is not JSON")
            else:
                self.refuse("an extra script")
        elif tag == "style":
            self._capture, self._text = "style", ""
        elif tag == "dc-import":
            name = attrs.get("name") or attrs.get("component", "")
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
                self.refuse(f"component name {name!r}")
            self.uses.add(name + SCREEN_SUFFIX)
            self.imports.append([name, attrs.get("data-node", "")])
            self.passed_colors(" ".join(value for key, value in attrs.items() if key != "style"))
        elif tag == "link":
            href = attrs.get("href", "")
            if urlsplit(href).netloc == "fonts.googleapis.com":
                self.fonts += requested_fonts(href)
            elif attrs.get("rel") == "stylesheet":
                self.link(href)
            elif attrs.get("rel") != "preconnect":
                self.refuse(f"<link rel={attrs.get('rel')!r}>")
        elif tag == "img":
            self.link(attrs.get("src", ""))
        elif tag in ("image", "use") and not (attrs.get("href") or attrs.get("xlink:href", "")).startswith("#"):
            self.refuse(f"<{tag}> with a file")
        if attrs.get("style"):
            self.css(attrs["style"])
        for key in COLOR_ATTRIBUTES & attrs.keys():
            self.declaration(key, attrs[key])

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        if self._capture:
            self._text += data

    def handle_endtag(self, tag):
        if tag != self._capture:
            return
        self._capture = None
        if tag == "style":
            self.css(self._text)
        elif not LOGIC.fullmatch(self._text):
            self.refuse("a logic class that does more than pass props to renderVals()")
        else:
            self.passed_colors(self._text)

    def passed_colors(self, text):
        """Colors given to a component as props end up in its styles."""
        self.colors += [match for match in COLOR.findall(text) if not match.isalpha()]

    def css(self, text):
        for target in css_urls(text):
            self.link(target)
        text = re.sub(r"/\*.*?\*/|url\([^)]*\)|\"[^\"]*\"|'[^']*'", " ", text, flags=re.S)
        for part in re.split(r"[;{}]", text):
            name, colon, value = part.partition(":")
            if colon and re.fullmatch(r"\s*[\w-]+\s*", name):
                self.declaration(name.strip(), value)

    def declaration(self, name, value):
        """Remember the colors a property is given, and the variables it defines or uses."""
        self.variables |= set(re.findall(r"var\(\s*(--[\w-]+)", value))
        found = []
        if COLORED.fullmatch(name):
            plain = re.sub(r"var\(\s*--[\w-]+", " ", value)
            found = [match for match in COLOR.findall(plain) if not match.isalpha() or match.lower() in COLOR_NAMES]
        if name.startswith("--"):
            self.tokens[name] = found
        if not (name.startswith("--") and self.name.endswith(".css")):
            self.colors += found


def css_urls(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    found = re.findall(r"url\(\s*(\"[^\"]*\"|'[^']*'|[^)\s]*)\s*\)|@import\s+(\"[^\"]*\"|'[^']*')", text, re.I)
    return [target for target in ((a or b).strip("\"'") for a, b in found) if target and not target.startswith("#")]


def scan(name, data):
    """Return what one stored file uses, or raise DesignError when it holds something unsupported."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise DesignError(f"{name} is not UTF-8 text") from None
    parser = _Scan(name)
    if name.endswith(SCREEN_SUFFIX):
        parser.feed(text)
        parser.close()
        if parser._capture:
            raise DesignError(f"{name} has an unclosed <{parser._capture}>")
        if not parser.runtime or not parser.logic:
            raise DesignError(f"{name} is not a complete Claude Design file (needs {RUNTIME} and its logic script)")
    elif name.endswith(".css"):
        parser.css(text)
    return parser


def used_files(screen, read):
    """All files a screen needs, itself included. `read(path)` returns bytes or raises DesignError."""
    pending, scans = [screen], {}
    while pending:
        path = pending.pop()
        if path in scans:
            continue
        data = read(path)
        scans[path] = scan(path, data) if path.endswith((SCREEN_SUFFIX, ".css")) else None
        if scans[path]:
            folder = path.rpartition("/")[0]
            for used in scans[path].uses:
                shared = used == RUNTIME or used.startswith("_blob/")
                pending.append(used if shared or not folder else f"{folder}/{used}")
    return scans


def base_color(text):
    """`#RRGGBB` of a hex or rgb() color without its opacity, or None when it is written another way."""
    digits = text.lstrip("#")
    if text.startswith("#") and len(digits) in (3, 4):
        return "#" + "".join(digit * 2 for digit in digits[:3]).upper()
    if text.startswith("#") and len(digits) in (6, 8):
        return "#" + digits[:6].upper()
    parts = re.fullmatch(r"rgba?\(\s*(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})\s*(?:[,/][^()]*)?\)", text, re.I)
    return "#{:02X}{:02X}{:02X}".format(*map(int, parts.groups())) if parts and max(map(int, parts.groups())) < 256 else None


def palette(visual_rules):
    """The colors the design system lists in visual-rules.md."""
    if not visual_rules.is_file():
        raise DesignError(f"{visual_rules} is missing; colors cannot be checked against the design system")
    return {color.upper() for color in re.findall(r"#[0-9A-Fa-f]{6}\b", visual_rules.read_text(encoding="utf-8"))}


def color_problems(scans, allowed):
    """[(file, color, problem)] for colors that do not come from the design system.

    Screens and components use variables (`var(--primary)`); only stylesheets define them, from listed colors.
    """
    problems = []
    defined = {name: colors for scan_ in scans.values() if scan_ for name, colors in scan_.tokens.items()}
    names = {}
    for name, colors in defined.items():
        if len(colors) == 1:
            names.setdefault(base_color(colors[0]), name)
    for file, scan_ in sorted(scans.items()):
        if not scan_:
            continue
        for color in dict.fromkeys(scan_.colors):
            token = names.get(base_color(color))
            clear = re.search(r"[,/]\s*[\d.]+%?\s*\)$", color) and color.count(",") != 2 or len(color) in (5, 9) and color[0] == "#"
            problems.append((file, color, "use a design-system variable" if not token else f"use var({token})" if not clear
                             else f"a see-through {token}: define a variable for it in a shared stylesheet"))
        if file.endswith(".css"):
            for name, colors in scan_.tokens.items():
                problems += [(file, color, f"{name} is not a color in visual-rules.md") for color in colors
                             if base_color(color) not in allowed]
        problems += [(file, f"var({name})", "no stored stylesheet defines it")
                     for name in sorted(scan_.variables - defined.keys())]
    return problems


def requested_fonts(href):
    """[(family, style, first weight, last weight)] from a Google Fonts css2 link."""
    fonts = []
    for item in parse_qs(urlsplit(href).query).get("family", []):
        family, _, spec = item.partition(":")
        axes, _, values = spec.partition("@")
        names = axes.split(",") if values else []
        for value in values.split(";") if values else [""]:
            axis = dict(zip(names, value.split(",")))
            first, _, last = axis.get("wght", "400").partition("..")
            if not (first.isdigit() and (last or first).isdigit()):
                raise DesignError(f"cannot read the font weights in {href}")
            fonts.append((family, "italic" if axis.get("ital") == "1" else "normal", int(first), int(last or first)))
    return fonts


def font_faces(requested, stored, origin):
    """CSS that supplies the requested Google Fonts from stored files, one face per requested weight.

    A face without a stored file points at a path that never loads: the screen is refused only if it uses it.
    """
    css = []
    for family, style, first, last in dict.fromkeys(requested):
        matches = []
        for font in stored:
            low, _, high = str(font["weight"]).partition(" ")
            low, high = int(low), int(high or low)
            if font["family"] == family and font["style"] == style and low <= last and high >= first:
                matches.append((max(low, first), min(high, last), f"/{font['file']}"))
        for low, high, file in matches or [(first, last, f"/__missing-font/{family}-{style}-{first}".replace(" ", "-"))]:
            weight = str(low) if low == high else f"{low} {high}"
            css.append(f'@font-face{{font-family:"{family}";font-style:{style};font-weight:{weight};src:url("{origin}{file}")}}')
    return "\n".join(css)
