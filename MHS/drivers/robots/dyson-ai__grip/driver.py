"""OpenMHS driver for gh.dyson-ai/grip: the PickAndPlaceEnvironment pybullet simulation.

DEVIATION FROM THE CARD: the card proposes the ROS family and ``RosDriver``
(``reason_code: family:ros``), but its own AST-confirmed entry class is
``grip.environments.pick_and_place_env:PickAndPlaceEnvironment``, a Python
pybullet environment, not a ROS topic/service/action endpoint.  The clone does
contain ROS 2 nodes (``grip/ros``, README.md:48-75), yet the environment's
control interface is ``reset()`` and ``step(action)`` (template_env.py:148-185),
which no rosbridge endpoint in the clone exposes.  A ``RosDriver`` would have
to invent an endpoint.  This package is therefore a direct ``Driver`` over the
entry class, with the package fake.  ``cap.world.step.v1`` takes ``ticks`` and
the upstream action object (``joint_position_cmd`` and ``gripper_cmd``);
``cap.world.reset.v1`` calls ``PickAndPlaceEnvironment.reset()``.  The upstream
has no ``action_space``/``observation_space`` (base_env.py:8-92), so a
``GymnasiumDriver`` cannot derive a contract either.

The device is simulated (R0): there is no hardware backend and no hardware
e-stop path.  ``action.joint_position_cmd`` and ``action.gripper_cmd`` are
``operator_required`` because the pinned clone states no numeric range for
either command (template_env.py:167-168 and :208-209, bullet_robot.py:896-906,
panda_gripper.py:60-65).  ``site-limits.example.json`` is example operator
data, not a device bound.  The gate cannot import pybullet, NumPy or the
clone, so the checked ``fake`` backend is this package's pure-Python
stand-in (fake.py); it was never compared with the upstream simulator.  This
package is model-authored and unreviewed.

The real observation carries the upstream camera arrays: at the 512x512
defaults (camera.py:18-19), ``template_env.py:179`` calls ``obs()`` and
``template_env.py:190-204`` returns 1,310,720 rgb/depth/seg values per native
step.  The bridge form carries each large camera array compactly and
losslessly as a base64 envelope with its dtype, shape and raw bytes.  The
5000 ms class bound of ``cap.world.step.v1`` remains unchanged
(MHS/spec/capabilities.json:422).  The
pixel values are unchanged; only the JSON representation differs.  The fake
omits cameras and stays a pure-Python stand-in.

Every fact cites the pinned clone at
eee9f38f86ac636ba4b4ddd1e6b9cfb783f0e203.
"""

from collections.abc import Mapping
import array
import base64
import copy
import math
import numbers
import sys
from types import MappingProxyType

from mhs import canonical
from mhs.driver import Driver, DriverFailed, Fact, Field, Limit, action, read, reset

from .adapter import EnvironmentAdapter
from .sim import configuration

ENV = "grip/environments/pick_and_place_env.py"
TEMPLATE = "grip/environments/template_env.py"
BASE = "grip/environments/base_env.py"
PANDA = "grip/robot/panda_robot.py"
PANDA_GRIPPER = "grip/robot/panda_gripper.py"
CAMERA = "grip/sensors/camera.py"
README = "README.md"
SETUP = "setup.py"
PYPROJECT = "pyproject.toml"

#: The Franka Panda arm has seven actuated joints (panda_robot.py:57-59).
JOINT_COUNT = 7
#: The clone states no numeric command range. step passes joint_position_cmd to
#: set_angles (template_env.py:167-168), which writes targetPositions with no
#: clip (bullet_robot.py:896-906). Runtime joint limits come from the external
#: pybullet_data URDF (panda_robot.py:13-15, bullet_robot.py:312-323). sample
#: draws np.random.randn(7) (template_env.py:208).
_JOINT_LIMIT = Limit.operator_required(
    "The pinned clone states no numeric range for joint_position_cmd. "
    "step passes it to set_angles (grip/environments/template_env.py:167-168), "
    "which writes targetPositions with no clip (grip/robot/bullet_robot.py:896-906). "
    "Joint limits are read at runtime from the pybullet_data URDF "
    "(grip/robot/panda_robot.py:13-15; grip/robot/bullet_robot.py:312-323), "
    "and sample draws np.random.randn(7) (grip/environments/template_env.py:208).")
