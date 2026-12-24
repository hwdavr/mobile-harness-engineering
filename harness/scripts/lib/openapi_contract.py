"""Read sharedContracts/openapi.yaml and compare an app's API client with it.

The YAML reader is dependency-free and covers the subset the contract uses: block mappings and sequences,
one-line [a, b] lists, quoted and plain one-line scalars, and | or > text. Anything else raises ContractError.

An app's client model comes from its adapter's api_client_model():
  {"operations": [{"method", "path", "query": {name: type or None}, "request": type or None,
                   "response": type or None, "where"}],
   "dtos": {name: {"where", "fields": {wire name: {"type", "absent_ok", "null_ok", "sends"}}}},
   "unresolved": [message]}
A type is {"type": "string" | "integer" | "number" | "boolean"}, {"type": "array", "items": type}, or
{"type": "dto", "name": name}; a 32-bit integer also has "bits": 32. absent_ok / null_ok: decoding accepts a
missing / null value. sends: what encoding can produce, from "value", "null", and "omit".
"""

from __future__ import annotations

import re
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
COMPOSITION = ("allOf", "oneOf", "anyOf", "not", "additionalProperties", "patternProperties")
_KEY = re.compile(r'(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'#\[\]{},&*!|>%@`][^#]*?))\s*:(?:\s+(.*))?$')
_TRAILING_COMMENT = re.compile(r"""^("[^"]*"|'[^']*'|[^"'].*?|)(?:(?:^|\s+)#.*)?$""")


class ContractError(Exception):
    pass


# --- YAML subset ----------------------------------------------------------------

def _scalar(text: str, where: str):
    text = text.strip()
    if text[:1] in "\"'":
        if len(text) < 2 or text[-1] != text[0]:
            raise ContractError(f"{where}: unsupported multi-line or trailing text after a quoted value")
        return text[1:-1]
    if text.startswith("["):
        if not text.endswith("]"):
            raise ContractError(f"{where}: a [list] must be on one line")
        inner = text[1:-1].strip()
        return [_scalar(item, where) for item in inner.split(",")] if inner else []
    if text[:1] in "{&*!%@`":
        raise ContractError(f"{where}: unsupported YAML syntax '{text[:20]}'")
    if text in ("null", "~", ""):
        return None
    if text in ("true", "false"):
        return text == "true"
    return int(text) if re.fullmatch(r"-?\d+", text) else text


def parse_yaml(text: str, source: str = "openapi.yaml"):
    lines = []
    for number, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise ContractError(f"{source}:{number}: tab indentation")
        lines.append((number, len(raw) - len(raw.lstrip(" ")), raw.strip()))

    def skip(i):
        while i < len(lines) and (not lines[i][2] or lines[i][2].startswith("#")):
            i += 1
        return i

    def value(i, indent, rest, where, in_sequence=False):
        """The value after 'key:' or '- ': inline text, a text block, or a nested block."""
        rest = _TRAILING_COMMENT.sub(r"\1", rest or "")
        if rest and rest[0] in "|>":
            body = []
            while i < len(lines) and (not lines[i][2] or lines[i][1] > indent):
                body.append(lines[i][2])
                i += 1
            return "\n".join(body).strip(), i
        if rest:
            j = skip(i)
            if j < len(lines) and lines[j][1] > indent:
                raise ContractError(f"{source}:{lines[j][0]}: unexpected indentation (multi-line plain text is not supported)")
            return _scalar(rest, where), i
        j = skip(i)
        if j < len(lines) and (lines[j][1] > indent or (not in_sequence and lines[j][1] == indent and lines[j][2].startswith("- "))):
            return block(j, lines[j][1])
        return None, i

    def block(i, indent):
        result = None
        while True:
            i = skip(i)
            if i >= len(lines) or lines[i][1] < indent:
                return result, i
            number, at, content = lines[i]
            where = f"{source}:{number}"
            if at > indent:
                raise ContractError(f"{where}: unexpected indentation")
            if content == "-" or content.startswith("- "):
                if result is None:
                    result = []
                if not isinstance(result, list):
                    raise ContractError(f"{where}: list item inside a mapping")
                rest = content[1:].strip()
                if rest and _KEY.match(rest):
                    inner = indent + len(content) - len(content[1:].lstrip())
                    lines[i] = (number, inner, rest)
                    item, i = block(i, inner)
                else:
                    item, i = value(i + 1, indent, rest, where, in_sequence=True)
                result.append(item)
                continue
            match = _KEY.match(content)
            if not match:
                raise ContractError(f"{where}: expected 'key: value'")
            if result is None:
                result = {}
            if not isinstance(result, dict):
                return result, i
            key = next(group for group in match.groups()[:3] if group is not None)
            if key in result:
                raise ContractError(f"{where}: duplicate key '{key}'")
            result[key], i = value(i + 1, indent, match.group(4), where)

    start = skip(0)
    if start == len(lines):
        raise ContractError(f"{source}: empty")
    data, end = block(start, lines[start][1])
    if skip(end) != len(lines):
        raise ContractError(f"{source}:{lines[skip(end)][0]}: unexpected content")
    return data


# --- contract -------------------------------------------------------------------

def path_key(path: str) -> str:
    """/v1/items/{itemID} -> /v1/items/{}: parameter names do not matter."""
    return re.sub(r"\{[^}]*\}", "{}", path)


class Contract:
    def __init__(self, path: Path):
        if not Path(path).is_file():
            raise ContractError(f"API contract not found: {path}")
        self.data = parse_yaml(Path(path).read_text(encoding="utf-8"), Path(path).name)
        if not isinstance(self.data, dict) or not self.data.get("paths"):
            raise ContractError(f"{path} defines no paths")
        self.operations = {}
        for route, item in self.data["paths"].items():
            for method in METHODS:
                if method in item:
                    operation = dict(item[method])
                    operation["parameters"] = [self.resolve(p) for p in (item.get("parameters") or []) + (operation.get("parameters") or [])]
                    self.operations[(method.upper(), path_key(route))] = operation

    def resolve(self, node):
        seen = set()
        while isinstance(node, dict) and "$ref" in node:
            ref = node["$ref"]
            if ref in seen or not ref.startswith("#/"):
                raise ContractError(f"unsupported $ref {ref}")
            seen.add(ref)
            node = self.data
            for part in ref[2:].split("/"):
                if not isinstance(node, dict) or part not in node:
                    raise ContractError(f"$ref {ref} does not resolve")
                node = node[part]
        return node

    def schema(self, node) -> tuple[dict, set, bool]:
        """(resolved schema, its types without null, whether null is allowed)."""
        schema = self.resolve(node)
        used = [key for key in COMPOSITION if key in schema]
        if used:
            raise ContractError(f"schema uses {', '.join(used)}, which this check does not support")
        declared = schema.get("type", "object" if "properties" in schema else None)
        types = set(declared if isinstance(declared, list) else [declared])
        types = {"null" if item is None and isinstance(declared, list) else item for item in types}
        if None in types:
            raise ContractError("a schema has no type")
        return schema, types - {"null"}, "null" in types or bool(schema.get("nullable"))

    def json_body(self, node):
        content = (self.resolve(node) or {}).get("content") or {}
        return (content.get("application/json") or {}).get("schema")

    def success_schema(self, operation):
        for status, response in (operation.get("responses") or {}).items():
            if str(status).startswith("2") and self.json_body(response):
                return self.json_body(response)
        return None


# --- comparison -----------------------------------------------------------------

class Report:
    """mismatches: the app contradicts the contract. risks: it can, depending on a value at runtime."""

    def __init__(self):
        self.mismatches, self.risks, self.unresolved, self.used = [], [], [], set()

    def add(self, bucket: list, message: str):
        if message not in bucket:
            bucket.append(message)


def describe(app_type: dict) -> str:
    if app_type["type"] == "array":
        return f"array of {describe(app_type['items'])}"
    return app_type.get("name", app_type["type"])


def compare_type(contract: Contract, model: dict, node, app_type: dict, where: str, sending: bool, report: Report, stack=()):
    schema, types, _ = contract.schema(node)
    kind = app_type["type"]
    if kind == "dto":
        if "object" not in types:
            report.add(report.mismatches, f"{where}: the app uses {app_type['name']}, the contract has {'/'.join(sorted(types))}")
        elif (app_type["name"], id(schema)) not in stack:
            compare_dto(contract, model, schema, app_type["name"], where, sending, report, (*stack, (app_type["name"], id(schema))))
    elif kind == "array":
        if "array" not in types:
            report.add(report.mismatches, f"{where}: the app uses {describe(app_type)}, the contract has {'/'.join(sorted(types))}")
        else:
            compare_type(contract, model, schema["items"], app_type["items"], f"{where}[]", sending, report, stack)
    else:
        # A wider receiver is fine: an integer fits a number.
        accepted = types | ({"integer"} if sending and "number" in types else set())
        fits = kind in accepted or (not sending and kind == "number" and "integer" in types)
        if not fits:
            report.add(report.mismatches, f"{where}: the app uses {kind}, the contract has {'/'.join(sorted(types))}")
        elif not sending and app_type.get("bits") == 32 and schema.get("format") == "int64":
            report.add(report.risks, f"{where}: the app reads an int64 into 32 bits")


def compare_dto(contract, model, schema, name, where, sending, report, stack):
    properties, required = schema.get("properties") or {}, set(schema.get("required") or [])
    dto = model["dtos"].get(name)
    if dto is None:
        report.add(report.unresolved, f"{where}: {name} has no readable declaration")
        return
    for field, spec in dto["fields"].items():
        at = f"{where} {name}.{field}"
        if field not in properties:
            if sending and "omit" in spec["sends"]:
                report.add(report.risks, f"{at}: not in the contract; sent whenever it is set")
            else:
                report.add(report.mismatches, f"{at}: not in the contract")
            continue
        _, _, nullable = contract.schema(properties[field])
        if sending:
            if "null" in spec["sends"] and not nullable:
                report.add(report.risks, f"{at}: can be sent as null, which the contract does not allow")
            if "omit" in spec["sends"] and field in required:
                report.add(report.risks, f"{at}: required by the contract, but left out when it is null")
        else:
            if field not in required and not spec["absent_ok"]:
                report.add(report.mismatches, f"{at}: the contract may leave it out, but decoding then fails")
            if nullable and not spec["null_ok"]:
                report.add(report.mismatches, f"{at}: the contract may return null, but decoding then fails")
        compare_type(contract, model, properties[field], spec["type"], at, sending, report, stack)
    if sending:
        for field in sorted(required - set(dto["fields"])):
            report.add(report.mismatches, f"{where} {name}: never sends '{field}', which the contract requires")


def reached_dtos(model: dict) -> set:
    reached, queue = set(), [t for op in model["operations"] for t in (op["request"], op["response"]) if t]
    while queue:
        item = queue.pop()
        if item["type"] == "array":
            queue.append(item["items"])
        elif item["type"] == "dto" and item["name"] not in reached:
            reached.add(item["name"])
            queue += [spec["type"] for spec in model["dtos"].get(item["name"], {"fields": {}})["fields"].values()]
    return reached


def compare(contract: Contract, model: dict) -> Report:
    report = Report()
    report.unresolved += model["unresolved"]
    if not model["operations"]:
        report.add(report.unresolved, "no API calls found; the client reader no longer matches the app")
    routes = {path for _, path in contract.operations}
    for op in model["operations"]:
        key = (op["method"], path_key(op["path"]))
        label = f"{op['method']} {op['path']} ({op['where']})"
        operation = contract.operations.get(key)
        if operation is None:
            known = sorted(method for method, path in contract.operations if path == key[1])
            detail = f"the contract only has {', '.join(known)} on this path" if key[1] in routes else "path not in the contract"
            report.add(report.mismatches, f"{label}: {detail}")
            continue
        report.used.add(key)
        try:
            compare_operation(contract, model, operation, op, label, report)
        except ContractError as error:
            report.add(report.unresolved, f"{label}: {error}")
    for name in sorted(set(model["dtos"]) - reached_dtos(model)):
        report.add(report.unresolved, f"{model['dtos'][name]['where']}: {name} is not used by any call this check can read")
    return report


def compare_operation(contract, model, operation, op, label, report):
    query = {p["name"]: p for p in operation["parameters"] if p.get("in") == "query"}
    for name, app_type in op["query"].items():
        if name not in query:
            report.add(report.mismatches, f"{label} ?{name}: query parameter not in the contract")
        elif app_type:
            compare_type(contract, model, query[name]["schema"], app_type, f"{label} ?{name}", True, report)
    for name, parameter in query.items():
        if parameter.get("required") and name not in op["query"]:
            report.add(report.mismatches, f"{label}: never sends the required query parameter '{name}'")
    body = contract.resolve(operation.get("requestBody"))
    body_schema = contract.json_body(body) if body else None
    if op["request"] and body_schema is None:
        report.add(report.mismatches, f"{label}: sends a body, but the contract has none")
    elif op["request"]:
        compare_type(contract, model, body_schema, op["request"], f"{label} request", True, report)
    elif body and body.get("required"):
        report.add(report.mismatches, f"{label}: sends no body, but the contract requires one")
    if op["response"]:
        success = contract.success_schema(operation)
        if success is None:
            report.add(report.mismatches, f"{label}: reads a JSON body, but the contract returns none")
        else:
            compare_type(contract, model, success, op["response"], f"{label} response", False, report)
