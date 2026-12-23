"""A synthetic environment that the isolated simulator host imports in its child process (tests only).

It imports nothing of ``mhs`` or ``tests``: the host loads this directory as a private
package.  ``make(**options)`` builds a world that advances only inside a step; ``conn.pause()`` stops it and
``conn.properties()`` reads it back.  The options are switches for the test cases (construction failures, exits,
delays, a stop that does not take effect, a step that unpauses at its end, loud output, an event log).
"""

import importlib.util
import os
import socket
import sys
import time


class _Cycle:
    """A cyclic object whose ``__del__`` runs only when a collector finds it, and records that thread."""

    def __init__(self, path, label):
        self.cycle = self
        self.path = path
        self.label = label

    def __del__(self):
        try:
            import threading
            with open(self.path, "a") as handle:
                handle.write("finalizer %s %s\n" % (self.label, threading.current_thread().name))
        except Exception:
            pass


class Box:
    def __init__(self, low, high):
        self.low, self.high, self.shape, self.dtype = list(low), list(high), (len(low),), "float64"


class Properties:
    def __init__(self, paused):
        self.paused = paused
        self.success = True


class Conn:
    def __init__(self, env):
        self.env = env
        self.paused = False
        self.pauses = 0

    def pause(self):
        self.env.log("pause")
        self.pauses += 1
        if self.env.options.get("stop_error"):
            raise RuntimeError("the pause service failed")
        if self.env.options.get("stop_exit"):
            raise SystemExit(7)
        if self.env.options.get("stop_hang"):
            time.sleep(float(self.env.options["stop_hang"]))
        if not self.env.options.get("ignore_stop"):
            self.paused = True

    def properties(self):
        self.env.log("readback")
        return Properties(self.paused)

    def dictionary(self):
        return {"paused": self.paused, "nested": {"paused": self.paused}}

    def vector(self):
        return {"paused": [self.paused]}


class _FrozenError(Exception):
    """An exception that refers to the environment and refuses to be altered (like a frozen dataclass error)."""

    def __init__(self, env):
        Exception.__init__(self, "the simulator refused")
        object.__setattr__(self, "env", env)

    def __setattr__(self, name, value):
        raise TypeError("cannot assign to field %r" % name)


class _Held:
    """A cyclic object whose finalizer waits for ``<hold>/finalizer-release`` and then moves the world."""

    def __init__(self, env, hold, cyclic=True):
        self.cycle = self if cyclic else None      # without the cycle it dies with its last reference
        self.env = env
        self.hold = hold

    def __del__(self):
        try:
            with open(os.path.join(self.hold, "finalizer-entered"), "w") as handle:
                handle.write("in\n")
            release = os.path.join(self.hold, "finalizer-release")
            deadline = time.time() + 300.0      # a watchdog only: the test releases it
            while not os.path.exists(release) and time.time() < deadline:
                time.sleep(0.01)
            self.env.position[1] += 1.0       # a finalizer that changes the world after the step returned
        except Exception:
            pass


