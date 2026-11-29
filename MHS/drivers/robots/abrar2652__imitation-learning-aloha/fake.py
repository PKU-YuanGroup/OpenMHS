"""Fake backend of the Gym Aloha driver: a pure Python stand-in for the insertion environment.

Why a fake: the acceptance gate runs without gymnasium, dm_control or MuJoCo (the upstream pyproject.toml declares all
three), and package code never imports the clone.  This module mirrors the public surface of
``gym_aloha.env:AlohaEnv`` (the class the driver names as ``native``) and of the registration
``gym_aloha/AlohaInsertion-v0``: ``reset(seed, options)``, ``step(action)``, ``render()`` and ``close()``, a 14-element
``Box`` action space and a ``Dict`` observation space with one ``top`` image.  Every public method exists on
``AlohaEnv`` (gate G7); the two space classes duck-type ``gymnasium.spaces.Box`` and ``Dict`` (the bridge reads
``low``, ``high``, ``shape``, ``dtype`` and ``spaces``).

What this is not: MuJoCo, dm_control or the upstream environment.  The model is kinematic: the action drives a score
and a placeholder image, not the ViperX physics.  The observation matches the 480 x 640 x 3 uint8 top camera
(env.py:56-66).  One pixel carries the stand-in colour; the bridge serves the frame as a descriptor.  The
differences are listed in the fidelity ``gaps`` of ``driver.py``.

Nothing here talks to a device.
"""

import numpy
import random

# gym-aloha/gym_aloha/gym_aloha/__init__.py:3-10: the registered environment's step limit and action count.
# The insertion task is bimanual (env.py:126-132) and ACTIONS has 14 entries (constants.py:30-48).
ACTION_COUNT = 14
MAX_EPISODE_STEPS = 300
# placeholder: the success rule and the score target are test data, not facts.
SCORE_TARGET = 4
SUCCESS_ACTION_THRESHOLD = 0.5


class Box:
    """Duck-typed ``gymnasium.spaces.Box``: the bridge reads ``low``, ``high``, ``shape`` and ``dtype``."""

    def __init__(self, low, high, shape=None, dtype="float32"):
        if shape is None:
            if isinstance(low, (list, tuple)):
                shape = (len(low),)
            elif isinstance(high, (list, tuple)):
                shape = (len(high),)
            else:
                shape = ()
        self.shape = tuple(int(item) for item in shape)
        count = 1
        for item in self.shape:
            count *= item
        self.low = list(low) if isinstance(low, (list, tuple)) else [low] * count
        self.high = list(high) if isinstance(high, (list, tuple)) else [high] * count
        self.dtype = dtype


class Dict:
    """Duck-typed ``gymnasium.spaces.Dict``: the bridge reads ``spaces`` as a mapping of names to spaces."""

    def __init__(self, spaces):
        self.spaces = dict(spaces)


class _Frame:
    """Compact uint8 image.  ``tolist`` is the nested ints the bridge encoder publishes."""

    def __init__(self, shape):
        self.shape = tuple(int(item) for item in shape)
        self.dtype = "uint8"
        count = 1
        for item in self.shape:
            count *= item
        self._data = numpy.zeros(count, dtype=numpy.uint8)

    def array(self):
        """C-order uint8 view. The bridge reads this array; ``tolist`` matches its bytes."""
        return self._data.reshape(self.shape)

    def tobytes(self, order="C"):
        if order != "C":
            raise ValueError("only C order is available")
        return self._data.tobytes()

    def tolist(self):
        """Nested ints in C order, the list the bridge encoder publishes for this box."""
        return self.array().tolist()

    def put(self, row, column, pixel):
        channels = self.shape[2]
        offset = (row * self.shape[1] + column) * channels
        self._data[offset:offset + channels] = [int(item) % 256 for item in pixel]


def _make_image(seed, tick, action, shape):
    """A deterministic placeholder pixel in a frame of the upstream shape."""
    rng = random.Random(0 if seed is None else seed)
    base = rng.randrange(256)
    lift = 0 if not action else int(round((sum(action) / len(action) + 1.0) * 40.0))
    frame = _Frame(shape)
    level = (base + tick * 3 + lift) % 256                              # placeholder
    frame.put(0, 0, (level, level, level))
    return frame.array()


class FakeAlohaEnv:
    """The insertion environment of ``gym_aloha/AlohaInsertion-v0`` without MuJoCo or gymnasium."""

    def __init__(
        self,
        task="insertion",
        obs_type="pixels",
        render_mode="rgb_array",
        observation_width=640,
        observation_height=480,
        visualization_width=640,
        visualization_height=480,
    ):
        self.task = task
        self.obs_type = obs_type
        self.render_mode = render_mode
        self.observation_width = observation_width
        self.observation_height = observation_height
        self.visualization_width = visualization_width
        self.visualization_height = visualization_height
        self.action_space = Box([-1.0] * ACTION_COUNT, [1.0] * ACTION_COUNT, dtype="float32")
        self.observation_space = Dict(
            {"top": Box(0, 255, shape=(observation_height, observation_width, 3), dtype="uint8")}
        )
        self._seed = None
        self._elapsed = 0
        self._score = 0
        self._image = _make_image(None, 0, None, self.observation_space.spaces["top"].shape)
        self._closed = False

    def reset(self, seed=None, options=None):
        self._seed = seed
        self._elapsed = 0
        self._score = 0
        self._image = _make_image(seed, 0, None, self._image.shape)
        return {"top": self._image}, {"is_success": False}

    def step(self, action):
        if not isinstance(action, (list, tuple)) or len(action) != ACTION_COUNT:
            raise ValueError(f"the action must have {ACTION_COUNT} values")
        values = [float(item) for item in action]
        if any(item < -1.0 or item > 1.0 for item in values):
            raise ValueError("the action is outside the Box(-1, 1) action space")
        self._elapsed += 1
        # placeholder: the fake's success rule, not the upstream insertion contact test (sim.py:177-222).
        if values[0] > SUCCESS_ACTION_THRESHOLD and values[6] > SUCCESS_ACTION_THRESHOLD:
            self._score += 1
        else:
            self._score = 0
        reward = float(self._score)
        terminated = reward == float(SCORE_TARGET)  # env.py:240: terminated is reward == 4
        truncated = self._elapsed >= MAX_EPISODE_STEPS
        self._image = _make_image(self._seed, self._elapsed, values, self._image.shape)
        info = {"is_success": terminated}
        return {"top": self._image}, reward, terminated, truncated, info

    def render(self):
        return self._image

    def close(self):
        self._closed = True
