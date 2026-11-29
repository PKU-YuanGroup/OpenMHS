"""OpenMHS driver for gh.electronicelephant/pybullet_ur5_robotiq: the ClutteredPushGrasp PyBullet simulation.

The upstream is a Gym-styled but not Gymnasium-registered environment: ``ClutteredPushGrasp`` has no
``action_space``, no ``observation_space``, no ``env_id`` and no ``gymnasium.make`` entry point
(``env.py:19-23`` and ``:81-97``).  A ``GymnasiumDriver`` derives the whole contract from those spaces, so that
shape cannot express this interface.  This package is therefore a direct ``Driver`` over the upstream class (see
RESULT.json, "DEVIATION FROM THE CARD").

The two bound capabilities are ``cap.world.step.v1`` and ``cap.world.reset.v1``.  A step takes the catalogue
``ticks`` count and the seven-element end-effector action the clone documents (``env.py:83``): x, y, z, roll, pitch,
yaw and the gripper opening.  The action envelope is the range of the clone's own interactive sliders
(``env.py:40-46``), the same tuple ``read_debug_parameter`` returns (``env.py:69-79``) and the documented demo
passes to ``step(..., 'end')`` (``main.py:30``).  A reset calls ``ClutteredPushGrasp.reset`` (``env.py:131-134``)
and returns its observation.

``cap.world.seed.v1`` is deliberately not bound: ``ClutteredPushGrasp`` has no seed method and no random start.
``reset`` restores the arm rest poses and sets the gripper and box motor targets (``robot.py:86-108``,
``env.py:127-134``); it is a partial reset that leaves the gripper and box joint states, the task flags and the
simulation clock, so the driver makes no bit-identical determinism claim.  A ``seed`` supplied to the reset is
recorded only, and the required ``seed`` field of the reset output defaults to 0, because there is no random
generator.

The device is simulated (R0): there is no hardware backend and no operator-required limit.  The fake backend
(``fake.py``) is the package's own pure Python stand-in with a placeholder kinematic step and no PyBullet; it was not
compared with the upstream PyBullet environment, so the class-level ``fidelity`` publishes the fake's F0 contract.
``fidelity_by_backend["sim"]`` is the real simulator's complete contract: PyBullet steps the rigid-body scene
(``env.py:6``, ``:64``), so that backend is F1.  The package builds its environment through that factory, and the
upstream has a real environment class, so the
``sim`` backend is ``_build_sim_env`` below: it imports the upstream's own top-level modules (``main.py:7-9``) and
constructs ``env:ClutteredPushGrasp`` with the robot of ``main.py:24`` and the constructor defaults ``camera=None``
and ``vis=False`` (``env.py:23``), which opens a DIRECT PyBullet connection and needs no display (``env.py:26-31``).
The upstream resolves its URDFs relative to the process working directory (``env.py:48-53``, ``robot.py:174-175``),
so the factory runs the constructor from the directory of the imported upstream module and restores the directory
afterwards.  The pinned flat source tree must be on PYTHONPATH.  The sim backend requires the dependencies the clone
imports (pybullet, numpy, attrdict and tqdm at ``env.py:5-12``, plus torch, cv2 and scipy at ``utilities.py:1-9``).
This package is model-authored and unreviewed.
"""

from collections.abc import Mapping

from mhs import canonical
from mhs.driver import Driver, DriverFailed, Fact, Field, Limit, action, read

ENV = "env.py"
ROBOT = "robot.py"
MAIN = "main.py"
README = "README.md"

#: The order of the seven-element end-effector action (``env.py:83``).
ACTION_FIELDS = ("x", "y", "z", "roll", "pitch", "yaw", "gripper_opening_length")


def _observation_dict(value) -> dict:
    """A JSON object for the runtime: the upstream returns a dict, or a single value if it ever does not."""
    if isinstance(value, Mapping):
        return dict(value)
    return {"value": value}


