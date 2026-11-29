"""Differential check against the parent of the Tuple change.

Outside one new acceptance, the working tree matches commit
``ac0cb375da3fe1906e3e3c8fced5a46f749fbd27`` (never ``HEAD``). The acceptance
is a list-valued bound on a path that ends in an index, every index on that
path lies inside the combined ``minItems``/``maxItems`` of its array, and the
addressed row is a fixed-length array of schemas whose type is exactly
``number`` or exactly ``integer``. The parent modules are executed from
``git show`` in memory. The test skips when that commit is not in the object
store, and it does not write into the worktree.

The coverage walker and the G8 unit walk must match the parent exactly.
A Tuple-free bridge may differ only by ``required: ["action"]`` on the step
input schema and by refusing a non-finite Python float with
``MHS.PROTOCOL.PARSE_ERROR``.
"""

from __future__ import annotations

import ast
import math
import random
import subprocess
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

import unittest

from tests.bridges import support

PARENT_COMMIT = "ac0cb375da3fe1906e3e3c8fced5a46f749fbd27"
SEED = 20261128
SEED_RICH = 98137
_LIMITS_PATH = "MHS/sdk/src/mhs/limits.py"
_GYM_PATH = "MHS/sdk/src/mhs/bridge/gymnasium.py"
_CHECK_PATH = "MHS/sdk/src/mhs/driver/check.py"


def repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def git_blob(commit: str, path: str) -> bytes | None:
    """The blob ``commit:path``, or None when the object store does not have it."""
    spec = f"{commit}:{path}"
    probe = subprocess.run(
        ["git", "-C", str(repo_root()), "cat-file", "-e", spec],
        capture_output=True,
    )
    if probe.returncode != 0:
        return None
    return subprocess.check_output(["git", "-C", str(repo_root()), "show", spec])


def _skip_reason(commit: str, path: str) -> str:
    return (
        f"commit {commit} is not in the object store (a shallow clone has no {commit}:{path}); "
        "the parent differential was skipped"
    )


def load_limits(commit: str) -> Any | None:
    """Execute ``limits.py`` from ``commit`` in memory. None when the blob is absent."""
    source = git_blob(commit, _LIMITS_PATH)
    if source is None:
        return None
    name = "_mhs_limits_" + commit[:12]
    module = types.ModuleType(name)
    module.__file__ = f"<git {commit}:{_LIMITS_PATH}>"
    sys.modules[name] = module  # Python 3.14 dataclasses look the module up while the class body runs
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def load_gym(commit: str, limits_module: Any) -> Any | None:
    """Execute ``gymnasium.py`` from ``commit``, bound to ``limits_module``.

    ``mhs.limits`` is swapped only while the blob runs, then restored. The
    loaded class keeps the limits module it imported.
    """
    source = git_blob(commit, _GYM_PATH)
    if source is None:
        return None
    import mhs

    saved_module = sys.modules.get("mhs.limits")
    saved_attr = getattr(mhs, "limits", None)
    sys.modules["mhs.limits"] = limits_module
    mhs.limits = limits_module
    name = "_mhs_gym_" + commit[:12]
    module = types.ModuleType(name)
    module.__file__ = f"<git {commit}:{_GYM_PATH}>"
    module.__package__ = "mhs.bridge"
    sys.modules[name] = module
    try:
        exec(compile(source, module.__file__, "exec"), module.__dict__)
    finally:
        if saved_module is not None:
            sys.modules["mhs.limits"] = saved_module
        else:
            sys.modules.pop("mhs.limits", None)
        if saved_attr is not None:
            mhs.limits = saved_attr
    return module


def load_schema_numbers(commit: str) -> Callable[..., None] | None:
    """The parent ``_schema_numbers`` function, taken from the blob.

    The whole ``check.py`` module imports the driver stack. Only the walk is
    loaded, so the comparison does not construct a second stack and does not
    write a file.
    """
    source = git_blob(commit, _CHECK_PATH)
    if source is None:
        return None
    tree = ast.parse(source)
    node = next(
        item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == "_schema_numbers")
    wrapper = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(wrapper)
    namespace: dict[str, Any] = {"Mapping": Mapping, "Any": Any}
    exec(compile(wrapper, f"<git {commit}:{_CHECK_PATH}:_schema_numbers>", "exec"), namespace)
    return namespace["_schema_numbers"]


@dataclass(frozen=True)
class LimitCase:
    name: str
    schema: dict[str, Any]
    rules: dict[str, Any]
    payloads: tuple[Any, ...]


@dataclass(frozen=True)
class GymCase:
    name: str
    build: Callable[[], Any]
    valid: Any
    invalid: tuple[Any, ...]


def _plain(bound: Any) -> Any:
    if isinstance(bound, list):
        return tuple(_plain(item) for item in bound)
    return bound


