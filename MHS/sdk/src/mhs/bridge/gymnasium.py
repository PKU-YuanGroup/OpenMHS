"""Gymnasium bridge family (MHS-000 section 9.3), aligned with the ``cap.world.*`` classes.

Lazily imports ``gymnasium`` (falling back to the legacy ``gym`` package) and
serves an environment through:

* ``cap.world.step.v1``  -- input ``{ticks, action}``; steps ``ticks`` times
  (stopping at a terminal state unless ``autoreset=True``) and returns
  ``{observation, reward, terminated, truncated, tick, state_hash}``;
* ``cap.world.reset.v1`` -- ``{seed?, options?}`` -> ``{observation, seed}``;
* ``cap.world.seed.v1``  -- ``{seed}`` -> ``{seed, accepted}`` (used by the next reset).

Actions and observations are JSON objects derived from the spaces (SIM-03):
``Discrete(n)`` is ``{"index": i}``, ``Box`` is ``{"values": [..]}`` with the
space's ``low``/``high`` as per-element limits, ``Dict`` maps to named fields
(a ``Discrete`` field is an integer, a ``Box`` field a number array, a
nested ``Dict`` an object bounded member by member, a ``Tuple`` field an
array of its items), ``MultiDiscrete``/``MultiBinary`` are
``{"values": [ints]}`` and ``Tuple`` is ``{"items": [..]}``.  Every element of
a ``Tuple``, at the top level or inside a ``Dict``, and a ``Tuple`` nested
inside one, is described from its subspace to the same depth as a nested
``Dict`` when every such element can be given a per-position schema and a
limit.  Elements that share one schema use that schema as ``items`` with
``minItems`` equal to ``maxItems``.  Elements whose schemas differ use
``prefixItems`` and ``items: false``.  A ``Discrete`` element is an integer
in its range, a ``Box`` a number array of its length, and ``MultiDiscrete``
and ``MultiBinary`` integer arrays.  A nested ``Dict`` is an object bounded
member by member.  A uniform ``Box`` or ``MultiDiscrete`` on an indexed path
is one scalar bound on that path.  A non-uniform one is one scalar bound per
element, at most ``_MAX_INDEXED_ELEMENTS`` elements.  A vector whose path
ends in a name stays one list.  When any element, at any depth and also under
a ``Dict``, is a space this bridge cannot describe that way (an unknown
space, a container past the depth limit, or a non-uniform indexed vector
longer than the cap), the whole action uses the schema, the limits and the
conversion of an undescribed ``Tuple``: a fixed-length array and no
per-position limit.  A Dict key under a described Tuple whose limit path
would exceed the compiler's path length is aliased, counting the indexed
prefix.  :meth:`GymnasiumBridge.capabilities` publishes the derived input
schema and limits; :meth:`call` enforces them itself too (a non-finite
Python ``float`` is ``MHS.PROTOCOL.PARSE_ERROR``, then structure, then
limits -> ``MHS.SAFETY.ENVELOPE_VIOLATION``, then the rest of the schema)
before any ``env.step``.  The coverage walk reports a Tuple array as one
numeric leaf, and a per-position rule does not cover that leaf.  An untyped
Tuple array is not a numeric leaf, so the strict input gate admits it.  With
the typed schema, a device of risk class R1 or higher in hybrid mode is
refused with ``MHS.SAFETY.LIMITS_UNSET``.  That refusal fails closed.  The
six Tuple packages in this tree are R0 simulations, so the gate does not
apply to them.

The derived limits say where the space came from.  A space of an environment
the bridge built itself (``gym.make(env_id)``, the ``env_spec`` factory) is
``upstream_code``; a pre-built ``env=`` (a driver package's fake backend, a
test double) is not: its limits carry no ``source``, only a ``ref`` that
names ``env_origin``.  ``action_space_ref`` (``path:LINE`` of the upstream
code that defines the space) makes them ``upstream_code`` with that ref.

An ``asynchronous`` profile (``asyncio_owned_loop_v1``, :mod:`mhs.bridge.gym_async`)
awaits ``async def step``/``reset`` on one owned event loop within declared
bounds; a call that outlives its bound stays owned (never cancelled locally),
the e-stop reaches an explicitly declared remote stop or reports an honest
outcome, and close is settled.  Engaging the e-stop latches the bridge: a later
effectful call is refused until ``reset`` (the safety reset) clears that latch,
with or without the endpoint's cancel event.  That reset is refused while the
e-stop that set the latch has not yet answered.  Only the latest stop attempt may
clear an unconfirmed stop, so a slower confirmation cannot report the safe
state after a newer attempt or close recorded a failure.  A ``process`` profile (``isolated_process_v1``,
:mod:`mhs.bridge.sim_host`) drives an environment built in a child process the
endpoint owns: exits inside the environment end only that process, every call
is bounded, and the e-stop is the declared simulator stop confirmed by its
declared read-back, or an unreached safe state.  A ``dm_env`` profile (``dm_env_v1``,
:mod:`mhs.bridge.dm_env_adapter`) maps dm_env ``TimeStep`` results; a TimeStep
that reaches the tuple path without it is refused, never misread.

Protocol snapshots require an explicit ``checkpoint`` JSON-state profile.
The profile resolves declared methods on the supplied environment and exposes
its bounded native checkpoint in the served world state. Method presence or
profile configuration alone never establishes exact determinism.

A uint8 image ``Box`` with low 0 and high 255 accepts shapes ``(H, W)``,
``(H, W, C)``, and ``(C, H, W)``, with ``C`` in 1, 3, 4. The last axis takes
precedence when it is 1, 3, or 4. A four-plane stack shaped ``(4, 84, 84)``
qualifies as a channel-first frame. A frame must have at least
``frame_min_samples`` elements. The bridge recognises the observation itself
and frames reached through up to four nested ``Dict`` or ``Tuple`` containers.
``frame_min_samples`` defaults to 16384 and is a
positive integer not above 16384. :func:`descriptorize` then replaces main's
encoding of a well-formed frame, the ``{"values": ...}`` node whose nested
lists have that shape and whose leaves are integers 0 to 255, with
``{"frame": {"shape", "dtype", "digest"}}``. The descriptor preserves the native
shape and the SHA-256 of the native C-order bytes. A NumPy ``uint8`` array of
the declared shape may be read with ``tobytes(order="C")`` when that digest
equals :func:`descriptorize` of the JSON main's encoder would publish for
the same value. A frame descriptor is a
size reduction for a well-formed frame; a malformed value stays the JSON the
main branch published. A smaller image,
including a symbolic grid, and a uint8 image nested deeper than four containers,
stay ``{"values": [...]}``. The same function is applied to Gymnasium
observation copies inside ``info`` (``final_observation``, ``final_obs``,
``terminal_observation``, and those keys inside ``final_info``). In that
document the well-formed node is the nested list ``jsonable`` produced.
An exact NumPy array in an observation copy can use the same C-order
shortcut as the observation itself.

Through depth two, served names start with ``observation``, with dot-separated
Dict keys and ``items.<index>`` for Tuple items. At depths three and four, join
the Dict keys and Tuple indices with ``/`` without the prefix. Dict keys use
``str`` of each native key. The original HW and HWC fields through depth two
keep their names and order. If those fields have duplicate names, the
original fields stay inline. A channel-first or deeper field is appended
only when its name is unique among the new fields and unused by the
original fields. A camera name longer than 64
characters, or a side outside 1..8192, is still a descriptor and is not a
render camera. ``cap.world.render.v1`` is bound when a publishable frame is
recognised. The call reads the observation the bridge holds at that moment
and publishes a lossless PNG of a well-formed frame. It encodes channel-first
frames in ``(H, W, C)`` order using grayscale for a single channel and RGBA for
four channels. The call uses the held observation without invoking
``env.render()``. With no artifact store the call is
``MHS.CAPABILITY.NOT_BOUND``. Before the first observation it is a rejected
``MHS.DEVICE.PRECONDITION_UNMET``.

Whether a space has a recognised frame is decided once, when the environment
first exists. A recognised frame drops the checkpoint profile: no
``native_checkpoint``, ``snapshot_supported`` false, and
``fidelity.snapshot_restore`` false, the same publication as a Gymnasium
driver that declares no checkpoint. The gate warns ``G3.FRAME_CHECKPOINT``
for the backend it opened. An isolated process host is classified by the
same rules, using the observation space reconstructed from the child's
description. Step, reset, reward and flag conversion,
tick accounting and snapshot of every world are the main branch's functions.

The module is import-safe without gymnasium; pass a pre-built ``env=`` (tests
use fakes) or ``env_id=`` for ``gym.make``.
"""

from __future__ import annotations

import copy
from contextlib import contextmanager
from functools import partial, wraps
import threading
import importlib
import json
import math
import sys
from collections import Counter
from itertools import chain, islice, starmap
import time
from typing import Any, Iterator, Mapping, Sequence

from mhs import canonical, signals
from mhs import limits as _limits
from mhs.artifacts import publisher_from_context
from mhs.bridge.base import (
    _JSONABLE_MAX_DEPTH, Bridge, BridgeBusy, BridgeContext, MappingError, jsonable, make_mhs_error, unsupported,
)
from mhs.errors import MHSError
from mhs.pixels import encode_png_rows, frame_descriptor
from mhs.bridge.base import main as _bridge_main
from mhs.bridge.dm_env_adapter import is_timestep_like

__all__ = ["GymnasiumBridge", "main"]

_FLOAT_MAX = sys.float_info.max
# Dict and Tuple spaces nest at most this deep in the derived schema and
# limits.  A deeper Dict is refused by the schema (``{"not": {}}``).  A deeper
# container inside a Tuple makes the whole action an undescribed Tuple.
_MAX_SPACE_DEPTH = 8
# One non-uniform Box or MultiDiscrete on an indexed path publishes one scalar
# rule per element.  A two-index path is its own sentence in the MCP tool
# description.  The limits compiler accepts at least 128 such rules.  The
# gate's owned tool budget is 2048 bytes (G8.TOOL_SIZE).  On the MANO step
# tool, the tightest shipped case because the joint bounds are long radian
# literals, 8 per-element rules fit (owned size 2000) and 9 do not (2063).
# A longer row is not described: the whole action is an undescribed Tuple.
_MAX_INDEXED_ELEMENTS = 8
# Effectful world calls. A direct caller is refused these after the e-stop
# latch engages. Reads (``read``, state, snapshot) stay available.
_EFFECT_CALLS = frozenset({
    "cap.world.step.v1",
    "cap.world.reset.v1",
    "cap.world.seed.v1",
    "cap.world.restore.v1",
})


def _trailing_len(space: Any, depth: int, prefix: str) -> int:
    """Characters a limit path appends after ``prefix`` for ``space``.

    ``depth`` is the depth at which the limit walk visits ``space``. A
    container at the depth limit adds nothing, because that walk emits no rule.
    """
    kind = _space_kind(space)
    if kind == "tuple" and depth < _MAX_SPACE_DEPTH:
        extra = 0
        for index, child in enumerate(space.spaces):
            segment = f"[{index}]"
            extra = max(extra, len(segment) + _trailing_len(child, depth + 1, prefix + segment))
        return extra
    if kind == "dict" and depth < _MAX_SPACE_DEPTH:
        extra = 0
        for alias, _native_key, child in _dict_items(space, prefix, depth + 1):
            segment = "." + alias
            extra = max(extra, len(segment) + _trailing_len(child, depth + 1, prefix + segment))
        return extra
    if prefix.endswith("]") and kind in ("box", "multidiscrete"):
        # A non-uniform vector on an indexed path publishes one rule per element: ``<prefix>[<element>]``.
        form, lows, _highs = _indexed_vector_form(space)
        if form == "elements":
            return len(f"[{len(lows) - 1}]")
    return 0


def _dict_items(space: Any, prefix: str = "action", member_depth: int = 0, *,
                legacy: bool = False) -> list[tuple[str, str, Any]]:
    """Map native string keys to distinct limit-path names without changing native calls.

    An identifier key is kept when every limit path under it fits the compiler's
    path limit. Any other key, including an identifier whose path would be
    longer than that limit, receives a short numbered alias in sorted
    native-key order. Identifiers already present in the native Dict reserve
    their spelling. Descriptions disclose the mapping. ``legacy`` keeps every
    identifier, which is how an undescribed Tuple action is published.
    """
    spaces = space.spaces
    if any(not isinstance(key, str) for key in spaces):
        raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", "Gym Dict action keys must be strings",
                             {"retryable": False})

    def ordinary(key: str) -> bool:
        return bool(key) and key.isascii() and (key[0].isalpha() or key[0] == "_") and all(
            char.isalnum() or char == "_" for char in key)

    def fits(key: str, sub: Any) -> bool:
        # A Tuple-free Dict keeps an identifier verbatim, however long the path
        # is. Under a Tuple the indexed prefix already consumes part of the
        # compiler's path limit, and a Tuple inside this subspace does too.
        # An undescribed Tuple action keeps every identifier, as main does.
        if legacy or ("[" not in prefix and not _contains_tuple(sub)):
            return True
        extra = _trailing_len(sub, member_depth, f"{prefix}.{key}")
        return len(prefix) + 1 + len(key) + extra <= _limits._PATH_MAX

    aliases = {key: key for key, sub in spaces.items() if ordinary(key) and fits(key, sub)}
    reserved = set(aliases.values())
    number = 0
    for key in sorted(key for key in spaces if key not in aliases):
        while f"mhs_key_{number}" in reserved:
            number += 1
        alias = f"mhs_key_{number}"
        aliases[key] = alias
        reserved.add(alias)
        number += 1
    return [(aliases[key], key, sub) for key, sub in spaces.items()]


def _contains_tuple(space: Any, depth: int = 0) -> bool:
    """True when ``space`` is a Tuple or contains one, within a depth guard."""
    if depth > _limits._MAX_DEPTH:
        return False
    kind = _space_kind(space)
    if kind == "tuple":
        return True
    if kind == "dict":
        return any(_contains_tuple(child, depth + 1) for child in space.spaces.values())
    return False


def _non_finite_path(value: Any, prefix: str = "") -> str | None:
    """The first plain Python ``float`` in ``value`` that is NaN or an infinity.

    The walk uses exact ``dict``, ``list`` and ``tuple`` only. It never reads
    an attribute of the input, so a mapping whose attributes raise cannot
    abort the check.
    """
    if type(value) is float:
        return (prefix or "$") if not math.isfinite(value) else None
    if type(value) is dict:
        for key, item in value.items():
            found = _non_finite_path(item, f"{prefix}.{key}" if prefix else str(key))
            if found is not None:
                return found
        return None
    if type(value) is list or type(value) is tuple:
        for index, item in enumerate(value):
            found = _non_finite_path(item, f"{prefix}[{index}]")
            if found is not None:
                return found
        return None
    return None


def _space_kind_by_name(name: str, space: Any) -> str | None:
    if name == "Discrete" and hasattr(space, "n"):
        return "discrete"
    if name == "Text" and all(hasattr(space, attr) for attr in ("min_length", "max_length", "character_set")):
        return "text"
    if name == "Box" and hasattr(space, "low") and hasattr(space, "high"):
        return "box"
    if name == "Dict" and isinstance(getattr(space, "spaces", None), Mapping):
        return "dict"
    if name == "MultiDiscrete" and hasattr(space, "nvec"):
        return "multidiscrete"
    if name == "MultiBinary" and hasattr(space, "n"):
        return "multibinary"
    if name == "Tuple" and isinstance(getattr(space, "spaces", None), (list, tuple)):
        return "tuple"
    return None


def _space_kind(space: Any) -> str | None:
    """The space family, by class name (subclasses included); a space with ``low``/``high`` is a Box."""

    if space is None:
        return None
    for cls in type(space).__mro__:
        kind = _space_kind_by_name(cls.__name__, space)
        if kind is not None:
            return kind
    # duck typing: never let a bounded space through without its bounds
    if hasattr(space, "low") and hasattr(space, "high"):
        return "box"
    if hasattr(space, "nvec"):
        return "multidiscrete"
    return None


def _flat(values: Any) -> list[float]:
    raw = values.tolist() if hasattr(values, "tolist") else values
    out: list[float] = []

    def walk(item: Any) -> None:
        if isinstance(item, (list, tuple)):
            for element in item:
                walk(element)
        else:
            out.append(float(item))

    walk(raw)
    return out


def _shape(space: Any) -> tuple[int, ...]:
    shape = getattr(space, "shape", None)
    return tuple(int(item) for item in shape) if shape is not None else ()


def _finite_bound(value: float, default: float) -> float:
    return value if math.isfinite(value) else default


def _box_bounds(space: Any) -> tuple[list[float], list[float]]:
    lows = [_finite_bound(value, -_FLOAT_MAX) for value in _flat(space.low)]
    highs = [_finite_bound(value, _FLOAT_MAX) for value in _flat(space.high)]
    return lows, highs


def _discrete_range(space: Any) -> tuple[int, int]:
    start = int(getattr(space, "start", 0) or 0)
    return start, start + int(space.n) - 1


def _multidiscrete_range(space: Any) -> tuple[list[int], list[int]]:
    """Per-element ``(lows, highs)`` of a ``MultiDiscrete`` (``start`` .. ``start + nvec - 1``)."""

    sizes = [int(value) for value in _flat(space.nvec)]
    start = getattr(space, "start", None)
    starts = [int(value) for value in _flat(start)] if start is not None else [0] * len(sizes)
    if len(starts) != len(sizes):
        starts = [0] * len(sizes)
    return starts, [low + size - 1 for low, size in zip(starts, sizes)]


def _box_count(space: Any) -> int:
    shape = _shape(space)
    if shape:
        count = 1
        for item in shape:
            count *= item
        return count
    return len(_flat(space.low))


def _tuple_array_schema(elements: list[dict[str, Any]]) -> dict[str, Any]:
    """JSON Schema for a fixed-length ``Tuple``.

    Elements that publish the same schema share ``items``.  Elements that
    differ use ``prefixItems`` with ``items: false`` (JSON Schema 2020-12).
    ``minItems`` and ``maxItems`` are set in both forms so a consumer can see
    the length without reading ``prefixItems``.
    """

    count = len(elements)
    schema: dict[str, Any] = {"type": "array", "minItems": count, "maxItems": count}
    if not elements or all(item == elements[0] for item in elements):
        schema["items"] = elements[0] if elements else False
        return schema
    schema["prefixItems"] = elements
    schema["items"] = False
    return schema


def _indexed_vector_form(space: Any) -> tuple[str, list[Any], list[Any]]:
    """How an indexed ``Box`` or ``MultiDiscrete`` publishes its bounds.

    ``("none", [], [])`` publishes no rule. ``("scalar", [low], [high])``
    publishes one scalar on the array path. ``("elements", lows, highs)``
    publishes one scalar per element. A named path does not use this form:
    it keeps one list.
    """

    kind = _space_kind(space)
    if kind == "box":
        lows, highs = _box_bounds(space)
        if all(value == -_FLOAT_MAX for value in lows) and all(value == _FLOAT_MAX for value in highs):
            return ("none", [], [])
        if len(lows) != _box_count(space) or len(highs) != len(lows):
            if not lows or not highs:
                return ("none", [], [])
            return ("scalar", [max(lows)], [min(highs)])
    elif kind == "multidiscrete":
        lows, highs = _multidiscrete_range(space)
        if not lows:
            return ("none", [], [])
    else:
        return ("none", [], [])
    if not lows:
        return ("none", [], [])
    if all(value == lows[0] for value in lows) and all(value == highs[0] for value in highs):
        return ("scalar", [lows[0]], [highs[0]])
    return ("elements", list(lows), list(highs))


def _position_describable(space: Any, depth: int, *, indexed: bool) -> bool:
    """Whether one Tuple position can be given a per-position schema and limits.

    ``depth`` is the depth :meth:`GymnasiumBridge._field_schema` would use for
    ``space``. ``indexed`` is true when the limit path of this space ends in
    an index.
    """

    kind = _space_kind(space)
    if kind is None:
        return False
    if kind in ("discrete", "multibinary", "text"):
        return True
    if kind in ("box", "multidiscrete"):
        if not indexed:
            return True
        form, lows, _highs = _indexed_vector_form(space)
        return form != "elements" or len(lows) <= _MAX_INDEXED_ELEMENTS
    if kind == "tuple":
        if depth >= _MAX_SPACE_DEPTH:
            return False
        return all(_position_describable(child, depth + 1, indexed=True) for child in space.spaces)
    if kind == "dict":
        if depth >= _MAX_SPACE_DEPTH:
            return False
        return all(_position_describable(child, depth + 1, indexed=False) for child in space.spaces.values())
    return False


def _dict_needs_main(space: Any, depth: int) -> bool:
    """True when a Dict member at ``depth`` holds a Tuple this bridge cannot describe."""

    if depth >= _MAX_SPACE_DEPTH:
        return False
    for child in space.spaces.values():
        kind = _space_kind(child)
        if kind == "tuple" and not _position_describable(child, depth, indexed=False):
            return True
        if kind == "dict" and _dict_needs_main(child, depth + 1):
            return True
    return False


