"""Regression tests for the frame-descriptor review (T2b).

Each test names one finding. Several guards already held on the tree that
introduced descriptors (HxWxC counting, a public reset/step of a reused buffer,
``--artifacts`` forwarding); they stay so a later edit cannot drop them.
"""
from __future__ import annotations

import base64
import binascii
import copy
import subprocess
import threading
import time
import types
import unittest
from typing import Any

from mhs import canonical
from mhs.artifacts import CONTEXT_KEY, ArtifactPublisher, ArtifactScope, LocalArtifactStore
from mhs.bridge.base import BridgeContext
from mhs.bridge.gymnasium import GymnasiumBridge, _MAX_FRAME_DEPTH
from mhs.bridge.sim_host import ProcessHost, decode_host_value, space_from
from mhs.bridge import sim_host_child
from mhs.client import MHSClient
from mhs.driver import DriverDefinitionError, GymnasiumDriver, build_server, close_server
from mhs.driver.check import TOOL_LIMIT_BYTES
from mhs.errors import MHSError
from mhs.mcp import MCPPolicy, MCPProjection
from tests.bridges.test_gym_frames import (
    RESET, RENDER, STEP, Box, Dict, Discrete, FrameEnv, Screen, Tuple, code, digest_of,
    frame_box, grid, png_matches, publisher_context, serve,
)
from tests.bridges.test_sim_host import PROFILE as HOST_PROFILE


def bridge_for(test: unittest.TestCase, env: Any, **kwargs: Any) -> GymnasiumBridge:
    created = GymnasiumBridge(env=env, **kwargs)
    test.addCleanup(created.close)
    return created


