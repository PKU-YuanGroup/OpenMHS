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
The action is the seven-value OSC_POSE vector, bounded by the operator's site limits (the example supplies -1..1),
and the execution bound is 80490 ms.  A reset calls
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
limit ``operator_required``: the operator's site limits set the bound and the SDK enforces it before the call.
``site-limits.example.json`` supplies -1..1 for the conformance run.  The sim binding still fixes the array at seven
finite values and refuses a wrong length before ``VABEnv.step``.  The fake binding does not publish that length or
envelope.

Every value the sim backend reads from ``VABEnv`` passes ``accept_native`` before anything is stored or published:
the exact types, shapes, dtypes, names and value sets of the native result contract below, each cited from the
pinned source.  facts.md states what that contract checks and what it does not.

On the real simulator the first ``VABEnv.step`` of a fresh endpoint runs the task's OSC_POSE controller for the
first time.  robosuite 1.4.0, the clone's pinned dependency (``requirements.txt:1``), decorates its controller and
transform helpers with ``numba.jit(nopython=True, cache=True)`` (``robosuite/utils/numba.py:9-11``, enabled at
``robosuite/macros.py:20``; ``robosuite/utils/control_utils.py:7,43,85`` and
``robosuite/utils/transform_utils.py:316,461``), so that first step compiles the remaining kernels; later steps
reuse them.  The orchestrator measured the first step at 5.2 s and later steps at 1.4-1.7 s (2026-11-28,
linux/arm64, loaded machine; reset 1.4-1.6 s), so the class's 5000 ms bound ended the first step as ``unknown``
with ``MHS.OUTCOME.TIMEOUT`` before it finished.  The strict end-to-end run through the public launcher on
2026-12-01 (linux/arm64, a machine shared with other runs) measured 8049 ms as its longest step: the first step of a
fresh endpoint (the first steps of its five endpoints took 5467-8049 ms, later steps 162-2925 ms).  The sim binding
therefore declares ``max_duration_ms=80490``: ten times the larger of that longest step and the class's 5000 ms
bound.  It stays non-long-running, as in ``robots/google-research__ravens``: a slow step then returns its final
receipt instead of a non-terminal ``running`` receipt that the conformance client does not poll.  Those
measurements are the orchestrator's, not an upstream duration guarantee.  The fake binding keeps the catalogue
class's 5000 ms bound.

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
#: robosuite 1.4.0 computes it as ``action_limits[0].shape[0]`` (robots/robot.py:294), a Python ``int``: the six
#: OSC_POSE inputs and the gripper's one (robots/single_arm.py:350-353).
ACTION_DIM = 7
#: Latch texts.  They do not include the rejected value or ``str(exception)`` (``str(RuntimeError())`` is empty).
RESET_FAULT = "native reset failed"
RESULT_FAULT = "invalid native result; observation may be stale"

