"""Pixel observations served as frame descriptors, and ``cap.world.render.v1``.

Pre-built environments and an in-process artifact store. No gymnasium import.
A frame is a uint8 ``Box`` bounded by 0 and 255 whose shape is ``(H, W)`` or
``(H, W, C)`` with ``C`` in 1, 3, 4. At or above ``frame_min_samples`` elements
the observation is a digest; below that count the JSON is the historical
``{"values": [...]}`` encoding.
"""
from __future__ import annotations

import base64
import hashlib
import unittest
from typing import Any

from mhs import canonical
from mhs.artifacts import CONTEXT_KEY, ArtifactScope, LocalArtifactStore
from mhs.bridge.base import BridgeContext
from mhs.bridge.gymnasium import GymnasiumBridge
from mhs.client import MHSClient
from mhs.driver import DriverDefinitionError, GymnasiumDriver, build_server, close_server
from mhs.errors import MHSError
from mhs.evidence import verify_bundle
from mhs.mcp import MCPPolicy, MCPProjection
from tests.bridges import support
from tests.bridges.test_ros_images import png_rows

RENDER = "cap.world.render.v1"
STEP = "cap.world.step.v1"
RESET = "cap.world.reset.v1"
NES = (240, 256, 3)


class Discrete:
    def __init__(self, n: int) -> None:
        self.n = int(n)
        self.start = 0
        self.shape = ()
        self.dtype = "int64"


class Box:
    """A ``Box`` space. Scalar ``low``/``high`` broadcast the way Gymnasium does."""

    def __init__(self, low: Any, high: Any, shape: tuple[int, ...], dtype: str = "uint8") -> None:
        self.low = low
        self.high = high
        self.shape = tuple(shape)
        self.dtype = dtype


class Dict:
    def __init__(self, spaces: dict[str, Any]) -> None:
        self.spaces = dict(spaces)


class Tuple:
    def __init__(self, spaces: tuple[Any, ...]) -> None:
        self.spaces = tuple(spaces)


class Screen:
    """Array-like uint8 frame. ``tobytes(order="C")`` is the C-order sample buffer."""

    def __init__(self, shape: tuple[int, ...], fill: int | None = None) -> None:
        self.shape = tuple(int(axis) for axis in shape)
        count = 1
        for axis in self.shape:
            count *= axis
        if fill is None:
            self.data = bytes(index % 256 for index in range(count))
        else:
            self.data = bytes([int(fill) % 256]) * count
        self.dtype = "uint8"

    def tobytes(self, order: str = "C") -> bytes:
        if order not in ("C", "c"):
            raise TypeError(order)
        return self.data

    def tolist(self) -> Any:
        """Nested ints, the conversion main's encoder applies to an array."""

        data = self.data
        shape = self.shape
        if len(shape) == 2:
            height, width = shape
            return [list(data[row * width:(row + 1) * width]) for row in range(height)]
        height, width, channels = shape
        stride = width * channels
        return [
            [list(data[row * stride + col * channels:row * stride + (col + 1) * channels]) for col in range(width)]
            for row in range(height)
        ]


class FrameEnv:
    def __init__(self, observation_space: Any, frames: list[Any], *, render_mode: str | None = None,
                 rendered: Any = None) -> None:
        self.observation_space = observation_space
        self.action_space = Discrete(2)
        self.render_mode = render_mode
        self.frames = list(frames)
        self.rendered = rendered
        self.index = 0
        self.steps = 0
        self.renders = 0
        self.closed = False

    def reset(self, seed: int | None = None, options: Any = None):
        self.index = 0
        self.steps = 0
        return self.frames[0], {}

    def step(self, action: Any):
        self.steps += 1
        if self.index + 1 < len(self.frames):
            self.index += 1
        terminated = len(self.frames) > 1 and self.index >= len(self.frames) - 1
        return self.frames[self.index], 0.0, terminated, False, {}

    def render(self):
        self.renders += 1
        return self.frames[self.index] if self.rendered is None else self.rendered

    def get_state(self) -> dict[str, int]:
        return {"index": self.index}

    def set_state(self, state: dict[str, int]) -> None:
        self.index = int(state["index"])

    def close(self) -> None:
        self.closed = True


def frame_box(shape: tuple[int, ...]) -> Box:
    return Box(0, 255, shape, "uint8")