class SharedBoxAndSnapshotTests(unittest.TestCase):
    def test_two_fields_that_share_one_box_keep_their_own_digests(self) -> None:
        box = frame_box((4, 4))
        self.assertIs(box, box)
        first, second = Screen((4, 4), fill=1), Screen((4, 4), fill=2)
        bridge = bridge_for(self, FrameEnv(Tuple((box, box)), [(first, second)]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["items"][0]["frame"]["digest"], digest_of(first.data))
        self.assertEqual(observation["items"][1]["frame"]["digest"], digest_of(second.data))
        self.assertNotEqual(observation["items"][0]["frame"]["digest"], observation["items"][1]["frame"]["digest"])

    def test_a_world_read_does_not_mix_one_tick_with_another_frames_digest(self) -> None:
        shape = (4, 4, 3)
        first = _BlockingScreen(shape, fill=1)
        second = Screen(shape, fill=9)
        bridge = bridge_for(self, FrameEnv(frame_box(shape), [first, second]), frame_min_samples=1)
        bridge.call(RESET, {})
        before = (bridge._tick, bridge.observation_json()["frame"]["digest"])
        bridge._invalidate_frames()
        found: dict[str, Any] = {}

        def read() -> None:
            found["world"] = bridge.world_state()

        reader = threading.Thread(target=read)
        reader.start()
        self.assertTrue(first.entered.wait(2), "the world read did not copy the frame under the result lock")
        stepped = threading.Event()

        def step() -> None:
            bridge.call(STEP, {"action": {"index": 0}})
            stepped.set()

        worker = threading.Thread(target=step)
        worker.start()
        time.sleep(0.05)
        self.assertFalse(stepped.is_set(), "the step ran while the world read was still copying the previous frame")
        first.release.set()
        reader.join(3)
        self.assertFalse(reader.is_alive())
        world = found["world"]
        pair = (world["tick"], world["observation"]["frame"]["digest"])
        self.assertEqual(pair, before)
        worker.join(3)
        self.assertTrue(stepped.is_set())
        after = bridge.world_state()
        self.assertEqual(after["tick"], before[0] + 1)
        self.assertEqual(after["observation"]["frame"]["digest"], digest_of(second.data))
        self.assertNotEqual(after["observation"]["frame"]["digest"], before[1])


class ObservationFaultTests(unittest.TestCase):
    def test_a_none_observation_faults_and_a_later_tick_does_not_run(self) -> None:
        env = _TickEnv(none_reset=True)
        bridge = bridge_for(self, env, frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("None", caught.exception.message)
        self.assertEqual(bridge._episode, 0)
        self.assertEqual(env.steps, 0)

        env = _TickEnv()
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})
        with self.assertRaises(MHSError) as caught:
            bridge.call(STEP, {"ticks": 2, "action": {"index": 0}})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("does not match its frame space", caught.exception.message)
        self.assertEqual(env.steps, 1)
        self.assertEqual(bridge._tick, 0)

    def test_an_integer_key_observation_dict_stays_byte_identical(self) -> None:
        space = Dict({1: Box(0, 10, (2,), "float32")})
        bridge = bridge_for(self, FrameEnv(space, [{1: [1.0, 2.0]}]))
        listed = [item["capability_id"] for item in bridge.capabilities()]
        self.assertIn(STEP, listed)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(canonical.jcs(observation), canonical.jcs({"1": {"values": [1.0, 2.0]}}))

    def test_a_container_that_is_not_the_space_faults_before_publish(self) -> None:
        image = Screen((4, 4, 3), fill=4)
        space = Dict({"image": frame_box((4, 4, 3)), "mode": Discrete(4)})
        cases = (
            ("list", [image, 1]),
            ("missing", {"image": image}),
            ("extra", {"image": image, "mode": 1, "extra": 0}),
        )
        for name, observation in cases:
            with self.subTest(name=name):
                env = FrameEnv(space, [observation])
                bridge = bridge_for(self, env, frame_min_samples=1)
                with self.assertRaises(MHSError) as caught:
                    bridge.call(RESET, {})
                self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
                self.assertIn("does not match its frame space", caught.exception.message)
                self.assertEqual(bridge._episode, 0)
                self.assertEqual(bridge.read("world")["observation"], {})
        pair = Tuple((frame_box((4, 4, 3)), Discrete(2)))
        env = FrameEnv(pair, [(image,)])
        bridge = bridge_for(self, env, frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertEqual(bridge._episode, 0)

    def test_a_frame_nine_levels_down_is_a_descriptor_and_a_deeper_space_is_invalid(self) -> None:
        screen = Screen((4, 4, 3), fill=5)
        space, value = _nested(9, screen)
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        leaf = observation
        for index in range(8, -1, -1):
            leaf = leaf[f"n{index}"]
        self.assertEqual(leaf["frame"]["digest"], digest_of(screen.data))
        self.assertEqual(leaf["frame"]["shape"], [4, 4, 3])
        # Round 3 failed checkpoint readback from a Dict of depth 29.  That
        # depth is past the one budget every shape must fit.
        deep, _value = _nested(29, screen)
        bridge = bridge_for(self, FrameEnv(deep, [_value]), frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.capabilities()
        self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")
        self.assertIn("deeper than %d" % _MAX_FRAME_DEPTH, caught.exception.message)

    def test_a_cyclic_observation_space_is_invalid_at_definition(self) -> None:
        space = Dict({})
        space.spaces["loop"] = space
        bridge = bridge_for(self, FrameEnv(space, [{}]))
        with self.assertRaises(MHSError) as caught:
            bridge.capabilities()
        self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")
        self.assertIn("cycle", caught.exception.message)

    def test_a_same_shape_int8_frame_faults_and_a_second_reset_rereads(self) -> None:
        shape = (4, 4, 3)
        nested = _grid(shape, fill=3)
        value = _Int8List(nested, shape)
        bridge = bridge_for(self, FrameEnv(frame_box(shape), [value]), frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("does not match its frame space", caught.exception.message)

        screen = Screen(shape, fill=4)
        env = FrameEnv(frame_box(shape), [screen])
        bridge = bridge_for(self, env, frame_min_samples=1)
        first = bridge.call(RESET, {})["observation"]["frame"]["digest"]
        screen.data = bytes([9]) * len(screen.data)
        second = bridge.call(RESET, {})["observation"]["frame"]["digest"]
        self.assertEqual(first, digest_of(bytes([4]) * (4 * 4 * 3)))
        self.assertEqual(second, digest_of(screen.data))
        self.assertNotEqual(first, second)

    def test_colliding_camera_names_stay_distinct(self) -> None:
        shape = (4, 4, 3)
        first, second = Screen(shape, fill=1), Screen(shape, fill=2)
        space = Dict({
            1: Discrete(2),
            "items": Tuple((frame_box(shape),)),
            "items.items.0": frame_box(shape),
        })
        observation = {1: 0, "items": (first,), "items.items.0": second}
        bridge = bridge_for(self, FrameEnv(space, [observation]), frame_min_samples=1)
        names = _camera_names(bridge)
        self.assertEqual(names, ["observation.items.items.0", "observation.items.items.0#2"])
        served = bridge.call(RESET, {})["observation"]
        self.assertEqual(served["items"]["items"][0]["frame"]["digest"], digest_of(first.data))
        self.assertEqual(served["items.items.0"]["frame"]["digest"], digest_of(second.data))
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        left = bridge.call(RENDER, {"width": 4, "height": 4, "camera": names[0]},
                           publisher_context(store, "left"))
        right = bridge.call(RENDER, {"width": 4, "height": 4, "camera": names[1]},
                            publisher_context(store, "right"))
        self.assertNotEqual(left["image_ref"], right["image_ref"])
        left_png = _staged_png(store, left["image_ref"])
        right_png = _staged_png(store, right["image_ref"])
        self.assertTrue(png_matches(left_png, first.data, shape))
        self.assertTrue(png_matches(right_png, second.data, shape))
        self.assertFalse(png_matches(left_png, second.data, shape))


class HostFrameTests(unittest.TestCase):
    def test_the_child_sends_a_frame_as_dtype_shape_and_bytes(self) -> None:
        payload = bytes(index % 256 for index in range(8 * 8 * 3))
        array = _NumpyArray(payload, (8, 8, 3), "uint8")
        host = sim_host_child.Host(None)
        host.env = _HostEnv(array)
        document = host.world_call("reset", {"kwargs": {}})
        encoded = document["result"][0]
        self.assertEqual(encoded["__mhs_array__"], 1)
        self.assertEqual(encoded["dtype"], "uint8")
        self.assertEqual(encoded["shape"], [8, 8, 3])
        self.assertNotIsInstance(encoded["data"], list)
        decoded = decode_host_value(encoded)
        self.assertEqual(decoded.dtype, "uint8")
        self.assertEqual(decoded.shape, (8, 8, 3))
        self.assertEqual(decoded.tobytes(order="C"), payload)
        self.assertEqual(sim_host_child.jsonable([0.0, 1.0, 2.0]), [0.0, 1.0, 2.0])
        wide = _NumpyArray(b"\x00" * (1000 * 1000), (1000, 1000), "uint8")
        compact = sim_host_child.jsonable(wide)
        self.assertEqual(compact["shape"], [1000, 1000])
        refused = _NumpyArray(payload, (8, 8, 3), "uint8")
        refused.reject_order = True
        with self.assertRaises(TypeError):
            sim_host_child.jsonable(refused)

    def test_a_hosted_frame_is_a_descriptor_and_render_is_not_advertised(self) -> None:
        array = decode_host_value(sim_host_child.jsonable(_NumpyArray(bytes([4]) * (8 * 8 * 3), (8, 8, 3), "uint8")))
        host = _StubHost(frame_box((8, 8, 3)), array, render_mode="rgb_array")
        bridge = bridge_for(self, host, process=dict(HOST_PROFILE), host=host, frame_min_samples=1)
        names = _camera_names(bridge)
        self.assertIn("observation", names)
        self.assertNotIn("render", names)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["frame"]["digest"], digest_of(array.tobytes()))
        self.assertEqual(observation["frame"]["dtype"], "uint8")
        wrong = decode_host_value(sim_host_child.jsonable(_NumpyArray(b"\x00\x01" * 8, (4, 2), "int16")))
        host.observation = wrong
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("does not match its frame space", caught.exception.message)
        payload = bytes(range(256)) * ((8 * 8 * 3) // 256) + bytes(range((8 * 8 * 3) % 256))
        same = decode_host_value(sim_host_child.jsonable(_NumpyArray(payload, (8, 8, 3), "int8")))
        self.assertEqual(same.dtype, "int8")
        self.assertEqual(same.shape, (8, 8, 3))
        host.observation = same
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("does not match its frame space", caught.exception.message)

    def test_a_big_endian_or_object_array_is_not_listed_as_numbers(self) -> None:
        wide = _EndianArray("float32", ">", (2,), b"\x00" * 8)
        with self.assertRaises(TypeError):
            sim_host_child.jsonable(wide)
        self.assertFalse(wide.listed)
        native = "<" if __import__("sys").byteorder == "little" else ">"
        if native == "<":
            accepted = _EndianArray("uint8", "|", (4,), b"\x01\x02\x03\x04")
            compact = sim_host_child.jsonable(accepted)
            self.assertEqual(compact["dtype"], "uint8")
        objects = _EndianArray("object", "|", (4,), b"")
        objects.listed_on_tolist = True
        with self.assertRaises(TypeError):
            sim_host_child.jsonable(objects)
        self.assertFalse(objects.listed)

    def test_two_frames_that_together_exceed_the_host_line_are_refused_at_definition(self) -> None:
        space = Dict({
            "left": frame_box((1536, 1536, 3)),
            "right": frame_box((1536, 1536, 3)),
        })
        host = _StubHost(space, None)
        bridge = bridge_for(self, host, process=dict(HOST_PROFILE), host=host)
        with self.assertRaises(MHSError) as caught:
            bridge.capabilities()
        self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")
        self.assertIn("too large for the isolated host", caught.exception.message)

    def test_a_level_nine_frame_survives_the_host_space_description(self) -> None:
        screen = Screen((4, 4, 3), fill=6)
        space, value = _nested(9, screen)
        described = sim_host_child.describe_space(space)
        rebuilt = space_from(described)
        bridge = bridge_for(self, FrameEnv(rebuilt, [value]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        leaf = observation
        for index in range(8, -1, -1):
            leaf = leaf[f"n{index}"]
        self.assertEqual(leaf["frame"]["digest"], digest_of(screen.data))
        deeper, _value = _nested(33, screen)
        with self.assertRaises(sim_host_child.Refused):
            sim_host_child.describe_space(deeper)

    def test_a_frame_the_host_wire_cannot_carry_is_refused_at_definition(self) -> None:
        host = _StubHost(frame_box((4096, 4096, 4)), None)
        bridge = bridge_for(self, host, process=dict(HOST_PROFILE), host=host)
        with self.assertRaises(MHSError) as caught:
            bridge.capabilities()
        self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")
        self.assertIn("too large for the isolated host", caught.exception.message)


class InfoAndRestoreTests(unittest.TestCase):
    def test_observation_copies_in_info_are_descriptors(self) -> None:
        shape = (8, 8, 3)
        screen = Screen(shape, fill=5)
        final = Screen(shape, fill=6)
        nested = Screen(shape, fill=7)
        info = {
            "final_observation": final,
            "final_obs": screen,
            "terminal_observation": screen,
            "final_info": {"final_observation": nested, "terminal_observation": nested, "steps": 3},
            "other": [1, 2, 3],
            "trace": list(range(20)),
        }
        env = FrameEnv(frame_box(shape), [screen])
        env.reset = lambda seed=None, options=None: (screen, info)  # type: ignore[method-assign]
        bridge = bridge_for(self, env, frame_min_samples=4)
        world = bridge.call(RESET, {})
        served = bridge.read("world")["info"]
        self.assertEqual(served["final_observation"]["frame"]["digest"], digest_of(final.data))
        self.assertEqual(served["final_obs"]["frame"]["digest"], digest_of(screen.data))
        self.assertEqual(served["terminal_observation"]["frame"]["digest"], digest_of(screen.data))
        self.assertEqual(served["final_info"]["final_observation"]["frame"]["digest"], digest_of(nested.data))
        self.assertEqual(served["final_info"]["terminal_observation"]["frame"]["digest"], digest_of(nested.data))
        self.assertEqual(served["final_info"]["steps"], 3)
        self.assertEqual(served["other"], [1, 2, 3])
        self.assertEqual(served["trace"], list(range(20)))
        self.assertNotIn("values", canonical.jcs(served["final_observation"]).decode())
        self.assertEqual(world["observation"]["frame"]["digest"], digest_of(screen.data))

    def test_a_non_frame_info_copy_stays_a_raw_list(self) -> None:
        space = Box(-1.0, 1.0, (2,), "float32")
        env = FrameEnv(space, [[0.25, -0.5]])
        env.reset = lambda seed=None, options=None: ([0.25, -0.5], {"final_observation": [0.25, -0.5]})  # type: ignore[method-assign]
        bridge = bridge_for(self, env)
        bridge.call(RESET, {})
        info = bridge.read("world")["info"]
        self.assertEqual(info, {"final_observation": [0.25, -0.5]})

    def test_an_inline_frame_snapshot_is_refused_and_the_setter_does_not_run(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=3)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        bridge.call(RESET, {})
        held = bridge.read("world")["observation"]
        snapshot = bridge.snapshot()
        inline = _inline_values(screen.data, shape)
        snapshot["world"]["observation"] = {"values": inline}
        snapshot["world"]["info"] = {"final_observation": inline, "flag": True}
        env.setters = 0  # type: ignore[attr-defined]
        with self.assertRaises(MHSError) as caught:
            bridge.restore(snapshot)
        self.assertEqual(code(caught.exception), "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertIn("inline frame", caught.exception.message)
        self.assertIn("retake", caught.exception.message)
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        self.assertEqual(env.index, 0)
        self.assertEqual(bridge.read("world")["observation"], held)
        bad = bridge.snapshot()
        bad["world"]["observation"] = {"values": [1, 2, 3]}
        with self.assertRaises(MHSError) as caught:
            bridge.restore(bad)
        self.assertEqual(code(caught.exception), "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertIn("inline frame", caught.exception.message)
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]

    def test_the_native_checkpoint_keeps_its_bytes_and_a_descriptor_restore_cannot_render(self) -> None:
        shape = (4, 4)
        screen = Screen(shape, fill=8)
        env = FrameEnv(frame_box(shape), [screen])

        def get_state() -> dict[str, Any]:
            return {"index": env.index, "pixels": list(screen.data[:8])}

        env.get_state = get_state  # type: ignore[method-assign]
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        bridge.call(RESET, {})
        world = bridge.read("world")
        self.assertEqual(world["native_checkpoint"]["native_state"]["pixels"], list(screen.data[:8]))
        self.assertNotIn("values", world["observation"])
        snapshot = bridge.snapshot()
        bridge.restore(snapshot)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"},
                        publisher_context(store, "restored"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertIn("not retained", caught.exception.message)


class OmissionAndCheckpointRenderTests(unittest.TestCase):
    def test_a_frame_the_schema_cannot_express_is_omitted_and_not_a_camera(self) -> None:
        wide = Screen((1, 16384), fill=2)
        bridge = bridge_for(self, FrameEnv(frame_box((1, 16384)), [wide]))
        observation = bridge.call(RESET, {})["observation"]
        self.assertNotIn("frame", observation)
        self.assertNotIn("values", observation)
        self.assertEqual(observation["unavailable"]["shape"], [1, 16384])
        self.assertEqual(observation["unavailable"]["digest"], digest_of(wide.data))
        self.assertIn("8192", observation["unavailable"]["caller"])
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        encoded = canonical.jcs(observation)
        self.assertNotIn(b"2,2,2", encoded)


class BudgetTests(unittest.TestCase):
    def test_too_many_cameras_publish_no_enum_and_one_camera_keeps_it(self) -> None:
        many = _dict_env(30)
        _driver, server, client, device = serve(many, samples=1)
        self.addCleanup(close_server, server)
        projection = MCPProjection(client, policy=MCPPolicy(enabled=True, allow_hardware=False))
        self.addCleanup(projection.close)
        projection.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "review", "version": "0"}}})
        listed = projection.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        render = next(tool for tool in listed["result"]["tools"] if tool["name"].endswith("world_render"))
        camera = render["inputSchema"]["properties"]["camera"]
        self.assertNotIn("enum", camera)
        self.assertLessEqual(_owned_tool_bytes(render), TOOL_LIMIT_BYTES)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        names = _camera_names(next(iter(server.devices.values())).bridge)
        good = client.invoke(RENDER, {"width": 8, "height": 8, "camera": names[0]}, device_id=device)
        self.assertEqual(good["status"], "completed", good)
        bad = client.invoke(RENDER, {"width": 8, "height": 8, "camera": "missing"}, device_id=device)
        self.assertEqual(bad["error"]["mhs_code"], "MHS.CAPABILITY.INPUT_INVALID")
        step = next(tool for tool in listed["result"]["tools"] if tool["name"].endswith("world_step"))
        self.assertEqual(render["x-mhs"]["determinism"], "exact")
        self.assertEqual(render["x-mhs"]["concurrency"], "shared")
        self.assertIn("Determinism: exact", render["description"])
        self.assertEqual(step["x-mhs"]["determinism"], "seeded")
        self.assertNotIn("concurrency", step["x-mhs"])

        single, server2, client2, device2 = serve(FrameEnv(frame_box((8, 8, 3)), [Screen((8, 8, 3))],
                                                          render_mode="rgb_array"), samples=1)
        self.addCleanup(single.close)
        self.addCleanup(close_server, server2)
        projection2 = MCPProjection(client2, policy=MCPPolicy(enabled=True, allow_hardware=False))
        self.addCleanup(projection2.close)
        projection2.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "review", "version": "0"}}})
        listed2 = projection2.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        one = next(tool for tool in listed2["result"]["tools"] if tool["name"].endswith("world_render"))
        self.assertEqual(one["inputSchema"]["properties"]["camera"]["enum"][0], "observation")
        self.assertIn("default", one["inputSchema"]["properties"]["camera"])
        self.assertLessEqual(_owned_tool_bytes(one), TOOL_LIMIT_BYTES)
        client2.invoke(RESET, {}, device_id=device2)
        receipt = client2.invoke(RENDER, {"width": 8, "height": 8}, device_id=device2)
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertEqual(receipt["effects"][0]["kind"], "measurement.capture")
        stepped = client2.invoke(STEP, {"action": {"index": 0}}, device_id=device2)
        self.assertEqual(stepped["effects"][0]["kind"], "capability.invoke")

    def test_frame_min_samples_above_16384_is_a_definition_error(self) -> None:
        class High(GymnasiumDriver):
            device_id = "frames/high"
            backends = {"fake": lambda: FrameEnv(frame_box((2, 2)), [Screen((2, 2))])}
            safe_state = "the synthetic screen stays readable and the world does not advance without a step"
            frame_min_samples = 16385

        with self.assertRaises(DriverDefinitionError) as caught:
            High(backend="fake")
        self.assertIn("16384", str(caught.exception))

    def test_long_fidelity_gaps_drop_the_camera_enum(self) -> None:
        many = _gap_server(self, _dict_env(8))
        projection, client, device = many
        listed = _tools(projection)
        render = next(tool for tool in listed if tool["name"].endswith("world_render"))
        self.assertNotIn("enum", render["inputSchema"]["properties"]["camera"])
        self.assertLessEqual(_owned_tool_bytes(render), TOOL_LIMIT_BYTES)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        single = _gap_server(self, FrameEnv(frame_box((8, 8, 3)), [Screen((8, 8, 3))]))
        projection, _client, _device = single
        one = next(tool for tool in _tools(projection) if tool["name"].endswith("world_render"))
        self.assertEqual(one["inputSchema"]["properties"]["camera"]["enum"], ["observation"])
        self.assertLessEqual(_owned_tool_bytes(one), TOOL_LIMIT_BYTES)