def _build_sim_env(**_options):
    """Build the real ``env:ClutteredPushGrasp`` for the ``sim`` backend.

    The upstream is a flat source tree imported by its own top-level names (``main.py:7-9`` imports ``env``,
    ``robot`` and ``utilities``), so the pinned clone must be on PYTHONPATH.  The documented demo
    builds ``UR5Robotiq85((0, 0.5, 0), (0, 0, 0))`` (``main.py:23-25``); the environment keeps the constructor
    defaults ``camera=None`` and ``vis=False`` so PyBullet
    uses a DIRECT connection (``env.py:23`` and ``:26-31``).  The constructor loads two URDFs through relative paths
    (``env.py:48-53`` and ``robot.py:174-175``), so it runs from the directory of the upstream module just imported;
    the process directory is restored afterwards.  Nothing on the returned object is wrapped or replaced: its
    ``step`` (``env.py:81-97``), ``reset`` (``env.py:131-134``), ``get_observation`` (``env.py:116-125``) and
    ``close`` (``env.py:136-137``) are the upstream ones the driver already calls.
    """
    import os

    import env as upstream_env
    from robot import UR5Robotiq85
    from utilities import Models

    previous = os.getcwd()
    os.chdir(os.path.dirname(os.path.abspath(upstream_env.__file__)))
    try:
        return upstream_env.ClutteredPushGrasp(
            UR5Robotiq85((0, 0.5, 0), (0, 0, 0)), Models(), camera=None, vis=False)
    finally:
        os.chdir(previous)