def limit_view(module: Any, case: LimitCase) -> tuple:
    try:
        effective = module.compile_limits(case.schema, [("binding", case.rules)])
    except module.LimitConfigError as exc:
        return ("refuse", exc.rule)
    checks = []
    for sample in case.payloads:
        checks.append(tuple(sorted(
            (item.path, item.kind, _plain(item.bound)) for item in module.check(sample, effective))))
    return ("compile", tuple(checks))


def _expand(root: Mapping[str, Any], node: Any, depth: int = 0) -> list[dict[str, Any]]:
    """``node`` plus the ``$ref`` and ``allOf`` schemas it points at. Independent of the compiler."""
    if not isinstance(node, dict) or depth > 32:
        return []
    out = [node]
    ref = node.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/"):
        target: Any = root
        for raw in [part for part in ref[1:].split("/") if part]:
            key = raw.replace("~1", "/").replace("~0", "~")
            target = target.get(key) if isinstance(target, dict) else None
        out.extend(_expand(root, target, depth + 1))
    branches = node.get("allOf")
    if isinstance(branches, list):
        for branch in branches:
            out.extend(_expand(root, branch, depth + 1))
    return out


def _schema_types(node: Mapping[str, Any]) -> set[str]:
    declared = node.get("type")
    if isinstance(declared, str):
        return {declared}
    if isinstance(declared, list):
        return {item for item in declared if isinstance(item, str)}
    return set()


def _is_array_schema(node: Mapping[str, Any]) -> bool:
    types = _schema_types(node)
    return "array" in types or (not types and ("items" in node or "prefixItems" in node))


def _fixed_length(node: Mapping[str, Any]) -> int | None:
    prefix = node.get("prefixItems")
    if isinstance(prefix, list) and node.get("items") is False:
        return len(prefix)
    low, high = node.get("minItems"), node.get("maxItems")
    if isinstance(low, int) and not isinstance(low, bool) and low == high:
        return low
    return None


def _keyword_int(node: Mapping[str, Any], key: str) -> int | None:
    value = node.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _tight(nodes: list[dict[str, Any]], key: str) -> int | None:
    values = [item for node in nodes if (item := _keyword_int(node, key)) is not None]
    if not values:
        return None
    return max(values) if key == "minItems" else min(values)