class Env:
    def __init__(self, **options):
        self.options = options
        self.conn = Conn(self)
        if options.get("own_cycle") and options.get("log"):
            # A resource the environment owns through a reference cycle: only a collector that runs after the
            # environment itself is unreachable can finalize it.
            self.owned = _Cycle(options["log"], "owned")
            self.owned.owner = self
        self._collect_armed = None
        if options.get("collect") == "raise_once":
            # The collection that ends the first step fails once (a collector cannot be made to fail otherwise).
            import gc
            real, armed = gc.collect, [False]

            def collect(*args, **kwargs):
                if armed[0]:
                    armed[0] = False
                    raise RuntimeError("the collector failed")
                return real(*args, **kwargs)

            gc.collect = collect
            self._collect_armed = armed
        self.position = [0.0, 0.0]
        self.steps = 0
        self.action_space = Box([-1.0, -1.0], [1.0, 1.0])
        self.observation_space = Box([float("-inf")] * 3, [float("inf")] * 3)
        construct = options.get("construct")
        if construct == "raise":
            raise ValueError("the simulator could not be launched")
        if construct == "frozen":
            if options.get("log"):
                _Cycle(options["log"], "frozen-construct")   # garbage the collection after the failure must find
            raise _FrozenError(self)
        if construct == "exit":
            raise SystemExit(3)
        if construct == "hang":
            time.sleep(60)
        if construct == "network":
            socket.create_connection(("192.0.2.1", 80), timeout=0.5)
        if construct == "signal":
            import signal
            signal.signal(signal.SIGUSR1, lambda _signum, _frame: None)
            self.log("signal-registered")
        self._note_thread("construct")
        self.log("constructed")

    def _note_thread(self, label):
        if not self.options.get("record_threads"):
            return
        import gc
        import threading
        self.log("%s %s" % (label, threading.current_thread().name))
        self.log("gc %s" % ("on" if gc.isenabled() else "off"))
        path = self.options.get("log")
        if path:
            _Cycle(path, label)

    def log(self, event):
        path = self.options.get("log")
        if path:
            with open(path, "a") as handle:
                handle.write(event + "\n")

    def observation(self):
        return [self.position[0], self.position[1], float(self.steps)]

    def reset(self, seed=None, options=None):
        self.log("reset")
        self.position = [0.0, 0.0]
        info = {"seed": seed, "options": options,
                "mhs_modules": sorted(name for name in sys.modules if name == "mhs" or name.startswith("mhs.")),
                "sdk_bridge_dir_importable": importlib.util.find_spec("gym_async") is not None}
        return self.observation(), info

    def step(self, action):
        self.log("step")
        self._note_thread("step")
        what = self.options.get("step")
        self.conn.paused = False          # the world runs while a step runs
        hold = self.options.get("hold")
        if hold:
            # The step blocks until the test writes hold/release. The test waits on the host's ping, not on a sleep.
            with open(os.path.join(hold, "entered"), "w") as handle:
                handle.write("in\n")
            release = os.path.join(hold, "release")
            while not os.path.exists(release):
                time.sleep(0.01)
        if self.options.get("loud"):
            sys.stdout.write("x" * 200000 + "\n")
            sys.stderr.write("y" * 200000 + "\n")
            os.write(1, b"raw stdout line\n")
        delay = float(self.options.get("step_delay") or 0.0)
        if delay:
            time.sleep(delay)
        if what == "raise":
            raise ValueError("the step failed")
        if what == "frozen":
            if self.options.get("log"):
                _Cycle(self.options["log"], "frozen-step")
            raise _FrozenError(self)
        if what == "exit":
            raise SystemExit(4)
        if what == "die":
            os._exit(9)
        self.position = [p + 0.1 * float(a) for p, a in zip(self.position, action)]
        self.steps += 1
        if self.options.get("unpause_at_end"):
            self.conn.paused = False      # resumes the world as it ends, after any stop it did not see
        else:
            self.conn.paused = True       # like a pause-after-step environment
        observation = self.observation()
        if self.options.get("finalizer_hold"):
            _Held(self, self.options["finalizer_hold"])     # unreachable at once; the next collection finds it
        if what == "bad_result":
            observation = object()
        info = {"steps": self.steps, "object": object()}
        if self.options.get("info_hold"):
            # Owned by the returned info: it dies when the host drops the step's native result.
            info["held"] = _Held(self, self.options["info_hold"], cyclic=False)
        if self._collect_armed is not None and self.steps == 1:
            self._collect_armed[0] = True
        return observation, -abs(self.position[0]), False, False, info

    def close(self):
        self.log("close")
        self._note_thread("close")
        if self.options.get("close") == "hang":
            time.sleep(60)
        if self.options.get("close") == "exit":
            raise SystemExit(0)
        if self.options.get("close") == "attribute":
            self.renderer_missing.close()      # AttributeError: on Python 3.10+ its ``obj`` is this environment


class Wrapper:
    """A Gymnasium-style wrapper: the host resolves the stop and read-back paths on ``unwrapped``."""

    def __init__(self, env):
        self.env = env
        self.action_space = env.action_space
        self.observation_space = env.observation_space
        self.unwrapped = env

    def reset(self, **kwargs):
        return self.env.reset(**kwargs)

    def step(self, action):
        return self.env.step(action)

    def close(self):
        return self.env.close()


def make(**options):
    return Env(**options)


def make_wrapped(**options):
    return Wrapper(Env(**options))


class RequiredResetWorld(Env):
    def __init__(self):
        super().__init__()
        self.reset_count = 0

    def reset(self, shape_keys, hand_orientation, seed=None, options=None):
        if shape_keys != ["cube"] or hand_orientation != {"yaw": 0.5}:
            raise ValueError("the declared reset arguments did not reach the environment")
        shape_keys.clear()  # Mutating a reset argument must leave the next reset's defaults intact.
        self.reset_count += 1
        self.position = [float(-1 if seed is None else seed), float(self.reset_count)]
        return self.observation(), {}

    def step(self, action):
        observation, reward, _, truncated, info = super().step(action)
        return observation, reward, True, truncated, info


class ArrayBox:
    def __init__(self, low, high):
        self.low, self.high = low, high
        self.shape, self.dtype = low.shape, low.dtype