class ConversionTests(unittest.TestCase):
    def test_bounds_are_read_once(self) -> None:
        low, high = _CountingBound(0), _CountingBound(255)
        space = Box(low, high, (128, 128), "uint8")
        screen = Screen((128, 128), fill=1)
        bridge = bridge_for(self, FrameEnv(space, [screen, Screen((128, 128), fill=2)]))
        bridge.call(RESET, {})
        bridge.call(STEP, {"action": {"index": 0}})
        self.assertEqual((low.calls, high.calls), (1, 1))

    def test_channel_count_uses_every_sample_and_a_public_step_rereads_a_reused_buffer(self) -> None:
        shape = (8, 8, 3)
        screen = Screen(shape, fill=4)
        bridge = bridge_for(self, FrameEnv(frame_box(shape), [screen]), frame_min_samples=100)
        observation = bridge.call(RESET, {})["observation"]
        self.assertIn("frame", observation)
        self.assertEqual(observation["frame"]["digest"], digest_of(screen.data))
        screen.data = bytes([9]) * len(screen.data)
        stepped = bridge.call(STEP, {"action": {"index": 0}})
        self.assertEqual(stepped["observation"]["frame"]["digest"], digest_of(screen.data))

    def test_an_array_that_rejects_c_order_is_a_fault(self) -> None:
        class Refuses(Screen):
            def tobytes(self, order: str = "C") -> bytes:
                if order in ("C", "c"):
                    raise TypeError(order)
                return self.data

        bridge = bridge_for(self, FrameEnv(frame_box((4, 4)), [Refuses((4, 4), fill=1)]), frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("does not match its frame space", caught.exception.message)

    def test_capacity_is_preflighted_before_a_render_is_encoded(self) -> None:
        shape = (4, 4, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)], render_mode="rgb_array",
                       rendered=Screen(shape, fill=2))
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})
        store = LocalArtifactStore(max_artifacts=1)
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        scope = ArtifactScope("session", "frames/screen", "world", RENDER, "fill")
        filler = store.publisher(scope, lambda: None)
        filler.publish(b"already", "image/png")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"}, publisher_context(store, "full"))
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.OUTPUT_INVALID")
        self.assertEqual(caught.exception.data["details"]["reason"], "artifact_capacity")
        self.assertEqual(env.renders, 0)

        events: list[tuple[str, int]] = []
        fresh = LocalArtifactStore()
        self.addCleanup(fresh.close)
        fresh.bind("mhs://localhost/frames")

        class Recording(ArtifactPublisher):
            def preflight(self, max_bytes: int) -> None:
                events.append(("preflight", max_bytes))
                super().preflight(max_bytes)

            def publish(self, data: bytes, media_type: str, **kwargs: Any) -> dict[str, Any]:
                events.append(("publish", len(data)))
                return super().publish(data, media_type, **kwargs)

        scope = ArtifactScope("session", "frames/screen", "world", RENDER, "order")
        publisher = Recording(fresh, scope, lambda: None)
        original = GymnasiumBridge.__dict__["_png_bytes"]

        def marking(data: bytes, frame_shape: tuple[int, ...], max_bytes: int) -> tuple[bytes, int, int]:
            events.append(("encode", len(data)))
            function = original.__func__ if isinstance(original, staticmethod) else original
            return function(data, frame_shape, max_bytes)

        GymnasiumBridge._png_bytes = staticmethod(marking)  # type: ignore[method-assign]
        self.addCleanup(setattr, GymnasiumBridge, "_png_bytes", original)
        bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"},
                    BridgeContext(extra={CONTEXT_KEY: publisher}))
        kinds = [item[0] for item in events]
        self.assertEqual(kinds[:4], ["preflight", "preflight", "encode", "publish"])
        self.assertEqual(events[0][1], 1)
        self.assertGreater(events[1][1], 1)