def _step(root: Mapping[str, Any], nodes: list[dict[str, Any]], token: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for node in nodes:
        if isinstance(token, str):
            properties = node.get("properties")
            if isinstance(properties, dict) and isinstance(properties.get(token), dict):
                found.extend(_expand(root, properties[token]))
            continue
        if not _is_array_schema(node):
            continue
        length = _fixed_length(node)
        if isinstance(token, int) and not isinstance(token, bool) and length is not None and token >= length:
            continue
        prefix = node.get("prefixItems")
        if (isinstance(token, int) and not isinstance(token, bool) and isinstance(prefix, list)
                and token < len(prefix) and isinstance(prefix[token], dict)):
            found.extend(_expand(root, prefix[token]))
        elif isinstance(node.get("items"), dict):
            found.extend(_expand(root, node["items"]))
    return found


def _at(schema: Mapping[str, Any], tokens: tuple[Any, ...]) -> list[dict[str, Any]]:
    nodes = _expand(schema, schema)
    for token in tokens:
        nodes = _step(schema, nodes, token)
        if not nodes:
            return []
    return nodes


def _exact_numeric(nodes: list[dict[str, Any]]) -> bool:
    declared: list[str] = []
    for node in nodes:
        if _is_array_schema(node):
            return False
        raw = node.get("type")
        if raw is None:
            continue
        if raw not in ("number", "integer"):
            return False
        declared.append(raw)
    return bool(declared) and all(item == declared[0] for item in declared)


def _indexed_numeric_acceptance(module: Any, case: LimitCase) -> bool:
    """True when ``case`` is the one new acceptance.

    The walk below is not the compiler's helper. A shared bug cannot mark one
    of the three counterexample families as this acceptance.
    """
    if len(case.rules) != 1:
        return False
    path, rule = next(iter(case.rules.items()))
    if not isinstance(rule, dict):
        return False
    lists = [rule[key] for key in ("min", "max") if isinstance(rule.get(key), list)]
    if not lists or any(len(item) != len(lists[0]) for item in lists):
        return False
    try:
        tokens = module.parse_path(path)
    except module.LimitConfigError:
        return False
    if not tokens or isinstance(tokens[-1], bool) or not isinstance(tokens[-1], int):
        return False
    if any(token is module.WILDCARD for token in tokens):
        return False
    size = len(lists[0])
    for index, token in enumerate(tokens):
        if isinstance(token, bool) or not isinstance(token, int):
            continue
        nodes = _at(case.schema, tokens[:index])
        if not nodes:
            return False
        high = _tight(nodes, "maxItems")
        low = _tight(nodes, "minItems")
        if high is None or token < 0 or token >= high:
            return False
        if low is not None and low > high:
            return False
    row = _at(case.schema, tokens)
    if not row:
        return False
    merged: dict[str, Any] = {}
    for node in reversed(row):
        merged.update(node)
    length = _fixed_length(merged)
    if length is None or length != size:
        return False
    row_max = _tight(row, "maxItems")
    row_min = _tight(row, "minItems")
    if row_max is not None and row_max != length:
        return False
    if row_min is not None and row_min != length:
        return False
    return all(_exact_numeric(_step(case.schema, row, position)) for position in range(length))


def classify_limit(parent: Any, current: Any, case: LimitCase) -> str:
    """``same``, ``allowed``, or a description of a regression."""
    parent_view = limit_view(parent, case)
    current_view = limit_view(current, case)
    if parent_view == current_view:
        return "same"
    if (parent_view[0] == "refuse" and parent_view[1] == "array-bound-length"
            and current_view[0] == "compile" and _indexed_numeric_acceptance(current, case)):
        return "allowed"
    return f"parent={parent_view[0]}:{parent_view[1] if parent_view[0] == 'refuse' else 'compile'} current={current_view}"


def _compiled(module: Any, case: LimitCase) -> Any | None:
    try:
        return module.compile_limits(case.schema, [("binding", case.rules)])
    except module.LimitConfigError:
        return None


def classify_coverage(parent: Any, current: Any, case: LimitCase) -> str:
    """Identical leaf sets. Unlimited leaves are compared only when both sides compile.

    An accepted indexed vector changes the rule set, so its unlimited set can
    differ without the walker differing. The walker itself is the parent walker.
    """
    parent_leaves = parent.numeric_leaf_paths(case.schema)
    current_leaves = current.numeric_leaf_paths(case.schema)
    if parent_leaves != current_leaves:
        return f"leaves differ parent={parent_leaves!r} current={current_leaves!r}"
    parent_rules = _compiled(parent, case)
    current_rules = _compiled(current, case)
    if parent_rules is not None and current_rules is not None:
        parent_open = parent.unlimited_numeric_leaves(parent_rules)
        current_open = current.unlimited_numeric_leaves(current_rules)
        if parent_open != current_open:
            return f"unlimited differ parent={parent_open!r} current={current_open!r}"
    return "same"


def _payloads(*samples: Any) -> tuple[Any, ...]:
    return samples


def _explicit_limit_cases() -> list[LimitCase]:
    number = {"type": "number"}
    vector = {"type": "array", "minItems": 2, "maxItems": 2, "items": number}
    samples = _payloads({"a": [0, 1]}, {"a": [1, 2]}, {"a": [3, 0]}, {"a": [0]}, {"a": ["x", 0]}, {"a": [0, 1, 2]})
    index_samples = _payloads(
        {"a": [[0, 0]]}, {"a": [[1, 2]]}, {"a": [[3, 0]]}, {"a": [[0]]}, {"a": ["x"]}, {"a": [[0, 0, 0]]},
    )
    defs = {"n": number, "i": {"type": "integer"}}
    return [
        LimitCase("untyped-items-vector", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2, "items": {},
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("untyped-second-prefix", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "prefixItems": [number, {"minimum": 0}], "items": False,
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("number-then-array", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "prefixItems": [number, {"type": "array", "items": number}], "items": False,
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("number-then-object", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "prefixItems": [number, {"type": "object", "properties": {"x": number}}], "items": False,
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("scalar-past-maxitems", {"type": "object", "properties": {"a": {
            "type": "array", "maxItems": 1, "items": number,
        }}}, {"a[1]": {"max": 1}}, _payloads({"a": [0]}, {"a": [5]}, {"a": [0, 1]}, {"a": "x"})),
        LimitCase("vector-past-maxitems", {"type": "object", "properties": {"a": {
            "type": "array", "maxItems": 1, "items": vector,
        }}}, {"a[1]": {"max": [1, 2]}}, index_samples),
        LimitCase("allof-vector-past-combined-maxitems", {"type": "object", "properties": {"a": {
            "type": "array", "allOf": [{"maxItems": 1}, {"items": vector}],
        }}}, {"a[1]": {"max": [1, 2]}}, index_samples),
        LimitCase("allof-tighter-than-node", {"type": "object", "properties": {"a": {
            "type": "array", "maxItems": 5, "allOf": [{"maxItems": 1}], "items": vector,
        }}}, {"a[1]": {"max": [1, 2]}}, index_samples),
        LimitCase("allof-vector-within-bound", {"type": "object", "properties": {"a": {
            "type": "array", "allOf": [{"maxItems": 1}, {"items": vector}],
        }}}, {"a[0]": {"max": [1, 2]}}, index_samples),
        LimitCase("items-ref-vector", {"type": "object", "$defs": defs, "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2, "items": {"$ref": "#/$defs/n"},
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("items-allof-vector", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2, "items": {"allOf": [number]},
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("prefix-ref-vector", {"type": "object", "$defs": defs, "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "prefixItems": [{"$ref": "#/$defs/n"}, {"$ref": "#/$defs/i"}], "items": False,
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("index-ref-vector", {"type": "object", "$defs": defs, "properties": {"a": {
            "type": "array", "minItems": 1, "maxItems": 1,
            "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"$ref": "#/$defs/n"}},
        }}}, {"a[0]": {"max": [1, 2]}}, index_samples),
        LimitCase("mixed-whole-array", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "prefixItems": [number, {"type": "array", "minItems": 1, "maxItems": 1, "items": number}],
            "items": False,
        }}}, {"a": {"max": [1, 2]}}, samples),
        LimitCase("mixed-index", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 1, "maxItems": 1, "items": {
                "type": "array", "minItems": 2, "maxItems": 2,
                "prefixItems": [number, {"type": "array", "items": number}], "items": False,
            },
        }}}, {"a[0]": {"max": [1, 2]}}, index_samples),
        LimitCase("wildcard-vector", {"type": "object", "properties": {"a": {
            "type": "object", "allOf": [{"type": "array", "minItems": 2, "maxItems": 2, "items": vector}],
        }}}, {"a[*]": {"max": [1, 2]}}, index_samples),
        LimitCase("wildcard-scalar", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 2, "maxItems": 2, "items": number,
        }}}, {"a[*]": {"max": 1}}, samples),
        LimitCase("scalar-field", {"type": "object", "properties": {"a": number}},
                  {"a": {"min": 0, "max": 1}}, _payloads({"a": 0}, {"a": 1}, {"a": 5}, {"a": "x"}, {"a": [0]})),
        LimitCase("wrong-length-whole", {"type": "object", "properties": {"a": vector}},
                  {"a": {"max": [1]}}, samples),
        # Round 4's three families. The parent refuses each. A compiler that
        # accepts one is a regression, not the new acceptance.
        LimitCase("earlier-index-past-allof-maxitems", {"type": "object", "properties": {"a": {
            "type": "array",
            "allOf": [{"maxItems": 1}, {"items": {
                "type": "array", "minItems": 1, "maxItems": 1, "items": {
                    "type": "array", "minItems": 1, "maxItems": 1, "items": number,
                },
            }}],
        }}}, {"a[1][0]": {"max": [1]}}, _payloads({"a": [[[0]]]}, {"a": [[[3]]]})),
        LimitCase("prefix-longer-than-maxitems", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 1, "maxItems": 1,
            "items": {
                "type": "array", "maxItems": 1,
                "prefixItems": [number, number], "items": False,
            },
        }}}, {"a[0]": {"max": [1, 2]}}, index_samples),
        LimitCase("union-position-vector", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 1, "maxItems": 1, "items": {
                "type": "array", "minItems": 2, "maxItems": 2,
                "prefixItems": [{"type": ["number", "string"]}, number], "items": False,
            },
        }}}, {"a[0]": {"max": [1, 2]}}, index_samples),
        LimitCase("union-list-of-one", {"type": "object", "properties": {"a": {
            "type": "array", "minItems": 1, "maxItems": 1,
            "items": {"type": "array", "minItems": 1, "maxItems": 1, "items": {"type": ["number"]}},
        }}}, {"a[0]": {"max": [1]}}, index_samples),
    ]