#: A numeric gripper_cmd is a delta finger distance. step passes it to
#: apply_gripper_delta_action (template_env.py:174), which clips each finger
#: position to its runtime URDF limit (panda_gripper.py:60-65), not the delta.
#: sample draws np.random.randn() (template_env.py:209).
_GRIPPER_LIMIT = Limit.operator_required(
    "The pinned clone states no numeric range for numeric gripper_cmd. "
    "step passes it to apply_gripper_delta_action (grip/environments/template_env.py:174), "
    "which adds the delta and clips each finger to its runtime URDF limit "
    "(grip/robot/panda_gripper.py:60-65), not the delta. "
    "sample draws np.random.randn() (grip/environments/template_env.py:209).")
#: ``TemplateEnvironment.__init__`` default seed (template_env.py:34).
DEFAULT_SEED = 77
#: One environment tick runs ``sim_steps`` (10) world steps of ``time_step``
#: (1/240 s); both are constructor defaults (template_env.py:42-43), so the
#: deployed value is configurable and the fake repeats the defaults.
TIMESTEP_MS = 1000.0 * 10.0 / 240.0
#: The real simulator's physics step: ``time_step`` defaults to 1/240 s
#: (template_env.py:42) and is installed with p.setTimeStep because the world
#: is constructed with real_time_sim False (template_env.py:59-61;
#: world.py:222-225).  One environment call runs ``sim_steps`` of them
#: (template_env.py:43, :176-177), so ``timestep_ms`` names the physics step
#: and the sim gaps state the control period (FID-015).
PHYSICS_TIMESTEP_MS = 1000.0 / 240.0
#: Camera fields of an upstream sensor observation (template_env.py:197-202).
CAMERA_FIELDS = frozenset({"rgb", "depth", "seg"})
#: Camera arrays at or above this many elements use the lossless envelope.
ARRAY_ENCODING_THRESHOLD = 1024