class _BlockingScreen(Screen):
    def __init__(self, shape: tuple[int, ...], fill: int) -> None:
        super().__init__(shape, fill=fill)
        self.calls = 0
        self.entered = threading.Event()
        self.release = threading.Event()

    def tobytes(self, order: str = "C") -> bytes:
        if order not in ("C", "c"):
            raise TypeError(order)
        self.calls += 1
        if self.calls >= 2:
            self.entered.set()
            self.release.wait(5)
        return self.data


class _TickEnv:
    def __init__(self, *, none_reset: bool = False) -> None:
        self.observation_space = frame_box((4, 4, 3))
        self.action_space = Discrete(2)
        self.none_reset = none_reset
        self.steps = 0
        self.good = Screen((4, 4, 3), fill=1)

    def reset(self, seed: int | None = None, options: Any = None) -> Any:
        if self.none_reset:
            return None, {}
        return self.good, {}

    def step(self, action: Any) -> Any:
        self.steps += 1
        if self.steps == 1:
            return Screen((2, 2), fill=2), 0.0, False, False, {}
        return self.good, 0.0, False, False, {}

    def close(self) -> None:
        return None


class _NumpyArray:
    __module__ = "numpy"

    def __init__(self, data: bytes, shape: tuple[int, ...], dtype: str) -> None:
        self.data = data
        self.shape = shape
        self.dtype = dtype
        self.reject_order = False

    def tobytes(self, order: str = "C") -> bytes:
        if self.reject_order and order in ("C", "c"):
            raise TypeError(order)
        if order not in ("C", "c"):
            raise TypeError(order)
        return self.data

    def tolist(self) -> Any:
        raise AssertionError("a frame must not be sent as nested numbers")


