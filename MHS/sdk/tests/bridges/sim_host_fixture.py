"""A synthetic environment that the isolated simulator host imports in its child process (tests only).

Standard library only, and it imports nothing of ``mhs`` or ``tests``: the host loads this directory as a private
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