def _needs_main_publication(space: Any) -> bool:
    """True when the whole action is published as an undescribed Tuple.

    A top-level Tuple describes its elements at depth 0. A Tuple that is a
    Dict member is described at that member's depth. Either one that cannot
    be described position by position takes the whole action with it,
    including Dict siblings.
    """

    kind = _space_kind(space)
    if kind == "tuple":
        return any(not _position_describable(child, 0, indexed=True) for child in space.spaces)
    if kind == "dict":
        return _dict_needs_main(space, 0)
    return False


# Inserted between _needs_main_publication and _owns_native.
# A frame is a uint8 image, not a symbolic grid. The threshold is an element
# count. Channels 1, 3 and 4 are the lossless PNG layouts encode_png_rows writes.
_FRAME_CHANNELS = frozenset({1, 3, 4})
_DEFAULT_FRAME_MIN_SAMPLES = 16384
#: A driver may lower the threshold. It may not raise it past the spec's ceiling.
_MAX_FRAME_MIN_SAMPLES = 16384
_MAX_CAMERA_NAME = 64
_MAX_FRAME_AXIS = 8192
#: The observation itself is depth zero and each Dict or Tuple adds one level.
_MAX_FRAME_CONTAINER_DEPTH = 4
#: The original rule recognised HW and HWC frames through this depth.
_LEGACY_FRAME_CONTAINER_DEPTH = 2
#: Gymnasium observation copies. ``final_info`` is walked for the same keys.
_INFO_OBSERVATION_KEYS = frozenset({"final_observation", "final_obs", "terminal_observation"})
_INFO_NESTED_KEY = "final_info"
#: Native string of the render binding this bridge creates for a frame world.
#: MCP publishes ``exact`` and ``shared`` only for a binding that carries this
#: marker together with ``measurement.capture`` and determinism ``exact``.
FRAME_RENDER_NATIVE = "the retained frame of the last observation"
_PNG_COLOR = {1: 0, 3: 2, 4: 6}


def is_frame_render_binding(entry: Mapping[str, Any]) -> bool:
    """True for the render binding :meth:`GymnasiumBridge.capabilities` adds.

    Any other ``cap.world.render.v1`` (a manually bound renderer, another
    family) is projected as on the main branch.
    """

    if str(entry.get("capability_id")) != "cap.world.render.v1":
        return False
    if entry.get("native") != FRAME_RENDER_NATIVE or entry.get("determinism") != "exact":
        return False
    semantics = entry.get("semantics")
    return isinstance(semantics, Mapping) and semantics.get("effects") == ["measurement.capture"]


def _dtype_name(dtype: Any) -> str:
    if dtype is None:
        return ""
    name = getattr(dtype, "name", None)
    if isinstance(name, str):
        return name
    if isinstance(dtype, str):
        return dtype
    return str(dtype)


def _element_count(shape: tuple[int, ...]) -> int:
    count = 1
    for item in shape:
        count *= item
    return count


def _channel_first(shape: tuple[int, ...]) -> bool:
    # Last-axis channels keep their existing interpretation.
    return len(shape) == 3 and shape[-1] not in _FRAME_CHANNELS and shape[0] in _FRAME_CHANNELS


def _frame_shape(shape: tuple[int, ...]) -> tuple[int, ...] | None:
    """The native shape of a positive-sized HW, HWC or CHW frame."""

    if len(shape) not in (2, 3) or not all(type(item) is int and item >= 1 for item in shape):
        return None
    if len(shape) == 2 or shape[-1] in _FRAME_CHANNELS or _channel_first(shape):
        return shape
    return None


def _png_shape(shape: tuple[int, ...]) -> tuple[int, ...]:
    if _channel_first(shape):
        channels, height, width = shape
        return height, width, channels
    return shape


def _bound_is(values: list[float], expected: float, count: int) -> bool:
    """True when every element is ``expected``, broadcasting a length-1 bound."""

    if len(values) == 1:
        return values[0] == expected
    if len(values) != count:
        return False
    for value in values:
        if value != expected:
            return False
    return True


def _byte_bounds(space: Any) -> bool:
    """True when every element is bounded by 0 and 255, broadcasting a length-1 bound."""

    try:
        lows, highs = _box_bounds(space)
        count = _box_count(space)
    except (TypeError, ValueError):
        return False
    if count < 1 or not lows or not highs:
        return False
    return _bound_is(lows, 0.0, count) and _bound_is(highs, 255.0, count)


class _FrameField:
    """One descriptor-sized frame, classified once for a root space."""

    __slots__ = ("name", "path", "shape", "publishable", "space_id", "depth")

    def __init__(self, name: str, path: tuple, shape: tuple[int, ...], publishable: bool,
                 space_id: int | None = None, depth: int = 0) -> None:
        self.name = name
        self.path = path
        self.shape = shape
        self.publishable = publishable
        self.space_id = space_id
        self.depth = depth


def _publishable_camera(name: str, shape: tuple[int, ...]) -> bool:
    height, width = _png_shape(shape)[:2]
    return (len(name) <= _MAX_CAMERA_NAME and 1 <= width <= _MAX_FRAME_AXIS
            and 1 <= height <= _MAX_FRAME_AXIS)


def _classify_frames(space: Any, min_samples: int, bounds_of: Any) -> list[_FrameField]:
    """Find descriptor-sized frames within four containers of the observation root.

    Keep the original frame order and collision rule, then append new frames
    whose names are unique across both groups. A cycle is skipped.
    """

    existing: list[_FrameField] = []
    added: list[_FrameField] = []
    pending: list[tuple[Any, tuple, set[int], int]] = []

    def walk(node: Any, path: tuple, stack: set[int], depth: int, *, legacy: bool) -> None:
        if node is None:
            return
        ident = id(node)
        if ident in stack:
            return
        stack.add(ident)
        try:
            shape: tuple[int, ...] | None = None
            kind = _space_kind(node)
            if kind == "box" and _dtype_name(getattr(node, "dtype", None)) == "uint8":
                candidate = _frame_shape(_shape(node))
                if candidate is not None:
                    if legacy and _channel_first(candidate):
                        pending.append((node, path, stack - {ident}, depth))
                        return
                    if bounds_of(node) and _element_count(candidate) >= min_samples:
                        shape = candidate
            if shape is not None:
                if depth <= _LEGACY_FRAME_CONTAINER_DEPTH:
                    parts = [part if kind == "key" else f"items.{part}" for kind, part in path]
                    name = ".".join(("observation", *parts))
                else:
                    name = "/".join(str(part) for _, part in path)
                field = _FrameField(name, path, shape, _publishable_camera(name, shape), id(node), depth)
                (existing if legacy else added).append(field)
                return
            if depth == _MAX_FRAME_CONTAINER_DEPTH:
                return
            if legacy and depth == _LEGACY_FRAME_CONTAINER_DEPTH:
                if kind in ("dict", "tuple"):
                    pending.append((node, path, stack - {ident}, depth))
                return
            if kind == "dict":
                spaces = getattr(node, "spaces", None)
                if isinstance(spaces, Mapping):
                    for key, sub in spaces.items():
                        # The served key: what the published document is read by. Native key objects
                        # are never compared (True equals 1 in Python and is served as "True").
                        name = _exact_str(str(key))
                        walk(sub, path + (("key", name),), stack, depth + 1, legacy=legacy)
            elif kind == "tuple":
                spaces = getattr(node, "spaces", ())
                for index, sub in enumerate(spaces):
                    walk(sub, path + (("index", index),), stack, depth + 1, legacy=legacy)
        finally:
            stack.discard(ident)

    walk(space, (), set(), 0, legacy=True)
    existing_names = {field.name for field in existing}
    if len(existing_names) != len(existing):
        return []  # A collision under the original rule leaves the entire space inline.
    try:
        for node, path, stack, depth in pending:
            walk(node, path, stack, depth, legacy=False)
    except Exception:  # noqa: BLE001 - new paths may expose space attributes the original rule never read
        if not existing:
            raise
        return existing
    added_counts = Counter(field.name for field in added)
    return existing + [field for field in added if field.name not in existing_names
                       and added_counts[field.name] == 1]


def _exact_str(text: str) -> str:
    """An exact ``str`` with the characters of ``text`` (which may be an instance of a subclass)."""

    if type(text) is str:
        return text
    return str.encode(text, "utf-8", "surrogatepass").decode("utf-8", "surrogatepass")


def _rows(raw: bytes, shape: tuple[int, ...]) -> Any:
    """The nested lists main's encoder publishes for a C-order uint8 array of ``shape`` holding ``raw``."""

    numpy = sys.modules.get("numpy")
    if numpy is not None:
        try:
            return numpy.frombuffer(raw, dtype=numpy.uint8).reshape(shape).tolist()
        except (AttributeError, TypeError, ValueError):
            pass

    def build(offset: int, dims: tuple[int, ...]) -> tuple[Any, int]:
        if len(dims) == 1:
            return list(raw[offset:offset + dims[0]]), offset + dims[0]
        items = []
        for _ in range(dims[0]):
            item, offset = build(offset, dims[1:])
            items.append(item)
        return items, offset

    return build(0, tuple(shape))[0]


# The only key of a node that stands for an array until the finished document
# is settled: its value holds that array's bytes and shape. It is an object,
# not a string, so no served name can be it, and it is found by identity.
_CARRIED = object()
_ENDED = object()       # what reading past the last pair of a Tuple returns


class _Kind:
    """One kind of position on the way to a frame field: key names left out, Tuple indexes kept.

    Which key of a mapping a value ends under is decided by the keys' own
    equality, so a name can change between encoding a value and the finished
    document. The depth, the kind of each container on the way and the index
    in a Tuple cannot. ``shapes`` are the shapes of the frame fields at this
    kind of position. ``key`` is the kind any key of a mapping here leads to,
    or None when no frame field is below a key. ``indexes`` are the Tuple
    indexes that lead to one, in order, and ``kinds`` what each leads to.
    Everything else is encoded by main's own expressions, without the shortcut.
    """

    __slots__ = ("shapes", "key", "indexes", "kinds")

    def __init__(self, shapes: frozenset, key: "_Kind | None", indexes: tuple[int, ...],
                 kinds: "tuple[_Kind, ...]") -> None:
        self.shapes = shapes
        self.key = key
        self.indexes = indexes
        self.kinds = kinds


class _Named:
    """The frame fields at and below one position of the document, by the exact names and indexes that lead to them.

    ``field`` is the frame field at this very position, if one is declared
    there. A value of ``keys`` or an entry of ``nodes`` is another ``_Named``
    or, where nothing is declared below it, the frame field itself. (Two
    native keys of one spelling can declare a frame and a mapping at the same
    position, so a position can have both.)
    """

    __slots__ = ("field", "keys", "indexes", "nodes")

    def __init__(self, field: Any, keys: dict, indexes: tuple[int, ...], nodes: tuple) -> None:
        self.field = field
        self.keys = keys
        self.indexes = indexes
        self.nodes = nodes


def _kind_tree(entries: list, leaves: dict) -> "_Kind | None":
    """``_Kind`` for ``(remaining path, shape)`` entries. Kinds without anything below are shared."""

    if not entries:
        return None
    shapes = frozenset(shape for path, shape in entries if not path)
    below_key = [(path[1:], shape) for path, shape in entries if path and path[0][0] == "key"]
    below_index: dict[int, list] = {}
    for path, shape in entries:
        if path and path[0][0] == "index":
            below_index.setdefault(path[0][1], []).append((path[1:], shape))
    if not below_key and not below_index:
        leaf = leaves.get(shapes)
        if leaf is None:
            leaf = leaves[shapes] = _Kind(shapes, None, (), ())
        return leaf
    indexes = tuple(sorted(below_index))
    return _Kind(shapes, _kind_tree(below_key, leaves), indexes,
                 tuple(_kind_tree(below_index[index], leaves) for index in indexes))


def _name_tree(entries: list) -> Any:
    """``_Named`` for ``(remaining path, field)`` entries, or the field itself where nothing lies below it."""

    here = None
    by_key: dict[str, list] = {}
    by_index: dict[int, list] = {}
    for path, field in entries:
        if not path:
            here = field
            continue
        kind, ident = path[0]
        (by_key if kind == "key" else by_index).setdefault(ident, []).append((path[1:], field))
    if here is not None and not by_key and not by_index:
        return here
    indexes = tuple(sorted(by_index))
    return _Named(here, {name: _name_tree(below) for name, below in by_key.items()}, indexes,
                  tuple(_name_tree(by_index[index]) for index in indexes))


class _Plan:
    """What the frozen frame fields mean for publishing an observation. Made once, when the fields are frozen.

    ``kind`` is the kind of position of the observation root (``_Kind``): the
    encoder follows it to know where an array may be a frame. ``named`` leads
    from the root of a finished document to each field by its exact names and
    indexes (``_Named``): settling follows it.
    """

    __slots__ = ("fields", "kind", "named")

    def __init__(self, fields: Sequence[_FrameField]) -> None:
        self.fields = fields
        self.kind = _kind_tree([(field.path, tuple(field.shape)) for field in fields], {})
        self.named = _name_tree([(field.path, field) for field in fields]) if fields else None


class _Frames:
    """The frame decision for one environment object, stored by one assignment.

    ``plan`` is None when that environment is not a frame world. A reader
    uses the decision only while ``env`` is the environment the bridge holds,
    so the fields, their plan and the environment they were read from can
    never be those of different openings.
    """

    __slots__ = ("env", "plan")

    def __init__(self, env: Any, plan: "_Plan | None") -> None:
        self.env = env
        self.plan = plan


# The decision of a bridge whose environment was replaced by an overlapping opening: it names no
# environment, so it never matches the one the bridge holds and it keeps none alive.
_REPLACED = _Frames(None, None)


class _Direct:
    """What one encoding keeps for the array shortcut.

    ``live`` is how many carried arrays the document holds and ``made`` how
    many were ever made. ``holds`` are the identities of the containers under
    which one was made, so that settling can pass by every other part of the
    document. They are numbers, not references: a container a later key
    replaced is released when it is replaced, and a reused identity only makes
    settling look at one container it did not need to.
    """

    __slots__ = ("live", "made", "holds")

    def __init__(self) -> None:
        self.live = 0
        self.made = 0
        self.holds: set[int] = set()


class _Carried:
    """The bytes and shape of one carried array. Its node owns it, and it counts itself out when that node goes.

    A node a later key replaces is released at that moment, and its bytes and
    its count with it, so ``_Direct.live`` is the number of carried arrays the
    document still holds. (A runtime that releases later only makes the count
    too high for a while: settling then searches further than it needs to.)
    """

    __slots__ = ("raw", "shape", "direct")

    def __init__(self, raw: bytes, shape: tuple[int, ...], direct: _Direct) -> None:
        self.raw = raw
        self.shape = shape
        self.direct = direct
        direct.live += 1
        direct.made += 1

    def __del__(self) -> None:
        self.direct.live -= 1


def _carrier(value: Any, direct: _Direct | None, where: "_Kind | None") -> dict | None:
    """A node carrying the bytes of an array that may be published as a frame, or None for main's encoder.

    The value must be exactly a NumPy ``uint8`` ndarray, and a frame field of
    its shape must be at a position of its kind (``_Kind``): only such a value
    can be a well-formed frame in the finished document. Which key it is
    published under, and so whether it is one, is not known while the document
    is being built (``_settle``). Nothing of the value but its type is touched
    before that is established.
    """

    if direct is None or where is None:
        return None
    numpy = sys.modules.get("numpy")
    if numpy is None or type(value) is not getattr(numpy, "ndarray", None):
        return None
    try:
        shape = tuple(int(axis) for axis in value.shape)
    except (AttributeError, TypeError, ValueError):
        return None
    if shape not in where.shapes:
        return None
    raw = native_frame_bytes(value, shape)
    if raw is None:
        return None
    return {_CARRIED: _Carried(raw, shape, direct)}


def _carried(node: Any) -> _Carried | None:
    """The carried array when ``node`` is a node the encoder's shortcut made, else None.

    Read by iteration and identity: no key of the node is hashed or compared.
    """

    if type(node) is dict and len(node) == 1:
        for key, value in node.items():
            if key is _CARRIED:
                return value
    return None


def _settle(encoded: Any, plan: _Plan, direct: _Direct) -> Any:
    """Make the document the caller has just built what ``descriptorize`` of main's document is, in place.

    Where a value is published is decided by the document's keys and their
    own equality, which this code never calls, so the finished document is
    read the way ``descriptorize`` reads it: along each field's path, a key
    step by the one key with those characters, an index step into a Tuple
    wrapper. The document is followed once from its root (``plan.named``), so
    each mapping on the way is read once whatever the number of fields in it,
    and an index the document does not reach costs nothing.

    At the end of a field's path a carried array with that field's shape
    becomes the frame descriptor of its bytes (``descriptorize`` of main's
    ``{"values": rows}`` node there is that descriptor, and nothing is
    walked), and a well-formed frame that arrived as rows becomes its
    descriptor too. Both are changed in place: no key of the document is
    hashed, compared or copied.

    Every other carried array becomes main's ``{"values": rows}`` node.
    ``direct.live`` says how many the document holds; when the fields account
    for all of them, which is every ordinary frame world, nothing else is
    read. Otherwise the rest are looked for only inside the containers under
    which a carried array was made (``direct.holds``), until all are found.
    """

    left = direct.live

    def here(node: Any, field: _FrameField) -> None:
        nonlocal left
        carried = _carried(node)
        if carried is not None:
            if carried.shape == tuple(field.shape):
                node.clear()
                node.update(frame_descriptor(carried.raw, carried.shape))
                left -= 1
            return                      # another shape is no frame of this field: main's rows, below
        raw = _node_frame_bytes(node, field.shape)
        if raw is not None:
            node.clear()
            node.update(frame_descriptor(raw, field.shape))

    def follow(node: Any, named: Any) -> None:
        if type(named) is _FrameField:
            here(node, named)
            return
        if named.field is not None:
            here(node, named.field)
        if type(node) is not dict:
            return
        keys = named.keys
        if keys:
            # Two keys can have one spelling only when one of them is not a plain string. Those
            # spellings are counted first; a spelling that occurs twice is no field's position.
            # Nothing is kept per matching name: each child is followed as it is met.
            counts: dict[str, int] | None = None
            odd = [key for key in node if type(key) is not str]      # by identity: no type is hashed or compared
            if odd:
                counts = {_exact_str(key): 0 for key in odd if isinstance(key, str)}
                del odd
                if counts:
                    for key in node:
                        if type(key) is str:
                            if key in counts:
                                counts[key] += 1
                        elif isinstance(key, str):
                            counts[_exact_str(key)] += 1
            for key, child in node.items():
                if type(key) is str:
                    spelling = key
                elif isinstance(key, str):
                    spelling = _exact_str(key)
                else:
                    continue
                below = keys.get(spelling)
                if below is None:
                    continue
                if counts and counts.get(spelling, 1) != 1:
                    continue                            # two keys with one spelling: neither is the field
                follow(child, below)
        if named.indexes:
            wrapped, items = _only_entry(node, "items")
            if wrapped and type(items) is list:
                size = len(items)
                for index, below in zip(named.indexes, named.nodes):
                    if index >= size:
                        break
                    follow(items[index], below)

    if plan.named is not None:
        follow(encoded, plan.named)
    if left < 1 or type(encoded) is not dict:
        return encoded
    holds = direct.holds

    def rows(node: dict, carried: _Carried) -> None:
        nonlocal left
        values = _rows(carried.raw, carried.shape)
        node.clear()
        node["values"] = values
        left -= 1

    def search(node: dict) -> None:
        # Only what can hold a frame is entered: mappings and the list of a Tuple
        # wrapper. The rows of a ``{"values": ...}`` node are never walked. A
        # node is first asked whether it is a carried array (a reused identity
        # may have put one among ``holds``), then whether one was made under it.
        for key, child in node.items():
            if type(child) is dict:
                children: Any = (child,)
            elif type(child) is list and _names(key, "items"):
                children = child
            else:
                continue
            for item in children:
                if type(item) is not dict:
                    continue
                if len(item) == 1:
                    for only in item:
                        break
                    if only is _CARRIED:
                        rows(item, item[_CARRIED])
                        if left < 1:
                            return
                        continue
                if id(item) in holds:
                    search(item)
                    if left < 1:
                        return

    carried = _carried(encoded)
    if carried is not None:
        rows(encoded, carried)
    elif id(encoded) in holds:
        search(encoded)
    return encoded


def _values_into(buffer: bytearray, item: Any, dims: tuple[int, ...], seen: set[int]) -> bool:
    """Append the bytes of nested lists of ints 0..255 with shape ``dims``; False when they are not that."""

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
        rest = dims[1:]
        for child in item:
            if not _values_into(buffer, child, rest, seen):
                return False
        return True
    finally:
        seen.discard(ident)


