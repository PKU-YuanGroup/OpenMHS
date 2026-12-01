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
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any, Mapping
from unittest.mock import PropertyMock, patch

from mhs import canonical
from mhs.artifacts import CONTEXT_KEY, ArtifactPublisher, ArtifactScope, LocalArtifactStore
from mhs.bridge.base import BridgeContext
from mhs.bridge.gymnasium import GymnasiumBridge, is_frame_render_binding
from mhs.bridge.sim_host import HostUnavailable, ProcessHost
from mhs.client import MHSClient
from mhs.driver import DriverDefinitionError, GymnasiumDriver, build_manifest, build_server, close_server
from mhs.driver.check import TOOL_LIMIT_BYTES, Gate, _g3_frame_checkpoint
from mhs.errors import MHSError
from mhs.evidence import verify_bundle
from mhs.mcp import MCPPolicy, MCPProjection
from tests.bridges.sim_host_fixture import ArrayWorld, CameraWorld, RCSCameraWorld
from tests.bridges.test_gym_frames import (
    RESET, RENDER, STEP, Box, Dict, Discrete, FrameEnv, Screen, Tuple, code, digest_of,
    frame_box, grid, png_matches, publisher_context, serve,
)
from tests.bridges.test_sim_host import ARRAY_PROFILE, NUMPY, PROFILE as HOST_PROFILE, host as process_host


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

