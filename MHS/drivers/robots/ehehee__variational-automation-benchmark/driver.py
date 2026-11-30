"""OpenMHS driver for gh.ehehee/variational-automation-benchmark: the single-arm VAB environment.

The upstream is a robosuite/MuJoCo manipulation benchmark whose task is a YAML file.  The card's ``helper`` is
``MujocoDriver``, but the clone ships no MJCF model (``models`` is empty) and the device class is a robosuite
environment, not a bare MuJoCo model: ``VABEnv`` subclasses ``SingleArmEnv`` and builds its scene at run time
(``libero/libero/vab/env.py:50`` and ``:116-156``).  This package is therefore a direct ``Driver`` over ``VABEnv``,
which is the card's ``decision`` (``direct-driver``); the ``MujocoDriver`` helper is not used (RESULT.json).

The two bound capabilities are ``cap.world.step.v1`` and ``cap.world.reset.v1``.  On the fake backend a step applies
the control vector in ``action.values`` once per tick and calls the stand-in ``step``; a short vector is padded and
values outside -1..1 are accepted, and the catalogue class's 5000 ms bound is left in place.  On the sim backend
``ticks`` counts 2 ms physics ticks: one ``VABEnv.step`` runs per 25 counted physics ticks (the 50 ms control
period), and a request of several of those calls stops on cancellation or failure without dispatching the rest.
The action is the seven-value OSC_POSE vector bounded by -1 and 1, and the execution bound is 30000 ms.  A reset calls
``VABEnv.reset(init_index=seed)`` and returns the selected initial-state index as the required ``seed`` output.
The README calls the 50 initial states of a single-arm task "seeds" and calls ``reset(init_index=i)``
(``README.md:42-43``), so the reset input maps the catalogue's integer ``seed`` to the environment's own
initial-state selector.  ``cap.world.seed.v1`` is deliberately not bound: VABEnv exposes no random-number-generator
seed, and the integer would have to pretend to be one.

The sim action is the seven-value single-arm OSC_POSE control: position deltas x, y and z, three axis-angle
orientation components, then the gripper command.  ``VABEnv.action_dim`` returns ``robots[0].action_dim``
(``env.py:282-283``) and does not state 7 or [-1, 1].  The README sizes every action with ``env.action_dim``
(``README.md:46``), and the task YAML selects one panda with OSC_POSE (``TASK_YAML:4``).  The clone loads that
controller through ``suite.load_controller_config`` (``env.py:74-75``) and does not state the numeric limits.  The
-1 and 1 bounds are robosuite 1.4.0's OSC_POSE ``input_max`` and ``input_min`` at
``controllers/config/osc_pose.json:3-4`` and the single-arm gripper bounds, which ``requirements.txt:1`` names and
the pinned tree does not vendor, so they are not source citations.  DRV-021 therefore marks the sim ``action.values``
limit ``operator_required``.  ``site-limits.example.json`` supplies -1..1 for the conformance run.  The sim binding
still fixes the array at seven values and refuses a wrong length before ``VABEnv.step``.  The fake binding does not
publish that length or envelope.

On the real simulator the first ``VABEnv.step`` of a fresh endpoint runs the task's OSC_POSE controller for the
first time.  robosuite 1.4.0, the clone's pinned dependency (``requirements.txt:1``), decorates its controller and
transform helpers with ``numba.jit(nopython=True, cache=True)`` (``robosuite/utils/numba.py:9-11``, enabled at
``robosuite/macros.py:20``; ``robosuite/utils/control_utils.py:7,43,85`` and
``robosuite/utils/transform_utils.py:316,461``), so that first step compiles the remaining kernels; later steps
reuse them.  The orchestrator measured the first step at 5.2 s and later steps at 1.4-1.7 s (2026-11-28,
linux/arm64, loaded machine; reset 1.4-1.6 s), so the class's 5000 ms bound ended the first step as ``unknown``
with ``MHS.OUTCOME.TIMEOUT`` before it finished.  The sim binding therefore declares ``max_duration_ms=30000``,
the same execution budget the reset class declares.  It stays non-long-running, as in
``robots/google-research__ravens``: a slow step then returns its final receipt instead of a non-terminal
``running`` receipt that the conformance client does not poll.  That measurement is the orchestrator's, not an
upstream duration guarantee.  The fake binding keeps the catalogue class's 5000 ms bound.

The device is simulated (R0): there is no hardware backend and no e-stop path to a machine.  The fake backend
(``fake.py``) is the package's own pure Python stand-in; robosuite, MuJoCo and numpy were not installed where the
gate ran, so it was never compared with the upstream environment.  The observation carries the two cameras as
compact placeholder frames; the real task YAMLs request 128 x 128 x 3 (``README.md:93-94``), which is named in the
fidelity gaps.

The ``sim`` backend builds the README quick-start task with the real ``VABEnv``.  The upstream documents an editable
install (``README.md:31-32``); it is required here because ``setup.py:13-18`` installs only the ``find_packages()``
Python modules and declares no ``package_data``, so a normal wheel omits ``libero/libero/assets`` while ``VABEnv``
resolves the arena scene and every object XML under that directory (``env.py:36-38``, ``:66-67``, ``:149-151``).
The gate installs the pinned tree editable and mounts it read-only at ``/src``; the factory only imports the real
package, loads the YAML with the upstream ``load_task`` (``loader.py:11-24``) and calls the upstream
``task.make_env()`` (``schema.py:87-94``).  The factory passes ``hard_reset=False``, overriding the constructor
default ``True`` (``env.py:59``).  Reset applies the indexed object poses and clears the predicate scratch
(``env.py:189-212``).  With that override, robosuite 1.4.0 reuses the compiled model
(``environments/base.py:247-258``) instead of destroying and rebuilding it, and its OSMesa context, on another
thread.  This package is model-authored and unreviewed; the fake backend is checked here and the orchestrator's
container is the check for the sim backend.
"""

import copy
import math
from collections.abc import Mapping
from pathlib import Path

from mhs import canonical
from mhs.driver import Driver, DriverDefinitionError, DriverFailed, Fact, Field, Limit, action, read