class Dict:
    def __init__(self, spaces):
        self.spaces = spaces


class Discrete:
    n = 2


class CameraWorld:
    """One RGB camera with the same pixels in either native layout."""

    def __init__(self, channel_first=False):
        import numpy as np

        image = np.arange(480 * 640 * 3, dtype="uint32").astype("uint8").reshape(480, 640, 3)
        self.image = image.transpose(2, 0, 1) if channel_first else image
        self.observation_space = ArrayBox(np.zeros_like(self.image), np.full_like(self.image, 255))
        self.action_space = Discrete()

    def reset(self, seed=None, options=None):
        return self.image, {}

    def step(self, action):
        return self.image, 0.0, False, False, {}


class RCSCameraWorld:
    """Three full-size cameras under the RCS observation keys."""

    def __init__(self):
        import numpy as np

        shape = (720, 1280, 3)
        camera = ArrayBox(np.zeros(shape, "uint8"), np.full(shape, 255, "uint8"))
        state = ArrayBox(np.full(2, -1, "float32"), np.ones(2, "float32"))
        names = ("bird_eye", "left_wrist", "right_wrist")
        spaces = {name: Dict({"rgb": Dict({"data": camera})}) for name in names}
        frames = {name: {"rgb": {"data": np.full(shape, fill, "uint8")}}
                  for name, fill in zip(names, (17, 41, 85))}
        self.observation_space = Dict({"frames": Dict(spaces), "state": state})
        self.action_space = Discrete()
        self.observation = {"frames": frames, "state": np.array([0.25, -0.5], "float32")}

    def reset(self, seed=None, options=None):
        return self.observation, {}

    def step(self, action):
        return self.observation, 0.0, False, False, {}


class Text:
    def __init__(self, max_length, *, min_length, charset):
        self.min_length = min_length
        self.max_length = max_length
        self.character_set = frozenset(charset)


class TextWorld:
    def __init__(self, min_length=1, max_length=2, charset="aé🧪", native_spaces=False):
        text = Text
        if native_spaces:
            from gymnasium.spaces import Text as GymText

            text = GymText
        self.action_space = self.observation_space = text(max_length, min_length=min_length, charset=charset)
        self.conn = Conn(self)

    def reset(self, seed=None, options=None):
        return "a" * self.action_space.min_length, {}

    def step(self, action):
        assert type(action) is str, action
        return action, 0.0, False, False, {}

    def close(self):
        pass


class SurrogateTextActionWorld(TextWorld):
    def __init__(self):
        super().__init__(charset="a\ud800")
        self.observation_space = Box([-1.0], [1.0])

    def reset(self, seed=None, options=None):
        return [0.0], {}

    def step(self, action):
        if any(char not in self.action_space.character_set for char in action):
            raise ValueError("character outside the native action space")
        return [1.0], 0.0, False, False, {}


class PromptCameraWorld:
    def __init__(self, native_spaces=False):
        import numpy as np

        self.np = np
        self.conn = Conn(self)
        self.options = {}
        shape = (64, 80, 3)
        if native_spaces:
            from gymnasium import spaces

            text, dictionary = spaces.Text, spaces.Dict
            camera = spaces.Box(0, 255, shape=shape, dtype=np.uint8)
            self.action_space = spaces.Discrete(2)
        else:
            text, dictionary = Text, Dict
            camera = ArrayBox(np.zeros(shape, "uint8"), np.full(shape, 255, "uint8"))
            self.action_space = Discrete()
        self.observation_space = dictionary({
            "camera": camera,
            "prompt": text(15, min_length=0, charset="go stép-]"),
        })
        self.shape = shape

    def observation(self, prompt, pixel):
        return {"prompt": prompt, "camera": self.np.full(self.shape, pixel, "uint8")}

    def reset(self, seed=None, options=None):
        return self.observation("go", 23), {}

    def step(self, action):
        return self.observation("stép", 24), 1.0, False, False, {}

    def log(self, event):
        pass

    def close(self):
        pass


class ResetSpaceWorld:
    def __init__(self, log, space=None, unsupported=False, legacy=False):
        import numpy as np

        self.np = np
        self.options = {"log": log}
        self.conn = Conn(self)
        self.action_space = Discrete()
        self.resets = 0
        self.unsupported = unsupported
        self.legacy = legacy
        if space == "none":
            self.observation_space = None
        elif space == "present":
            self.observation_space = Box([-1.0], [1.0])

    log = Env.log

    def reset(self, camera, **kwargs):
        self.log("reset %r %r" % (camera, kwargs))
        self.resets += 1
        obs = {"vector": self.np.zeros(3, "float32"), "image": self.np.full((64, 80, 3), camera, "uint8"),
               "count": self.resets,
               "arrays": (self.np.zeros(1, "bool"), self.np.zeros(1, "int16"), self.np.zeros(1, ">u8")),
               "more": [self.np.zeros(1, "float64")]}
        if self.unsupported:
            obs["extra"] = {"bad": object()}
        if self.legacy == "arrays":
            return obs["vector"], obs["image"]
        if self.legacy == "ambiguous":
            # A pair whose second item is neither an array nor an info mapping.
            return obs["vector"], object()
        return obs if self.legacy else (obs, {})


