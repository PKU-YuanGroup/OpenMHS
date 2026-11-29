"""Typed, bounded elements of a Gymnasium ``Tuple`` action space.

A ``Tuple`` used to be published as a fixed-length array with no element schema
and no limit.  The conformance synthesizer then built ``[None]``, the schema
accepted it, and ``int(None)`` failed inside the bridge after the check.
"""

from __future__ import annotations

import contextlib
import io
import json
import unittest
from pathlib import Path
from typing import Any

from tests.bridges import support

from mhs import limits as _limits
from mhs.bridge.gymnasium import GymnasiumBridge, _MAX_INDEXED_ELEMENTS, _MAX_SPACE_DEPTH
from mhs.conformance.inprocess import client_for
from mhs.conformance.synth import bindings_for, envelope_probes, valid_input
from mhs.driver.check import TOOL_LIMIT_BYTES, Gate, _g8_tool, _schema_numbers
from mhs.mcp import MCPProjection, _schema_unit, projection_tool_name
from mhs.reference_file import _field_entries
from mhs.schema import validate
from mhs.server import Capability, Device, Resource, SafetyEnvelope


class Tuple:
    """Duck-typed ``gymnasium.spaces.Tuple``."""

    def __init__(self, spaces) -> None:
        self.spaces = tuple(spaces)


class MultiDiscrete:
    """Duck-typed ``gymnasium.spaces.MultiDiscrete``."""

    def __init__(self, nvec) -> None:
        self.nvec = list(nvec)


class MultiBinary:
    """Duck-typed ``gymnasium.spaces.MultiBinary``."""

    def __init__(self, n: int) -> None:
        self.n = int(n)
        self.shape = (self.n,)


class Env:
    def __init__(self, space) -> None:
        self.action_space = space
        self.observation_space = support.Box([-1.0], [1.0])
        self.actions: list = []
        self.resets = 0

    def reset(self, seed=None, options=None):
        self.resets += 1
        return [0.0], {}

    def step(self, action):
        self.actions.append(action)
        return [0.0], 0.0, False, False, {}


def code_of(exc: BaseException | None) -> str | None:
    return getattr(exc, "code", None)


def chain(levels: int, leaf: Any) -> Any:
    space = leaf
    for _ in range(levels):
        space = Tuple([space])
    return space


def deepest(schema: dict[str, Any]) -> Any:
    node: Any = schema["properties"]["items"]
    while isinstance(node, dict) and node.get("type") == "array":
        if isinstance(node.get("items"), dict):
            node = node["items"]
        elif isinstance(node.get("prefixItems"), list) and node["prefixItems"]:
            node = node["prefixItems"][0]
        else:
            break
    return node


ORIGIN = "the fake backend .fake:TupleEnv"
# PROTO-001 and CORE-183: NaN and the infinities are not RFC 8259 JSON numbers.
# In-process params are MHS.PROTOCOL.PARSE_ERROR, before a schema type check and
# before any comparison with a bound, so CORE-044 (a non-finite value compared
# with a bound is ENVELOPE_VIOLATION) does not apply. One code for every space.
NON_FINITE = "MHS.PROTOCOL.PARSE_ERROR"