def grid(shape: tuple[int, ...], fill: int = 7) -> Any:
    """Nested Python ints in C order, the value a fake returns for a small box."""

    def build(axes: tuple[int, ...], index: list[int]) -> Any:
        if not axes:
            sample = index[0]
            index[0] += 1
            return (sample + fill) % 256
        return [build(axes[1:], index) for _ in range(axes[0])]

    return build(shape, [0])


def digest_of(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def png_matches(blob: bytes, data: bytes, shape: tuple[int, ...]) -> bool:
    height, width = shape[0], shape[1]
    channels = 1 if len(shape) == 2 else shape[2]
    stride = width * channels
    rows = b"".join(b"\0" + data[offset:offset + stride] for offset in range(0, height * stride, stride))
    return png_rows(blob) == rows


def code(exc: BaseException) -> str | None:
    return getattr(exc, "code", None)


def serve(env: FrameEnv, *, samples: int = 1, store: bool = True):
    class ScreenSim(GymnasiumDriver):
        device_id = "frames/screen"
        backends = {"fake": lambda: env}
        safe_state = "the synthetic screen stays readable and the world does not advance without a step"
        frame_min_samples = samples

    driver = ScreenSim(backend="fake")
    artifact = LocalArtifactStore() if store else None
    server = build_server(driver, artifact_store=artifact)
    client = MHSClient(server)
    client.hello()
    device = next(iter(server.devices.values())).device_id
    client.open_session([device], mode="simulated")
    return driver, server, client, device


def publisher_context(store: LocalArtifactStore, command: str) -> BridgeContext:
    scope = ArtifactScope("session", "frames/screen", "world", RENDER, command)
    publisher = store.publisher(scope, lambda: None)
    return BridgeContext(extra={CONTEXT_KEY: publisher})


class DescriptorTests(unittest.TestCase):
    def bridge(self, env: FrameEnv, **kwargs: Any) -> GymnasiumBridge:
        bridge = GymnasiumBridge(env=env, **kwargs)
        self.addCleanup(bridge.close)
        return bridge

    def test_threshold_is_the_element_count(self) -> None:
        # 128*128 == 16384, the default. 127*128 is one row under it. 128*129 is over it.
        at = Screen((128, 128), fill=3)
        above = Screen((128, 129), fill=4)
        below_shape = (127, 128)
        below = grid(below_shape, fill=1)
        tiny = grid((2, 2, 3), fill=2)
        cases = (
            (frame_box((128, 128)), [at], True),
            (frame_box((128, 129)), [above], True),
            (frame_box(below_shape), [below], False),
            (frame_box((2, 2, 3)), [tiny], False),
            (frame_box((7, 7, 3)), [grid((7, 7, 3), fill=9)], False),
            (frame_box((3, 64, 64)), [grid((3, 64, 64))], False),
        )
        for space, frames, described in cases:
            with self.subTest(shape=space.shape):
                bridge = self.bridge(FrameEnv(space, frames))
                observation = bridge.call(RESET, {})["observation"]
                if described:
                    self.assertEqual(set(observation), {"frame"})
                    self.assertEqual(observation["frame"]["dtype"], "uint8")
                    self.assertEqual(observation["frame"]["shape"], list(space.shape))
                    self.assertNotIn("values", observation)
                else:
                    self.assertEqual(canonical.jcs(observation), canonical.jcs({"values": frames[0]}))

    def test_channel_layouts_dict_field_and_tuple_item(self) -> None:
        for shape in ((5, 4), (5, 4, 1), (5, 4, 3), (5, 4, 4)):
            with self.subTest(shape=shape):
                screen = Screen(shape, fill=11)
                bridge = self.bridge(FrameEnv(frame_box(shape), [screen]), frame_min_samples=1)
                frame = bridge.call(RESET, {})["observation"]["frame"]
                self.assertEqual(frame["shape"], list(shape))
                self.assertEqual(frame["dtype"], "uint8")
                self.assertEqual(frame["digest"], digest_of(screen.data))
                self.assertEqual(frame["digest"], canonical.digest_bytes(screen.data))

        image = Screen((3, 3, 3), fill=12)
        held = Dict({"image": frame_box((3, 3, 3)), "mode": Discrete(4)})
        bridge = self.bridge(FrameEnv(held, [{"image": image, "mode": 2}]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["mode"], {"index": 2})
        self.assertEqual(observation["image"]["frame"]["digest"], digest_of(image.data))
        cameras = self.cameras(bridge)
        self.assertEqual(cameras["default"], "observation.image")
        self.assertNotIn("enum", cameras["schema"]["properties"]["camera"])

        item = Screen((3, 3), fill=13)
        space = Tuple((frame_box((3, 3)), Discrete(2)))
        bridge = self.bridge(FrameEnv(space, [(item, 1)]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["items"][1], {"index": 1})
        self.assertEqual(observation["items"][0]["frame"]["digest"], digest_of(item.data))
        cameras = self.cameras(bridge)
        self.assertEqual(cameras["default"], "observation.items.0")
        self.assertNotIn("enum", cameras["schema"]["properties"]["camera"])

    def test_uint8_box_that_is_not_a_frame_stays_inline(self) -> None:
        bounded = grid((4, 4), fill=1)
        # high 10: a uint8 box, not a 0..255 image.
        bridge = self.bridge(FrameEnv(Box(0, 10, (4, 4), "uint8"), [bounded]), frame_min_samples=1)
        self.assertEqual(canonical.jcs(bridge.call(RESET, {})["observation"]), canonical.jcs({"values": bounded}))
        pair = grid((2, 2, 2), fill=3)
        # Two channels is not a PNG colour layout this bridge serves.
        bridge = self.bridge(FrameEnv(Box(0, 255, (2, 2, 2), "uint8"), [pair]), frame_min_samples=1)
        self.assertEqual(canonical.jcs(bridge.call(RESET, {})["observation"]), canonical.jcs({"values": pair}))
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])

    def test_two_frames_two_hashes_and_a_reused_buffer(self) -> None:
        shape = (8, 8, 3)
        first = Screen(shape, fill=1)
        bridge = self.bridge(FrameEnv(frame_box(shape), [first, Screen(shape, fill=2)]), frame_min_samples=1)
        bridge.call(RESET, {})
        before = bridge._state_hash()
        bridge._last_observation = Screen(shape, fill=2)
        after = bridge._state_hash()
        self.assertNotEqual(before, after)
        bridge._last_observation = Screen(shape, fill=2)
        self.assertEqual(bridge._state_hash(), after)

        reused = Screen(shape, fill=5)
        bridge._last_observation = reused
        kept = bridge.observation_json()["frame"]["digest"]
        reused.data = bytes([9]) * len(reused.data)
        self.assertEqual(bridge.observation_json()["frame"]["digest"], digest_of(reused.data))
        self.assertNotEqual(kept, digest_of(reused.data))

    def test_a_frame_that_does_not_match_its_space_stays_inline(self) -> None:
        screen = Screen((4, 4), fill=1)
        bridge = self.bridge(FrameEnv(frame_box((4, 4, 3)), [screen]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation, {"values": screen.tolist()})
        self.assertNotIn("frame", observation)

    def test_frame_min_samples_must_be_a_positive_integer(self) -> None:
        env = FrameEnv(frame_box((2, 2)), [Screen((2, 2), fill=0)])
        for value in (0, -1, True, 1.5, 16385):
            with self.subTest(value=value):
                with self.assertRaises(MHSError) as caught:
                    GymnasiumBridge(env=env, frame_min_samples=value)
                self.assertEqual(code(caught.exception), "MHS.ADAPTER.MANIFEST_INVALID")
                self.assertIn("16384", caught.exception.message)

        class Bad(GymnasiumDriver):
            device_id = "frames/bad"
            backends = {"fake": lambda: support.FakeCartPole()}
            safe_state = "the synthetic cart stays where the last reset left it"
            frame_min_samples = 0

        with self.assertRaises(DriverDefinitionError) as caught_driver:
            Bad(backend="fake")
        self.assertIn("frame_min_samples", str(caught_driver.exception))
        self.assertEqual(GymnasiumDriver.frame_min_samples, 16384)

    def test_nes_frame_step_output_is_under_2kib(self) -> None:
        screen = Screen(NES, fill=40)
        bridge = self.bridge(FrameEnv(frame_box(NES), [screen, Screen(NES, fill=41)]))
        reset = bridge.call(RESET, {})
        step = bridge.call(STEP, {"action": {"index": 0}})
        for output in (reset, step):
            encoded = canonical.jcs(output)
            self.assertLess(len(encoded), 2048)
            self.assertNotIn(b'"values"', encoded)
            self.assertEqual(output["observation"]["frame"]["shape"], [240, 256, 3])
        self.assertEqual(step["observation"]["frame"]["digest"], digest_of(bytes([41]) * (240 * 256 * 3)))
        world = bridge.read("world")
        self.assertEqual(world["observation"]["frame"]["digest"], step["observation"]["frame"]["digest"])
        self.assertLess(len(canonical.jcs(world)), 2048)

    def test_a_frame_world_refuses_snapshot_and_still_renders(self) -> None:
        screen = Screen((8, 8, 3), fill=6)
        env = FrameEnv(frame_box((8, 8, 3)), [screen])
        bridge = self.bridge(env, frame_min_samples=1, checkpoint={
            "profile": "json_state_v1", "getter": "get_state", "setter": "set_state"})
        reset = bridge.call(RESET, {})
        frame = reset["observation"]["frame"]
        self.assertEqual(frame["digest"], digest_of(screen.data))
        self.assertNotIn("values", reset["observation"])
        self.assertLess(len(canonical.jcs(reset)), 2048)
        world = bridge.read("world")
        self.assertEqual(world["observation"]["frame"]["digest"], frame["digest"])
        self.assertLess(len(canonical.jcs(world["observation"])), 2048)
        with self.assertRaises(MHSError) as caught:
            bridge.snapshot()
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.NOT_BOUND")
        self.assertIn("json_state_v1 checkpoint profile", caught.exception.message)
        with self.assertRaises(MHSError) as caught:
            bridge.restore({"world": {"observation": {"values": list(screen.data)}}})
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.NOT_BOUND")
        self.assertEqual(caught.exception.message, "JSON checkpoint profile is not configured")
        screen.data = bytes([2]) * len(screen.data)
        self.assertEqual(bridge.observation_json()["frame"]["digest"], digest_of(screen.data))
        self.assertNotEqual(bridge.observation_json()["frame"]["digest"], frame["digest"])
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        rendered = bridge.call(RENDER, {"width": 8, "height": 8, "camera": "observation"},
                               publisher_context(store, "kept"))
        self.assertEqual(rendered["media_type"], "image/png")
        self.assertEqual(env.renders, 0)

    def test_a_camera_name_longer_than_64_is_a_descriptor_and_not_a_camera(self) -> None:
        key = "k" * 70
        image = Screen((4, 4), fill=1)
        bridge = self.bridge(FrameEnv(Dict({key: frame_box((4, 4))}), [{key: image}]), frame_min_samples=1)
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation[key]["frame"]["dtype"], "uint8")
        self.assertEqual(observation[key]["frame"]["shape"], [4, 4])
        self.assertEqual(observation[key]["frame"]["digest"], digest_of(image.data))
        self.assertNotIn("values", observation[key])
        encoded = canonical.jcs(observation)
        self.assertNotIn(image.data[:8], encoded)
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])

    def test_channel_first_width_beyond_png_limit_is_still_described(self) -> None:
        shape = (1, 2, 8193)
        bridge = self.bridge(FrameEnv(frame_box(shape), [grid(shape)]))
        observation = bridge.call(RESET, {})["observation"]
        self.assertEqual(observation["frame"]["shape"], list(shape))
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])

    def cameras(self, bridge: GymnasiumBridge) -> dict[str, Any]:
        entry = next(item for item in bridge.capabilities() if item["capability_id"] == RENDER)
        camera = entry["input_schema"]["properties"]["camera"]
        self.assertNotIn("enum", camera)
        return {"default": camera["default"], "schema": entry["input_schema"]}