class _ReservedKey(str):
    __hash__ = str.__hash__

    def __eq__(self, other):
        return False


class ArrayWorld:
    """Seeded observations from real NumPy arrays, also usable in process for comparisons."""

    camera_shape = (720, 1280, 3)
    depth_shape = (480, 640)

    def __init__(self, three_cameras=False, invalid=None, large_action=False, flat_bounds=False):
        import numpy as np

        self.np = np
        self.conn = Conn(self)
        self.options = {}
        self.invalid = invalid
        self.sample = 0
        self.cameras = ("front", "left", "right") if three_cameras else ("front",)
        self.action_space = (ArrayBox(np.full(4096, -1, "float32"), np.ones(4096, "float32"))
                             if large_action else Discrete())
        if flat_bounds:
            self.action_space = ArrayBox(np.zeros(8192, "float32"), np.ones(8192, "float32"))
            self.action_space.shape = (64, 128)
        camera = ArrayBox(np.zeros(self.camera_shape, "uint8"), np.full(self.camera_shape, 255, "uint8"))
        depth = ArrayBox(np.zeros(self.depth_shape, "float32"), np.full(self.depth_shape, 255, "float32"))
        spaces = {key: camera for key in self.cameras}
        spaces["depth"] = depth
        if not three_cameras:
            lows = np.arange(100000, dtype="float32") / -4
            spaces["nonuniform"] = ArrayBox(lows, 1 - lows)
            spaces["flags"] = ArrayBox(np.zeros((64, 64), "bool"), np.ones((64, 64), "bool"))
            spaces["index"] = ArrayBox(np.zeros(5000, ">i8"), np.full(5000, 10000, ">i8"))
            spaces["small"] = ArrayBox(np.zeros(3, "float32"), np.ones(3, "float32"))
        self.observation_space = Dict(spaces)

    def log(self, event):
        pass

    def observation(self, invalid=None):
        np = self.np
        if invalid == "object":
            return {"front": np.zeros(4096, "uint8"), "bad": np.full(4096, object(), dtype=object)}, {}
        if invalid == "reserved":
            return {"front": np.zeros(4096, "uint8")}, {"nested": {"__mhs_ndarray__": {}}}
        if invalid == "reserved_subclass":
            return {"front": np.zeros(4096, "uint8"), _ReservedKey("__mhs_ndarray__"): {}}, {}
        if invalid == "budget":
            return np.zeros(33 * 1024 * 1024, "uint8"), {"other": np.zeros(32 * 1024 * 1024, "uint8")}
        if invalid == "at_budget":
            return np.zeros(64 * 1024 * 1024, "uint8"), {}
        if invalid == "masked":
            values = np.ma.array(np.ones(4096, "uint8"), mask=False, fill_value=77)
            values.mask[1] = True
            return values, {}
        values = {}
        for offset, key in enumerate(self.cameras):
            image = np.full(self.camera_shape, self.sample + offset, "uint8")
            image[:, :100] = offset
            values[key] = image[:, ::-1]
        values["depth"] = np.full(self.depth_shape, self.sample / 4, "float32")
        if len(self.cameras) == 1:
            values["flags"] = (np.arange(4096).reshape(64, 64) % (self.sample + 2) == 0).T
            values["index"] = np.arange(self.sample, self.sample + 5000, dtype=">i8")
            values["small"] = np.array([0.25, 0.5, 0.75], "float32")
        if invalid == "wrong_shape":
            values["front"] = np.zeros((64, 64), "uint8")
        return values, {}

    def reset(self, seed=None, options=None):
        self.sample = seed or 0
        return self.observation((options or {}).get("invalid"))

    def step(self, action):
        if isinstance(self.action_space, ArrayBox):
            assert type(action) is self.np.ndarray and action.shape == (4096,)
        self.sample += 1
        values, info = self.observation(self.invalid)
        if self.invalid == "terminated":
            return values, 1.0, self.np.zeros(4096, "bool"), False, info
        return values, 0.0, False, False, info

    def render(self):
        raise AssertionError("render must use the held observation")

    def close(self):
        pass
