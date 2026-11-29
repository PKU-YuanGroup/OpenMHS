"""A Gymnasium-shaped environment whose step builds a reference cycle with a thread-bound finalizer.

``step`` creates an object that refers to itself, so only the cyclic collector can finalize it.  ``__del__``
records the thread it runs on and, when that thread is not the one that created the object, blocks for
``BLOCK_S``.  Nothing here collects: a test, or the simulator host, forces the collection.  Standard library
only, and it imports nothing of ``mhs``: the host loads this directory as a private package.
"""

import threading
import time

BLOCK_S = 1.0
RECORD = []
_LOCK = threading.Lock()


class Box(object):
    def __init__(self):
        self.low = [-1.0]
        self.high = [1.0]
        self.shape = (1,)
        self.dtype = "float64"


class Bound(object):
    """A cycle.  Refcounting does not finalize it; ``gc.collect`` does."""

    def __init__(self):
        self.owner = threading.get_ident()
        self.cycle = [self]

    def __del__(self):
        ident = threading.get_ident()
        same = ident == self.owner
        with _LOCK:
            RECORD.append(["same" if same else "blocked", ident, self.owner])
        # Do not store self: resurrecting the object would make the collection non-deterministic.
        if not same:
            time.sleep(BLOCK_S)


class CycleEnv(object):
    """``hold`` keeps the cycle reachable so a later, explicit collection on another thread can find it."""

    def __init__(self, hold=False):
        self.hold = bool(hold)
        self._held = None
        self.n = 0
        self.action_space = Box()
        self.observation_space = Box()

    def reset(self, seed=None, options=None):
        self.n = 0
        return [0.0], {}

    def step(self, action):
        bound = Bound()
        if self.hold:
            self._held = bound
        self.n += 1
        # Snapshot before this object can be collected.  The next step sees the finalizer's record.
        with _LOCK:
            previous = [list(item) for item in RECORD]
        info = {"created_on": bound.owner, "previous": previous}
        return [float(self.n)], 0.0, False, False, info

    def release(self):
        self._held = None

    def close(self):
        self._held = None


def make(hold=False, **_options):
    return CycleEnv(hold=hold)


def _log(path, kind, owner):
    """One finalizer record.  A cycle and a held object both write here; the parent reads the file."""
    ident = threading.get_ident()
    line = '{"kind":"%s","same":%s,"owner":%d,"finalizer":%d,"name":"%s"}\n' % (
        kind, "true" if ident == owner else "false", owner, ident, threading.current_thread().name)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()


class _Logged(object):
    """Finalizer record only.  No sleep: the assertion is the thread identity, and a mismatch must stay fast."""

    def __init__(self, path, kind):
        self.path = path
        self.kind = kind
        self.owner = threading.get_ident()

    def __del__(self):
        path, kind, owner = self.path, self.kind, self.owner
        _log(path, kind, owner)


class _Cycle(_Logged):
    """A factory cycle.  Refcounting leaves it; the collection after construction finalizes it."""

    def __init__(self, path):
        _Logged.__init__(self, path, "cycle")
        self.cycle = [self]


class AffineEnv(object):
    """Factory-created cycle (unreachable after construction) and object held until the host drops the environment."""

    def __init__(self, log):
        self.action_space = Box()
        self.observation_space = Box()
        _Cycle(log)                 # unreachable once this frame returns; only gc.collect finalizes it
        self._held = _Logged(log, "held")

    def reset(self, seed=None, options=None):
        return [0.0], {}

    def step(self, action):
        return [0.0], 0.0, False, False, {}

    def close(self):
        return None


def make_affine(log, **_options):
    return AffineEnv(log)


class ReenableEnv(object):
    """``step`` turns automatic collection back on.  The host must disable it again and count that."""

    def __init__(self):
        self.action_space = Box()
        self.observation_space = Box()

    def reset(self, seed=None, options=None):
        return [0.0], {}

    def step(self, action):
        import gc
        gc.enable()
        return [0.0], 0.0, False, False, {}

    def close(self):
        return None


def make_reenable(**_options):
    return ReenableEnv()