class ObservationFaultTests(unittest.TestCase):
    def test_a_none_observation_and_a_wrong_shape_are_published(self) -> None:
        env = _TickEnv(none_reset=True)
        bridge = bridge_for(self, env, frame_min_samples=1)
        reset = bridge.call(RESET, {})
        # A None observation is stored as no observation. Main publishes {}.
        self.assertEqual(reset["observation"], {})
        self.assertEqual(bridge._episode, 1)
        self.assertEqual(env.steps, 0)

        env = _TickEnv()
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})
        stepped = bridge.call(STEP, {"ticks": 1, "action": {"index": 0}})
        self.assertEqual(env.steps, 1)
        self.assertEqual(bridge._tick, 1)
        self.assertEqual(set(stepped["observation"]), {"values"})
        self.assertNotIn("frame", stepped["observation"])

    def test_an_integer_key_observation_dict_stays_byte_identical(self) -> None:
        space = Dict({1: Box(0, 10, (2,), "float32")})
        bridge = bridge_for(self, FrameEnv(space, [{1: [1.0, 2.0]}]))
        listed = [item["capability_id"] for item in bridge.capabilities()]
        self.assertIn(STEP, listed)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(canonical.jcs(observation), canonical.jcs({"1": {"values": [1.0, 2.0]}}))

    def test_a_container_that_is_not_the_space_is_published(self) -> None:
        """A mismatched container is the main branch's publication. It is not a fault."""

        image = Screen((4, 4, 3), fill=4)
        space = Dict({"image": frame_box((4, 4, 3)), "mode": Discrete(4)})
        held = {"image": image, "mode": 1}
        bridge = bridge_for(self, FrameEnv(space, [held]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["image"]["frame"]["digest"], digest_of(image.data))
        self.assertEqual(observation["mode"], {"index": 1})
        self.assertEqual(bridge._episode, 1)
        listed = bridge_for(self, FrameEnv(space, [[image, 1]]), frame_min_samples=1)
        listed_obs = listed.call(RESET, {})["observation"]
        self.assertEqual(set(listed_obs), {"values"})
        self.assertNotIn("frame", canonical.jcs(listed_obs).decode())
        pair = Tuple((frame_box((4, 4, 3)), Discrete(2)))
        mapped = bridge_for(self, FrameEnv(pair, [{"pixels": image}]), frame_min_samples=1)
        mapped_obs = mapped.call(RESET, {})["observation"]
        self.assertNotIn("frame", canonical.jcs(mapped_obs).decode())
        self.assertEqual(mapped._episode, 1)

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
        self.assertIn("non-finite", caught.exception.message)
        after = bridge.read("world")
        # Main stores the observation, then refuses the reward, and does not advance the tick.
        self.assertEqual(after["observation"]["frame"]["digest"], digest_of(second.data))
        self.assertEqual(after["tick"], before["tick"])
        self.assertEqual(after["reward"], before["reward"])

    def test_shallow_frames_keep_their_camera_names(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=5)
        cases = (
            ("observation", frame_box(shape), screen, ()),
            ("observation.image", Dict({"image": frame_box(shape)}), {"image": screen}, ("image",)),
            ("observation.items.0", Tuple((frame_box(shape), Discrete(2))), (screen, 1), ("items", 0)),
            ("observation.pixels.top", Dict({"pixels": Dict({"top": frame_box(shape)})}),
             {"pixels": {"top": screen}}, ("pixels", "top")),
            ("observation.view.items.0", Dict({"view": Tuple((frame_box(shape),))}),
             {"view": (screen,)}, ("view", "items", 0)),
            ("observation.items.0.cam", Tuple((Dict({"cam": frame_box(shape)}),)),
             ({"cam": screen},), ("items", 0, "cam")),
            ("observation.items.0.items.0", Tuple((Tuple((frame_box(shape),)),)),
             ((screen,),), ("items", 0, "items", 0)),
        )
        for name, space, value, path in cases:
            with self.subTest(name=name):
                bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
                self.assertEqual(_camera_names(bridge), [name])
                leaf = _at(bridge.call(RESET, {})["observation"], path)
                self.assertEqual(leaf, {"frame": {"digest": digest_of(screen.data),
                                                  "dtype": "uint8", "shape": list(shape)}})

    def test_deep_frame_paths_and_info_copies_use_the_same_depth_limit(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=5)
        pixels = screen.tolist()
        at_limit = "x" * 57  # Including /0/data gives exactly 64 characters.
        over_limit = "x" * 58
        space = Dict({
            "cam": Tuple((Dict({"data": frame_box(shape)}),)),
            at_limit: Tuple((Dict({"data": frame_box(shape)}),)),
            over_limit: Tuple((Dict({"data": frame_box(shape)}),)),
            "four": Tuple((Dict({"rgb": Dict({"data": frame_box(shape)})}),)),
            "deep": Tuple((Dict({"rgb": Dict({"extra": Dict({"data": frame_box(shape)})})}),)),
        })
        value = {"cam": ({"data": pixels},), at_limit: ({"data": pixels},),
                 over_limit: ({"data": pixels},), "four": ({"rgb": {"data": pixels}},),
                 "deep": ({"rgb": {"extra": {"data": pixels}}},)}

        class CopyEnv(FrameEnv):
            def reset(self, seed=None, options=None):
                return value, {"final_observation": value, "final_obs": value,
                               "final_info": {"terminal_observation": value}}

        bridge = bridge_for(self, CopyEnv(space, [value]), frame_min_samples=1)
        self.assertEqual(_camera_names(bridge), ["cam/0/data", f"{at_limit}/0/data", "four/0/rgb/data"])
        reset = bridge.call(RESET, {})
        observation = reset["observation"]
        expected = {"frame": {"shape": list(shape), "dtype": "uint8", "digest": digest_of(screen.data)}}
        for key in ("cam", at_limit, over_limit):
            self.assertEqual(observation[key]["items"][0]["data"], expected)
        self.assertEqual(_at(observation, ("four", "items", 0, "rgb", "data")), expected)
        self.assertEqual(_at(observation, ("deep", "items", 0, "rgb", "extra", "data")), {"values": pixels})
        info = bridge.read("world")["info"]
        for copy in (info["final_observation"], info["final_obs"], info["final_info"]["terminal_observation"]):
            for key in ("cam", at_limit, over_limit):
                self.assertEqual(copy[key][0]["data"], expected)
            self.assertEqual(_at(copy, ("four", 0, "rgb", "data")), expected)
            self.assertEqual(_at(copy, ("deep", 0, "rgb", "extra", "data")), pixels)

    def test_a_cyclic_observation_space_is_not_refused(self) -> None:
        space = Dict({})
        space.spaces["loop"] = space
        bridge = bridge_for(self, FrameEnv(space, [{}]))
        listed = [item["capability_id"] for item in bridge.capabilities()]
        self.assertIn(STEP, listed)
        self.assertNotIn(RENDER, listed)
        self.assertEqual(bridge.call(RESET, {})["observation"], {})

    def test_an_int8_list_of_byte_samples_is_a_descriptor_and_a_second_reset_rereads(self) -> None:
        shape = (4, 4, 3)
        nested = _grid(shape, fill=3)
        value = _Int8List(nested, shape)
        bridge = bridge_for(self, FrameEnv(frame_box(shape), [value]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        count = 4 * 4 * 3
        self.assertEqual(observation["frame"]["digest"], digest_of(bytes([3]) * count))
        self.assertNotEqual(observation["frame"]["digest"], digest_of(value.tobytes()))

        screen = Screen(shape, fill=4)
        env = FrameEnv(frame_box(shape), [screen])
        bridge = bridge_for(self, env, frame_min_samples=1)
        first = bridge.call(RESET, {})["observation"]["frame"]["digest"]
        screen.data = bytes([9]) * len(screen.data)
        second = bridge.call(RESET, {})["observation"]["frame"]["digest"]
        self.assertEqual(first, digest_of(bytes([4]) * (4 * 4 * 3)))
        self.assertEqual(second, digest_of(screen.data))
        self.assertNotEqual(first, second)

    def test_colliding_served_names_are_not_a_frame_world(self) -> None:
        shape = (4, 4, 3)
        first, second = Screen(shape, fill=1), Screen(shape, fill=2)
        space = Dict({1: frame_box(shape), "1": frame_box(shape)})
        bridge = bridge_for(self, FrameEnv(space, [{1: first, "1": second}]), frame_min_samples=1)
        self.assertFalse(bridge.serves_frames())
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        served = bridge.call(RESET, {})["observation"]
        self.assertNotIn("frame", canonical.jcs(served).decode())
        self.assertIn("values", served["1"])
        aliased = Dict({
            1: Discrete(2),
            "items": Tuple((frame_box(shape),)),
            "items.items.0": frame_box(shape),
        })
        observation = {1: 0, "items": (first,), "items.items.0": second}
        other = bridge_for(self, FrameEnv(aliased, [observation]), frame_min_samples=1)
        self.assertFalse(other.serves_frames())
        published = other.call(RESET, {})["observation"]
        self.assertNotIn("frame", canonical.jcs(published).decode())

    def test_a_legacy_name_collision_keeps_a_new_camera_inline_and_preserves_checkpoint(self) -> None:
        box = frame_box((4, 4))
        chw_shape = (3, 4, 5)
        space = Dict({"a.b": box, "a": Dict({"b": box}), "extra": frame_box(chw_shape)})
        first, second, extra = grid((4, 4), 1), grid((4, 4), 2), grid(chw_shape)
        env = FrameEnv(space, [{"a.b": first, "a": {"b": second}, "extra": extra}])
        bridge = bridge_for(self, env, frame_min_samples=1, checkpoint=dict(_CHECKPOINT))
        bridge.call(RESET, {})
        world = bridge.read("world")
        self.assertFalse(bridge.serves_frames())
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        self.assertTrue(bridge.snapshot_supported)
        self.assertIn("native_checkpoint", world)
        self.assertEqual(world["observation"], {
            "a.b": {"values": first}, "a": {"b": {"values": second}}, "extra": {"values": extra},
        })

    def test_colliding_new_camera_names_stay_inline_without_disabling_existing_frames(self) -> None:
        box = frame_box((4, 4))
        pixels = grid((4, 4))
        chw_shape = (3, 4, 5)
        chw = Screen(chw_shape, fill=7)
        space = Dict({
            "frames": Tuple((Dict({"rgb/data": box}),)),
            "frames/0": Dict({"rgb": Dict({"data": box})}),
            "observation.cam": Tuple((Dict({"data": box}),)),
            "a": Dict({"b": frame_box(chw_shape)}),
            "cam/0/data": box,
            "a.b": box,
        })
        value = {
            "frames": ({"rgb/data": pixels},), "frames/0": {"rgb": {"data": pixels}},
            "observation.cam": ({"data": pixels},), "a": {"b": chw},
            "cam/0/data": pixels, "a.b": pixels,
        }
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        self.assertEqual(_camera_names(bridge), ["observation.cam/0/data", "observation.a.b"])
        observation = bridge.call(RESET, {})["observation"]
        for key in ("cam/0/data", "a.b"):
            self.assertIn("frame", observation[key])
        for path in (("frames", "items", 0, "rgb/data"), ("frames/0", "rgb", "data"),
                     ("observation.cam", "items", 0, "data")):
            self.assertEqual(_at(observation, path), {"values": pixels})
        self.assertEqual(observation["a"]["b"], {"values": chw.tolist()})

    def test_an_existing_camera_remains_the_default_render_target(self) -> None:
        new_shape, existing_shape = (2, 3), (4, 4)
        new, existing = Screen(new_shape, fill=3), Screen(existing_shape, fill=5)
        space = Dict({"a": Dict({"b": Dict({"c": frame_box(new_shape)})}), "z": frame_box(existing_shape)})
        env = FrameEnv(space, [{"a": {"b": {"c": new}}, "z": existing}])
        driver, server, client, device = serve(env)
        self.addCleanup(driver.close)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        image = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        self.assertTrue(png_matches(image, existing.data, existing_shape))
        receipt = client.invoke(RENDER, {"camera": "a/b/c", "width": 3, "height": 2}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)


class IsolatedHostLimitTests(unittest.TestCase):
    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_constructing_a_bridge_during_host_startup_defers_frame_discovery(self) -> None:
        host = process_host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE, start=False)
        starting, resume = threading.Event(), threading.Event()
        spawn = host._spawn

        def held_spawn() -> None:
            starting.set()
            if not resume.wait(10):
                raise RuntimeError("test did not release host startup")
            spawn()

        with patch.object(host, "_spawn", side_effect=held_spawn), ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(host.start)
            try:
                self.assertTrue(starting.wait(5))
                self.assertEqual(host.state()["state"], "starting")
                bridge = bridge_for(self, host, process=ARRAY_PROFILE, host=host)
                self.assertIsNone(bridge._frame_world)
            finally:
                resume.set()
            worker.result(timeout=ARRAY_PROFILE["start_timeout_s"] + 5)
        self.assertTrue(bridge.serves_frames())

    def test_a_hosted_space_read_failure_leaves_frame_discovery_pending(self) -> None:
        shape = (4, 4, 3)
        host = _StubHost(frame_box(shape), Screen(shape, fill=4).tolist())
        host.start()
        with patch.object(_StubHost, "observation_space", new_callable=PropertyMock,
                          side_effect=HostUnavailable("space temporarily unreadable")) as space:
            bridge = bridge_for(self, host, process=HOST_PROFILE, host=host, frame_min_samples=1)
            space.assert_not_called()
            self.assertFalse(bridge.serves_frames())
            self.assertIsNone(bridge._frame_world)
        self.assertTrue(bridge.serves_frames())

    def test_reentrant_frame_discovery_does_not_start_a_host(self) -> None:
        host = process_host(self, start=False)

        class GuardedBridge(GymnasiumBridge):
            def __getattribute__(self, name):
                if name == "_env" and self._frames_reentered():
                    raise AssertionError("environment accessed while holding the frame lock")
                return super().__getattribute__(name)

        bridge = GuardedBridge(env=host, process=HOST_PROFILE, host=host)
        self.addCleanup(bridge.close)
        with bridge._frames_lock:
            self.assertFalse(bridge.serves_frames())
            self.assertIsNone(bridge.action_space)
            self.assertIsNone(bridge._frame_world)
            self.assertEqual(host.state()["state"], "new")
        self.assertFalse(bridge.serves_frames())
        self.assertEqual(host.state()["state"], "ready")

    def test_a_process_host_classifies_a_small_camera_by_the_configured_threshold(self) -> None:
        shape = (4, 4, 3)
        screen = Screen(shape, fill=4)
        direct = bridge_for(self, FrameEnv(frame_box(shape), [screen]), frame_min_samples=1)
        self.assertTrue(direct.serves_frames())
        self.assertIn(RENDER, [item["capability_id"] for item in direct.capabilities()])
        host = _StubHost(frame_box(shape), screen.tolist())
        bridge = bridge_for(self, host, process=dict(HOST_PROFILE), host=host, frame_min_samples=1)
        self.assertFalse(host.started)
        self.assertTrue(bridge.serves_frames())
        self.assertIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        self.assertEqual(bridge.call(RESET, {})["observation"], direct.call(RESET, {})["observation"])

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_hosted_cameras_and_depth_match_in_process_publication_and_render(self) -> None:
        host = process_host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE,
                            start=False, three_cameras=True)
        hosted = bridge_for(self, host, process=ARRAY_PROFILE, host=host)
        direct = bridge_for(self, ArrayWorld(three_cameras=True))
        self.assertFalse(host.started)
        self.assertIsNone(hosted._frame_world)
        for bridge in (hosted, direct):
            self.assertIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
            self.assertTrue(bridge.serves_frames())
            self.assertFalse(bridge.snapshot_supported)

        store = LocalArtifactStore(max_artifact_bytes=4 * 1024 * 1024)
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        for cap, args in ((RESET, {"seed": 11}), (STEP, {"ticks": 1, "action": {"index": 0}})):
            got, expected = hosted.call(cap, args), direct.call(cap, args)
            self.assertEqual(got, expected)
            self.assertEqual(hosted.world_state(), direct.world_state())
            observation = got["observation"]
            self.assertEqual(observation["depth"]["values"][0][0], 2.75 if cap == RESET else 3.0)
            del got, expected
            for camera in ("front", "left", "right"):
                with self.subTest(cap=cap, camera=camera):
                    self.assertEqual(observation[camera]["frame"]["shape"], [720, 1280, 3])
                    self.assertEqual(observation[camera]["frame"]["dtype"], "uint8")
                    render = {"camera": f"observation.{camera}", "width": 1280, "height": 720}
                    images = []
                    for tag, bridge in (("hosted", hosted), ("direct", direct)):
                        result = bridge.call(RENDER, render, publisher_context(store, f"{cap}-{tag}-{camera}"))
                        images.append(_staged_png(store, result["image_ref"]))
                    self.assertEqual(images[0], images[1])
                    self.assertTrue(images[0].startswith(b"\x89PNG\r\n\x1a\n"))

        malformed = {"seed": 11, "options": {"invalid": "wrong_shape"}}
        observation = hosted.call(RESET, malformed)["observation"]
        self.assertEqual(observation, direct.call(RESET, malformed)["observation"])
        self.assertEqual(observation["front"], {"values": [[0] * 64 for _ in range(64)]})

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_rcs_cameras_publish_and_render_in_process_and_hosted(self) -> None:
        host = process_host(self, entry=".sim_host_fixture:RCSCameraWorld", profile=ARRAY_PROFILE, start=False)
        env = RCSCameraWorld()
        direct = bridge_for(self, env)
        hosted = bridge_for(self, host, process=ARRAY_PROFILE, host=host)
        store = LocalArtifactStore(max_artifact_bytes=4 * 1024 * 1024)
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        names = ("frames/bird_eye/rgb/data", "frames/left_wrist/rgb/data", "frames/right_wrist/rgb/data")
        for mode, bridge in (("direct", direct), ("hosted", hosted)):
            with self.subTest(mode=mode):
                self.assertCountEqual(_camera_names(bridge), names)
                observation = bridge.call(RESET, {})["observation"]
                self.assertEqual(bridge.call(STEP, {"action": {"index": 0}})["observation"], observation)
                self.assertEqual(bridge.world_state()["observation"], observation)
                self.assertEqual(observation["state"], {"values": [0.25, -0.5]})
                for name in names:
                    with self.subTest(camera=name):
                        path = name.split("/")
                        pixels = _at(env.observation, path).tobytes(order="C")
                        self.assertEqual(_at(observation, path), {"frame": {
                            "shape": [720, 1280, 3], "dtype": "uint8", "digest": digest_of(pixels),
                        }})
                        result = bridge.call(RENDER, {"camera": name, "width": 1280, "height": 720},
                                             publisher_context(store, f"{mode}-{path[1]}"))
                        self.assertEqual((result["width"], result["height"]), (1280, 720))
                        png = _staged_png(store, result["image_ref"])
                        self.assertTrue(png_matches(png, pixels, (720, 1280, 3)))

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_channel_first_camera_publishes_and_renders_in_process_and_hosted(self) -> None:
        camera = CameraWorld(channel_first=True)
        equivalent = CameraWorld()
        host = process_host(self, entry=".sim_host_fixture:CameraWorld", profile=ARRAY_PROFILE,
                            start=False, channel_first=True)
        cases = (
            ("direct-hwc", bridge_for(self, equivalent), equivalent.image),
            ("direct-chw", bridge_for(self, camera), camera.image),
            ("hosted-chw", bridge_for(self, host, process=ARRAY_PROFILE, host=host), camera.image),
        )
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        expected_png = None
        for name, bridge, pixels in cases:
            with self.subTest(name=name):
                frame = {"shape": list(pixels.shape), "dtype": "uint8",
                         "digest": digest_of(pixels.tobytes(order="C"))}
                observation = bridge.call(RESET, {})["observation"]
                self.assertEqual(set(observation), {"frame"})
                self.assertEqual(observation["frame"], frame)
                step = bridge.call(STEP, {"ticks": 1, "action": {"index": 0}})
                self.assertEqual(step["observation"], {"frame": frame})
                self.assertEqual(bridge.world_state()["observation"], {"frame": frame})
                result = bridge.call(RENDER, {"width": 640, "height": 480}, publisher_context(store, name))
                self.assertEqual((result["width"], result["height"]), (640, 480))
                png = _staged_png(store, result["image_ref"])
                if name == "direct-hwc":
                    self.assertTrue(png_matches(png, pixels.tobytes(), (480, 640, 3)))
                    expected_png = png
                else:
                    self.assertEqual(png, expected_png)


class InfoAndRestoreTests(unittest.TestCase):
    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_reset_receipt_hash_includes_full_size_depth_four_info_cameras(self) -> None:
        class CopyEnv(RCSCameraWorld):
            def reset(self, seed=None, options=None):
                return self.observation, {"final_info": {"terminal_observation": self.observation}}

        driver, server, client, device = serve(CopyEnv(), samples=16384, store=False)
        self.addCleanup(driver.close)
        self.addCleanup(close_server, server)
        receipt = client.invoke(RESET, {}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        world = client.read("world", device_id=device)
        self.assertEqual(receipt["state_hash_after"], world["state_hash"])
        state = world["state"]
        frames = state["info"]["final_info"]["terminal_observation"]["frames"]
        self.assertEqual(set(frames), {"bird_eye", "left_wrist", "right_wrist"})
        for name, camera in frames.items():
            descriptor = camera["rgb"]["data"]
            self.assertEqual(descriptor["frame"]["shape"], [720, 1280, 3])
            self.assertEqual(descriptor, state["observation"]["frames"][name]["rgb"]["data"])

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

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_world_read_keeps_info_inline_when_serialization_replaces_the_environment(self) -> None:
        import numpy

        pixels = numpy.full((4, 4), 7, dtype=numpy.uint8)
        camera_space = Dict({"cam": frame_box((4, 4))})
        plain_space = Dict({"cam": Box(0, 200, (4, 4), "uint8")})
        env = FrameEnv(camera_space, [{"cam": pixels}])
        replacement = FrameEnv(plain_space, [{"cam": pixels}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        bridge.call(RESET, {})

        class SwapEnvironment:
            calls = 0

            def tolist(self) -> list[int]:
                self.calls += 1
                bridge._env = replacement
                return [1]

        swap = SwapEnvironment()
        bridge._last_info = {"final_observation": {"cam": pixels}, "swap": swap}
        try:
            first = bridge.read("world")
            self.assertIs(bridge._env, replacement)
            self.assertEqual(swap.calls, 1)
            self.assertEqual(first["observation"], {"cam": {"values": pixels.tolist()}})
            self.assertEqual(first["info"], {"final_observation": {"cam": pixels.tolist()}, "swap": [1]})
            self.assertEqual(bridge.read("world")["info"], first["info"])
        finally:
            bridge._env = env
            replacement.close()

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
        direct = {
            "snapshot": (_NOT_BOUND, _SNAPSHOT_MESSAGE),
            "restore-pixels": (_NOT_BOUND, _PROFILE_MESSAGE),
            "restore-list": (_NOT_BOUND, _PROFILE_MESSAGE),
            "validate": (_NOT_BOUND, _PROFILE_MESSAGE),
            "call-snapshot": (_NOT_BOUND, _SNAPSHOT_MESSAGE),
            "call-restore": (_NOT_BOUND, _PROFILE_MESSAGE),
            "call-restore-list": ("MHS.CAPABILITY.INPUT_INVALID", "snapshot must be an object"),
        }
        calls = {
            "snapshot": lambda: bridge.snapshot(),
            "restore-pixels": lambda: bridge.restore(stuffed),
            "restore-list": lambda: bridge.restore(["pixels", *screen.data]),
            "validate": lambda: bridge.validate_restore({"not": "a checkpoint"}),
            "call-snapshot": lambda: bridge.call("cap.world.snapshot.v1", {}),
            "call-restore": lambda: bridge.call("cap.world.restore.v1", {"snapshot": stuffed}),
            "call-restore-list": lambda: bridge.call("cap.world.restore.v1", {"snapshot": ["pixels"]}),
        }
        for label, call in calls.items():
            with self.subTest(label=label):
                with self.assertRaises(MHSError) as caught:
                    call()
                expect_code, expect_message = direct[label]
                self.assertEqual(code(caught.exception), expect_code)
                self.assertEqual(caught.exception.message, expect_message)
                self.assertEqual(_frame_leaks(
                    {"message": caught.exception.message, "data": getattr(caught.exception, "data", None)},
                    len(screen.data), [screen.data]), [])
        bridge.estop("halt")
        after_estop = {
            "restore-after-estop": ("MHS.SAFETY.ESTOP_ENGAGED", lambda: bridge.restore(stuffed)),
            "call-restore-after-estop": (
                "MHS.SAFETY.ESTOP_ENGAGED", lambda: bridge.call("cap.world.restore.v1", {"snapshot": stuffed})),
            "call-snapshot-after-estop": (_NOT_BOUND, lambda: bridge.call("cap.world.snapshot.v1", {})),
        }
        for label, (expect_code, call) in after_estop.items():
            with self.subTest(label=label):
                with self.assertRaises(MHSError) as caught:
                    call()
                self.assertEqual(code(caught.exception), expect_code)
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
        self.assertEqual(code(caught.exception), _NOT_BOUND)
        self.assertEqual(caught.exception.message, _SNAPSHOT_MESSAGE)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        rendered = bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"},
                               publisher_context(store, "kept"))
        self.assertEqual(rendered["media_type"], "image/png")
        self.assertTrue(png_matches(_staged_png(store, rendered["image_ref"]), screen.data, shape))
        self.assertEqual(env.renders, 0)


class OmissionAndCheckpointRenderTests(unittest.TestCase):
    def test_an_oversized_frame_is_a_descriptor_and_not_a_camera(self) -> None:
        wide = Screen((1, 16384), fill=2)
        bridge = bridge_for(self, FrameEnv(frame_box((1, 16384)), [wide]))
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["frame"]["shape"], [1, 16384])
        self.assertEqual(observation["frame"]["dtype"], "uint8")
        self.assertEqual(observation["frame"]["digest"], digest_of(wide.data))
        self.assertNotIn("values", observation)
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
        one_camera = one["inputSchema"]["properties"]["camera"]
        self.assertNotIn("enum", one_camera)
        self.assertEqual(one_camera["default"], "observation")
        self.assertIn("default", one_camera)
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
        self.assertNotIn("enum", one["inputSchema"]["properties"]["camera"])
        self.assertEqual(one["inputSchema"]["properties"]["camera"]["default"], "observation")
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

    def test_a_frame_that_refuses_c_order_tobytes_uses_the_json_route(self) -> None:
        class Refuses(Screen):
            def tobytes(self, order: str = "C") -> bytes:
                raise TypeError(order)

        screen = Refuses((4, 4), fill=1)
        bridge = bridge_for(self, FrameEnv(frame_box((4, 4)), [screen]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["frame"]["digest"], digest_of(screen.data))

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
_NOT_BOUND = "MHS.CAPABILITY.NOT_BOUND"
_SNAPSHOT_MESSAGE = (
    "protocol snapshots require an explicit json_state_v1 checkpoint profile; "
    "declare snapshot_restore=false or configure a source-backed JSON getter/setter"
)
_PROFILE_MESSAGE = "JSON checkpoint profile is not configured"
_PARENT_PIN = "1130c46e"   # origin/main. Absent: the differential skips. Never HEAD.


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
        """Deep non-frame leaves retain the parent's publication.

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
                        self.assertEqual(code(caught.exception), _NOT_BOUND)
                        self.assertEqual(caught.exception.message, _SNAPSHOT_MESSAGE)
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


class RoundEightReviewTests(unittest.TestCase):
    """The four ways round 8's transform could differ from the main branch's publication."""

    def test_each_context_has_one_encoding_of_a_frame(self) -> None:
        rows = grid((4, 4), fill=3)

        # A Dict field NAMED "values" that returns a bare list: main publishes {"values": rows}, which is
        # not a frame node (the field's node would be {"values": {"values": rows}}).
        def bare() -> FrameEnv:
            return FrameEnv(Dict({"values": frame_box((4, 4))}), [copy.deepcopy(rows)])

        parent, current = _bridges(self, bare, checkpoint=None)
        current._frame_min_samples = 1
        expected = parent.call(RESET, {})["observation"]
        bridge = bridge_for(self, bare(), frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        self.assertEqual(bridge.call(RESET, {})["observation"], expected)
        self.assertEqual(expected, {"values": rows})

        # A copy in info that is a {"values": rows} mapping: main's jsonable publishes a valid copy of a
        # top-level frame as the bare rows, so this mapping is not a frame there.
        class _InfoEnv(FrameEnv):
            def reset(self, seed: Any = None, options: Any = None):
                observation, _info = super().reset(seed, options)
                return observation, {"final_observation": {"values": copy.deepcopy(rows)},
                                     "terminal_observation": copy.deepcopy(rows)}

        bridge = bridge_for(self, _InfoEnv(frame_box((4, 4)), [copy.deepcopy(rows)]), frame_min_samples=1)
        out = bridge.call(RESET, {})
        self.assertEqual(set(out["observation"]), {"frame"})
        info = bridge.read("world")["info"]
        self.assertEqual(info["final_observation"], {"values": rows})          # left as main publishes it
        self.assertEqual(info["terminal_observation"], out["observation"])     # the bare rows are a frame

    def test_the_shortcut_is_taken_only_at_the_frozen_path_and_for_an_exact_array(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover - the SDK itself does not need numpy
            self.skipTest("numpy is not installed")
        box = frame_box((4, 4))
        space = Dict({"cam": box})
        first = numpy.full((4, 4), 3, "uint8")
        moved = numpy.full((4, 4), 5, "uint8")
        env = FrameEnv(space, [{"cam": first}, {"new": moved}, {"new": moved}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        self.assertEqual(bridge.call(RESET, {})["observation"]["cam"]["frame"]["digest"], digest_of(first.tobytes()))
        # The backend moves the same Box object to another key after the classification froze "cam".
        del space.spaces["cam"]
        space.spaces["new"] = box
        stepped = bridge.call(STEP, {"ticks": 1, "action": {"index": 0}})["observation"]
        self.assertEqual(stepped, {"new": {"values": moved.tolist()}})              # main's publication

        class ndarray(numpy.ndarray):  # noqa: N801 - a subclass that only carries the name
            def tolist(self):  # type: ignore[override]
                return [[3] * 4 for _ in range(4)]

        ndarray.__module__ = "numpy"
        impostor = numpy.full((4, 4), 9, "uint8").view(ndarray)
        bridge = bridge_for(self, FrameEnv(frame_box((4, 4)), [impostor]), frame_min_samples=1)
        digest = bridge.call(RESET, {})["observation"]["frame"]["digest"]
        self.assertEqual(digest, digest_of(bytes([3]) * 16))    # what main's encoder publishes (tolist), not the buffer

    def test_render_returns_the_frame_the_world_document_names(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        # Two native keys with one served name: main publishes the later one under "1".
        space = Dict({1: frame_box((4, 4)), "1": Box(0, 200, (4, 4), "uint8")})
        threes, nines = numpy.full((4, 4), 3, "uint8"), numpy.full((4, 4), 9, "uint8")
        env = FrameEnv(space, [{1: threes, "1": nines}], render_mode="rgb_array")
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        world = client.read("world", device_id=device)["state"]["observation"]
        digest = world["1"]["frame"]["digest"]
        self.assertEqual(digest, digest_of(nines.tobytes()))
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        self.assertTrue(png_matches(blob, nines.tobytes(), (4, 4)))     # the frame the descriptor names
        self.assertFalse(png_matches(blob, threes.tobytes(), (4, 4)))

    def test_a_space_that_cannot_be_read_yet_opens_as_on_the_main_branch(self) -> None:
        class _LateSpace:
            """An environment whose observation space exists only after its first reset."""

            render_mode = None

            def __init__(self) -> None:
                self.action_space = Discrete(2)
                self._space = Discrete(3)
                self._ready = False

            @property
            def observation_space(self) -> Any:
                if not self._ready:
                    raise RuntimeError("the space is built by the first reset")
                return self._space

            def reset(self, seed: Any = None, options: Any = None):
                self._ready = True
                return 1, {}

            def step(self, action: Any):
                return 2, 0.0, False, False, {}

            def close(self) -> None:
                pass

        parent, current = _bridges(self, _LateSpace, checkpoint=None)
        self.assertEqual(_outcome(lambda: current.call(RESET, {})), _outcome(lambda: parent.call(RESET, {})))
        self.assertEqual(_outcome(lambda: current.call(STEP, {"ticks": 1, "action": {"index": 0}})),
                         _outcome(lambda: parent.call(STEP, {"ticks": 1, "action": {"index": 0}})))
        self.assertFalse(current.serves_frames())


class RoundNineReviewTests(unittest.TestCase):
    """Paths are the served ones, a Tuple wrapper is exact, and a render reads one sample."""

    def test_a_native_key_served_under_another_name_is_not_the_frame_field(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.full((4, 4), 3, "uint8")

        # True equals 1 as a Python key and is served as "True": main publishes it inline there.
        def boolean_key() -> FrameEnv:
            return FrameEnv(Dict({1: frame_box((4, 4))}), [{True: pixels.copy()}])

        parent = _parent_bridge_class()(env=boolean_key())
        self.addCleanup(parent.close)
        current = bridge_for(self, boolean_key(), frame_min_samples=1)
        self.assertTrue(current.serves_frames())
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual(expected, {"True": {"values": pixels.tolist()}})
        self.assertEqual(current.call(RESET, {})["observation"], expected)
        self.assertEqual(current.read("world")["observation"], parent.read("world")["observation"])

        # A sibling key whose comparison raises is never compared: the reset completes as on main.
        class _Key:
            def __hash__(self) -> int:
                return 7

            def __eq__(self, other: Any) -> bool:
                if other is self:
                    return True
                raise RuntimeError("this key is not comparable")

            def __str__(self) -> str:
                return "odd"

        odd = _Key()
        space = Dict({"cam": frame_box((4, 4)), odd: Box(0.0, 1.0, (2,), "float32")})
        bridge = bridge_for(self, FrameEnv(space, [{"cam": pixels.copy(), odd: [0.25, 0.5]}]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["cam"]["frame"]["digest"], digest_of(pixels.tobytes()))
        self.assertEqual(observation["odd"], {"values": [0.25, 0.5]})

    def test_a_mapping_that_only_contains_items_is_the_tuple_wrapper(self) -> None:
        rows = grid((4, 4), fill=3)
        other = SimpleNamespace()      # a space of no recognised kind: main publishes its value as plain JSON

        def factory() -> FrameEnv:
            space = Dict({1: Tuple((frame_box((4, 4)),)), "1": other})
            return FrameEnv(space, [{"1": {"items": [{"values": copy.deepcopy(rows)}], "marker": "non tuple"}}])

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        current = bridge_for(self, factory(), frame_min_samples=1)
        self.assertTrue(current.serves_frames())
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual(expected["1"]["marker"], "non tuple")
        self.assertEqual(current.call(RESET, {})["observation"], expected)

    def test_render_reads_one_sample_and_needs_no_indexing(self) -> None:
        first, second = grid((4, 4), fill=3), grid((4, 4), fill=9)

        class _Alternating:
            """A retained frame whose samples alternate between two valid pictures."""

            shape, dtype = (4, 4), "uint8"

            def __init__(self) -> None:
                self.calls = 0
                self.in_render = False
                self.render_calls: list[int] = []

            def tolist(self) -> Any:
                self.calls += 1
                if self.in_render:
                    self.render_calls.append(self.calls)
                return copy.deepcopy(first if self.calls % 2 else second)

        frame_object = _Alternating()
        env = FrameEnv(frame_box((4, 4)), [frame_object], render_mode="rgb_array")
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        inner_render = driver.inner._render

        def marked(args: Any, context: Any) -> Any:
            frame_object.in_render = True
            try:
                return inner_render(args, context)
            finally:
                frame_object.in_render = False

        driver.inner._render = marked
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        # Samples so far: one for the reset's output and one for each world read the server made; the render
        # took exactly one more, and its picture is that sample (odd calls give ``first``, even ``second``).
        self.assertEqual(len(frame_object.render_calls), 1)       # the render sampled the frame once
        rendered = first if frame_object.render_calls[0] % 2 else second
        self.assertTrue(png_matches(blob, bytes(value for row in rendered for value in row), (4, 4)))

        class _NoIndex(list):
            """A Tuple value that can be iterated and refuses indexing."""

            def __getitem__(self, index: Any) -> Any:
                raise RuntimeError("this sequence is not indexable")

        frame = grid((4, 4), fill=5)
        env = FrameEnv(Tuple((frame_box((4, 4)),)), [_NoIndex([frame])], render_mode="rgb_array")
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        self.assertTrue(png_matches(blob, bytes(value for row in frame for value in row), (4, 4)))


class RoundTenReviewTests(unittest.TestCase):
    def test_a_key_is_converted_once_and_matched_as_an_exact_string(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.full((4, 4), 3, "uint8")

        class _Shifting:
            """A key whose first ``str`` is "elsewhere" and whose later ones are "1"."""

            def __init__(self) -> None:
                self.calls = 0

            def __hash__(self) -> int:
                return hash(1)

            def __eq__(self, other: Any) -> bool:
                return other == 1 if not isinstance(other, _Shifting) else other is self

            def __str__(self) -> str:
                self.calls += 1
                return "elsewhere" if self.calls == 1 else "1"

        def factory() -> FrameEnv:
            return FrameEnv(Dict({1: frame_box((4, 4))}), [{_Shifting(): pixels.copy()}])

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        current = bridge_for(self, factory(), frame_min_samples=1)
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual(expected, {"elsewhere": {"values": pixels.tolist()}})     # main: inline under that name
        self.assertEqual(current.call(RESET, {})["observation"], expected)

        class _Name(str):
            """What a key's ``__str__`` may return: a ``str`` subclass that refuses comparison."""

            __hash__ = str.__hash__

            def __eq__(self, other: Any) -> bool:
                raise RuntimeError("this name is not comparable")

        class _Named:
            def __hash__(self) -> int:
                return 11

            def __str__(self) -> str:
                return _Name("mode")

        # The sibling is a Box that is NOT a frame (bounded by 200): its node reaches the path comparison.
        space = Dict({"cam": frame_box((4, 4))})
        named = _Named()
        space.spaces[named] = Box(0, 200, (4, 4), "uint8")
        sibling = numpy.full((4, 4), 7, "uint8")
        bridge = bridge_for(self, FrameEnv(space, [{"cam": pixels.copy(), named: sibling}]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]           # main completes this reset too
        self.assertEqual(observation["cam"]["frame"]["digest"], digest_of(pixels.tobytes()))
        inline = [value for key, value in observation.items() if str.__str__(key) == "mode"]
        self.assertEqual(inline, [{"values": sibling.tolist()}])      # the sibling's rows stay inline

    def test_a_key_that_is_an_instance_of_a_str_subclass_is_served_like_any_other(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class CameraKey(str):
            """A stable key: a ``str`` subclass whose ``__str__`` returns itself."""

            def __str__(self) -> str:
                return self

        shape = (4, 4)
        screen = Screen(shape, fill=6)
        values = {
            "array": (numpy.full(shape, 4, "uint8"), bytes([4]) * 16),
            "rows": ([[5] * 4 for _ in range(4)], bytes([5]) * 16),
            "screen": (screen, screen.data),
        }
        for label, (value, data) in values.items():
            with self.subTest(value=label):
                key = CameraKey("cam")
                env = FrameEnv(Dict({key: frame_box(shape)}), [{key: value}], render_mode="rgb_array")
                driver, server, client, device = serve(env, samples=1)
                self.addCleanup(close_server, server)
                self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
                world = client.read("world", device_id=device)["state"]["observation"]
                self.assertEqual(world["cam"]["frame"]["digest"], digest_of(data))
                receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
                self.assertEqual(receipt["status"], "completed", receipt)
                blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
                self.assertTrue(png_matches(blob, data, shape))

        # The same for an observation copy in info published under such a key.
        rows = [[5] * 4 for _ in range(4)]

        class _InfoEnv(FrameEnv):
            def reset(self, seed: Any = None, options: Any = None):
                observation, _info = super().reset(seed, options)
                return observation, {CameraKey("final_observation"): copy.deepcopy(rows)}

        bridge = bridge_for(self, _InfoEnv(frame_box(shape), [copy.deepcopy(rows)]), frame_min_samples=1)
        out = bridge.call(RESET, {})
        info = bridge.read("world")["info"]
        self.assertEqual(info["final_observation"], out["observation"])

    def test_render_refuses_a_node_another_key_put_in_the_frames_place(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.full((4, 4), 3, "uint8")
        lookalike = {"frame": {"shape": [4, 4], "dtype": "uint8", "digest": digest_of(pixels.tobytes())}}
        # The frame is declared at the integer key; a later native key with the same served name carries a
        # plain mapping that only LOOKS like the frame's descriptor. Main publishes that mapping.
        space = Dict({1: frame_box((4, 4)), "1": SimpleNamespace()})
        env = FrameEnv(space, [{1: pixels, "1": copy.deepcopy(lookalike)}], render_mode="rgb_array")
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        self.assertEqual(client.read("world", device_id=device)["state"]["observation"]["1"], lookalike)
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertNotEqual(receipt["status"], "completed", receipt)       # no bytes belong to that node
        self.assertEqual(receipt["error"]["mhs_code"], "MHS.DEVICE.PRECONDITION_UNMET")


class RoundTwelveReviewTests(unittest.TestCase):
    def test_two_document_keys_with_one_spelling_stay_as_main_publishes_them(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class Alias(str):
            """A ``str`` subclass that equals only its own kind: it lives beside the plain key in one dict."""

            __hash__ = str.__hash__

            def __str__(self) -> str:
                return self

            def __eq__(self, other: Any) -> bool:
                return type(other) is Alias and str.__eq__(self, other)

            def __ne__(self, other: Any) -> bool:
                return not self.__eq__(other)

        shape = (4, 4)
        for label, make in (("arrays", lambda fill: numpy.full(shape, fill, "uint8")),
                            ("rows", lambda fill: [[fill] * 4 for _ in range(4)])):
            with self.subTest(values=label):
                alias = Alias("cam")
                space = Dict({alias: Box(0, 200, shape, "uint8"), "cam": frame_box(shape)})
                self.assertEqual(len(space.spaces), 2)

                def factory(alias: Any = alias, space: Any = space, make: Any = make) -> FrameEnv:
                    return FrameEnv(space, [{alias: make(3), "cam": make(9)}], render_mode="rgb_array")

                parent = _parent_bridge_class()(env=factory())
                self.addCleanup(parent.close)
                expected = parent.call(RESET, {})["observation"]
                self.assertEqual(len(expected), 2)                       # main publishes both entries inline
                driver, server, client, device = serve(factory(), samples=1)
                self.addCleanup(close_server, server)
                self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
                current = driver.inner.observation_json()
                self.assertEqual([(type(key).__name__, value) for key, value in current.items()],
                                 [(type(key).__name__, value) for key, value in expected.items()])
                receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
                self.assertNotEqual(receipt["status"], "completed", receipt)     # the name is ambiguous
                self.assertEqual(receipt["error"]["mhs_code"], "MHS.DEVICE.PRECONDITION_UNMET")


class RoundThirteenReviewTests(unittest.TestCase):
    def test_the_dict_branch_evaluates_entries_in_the_main_branchs_order(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class _Counting(dict):
            """A mapping whose ``__len__`` changes a measurement: main never asks for the length."""

            def __len__(self) -> int:
                self["marker"][0] = 7
                return dict.__len__(self)

        def lengthy() -> FrameEnv:
            space = Dict({"cam": frame_box((4, 4)), "marker": Box(0, 200, (1,), "uint8")})
            value = _Counting({"cam": numpy.full((4, 4), 9, "uint8"), "marker": numpy.array([3], "uint8")})
            return FrameEnv(space, [value])

        class _Setter:
            """A key whose conversion to a string sets the shared marker to its own number."""

            def __init__(self, label: str, marker: Any, number: int) -> None:
                self.label, self.marker, self.number = label, marker, number

            def __hash__(self) -> int:
                return hash(self.label)

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                self.marker[0] = self.number
                return self.label

        def interleaved() -> FrameEnv:
            marker = numpy.array([0], "uint8")
            before, after = _Setter("before", marker, 3), _Setter("after", marker, 7)
            space = Dict({"cam": frame_box((4, 4)), "marker": Box(0, 200, (1,), "uint8")})
            space.spaces[before] = Discrete(2)
            space.spaces[after] = Discrete(2)
            value = {"cam": numpy.full((4, 4), 9, "uint8"), before: 0, "marker": marker, after: 1}
            return FrameEnv(space, [value])

        for label, factory, marker in (("length", lengthy, [3]), ("conversion order", interleaved, [3])):
            with self.subTest(case=label):
                parent = _parent_bridge_class()(env=factory())
                self.addCleanup(parent.close)
                current = bridge_for(self, factory(), frame_min_samples=1)
                self.assertTrue(current.serves_frames())
                expected = parent.call(RESET, {})["observation"]
                self.assertEqual(expected["marker"], {"values": marker})      # what main measured
                got = current.call(RESET, {})["observation"]
                self.assertEqual(got["marker"], expected["marker"])
                self.assertEqual(set(got["cam"]), {"frame"})
                self.assertEqual({k: v for k, v in got.items() if k != "cam"},
                                 {k: v for k, v in expected.items() if k != "cam"})


class RoundFifteenReviewTests(unittest.TestCase):
    def test_two_native_keys_that_convert_to_one_name_object_are_one_document_key(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class _Name(str):
            pass

        shared = _Name("cam")

        class _Key:
            def __init__(self, number: int) -> None:
                self.number = number

            def __hash__(self) -> int:
                return self.number

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return shared               # the very same name object for both keys

        first, second = _Key(1), _Key(2)
        space = Dict({"placeholder": Discrete(2)})
        space.spaces.clear()
        space.spaces[first] = Discrete(2)
        space.spaces[second] = frame_box((4, 4))
        pixels = numpy.full((4, 4), 9, "uint8")
        calls = {"n": 0}
        bridge = bridge_for(self, FrameEnv(space, [{first: 0, second: pixels}]), frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        import mhs.bridge.gymnasium as module
        original = module._values_bytes

        def counted(values: Any, shape: Any) -> Any:
            calls["n"] += 1
            return original(values, shape)

        # The slow route walks the frame's rows through _values_bytes; the direct route never has rows.
        module._values_bytes = counted
        self.addCleanup(setattr, module, "_values_bytes", original)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(list(observation), ["cam"])                    # one document key, the later value
        self.assertEqual(observation["cam"]["frame"]["digest"], digest_of(pixels.tobytes()))
        self.assertEqual(calls["n"], 0)                                 # the array was described directly


class RoundSixteenReviewTests(unittest.TestCase):
    def test_a_descriptor_stays_only_under_the_key_that_spells_its_name(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class FoldedName(str):
            """A name that compares and hashes without regard to case: "CAM" and "cam" are one dict key."""

            def __hash__(self) -> int:
                return hash(str.lower(self))

            def __eq__(self, other: Any) -> bool:
                return isinstance(other, str) and str.lower(self) == str.lower(other)

            def __ne__(self, other: Any) -> bool:
                return not self.__eq__(other)

        shared = FoldedName("cam")
        names = [FoldedName("CAM"), shared, shared]

        class _Key:
            def __init__(self, index: int) -> None:
                self.index = index

            def __hash__(self) -> int:
                return self.index

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return names[self.index]

        def factory() -> FrameEnv:
            keys = [_Key(0), _Key(1), _Key(2)]
            space = Dict({"placeholder": Discrete(2)})
            space.spaces.clear()
            space.spaces[keys[0]] = frame_box((2, 8))
            space.spaces[keys[1]] = Discrete(2)
            space.spaces[keys[2]] = frame_box((4, 4))
            wide = numpy.full((2, 8), 1, "uint8")
            square = numpy.arange(16, dtype="uint8").reshape(4, 4)
            return FrameEnv(space, [{keys[0]: wide, keys[1]: 0, keys[2]: square}], render_mode="rgb_array")

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual([str.__str__(key) for key in expected], ["CAM"])            # main keeps the first key
        (published,) = expected.values()        # read by iteration: the key hashes without regard to case
        self.assertEqual(len(published["values"]), 4)                                # ... with the later 4x4 rows
        driver, server, client, device = serve(factory(), samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        current = driver.inner.observation_json()
        self.assertEqual([(str.__str__(key), value) for key, value in current.items()],
                         [(str.__str__(key), value) for key, value in expected.items()])
        for camera in ("observation.CAM", "observation.cam"):
            receipt = client.invoke(RENDER, {"width": 8, "height": 2, "camera": camera}, device_id=device)
            self.assertNotEqual(receipt["status"], "completed", receipt)             # no frame is published there


class RoundSeventeenReviewTests(unittest.TestCase):
    def test_an_array_published_at_another_camera_of_its_shape_is_described_without_a_walk(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class FoldedName(str):
            """A name that compares and hashes without regard to case: "CAM" and "cam" are one dict key."""

            def __hash__(self) -> int:
                return hash(str.lower(self))

            def __eq__(self, other: Any) -> bool:
                return isinstance(other, str) and str.lower(self) == str.lower(other)

            def __ne__(self, other: Any) -> bool:
                return not self.__eq__(other)

        shared = FoldedName("cam")
        names = [FoldedName("CAM"), shared, shared]

        class _Key:
            def __init__(self, index: int) -> None:
                self.index = index

            def __hash__(self) -> int:
                return self.index

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return names[self.index]

        pixels = numpy.arange(16, dtype="uint8").reshape(4, 4)

        def factory() -> FrameEnv:
            keys = [_Key(0), _Key(1), _Key(2)]
            space = Dict({"placeholder": Discrete(2)})
            space.spaces.clear()
            space.spaces[keys[0]] = frame_box((4, 4))
            space.spaces[keys[1]] = Discrete(2)
            space.spaces[keys[2]] = frame_box((4, 4))
            return FrameEnv(space, [{keys[0]: None, keys[1]: 0, keys[2]: pixels}], render_mode="rgb_array")

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        expected = parent.call(RESET, {})["observation"]
        (published,) = expected.values()        # the mapping keeps the first key, "CAM", with the later value
        self.assertEqual(published, {"values": pixels.tolist()})
        import mhs.bridge.gymnasium as module
        original = module._values_bytes
        calls = {"n": 0}

        def counted(values: Any, shape: Any) -> Any:
            calls["n"] += 1
            return original(values, shape)

        module._values_bytes = counted
        self.addCleanup(setattr, module, "_values_bytes", original)
        driver, server, client, device = serve(factory(), samples=1)
        self.addCleanup(close_server, server)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        calls["n"] = 0
        current = driver.inner.observation_json()
        # The rows main publishes under "CAM" are a well-formed frame of that camera, so the document has
        # its descriptor; the array's own bytes gave it, and no row was built or walked for it.
        self.assertEqual([(str.__str__(key), value) for key, value in current.items()],
                         [("CAM", {"frame": {"shape": [4, 4], "dtype": "uint8",
                                             "digest": digest_of(pixels.tobytes())}})])
        self.assertEqual(calls["n"], 0)
        receipt = client.invoke(RENDER, {"width": 4, "height": 4, "camera": "observation.CAM"}, device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        self.assertTrue(png_matches(blob, pixels.tobytes(), (4, 4)))

    def test_a_replaced_value_releases_its_bytes_when_it_is_replaced(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        class _Name(str):
            pass

        class _Key:
            def __init__(self, number: int) -> None:
                self.number = number

            def __hash__(self) -> int:
                return self.number

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return _Name("cam")        # a separate, equal name each time: one document key

        keys = [_Key(index) for index in range(13)]
        space = Dict({"placeholder": Discrete(2)})
        space.spaces.clear()
        space.spaces[keys[0]] = frame_box((4, 4))
        for key in keys[1:12]:
            space.spaces[key] = Box(low=0, high=200, shape=(4, 4), dtype="uint8")
        space.spaces[keys[12]] = Discrete(2)
        pixels = numpy.full((4, 4), 9, "uint8")
        observation = {key: pixels for key in keys[:12]}
        observation[keys[12]] = 1
        bridge = bridge_for(self, FrameEnv(space, [observation]), frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        import mhs.bridge.gymnasium as module
        original = module.native_frame_bytes
        live = {"now": 0, "peak": 0}

        class _Counted(bytes):
            def __del__(self) -> None:
                live["now"] -= 1

        def counted(value: Any, shape: Any) -> Any:
            raw = original(value, shape)
            if raw is None:
                return None
            live["now"] += 1
            live["peak"] = max(live["peak"], live["now"])
            return _Counted(raw)

        module.native_frame_bytes = counted
        self.addCleanup(setattr, module, "native_frame_bytes", original)
        published = bridge.call(RESET, {})["observation"]
        self.assertEqual([(str.__str__(key), value) for key, value in published.items()], [("cam", {"index": 1})])
        self.assertGreaterEqual(live["peak"], 1)        # the arrays did take the direct route
        self.assertLessEqual(live["peak"], 2)           # the one being stored and the one it replaces
        self.assertEqual(live["now"], 0)


class RoundNineteenReviewTests(unittest.TestCase):
    """Settling counts only the arrays the document still holds, and reads only where one was carried."""

    def _encoded(self, space: Any, value: Any) -> tuple[Any, Any, Any, Any]:
        import mhs.bridge.gymnasium as module

        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        plan = bridge._plan()
        direct = module._Direct()
        encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct, plan.kind)
        return module, plan, direct, encoded

    def test_an_array_a_later_key_replaced_is_not_looked_for(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        camera = numpy.full((4, 4), 9, "uint8")
        other = numpy.full((4, 4), 7, "uint8")
        space = Dict({"cam": frame_box((4, 4))})
        space.spaces[1] = Box(low=0, high=200, shape=(4, 4), dtype="uint8")
        space.spaces["1"] = Discrete(2)
        module, plan, direct, encoded = self._encoded(space, {"cam": camera, 1: other, "1": 1})
        self.assertEqual(direct.made, 2)        # the camera, and the array under key 1 beside it
        self.assertEqual(direct.live, 1)        # ... which the key "1" replaced: it is gone, bytes and count
        self.assertEqual(encoded["1"], {"index": 1})
        rows: list[int] = []
        original = module._rows

        def counted(raw: bytes, shape: Any) -> Any:
            rows.append(1)
            return original(raw, shape)

        module._rows = counted
        self.addCleanup(setattr, module, "_rows", original)
        settled = module._settle(encoded, plan, direct)
        self.assertEqual(settled["cam"]["frame"]["digest"], digest_of(camera.tobytes()))
        self.assertEqual(rows, [])              # the camera was settled at its field; nothing was searched for

    def test_a_part_of_the_document_without_carried_arrays_is_passed_by(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        camera = numpy.full((4, 4), 9, "uint8")
        other = numpy.full((4, 4), 7, "uint8")
        space = Dict({
            "a": Dict({"cam": frame_box((4, 4))}),
            "w": Tuple(tuple(Discrete(2) for _ in range(50))),
            "b": Dict({"mask": Box(low=0, high=200, shape=(4, 4), dtype="uint8")}),
        })
        value = {"a": {"cam": camera}, "w": tuple(0 for _ in range(50)), "b": {"mask": other}}
        module, plan, direct, encoded = self._encoded(space, value)
        self.assertEqual((direct.made, direct.live), (2, 2))    # "mask" is at a position of the camera's kind
        self.assertIn(id(encoded), direct.holds)
        self.assertIn(id(encoded["b"]), direct.holds)           # the mapping that holds the other array
        self.assertNotIn(id(encoded["w"]), direct.holds)        # the wide part holds none
        settled = module._settle(encoded, plan, direct)
        self.assertEqual(settled["a"]["cam"]["frame"]["digest"], digest_of(camera.tobytes()))
        self.assertEqual(settled["b"], {"mask": {"values": other.tolist()}})
        self.assertEqual(direct.live, 0)

    def test_a_bare_array_where_a_mapping_is_declared_is_main_s_rows(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.arange(16, dtype="uint8").reshape(4, 4)
        space = Dict({"cam": frame_box((4, 4))})
        parent = _parent_bridge_class()(env=FrameEnv(space, [pixels]))
        self.addCleanup(parent.close)
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual(expected, {"values": pixels.tolist()})
        bridge = bridge_for(self, FrameEnv(space, [pixels]), frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        self.assertEqual(bridge.call(RESET, {})["observation"], expected)   # the root is no frame position


class RoundTwentyReviewTests(unittest.TestCase):
    """An array is carried only where a frame field of its shape is at a position of the same kind."""

    def test_arrays_at_positions_of_another_kind_are_main_s_rows_from_the_start(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        camera = numpy.full((4, 4), 9, "uint8")
        other = numpy.full((4, 4), 7, "uint8")
        mask = Box(low=0, high=200, shape=(4, 4), dtype="uint8")
        replaced = Dict({"placeholder": Discrete(2)})
        replaced.spaces.clear()
        replaced.spaces[1] = mask
        replaced.spaces["1"] = Discrete(2)
        worlds = {
            # the camera is item 0 of the root Tuple; nothing else is at that position
            "an array a key replaced inside a wide Tuple, and one after it": (
                Tuple((frame_box((4, 4)), Tuple((replaced,) + tuple(Discrete(2) for _ in range(40))), mask)),
                (camera, ({1: other, "1": 1},) + tuple(0 for _ in range(40)), other)),
            "an array in a one-item Tuple after a wide Tuple": (
                Tuple((frame_box((4, 4)), Tuple(tuple(Discrete(2) for _ in range(40))), Tuple((mask,)))),
                (camera, tuple(0 for _ in range(40)), (other,))),
        }
        for label, (space, value) in worlds.items():
            with self.subTest(world=label):
                parent = _parent_bridge_class()(env=FrameEnv(space, [value]))
                self.addCleanup(parent.close)
                expected = parent.call(RESET, {})["observation"]
                bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
                bridge.call(RESET, {})
                direct = module._Direct()
                encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct,
                                                   bridge._plan().kind)
                self.assertEqual((direct.made, direct.live), (1, 1))        # the camera and nothing else
                self.assertEqual(direct.holds, {id(encoded)})
                self.assertEqual(encoded["items"][1:], expected["items"][1:])   # main's nodes already
                published = bridge.observation_json()
                self.assertEqual(published["items"][0]["frame"]["digest"], digest_of(camera.tobytes()))
                self.assertEqual(published["items"][1:], expected["items"][1:])

    def test_the_kind_of_a_position_leaves_out_names_and_keeps_tuple_indexes(self) -> None:
        import mhs.bridge.gymnasium as module

        def field(path: tuple, shape: tuple) -> Any:
            return module._FrameField("observation", path, shape, True)

        plan = module._Plan([
            field((("key", "a"), ("key", "x")), (4, 4)),
            field((("key", "b"), ("key", "y")), (2, 8)),
            field((("index", 2), ("key", "top")), (4, 4)),
        ])
        root = plan.kind
        self.assertEqual(root.shapes, frozenset())
        self.assertEqual(root.key.key.shapes, {(4, 4), (2, 8)})      # any key, then any key: both cameras' shapes
        self.assertIsNone(root.key.key.key)
        self.assertEqual(root.indexes, (2,))                         # only item 2 of a root Tuple leads on
        self.assertEqual(root.kinds[0].key.shapes, {(4, 4)})
        self.assertEqual(root.kinds[0].indexes, ())
        # ... and by exact names for settling
        self.assertEqual(sorted(plan.named.keys), ["a", "b"])
        self.assertIs(plan.named.keys["a"].keys["x"], plan.fields[0])
        self.assertEqual(plan.named.indexes, (2,))
        self.assertIs(plan.named.nodes[0].keys["top"], plan.fields[2])


class RoundTwentyOneReviewTests(unittest.TestCase):
    def test_what_cannot_lead_to_a_frame_field_is_encoded_by_main_s_own_calls(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        camera = numpy.full((4, 4), 9, "uint8")
        wide = 40
        worlds = {
            # a wide Tuple at item 0; the only camera is item 0 of the Tuple at item 1
            "the camera is beside the wide Tuple": (
                Tuple((Tuple(tuple(Discrete(2) for _ in range(wide))), Tuple((frame_box((4, 4)),)))),
                (tuple(0 for _ in range(wide)), (camera,)),
                3),             # the root, the Tuple at item 1, the camera
            # the camera is the last item of the wide Tuple itself: the run before it is main's
            "the camera is the last item of the wide Tuple": (
                Tuple(tuple(Discrete(2) for _ in range(wide)) + (frame_box((4, 4)),)),
                tuple(0 for _ in range(wide)) + (camera,),
                2),             # the root and the camera
        }
        for label, (space, value, expected) in worlds.items():
            with self.subTest(world=label):
                calls = {"with": 0, "without": 0}

                class Counting(GymnasiumBridge):
                    def _observation_json(self, value: Any, space: Any, direct: Any = None, where: Any = None) -> Any:
                        calls["with" if direct is not None else "without"] += 1
                        return super()._observation_json(value, space, direct, where)

                bridge = Counting(env=FrameEnv(space, [value]), frame_min_samples=1)
                self.addCleanup(bridge.close)
                bridge.call(RESET, {})
                calls["with"] = calls["without"] = 0
                published = bridge.observation_json()
                self.assertEqual(calls["with"], expected)
                self.assertEqual(calls["without"], wide + (1 if expected == 3 else 0))
                parent = _parent_bridge_class()(env=FrameEnv(space, [value]))
                self.addCleanup(parent.close)
                plain = parent.call(RESET, {})["observation"]
                fields = bridge._frame_fields()
                self.assertEqual(published, module.descriptorize(plain, fields))

    def test_describing_a_frame_given_as_rows_calls_no_method_of_its_key_s_name(self) -> None:
        hashes = {"n": 0}

        class CountedName(str):
            def __hash__(self) -> int:
                hashes["n"] += 1
                return str.__hash__(self)

        class _Key:
            def __hash__(self) -> int:
                return 1

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return CountedName("cam")

        def factory() -> FrameEnv:
            key = _Key()
            space = Dict({"placeholder": Discrete(2)})
            space.spaces.clear()
            space.spaces[key] = frame_box((4, 4))
            return FrameEnv(space, [{key: grid((4, 4), fill=3)}])

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        parent.call(RESET, {})
        hashes["n"] = 0
        expected = parent.observation_json()
        on_main = hashes["n"]
        self.assertEqual(on_main, 1)                # main hashes the name once, to store the entry
        bridge = bridge_for(self, factory(), frame_min_samples=1)
        bridge.call(RESET, {})
        self.assertTrue(bridge.serves_frames())
        hashes["n"] = 0
        published = bridge.observation_json()
        self.assertEqual(hashes["n"], on_main)      # ... and so does this branch: the node is changed in place
        (node,) = published.values()
        (rows,) = expected.values()
        self.assertEqual(rows, {"values": grid((4, 4), fill=3)})
        self.assertEqual(node["frame"]["digest"],
                         digest_of(bytes(value for row in rows["values"] for value in row)))


class RoundTwentyTwoReviewTests(unittest.TestCase):
    """A Tuple that holds a camera is read once and built as one list, like main's."""

    def test_the_items_of_a_tuple_are_asked_for_exhaustion_once(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        polls = {"n": 0}

        class _Items(list):
            """A list whose iterator counts how often it is asked after its last item."""

            def __iter__(self) -> Any:
                inner = list.__iter__(self)

                class _Iterator:
                    def __iter__(self) -> Any:
                        return self

                    def __next__(self) -> Any:
                        try:
                            return next(inner)
                        except StopIteration:
                            polls["n"] += 1
                            raise

                return _Iterator()

        camera = numpy.full((4, 4), 9, "uint8")
        space = Tuple((Discrete(2), frame_box((4, 4)), frame_box((4, 4))))
        for label, items in (("one item of three", [0]), ("two items of three", [0, camera]),
                             ("all three", [0, camera, camera])):
            with self.subTest(value=label):
                parent = _parent_bridge_class()(env=FrameEnv(space, [_Items(items)]))
                self.addCleanup(parent.close)
                parent.call(RESET, {})
                polls["n"] = 0
                expected = parent.observation_json()
                on_main = polls["n"]
                bridge = bridge_for(self, FrameEnv(space, [_Items(items)]), frame_min_samples=1)
                bridge.call(RESET, {})
                polls["n"] = 0
                published = bridge.observation_json()
                self.assertEqual(polls["n"], on_main)
                self.assertEqual(len(published["items"]), len(expected["items"]))
                self.assertEqual(published["items"][0], expected["items"][0])
                for index in range(1, len(items)):
                    self.assertEqual(published["items"][index]["frame"]["digest"], digest_of(camera.tobytes()))

    def test_a_wide_tuple_with_a_camera_is_built_as_one_list(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import tracemalloc

        wide = 40000
        camera = numpy.full((4, 4), 9, "uint8")
        zeros = tuple(0 for _ in range(wide))
        discretes = tuple(Discrete(2) for _ in range(wide))
        for label, space, value in (
                ("camera last", Tuple(discretes + (frame_box((4, 4)),)), zeros + (camera,)),
                ("camera first", Tuple((frame_box((4, 4)),) + discretes), (camera,) + zeros)):
            with self.subTest(world=label):
                peaks = []
                for bridge in (_parent_bridge_class()(env=FrameEnv(space, [value])),
                               GymnasiumBridge(env=FrameEnv(space, [value]), frame_min_samples=1)):
                    self.addCleanup(bridge.close)
                    bridge.call(RESET, {})
                    tracemalloc.start()
                    try:
                        bridge.observation_json()
                        peaks.append(tracemalloc.get_traced_memory()[1])
                    finally:
                        tracemalloc.stop()
                # A second list of the run would be eight bytes for each of the 40000 entries.
                self.assertLess(peaks[1], peaks[0] + 64 * 1024)


class RoundTwentyThreeReviewTests(unittest.TestCase):
    """A Tuple that holds a camera keeps no item longer than main does and returns a list allocated like main's."""

    def test_a_camera_item_is_released_before_the_items_after_it_are_produced(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import weakref

        seen: dict[str, Any] = {}

        class _Lazy(list):
            """Yields a small view of a large array, then two more items; notes whether the large array still lives."""

            def __iter__(self) -> Any:
                base = numpy.zeros((512, 512), "uint8")
                alive = weakref.ref(base)
                view = base[:4, :4]
                del base
                yield view
                del view
                yield 0
                seen["alive"] = alive() is not None
                yield numpy.zeros((2, 2), "uint8")[:1, :1]

        space = Tuple((frame_box((4, 4)), Discrete(2), Box(low=0, high=200, shape=(1, 1), dtype="uint8")))
        parent = _parent_bridge_class()(env=FrameEnv(space, [_Lazy([None, None, None])]))
        self.addCleanup(parent.close)
        parent.call(RESET, {})
        seen.clear()
        expected = parent.observation_json()
        self.assertEqual(seen, {"alive": False})                # main holds the first item no longer
        bridge = bridge_for(self, FrameEnv(space, [_Lazy([None, None, None])]), frame_min_samples=1)
        bridge.call(RESET, {})
        self.assertTrue(bridge.serves_frames())
        seen.clear()
        published = bridge.observation_json()
        self.assertEqual(seen, {"alive": False})                # ... and neither does this branch
        self.assertEqual(published["items"][0]["frame"]["digest"], digest_of(bytes(16)))
        self.assertEqual(published["items"][1:], expected["items"][1:])

    def test_the_list_of_a_camera_tuple_is_allocated_like_main_s(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import sys

        camera = numpy.full((4, 4), 9, "uint8")
        different = []
        for count in range(0, 160):
            for camera_first in (False, True):
                zeros = tuple(0 for _ in range(count))
                discretes = tuple(Discrete(2) for _ in range(count))
                if camera_first:
                    space, value = Tuple((frame_box((4, 4)),) + discretes), (camera,) + zeros
                else:
                    space, value = Tuple(discretes + (frame_box((4, 4)),)), zeros + (camera,)
                parent = _parent_bridge_class()(env=FrameEnv(space, [value]))
                bridge = GymnasiumBridge(env=FrameEnv(space, [value]), frame_min_samples=1)
                try:
                    parent.call(RESET, {})
                    bridge.call(RESET, {})
                    expected = sys.getsizeof(parent.observation_json()["items"])
                    if sys.getsizeof(bridge.observation_json()["items"]) != expected:
                        different.append((count, camera_first))
                finally:
                    parent.close()
                    bridge.close()
        self.assertEqual(different, [])


class RoundTwentyFourReviewTests(unittest.TestCase):
    """Nothing is prepared for a camera index the observation does not reach."""

    def test_a_tuple_of_many_cameras_costs_what_the_observation_holds(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import tracemalloc

        import mhs.bridge.gymnasium as module

        declared = 20000
        space = Tuple(tuple(Box(0, 255, (1, 1), "uint8") for _ in range(declared)))
        pixel = numpy.full((1, 1), 9, "uint8")
        bridge = bridge_for(self, FrameEnv(space, [(pixel,)]), frame_min_samples=1)
        bridge.call(RESET, {})
        self.assertEqual(len(bridge._frame_fields()), declared)
        plan = bridge._plan()
        self.assertIs(bridge._plan(), plan)                 # made once, when the fields were frozen
        direct = module._Direct()
        tracemalloc.start()
        try:
            encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct, plan.kind)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(len(encoded["items"]), 1)          # the observation ends after its first item
        self.assertEqual(direct.made, 1)
        self.assertLess(peak, 16 * 1024)                    # ... and so does the work
        published = bridge.observation_json()
        self.assertEqual(published, {"items": [{"frame": {"shape": [1, 1], "dtype": "uint8",
                                                          "digest": digest_of(bytes([9]))}}]})

    def test_a_complete_tuple_of_cameras_is_described_item_by_item(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        count = 300
        space = Tuple(tuple(Box(0, 255, (1, 1), "uint8") for _ in range(count)))
        value = tuple(numpy.full((1, 1), index % 251, "uint8") for index in range(count))
        parent = _parent_bridge_class()(env=FrameEnv(space, [value]))
        self.addCleanup(parent.close)
        expected = parent.call(RESET, {})["observation"]
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        fields = bridge._frame_fields()
        self.assertEqual(len(fields), count)
        self.assertEqual(bridge.observation_json(), module.descriptorize(expected, fields))


class RoundTwentyFiveReviewTests(unittest.TestCase):
    """The plan exists when the fields are frozen, and settling keeps nothing per field."""

    def test_the_first_publication_builds_nothing_for_the_declared_fields(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import tracemalloc

        declared = 20000
        space = Tuple(tuple(Box(0, 255, (1, 1), "uint8") for _ in range(declared)))
        pixel = numpy.full((1, 1), 9, "uint8")
        bridge = bridge_for(self, FrameEnv(space, [(pixel,)]), frame_min_samples=1)
        plan = bridge._frame_plan
        self.assertIsNotNone(plan)                          # made by discovery, before any publication
        self.assertIs(bridge._frozen_fields(), plan.fields)     # the fields and their plan are one object
        bridge.call(RESET, {})                              # publishes the observation for the first time
        self.assertIs(bridge._frame_plan, plan)             # ... and that built nothing
        self.assertIs(bridge._plan(), plan)
        tracemalloc.start()
        try:
            published = bridge.observation_json()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertIs(bridge._frame_plan, plan)
        self.assertEqual(len(published["items"]), 1)
        self.assertLess(peak, 16 * 1024)

    def test_settling_a_mapping_keeps_nothing_per_declared_name(self) -> None:
        import tracemalloc

        import mhs.bridge.gymnasium as module

        declared = 5000
        names = ["c%d" % index for index in range(declared)]
        space = Dict({name: Box(0, 255, (1, 1), "uint8") for name in names})
        value = {name: None for name in names}              # every key is a camera's name; none holds a frame
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        plan = bridge._plan()
        self.assertEqual(len(plan.named.keys), declared)
        direct = module._Direct()
        encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct, plan.kind)
        expected = copy.deepcopy(encoded)
        tracemalloc.start()
        try:
            settled = module._settle(encoded, plan, direct)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(settled, expected)                 # nothing to describe: the document is unchanged
        self.assertLess(peak, 8 * 1024)

    def test_settling_a_complete_tuple_of_cameras_keeps_nothing_beside_the_result(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import tracemalloc

        import mhs.bridge.gymnasium as module

        count = 5000
        space = Tuple(tuple(Box(0, 255, (1, 1), "uint8") for _ in range(count)))
        value = tuple(numpy.full((1, 1), index % 251, "uint8") for index in range(count))
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        plan = bridge._plan()
        direct = module._Direct()
        encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct, plan.kind)
        self.assertEqual(direct.live, count)
        tracemalloc.start()
        try:
            before = tracemalloc.get_traced_memory()[0]
            settled = module._settle(encoded, plan, direct)
            current, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(direct.live, 0)
        self.assertEqual(settled["items"][7]["frame"]["digest"], digest_of(bytes([7])))
        # What settling allocates is the descriptors that stay in the document: nothing else is alive when it
        # returns beyond them, and at no moment was there more than a page above that.
        self.assertLess(peak - (current - before), 8 * 1024)
        self.assertEqual(direct.holds, {id(encoded)})

    def test_a_position_can_be_a_frame_field_and_lead_to_deeper_ones(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        class _Key:
            def __init__(self, name: str) -> None:
                self.name = name

            def __hash__(self) -> int:
                return id(self) >> 4

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return self.name

        # Two native keys spelled "cam": one declares a camera, the other a mapping with a camera in it.
        flat, nested = _Key("cam"), _Key("cam")
        space = Dict({"placeholder": Discrete(2)})
        space.spaces.clear()
        space.spaces[flat] = frame_box((4, 4))
        space.spaces[nested] = Dict({"top": frame_box((2, 8))})
        top = numpy.arange(16, dtype="uint8").reshape(2, 8)
        value = {nested: {"top": top}}                      # the observation holds only the mapping
        parent = _parent_bridge_class()(env=FrameEnv(space, [value]))
        self.addCleanup(parent.close)
        plain = parent.call(RESET, {})["observation"]
        bridge = bridge_for(self, FrameEnv(space, [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        fields = bridge._frame_fields()
        self.assertEqual(sorted(field.name for field in fields), ["observation.cam", "observation.cam.top"])
        named = bridge._plan().named.keys["cam"]
        self.assertIsNotNone(named.field)                   # the camera declared at "cam" itself
        self.assertIn("top", named.keys)                    # ... and the one below it
        published = bridge.observation_json()
        self.assertEqual(published, module.descriptorize(plain, fields))
        self.assertEqual(published["cam"]["top"]["frame"]["digest"], digest_of(top.tobytes()))


class RoundTwentySevenReviewTests(unittest.TestCase):
    """Readers never classify; a decision belongs to one environment; plain keys are recognised by identity."""

    def test_a_key_type_that_claims_to_be_str_does_not_hide_an_ambiguous_spelling(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        calls = {"hash": 0, "eq": 0}

        class Claims(type):
            """A metaclass whose classes hash and compare like ``str`` itself."""

            def __hash__(cls) -> int:
                calls["hash"] += 1
                return hash(str)

            def __eq__(cls, other: Any) -> bool:
                calls["eq"] += 1
                return other is cls or other is str

        class Odd(str, metaclass=Claims):
            def __hash__(self) -> int:
                return id(self) >> 4

            def __eq__(self, other: Any) -> bool:
                return other is self

        class _Key:
            def __hash__(self) -> int:
                return 7

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return Odd("cam")

        def factory() -> FrameEnv:
            space = Dict({"cam": Box(0, 255, (1, 1), "uint8")})
            return FrameEnv(space, [{"cam": numpy.full((1, 1), 11, "uint8"), _Key(): numpy.full((1, 1), 22, "uint8")}])

        parent = _parent_bridge_class()(env=factory())
        self.addCleanup(parent.close)
        expected = parent.call(RESET, {})["observation"]
        self.assertEqual([value for value in expected.values()], [{"values": [[11]]}, {"values": [[22]]}])
        bridge = bridge_for(self, factory(), frame_min_samples=1)
        bridge.call(RESET, {})
        self.assertTrue(bridge.serves_frames())
        calls["hash"] = calls["eq"] = 0
        published = bridge.observation_json()
        # Two keys spelled "cam": neither is the camera, and both stay as main published them.
        self.assertEqual([value for value in published.values()], [{"values": [[11]]}, {"values": [[22]]}])
        self.assertEqual(calls, {"hash": 0, "eq": 0})       # no key's type was hashed or compared

    def test_a_reader_takes_the_decision_as_it_finds_it(self) -> None:
        space = Dict({"cam": frame_box((4, 4))})
        bridge = bridge_for(self, FrameEnv(space, [{"cam": Screen((4, 4), fill=1)}]), frame_min_samples=1)
        decided = bridge._frames
        self.assertIsNotNone(decided)
        self.assertIs(decided.env, bridge._env)
        self.assertTrue(bridge._frame_world)
        # Another environment object appears, as in the middle of a second opening: the stored
        # decision is about the first one, so readers see "not classified" and classify nothing.
        other = FrameEnv(Dict({"cam": frame_box((2, 8))}), [{"cam": Screen((2, 8), fill=2)}])
        first, bridge._env = bridge._env, other
        try:
            self.assertIsNone(bridge._frame_world)
            self.assertIsNone(bridge._plan())
            self.assertEqual(bridge._frozen_fields(), ())
            self.assertFalse(bridge.snapshot_supported)
            self.assertIs(bridge._frames, decided)          # no reader made a decision
            # What opens the environment finds a decision for another object: the environment was
            # replaced, and from then on this bridge publishes the main branch's documents.
            import mhs.bridge.gymnasium as module
            self.assertFalse(bridge._decide_frame_world())
            self.assertIs(bridge._frames, module._REPLACED)         # a mark that names no environment
            self.assertIsNone(bridge._frames.env)
            self.assertFalse(bridge.serves_frames())
            self.assertEqual(bridge._frozen_fields(), ())
        finally:
            bridge._env = first


class RoundTwentyEightReviewTests(unittest.TestCase):
    """Overlapping openings: a decision is only stored for, and only used with, the environment the bridge holds."""

    def test_a_classifier_that_finishes_late_does_not_store_its_decision_over_the_held_environment(self) -> None:
        first = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        second = FrameEnv(Dict({"cam": frame_box((2, 8))}), [{"cam": Screen((2, 8), fill=2)}])
        bridge = bridge_for(self, first, frame_min_samples=1)
        bridge._frames = None                               # as before the first opening has classified
        original = bridge._classify_space

        def interrupted(space: Any) -> Any:
            fields = original(space)                        # the first opener classifies its environment ...
            bridge._classify_space = original
            bridge._env = second                            # ... while a second opening installs another one
            self.assertTrue(bridge._decide_frame_world())   # ... and decides for it
            return fields

        bridge._classify_space = interrupted
        bridge._decide_frame_world()                        # the first opener finishes last
        self.assertIs(bridge._frames.env, second)           # the held environment keeps its own decision
        self.assertEqual([field.shape for field in bridge._frozen_fields()], [(2, 8)])
        bridge._env = first                                 # (so that cleanup closes the environment it opened)
        bridge._frames = None

    def test_a_publication_is_made_from_one_moment_of_the_bridge(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")

        camera_space = Dict({"cam": frame_box((4, 4))})
        plain_space = Dict({"cam": Box(low=0, high=200, shape=(4, 4), dtype="uint8")})
        first_pixels = numpy.full((4, 4), 1, "uint8")
        second_pixels = numpy.full((4, 4), 2, "uint8")
        second = FrameEnv(plain_space, [{"cam": second_pixels}])
        swapped = {"armed": False, "done": False}
        calls = {"with": 0}

        class Interrupted(GymnasiumBridge):
            def _observation_json(self, value: Any, space: Any, direct: Any = None, where: Any = None) -> Any:
                if direct is not None:
                    calls["with"] += 1
                if direct is not None and swapped["armed"] and not swapped["done"]:
                    # While this read encodes, another opening finishes: a second environment that
                    # is no camera, and its reset.
                    swapped["done"] = True
                    self._env = second
                    self._decide_frame_world()
                    self._last_observation = {"cam": second_pixels}
                return super()._observation_json(value, space, direct, where)

        bridge = Interrupted(env=FrameEnv(camera_space, [{"cam": first_pixels}]), frame_min_samples=1)
        self.addCleanup(bridge.close)
        bridge.call(RESET, {})
        self.assertIsNotNone(bridge._plan())                # a camera world so far
        swapped["armed"] = True
        calls["with"] = 0
        published = bridge.observation_json()
        self.assertTrue(swapped["done"])
        # One pass over what the bridge held when the read began: the first environment's pixels
        # with the first environment's plan and space. Nothing of the second environment is in it.
        self.assertEqual(published, {"cam": {"frame": {"shape": [4, 4], "dtype": "uint8",
                                                       "digest": digest_of(first_pixels.tobytes())}}})
        self.assertEqual(calls["with"], 2)                  # the mapping and its camera, once each
        # The environment was replaced: from now on this bridge publishes the main branch's documents.
        self.assertIsNone(bridge._plan())
        self.assertFalse(bridge.serves_frames())
        self.assertEqual(bridge.observation_json(), {"cam": {"values": second_pixels.tolist()}})

    def test_closing_releases_the_environment(self) -> None:
        import gc
        import weakref

        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        alive = weakref.ref(env)
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        del env
        bridge.close()
        gc.collect()
        self.assertIsNone(alive())                          # the closed bridge holds no environment
        self.assertTrue(bridge.serves_frames())             # the answer it gave stays the answer


class RoundThirtyReviewTests(unittest.TestCase):
    def test_a_subclass_s_own_observation_space_is_what_a_publication_and_a_render_use(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.full((4, 4), 2, "uint8")

        def overridden(base: type) -> type:
            class Overridden(base):                 # type: ignore[misc, valid-type]
                @property
                def observation_space(self) -> Any:
                    # The bridge's effective space is not the native one: a kind the encoder does not
                    # recognise, so the whole mapping is handed to jsonable and has no {"values": ...} node.
                    return SimpleNamespace(spaces={})

            return Overridden

        def factory() -> FrameEnv:
            return FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": pixels}], render_mode="rgb_array")

        parent = overridden(_parent_bridge_class())(env=factory())
        self.addCleanup(parent.close)
        parent.call(RESET, {})
        expected = parent.observation_json()
        self.assertEqual(expected, {"cam": pixels.tolist()})        # main: rows, without a {"values": ...} node
        bridge = overridden(GymnasiumBridge)(env=factory(), frame_min_samples=1)
        self.addCleanup(bridge.close)
        bridge.call(RESET, {})
        self.assertTrue(bridge.serves_frames())                     # the native space has a camera
        self.assertEqual(bridge.observation_json(), expected)       # ... but nothing there is a frame node
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation.cam"},
                        publisher_context(store, "overridden"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.PRECONDITION_UNMET")

    def test_a_decision_stored_while_the_bridge_closes_keeps_no_environment(self) -> None:
        import gc
        import weakref

        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        alive = weakref.ref(env)
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        bridge._frames = None                               # as while the first opening still classifies
        original = bridge._classify_space

        def closing(space: Any) -> Any:
            fields = original(space)
            bridge._classify_space = original
            bridge.close()                                  # the bridge closes before the decision is stored
            return fields

        bridge._classify_space = closing
        bridge._decide_frame_world()
        self.assertIsNone(bridge._frames)                   # the late store kept nothing
        del env
        gc.collect()
        self.assertIsNone(alive())

    def test_after_close_serves_frames_answers_the_decision_that_was_in_force(self) -> None:
        import mhs.bridge.gymnasium as module

        first = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        bridge = GymnasiumBridge(env=first, frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        # An overlapping opening replaced the environment: main's documents from then on.
        bridge._env = FrameEnv(Dict({"cam": frame_box((2, 8))}), [{"cam": Screen((2, 8), fill=2)}])
        self.assertFalse(bridge.serves_frames())
        self.assertIs(bridge._frames, module._REPLACED)
        bridge._served_frames = True                        # a stale writer's late answer changes nothing
        bridge.close()
        self.assertFalse(bridge.serves_frames())            # the answer in force when the bridge closed


class RoundThirtyOneReviewTests(unittest.TestCase):
    """The decision's check and store are one step; nothing is stored after release; one read of each value."""

    def test_the_mark_of_a_replaced_environment_stays(self) -> None:
        import mhs.bridge.gymnasium as module

        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=2)}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        with bridge._frames_lock:
            bridge._frames = None                           # as while two openings are still classifying
        original = bridge._classify_space

        def overtaken(space: Any) -> Any:
            fields = original(space)
            bridge._classify_space = original
            with bridge._frames_lock:
                bridge._frames = module._REPLACED           # meanwhile another caller found a replacement
            return fields

        bridge._classify_space = overtaken
        bridge._decide_frame_world()                        # this classifier finishes after the mark was set
        self.assertIs(bridge._frames, module._REPLACED)     # ... and stores nothing over it
        self.assertFalse(bridge.serves_frames())
        self.assertIsNone(bridge._plan())
        bridge.call(RESET, {})
        self.assertEqual(list(bridge.observation_json()["cam"]), ["values"])    # main's document

    def test_nothing_is_stored_and_the_answer_stays_once_the_bridge_released_its_environment(self) -> None:
        import gc
        import weakref

        import mhs.bridge.gymnasium as module

        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        alive = weakref.ref(env)
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.assertTrue(bridge.serves_frames())
        bridge.close()
        self.assertTrue(bridge.serves_frames())             # the answer in force at close
        # Writers that were paused before their store and resume after close:
        bridge._env = env                                   # one that still holds the environment it read
        self.assertFalse(bridge._decide_frame_world())
        self.assertIsNone(bridge._frames)
        bridge._env = None
        with bridge._frames_lock:
            self.assertTrue(bridge._frames_released)
        self.assertTrue(bridge.serves_frames())             # ... and the answer did not change
        del env
        gc.collect()
        self.assertIsNone(alive())
        self.assertIsNone(module._REPLACED.env)             # the mark itself never names an environment

    def test_a_process_host_without_frames_releases_its_decision_at_close(self) -> None:
        host = process_host(self, start=False)
        bridge = bridge_for(self, host, process=HOST_PROFILE, host=host)
        self.assertIsNone(bridge._frames)
        self.assertEqual(bridge.observation_json(), {})
        self.assertFalse(host.started)
        self.assertFalse(bridge.serves_frames())
        self.assertIs(bridge._frames.env, host)
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])
        self.assertEqual(bridge.call(RESET, {})["observation"], {"values": [0.0, 0.0, 0.0]})
        bridge.close()
        self.assertIsNone(bridge._frames)
        self.assertFalse(bridge.serves_frames())

    def test_a_publication_reads_the_observation_and_the_space_once_each(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        pixels = numpy.full((4, 4), 3, "uint8")
        other = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": pixels}])
        reads = {"space": 0, "replace": False}

        class Counting(GymnasiumBridge):
            @property
            def observation_space(self) -> Any:
                reads["space"] += 1
                space = GymnasiumBridge.observation_space.fget(self)
                if reads["replace"]:
                    reads["replace"] = False
                    self._env = other                       # another opening replaces the environment now
                return space

        bridge = Counting(env=FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": pixels}]), frame_min_samples=1)
        self.addCleanup(bridge.close)
        bridge.call(RESET, {})
        reads["space"] = 0
        described = bridge.observation_json()
        self.assertEqual(reads["space"], 1)                 # as the main branch's publication line reads it
        self.assertEqual(list(described["cam"]), ["frame"])
        first = bridge._env
        reads["space"], reads["replace"] = 0, True
        try:
            published = bridge.observation_json()
        finally:
            bridge._env = first
        self.assertEqual(reads["space"], 1)                 # the moment was dropped, the space was not read again
        self.assertEqual(published, {"cam": {"values": pixels.tolist()}})   # main's document from the same values


class RoundThirtyTwoReviewTests(unittest.TestCase):
    def test_touching_the_bridge_while_its_decision_is_being_stored_does_not_block(self) -> None:
        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        outcome: dict[str, Any] = {}

        def holder() -> None:
            # A finaliser that runs on the thread holding the decision's lock and reads the bridge
            # (as cyclic collection can make one do) must come back.
            with bridge._frames_lock:
                outcome["space"] = bridge.action_space
                outcome["frames"] = bridge.serves_frames()

        thread = threading.Thread(target=holder, daemon=True)
        thread.start()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertTrue(outcome["frames"])

    def test_an_opener_compares_the_decision_with_the_environment_held_now(self) -> None:
        first = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        bridge = bridge_for(self, first, frame_min_samples=1)
        decided = bridge._frames
        self.assertIs(decided.env, first)
        # An opener that sampled an earlier environment and resumes now finds the held environment's
        # own decision: it is kept, not marked as replaced.
        self.assertTrue(bridge._decide_frame_world())
        self.assertIs(bridge._frames, decided)
        self.assertTrue(bridge.serves_frames())

    def test_the_decision_object_is_made_before_the_lock_is_taken(self) -> None:
        import mhs.bridge.gymnasium as module

        env = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        bridge = bridge_for(self, env, frame_min_samples=1)
        with bridge._frames_lock:
            bridge._frames = None
        held: list[bool] = []
        original = module._Frames

        owned = getattr(bridge._frames_lock, "_is_owned", None)
        if owned is None:  # pragma: no cover - a runtime whose re-entrant lock does not tell
            self.skipTest("this runtime's lock does not report its owner")

        class Watching(original):                       # type: ignore[misc, valid-type]
            def __init__(self, *args: Any) -> None:
                held.append(bool(owned()))              # does this thread hold the lock right now?
                super().__init__(*args)

        module._Frames = Watching
        self.addCleanup(setattr, module, "_Frames", original)
        self.assertTrue(bridge._decide_frame_world())
        self.assertEqual(held, [False])                 # one decision, constructed outside the lock


class RoundThirtyThreeReviewTests(unittest.TestCase):
    def test_reentrant_serves_frames_checks_which_environment_owns_the_decision(self) -> None:
        space = Dict({"cam": frame_box((4, 4))})
        first = FrameEnv(space, [{"cam": Screen((4, 4), fill=1)}])
        second = FrameEnv(space, [{"cam": Screen((4, 4), fill=2)}])
        bridge = bridge_for(self, first, frame_min_samples=1)
        decided = bridge._frames
        with bridge._frames_lock:
            self.assertTrue(bridge.serves_frames())
            bridge._env = second
            try:
                self.assertFalse(bridge.serves_frames())
                self.assertIs(bridge._frames, decided)
            finally:
                bridge._env = first
                second.close()

    def test_the_environment_is_never_read_while_the_decision_s_lock_is_held(self) -> None:
        owned_reads: list[bool] = []

        class Watching(GymnasiumBridge):
            """A bridge whose environment attribute is an accessor, as an application's subclass may make it."""

            @property
            def _env(self) -> Any:
                lock = self.__dict__.get("_frames_lock")
                owns = getattr(lock, "_is_owned", None)
                if owns is not None:
                    owned_reads.append(bool(owns()))
                return self.__dict__.get("_held_env")

            @_env.setter
            def _env(self, value: Any) -> None:
                self.__dict__["_held_env"] = value

        bridge = Watching(env=FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}]),
                          frame_min_samples=1)
        self.addCleanup(bridge.close)
        self.assertTrue(bridge.serves_frames())
        bridge.call(RESET, {})
        self.assertEqual(list(bridge.observation_json()["cam"]), ["frame"])
        bridge._decide_frame_world()
        self.assertTrue(owned_reads)
        self.assertNotIn(True, owned_reads)                 # never with the decision's lock held

    def test_a_call_that_re_enters_a_guarded_step_only_reads(self) -> None:
        import mhs.bridge.gymnasium as module

        first = FrameEnv(Dict({"cam": frame_box((4, 4))}), [{"cam": Screen((4, 4), fill=1)}])
        bridge = bridge_for(self, first, frame_min_samples=1)
        decided = bridge._frames
        self.assertFalse(bridge._frames_reentered())
        # As a finaliser does when collection runs at any instruction after this thread took the
        # lock (the lock's own owner record is the signal, so there is no instant before a flag):
        with bridge._frames_lock:
            self.assertTrue(bridge._frames_reentered())
            bridge._env = FrameEnv(Dict({"cam": frame_box((2, 8))}), [{"cam": Screen((2, 8), fill=2)}])
            try:
                # It answers from the stored decision alone (the environment is not read while the
                # lock is owned) ...
                self.assertTrue(bridge._decide_frame_world())
                self.assertIs(bridge._frames, decided)              # ... and changes nothing
            finally:
                bridge._env = first
        self.assertIs(bridge._frames, decided)
        self.assertIsNot(bridge._frames, module._REPLACED)
        self.assertTrue(bridge.serves_frames())


class MultiBinary:
    """A space the bridge recognises by this class name: its values are published as ``{"values": ...}``."""

    def __init__(self, n: Any) -> None:
        self.n = n


class RoundEighteenReviewTests(unittest.TestCase):
    """An array reaches a camera's position from a key that is not that camera: it is still read directly."""

    def _folded_world(self, numpy: Any, source_space: Any, pixels: Any) -> Any:
        class FoldedName(str):
            def __hash__(self) -> int:
                return hash(str.lower(self))

            def __eq__(self, other: Any) -> bool:
                return isinstance(other, str) and str.lower(self) == str.lower(other)

            def __ne__(self, other: Any) -> bool:
                return not self.__eq__(other)

        shared = FoldedName("cam")
        names = [FoldedName("CAM"), shared, shared]

        class _Key:
            def __init__(self, index: int) -> None:
                self.index = index

            def __hash__(self) -> int:
                return self.index

            def __eq__(self, other: Any) -> bool:
                return other is self

            def __str__(self) -> str:
                return names[self.index]

        keys = [_Key(0), _Key(1), _Key(2)]
        space = Dict({"placeholder": Discrete(2)})
        space.spaces.clear()
        space.spaces[keys[0]] = frame_box((4, 4))
        space.spaces[keys[1]] = Discrete(2)
        if source_space is not None:
            space.spaces[keys[2]] = source_space
        return FrameEnv(space, [{keys[0]: None, keys[1]: 0, keys[2]: pixels}], render_mode="rgb_array")

    def test_an_array_from_a_key_that_is_no_camera_is_described_without_a_walk(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import mhs.bridge.gymnasium as module

        pixels = numpy.arange(16, dtype="uint8").reshape(4, 4)
        sources = {
            "a box that is not a frame": Box(low=0, high=200, shape=(4, 4), dtype="uint8"),
            "a camera of another shape": frame_box((2, 8)),
            "another kind of space": MultiBinary((4, 4)),
            "no declared space": None,
        }
        original = module._values_bytes
        calls = {"n": 0}

        def counted(values: Any, shape: Any) -> Any:
            calls["n"] += 1
            return original(values, shape)

        module._values_bytes = counted
        self.addCleanup(setattr, module, "_values_bytes", original)
        for label, source in sources.items():
            with self.subTest(source=label):
                parent = _parent_bridge_class()(env=self._folded_world(numpy, source, pixels))
                self.addCleanup(parent.close)
                (published,) = parent.call(RESET, {})["observation"].values()
                self.assertEqual(published, {"values": pixels.tolist()})        # main: the rows, under "CAM"
                driver, server, client, device = serve(self._folded_world(numpy, source, pixels), samples=1)
                self.addCleanup(close_server, server)
                self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
                calls["n"] = 0
                current = driver.inner.observation_json()
                self.assertEqual([(str.__str__(key), value) for key, value in current.items()],
                                 [("CAM", {"frame": {"shape": [4, 4], "dtype": "uint8",
                                                     "digest": digest_of(pixels.tobytes())}})])
                self.assertEqual(calls["n"], 0)                                   # no row was built or walked
                receipt = client.invoke(RENDER, {"width": 4, "height": 4, "camera": "observation.CAM"},
                                        device_id=device)
                self.assertEqual(receipt["status"], "completed", receipt)
                blob = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
                self.assertTrue(png_matches(blob, pixels.tobytes(), (4, 4)))

    def test_settling_holds_only_its_path_through_a_wide_document(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import tracemalloc

        import mhs.bridge.gymnasium as module

        wide = 60000
        camera = numpy.full((4, 4), 9, "uint8")
        other = numpy.full((4, 4), 7, "uint8")
        # One mapping holds the camera, a wide run of other fields and, after them, an array of the camera's
        # shape that is no frame. It is at a position of the camera's kind, so it is carried and must be found.
        spaces: dict = {"cam": frame_box((4, 4))}
        value: dict = {"cam": camera}
        for index in range(wide):
            spaces["d%d" % index] = Discrete(2)
            value["d%d" % index] = 0
        spaces["mask"] = Box(low=0, high=200, shape=(4, 4), dtype="uint8")
        value["mask"] = other
        bridge = bridge_for(self, FrameEnv(Dict(spaces), [value]), frame_min_samples=1)
        bridge.call(RESET, {})
        plan = bridge._plan()
        direct = module._Direct()
        encoded = bridge._observation_json(bridge._last_observation, bridge.observation_space, direct, plan.kind)
        self.assertEqual(direct.live, 2)
        tracemalloc.start()
        try:
            settled = module._settle(encoded, plan, direct)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(settled["cam"], {"frame": {"shape": [4, 4], "dtype": "uint8",
                                                    "digest": digest_of(camera.tobytes())}})
        self.assertEqual(settled["mask"], {"values": other.tolist()})
        self.assertEqual(len(settled), wide + 2)
        # Finding the second array meant passing every entry of the mapping; nothing was collected on the way.
        self.assertLess(peak, 64 * 1024)


class _SubName(str):
    """Equal to the plain string of its characters: the same document key."""


class _AliasName(str):
    """Equal only to itself: a second document key with the same characters."""

    def __hash__(self) -> int:
        return id(self) >> 4

    def __eq__(self, other: Any) -> bool:
        return other is self

    def __ne__(self, other: Any) -> bool:
        return other is not self


class _FoldedName(str):
    """Compares and hashes without regard to case: "CAM" and "cam" are one document key."""

    def __hash__(self) -> int:
        return hash(str.lower(self))

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, str) and str.lower(self) == str.lower(other)

    def __ne__(self, other: Any) -> bool:
        return not self.__eq__(other)


class _NamedKey:
    """A native key that is only itself and converts to a chosen name object."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __hash__(self) -> int:
        return id(self) >> 4

    def __eq__(self, other: Any) -> bool:
        return other is self

    def __str__(self) -> str:
        return self.name


class _RecordingBridge(GymnasiumBridge):
    rendered: Any = None

    @staticmethod
    def _png_bytes(data: bytes, shape: Any, max_bytes: int) -> Any:
        _RecordingBridge.rendered = (bytes(data), tuple(shape))
        return GymnasiumBridge._png_bytes(data, shape, max_bytes)


class ShortcutEqualsDescriptorizeTests(unittest.TestCase):
    """The array shortcut is an optimisation of one rule and never a second rule.

    For generated observations whose keys convert to every kind of name (plain
    strings, equal and unequal ``str`` subclasses, names that fold case, one
    shared name object, keys that are equal and convert differently), the
    published observation equals ``descriptorize`` of the encoding made
    without the shortcut, and a render returns the bytes of that encoding's
    well-formed frame or is refused where it has none.
    """

    SHAPES = [(4, 4), (2, 8), (4, 4, 3)]
    SPELLINGS = ["cam", "CAM", "Cam", "1", "depth"]

    def _name(self, rng: Any, shared: list) -> str:
        kind = rng.choice(["exact", "exact", "sub", "alias", "folded", "shared"])
        spelling = rng.choice(self.SPELLINGS)
        if kind == "exact":
            return spelling
        if kind == "sub":
            return _SubName(spelling)
        if kind == "alias":
            return _AliasName(spelling)
        if kind == "folded":
            return _FoldedName(spelling)
        if not shared:
            shared.append(rng.choice([_SubName, _AliasName, _FoldedName])(spelling))
        return rng.choice(shared)

    def _key(self, rng: Any, shared: list) -> Any:
        roll = rng.random()
        if roll < 0.15:
            return rng.choice(self.SPELLINGS)
        if roll < 0.22:
            return rng.choice([1, True, 1.0])
        return _NamedKey(self._name(rng, shared))

    def _value(self, rng: Any, numpy: Any, shape: tuple) -> Any:
        def array(dims: tuple, dtype: str = "uint8") -> Any:
            return numpy.asarray(rng.choices(range(256), k=int(numpy.prod(dims))), dtype=dtype).reshape(dims)

        roll = rng.random()
        if roll < 0.62:
            return array(shape)
        if roll < 0.74:
            return array(rng.choice([other for other in self.SHAPES if other != shape]))
        if roll < 0.86:
            return array(shape).tolist()
        if roll < 0.93:
            return None
        return array(shape, "int64")

    def _node(self, rng: Any, numpy: Any, depth: int, shared: list) -> tuple[Any, Any]:
        roll = rng.random()
        if depth < 2 and roll < 0.22:
            return self._mapping(rng, numpy, depth + 1, shared, rng.randint(1, 3))
        if depth < 2 and roll < 0.32:
            pairs = [self._node(rng, numpy, depth + 1, shared) for _ in range(rng.randint(1, 3))]
            return Tuple(tuple(sub for sub, _ in pairs)), tuple(value for _, value in pairs)
        if roll < 0.80:
            shape = rng.choice(self.SHAPES)
            return frame_box(shape), self._value(rng, numpy, shape)
        if roll < 0.90:
            shape = rng.choice(self.SHAPES)
            return Box(low=0, high=200, shape=shape, dtype="uint8"), self._value(rng, numpy, shape)
        return Discrete(2), rng.randint(0, 1)

    def _mapping(self, rng: Any, numpy: Any, depth: int, shared: list, count: int) -> tuple[Any, Any]:
        space = Dict({"placeholder": Discrete(2)})
        space.spaces.clear()
        value: dict = {}
        for _ in range(count):
            key = self._key(rng, shared)
            roll = rng.random()
            if roll < 0.10:
                # A value the space does not declare: an array, or a mapping of arrays.
                space.spaces.pop(key, None)
                value[key] = self._value(rng, numpy, rng.choice(self.SHAPES))
            elif roll < 0.16:
                space.spaces.pop(key, None)
                value[key] = {self._key(rng, shared): self._value(rng, numpy, rng.choice(self.SHAPES))
                              for _ in range(rng.randint(1, 2))}
            elif roll < 0.22:
                # A declared space of another kind that publishes {"values": ...} for an array.
                shape = rng.choice(self.SHAPES)
                space.spaces[key] = MultiBinary(shape)
                value[key] = self._value(rng, numpy, shape)
            else:
                space.spaces[key], value[key] = self._node(rng, numpy, depth, shared)
        return space, value

    def _shown(self, node: Any) -> Any:
        if type(node) is dict:
            for key in node:
                self.assertIsInstance(key, str)             # nothing the encoder carried is published
            return ("dict", [(str.__str__(key), type(key).__name__, self._shown(value))
                             for key, value in node.items()])
        if type(node) is list:
            return ("list", [self._shown(item) for item in node])
        return node

    def test_generated_observations(self) -> None:
        try:
            import numpy
        except ImportError:  # pragma: no cover
            self.skipTest("numpy is not installed")
        import random

        import mhs.bridge.gymnasium as module

        frame_worlds = renders = refused = 0
        for seed in range(700):
            rng = random.Random(seed)
            shared: list = []
            if rng.random() < 0.2:
                space, value = self._node(rng, numpy, 0, shared)
            else:
                space, value = self._mapping(rng, numpy, 0, shared, rng.randint(1, 5))
            bridge = _RecordingBridge(env=FrameEnv(space, [value]), frame_min_samples=1)
            store = LocalArtifactStore()
            store.bind("mhs://localhost/frames")
            try:
                bridge.call(RESET, {})
                if bridge._last_observation is None:
                    continue
                fields = bridge._frame_fields()
                plain = bridge._observation_json(bridge._last_observation, bridge.observation_space)
                expected = module.descriptorize(plain, fields) if fields else plain
                with self.subTest(seed=seed):
                    self.assertEqual(self._shown(bridge.observation_json()), self._shown(expected))
                if not fields:
                    continue
                frame_worlds += 1
                names = bridge._render_camera_names()
                for field in fields:
                    if field.name not in names:
                        continue
                    node = module._node_at(plain, field.path)
                    wanted = module._node_frame_bytes(node, field.shape) if node is not None else None
                    _RecordingBridge.rendered = None
                    try:
                        bridge.call(RENDER, {"width": field.shape[1], "height": field.shape[0],
                                             "camera": field.name}, publisher_context(store, "generated"))
                    except MHSError as exc:
                        self.assertEqual(code(exc), "MHS.DEVICE.PRECONDITION_UNMET", (seed, field.name, exc))
                    with self.subTest(seed=seed, camera=field.name):
                        if wanted is None:
                            refused += 1
                            self.assertIsNone(_RecordingBridge.rendered)
                        else:
                            renders += 1
                            self.assertEqual(_RecordingBridge.rendered, (wanted, tuple(field.shape)))
            finally:
                store.close()
                bridge.close()
        # The generator reaches every outcome often enough to mean something.
        self.assertGreater(frame_worlds, 300)
        self.assertGreater(renders, 200)
        self.assertGreater(refused, 100)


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


# --- T2g: the served document is descriptorize(main's document) -----------------
#
# The walker below is the test's own. It does not call the bridge. A node is a
# well-formed frame when it is main's ``{"values": nested ints}`` or, in info,
# the nested lists ``jsonable`` published, with the declared shape and leaves
# that are ints in 0..255. Anything else is left as published.

_COPY_KEYS = ("final_observation", "final_obs", "terminal_observation")
_TIMING_NS = "openmhs_simulation_timing"


def _leaf_bytes(values: Any, shape: tuple[int, ...]) -> bytes | None:
    expected = 1
    for axis in shape:
        if type(axis) is not int or axis < 1:
            return None
        expected *= axis
    buffer = bytearray()

    def walk(item: Any, dims: tuple[int, ...], seen: set[int]) -> bool:
        if not dims:
            if type(item) is not int or item < 0 or item > 255:
                return False
            buffer.append(item)
            return True
        if type(item) is not list or len(item) != dims[0]:
            return False
        ident = id(item)
        if ident in seen:
            return False
        seen.add(ident)
        try:
            for child in item:
                if not walk(child, dims[1:], seen):
                    return False
            return True
        finally:
            seen.discard(ident)

    if not walk(values, shape, set()) or len(buffer) != expected:
        return None
    return bytes(buffer)


def _as_frame(node: Any, shape: tuple[int, ...]) -> Any:
    raw = None
    if isinstance(node, Mapping) and set(node) == {"values"}:
        raw = _leaf_bytes(node.get("values"), shape)
    elif type(node) is list:
        raw = _leaf_bytes(node, shape)
    if raw is None:
        return node
    return {"frame": {"shape": [int(axis) for axis in shape], "dtype": "uint8",
                      "digest": canonical.digest_bytes(raw)}}


def _oracle_child(node: Any, kind: str, ident: Any) -> tuple[Any, Any] | None:
    if kind == "key":
        if not isinstance(node, Mapping):
            return None
        key = str(ident)
        if key not in node:
            return None
        return node, node[key]
    if kind != "index" or type(ident) is not int or isinstance(ident, bool) or ident < 0:
        return None
    if type(node) is list:
        if ident >= len(node):
            return None
        return node, node[ident]
    items = node.get("items") if isinstance(node, Mapping) else None
    if type(items) is list and ident < len(items):
        return items, items[ident]
    return None


def _oracle_put(node: Any, path: tuple, shape: tuple[int, ...]) -> Any:
    if not path:
        return _as_frame(node, shape)
    found = _oracle_child(node, path[0][0], path[0][1])
    if found is None:
        return node
    container, child = found
    replaced = _oracle_put(child, path[1:], shape)
    if replaced is child:
        return node
    if type(container) is list:
        copied = list(container)
        copied[path[0][1]] = replaced
        if container is node:
            return copied
        out = dict(node)
        out["items"] = copied
        return out
    out = dict(node)
    out[str(path[0][1])] = replaced
    return out


def _oracle(encoded: Any, fields: tuple) -> Any:
    """Independent stand-in for ``descriptorize`` of one encoded document."""

    current = encoded
    for path, shape in fields:
        current = _oracle_put(current, path, shape)
    return current


def _oracle_info(info: Any, fields: tuple, seen: set[int] | None = None) -> Any:
    if type(info) is not dict:
        return info
    if seen is None:
        seen = set()
    ident = id(info)
    if ident in seen:
        return info
    seen.add(ident)
    try:
        out = None
        for key, value in info.items():
            replaced = value
            if key in _COPY_KEYS:
                replaced = _oracle(value, fields)
            elif key == "final_info":
                replaced = _oracle_info(value, fields, seen)
            if replaced is not value:
                if out is None:
                    out = dict(info)
                out[key] = replaced
        return info if out is None else out
    finally:
        seen.discard(ident)


def _oracle_state(state: Any, fields: tuple) -> Any:
    if not isinstance(state, Mapping):
        return state
    out = copy.deepcopy(dict(state))
    if "observation" in out:
        out["observation"] = _oracle(out["observation"], fields)
    if "info" in out:
        out["info"] = _oracle_info(out["info"], fields)
    return out


def _bridge_hash(state: Mapping[str, Any]) -> str:
    return canonical.digest({
        "observation": state["observation"],
        "tick": state["tick"],
        "episode": state["episode"],
        "terminated": bool(state["terminated"]),
        "truncated": bool(state["truncated"]),
    })


def _oracle_output(output: Any, fields: tuple, state: Any) -> Any:
    if not isinstance(output, Mapping):
        return output
    out = copy.deepcopy(dict(output))
    if "observation" in out:
        out["observation"] = _oracle(out["observation"], fields)
    if "state_hash" in out and isinstance(state, Mapping) and "observation" in state:
        out["state_hash"] = _bridge_hash(state)
    return out


def _read_world(client: MHSClient, device: str) -> tuple:
    try:
        return ("ok", client.read("world", device_id=device))
    except MHSError as exc:
        return ("err", code(exc), exc.message)
    except Exception as exc:  # noqa: BLE001 - a non-canonical world is itself the result
        return ("err", type(exc).__name__, str(exc))


def _served_view(receipt: Mapping[str, Any], output: Any, state_hash: Any) -> dict[str, Any]:
    error = receipt.get("error") if isinstance(receipt.get("error"), Mapping) else {}
    vendor = receipt.get("x-vendor") if isinstance(receipt.get("x-vendor"), Mapping) else {}
    return {
        "status": receipt.get("status"),
        "output": output,
        "state_hash_after": state_hash,
        "mhs_code": error.get("mhs_code") if error else None,
        "message": error.get("message") if error else None,
        "timing": vendor.get(_TIMING_NS),
        "progress": receipt.get("progress"),
    }


class _FrameClock(FrameEnv):
    """A frame observation with the synthetic physics clock the timing tests use."""

    def __init__(self, space: Any, frames: list[Any], *, settle: int = 0, advance: int = 5,
                 failure: str | None = None) -> None:
        super().__init__(space, frames)
        self.model = types.SimpleNamespace(opt=types.SimpleNamespace(timestep=0.002))
        self.data = types.SimpleNamespace(time=0.0)
        self.dt = 0.01
        self.settle = settle
        self.advance = advance
        self.failure = failure
        self.calls = 0
        self.resets = 0

    def reset(self, seed: int | None = None, options: Any = None):
        self.resets += 1
        self.index = 0
        for _ in range(self.settle):
            self.data.time += self.model.opt.timestep
        return self.frames[0], {}

    def step(self, action: Any):
        self.calls += 1
        for _ in range(self.advance):
            self.data.time += self.model.opt.timestep
        if self.failure == "raise":
            raise RuntimeError("native failure after advancing")
        if self.index + 1 < len(self.frames):
            self.index += 1
        observation = self.frames[self.index]
        if self.failure == "shape":
            return (observation,)
        if self.failure == "reward":
            return observation, float("nan"), False, False, {}
        return observation, 0.0, False, False, {}


class _ToList:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def tolist(self) -> Any:
        return self.payload


def _diff_endpoint(test: unittest.TestCase, factory: Any, *, parent: bool, timing: Mapping[str, Any] | None,
                   tag: str):
    """In-process endpoint. ``parent`` serves the bridge at ``_PARENT_PIN``."""

    env = factory()

    class Sim(GymnasiumDriver):
        pass

    Sim.device_id = f"frames/{tag}"
    Sim.backends = {"fake": lambda env=env: env}
    Sim.safe_state = "the synthetic screen stays readable and the world does not advance without a step"
    Sim.frame_min_samples = 1
    if timing is not None:
        Sim.timing_by_backend = {"fake": copy.deepcopy(dict(timing))}
    if parent:
        parent_cls = _parent_bridge_class()

        def make_bridge(self, native: Any) -> Any:
            kwargs: dict[str, Any] = {"env": native, "device_id": self.device_id}
            if timing is not None:
                kwargs["timing"] = copy.deepcopy(dict(timing))
            return parent_cls(**kwargs)

        Sim.make_bridge = make_bridge  # type: ignore[method-assign]
    driver = Sim(backend="fake")
    server = build_server(driver)
    test.addCleanup(close_server, server)
    test.addCleanup(driver.close)
    client = MHSClient(server)
    client.hello()
    device = next(iter(server.devices.values())).device_id
    client.open_session([device], mode="simulated")
    return client, device


class ParentDocumentTests(unittest.TestCase):
    """Served documents equal an independent descriptorize of the pinned bridge.

    The pin is ``1130c46e`` (origin/main). A checkout without that commit skips.
    The comparison never uses HEAD.
    """

    shape = (4, 4, 3)

    def setUp(self) -> None:
        _parent_bridge_class()

    def _pair(self, factory: Any, tag: str, timing: Mapping[str, Any] | None = None):
        parent = _diff_endpoint(self, factory, parent=True, timing=timing, tag=f"{tag}-parent")
        current = _diff_endpoint(self, factory, parent=False, timing=timing, tag=f"{tag}-current")
        return parent, current

    def _compare(self, parent: tuple, current: tuple, fields: tuple, capability: str, args: dict,
                 *, completed: bool, expect_descriptor: bool) -> Mapping[str, Any]:
        parent_client, parent_device = parent
        current_client, current_device = current
        parent_receipt = parent_client.invoke(capability, args, device_id=parent_device)
        current_receipt = current_client.invoke(capability, args, device_id=current_device)
        if completed:
            self.assertEqual(parent_receipt["status"], "completed", parent_receipt)
        else:
            self.assertNotEqual(parent_receipt["status"], "completed", parent_receipt)
        parent_world = _read_world(parent_client, parent_device)
        current_world = _read_world(current_client, current_device)
        self.assertEqual(parent_world[0], current_world[0], (parent_world, current_world))
        if parent_world[0] == "err":
            self.assertEqual(parent_world, current_world)
            expected_output = _oracle_output(parent_receipt.get("output"), fields, None)
            self.assertEqual(
                _served_view(parent_receipt, expected_output, parent_receipt.get("state_hash_after")),
                _served_view(current_receipt, current_receipt.get("output"), current_receipt.get("state_hash_after")),
            )
            if expect_descriptor and isinstance(current_receipt.get("output"), Mapping):
                self.assertIn('"frame"', canonical.jcs(current_receipt["output"]).decode())
                self.assertNotIn('"frame"', canonical.jcs(parent_receipt.get("output")).decode())
            return parent_receipt
        expected_state = _oracle_state(parent_world[1]["state"], fields)
        self.assertEqual(current_world[1]["state"], expected_state)
        try:
            endpoint_hash = canonical.state_hash(expected_state)
        except canonical.CanonicalJSONError:
            endpoint_hash = parent_world[1]["state_hash"]
            self.assertEqual(current_world[1]["state_hash"], parent_world[1]["state_hash"])
        else:
            self.assertEqual(current_world[1]["state_hash"], endpoint_hash)
        if expect_descriptor:
            self.assertIn('"frame"', canonical.jcs(current_world[1]["state"]).decode())
            self.assertNotIn('"frame"', canonical.jcs(parent_world[1]["state"]).decode())
        else:
            self.assertNotIn('"frame"', canonical.jcs(current_world[1]["state"]).decode())
            self.assertEqual(canonical.jcs(parent_world[1]["state"]), canonical.jcs(current_world[1]["state"]))
        expected_output = _oracle_output(parent_receipt.get("output"), fields, expected_state)
        self.assertEqual(
            _served_view(parent_receipt, expected_output, endpoint_hash),
            _served_view(current_receipt, current_receipt.get("output"), current_receipt.get("state_hash_after")),
        )
        if completed and isinstance(current_receipt.get("output"), Mapping) and "state_hash" in current_receipt["output"]:
            self.assertEqual(current_receipt["output"]["state_hash"], _bridge_hash(expected_state))
        return parent_receipt

    def test_well_formed_frames_at_depth_0_1_and_2_match_the_oracle(self) -> None:
        shape = self.shape
        screen = lambda fill: Screen(shape, fill=fill)  # noqa: E731
        box = frame_box(shape)
        cases = (
            ("depth-0", lambda: FrameEnv(box, [screen(1), screen(2)]), ()),
            ("depth-1-dict", lambda: FrameEnv(Dict({"image": box}), [{"image": screen(3)}]),
             (("key", "image"),)),
            ("depth-1-tuple", lambda: FrameEnv(Tuple((box, Discrete(2))), [(screen(4), 1)]),
             (("index", 0),)),
            ("depth-2-dict", lambda: FrameEnv(Dict({"pixels": Dict({"top": box})}),
                                              [{"pixels": {"top": screen(5)}}]),
             (("key", "pixels"), ("key", "top"))),
            ("depth-2-tuple", lambda: FrameEnv(Dict({"view": Tuple((box,))}), [{"view": (screen(6),)}]),
             (("key", "view"), ("index", 0))),
            ("depth-2-mixed", lambda: FrameEnv(Tuple((Dict({"cam": box}),)), [({"cam": screen(7)},)]),
             (("index", 0), ("key", "cam"))),
        )
        for name, factory, path in cases:
            with self.subTest(name=name):
                fields = ((path, shape),)
                parent, current = self._pair(factory, name)
                self._compare(parent, current, fields, RESET, {}, completed=True, expect_descriptor=True)
                self._compare(parent, current, fields, STEP, {"action": {"index": 0}},
                              completed=True, expect_descriptor=True)

    def test_a_frame_deeper_than_four_containers_is_unchanged(self) -> None:
        shape = self.shape
        pixels = grid(shape, fill=5)
        space, value = _wrapped(5, frame_box(shape), pixels)

        def factory() -> FrameEnv:
            return FrameEnv(space, [value])

        parent, current = self._pair(factory, "depth5")
        self._compare(parent, current, (), RESET, {}, completed=True, expect_descriptor=False)
        leaf = current[0].read("world", device_id=current[1])["state"]["observation"]
        self.assertEqual(_at(leaf, _dict_path(5)), {"values": pixels})

    def test_malformed_values_match_the_parent_publication(self) -> None:
        shape = self.shape
        box = frame_box(shape)
        screen = Screen(shape, fill=8)
        rows = screen.tolist()
        import numpy

        class _MapEnv(FrameEnv):
            def __init__(self) -> None:
                super().__init__(Tuple((box, Discrete(2))), [{"pixels": screen}])

        class _NoneEnv(FrameEnv):
            def reset(self, seed: int | None = None, options: Any = None):
                return None, {}

        cases = (
            ("tuple-mapping", _MapEnv, (((("index", 0),), shape),), False),
            ("sibling-mapping", lambda: FrameEnv(
                Dict({"cam": box, "aux": Box(-1.0, 1.0, (1,), "float32")}),
                [{"cam": screen, "aux": {"pixels": rows}}]),
             (((("key", "cam"),), shape),), True),
            ("sibling-oversized", lambda: FrameEnv(
                Dict({"cam": box, "aux": Box(-1.0, 1.0, (1,), "float32")}),
                [{"cam": screen, "aux": numpy.arange(64, dtype=numpy.float64).reshape(8, 8)}]),
             (((("key", "cam"),), shape),), True),
            ("sibling-tolist", lambda: FrameEnv(
                Dict({"cam": box, "aux": Box(-1.0, 1.0, (1,), "float32")}),
                [{"cam": screen, "aux": _ToList({"pixels": rows})}]),
             (((("key", "cam"),), shape),), True),
            ("sibling-base64", lambda: FrameEnv(
                Dict({"cam": box, "aux": Box(-1.0, 1.0, (1,), "float32")}),
                [{"cam": screen, "aux": "AAAA" * 8}]),
             (((("key", "cam"),), shape),), True),
            ("wrong-shape", lambda: FrameEnv(box, [Screen((2, 2), fill=1)]),
             (((), shape),), False),
            ("none", lambda: _NoneEnv(box, [screen]), (((), shape),), False),
        )
        for name, factory, fields, described in cases:
            with self.subTest(name=name):
                parent, current = self._pair(factory, name)
                self._compare(parent, current, fields, RESET, {}, completed=True, expect_descriptor=described)

    def test_info_copies_use_the_same_substitution(self) -> None:
        shape = self.shape
        box = frame_box(shape)
        screen = Screen(shape, fill=9)
        short = Screen((2, 2), fill=1)
        rows = [[1, 2], [3, 4]]

        def factory() -> FrameEnv:
            env = FrameEnv(Dict({"cam": box, "aux": Box(-1.0, 1.0, (1,), "float32")}),
                           [{"cam": screen, "aux": [0.25]}])
            info = {
                "final_observation": {"cam": screen, "aux": {"pixels": rows}},
                "final_obs": {"cam": screen, "aux": [0.5]},
                "terminal_observation": {"cam": screen, "aux": "AAAA"},
                "final_info": {
                    "final_observation": {"cam": screen, "aux": [0.5]},
                    "final_obs": {"cam": short, "aux": [0.5]},
                    "terminal_observation": None,
                },
                "metric": 1,
            }
            env.reset = lambda seed=None, options=None, env=env, info=info: (env.frames[0], info)  # type: ignore[method-assign]
            return env

        fields = (((("key", "cam"),), shape),)
        parent, current = self._pair(factory, "copies")
        self._compare(parent, current, fields, RESET, {}, completed=True, expect_descriptor=True)
        info = current[0].read("world", device_id=current[1])["state"]["info"]
        for key in _COPY_KEYS:
            self.assertIn("frame", info[key]["cam"])
            self.assertNotIn("values", info[key]["cam"])
        nested = info["final_info"]
        self.assertIn("frame", nested["final_observation"]["cam"])
        self.assertNotIn("frame", nested["final_obs"]["cam"])
        self.assertIsNone(nested["terminal_observation"])
        self.assertEqual(info["final_observation"]["aux"], {"pixels": rows})
        self.assertEqual(info["metric"], 1)

    def test_a_nan_reward_and_array_flags_match_the_parent_commit(self) -> None:
        shape = self.shape
        box = frame_box(shape)
        first, second = Screen(shape, fill=1), Screen(shape, fill=2)

        class _Nan(FrameEnv):
            def step(self, action: Any):
                observation, _reward, terminated, truncated, info = super().step(action)
                return observation, float("nan"), terminated, truncated, info

        class _Flags(FrameEnv):
            def step(self, action: Any):
                import numpy
                observation, _reward, _terminated, truncated, info = super().step(action)
                return observation, 0.5, numpy.array([False, True]), truncated, info

        fields = (((), shape),)
        for name, cls in (("nan", _Nan), ("flags", _Flags)):
            with self.subTest(name=name):
                parent, current = self._pair(lambda cls=cls: cls(box, [first, second, second]), name)
                self._compare(parent, current, fields, RESET, {}, completed=True, expect_descriptor=True)
                self._compare(parent, current, fields, STEP, {"action": {"index": 0}},
                              completed=False, expect_descriptor=True)
                state = current[0].read("world", device_id=current[1])["state"]
                self.assertEqual(state["tick"], 0)
                self.assertEqual(state["observation"]["frame"]["digest"], digest_of(second.data))
                if name == "nan":
                    self.assertEqual(state["reward"], 0.0)
                else:
                    self.assertEqual(state["reward"], 0.5)

    def test_an_integer_past_2_to_the_53_in_info_matches_the_parent(self) -> None:
        shape = self.shape
        screen = Screen(shape, fill=3)

        def factory() -> FrameEnv:
            env = FrameEnv(frame_box(shape), [screen])
            env.reset = lambda seed=None, options=None, env=env: (env.frames[0], {"metric": 2**53})  # type: ignore[method-assign]
            return env

        fields = (((), shape),)
        parent, current = self._pair(factory, "big")
        # The world contains 2**53. Hashing it raises, the fallback hashes it again,
        # and the caller is left with the provisional running receipt.
        receipt = self._compare(parent, current, fields, RESET, {}, completed=False, expect_descriptor=False)
        self.assertEqual(receipt["status"], "running")

    def test_a_timed_fault_after_the_clock_advances_matches_the_parent(self) -> None:
        from tests.bridges.test_gymnasium_timing import CONFIG

        shape = self.shape
        box = frame_box(shape)
        first, second = Screen(shape, fill=1), Screen(shape, fill=2)
        fields = (((), shape),)
        for failure in ("raise", "shape", "reward"):
            with self.subTest(failure=failure):
                def factory(failure: str = failure) -> _FrameClock:
                    return _FrameClock(box, [first, second], advance=5, failure=failure)

                parent, current = self._pair(factory, f"timed-{failure}", timing=CONFIG)
                self._compare(parent, current, fields, STEP, {"ticks": 5, "action": {"index": 0}},
                              completed=False, expect_descriptor=True)
                state = current[0].read("world", device_id=current[1])["state"]
                self.assertEqual(state["tick"], 5)
                digest = digest_of(second.data if failure == "reward" else first.data)
                self.assertEqual(state["observation"]["frame"]["digest"], digest)

    def test_an_integrating_reset_overrun_matches_the_parent(self) -> None:
        from tests.bridges.test_gymnasium_timing_reset import SETTLING

        shape = self.shape
        screen = Screen(shape, fill=6)

        def factory() -> _FrameClock:
            return _FrameClock(frame_box(shape), [screen], settle=41)

        fields = (((), shape),)
        parent, current = self._pair(factory, "overrun", timing=SETTLING)
        self._compare(parent, current, fields, RESET, {}, completed=False, expect_descriptor=True)
        state = current[0].read("world", device_id=current[1])["state"]
        self.assertEqual(state["tick"], 0)
        self.assertEqual(state["episode"], 1)
        self.assertEqual(state["observation"]["frame"]["digest"], digest_of(screen.data))

    def test_colliding_served_names_and_a_non_frame_world_are_identical(self) -> None:
        shape = self.shape
        first, second = Screen(shape, fill=1), Screen(shape, fill=2)

        def colliding() -> FrameEnv:
            return FrameEnv(Dict({1: frame_box(shape), "1": frame_box(shape)}), [{1: first, "1": second}])

        def plain() -> FrameEnv:
            return FrameEnv(Discrete(3), [1])

        for name, factory in (("collision", colliding), ("discrete", plain)):
            with self.subTest(name=name):
                parent, current = self._pair(factory, name)
                self._compare(parent, current, (), RESET, {}, completed=True, expect_descriptor=False)
                self._compare(parent, current, (), STEP, {"action": {"index": 0}},
                              completed=True, expect_descriptor=False)


class NativeRouteTests(unittest.TestCase):
    """``native_frame_bytes`` equals descriptorize of main's JSON, or it declines.

    Production observations are encoded with the main-branch encoder and then
    ``descriptorize``. This checks the optional byte route against that result.
    """

    def test_native_bytes_match_the_json_route(self) -> None:
        import numpy

        from mhs.bridge.base import jsonable
        from mhs.bridge.gymnasium import _FrameField, descriptorize, native_frame_bytes
        from mhs.pixels import frame_descriptor

        shape = (4, 4, 3)
        field = _FrameField("observation", (), shape, True)
        base = numpy.arange(48, dtype=numpy.uint8).reshape(shape)
        wide = numpy.arange(8 * 8 * 3, dtype=numpy.uint8).reshape(8, 8, 3)
        sliced = wide[:4, :4, :]
        locked = numpy.array(base)
        locked.setflags(write=False)
        lists = base.tolist()
        cases = (
            ("c-contiguous", numpy.ascontiguousarray(base), True),
            ("fortran", numpy.asfortranarray(base), True),
            ("sliced", sliced, True),
            ("read-only", locked, True),
            ("list-of-lists", lists, False),
            ("wrong-dtype", numpy.array(base, dtype=numpy.int16), False),
            ("wrong-shape", numpy.arange(4 * 5 * 3, dtype=numpy.uint8).reshape(4, 5, 3), False),
        )
        for name, value, accept in cases:
            with self.subTest(name=name):
                encoded = {"values": jsonable(value)}
                pure = descriptorize(encoded, [field])
                raw = native_frame_bytes(value, shape)
                if accept:
                    self.assertIsNotNone(raw)
                    self.assertEqual(frame_descriptor(raw, shape), pure)
                    self.assertEqual(raw, bytes(numpy.array(jsonable(value), dtype=numpy.uint8).reshape(shape).tobytes()))
                else:
                    self.assertIsNone(raw)
                    self.assertEqual(pure, descriptorize(encoded, [field]))
                    if name == "wrong-shape":
                        self.assertEqual(pure, encoded)
                    if name == "wrong-dtype":
                        self.assertEqual(set(pure), {"frame"})
                        self.assertNotEqual(pure["frame"]["digest"], digest_of(value.tobytes()))


if __name__ == "__main__":
    unittest.main()
