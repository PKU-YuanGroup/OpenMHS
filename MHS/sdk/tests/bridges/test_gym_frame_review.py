"""Regression tests for the frame-descriptor review (T2b).

Each test names one finding. Several guards already held on the tree that
introduced descriptors (HxWxC counting, a public reset/step of a reused buffer,
``--artifacts`` forwarding); they stay so a later edit cannot drop them.
"""
from __future__ import annotations

import asyncio
import threading
import time
import unittest
from typing import Any

from mhs import canonical
from mhs.artifacts import CONTEXT_KEY, ArtifactPublisher, ArtifactScope, LocalArtifactStore
from mhs.bridge.base import BridgeContext
from mhs.bridge.gymnasium import GymnasiumBridge
from mhs.bridge.sim_host import ProcessHost, decode_host_value
from mhs.bridge import sim_host_child
from mhs.client import MHSClient
from mhs.driver import DriverDefinitionError, GymnasiumDriver, build_server, close_server
from mhs.driver.check import TOOL_LIMIT_BYTES
from mhs.errors import MHSError
from mhs.mcp import MCPPolicy, MCPProjection
from tests.bridges.test_gym_async import PROFILE
from tests.bridges.test_gym_frames import (
    RESET, RENDER, STEP, Box, Dict, Discrete, FrameEnv, Screen, Tuple, code, digest_of,
    frame_box, publisher_context, serve,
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


class AsyncRenderTests(unittest.TestCase):
    def test_render_runs_on_the_owned_loop_and_is_busy_while_a_step_is_owned(self) -> None:
        env = _AsyncFrame()
        profile = {**PROFILE, "step_timeout_s": 0.25, "close_timeout_s": 1.0}
        bridge = bridge_for(self, env, frame_min_samples=1, asynchronous=profile, device_id="frames/async")
        bridge.call(RESET, {})
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        failed: list[BaseException] = []

        def step() -> None:
            try:
                bridge.call(STEP, {"action": {"index": 0}})
            except BaseException as exc:  # noqa: BLE001 - the bound expires; the coroutine stays owned
                failed.append(exc)

        worker = threading.Thread(target=step)
        worker.start()
        self.assertTrue(env.started.wait(2))
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(code(failed[0]), "MHS.OUTCOME.UNKNOWN")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "busy"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.BUSY")
        self.assertEqual(env.render_threads, [])
        env.release.set()
        self.assertTrue(env.settled.wait(2))
        caller = threading.current_thread().name
        out = bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "idle"))
        self.assertEqual(out["media_type"], "image/png")
        self.assertEqual(env.render_threads, ["mhs-gym-owned-async"])
        self.assertNotEqual(env.render_threads[0], caller)
        self.assertEqual(bridge._tick, 0)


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
            "final_info": {"final_observation": nested, "steps": 3},
            "other": [1, 2, 3],
        }
        env = FrameEnv(frame_box(shape), [screen])
        env.reset = lambda seed=None, options=None: (screen, info)  # type: ignore[method-assign]
        bridge = bridge_for(self, env, frame_min_samples=1)
        world = bridge.call(RESET, {})
        served = bridge.read("world")["info"]
        self.assertEqual(served["final_observation"]["frame"]["digest"], digest_of(final.data))
        self.assertEqual(served["final_obs"]["frame"]["digest"], digest_of(screen.data))
        self.assertEqual(served["final_info"]["final_observation"]["frame"]["digest"], digest_of(nested.data))
        self.assertEqual(served["final_info"]["steps"], 3)
        self.assertEqual(served["other"], [1, 2, 3])
        self.assertNotIn("values", canonical.jcs(served).decode())
        self.assertEqual(world["observation"]["frame"]["digest"], digest_of(screen.data))

    def test_a_non_frame_info_copy_stays_a_raw_list(self) -> None:
        space = Box(-1.0, 1.0, (2,), "float32")
        env = FrameEnv(space, [[0.25, -0.5]])
        env.reset = lambda seed=None, options=None: ([0.25, -0.5], {"final_observation": [0.25, -0.5]})  # type: ignore[method-assign]
        bridge = bridge_for(self, env)
        bridge.call(RESET, {})
        info = bridge.read("world")["info"]
        self.assertEqual(info, {"final_observation": [0.25, -0.5]})

    def test_a_legacy_inline_frame_becomes_a_descriptor_and_a_mismatch_says_why(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=3)
        env = FrameEnv(frame_box(shape), [screen])
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        bridge.call(RESET, {})
        snapshot = bridge.snapshot()
        inline = _inline_values(screen.data, shape)
        snapshot["world"]["observation"] = {"values": inline}
        snapshot["world"]["info"] = {"final_observation": inline, "flag": True}
        restored = bridge.restore(snapshot)
        frame = restored["world"]["observation"]["frame"]
        self.assertEqual(frame["digest"], digest_of(screen.data))
        self.assertEqual(restored["world"]["info"]["final_observation"]["frame"]["digest"], frame["digest"])
        self.assertNotIn("values", restored["world"]["observation"])
        self.assertEqual(restored["world"]["native_checkpoint"]["native_state"], {"index": 0})
        bad = bridge.snapshot()
        bad["world"]["observation"] = {"values": [1, 2, 3]}
        with self.assertRaises(MHSError) as caught:
            bridge.restore(bad)
        self.assertEqual(code(caught.exception), "MHS.CONFLICT.SNAPSHOT_MISMATCH")
        self.assertIn("does not match the declared space", caught.exception.message)
        self.assertEqual(env.index, 0)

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
        self.assertIn("8192", observation["unavailable"]["caller"])
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        encoded = canonical.jcs(observation)
        self.assertNotIn(b"2,2,2", encoded)

    def test_a_render_that_changes_checkpointed_state_fails_and_the_state_is_restored(self) -> None:
        env = _MutatingRender()
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        bridge.call(RESET, {})
        before = bridge._state_hash()
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "mutate"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("checkpoint", caught.exception.message)
        self.assertEqual(env.counter, 0)
        self.assertEqual(env.renders, 1)
        self.assertEqual(bridge._state_hash(), before)
        self.assertEqual(bridge._tick, 0)
        env.fail_setter = True
        env.counter = 0
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "setter"))
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")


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