class _HostEnv:
    def __init__(self, observation: Any) -> None:
        self.observation = observation
        self.action_space = Discrete(2)
        self.observation_space = frame_box((8, 8, 3))

    def reset(self, **kwargs: Any) -> Any:
        return self.observation, {}

    def step(self, action: Any) -> Any:
        return self.observation, 0.0, False, False, {}


class _StubHost(ProcessHost):
    def __init__(self, space: Any, observation: Any, *, render_mode: str | None = None) -> None:
        self.profile = __import__("mhs.bridge.sim_host", fromlist=["ProcessProfile"]).ProcessProfile.resolve(HOST_PROFILE)
        self._space = space
        self._action_space = Discrete(2)
        self.observation = observation
        self.render_mode = render_mode
        self._started_flag = False

    @property
    def started(self) -> bool:  # type: ignore[override]
        return self._started_flag

    def start(self) -> None:
        self._started_flag = True

    @property
    def action_space(self) -> Any:  # type: ignore[override]
        return self._action_space

    @property
    def observation_space(self) -> Any:  # type: ignore[override]
        self.start()
        return self._space

    def reset(self, **kwargs: Any) -> Any:
        return self.observation, {}

    def step(self, action: Any, *, guard: Any = None) -> Any:
        return self.observation, 0.0, False, False, {}

    def close(self) -> str:
        return "settled"


class _CountingBound:
    def __init__(self, value: int) -> None:
        self.value = value
        self.calls = 0

    def tolist(self) -> int:
        self.calls += 1
        return self.value


def _dict_env(count: int) -> FrameEnv:
    spaces: dict[str, Any] = {}
    frame: dict[str, Any] = {}
    for index in range(count):
        key = (f"k{index:02d}" + ("x" * 50))[:52]
        spaces[key] = frame_box((8, 8, 3))
        frame[key] = Screen((8, 8, 3), fill=(index % 200) + 1)
    spaces["render"] = frame_box((8, 8, 3))
    frame["render"] = Screen((8, 8, 3), fill=3)
    return FrameEnv(Dict(spaces), [frame], render_mode="rgb_array")


def _owned_tool_bytes(tool: dict[str, Any]) -> int:
    schema = canonical.loads(canonical.jcs(tool["inputSchema"])) if False else dict(tool["inputSchema"])
    properties = dict(schema.get("properties") or {})
    for key in ("session_id", "command_id", "expected_revision", "permit_id", "deadline_ms"):
        properties.pop(key, None)
    schema = dict(schema)
    schema["properties"] = properties
    return len(canonical.jcs({"name": tool["name"], "description": tool["description"], "inputSchema": schema}))