# ----------------------------------------------------------------------------------------------------------------
# The native result contract of the sim backend (facts.md, "Native result contract").  ``accept_native`` checks
# every value the driver reads from ``VABEnv`` against these constants before anything is stored or published.
# Each one cites the pinned clone; where the clone forwards a robosuite value unchanged it cites robosuite 1.4.0,
# the dependency ``requirements.txt:1`` pins and the clone does not vendor (those are not clone citations).
#: ``_filter_obs`` copies each of the task's ``cameras`` (env.py:257-260).  The served YAML names these two
#: (TASK_YAML:5) and sets ``camera_depth: false`` (TASK_YAML:8), so no ``<camera>_depth`` entry is added
#: (env.py:261-264).
CAMERAS = ("agentview", "robot0_eye_in_hand")
#: ``uint8[H,W,3]`` (README.md:55) at the YAML's ``camera_height`` and ``camera_width`` 128 (TASK_YAML:6-7); the
#: upstream smoke test asserts that shape (tests/test_smoke.py:36-40).  robosuite 1.4.0 renders into a uint8
#: buffer (utils/binding_utils.py:168) and returns it flipped (environments/robot_env.py:415).
FRAME_DTYPE = "uint8"
FRAME_SHAPE = (128, 128, 3)
#: ``_filter_obs`` casts every proprio entry with ``np.asarray(..., dtype=np.float32)`` (env.py:274) under these
#: five names (env.py:266-272); ``_setup_observables`` enables all five (env.py:172-182).  Lengths: README.md:57-61.
PROPRIO_DTYPE = "float32"
PROPRIO_SHAPES = {"joint_pos": (7,), "joint_vel": (7,), "eef_pos": (3,), "eef_quat": (4,), "gripper_qpos": (2,)}
#: ``VABEnv.reward`` returns the float literal 1.0 or 0.0 (env.py:252-253); robosuite 1.4.0 returns it unchanged
#: (environments/base.py:426, :431, :404) and so does ``step`` (env.py:215, :228).
REWARDS = (0.0, 1.0)
#: robosuite 1.4.0's info is empty (environments/base.py:431); ``step`` copies it into a dict and sets exactly
#: these three keys (env.py:217-227).
INFO_KEYS = ("success", "language", "completion_rate")
#: Physics tick of the pinned robosuite 1.4.0 dependency (macros.py:11 ``SIMULATION_TIMESTEP = 0.002``), written
#: into the model option (models/world.py:13) and stored as ``model_timestep`` (environments/base.py:178).
PHYSICS_TIMESTEP_MS = 2.0
#: Native control calls per physics-tick request.  ``control_freq`` 20 (env.py:56, :103) is a 50 ms period, and
#: ``int(control_timestep / model_timestep)`` is 25 (environments/base.py:388-393).
CONTROL_DECIMATION = 25
#: Execution budget of the sim ``cap.world.step.v1`` binding only: ten times the larger of the longest step an
#: end-to-end run measured and the catalogue class's 5000 ms bound.  The first step of a fresh endpoint compiles
#: robosuite 1.4.0's numba-jitted OSC and transform helpers (``requirements.txt:1``): the orchestrator measured it at
#: 5.2 s on 2026-11-28 (linux/arm64, loaded machine), past the class's 5000 ms bound, and the strict end-to-end run
#: through the public launcher on 2026-12-01 measured 8049 ms as its longest step, so 10 x 8049 = 80490 ms.  The
#: step is not marked ``long_running``: a slow step must return its final receipt, not the non-terminal ``running``
#: receipt that the conformance client does not poll.  The fake binding keeps the catalogue 5000 ms bound.  This is a
#: declared execution bound, not an upstream duration guarantee.
STEP_MAX_DURATION_MS = 80490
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
    """A native value is outside the contract above.  The message names the field, never the value."""


def _ndarray(value, dtype: str, shape: tuple, what: str) -> list:
    """Exactly a ``numpy.ndarray`` (no subclass) of ``dtype`` in native byte order and of ``shape``, finite when it
    holds floats, converted with its own ``tolist``.

    numpy is imported here only: ``VABEnv`` imports it (env.py:14), and the fake backend never reaches this check.
    """

    import numpy

    if type(value) is not numpy.ndarray or value.dtype != numpy.dtype(dtype) or value.shape != shape:
        raise NativeContractError(f"{what} must be a {dtype} array of shape {shape}")
    if value.dtype.kind == "f" and not bool(numpy.isfinite(value).all()):
        raise NativeContractError(f"{what} must be finite")
    return value.tolist()


def _exact_dict(value, keys, what: str) -> dict:
    """Exactly a ``dict`` (no subclass) whose keys are exactly the strings ``keys``."""

    if type(value) is not dict or any(type(key) is not str for key in value) or set(value) != set(keys):
        raise NativeContractError(f"{what} must be a dict with exactly the keys {', '.join(sorted(keys))}")
    return value


def _observation(value) -> dict:
    """The filtered observation ``reset`` (env.py:212) and ``step`` (env.py:228) return (env.py:255-275)."""

    observation = _exact_dict(value, ("images", "proprio"), "observation")
    images = _exact_dict(observation["images"], CAMERAS, "observation images")
    proprio = _exact_dict(observation["proprio"], PROPRIO_SHAPES, "observation proprio")
    return {
        "images": {name: _ndarray(images[name], FRAME_DTYPE, FRAME_SHAPE, f"image {name}") for name in CAMERAS},
        "proprio": {name: _ndarray(proprio[name], PROPRIO_DTYPE, shape, f"proprio {name}")
                    for name, shape in PROPRIO_SHAPES.items()},
    }


def _flag(value, what: str) -> bool:
    """Exactly a Python ``bool``: ``bool(...)`` at env.py:216 for success, robosuite 1.4.0's
    ``(timestep >= horizon) and not ignore_done`` (environments/base.py:429) for done."""

    if type(value) is not bool:
        raise NativeContractError(f"{what} must be a bool")
    return value


