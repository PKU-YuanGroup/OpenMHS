"""Sim backend: the registered REALRobot environment, with large camera arrays served as frames.

``gym.make('REALRobot2020-R1J3-v0')`` is the call the Gymnasium bridge makes when
this package lists no sim factory (``real_robots/__init__.py:16-28``). Reset and
``step_joints`` then return a depth image and, with ``additional_obs``, a
segmentation mask (``env.py:286-310``). ``EyeCamera.renderTarget`` fills those
from ``pybullet.getCameraImage`` (``env.py:553-567``). The depth box is a float
image and the mask boxes are int32 (``robot.py:88-95``), so the bridge publishes
every sample inline. A uint8 image box of at least 16384 elements is published
as a frame descriptor instead.

This module leaves the action untouched and re-publishes those arrays as uint8
frames of their little-endian sample bytes: float32 for depth, int32 for
``mask`` and ``goal_mask``. The bridge then stores a frame descriptor in the
observation and ``cap.world.render.v1`` can read the same bytes as a lossless
PNG. A value that does not fit that sample type raises, so the step fails
instead of rounding the sample or dropping it.

Nothing here imports gym, pybullet or ``real_robots`` until ``open_sim`` runs.
The fake gate never calls it.
"""

from collections.abc import Mapping

# The id registered for additional_obs=True, objects=3, action_type='joints'
# (real_robots/__init__.py:16-28). Same string as RealRobot.env_id.
_ENV_ID = "REALRobot2020-R1J3-v0"
_ENV_KWARGS = {"additional_obs": True, "objects": 3, "action_type": "joints"}


def open_sim(**_options):
    """Open the pinned REALRobot env and publish its camera arrays as uint8 frames."""
    import gym
    import real_robots  # noqa: F401  registration and the one-time URDF copy (__init__.py:11-28, 48-67)

    env = gym.make(_ENV_ID, **_ENV_KWARGS)
    return FrameObservationEnv(env)


def pack_float32_image(value, height, width):
    """Little-endian float32 bytes of a ``height`` by ``width`` image, as uint8 ``(height, width, 4)``.

    A float32 image is copied. A wider float is accepted only when every sample
    equals its float32 value, which holds for a float32 camera buffer read back
    through a Python float. Any other value raises ``ValueError``.
    """
    import numpy as np

    samples = _numeric_image(value, height, width, np.floating)
    packed = _exact(samples, np.dtype("<f4"))
    return _byte_frame(packed, height, width)


def pack_int32_image(value, height, width):
    """Little-endian int32 bytes of a ``height`` by ``width`` image, as uint8 ``(height, width, 4)``.

    Samples outside int32 raise ``ValueError``. The conversion does not clip
    a segmentation id into 0..255: the int32 bits are stored whole.
    """
    import numpy as np

    samples = _numeric_image(value, height, width, np.integer)
    info = np.iinfo(np.int32)
    lowest = int(samples.min())
    highest = int(samples.max())
    if lowest < int(info.min) or highest > int(info.max):
        raise ValueError(
            f"mask sample {lowest}..{highest} does not fit in int32"
        )
    packed = np.ascontiguousarray(samples, dtype=np.dtype("<i4"))
    return _byte_frame(packed, height, width)


def as_uint8_image(value, shape):
    """A C-order uint8 array of ``shape`` when every sample is an integer in 0..255.

    ``retina`` and ``goal`` are already declared as that box (``robot.py:86-91``).
    A value outside the box raises ``ValueError``.
    """
    import numpy as np

    array = np.asarray(value)
    expected = tuple(int(axis) for axis in shape)
    if array.shape != expected:
        if array.size != int(np.prod(expected)):
            raise ValueError(f"image has shape {array.shape}, not {expected}")
        array = np.reshape(array, expected)
    if array.dtype == np.uint8:
        return np.ascontiguousarray(array).copy()
    if not np.issubdtype(array.dtype, np.number):
        raise ValueError(f"image dtype {array.dtype} is not numeric")
    if array.size:
        low = array.min()
        high = array.max()
        if low < 0 or high > 255:
            raise ValueError(f"image samples {low}..{high} are outside 0..255")
    if np.issubdtype(array.dtype, np.floating) and not np.array_equal(array, np.trunc(array)):
        raise ValueError("image samples are not whole numbers in 0..255")
    return np.ascontiguousarray(array, dtype=np.uint8).copy()