class ClutteredPushGraspDriver(Driver):
    device_id = "ur5-robotiq"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    native = "env:ClutteredPushGrasp"
    #: The fidelity contract is selected by the backend: a direct Driver has no derived per-backend merge, so this
    #: flag makes the gate and the adapter construct the instance whose ``fidelity_for`` below publishes the selected
    #: contract.  The class still builds its native object from ``backends`` and serves the same interface.
    _needs_instance = True
    #: ``fake`` is this package's stand-in; ``sim`` builds the real environment class (``env.py:19``) through
    #: ``_build_sim_env``.  The sim entry is a callable, so the lock's string entries (``fake`` only, unchanged)
    #: stay the declared package backends.
    backends = {"fake": ".fake:FakeClutteredPushGrasp", "sim": _build_sim_env}
    display_name = "UR5 arm with Robotiq-85/140 gripper in a PyBullet push-and-grasp scene"
    vendor, model = "electronicelephant", "pybullet_ur5_robotiq"
    tags = ["ur5", "robotiq", "gripper", "pybullet", "simulation", "reinforcement-learning"]
    facts = [
        Fact("ClutteredPushGrasp is the user-facing environment class", source="upstream_code", ref=f"{ENV}:19"),
        Fact("The constructor opens an in-process PyBullet connection, GUI or DIRECT, and loads the plane, the "
             "robot and a fixed box; it opens no serial, VISA, USB or network transport",
             source="upstream_code", ref=f"{ENV}:23-58"),
        Fact("The constructor takes the robot, a Models instance, camera=None and vis=False, and connects to "
             "PyBullet with p.DIRECT when vis is false", source="upstream_code", ref=f"{ENV}:23-31"),
        Fact("The documented demo builds UR5Robotiq85((0, 0.5, 0), (0, 0, 0)) and passes it to "
             "ClutteredPushGrasp", source="upstream_code", ref=f"{MAIN}:23-25"),
        Fact("main.py imports env, robot and utilities as top-level modules", source="upstream_code",
             ref=f"{MAIN}:7-9"),
        Fact("The environment loads the box URDF from ./urdf/skew-box-button.urdf, a path relative to the "
             "process working directory", source="upstream_code", ref=f"{ENV}:48-53"),
        Fact("UR5Robotiq85 loads ./urdf/ur5_robotiq_85.urdf, a path relative to the process working directory",
             source="upstream_code", ref=f"{ROBOT}:174-175"),
        Fact("env imports Models and Camera from utilities", source="upstream_code", ref=f"{ENV}:9"),
        Fact("utilities imports pybullet, attrdict, torch, cv2, scipy and numpy at module scope, so importing "
             "env needs all of them even though the sim path uses only Models", source="upstream_code",
             ref="utilities.py:1-9"),
        Fact("The README lists Python 3 and PyBullet as the only prerequisites", source="vendor_doc",
             ref=f"{README}:18-20"),
        Fact("SIMULATION_STEP_DELAY is 1/240 s", source="upstream_code", ref=f"{ENV}:21"),
        Fact("step_simulation calls p.stepSimulation and sleeps the delay only when the GUI is shown",
             source="upstream_code", ref=f"{ENV}:60-67"),
        Fact("step accepts a seven-element action, asserts control_method is joint or end, calls "
             "move_ee(action[:-1], control_method) and move_gripper(action[-1]), and runs 120 simulation steps",
             source="upstream_code", ref=f"{ENV}:81-92"),
        Fact("The end-effector action is (x, y, z, roll, pitch, yaw, gripper_opening_length)",
             source="upstream_code", ref=f"{ENV}:83"),
        Fact("The interactive sliders bound x and y to -0.224..0.224, z to 0..1.0, roll and pitch to -3.14..3.14, "
             "yaw to -pi/2..pi/2 and the gripper opening to 0..0.085", source="upstream_code", ref=f"{ENV}:40-46"),
        Fact("read_debug_parameter returns the seven slider values in the action order", source="upstream_code",
             ref=f"{ENV}:69-79"),
        Fact("The documented user-control demo passes read_debug_parameter() and 'end' to step", source="upstream_code",
             ref=f"{MAIN}:30"),
        Fact("step returns (observation, reward, done, info), with done true only when reward == 1",
             source="upstream_code", ref=f"{ENV}:94-97"),
        Fact("The reward becomes 1 when the box has been opened and the button pressed and the box is then closed; "
             "the joint thresholds are 1.9, -0.02 and 0.1", source="upstream_code", ref=f"{ENV}:99-114"),
        Fact("The observation is the camera's rgb, depth and seg arrays when a Camera is configured, plus the "
             "robot's joint observation", source="upstream_code", ref=f"{ENV}:116-125"),
        Fact("get_joint_obs returns the controllable joints' positions and velocities and the end-effector position",
             source="upstream_code", ref=f"{ROBOT}:130-138"),
        Fact("reset resets the robot and calls reset_box, which sets the box motor controls, and returns the "
             "observation", source="upstream_code", ref=f"{ENV}:127-134"),
        Fact("RobotBase.reset resets the arm joints to the rest poses and targets the open gripper position; it "
             "takes no seed", source="upstream_code", ref=f"{ROBOT}:86-108"),
        Fact("close disconnects the PyBullet client", source="upstream_code", ref=f"{ENV}:136-137"),
        Fact("UR5Robotiq85 loads ur5_robotiq_85.urdf with fixed base, eef 7, six arm dofs and gripper range "
             "0..0.085", source="upstream_code", ref=f"{ROBOT}:168-176"),
        Fact("UR5Robotiq140 loads ur5_robotiq_140.urdf with the same eef, six arm dofs and 0..0.085 gripper range",
             source="upstream_code", ref=f"{ROBOT}:209-218"),
        Fact("The README lists a Gym-styled API for reinforcement learning in push-and-grasp, 6D end-effector IK "
             "with Position XYZ and Orientation RPY, and PyBullet as the only prerequisite",
             source="vendor_doc", ref=f"{README}:11-20"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation and tick stay readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0).  ``fake.py`` is a pure Python placeholder with a
    #: kinematic step and no PyBullet; it never calls the upstream's ``p.stepSimulation`` (``env.py:64``), so F0 is
    #: the truthful level.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeClutteredPushGrasp (placeholder kinematics, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake draws no random numbers: reset restores its fixed placeholder start and step applies "
                     "the same update for the same action sequence. The upstream also seeds no generator: it imports "
                     "random (env.py:3) but calls no random function, and reset restores fixed rest poses "
                     "(robot.py:86-108) and the fixed box joints (env.py:127-129). Neither backend states an integer "
                     "seed or exposes get_state/set_state",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure Python kinematic stand-in that models the tick, the last "
            "end-effector target and the observation shape but never calls pybullet; it has no contacts, inverse "
            "kinematics, gravity, actuation, friction, box button or reward thresholds, so its level is F0",
            "one fake tick advances one placeholder call and states no simulated duration (timestep_ms 0); the "
            "upstream step calls move_ee, move_gripper and then 120 p.stepSimulation iterations (env.py:89-92), and "
            "the clone states no PyBullet physics timestep (SIMULATION_STEP_DELAY at env.py:21 only paces the GUI)",
            "the fake returns placeholder 12-value positions and velocities and a 3-value ee_pos (fake.py); the "
            "upstream returns the controllable joints of the loaded URDF (robot.py:130-138) and camera rgb, depth "
            "and seg arrays when a Camera is configured (env.py:116-125), which the fake does not model",
            "the fake's action envelope is the range of the clone's interactive debug sliders (env.py:40-46); step "
            "itself does not assert those bounds and the joint-position control mode is not exposed because the "
            "clone states no joint range for it",
            "snapshot and restore are not offered by the fake or the upstream: neither exposes get_state/set_state",
            "no physical device is modelled and the fake was not compared with the upstream PyBullet environment",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1).  Every value is stated by, or is a disclosed gap
    #: about, the pinned-source lines below.
    #: ``engine``: pybullet imported at ``env.py:6`` and stepped by ``p.stepSimulation`` at ``:64``.
    #: ``fidelity_level`` F1: a rigid-body scene with gravity, a plane and URDF collision shapes
    #: (``env.py:31-34``, ``:48-53``, ``robot.py:168-176``, ``urdf/ur5_robotiq_85.urdf:20``,
    #: ``urdf/skew-box-button.urdf:25``) stepped at ``env.py:64``; no force/torque actuator, sensor or noise model
    #: is claimed (F2).
    #: ``determinism`` none: the clone imports random at ``env.py:3`` but calls no random function, states no
    #: determinism guarantee and never sets PyBullet's deterministic overlapping-pair ordering; reset is partial
    #: and the driver's state hash includes an incremented episode (said in gaps).
    #: ``timestep_ms`` 0: the clone never calls ``p.setTimeStep`` or ``p.setPhysicsEngineParameter``;
    #: ``SIMULATION_STEP_DELAY`` (``env.py:21``) is only the GUI sleep (``env.py:65-66``), and one ``step`` runs 120
    #: ``p.stepSimulation`` iterations (``env.py:91``), so the engine step is not stated by the source (said in
    #: gaps).
    #: ``realtime_factor`` 0 and ``clock`` lockstep: the served factory builds camera=None, vis=False (``env.py:23``),
    #: so PyBullet connects with p.DIRECT (``env.py:31``) and the sleep runs only when vis is true (``env.py:65-66``);
    #: only step calls advance the world.
    #: ``reset`` partial: reset_arm restores the arm joints and runs 10 physics steps (``robot.py:94-99``), then
    #: reset_gripper and reset_box only set motor targets (``robot.py:101-108``, ``env.py:127-129``); the task flags
    #: (``env.py:56-58``), the simulation clock and the client are not reset.
    #: ``snapshot_restore`` false: the class (``env.py:19-137``) defines step, reset, get_observation and close
    #: (``env.py:81-137``) and no get_state/set_state, and this driver configures no checkpoint.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:p.stepSimulation",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned source states no determinism guarantee and never calls "
                         "p.setPhysicsEngineParameter(deterministicOverlappingPairs=1) (searched env.py, robot.py, "
                         "main.py and utilities.py); it imports random (env.py:3) but calls no random function. "
                         "reset restores the arm joints (robot.py:94-95) and only sets the gripper and box motor "
                         "targets (robot.py:101-108, env.py:127-129), and the driver's state_hash includes a tick and "
                         "an episode counter that reset increments, so a reset does not reproduce a hash sequence. "
                         "No seed selects a trajectory and no repeated-hash comparison was made",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics: gravity and the plane are PyBullet's (env.py:31-34) and the robot and box "
                "are loaded with their URDF collision shapes (env.py:48-53, robot.py:168-176; "
                "urdf/ur5_robotiq_85.urdf:20, urdf/skew-box-button.urdf:25), but the served control is position "
                "control only (robot.py:123-125 for the arm and :201-206 for the gripper) and the observation is "
                "the simulated joint positions/velocities and ee_pos (robot.py:130-138); force/torque actuator "
                "dynamics, a sensor model and a noise model are not declared, so F2 is not claimed, and the model "
                "was not validated against a physical UR5 or Robotiq gripper",
                "the pinned source does not state the PyBullet physics timestep: no line in env.py (1-137), robot.py "
                "(1-227), main.py (1-35) or utilities.py (1-109) calls p.setTimeStep or "
                "p.setPhysicsEngineParameter; SIMULATION_STEP_DELAY = 1/240 s (env.py:21) only paces the GUI "
                "(env.py:65-66), and one ClutteredPushGrasp.step call runs 120 p.stepSimulation iterations "
                "(env.py:91). timestep_ms is 0 because the engine step is not stated; the simulated duration of "
                "one tick is therefore not stated either",
                "the pinned source states no determinism guarantee and never calls "
                "p.setPhysicsEngineParameter(deterministicOverlappingPairs=1); it imports random (env.py:3) but "
                "calls no random function, no seed selects a trajectory, and no repeated-hash comparison was run. "
                "reset is partial and the driver's state_hash includes an incremented episode, so no bit-identical "
                "determinism is claimed",
                "no wall-clock pacing: the served factory passes vis=False (env.py:23) and PyBullet connects with "
                "p.DIRECT (env.py:31); the sleep (env.py:65-66) runs only when vis is true, so realtime_factor is 0 "
                "and the clock is lockstep",
                "the served factory passes camera=None (env.py:23), so get_observation returns the robot joint "
                "observation only (env.py:116-125) and no rgb, depth or seg arrays are served",
                "reset is partial: reset_arm restores the arm joints with p.resetJointState and then runs 10 "
                "physics steps (robot.py:94-99), while reset_gripper and reset_box only set motor targets "
                "(robot.py:101-108, env.py:127-129), so the gripper and box joint states are not restored before "
                "reset returns; the task flags set in __init__ (env.py:56-58) and the PyBullet simulation clock are "
                "not reset, and the client is not recreated. The upstream exposes no get_state/set_state",
                "snapshot and restore are not offered: the class (env.py:19-137) defines step, reset, "
                "get_observation and close (env.py:81-137) and no get_state/set_state, and this direct driver "
                "configures no checkpoint",
                "the action envelope is the clone's debug-slider range (env.py:40-46); step itself does not assert "
                "those bounds (env.py:88-90) and neither the end-effector path nor the UR5 gripper path checks them "
                "(robot.py:110-125, :201-206), so the simulator would accept a wider end-effector action than the "
                "package serves",
                "no physical device was compared with this simulator, so F3 is not claimed",
            ],
        },
    }

    def fidelity_for(self, backend=None):
        """The contract of the backend being served: class-level ``fidelity`` is the fake, ``sim`` overrides it."""
        selected = self.backend if backend is None else backend
        contract = dict(type(self).fidelity or {})
        contract.update(dict(type(self).fidelity_by_backend.get(selected, {})))
        return contract

    # ------------------------------------------------------------------ hooks
    def setup(self) -> None:
        self._tick = 0
        self._episode = 0
        self._terminated = False
        self._info = {"box_opened": False, "btn_pressed": False, "box_closed": False}
        self._last_observation = None

    def teardown(self) -> None:
        self.native.close()

    # ------------------------------------------------------------------ state
    def _tick_value(self) -> int:
        return int(getattr(self, "_tick", 0))

    def _episode_value(self) -> int:
        return int(getattr(self, "_episode", 0))

    def _observation(self) -> dict:
        return _observation_dict(self.native.get_observation())

    @read("observation", type="object",
          description="Current observation of the simulated robot and scene")
    def observation(self) -> dict:
        return self._observation()

    @read("tick", type="integer", unit="1", description="Control steps applied since the last reset")
    def tick(self) -> int:
        return self._tick_value()

    @read("episode", type="integer", unit="1", description="Resets served by this backend")
    def episode(self) -> int:
        return self._episode_value()

    @read("info", type="object", description="Task flags returned by the last step",
          properties={
              "box_opened": Field("boolean", description="Whether the box joint passed its opening threshold"),
              "btn_pressed": Field("boolean", description="Whether the button joint passed its threshold"),
              "box_closed": Field("boolean", description="Whether the box was closed after the button"),
          })
    def info(self) -> dict:
        return dict(getattr(self, "_info", {}))

    # ---------------------------------------------------------------- actions
    @action(cap="cap.world.step.v1",
            description="Apply the end-effector action to the upstream scene",
            input={
                "ticks": Field("integer", unit="1",
                               description="Control steps; one tick calls step once (120 physics iterations)"),
                "action": Field("object", description="End-effector action of step(..., 'end')",
                                properties={
                                    "x": Field("number", unit="m", description="Target x",
                                               limit=Limit(min=-0.224, max=0.224, source="upstream_code",
                                                           ref=f"{ENV}:40")),
                                    "y": Field("number", unit="m", description="Target y",
                                               limit=Limit(min=-0.224, max=0.224, source="upstream_code",
                                                           ref=f"{ENV}:41")),
                                    "z": Field("number", unit="m", description="Target z",
                                               limit=Limit(min=0.0, max=1.0, source="upstream_code",
                                                           ref=f"{ENV}:42")),
                                    "roll": Field("number", unit="rad", description="Target roll",
                                                  limit=Limit(min=-3.14, max=3.14, source="upstream_code",
                                                              ref=f"{ENV}:43")),
                                    "pitch": Field("number", unit="rad", description="Target pitch",
                                                   limit=Limit(min=-3.14, max=3.14, source="upstream_code",
                                                               ref=f"{ENV}:44")),
                                    "yaw": Field("number", unit="rad", description="Target yaw",
                                                 limit=Limit(min=-1.5707963267948966, max=1.5707963267948966,
                                                             source="upstream_code", ref=f"{ENV}:45")),
                                    "gripper_opening_length": Field(
                                        "number", unit="m", description="Gripper opening",
                                        limit=Limit(min=0.0, max=0.085, source="upstream_code", ref=f"{ENV}:46")),
                                }),
            })
    def step(self, ticks: int, action: dict) -> dict:
        if getattr(self, "_terminated", False):
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "the box task is done; reset the environment before stepping again")
        if not isinstance(action, Mapping):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action must be an object")
        count = int(ticks)
        if count < 1:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "ticks must be at least 1")
        values = tuple(float(action[name]) for name in ACTION_FIELDS)
        observation = self._observation()
        reward_total = 0.0
        terminated = False
        for _ in range(count):
            observation, reward, done, info = self.native.step(values, "end")
            self._tick = self._tick_value() + 1
            reward_total += float(reward) if reward is not None else 0.0
            self._info = {"box_opened": False, "btn_pressed": False, "box_closed": False}
            self._info.update(info or {})
            terminated = bool(done)
            if terminated:
                break
        self._last_observation = observation
        self._terminated = terminated
        observation = _observation_dict(observation)
        return {
            "observation": observation,
            "reward": reward_total,
            "terminated": terminated,
            "truncated": False,
            "tick": self._tick_value(),
            "state_hash": canonical.digest({
                "observation": observation,
                "tick": self._tick_value(),
                "episode": self._episode_value(),
                "terminated": terminated,
            }),
        }

    @action(cap="cap.world.reset.v1",
            description="Reset the robot to its rest pose and the box to its start state",
            input={
                "seed": Field("integer", unit="1", required=False,
                              description="Seed recorded for this reset; the scene has no random generator"),
                "scenario": Field("string", required=False,
                                  description="Named scenario; only 'default' is served"),
                "options": Field("object", required=False,
                                 description="Reset options; the upstream reset takes none"),
            })
    def reset_world(self, seed=None, scenario=None, options=None) -> dict:
        if scenario not in (None, "default"):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "only the 'default' scenario is served")
        if options:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "the upstream reset takes no options")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "seed must be a non-negative integer")
        observation = _observation_dict(self.native.reset())
        self._tick = 0
        self._episode = self._episode_value() + 1
        self._terminated = False
        self._info = {"box_opened": False, "btn_pressed": False, "box_closed": False}
        self._last_observation = observation
        # The upstream reset takes no seed and the scene has no random start.  The catalogue output requires an
        # integer seed: an explicitly supplied seed is recorded only, and the endpoint's default is 0.
        return {"observation": observation, "seed": int(seed) if seed is not None else 0}