def _schema(rng: random.Random, depth: int) -> dict[str, Any]:
    if depth >= 3 or rng.randrange(10) < 4:
        return rng.choice((
            {"type": "number"},
            {"type": "integer"},
            {},
            {"minimum": 0},
            {"$ref": "#/$defs/n"},
            {"allOf": [{"type": "number"}]},
            {"type": "string"},
        ))
    roll = rng.randrange(3)
    if roll == 0:
        length = rng.randint(1, 3)
        style = rng.randrange(4)
        if style == 0:
            return {"type": "array", "minItems": length, "maxItems": length, "items": _schema(rng, depth + 1)}
        if style == 1:
            return {
                "minItems": length, "maxItems": length,
                "prefixItems": [_schema(rng, depth + 1) for _ in range(length)],
                "items": False, "type": "array",
            }
        if style == 2:
            return {"type": "array", "maxItems": 1, "items": _schema(rng, depth + 1)}
        return {"type": "array", "minItems": length, "maxItems": length, "items": {}}
    if roll == 1:
        props = {name: _schema(rng, depth + 1) for name in ("p", "q")[: rng.randint(1, 2)]}
        node: dict[str, Any] = {"properties": props}
        if rng.randrange(2):
            node["type"] = "object"
        return node
    return {"allOf": [_schema(rng, depth + 1), _schema(rng, depth + 1)]}


