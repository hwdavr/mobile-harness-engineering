"""Find interactive Compose views that have no testTag of their own.

The unit is a view, not a file. A view passes when its own modifier sets a tag. When it takes its
modifier from a parameter, every use of that composable must set the tag instead, and so on up. What
cannot be followed is reported, never passed. Works on parsed KotlinFile objects; the token-based
parser has no types, so names are resolved by the file first and then by the whole source root.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

CONTROLS = {
    "Button", "TextButton", "OutlinedButton", "ElevatedButton", "FilledTonalButton",
    "IconButton", "FilledIconButton", "FilledTonalIconButton", "OutlinedIconButton", "IconToggleButton",
    "FloatingActionButton", "SmallFloatingActionButton", "LargeFloatingActionButton", "ExtendedFloatingActionButton",
    "Chip", "AssistChip", "FilterChip", "InputChip", "SuggestionChip",
    "Switch", "Checkbox", "TriStateCheckbox", "RadioButton", "Slider", "RangeSlider",
    "DropdownMenu", "DropdownMenuItem", "ExposedDropdownMenuBox", "NavigationBarItem", "NavigationRailItem", "Tab",
    "BasicTextField", "TextField", "OutlinedTextField",
}
GESTURES = {"clickable", "combinedClickable", "selectable", "toggleable", "triStateToggleable", "detectTapGestures"}
HANDLERS = {"onClick", "onLongClick", "onCheckedChange", "onValueChange"}
# A line that starts with one of these continues the expression above it.
CONTINUATIONS = {".", "?.", "?:", "&&", "||", "+", "-", "*", "/", "=", "==", "!=", "else", "as", "in", "is", "{", ")", "]", ","}


@dataclass(frozen=True)
class Call:
    """A call with its argument list. `Name { … }` has no list, so its range is empty."""

    name: str
    name_index: int
    open_index: int
    close_index: int


@dataclass(frozen=True)
class Problem:
    source: object
    token_index: int
    message: str
    origins: frozenset  # files whose change can cause this problem


class _File:
    def __init__(self, source) -> None:
        self.source = source
        self.tokens = source.tokens
        self.calls = [Call(c.name, c.name_index, c.open_index, c.close_index) for c in source.calls]
        for index in range(len(self.tokens) - 1):
            token = self.tokens[index]
            before = self.tokens[index - 1].text if index else ""
            if (token.kind == "identifier" and self.tokens[index + 1].text == "{"
                    and before not in {"fun", "class", "object", "interface", ":", "->", "by"}):
                self.calls.append(Call(token.text, index, index, index))
        self.ends = {f.name_index: self.function_end(f) for f in source.functions}
        self.views = sorted((c for c in self.calls if c.name[:1].isupper()), key=lambda c: c.open_index)

    def function_end(self, function) -> int:
        """The parser ends an expression body at its first line; follow the whole expression."""
        if function.body_open is not None or function.parameter_close is None:
            return function.body_end
        for index in range(function.parameter_close + 1, function.body_end + 1):
            if index < len(self.tokens) and self.tokens[index].text == "=":
                return self.expression_end(index + 1)
        return function.body_end

    def functions(self, index: int) -> list:
        """Functions around a token, innermost first."""
        found = [f for f in self.source.functions if f.body_start <= index <= self.ends[f.name_index]]
        return sorted(found, key=lambda f: f.body_start, reverse=True)

    def view_at(self, index: int) -> Optional[Call]:
        found = None
        for call in self.views:
            if call.open_index >= index:
                break
            if index < call.close_index:
                found = call
        return found

    def in_semantics(self, index: int) -> bool:
        """`semantics { onClick { … } }` makes a view a button for a screen reader without a gesture."""
        depth = 0
        for i in range(index - 1, 0, -1):
            text = self.tokens[i].text
            if text in {")", "]", "}"}:
                depth += 1
            elif text in {"(", "[", "{"}:
                if depth == 0:
                    if text != "{":
                        return False
                    before = self.tokens[i - 1]
                    call = next((c for c in self.source.calls if c.close_index == i - 1), None) if before.text == ")" else None
                    return (call.name if call else before.text) in {"semantics", "clearAndSetSemantics"}
                depth -= 1
        return False

    def parameters(self, function) -> dict[str, tuple[int, int]]:
        """Parameters of type Modifier, with the token range of their type and default."""
        result: dict[str, tuple[int, int]] = {}
        if function.parameter_open is None or function.parameter_close is None:
            return result
        start, depth = function.parameter_open + 1, 0
        for index in range(start, function.parameter_close + 1):
            text = self.tokens[index].text
            depth += (text in "([{<") - (text in ")]}>") if len(text) == 1 else 0
            if index == function.parameter_close or (text == "," and depth == 0):
                colon = next((i for i in range(start, index) if self.tokens[i].text == ":"), None)
                if colon and colon + 1 < index and self.tokens[colon + 1].text == "Modifier":
                    result[self.tokens[colon - 1].text] = (colon + 1, index)
                start = index + 1
        return result

    def returns_modifier(self, function) -> bool:
        receiver = [t.text for t in self.tokens[function.keyword_index:function.name_index]]
        if function.parameter_close is None:
            return False
        after = [t.text for t in self.tokens[function.parameter_close + 1:function.parameter_close + 3]]
        return after == [":", "Modifier"] or (receiver[-2:] == ["Modifier", "."] and after[:1] == ["="])

    def initializer(self, prop) -> tuple[int, int]:
        """The parser runs a local value to the end of its block; an identifier search needs its real end."""
        if prop.initializer_start is None:
            return prop.name_index, prop.name_index
        return prop.initializer_start, self.expression_end(prop.initializer_start)

    def expression_end(self, start: int) -> int:
        depth, index = 0, start
        while index < len(self.tokens):
            text = self.tokens[index].text
            if depth == 0 and index > start and self.tokens[index].line > self.tokens[index - 1].line \
                    and text not in CONTINUATIONS and self.tokens[index - 1].text not in CONTINUATIONS - {")", "]"}:
                break
            if text in {"(", "[", "{"}:
                depth += 1
            elif text in {")", "]", "}"}:
                if depth == 0:
                    break
                depth -= 1
            elif text == ";" and depth == 0:
                break
            index += 1
        return index

    def mentions_tag(self, function) -> bool:
        return any(token.text == "testTag" for token in self.tokens[function.body_start:self.ends[function.name_index] + 1])

    def local_value(self, name: str, before: int):
        functions = self.functions(before)
        found = [p for p in self.source.properties if p.name == name and p.name_index < before and p.initializer_start is not None
                 and any(f.body_start < p.name_index <= self.ends[f.name_index] for f in functions)]
        return max(found, key=lambda p: p.name_index, default=None)


class TagCheck:
    def __init__(self, sources: Iterable) -> None:
        self.files = [_File(source) for source in sources]
        self.composables: dict[str, list] = defaultdict(list)
        self.classes = {node.name for file in self.files for node in file.source.classes}
        for file in self.files:
            for function in file.source.functions:
                if "Composable" in function.annotations or "androidx.compose.runtime.Composable" in function.annotations:
                    self.composables[function.name].append((file, function))
        self.problems: dict[tuple, Problem] = {}
        self.seen: set[tuple] = set()

    def run(self) -> list[Problem]:
        for file in self.files:
            for call in file.calls:
                if call.name in GESTURES or call.name in HANDLERS and file.in_semantics(call.name_index):
                    self.check_modifier(file, call, call.name, {file.source.path})
                elif self.is_control(file, call):
                    self.check_view(file, call, call.name, {file.source.path})
        return sorted(self.problems.values(), key=lambda p: (str(p.source.path), p.token_index))

    def is_control(self, file: _File, call: Call) -> bool:
        if not call.name[:1].isupper() or call.name in self.composables or call.name in self.classes:
            return False
        # A member such as `ElementType.Button(...)` is not a view.
        if call.name_index and file.tokens[call.name_index - 1].text in {".", "?."}:
            return False
        own = [i for i in range(call.open_index + 1, call.close_index) if file.view_at(i) == call]
        has_handler = any(file.tokens[i].text in HANDLERS and file.tokens[i + 1].text == "=" for i in own)
        composable = any((file, f) in self.composables[f.name] for f in file.functions(call.name_index) if f.name in self.composables)
        return has_handler or (call.name in CONTROLS and composable)

    def report(self, file: _File, index: int, message: str, origins: set) -> None:
        old = self.problems.get((file.source.path, index))
        origins = frozenset(origins | (old.origins if old else set()))
        self.problems[file.source.path, index] = Problem(file.source, index, message, origins)

    def check_view(self, file: _File, call: Call, control: str, origins: set) -> None:
        key = ("view", file.source.path, call.name_index, control, tuple(sorted(map(str, origins))))
        if key in self.seen:
            return
        self.seen.add(key)
        own = [i for i in range(call.open_index + 1, call.close_index) if file.view_at(i) == call]
        self.settle(file, call.name_index, call.name, control, self.trace(file, own, set()), origins)

    def settle(self, file: _File, index: int, name: str, control: str, state, origins: set) -> None:
        if state == "tagged":
            return
        if state is None:
            what = f"{name} is interactive" if name == control else f"{name} holds an interactive {control}"
            self.report(file, index, f"{what} but has no Modifier.testTag(...) of its own", origins)
            return
        function, parameter = state
        self.check_uses(file, function, parameter, control, origins)

    def trace(self, file: _File, indexes: Sequence[int], visited: set):
        """'tagged', None, or the (function, parameter) that supplies the modifier."""
        tokens = file.tokens
        if any(tokens[i].text == "testTag" and tokens[i + 1].text in {"(", "="} for i in indexes):
            return "tagged"
        supplied = None
        for i in indexes:
            token = tokens[i]
            if not token.is_identifier or tokens[i + 1].text == "=" or tokens[i - 1].text in {".", "?."}:
                # A project function such as `Modifier.rowAction()` can carry the tag.
                if tokens[i - 1].text in {".", "?."} and self.helper_tags(token.text, visited):
                    return "tagged"
                continue
            value = file.local_value(token.text, i)
            if value and value.name_index not in visited:
                start, end = file.initializer(value)
                names = {tokens[n].text for n in range(start, end)}
                functions = file.functions(i)
                known = {"Modifier"} | {p for f in functions for p in file.parameters(f)}
                if names & known or any(file.local_value(n, start) for n in names):
                    inner = [n for n in range(start, end) if file.view_at(n) == file.view_at(start)]
                    state = self.trace(file, inner, visited | {value.name_index})
                    if state == "tagged":
                        return state
                    supplied = supplied or state
                continue
            for function in file.functions(i):
                if token.text in file.parameters(function):
                    supplied = supplied or (function, token.text)
                    break
        return supplied

    def helper_tags(self, name: str, visited: set) -> bool:
        for file in self.files:
            for function in file.source.functions:
                if function.name == name and file.returns_modifier(function):
                    mark = (file.source.path, function.name_index)
                    if mark in visited:
                        continue
                    if file.mentions_tag(function):
                        return True
        return False

    def check_uses(self, file: _File, function, parameter: str, control: str, origins: set) -> None:
        key = ("uses", file.source.path, function.name_index, control, tuple(sorted(map(str, origins))))
        if key in self.seen:
            return
        self.seen.add(key)
        start, end = file.parameters(function)[parameter]
        default_tagged = any(file.tokens[i].text == "testTag" for i in range(start, end))
        origins = origins | {file.source.path}
        private = "private" in {t.text for t in file.tokens[max(0, function.keyword_index - 4):function.keyword_index]}
        homes = [file] if private else self.files
        used = False
        for home in homes:
            for call in home.calls:
                if call.name != function.name or call.name_index == function.name_index:
                    continue
                # Another file's private composable of the same name is not this one.
                own = [f for h, f in self.composables[call.name] if h is home]
                if home is not file and own:
                    continue
                around = home.functions(call.name_index)
                if any("Preview" in name for f in around for name in f.annotations):
                    continue
                used = True
                if default_tagged and not self.passes_modifier(home, call, function, parameter):
                    continue
                self.check_view(home, call, control, origins)
        if not used:
            self.report(file, function.name_index,
                        f"{function.name} leaves the testTag of its {control} to its caller, but no caller was found", origins)

    @staticmethod
    def passes_modifier(file: _File, call: Call, function, parameter: str) -> bool:
        own = [i for i in range(call.open_index + 1, call.close_index) if file.view_at(i) == call]
        return any(file.tokens[i].text in {parameter, "Modifier"} for i in own)

    def check_modifier(self, file: _File, call: Call, control: str, origins: set) -> None:
        """An interactive modifier belongs to the view it is applied to."""
        view = file.view_at(call.name_index)
        functions = file.functions(call.name_index)
        value = max((p for p in file.source.properties if p.initializer_start is not None
                     and file.initializer(p)[0] <= call.name_index < file.initializer(p)[1]
                     and any(f.body_start < p.name_index for f in functions)), key=lambda p: p.name_index, default=None)
        if value and (view is None or value.name_index > view.open_index):
            start, end = file.initializer(value)
            if any(file.tokens[i].text == "testTag" and file.view_at(i) == view for i in range(start, end)):
                return
            limit = min(file.ends[functions[0].name_index], len(file.tokens) - 1)
            views = {file.view_at(i) for i in range(end, limit + 1)
                     if file.tokens[i].text == value.name and file.tokens[i].kind == "identifier"
                     and file.tokens[i - 1].text not in {".", "?."} and file.tokens[i + 1].text != "="}
            views.discard(view)
            if views and None not in views:
                for user in views:
                    self.check_view(file, user, control, origins)
                return
        elif view is not None and view.name not in self.classes:
            self.check_view(file, view, control, origins)
            return
        elif view is None and functions and file.returns_modifier(functions[0]):
            function = functions[0]
            if file.mentions_tag(function):
                return
            uses = [(home, other) for home in self.files for other in home.calls
                    if other.name == function.name and other.name_index != function.name_index]
            key = ("helper", file.source.path, function.name_index)
            if key in self.seen:
                return
            self.seen.add(key)
            for home, other in uses:
                self.check_modifier(home, other, control, origins | {file.source.path})
            if uses:
                return
        self.report(file, call.name_index, f"cannot tell which view this {control} belongs to; set the testTag where the view is built",
                    origins)
