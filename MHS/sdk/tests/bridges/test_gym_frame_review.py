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
from types import SimpleNamespace
from typing import Any, Mapping

from mhs import canonical
from mhs.artifacts import CONTEXT_KEY, ArtifactPublisher, ArtifactScope, LocalArtifactStore
from mhs.bridge.base import BridgeContext
from mhs.bridge.gymnasium import GymnasiumBridge, is_frame_render_binding
from mhs.bridge.sim_host import ProcessHost
from mhs.client import MHSClient
from mhs.driver import DriverDefinitionError, GymnasiumDriver, build_manifest, build_server, close_server
from mhs.driver.check import TOOL_LIMIT_BYTES, Gate, _g3_frame_checkpoint
from mhs.errors import MHSError
from mhs.evidence import verify_bundle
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
        # A Tuple that is too short, a mapping where the Tuple is declared (the pixels would be published
        # under a name of the backend's choice), and a mapping where a leaf is declared.
        for name, observation in (("short", (image,)), ("mapping", {"pixels": image, "mode": 1}),
                                  ("leaf-mapping", (image, {"pixels": grid((4, 4, 3), fill=4)}))):
            with self.subTest(name=name):
                env = FrameEnv(pair, [observation])
                bridge = bridge_for(self, env, frame_min_samples=1)
                with self.assertRaises(MHSError) as caught:
                    bridge.call(RESET, {})
                self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
                self.assertEqual(bridge._episode, 0)
                self.assertEqual(bridge.read("world")["observation"], {})
        # The review's input: a one-element Tuple of a frame, and the backend returns plain rows under a key.
        rows = grid((4, 4, 3), fill=4)
        env = FrameEnv(Tuple((frame_box((4, 4, 3)),)), [{"pixels": rows}, {"pixels": rows}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RESET, {})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertEqual(bridge.read("world")["observation"], {})

    def test_a_step_that_faults_commits_nothing_of_itself(self) -> None:
        first, second = Screen((4, 4, 3), fill=1), Screen((4, 4, 3), fill=2)

        class _BadReward(FrameEnv):
            def step(self, action: Any):
                observation, _reward, terminated, truncated, info = super().step(action)
                return observation, float("nan"), terminated, truncated, info

        env = _BadReward(frame_box((4, 4, 3)), [first, second, second])
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})
        before = bridge.read("world")
        self.assertEqual(before["observation"]["frame"]["digest"], digest_of(first.data))
        with self.assertRaises(MHSError) as caught:
            bridge.call(STEP, {"ticks": 1, "action": {"index": 0}})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        after = bridge.read("world")
        # The frame, the tick and the state hash are still the ones of the last committed observation.
        self.assertEqual(after["observation"], before["observation"])
        self.assertEqual(after["tick"], before["tick"])
        self.assertEqual(canonical.jcs(after), canonical.jcs(before))

    def test_a_frame_is_a_descriptor_only_within_two_containers(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=5)
        pixels = grid(shape, fill=5)
        cases = (
            ("top", frame_box(shape), screen, (), {"frame": {"digest": digest_of(screen.data), "shape": [4, 4, 3]}}),
            ("dict", Dict({"image": frame_box(shape)}), {"image": screen}, ("image",),
             {"frame": {"digest": digest_of(screen.data)}}),
            ("tuple", Tuple((frame_box(shape), Discrete(2))), (screen, 1), ("items", 0),
             {"frame": {"digest": digest_of(screen.data)}}),
            ("dict-in-dict", Dict({"pixels": Dict({"top": frame_box(shape)})}),
             {"pixels": {"top": screen}}, ("pixels", "top"),
             {"frame": {"digest": digest_of(screen.data)}}),
            ("tuple-in-dict", Dict({"view": Tuple((frame_box(shape),))}),
             {"view": (screen,)}, ("view", "items", 0),
             {"frame": {"digest": digest_of(screen.data)}}),
            ("dict-in-tuple", Tuple((Dict({"cam": frame_box(shape)}),)),
             ({"cam": screen},), ("items", 0, "cam"),
             {"frame": {"digest": digest_of(screen.data)}}),
        )
        for name, space, value, path, expect in cases:
            with self.subTest(name=name):
                bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
                bridge.capabilities()
                leaf = _at(bridge.call(RESET, {})["observation"], path)
                self.assertEqual(leaf["frame"]["digest"], expect["frame"]["digest"])
                self.assertNotIn("values", leaf)
        # One container past the recognised depth is the parent's inline box.
        deep_space, deep_value = _wrapped(3, frame_box(shape), pixels)
        bridge = bridge_for(self, FrameEnv(deep_space, [deep_value]), frame_min_samples=1)
        listed = [item["capability_id"] for item in bridge.capabilities()]
        self.assertNotIn(RENDER, listed)
        leaf = _at(bridge.call(RESET, {})["observation"], _dict_path(3))
        self.assertEqual(leaf, {"values": pixels})
        self.assertNotIn("frame", leaf)

    def test_a_cyclic_observation_space_is_not_refused(self) -> None:
        space = Dict({})
        space.spaces["loop"] = space
        bridge = bridge_for(self, FrameEnv(space, [{}]))
        listed = [item["capability_id"] for item in bridge.capabilities()]
        self.assertIn(STEP, listed)
        self.assertNotIn(RENDER, listed)
        self.assertEqual(bridge.call(RESET, {})["observation"], {})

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