def _plain_scalar(value):
    """One Python scalar from a native reward or terminal flag (array-like or scalar)."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    while isinstance(value, (list, tuple)) and len(value) == 1:
        value = value[0]
    if isinstance(value, (list, tuple, Mapping)):
        raise ValueError("native reward/flag must be scalar")
    return value


def _array_envelope(value):
    """Lossless JSON envelope for one large camera array (the values are unchanged).

    The upstream camera defaults to 512x512 (camera.py:18-19) and returns rgb,
    depth and seg arrays (camera.py:153-218); ``TemplateEnvironment.obs`` adds
    them under each sensor (template_env.py:190-204).  Instead of a nested JSON
    number list, the bridge form carries the dtype, shape and raw
    bytes and a reader reconstructs exactly the same values.
    """
    if not isinstance(value, (list, tuple)):
        size = getattr(value, "size", None)
        if not isinstance(size, int) or size < ARRAY_ENCODING_THRESHOLD:
            return None
        dtype = getattr(value, "dtype", None)
        shape = getattr(value, "shape", None)
        tobytes = getattr(value, "tobytes", None)
        kind = getattr(dtype, "kind", None)
        if dtype is None or shape is None or not callable(tobytes) or (
                isinstance(kind, str) and kind not in "buifc"):
            return None
        return {"encoding": "base64",
                "dtype": str(getattr(dtype, "str", dtype)),
                "shape": list(shape),
                "data": base64.b64encode(tobytes()).decode("ascii")}
    if len(value) < ARRAY_ENCODING_THRESHOLD:
        return None
    try:
        first = value[0]
    except (IndexError, TypeError):
        return None
    if isinstance(first, bool) or not isinstance(first, numbers.Real):
        return None
    # PyBullet without its NumPy extension returns a flat tuple (camera.py:195-199).
    byte_order = "<" if sys.byteorder == "little" else ">"
    try:
        if isinstance(first, numbers.Integral):
            code, dtype = "q", f"{byte_order}i8"
        else:
            code, dtype = "d", f"{byte_order}f8"
        raw = array.array(code, value).tobytes()
    except (OverflowError, TypeError, ValueError):
        return None
    return {"encoding": "base64", "dtype": dtype, "shape": [len(value)],
            "data": base64.b64encode(raw).decode("ascii")}


def _plain(value, *, field=None):
    """JSON-safe observation data; the upstream entity states embed a non-JSON ``entity`` pointer.

    Large camera arrays use :func:`_array_envelope`; every other array keeps
    the existing JSON number-list projection.
    """
    if field in CAMERA_FIELDS:
        envelope = _array_envelope(value)
        if envelope is not None:
            return envelope
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, Mapping):
        return {str(key): _plain(item, field=str(key)) for key, item in value.items() if key != "entity"}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, (str, bool, int, float)) or value is None:
        return value
    raise DriverFailed("MHS.ADAPTER.SHIM_FAILED",
                       f"observation contains {type(value).__name__}, which is not JSON data")


def _native_action(action):
    """The upstream ``step`` action dict from the capability input (template_env.py:164-174)."""
    if action is None:
        return {}
    if not isinstance(action, Mapping):
        raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action must be an object")
    native = {}
    joint = action.get("joint_position_cmd")
    if joint is not None:
        if hasattr(joint, "tolist"):
            joint = joint.tolist()
        if not isinstance(joint, (list, tuple)) or len(joint) != JOINT_COUNT:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.joint_position_cmd must have {JOINT_COUNT} values")
        values = []
        for value in joint:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                                   "action.joint_position_cmd values must be numbers")
            values.append(float(value))
        native["joint_position_cmd"] = values
    gripper = action.get("gripper_cmd")
    if gripper is not None:
        if isinstance(gripper, bool) or not isinstance(gripper, (int, float)) or not math.isfinite(gripper):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               "action.gripper_cmd must be a number (the upstream string modes are not exposed)")
        native["gripper_cmd"] = float(gripper)
    return native


class GripPickAndPlace(Driver):
    device_id = "grip-pick-and-place"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    #: This driver publishes a different fidelity contract per backend (the class contract is the fake; the sim
    #: contract is in ``fidelity_by_backend``). The gate therefore needs an instance to read the selected
    #: backend's contract; building one does not open the backend or import pybullet.
    _needs_instance = True
    native = "grip.environments.pick_and_place_env:PickAndPlaceEnvironment"
    backends = {"fake": ".fake:FakePickAndPlaceEnvironment", "sim": ".sim:open_sim"}
    display_name = "Grip PickAndPlaceEnvironment (pybullet)"
    vendor, model = "Dyson AI", "grip PickAndPlaceEnvironment"
    tags = ["pybullet", "manipulation", "pick-and-place", "franka", "simulation", "reinforcement-learning"]
    facts = [
        Fact("Grip is a Bullet3-powered prototyping toolbox for manipulation environments, robot arms, "
             "grippers and RGBD cameras, with ROS2 integration", source="vendor_doc", ref=f"{README}:5"),
        Fact("The Env abstract base declares step(action), reset() and render(mode)", source="upstream_code",
             ref=f"{BASE}:8-77"),
        Fact("TemplateEnvironment is defined as an Env subclass", source="upstream_code", ref=f"{TEMPLATE}:32"),
        Fact("PickAndPlaceEnvironment is defined as a TemplateEnvironment subclass", source="upstream_code",
             ref=f"{ENV}:21"),
        Fact("The constructor reads seed (default 77) and seeds Python's random and NumPy's generator with it",
             source="upstream_code", ref=f"{TEMPLATE}:34-37"),
        Fact("The constructor defaults time_step to 1/240 s and sim_steps to 10", source="upstream_code",
             ref=f"{TEMPLATE}:42-43"),
        Fact("The constructor creates a BulletWorld with the configured render mode, real_time_sim False and the "
             "time step", source="upstream_code", ref=f"{TEMPLATE}:59-61"),
        Fact("The environment spawns a BulletPandaArmGripper with the configured gripper type and maximum force",
             source="upstream_code", ref=f"{TEMPLATE}:99-105"),
        Fact("init registers the plane, robot and table, the shoulder camera for the selected modes and the wrist "
             "camera for the wrist/all modes", source="upstream_code", ref=f"{TEMPLATE}:123-131"),
        Fact("reset restores the world state, resets the panda and returns obs()", source="upstream_code",
             ref=f"{TEMPLATE}:148-155"),
        Fact("step applies joint_position_cmd with set_angles and gripper_cmd with control_fingers or "
             "apply_gripper_delta_action, advances sim_steps world steps and returns (obs, reward, done, info)",
             source="upstream_code", ref=f"{TEMPLATE}:160-185"),
        Fact("obs returns each entity's state and, unless camera_mode is none, each camera's rgb, depth, seg and "
             "pose", source="upstream_code", ref=f"{TEMPLATE}:190-204"),
        Fact("The RGBD camera defaults to a 512x512 image", source="upstream_code", ref=f"{CAMERA}:18-19"),
        Fact("RGBDCamera.obs returns rgb, depth and seg arrays from getCameraImage with the hardware-OpenGL "
             "renderer", source="upstream_code", ref=f"{CAMERA}:153-218"),
        Fact("step calls obs after every sim_steps physics steps, so each native step returns the camera arrays",
             source="upstream_code", ref=f"{TEMPLATE}:176-179"),
        Fact("sample returns seven joint-position values and one gripper value drawn with np.random.randn",
             source="upstream_code", ref=f"{TEMPLATE}:206-210"),
        Fact("PickAndPlaceEnvironment adds a fixed tray and a free duck object loaded from pybullet_data URDFs",
             source="upstream_code", ref=f"{ENV}:38-72"),
        Fact("The panda arm controls panda_joint1 through panda_joint7 and defaults gripper_max_force to 12",
             source="upstream_code", ref=f"{PANDA}:57-61"),
        Fact("PandaGripper.apply_gripper_delta_action takes a delta finger-distance action, adds it to the finger "
             "positions and clips each finger to its lower and upper joint limit", source="upstream_code",
             ref=f"{PANDA_GRIPPER}:54-65"),
        Fact("The documented pure-python example runs the pick-and-place environment with "
             "python3 -m grip_examples.environments.ex01_pick_and_place", source="vendor_doc",
             ref=f"{README}:19-23"),
        Fact("The package metadata requires Python >=3.10,<3.13", source="vendor_doc", ref=f"{SETUP}:41"),
        Fact("The runtime dependencies include NumPy, pybullet, open3d, OpenCV and Matplotlib", source="vendor_doc",
             ref=f"{PYPROJECT}:10-24"),
    ]
    safe_state = ("new environment calls are fenced immediately; idle is confirmed only after any in-flight "
                  "native call returns; reset refuses while a call is active; the last state stays readable")
    #: The checked fake is an analytic, pybullet-free kinematic stand-in.  The
    #: upstream constructor's 10 x 1/240 s substeps are configurable defaults,
    #: recorded here as the deployed fake's fixed timestep.
    fidelity = {
        "engine": "analytic:grip PickAndPlaceEnvironment stand-in (no pybullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "notes": "the upstream constructor seeds Python and NumPy once (template_env.py:34-37) and reset() "
                     "has no seed argument, so this driver exposes no seed control; the fake is deterministic for "
                     "a fixed action sequence but claims no seeded-replay contract and was not compared with "
                     "upstream",
        },
        "timestep_ms": TIMESTEP_MS,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a pure-Python kinematic stand-in: no pybullet, rigid-body dynamics, contacts, friction, "
            "gripper contact, camera rendering or point-cloud pipeline",
            "one cap.world.step.v1 tick models the upstream constructor defaults of 10 world steps of 1/240 s "
            "(template_env.py:42-43); both are configurable per environment instance and the fake uses fixed "
            "placeholder values",
            "the observation is a reduced JSON object with robot joint positions/velocities/efforts and object and "
            "tray poses; the upstream observation also carries entity pointers, plane/table states and camera rgb, "
            "depth and segmentation arrays (template_env.py:190-204), which are omitted",
            "the fake accepts a numeric gripper delta finger-distance command only; the upstream step also accepts the "
            "strings 'open' and 'close' (template_env.py:170-174), which the published schema does not expose",
            "reset performs no seeding: the upstream reset takes no seed argument and the environment seeds its "
            "generators only in the constructor; the reset receipt reports the selected constructor seed, without claiming reset reseeding",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state pair",
            "the real pybullet environment needs pybullet, NumPy, open3d, OpenCV and Matplotlib "
            "(pyproject.toml:10-24); nothing was installed or run where the gate ran",
            "no physical device is modelled and nothing was validated against one",
        ],
    }
    #: The REAL simulator's contract, selected on ``--backend sim``.  It is separate from the class-level
    #: fake contract above because ``sim.py`` builds the upstream ``PickAndPlaceEnvironment``; the two
    #: implementations do not share a fidelity claim.
    #: ``engine`` pybullet: the clone imports pybullet (template_env.py:7; world.py:2) and the world's
    #: step is ``p.stepSimulation`` (world.py:200-208), called once per world.step from step
    #: (template_env.py:176-177).
    #: ``fidelity_level`` F1: pybullet integrates the free duck body (pick_and_place_env.py:62-69), the
    #: articulated Panda arm and the loaded collision bodies (template_env.py:83-92, :99-105;
    #: pick_and_place_env.py:45-69), and the compliant tray and duck get contact stiffness and damping
    #: through changeDynamics (object.py:85-93).  No actuator, sensor or noise model is declared, so F2 is
    #: not claimed.
    #: ``determinism`` none: the constructor seeds Python's random and NumPy once (template_env.py:34-37);
    #: reset takes no seed (template_env.py:148) and does not reseed, and the driver serves no
    #: cap.world.seed.v1, so no run-time seed control exists.  The served reset and step draw no random
    #: numbers (the constructor's only NumPy draw is multiplied by zero, pick_and_place_env.py:38), but the
    #: pinned source states no pybullet determinism guarantee and no trajectory was run or compared, so the
    #: contract declares determinism.kind none.
    #: ``timestep_ms`` 1/240 s: ``time_step`` defaults to 1/240 (template_env.py:42) and is installed
    #: with p.setTimeStep because real_time_sim is False (template_env.py:59-61; world.py:222-225).
    #: One native step runs ``sim_steps`` (10) of those steps (template_env.py:43, :176-177), a
    #: 41.666... ms control period; the gaps name it because FID-015 makes timestep_ms the physics step.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: step loops p.stepSimulation with no sleep or
    #: real-time thread (template_env.py:59-61, :176-177; world.py:200-208, :222-225).
    #: ``reset`` full: reset restores the world state and resets the panda (template_env.py:148-155;
    #: world.py:336-342; panda_robot.py:86-89; bullet_robot.py:687-693).
    #: ``snapshot_restore`` false: the driver binds no snapshot/restore; BulletWorld's save/restore
    #: state (world.py:325-342) is internal and used by reset, not the served checkpoint.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:BulletWorld (p.stepSimulation)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "notes": "The endpoint makes no determinism claim: the constructor seeds Python's random and "
                         "NumPy once (grip/environments/template_env.py:34-37), reset() takes no seed argument "
                         "(grip/environments/template_env.py:148-155) and does not reseed, and the driver serves "
                         "no cap.world.seed.v1, so no run-time seed control exists. The served reset and step "
                         "draw no random numbers; the constructor's only NumPy draw is multiplied by zero "
                         "(grip/environments/pick_and_place_env.py:38). The pinned source states no determinism "
                         "guarantee for pybullet and no upstream trajectory was run or compared here, so neither "
                         "seeded replay nor bit-identical state hashes are claimed.",
            },
            "timestep_ms": PHYSICS_TIMESTEP_MS,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: step calls p.stepSimulation for every sim_steps world step "
                "(grip/environments/template_env.py:176-177; grip/robot/world.py:200-208). The plane, table, tray "
                "and robot are loaded as collision bodies and the duck is loaded free "
                "(grip/environments/template_env.py:83-92; grip/environments/pick_and_place_env.py:45-69; "
                "grip/robot/object.py:67-74), with "
                "contact stiffness and damping set for the compliant tray and duck (grip/robot/object.py:85-93); "
                "the duck's mass and inertia come from the external pybullet_data duck URDF, and the lateral "
                "friction comes from the loaded URDFs and Bullet defaults, so the pinned clone states neither "
                "number. Actuator, sensor and noise dynamics are not modelled: joints are "
                "position-controlled with fixed gains (grip/robot/bullet_robot.py:896-906), the camera renders "
                "with hardware OpenGL (grip/sensors/camera.py:153-218), and the reward is 0.0 "
                "unless a reward function is set (grip/environments/template_env.py:181), so F2 is not claimed",
                "at the constructor defaults, timestep_ms is the 1/240 s physics step "
                "(grip/environments/template_env.py:42; grip/robot/world.py:225); one cap.world.step.v1 tick is "
                "one native environment call, which runs sim_steps (10) world steps "
                "(grip/environments/template_env.py:43, :176-177), a 41.666... ms control period at those "
                "defaults. Both numbers are configurable per environment instance; the served instance's values "
                "are appended below (FID-015 names the physics step)",
                "determinism is not established: the constructor seeds Python's random and NumPy once "
                "(grip/environments/template_env.py:34-37), reset has no seed argument "
                "(grip/environments/template_env.py:148-155) and does not reseed, and the driver serves no "
                "cap.world.seed.v1, so there is no run-time seed control; the served reset and step draw no random "
                "numbers (the constructor's only NumPy draw is multiplied by zero, "
                "grip/environments/pick_and_place_env.py:38), but the pinned source states no determinism guarantee "
                "for pybullet and no upstream trajectory was run or compared here",
                "reset is full for the simulation state: it restores the state saved by the first world.step "
                "(grip/environments/template_env.py:149; grip/robot/world.py:205-206, :325-342) and resets the "
                "panda joints to home (grip/environments/template_env.py:150; grip/robot/panda_robot.py:86-89; "
                "grip/robot/bullet_robot.py:687-693). It does not rebuild the world or reseed the RNG",
                "snapshot_restore is false: the driver binds no mhs.snapshot/mhs.restore. BulletWorld has internal "
                "saveState/restoreState used by reset (grip/robot/world.py:325-342), not a portable checkpoint",
                "camera observations are the upstream 512x512 rgb, depth and seg arrays "
                "(grip/sensors/camera.py:18-19, :153-218; grip/environments/template_env.py:190-204), carried by "
                "this driver as lossless base64 envelopes with dtype, shape and raw bytes rather than a physical "
                "sensor model; the renderer adds no noise, lens-distortion or exposure model",
                "no wall-clock pacing: real_time_sim is False (grip/environments/template_env.py:59-61; "
                "grip/robot/world.py:222-225) and step has no sleep; clock is lockstep because only world.step "
                "advances the simulation (grip/environments/template_env.py:176-177; grip/robot/world.py:200-208). "
                "The 'open'/'close' gripper path (grip/robot/panda_gripper.py:69-88) steps the world ten extra "
                "times and, in 'close' mode, sleeps 3/240 s per update; the driver's numeric gripper command does "
                "not expose that path",
                "the real environment needs pybullet, NumPy, open3d, OpenCV and Matplotlib (pyproject.toml:10-24) "
                "and was not installed or run where the fake gate ran; sim.lock.json records a 2026-11-28 check "
                "whose notes state that the simulator was not run, and this contract is from the pinned source, "
                "not a new trajectory",
                "no physical Franka Panda, gripper, tray or duck was measured or compared with this simulation, so "
                "F3 is not claimed and contact/actuator fidelity is not validated against a measured device",
            ],
        },
    }

    # ------------------------------------------------------------------ hooks
    def __init__(self, **kwargs):
        self._config = configuration(copy.deepcopy(kwargs.get("options") or {}))
        kwargs["options"] = dict(self._config)
        super().__init__(**kwargs)
        self.options = MappingProxyType(dict(self._config))

    def _fidelity_contract(self, backend=None):
        """The class fake contract, the selected backend's override and the served configuration."""
        selected = self.backend if backend is None else backend
        contract = copy.deepcopy(dict(type(self).fidelity or {}))
        contract.update(copy.deepcopy(dict(type(self).fidelity_by_backend.get(selected, {}))))
        contract["gaps"] = list(contract.get("gaps") or [])
        if selected == "sim":
            contract["timestep_ms"] = 1000.0 * self._config["time_step"]
            contract["gaps"].append(
                "the served instance uses time_step "
                f"{self._config['time_step']!r} s and sim_steps {self._config['sim_steps']}, so one "
                "cap.world.step.v1 tick is "
                f"{1000.0 * self._config['sim_steps'] * self._config['time_step']!r} ms of simulated "
                "time; timestep_ms names the physics step")
            contract["gaps"].append(
                "one cap.world.step.v1 tick is one native environment call; the step receipt reports the "
                "resulting absolute environment tick but no per-command simulated duration or physics-tick "
                "accounting, so FID-015's duration is not exposed in the receipt")
        else:
            contract["timestep_ms"] = 1000 * self._config["sim_steps"] * self._config["time_step"]
        return contract

    def fidelity_for(self, backend=None):
        """The contract of the backend being served: the class-level fake, or the sim override."""
        return self._fidelity_contract(backend)

    def _driver_model(self):
        model = copy.deepcopy(super()._driver_model())
        model.fidelity = self._fidelity_contract(self.backend)
        return model

    def setup(self) -> None:
        self._adapter = EnvironmentAdapter(self.native, self._config, owns_world=self.backend == "sim")
        self._tick = 0
        self._episode = 0
        self._seed = self._config["seed"]
        self._reward = 0.0
        self._terminated = False
        self._truncated = False
        self._last_observation = {}
        self._info = {}

    def teardown(self) -> None:
        self._adapter.close()

    # ------------------------------------------------------------------ state
    @read("observation", type="object",
          description="Last environment observation (JSON projection; sim camera arrays are a lossless "
                      "base64 envelope with dtype, shape and raw bytes)")
    def observation(self) -> dict:
        return dict(getattr(self, "_last_observation", {}))

    @read("reward", type="number", unit="1", description="Reward of the last step")
    def reward(self) -> float:
        return float(getattr(self, "_reward", 0.0))

    @read("terminated", type="boolean", description="Whether the last step reached a terminal state")
    def terminated(self) -> bool:
        return bool(getattr(self, "_terminated", False))

    @read("truncated", type="boolean", description="Whether the last step reached an episode limit")
    def truncated(self) -> bool:
        return bool(getattr(self, "_truncated", False))

    @read("tick", type="integer", unit="1", description="Environment ticks applied since the last reset")
    def tick(self) -> int:
        return int(getattr(self, "_tick", 0))

    @read("episode", type="integer", unit="1", description="Resets served by this backend")
    def episode(self) -> int:
        return int(getattr(self, "_episode", 0))

    @read("seed", type="integer", unit="1",
          description="Recorded construction seed; native reset does not reseed")
    def seed(self) -> int:
        return int(getattr(self, "_seed", DEFAULT_SEED))

    @read("info", type="object", description="Task information returned by the last step")
    def info(self) -> dict:
        return dict(getattr(self, "_info", {}))

    # ---------------------------------------------------------------- actions
    @action(cap="cap.world.step.v1",
            description="Advance the pick-and-place simulation by bounded ticks with one action",
            input={
                "ticks": Field("integer", unit="1",
                               description="Environment ticks to advance; the action is applied at every tick"),
                "action": Field("object",
                                description="Upstream step action; omitted members are not commanded",
                                properties={
                                    "joint_position_cmd": Field(
                                        "array", items="number", length=JOINT_COUNT, unit="rad", required=False,
                                        description="Seven Franka Panda joint angles",
                                        limit=_JOINT_LIMIT),
                                    "gripper_cmd": Field(
                                        "number", unit="m", required=False,
                                        description="Gripper delta finger-distance command (the upstream 'open'/'close' "
                                                    "strings are not exposed)",
                                        limit=_GRIPPER_LIMIT),
                                }),
            })
    def step(self, ticks: int, action=None) -> dict:
        if self._terminated or self._truncated:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "the episode has ended; reset the environment before stepping")
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 1:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "ticks must be a positive integer")
        native_action = _native_action(action)
        total_reward = 0.0
        for _ in range(ticks):
            self.check_cancelled()
            result = self._adapter.invoke("step", native_action, check=self.check_cancelled)
            try:
                observation, reward, terminated, truncated, info = result
            except (TypeError, ValueError):
                observation, reward, done, info = result
                terminated, truncated = done, False
            self._tick += 1
            self._last_observation = _plain(observation)
            if not isinstance(self._last_observation, Mapping):
                raise DriverFailed("MHS.ADAPTER.SHIM_FAILED", "the environment observation is not an object")
            self._reward = float(_plain_scalar(reward))
            total_reward += self._reward
            self._terminated = bool(_plain_scalar(terminated))
            self._truncated = bool(_plain_scalar(truncated))
            self._info = dict(info or {}) if isinstance(info, Mapping) else {"info": _plain(info)}
            if self._terminated or self._truncated:
                break
        return {
            "observation": dict(self._last_observation),
            "reward": total_reward,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
            "tick": int(self._tick),
            "state_hash": canonical.digest({
                "observation": self._last_observation,
                "tick": int(self._tick),
                "episode": int(self._episode),
                "terminated": bool(self._terminated),
                "truncated": bool(self._truncated),
                "seed": int(self._seed),
            }),
        }

    @action(cap="cap.world.reset.v1",
            description="Reset the pick-and-place scene and return its initial observation",
            input={
                "scenario": Field("string", required=False,
                                  description="Named scenario; only 'default' is served"),
                "options": Field("object", required=False,
                                 description="Only an empty options object is supported; native reset has no options"),
            })
    def reset_world(self, scenario=None, options=None) -> dict:
        if scenario not in (None, "default"):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "only the 'default' scenario is served")
        if options is not None and (not isinstance(options, Mapping) or options):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "only empty reset options are supported")
        observation = self._adapter.invoke("reset", check=self.check_cancelled)
        self._tick = 0
        self._episode += 1
        self._reward = 0.0
        self._terminated = False
        self._truncated = False
        self._last_observation = _plain(observation)
        if not isinstance(self._last_observation, Mapping):
            raise DriverFailed("MHS.ADAPTER.SHIM_FAILED", "the environment observation is not an object")
        self._info = {}
        return {"observation": dict(self._last_observation), "seed": int(self._seed)}

    @action(name="x-cap.dyson-ai.fence.v1", safe_state=True,
            description="Fence future environment calls and confirm the non-realtime world is idle",
            output={"idle": Field("boolean")})
    def fence(self):
        return self._adapter.fence()

    @reset
    def recover(self):
        self._adapter.recover()