def _inline_values(data: bytes, shape: tuple[int, ...]) -> Any:
    values = list(data)

    def build(axes: tuple[int, ...]) -> Any:
        if not axes:
            return values.pop(0)
        return [build(axes[1:]) for _ in range(axes[0])]

    return build(shape)


def _camera_names(bridge: Any) -> list[str]:
    entry = next(item for item in bridge.capabilities() if item["capability_id"] == RENDER)
    camera = entry["input_schema"]["properties"]["camera"]
    if "enum" in camera:
        return list(camera["enum"])
    # The endpoint's bridge is the driver.  The camera list lives on the inner Gymnasium bridge.
    inner = getattr(bridge, "inner", None)
    target = inner if inner is not None and hasattr(inner, "_published_camera_names") else bridge
    return list(target._published_camera_names())


def _nested(levels: int, screen: Screen) -> tuple[Any, Any]:
    space: Any = frame_box(screen.shape)
    value: Any = screen
    for index in range(levels):
        space = Dict({f"n{index}": space})
        value = {f"n{index}": value}
    return space, value


def _grid(shape: tuple[int, ...], fill: int) -> Any:
    def build(axes: tuple[int, ...]) -> Any:
        if not axes:
            return fill
        return [build(axes[1:]) for _ in range(axes[0])]

    return build(shape)


class _Int8List(list):
    """A nested uint8-looking list whose dtype is int8 and whose tobytes would fit."""

    def __init__(self, nested: list, shape: tuple[int, ...]) -> None:
        super().__init__(nested)
        self.dtype = "int8"
        self.shape = shape

    def tobytes(self, order: str = "C") -> bytes:
        count = 1
        for axis in self.shape:
            count *= axis
        return bytes(count)


class _EndianArray:
    __module__ = "numpy"

    def __init__(self, name: str, byteorder: str, shape: tuple[int, ...], data: bytes) -> None:
        self.dtype = type("Dtype", (), {"name": name, "byteorder": byteorder})()
        self.shape = shape
        self.data = data
        self.listed = False
        self.listed_on_tolist = False

    def tobytes(self, order: str = "C") -> bytes:
        if order not in ("C", "c"):
            raise TypeError(order)
        return self.data

    def tolist(self) -> Any:
        self.listed = True
        if self.listed_on_tolist:
            raise AssertionError("an unsupported dtype must not be listed")
        return [0]


def _count_numbers(value: Any) -> int:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return 0
    if isinstance(value, (int, float)):
        return 1
    if isinstance(value, dict):
        return sum(_count_numbers(item) for item in value.values())
    if isinstance(value, list):
        return sum(_count_numbers(item) for item in value)
    return 0


def _large_arrays(value: Any, minimum: int) -> list[list]:
    found: list[list] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for item in node.values():
                walk(item)
            return
        if isinstance(node, list):
            if _count_numbers(node) >= minimum:
                found.append(node)
            for item in node:
                walk(item)

    walk(value)
    return found


def _rehash(snapshot: dict[str, Any]) -> dict[str, Any]:
    snapshot["snapshot"] = copy.deepcopy(snapshot["state"])
    snapshot["snapshot_digest"] = canonical.digest(snapshot["state"])
    snapshot["state_hash"] = canonical.state_hash(snapshot["state"]["world"])
    return snapshot


def _serve_checkpoint(test: unittest.TestCase, env: FrameEnv, *, samples: int = 1):
    class ScreenSim(GymnasiumDriver):
        device_id = "frames/checkpoint"
        backends = {"fake": lambda: env}
        checkpoint_by_backend = {"fake": {
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"}}
        safe_state = "the synthetic screen stays readable and the world does not advance without a step"
        frame_min_samples = samples

    driver = ScreenSim(backend="fake")
    server = build_server(driver, artifact_store=LocalArtifactStore())
    test.addCleanup(close_server, server)
    test.addCleanup(driver.close)
    client = MHSClient(server)
    client.hello()
    device = next(iter(server.devices.values())).device_id
    client.open_session([device], mode="simulated")
    return driver, server, client, device


def _staged_png(store: LocalArtifactStore, uri: str) -> bytes:
    """PNG bytes of a grant that render staged and has not committed yet."""

    ident = uri.rsplit("/", 1)[-1]
    grant = store._grants[ident]
    return (store._root / grant.digest).read_bytes()


def _candidate_bytes(text: str) -> list[bytes]:
    """Byte strings a base64 or hex token could be hiding."""

    out: list[bytes] = []
    body = text[7:] if text.startswith("sha256:") else text
    if len(body) >= 2 and len(body) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in body):
        try:
            out.append(bytes.fromhex(body))
        except ValueError:
            pass
    try:
        out.append(base64.b64decode(text, validate=True))
    except (binascii.Error, ValueError):
        pass
    return out


def _frame_leaks(value: Any, minimum: int, frames: list[bytes]) -> list[str]:
    """Paths of a numeric array at least ``minimum`` long, or a string of frame bytes."""

    frame_set = set(frames)
    found: list[str] = []

    def walk(node: Any, where: str) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                walk(item, where + "." + str(key))
            return
        if isinstance(node, list):
            if _count_numbers(node) >= minimum:
                found.append(where)
            for index, item in enumerate(node):
                walk(item, f"{where}[{index}]")
            return
        if isinstance(node, str):
            for decoded in _candidate_bytes(node):
                if decoded in frame_set:
                    found.append(where)
                    break

    walk(value, "$")
    return found


def _tuple_chain(depth: int, screen: Screen) -> tuple[Any, Any]:
    """``depth`` Tuple wrappers around one frame.  The classifier counts each wrapper."""

    space: Any = frame_box(screen.shape)
    value: Any = screen
    for _ in range(depth):
        space = Tuple((space,))
        value = (value,)
    return space, value


def _parent_bridge_class() -> type:
    """The Gymnasium bridge at the parent commit, loaded beside this one."""

    source = subprocess.check_output(
        ["git", "show", "ac0cb375:MHS/sdk/src/mhs/bridge/gymnasium.py"], text=True)
    source = source.replace("from .", "from mhs.bridge.")
    module = types.ModuleType("mhs.bridge._gymnasium_parent_ac0cb375")
    module.__package__ = "mhs.bridge"
    exec(compile(source, "gymnasium_ac0cb375.py", "exec"), module.__dict__)
    return module.GymnasiumBridge


def _count_setter(env: FrameEnv) -> None:
    env.setters = 0  # type: ignore[attr-defined]
    original = env.set_state

    def counting(state: dict[str, int]) -> None:
        env.setters += 1  # type: ignore[attr-defined]
        original(state)

    env.set_state = counting  # type: ignore[method-assign]


def _gap_server(test: unittest.TestCase, env: FrameEnv):
    class Wide(GymnasiumDriver):
        device_id = "frames/gaps"
        backends = {"fake": lambda: env}
        safe_state = "the synthetic screen stays readable and the world does not advance without a step"
        frame_min_samples = 1
        fidelity = {"gaps": ["字" * 80, "字" * 80]}

    driver = Wide(backend="fake")
    server = build_server(driver, artifact_store=LocalArtifactStore())
    test.addCleanup(close_server, server)
    test.addCleanup(driver.close)
    client = MHSClient(server)
    client.hello()
    device = next(iter(server.devices.values())).device_id
    client.open_session([device], mode="simulated")
    projection = MCPProjection(client, policy=MCPPolicy(enabled=True, allow_hardware=False))
    test.addCleanup(projection.close)
    projection.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "review", "version": "0"}}})
    return projection, client, device