class IsolatedHostLimitTests(unittest.TestCase):
    def test_a_process_host_publishes_values_and_binds_no_render(self) -> None:
        """An isolated host keeps the main branch's observation path.

        The same box in-process is a descriptor.  Through the host it is
        ``{"values": ...}`` and ``cap.world.render.v1`` is not bound.
        """

        shape = (4, 4, 3)
        values = grid(shape, fill=4)
        direct = bridge_for(self, FrameEnv(frame_box(shape), [Screen(shape, fill=4)]), frame_min_samples=1)
        self.assertTrue(direct.serves_frames())
        self.assertIn(RENDER, [item["capability_id"] for item in direct.capabilities()])
        host = _StubHost(frame_box(shape), values)
        bridge = bridge_for(self, host, process=dict(HOST_PROFILE), host=host, frame_min_samples=1)
        self.assertFalse(bridge.serves_frames())
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation, {"values": values})
        self.assertNotIn("frame", observation)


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

    def test_a_frame_world_refuses_snapshot_and_restore_before_the_setter(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=3)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        gets = _count_getter(env)
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint=dict(_CHECKPOINT))
        bridge.call(RESET, {})
        held = bridge.read("world")["observation"]
        self.assertEqual(held["frame"]["digest"], digest_of(screen.data))
        gets["n"] = 0
        env.setters = 0  # type: ignore[attr-defined]
        stuffed = {"world": {"observation": {"values": _inline_values(screen.data, shape)}}}
        for label, call in (
            ("snapshot", lambda: bridge.snapshot()),
            ("restore-pixels", lambda: bridge.restore(stuffed)),
            ("restore-list", lambda: bridge.restore(["pixels", *screen.data])),
            ("validate", lambda: bridge.validate_restore({"not": "a checkpoint"})),
            ("call-snapshot", lambda: bridge.call("cap.world.snapshot.v1", {})),
            ("call-restore", lambda: bridge.call("cap.world.restore.v1", {"snapshot": stuffed})),
            ("call-restore-list", lambda: bridge.call("cap.world.restore.v1", {"snapshot": ["pixels"]})),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MHSError) as caught:
                    call()
                self.assertEqual(code(caught.exception), _NO_RESTORE)
                self.assertEqual(caught.exception.message, _NO_RESTORE_MESSAGE)
                self.assertEqual(_frame_leaks(
                    {"message": caught.exception.message, "data": getattr(caught.exception, "data", None)},
                    len(screen.data), [screen.data]), [])
        bridge.estop("halt")
        for label, call in (
            ("restore-after-estop", lambda: bridge.restore(stuffed)),
            ("call-restore-after-estop", lambda: bridge.call("cap.world.restore.v1", {"snapshot": stuffed})),
            ("call-snapshot-after-estop", lambda: bridge.call("cap.world.snapshot.v1", {})),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MHSError) as caught:
                    call()
                self.assertEqual(code(caught.exception), _NO_RESTORE)
                self.assertEqual(caught.exception.message, _NO_RESTORE_MESSAGE)
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        self.assertEqual(gets["n"], 0)
        self.assertEqual(bridge.read("world")["observation"], held)

    def test_a_frame_world_drops_the_checkpoint_and_the_frame_still_renders(self) -> None:
        shape = (4, 4)
        screen = Screen(shape, fill=8)
        env = FrameEnv(frame_box(shape), [screen])
        gets = _count_getter(env)

        def get_state() -> dict[str, Any]:
            gets["n"] += 1
            return {"index": env.index, "pixels": list(screen.data[:8])}

        env.get_state = get_state  # type: ignore[method-assign]
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint=dict(_CHECKPOINT))
        self.assertFalse(bridge.snapshot_supported)
        self.assertFalse(bridge.describe()["snapshot_supported"])
        bridge.call(RESET, {})
        world = bridge.read("world")
        self.assertNotIn("native_checkpoint", world)
        self.assertNotIn("values", world["observation"])
        self.assertEqual(world["observation"]["frame"]["digest"], digest_of(screen.data))
        self.assertEqual(gets["n"], 0)
        with self.assertRaises(MHSError) as caught:
            bridge.snapshot()
        self.assertEqual(code(caught.exception), _NO_RESTORE)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        rendered = bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"},
                               publisher_context(store, "kept"))
        self.assertEqual(rendered["media_type"], "image/png")
        self.assertTrue(png_matches(_staged_png(store, rendered["image_ref"]), screen.data, shape))
        self.assertEqual(env.renders, 0)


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
        # The MCP projection is the main branch's: the render tool carries the device's determinism like every
        # other tool and no key of its own.
        self.assertEqual(render["x-mhs"]["determinism"], step["x-mhs"]["determinism"])
        self.assertEqual(set(render["x-mhs"]), set(step["x-mhs"]))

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


_CHECKPOINT = {"profile": "json_state_v1", "getter": "get_state", "setter": "set_state"}
_NO_RESTORE = "MHS.PROTOCOL.UNSUPPORTED_FEATURE"
_NO_RESTORE_MESSAGE = "device declares fidelity.snapshot_restore=false"
_PARENT_PIN = "79c20f81"   # origin/main: per-position Tuple limits. Absent: the differential skips.


def _wrapped(levels: int, leaf_space: Any, leaf_value: Any, key: str = "n") -> tuple[Any, Any]:
    """``levels`` Dict wrappers around one leaf.  The leaf sits at container depth ``levels``."""

    space: Any = leaf_space
    value: Any = leaf_value
    for index in range(levels):
        space = Dict({f"{key}{index}": space})
        value = {f"{key}{index}": value}
    return space, value


