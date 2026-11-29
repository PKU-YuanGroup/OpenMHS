"""OpenMHS driver for the simulated Franka Hand of gh.barisyazici/libfranka-sim.

The upstream repository simulates a Franka Research 3 arm and its Franka Hand.
This package covers the hand: a direct Driver over
``franka_sim.gripper.physics:FrankaHandPhysics``, the physics-backed gripper
backend.  The arm FCI protocol and the mobile-duo scene are separate upstream
subsystems and are not bound here.

The hand is a two-finger gripper with a 0-0.08 m stroke (docs/robot-state.md
:202).  ``get_state`` reports the summed finger width in metres, the maximum
width, the grasp flag and a stub temperature (physics.py:222-231).  ``homing``
and ``move`` drive the fingers open or to a width, ``grasp`` closes them until
they stall and applies the epsilon band, and ``stop`` reopens them.  The
simulator documents the important divergences from the real hand: the
commanded force is not a limit and is not read (docs/robot-state.md:203,
:251-259), the commanded speed is ignored (docs/robot-state.md:201), and
``stop()`` reopens instead of halting in place (docs/robot-state.md:271-276).

Only ``cap.manipulation.grasp.v1`` and ``cap.manipulation.release.v1`` fit the
``robot.gripper`` resource kind.  Homing, a width move and the safe-state stop
have no catalogue class for that kind, so they are extension ids.

This package is model-authored and unreviewed.  It has no hardware backend:
the upstream is a simulator and every served mode is ``simulated``.  The fake
backend is the local acceptance check.  The ``sim`` backend builds the upstream
``FrankaHandPhysics`` over the upstream's default MuJoCo FR3 + Franka Hand scene
(``franka_sim/mujoco_franka_sim.py:244-251``).  The scene's physics loop
(``MujocoFrankaSim.run_simulation``, ``franka_sim/mujoco_franka_sim.py:1109-1153``)
runs while at least one native command or e-stop call is in flight.  The loop
steps while ``running`` is set and ``stop()`` clears that flag
(``franka_sim/mujoco_franka_sim.py:1123-1126`` and ``:1180-1190``).  The final
caller clears the flag and waits up to five seconds.  A receipt issued while
another call remains active has no next-read state-equality guarantee.
Nothing here ran on a real Franka Hand.  The pinned commit
is d893e17dc77a338a92a1673a8e616c8b251cc5a9.
"""

import copy
import threading

from mhs.driver import Driver, DriverFailed, Fact, Field, Limit, action, estop, read

#: Upstream physics-hand tests call grasp with a 5 mm inner and outer band
#: (tests/test_gripper_physics.py:124).  The backend applies the band the
#: catalogue class documents around the requested width; this is a grasp
#: tolerance, not a device safety limit.
GRASP_EPSILON_INNER_M = 0.005
GRASP_EPSILON_OUTER_M = 0.005
#: The simulator ignores the commanded speed (docs/robot-state.md:201,
#: physics.py:189-190), so the driver sends the neutral value.
GRASP_SPEED_MPS = 0.0
MOVE_SPEED_MPS = 0.0
#: The simulator does not read force and applies no force limit
#: (docs/robot-state.md:203, :251-259); the signature still needs a number.
GRASP_FORCE_N = 0.0
#: One metre in millimetres, for the width_mm output of a capability action.
MM_PER_M = 1000.0


def _stroke_limit():
    """The Franka Hand stroke: 0 to 0.08 m, which is 0 to 80 mm (docs/robot-state.md:202)."""
    return Limit(min=0, max=80, unit="mm", source="vendor_doc", ref="docs/robot-state.md:202",
                 reason="the simulator reports max_width as 0.08 m, matching the real Franka Hand's 8 cm stroke")