ENV = "libero/libero/vab/env.py"
BIMANUAL = "libero/libero/vab/bimanual_env.py"
SCHEMA = "libero/libero/vab/schema.py"
LOADER = "libero/libero/vab/loader.py"
HOPE_OBJECTS = "libero/libero/envs/objects/hope_objects.py"
SCANNED_OBJECTS = "libero/libero/envs/objects/google_scanned_objects.py"
README = "README.md"
SETUP = "setup.py"
TASK_YAML = "tasks/libero_object_target_pos_var20x20/pick_up_the_cream_cheese_and_place_it_in_the_basket.yaml"
#: Served sim width.  env.py:282-283 returns robots[0].action_dim and does not state 7; README.md:46 sizes actions with it.
ACTION_DIM = 7
#: ``_filter_obs`` returns exactly these two keys (env.py:275).  Proprio names are the destinations it copies
#: (env.py:266-274); a key is present only when the raw observation has it.
OBSERVATION_KEYS = frozenset({"images", "proprio"})
PROPRIO_KEYS = frozenset({"joint_pos", "joint_vel", "eef_pos", "eef_quat", "gripper_qpos"})
#: Latch texts.  They do not include the rejected value or ``str(exception)`` (``str(RuntimeError())`` is empty).
RESET_FAULT = "native reset failed"
RESULT_FAULT = "invalid native result; observation may be stale"
#: Numpy dtype kinds an observation leaf may hold.  ``b`` is boolean; ``i`` ``u`` ``f`` are real numbers.
_OBSERVATION_DTYPES = frozenset("biuf")
_REAL_DTYPES = frozenset("iuf")
_INFO_KEYS = ("success", "language", "completion_rate")
#: Physics tick of the pinned robosuite 1.4.0 dependency (macros.py:11 ``SIMULATION_TIMESTEP = 0.002``), written
#: into the model option (models/world.py:13) and stored as ``model_timestep`` (environments/base.py:178).
PHYSICS_TIMESTEP_MS = 2.0
#: Native control calls per physics-tick request.  ``control_freq`` 20 (env.py:56, :103) is a 50 ms period, and
#: ``int(control_timestep / model_timestep)`` is 25 (environments/base.py:388-393).
CONTROL_DECIMATION = 25
#: Execution budget of the sim ``cap.world.step.v1`` binding only.  The first step compiles robosuite 1.4.0's
#: numba-jitted OSC and transform helpers (``requirements.txt:1``); the catalogue class's 5000 ms bound cut the
#: orchestrator's measured 5.2 s first step (2026-11-28, linux/arm64, loaded machine).  The sim binding takes the
#: reset class's 30000 ms budget instead.  The step is not marked ``long_running``: a slow step must return its
#: final receipt, not the non-terminal ``running`` receipt that the conformance client does not poll.  The fake
#: binding keeps the catalogue 5000 ms bound.  This is a declared execution bound, not an upstream duration guarantee.
STEP_MAX_DURATION_MS = 30000
#: Opt-in physics-tick accounting for the sim backend (FID-015).  A plain ``Driver`` does not apply this map; the
#: sim instance model and ``step``/``reset`` below do.  Attribute paths are the constructed ``VABEnv`` members:
#: ``MjSim.model`` forwards ``opt`` and ``MjSim.data`` forwards ``time`` (robosuite 1.4.0 binding_utils.py).
SIM_TIMING = {
    "mode": "physics_ticks_v1",
    "control_decimation": CONTROL_DECIMATION,
    "physics_timestep_attr": "sim.model.opt.timestep",
    "physics_clock_attr": "sim.data.time",
    "native_autoreset": False,
    "reset_advances_physics": False,
    "source_refs": [
        "libero/libero/vab/env.py:56",
        "libero/libero/vab/env.py:103",
        "requirements.txt:1",
        "robosuite/macros.py:11",
        "robosuite/models/world.py:13",
        "robosuite/environments/base.py:178",
        "robosuite/environments/base.py:388-393",
        "libero/libero/vab/env.py:200-212",
        "robosuite/environments/base.py:247-258",
        "robosuite/utils/binding_utils.py:244-260",
        "robosuite/utils/binding_utils.py:555-571",
        "robosuite/utils/binding_utils.py:1058-1084",
    ],
}


class NativeContractError(ValueError):
    """A native result is not what the pinned ``VABEnv`` returns.  The message names the field, not the value."""


def _numpy_kind(value):
    """``array``, ``scalar``, or ``None``.  Numpy is recognised by its type, not by importing it or by ``tolist``."""

    module = getattr(type(value), "__module__", "")
    if not isinstance(module, str) or not (module == "numpy" or module.startswith("numpy.")):
        return None
    names = {item.__name__ for item in type(value).__mro__}
    if "ndarray" in names and "generic" not in names:
        return "array"
    if "generic" in names:
        return "scalar"
    return None


def _dtype_kind(value):
    dtype = getattr(value, "dtype", None)
    kind = getattr(dtype, "kind", None)
    return kind if isinstance(kind, str) else None