def _values_bytes(values: Any, shape: tuple[int, ...]) -> bytes | None:
    """C-order bytes when ``values`` is nested lists of ints 0..255 with ``shape``.

    A bool is excluded (``type(item) is int``). A cycle, a tuple, a wrong
    length or any other leaf is not a well-formed frame. A value that is not
    a list is refused before anything is allocated for it.
    """

    if type(values) is not list:
        return None
    expected = _element_count(shape)
    if expected < 1:
        return None
    buffer = bytearray()
    if not _values_into(buffer, values, shape, set()) or len(buffer) != expected:
        return None
    return bytes(buffer)


def _names(key: Any, name: str) -> bool:
    """Whether a document key is the served name ``name``.

    The key is whatever ``str(native_key)`` returned when main's encoder
    published it: a ``str``, possibly an instance of a subclass. It is
    compared by its characters, through an exact copy, so a subclass key
    matches like any other and none of its own methods is called.
    """

    return isinstance(key, str) and _exact_str(key) == name


def _only_entry(node: Any, name: str) -> tuple[bool, Any]:
    """``(True, value)`` when ``node`` is a plain dict whose single key is the string ``name``."""

    if type(node) is dict and len(node) == 1:
        for key, value in node.items():
            if _names(key, name):
                return True, value
    return False, None


def _node_frame_bytes(node: Any, shape: tuple[int, ...], *, info: bool = False) -> bytes | None:
    """Bytes of one encoded node, or None when the node is not a well-formed frame.

    Each context has one encoding of a frame. Main's observation encoder
    publishes ``{"values": nested lists}``; main's ``jsonable`` publishes an
    observation copy in ``info`` as the nested lists themselves. The other
    form in either context is not what main publishes for a frame there (a
    bare list under a Dict key named ``values``, a ``{"values": ...}`` mapping
    as a copy), so it is left untouched like any other node.
    """

    if info:
        carried = _carried(node)
        if carried is not None:
            return carried.raw if carried.shape == shape else None
        return _values_bytes(node, shape) if type(node) is list else None
    found, rows = _only_entry(node, "values")
    return _values_bytes(rows, shape) if found else None


def _child_at(node: Any, kind: str, ident: Any, *, info: bool = False) -> tuple[Any, Any] | None:
    """``(container, child)`` for one path step, or None when the step does not apply.

    A key step reads ``str(key)`` from a mapping. An index step reads what the
    context publishes for a Tuple: ``{"items": [...]}`` from the observation
    encoder, a list from ``jsonable`` in ``info``. The other form is not a
    Tuple in that context.
    """

    if kind == "key":
        if type(node) is not dict or type(ident) is not str:
            return None
        # Read by iteration and compare characters only (``_names``): the
        # comparison methods of a document key are never called. Two keys
        # with the same characters (a ``str`` and an instance of a subclass
        # that does not equal it) make the name ambiguous: neither is the
        # field, and both stay as main published them.
        matched = [child for key, child in node.items()
                   if (key == ident if type(key) is str else _names(key, ident))]
        if len(matched) != 1:
            return None
        return node, matched[0]
    if kind == "index":
        if type(ident) is not int or isinstance(ident, bool) or ident < 0:
            return None
        if info:
            if type(node) is list and ident < len(node):
                return node, node[ident]
            return None
        found, items = _only_entry(node, "items")
        if found and type(items) is list:
            if ident >= len(items):
                return None
            return items, items[ident]
    return None


def _node_at(node: Any, path: tuple, *, info: bool = False) -> Any:
    current = node
    for kind, ident in path:
        found = _child_at(current, kind, ident, info=info)
        if found is None:
            return None
        current = found[1]
    return current


def _replace_frame(node: Any, path: tuple, shape: tuple[int, ...], *, info: bool = False) -> Any:
    """Copy-on-write replacement of one well-formed frame. An unchanged node is the same object."""

    if not path:
        raw = _node_frame_bytes(node, shape, info=info)
        if raw is None:
            return node
        return frame_descriptor(raw, shape)
    if info and path[0][0] == "index":
        carried = _carried(node)
        # An info array becomes a list, so an indexed path can also reach
        # a frame within its rows if the remaining axes have the right shape.
        if carried is not None and carried.shape[len(path):] == shape:
            if all(kind == "index" and 0 <= index < axis
                   for (kind, index), axis in zip(path, carried.shape)):
                return _replace_frame(_rows(carried.raw, carried.shape), path, shape, info=True)
    kind, ident = path[0]
    found = _child_at(node, kind, ident, info=info)
    if found is None:
        return node
    container, child = found
    replaced = _replace_frame(child, path[1:], shape, info=info)
    if replaced is child:
        return node
    if type(container) is list:
        out_list = list(container)
        out_list[ident] = replaced
        if container is node:
            return out_list
        for key in node:                # ``node`` is exactly {"items": container}
            return {key: out_list}
    # A copy keeps the document's keys, order and stored hashes; the value of the key object that was
    # matched is replaced through that same object, so no sibling key is hashed or compared again.
    copied = dict(node)
    for key in node:
        if _names(key, ident):
            copied[key] = replaced
            break
    return copied


def descriptorize(encoded: Any, fields: Sequence[_FrameField], *, info: bool = False) -> Any:
    """Replace each well-formed frame in ``encoded`` with ``{"frame": {shape, dtype, digest}}``.

    ``encoded`` is JSON the main branch already produced: the observation
    encoder's document, or with ``info`` an observation copy as ``jsonable``
    publishes it. The descriptor uses the field's native shape and C-order
    bytes for every layout. This reduces the size of a well-formed frame.
    A malformed value stays as published by the main branch.
    """

    current = encoded
    for field in fields:
        current = _replace_frame(current, field.path, field.shape, info=info)
    return current


def descriptorize_info(info: Any, fields: Sequence[_FrameField]) -> Any:
    """Apply :func:`descriptorize` to Gymnasium observation copies inside ``info``.

    The copies are ``final_observation``, ``final_obs`` and
    ``terminal_observation``, including those keys inside ``final_info``.
    ``info`` is main's ``jsonable`` document. A copy whose node is the nested
    lists themselves is the same leaf rule as an observation ``{"values": ...}``
    node. Every other value is untouched. A value ``jsonable`` could not encode
    never reaches this function: the caller publishes ``{}`` for that whole info.
    """

    return _rewrite_info(info, fields, set())


def _rewrite_info(info: Any, fields: Sequence[_FrameField], seen: set[int]) -> Any:
    if type(info) is not dict:
        return info
    ident = id(info)
    if ident in seen:
        return info
    seen.add(ident)
    try:
        out: dict[str, Any] | None = None
        for key, value in info.items():
            replaced = value
            name = _exact_str(key) if isinstance(key, str) else None
            if name is None:
                pass
            elif name in _INFO_OBSERVATION_KEYS:
                replaced = descriptorize(value, fields, info=True)
            elif name == _INFO_NESTED_KEY:
                replaced = _rewrite_info(value, fields, seen)
            if replaced is not value:
                if out is None:
                    out = dict(info)
                out[key] = replaced
        return info if out is None else out
    finally:
        seen.discard(ident)


def _encode_info(info: dict, plan: _Plan, direct: _Direct) -> Any:
    """Encode info, carrying possible observation frames until their served paths are known."""

    def encode(value: Any, depth: int, *, copies: bool = False, where: _Kind | None = None) -> Any:
        if depth > _JSONABLE_MAX_DEPTH:
            return jsonable(value, depth=depth)
        if where is not None and where.shapes:
            # jsonable descends once through tolist(), then once per array axis.
            carried = _carrier(value, direct, where)
            if carried is not None and depth + 1 + len(carried[_CARRIED].shape) <= _JSONABLE_MAX_DEPTH:
                return carried
        if isinstance(value, (list, tuple)):
            if where is not None and where.indexes:
                indexes = dict(zip(where.indexes, where.kinds))
                return [encode(item, depth + 1, where=indexes.get(index)) for index, item in enumerate(value)]
        elif isinstance(value, Mapping) and (copies or (where is not None and where.key is not None)):
            return {(name := str(key)): encode_entry(name, item, depth + 1, copies, where)
                    for key, item in value.items()}
        return jsonable(value, depth=depth)

    def encode_entry(name: str, value: Any, depth: int, copies: bool, where: _Kind | None) -> Any:
        if copies:
            spelling = _exact_str(name)
            if spelling in _INFO_OBSERVATION_KEYS:
                return encode(value, depth, where=plan.kind)
            if spelling == _INFO_NESTED_KEY:
                return encode(value, depth, copies=True)
        return encode(value, depth, where=where.key if where is not None else None)

    return encode(info, 0, copies=True)


def _restore_info_rows(node: Any) -> Any:
    """Expand any carried arrays that the world read did not publish as descriptors."""

    carried = _carried(node)
    if carried is not None:
        return _rows(carried.raw, carried.shape)
    if type(node) is dict:
        for key, value in node.items():
            replacement = _restore_info_rows(value)
            if replacement is not value:
                node[key] = replacement
    elif type(node) is list:
        for index, value in enumerate(node):
            node[index] = _restore_info_rows(value)
    return node


def native_frame_bytes(value: Any, shape: tuple[int, ...]) -> bytes | None:
    """C-order bytes of a NumPy ``uint8`` ndarray of ``shape``, or None.

    ``ndarray.tobytes(order="C")`` matches ``tolist`` for a uint8 array,
    including a Fortran-ordered, sliced or read-only one. A list of lists, a
    wrong dtype, a wrong shape and any object that is not an ndarray return
    None: those stay on the JSON route. The two routes are equal wherever this
    returns bytes, because main's encoder would publish those bytes as the
    well-formed ``{"values": ...}`` node.
    """

    numpy = sys.modules.get("numpy")
    if numpy is None or type(value) is not getattr(numpy, "ndarray", None):
        # Exactly numpy.ndarray: a subclass, or a class that only carries the
        # name, may answer ``tolist`` differently from the bytes it holds.
        return None
    if _dtype_name(getattr(value, "dtype", None)) != "uint8":
        return None
    value_shape = getattr(value, "shape", None)
    if value_shape is None:
        return None
    try:
        got = tuple(int(axis) for axis in value_shape)
    except (TypeError, ValueError):
        return None
    if got != tuple(shape):
        return None
    tobytes = getattr(value, "tobytes", None)
    if not callable(tobytes):
        return None
    try:
        raw = tobytes(order="C")
    except (TypeError, ValueError, BufferError):
        return None
    if isinstance(raw, bytearray):
        raw = bytes(raw)
    if isinstance(raw, memoryview):
        raw = raw.tobytes()
    if type(raw) is not bytes or len(raw) != _element_count(shape):
        return None
    return raw


def _png_bound(nbytes: int, height: int) -> int:
    """zlib compressBound of the filtered rows plus the fixed PNG framing."""

    raw = nbytes + height
    return raw + (raw >> 12) + (raw >> 14) + (raw >> 25) + 13 + 57


def _interleaved_rows(data: bytes, height: int, width: int, channels: int) -> Iterator[bytes]:
    """Read the transposed HWC pixels one row at a time from C-order CHW bytes."""

    plane_size = height * width
    for row_start in range(0, plane_size, width):
        row = bytearray(width * channels)
        for channel in range(channels):
            start = channel * plane_size + row_start
            row[channel::channels] = data[start:start + width]
        yield bytes(row)


def _png_bytes(data: bytes, shape: tuple[int, ...], max_bytes: int) -> tuple[bytes, int, int]:
    """Lossless PNG from native C-order bytes. Single-channel frames are greyscale."""

    png_shape = _png_shape(shape)
    height, width = png_shape[:2]
    channels = 1 if len(png_shape) == 2 else png_shape[2]
    color = 0 if channels == 1 else _PNG_COLOR[channels]
    if channels > 1 and png_shape != shape:
        rows = _interleaved_rows(data, height, width, channels)
    else:
        stride = width * channels
        rows = (data[index:index + stride] for index in range(0, height * stride, stride))
    encoded = encode_png_rows(width, height, 8, color, rows, max_bytes=max_bytes)
    return encoded, width, height


def _render_input_schema(names: list[str]) -> dict[str, Any]:
    """Published input of ``cap.world.render.v1``. The camera is a plain string.

    ``width`` and ``height`` stay the class range. The bridge rejects a size
    other than the frame's own; it does not resample.
    """

    return {
        "type": "object",
        "properties": {
            "camera": {
                "type": "string",
                "default": names[0],
                "maxLength": 64,
                "description": "Which frame to encode. Omitted means the default camera.",
            },
            "width": {
                "type": "integer",
                "minimum": 1,
                "maximum": 8192,
                "x-mhs-unit": "1",
                "description": "Frame width in pixels. Must be the frame's own width; this bridge does not resample.",
            },
            "height": {
                "type": "integer",
                "minimum": 1,
                "maximum": 8192,
                "x-mhs-unit": "1",
                "description": "Frame height in pixels. Must be the frame's own height; this bridge does not resample.",
            },
            "format": {
                "type": "string",
                "enum": ["png"],
                "default": "png",
                "description": "Image encoding. Only png is served.",
            },
        },
        "required": ["width", "height"],
        "additionalProperties": False,
    }


class _ObservationRequired(signals.DriverSignal, MHSError):
    """No frame yet, or the current observation is not a well-formed frame.

    ``make_mhs_error`` is a failed receipt. The behaviour gate treats a failed
    ``MHS.DEVICE.PRECONDITION_UNMET`` as ``G6.NOT_COMPLETED`` and a rejected
    one as the warning ``G6.NOT_EXERCISED``. Render before a usable frame
    changes nothing, so it is the warning.
    """

    receipt_status = "rejected"

    def __init__(self, message: str) -> None:
        MHSError.__init__(
            self,
            "MHS.DEVICE.PRECONDITION_UNMET",
            message,
            {"retryable": True},
        )
        self.native_code = None

    def details(self) -> dict[str, Any]:
        return {}


def _owns_native(method):
    """Retain the environment across a complete synchronous native entry point."""
    @wraps(method)
    def owned(self, *args, **kwargs):
        with self._native_admission():
            return method(self, *args, **kwargs)
    return owned


def _registry_holding(env_id: str) -> Any:
    """The already-imported ``gymnasium`` or legacy ``gym`` module whose registry holds ``env_id`` (gymnasium first)."""
    for name in ("gymnasium", "gym"):
        module = sys.modules.get(name)
        registry = getattr(getattr(module, "envs", None), "registry", None)
        if registry is None:
            continue
        specs = getattr(registry, "env_specs", registry)   # gym <= 0.21 keeps the specs in EnvRegistry.env_specs
        try:
            if env_id in specs:
                return module
        except TypeError:
            continue
    return None