def _open_sim_hand(**_options):
    """Build the upstream ``FrankaHandPhysics`` over the upstream MuJoCo scene.

    The scene is the server's default single-arm backend, built with the hand
    attached (``franka_sim/franka_sim_server.py:300-305``), which compiles the
    Menagerie FR3 and grafts the Menagerie Franka Hand onto it
    (``franka_sim/mujoco_franka_sim.py:244-251``).  The model paths come from
    ``$FR3_MJCF`` and ``$FRANKA_HAND_MJCF`` (``franka_sim/mujoco_franka_sim.py:178-184``
    and ``:201-207``), which the sim environment points at the unmodified
    Menagerie export mounted read-only at ``/assets``.

    The physics loop is the upstream's own wall-clock-paced
    ``run_simulation`` (``franka_sim/mujoco_franka_sim.py:1109-1153``), but the
    factory does not start it.  Physics runs while at least one native command
    or e-stop call is in flight.  The final caller clears the loop flag and
    waits up to five seconds (``FrankaHand._sim_leave``).  The loop advances
    the scene only while ``running`` is set and ``stop()`` clears that flag
    (``franka_sim/mujoco_franka_sim.py:1123-1126`` and ``:1180-1190``).  A
    receipt issued while another call remains active has no next-read
    state-equality guarantee.  The hand backend stores that scene as
    ``self.sim`` (``franka_sim/gripper/physics.py:52``), so the driver can
    control the loop without touching the upstream object.
    """
    from franka_sim.gripper.physics import FrankaHandPhysics
    from franka_sim.mujoco_franka_sim import MujocoFrankaSim

    scene = MujocoFrankaSim(enable_vis=False, enable_hand=True)
    scene.initialize_simulation()
    return FrankaHandPhysics(scene)