def _tools(projection: MCPProjection) -> list[dict[str, Any]]:
    listed = projection.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    return list(listed["result"]["tools"])


class PromiseTests(unittest.TestCase):
    def test_no_descriptor_sized_array_is_inline_in_a_step_world_snapshot_or_evidence(self) -> None:
        screen = Screen((8, 8, 3), fill=4)
        space, value = _nested(9, screen)
        env = FrameEnv(space, [value])
        minimum = 64

        def step(action: Any):
            env.steps += 1
            info = {
                "terminal_observation": value,
                "final_info": {"terminal_observation": value},
                "note": [1, 2, 3],
            }
            return value, 0.0, False, False, info

        env.step = step  # type: ignore[method-assign]
        _driver, server, client, device = _serve_checkpoint(self, env, samples=minimum)
        reset = client.invoke(RESET, {}, device_id=device)
        self.assertEqual(reset["status"], "completed", reset)
        stepped = client.invoke(STEP, {"action": {"index": 0}}, device_id=device)
        self.assertEqual(stepped["status"], "completed", stepped)
        world = client.read("world", device_id=device)
        snapshot = client.snapshot(device)
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "completed", restored)
        self.assertEqual(restored["output"]["state_hash"],
                         canonical.state_hash(restored["output"]["state"]["world"]))
        evidence = client.export_evidence()
        self.assertTrue(__import__("mhs.evidence", fromlist=["verify_bundle"]).verify_bundle(evidence).valid)
        frames = [screen.data]
        planted = {
            "nums": list(screen.data),
            "b64": base64.b64encode(screen.data).decode("ascii"),
            "hex": screen.data.hex(),
        }
        self.assertEqual(len(_frame_leaks(planted, minimum, frames)), 3)
        for label, document in (
            ("reset", reset),
            ("step", stepped),
            ("restore", restored),
            ("world", world),
            ("snapshot", snapshot),
            ("evidence", evidence),
        ):
            with self.subTest(label=label):
                self.assertEqual(_frame_leaks(document, minimum, frames), [])
        self.assertEqual(world["state"]["info"]["note"], [1, 2, 3])
        leaf = world["state"]["observation"]
        for index in range(8, -1, -1):
            leaf = leaf[f"n{index}"]
        self.assertEqual(leaf["frame"]["digest"], digest_of(screen.data))
        copied = world["state"]["info"]["terminal_observation"]
        for index in range(8, -1, -1):
            copied = copied[f"n{index}"]
        self.assertEqual(copied["frame"]["digest"], digest_of(screen.data))