class FrameObservationEnv:
    """The real env, with depth and mask arrays replaced by uint8 byte frames.

    ``action_space`` is the environment's own space. ``reset`` and ``step``
    forward to it and rewrite only the returned observation.
    """

    def __init__(self, env):
        import numpy as np

        self._env = env
        self.action_space = env.action_space
        space = env.observation_space
        spaces = getattr(space, "spaces", None)
        if not isinstance(spaces, Mapping) or "depth" not in spaces:
            raise ValueError("REALRobot observation_space has no depth image")
        depth_shape = tuple(int(axis) for axis in spaces["depth"].shape)
        if len(depth_shape) != 2:
            raise ValueError(f"depth space shape {depth_shape} is not height by width")
        self._height, self._width = depth_shape
        retina = spaces.get("retina")
        self._rgb_shape = tuple(int(axis) for axis in retina.shape) if retina is not None else None
        self.observation_space = _frame_space(space, self._height, self._width, np)

    def reset(self, seed=None, options=None):
        env = self._env
        kwargs = {}
        if seed is not None:
            kwargs["seed"] = int(seed)
        if options:
            kwargs["options"] = dict(options)
        try:
            result = env.reset(**kwargs) if kwargs else env.reset()
        except TypeError:
            # REALRobotEnv.reset takes no seed (env.py:206). The bridge uses the
            # same fallback: legacy env.seed, then reset().
            if seed is not None and callable(getattr(env, "seed", None)):
                env.seed(int(seed))
            result = env.reset()
        return self._map_reset(result)

    def step(self, action):
        result = self._env.step(action)
        observation, *rest = result
        return (self._publish(observation), *rest)

    def __getattr__(self, name):
        return getattr(self._env, name)

    def _map_reset(self, result):
        if isinstance(result, tuple) and result:
            observation, *rest = result
            return (self._publish(observation), *rest)
        return self._publish(result)

    def _publish(self, observation):
        if not isinstance(observation, Mapping):
            return observation
        out = dict(observation)
        height, width = self._height, self._width
        if out.get("depth") is not None:
            out["depth"] = pack_float32_image(out["depth"], height, width)
        for key in ("mask", "goal_mask"):
            if out.get(key) is not None:
                out[key] = pack_int32_image(out[key], height, width)
        if self._rgb_shape is not None:
            for key in ("retina", "goal"):
                if out.get(key) is not None:
                    out[key] = as_uint8_image(out[key], self._rgb_shape)
        return out


def _frame_space(space, height, width, numpy):
    """A copy of ``space`` whose depth and mask boxes are uint8 byte frames."""
    import gym

    byte = (height, width, 4)
    spaces = dict(space.spaces)
    for key in ("depth", "mask", "goal_mask"):
        if key in spaces:
            spaces[key] = gym.spaces.Box(low=0, high=255, shape=byte, dtype=numpy.uint8)
    return gym.spaces.Dict(spaces)


def _numeric_image(value, height, width, dtype_kind):
    import numpy as np

    array = np.asarray(value)
    if not np.issubdtype(array.dtype, dtype_kind):
        raise ValueError(f"camera array dtype {array.dtype} is not {dtype_kind.__name__}")
    expected = int(height) * int(width)
    if array.size != expected:
        raise ValueError(f"camera array has {array.size} elements, not {height}x{width}")
    return np.reshape(array, (int(height), int(width)))


def _exact(samples, dtype):
    """``samples`` stored as ``dtype`` when that cast keeps every value."""
    import numpy as np

    original = np.ascontiguousarray(samples)
    packed = np.ascontiguousarray(original, dtype=dtype)
    back = packed.astype(original.dtype, copy=False)
    if not np.array_equal(back, original, equal_nan=True):
        raise ValueError(
            f"camera array dtype {original.dtype} is not an exact {dtype} image"
        )
    return packed


def _byte_frame(samples, height, width):
    """uint8 ``(height, width, 4)`` view of a contiguous 4-byte sample image, copied."""
    import numpy as np

    raw = np.ascontiguousarray(samples).view(np.uint8).reshape(int(height), int(width), 4)
    return np.ascontiguousarray(raw, dtype=np.uint8).copy()