class GymnasiumBridge(Bridge):
    """Bridge a Gymnasium environment onto the ``cap.world.*`` classes."""

    bridge_kind = "gymnasium"
    bridge_id = "mhs.bridge.gymnasium"
    #: Tests replace this to see that a PNG is encoded only after both preflights.
    _png_bytes = staticmethod(_png_bytes)

    def __init__(
        self,
        *,
        env: Any = None,
        env_id: str | None = None,
        env_spec: Mapping[str, Any] | None = None,
        seed: int | None = None,
        render_mode: str | None = None,
        device_id: str | None = None,
        max_steps: int = 1_000_000,
        modules: Mapping[str, Any] | None = None,
        autoreset: bool = False,
        max_ticks: int = 10_000,
        env_origin: str | None = None,
        action_space_ref: str | None = None,
        timing: Mapping[str, Any] | None = None,
        checkpoint: Mapping[str, Any] | None = None,
        asynchronous: Mapping[str, Any] | None = None,
        dm_env: Mapping[str, Any] | None = None,
        process: Mapping[str, Any] | None = None,
        host: Any = None,
        frame_min_samples: int = _DEFAULT_FRAME_MIN_SAMPLES,
    ):
        super().__init__(device_id=device_id)
        self._lifecycle = threading.Lock()
        #: The e-stop epoch at which the running call() was admitted (per serving thread).
        self._admitted = threading.local()
        self._native_owners = 0
        self._cleanup_started = False
        self._cleanup_done = threading.Event()
        self.bridge_id = f"mhs.bridge.gymnasium:{env_id or (env_spec or {}).get('module', '?')}"
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
            raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", "seed must be a non-negative integer",
                                 {"retryable": False})
        if action_space_ref is not None and (not isinstance(action_space_ref, str) or not action_space_ref.strip()
                                             or len(action_space_ref) > 500):
            raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                 "action_space_ref must be a reference such as path/in/clone.py:88",
                                 {"retryable": False})
        if type(frame_min_samples) is not int or not 1 <= frame_min_samples <= _MAX_FRAME_MIN_SAMPLES:
            raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                 "frame_min_samples must be a positive integer not above 16384",
                                 {"retryable": False})
        self._frame_min_samples = frame_min_samples
        self._env = env
        # a pre-built env is not known to be upstream code: env_origin says what it is
        self._prebuilt = env is not None
        self._env_origin = env_origin
        self._action_space_ref = action_space_ref
        self._env_id = env_id
        self._env_spec = dict(env_spec or {})
        self._configured_seed = seed
        self._seed: int | None = seed
        self._pending_seed: int | None = None
        self._render_mode = render_mode
        self._max_steps = int(max_steps)
        self._max_ticks = int(max_ticks)
        self.autoreset = bool(autoreset)
        self._tick = 0
        self._episode = 0
        self._total_steps = 0
        self._terminated = False
        self._truncated = False
        self._last_reward: float | None = None
        self._last_observation: Any = None
        self._restored_observation: dict[str, Any] | None = None
        #: The frame decision (``_Frames``), made by :meth:`_decide_frame_world` for the environment it
        #: names. None until an environment has been classified, and again once it is closed.
        self._frames: _Frames | None = None
        #: Held only around a few readings and assignments of the decision's own attributes (never
        #: around the opening of an environment, native work, an allocation, a reading of the
        #: environment or anything that calls out): a check and the store that follows it are one
        #: step, and nothing is stored once the bridge has released its environment. It is
        #: re-entrant, so a finaliser that runs on the holding thread and touches the bridge cannot
        #: block on it; such a call finds the lock owned by its own thread and only reads.
        self._frames_lock = threading.RLock()
        self._frames_released = False
        #: What :meth:`serves_frames` answers after close: the decision in force when the bridge closed.
        self._served_frames = False
        self._checkpoint = None
        self._checkpoint_fault: str | None = None
        self._restore_admission_epoch: int | None = None
        self._restore_stop_check = None
        #: The reviewed reason of an explicit per-backend checkpoint opt-out ({"profile": "none"}).
        self._checkpoint_opt_out: str | None = None
        if checkpoint is not None:
            from .gym_checkpoint import JsonCheckpoint, checkpoint_opt_out
            try:
                if isinstance(checkpoint, Mapping) and checkpoint.get("profile") == "none":
                    self._checkpoint_opt_out = checkpoint_opt_out(checkpoint)
                else:
                    self._checkpoint = JsonCheckpoint.resolve(checkpoint)
            except ValueError as exc:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", str(exc), {"retryable": False}) from exc
        self._last_info: dict[str, Any] = {}
        self._modules = modules
        #: Native reset keywords: None keeps the legacy Gymnasium/gym behaviour (seed, options and the
        #: legacy ``env.seed()`` fallback); a tuple is an explicit, reviewed signature with no fallback.
        self._reset_kwargs: tuple[str, ...] | None = None
        self._async = None
        self._owned_loop = None
        self._async_fault: str | None = None
        self._stop_unconfirmed: str | None = None
        #: Monotonic id of the latest stop attempt (e-stop or close). A commit
        #: whose id is older does not clear or replace ``_stop_unconfirmed``.
        self._stop_generation = 0
        self._stop_state = threading.Lock()
        #: Bridge-level e-stop latch. Independent of the endpoint's cancel event
        #: and of ``safety_status`` (a confirmed stop still reports no unconfirmed
        #: failure; effectful calls stay refused until safety reset).
        self._estop_latched = False
        #: E-stop calls that have set the latch and have not returned. Reset
        #: refuses while this is non-zero. The count moves only under
        #: ``_stop_state`` and is never held across native I/O.
        self._stop_paths_pending = 0
        self._close_outcome: str | None = None
        self._dm_env = None
        #: An isolated simulator host (isolated_process_v1): the profile, and the host itself (never recorded by the
        #: gate: ``env`` is the host as the gate sees it; this reference is only read for state and the safety path).
        self._process = None
        self._host = None
        self._host_fault: str | None = None
        if process is not None:
            from .sim_host import ProcessHost, ProcessProfile, ProcessProfileError
            if (timing is not None or self._checkpoint is not None or asynchronous is not None
                    or dm_env is not None):
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "isolated_process_v1 does not combine with physics timing, JSON checkpoints, "
                                     "the asynchronous profile or the dm_env profile", {"retryable": False})
            if not isinstance(host, ProcessHost) or env is None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "isolated_process_v1 needs its ProcessHost (a GymnasiumDriver process backend)",
                                     {"retryable": False})
            try:
                self._process = ProcessProfile.resolve(process)
            except ProcessProfileError as exc:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", f"invalid isolated-process profile: {exc}",
                                     {"retryable": False}) from exc
            if self._process != host.profile:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "the host was built from another isolated-process profile", {"retryable": False})
            self._host = host
            self._reset_kwargs = self._process.reset_kwargs
        if asynchronous is not None:
            from .gym_async import AsyncProfile, AsyncProfileError, OwnedLoop
            if timing is not None or self._checkpoint is not None or dm_env is not None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "asyncio_owned_loop_v1 does not combine with physics timing, JSON "
                                     "checkpoints or the dm_env profile", {"retryable": False})
            try:
                self._async = AsyncProfile.resolve(asynchronous)
            except AsyncProfileError as exc:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", f"invalid asynchronous profile: {exc}",
                                     {"retryable": False}) from exc
            self._reset_kwargs = self._async.reset_kwargs
            self._owned_loop = OwnedLoop(name=f"mhs-gym-owned-{(device_id or 'env').rsplit('/', 1)[-1]}"[:60])
            self._owned_loop.add_listener(self._on_owned_settled)
        if dm_env is not None:
            from .dm_env_adapter import DmEnvAdapter, DmEnvError, DmEnvProfile
            if timing is not None or self._checkpoint is not None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "dm_env_v1 does not combine with physics timing or JSON checkpoints",
                                     {"retryable": False})
            if env is None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "dm_env_v1 needs a pre-built dm_env environment (a backend factory)",
                                     {"retryable": False})
            try:
                self._dm_env = DmEnvProfile.resolve(dm_env)
                self._env = DmEnvAdapter(env, self._dm_env)
            except DmEnvError as exc:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", f"invalid dm_env environment: {exc}",
                                     {"retryable": False}) from exc
            self._reset_kwargs = ()
        # A pre-built in-process environment is classified after dm_env wrapping, before
        # ``_checkpoint_access``. A hosted environment is classified in ``_ensure_env`` after startup.
        if self._env is not None and self._host is None:
            self._decide_frame_world()
        self._gym: Any = None
        self._step_limits: _limits.EffectiveLimits | None = None
        self._physics_timing = None
        self._timing_fault: str | None = None
        self._timing_last_clock: float | None = None
        if timing is not None:
            from .simulation_timing import PhysicsTiming
            try:
                self._physics_timing = PhysicsTiming.resolve(timing, self._env_attr)
                self._timing_last_clock = self._physics_timing.sample(self._env_attr)
                if min(self._max_ticks, 10000) < self._physics_timing.decimation:
                    raise ValueError("max_ticks is smaller than one control period")
            except Exception as exc:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", f"invalid physics timing: {exc}",
                                     {"retryable": False}) from exc

        if self._checkpoint is not None:
            self._checkpoint_access()  # callable paths are required; no native getter is invoked here

    @contextmanager
    def _native_admission(self):
        # This short lifecycle lock never covers native code or the mutation
        # lock. Closing fences new admissions immediately, including callers
        # waiting for another owned native call to finish.
        with self._lifecycle:
            self.ensure_open()
            self._native_owners += 1
        try:
            yield
        finally:
            with self._lifecycle:
                self._native_owners -= 1
                cleanup = self._claim_cleanup()
            if cleanup:
                threading.Thread(target=self._cleanup_native, name="mhs-gym-close", daemon=True).start()

    def _claim_cleanup(self) -> bool:
        # Called only with _lifecycle held. An unsupported completion object
        # may still own hidden work after its synchronous call returns. This
        # profile cannot establish its termination, so cannot close its env.
        if (not self._closed or self._native_owners or self._checkpoint_fault
                or self._cleanup_started):
            return False
        if self._owned_loop is not None and self._owned_loop.owns_any():
            # Owned remote work has not settled: closing the environment now could
            # race it. Cleanup is retried when it settles (_on_owned_settled).
            self._close_outcome = "deferred: native work still owned"
            return False
        self._cleanup_started = True
        return True

    def _on_owned_settled(self) -> None:
        # Runs on the owned loop thread: never block it. A deferred close resumes elsewhere.
        if self._closed and not self._cleanup_started:
            threading.Thread(target=self._retry_cleanup, name="mhs-gym-close-retry", daemon=True).start()

    def _retry_cleanup(self) -> None:
        with self._lifecycle:
            cleanup = self._claim_cleanup()
        if cleanup:
            self._cleanup_native()

    def _cleanup_native(self) -> None:
        if self._owned_loop is not None:
            self._cleanup_owned()
            return
        if self._host is not None:
            # Bounded and exactly once: stop, a world call in flight, env.close in the host, the host's exit.
            # The generation keeps an in-flight e-stop from clearing a failure this close records.
            generation = self._open_stop_attempt()
            try:
                self._close_outcome = self._host.close()
            except Exception as exc:  # noqa: BLE001 - close never claims native success
                self._close_outcome = f"unsettled: the host close raised {type(exc).__name__}"
            finally:
                if self._close_outcome != "settled":
                    self._commit_stop_attempt(generation, (self._close_outcome or "host close unsettled")[:300])
                self._release_frames()
                self._env = None
                super().close()
                self._cleanup_done.set()
            return
        try:
            env = self._env
            if env is not None:
                close = getattr(env, "close", None)
                if callable(close):
                    close()
        except Exception:  # noqa: BLE001 - close never claims native success
            pass
        finally:
            self._release_frames()
            self._env = None
            super().close()
            self._cleanup_done.set()

    # -- asynchronous environments (asyncio_owned_loop_v1) ----------------------
    def _cleanup_owned(self) -> None:
        """Exactly-once settled close on the owned loop; deferred while native work is owned."""
        while True:
            outcome = self._close_owned(self._env)
            if not outcome.startswith("deferred"):
                break
            with self._lifecycle:
                # Retried by _on_owned_settled; re-check here in case it settled in between.
                self._cleanup_started = False
                self._close_outcome = outcome
                retry = self._claim_cleanup()
            if not retry:
                return
        self._close_outcome = outcome
        if outcome == "settled":
            self._release_frames()
            self._env = None
            Bridge.close(self)
            self._cleanup_done.set()
        # Otherwise the owned loop still holds native close/stop work: cleanup is not claimed complete.

    def _close_owned(self, env: Any) -> str:
        """Remote stop (when declared), then env.close(), then loop shutdown -- all bounded; never raises."""
        from .gym_async import OwnedBusy, OwnedTimeout, resolve_path
        loop, profile = self._owned_loop, self._async
        # Supersede any in-flight e-stop: its confirmation must not clear a failure this close records.
        generation = self._open_stop_attempt()
        notes: list[str] = []
        if env is not None:
            if profile.remote_stop is not None:
                try:
                    stop = resolve_path(env, profile.remote_stop)
                    loop.run("remote_stop", stop, expect="any", timeout_s=profile.stop_timeout_s, stop=True)
                except (OwnedTimeout, OwnedBusy):
                    self._commit_stop_attempt(generation, "the remote stop before close is still owned")
                    return "deferred: the remote stop before close is still owned"
                except Exception as exc:  # noqa: BLE001 - recorded; the environment is closed anyway
                    self._commit_stop_attempt(
                        generation, f"remote stop before close raised {type(exc).__name__}")
                    notes.append(f"remote stop before close raised {type(exc).__name__}")
            close = getattr(env, "close", None)
            if callable(close):
                try:
                    loop.run("close", close, expect="any", timeout_s=profile.close_timeout_s)
                except OwnedBusy:
                    return "deferred: native work is still owned"
                except OwnedTimeout:
                    return (f"unsettled: env.close did not return within {profile.close_timeout_s:g} s; "
                            "the owned loop keeps running it")
                except Exception as exc:  # noqa: BLE001 - close never claims native success
                    notes.append(f"env.close raised {type(exc).__name__}")
        state = loop.shutdown(profile.close_timeout_s)
        if state == "owned":
            return "deferred: native work is still owned"
        if state == "timed_out":
            notes.append(f"the owned loop did not stop within {profile.close_timeout_s:g} s")
        return "settled" if not notes else "unsettled: " + "; ".join(notes)

    def _effects_latched(self) -> bool:
        with self._stop_state:
            return self._estop_latched

    def _stop_path_is_pending(self) -> bool:
        with self._stop_state:
            return self._stop_paths_pending > 0

    def _refuse_pending_stop(self) -> None:
        """Refuse a safety reset while an e-stop that latched the bridge has not answered.

        The mark is set in the same ``_stop_state`` section as the latch, before any native
        stop, and cleared only after that ``estop`` call returns. Reset must not unfence a
        host or clear the latch in that gap: the attempt can still fail, or confirm, after
        a direct caller has resumed the world.
        """
        if not self._stop_path_is_pending():
            return
        raise make_mhs_error(
            "MHS.SAFETY.RESET_REFUSED",
            "the stop path of the last e-stop is still running (the native e-stop "
            "has not answered); wait for it to answer before reset",
            {"retryable": False, "details": {"reason": "stop_path_pending", "latched": True}},
        )

    def _open_stop_attempt(self) -> int:
        """Take the next stop-attempt id. An older attempt can no longer publish."""
        with self._stop_state:
            self._stop_generation += 1
            return self._stop_generation

    def _commit_stop_attempt(self, generation: int, unconfirmed: str | None) -> bool:
        """Publish this attempt's stop outcome only while it is still the latest.

        ``unconfirmed`` None clears the failure flag (this attempt confirmed).
        A slower attempt must not clear, or replace, a newer attempt's record.
        Returns False when a newer attempt has already started.
        """
        with self._stop_state:
            if generation != self._stop_generation:
                return False
            self._stop_unconfirmed = unconfirmed
            return True

    def _world_fence_exception(self, message: str) -> BaseException | None:
        """An exception when this admission must not dispatch a world call, else None.

        The endpoint's cancel event, and an e-stop that landed after admission,
        both raise :class:`signals.Cancelled` (the owned-loop guard's contract).
        A call admitted while the bridge latch is already engaged raises
        ``MHS.SAFETY.ESTOP_ENGAGED``. Neither path dispatches native work.
        """
        context = getattr(self._admitted, "context", None)
        epoch = getattr(self._admitted, "epoch", None)
        if (context is not None and context.cancelled()) or (epoch is not None and self.estop_epoch != epoch):
            return signals.Cancelled(message)
        if self._effects_latched():
            return make_mhs_error(
                "MHS.SAFETY.ESTOP_ENGAGED",
                "the call was not executed: the e-stop latch is engaged",
                {"retryable": False, "details": {"preempted_by_estop": True}},
            )
        return None

    def _raise_world_fence(self, message: str) -> None:
        fence = self._world_fence_exception(message)
        if fence is not None:
            raise fence

    def _native_invoke(self, kind: str, fn: Any) -> Any:
        """Call one native entry point: directly, or on the owned loop within its declared bound.

        Owned-loop outcomes become bridge errors marked ``mhs_bridge_outcome`` so
        callers never re-label them as native failures.
        """
        if self._host is not None:
            return self._host_invoke(kind, fn)
        loop = self._owned_loop
        if loop is None:
            return fn()
        from .gym_async import OwnedBusy, OwnedTimeout, ProfileViolation
        profile = self._async
        expect = profile.step if kind == "step" else profile.reset if kind == "reset" else "any"
        timeout = (profile.step_timeout_s if kind == "step" else profile.reset_timeout_s if kind == "reset"
                   else profile.close_timeout_s)
        epoch = getattr(self._admitted, "epoch", None)
        context = getattr(self._admitted, "context", None)

        def guard() -> None:
            # Under the owned loop's lock: no world call is dispatched after an e-stop engaged or after the
            # operation was cancelled. The epoch covers a direct caller with no cancel event; the latch
            # covers a call that itself started after the e-stop.
            if (epoch is not None and self.estop_epoch != epoch) or (context is not None and context.cancelled()):
                refused = signals.Cancelled(f"an e-stop or cancellation preceded dispatch of the native {kind}")
                refused.mhs_bridge_outcome = True
                raise refused
            if self._effects_latched():
                refused = make_mhs_error(
                    "MHS.SAFETY.ESTOP_ENGAGED",
                    f"the native {kind} was not executed: the e-stop latch is engaged",
                    {"retryable": False, "details": {"preempted_by_estop": True}},
                )
                refused.mhs_bridge_outcome = True
                raise refused

        try:
            return loop.run(kind, fn, expect=expect, timeout_s=timeout,
                            guard=guard if kind in ("step", "reset") else None)
        except OwnedBusy as exc:
            error = BridgeBusy(f"earlier native {exc.owned.get('kind')} is still owned; nothing was dispatched",
                               {"details": {"owned": exc.owned}})
        except OwnedTimeout as exc:
            self._async_fault = (f"native {kind} outcome unknown: it did not settle within {timeout:g} s and "
                                 "stays owned until it settles; an explicit world reset is then required")
            error = make_mhs_error("MHS.OUTCOME.UNKNOWN", f"{exc}; it was not cancelled locally",
                                   {"retryable": False, "details": {"may_have_effect": True, "owned": True}})
        except ProfileViolation as exc:
            self._async_fault = f"asynchronous profile violated: {exc}"
            error = make_mhs_error("MHS.DEVICE.FAULTED", str(exc), {"retryable": False})
        error.mhs_bridge_outcome = True
        raise error

    def _estop_owned(self) -> dict[str, Any]:
        """E-stop of an asynchronous environment: declared remote stop, probe, settlement -- or an honest outcome."""
        from .gym_async import OwnedBusy, OwnedTimeout, resolve_path
        loop, profile = self._owned_loop, self._async
        generation = self._open_stop_attempt()

        def unknown(reason: str, details: Mapping[str, Any] | None = None) -> Exception:
            return make_mhs_error("MHS.OUTCOME.UNKNOWN", "safe state is unverified: " + reason,
                                  {"retryable": False, "details": {"safe_state_achieved": False, **dict(details or {})}})

        def fail(reason: str, details: Mapping[str, Any] | None = None, exc: BaseException | None = None) -> None:
            # A newer attempt owns the flag: keep its record and still fail this one.
            self._commit_stop_attempt(generation, reason)
            error = unknown(reason, details)
            if exc is None:
                raise error
            raise error from exc

        if profile.remote_stop is None:
            owned = loop.owned() or loop.owned_stop()
            if owned is not None:
                raise unknown(f"no remote stop is declared and native {owned['kind']} is still owned", {"owned": owned})
            return {}
        if self._closed and self._cleanup_started:
            if self._close_outcome == "settled":
                return {}
            raise unknown(f"the environment is closing ({self._close_outcome or 'cleanup running'})")
        env = self._env
        if env is None:
            return {}   # never constructed: no native work ever ran
        try:
            stop = resolve_path(env, profile.remote_stop)
            probe = resolve_path(env, profile.stop_probe) if profile.stop_probe else None
        except Exception as exc:  # noqa: BLE001 - an unresolved stop is no stop
            fail(f"declared remote stop unavailable ({type(exc).__name__})", exc=exc)
        earlier = loop.current_stop()
        if earlier is not None:
            # One stop at a time: wait (bounded) for an earlier stop or probe, then stop afresh.
            try:
                loop.wait(earlier, profile.stop_timeout_s)
            except OwnedTimeout:
                fail("an earlier remote stop or probe is still owned", {"owned_stop": loop.owned_stop()})
            except Exception:  # noqa: BLE001 - it settled; a fresh stop follows
                pass
        try:
            loop.run("remote_stop", stop, expect="any", timeout_s=profile.stop_timeout_s, stop=True)
        except (OwnedTimeout, OwnedBusy) as exc:
            fail(f"the remote stop did not run within {profile.stop_timeout_s:g} s "
                 "(it stays queued on the owned loop)", {"owned": loop.owned()}, exc)
        except Exception as exc:  # noqa: BLE001
            fail(f"the remote stop raised {type(exc).__name__}", exc=exc)
        if probe is not None:
            try:
                confirmed = loop.run("stop_probe", probe, expect="any", timeout_s=profile.stop_timeout_s, stop=True)
            except Exception as exc:  # noqa: BLE001
                fail(f"the stop probe did not answer ({type(exc).__name__})", exc=exc)
            if confirmed is not True:
                fail(f"the stop probe returned {type(confirmed).__name__} {confirmed!r}"[:200])
        if not loop.wait_idle(profile.settle_timeout_s):
            owned = loop.owned()
            fail(f"owned native {owned['kind'] if owned else 'work'} did not settle within "
                 f"{profile.settle_timeout_s:g} s after the remote stop", {"owned": owned})
        if not self._commit_stop_attempt(generation, None):
            # A newer e-stop or close already recorded its own outcome. Do not claim this one confirmed.
            raise unknown("a newer stop attempt superseded this confirmation")
        return {"remote_stop": profile.remote_stop, "stop_probe": profile.stop_probe,
                "confirmed": probe is not None}

    def async_status(self) -> dict[str, Any] | None:
        """Diagnostics of the owned loop; readable after close (no native admission)."""
        if self._async is None:
            return None
        return {**self._async.descriptor(), **self._owned_loop.describe(), "fault": self._async_fault,
                "stop_unconfirmed": self._stop_unconfirmed, "close": self._close_outcome}

    # -- isolated simulator host (isolated_process_v1) --------------------------------------------------------------
    def _host_invoke(self, kind: str, fn: Any) -> Any:
        """One world call in the simulator host, within its bound; host outcomes become bridge errors.

        ``fn`` is ``env.step``/``env.reset`` of the host (as the gate records it) with its arguments; it receives
        the dispatch guard, which the host runs under its send lock immediately before the request is written.
        """
        from .sim_host import ChildCallError, HostAfterEffect, HostBusy, HostFenced, HostTimeout, HostUnavailable
        epoch = getattr(self._admitted, "epoch", None)
        context = getattr(self._admitted, "context", None)

        def guard() -> None:
            # No world call is sent after an e-stop engaged or after the operation was cancelled.
            # The epoch covers a direct caller with no cancel event; the latch covers a call that
            # itself started after the e-stop.
            if (epoch is not None and self.estop_epoch != epoch) or (context is not None and context.cancelled()):
                refused = signals.Cancelled(f"an e-stop or cancellation preceded dispatch of the native {kind}")
                refused.mhs_bridge_outcome = True
                raise refused
            if self._effects_latched():
                refused = make_mhs_error(
                    "MHS.SAFETY.ESTOP_ENGAGED",
                    f"the native {kind} was not executed: the e-stop latch is engaged",
                    {"retryable": False, "details": {"preempted_by_estop": True}},
                )
                refused.mhs_bridge_outcome = True
                raise refused

        try:
            return fn(guard=guard)
        except HostFenced as exc:
            error = signals.Cancelled(f"{exc}; nothing reached the environment")
        except HostBusy as exc:
            error = BridgeBusy(f"earlier simulator host {exc.owned.get('op')} is still owned; nothing was sent",
                               {"details": {"owned": exc.owned}})
        except HostTimeout as exc:
            if not exc.sent:
                error = BridgeBusy(f"{exc}; nothing was sent", {"details": {"owned": self._host.world_owned()}})
            else:
                self._host_fault = (f"native {kind} outcome unknown: the simulator host did not answer within its "
                                    "bound and it stays owned until it answers; an explicit world reset is then "
                                    "required")
                error = make_mhs_error("MHS.OUTCOME.UNKNOWN", f"{exc}; it was not cancelled",
                                       {"retryable": False, "details": {"may_have_effect": True, "owned": True}})
        except HostAfterEffect as exc:
            self._host_fault = (f"native {kind} ran in the simulator host but its result was lost; an explicit "
                                "world reset is required")
            error = make_mhs_error("MHS.OUTCOME.UNKNOWN", f"{exc}"[:300],
                                   {"retryable": False, "details": {"may_have_effect": True}})
        except HostUnavailable as exc:
            if exc.sent:
                self._host_fault = f"the simulator host ended during native {kind}; its outcome is unknown"
                error = make_mhs_error("MHS.OUTCOME.UNKNOWN", f"{exc}; the {kind} may have taken effect"[:300],
                                       {"retryable": False, "details": {"may_have_effect": True}})
            else:
                error = make_mhs_error("MHS.DEVICE.NOT_READY", f"{exc}"[:300], {"retryable": False})
        except ChildCallError as exc:
            if not exc.exit_requested:
                raise   # the environment raised: the caller reports env.<kind> failed (MHS.DEVICE.FAULTED)
            error = make_mhs_error("MHS.DEVICE.FAULTED",
                                   f"the environment requested interpreter exit during {kind} ({exc}); the simulator "
                                   "host contained it and now accepts only close"[:300], {"retryable": False})
        error.mhs_bridge_outcome = True
        raise error

    def _estop_hosted(self) -> dict[str, Any]:
        """E-stop of a simulator host: fence and stop, settle, stop again, read back -- or an unreached safe state."""
        host, profile, env = self._host, self._process, self._env
        generation = self._open_stop_attempt()

        def unknown(reason: str, details: Mapping[str, Any] | None = None) -> Exception:
            # A newer attempt owns the flag: keep its record and still fail this one.
            self._commit_stop_attempt(generation, reason[:300])
            return make_mhs_error("MHS.OUTCOME.UNKNOWN", "safe state is unverified: " + reason[:300],
                                  {"retryable": False,
                                   "details": {"safe_state_achieved": False, **dict(details or {})}})

        if not host.started:
            return {}   # never started: no environment and no simulator of this host exist
        if (self._closed and self._cleanup_started) or env is None:
            if self._close_outcome == "settled":
                return {}
            raise unknown(f"the simulator host is closing or closed ({self._close_outcome or 'close running'})")
        try:
            first = env.stop()   # fences the host first: no world call is sent from here on
        except Exception as exc:  # noqa: BLE001 - a stop that did not complete is no stop
            raise unknown(f"the simulator stop {profile.stop} did not complete ({type(exc).__name__}: {exc})") from exc
        active = first.get("world_active") if isinstance(first, Mapping) else None
        if active is not False or host.world_owned() is not None:
            # A world call was running when the fence was set: it may undo the stop (a step that unpauses first).
            if not host.wait_world_idle(profile.settle_timeout_s):
                raise unknown(f"a world call running at the stop did not end within {profile.settle_timeout_s:g} s",
                              {"owned": host.world_owned()})
            try:
                env.stop()
            except Exception as exc:  # noqa: BLE001
                raise unknown(f"the repeated simulator stop {profile.stop} did not complete "
                              f"({type(exc).__name__}: {exc})") from exc
        try:
            value = env.readback()
        except Exception as exc:  # noqa: BLE001
            raise unknown(f"the read-back {profile.readback_label} did not answer "
                          f"({type(exc).__name__}: {exc})") from exc
        if not profile.confirms(value):
            raise unknown(f"the read-back {profile.readback_label} returned {value!r}, not "
                          f"{profile.readback_equals!r}")
        if host.world_owned() is not None or not host.alive():
            raise unknown("the simulator host changed state during the stop")
        if not self._commit_stop_attempt(generation, None):
            raise unknown("a newer stop attempt superseded this confirmation")
        return {"stop": profile.stop, "readback": profile.readback_label, "confirmed": True}

    def host_status(self) -> dict[str, Any] | None:
        """Diagnostics of the simulator host; readable after close (no native admission)."""
        if self._host is None:
            return None
        return {**self._host.describe(), "fault": self._host_fault, "stop_unconfirmed": self._stop_unconfirmed,
                "close": self._close_outcome or self._host.close_outcome}

    def _seedable(self) -> bool:
        return self._reset_kwargs is None or "seed" in self._reset_kwargs

    def reset_inputs(self) -> tuple[str, ...]:
        """Reset inputs this environment honours (the legacy default is seed and options)."""
        return ("seed", "options") if self._reset_kwargs is None else tuple(self._reset_kwargs)

    def operating_notes(self) -> list[str]:
        if self._process is not None:
            return self._process.notes()
        if self._async is not None:
            return self._async.notes()
        if self._dm_env is not None:
            return self._dm_env.notes()
        return []

    def checkpoint_opt_out_reason(self) -> str | None:
        return self._checkpoint_opt_out

    def timing_descriptor(self) -> dict[str, Any] | None:
        return self._physics_timing.descriptor() if self._physics_timing is not None else None

    # -- availability ------------------------------------------------------
    @staticmethod
    def available() -> bool:
        for name in ("gymnasium", "gym"):
            try:
                importlib.import_module(name)
                return True
            except ImportError:
                continue
        return False

    def _import_gym(self) -> Any:
        if self._gym is not None:
            return self._gym
        for name in ("gymnasium", "gym"):
            try:
                self._gym = importlib.import_module(name)
                return self._gym
            except ImportError:
                continue
        raise make_mhs_error(
            "MHS.DEVICE.NOT_READY",
            "gymnasium/gym is not installed; the gymnasium bridge cannot open an environment",
            {
                "retryable": False,
                "remediation": "Install gymnasium to use this bridge, or pass a pre-built env object.",
            },
        )

    @_owns_native
    def _ensure_env(self) -> Any:
        self.ensure_open()
        if self._host is not None:
            from .sim_host import HostError
            try:
                self._host.start()   # idempotent; bounded by the profile's start_timeout_s
            except HostError as exc:
                raise make_mhs_error("MHS.DEVICE.NOT_READY", f"{exc}"[:300], {"retryable": False}) from exc
        if self._env is not None:
            self._decide_frame_world()
            return self._env
        if self._modules is not None:  # test injection
            self._env = self._build_env_from_module(self._modules)
            self._decide_frame_world()
            return self._env
        module = self._env_spec.get("module")
        if module:
            self._env = self._build_env_from_module(
                importlib.import_module(str(module)), attr=str(self._env_spec.get("attr", "make")),
                kwargs=self._env_spec.get("kwargs") or {},
            )
            self._decide_frame_world()
            return self._env
        gym = self._import_gym()
        if not self._env_id:
            raise make_mhs_error(
                "MHS.DEVICE.NOT_READY", "gymnasium bridge needs env_id, env_spec or a pre-built env",
                {"retryable": False},
            )
        registering = self._env_spec.get("env_module")
        if registering:
            try:   # the driver's env_module registers env_id when it is imported (gymnasium.register at import time)
                importlib.import_module(str(registering))
            except Exception as exc:  # noqa: BLE001
                raise make_mhs_error(
                    "MHS.DEVICE.NOT_READY", f"import of env_module {str(registering)!r} failed ({type(exc).__name__})",
                    {"retryable": False},
                ) from exc
        if registering:
            # The import registered env_id in gymnasium's registry or, for a legacy environment, in gym's: make it
            # where it was registered (a gymnasium.make of a gym-only id raises NameNotFound).
            gym = _registry_holding(self._env_id) or gym
        kwargs = dict(self._env_spec.get("kwargs") or {})
        if self._render_mode is not None:
            kwargs.setdefault("render_mode", self._render_mode)
        try:
            self._env = gym.make(self._env_id, **kwargs)
        except Exception as exc:  # noqa: BLE001
            raise make_mhs_error(
                "MHS.DEVICE.NOT_READY", f"gym.make({self._env_id!r}) failed ({type(exc).__name__})",
                {"retryable": False},
            ) from exc
        self._decide_frame_world()
        return self._env

    def _build_env_from_module(self, module: Any, *, attr: str = "make", kwargs: Mapping[str, Any] | None = None) -> Any:
        factory = getattr(module, attr, None)
        if callable(factory):
            return factory(**dict(kwargs or {}))
        raise make_mhs_error(
            "MHS.DEVICE.NOT_READY", f"env factory {attr!r} is absent from the injected module", {"retryable": False}
        )

    @_owns_native
    def _env_attr(self, name: str) -> Any:
        """``name`` through ``get_wrapper_attr``, then ``unwrapped``, then the env itself."""

        env = self._ensure_env()
        getter = getattr(env, "get_wrapper_attr", None)
        if callable(getter):
            try:
                return getter(name)
            except AttributeError:
                pass
        unwrapped = getattr(env, "unwrapped", None)
        if unwrapped is not None and hasattr(unwrapped, name):
            return getattr(unwrapped, name)
        return getattr(env, name, None)

    @_owns_native
    def _checkpoint_access(self) -> tuple[Any, Any]:
        if self._checkpoint is None:
            raise make_mhs_error(
                "MHS.CAPABILITY.NOT_BOUND",
                "protocol snapshots require an explicit json_state_v1 checkpoint profile; "
                "declare snapshot_restore=false or configure a source-backed JSON getter/setter",
                {"retryable": False})
        try:
            return self._checkpoint.access(self._ensure_env())
        except Exception as exc:
            raise make_mhs_error("MHS.DEVICE.NOT_READY", f"checkpoint methods unavailable: {exc}",
                                 {"retryable": False}) from exc

    @property
    def estop_native(self) -> str | None:
        """The declared stop of a simulator host or an asynchronous environment (``None``: software latch only)."""
        if self._process is not None:
            return self._process.stop
        return self._async.remote_stop if self._async is not None else None

    @property
    def snapshot_supported(self) -> bool:
        """Configured protocol support, not a claim about hidden native state/RNG.

        A recognised frame has already dropped the checkpoint profile, so this
        is false for a frame world.
        """

        return self._checkpoint is not None

    # -- spaces ------------------------------------------------------------
    @property
    @_owns_native
    def action_space(self) -> Any:
        if self._frames_reentered():
            return None
        return getattr(self._ensure_env(), "action_space", None)

    @property
    @_owns_native
    def observation_space(self) -> Any:
        return getattr(self._ensure_env(), "observation_space", None)

    def _field_schema(self, space: Any, depth: int = 0, prefix: str = "",
                      *, refuse_unknown: bool = False, legacy: bool = False) -> dict[str, Any]:
        kind = _space_kind(space)
        if kind == "dict":
            if depth >= _MAX_SPACE_DEPTH:
                return {"not": {}}   # too deep to bound member by member: refuse, never pass unbounded
            properties = self._dict_properties(space, depth + 1, prefix, legacy=legacy)
            return {"type": "object", "properties": properties, "required": sorted(properties),
                    "additionalProperties": False}
        if kind == "tuple":
            if legacy:
                count = len(space.spaces)
                return {"type": "array", "minItems": count, "maxItems": count}
            if depth >= _MAX_SPACE_DEPTH:
                return {"not": {}}   # same depth limit as a Dict: refuse, never pass the element unbounded
            # Only a Tuple element the bridge does not know is ``{"not": {}}``.
            # A described action never reaches that element: an unknown space
            # publishes the whole action as an undescribed Tuple instead.
            elements = [self._field_schema(sub, depth + 1, f"{prefix}[{index}]", refuse_unknown=True)
                        for index, sub in enumerate(space.spaces)]
            return _tuple_array_schema(elements)
        if kind == "discrete":
            low, high = _discrete_range(space)
            return {"type": "integer", "minimum": low, "maximum": high}
        if kind == "text":
            schema = {"type": "string", "minLength": space.min_length, "maxLength": space.max_length}
            charset = space.character_set
            # A surrogate cannot appear in canonical JSON. Leave charset validation to the environment.
            if charset is None or any("\ud800" <= char <= "\udfff" for char in charset):
                return schema
            if charset:
                # Reject a disallowed character even at the end of the string.
                chars = "".join("\\" + char if char in "\\^-[]" else char for char in sorted(charset))
                schema["not"] = {"pattern": f"[^{chars}]"}
            else:
                schema["const"] = ""
            return schema
        if kind == "box":
            count = _box_count(space)
            # Only a space that says so (the dm_env adapter's integer-dtype specs) publishes integer items.
            item_type = "integer" if getattr(space, "mhs_integer_values", False) is True else "number"
            return {"type": "array", "items": {"type": item_type}, "minItems": count, "maxItems": count}
        if kind == "multidiscrete":
            lows, _highs = _multidiscrete_range(space)
            items: dict[str, Any] = {"type": "integer"}
            if lows:
                items["minimum"] = min(lows)
            return {"type": "array", "items": items, "minItems": len(lows), "maxItems": len(lows)}
        if kind == "multibinary":
            count = int(_box_count(space) or space.n)
            return {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 1},
                    "minItems": count, "maxItems": count}
        if legacy:
            return {}
        return {"not": {}} if refuse_unknown else {}

    def _dict_properties(self, space: Any, depth: int = 0, prefix: str = "action", *,
                         legacy: bool = False) -> dict[str, Any]:
        properties = {}
        for alias, native_key, sub in _dict_items(space, prefix, depth, legacy=legacy):
            field = self._field_schema(sub, depth, f"{prefix}.{alias}", legacy=legacy)
            if alias != native_key:
                field = dict(field)
                field["description"] = "Native action key: " + json.dumps(native_key, ensure_ascii=True) + "."
            properties[alias] = field
        return properties

    def _main_action_schema(self) -> dict[str, Any]:
        """The action schema of an undescribed Tuple, including its Dict siblings."""

        space = self.action_space
        kind = _space_kind(space)
        if kind == "discrete":
            low, high = _discrete_range(space)
            properties = {"index": {"type": "integer", "minimum": low, "maximum": high}}
            return {"type": "object", "properties": properties, "required": ["index"], "additionalProperties": False}
        if kind in ("box", "multidiscrete", "multibinary"):
            return {"type": "object", "properties": {"values": self._field_schema(space, legacy=True)},
                    "required": ["values"], "additionalProperties": False}
        if kind == "dict":
            properties = self._dict_properties(space, legacy=True)
            return {"type": "object", "properties": properties, "required": sorted(properties),
                    "additionalProperties": False}
        if kind == "tuple":
            count = len(space.spaces)
            return {"type": "object", "properties": {
                "items": {"type": "array", "minItems": count, "maxItems": count},
            }, "required": ["items"], "additionalProperties": False}
        return {"type": "object", "properties": {}, "additionalProperties": True}

    @_owns_native
    def action_schema(self) -> dict[str, Any]:
        """The JSON schema of the ``action`` object derived from the action space."""

        space = self.action_space
        if _needs_main_publication(space):
            return self._main_action_schema()
        kind = _space_kind(space)
        if kind == "discrete":
            low, high = _discrete_range(space)
            properties = {"index": {"type": "integer", "minimum": low, "maximum": high}}
            return {"type": "object", "properties": properties, "required": ["index"], "additionalProperties": False}
        if kind == "text":
            return {"type": "object", "properties": {"value": self._field_schema(space)},
                    "required": ["value"], "additionalProperties": False}
        if kind in ("box", "multidiscrete", "multibinary"):
            return {"type": "object", "properties": {"values": self._field_schema(space)},
                    "required": ["values"], "additionalProperties": False}
        if kind == "dict":
            properties = self._dict_properties(space)
            return {"type": "object", "properties": properties, "required": sorted(properties),
                    "additionalProperties": False}
        if kind == "tuple":
            # Top-level elements start at depth 0, the same slot a Dict member uses.
            elements = [self._field_schema(sub, 0, f"action.items[{index}]", refuse_unknown=True)
                        for index, sub in enumerate(space.spaces)]
            return {"type": "object", "properties": {"items": _tuple_array_schema(elements)},
                    "required": ["items"], "additionalProperties": False}
        return {"type": "object", "properties": {}, "additionalProperties": True}

    def _space_provenance(self) -> dict[str, str]:
        """The ``source`` and ``ref`` (only a ``ref`` for a pre-built env) of every limit derived from the space."""

        if self._action_space_ref:
            return {"source": "upstream_code", "ref": self._action_space_ref}
        env = self._env
        name = type(getattr(env, "unwrapped", env)).__name__
        if not self._prebuilt:   # gym.make(env_id) or the env_spec factory built it
            return {"source": "upstream_code", "ref": f"{self._env_id or name}:action_space"}
        origin = self._env_origin or f"the {name} object passed to the bridge"
        return {"ref": f"action_space of {origin}"[:500]}

    def _leaf_rule(self, sub: Any, provenance: dict[str, str]) -> dict[str, Any] | None:
        """One limit for a leaf space. A ``Box`` or ``MultiDiscrete`` is a list."""

        sub_kind = _space_kind(sub)
        if sub_kind == "discrete":
            low, high = _discrete_range(sub)
            return {"min": low, "max": high, **provenance}
        if sub_kind == "box":
            lows, highs = _box_bounds(sub)
            if all(value == -_FLOAT_MAX for value in lows) and all(value == _FLOAT_MAX for value in highs):
                return None
            if len(lows) != _box_count(sub) or len(highs) != len(lows):
                # low/high do not flatten to one bound per element: bound every
                # element by the tightest pair (never leave the action unbounded)
                return {"min": max(lows), "max": min(highs), **provenance}
            return {"min": lows, "max": highs, **provenance}
        if sub_kind == "multidiscrete":
            lows, highs = _multidiscrete_range(sub)
            if not lows:
                return None
            return {"min": lows, "max": highs, **provenance}
        if sub_kind == "multibinary":
            return {"min": 0, "max": 1, **provenance}
        return None

    def _main_action_limits(self) -> dict[str, Any]:
        """Limits of an undescribed Tuple action: no per-position Tuple rule.

        Dict siblings stay bounded. The walk does not enter a Tuple.
        """

        space = self.action_space
        kind = _space_kind(space)
        provenance = self._space_provenance()
        out: dict[str, Any] = {}
        if kind == "discrete":
            rule = self._leaf_rule(space, provenance)
            if rule:
                out["action.index"] = rule
        elif kind in ("box", "multidiscrete", "multibinary"):
            rule = self._leaf_rule(space, provenance)
            if rule:
                out["action.values"] = rule
        elif kind == "dict":
            def members(prefix: str, dict_space: Any, depth: int) -> None:
                for alias, _native_key, sub in _dict_items(dict_space, legacy=True):
                    path = f"{prefix}.{alias}"
                    if _space_kind(sub) == "dict" and depth < _MAX_SPACE_DEPTH:
                        members(path, sub, depth + 1)
                        continue
                    rule = self._leaf_rule(sub, provenance)
                    if rule:
                        out[path] = rule

            members("action", space, 0)
        return out

    @_owns_native
    def action_limits(self) -> dict[str, Any]:
        """Limits derived from the action space (``action.values`` per element, ``action.index``).

        ``values`` is the flattened action, so a ``Box`` of any shape gets its
        bounds per element (row-major, as ``low``/``high`` flatten);
        ``MultiDiscrete`` elements are bounded by ``start .. start + nvec - 1``
        and ``MultiBinary`` elements by ``0 .. 1``.  A ``Tuple`` element is
        addressed like a member of a ``Dict`` field (``action.items[i]``,
        ``action.<field>[i]``, and the same again inside a nested ``Tuple`` or
        ``Dict``).  On an indexed path a uniform ``Box`` or ``MultiDiscrete``
        is a scalar rule (the parent compiler broadcasts it).  A non-uniform
        one is one scalar rule per element, at most ``_MAX_INDEXED_ELEMENTS``.
        A vector whose path ends in a name keeps the list.  ``MultiBinary`` is
        a scalar rule, ``0 .. 1``, broadcast over the array.  A container at
        the depth limit emits no rule.  An action that cannot be described
        this way emits the limits of an undescribed Tuple.  Every rule carries
        the provenance of the space (module docstring).
        """

        space = self.action_space
        if _needs_main_publication(space):
            return self._main_action_limits()
        kind = _space_kind(space)
        provenance = self._space_provenance()
        out: dict[str, Any] = {}

        def place(prefix: str, sub: Any, depth: int) -> None:
            sub_kind = _space_kind(sub)
            if sub_kind == "dict" and depth < _MAX_SPACE_DEPTH:
                for alias, _native_key, child in _dict_items(sub, prefix, depth + 1):
                    place(f"{prefix}.{alias}", child, depth + 1)
                return
            if sub_kind == "tuple" and depth < _MAX_SPACE_DEPTH:
                for index, child in enumerate(sub.spaces):
                    place(f"{prefix}[{index}]", child, depth + 1)
                return
            if prefix.endswith("]") and sub_kind in ("box", "multidiscrete"):
                form, lows, highs = _indexed_vector_form(sub)
                if form == "scalar":
                    out[prefix] = {"min": lows[0], "max": highs[0], **provenance}
                elif form == "elements":
                    for index, (low, high) in enumerate(zip(lows, highs)):
                        out[f"{prefix}[{index}]"] = {"min": low, "max": high, **provenance}
                return
            rule = self._leaf_rule(sub, provenance)
            if rule:
                out[prefix] = rule

        if kind == "discrete":
            rule = self._leaf_rule(space, provenance)
            if rule:
                out["action.index"] = rule
        elif kind in ("box", "multidiscrete", "multibinary"):
            rule = self._leaf_rule(space, provenance)
            if rule:
                out["action.values"] = rule
        elif kind == "dict":
            for alias, _native_key, sub in _dict_items(space):
                place(f"action.{alias}", sub, 0)
        elif kind == "tuple":
            for index, sub in enumerate(space.spaces):
                place(f"action.items[{index}]", sub, 0)
        return out

    @_owns_native
    def step_input_schema(self) -> dict[str, Any]:
        schema = {
            "type": "object",
            "properties": {
                "ticks": {"type": "integer", "minimum": 1, "maximum": self._max_ticks},
                "action": self.action_schema(),
            },
            "additionalProperties": False,
        }
        if self._physics_timing is not None:
            timing = self._physics_timing
            d = timing.decimation
            schema["properties"]["ticks"] = {
                "type": "integer", "minimum": d,
                "maximum": (min(self._max_ticks, 10000) // d) * d, "multipleOf": d,
                "description": (f"Physics ticks to advance, in whole multiples of {d}. Physics timestep "
                                f"{timing.timestep_ms:g} ms; control period {timing.timestep_ms*d:g} ms. "
                                "Receipt timing notes report actual completed ticks and duration."),
            }
            schema["properties"]["action"]["description"] = (
                f"Action held for each opaque control call of {d} physics ticks; repeated ticks/{d} times.")
            schema["required"] = ["ticks", "action"]
        elif _space_kind(self.action_space) is not None:
            # A recognised action is not optional. The driver manifest already
            # says so; a direct call has to refuse a missing action the same way.
            schema["required"] = ["action"]
        return schema

    def _compiled_step_limits(self) -> _limits.EffectiveLimits:
        if self._step_limits is None:
            self._step_limits = _limits.compile_limits(
                self.step_input_schema(), [_limits.LimitSource("bridge.action_space", self.action_limits())]
            )
        return self._step_limits

    def _classify_space(self, space: Any) -> list[_FrameField]:
        """Descriptor-sized frames of ``space``. Bounds are memoised for this pass."""

        memo: dict[int, bool] = {}

        def bounds_of(box: Any) -> bool:
            ident = id(box)
            found = memo.get(ident)
            if found is None:
                found = _byte_bounds(box)
                memo[ident] = found
            return found

        return _classify_frames(space, self._frame_min_samples, bounds_of)

    @property
    def _frame_world(self) -> bool | None:
        """Whether the environment the bridge holds is a frame world; None while it has not been classified."""

        frames = self._frames
        if frames is None:
            return None
        if frames is _REPLACED:
            return False
        if frames.env is not self._env:
            return None
        return frames.plan is not None

    @property
    def _frame_plan(self) -> _Plan | None:
        """The frozen frame fields with their plan for the environment the bridge holds, else None."""

        frames = self._frames
        if frames is None or frames is _REPLACED or frames.env is not self._env:
            return None
        return frames.plan

    def _release_frames(self) -> None:
        """Closing: keep the answer in force, drop the decision, and let no later writer store one."""

        env = self._env
        with self._frames_lock:
            frames = self._frames
            self._served_frames = (frames is not None and frames is not _REPLACED
                                   and frames.env is env and frames.plan is not None)
            self._frames = None
            self._frames_released = True

    def _frames_reentered(self) -> bool:
        """Whether this thread is already inside a guarded step of the decision.

        Collection can run a finaliser between any two instructions, and a
        finaliser may call into the bridge. The lock's own record of its owner
        is set by the acquisition itself, so there is no instant at which this
        thread holds the lock and this answers False.
        """

        owned = getattr(self._frames_lock, "_is_owned", None)
        return bool(owned()) if owned is not None else False

    def _decide_frame_world(self) -> bool:
        """Freeze the frame decision for the environment the bridge holds. A second call does not reclassify it.

        Only what opens the environment calls this (the constructor for a
        pre-built one, ``_ensure_env``, ``serves_frames``): a reader takes the
        decision as it finds it and never makes one. A process host provides
        the observation space reconstructed at startup. A recognised frame drops the checkpoint profile, so
        publication matches a driver that declared none. The space is read
        from the environment directly: the ``observation_space`` property
        admits native work. The decision, the fields and their plan are stored
        together with the environment they belong to, by one assignment.

        Opening is not serialised (it is not on the main branch either), so
        two overlapping first openings can leave the bridge with another
        environment object than the one a decision was made for. A decision
        is only ever used with its own environment, and once a decision for
        another object is found here, this bridge publishes the main branch's
        documents from then on: it does not classify a second environment.
        The decision's own attributes are read and assigned under
        ``_frames_lock``, so that mark stays once it is set, a classifier that
        finishes late stores nothing over an existing decision, and nothing
        is stored after the bridge has released its environment. The
        environment itself is always read outside the lock, and a call that
        re-enters a guarded step on its own thread answers from what it finds
        and changes nothing.
        """

        if self._frames_reentered():
            # Read the decision only: the environment is not read while the lock is owned.
            frames = self._frames
            return frames is not None and frames is not _REPLACED and frames.plan is not None
        env = self._env
        for attempt in (0, 1):
            other = None
            with self._frames_lock:
                if self._frames_released:
                    return False
                frames = self._frames
                if frames is _REPLACED:
                    return False
                if frames is not None:
                    if frames.env is env:
                        return frames.plan is not None
                    other = frames                      # a decision for another object than the sample
            if other is None:
                break
            held = self._env
            if attempt == 0 and held is not env:
                env = held                              # the sample was stale: look again with what is held
                continue
            with self._frames_lock:
                if not self._frames_released and self._frames is other:
                    self._frames = _REPLACED            # the environment was replaced: main's documents
                    if self._frames_released:           # released by a finaliser at this very point
                        self._frames = None
            return False
        else:
            return False
        if env is None:
            return False
        try:
            fields = self._classify_space(getattr(env, "observation_space", None))
        except Exception:  # noqa: BLE001 - frame discovery never decides whether a world opens
            if self._host is not None:
                return False  # retry discovery when the hosted space is readable
            # The space cannot be read or classified now (an environment that
            # builds it on its first reset): this is not a frame world, and
            # everything it publishes is the main branch's.
            fields = []
        plan = _Plan(fields) if fields else None
        decision = _Frames(env, plan)                   # made before the lock: nothing is allocated under it
        held = self._env
        with self._frames_lock:
            if self._frames_released or self._frames is not None or held is not env:
                # The bridge released its environment, another opening got ahead, or the
                # environment was replaced while this one classified: this decision is not stored.
                return plan is not None
            self._frames = decision
            if self._frames_released:                   # released by a finaliser at this very point
                self._frames = None
                return plan is not None
        if plan is not None and self._host is None:
            self._checkpoint = None
            self._checkpoint_opt_out = None
        return plan is not None

    def serves_frames(self) -> bool:
        """True when this bridge publishes frame descriptors. Decided once for the environment it holds."""

        if self._frames_released:
            return self._served_frames
        world = self._frame_world
        if self._frames_reentered():
            return bool(world)
        if world is None:
            if self._closed:
                return self._served_frames
            if self._env is None or self._host is not None:
                self._ensure_env()
            else:
                self._decide_frame_world()
            world = self._frame_world
        return bool(world)

    def _frame_fields(self) -> list[_FrameField]:
        """Frames frozen for this bridge. Empty when this is not a frame world.

        A world read does not open the environment and does not classify it:
        that is done by what opens it. Step and reset classify at the end of
        ``_ensure_env``, before they encode.
        """

        return list(self._frozen_fields())

    def _frozen_fields(self) -> Sequence[_FrameField]:
        """The frozen list itself, for this module's own read-only use: a publication does not copy it."""

        plan = self._frame_plan
        return plan.fields if plan is not None else ()

    def _plan(self) -> _Plan | None:
        """The frozen frame fields with their plan, or None when this is not a frame world.

        Discovery makes it, once, when it freezes the fields. A publication only reads it.
        """

        return self._frame_plan

    def _tuple_runs(self, pairs: Any, where: _Kind, direct: _Direct) -> Any:
        """The encodings of a Tuple's items, as a few iterables for one comprehension to collect.

        ``pairs`` reads main's ``zip`` once and remembers its end. The run of
        items before the next index that can lead to a frame field is main's
        two-argument call, applied by ``starmap``. The item at such an index
        is the same call with the shortcut. Nothing is prepared for an index
        the pairs do not reach: when they have ended, this ends. No pair
        stays bound here while later items are read.
        """

        position = 0
        for index, inside in zip(where.indexes, where.kinds):
            if index > position:
                yield starmap(self._observation_json, islice(pairs, index - position))
            pair = next(pairs, _ENDED)
            if pair is _ENDED:
                return
            encoded = self._observation_json(pair[0], pair[1], direct, inside)
            del pair
            yield (encoded,)
            position = index + 1
        yield starmap(self._observation_json, pairs)

    # -- JSON <-> native ---------------------------------------------------
    def _observation_json(self, value: Any, space: Any, direct: _Direct | None = None,
                          where: _Kind | None = None) -> Any:
        # The main branch's encoder. With ``direct``, wherever it would publish
        # ``{"values": ...}`` for an array that may be a frame, the node carries
        # that array's bytes instead, and the caller settles the finished
        # document (``_settle``) or reads one node of it. ``where`` is the kind
        # of position this node has (``_Kind``). Keys, names and their order
        # are handled by the same expressions as on main; a container under
        # which an array was carried is noted by its identity.
        kind = _space_kind(space)
        if kind == "discrete":
            return {"index": int(_plain_scalar(value))}
        if kind == "text":
            return {"value": jsonable(value)}
        if kind in ("box", "multidiscrete", "multibinary"):
            carrier = _carrier(value, direct, where)
            if carrier is not None:
                return carrier
            return {"values": jsonable(value)}
        if direct is None or where is None:
            if kind == "dict" and isinstance(value, Mapping):
                return {str(key): self._observation_json(value[key], space.spaces.get(key)) for key in value}
            if kind == "tuple" and isinstance(value, (list, tuple)):
                return {"items": [self._observation_json(item, sub) for item, sub in zip(value, space.spaces)]}
            if space is not None and kind is None and isinstance(value, Mapping):
                return jsonable(dict(value))
            if isinstance(value, Mapping):
                return {str(key): self._observation_json(item, None) for key, item in value.items()}
            if isinstance(value, (list, tuple)) or hasattr(value, "tolist"):
                plain = jsonable(value)
                return {"values": plain} if isinstance(plain, list) else {"value": plain}
            return {"value": jsonable(value)}
        # The same branches with the shortcut. Only what can lie on the way to a
        # frame field is given it: every other entry is encoded by main's own
        # call, and so is everything below it.
        made = direct.made
        if kind == "dict" and isinstance(value, Mapping):
            inside = where.key
            if inside is not None:
                out = {str(key): self._observation_json(value[key], space.spaces.get(key), direct, inside)
                       for key in value}
            else:
                out = {str(key): self._observation_json(value[key], space.spaces.get(key)) for key in value}
        elif kind == "tuple" and isinstance(value, (list, tuple)):
            if where.indexes:
                # Main's comprehension, with the shortcut for the items whose index can lead to a
                # frame field. The same pairs are read once and in order (a chain remembers that
                # its source has ended, so a sequence is asked for its end once, as on main), and
                # the list is filled entry by entry by one comprehension, so it is allocated as
                # main's is. ``_tuple_runs`` hands over the encodings run by run.
                pairs = chain(zip(value, space.spaces))
                out = {"items": [encoded for encoded in
                                 chain.from_iterable(self._tuple_runs(pairs, where, direct))]}
            else:
                out = {"items": [self._observation_json(item, sub) for item, sub in zip(value, space.spaces)]}
        elif space is not None and kind is None and isinstance(value, Mapping):
            return jsonable(dict(value))
        elif isinstance(value, Mapping):
            inside = where.key
            if inside is not None:
                out = {str(key): self._observation_json(item, None, direct, inside) for key, item in value.items()}
            else:
                out = {str(key): self._observation_json(item, None) for key, item in value.items()}
        elif isinstance(value, (list, tuple)) or hasattr(value, "tolist"):
            carrier = _carrier(value, direct, where)
            if carrier is not None:
                return carrier
            plain = jsonable(value)
            return {"values": plain} if isinstance(plain, list) else {"value": plain}
        else:
            return {"value": jsonable(value)}
        if direct.made != made:
            direct.holds.add(id(out))
        return out

    def _frame_moment(self) -> tuple[_Plan | None, Any, Any]:
        """``(plan, space, observation)`` as the bridge holds them at one moment; ``plan`` is None for main's document.

        The observation and then the bridge's effective space
        (``observation_space``, so that a subclass's own space is honoured)
        are each read once and in the main branch's order. The plan is the
        one of the decision for the environment the bridge holds, when that
        decision and that environment are the same objects before and after
        the space is read; otherwise there is none, and the caller publishes
        what the main branch publishes from the same two values.
        """

        observation = self._last_observation
        frames = self._frames
        env = self._env
        space = self.observation_space
        if (frames is None or frames is _REPLACED or frames.plan is None or frames.env is not env
                or self._env is not env or self._frames is not frames):
            return None, space, observation
        return frames.plan, space, observation

    @_owns_native
    def observation_json(self) -> dict[str, Any]:
        if self._restored_observation is not None:
            return copy.deepcopy(self._restored_observation)
        if self._last_observation is None:
            return {}
        plan, space, observation = self._frame_moment()
        if plan is None or observation is None:
            return self._observation_json(observation, space)
        # One pass over what the bridge held at that moment. The encoding is this call's own
        # document: settling changes it in place into what descriptorize of the main branch's
        # document is.
        direct = _Direct()
        return _settle(self._observation_json(observation, space, direct, plan.kind), plan, direct)

    def _main_native_field(self, value: Any, space: Any) -> Any:
        """Convert one field the way an undescribed Tuple action is converted."""

        kind = _space_kind(space)
        if kind == "discrete":
            return int(value)
        if kind in ("box", "multidiscrete", "multibinary"):
            return self._native_array(value, space)
        if kind == "dict" and isinstance(value, Mapping):
            return {key: self._main_native_field(value[alias], sub)
                    for alias, key, sub in _dict_items(space, legacy=True)}
        if kind == "tuple" and isinstance(value, (list, tuple)):
            return tuple(self._main_native_field(item, sub) for item, sub in zip(value, space.spaces))
        return value

    def _native_field(self, value: Any, space: Any, prefix: str = "", depth: int = 0) -> Any:
        kind = _space_kind(space)
        if kind == "discrete":
            return int(value)
        if kind in ("box", "multidiscrete", "multibinary"):
            return self._native_array(value, space)
        if kind == "dict" and isinstance(value, Mapping):
            return {key: self._native_field(value[alias], sub, f"{prefix}.{alias}", depth + 1)
                    for alias, key, sub in _dict_items(space, prefix, depth + 1)}
        if kind == "tuple" and isinstance(value, (list, tuple)):
            return tuple(self._native_field(item, sub, f"{prefix}[{index}]", depth + 1)
                         for index, (item, sub) in enumerate(zip(value, space.spaces)))
        return value

    def _native_array(self, values: Any, space: Any) -> Any:
        if self._host is not None:
            # The child converts JSON actions using its own native space.
            return list(values)
        low = getattr(space, "low", None)
        if low is not None and type(low).__module__.startswith("numpy"):
            numpy = importlib.import_module("numpy")
            array = numpy.asarray(values, dtype=getattr(space, "dtype", None))
            shape = _shape(space)
            return array.reshape(shape) if shape else array
        return list(values)

    def _native_action(self, action: Any) -> Any:
        space = self.action_space
        kind = _space_kind(space)
        main = _needs_main_publication(space)
        if kind == "discrete":
            return int(action["index"])
        if kind == "text":
            return action["value"]
        if kind in ("box", "multidiscrete", "multibinary"):
            return self._native_array(action["values"], space)
        if kind == "dict" and main:
            return {key: self._main_native_field(action[alias], sub)
                    for alias, key, sub in _dict_items(space, legacy=True)}
        if kind == "dict":
            return {key: self._native_field(action[alias], sub, f"action.{alias}", 0)
                    for alias, key, sub in _dict_items(space, "action", 0)}
        if kind == "tuple" and main:
            return tuple(self._main_native_field(item, sub)
                         for item, sub in zip(action["items"], space.spaces))
        if kind == "tuple":
            return tuple(self._native_field(item, sub, f"action.items[{index}]", 0)
                         for index, (item, sub) in enumerate(zip(action["items"], space.spaces)))
        if isinstance(action, Mapping) and len(action) == 1:
            # no recognised action space: unwrap the standard wrappers anyway
            if isinstance(action.get("index"), int) and not isinstance(action.get("index"), bool):
                return int(action["index"])
            if isinstance(action.get("values"), list):
                return list(action["values"])
        return action

    def _check_step_input(self, args: Mapping[str, Any]) -> None:
        from mhs.schema import validate  # local: the schema validator is only needed here

        # NaN and the infinities are not JSON numbers (RFC 8259, PROTO-001).
        # CORE-183 maps a non-finite in-process param to PARSE_ERROR before a
        # schema type check and before any comparison with a bound, so the code
        # does not depend on the space or on whether the space publishes a limit.
        bad = _non_finite_path(args)
        if bad is not None:
            raise make_mhs_error(
                "MHS.PROTOCOL.PARSE_ERROR",
                "NaN and Infinity are not valid JSON numbers",
                {"retryable": False, "details": {"path": bad}},
            )
        effective = self._compiled_step_limits()
        structure = _limits.strip_bound_keywords(effective, self.step_input_schema())
        problems = validate(dict(args), structure)
        if problems:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "step input does not match the action space",
                                 {"retryable": False, "details": {"errors": problems[:20]}})
        violations = _limits.check(dict(args), effective)
        if violations:
            first = violations[0]
            raise make_mhs_error(
                "MHS.SAFETY.ENVELOPE_VIOLATION",
                f"{first.message()} (action space of the environment); the step was not executed",
                {"retryable": False, "details": first.to_details(),
                 "violations": [item.to_details() for item in violations[:20]]},
            )
        problems = validate(dict(args), self.step_input_schema())
        if problems:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "step input does not match the action space",
                                 {"retryable": False, "details": {"errors": problems[:20]}})

    # -- adapter surface ---------------------------------------------------
    @_owns_native
    def capabilities(self) -> list[dict[str, Any]]:
        # An environment whose native reset takes no seed claims no seeded determinism.
        seeded = "seeded" if self._seedable() else "none"
        try:
            determinism = seeded
            step_extra: dict[str, Any] = {"input_schema": self.step_input_schema(), "limits": self.action_limits()}
            if self._physics_timing is not None:
                step_extra["x-vendor"] = {"openmhs_simulation_timing": self.timing_descriptor()}
        except Exception:  # noqa: BLE001 - the environment cannot open here: no derived contract
            determinism, step_extra = seeded, {}
        if self._async is not None:
            step_native = ("env.step(action) awaited on the owned event loop" if self._async.step == "coroutine"
                           else "env.step(action) on the owned event loop")
            reset_native = ("env.reset() awaited on the owned event loop" if self._async.reset == "coroutine"
                            else "env.reset() on the owned event loop")
        elif self._dm_env is not None:
            step_native, reset_native = "dm_env.Environment.step(action)", "dm_env.Environment.reset()"
        elif self._process is not None:
            step_native = "env.step(action) in the isolated simulator host process"
            reset_native = "env.reset() in the isolated simulator host process"
        else:
            step_native, reset_native = "gym.Env.step(action)", "gym.Env.reset(seed=..., options=...)"
        entries = [
            {
                "capability_id": "cap.world.step.v1",
                "resource": "world",
                "native": step_native,
                "description": ("Advance the environment by `ticks` physics ticks in whole control periods."
                                if self._physics_timing is not None else
                                "Advance the environment by `ticks` transitions with one action."),
                "determinism": determinism,
                **step_extra,
            },
            {
                "capability_id": "cap.world.reset.v1",
                "resource": "world",
                "native": reset_native,
                "description": "Reset the environment and return its initial observation.",
                "determinism": determinism,
            },
        ]
        if self._seedable():
            entries.append({
                "capability_id": "cap.world.seed.v1",
                "resource": "world",
                "native": "gym.Env.reset(seed=...)",
                "description": "Set the seed used by the next reset.",
                "determinism": determinism,
            })
        try:
            # Discovery must not hide step and reset when the environment cannot
            # describe a camera, and it must not call env.render().
            render_cameras = self._render_camera_names()
        except MHSError:
            raise
        except Exception:  # noqa: BLE001
            render_cameras = []
        if render_cameras:
            entries.append({
                "capability_id": "cap.world.render.v1",
                "resource": "world",
                "native": FRAME_RENDER_NATIVE,
                "description": "Encode one camera frame as a lossless PNG. Does not advance the environment.",
                "determinism": "exact",
                "semantics": {"effects": ["measurement.capture"]},
                "input_schema": self._render_schema(render_cameras),
            })
        return entries

    def _render_schema(self, names: list[str]) -> dict[str, Any]:
        return _render_input_schema(names)

    def _render_camera_names(self) -> list[str]:
        """Publishable observation cameras, in served order.

        The default is the first name. ``env.render()`` is not a camera.
        An environment with no publishable observation frame does not bind
        ``cap.world.render.v1``.
        """

        self._ensure_env()
        return [field.name for field in self._frozen_fields() if field.publishable]

    def _published_camera_names(self) -> list[str]:
        """Cameras a call may name. The published schema has no enum."""

        return list(self._render_camera_names())

    def _render_frame_size(self, camera: str | None) -> dict[str, int]:
        """The native render dimensions of a discovered camera."""

        for field in self._frozen_fields():
            if field.publishable and (camera is None or field.name == camera):
                height, width = _png_shape(field.shape)[:2]
                return {"width": width, "height": height}
        return {}

    @staticmethod
    def _checked_render_args(args: Mapping[str, Any], names: list[str]) -> tuple[str | None, int, int]:
        unknown = sorted(set(args) - {"camera", "width", "height", "format"})
        if unknown:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", f"unknown render inputs {unknown}",
                                 {"retryable": False})
        # Membership is decided after the missing-observation check. A string
        # that is not a field still passes this shape check.
        if "camera" in args:
            camera = args["camera"]
            if type(camera) is not str:
                raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", f"camera must be one of {names}",
                                     {"retryable": False})
        else:
            camera = None
        if "format" in args and args["format"] != "png":
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "format must be png", {"retryable": False})
        if "width" not in args or "height" not in args:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "width and height are required",
                                 {"retryable": False})
        width, height = args["width"], args["height"]
        if (type(width) is not int or type(height) is not int or isinstance(width, bool)
                or isinstance(height, bool) or not 1 <= width <= 8192 or not 1 <= height <= 8192):
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID",
                                 "width and height must be integers from 1 to 8192", {"retryable": False})
        return camera, width, height

    def _render(self, args: Mapping[str, Any], context: BridgeContext) -> dict[str, Any]:
        """Publish one camera of the current observation as a lossless PNG.

        The bytes are the well-formed frame in the observation the bridge holds
        now. A NumPy uint8 array is read in C order; any other value is main's
        encoding of that observation. There is no retained copy. ``env.render()``
        is not called. The artifact
        publisher is required before those bytes are encoded. Before the first
        observation every camera, including a name that is not a field, is
        ``no observation yet``. A current value that is not a well-formed frame
        is ``no frame available``. Both are rejected
        ``MHS.DEVICE.PRECONDITION_UNMET``. Once an observation exists, a camera
        that is not a served field is ``MHS.CAPABILITY.INPUT_INVALID``.
        """

        publisher = publisher_from_context(context)
        if publisher is None:
            raise make_mhs_error("MHS.CAPABILITY.NOT_BOUND",
                                 "image capture needs an endpoint artifact store", {"retryable": False})
        names = self._render_camera_names()
        if not names:
            raise unsupported("cap.world.render.v1")
        camera, width, height = self._checked_render_args(args, names)
        missing = _ObservationRequired("no observation yet; reset the environment first")
        unavailable = _ObservationRequired("no frame available")
        with self._lock:
            self.ensure_open()
            if self._episode == 0:
                raise missing
            if self._last_observation is None and self._restored_observation is None:
                raise unavailable      # a reset completed and returned no observation
            if camera is None:
                camera = names[0]
            elif camera not in names:
                raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", f"camera must be one of {names}",
                                     {"retryable": False})
            field = next((item for item in self._frozen_fields() if item.name == camera), None)
            raw = None
            if field is not None and self._restored_observation is None:
                # One encoding of the observation the bridge holds now gives both
                # the node the world document would show and its bytes: the
                # bytes of the array published there, when that array has this
                # camera's shape, or the bytes of main's own {"values": ...}
                # node. Nothing is sampled twice.
                # The frame is that of the observation the bridge held at one moment, encoded with
                # the bridge's space and that environment's plan; a camera of another decision is refused.
                plan, space, observation = self._frame_moment()
                if plan is None or observation is None or not any(item is field for item in plan.fields):
                    raise unavailable
                node = _node_at(self._observation_json(observation, space, _Direct(), plan.kind), field.path)
                carried = _carried(node)
                if carried is not None:
                    # An array of another shape is not this camera's frame: main's rows
                    # for it are not well-formed here, and the world document keeps them.
                    raw = carried.raw if carried.shape == tuple(field.shape) else None
                elif node is not None:
                    raw = _node_frame_bytes(node, field.shape)   # main's {"values": rows}, or nothing
            if field is None or raw is None:
                raise unavailable
            shape = field.shape
            data = raw
            publisher.preflight(1)
        frame_height, frame_width = _png_shape(shape)[:2]
        if width != frame_width or height != frame_height:
            raise make_mhs_error(
                "MHS.CAPABILITY.INPUT_INVALID",
                f"width and height must be {frame_width} and {frame_height}; "
                f"the frame is {frame_height} by {frame_width} and this bridge does not resample",
                {"retryable": False, "details": {"width": frame_width, "height": frame_height}},
            )
        bound = _png_bound(len(data), frame_height)
        if bound > publisher.max_bytes:
            raise make_mhs_error("MHS.CAPABILITY.OUTPUT_INVALID", "encoded image exceeds artifact limit",
                                 {"retryable": False})
        publisher.preflight(bound)
        try:
            png, png_width, png_height = type(self)._png_bytes(data, shape, publisher.max_bytes)
        except ValueError as exc:
            raise make_mhs_error("MHS.CAPABILITY.OUTPUT_INVALID", "encoded image exceeds artifact limit",
                                 {"retryable": False}) from exc
        descriptor = publisher.publish(png, "image/png")
        return {"image_ref": descriptor["uri"], "width": png_width, "height": png_height,
                "media_type": "image/png"}

    def resources(self) -> list[dict[str, Any]]:
        return [{"resource_id": "world", "kind": "world.sim"}]

    @_owns_native
    def read(self, resource_id: str, fields: Any = None, ctx: Any = None) -> dict[str, Any]:
        if resource_id != "world":
            raise unsupported(resource_id, kind="resource")
        state = self.world_state()
        if fields:
            return {name: state.get(name) for name in fields if name in state}
        return state

    @_owns_native
    def world_state(self) -> dict[str, Any]:
        if self._checkpoint is None:
            return self._public_world_state()
        # A native getter cannot produce a coherent checkpoint alongside an
        # opaque setter/step. Refuse promptly; never queue a receipt's read
        # behind a worker whose caller may already have timed out.
        if not self._lock.acquire(blocking=False):
            raise make_mhs_error("MHS.DEVICE.BUSY", "checkpoint state is being captured or mutated",
                                 {"retryable": True})
        try:
            state = self._public_world_state()
            state["native_checkpoint"] = self._capture_checkpoint()
            return self._checkpoint_json(state)
        finally:
            self._lock.release()

    def _public_world_state(self) -> dict[str, Any]:
        plan = self._plan()
        direct = None
        try:
            native_info = dict(self._last_info)
            if plan is None:
                info = jsonable(native_info)
            else:
                direct = _Direct()
                info = _encode_info(native_info, plan, direct)
        except MappingError:
            info = {}
        state: dict[str, Any] = {
            "observation": self.observation_json(),
            "reward": jsonable(self._last_reward) if self._last_reward is not None else None,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
            "tick": self._tick,
            "episode": self._episode,
            "seed": self._seed,
        }
        if plan is not None and direct is not None:
            try:
                # Native serialization can replace the held environment. Keep
                # the original document until the descriptor plan is verified.
                if self._plan() is plan:
                    described = descriptorize_info(info, plan.fields)
                    if direct.live:
                        described = _restore_info_rows(described)
                    if self._plan() is plan:
                        state["info"] = described
                        return state
                if direct.live:
                    info = _restore_info_rows(info)
            except MappingError:
                info = {}
        state["info"] = info
        return state

    def _state_hash(self) -> str:
        if self._checkpoint is not None:
            return canonical.state_hash(self.world_state())
        return canonical.digest({
            "observation": self.observation_json(),
            "tick": self._tick,
            "episode": self._episode,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
        })

    @_owns_native
    def call(self, capability_id: str, args: Mapping[str, Any] | None = None, ctx: Any = None) -> Any:
        args = dict(args or {})
        context = BridgeContext.coerce(ctx)
        # Captured before any native work. The server cancels before it engages the e-stop.
        # A direct caller has no cancel event: the bridge latch refuses an effectful call
        # admitted after the e-stop, and an e-stop that lands later fails the epoch check.
        self._admitted.epoch = self.estop_epoch
        self._admitted.context = context
        if context.cancelled() or capability_id in _EFFECT_CALLS:
            self._raise_world_fence("cancelled before the environment call")
        self._ensure_env()
        if self._checkpoint_fault and capability_id in {"cap.world.step.v1", "cap.world.reset.v1", "cap.world.seed.v1"}:
            raise make_mhs_error("MHS.DEVICE.FAULTED", self._checkpoint_fault, {"retryable": False})
        if capability_id == "cap.world.step.v1":
            if self._async_fault:
                raise make_mhs_error("MHS.DEVICE.PRECONDITION_UNMET",
                                     f"{self._async_fault}; reset the environment first",
                                     {"retryable": False, "details": {"owned": self._owned_loop.owned()}})
            if self._host_fault:
                raise make_mhs_error("MHS.DEVICE.PRECONDITION_UNMET",
                                     f"{self._host_fault}; reset the environment first",
                                     {"retryable": False, "details": {"owned": self._host.world_owned()}})
            return self._step(args, context)
        if capability_id == "cap.world.reset.v1":
            return self._reset_call(args, context)
        if capability_id == "cap.world.seed.v1" and not self._seedable():
            raise unsupported(capability_id)
        if capability_id == "cap.world.seed.v1":
            seed = args.get("seed")
            if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
                raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "seed must be a non-negative integer",
                                     {"retryable": False})
            with self._lock:
                self.ensure_open()
                self._raise_world_fence("cancelled before the environment call")
                self._pending_seed = seed
            return {"seed": seed, "accepted": True}
        if capability_id == "cap.world.state.v1":   # deprecated duplicate of mhs.resource.read
            state = self.world_state()
            return {"state": state, "state_hash": canonical.digest(state), "revision": int(context.revision or 0)}
        if capability_id == "cap.world.snapshot.v1":   # deprecated duplicate of mhs.snapshot
            snapshot = self.snapshot()
            return {"snapshot": snapshot, "snapshot_digest": canonical.digest(snapshot),
                    "revision": int(context.revision or 0)}
        if capability_id == "cap.world.restore.v1":   # deprecated duplicate of mhs.restore
            if not isinstance(args.get("snapshot"), Mapping):
                raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "snapshot must be an object",
                                     {"retryable": False})
            self.restore(args["snapshot"])
            return {"revision": int(context.revision or 0), "state_hash": self._state_hash()}
        if capability_id == "cap.world.render.v1" and self._render_camera_names():
            return self._render(args, context)
        raise unsupported(capability_id)

    def _step(self, args: dict[str, Any], context: BridgeContext) -> dict[str, Any]:
        if self._physics_timing is not None:
            return self._step_physics(args, context)
        args.setdefault("ticks", 1)
        self._check_step_input(args)
        ticks = int(args["ticks"])
        native_action = self._native_action(args.get("action"))
        env = self._ensure_env()
        with self._lock:
            self.ensure_open()
            # Cancelled, or an e-stop, while it waited for the environment: no native call at all,
            # not even the implicit first reset. The epoch check does not need a cancel event.
            self._raise_world_fence("cancelled while waiting for the environment")
            if self._episode == 0:
                # gymnasium requires reset() before step(): the first step starts
                # the first episode with the configured seed (or 0)
                self._reset(None)
            if (self._terminated or self._truncated) and not self.autoreset:
                raise make_mhs_error(
                    "MHS.DEVICE.PRECONDITION_UNMET",
                    "the episode has ended (terminated or truncated); reset the environment first",
                    {"retryable": False, "details": {"tick": self._tick, "autoreset": False}},
                )
            if self._total_steps + ticks > self._max_steps:
                raise make_mhs_error(
                    "MHS.SAFETY.ENVELOPE_VIOLATION",
                    f"{ticks} ticks would exceed the bridge's limit of {self._max_steps} environment steps",
                    {"retryable": False},
                )
            reward_total = 0.0
            for _ in range(ticks):
                self.ensure_open()
                self._raise_world_fence("cancelled between environment ticks")
                if self._terminated or self._truncated:
                    if not self.autoreset:
                        break
                    self._reset(None)
                if self._checkpoint is not None:
                    self._total_steps += 1  # lifetime admission counts dispatched attempts
                try:
                    result = self._native_invoke("step", partial(env.step, native_action))
                except Exception as exc:  # noqa: BLE001
                    if getattr(exc, "mhs_bridge_outcome", False):
                        raise
                    raise make_mhs_error(
                        "MHS.DEVICE.FAULTED", f"env.step failed ({type(exc).__name__}: {str(exc)[:200]})",
                        {"retryable": False},
                    ) from exc
                reward_total += self._apply_step_result(result)
        output: dict[str, Any] = {
            "observation": self.observation_json(),
            "reward": reward_total,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
            "tick": self._tick,
            "state_hash": self._state_hash(),
        }
        return output

    def _step_physics(self, args: dict[str, Any], context: BridgeContext) -> dict[str, Any]:
        from .simulation_timing import CONTEXT_KEY, SimulationTimingReport, report_from_context

        self._check_step_input(args)
        ticks = args["ticks"]
        timing = self._physics_timing
        calls = ticks // timing.decimation
        native_action = self._native_action(args.get("action"))
        report = report_from_context(context)
        if report is None:
            if context.operation_id is not None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "physics timing requires matching step binding metadata on server dispatch",
                                     {"retryable": False})
            report = SimulationTimingReport(timing.descriptor(), ticks)
            context.extra[CONTEXT_KEY] = report
        if not report.matches(timing, ticks):
            raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID", "receipt timing descriptor differs from backend",
                                 {"retryable": False})
        report.claim()
        reason = "failed"

        def reset_for_step() -> None:
            nonlocal reason
            report.begin_reset()
            verified, ticks = False, None
            try:
                ticks = self._reset(None)
                verified = True
            except BaseException:
                reason = "reset_fault"
                raise
            finally:
                if timing.reset_integrates:
                    report.end_reset(verified=verified, ticks=ticks)
                else:
                    report.end_reset(verified=verified)

        with self._lock:
            try:
                self.ensure_open()
                if self._timing_fault:
                    raise make_mhs_error("MHS.DEVICE.PRECONDITION_UNMET",
                                         "timing fault requires an explicit verified reset or reopen",
                                         {"retryable": False})
                try:
                    if timing.sample(self._env_attr) != self._timing_last_clock:
                        raise ValueError("physics clock changed outside a bridge step or reset")
                except Exception as exc:
                    self._timing_fault = str(exc)
                    raise make_mhs_error("MHS.DEVICE.FAULTED", f"physics timing unavailable: {exc}",
                                         {"retryable": False}) from exc
                if self._total_steps + calls > self._max_steps:
                    raise make_mhs_error("MHS.SAFETY.ENVELOPE_VIOLATION", "native control-call budget exceeded",
                                         {"retryable": False})
                fence = self._world_fence_exception("cancelled before environment mutation")
                if fence is not None:
                    reason = "cancelled" if isinstance(fence, signals.Cancelled) else "estop"
                    raise fence
                if self._episode == 0:
                    reset_for_step()
                if (self._terminated or self._truncated) and not self.autoreset:
                    raise make_mhs_error("MHS.DEVICE.PRECONDITION_UNMET", "episode ended; reset first",
                                         {"retryable": False})
                reward_total = 0.0
                for _ in range(calls):
                    fence = self._world_fence_exception("cancelled between opaque control calls")
                    if fence is not None:
                        reason = "cancelled" if isinstance(fence, signals.Cancelled) else "estop"
                        raise fence
                    if self._terminated or self._truncated:
                        if not self.autoreset:
                            break
                        reset_for_step()
                    try:
                        before = timing.sample(self._env_attr)
                        if before != self._timing_last_clock:
                            raise ValueError("physics clock changed between control calls")
                        timing.check_step_resolution(before)
                    except Exception as exc:
                        self._timing_fault = str(exc)
                        reason = "accounting_fault"
                        raise make_mhs_error("MHS.DEVICE.FAULTED", f"physics clock before step failed: {exc}",
                                             {"retryable": False}) from exc
                    report.begin_call()
                    self._total_steps += 1
                    result, native_error = None, None
                    try:
                        result = self._ensure_env().step(native_action)
                    except BaseException as exc:
                        native_error = exc
                    try:
                        after = timing.sample(self._env_attr)
                        completed = timing.ticks_between(before, after)
                    except Exception as exc:
                        report.end_call(None, returned=native_error is None)
                        self._timing_fault = str(exc)
                        reason = "accounting_fault"
                        raise make_mhs_error("MHS.DEVICE.FAULTED", f"physics clock after step failed: {exc}",
                                             {"retryable": False}) from exc
                    if completed > timing.decimation or (native_error is None and completed != timing.decimation):
                        # A reset/clock discontinuity may hide integration inside
                        # the opaque call. Its net clock delta is not a proven
                        # completed count when the declared period is violated.
                        report.end_call(None, returned=native_error is None)
                        self._timing_fault = "native step violated declared control decimation"
                        reason = "accounting_fault"
                        raise make_mhs_error("MHS.DEVICE.FAULTED", self._timing_fault, {"retryable": False})
                    report.end_call(completed, returned=native_error is None)
                    self._timing_last_clock = after
                    self._tick += completed
                    if native_error is not None:
                        self._timing_fault = "native step failed; observation may be stale"
                        raise make_mhs_error("MHS.DEVICE.FAULTED",
                                             f"env.step failed ({type(native_error).__name__})",
                                             {"retryable": False}) from native_error
                    try:
                        reward_total += self._apply_step_result(result, advance=False)
                        # Validate every control result before the next native
                        # call can overwrite an invalid observation or info.
                        self._validate_physics_state()
                        output = {"observation": self.observation_json(), "reward": reward_total,
                                  "terminated": bool(self._terminated), "truncated": bool(self._truncated),
                                  "tick": self._tick, "state_hash": self._state_hash()}
                        canonical.digest(output)
                    except Exception:
                        self._timing_fault = "invalid native result; observation may be stale"
                        reason = "invalid_result"
                        raise
                reason = "terminated" if self._terminated else "truncated" if self._truncated else "requested_ticks"
                return output
            finally:
                report.close(reason)

    def _validate_physics_state(self) -> None:
        """An enabled native result must have a serializable complete state."""
        canonical.digest(jsonable(self._last_info))
        canonical.digest(self.world_state())
        self._state_hash()

    def _apply_step_result(self, result: Any, *, advance: bool = True) -> float:
        if is_timestep_like(result):
            # A dm_env TimeStep has four fields: the legacy (obs, reward, done, info) path would read the
            # step type as the observation and the discount as done. Refuse; never guess.
            raise make_mhs_error("MHS.DEVICE.FAULTED",
                                 "env.step returned a dm_env TimeStep; declare the dm_env_v1 profile for this "
                                 "backend (the Gymnasium tuple path never reads a TimeStep)", {"retryable": False})
        try:
            observation, reward, terminated, truncated, info = result
        except (TypeError, ValueError):
            try:
                observation, reward, done, info = result
                terminated, truncated = bool(done), False
            except (TypeError, ValueError) as exc:
                raise make_mhs_error(
                    "MHS.DEVICE.FAULTED", "unexpected env.step result shape", {"retryable": False}
                ) from exc
        self._last_observation = observation
        self._restored_observation = None
        reward_value = float(_plain_scalar(reward)) if reward is not None else 0.0
        if not math.isfinite(reward_value):
            raise make_mhs_error("MHS.DEVICE.FAULTED", "env.step returned a non-finite reward", {"retryable": False})
        self._last_reward = reward_value
        self._terminated = bool(terminated)
        self._truncated = bool(truncated)
        self._last_info = dict(info or {}) if isinstance(info, Mapping) else {"info": info}
        if advance:
            self._tick += 1
            if self._checkpoint is None:
                self._total_steps += 1
        return reward_value

    def _reset_call(self, args: Mapping[str, Any], context: BridgeContext | None = None) -> dict[str, Any]:
        unknown = set(args) - {"seed", "options", "scenario"}
        if unknown:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", f"unknown reset inputs {sorted(unknown)}",
                                 {"retryable": False})
        if args.get("scenario") is not None:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID",
                                 "this environment does not declare named scenarios", {"retryable": False})
        seed = args.get("seed")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "seed must be a non-negative integer",
                                 {"retryable": False})
        options = args.get("options")
        if options is not None and not isinstance(options, Mapping):
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "options must be an object", {"retryable": False})
        if seed is not None and not self._seedable():
            # Accepted for the class contract only (the published input says so); never passed or recorded.
            seed = None
        if options and self._reset_kwargs is not None and "options" not in self._reset_kwargs:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "this environment's native reset accepts no options",
                                 {"retryable": False})
        timing = self._physics_timing
        if timing is not None and timing.reset_integrates:
            return self._reset_call_integrating(seed, options, context or BridgeContext())
        with self._lock:
            self.ensure_open()
            self._raise_world_fence("cancelled while waiting for the environment")
            self._reset(seed, options=dict(options) if options else None)
            self._async_fault = None
            self._host_fault = None
        return {"observation": self.observation_json(), "seed": int(self._seed or 0)}

    def _reset_call_integrating(self, seed: Any, options: Any, context: BridgeContext) -> dict[str, Any]:
        """An explicit reset that integrates physics: its measured ticks go to the reset receipt."""
        from .simulation_timing import CONTEXT_KEY, SimulationTimingReport, report_from_context

        report = report_from_context(context)
        if report is None:
            if context.operation_id is not None:
                raise make_mhs_error("MHS.ADAPTER.MANIFEST_INVALID",
                                     "an integrating reset requires matching reset binding metadata on server dispatch",
                                     {"retryable": False})
            report = SimulationTimingReport(self.timing_descriptor(), None)
            context.extra[CONTEXT_KEY] = report
        report.claim()
        reason = "reset_fault"
        with self._lock:
            try:
                self.ensure_open()
                fence = self._world_fence_exception("cancelled while waiting for the environment")
                if fence is not None:
                    reason = "cancelled" if isinstance(fence, signals.Cancelled) else "estop"
                    raise fence
                report.begin_reset()
                verified, ticks = False, None
                try:
                    ticks = self._reset(seed, options=dict(options) if options else None)
                    verified = True
                finally:
                    report.end_reset(verified=verified, ticks=ticks)
                reason = "reset"
            finally:
                report.close(reason)
        return {"observation": self.observation_json(), "seed": int(self._seed or 0)}

    def _reset(self, seed: int | None, *, options: Mapping[str, Any] | None = None) -> int | None:
        """Reset; with physics timing, verify the clock and return the physics ticks the reset integrated."""
        self.ensure_open()
        timing = self._physics_timing
        if timing is None:
            self._reset_legacy(seed, options=options)
            return None
        if timing.reset_integrates:
            return self._reset_integrating(timing, seed, options)
        try:
            timing.check_timestep(self._env_attr)
            self._reset_legacy(seed, options=options)
            if timing.sample(self._env_attr) != 0.0:
                raise ValueError("physics_ticks_v1 reset must restore the native clock to zero without integration")
            self._timing_last_clock = 0.0
            self._timing_fault = None
            self._validate_physics_state()
        except Exception as exc:
            self._timing_fault = str(exc)
            raise make_mhs_error("MHS.DEVICE.FAULTED", f"timing reset verification failed: {exc}",
                                 {"retryable": False}) from exc
        return 0

    def _reset_integrating(self, timing: Any, seed: int | None, options: Mapping[str, Any] | None) -> int:
        """A reviewed reset that integrates physics (settling): measured, bounded, never an episode tick."""
        try:
            before = timing.sample(self._env_attr) if timing.reset_clock == "continue" else None
            timing.check_reset_resolution(before)
            self._reset_legacy(seed, options=options)
            after = timing.sample(self._env_attr)
            ticks = timing.reset_ticks(before, after)
            # Control ticks resume from here; the next control call must start exactly at this clock.
            timing.check_step_resolution(after)
            self._timing_last_clock = after
            self._timing_fault = None
            self._last_reset_ticks = ticks
            self._validate_physics_state()
        except Exception as exc:
            self._timing_fault = str(exc)
            raise make_mhs_error("MHS.DEVICE.FAULTED", f"timing reset verification failed: {exc}",
                                 {"retryable": False}) from exc
        return ticks

    def _reset_legacy(self, seed: int | None, *, options: Mapping[str, Any] | None = None) -> None:
        env = self._ensure_env()
        if self._reset_kwargs is not None:
            return self._reset_declared(env, seed, options)
        if seed is None and self._pending_seed is not None:
            seed, self._pending_seed = self._pending_seed, None
        if seed is None and self._episode == 0:
            seed = self._configured_seed if self._configured_seed is not None else 0
        kwargs: dict[str, Any] = {}
        if seed is not None:
            kwargs["seed"] = int(seed)
        if options:
            kwargs["options"] = dict(options)
        try:
            try:
                result = env.reset(**kwargs)
            except TypeError:
                if seed is not None and callable(getattr(env, "seed", None)):
                    env.seed(int(seed))   # legacy gym API
                result = env.reset()
        except Exception as exc:  # noqa: BLE001
            raise make_mhs_error("MHS.DEVICE.FAULTED", f"env.reset failed ({type(exc).__name__})",
                                 {"retryable": False}) from exc
        self._apply_reset_result(result, seed)

    def _reset_declared(self, env: Any, seed: int | None, options: Mapping[str, Any] | None) -> None:
        """Reset through an explicit, reviewed native signature: no keyword guessing, no retry."""
        allowed = self._reset_kwargs or ()
        kwargs: dict[str, Any] = {}
        if "seed" in allowed:
            if seed is None and self._pending_seed is not None:
                seed, self._pending_seed = self._pending_seed, None
            if seed is None and self._episode == 0:
                seed = self._configured_seed if self._configured_seed is not None else 0
            if seed is not None:
                kwargs["seed"] = int(seed)
        elif seed is not None:
            raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID", "this environment's native reset accepts no seed",
                                 {"retryable": False})
        if options:
            if "options" not in allowed:
                raise make_mhs_error("MHS.CAPABILITY.INPUT_INVALID",
                                     "this environment's native reset accepts no options", {"retryable": False})
            kwargs["options"] = dict(options)
        try:
            result = self._native_invoke("reset", partial(env.reset, **kwargs))
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, "mhs_bridge_outcome", False):
                raise
            raise make_mhs_error("MHS.DEVICE.FAULTED", f"env.reset failed ({type(exc).__name__})",
                                 {"retryable": False}) from exc
        self._apply_reset_result(result, kwargs.get("seed"))

    def _apply_reset_result(self, result: Any, seed: int | None) -> None:
        if is_timestep_like(result):
            raise make_mhs_error("MHS.DEVICE.FAULTED",
                                 "env.reset returned a dm_env TimeStep; declare the dm_env_v1 profile for this "
                                 "backend (the Gymnasium tuple path never reads a TimeStep)", {"retryable": False})
        if isinstance(result, tuple) and result:
            observation = result[0]
            info = result[1] if len(result) > 1 and isinstance(result[1], Mapping) else {}
        else:
            observation, info = result, {}
        self._last_observation = observation
        self._restored_observation = None
        self._last_reward = 0.0
        self._terminated = False
        self._truncated = False
        self._last_info = dict(info or {})
        self._tick = 0
        self._episode += 1
        if seed is not None:
            self._seed = int(seed)

    # -- snapshot / restore ------------------------------------------------
    def _checkpoint_json(self, value: Any) -> Any:
        from .gym_checkpoint import bounded_json
        try:
            return bounded_json(value, self._checkpoint.max_bytes)
        except (ValueError, TypeError, OverflowError) as exc:
            raise make_mhs_error("MHS.RESOURCE.STATE_INVALID", str(exc), {"retryable": False}) from exc

    def _verified_checkpoint_clock(self) -> float | None:
        if self._physics_timing is None:
            return None
        try:
            clock = self._physics_timing.sample(self._env_attr)
            if self._timing_fault or clock != self._timing_last_clock:
                raise ValueError("physics state is not verified")
            return clock
        except Exception as exc:
            self._timing_fault = str(exc)
            raise make_mhs_error("MHS.DEVICE.FAULTED", "timing fault prevents a trustworthy checkpoint",
                                 {"retryable": False}) from exc

    def _capture_checkpoint(self) -> dict[str, Any]:
        if self._checkpoint_fault:
            raise make_mhs_error("MHS.DEVICE.FAULTED", self._checkpoint_fault, {"retryable": False})
        getter, _setter = self._checkpoint_access()
        clock = self._verified_checkpoint_clock()
        payload = self._checkpoint_json(getter())
        self._verified_checkpoint_clock()
        checkpoint = {"profile": "json_state_v1", "configuration_digest": self._checkpoint.digest,
                      "native_state": payload, "pending_seed": self._pending_seed}
        if self._physics_timing is not None:
            checkpoint.update(simulation_timing=canonical.digest(self.timing_descriptor()), physics_clock=clock)
        return checkpoint

    @_owns_native
    def snapshot(self, device_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            self.ensure_open()
            self._checkpoint_access()
            return {"world": self.world_state()}

    def validate_restore(self, snapshot: Any) -> dict[str, Any]:
        """Pure validation of submitted state, also called by the endpoint pre-effect."""
        if self._checkpoint is None:
            raise make_mhs_error("MHS.CAPABILITY.NOT_BOUND", "JSON checkpoint profile is not configured",
                                 {"retryable": False})
        if self._checkpoint_fault:
            raise make_mhs_error("MHS.DEVICE.FAULTED", self._checkpoint_fault, {"retryable": False})
        world = snapshot.get("world") if type(snapshot) is dict and set(snapshot) == {"world"} else None
        fields = {"observation", "reward", "terminated", "truncated", "tick", "episode", "seed", "info",
                  "native_checkpoint"}
        if type(world) is not dict or set(world) != fields:
            raise make_mhs_error("MHS.CONFLICT.SNAPSHOT_MISMATCH", "not a declared Gym JSON checkpoint state",
                                 {"retryable": False})
        world = self._checkpoint_json(world)
        checkpoint = world["native_checkpoint"]
        expected = {"profile", "configuration_digest", "native_state", "pending_seed"}
        if self._physics_timing is not None:
            expected |= {"simulation_timing", "physics_clock"}
        valid = (type(checkpoint) is dict and set(checkpoint) == expected
                 and checkpoint.get("profile") == "json_state_v1"
                 and checkpoint.get("configuration_digest") == self._checkpoint.digest
                 and type(world["observation"]) is dict and type(world["info"]) is dict
                 and all(type(world[k]) is bool for k in ("terminated", "truncated"))
                 and all(type(world[k]) is int and world[k] >= 0 for k in ("tick", "episode"))
                 and (world["reward"] is None or type(world["reward"]) in (int, float)))
        if valid:
            valid = all(value is None or (type(value) is int and value >= 0)
                        for value in (world["seed"], checkpoint["pending_seed"]))
        if self._physics_timing is not None and valid:
            clock = checkpoint["physics_clock"]
            valid = (checkpoint["simulation_timing"] == canonical.digest(self.timing_descriptor())
                     and world["tick"] % self._physics_timing.decimation == 0
                     and type(clock) in (int, float) and math.isfinite(clock) and clock >= 0)
        if not valid:
            raise make_mhs_error("MHS.CONFLICT.SNAPSHOT_MISMATCH", "Gym checkpoint fields/configuration differ",
                                 {"retryable": False})
        return world

    @contextmanager
    def restore_admission(self, stop_changed=None):
        """Own all restore preparation/effects; nested rollback retains the original stop epoch."""
        epoch = self.estop_epoch
        with self._native_admission(), self._lock:
            previous = self._restore_admission_epoch
            previous_check = self._restore_stop_check
            self._restore_admission_epoch = epoch if previous is None else previous
            self._restore_stop_check = previous_check or stop_changed
            try:
                self._check_restore_stop()
                yield
            finally:
                self._restore_admission_epoch = previous
                self._restore_stop_check = previous_check

    def _check_restore_stop(self) -> None:
        self.ensure_open()
        if self._effects_latched():
            raise make_mhs_error("MHS.SAFETY.ESTOP_ENGAGED",
                                 "checkpoint restore was not executed: the e-stop latch is engaged",
                                 {"retryable": False, "details": {"preempted_by_estop": True}})
        self._refuse_if_estopped(self._restore_admission_epoch, "checkpoint restore")
        if self._restore_stop_check is not None and self._restore_stop_check():
            raise make_mhs_error("MHS.SAFETY.ESTOP_ENGAGED",
                                 "checkpoint restore was preempted by the endpoint e-stop",
                                 {"retryable": False, "details": {"preempted_by_estop": True}})

    def restore(self, snapshot: Any) -> dict[str, Any]:
        if self._effects_latched():
            raise make_mhs_error("MHS.SAFETY.ESTOP_ENGAGED",
                                 "checkpoint restore was not executed: the e-stop latch is engaged",
                                 {"retryable": False, "details": {"preempted_by_estop": True}})
        with self.restore_admission():
            world = self.validate_restore(snapshot)
            _getter, setter = self._checkpoint_access()
            checkpoint = world["native_checkpoint"]
            self._check_restore_stop()
            if self._physics_timing is not None:
                if self._timing_fault:
                    raise make_mhs_error("MHS.DEVICE.PRECONDITION_UNMET",
                                         "timing fault requires explicit verified reset or reopen",
                                         {"retryable": False})
                self._physics_timing.check_timestep(self._env_attr)
            try:
                self._check_restore_stop()
                completion = setter(copy.deepcopy(checkpoint["native_state"]))
                if completion is not None:
                    self._checkpoint_fault = (
                        "json_state_v1 setter must complete synchronously and return None; "
                        "unsupported completion cannot be reconciled on this bridge")
                    raise ValueError(self._checkpoint_fault)
                # The normalized observation is adapter-owned. It is never fed to
                # a native setter or guessed back into a native array/tuple codec.
                self._restored_observation = world["observation"]
                self._last_reward = world["reward"]
                self._terminated = world["terminated"]
                self._truncated = world["truncated"]
                self._tick = world["tick"]
                self._episode = world["episode"]
                self._seed = world["seed"]
                self._pending_seed = checkpoint["pending_seed"]
                self._last_info = world["info"]
                # Lifetime admission budget is deliberately not restorable.
                if self._physics_timing is not None:
                    clock = self._physics_timing.sample(self._env_attr)
                    if clock != checkpoint["physics_clock"]:
                        raise ValueError("restored physics clock differs from the saved clock")
                    self._timing_last_clock = clock
                actual = self.world_state()
                self._check_restore_stop()
                if canonical.digest(actual) != canonical.digest(world):
                    raise ValueError("native getter did not reproduce the declared checkpoint")
            except Exception as exc:
                if self._physics_timing is not None:
                    self._timing_fault = str(exc)
                raise make_mhs_error("MHS.OUTCOME.UNKNOWN", f"checkpoint restore verification failed: {exc}",
                                     {"retryable": False, "details": {"may_have_effect": True}}) from exc
        return {"world": actual}

    def safety_status(self) -> dict[str, Any]:
        if self._closed or self._checkpoint_fault or self._restore_admission_epoch is not None:
            return {"safe_state": {"achieved": False}}
        if self._owned_loop is not None and (self._owned_loop.owns_any() or self._stop_unconfirmed):
            # Owned native work (in progress or abandoned after its bound) may still change the world.
            return {"safe_state": {"achieved": False}}
        if self._host is not None:
            state = self._host.state()
            # A world call in flight or owned, an unconfirmed stop, or a host that failed, died or broke: whatever
            # it launched may still run.
            if state["world"] is not None or self._stop_unconfirmed or state["state"] not in ("new", "ready"):
                return {"safe_state": {"achieved": False}}
        # Every native step, reset and checkpoint call holds the mutation lock. While one is in flight
        # the world may still change: never report the safe state then (non-blocking; e-stop attempts
        # first wait, bounded, through settle_native_work).
        if not self._lock.acquire(blocking=False):
            return {"safe_state": {"achieved": False}}
        self._lock.release()
        return {}

    def settle_native_work(self, timeout_s: float) -> bool:
        """Wait at most ``timeout_s`` for an in-flight native step, reset or checkpoint call to end.

        Called by the endpoint's e-stop attempt (never under the server lock). It
        takes the mutation lock only to observe that it is free and releases it
        at once; with an owned loop it then waits for owned work to settle.
        Returns True when nothing native is in flight; it never cancels anything.
        """
        deadline = time.monotonic() + max(0.0, float(timeout_s))
        if not self._lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
            return False
        self._lock.release()
        if self._owned_loop is not None:
            return self._owned_loop.wait_idle(max(0.0, deadline - time.monotonic()))
        if self._host is not None:
            return self._host.wait_world_idle(max(0.0, deadline - time.monotonic()))
        return True

    def estop(self, reason: str = "", ctx: Any = None) -> Any:
        # The epoch, the latch and the pending mark move together, before any native
        # stop. A direct caller is refused even when this attempt later reports the
        # safe state unverified. The pending mark stays set until this call returns,
        # so reset cannot release the latch in the gap before the attempt publishes.
        with self._stop_state:
            self._engage_estop()  # independent of the native/checkpoint lock
            self._estop_latched = True
            self._stop_paths_pending += 1
        try:
            if self._owned_loop is not None:
                return self._estop_owned()
            if self._host is not None:
                return self._estop_hosted()
            return self.safe_state(ctx)
        finally:
            with self._stop_state:
                self._stop_paths_pending -= 1

    def safe_state(self, ctx: Any = None) -> Any:
        if self.safety_status().get("safe_state", {}).get("achieved") is False:
            loop = self._owned_loop
            owned = (loop.owned() or loop.owned_stop()) if loop is not None else None
            hosted = None
            if self._host is not None:
                state = self._host.state()
                if state["world"] is not None:
                    hosted = f"native {state['world'].get('op')} in the simulator host is still owned"
                elif state["state"] not in ("new", "ready"):
                    hosted = f"the simulator host is not running ({state['reason'] or state['state']})"
            reason = ("bridge is closed or closing" if self._closed else
                      self._checkpoint_fault or hosted or
                      (f"native {owned['kind']} is still owned" if owned else self._stop_unconfirmed) or
                      "native checkpoint/step work is still active")
            raise make_mhs_error("MHS.OUTCOME.UNKNOWN", "safe state is unverified: " + reason,
                                 {"retryable": False, "details": {"safe_state_achieved": False}})
        return {}

    def reset(self, ctx: Any = None) -> Any:
        # Taken before any hook an e-stop could re-enter. A newer e-stop keeps the latch.
        epoch = self.estop_epoch
        self.ensure_open()
        # An e-stop that already advanced the epoch and has not returned still owns
        # the latch. Owned work and ``_stop_unconfirmed`` are empty in the gap
        # before the native stop is submitted and between a hosted stop and its
        # read-back. Refuse before any unfence.
        self._refuse_pending_stop()
        # A safety reset must not unlatch an opaque checkpoint setter that can
        # still overwrite the stop state. E-stop itself never takes this lock.
        if self._checkpoint_fault:
            raise make_mhs_error("MHS.SAFETY.RESET_REFUSED", self._checkpoint_fault, {"retryable": False})
        if self._checkpoint is None:
            # The checkpoint branch below has always refused while native work runs; so does every bridge now.
            if not self._lock.acquire(blocking=False):
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     "a native step or reset is still running; wait for it to end",
                                     {"retryable": False})
            self._lock.release()
        if self._owned_loop is not None:
            owned = self._owned_loop.owned() or self._owned_loop.owned_stop()
            if owned is not None:
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     f"native {owned['kind']} is still owned; wait until it settles",
                                     {"retryable": False, "details": {"owned": owned}})
            if self._stop_unconfirmed:
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     f"the remote stop is unconfirmed ({self._stop_unconfirmed}); engage the e-stop "
                                     "again until it is confirmed", {"retryable": False})
        if self._host is not None:
            state = self._host.state()
            if state["world"] is not None:
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     f"native {state['world'].get('op')} in the simulator host is still owned; wait "
                                     "until it settles", {"retryable": False, "details": {"owned": state["world"]}})
            if self._stop_unconfirmed:
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     f"the simulator stop is unconfirmed ({self._stop_unconfirmed}); engage the e-stop "
                                     "again until it is confirmed", {"retryable": False})
            if state["state"] not in ("new", "ready"):
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     f"the simulator host is not running ({state['reason'] or state['state']})",
                                     {"retryable": False})
            if state["state"] == "ready" and state["fenced"]:
                if self.estop_epoch != epoch:
                    # An e-stop landed during this reset. Leave the fence and the latch.
                    return {}
                # Same epoch, stop still in flight: do not unfence.
                self._refuse_pending_stop()
                try:
                    self._host.unfence()   # world calls are accepted again; the simulator itself is not changed
                except Exception as exc:  # noqa: BLE001 - the latch stays until the host confirms
                    why = f"the simulator host did not lift its fence ({type(exc).__name__}: {exc})"
                    raise make_mhs_error("MHS.SAFETY.RESET_REFUSED", why[:300], {"retryable": False}) from exc
                if self.estop_epoch != epoch:
                    return {}
                self._refuse_pending_stop()
        if self._checkpoint is not None:
            if not self._lock.acquire(blocking=False):
                raise make_mhs_error("MHS.SAFETY.RESET_REFUSED",
                                     "checkpoint/step work is still running; wait for native completion",
                                     {"retryable": False})
            self._lock.release()
        with self._stop_state:
            # Re-check with the epoch. A stop still in flight for this epoch keeps
            # the latch. A newer epoch keeps it too, and reset still returns {}.
            pending_same_epoch = self._stop_paths_pending > 0 and self.estop_epoch == epoch
            if self.estop_epoch == epoch and not pending_same_epoch:
                self._estop_latched = False
        if pending_same_epoch:
            self._refuse_pending_stop()
        return {}

    def close(self) -> None:
        with self._lifecycle:
            # Irreversible admission fence, set before any native close call.
            self._closed = True
            cleanup = self._claim_cleanup()
        if cleanup:
            self._cleanup_native()

    def describe(self) -> dict[str, Any]:
        described = super().describe()
        described.update(
            {
                "env_id": self._env_id,
                "modules": None if self._modules is None else list(self._modules),
                "render_mode": self._render_mode,
                "seed": self._seed,
                "autoreset": self.autoreset,
                "snapshot_supported": self.snapshot_supported,
                "gym_available": self.available(),
            }
        )
        if self._checkpoint_opt_out is not None:
            described["checkpoint_opt_out"] = self._checkpoint_opt_out
        if self._async is not None:
            described["asynchronous"] = self.async_status()
        if self._host is not None:
            described["isolated_process"] = self.host_status()
        if self._dm_env is not None:
            described["dm_env"] = self._dm_env.descriptor()
        return described


def _plain_scalar(value: Any) -> Any:
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return item()
        except (TypeError, ValueError):
            return value
    return value


def _is_json(value: Any) -> bool:
    try:
        jsonable(value)
    except MappingError:
        return False
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """Not a launcher: print the usage line and return 2."""

    return _bridge_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