class RenderTests(unittest.TestCase):
    def test_render_png_matches_each_channel_count(self) -> None:
        # Last-axis channels take precedence even when the first axis could also be channels.
        for shape in ((2, 3), (2, 3, 1), (2, 4, 3), (2, 3, 4), (3, 5, 1), (4, 5, 3), (3, 5, 4)):
            with self.subTest(shape=shape):
                screen = Screen(shape)
                env = FrameEnv(frame_box(shape), [screen], render_mode="rgb_array")
                driver, server, client, device = serve(env, samples=1)
                self.addCleanup(close_server, server)
                self.addCleanup(driver.close)
                reset = client.invoke(RESET, {}, device_id=device)
                self.assertEqual(reset["status"], "completed", reset)
                receipt = client.invoke(RENDER, {"width": shape[1], "height": shape[0]}, device_id=device)
                self.assertEqual(receipt["status"], "completed", receipt)
                output = receipt["output"]
                self.assertEqual(output["media_type"], "image/png")
                self.assertEqual((output["width"], output["height"]), (shape[1], shape[0]))
                blob = client.read_artifact(output["image_ref"], session_id=client.session_id)["data"]
                self.assertTrue(png_matches(blob, screen.data, shape))
                world = client.read("world", device_id=device)
                self.assertEqual(world["state"]["observation"]["frame"]["digest"], digest_of(screen.data))
                self.assertEqual(env.renders, 0)

    def test_channel_first_grayscale_and_four_plane_stack_render_from_lists(self) -> None:
        for shape, color in (((1, 128, 129), 0), ((4, 84, 84), 6)):
            with self.subTest(shape=shape):
                channels, height, width = shape
                planes = grid(shape)
                native = bytes(sample for plane in planes for row in plane for sample in row)
                interleaved = bytes(sample for rows in zip(*planes) for pixel in zip(*rows) for sample in pixel)
                driver, server, client, device = serve(FrameEnv(frame_box(shape), [planes]), samples=16384)
                self.addCleanup(close_server, server)
                self.addCleanup(driver.close)
                reset = client.invoke(RESET, {}, device_id=device)
                self.assertEqual(reset["status"], "completed", reset)
                observation = reset["output"]["observation"]
                self.assertEqual(set(observation), {"frame"})
                self.assertEqual(observation["frame"],
                                 {"shape": list(shape), "dtype": "uint8", "digest": digest_of(native)})
                receipt = client.invoke(RENDER, {"width": width, "height": height}, device_id=device)
                self.assertEqual(receipt["status"], "completed", receipt)
                output = receipt["output"]
                blob = client.read_artifact(output["image_ref"], session_id=client.session_id)["data"]
                self.assertEqual(blob[25], color)  # IHDR colour type: grayscale 0, RGBA 6
                self.assertTrue(png_matches(blob, interleaved, (height, width, channels)))

    def test_render_does_not_advance_the_world(self) -> None:
        shape = (6, 5, 3)
        screen = Screen(shape, fill=8)
        env = FrameEnv(frame_box(shape), [screen], render_mode="rgb_array")
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        client.invoke(RESET, {}, device_id=device)
        before = client.read("world", device_id=device)
        receipt = client.invoke(RENDER, {"width": 5, "height": 6}, device_id=device)
        after = client.read("world", device_id=device)
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertEqual(after["state"]["tick"], before["state"]["tick"])
        self.assertEqual(after["state_hash"], before["state_hash"])
        self.assertEqual(after["revision"], before["revision"])
        self.assertEqual(receipt["state_hash_after"], before["state_hash"])
        self.assertEqual(receipt["state_revision_after"], before["revision"])
        self.assertEqual(env.renders, 0)
        observation = client.read_artifact(receipt["output"]["image_ref"], session_id=client.session_id)["data"]
        self.assertTrue(png_matches(observation, screen.data, shape))
        # env.render() is not a camera: a renderer may advance or mutate native state.
        rendered = client.invoke(RENDER, {"width": 5, "height": 6, "camera": "render"}, device_id=device)
        self.assertEqual(rendered["status"], "failed", rendered)
        self.assertEqual(rendered["error"]["mhs_code"], "MHS.CAPABILITY.INPUT_INVALID")
        self.assertEqual(env.renders, 0)
        again = client.read("world", device_id=device)
        self.assertEqual(again["state"]["tick"], before["state"]["tick"])
        self.assertEqual(again["state_hash"], before["state_hash"])
        self.assertEqual(again["revision"], before["revision"])

    def test_wrong_size_and_format_name_the_refusal(self) -> None:
        shape = (4, 6, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)], render_mode="rgb_array")
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.addCleanup(bridge.close)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        bridge.call(RESET, {})
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 1, "height": 1}, publisher_context(store, "size"))
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.INPUT_INVALID")
        self.assertIn("must be 6 and 4", caught.exception.message)
        self.assertIn("does not resample", caught.exception.message)
        self.assertEqual(caught.exception.data["details"], {"width": 6, "height": 4})
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 6, "height": 4, "format": "jpeg"}, publisher_context(store, "format"))
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.INPUT_INVALID")
        self.assertIn("png", caught.exception.message)
        self.assertEqual(env.renders, 0)

        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        client.invoke(RESET, {}, device_id=device)
        sized = client.invoke(RENDER, {"width": 2, "height": 2}, device_id=device)
        self.assertEqual(sized["error"]["mhs_code"], "MHS.CAPABILITY.INPUT_INVALID")
        self.assertIn("must be 6 and 4", sized["error"]["message"])
        formatted = client.invoke(RENDER, {"width": 6, "height": 4, "format": "jpeg"}, device_id=device)
        self.assertEqual(formatted["error"]["mhs_code"], "MHS.CAPABILITY.INPUT_INVALID")

    def test_no_store_is_refused_before_render(self) -> None:
        shape = (4, 4, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)], render_mode="rgb_array")
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.addCleanup(bridge.close)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 1, "height": 1, "format": "jpeg"})
        self.assertEqual(code(caught.exception), "MHS.CAPABILITY.NOT_BOUND")
        self.assertEqual(caught.exception.message, "image capture needs an endpoint artifact store")
        self.assertEqual(env.renders, 0)
        self.assertIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])

        driver, server, client, device = serve(env, samples=1, store=False)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        client.invoke(RESET, {}, device_id=device)
        receipt = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(receipt["error"]["mhs_code"], "MHS.CAPABILITY.NOT_BOUND")
        self.assertEqual(receipt["error"]["message"], "image capture needs an endpoint artifact store")
        self.assertEqual(env.renders, 0)

    def test_render_before_reset_is_a_precondition_and_does_not_draw(self) -> None:
        shape = (4, 5, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)], render_mode="rgb_array")
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.addCleanup(bridge.close)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 1, "height": 1, "camera": "observation"},
                        publisher_context(store, "observation"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertIn("no observation yet", caught.exception.message)
        self.assertEqual(env.renders, 0)
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        receipt = client.invoke(RENDER, {"width": 1, "height": 1}, device_id=device)
        self.assertEqual(receipt["status"], "rejected", receipt)
        self.assertEqual(receipt["error"]["mhs_code"], "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(env.renders, 0)
        # The catalogue example names a camera this world does not serve. Before
        # the first observation that name is the same precondition, so the gate
        # records a stateful refusal rather than an input error.
        overview = client.invoke(
            RENDER, {"camera": "overview", "width": 640, "height": 480, "format": "png"}, device_id=device)
        self.assertEqual(overview["status"], "rejected", overview)
        self.assertEqual(overview["error"]["mhs_code"], "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertIn("no observation yet", overview["error"]["message"])
        self.assertEqual(env.renders, 0)

    def test_a_finished_episode_still_renders_and_the_latch_splits(self) -> None:
        shape = (4, 4, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1), Screen(shape, fill=2)], render_mode="rgb_array")
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.addCleanup(bridge.close)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        bridge.call(RESET, {})
        step = bridge.call(STEP, {"action": {"index": 0}})
        self.assertTrue(step["terminated"])
        tick, digest = bridge._tick, bridge._state_hash()
        out = bridge.call(RENDER, {"width": 4, "height": 4}, publisher_context(store, "ended"))
        self.assertEqual(out["media_type"], "image/png")
        self.assertEqual(env.renders, 0)
        self.assertEqual(bridge._tick, tick)
        self.assertEqual(bridge._state_hash(), digest)
        bridge.estop("test")
        with self.assertRaises(MHSError) as caught:
            bridge.call(STEP, {"action": {"index": 0}})
        self.assertEqual(code(caught.exception), "MHS.SAFETY.ESTOP_ENGAGED")
        self.assertEqual(env.steps, 1)
        again = bridge.call(RENDER, {"width": 4, "height": 4}, publisher_context(store, "latched"))
        self.assertEqual(again["image_ref"].split("://", 1)[0], "mhs+artifact")
        self.assertEqual(env.steps, 1)
        self.assertEqual(bridge._tick, tick)

        endpoint = FrameEnv(frame_box(shape), [Screen(shape, fill=3)], render_mode="rgb_array")
        driver, server, client, device = serve(endpoint, samples=1)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        client.invoke(RESET, {}, device_id=device)
        self.assertEqual(client.estop("test", device_id=device)["status"], "completed")
        refused = client.invoke(RENDER, {"width": 4, "height": 4}, device_id=device)
        self.assertEqual(refused["error"]["mhs_code"], "MHS.SAFETY.ESTOP_ENGAGED")
        self.assertEqual(endpoint.renders, 0)

    def test_a_malformed_current_frame_is_refused(self) -> None:
        shape = (4, 4, 3)
        env = FrameEnv(frame_box(shape), [Screen(shape, fill=1)], render_mode="rgb_array")
        bridge = GymnasiumBridge(env=env, frame_min_samples=1)
        self.addCleanup(bridge.close)
        store = LocalArtifactStore()
        self.addCleanup(store.close)
        store.bind("mhs://localhost/frames")
        bridge.call(RESET, {})
        bridge._last_observation = Screen((2, 2), fill=3)
        with self.assertRaises(MHSError) as caught:
            bridge.call(RENDER, {"width": 4, "height": 4, "camera": "observation"},
                        publisher_context(store, "malformed"))
        self.assertEqual(code(caught.exception), "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(caught.exception.message, "no frame available")
        self.assertEqual(env.renders, 0)
        self.assertEqual(getattr(caught.exception, "receipt_status", None), "rejected")

    def test_human_render_mode_does_not_bind_a_render_camera(self) -> None:
        env = FrameEnv(support.Box([-1.0], [1.0]), [[0.5]], render_mode="human")
        bridge = GymnasiumBridge(env=env, render_mode="rgb_array")
        self.addCleanup(bridge.close)
        self.assertNotIn(RENDER, [item["capability_id"] for item in bridge.capabilities()])


class ProjectionTests(unittest.TestCase):
    def test_mcp_returns_a_resource_link_and_resources_read_returns_the_png(self) -> None:
        shape = (3, 5, 3)
        screen = Screen(shape, fill=14)
        env = FrameEnv(frame_box(shape), [screen])
        driver, server, client, device = serve(env, samples=1)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        self.assertEqual(client.invoke(RESET, {}, device_id=device)["status"], "completed")
        projection = MCPProjection(client, policy=MCPPolicy(enabled=True, allow_hardware=False))
        self.addCleanup(projection.close)

        def request(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
            return projection.handle_message({"jsonrpc": "2.0", "id": canonical.ulid(), "method": method,
                                              "params": params or {}})

        opened = projection.handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                       "clientInfo": {"name": "frame-test", "version": "0"}},
        })
        self.assertIn("result", opened)
        tools = request("tools/list")["result"]["tools"]
        name = next(item["name"] for item in tools if "world_render" in item["name"])
        response = request("tools/call", {"name": name, "arguments": {"width": 5, "height": 3}})
        result = response["result"]
        receipt = result["structuredContent"]["receipt"]
        self.assertEqual(receipt["status"], "completed", receipt)
        links = [item for item in result["content"] if item["type"] == "resource_link"]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["uri"], receipt["output"]["image_ref"])
        read = request("resources/read", {"uri": links[0]["uri"]})
        blob = base64.b64decode(read["result"]["contents"][0]["blob"], validate=True)
        self.assertTrue(png_matches(blob, screen.data, shape))
        self.assertNotIn(b'"values"', canonical.jcs(receipt["output"]))

    def test_evidence_of_ten_large_steps_verifies(self) -> None:
        frames = [Screen(NES, fill=index) for index in range(11)]
        env = FrameEnv(frame_box(NES), frames)
        driver, server, client, device = serve(env)
        self.addCleanup(close_server, server)
        self.addCleanup(driver.close)
        reset = client.invoke(RESET, {}, device_id=device)
        self.assertEqual(reset["status"], "completed", reset)
        self.assertLess(len(canonical.jcs(reset["output"])), 2048)
        for index in range(10):
            receipt = client.invoke(STEP, {"action": {"index": 0}}, device_id=device)
            self.assertEqual(receipt["status"], "completed", receipt)
            encoded = canonical.jcs(receipt["output"])
            self.assertLess(len(encoded), 2048)
            frame = receipt["output"]["observation"]["frame"]
            self.assertEqual(frame["shape"], [240, 256, 3])
            self.assertEqual(frame["digest"], digest_of(frames[index + 1].data))
            self.assertNotIn("values", receipt["output"]["observation"])
        world = client.read("world", device_id=device)
        self.assertEqual(world["state"]["tick"], 10)
        self.assertEqual(world["state"]["observation"]["frame"]["digest"], digest_of(frames[10].data))
        self.assertLess(len(canonical.jcs(world)), 4096)
        evidence = client.export_evidence()
        self.assertTrue(verify_bundle(evidence).valid)
        self.assertLess(len(canonical.jcs(evidence)), 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