def _plain(value):
    """JSON for a value the native-result check has already accepted.  An unsupported leaf raises.

    A numpy array or scalar is converted with its own ``tolist``.  Any other object that merely has
    ``tolist`` is refused here as well, so a missed check cannot stringify it.
    """

    kind = _numpy_kind(value)
    if kind is not None:
        return _plain(value.tolist())
    if isinstance(value, Mapping):
        converted = {}
        for key, item in value.items():
            if isinstance(key, bool) or not isinstance(key, str):
                raise NativeContractError("a mapping key must be a string")
            converted[key] = _plain(item)
        return converted
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, bool):
        return bool(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise NativeContractError("a number must be finite")
        return value
    raise NativeContractError("a value is not a number, boolean, list, mapping or numpy array")


def _mapping_items(value, what: str):
    """``value`` as a mapping.  A list, a string and an object that only has ``tolist`` are refused."""

    if not isinstance(value, Mapping):
        raise NativeContractError(f"{what} must be a mapping")
    try:
        keys = set(value)
    except TypeError as exc:
        raise NativeContractError(f"{what} must be a mapping") from exc
    return keys


def _array_is_finite(value) -> bool:
    """Every element of a float array is finite.  Integer and boolean arrays have no non-finite values."""

    flat = getattr(value, "flat", None)
    if flat is None:
        return False
    for item in flat:
        try:
            number = float(item)
        except (TypeError, ValueError):
            return False
        if not math.isfinite(number):
            return False
    return True


def _accept_observation_leaf(value) -> None:
    """One leaf of ``_filter_obs`` (env.py:255-275).

    Allowed: a numpy array or numpy scalar whose dtype kind is boolean or numeric, a Python ``int``,
    ``float`` or ``bool``, and a list or mapping of those.  A string, ``None``, a tuple and an arbitrary
    object are refused.  Every float is finite.
    """

    kind = _numpy_kind(value)
    if kind == "array":
        if _dtype_kind(value) not in _OBSERVATION_DTYPES:
            raise NativeContractError("an observation array dtype is not numeric or boolean")
        if _dtype_kind(value) == "f" and not _array_is_finite(value):
            raise NativeContractError("an observation contains a non-finite number")
        return
    if kind == "scalar":
        dtype_kind = _dtype_kind(value)
        if dtype_kind not in _OBSERVATION_DTYPES:
            raise NativeContractError("an observation scalar dtype is not numeric or boolean")
        if dtype_kind == "f" and not math.isfinite(float(value)):
            raise NativeContractError("an observation contains a non-finite number")
        return
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise NativeContractError("an observation contains a non-finite number")
        return
    if isinstance(value, list):
        for item in value:
            _accept_observation_leaf(item)
        return
    if isinstance(value, Mapping):
        _mapping_items(value, "an observation mapping")
        for key, item in value.items():
            if isinstance(key, bool) or not isinstance(key, str):
                raise NativeContractError("an observation mapping key must be a string")
            _accept_observation_leaf(item)
        return
    raise NativeContractError("an observation leaf is not an allowed number, boolean, array, list or mapping")


def _accept_observation(observation) -> dict:
    """The filtered observation, checked before it is converted.

    ``VABEnv.reset`` (env.py:212) and ``VABEnv.step`` (env.py:228) both return ``_filter_obs``.  That
    mapping has exactly ``images`` and ``proprio`` (env.py:275).  ``images`` is a mapping of camera name
    to the raw array (env.py:256-264).  ``proprio`` copies only the five names that are present
    (env.py:266-274).  The numeric lengths in README.md:54-63 are not checked by ``env.py``.
    """

    keys = _mapping_items(observation, "observation")
    if keys != set(OBSERVATION_KEYS):
        raise NativeContractError("observation must contain exactly images and proprio")
    images = observation["images"]
    proprio = observation["proprio"]
    image_keys = _mapping_items(images, "images")
    proprio_keys = _mapping_items(proprio, "proprio")
    if any(isinstance(key, bool) or not isinstance(key, str) for key in image_keys):
        raise NativeContractError("an image camera name must be a string")
    if not set(proprio_keys).issubset(PROPRIO_KEYS) or any(not isinstance(key, str) for key in proprio_keys):
        raise NativeContractError("proprio must contain only the upstream joint, eef and gripper names")
    for item in images.values():
        _accept_observation_leaf(item)
    for item in proprio.values():
        _accept_observation_leaf(item)
    candidate = _plain(observation)
    canonical.digest(candidate)
    return {"images": candidate["images"], "proprio": candidate["proprio"]}


def _real_number(value, what: str) -> float:
    """A finite real.  A boolean is not a number.  A string is not parsed.  ``None`` is refused."""

    if isinstance(value, bool) or value is None:
        raise NativeContractError(f"{what} must be a finite real number")
    kind = _numpy_kind(value)
    if kind == "scalar" and _dtype_kind(value) in _REAL_DTYPES:
        number = float(value)
    elif kind is None and isinstance(value, int):
        number = float(value)
    elif kind is None and isinstance(value, float):
        number = value
    else:
        raise NativeContractError(f"{what} must be a finite real number")
    if not math.isfinite(number):
        raise NativeContractError(f"{what} must be a finite real number")
    return number


def _accept_reward(reward) -> float:
    """The reward ``VABEnv.step`` returns unchanged from ``super().step`` (env.py:215, env.py:228).

    ``VABEnv.reward`` itself returns ``1.0`` or ``0.0`` (env.py:252-253).  The parent method is not in
    this clone, so a numpy real scalar is accepted as well as a Python ``int`` or ``float``.
    """

    return _real_number(reward, "reward")


def _accept_flag(value, what: str) -> bool:
    """Exactly a Python ``bool`` or a numpy boolean scalar.

    ``info['success']`` is ``bool(self._check_success())`` (env.py:218).  The README calls it one boolean
    (README.md:70) and ``predicates.evaluate`` is annotated ``-> bool`` (predicates.py:186).  ``done`` is the
    third element of ``super().step``, returned unchanged (env.py:215, env.py:228).  ``ignore_done``
    (env.py:58) is a constructor flag, not a 0/1 encoding.  The clone does not document 0 or 1 for either
    flag, so an int, a float, ``None`` and NaN are refused.  ``bool`` of a float is never used: ``bool`` of
    NaN is ``True``.
    """

    if isinstance(value, bool):
        return value
    if _numpy_kind(value) == "scalar" and _dtype_kind(value) == "b":
        return bool(value)
    raise NativeContractError(f"{what} must be a boolean")


def _accept_completion(value) -> float:
    """``info['completion_rate']`` is a float in ``0..1`` (README.md:72, env.py:221-227).

    The branch is ``float(delivered) / float(total)``, or ``1.0`` when the binary success flag is set and
    ``0.0`` otherwise.  A boolean is not that ratio.
    """

    number = _real_number(value, "completion_rate")
    if number < 0.0 or number > 1.0:
        raise NativeContractError("completion_rate must be a finite number in 0..1")
    return number


def _accept_text(value, what: str) -> str:
    """A string, not the result of ``str(value)``.  ``language`` is ``str`` (schema.py:35, env.py:219)."""

    if isinstance(value, str):
        return value
    raise NativeContractError(f"{what} must be a string")


def _accept_info(info) -> dict:
    """``step`` returns a mapping and always sets the three keys this driver reads (env.py:217-227).

    Other robosuite keys are ignored and are not published.  A missing key is refused rather than filled
    with a default.
    """

    keys = _mapping_items(info, "info")
    if any(key not in keys for key in _INFO_KEYS):
        raise NativeContractError("info is missing success, language or completion_rate")
    return {
        "success": _accept_flag(info["success"], "success"),
        "language": _accept_text(info["language"], "language"),
        "completion_rate": _accept_completion(info["completion_rate"]),
    }


def _accept_step(observation, reward, done, info) -> tuple:
    """One native ``step`` result, checked before any of it is stored."""

    observation_value = _accept_observation(observation)
    accepted = _accept_info(info)
    telemetry = {
        "reward": _accept_reward(reward),
        "terminated": _accept_flag(done, "done"),
        "success": accepted["success"],
        "completion_rate": accepted["completion_rate"],
        "language": accepted["language"],
    }
    canonical.digest(telemetry)
    return observation_value, telemetry


def _pinned_source_root() -> Path:
    """The checkout that holds the imported ``libero`` package and its ``tasks/`` YAML files.

    The gate installs the pinned archive editable, so ``libero.__file__`` is ``<checkout>/libero/libero/__init__.py``
    and the README's relative task path (``README.md:39``) resolves beside it.  ``/src`` is the same pinned export
    mounted by the gate; it is only a fallback for an install that lost the editable link.
    """

    import libero

    here = Path(libero.__file__).resolve()
    roots = [here.parents[2], Path("/src")]
    for root in roots:
        if (root / TASK_YAML).is_file():
            return root
    raise FileNotFoundError(f"{TASK_YAML} is not under the imported libero checkout or /src")


def _sim_timing_descriptor() -> dict:
    """The published physics-tick descriptor.  It does not open MuJoCo; the live clock is checked in ``setup``."""

    from mhs.bridge.simulation_timing import PhysicsTiming

    return PhysicsTiming(
        CONTROL_DECIMATION,
        PHYSICS_TIMESTEP_MS / 1000.0,
        SIM_TIMING["physics_timestep_attr"],
        SIM_TIMING["physics_clock_attr"],
        tuple(SIM_TIMING["source_refs"]),
    ).descriptor()


def _apply_sim_contract(model) -> None:
    """Publish physics-tick accounting, the seven-value envelope and the 30000 ms budget on a sim model copy.

    The class model stays the fake contract: an unbounded ``action.values``, no envelope, and the catalogue
    5000 ms step bound.  This mutates ``model`` and must be called on a copy.
    """

    descriptor = _sim_timing_descriptor()
    model.operating_notes = tuple(descriptor["notes"])
    step = model.binding("cap.world.step.v1")
    if step is None or not isinstance(step.input_schema, dict):
        raise DriverDefinitionError("cap.world.step.v1 is missing from the sim contract")
    step.simulation_timing = descriptor
    step.title = ("Hold the seven-value OSC_POSE action for each control call of 25 physics ticks and return "
                  "the last transition")
    constraints = dict(step.constraints)
    constraints["max_duration_ms"] = STEP_MAX_DURATION_MS
    step.constraints = constraints
    schema = copy.deepcopy(step.input_schema)
    properties = schema.setdefault("properties", {})
    ticks = dict(properties.get("ticks") or {})
    ticks.update(
        minimum=CONTROL_DECIMATION,
        maximum=(10000 // CONTROL_DECIMATION) * CONTROL_DECIMATION,
        multipleOf=CONTROL_DECIMATION,
        description="Physics ticks to advance, in multiples of 25. Physics timestep 2 ms; one VABEnv.step "
                    "per 25 ticks (control period 50 ms). Several control calls stop on cancellation or failure "
                    "without dispatching the rest. Receipt timing notes give completed ticks and duration.",
    )
    properties["ticks"] = ticks
    action_field = dict(properties.get("action") or {})
    action_properties = dict(action_field.get("properties") or {})
    values = dict(action_properties.get("values") or {})
    items = dict(values.get("items") or {})
    items["type"] = "number"
    items["x-mhs-unit"] = "1"
    values["items"] = items
    values["minItems"] = ACTION_DIM
    values["maxItems"] = ACTION_DIM
    values["description"] = ("Seven normalized values: OSC_POSE delta x, y and z, three axis-angle orientation "
                             "components, then the gripper command. The pinned clone delegates the width at "
                             "env.py:282-283 and selects the controller at env.py:74-75; it does not state "
                             "these numbers.")
    action_properties["values"] = values
    action_field["properties"] = action_properties
    action_field["description"] = ("Action held for each control call of 25 physics ticks, repeated ticks/25 times "
                                   "unless cancellation or failure stops the request.")
    properties["action"] = action_field
    step.input_schema = schema
    limits = dict(step.limits)
    # DRV-021: a Limit cites a clone line that states the bound, or it is operator_required.  No line of this
    # clone states -1 and 1.  The numbers stay in site-limits.example.json, not in this rule.
    required = Limit.operator_required(
        "The pinned clone does not state -1 or 1. env.py:74-75 only selects the controller and "
        "env.py:282-283 only returns action_dim. Both bounds are robosuite 1.4.0 "
        "controllers/config/osc_pose.json input_max 1 and input_min -1, which this clone does not vendor."
    )
    limits["action.values"] = required.to_json()
    step.limits = limits
    step.operator_reasons = {**step.operator_reasons, "action.values": required.reason}
    tick = model.param("tick")
    if tick is not None:
        tick.field = Field("integer", unit="1",
                           description="Verified physics ticks since reset; a lower bound after a timing fault. "
                                       "Per-command completed ticks and duration are in receipt timing notes.")


def make_sim_env(**options):
    """Build the real ``VABEnv`` for the README quick-start task (``README.md:39-40``).

    ``load_task`` parses the YAML into the upstream ``Task`` and ``Task.make_env`` dispatches to ``VABEnv``
    (``loader.py:11-24``, ``schema.py:87-94``).  No constructor value is overridden except ``hard_reset``.  The
    constructor default is ``True`` (``env.py:59``); this factory passes ``False`` so reset follows robosuite's
    soft-reset branch (``environments/base.py:247-258``) and does not recreate the OSMesa context on the gate's
    worker thread.  Object poses and predicate cleanup stay ``env.py:189-212``.  The action shape, robot,
    controller, cameras, physics and initial states are the constructor's own.
    """

    from libero.vab import load_task

    task = load_task(_pinned_source_root() / TASK_YAML)
    options.setdefault("hard_reset", False)
    return task.make_env(**options)


class VABEnvDriver(Driver):
    device_id = "vab"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    native = "libero.vab.env:VABEnv"
    #: ``sim`` is the real upstream class built by ``make_sim_env``; the callable keeps the lock's all-string
    #: ``backends`` comparison (which only sees the fake entry) valid without editing driver.lock.json.
    backends = {"fake": ".fake:FakeVABEnv", "sim": make_sim_env}
    display_name = "Variational Automation Benchmark single-arm environment"
    vendor, model = "ehehee", "Variational Automation Benchmark"
    tags = ["simulation", "robosuite", "mujoco", "manipulation", "robot", "benchmark", "reinforcement-learning"]
    facts = [
        Fact("VAB is a self-contained-YAML manipulation benchmark: one file per task supplies arena, robot, objects, "
             "initial states, success predicate and language", source="vendor_doc", ref=f"{README}:3-5"),
        Fact("The documented quick start loads a task YAML with load_task, builds the environment with task.make_env(), "
             "calls reset(init_index=i), then step(action) and unpacks a four-tuple", source="vendor_doc",
             ref=f"{README}:39-46"),
        Fact("The README calls the 50 initial states of a single-arm task seeds and loops over task.n_inits",
             source="vendor_doc", ref=f"{README}:42-43"),
        Fact("The README states the observation contract: images are uint8[H,W,3] per camera, proprio is joint_pos[7], "
             "joint_vel[7], eef_pos[3], eef_quat[4] (xyzw) and gripper_qpos[2]", source="vendor_doc",
             ref=f"{README}:54-63"),
        Fact("Success is returned only as info['success']; a multi-target predicate also surfaces completion_rate in "
             "0..1 and delivery_progress()", source="vendor_doc", ref=f"{README}:69-73"),
        Fact("The README example sets cameras agentview and robot0_eye_in_hand at camera_height 128 and camera_width "
             "128", source="vendor_doc", ref=f"{README}:92-94"),
        Fact("The README lists 62 tasks across 8 suites under tasks/", source="vendor_doc", ref=f"{README}:9"),
        Fact("load_task resolves the YAML path, parses it with yaml.safe_load and validates it into a Task",
             source="upstream_code", ref=f"{LOADER}:11-24"),
        Fact("Task.make_env dispatches to VABBimanualEnv when the YAML lists two robots and to VABEnv otherwise",
             source="upstream_code", ref=f"{SCHEMA}:87-94"),
        Fact("VABEnv subclasses robosuite's SingleArmEnv", source="upstream_code", ref=f"{ENV}:50"),
        Fact("VABEnv selects renderer='mujoco' and passes the task's control frequency, horizon and camera names to "
             "robosuite", source="upstream_code", ref=f"{ENV}:103-112"),
        Fact("reset(init_index) defaults to task.default_init_index, applies that initial state and returns the "
             "filtered observation", source="upstream_code", ref=f"{ENV}:200-212"),
        Fact("reset raises IndexError when init_index is not below len(task.inits)", source="upstream_code",
             ref=f"{ENV}:189-193"),
        Fact("step unwraps robosuite's (obs, reward, done, info), adds success, language and completion_rate to info, "
             "and returns the filtered observation", source="upstream_code", ref=f"{ENV}:214-228"),
        Fact("The filtered observation has exactly the images and proprio keys; images are keyed by the task camera "
             "names and proprio holds joint_pos, joint_vel, eef_pos, eef_quat and gripper_qpos", source="upstream_code",
             ref=f"{ENV}:255-275"),
        Fact("language_instruction returns task.language and action_dim returns robots[0].action_dim",
             source="upstream_code", ref=f"{ENV}:277-283"),
        Fact("delivery_progress returns a (delivered, total) pair or None, and reward is 1.0 on success and 0.0 "
             "otherwise", source="upstream_code", ref=f"{ENV}:239-253"),
        Fact("The bimanual class is VABBimanualEnv, a TwoArmEnv subclass", source="upstream_code",
             ref=f"{BIMANUAL}:38"),
        Fact("VABBimanualEnv.action_dim is the sum of both robots' action dimensions", source="upstream_code",
             ref=f"{BIMANUAL}:215-217"),
        Fact("The task YAML example names robot panda with controller OSC_POSE and the two cameras at 128 x 128",
             source="upstream_code", ref=f"{TASK_YAML}:4-7"),
        Fact("The smoke test asserts the observation keys are exactly images and proprio, asserts the agentview shape "
             "from the task's camera height and width, and asserts success and language in info", source="upstream_code",
             ref="tests/test_smoke.py:32-44"),
        Fact("requirements.txt pins robosuite 1.4.0 with numpy, opencv-python, matplotlib, pyyaml and pydantic",
             source="vendor_doc", ref="requirements.txt:1-6"),
        Fact("requirements.txt pins robosuite 1.4.0; robosuite 1.4.0 wraps its transform and control helpers "
             "(utils/control_utils.py:7,43,85 and utils/transform_utils.py:316,461) with "
             "numba.jit(nopython=True, cache=True) through utils/numba.py:9-11, enabled by macros.py:20, so the "
             "first call into them compiles the kernels", source="vendor_doc", ref="requirements.txt:1"),
        Fact("VABEnv.step is the first policy-step call into the task's OSC_POSE controller (env.py:214-228); the "
             "controller's set_goal and run_controller then first call the numba-jitted helpers, so the first step "
             "pays a one-time compile and later steps reuse it. The orchestrator measured 5.2 s for the first step, "
             "1.4-1.7 s for later steps and 1.4-1.6 s for reset on 2026-11-28 (linux/arm64, loaded machine); those "
             "numbers are the orchestrator's measurement, not an upstream duration guarantee", source="upstream_code",
             ref=f"{ENV}:214-228"),
        Fact("setup.py declares python_requires >=3.8 and name libero", source="upstream_code", ref="setup.py:12-18"),
        Fact("The README installs the checkout with pip install -r requirements.txt and pip install -e .",
             source="vendor_doc", ref=f"{README}:31-32"),
        Fact("The README quick start loads the cream-cheese/basket task YAML with load_task and builds it with "
             "task.make_env()", source="vendor_doc", ref=f"{README}:39-40"),
        Fact("setup.py installs find_packages(where='libero') with package_dir and include_package_data=True but "
             "declares no package_data, and the commit has no MANIFEST.in, so a normal wheel carries the Python "
             "modules and not libero/libero/assets", source="upstream_code", ref=f"{SETUP}:11-18"),
        Fact("VABEnv resolves the arena scene XML under libero/libero/assets next to its own module (defined at "
             ":36-38, joined at :66-67)", source="upstream_code", ref=f"{ENV}:36-38"),
        Fact("VABEnv builds every task object from the registry with cls(name=spec.id)",
             source="upstream_code", ref=f"{ENV}:149-151"),
        Fact("HopeBaseObject opens its XML and meshes under assets/ relative to its own module file (:9, :16-20), "
             "and GoogleScannedObject does the same (google_scanned_objects.py:10, :20-24)", source="upstream_code",
             ref=f"{HOPE_OBJECTS}:9"),
        Fact("The VABEnv constructor exposes hard_reset with default True (:59) and forwards it to robosuite "
             "(:89-114)", source="upstream_code", ref=f"{ENV}:51-62"),
        Fact("VABEnv.reset keeps hard_reset=False callers correct: it pops the stateful predicate scratch instead "
             "of relying on the rebuild", source="upstream_code", ref=f"{ENV}:200-212"),
        Fact("The constructor sets initialization_noise=None, control_freq=20, use_camera_obs=True, "
             "has_offscreen_renderer=True and renderer='mujoco' (:54-56, :95-112)", source="upstream_code",
             ref=f"{ENV}:54-56"),
        Fact("The task YAML selects panda with OSC_POSE, and the README sizes every action with env.action_dim "
             "(README.md:46)", source="upstream_code", ref=f"{TASK_YAML}:4-7"),
        Fact("VABEnv loads the task's controller configuration with suite.load_controller_config(default_controller="
             "controller or task.robot.controller)", source="upstream_code", ref=f"{ENV}:74-75"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the observation, reward and tick stay readable")
    #: The fake's contract (spec 05-fidelity FID-002), not the sim backend's.  ``fake.py`` is a pure-Python
    #: placeholder that keeps a joint vector and moves it; it integrates no dynamics, so the honest level is F0.
    #: ``fidelity_by_backend["sim"]`` below is the real robosuite/MuJoCo environment's contract.
    fidelity = {
        "engine": "analytic:libero.vab.env/VABEnv fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "reset_required",
            "notes": "the reset input is the fake's initial-state index (the README calls the initial states seeds), "
                     "and the fake applies a deterministic placeholder offset, so one init index and one action "
                     "sequence repeat a fake trajectory; the fake exposes no random-number seed, so "
                     "cap.world.seed.v1 is not bound and no claim is made about the upstream physics",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake backend is not robosuite/MuJoCo: it keeps a placeholder joint vector, applies a "
            "first-order motion of it and resolves no contact, controller, actuator or free-joint dynamics; it "
            "never evaluates the YAML success predicate and always reports success False",
            "the fake returns 2 x 2 x 3 pixel frames per camera, while the real task YAMLs set camera_height 128 and "
            "camera_width 128 (README.md:93-94); the fake's proprio arrays use the documented lengths but Python "
            "floats instead of float32 numpy arrays",
            "the fake was never compared with the upstream environment: robosuite 1.4.0, MuJoCo, numpy and pyyaml "
            "were not installed where the gate ran",
            "the fake serves one single-arm stand-in with no task YAML loaded; the real environment is built by the "
            "sim backend from the README quick-start YAML, and VABBimanualEnv is not bound",
            "the fake's control step is a placeholder 50 ms; there is no wall-clock pacing (realtime_factor 0)",
            "rendering is not served as a capability: the fake produces placeholder images, and cap.world.* binds no "
            "render class and no artifact store",
            "snapshot and restore are not offered: the fake exposes no get_state/set_state",
            "no physical robot is modelled and nothing was validated against hardware",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  ``VABEnv`` is a robosuite ``SingleArmEnv``
    #: (env.py:15-17, :50) over MuJoCo.  ``timestep_ms`` is the 2 ms physics timestep.  The control period is 50 ms
    #: at ``control_freq`` 20 (env.py:56, :103) with decimation 25.  Reset applies one YAML initial state
    #: (env.py:200-212) and does not establish a repeatable trajectory.  The sim factory builds the README
    #: quick-start task (README.md:39-40) with ``hard_reset=False`` (driver.py make_sim_env).  The fake's F0 above
    #: is replaced by this F1 for the sim endpoint.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:libero.vab.env/VABEnv",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "Reset selects one YAML initial state and rejects an index that is not below "
                         "len(task.inits) (env.py:189-212). The required argument named seed is that "
                         "initial-state selector (init_index), not an RNG seed. Two fresh endpoints given index "
                         "20261129 on 2026-11-29 both recorded a failed reset (MHS.DEVICE.PRECONDITION_UNMET) and "
                         "then diverged at the first step after that failure. Those runs do not compare one "
                         "scenario. Two completed resets with the same valid index are required before a "
                         "same-scenario comparison. No determinism guarantee is declared.",
            },
            "timestep_ms": PHYSICS_TIMESTEP_MS,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 uses MuJoCo contacts from the task's scene and object assets, the selected OSC_POSE controller "
                "and the task's camera settings. Contact and actuator fidelity have no physical validation record "
                "for this endpoint. The scene and objects are composed at env.py:128-156; the cream-cheese collision "
                "geom sets friction and solver parameters "
                "(libero/libero/assets/stable_hope_objects/cream_cheese/cream_cheese.xml:8-10); the floor plane is "
                "libero/libero/assets/scenes/libero_floor_base_style.xml:26-30; the controller is loaded at "
                "env.py:73-75 and cameras, control_freq and renderer are forwarded at env.py:96-112.",
                "The physics timestep is 2 ms (robosuite 1.4.0 SIMULATION_TIMESTEP at macros.py:11, written into "
                "the model option at models/world.py:13, and stored as model_timestep at environments/base.py:178). "
                "The control period is 50 ms: VABEnv sets control_freq 20 (env.py:56) and forwards it (env.py:103), "
                "and environments/base.py:388-393 integrates int(control_timestep/model_timestep) = 25 physics steps "
                "per native step. cap.world.step.v1 ticks are 2 ms physics ticks. The sim binding dispatches one "
                "VABEnv.step per 25 counted physics ticks. A request of several control calls stops on cancellation "
                "or failure and does not dispatch the remaining calls. The receipt reports completed physics ticks "
                "and duration. There is no wall-clock pacing (realtime_factor 0).",
                "The served factory sets hard_reset=False (driver.py make_sim_env), overriding the upstream default "
                "True (env.py:59). Reset applies the indexed YAML object poses and clears the predicate cache "
                "(env.py:189-212). With hard_reset false, robosuite 1.4.0 reuses the compiled model and calls "
                "sim.reset() (environments/base.py:247-258, mj_resetData, no integration), then resets controllers "
                "and the robot (environments/robot_env.py:505-520, robots/robot.py:118-153). reset stays full.",
                "only the README quick-start task is served (README.md:39-40); the other 61 tasks and the "
                "VABBimanualEnv class are not bound by this package",
                "The served task YAML sets cameras agentview and robot0_eye_in_hand at 128 x 128 with camera_depth "
                "false (tasks/libero_object_target_pos_var20x20/pick_up_the_cream_cheese_and_place_it_in_the_basket.yaml:5-8). "
                "VABEnv enables offscreen rendering (env.py:54-55), forwards those cameras (env.py:96-112) and "
                "returns the two RGB images (env.py:255-264). OSMesa comes from MUJOCO_GL=osmesa in the sim run "
                "configuration. The driver binds no render capability and no artifact store.",
                "snapshot and restore are not offered: VABEnv exposes no get_state/set_state",
                "the sim backend was not compared with a recorded upstream trajectory; no bit-identical replay of a "
                "published run is claimed",
                "The simulator models a Franka Panda. The endpoint serves simulation only and provides no validation "
                "record against a physical Panda. The floor arena selects the OnTheGround prefix "
                "(libero/libero/vab/_arena_table.py:82-89) and OnTheGroundPanda loads robots/panda/robot.xml "
                "(libero/libero/envs/robots/on_the_ground_panda.py:7-20).",
                "The served sim envelope is seven values in [-1, 1]. The pinned clone does not state those numbers: "
                "env.py:282-283 only returns robots[0].action_dim, and env.py:74-75 only selects the controller "
                "through suite.load_controller_config. Robosuite 1.4.0 (requirements.txt:1) is not vendored here. "
                "Its OSC_POSE configuration sets input_max 1 and input_min -1 (controllers/config/osc_pose.json:3-4), "
                "and SingleArm.action_limits (robots/single_arm.py:339) uses gripper bounds -1 and 1 at "
                "single_arm.py:350 concatenated with the controller limits. Those paths are outside the pinned tree "
                "and are not source citations. DRV-021 marks the sim action.values limit operator_required. "
                "site-limits.example.json supplies -1..1. The sim binding still fixes the array at seven values.",
            ],
        },
    }
    #: Declared for the sim backend only.  The fake backend keeps one native call per catalogue tick.
    timing_by_backend = {"sim": SIM_TIMING}

    def fidelity_for(self, backend: str | None = None) -> dict:
        """The contract of the selected backend: the fake's F0 above, the real simulator's F1 for ``sim``."""

        selected = self.backend if backend is None else backend
        contract = copy.deepcopy(dict(type(self).fidelity or {}))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, Mapping):
            contract.update(copy.deepcopy(dict(override)))
        return contract

    def _driver_model(self):
        """The fake serves the class model.  A sim instance publishes physics ticks on its own copy."""

        model = type(self).driver_model()
        if self.backend != "sim":
            return model
        model = copy.deepcopy(model)
        _apply_sim_contract(model)
        return model

    # -------------------------------------------------------------- lifecycle
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._observation = {"images": {}, "proprio": {}}
        self._language = ""
        self._tick = 0
        self._episode = 0
        self._init_index = 0
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        self._timing = None
        self._timing_last_clock = None
        self._timing_fault = None
        self._startup_fault = None
        if self.backend == "sim":
            # Build on the loading thread that later closes the endpoint: the OSMesa context is created here, and
            # the factory's hard_reset=False keeps every worker-thread reset on that same context.
            self.open()

    def setup(self) -> None:
        """Start a defined sim episode; the fake keeps its published lazy-start behaviour.

        The opening ``VABEnv.reset`` is checked with the same native-result path as ``reset_world`` and
        ``step``.  A result that fails that check does not raise out of ``open``: the endpoint comes up
        faulted, reads answer with that fault, and the initial observation is left unpublished.
        """

        if self.backend != "sim":
            return
        observation = self.native.reset()
        try:
            candidate = _accept_observation(observation)
            language = _accept_text(getattr(self.native, "language_instruction", None), "language_instruction")
        except NativeContractError:
            self._startup_fault = RESET_FAULT
            self._remember_reset_fault()
            return
        self._observation = candidate
        self._language = language
        self._tick = 0
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        self._bind_physics_timing()

    def teardown(self) -> None:
        """Release the environment this driver opened; nothing is disconnected on an e-stop worker."""

        close = getattr(self.native, "close", None)
        if callable(close):
            close()

    # ------------------------------------------------------------------ state
    def _store_observation(self, observation) -> None:
        value = _plain(observation)
        self._observation = value if isinstance(value, dict) else {"value": value}

    def _refuse_faulted_start(self) -> None:
        """Reads after a failed opening reset answer with the declared fault, not with stored state."""

        if self._startup_fault is not None:
            raise DriverFailed("MHS.DEVICE.FAULTED", self._startup_fault)

    def _observation_value(self) -> dict:
        return getattr(self, "_observation", {"images": {}, "proprio": {}})

    def _language_value(self) -> str:
        return str(getattr(self, "_language", ""))

    def _tick_value(self) -> int:
        return int(getattr(self, "_tick", 0))

    def _episode_value(self) -> int:
        return int(getattr(self, "_episode", 0))

    def _init_index_value(self) -> int:
        return int(getattr(self, "_init_index", 0))

    def _reward_value(self) -> float:
        return float(getattr(self, "_reward", 0.0))

    def _success_value(self) -> bool:
        return bool(getattr(self, "_success", False))

    def _completion_value(self) -> float:
        return float(getattr(self, "_completion_rate", 0.0))

    @read("observation", type="object",
          description="Latest filtered observation: camera frames under images and robot proprioception under proprio",
          properties={
              "images": Field("object", description="Camera name to a uint8 H x W x 3 frame (the fake returns a "
                                                    "compact placeholder frame)"),
              "proprio": Field("object", description="Robot proprioception: joint_pos, joint_vel, eef_pos, eef_quat "
                                                     "and gripper_qpos"),
          })
    def observation(self) -> dict:
        self._refuse_faulted_start()
        return self._observation_value()

    @read("reward", unit="1", description="Reward of the last step, as VABEnv.step returned it")
    def reward(self) -> float:
        self._refuse_faulted_start()
        return self._reward_value()

    @read("success", type="boolean", description="Success verdict of the last step, as info['success'] carried it")
    def success(self) -> bool:
        self._refuse_faulted_start()
        return self._success_value()

    @read("completion_rate", unit="1", description="Partial-credit completion rate of the last step, as info carried it")
    def completion_rate(self) -> float:
        self._refuse_faulted_start()
        return self._completion_value()

    @read("language", type="string", description="Language instruction of the configured task")
    def language(self) -> str:
        self._refuse_faulted_start()
        return self._language_value()

    @read("tick", type="integer", unit="1", description="Control steps applied since the last reset")
    def tick(self) -> int:
        self._refuse_faulted_start()
        return self._tick_value()

    @read("episode", type="integer", unit="1", description="Resets performed since the backend opened")
    def episode(self) -> int:
        self._refuse_faulted_start()
        return self._episode_value()

    @read("init_index", type="integer", unit="1", description="Initial-state index selected by the last reset")
    def init_index(self) -> int:
        self._refuse_faulted_start()
        return self._init_index_value()

    @read("action_dim", type="integer", unit="1", description="Control width of the configured robot")
    def action_dim(self) -> int:
        self._refuse_faulted_start()
        return int(self.native.action_dim)

    # ---------------------------------------------------------------- timing
    def _env_attr(self, name: str):
        """First path component of the physics-tick attributes (``sim.model.opt.timestep``, ``sim.data.time``)."""

        return getattr(self.native, name)

    def _bind_physics_timing(self) -> None:
        """Resolve the sim clock after the opening reset and require it to be zero with no integration."""

        from mhs.bridge.simulation_timing import PhysicsTiming, TimingError

        try:
            timing = PhysicsTiming.resolve(SIM_TIMING, self._env_attr)
            clock = timing.sample(self._env_attr)
        except TimingError as exc:
            raise DriverFailed("MHS.DEVICE.FAULTED", f"physics timing unavailable: {exc}") from exc
        if clock != 0.0:
            raise DriverFailed("MHS.DEVICE.FAULTED",
                               "reset did not return the physics clock to zero without integration")
        self._timing = timing
        self._timing_last_clock = 0.0

    def _verify_reset_clock(self) -> None:
        """A sim reset must restore ``sim.data.time`` to zero.  The fake has no physics clock."""

        if self.backend != "sim":
            return
        timing = self._timing
        if timing is None:
            self._bind_physics_timing()
            return
        from mhs.bridge.simulation_timing import TimingError

        try:
            clock = timing.sample(self._env_attr)
        except TimingError as exc:
            self._timing_fault = str(exc)
            raise DriverFailed("MHS.DEVICE.FAULTED", f"physics clock after reset failed: {exc}") from exc
        if clock != 0.0:
            self._timing_fault = "reset did not return the physics clock to zero"
            raise DriverFailed("MHS.DEVICE.FAULTED", self._timing_fault)
        self._timing_last_clock = 0.0
        # The latch stays set until reset_world has validated the observation and response and published them.

    def _claim_step_report(self, ticks: int):
        """The command-local physics-tick ledger.  A server dispatch already holds one on the call context."""

        from mhs.bridge.simulation_timing import CONTEXT_KEY, SimulationTimingReport, report_from_context

        timing = self._timing
        ctx = self.ctx
        report = report_from_context(ctx) if ctx is not None else None
        if report is None:
            if ctx is not None and getattr(ctx, "operation_id", None) is not None:
                raise DriverFailed("MHS.ADAPTER.MANIFEST_INVALID",
                                   "physics timing requires matching step binding metadata on server dispatch")
            report = SimulationTimingReport(timing.descriptor(), ticks)
            if ctx is not None:
                ctx.extra = {**(ctx.extra or {}), CONTEXT_KEY: report}
        if not report.matches(timing, ticks):
            raise DriverFailed("MHS.ADAPTER.MANIFEST_INVALID", "receipt timing descriptor differs from backend")
        report.claim()
        return report

    def _timing_fault_now(self, message: str) -> None:
        self._timing_fault = message
        raise DriverFailed("MHS.DEVICE.FAULTED", message)

    def _read_clock(self, timing, *, when: str) -> float:
        from mhs.bridge.simulation_timing import TimingError

        try:
            return timing.sample(self._env_attr)
        except TimingError as exc:
            self._timing_fault_now(f"physics clock {when} failed: {exc}")

    # ---------------------------------------------------------------- actions
    @action(cap="cap.world.step.v1",
            description="Apply the control vector once per tick through VABEnv.step and return the last transition",
            input={
                "ticks": Field("integer", unit="1",
                               description="Control steps to advance; the values are applied at every step"),
                "action": Field("object", description="The control vector, shaped like VABEnv.step's action",
                                properties={
                                    "values": Field("array", items=Field("number"),
                                                    description="Controller action values, one per robot control "
                                                                "dimension; the fake pads or trims to its width"),
                                }),
            })
    def step(self, ticks: int, action: dict) -> dict:
        if self.backend == "sim":
            return self._step_physics(ticks, action)
        return self._step_control(ticks, action)

    def _control_vector(self, action: dict) -> list:
        """The fake's vector: a missing ``values`` is a zero action of ``action_dim``; any numeric list is passed on."""

        values = action.get("values") if isinstance(action, dict) else None
        if values is None:
            return [0.0] * int(self.native.action_dim)
        try:
            return [float(item) for item in values]
        except (TypeError, ValueError) as exc:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be a list of numbers: {exc}") from exc

    def _sim_vector(self, action: dict) -> list:
        """The sim vector: exactly seven finite values in [-1, 1], refused before ``VABEnv.step``."""

        values = action.get("values") if isinstance(action, dict) else None
        if not isinstance(values, (list, tuple)) or len(values) != ACTION_DIM:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be an array of {ACTION_DIM} numbers")
        try:
            vector = [float(item) for item in values]
        except (TypeError, ValueError) as exc:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be a list of numbers: {exc}") from exc
        if any(not math.isfinite(item) or item < -1.0 or item > 1.0 for item in vector):
            raise DriverFailed("MHS.SAFETY.ENVELOPE_VIOLATION", "action.values must lie in [-1, 1]")
        return vector

    def _record_transition(self, observation, reward, done, info) -> None:
        info = dict(info) if info else {}
        self._store_observation(observation)
        self._reward = float(reward)
        self._done = bool(done)
        self._success = bool(info.get("success", False))
        self._language = str(info.get("language", self.native.language_instruction))
        self._completion_rate = float(info.get("completion_rate", 0.0))

    def _commit_control_result(self, observation, reward, done, info) -> dict:
        """Publish one transition only after ``_accept_step`` accepts the native result.

        The caller has already counted the physics ticks of this call.  A refusal here leaves those
        ticks in place and leaves the previous observation and telemetry stored.
        """

        observation_value, telemetry = _accept_step(observation, reward, done, info)
        state_hash = canonical.digest({"observation": observation_value, "tick": self._tick_value(),
                                       "success": telemetry["success"]})
        output = {
            "observation": observation_value,
            "reward": telemetry["reward"],
            "terminated": telemetry["terminated"],
            "truncated": False,
            "tick": self._tick_value(),
            "state_hash": state_hash,
        }
        canonical.digest(output)
        self._observation = observation_value
        self._reward = telemetry["reward"]
        self._done = telemetry["terminated"]
        self._success = telemetry["success"]
        self._language = telemetry["language"]
        self._completion_rate = telemetry["completion_rate"]
        return output

    def _scenario_count(self) -> int:
        """How many YAML initial states ``_apply_init`` accepts (``env.py:189-193``)."""

        task = getattr(self.native, "task", None)
        inits = getattr(task, "inits", None)
        try:
            count = len(inits)
        except TypeError as exc:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "the scenario index cannot be checked before reset") from exc
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "the scenario index cannot be checked before reset")
        return count

    def _remember_reset_fault(self) -> None:
        """Latch a failure after native reset has started, without using exception text.

        ``str(RuntimeError())`` is empty.  The step guard must still see a fault.
        """

        if not self._timing_fault:
            self._timing_fault = RESET_FAULT

    def _reject_invalid_scenario(self, index: int) -> None:
        """Refuse an index ``VABEnv.reset`` would reject only after the base reset (``env.py:200-205``)."""

        count = self._scenario_count()
        if index >= count or index < -count:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               f"init_index={index} out of range for {count} inits",
                               native_code="IndexError")

    def _transition(self, observation, reward, done) -> dict:
        observation = self._observation_value()
        state_hash = canonical.digest({"observation": observation, "tick": self._tick_value(),
                                       "success": self._success_value()})
        return {
            "observation": observation,
            "reward": float(reward),
            "terminated": bool(done),
            "truncated": False,
            "tick": self._tick_value(),
            "state_hash": state_hash,
        }

    def _step_control(self, ticks: int, action: dict) -> dict:
        """One native call per catalogue tick.  This is the fake backend's contract."""

        vector = self._control_vector(action)
        observation = self._observation_value()
        reward = self._reward_value()
        done = bool(getattr(self, "_done", False))
        for _ in range(int(ticks)):
            self.check_cancelled()
            observation, reward, done, info = self.native.step(vector)
            self._tick = self._tick_value() + 1
            self._record_transition(observation, reward, done, info)
        return self._transition(observation, reward, done)

    def _step_physics(self, ticks: int, action: dict) -> dict:
        """One ``VABEnv.step`` per 25 physics ticks.  The receipt ledger records completed ticks and duration."""

        if isinstance(ticks, bool) or not isinstance(ticks, int) or not 0 < ticks <= 10000 or ticks % CONTROL_DECIMATION:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               "ticks must be a positive multiple of 25 physics ticks (2 ms), at most 10000")
        vector = self._sim_vector(action)
        # The latch is checked before the unbound-clock message.  An opening reset that failed validation
        # leaves timing unbound, and the next step is the latched fault, not "physics timing is not bound".
        # An empty string is a latched fault: str(RuntimeError()) is "" and must not read as clear.
        if self._timing_fault is not None:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "timing fault requires an explicit verified reset or reopen")
        if self._timing is None:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET", "physics timing is not bound; reset the endpoint")
        timing = self._timing
        report = self._claim_step_report(ticks)
        reason = "failed"
        observation = self._observation_value()
        reward = self._reward_value()
        done = bool(getattr(self, "_done", False))
        try:
            before = self._read_clock(timing, when="before the step")
            if before != self._timing_last_clock:
                self._timing_fault_now("physics clock changed outside a step or reset")
            for _ in range(ticks // CONTROL_DECIMATION):
                try:
                    self.check_cancelled()
                except Exception as exc:
                    from mhs.signals import Cancelled

                    if isinstance(exc, Cancelled):
                        reason = "cancelled"
                    raise
                before = self._read_clock(timing, when="before a control call")
                if before != self._timing_last_clock:
                    self._timing_fault_now("physics clock changed between control calls")
                try:
                    timing.check_step_resolution(before)
                except Exception as exc:
                    self._timing_fault_now(f"physics clock cannot resolve the control period: {exc}")
                report.begin_call()
                native_error = None
                try:
                    observation, reward, done, info = self.native.step(vector)
                except BaseException as exc:  # noqa: BLE001 - the clock is read before the failure is reported
                    native_error = exc
                    info = {}
                try:
                    after = timing.sample(self._env_attr)
                    completed = timing.ticks_between(before, after)
                except Exception as exc:
                    report.end_call(None, returned=native_error is None)
                    self._timing_fault_now(f"physics clock after step failed: {exc}")
                if completed > CONTROL_DECIMATION or (native_error is None and completed != CONTROL_DECIMATION):
                    report.end_call(None, returned=native_error is None)
                    self._timing_fault_now("native step violated the declared control decimation of 25")
                report.end_call(completed, returned=native_error is None)
                self._timing_last_clock = after
                self._tick = self._tick_value() + completed
                if native_error is not None:
                    self._timing_fault = "native step failed; observation may be stale"
                    raise DriverFailed("MHS.DEVICE.FAULTED",
                                       f"VABEnv.step failed ({type(native_error).__name__})") from native_error
                try:
                    # The same check as setup and reset_world, before another control call.  The clock
                    # progress above stays: a rejected result does not erase verified physics ticks.
                    output = self._commit_control_result(observation, reward, done, info)
                except Exception as exc:
                    self._timing_fault = RESULT_FAULT
                    reason = "invalid_result"
                    raise DriverFailed("MHS.DEVICE.FAULTED", RESULT_FAULT) from exc
            reason = "terminated" if done else "requested_ticks"
            return output
        finally:
            report.close(reason)

    @action(cap="cap.world.reset.v1",
            description="Reset VABEnv to the task's initial state selected by the seed (the init index)",
            input={
                "seed": Field("integer", unit="1",
                              description="Index of the initial state, as reset(init_index=seed) reads it"),
            })
    def reset_world(self, seed: int) -> dict:
        index = int(seed)
        if self.backend == "sim":
            # env.py:201 calls the base reset before env.py:205 checks the index.  Reject first.
            self._reject_invalid_scenario(index)
        reset_started = False
        try:
            if self.backend == "sim":
                reset_started = True
                # Set before the native call so every later failure is latched even when its text is empty.
                self._remember_reset_fault()
            observation = self.native.reset(init_index=index)
            if self.backend == "sim":
                # The same check as setup and step, before any publish and before the latch is cleared.
                try:
                    candidate = _accept_observation(observation)
                    language = _accept_text(getattr(self.native, "language_instruction", None),
                                            "language_instruction")
                    response = {"observation": candidate, "seed": index}
                    canonical.digest(response)
                except NativeContractError as exc:
                    raise DriverFailed("MHS.DEVICE.FAULTED", RESET_FAULT) from exc
                self._verify_reset_clock()
                self._observation = candidate
                self._tick = 0
                self._episode = self._episode_value() + 1
                self._init_index = index
                self._reward = 0.0
                self._success = False
                self._completion_rate = 0.0
                self._done = False
                self._language = language
                self._timing_fault = None
                self._startup_fault = None
                return response
            self._store_observation(observation)
            self._tick = 0
            self._episode = self._episode_value() + 1
            self._init_index = index
            self._reward = 0.0
            self._success = False
            self._completion_rate = 0.0
            self._done = False
            self._language = str(self.native.language_instruction)
        except IndexError as exc:
            if reset_started:
                self._remember_reset_fault()
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET", str(exc), native_code="IndexError") from exc
        except DriverFailed:
            if reset_started:
                self._remember_reset_fault()
            raise
        except Exception as exc:
            from mhs.signals import Busy, Cancelled, OutcomeUnknown

            if isinstance(exc, (Cancelled, Busy, OutcomeUnknown)):
                if reset_started:
                    self._remember_reset_fault()
                raise
            if not reset_started:
                raise
            self._remember_reset_fault()
            raise DriverFailed("MHS.DEVICE.FAULTED",
                               f"VABEnv.reset failed ({type(exc).__name__})") from exc
        return {"observation": self._observation_value(), "seed": index}