def _random_limit_cases(count: int) -> list[LimitCase]:
    rng = random.Random(SEED)
    payloads = _payloads(
        {"a": 0}, {"a": 1}, {"a": 5}, {"a": "x"}, {"a": [0, 1]}, {"a": [5, 0]}, {"a": [0]},
        {"a": [0, 1, 2]}, {"a": [[0, 1]]}, {"a": [[5, 0]]}, {"a": {"p": 0}}, {"a": {"p": 5}}, {"a": None},
    )
    cases = []
    paths = ("a", "a[0]", "a[1]", "a[*]", "a.p", "a[0][0]")
    bounds = (1, 0, [1, 2], [1], [0, 0])
    for index in range(count):
        schema = {
            "$defs": {"n": {"type": "number"}, "i": {"type": "integer"}},
            "type": "object", "properties": {"a": _schema(rng, 0)},
        }
        path = rng.choice(paths)
        key = "max" if rng.randrange(2) else "min"
        cases.append(LimitCase(f"random-{index}", schema, {path: {key: rng.choice(bounds)}}, payloads))
    return cases


def _rich_schema(rng: random.Random, depth: int) -> dict[str, Any]:
    """A second grammar: combinators the first generator never emits."""
    atoms = (
        {"type": "number"},
        {"type": "integer"},
        {"type": ["number", "string"]},
        {"type": ["number", "integer"]},
        {"type": ["number"]},
        {"const": 1},
        {"enum": [0, 1, "x"]},
        {"exclusiveMinimum": 0},
        {"type": "number", "exclusiveMinimum": 0},
        {},
        {"$ref": "#/$defs/n"},
        {"$ref": "#/$defs/m"},
        {"anyOf": [{"type": "number"}, {"type": "string"}]},
        {"oneOf": [{"type": "integer"}, {"const": 0}]},
        {"allOf": [{"type": "number"}, {"exclusiveMinimum": 0}]},
        {"type": "string"},
    )
    if depth >= 3 or rng.randrange(10) < 4:
        return rng.choice(atoms)
    roll = rng.randrange(5)
    if roll == 0:
        length = rng.randint(1, 3)
        inner = _rich_schema(rng, depth + 1)
        if rng.randrange(3) == 0:
            inner = {"type": "array", "minItems": length, "maxItems": length, "items": inner}
        style = rng.randrange(3)
        if style == 0:
            return {"type": "array", "minItems": length, "maxItems": length, "items": inner}
        if style == 1:
            return {
                "type": "array", "minItems": length, "maxItems": length,
                "prefixItems": [_rich_schema(rng, depth + 1) for _ in range(length)],
                "items": False,
            }
        return {"type": "array", "maxItems": 1, "items": inner,
                "allOf": [{"maxItems": rng.choice((1, length))}]}
    if roll == 1:
        props = {name: _rich_schema(rng, depth + 1) for name in ("p", "q")[: rng.randint(1, 2)]}
        node: dict[str, Any] = {"properties": props, "additionalProperties": rng.choice((False, {"type": "number"}))}
        if rng.randrange(2):
            node["type"] = "object"
        return node
    if roll == 2:
        return {"anyOf": [_rich_schema(rng, depth + 1), _rich_schema(rng, depth + 1)]}
    if roll == 3:
        return {"oneOf": [_rich_schema(rng, depth + 1), {"const": rng.choice((0, 1, "x"))}]}
    return {"allOf": [_rich_schema(rng, depth + 1), _rich_schema(rng, depth + 1)]}


def _rich_limit_cases(count: int) -> list[LimitCase]:
    rng = random.Random(SEED_RICH)
    payloads = _payloads(
        {"a": 0}, {"a": 1}, {"a": 5}, {"a": "x"}, {"a": [0, 1]}, {"a": [5, 0]}, {"a": [0]},
        {"a": [[0, 1]]}, {"a": [[5, 0]]}, {"a": {"p": 0, "extra": 1}}, {"a": None}, {"a": [1, "x"]},
    )
    paths = ("a", "a[0]", "a[1]", "a[*]", "a.p", "a[0][0]", "a[1][0]", "a[0].p")
    bounds = (1, 0, [1, 2], [1], [0, 0], [1, 2, 3])
    cases = []
    for index in range(count):
        schema = {
            "$defs": {"n": {"type": "number"}, "i": {"type": "integer"}, "m": {"$ref": "#/$defs/n"}},
            "type": "object", "properties": {"a": _rich_schema(rng, 0)},
        }
        path = rng.choice(paths)
        key = "max" if rng.randrange(2) else "min"
        cases.append(LimitCase(f"rich-{index}", schema, {path: {key: rng.choice(bounds)}}, payloads))
    return cases


def limit_cases() -> list[LimitCase]:
    return _explicit_limit_cases() + _random_limit_cases(80) + _rich_limit_cases(80)


class _Tuple:
    def __init__(self, spaces: Any) -> None:
        self.spaces = tuple(spaces)


class _MultiDiscrete:
    def __init__(self, nvec: list[int]) -> None:
        self.nvec = list(nvec)


class _MultiBinary:
    def __init__(self, n: int) -> None:
        self.n = int(n)
        self.shape = (self.n,)


class _Text:
    def __init__(self, max_length: int = 8) -> None:
        self.max_length = max_length