class FrankaHand(Driver):
    device_id = "franka_hand"
    device_kind = "robot.gripper"
    mode = "simulated"
    risk = "R2"
    native = "franka_sim.gripper.physics:FrankaHandPhysics"
    #: The callable sim entry keeps ``driver.lock.json`` unchanged (G2 compares
    #: only all-string backend maps); it is the real upstream hand over the real
    #: upstream scene, not the package fake.
    backends = {"fake": ".fake:FakeFrankaHandPhysics", "sim": _open_sim_hand}
    vendor, model = "Franka", "Franka Hand (simulated)"

    def __init__(self, **options):
        super().__init__(**options)
        #: Guards only the start/stop bookkeeping, never a native call: an
        #: e-stop must be able to run the native stop while an action blocks.
        self._sim_lock = threading.Lock()
        self._sim_thread = None
        self._sim_active = 0

    def _sim_enter(self):
        """Start the upstream physics loop for one native call; None on the fake.

        The upstream scene is the real ``MujocoFrankaSim``; ``run_simulation``
        steps while ``running`` is set (``franka_sim/mujoco_franka_sim.py:1123``)
        and ``stop()`` clears it (``:1180-1190``).  The loop is reference
        counted so a concurrent e-stop shares the one loop instead of starting
        a second writer; the counter is decremented only after the native call
        returned, never while it is still running.
        """
        scene = getattr(self.native, "sim", None)
        if scene is None:
            return None
        with self._sim_lock:
            scene.running = True
            if self._sim_thread is None or not self._sim_thread.is_alive():
                self._sim_thread = threading.Thread(target=scene.run_simulation,
                                                    name="mhs-franka-hand-physics", daemon=True)
                self._sim_thread.start()
            self._sim_active += 1
        return scene

    def _sim_leave(self, scene):
        """Stop and join the loop once the last in-flight native call returned."""
        if scene is None:
            return
        with self._sim_lock:
            self._sim_active = max(0, self._sim_active - 1)
            if self._sim_active > 0:
                return
            scene.stop()
            thread = self._sim_thread
            if thread is not None and thread is not threading.current_thread():
                # Join under the lock: starting a second run_simulation while
                # the old one is still alive would give the scene two writers
                # (franka_sim/mujoco_franka_sim.py:371-373).
                thread.join(timeout=5.0)
            self._sim_thread = thread if (thread is not None and thread.is_alive()) else None

    display_name = "Franka Hand (libfranka-sim)"
    tags = ["franka", "gripper", "franka hand", "grasp", "manipulation", "simulation"]
    facts = [
        Fact("The simulator reports max_width as a constant 0.08 m, matching the real Franka Hand's 8 cm stroke",
             source="vendor_doc", ref="docs/robot-state.md:202"),
        Fact("A grasp succeeds only when the stall distance d satisfies width - epsilon_inner < d < width + epsilon_outer",
             source="vendor_doc", ref="docs/robot-state.md:203"),
        Fact("Neither gripper backend reads a real grip force, and the commanded force is not applied as a limit",
             source="vendor_doc", ref="docs/robot-state.md:203"),
        Fact("The PD servo computes force per finger and clips it to ±FINGER_FORCE_LIMIT",
             source="upstream_code", ref="franka_sim/mujoco_franka_sim.py:858-863"),
        Fact("FINGER_FORCE_LIMIT, the per-finger force cap, is 100 N",
             source="upstream_code", ref="franka_sim/mujoco_franka_sim.py:74"),
        Fact("stop() drives the fingers fully open and reuses the homing path; the real Franka Hand halts in place, "
             "so a client that stops mid-grasp sees the object released in the simulator",
             source="vendor_doc", ref="docs/robot-state.md:271-276"),
        Fact("The kinematic backend ignores the commanded speed entirely", source="vendor_doc",
             ref="docs/robot-state.md:201"),
        Fact("The physics move accepts speed for protocol compatibility but does not use it to pace the motion",
             source="upstream_code", ref="franka_sim/gripper/physics.py:159-160"),
        Fact("The physics grasp accepts speed and force for protocol compatibility but does not use them",
             source="upstream_code", ref="franka_sim/gripper/physics.py:189-190"),
        Fact("The reported temperature is a stub, constant 30 Cel", source="vendor_doc",
             ref="docs/robot-state.md:204"),
        Fact("The shipped scene contains the arm, the hand and the ground, and no graspable body",
             source="vendor_doc", ref="docs/robot-state.md:209-210"),
        Fact("A grasp reports success only when the measured closing width falls strictly inside the requested "
             "epsilon band. This package requests a ±5 mm band (driver.py:43, :47-48 and :365-366), so a sufficiently "
             "small non-zero width can succeed when the fingers close on nothing",
             source="upstream_code", ref="franka_sim/gripper/physics.py:198-204"),
        Fact("homing drives the fingers fully open, blocks until they settle, clears the grasp and stuck state and "
             "always reports success", source="upstream_code", ref="franka_sim/gripper/physics.py:145-154"),
        Fact("move validates the width, drives the fingers and blocks until they settle or the timeout elapses, then "
             "sets is_stuck if they did not settle", source="upstream_code",
             ref="franka_sim/gripper/physics.py:156-168"),
        Fact("get_state returns the summed width, maximum width, grasp flag and temperature from a lock-free snapshot",
             source="upstream_code", ref="franka_sim/gripper/physics.py:222-231"),
        Fact("A width outside 0..max_width raises ValueError, which the gripper server turns into kFail",
             source="upstream_code", ref="franka_sim/gripper/backend.py:37-38"),
        Fact("The upstream physics-hand tests call grasp with epsilon_inner 0.005 m and epsilon_outer 0.005 m",
             source="upstream_code", ref="tests/test_gripper_physics.py:124"),
        Fact("The gripper command methods block until the fingers settle or the settle timeout elapses",
             source="vendor_doc", ref="docs/robot-state.md:280-285"),
        Fact("MujocoFrankaSim is the server's default single-arm physics backend",
             source="upstream_code", ref="franka_sim/server/constants.py:181"),
        Fact("The server builds that scene with the hand attached when gripper physics is enabled",
             source="upstream_code", ref="franka_sim/franka_sim_server.py:300-305"),
        Fact("The physics gripper is FrankaHandPhysics over the server's scene",
             source="upstream_code", ref="franka_sim/franka_sim_server.py:338-343"),
        Fact("build_model compiles the Menagerie FR3 and, with enable_hand, attaches the Menagerie Franka Hand",
             source="upstream_code", ref="franka_sim/mujoco_franka_sim.py:244-251"),
        Fact("$FR3_MJCF overrides the FR3 model path and skips robot_descriptions' network fetch",
             source="upstream_code", ref="franka_sim/mujoco_franka_sim.py:178-184"),
        Fact("$FRANKA_HAND_MJCF overrides the hand model path and skips robot_descriptions' network fetch",
             source="upstream_code", ref="franka_sim/mujoco_franka_sim.py:201-207"),
        Fact("The MuJoCo scene's default physics step is 1 ms", source="upstream_code",
             ref="franka_sim/mujoco_franka_sim.py:51"),
        Fact("run_simulation publishes the finger snapshot, applies the servo and steps while running, one step per "
             "millisecond of wall time", source="upstream_code",
             ref="franka_sim/mujoco_franka_sim.py:1109-1153"),
        Fact("run_simulation advances the scene only while its running flag is set", source="upstream_code",
             ref="franka_sim/mujoco_franka_sim.py:1123"),
        Fact("stop clears the running flag, so run_simulation exits its loop", source="upstream_code",
             ref="franka_sim/mujoco_franka_sim.py:1180-1190"),
        Fact("get_finger_state returns the latest snapshot published by run_simulation", source="upstream_code",
             ref="franka_sim/mujoco_franka_sim.py:796-798"),
        Fact("FrankaHandPhysics drives the scene's finger targets and reads its finger snapshot",
             source="upstream_code", ref="franka_sim/gripper/physics.py:67-73"),
        Fact("FrankaHandPhysics stores the scene it drives as self.sim", source="upstream_code",
             ref="franka_sim/gripper/physics.py:52"),
    ]
    safe_state = ("gripper motion stopped with the fingers driven fully open and the grasp and stuck flags cleared "
                  "(the simulator's stop()); this releases a held object because the simulator reopens instead of "
                  "halting in place")
    #: The served backend is the package fake, not the upstream physics engine.  Its commands are instantaneous and
    #: it has no scene, no object contact and no blocking settle, so it claims only F0.
    fidelity = {
        "engine": "in-memory fake of franka_sim.gripper.physics:FrankaHandPhysics",
        "fidelity_level": "F0",
        "determinism": {"kind": "exact", "seed_control": "none",
                        "notes": "the fake has no randomness; no seed is needed"},
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "none",
        "snapshot_restore": False,
        "gaps": [
            "no physics engine, no finger servo and no contact: width changes instantly and the epsilon band is "
            "applied to an in-memory stall width",
            "the upstream physics backend infers a grasp from the finger DOFs and blocks until they settle; the fake "
            "does neither",
            "commanded speed and force are accepted for signature compatibility and ignored, as the upstream "
            "documents for its own backends",
            "there is no arm, scene, object body or mobile base in the fake; only the Franka Hand is served",
        ],
    }
    #: The real backend is the upstream physics hand over the upstream MuJoCo
    #: scene: the engine, the scene contents and the 1 ms step are the
    #: upstream's own (``franka_sim/mujoco_franka_sim.py:244-251``; the step is
    #: ``DEFAULT_DT`` at ``:51``, assigned to ``self.dt`` at ``:384`` and set on
    #: the compiled model at ``:253`` through the served call at ``:488``), not
    #: the fake's.  The upstream loop is wall-clock paced
    #: (``franka_sim/mujoco_franka_sim.py:1109-1153``; the RTF target is ~1.0,
    #: ``docs/backends.md:61-64``), and the driver runs it only for the duration
    #: of a command (``:1123`` and ``:1180-1190``), so the clock is lockstep at
    #: the package level while the number of steps a command takes still depends
    #: on wall time.  That is why determinism is honestly ``none`` (MHS-005
    #: FID-009).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco: franka_sim.mujoco_franka_sim.MujocoFrankaSim over the Menagerie FR3 v2 and Franka "
                      "Hand MJCF (franka_sim/mujoco_franka_sim.py:169-184, :193-207 and :244-251)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the hand path draws no random numbers, but the upstream physics loop is wall-clock paced "
                         "(franka_sim/mujoco_franka_sim.py:1109-1153) and the settle poll is wall-clock timed "
                         "(franka_sim/gripper/physics.py:131-141), so the number of steps a command runs depends "
                         "on the host and this package claims no replay equality (MHS-005 FID-009).",
            },
            #: 1 ms physics step: DEFAULT_DT (:51) -> self.dt (:384) -> the served build_model call (:488)
            #: -> the compiled model.opt.timestep (:253); one mj_step per loop iteration.
            "timestep_ms": 1.0,
            #: Wall-clock paced to one dt of sim time per dt of real time (:1142-1147); the RTF is ~1.0
            #: when physics keeps up (docs/backends.md:61-64).
            "realtime_factor": 1.0,
            #: The driver starts this loop only in _sim_enter and stops it in _sim_leave, so only commands advance it.
            "clock": "lockstep",
            "reset": "none",
            "snapshot_restore": False,
            "gaps": [
                "The FR3 arm remains under position servo control with `ARM_INITIAL_Q` as its target. The package "
                "exposes hand commands only (franka_sim/mujoco_franka_sim.py:436, :852-856 and :865-872)",
                "The scene has no graspable body. A free-space grasp reports success whenever the measured closing "
                "width falls strictly within the requested epsilon band, including sufficiently small non-zero "
                "requests (docs/robot-state.md:209-210; franka_sim/gripper/physics.py:198-204)",
                "Requested speed and grasp force are ignored. The PD servo computes force per finger and clips it "
                "at ±100 N per finger. Grasp detection uses stall width, and temperature is a fixed stub "
                "(franka_sim/gripper/physics.py:159-160 and :189-196; franka_sim/mujoco_franka_sim.py:74 and "
                ":858-863; docs/robot-state.md:200-204)",
                "the finger actuator is the sim's own PD servo (kp 1000, kd 20, 100 N cap) and the contact model "
                "is MuJoCo's, not the real hand's mechanics (franka_sim/mujoco_franka_sim.py:67-74, :235-237 "
                "and :858-863)",
                "no reset and no snapshot/restore: neither MujocoFrankaSim (franka_sim/mujoco_franka_sim.py:368-1189) nor "
                "FrankaHandPhysics (franka_sim/gripper/physics.py:20-231) defines a reset or a state setter, and the "
                "driver's e-stop only drives the fingers open",
                "Physics runs while at least one native command or e-stop call is in flight. The final caller clears "
                "the loop flag and waits up to five seconds. A receipt issued while another call remains active "
                "has no next-read state-equality guarantee (franka_sim/mujoco_franka_sim.py:1123-1126 and "
                ":1180-1190; driver.py:139-154)",
                "the model was never validated against a physical Franka Hand",
            ],
        },
    }

    def fidelity_for(self, backend=None):
        """The contract of the backend actually opened: the fake's F0 or the sim scene's F1."""
        selected = self.backend if backend is None else backend
        contract = copy.deepcopy(dict(type(self).fidelity))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, dict):
            contract.update(copy.deepcopy(override))
        return contract

    # -- lifecycle ----------------------------------------------------------------------------------------------
    def teardown(self):
        """Stop and join the physics loop this driver started; the fake has no scene."""
        sim = getattr(self.native, "sim", None)
        if sim is None:
            return
        with self._sim_lock:
            self._sim_active = 0
            sim.stop()
            thread = self._sim_thread
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=5.0)
            self._sim_thread = thread if (thread is not None and thread.is_alive()) else None

    # -- reads --------------------------------------------------------------------------------------------------
    @read("width_mm", unit="mm", native_unit="m", description="Summed distance between the two fingers")
    def get_width_mm(self):
        return float(self.native.get_state().width)

    @read("max_width_mm", unit="mm", native_unit="m", description="Maximum finger stroke of the hand")
    def get_max_width_mm(self):
        return float(self.native.get_state().max_width)

    @read("is_grasped", type="boolean", description="True when the last grasp found the object inside the epsilon band")
    def get_is_grasped(self):
        return bool(self.native.get_state().is_grasped)

    @read("is_stuck", type="boolean", description="True when the fingers did not settle within the last move timeout")
    def get_is_stuck(self):
        return bool(self.native.is_stuck)

    @read("temperature_c", unit="Cel", description="Reported hand temperature (a constant stub in the simulator)")
    def get_temperature_c(self):
        return self.native.get_state().temperature

    # -- catalogue capabilities -----------------------------------------------------------------------------------
    @action(cap="cap.manipulation.grasp.v1",
            description="Close the fingers on an object and report the achieved width; a miss completes with grasped false",
            input={"width": Field(unit="mm", native_unit="m",
                                  description="Target grasp width between the fingers",
                                  limit=_stroke_limit())})
    def grasp(self, width):
        scene = self._sim_enter()
        try:
            grasped = self.native.grasp(width, GRASP_EPSILON_INNER_M, GRASP_EPSILON_OUTER_M, GRASP_SPEED_MPS,
                                        GRASP_FORCE_N)
        finally:
            self._sim_leave(scene)
        return {"grasped": bool(grasped), "width_mm": float(self.native.get_state().width) * MM_PER_M}

    @action(cap="cap.manipulation.release.v1",
            description="Open the fingers to a width and report the achieved width",
            input={"open_width": Field(unit="mm", native_unit="m",
                                       description="Target finger opening",
                                       limit=_stroke_limit())})
    def release(self, open_width):
        scene = self._sim_enter()
        try:
            moved = self.native.move(open_width, MOVE_SPEED_MPS)
        finally:
            self._sim_leave(scene)
        if not moved:
            raise DriverFailed("MHS.DEVICE.FAULTED", "the simulator refused to move the fingers")
        return {"released": True, "width_mm": float(self.native.get_state().width) * MM_PER_M}

    # -- extension capabilities (no catalogue class binds robot.gripper) ------------------------------------------
    @action(name="x-cap.barisyazici.hand_home.v1",
            description="Drive the fingers fully open and clear the grasp and stuck state",
            output={"homed": Field("boolean", description="True when homing completed"),
                    "width_mm": Field("number", unit="mm", description="Width after homing")})
    def hand_home(self):
        scene = self._sim_enter()
        try:
            homed = self.native.homing()
        finally:
            self._sim_leave(scene)
        if not homed:
            raise DriverFailed("MHS.DEVICE.FAULTED", "the simulator refused to home the hand")
        return {"homed": True, "width_mm": float(self.native.get_state().width) * MM_PER_M}

    @action(name="x-cap.barisyazici.hand_move.v1",
            description="Drive the fingers to a width and wait until they settle",
            input={"width": Field("number", unit="mm", native_unit="m",
                                  description="Target finger width",
                                  limit=_stroke_limit())},
            output={"moved": Field("boolean", description="True when the move completed"),
                    "width_mm": Field("number", unit="mm", description="Width after the move")})
    def hand_move(self, width):
        scene = self._sim_enter()
        try:
            moved = self.native.move(width, MOVE_SPEED_MPS)
        finally:
            self._sim_leave(scene)
        if not moved:
            raise DriverFailed("MHS.DEVICE.FAULTED", "the simulator refused to move the fingers")
        return {"moved": True, "width_mm": float(self.native.get_state().width) * MM_PER_M}

    @action(name="x-cap.barisyazici.hand_stop.v1", safe_state=True,
            description="Stop the hand by driving the fingers fully open, the simulator's safe state",
            output={"stopped": Field("boolean", description="True when the stop completed"),
                    "width_mm": Field("number", unit="mm", description="Width after the stop")})
    def hand_stop(self):
        scene = self._sim_enter()
        try:
            stopped = self.native.stop()
        finally:
            self._sim_leave(scene)
        if not stopped:
            raise DriverFailed("MHS.DEVICE.FAULTED", "the simulator refused to stop the hand")
        return {"stopped": True, "width_mm": float(self.native.get_state().width) * MM_PER_M}

    # -- safety ---------------------------------------------------------------------------------------------------
    @estop(native="stop")
    def stop(self):
        """The native stop: the runtime latches first, then the fingers are driven fully open."""
        scene = self._sim_enter()
        try:
            self.native.stop()
        finally:
            self._sim_leave(scene)