def _tuple_wraps(levels: int, leaf_space: Any, leaf_value: Any) -> tuple[Any, Any]:
    space: Any = leaf_space
    value: Any = leaf_value
    for _ in range(levels):
        space = Tuple((space,))
        value = (value,)
    return space, value


def _at(document: Any, path: Any) -> Any:
    node = document
    for key in path:
        node = node[key]
    return node


def _dict_path(levels: int, *prefix: Any, key: str = "n") -> list:
    """Outer-to-inner keys of a chain :func:`_wrapped` built from index 0."""

    return [*prefix, *[f"{key}{index}" for index in range(levels - 1, -1, -1)]]


def _nested(levels: int, screen: Screen) -> tuple[Any, Any]:
    return _wrapped(levels, frame_box(screen.shape), screen)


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


def _parent_bridge_class() -> type:
    """The Gymnasium bridge at the pinned main-branch commit, loaded beside this one.

    The pin is an ancestor of this branch.  A checkout that does not have it
    skips the differential instead of failing the suite.
    """

    cached = getattr(_parent_bridge_class, "cached", None)
    if cached is not None:
        return cached
    try:
        source = subprocess.check_output(
            ["git", "show", f"{_PARENT_PIN}:MHS/sdk/src/mhs/bridge/gymnasium.py"],
            text=True, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise unittest.SkipTest(
            f"parent pin {_PARENT_PIN} is absent; the non-frame snapshot differential needs that commit"
        ) from exc
    source = source.replace("from .", "from mhs.bridge.")
    module = types.ModuleType("mhs.bridge._gymnasium_parent_pin")
    module.__package__ = "mhs.bridge"
    exec(compile(source, "gymnasium_parent_pin.py", "exec"), module.__dict__)
    _parent_bridge_class.cached = module.GymnasiumBridge  # type: ignore[attr-defined]
    return module.GymnasiumBridge


def _count_getter(env: FrameEnv) -> dict[str, int]:
    counter = {"n": 0}
    original = env.get_state

    def counting() -> dict[str, int]:
        counter["n"] += 1
        return original()

    env.get_state = counting  # type: ignore[method-assign]
    return counter


def _count_setter(env: FrameEnv) -> None:
    env.setters = 0  # type: ignore[attr-defined]
    original = env.set_state

    def counting(state: dict[str, int]) -> None:
        env.setters += 1  # type: ignore[attr-defined]
        original(state)

    env.set_state = counting  # type: ignore[method-assign]


def _outcome(fn: Any) -> tuple:
    """``("ok", value)`` or ``("err", code, message)`` for one bridge call."""

    try:
        return ("ok", fn())
    except MHSError as exc:
        return ("err", code(exc), exc.message)


def _published_leaf(fn: Any, path: Any) -> tuple:
    result = _outcome(fn)
    if result[0] != "ok":
        return result
    return ("ok", _at(result[1]["observation"], path))


def _bridges(test: unittest.TestCase, factory: Any, *, checkpoint: dict[str, Any] | None) -> tuple[Any, Any]:
    """A parent bridge and this branch's bridge over two environments from ``factory``."""

    kwargs: dict[str, Any] = {}
    if checkpoint is not None:
        kwargs["checkpoint"] = dict(checkpoint)
    parent = _parent_bridge_class()(env=factory(), **kwargs)
    current = GymnasiumBridge(env=factory(), **kwargs)
    test.addCleanup(parent.close)
    test.addCleanup(current.close)
    return parent, current


def _publication_driver(env: FrameEnv, *, checkpoint: bool, samples: int, device_id: str,
                        claim: bool | None = None) -> GymnasiumDriver:
    class Sim(GymnasiumDriver):
        pass

    Sim.device_id = device_id
    Sim.backends = {"fake": lambda: env}
    Sim.safe_state = "the synthetic screen stays readable and the world does not advance without a step"
    Sim.frame_min_samples = samples
    if checkpoint:
        Sim.checkpoint_by_backend = {"fake": dict(_CHECKPOINT)}
    if claim is not None:
        Sim.fidelity = {"snapshot_restore": claim}
    return Sim(backend="fake")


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
    def test_no_descriptor_sized_array_is_inline_in_a_step_world_or_evidence(self) -> None:
        shape = (8, 8, 3)
        screen = Screen(shape, fill=4)
        space = Dict({"pixels": Dict({"top": frame_box(shape)})})
        value = {"pixels": {"top": screen}}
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
        _count_setter(env)
        driver, _server, client, device = _serve_checkpoint(self, env, samples=minimum)
        manifest = build_manifest(driver)
        self.assertFalse(manifest["fidelity"]["snapshot_restore"])
        reset = client.invoke(RESET, {}, device_id=device)
        self.assertEqual(reset["status"], "completed", reset)
        stepped = client.invoke(STEP, {"action": {"index": 0}}, device_id=device)
        self.assertEqual(stepped["status"], "completed", stepped)
        world = client.read("world", device_id=device)
        with self.assertRaises(MHSError) as caught:
            client.snapshot(device)
        self.assertEqual(code(caught.exception), _NO_RESTORE)
        self.assertEqual(caught.exception.message, _NO_RESTORE_MESSAGE)
        planted = {"state": {"world": {"observation": {"values": list(screen.data)}}}}
        other = {"state": {"world": {"observation": {"values": list(bytes([9]) * len(screen.data))}}}}
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(planted, device)
        again = client.restore(other, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(restored["error"]["mhs_code"], _NO_RESTORE)
        self.assertEqual(restored["error"]["message"], _NO_RESTORE_MESSAGE)
        self.assertEqual(again["error"]["mhs_code"], _NO_RESTORE)
        self.assertEqual(restored["input_digest"], again["input_digest"])
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        evidence = client.export_evidence()
        self.assertTrue(verify_bundle(evidence).valid)
        frames = [screen.data]
        probe = {
            "nums": list(screen.data),
            "b64": base64.b64encode(screen.data).decode("ascii"),
            "hex": screen.data.hex(),
        }
        self.assertEqual(len(_frame_leaks(probe, minimum, frames)), 3)
        for label, document in (
            ("reset", reset),
            ("step", stepped),
            ("restore", restored),
            ("world", world),
            ("evidence", evidence),
        ):
            with self.subTest(label=label):
                self.assertEqual(_frame_leaks(document, minimum, frames), [])
        self.assertEqual(world["state"]["info"]["note"], [1, 2, 3])
        leaf = world["state"]["observation"]["pixels"]["top"]
        self.assertEqual(leaf["frame"]["digest"], digest_of(screen.data))
        copied = world["state"]["info"]["terminal_observation"]["pixels"]["top"]
        self.assertEqual(copied["frame"]["digest"], digest_of(screen.data))
        nested = world["state"]["info"]["final_info"]["terminal_observation"]["pixels"]["top"]
        self.assertEqual(nested["frame"]["digest"], digest_of(screen.data))


class FrameWorldPublicationTests(unittest.TestCase):
    def test_a_frame_world_is_published_as_a_driver_without_a_setter(self) -> None:
        frame = _publication_driver(
            FrameEnv(frame_box((8, 8)), [Screen((8, 8), fill=1)]),
            checkpoint=True, samples=1, device_id="frames/frame-fid")
        plain = _publication_driver(
            FrameEnv(Discrete(2), [0]), checkpoint=False, samples=1, device_id="frames/plain-fid")
        kept = _publication_driver(
            FrameEnv(Discrete(3), [1]), checkpoint=True, samples=1, device_id="frames/kept-fid")
        for driver in (frame, plain, kept):
            self.addCleanup(driver.close)
        frame_manifest = build_manifest(frame)
        plain_manifest = build_manifest(plain)
        kept_manifest = build_manifest(kept)
        self.assertFalse(frame_manifest["fidelity"]["snapshot_restore"])
        self.assertFalse(plain_manifest["fidelity"]["snapshot_restore"])
        self.assertEqual(frame_manifest["fidelity"], plain_manifest["fidelity"])
        self.assertTrue(kept_manifest["fidelity"]["snapshot_restore"])
        frame_ids = [item["capability_id"] for item in frame_manifest["capabilities"]]
        plain_ids = [item["capability_id"] for item in plain_manifest["capabilities"]]
        self.assertEqual([item for item in frame_ids if item != RENDER], plain_ids)
        self.assertIn(RENDER, frame_ids)
        self.assertNotIn(RENDER, plain_ids)
        self.assertNotIn("native_checkpoint", frame_manifest["resources"][0]["state_schema"]["properties"])
        self.assertNotIn("native_checkpoint", plain_manifest["resources"][0]["state_schema"]["properties"])
        self.assertIn("native_checkpoint", kept_manifest["resources"][0]["state_schema"]["properties"])
        for binding in frame_manifest["capabilities"]:
            self.assertIsNot(binding.get("exclusive"), True)
        self.assertFalse(frame.inner.describe()["snapshot_supported"])
        self.assertFalse(frame.inner.snapshot_supported)
        self.assertFalse(plain.inner.describe()["snapshot_supported"])
        self.assertTrue(kept.inner.describe()["snapshot_supported"])
        claimed = _publication_driver(
            FrameEnv(frame_box((4, 4)), [Screen((4, 4), fill=2)]),
            checkpoint=True, claim=True, samples=1, device_id="frames/claim-fid")
        self.addCleanup(claimed.close)
        self.assertFalse(build_manifest(claimed)["fidelity"]["snapshot_restore"])
        # A recognised frame publishes snapshot_restore false even when the class
        # claims true and configures no profile.  The definition error stays for
        # a space that is not a frame.
        unconfigured = _publication_driver(
            FrameEnv(frame_box((4, 4)), [Screen((4, 4), fill=3)]),
            checkpoint=False, claim=True, samples=1, device_id="frames/claim-none")
        self.addCleanup(unconfigured.close)
        self.assertFalse(build_manifest(unconfigured)["fidelity"]["snapshot_restore"])
        with self.assertRaises(DriverDefinitionError):
            _publication_driver(
                FrameEnv(Discrete(2), [0]),
                checkpoint=False, claim=True, samples=1, device_id="frames/claim-plain")

    def test_the_endpoint_refuses_a_frame_world_before_it_validates_the_snapshot(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=3)
        env = FrameEnv(frame_box(shape), [screen])
        _count_setter(env)
        _driver, _server, client, device = _serve_checkpoint(self, env, samples=1)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        held = client.read("world", device_id=device)["state"]["observation"]
        with self.assertRaises(MHSError) as caught:
            client.snapshot(device)
        self.assertEqual(code(caught.exception), _NO_RESTORE)
        self.assertEqual(caught.exception.message, _NO_RESTORE_MESSAGE)
        pixels = _inline_values(screen.data, shape)
        stuffed = {"state": {"world": {"observation": {"values": pixels}, "alias": pixels}}}
        other = {"observation": {"values": [1, 2, 3]}}
        env.setters = 0  # type: ignore[attr-defined]
        restored = client.restore(stuffed, device)
        again = client.restore(other, device)
        self.assertEqual(restored["status"], "rejected", restored)
        self.assertEqual(again["status"], "rejected", again)
        self.assertEqual(restored["error"]["mhs_code"], _NO_RESTORE)
        self.assertEqual(again["error"]["mhs_code"], _NO_RESTORE)
        self.assertEqual(restored["error"]["message"], _NO_RESTORE_MESSAGE)
        self.assertEqual(restored["input_digest"], again["input_digest"])
        self.assertEqual(_frame_leaks(restored, len(screen.data), [screen.data]), [])
        self.assertNotIn(b'"values"', canonical.jcs(restored))
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        not_an_object = client.restore(["pixels", *list(screen.data)], device)
        self.assertEqual(not_an_object["status"], "rejected", not_an_object)
        self.assertEqual(not_an_object["error"]["mhs_code"], "MHS.RESOURCE.STATE_INVALID")
        self.assertEqual(not_an_object["error"]["message"], "snapshot must be an object")
        self.assertEqual(_frame_leaks(not_an_object, len(screen.data), [screen.data]), [])
        self.assertEqual(env.setters, 0)  # type: ignore[attr-defined]
        state = client.read("world", device_id=device)["state"]
        self.assertEqual(state["observation"], held)
        rendered = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(rendered["status"], "completed", rendered)
        self.assertEqual(env.renders, 0)


class DeepLeafTests(unittest.TestCase):
    def test_a_non_frame_leaf_beside_a_camera_matches_the_parent(self) -> None:
        """A uint8 image past two containers stays the parent's leaf.

        The camera beside it is a descriptor.  Round 4's example is a float
        ``Box`` of shape ``(1, 1, 2)`` under 14 ``Tuple`` levels, plus a
        32-level ``Discrete``.  This branch drops the checkpoint, so its world
        read and step still publish the leaf.  The parent keeps the profile,
        and the checkpoint document can exceed the JSON depth bound.  A test
        that only compares the two errors stays green when both reads fail.
        """

        camera = grid((128, 128), fill=1)
        camera_space = frame_box((128, 128))
        float_space, float_value = _tuple_wraps(
            14, Box(-1.0, 1.0, (1, 1, 2), "float32"), [[[0.25, -0.5]]])
        chain_space, chain_value = _wrapped(32, Discrete(2), 1)
        cases = (
            ("tuple-14", Dict({"camera": camera_space, "deep": float_space}),
             {"camera": camera, "deep": float_value},
             ["deep", *("items", 0) * 14], {"values": [[[0.25, -0.5]]]}),
            ("dict-32", Dict({"camera": camera_space, "leaf": chain_space}),
             {"camera": camera, "leaf": chain_value},
             _dict_path(32, "leaf"), {"index": 1}),
        )
        for name, space, value, path, expect in cases:
            with self.subTest(name=name):
                for checkpoint in (None, dict(_CHECKPOINT)):
                    parent, current = _bridges(self, lambda space=space, value=value: FrameEnv(space, [value]),
                                               checkpoint=checkpoint)
                    self.assertIn(STEP, [item["capability_id"] for item in parent.capabilities()])
                    self.assertIn(STEP, [item["capability_id"] for item in current.capabilities()])
                    if checkpoint is not None:
                        self.assertEqual(_camera_names(current), ["observation.camera"])
                        with self.assertRaises(MHSError) as caught:
                            current.snapshot()
                        self.assertEqual(code(caught.exception), _NO_RESTORE)
                    parent_reset = _outcome(lambda: parent.call(RESET, {}))
                    current_reset = _outcome(lambda: current.call(RESET, {}))
                    self.assertEqual(parent_reset[0], "ok", parent_reset)
                    self.assertEqual(current_reset[0], "ok", current_reset)
                    self.assertEqual(_at(parent_reset[1]["observation"], path), expect)
                    self.assertEqual(_at(current_reset[1]["observation"], path), expect)
                    for label, call in (
                        ("world", lambda bridge: bridge.world_state()),
                        ("step", lambda bridge: bridge.call(STEP, {"action": {"index": 0}})),
                    ):
                        parent_leaf = _published_leaf(lambda bridge=parent, call=call: call(bridge), path)
                        current_leaf = _published_leaf(lambda bridge=current, call=call: call(bridge), path)
                        # Both failing is the regression.  This branch has to publish the leaf.
                        self.assertEqual(current_leaf, ("ok", expect), (label, current_leaf, parent_leaf))
                        if parent_leaf[0] == "ok":
                            self.assertEqual(parent_leaf, ("ok", expect), (label, parent_leaf))
                        elif checkpoint is not None:
                            self.assertEqual(parent_leaf[1], "MHS.RESOURCE.STATE_INVALID", parent_leaf)
                        else:
                            self.fail(f"{label}: parent read failed without a checkpoint: {parent_leaf}")

    def test_fifteen_dict_levels_of_discrete_match_the_parent(self) -> None:
        space, value = _wrapped(15, Discrete(4), 2)
        parent, current = _bridges(self, lambda: FrameEnv(space, [value]), checkpoint=dict(_CHECKPOINT))
        parent_caps = {item["capability_id"]: item.get("input_schema") for item in parent.capabilities()}
        current_caps = {item["capability_id"]: item.get("input_schema") for item in current.capabilities()}
        self.assertEqual(canonical.jcs(parent_caps), canonical.jcs(current_caps))
        for label, call in (
            ("reset", lambda bridge: bridge.call(RESET, {})),
            ("world", lambda bridge: bridge.world_state()),
            ("snapshot", lambda bridge: bridge.snapshot()),
            ("restore", lambda bridge: bridge.restore(bridge.snapshot())),
        ):
            with self.subTest(label=label):
                fresh_parent, fresh_current = _bridges(
                    self, lambda: FrameEnv(space, [value]), checkpoint=dict(_CHECKPOINT))
                if label in ("world", "snapshot", "restore"):
                    fresh_parent.call(RESET, {})
                    fresh_current.call(RESET, {})
                parent_out = _outcome(lambda: call(fresh_parent))
                current_out = _outcome(lambda: call(fresh_current))
                self.assertEqual(parent_out[0], "ok", parent_out)
                self.assertEqual(canonical.jcs(parent_out[1]), canonical.jcs(current_out[1]))


class ParentSnapshotTests(unittest.TestCase):
    def test_non_frame_snapshot_and_restore_match_the_parent(self) -> None:
        cases = (
            ("discrete", lambda: FrameEnv(Discrete(3), [1])),
            ("box", lambda: FrameEnv(Box(-1.0, 1.0, (2,), "float32"), [[0.25, -0.5]])),
            ("dict", lambda: FrameEnv(
                Dict({"speed": Box(-1.0, 1.0, (1,), "float32"), "frame": Discrete(2)}),
                [{"speed": [0.25], "frame": 1}])),
        )

        def normal(bridge: Any) -> Any:
            bridge.call(RESET, {})
            snapshot = bridge.snapshot()
            restored = bridge.restore(snapshot)
            return canonical.jcs({"snapshot": snapshot, "restored": restored})

        def before_reset(bridge: Any) -> Any:
            snapshot = bridge.snapshot()
            restored = bridge.restore(snapshot)
            return canonical.jcs({
                "observation": snapshot["world"]["observation"],
                "restored": restored,
            })

        def tampered(bridge: Any) -> Any:
            bridge.call(RESET, {})
            snapshot = bridge.snapshot()
            snapshot["world"]["observation"]["extra"] = "rewritten"
            restored = bridge.restore(snapshot)
            return canonical.jcs({
                "restored": restored,
                "extra": restored["world"]["observation"]["extra"],
                "digest_matches": canonical.digest(restored["world"]) == canonical.digest(snapshot["world"]),
            })

        for name, factory in cases:
            for label, run in (("normal", normal), ("before-reset", before_reset), ("tampered", tampered)):
                with self.subTest(name=name, label=label):
                    parent, current = _bridges(self, factory, checkpoint=dict(_CHECKPOINT))
                    self.assertEqual(_outcome(lambda: run(parent)), _outcome(lambda: run(current)))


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


class _Live(list):
    """A list the parent re-reads.  A cached encoding would keep the old contents."""


def _endpoint(test: unittest.TestCase, factory: Any, *, parent: bool, checkpoint: bool = False,
              device_id: str = "frames/endpoint"):
    """An in-process client and server.  ``parent`` serves the pinned bridge."""

    env = factory()

    class Sim(GymnasiumDriver):
        pass

    Sim.device_id = device_id
    Sim.backends = {"fake": lambda env=env: env}
    Sim.safe_state = "the synthetic screen stays readable and the world does not advance without a step"
    if checkpoint:
        Sim.checkpoint_by_backend = {"fake": dict(_CHECKPOINT)}
    if parent:
        parent_cls = _parent_bridge_class()

        def make_bridge(self, native: Any) -> Any:
            config = dict(_CHECKPOINT) if checkpoint else None
            return parent_cls(env=native, device_id=self.device_id, checkpoint=config)

        Sim.make_bridge = make_bridge  # type: ignore[method-assign]
    driver = Sim(backend="fake")
    server = build_server(driver)
    test.addCleanup(close_server, server)
    test.addCleanup(driver.close)
    client = MHSClient(server)
    client.hello()
    device = next(iter(server.devices.values())).device_id
    client.open_session([device], mode="simulated")
    return driver, client, device


def _receipt_view(receipt: Mapping[str, Any]) -> dict[str, Any]:
    error = receipt.get("error") if isinstance(receipt.get("error"), Mapping) else {}
    return {
        "status": receipt.get("status"),
        "output": receipt.get("output"),
        "state_hash_after": receipt.get("state_hash_after"),
        "mhs_code": error.get("mhs_code") if isinstance(error, Mapping) else None,
        "message": error.get("message") if isinstance(error, Mapping) else None,
    }


def _world_view(document: Mapping[str, Any]) -> dict[str, Any]:
    return {"state": document["state"], "state_hash": document["state_hash"]}


class ParentEndpointTests(unittest.TestCase):
    """Non-frame fixtures through an in-process endpoint, against the pinned bridge.

    Bridge-only comparisons stay green when the served document and the envelope
    hash diverge, and when a checkpoint payload loses ``stats``.  These assert
    the endpoint's world document and its hash.
    """

    def _pair(self, factory: Any, *, checkpoint: bool = False, tag: str = "pair"):
        parent = _endpoint(self, factory, parent=True, checkpoint=checkpoint, device_id=f"frames/{tag}-parent")
        current = _endpoint(self, factory, parent=False, checkpoint=checkpoint, device_id=f"frames/{tag}-current")
        return parent, current

    def _assert_same(self, parent: tuple, current: tuple, *, reset_info: Any = None) -> None:
        _parent_driver, parent_client, parent_device = parent
        _current_driver, current_client, current_device = current
        parent_reset = parent_client.invoke(RESET, {}, device_id=parent_device)
        current_reset = current_client.invoke(RESET, {}, device_id=current_device)
        self.assertEqual(_receipt_view(parent_reset), _receipt_view(current_reset))
        self.assertEqual(parent_reset["status"], "completed", parent_reset)
        parent_world = parent_client.read("world", device_id=parent_device)
        current_world = current_client.read("world", device_id=current_device)
        self.assertEqual(_world_view(parent_world), _world_view(current_world))
        self.assertEqual(current_world["state_hash"], canonical.state_hash(current_world["state"]))
        if reset_info is not None:
            self.assertEqual(current_world["state"]["info"], reset_info)
        parent_step = parent_client.invoke(STEP, {"action": {"index": 0}}, device_id=parent_device)
        current_step = current_client.invoke(STEP, {"action": {"index": 0}}, device_id=current_device)
        self.assertEqual(_receipt_view(parent_step), _receipt_view(current_step))
        # Two equal failures would also compare equal: the step must have run.
        self.assertEqual(parent_step["status"], "completed", parent_step)
        self.assertEqual(current_step["status"], "completed", current_step)
        self.assertEqual(
            _world_view(parent_client.read("world", device_id=parent_device)),
            _world_view(current_client.read("world", device_id=current_device)),
        )

    def test_long_info_matches_through_the_endpoint(self) -> None:
        stats = list(range(16384))

        def factory() -> FrameEnv:
            env = FrameEnv(Discrete(2), [0])
            env.reset = lambda seed=None, options=None, env=env: (env.frames[0], {"stats": list(stats)})  # type: ignore[method-assign]
            return env

        parent, current = self._pair(factory, tag="long")
        self._assert_same(parent, current, reset_info={"stats": stats})

    def test_checkpoint_stats_are_in_the_world_document_and_the_hash(self) -> None:
        stats = list(range(64))

        def factory() -> FrameEnv:
            env = FrameEnv(Discrete(3), [1])

            def get_state() -> dict[str, Any]:
                return {"index": env.index, "stats": list(stats)}

            env.get_state = get_state  # type: ignore[method-assign]
            env.reset = lambda seed=None, options=None, env=env: (env.frames[0], {"stats": list(stats)})  # type: ignore[method-assign]
            return env

        parent, current = self._pair(factory, checkpoint=True, tag="stats")
        current_driver = current[0]
        self.assertTrue(current_driver.inner.describe()["snapshot_supported"])
        self.assertTrue(current_driver.inner.snapshot_supported)
        self._assert_same(parent, current, reset_info={"stats": stats})
        # Step replaces info.  The checkpoint payload is still in the world the endpoint hashes.
        world = current[1].read("world", device_id=current[2])["state"]
        self.assertEqual(world["native_checkpoint"]["native_state"]["stats"], stats)
        self.assertEqual(current[1].read("world", device_id=current[2])["state_hash"], canonical.state_hash(world))
        # Dropping stats from the checkpoint changes the endpoint hash.
        stripped = copy.deepcopy(world)
        del stripped["native_checkpoint"]["native_state"]["stats"]
        self.assertNotEqual(canonical.state_hash(world), canonical.state_hash(stripped))

    def test_a_mutated_buffer_is_reread(self) -> None:
        def factory() -> FrameEnv:
            obs = _Live([0.25, -0.5])
            trace = _Live([1, 2, 3])
            env = FrameEnv(Box(-1.0, 1.0, (2,), "float32"), [obs])
            env.live_obs = obs  # type: ignore[attr-defined]
            env.live_trace = trace  # type: ignore[attr-defined]
            env.reset = lambda seed=None, options=None, obs=obs, trace=trace: (obs, {"trace": trace})  # type: ignore[method-assign]
            return env

        parent, current = self._pair(factory, tag="mutate")
        parent_driver, parent_client, parent_device = parent
        current_driver, current_client, current_device = current
        self.assertEqual(parent_client.invoke(RESET, {}, device_id=parent_device)["status"], "completed")
        self.assertEqual(current_client.invoke(RESET, {}, device_id=current_device)["status"], "completed")
        parent_driver.inner._env.live_obs[0] = 0.5
        current_driver.inner._env.live_obs[0] = 0.5
        parent_driver.inner._env.live_trace[0] = 9
        current_driver.inner._env.live_trace[0] = 9
        parent_world = parent_client.read("world", device_id=parent_device)
        current_world = current_client.read("world", device_id=current_device)
        self.assertEqual(_world_view(parent_world), _world_view(current_world))
        self.assertEqual(current_world["state"]["observation"], {"values": [0.5, -0.5]})
        self.assertEqual(current_world["state"]["info"], {"trace": [9, 2, 3]})
        self.assertEqual(current_world["state_hash"], canonical.state_hash(current_world["state"]))
        self.assertNotEqual(
            current_world["state_hash"],
            canonical.state_hash({"observation": {"values": [0.25, -0.5]}, "info": {"trace": [1, 2, 3]}}),
        )

    def test_twelve_nested_final_info_mappings_match_the_parent(self) -> None:
        node: Any = {"final_obs": [0.25, -0.5]}
        for _ in range(12):
            node = {"final_info": node}

        def factory(payload: Any = node) -> FrameEnv:
            env = FrameEnv(Discrete(2), [0])
            env.reset = lambda seed=None, options=None, env=env, payload=payload: (env.frames[0], payload)  # type: ignore[method-assign]
            return env

        parent, current = self._pair(factory, tag="nested")
        self._assert_same(parent, current, reset_info={})

    def test_a_valid_snapshot_restores_through_the_bridge_as_on_the_parent(self) -> None:
        # The unrehashed case below is refused by the server before the bridge sees it.  This one passes the
        # server's hash check and reaches the bridge's own validation and restore, on both revisions.
        def factory() -> FrameEnv:
            env = FrameEnv(Discrete(4), [0, 1, 2, 3])

            def get_state() -> dict[str, Any]:
                return {"index": env.index, "stats": [4, 5, 6]}

            env.get_state = get_state  # type: ignore[method-assign]
            return env

        views = []
        for parent_flag, tag in ((True, "restore-parent"), (False, "restore-current")):
            _driver, client, device = _endpoint(
                self, factory, parent=parent_flag, checkpoint=True, device_id=f"frames/{tag}")
            self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
            snapshot = client.snapshot(device)
            before = client.read("world", device_id=device)
            self.assertEqual(client.invoke(STEP, {"action": {"index": 0}}, device_id=device)["status"], "completed")
            self.assertNotEqual(_world_view(client.read("world", device_id=device)), _world_view(before))
            restored = client.restore(snapshot, device)
            self.assertEqual(restored["status"], "completed", restored)
            after = client.read("world", device_id=device)
            self.assertEqual(_world_view(after), _world_view(before))
            views.append((_world_view(before), _world_view(after), restored["output"].get("state_hash")))
        self.assertEqual(views[0], views[1])

    def test_an_unrehashed_snapshot_is_refused_by_the_endpoint(self) -> None:
        def factory() -> FrameEnv:
            env = FrameEnv(Discrete(4), [2])

            def get_state() -> dict[str, Any]:
                return {"index": env.index, "stats": [4, 5, 6]}

            env.get_state = get_state  # type: ignore[method-assign]
            return env

        for parent_flag, tag in ((True, "tamper-parent"), (False, "tamper-current")):
            _driver, client, device = _endpoint(
                self, factory, parent=parent_flag, checkpoint=True, device_id=f"frames/{tag}")
            self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
            snapshot = client.snapshot(device)
            tampered = copy.deepcopy(snapshot)
            tampered["state"]["world"]["native_checkpoint"]["native_state"]["stats"] = [0]
            tampered["snapshot"] = tampered["state"]
            restored = client.restore(tampered, device)
            self.assertEqual(restored["status"], "rejected", restored)
            self.assertEqual(restored["error"]["mhs_code"], "MHS.CONFLICT.STATE_HASH")
            self.assertIn("does not recompute", restored["error"]["message"])


class RenderBindingTests(unittest.TestCase):
    def test_only_this_bridges_frame_render_is_recognised(self) -> None:
        frame = {
            "capability_id": "cap.world.render.v1",
            "native": "the retained frame of the last observation",
            "determinism": "exact",
            "semantics": {"effects": ["measurement.capture"]},
        }
        manual = {**frame, "native": "env.render()", "determinism": "seeded", "exclusive": True}
        self.assertTrue(is_frame_render_binding(frame))
        self.assertFalse(is_frame_render_binding(manual))
        self.assertFalse(is_frame_render_binding({"capability_id": "cap.world.step.v1", "determinism": "seeded"}))


class FrameCheckpointWarningTests(unittest.TestCase):
    def test_a_real_profile_on_a_frame_warns_and_an_opt_out_does_not(self) -> None:
        frame = _publication_driver(
            FrameEnv(frame_box((8, 8)), [Screen((8, 8), fill=1)]),
            checkpoint=True, samples=1, device_id="frames/warn-frame")
        plain = _publication_driver(
            FrameEnv(Discrete(2), [0]), checkpoint=True, samples=1, device_id="frames/warn-plain")
        self.addCleanup(frame.close)
        self.addCleanup(plain.close)

        def findings(driver: GymnasiumDriver, backend: str = "fake") -> list[str]:
            gate = Gate("G3", "driver definition")
            _g3_frame_checkpoint(SimpleNamespace(cls=type(driver), instance=driver, backend=backend), gate)
            return [item.code for item in gate.findings]

        self.assertEqual(findings(frame), ["G3.FRAME_CHECKPOINT"])
        self.assertEqual(findings(plain), [])

        class Mixed(GymnasiumDriver):   # a frame on the fake, a checkpoint only on a sim backend without one
            pass

        Mixed.device_id = "frames/warn-mixed"
        Mixed.backends = {"fake": lambda: FrameEnv(frame_box((8, 8)), [Screen((8, 8), fill=1)]),
                          "sim": lambda: FrameEnv(Discrete(2), [0])}
        Mixed.safe_state = "the synthetic screen stays readable and the world does not advance without a step"
        Mixed.frame_min_samples = 1
        Mixed.checkpoint_by_backend = {"sim": {"profile": "json_state_v1", "getter": "get_state",
                                               "setter": "set_state"}}
        mixed = Mixed(backend="fake")
        self.addCleanup(mixed.close)
        self.assertEqual(findings(mixed, "fake"), [])     # the sim checkpoint is not dropped by the fake's frame

        class OptOut(GymnasiumDriver):
            pass

        OptOut.device_id = "frames/warn-opt"
        OptOut.backends = {"fake": lambda: FrameEnv(frame_box((8, 8)), [Screen((8, 8), fill=1)])}
        OptOut.safe_state = "the synthetic screen stays readable and the world does not advance without a step"
        OptOut.frame_min_samples = 1
        OptOut.checkpoint_by_backend = {"fake": {"profile": "none", "reason": "the pixels are the observation"}}
        opted = OptOut(backend="fake")
        self.addCleanup(opted.close)
        self.assertEqual(findings(opted), [])


if __name__ == "__main__":
    unittest.main()