class ConversionTests(unittest.TestCase):
    def test_bounds_are_read_once_and_a_cyclic_render_faults_without_walking_forever(self) -> None:
        low, high = _CountingBound(0), _CountingBound(255)
        space = Box(low, high, (128, 128), "uint8")
        screen = Screen((128, 128), fill=1)
        bridge = bridge_for(self, FrameEnv(space, [screen, Screen((128, 128), fill=2)]))
        bridge.call(RESET, {})
        bridge.call(STEP, {"action": {"index": 0}})
        self.assertEqual((low.calls, high.calls), (1, 1))

        cycle: list[Any] = []
        cycle.append(cycle)
        env = FrameEnv(frame_box((4, 4, 3)), [Screen((4, 4, 3))], render_mode="rgb_array", rendered=cycle)
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        started = time.monotonic()
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "cycle"))
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertEqual(env.renders, 1)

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
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"}, publisher_context(store, "full"))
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
        bridge.call(RENDER, {"width": 4, "height": 4, "camera": "render"},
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


class _AsyncFrame:
    def __init__(self) -> None:
        self.observation_space = frame_box((4, 4, 3))
        self.action_space = Discrete(2)
        self.render_mode = "rgb_array"
        self.screen = Screen((4, 4, 3), fill=3)
        self.started = threading.Event()
        self.release = threading.Event()
        self.settled = threading.Event()
        self.render_threads: list[str] = []

    def reset(self, **kwargs: Any) -> Any:
        return self.screen, {}

    async def step(self, action: Any) -> Any:
        self.started.set()
        while not self.release.is_set():
            await asyncio.sleep(0.01)
        self.settled.set()
        return self.screen, 0.0, False, False, {}

    def render(self) -> Screen:
        self.render_threads.append(threading.current_thread().name)
        return self.screen

    def close(self) -> None:
        self.release.set()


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


class _MutatingRender:
    def __init__(self) -> None:
        self.observation_space = frame_box((4, 4, 3))
        self.action_space = Discrete(2)
        self.render_mode = "rgb_array"
        self.screen = Screen((4, 4, 3), fill=1)
        self.counter = 0
        self.renders = 0
        self.fail_setter = False

    def reset(self, seed: int | None = None, options: Any = None) -> Any:
        return self.screen, {}

    def step(self, action: Any) -> Any:
        return self.screen, 0.0, False, False, {}

    def render(self) -> Screen:
        self.renders += 1
        self.counter += 1
        return self.screen

    def get_state(self) -> dict[str, int]:
        return {"counter": self.counter}

    def set_state(self, state: dict[str, int]) -> None:
        if self.fail_setter:
            raise RuntimeError("setter failed")
        self.counter = int(state["counter"])

    def close(self) -> None:
        return None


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


def _camera_names(bridge: GymnasiumBridge) -> list[str]:
    return [name for name, _path in bridge._classified_fields() if name == "render" or True]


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


# The camera-name helper above is replaced once the bridge publishes fields.
def _camera_names(bridge: Any) -> list[str]:  # noqa: F811
    entry = next(item for item in bridge.capabilities() if item["capability_id"] == RENDER)
    camera = entry["input_schema"]["properties"]["camera"]
    if "enum" in camera:
        return list(camera["enum"])
    # The endpoint's bridge is the driver.  The camera list lives on the inner Gymnasium bridge.
    inner = getattr(bridge, "inner", None)
    target = inner if inner is not None and hasattr(inner, "_published_camera_names") else bridge
    return list(target._published_camera_names())


if __name__ == "__main__":
    unittest.main()