def _text(value, what: str) -> str:
    """Exactly a ``str`` (schema.py:35 ``language: str``) that canonical JSON encodes: no lone surrogate."""

    if type(value) is not str:
        raise NativeContractError(f"{what} must be a str")
    try:
        canonical.jcs(value)
    except canonical.CanonicalJSONError as exc:
        raise NativeContractError(f"{what} cannot be encoded as canonical JSON") from exc
    return value


def accept_native(call: str, value, *, language: str | None = None) -> dict:
    """The one validation function of the sim backend: every value read from ``VABEnv`` passes it first.

    ``call="reset"``: ``value`` is ``(observation, language_instruction, action_dim)``, read right after
    ``VABEnv.reset`` at the opening reset and at ``reset_world``.  The observation is ``_filter_obs``'s; the
    language is ``task.language`` (env.py:277-279); the width is ``robots[0].action_dim`` (env.py:281-283), and it
    must equal the seven-value binding.

    ``call="step"``: ``value`` is what one ``VABEnv.step`` returned: exactly a 4-tuple (env.py:228, README.md:46)
    of the observation, a reward in ``REWARDS``, a bool ``done`` and an info dict with exactly ``INFO_KEYS``.
    ``info['success']`` is a bool (env.py:216-218), ``info['language']`` equals the ``language`` accepted at the
    last reset (env.py:219 and env.py:279 both return ``task.language``) and ``info['completion_rate']`` is a float
    in 0..1 (env.py:220-227, README.md:72).

    The result holds JSON values only (arrays through their own ``tolist``).  Anything else raises
    ``NativeContractError`` and nothing is converted further.
    """

    if call == "reset":
        observation, language_value, action_dim = value
        if type(action_dim) is not int or action_dim != ACTION_DIM:
            raise NativeContractError(f"action_dim must be the int {ACTION_DIM}")
        return {"observation": _observation(observation), "language": _text(language_value, "language_instruction"),
                "action_dim": action_dim}
    if call == "step":
        if type(value) is not tuple or len(value) != 4:
            raise NativeContractError("VABEnv.step must return a 4-tuple")
        observation, reward, done, info = value
        info = _exact_dict(info, INFO_KEYS, "info")
        if type(reward) is not float or reward not in REWARDS:
            raise NativeContractError("reward must be the float 0.0 or 1.0")
        completion = info["completion_rate"]
        if type(completion) is not float or not 0.0 <= completion <= 1.0:
            raise NativeContractError("completion_rate must be a float in 0..1")
        if type(info["language"]) is not str or info["language"] != language:
            raise NativeContractError("info language must be the task language accepted at reset")
        return {"observation": _observation(observation), "reward": 1.0 if reward == 1.0 else 0.0,
                "terminated": _flag(done, "done"), "success": _flag(info["success"], "info success"),
                "completion_rate": completion}
    raise ValueError(f"unknown native call {call!r}")