class _Env:
    def __init__(self, space: Any) -> None:
        self.action_space = space
        self.observation_space = support.Box([-1.0], [1.0])
        self.actions: list[Any] = []
        self.resets = 0

    def reset(self, seed: Any = None, options: Any = None) -> tuple[list[float], dict[str, Any]]:
        self.resets += 1
        return [0.0], {}

    def step(self, action: Any) -> tuple[list[float], float, bool, bool, dict[str, Any]]:
        self.actions.append(action)
        return [0.0], 0.0, False, False, {}


def _kind(name: str) -> Any:
    if name == "discrete":
        return support.Discrete(3)
    if name == "box-bounded":
        return support.Box([-1.0], [1.0])
    if name == "box-unbounded":
        return support.Box([float("-inf")], [float("inf")])
    if name == "multidiscrete":
        return _MultiDiscrete([2, 3])
    if name == "multibinary":
        return _MultiBinary(2)
    return _Text(8)


def _valid_action(name: str) -> Any:
    if name == "discrete":
        return 1
    if name in ("box-bounded", "box-unbounded"):
        return [0.25]
    if name == "multidiscrete":
        return [0, 1]
    if name == "multibinary":
        return [1, 0]
    return "abc"


def _invalid_action(name: str) -> Any:
    if name == "discrete":
        return 9
    if name == "box-bounded":
        return [5.0]
    if name == "box-unbounded":
        return "no"
    if name == "multidiscrete":
        return [0, 9]
    if name == "multibinary":
        return [2, 0]
    return {"no": 1}


def gym_cases() -> list[GymCase]:
    kinds = ("discrete", "box-bounded", "box-unbounded", "multidiscrete", "multibinary", "text")
    cases = []
    for name in kinds:
        if name == "discrete":
            cases.append(GymCase(name, lambda: support.Discrete(3), {"index": 1}, ({"index": 9}, {"index": "no"})))
        elif name == "box-bounded":
            cases.append(GymCase(
                name, lambda: support.Box([-1.0], [1.0]), {"values": [0.25]},
                ({"values": [5.0]}, {"values": [0.0, 0.0]}, {"values": ["no"]})))
        elif name == "box-unbounded":
            cases.append(GymCase(
                name, lambda: support.Box([float("-inf")], [float("inf")]), {"values": [0.25]},
                ({"values": ["no"]}, {"values": [0.0, 0.0]})))
        elif name == "multidiscrete":
            cases.append(GymCase(
                name, lambda: _MultiDiscrete([2, 3]), {"values": [0, 1]},
                ({"values": [0, 9]}, {"values": [0]})))
        elif name == "multibinary":
            cases.append(GymCase(
                name, lambda: _MultiBinary(2), {"values": [1, 0]},
                ({"values": [2, 0]}, {"values": [1]})))
        else:
            cases.append(GymCase("text", lambda: _Text(8), {"value": "abc"}, ({"value": 1},)))
    cases.append(GymCase(
        "dict-label-text", lambda: support.Dict({"label": _Text(8)}), {"label": "abc"}, (["abc"],)))
    long_key = "k" + ("a" * 250)
    cases.append(GymCase(
        "long-unbounded-box-key",
        lambda: support.Dict({long_key: support.Box([float("-inf")], [float("inf")])}),
        {long_key: [0.25]},
        ({long_key: "no"},),
    ))
    cases.append(GymCase(
        "alias-key", lambda: support.Dict({"a-b": support.Discrete(3)}),
        {"mhs_key_0": 1}, ({"mhs_key_0": 9}, {"a-b": 1})))
    cases.append(GymCase(
        "ordinary-key", lambda: support.Dict({"velocity": support.Discrete(3)}),
        {"velocity": 1}, ({"velocity": 9},)))
    cases.append(GymCase(
        "nested-dict",
        lambda: support.Dict({"outer": support.Dict({"inner": support.Discrete(2)})}),
        {"outer": {"inner": 1}},
        ({"outer": {"inner": 4}},),
    ))
    cases.append(GymCase(
        "dict-of-box-and-text",
        lambda: support.Dict({"label": _Text(8), "gain": support.Box([-1.0], [1.0])}),
        {"label": "abc", "gain": [0.0]},
        ({"label": "abc", "gain": [5.0]},),
    ))
    cases.append(GymCase(
        "box-nonfinite",
        lambda: support.Box([-1.0], [1.0]),
        {"values": [0.0]},
        ({"values": [float("nan")]}, {"values": [float("inf")]}, {"values": [float("-inf")]}),
    ))
    rng = random.Random(SEED)
    for index in range(8):
        left = rng.choice(kinds)
        right = rng.choice(kinds)
        captured = (left, right)

        def build(pair: tuple[str, str] = captured) -> Any:
            return support.Dict({"left": _kind(pair[0]), "right": _kind(pair[1])})

        valid = {"left": _valid_action(left), "right": _valid_action(right)}
        invalid = ({"left": _invalid_action(left), "right": _valid_action(right)},)
        cases.append(GymCase(f"dict-{index}-{left}-{right}", build, valid, invalid))
    return cases