class TupleActionTests(unittest.TestCase):
    def bridge(self, space, **kwargs) -> tuple[GymnasiumBridge, Env]:
        env = Env(space)
        bridge = GymnasiumBridge(env=env, env_origin=ORIGIN, **kwargs)
        self.addCleanup(bridge.close)
        return bridge, env

    def reject(self, bridge: GymnasiumBridge, env: Env, action: Any, code: str) -> None:
        steps = len(env.actions)
        resets = env.resets
        with self.assertRaises(Exception) as caught:
            bridge.call("cap.world.step.v1", {"ticks": 1, "action": action})
        self.assertEqual(code_of(caught.exception), code)
        self.assertEqual(len(env.actions), steps)
        self.assertEqual(env.resets, resets)

    def published_limits(self, bridge: GymnasiumBridge) -> dict[str, Any]:
        schema = bridge.step_input_schema()
        schema["properties"]["ticks"]["description"] = "Transitions to advance."
        schema["properties"]["action"]["description"] = "Action for each tick."
        step = Capability(
            "cap.world.step.v1", "world",
            input_schema=schema, output_schema={"type": "object"},
            limits=bridge.action_limits(), verb="invoke",
        )
        fidelity = dict(support.FAKE_FIDELITY)
        fidelity["determinism"] = {"kind": "seeded", "seed_control": "parameter"}
        device = Device(
            device_id="sim/tuple", mode="simulated",
            resources=[Resource("world", kind="world.sim")],
            capabilities=[step], safety=SafetyEnvelope(risk_class="R1"),
            fidelity=fidelity, bridge=bridge,
        )
        harness = support.Harness(device)
        manifest = harness.rpc("mhs.devices.get", {"device_id": harness.device_id})
        entry = next(item for item in manifest["capabilities"] if item["capability_id"] == "cap.world.step.v1")
        return entry["x-mhs-effective-limits"]["limits"]

    def test_homogeneous_discrete_tuple_shares_one_items_schema(self) -> None:
        bridge, env = self.bridge(Tuple([support.Discrete(5), support.Discrete(5)]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertEqual(items["minItems"], 2)
        self.assertEqual(items["maxItems"], 2)
        self.assertNotIn("prefixItems", items)
        self.assertEqual(items["items"], {"type": "integer", "minimum": 0, "maximum": 4})
        limits = bridge.action_limits()
        self.assertEqual(sorted(limits), ["action.items[0]", "action.items[1]"])
        for path in limits:
            self.assertEqual(limits[path]["min"], 0)
            self.assertEqual(limits[path]["max"], 4)
            self.assertNotIn("source", limits[path])
            self.assertEqual(limits[path]["ref"], f"action_space of {ORIGIN}")
        served = self.published_limits(bridge)
        self.assertEqual(served["action.items[0]"]["min"], 0)
        self.assertEqual(served["action.items[0]"]["max"], 4)
        for action in (
            {"items": [None, 0]},
            {"items": ["no", 0]},
            {"items": [1.5, 0]},
            {"items": [0]},
            {"items": [0, 0, 0]},
        ):
            self.reject(bridge, env, action, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [5, 0]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.reject(bridge, env, {"items": [0, -1]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [1, 4]}})
        self.assertEqual(env.actions, [(1, 4)])
        self.assertIsInstance(env.actions[0][0], int)
        self.assertIsInstance(env.actions[0][1], int)

    def test_action_space_ref_marks_tuple_elements_upstream_code(self) -> None:
        bridge, _env = self.bridge(Tuple([support.Discrete(5)]), action_space_ref="rware/warehouse.py:255")
        rule = bridge.action_limits()["action.items[0]"]
        self.assertEqual((rule["source"], rule["ref"], rule["min"], rule["max"]),
                         ("upstream_code", "rware/warehouse.py:255", 0, 4))

    def test_heterogeneous_tuple_uses_prefix_items(self) -> None:
        box = support.Box([-1.0, -2.0], [1.0, 2.0])
        bridge, env = self.bridge(Tuple([support.Discrete(3), box]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertIs(items["items"], False)
        self.assertEqual(items["prefixItems"], [
            {"type": "integer", "minimum": 0, "maximum": 2},
            {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
        ])
        limits = bridge.action_limits()
        self.assertEqual(limits["action.items[0]"]["min"], 0)
        self.assertEqual(limits["action.items[0]"]["max"], 2)
        self.assertEqual(limits["action.items[1][0]"]["min"], -1.0)
        self.assertEqual(limits["action.items[1][0]"]["max"], 1.0)
        self.assertEqual(limits["action.items[1][1]"]["min"], -2.0)
        self.assertEqual(limits["action.items[1][1]"]["max"], 2.0)
        self.assertNotIn("action.items[1]", limits)
        served = self.published_limits(bridge)
        self.assertEqual(served["action.items[1][1]"]["max"], 2.0)
        self.reject(bridge, env, {"items": [None, [0.0, 0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": ["x", [0.0, 0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [1.5, [0.0, 0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [0, [0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [0]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [3, [0.0, 0.0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.reject(bridge, env, {"items": [1, [0.0, 3.0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [2, [0.5, -2.0]]}})
        native = env.actions[-1]
        self.assertIsInstance(native, tuple)
        self.assertIsInstance(native[0], int)
        self.assertEqual(native[0], 2)
        self.assertEqual(list(native[1]), [0.5, -2.0])

    def test_a_tuple_inside_a_dict_is_bounded_element_by_element(self) -> None:
        space = support.Dict({"move": Tuple([support.Discrete(3), support.Box([-1.0], [1.0])])})
        bridge, env = self.bridge(space)
        field = bridge.action_schema()["properties"]["move"]
        self.assertIs(field["items"], False)
        self.assertEqual(field["prefixItems"][0]["type"], "integer")
        self.assertEqual(field["prefixItems"][1]["minItems"], 1)
        limits = bridge.action_limits()
        self.assertEqual(sorted(limits), ["action.move[0]", "action.move[1]"])
        self.assertEqual(limits["action.move[0]"]["max"], 2)
        # A one-element box is uniform, so the indexed path carries a scalar bound.
        self.assertEqual(limits["action.move[1]"]["min"], -1.0)
        self.assertEqual(limits["action.move[1]"]["max"], 1.0)
        served = self.published_limits(bridge)
        self.assertEqual(served["action.move[0]"]["min"], 0)
        self.reject(bridge, env, {"move": [None, [0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"move": ["go", [0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"move": [1.5, [0.0]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"move": [1]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"move": [4, [0.0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.reject(bridge, env, {"move": [1, [2.0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"move": [1, [0.25]]}})
        native = env.actions[-1]["move"]
        self.assertIsInstance(native, tuple)
        self.assertEqual(native[0], 1)
        self.assertIsInstance(native[0], int)
        self.assertEqual(list(native[1]), [0.25])

    def test_a_nested_tuple_is_described_and_bounded_again(self) -> None:
        inner = Tuple([support.Discrete(3), support.Box([-1.0, -1.0], [1.0, 1.0])])
        bridge, env = self.bridge(Tuple([inner]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertNotIn("prefixItems", items)
        inner_schema = items["items"]
        self.assertIs(inner_schema["items"], False)
        self.assertEqual(inner_schema["prefixItems"][0]["maximum"], 2)
        self.assertEqual(inner_schema["prefixItems"][1]["maxItems"], 2)
        limits = bridge.action_limits()
        self.assertEqual(sorted(limits), ["action.items[0][0]", "action.items[0][1]"])
        # Both elements of the box share one bound, so the indexed rule is a scalar.
        self.assertEqual(limits["action.items[0][1]"]["max"], 1.0)
        self.assertEqual(limits["action.items[0][1]"]["min"], -1.0)
        served = self.published_limits(bridge)
        self.assertIn("action.items[0][0]", served)
        fields = {
            item["name"]: item for item in _field_entries(
                bridge.step_input_schema(),
                _limits.compile_limits(bridge.step_input_schema(),
                                       [_limits.LimitSource("bridge", bridge.action_limits())]),
            )
        }
        # The reference walk does not descend prefixItems. Limit paths are still listed.
        self.assertNotIn("action.items[0]", fields)
        self.assertEqual(fields["action.items[0][0]"]["type"], "integer")
        self.assertEqual(fields["action.items[0][1]"]["items_type"], "number")
        self.assertEqual(fields["action.items[0][1]"]["limit"]["max"], 1.0)
        self.reject(bridge, env, {"items": [[None, [0.0, 0.0]]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [["z", [0.0, 0.0]]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [[1.5, [0.0, 0.0]]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [[1, [0.0]]]}, "MHS.CAPABILITY.INPUT_INVALID")
        self.reject(bridge, env, {"items": [[3, [0.0, 0.0]]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.reject(bridge, env, {"items": [[1, [0.0, 4.0]]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [[2, [-1.0, 1.0]]]}})
        native = env.actions[-1]
        self.assertIsInstance(native, tuple)
        self.assertIsInstance(native[0], tuple)
        self.assertEqual(native[0][0], 2)
        self.assertIsInstance(native[0][0], int)
        self.assertEqual(list(native[0][1]), [-1.0, 1.0])

    def test_multidiscrete_and_multibinary_elements_keep_their_field_limits(self) -> None:
        bridge, env = self.bridge(Tuple([MultiDiscrete([2, 4]), MultiBinary(3)]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertIs(items["items"], False)
        self.assertEqual(items["prefixItems"][0]["items"]["type"], "integer")
        self.assertEqual(items["prefixItems"][0]["maxItems"], 2)
        self.assertEqual(items["prefixItems"][1]["items"], {"type": "integer", "minimum": 0, "maximum": 1})
        limits = bridge.action_limits()
        self.assertEqual(limits["action.items[0][0]"]["min"], 0)
        self.assertEqual(limits["action.items[0][0]"]["max"], 1)
        self.assertEqual(limits["action.items[0][1]"]["min"], 0)
        self.assertEqual(limits["action.items[0][1]"]["max"], 3)
        self.assertNotIn("action.items[0]", limits)
        self.assertEqual(limits["action.items[1]"]["min"], 0)
        self.assertEqual(limits["action.items[1]"]["max"], 1)
        self.reject(bridge, env, {"items": [[0, 4], [0, 0, 0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.reject(bridge, env, {"items": [[0, 1], [0, 2, 0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [[1, 3], [1, 0, 1]]}})
        self.assertEqual(env.actions[-1], ([1, 3], [1, 0, 1]))

    def test_a_tuple_past_the_depth_limit_is_published_as_an_undescribed_tuple(self) -> None:
        # The top-level Tuple does not consume a depth slot.  ``chain(9)`` still
        # describes the leaf.  ``chain(10)`` reaches a Tuple at depth
        # ``_MAX_SPACE_DEPTH`` and publishes the whole action as an undescribed
        # Tuple: a fixed-length array, no per-position limit, and the step runs.
        self.assertEqual(_MAX_SPACE_DEPTH, 8)
        open_bridge, open_env = self.bridge(chain(9, support.Discrete(2)))
        self.assertEqual(deepest(open_bridge.action_schema()), {"type": "integer", "minimum": 0, "maximum": 1})
        self.assertTrue(open_bridge.action_limits())
        closed, env = self.bridge(chain(10, support.Discrete(2)))
        self.assertEqual(closed.action_schema()["properties"]["items"],
                         {"type": "array", "minItems": 1, "maxItems": 1})
        self.assertEqual(closed.action_limits(), {})
        value: Any = 0
        native: Any = 0
        for _ in range(10):
            value = [value]
            native = (native,)
        closed.call("cap.world.step.v1", {"ticks": 1, "action": {"items": value}})
        self.assertEqual(env.actions, [native])
        self.assertIsInstance(env.actions[0][0], tuple)
        # A Dict at the same depth is still refused, so the Tuple walk did not shift it.
        nested: Any = support.Discrete(2)
        for _ in range(10):
            nested = support.Dict({"k": nested})
        dict_bridge, _dict_env = self.bridge(nested)
        node: Any = dict_bridge.action_schema()["properties"]["k"]
        for _ in range(8):
            node = node["properties"]["k"]
        self.assertEqual(node, {"not": {}})
        self.assertEqual(dict_bridge.action_limits(), {})

    def test_the_synthesizer_builds_a_valid_action_and_an_out_of_limit_one(self) -> None:
        spaces = {
            "discrete": Tuple([support.Discrete(5), support.Discrete(5)]),
            "mixed": Tuple([support.Discrete(3), support.Box([-1.0, -1.0], [1.0, 1.0])]),
            "in-dict": support.Dict({"move": Tuple([support.Discrete(3), support.Box([-1.0], [1.0])])}),
            "nested": Tuple([Tuple([support.Discrete(3), support.Box([-1.0, -1.0], [1.0, 1.0])])]),
        }
        for name, space in spaces.items():
            with self.subTest(space=name):
                bridge, env = self.bridge(space)
                schema = bridge.step_input_schema()
                manifest = {
                    "device_id": "sim/tuple",
                    "mode": "simulated",
                    "safety": {"risk_class": "R0", "envelope": {}},
                    "resources": [{"resource_id": "world", "kind": "world.sim"}],
                    "capabilities": [{
                        "capability_id": "cap.world.step.v1",
                        "resource": "world",
                        "verb": "invoke",
                        "input_schema": schema,
                        "output_schema": {"type": "object"},
                        "limits": bridge.action_limits(),
                    }],
                }
                binding = next(item for item in bindings_for(manifest)
                               if item.capability_id == "cap.world.step.v1")
                payload, source = valid_input(binding)
                self.assertEqual(source, "synthesized")
                self.assertEqual(validate(payload, schema), [])
                bridge.call("cap.world.step.v1", payload)
                self.assertEqual(len(env.actions), 1)
                expected = {
                    "discrete": {"action.items[0]", "action.items[1]"},
                    "mixed": {"action.items[0]", "action.items[1][0]", "action.items[1][1]"},
                    "in-dict": {"action.move[0]", "action.move[1][0]"},
                    "nested": {"action.items[0][0]", "action.items[0][1][0]", "action.items[0][1][1]"},
                }[name]
                probes = [item for item in envelope_probes(binding, payload) if str(item.path).startswith("action")]
                self.assertEqual({str(item.path) for item in probes}, expected)
                steps = len(env.actions)
                for probe in probes:
                    with self.assertRaises(Exception) as caught:
                        bridge.call("cap.world.step.v1", probe.payload)
                    self.assertEqual(code_of(caught.exception), "MHS.SAFETY.ENVELOPE_VIOLATION")
                self.assertEqual(len(env.actions), steps)

    def test_mcp_input_schema_is_valid_and_within_the_g8_budget(self) -> None:
        box = support.Box([-1.0, -1.0], [1.0, 1.0])
        bridge, _env = self.bridge(Tuple([support.Discrete(3), box]))
        schema = bridge.step_input_schema()
        schema["properties"]["ticks"]["description"] = "Transitions to advance."
        schema["properties"]["action"]["description"] = "Action for each tick."
        step = Capability(
            "cap.world.step.v1", "world",
            title="Step",
            input_schema=schema, output_schema={"type": "object"},
            limits=bridge.action_limits(), verb="invoke",
            semantics={"summary": "Advance the tuple environment."},
        )
        fidelity = dict(support.FAKE_FIDELITY)
        fidelity["determinism"] = {"kind": "seeded", "seed_control": "parameter"}
        device = Device(
            device_id="sim/tuple", mode="simulated",
            resources=[Resource("world", kind="world.sim")],
            capabilities=[step], safety=SafetyEnvelope(risk_class="R1"),
            fidelity=fidelity, bridge=bridge,
        )
        harness = support.Harness(device)
        projection = MCPProjection(client_for(harness.server))
        with contextlib.redirect_stderr(io.StringIO()):
            projection.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        listed = projection.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool = next(item for item in listed["result"]["tools"] if str(item.get("name", "")).endswith("world_step"))
        action = tool["inputSchema"]["properties"]["action"]
        items = action["properties"]["items"]
        self.assertIs(items["items"], False)
        self.assertEqual(len(items["prefixItems"]), 2)
        self.assertEqual(validate({"ticks": 1, "action": {"items": [1, [0.0, 0.0]]}}, tool["inputSchema"]), [])
        gate = Gate("G8", "Protocol and surface")
        _g8_tool(gate, tool, hardware=False)
        self.assertFalse([item for item in gate.findings if item.severity == "error"],
                         [item.to_json() for item in gate.findings])
        self.assertLessEqual(len(json.dumps(tool["inputSchema"]).encode("utf-8")), TOOL_LIMIT_BYTES)
        numbers = []
        _schema_numbers(action, "action", numbers)
        # The unit walk does not visit prefixItems. A shared items schema would.
        self.assertNotIn(("action.items[0]", "integer", False), numbers)
        self.assertNotIn(("action.items[1][*]", "number", False), numbers)
        # describe_inputs does not enter prefixItems, so a Dict element keeps the schema
        # the bridge published and the limit path is still in the reference fallback.
        move = Tuple([support.Dict({"flag": support.Discrete(2)}), support.Discrete(3)])
        nested_bridge, _nested_env = self.bridge(move)
        nested_harness = self._endpoint(nested_bridge)
        nested_projection = MCPProjection(client_for(nested_harness.server), describe_inputs=True)
        with contextlib.redirect_stderr(io.StringIO()):
            nested_projection.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        nested_listed = nested_projection.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        nested_tool = next(
            item for item in nested_listed["result"]["tools"] if str(item.get("name", "")).endswith("world_step"))
        nested_items = nested_tool["inputSchema"]["properties"]["action"]["properties"]["items"]
        flag = nested_items["prefixItems"][0]["properties"]["flag"]
        self.assertNotIn("description", flag)
        self.assertNotIn("description", nested_items["prefixItems"][0])
        nested_limits = _limits.compile_limits(
            nested_bridge.step_input_schema(), [_limits.LimitSource("bridge", nested_bridge.action_limits())])
        names = {item["name"] for item in _field_entries(nested_bridge.step_input_schema(), nested_limits)}
        self.assertIn("action.items[0].flag", names)
        self.assertNotIn("action.items[0]", names)

    def _endpoint(self, bridge: GymnasiumBridge) -> support.Harness:
        schema = bridge.step_input_schema()
        step = Capability(
            "cap.world.step.v1", "world",
            input_schema=schema, output_schema={"type": "object"},
            limits=bridge.action_limits(), verb="invoke",
            semantics={"summary": "Advance the environment."},
        )
        fidelity = dict(support.FAKE_FIDELITY)
        fidelity["determinism"] = {"kind": "seeded", "seed_control": "parameter"}
        device = Device(
            device_id="sim/tuple", mode="simulated",
            resources=[Resource("world", kind="world.sim")],
            capabilities=[step], safety=SafetyEnvelope(risk_class="R1"),
            fidelity=fidelity, bridge=bridge,
        )
        return support.Harness(device)

    def _projection(self, harness: support.Harness) -> tuple[MCPProjection, str]:
        projection = MCPProjection(client_for(harness.server))
        with contextlib.redirect_stderr(io.StringIO()):
            projection.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        return projection, projection_tool_name(harness.device_id, "cap.world.step.v1")

    @staticmethod
    def _endpoint_code(harness: support.Harness, action: Any) -> str | None:
        try:
            receipt = harness.command("cap.world.step.v1", {"ticks": 1, "action": action})
        except support.RpcError as exc:
            return exc.mhs_code
        error = receipt.get("error") if isinstance(receipt.get("error"), dict) else {}
        return error.get("mhs_code")

    @staticmethod
    def _mcp_code(projection: MCPProjection, tool: str, action: Any, **extra: Any) -> str | None:
        arguments = {"ticks": 1, "action": action}
        arguments.update(extra)
        response = projection.handle_message({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        })
        if "error" in response:
            data = response["error"].get("data") or {}
            return data.get("mhs_code") if isinstance(data, dict) else None
        structured = (response.get("result") or {}).get("structuredContent") or {}
        error = structured.get("mhs_error") or {}
        if error.get("mhs_code"):
            return error["mhs_code"]
        receipt = structured.get("receipt") or {}
        return (receipt.get("error") or {}).get("mhs_code")

    def test_non_finite_numbers_never_reach_the_environment(self) -> None:
        # One code everywhere: a non-finite value is not a JSON number (PROTO-001,
        # CORE-183), so it is MHS.PROTOCOL.PARSE_ERROR before the schema type check
        # and before a bound comparison. CORE-044 does not apply. A finite value
        # outside its bound stays ENVELOPE_VIOLATION.
        samples = (float("nan"), float("inf"), float("-inf"))
        unbounded = support.Box([float("-inf")], [float("inf")])
        bounded = support.Box([-1.0], [1.0])
        cases = (
            ("discrete", support.Discrete(3), lambda value: {"index": value}, {"index": 1}, 1),
            ("box-bounded", bounded, lambda value: {"values": [value]}, {"values": [0.0]}, [0.0]),
            ("box-unbounded", unbounded, lambda value: {"values": [value]}, {"values": [0.25]}, [0.25]),
            ("multidiscrete", MultiDiscrete([2, 3]), lambda value: {"values": [value, 0]},
             {"values": [0, 1]}, [0, 1]),
            ("multibinary", MultiBinary(2), lambda value: {"values": [value, 0]},
             {"values": [0, 1]}, [0, 1]),
            ("dict-bounded", support.Dict({"v": bounded}), lambda value: {"v": [value]},
             {"v": [0.0]}, {"v": [0.0]}),
            ("dict-unbounded", support.Dict({"v": unbounded}), lambda value: {"v": [value]},
             {"v": [0.25]}, {"v": [0.25]}),
            ("tuple-bounded-box", Tuple([bounded]), lambda value: {"items": [[value]]},
             {"items": [[0.0]]}, ([0.0],)),
            ("tuple-unbounded-box", Tuple([unbounded]), lambda value: {"items": [[value]]},
             {"items": [[0.25]]}, ([0.25],)),
            ("tuple-discrete", Tuple([support.Discrete(3)]), lambda value: {"items": [value]},
             {"items": [1]}, (1,)),
            ("nested-dict-box", support.Dict({"m": Tuple([bounded])}), lambda value: {"m": [[value]]},
             {"m": [[0.0]]}, {"m": ([0.0],)}),
            ("empty-dict-unbounded-box", Tuple([support.Dict({}), unbounded]),
             lambda value: {"items": [{}, [value]]}, {"items": [{}, [0.25]]}, ({}, [0.25])),
            ("empty-dict-bounded-box", Tuple([support.Dict({}), bounded]),
             lambda value: {"items": [{}, [value]]}, {"items": [{}, [0.0]]}, ({}, [0.0])),
        )
        for name, space, action_of, finite_action, native in cases:
            bridge, env = self.bridge(space)
            harness = self._endpoint(bridge)
            projection, tool = self._projection(harness)
            # Direct and endpoint reach the bridge, which uses the endpoint's
            # code for a Python float. MCP validates the tool schema first.
            # An integer field fails that schema (INPUT_INVALID) and never
            # reaches the bridge; a number field does, and is PARSE_ERROR.
            integer_field = name in ("discrete", "multidiscrete", "multibinary", "tuple-discrete")
            mcp_code = "MHS.CAPABILITY.INPUT_INVALID" if integer_field else NON_FINITE
            for value in samples:
                with self.subTest(space=name, value=value, channel="direct"):
                    self.reject(bridge, env, action_of(value), NON_FINITE)
                with self.subTest(space=name, value=value, channel="endpoint"):
                    self.assertEqual(self._endpoint_code(harness, action_of(value)), NON_FINITE)
                    self.assertEqual(env.actions, [])
                    self.assertEqual(env.resets, 0)
                with self.subTest(space=name, value=value, channel="mcp"):
                    self.assertEqual(self._mcp_code(projection, tool, action_of(value)), mcp_code)
                    self.assertEqual(env.actions, [])
                    self.assertEqual(env.resets, 0)
            bridge.call("cap.world.step.v1", {"ticks": 1, "action": finite_action})
            self.assertEqual(env.actions, [native])
        # A non-finite tick sits beside a finite action and is the same code.
        bridge, env = self.bridge(bounded)
        harness = self._endpoint(bridge)
        projection, tool = self._projection(harness)
        with self.assertRaises(Exception) as caught:
            bridge.call("cap.world.step.v1", {"ticks": float("nan"), "action": {"values": [0.0]}})
        self.assertEqual(code_of(caught.exception), NON_FINITE)
        try:
            harness.command("cap.world.step.v1", {"ticks": float("nan"), "action": {"values": [0.0]}})
            self.fail("a non-finite tick reached the endpoint")
        except support.RpcError as exc:
            self.assertEqual(exc.mhs_code, NON_FINITE)
        # ``ticks`` is an integer. MCP's schema gate refuses the non-finite value
        # before the bridge sees it. The endpoint still reports PARSE_ERROR.
        self.assertEqual(self._mcp_code(projection, tool, {"values": [0.0]}, ticks=float("nan")),
                         "MHS.CAPABILITY.INPUT_INVALID")
        self.assertEqual(env.actions, [])
        self.assertEqual(env.resets, 0)
        # A finite value outside its bound is still a bound violation.
        self.reject(bridge, env, {"values": [5.0]}, "MHS.SAFETY.ENVELOPE_VIOLATION")

    def test_a_step_without_action_is_input_invalid(self) -> None:
        bridge, env = self.bridge(Tuple([support.Discrete(2)]))
        with self.assertRaises(Exception) as caught:
            bridge.call("cap.world.step.v1", {"ticks": 1})
        self.assertEqual(code_of(caught.exception), "MHS.CAPABILITY.INPUT_INVALID")
        self.assertEqual(env.resets, 0)
        self.assertEqual(env.actions, [])
        bridge.call("cap.world.step.v1", {"action": {"items": [1]}})
        self.assertEqual(env.actions, [(1,)])
        resets = env.resets
        box, box_env = self.bridge(support.Box([-1.0], [1.0]))
        with self.assertRaises(Exception) as caught:
            box.call("cap.world.step.v1", {"ticks": 1})
        self.assertEqual(code_of(caught.exception), "MHS.CAPABILITY.INPUT_INVALID")
        self.assertEqual(box_env.resets, 0)
        self.assertEqual(box_env.actions, [])
        harness = self._endpoint(bridge)
        projection, tool = self._projection(harness)
        receipt = harness.command("cap.world.step.v1", {"ticks": 1})
        error = receipt.get("error") if isinstance(receipt.get("error"), dict) else {}
        self.assertEqual(error.get("mhs_code"), "MHS.CAPABILITY.INPUT_INVALID")
        response = projection.handle_message({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": tool, "arguments": {"ticks": 1}},
        })
        structured = (response.get("result") or {}).get("structuredContent") or {}
        error = structured.get("mhs_error") or (structured.get("receipt") or {}).get("error") or {}
        if "error" in response and not error:
            error = response["error"].get("data") or {}
        self.assertEqual(error.get("mhs_code"), "MHS.CAPABILITY.INPUT_INVALID")
        self.assertEqual(env.actions, [(1,)])
        self.assertEqual(env.resets, resets)

    def test_an_out_of_bound_element_is_refused_on_every_channel(self) -> None:
        # The six Tuple packages use Discrete, a uniform Box, a non-uniform Box,
        # a Dict of Tuples, and a nested Tuple. Each out-of-bound element is an
        # envelope violation on the direct call, the endpoint and MCP, and the
        # environment sees no reset or step.
        cases = (
            ("discrete", Tuple([support.Discrete(5), support.Discrete(2)]),
             {"items": [1, 0]}, {"items": [5, 0]}),
            ("uniform-box", Tuple([support.Box([-1.0, -1.0], [1.0, 1.0])]),
             {"items": [[0.0, 0.0]]}, {"items": [[0.0, 2.0]]}),
            ("nonuniform-box", Tuple([support.Box([-1.0, -2.0], [1.0, 2.0])]),
             {"items": [[0.0, 0.0]]}, {"items": [[0.0, 3.0]]}),
            ("dict-tuple", support.Dict({"pose": Tuple([
                support.Box([0.25, -0.5, 0.0], [0.75, 0.5, 0.3]),
                support.Box([-1.0, -1.0, -1.0, -1.0], [1.0, 1.0, 1.0, 1.0]),
            ])}),
             {"pose": [[0.5, 0.0, 0.1], [0.0, 0.0, 0.0, 1.0]]},
             {"pose": [[0.5, 0.9, 0.1], [0.0, 0.0, 0.0, 1.0]]}),
            ("nested-tuple", Tuple([Tuple([
                support.Box([-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]),
                support.Box([-0.2, 0.4], [0.2, 0.9]),
            ])]),
             {"items": [[[0.0, 0.0, 0.0], [0.0, 0.5]]]},
             {"items": [[[0.0, 0.0, 0.0], [0.0, 1.5]]]}),
        )
        for name, space, good, bad in cases:
            with self.subTest(space=name):
                bridge, env = self.bridge(space)
                harness = self._endpoint(bridge)
                projection, tool = self._projection(harness)
                self.reject(bridge, env, bad, "MHS.SAFETY.ENVELOPE_VIOLATION")
                self.assertEqual(self._endpoint_code(harness, bad), "MHS.SAFETY.ENVELOPE_VIOLATION")
                self.assertEqual(self._mcp_code(projection, tool, bad), "MHS.SAFETY.ENVELOPE_VIOLATION")
                self.assertEqual(env.actions, [])
                self.assertEqual(env.resets, 0)
                bridge.call("cap.world.step.v1", {"ticks": 1, "action": good})
                self.assertEqual(len(env.actions), 1)

    def test_a_dict_key_past_the_path_limit_is_aliased(self) -> None:
        native = "a" * 248
        bridge, env = self.bridge(support.Dict({native: Tuple([support.Discrete(2)])}))
        properties = bridge.action_schema()["properties"]
        self.assertEqual(set(properties), {"mhs_key_0"})
        self.assertIn(json.dumps(native), properties["mhs_key_0"]["description"])
        self.assertEqual(list(bridge.action_limits()), ["action.mhs_key_0[0]"])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"mhs_key_0": [1]}})
        self.assertEqual(env.actions, [{native: (1,)}])
        self.assertIsInstance(env.actions[0][native][0], int)

    def test_a_dict_key_under_a_tuple_counts_the_indexed_prefix(self) -> None:
        # ``action.items[0].`` is 16 characters. A 241-character key makes 257,
        # past the compiler's path limit, so the key is aliased.
        native = "k" * 241
        bridge, env = self.bridge(Tuple([support.Dict({native: support.Discrete(2)})]))
        properties = bridge.action_schema()["properties"]["items"]["items"]["properties"]
        self.assertEqual(set(properties), {"mhs_key_0"})
        self.assertIn(json.dumps(native), properties["mhs_key_0"]["description"])
        self.assertEqual(list(bridge.action_limits()), ["action.items[0].mhs_key_0"])
        self.assertLessEqual(len("action.items[0].mhs_key_0"), _limits._PATH_MAX)
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [{"mhs_key_0": 1}]}})
        self.assertEqual(env.actions, [({native: 1},)])
        self.assertIsInstance(env.actions[0][0][native], int)

    def test_a_dict_key_counts_the_element_index_of_a_non_uniform_vector(self) -> None:
        # ``action.<key>[0]`` fits the path limit with a 246-character key, but a non-uniform Box at that
        # position publishes one rule per element, ``action.<key>[0][1]``: three more characters. The key is
        # aliased so that every emitted path compiles and the action stays usable (it stepped on the main branch).
        native = "k" * 246
        self.assertLessEqual(len(f"action.{native}[0]"), _limits._PATH_MAX)
        self.assertGreater(len(f"action.{native}[0][1]"), _limits._PATH_MAX)
        bridge, env = self.bridge(support.Dict({native: Tuple([support.Box([-1.0, -2.0], [1.0, 2.0])])}))
        self.assertEqual(sorted(bridge.action_limits()), ["action.mhs_key_0[0][0]", "action.mhs_key_0[0][1]"])
        _limits.compile_limits(bridge.step_input_schema(), [_limits.LimitSource("bridge", bridge.action_limits())])
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"mhs_key_0": [[0.0, 0.0]]}})
        self.assertEqual(len(env.actions), 1)
        self.assertEqual(list(env.actions[0]), [native])
        # A uniform Box at the same position needs no element index, so the same key is kept.
        kept, _env = self.bridge(support.Dict({native: Tuple([support.Box([-1.0, -1.0], [1.0, 1.0])])}))
        self.assertEqual(list(kept.action_limits()), [f"action.{native}[0]"])

    def test_identical_dict_elements_are_printed_once(self) -> None:
        bridge, env = self.bridge(Tuple([
            support.Dict({"x": support.Discrete(2)}),
            support.Dict({"x": support.Discrete(2)}),
        ]))
        compiled = _limits.compile_limits(
            bridge.step_input_schema(), [_limits.LimitSource("bridge", bridge.action_limits())])
        entries = _field_entries(bridge.step_input_schema(), compiled)
        named = [item["name"] for item in entries]
        # Identical object elements share ``items``, so the walk records the wildcard
        # once. Each index is also listed from its limit rule.
        self.assertEqual(named.count("action.items[*].x"), 1)
        self.assertEqual(named.count("action.items[0].x"), 1)
        self.assertEqual(named.count("action.items[1].x"), 1)
        fields = {item["name"]: item for item in entries}
        self.assertEqual(fields["action.items[0].x"]["limit"]["min"], 0)
        self.assertEqual(fields["action.items[0].x"]["limit"]["max"], 1)
        self.assertEqual(fields["action.items[1].x"]["limit"]["max"], 1)
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [{"x": 1}, {"x": 0}]}})
        self.assertEqual(env.actions, [({"x": 1}, {"x": 0})])

    def test_an_unrecognized_tuple_element_is_published_as_an_undescribed_tuple(self) -> None:
        class Text:
            """A space the bridge does not know."""

        bridge, env = self.bridge(Tuple([Text(), support.Discrete(2)]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertEqual(items, {"type": "array", "minItems": 2, "maxItems": 2})
        self.assertEqual(bridge.action_limits(), {})
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": ["label", 0]}})
        self.assertEqual(env.actions, [("label", 0)])
        self.assertIsInstance(env.actions[0][1], int)
        # A top-level space the bridge does not know stays an open object.
        top, _top_env = self.bridge(Text())
        self.assertEqual(top.action_schema(), {"type": "object", "properties": {}, "additionalProperties": True})

    def test_a_named_nonuniform_box_stays_one_list(self) -> None:
        space = Tuple([support.Dict({"joints": support.Box([-1.0, -2.0], [1.0, 2.0])})])
        bridge, env = self.bridge(space)
        limits = bridge.action_limits()
        self.assertEqual(limits["action.items[0].joints"]["min"], [-1.0, -2.0])
        self.assertEqual(limits["action.items[0].joints"]["max"], [1.0, 2.0])
        self.reject(bridge, env, {"items": [{"joints": [0.0, 3.0]}]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [{"joints": [0.5, -2.0]}]}})
        self.assertEqual(env.actions[-1][0]["joints"], [0.5, -2.0])

    def test_a_nonuniform_box_over_the_element_cap_is_an_undescribed_tuple(self) -> None:
        self.assertEqual(_MAX_INDEXED_ELEMENTS, 8)
        short = support.Box([float(index) for index in range(8)], [float(index + 1) for index in range(8)])
        bridge, _env = self.bridge(Tuple([short]))
        self.assertEqual(sorted(bridge.action_limits()), [f"action.items[0][{index}]" for index in range(8)])
        self.assertEqual(bridge.action_limits()["action.items[0][7]"]["max"], 8.0)
        long = support.Box([float(index) for index in range(9)], [float(index + 1) for index in range(9)])
        wide, wide_env = self.bridge(Tuple([long]))
        self.assertEqual(wide.action_schema()["properties"]["items"],
                         {"type": "array", "minItems": 1, "maxItems": 1})
        self.assertEqual(wide.action_limits(), {})
        wide.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [list(range(9))]}})
        self.assertEqual(wide_env.actions[-1][0], list(range(9)))

    def test_a_homogeneous_nonuniform_box_is_one_scalar_per_element(self) -> None:
        box = support.Box([-1.0, -2.0], [1.0, 2.0])
        bridge, env = self.bridge(Tuple([box]))
        items = bridge.action_schema()["properties"]["items"]
        self.assertNotIn("prefixItems", items)
        limits = bridge.action_limits()
        self.assertEqual(limits["action.items[0][0]"]["max"], 1.0)
        self.assertEqual(limits["action.items[0][1]"]["max"], 2.0)
        self.reject(bridge, env, {"items": [[0.0, 3.0]]}, "MHS.SAFETY.ENVELOPE_VIOLATION")
        bridge.call("cap.world.step.v1", {"ticks": 1, "action": {"items": [[0.5, -2.0]]}})
        self.assertEqual(env.actions[-1][0], [0.5, -2.0])

    def test_multibinary_limits_are_described_as_a_scalar_rule(self) -> None:
        text = GymnasiumBridge.action_limits.__doc__ or ""
        self.assertIn("MultiBinary", text)
        self.assertIn("scalar", text)
        self.assertNotIn("``MultiBinary`` element is", text)


class MainTuplePublicationTests(unittest.TestCase):
    """An undescribed Tuple publishes the parent commit's schema, limits and step."""

    def test_the_three_round5_examples_match_the_parent(self) -> None:
        from tests.safety_lib.test_tuple_parent_diff import PARENT_COMMIT, load_gym, load_limits

        limits = load_limits(PARENT_COMMIT)
        if limits is None:
            self.skipTest(f"commit {PARENT_COMMIT} is not in the object store")
        parent_module = load_gym(PARENT_COMMIT, limits)
        if parent_module is None:
            self.skipTest(f"commit {PARENT_COMMIT} has no gymnasium.py")
        parent_cls = parent_module.GymnasiumBridge

        class Text:
            """A space neither revision describes."""

        nested: Any = 0
        for _ in range(10):
            nested = [nested]
        cases = (
            ("ten-level", lambda: chain(10, support.Discrete(2)), {"items": nested}),
            ("text-and-discrete", lambda: Tuple([Text(), support.Discrete(2)]), {"items": ["label", 0]}),
            ("dict-text", lambda: Tuple([support.Dict({"label": Text()})]), {"items": [{"label": "label"}]}),
            ("dict-sibling", lambda: support.Dict({
                "gain": support.Discrete(3),
                "note": Tuple([Text()]),
            }), {"gain": 1, "note": ["label"]}),
        )
        for name, build, action in cases:
            with self.subTest(name=name):
                current_env = Env(build())
                parent_env = Env(build())
                current = GymnasiumBridge(env=current_env, env_origin=ORIGIN)
                parent = parent_cls(env=parent_env, env_origin=ORIGIN)
                self.addCleanup(current.close)
                self.addCleanup(parent.close)
                self.assertEqual(current.action_schema(), parent.action_schema())
                self.assertEqual(current.action_limits(), parent.action_limits())
                current.call("cap.world.step.v1", {"ticks": 1, "action": action})
                parent.call("cap.world.step.v1", {"ticks": 1, "action": action})
                self.assertEqual(current_env.actions, parent_env.actions)
                self.assertEqual(current_env.resets, parent_env.resets)


class SchemaWalkerTests(unittest.TestCase):
    def test_array_keywords_on_a_non_array_do_not_change_the_walk(self) -> None:
        number = {"type": "number", "prefixItems": [{"type": "integer", "x-mhs-unit": "1"}], "items": False,
                  "description": "A scalar."}
        found: list[tuple[str, str, bool]] = []
        _schema_numbers(number, "value", found)
        self.assertEqual(found, [("value", "number", False)])
        obj = {"type": "object", "prefixItems": [{"type": "integer", "x-mhs-unit": "1"}], "items": False,
               "description": "An object.",
               "properties": {"gain": {"type": "number", "description": "Gain."}}}
        found = []
        _schema_numbers(obj, "value", found)
        self.assertEqual(found, [("value.gain", "number", False)])
        untyped = {"properties": {"gain": {"type": "number"}},
                   "prefixItems": [{"type": "integer", "x-mhs-unit": "1"}], "items": False}
        found = []
        _schema_numbers(untyped, "value", found)
        self.assertIn(("value.gain", "number", False), found)
        gate = Gate("G8", "Protocol and surface")
        untyped_tool = {"name": "t", "description": "Step.", "inputSchema": {
            "type": "object", "properties": {"value": {**untyped, "description": "Value."}}}}
        _g8_tool(gate, untyped_tool, hardware=True)
        self.assertIn("t.value.gain", [item.path for item in gate.findings if item.code == "G8.NO_UNIT"])
        gate = Gate("G8", "Protocol and surface")
        tool = {"name": "t", "description": "Step.", "inputSchema": {
            "type": "object", "properties": {"value": number}}}
        _g8_tool(gate, tool, hardware=False)
        self.assertIn("G8.NO_UNIT", [item.code for item in gate.findings])
        self.assertIn("t.value", [item.path for item in gate.findings if item.code == "G8.NO_UNIT"])
        # prefixItems are not visited. A shared numeric item is.
        array: list[tuple[str, str, bool]] = []
        _schema_numbers({"type": "array", "prefixItems": [{"type": "integer"},
                         {"type": "array", "items": {"type": "number"}}], "items": False}, "action.items", array)
        self.assertEqual(array, [])
        shared: list[tuple[str, str, bool]] = []
        _schema_numbers({"type": "array", "items": {"type": "number"}}, "values", shared)
        self.assertEqual(shared, [("values[*]", "number", False)])


class UnitFallbackTests(unittest.TestCase):
    def test_a_truthy_non_string_unit_blocks_the_element_fallback(self) -> None:
        self.assertIsNone(_schema_unit({"x-mhs-unit": True, "items": {"type": "number", "x-mhs-unit": "m"}}))
        self.assertIsNone(_schema_unit({
            "x-mhs-unit": 1, "type": "array",
            "prefixItems": [{"type": "number", "x-mhs-unit": "m"}], "items": False,
        }))
        self.assertEqual(_schema_unit({"type": "array", "items": {"type": "number", "x-mhs-unit": "m"}}), "m")
        self.assertEqual(_schema_unit({
            "x-mhs-unit": "", "type": "array", "items": {"type": "number", "x-mhs-unit": "m"},
        }), "m")
        # A unit that lives only on prefixItems is not read. The shared items schema is.
        self.assertIsNone(_schema_unit({
            "type": "array", "prefixItems": [{"type": "number", "x-mhs-unit": "m"}], "items": False,
        }))
        self.assertIsNone(_schema_unit({
            "type": "array",
            "prefixItems": [{"x-mhs-unit": "m"}, {"x-mhs-unit": "s"}],
            "items": False,
        }))


class TupleBudgetDocTests(unittest.TestCase):
    def test_the_authoring_guide_states_the_tuple_tool_budget(self) -> None:
        docs = Path(__file__).resolve().parents[2] / "docs"
        bridges = (docs / "bridges.md").read_text(encoding="utf-8")
        guide = (docs / "driver-authoring.md").read_text(encoding="utf-8")
        for text in (bridges, guide):
            self.assertIn("2048", text)
            self.assertIn("G8.TOOL_SIZE", text)
            self.assertIn("G8.TOOL_DESCRIPTION", text)
            self.assertIn("prefixItems", text)
        self.assertIn("published once", bridges)
        self.assertIn("published once", guide)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