def _publishable(*documents) -> None:
    """Each document as the SDK publishes it: ``jsonable`` with its nesting bound, then canonical JSON.

    The world read (``Driver.read``) and every receipt output go through ``mhs.bridge.jsonable``; the server hashes
    the state as canonical JSON.  A candidate that fails either here is refused before it is stored.
    """

    from mhs.bridge import MappingError, jsonable

    try:
        for document in documents:
            canonical.jcs(jsonable(document))
    except (MappingError, canonical.CanonicalJSONError) as exc:
        raise NativeContractError("the result cannot be published") from exc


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
    """Publish physics-tick accounting, the seven-value action with its operator_required limit and the 80490 ms step
    budget on a sim model copy.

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
                "The sim action is seven values. The pinned clone does not state their bounds: "
                "env.py:282-283 only returns robots[0].action_dim, and env.py:74-75 only selects the controller "
                "through suite.load_controller_config. Robosuite 1.4.0 (requirements.txt:1) is not vendored here. "
                "Its OSC_POSE configuration sets input_max 1 and input_min -1 (controllers/config/osc_pose.json:3-4), "
                "and SingleArm.action_limits (robots/single_arm.py:339) uses gripper bounds -1 and 1 at "
                "single_arm.py:350 concatenated with the controller limits. Those paths are outside the pinned tree "
                "and are not source citations. DRV-021 marks the sim action.values limit operator_required, so the "
                "operator's site limits set the envelope; site-limits.example.json supplies -1..1. The sim binding "
                "still fixes the array at seven finite values.",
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
        #: The sim width, accepted by ``accept_native`` at the last valid reset; the read publishes this value.
        self._action_dim = None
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

        The opening ``VABEnv.reset``, the check of its result by ``accept_native`` and the physics clock check all
        run under one fault handler, and the episode is committed only after all of them pass.  A failure does not
        raise out of ``open``: the endpoint comes up faulted, reads answer ``MHS.DEVICE.FAULTED``, stepping is
        refused, and a valid ``reset_world`` recovers it.
        """

        if self.backend != "sim":
            return
        try:
            observation = self.native.reset()
            accepted = accept_native("reset", (observation, self.native.language_instruction,
                                               self.native.action_dim))
            timing = self._reset_clock()
            self._commit_reset(accepted, timing, index=self._init_index_value(), episode=self._episode_value())
        except Exception:  # noqa: BLE001 - every opening failure serves a faulted endpoint, never a raised open
            self._startup_fault = RESET_FAULT
            self._remember_reset_fault()

    def teardown(self) -> None:
        """Release the environment this driver opened; nothing is disconnected on an e-stop worker."""

        close = getattr(self.native, "close", None)
        if callable(close):
            close()

    # ------------------------------------------------------------------ state
    def _store_observation(self, observation) -> None:
        """The fake's observation (``fake.py`` returns plain lists); the sim path stores only accepted values."""

        value = copy.deepcopy(observation)
        self._observation = value if isinstance(value, dict) else {"value": value}

    def _world_state(self, **changes) -> dict:
        """The ``world`` resource as the reads below publish it, with ``changes`` applied: a candidate to check."""

        state = {"observation": self._observation_value(), "reward": self._reward_value(),
                 "success": self._success_value(), "completion_rate": self._completion_value(),
                 "language": self._language_value(), "tick": self._tick_value(), "episode": self._episode_value(),
                 "init_index": self._init_index_value(), "action_dim": self._action_dim}
        state.update(changes)
        return {key: value for key, value in state.items() if value is not None}

    def _commit_reset(self, accepted: dict, timing, *, index: int, episode: int, response: bool = False):
        """Store an accepted reset after the SDK's own serialisation of the new state (and response) passes.

        Nothing is stored before this point, so a refusal leaves the previous episode, its verified ticks and the
        latch as they were.  Clearing the latch is the last step.
        """

        output = {"observation": accepted["observation"], "seed": index} if response else None
        state = self._world_state(observation=accepted["observation"], reward=0.0, success=False,
                                  completion_rate=0.0, language=accepted["language"], tick=0, episode=episode,
                                  init_index=index, action_dim=accepted["action_dim"])
        _publishable(state, *([output] if output is not None else []))
        self._observation = accepted["observation"]
        self._language = accepted["language"]
        self._action_dim = accepted["action_dim"]
        self._tick = 0
        self._episode = episode
        self._init_index = index
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        self._timing = timing
        self._timing_last_clock = 0.0
        self._timing_fault = None
        self._startup_fault = None
        return output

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
        if self.backend == "sim":
            # The width accept_native accepted at the last valid reset, never the live attribute.
            return self._action_dim
        return int(self.native.action_dim)

    # ---------------------------------------------------------------- timing
    def _env_attr(self, name: str):
        """First path component of the physics-tick attributes (``sim.model.opt.timestep``, ``sim.data.time``)."""

        return getattr(self.native, name)

    def _reset_clock(self):
        """The physics timing after a native reset, checked and not stored.

        ``PhysicsTiming.resolve`` reads the live timestep, which must be the declared 2 ms (robosuite 1.4.0
        ``macros.py:11``) with the declared decimation of 25, and the clock must read zero: reset does not integrate
        (``environments/base.py:247-258``).  The caller commits the timing only with an accepted result.
        """

        from mhs.bridge.simulation_timing import PhysicsTiming, TimingError

        try:
            timing = self._timing if self._timing is not None else PhysicsTiming.resolve(SIM_TIMING, self._env_attr)
            clock = timing.sample(self._env_attr)
        except TimingError as exc:
            raise DriverFailed("MHS.DEVICE.FAULTED", f"physics clock after reset failed: {exc}") from exc
        if timing.timestep_ms != PHYSICS_TIMESTEP_MS or timing.decimation != CONTROL_DECIMATION:
            raise DriverFailed("MHS.DEVICE.FAULTED", "the physics timestep is not the declared 2 ms")
        if clock != 0.0:
            raise DriverFailed("MHS.DEVICE.FAULTED", "reset did not return the physics clock to zero")
        return timing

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
        """The sim vector: exactly seven finite numbers, refused before ``VABEnv.step``.

        The numeric bound is not checked here.  ``action.values`` is ``operator_required`` (DRV-021), so the
        operator's site limits set it and the SDK refuses a value outside them before this method runs; without an
        overlay the SDK answers ``MHS.SAFETY.LIMITS_UNSET``.  robosuite 1.4.0 clips each input to the controller's
        range (controllers/base_controller.py:120) and the gripper's (models/grippers/panda_gripper.py:55).
        """

        values = action.get("values") if isinstance(action, dict) else None
        if not isinstance(values, (list, tuple)) or len(values) != ACTION_DIM:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be an array of {ACTION_DIM} numbers")
        if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in values):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action.values must be numbers")
        try:
            vector = [float(item) for item in values]
        except OverflowError as exc:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action.values must be finite numbers") from exc
        if not all(math.isfinite(item) for item in vector):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action.values must be finite numbers")
        return vector

    def _record_transition(self, observation, reward, done, info) -> None:
        info = dict(info) if info else {}
        self._store_observation(observation)
        self._reward = float(reward)
        self._done = bool(done)
        self._success = bool(info.get("success", False))
        self._language = str(info.get("language", self.native.language_instruction))
        self._completion_rate = float(info.get("completion_rate", 0.0))

    def _commit_control_result(self, result) -> dict:
        """Publish one transition only after ``accept_native`` accepts the native result and the SDK's own
        serialisation of the new state and output passes.

        The caller has already counted the physics ticks of this call.  A refusal here leaves those
        ticks in place and leaves the previous observation and telemetry stored.
        """

        accepted = accept_native("step", result, language=self._language_value())
        state_hash = canonical.digest({"observation": accepted["observation"], "tick": self._tick_value(),
                                       "success": accepted["success"]})
        output = {
            "observation": accepted["observation"],
            "reward": accepted["reward"],
            "terminated": accepted["terminated"],
            "truncated": False,
            "tick": self._tick_value(),
            "state_hash": state_hash,
        }
        _publishable(self._world_state(observation=accepted["observation"], reward=accepted["reward"],
                                       success=accepted["success"], completion_rate=accepted["completion_rate"]),
                     output)
        self._observation = accepted["observation"]
        self._reward = accepted["reward"]
        self._done = accepted["terminated"]
        self._success = accepted["success"]
        self._completion_rate = accepted["completion_rate"]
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
                native_error = result = None
                try:
                    result = self.native.step(vector)
                except BaseException as exc:  # noqa: BLE001 - the clock is read before the failure is reported
                    native_error = exc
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
                    # accept_native, as at the opening reset and reset_world, before another control call.  The
                    # clock progress above stays: a rejected result does not erase verified physics ticks.
                    output = self._commit_control_result(result)
                except Exception as exc:
                    self._timing_fault = RESULT_FAULT
                    reason = "invalid_result"
                    raise DriverFailed("MHS.DEVICE.FAULTED", RESULT_FAULT) from exc
            reason = "terminated" if output["terminated"] else "requested_ticks"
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
            return self._reset_sim(index)
        try:
            observation = self.native.reset(init_index=index)
        except IndexError as exc:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET", str(exc), native_code="IndexError") from exc
        self._store_observation(observation)
        self._tick = 0
        self._episode = self._episode_value() + 1
        self._init_index = index
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        self._language = str(self.native.language_instruction)
        return {"observation": self._observation_value(), "seed": index}

    def _reset_sim(self, index: int) -> dict:
        """``VABEnv.reset(init_index=index)``, accepted by ``accept_native`` and committed only when all checks pass."""

        # env.py:201 calls the base reset before env.py:205 checks the index.  Reject first.
        self._reject_invalid_scenario(index)
        # Latched before the native call, so every later failure leaves stepping refused even when its text is
        # empty; _commit_reset clears it as its last step.
        self._remember_reset_fault()
        try:
            observation = self.native.reset(init_index=index)
            accepted = accept_native("reset", (observation, self.native.language_instruction,
                                               self.native.action_dim))
            timing = self._reset_clock()
            return self._commit_reset(accepted, timing, index=index, episode=self._episode_value() + 1,
                                      response=True)
        except NativeContractError as exc:
            raise DriverFailed("MHS.DEVICE.FAULTED", RESET_FAULT) from exc
        except IndexError as exc:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET", str(exc), native_code="IndexError") from exc
        except DriverFailed:
            raise
        except Exception as exc:
            from mhs.signals import Busy, Cancelled, OutcomeUnknown

            if isinstance(exc, (Cancelled, Busy, OutcomeUnknown)):
                raise
            raise DriverFailed("MHS.DEVICE.FAULTED", f"VABEnv.reset failed ({type(exc).__name__})") from exc