class ProtocolRestoreTests(unittest.TestCase):
    def test_an_inline_frame_snapshot_is_refused_by_the_endpoint(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=3)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        held = client.read("world", device_id=device)["state"]["observation"]
        snapshot = client.snapshot(device)
        inline = _inline_values(screen.data, shape)
        snapshot["state"]["world"]["observation"] = {"values": inline}
        snapshot["state"]["world"]["info"] = {"terminal_observation": inline, "flag": True}
        _rehash(snapshot)
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(restored["error"]["mhs_code"], "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertIn("inline frame", restored["error"]["message"])
        self.assertIn("retake", restored["error"]["message"])
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        self.assertEqual(env.index, 0)
        self.assertEqual(_frame_leaks(restored, len(screen.data), [screen.data]), [])
        self.assertNotIn(b'"values"', canonical.jcs(restored))
        state = client.read("world", device_id=device)["state"]
        self.assertEqual(state["observation"], held)
        evidence = client.export_evidence()
        self.assertTrue(__import__("mhs.evidence", fromlist=["verify_bundle"]).verify_bundle(evidence).valid)
        self.assertEqual(_frame_leaks(evidence, len(screen.data), [screen.data]), [])

    def test_a_malformed_descriptor_is_refused_before_the_setter(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=2)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        snapshot = client.snapshot(device)
        snapshot["state"]["world"]["observation"] = {
            "frame": {"shape": [4, 4, 3], "dtype": "uint8", "digest": "not-a-digest"},
        }
        _rehash(snapshot)
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(restored["error"]["mhs_code"], "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        self.assertEqual(env.index, 0)
        held = Dict({"image": frame_box(shape), "mode": Discrete(4)})
        paired = FrameEnv(held, [{"image": screen, "mode": 1}])
        _count_setter(paired)
        _driver, _server, client, device = _serve_checkpoint(self, paired, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        snapshot = client.snapshot(device)
        del snapshot["state"]["world"]["observation"]["image"]
        _rehash(snapshot)
        paired.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(restored["error"]["mhs_code"], "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertEqual(paired.setters, 0)  # type: ignore[attr-defined]

    def test_a_well_formed_wrong_digest_is_recorded_and_cannot_be_rendered(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=8)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        snapshot = client.snapshot(device)
        recorded = digest_of(bytes([1]) * (4 * 4 * 3))
        snapshot["state"]["world"]["observation"]["frame"]["digest"] = recorded
        _rehash(snapshot)
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "completed", restored)
        self.assertEqual(restored["output"]["state_hash"],
                         canonical.state_hash(restored["output"]["state"]["world"]))
        self.assertEqual(restored["output"]["state_hash"],
                         client.read("world", device_id=device)["state_hash"])
        state = client.read("world", device_id=device)["state"]
        self.assertEqual(state["observation"]["frame"]["digest"], recorded)
        self.assertEqual(env.setters, 1)  # type: ignore[attr-defined]
        refused = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(refused["error"]["mhs_code"], "MHS.DEVICE.PRECONDITION_UNMET")

    def test_an_empty_observation_from_before_reset_restores(self) -> None:
        shape = (4, 4, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        snapshot = client.snapshot(device)
        self.assertEqual(snapshot["state"]["world"]["observation"], {})
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "completed", restored)
        state = client.read("world", device_id=device)["state"]
        self.assertEqual(state["observation"], {})
        self.assertEqual(env.setters, 1)  # type: ignore[attr-defined]
        self.assertEqual(env.index, 0)
        self.assertEqual(restored["output"]["state_hash"],
                         canonical.state_hash(restored["output"]["state"]["world"]))


class PublishedObservationTests(unittest.TestCase):
    def test_an_extra_field_cannot_enter_world(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=9)
        space = Dict({"image": frame_box(shape)})
        env = FrameEnv(space, [{"image": screen}])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        snapshot = client.snapshot(device)
        snapshot["state"]["world"]["observation"]["alias"] = _inline_values(screen.data, shape)
        _rehash(snapshot)
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(snapshot, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(restored["error"]["mhs_code"], "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        world = client.read("world", device_id=device)["state"]
        self.assertNotIn("alias", world["observation"])
        self.assertEqual(_frame_leaks(restored, len(screen.data), [screen.data]), [])

    def test_a_dict_field_named_frame_restores_its_own_snapshot(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=4)
        checkpoint = {"profile": "json_state_v1", "getter": "get_state", "setter": "set_state"}
        discrete = FrameEnv(Dict({"frame": Discrete(2)}), [{"frame": 1}])
        bridge = bridge_for(self, discrete, frame_min_samples=1, checkpoint=checkpoint)
        bridge.call(RESET, {})
        restored = bridge.restore(bridge.snapshot())
        self.assertEqual(restored["world"]["observation"], {"frame": {"index": 1}})
        camera = FrameEnv(Dict({"frame": frame_box(shape)}), [{"frame": screen}])
        bridge = bridge_for(self, camera, frame_min_samples=1, checkpoint=checkpoint)
        bridge.call(RESET, {})
        restored = bridge.restore(bridge.snapshot())
        self.assertEqual(restored["world"]["observation"]["frame"]["frame"]["digest"], digest_of(screen.data))

    def test_the_accepted_tuple_depth_round_trips_a_checkpoint(self) -> None:
        screen = Screen((4, 4, 3), fill=2)
        space, value = _tuple_chain(_MAX_FRAME_DEPTH, screen)
        env = FrameEnv(space, [value])
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        bridge.capabilities()
        bridge.call(RESET, {})
        world = bridge.world_state()
        self.assertIn("native_checkpoint", world)
        bridge.call(STEP, {"action": {"index": 0}})
        bridge.snapshot()
        deeper, nested = _tuple_chain(_MAX_FRAME_DEPTH + 1, screen)
        refused = bridge_for(self, FrameEnv(deeper, [nested]), frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            refused.capabilities()
        self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")


class ParentInfoTests(unittest.TestCase):
    def test_non_frame_outputs_match_the_parent_including_a_long_info_list(self) -> None:
        parent_cls = _parent_bridge_class()
        stats = list(range(16384))

        class MultiDiscrete:
            def __init__(self, nvec: tuple[int, ...]) -> None:
                self.nvec = tuple(nvec)

        cases = (
            ("discrete", lambda: FrameEnv(Discrete(3), [1]), {"stats": stats}),
            ("box", lambda: FrameEnv(Box(-1.0, 1.0, (2,), "float32"), [[0.25, -0.5]]), {"flag": True}),
            ("dict", lambda: FrameEnv(
                Dict({"a": Box(-1.0, 1.0, (2,), "float32"), "b": Box(0.0, 1.0, (1,), "float32")}),
                [{"a": [0.1, 0.2], "b": [0.3]}]), {}),
            ("tuple", lambda: FrameEnv(
                Tuple((Discrete(2), Box(-1.0, 1.0, (2,), "float32"))), [(1, [0.5, -0.5])]), {}),
            ("multi", lambda: FrameEnv(MultiDiscrete((2, 3)), [[1, 2]]), {}),
            ("grid", lambda: FrameEnv(Box(0, 255, (2, 2, 3), "uint8"), [grid((2, 2, 3), fill=1)]),
             {"note": "plain"}),
            ("long-info", lambda: FrameEnv(Discrete(2), [0]), {"stats": list(stats)}),
        )
        for name, factory, info in cases:
            with self.subTest(name=name):
                parent_env = factory()
                current_env = factory()
                parent_env.reset = (lambda seed=None, options=None, env=parent_env, payload=info:  # type: ignore[method-assign]
                                    (env.frames[0], dict(payload)))
                current_env.reset = (lambda seed=None, options=None, env=current_env, payload=info:  # type: ignore[method-assign]
                                     (env.frames[0], dict(payload)))
                parent = parent_cls(env=parent_env)
                current = GymnasiumBridge(env=current_env)
                self.addCleanup(parent.close)
                self.addCleanup(current.close)
                parent_caps = {item["capability_id"]: item.get("input_schema") for item in parent.capabilities()}
                current_caps = {item["capability_id"]: item.get("input_schema") for item in current.capabilities()}
                self.assertEqual(canonical.jcs(parent_caps), canonical.jcs(current_caps))
                self.assertNotIn(RENDER, parent_caps)
                parent_reset = parent.call(RESET, {})
                current_reset = current.call(RESET, {})
                self.assertEqual(canonical.jcs(parent_reset), canonical.jcs(current_reset))
                self.assertEqual(canonical.jcs(parent.world_state()), canonical.jcs(current.world_state()))
                self.assertEqual(parent._state_hash(), current._state_hash())
                if name == "long-info":
                    self.assertEqual(current.world_state()["info"]["stats"], stats)
                parent_step = parent.call(STEP, {"action": {"index": 0}})
                current_step = current.call(STEP, {"action": {"index": 0}})
                self.assertEqual(canonical.jcs(parent_step), canonical.jcs(current_step))
                self.assertEqual(canonical.jcs(parent.world_state()), canonical.jcs(current.world_state()))
                self.assertEqual(parent._state_hash(), current._state_hash())


if __name__ == "__main__":
    unittest.main()