def _publish(bridge_cls: Any, space: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    env = _Env(space)
    bridge = bridge_cls(env=env, env_origin="parent-diff")
    try:
        return bridge.action_schema(), bridge.action_limits(), bridge.step_input_schema()
    finally:
        bridge.close()


def _step_schema_delta(parent: Mapping[str, Any], current: Mapping[str, Any]) -> str | None:
    """None when equal. ``required`` when the only difference is ``required: ["action"]``."""
    if parent == current:
        return None
    parent_rest = {key: value for key, value in parent.items() if key != "required"}
    current_rest = {key: value for key, value in current.items() if key != "required"}
    if parent_rest != current_rest:
        return "schema"
    parent_required = parent.get("required")
    current_required = current.get("required")
    if current_required == ["action"] and not parent_required:
        return "required"
    return "schema"


def _has_plain_non_finite(value: Any) -> bool:
    if type(value) is float:
        return not math.isfinite(value)
    if type(value) is dict:
        return any(_has_plain_non_finite(item) for item in value.values())
    if type(value) is list or type(value) is tuple:
        return any(_has_plain_non_finite(item) for item in value)
    return False


def _outcome(bridge_cls: Any, space: Any, action: Any) -> tuple[str, Any]:
    env = _Env(space)
    bridge = bridge_cls(env=env, env_origin="parent-diff")
    try:
        try:
            bridge.call("cap.world.step.v1", {"ticks": 1, "action": action})
        except Exception as exc:
            return ("error", getattr(exc, "code", type(exc).__name__))
        return ("ok", env.actions[-1])
    finally:
        bridge.close()


def classify_gym(parent_cls: Any, current_cls: Any, case: GymCase) -> str:
    parent_schema, parent_limits, parent_step = _publish(parent_cls, case.build())
    current_schema, current_limits, current_step = _publish(current_cls, case.build())
    if parent_schema != current_schema:
        return f"action schema differs parent={parent_schema!r} current={current_schema!r}"
    if parent_limits != current_limits:
        return f"limits differ parent={parent_limits!r} current={current_limits!r}"
    step_delta = _step_schema_delta(parent_step, current_step)
    if step_delta == "schema":
        return f"step schema differs parent={parent_step!r} current={current_step!r}"
    for action in (case.valid, *case.invalid):
        parent_result = _outcome(parent_cls, case.build(), action)
        current_result = _outcome(current_cls, case.build(), action)
        if parent_result == current_result:
            continue
        if _has_plain_non_finite(action) and current_result == ("error", "MHS.PROTOCOL.PARSE_ERROR"):
            continue
        return f"call {action!r} parent={parent_result!r} current={current_result!r}"
    return "same"


def g8_cases() -> list[tuple[str, dict[str, Any]]]:
    cases: list[tuple[str, dict[str, Any]]] = [
        ("untyped-gain-beside-prefix", {
            "properties": {"gain": {"type": "number"}},
            "prefixItems": [{"type": "integer", "x-mhs-unit": "1"}],
            "items": False,
        }),
        ("typed-number-with-items", {"type": "number", "items": {"type": "integer"}}),
        ("typed-object-with-prefix", {
            "type": "object", "prefixItems": [{"type": "integer"}], "items": False,
            "properties": {"gain": {"type": "number"}},
        }),
        ("typed-array", {
            "type": "array", "prefixItems": [{"type": "integer"}, {"type": "number"}], "items": False,
        }),
        ("untyped-items-and-properties", {
            "items": {"type": "number"}, "properties": {"gain": {"type": "integer"}},
        }),
    ]
    rng = random.Random(SEED)
    atoms = (
        {"type": "number"},
        {"type": "integer"},
        {"type": "number", "x-mhs-unit": "1"},
        {},
        {"type": "string"},
    )
    for index in range(24):
        props = {name: rng.choice(atoms) for name in ("gain", "bias")[: rng.randint(0, 2)]}
        prefix = [rng.choice(atoms) for _ in range(rng.randint(0, 2))]
        node: dict[str, Any] = {}
        if rng.randrange(2):
            node["type"] = rng.choice(("object", "array", "number", "integer"))
        if props:
            node["properties"] = props
        if prefix:
            node["prefixItems"] = prefix
            if rng.randrange(2):
                node["items"] = False
        if rng.randrange(2):
            node["items"] = rng.choice(atoms)
        cases.append((f"random-{index}", node))
    return cases


def classify_g8(parent_fn: Callable[..., None], current_fn: Callable[..., None], schema: Mapping[str, Any]) -> str:
    parent: list[tuple[str, str, bool]] = []
    current: list[tuple[str, str, bool]] = []
    parent_fn(schema, "root", parent)
    current_fn(schema, "root", current)
    if sorted(parent) != sorted(current):
        return f"unit walk differs parent={sorted(parent)!r} current={sorted(current)!r}"
    return "same"


class ParentLimitsDifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.parent = load_limits(PARENT_COMMIT)
        if cls.parent is None:
            raise unittest.SkipTest(_skip_reason(PARENT_COMMIT, _LIMITS_PATH))

    def test_the_corpus_is_large_enough_and_names_the_recorded_shapes(self) -> None:
        names = [case.name for case in limit_cases()]
        self.assertGreaterEqual(len(names), 170)
        self.assertGreaterEqual(sum(1 for name in names if name.startswith("rich-")), 80)
        for required in (
            "untyped-items-vector", "untyped-second-prefix", "scalar-past-maxitems",
            "vector-past-maxitems", "allof-vector-past-combined-maxitems",
            "items-ref-vector", "items-allof-vector", "index-ref-vector", "mixed-whole-array",
            "earlier-index-past-allof-maxitems", "prefix-longer-than-maxitems",
            "union-position-vector", "union-list-of-one",
        ):
            self.assertIn(required, names)

    def test_limits_match_the_parent_except_the_indexed_numeric_vector(self) -> None:
        from mhs import limits as current

        failures = []
        allowed = []
        coverage = []
        cases = limit_cases()
        for case in cases:
            kind = classify_limit(self.parent, current, case)
            if kind == "allowed":
                allowed.append(case.name)
            elif kind != "same":
                failures.append(f"{case.name}: {kind}")
            walked = classify_coverage(self.parent, current, case)
            if walked != "same":
                coverage.append(f"{case.name}: {walked}")
        self.assertEqual(failures, [])
        self.assertEqual(coverage, [])
        self.assertIn("index-ref-vector", allowed)
        self.assertIn("allof-vector-within-bound", allowed)
        refused = (
            "untyped-items-vector", "untyped-second-prefix", "number-then-array",
            "scalar-past-maxitems", "vector-past-maxitems", "allof-vector-past-combined-maxitems",
            "items-ref-vector", "mixed-whole-array", "wildcard-vector",
            "earlier-index-past-allof-maxitems", "prefix-longer-than-maxitems",
            "union-position-vector", "union-list-of-one",
        )
        by_name = {item.name: item for item in cases}
        for name in refused:
            self.assertEqual(classify_limit(self.parent, current, by_name[name]), "same", name)
            self.assertFalse(_indexed_numeric_acceptance(current, by_name[name]), name)
        for name in allowed:
            self.assertTrue(_indexed_numeric_acceptance(current, by_name[name]), name)


class ParentGymnasiumDifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        limits_module = load_limits(PARENT_COMMIT)
        if limits_module is None:
            raise unittest.SkipTest(_skip_reason(PARENT_COMMIT, _LIMITS_PATH))
        cls.parent = load_gym(PARENT_COMMIT, limits_module)
        if cls.parent is None:
            raise unittest.SkipTest(_skip_reason(PARENT_COMMIT, _GYM_PATH))

    def test_tuple_free_spaces_match_the_parent(self) -> None:
        from mhs.bridge.gymnasium import GymnasiumBridge

        cases = gym_cases()
        self.assertGreaterEqual(len(cases), 15)
        names = [case.name for case in cases]
        self.assertIn("dict-label-text", names)
        self.assertIn("long-unbounded-box-key", names)
        self.assertIn("box-nonfinite", names)
        failures = []
        for case in cases:
            kind = classify_gym(self.parent.GymnasiumBridge, GymnasiumBridge, case)
            if kind != "same":
                failures.append(f"{case.name}: {kind}")
        self.assertEqual(failures, [])
        nonfinite = next(case for case in cases if case.name == "box-nonfinite")
        self.assertEqual(
            _outcome(GymnasiumBridge, nonfinite.build(), nonfinite.invalid[0]),
            ("error", "MHS.PROTOCOL.PARSE_ERROR"),
        )
        _schema, _limits_doc, step = _publish(GymnasiumBridge, nonfinite.build())
        self.assertEqual(step.get("required"), ["action"])


class ParentUnitWalkDifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        walk = load_schema_numbers(PARENT_COMMIT)
        if walk is None:
            raise unittest.SkipTest(_skip_reason(PARENT_COMMIT, _CHECK_PATH))
        # A function stored on the class would bind as a method and gain a self argument.
        cls.walk = staticmethod(walk)

    def test_the_unit_walk_matches_the_parent(self) -> None:
        from mhs.driver.check import _schema_numbers

        cases = g8_cases()
        self.assertGreaterEqual(len(cases), 20)
        self.assertIn("untyped-gain-beside-prefix", [name for name, _schema in cases])
        failures = []
        for name, schema in cases:
            kind = classify_g8(self.walk, _schema_numbers, schema)
            if kind != "same":
                failures.append(f"{name}: {kind}")
        self.assertEqual(failures, [])
        gain = next(schema for name, schema in cases if name == "untyped-gain-beside-prefix")
        found: list[tuple[str, str, bool]] = []
        _schema_numbers(gain, "value", found)
        self.assertIn(("value.gain", "number", False), found)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
