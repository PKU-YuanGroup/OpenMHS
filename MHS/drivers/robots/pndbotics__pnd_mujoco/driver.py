"""OpenMHS driver for gh.pndbotics/pnd_mujoco: the Adam-Lite scene as a MuJoCo world (a MuJoCo family driver).

``pnd_mujoco`` is a MuJoCo-based simulator for the PNDbotics Adam humanoids: ``simulate_python`` loads an MJCF scene
from ``pnd_robots`` and steps it with ``mujoco.mj_step`` (README.md:24-26, simulate_python/pnd_mujoco.py:16 and :74).
A ``MujocoDriver`` is configuration only: ``model_path`` names the card's main scene (``models[0]``,
``pnd_robots/adam_lite/scene.xml``) and the bridge derives the whole contract from the model it loads.  The step
action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (23 motor actuators: 12 leg, 3
waist and 4 per arm), and the world state is the full integration state of the model plus the tick.  The reset
restores the model defaults (``mj_resetData`` + ``mj_forward``).

The device is simulated (R0): there is no hardware backend and no operator-supplied bound.  The gate cannot install
MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the
same scene and robot file for the model shape (joint dimensions, actuator count, control ranges, timestep) but its
integration is a placeholder, not MuJoCo's physics, so the class-level ``fidelity`` is the fake's F0 contract.  A
backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same file;
``fidelity_by_backend["sim"]`` is that real simulator's complete F1 contract.  ``sim.lock.json`` records a run of
that backend on linux/arm64; notes that say the simulator was not run are historical.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of that clone.  This package is model-authored and unreviewed: it is
checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "pnd_robots/adam_lite/scene.xml"
ROBOT = "pnd_robots/adam_lite/adam_lite.xml"
SIMULATOR = "simulate_python/pnd_mujoco.py"
CONFIG = "simulate_python/config.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/pndbotics/pnd_mujoco/" + SCENE


class AdamLite(MujocoDriver):
    device_id = "adam_lite"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "PNDbotics Adam-Lite humanoid (MuJoCo scene)"
    vendor, model = "PNDbotics", "Adam-Lite"
    tags = ["adam", "adam-lite", "humanoid", "mujoco", "pndbotics", "robot", "simulation"]
    facts = [
        Fact("The repository has a simulator in simulate_python, implemented on pnd_sdk_python and mujoco, and the "
             "MJCF description files of the supported robots in pnd_robots", source="vendor_doc", ref="README.md:24-26"),
        Fact("The simulator loads the scene named by config.ROBOT_SCENE with mujoco.MjModel.from_xml_path",
             source="upstream_code", ref=f"{SIMULATOR}:16"),
        Fact("config.py composes ROBOT_SCENE from ROBOT, whose default is adam_u_omnipicker; adam_lite, adam_pro and "
             "adam_sp are the other listed names", source="upstream_code", ref=f"{CONFIG}:1-2"),
        Fact("config.py sets SIMULATE_DT to 0.001 s", source="upstream_code", ref=f"{CONFIG}:21"),
        Fact("The simulator overwrites model.opt.timestep with config.SIMULATE_DT", source="upstream_code",
             ref=f"{SIMULATOR}:36"),
        Fact("The simulator advances the world with mujoco.mj_step in its physics loop", source="upstream_code",
             ref=f"{SIMULATOR}:74"),
        Fact("The card's main model is the MJCF scene pnd_robots/adam_lite/scene.xml, whose root element is "
             "<mujoco model=\"adam_lite scene\">", source="upstream_code", ref=f"{SCENE}:1"),
        Fact("The scene includes the robot model adam_lite.xml and sets the option timestep to 0.001 s",
             source="upstream_code", ref=f"{SCENE}:2-18"),
        Fact("The robot model is rooted at <mujoco model=\"adam_lite\">", source="upstream_code", ref=f"{ROBOT}:1"),
        Fact("The robot's base is a free joint named floating_joint, so the model has a floating base (7 qpos and 6 "
             "qvel values) before the 23 hinge joints", source="upstream_code", ref=f"{ROBOT}:100"),
        Fact("The model defines 23 <motor> actuators: 12 leg, 3 waist and 4 per arm; the two wristYaw motors are "
             "commented out", source="upstream_code", ref=f"{ROBOT}:294-319"),
        Fact("The leg motor control ranges are hipPitch and kneePitch +-230, hipRoll +-160, hipYaw +-105, "
             "anklePitch +-40 and ankleRoll +-12", source="upstream_code", ref=f"{ROBOT}:295-306"),
        Fact("The waist motor control ranges are +-110, the shoulder ranges +-65 and the elbow ranges +-30",
             source="upstream_code", ref=f"{ROBOT}:307-318"),
        Fact("The model defines joint position, joint velocity and joint actuator force sensors for the actuated "
             "joints, plus an IMU at site imu (frame quaternion, gyro, accelerometer, frame position and linear "
             "velocity)", source="upstream_code", ref=f"{ROBOT}:321-405"),
        Fact("The README advertises MuJoCo 3.2.0 and Python 3.8 or newer", source="vendor_doc",
             ref="README.md:12-13"),
        Fact("The simulator creates the model and its MjData once at import and does not reset or recreate them",
             source="upstream_code", ref=f"{SIMULATOR}:16-17"),
        Fact("The physics loop calls mujoco.mj_step once per iteration and then sleeps the remainder of the "
             "1 ms timestep, so the upstream's own loop targets wall-clock real time", source="upstream_code",
             ref=f"{SIMULATOR}:64-82"),
        Fact("The simulator has no seed argument and calls no seeding or random function; its loop only applies the "
             "elastic band force, steps the world and sleeps", source="upstream_code", ref=f"{SIMULATOR}:41-82"),
        Fact("The scene's worldbody contains a plane floor geom named floor, so the model has a contact surface "
             "for MuJoCo's rigid-body collisions", source="upstream_code", ref=f"{SCENE}:14-16"),
        Fact("The robot model gives the pelvis a collision capsule beside its visual meshes", source="upstream_code",
             ref=f"{ROBOT}:104"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (FID-002, FID-005; driver-authoring.md, the fidelity_by_backend paragraph).  The
    #: stand-in in fake.py is not MuJoCo and its integration is a placeholder, so the level is F0 (05-fidelity.md
    #: FID-041) and the gaps name the dynamics it leaves out.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (placeholder first-order hinge motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "the stand-in makes no random draw and has no seed control; cap.world.reset.v1 restores its "
                     "zero data without using the reset seed, and its placeholder motion is not the engine's physics",
        },
        #: 1.0 ms copies the scene's option timestep 0.001 s (pnd_robots/adam_lite/scene.xml:18), which the
        #: stand-in reads (fake.py:140-148) and steps (fake.py:187-202).  It is a placeholder integration step of
        #: the stand-in, not MuJoCo's integrator.
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo: it reads the "
            "scene for the joint dimensions, the actuator count, the control ranges and the 1 ms timestep, but it "
            "integrates a placeholder first-order motion of each actuated hinge and applies no gravity, contact, "
            "equality, tendon or muscle model",
            "no mesh or texture of the asset directories is loaded by the stand-in, and no collision or visual "
            "geometry is resolved",
            "the stand-in has no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile: time, qpos, qvel, ctrl and actuator activation are restored, not MuJoCo's full integration "
            "state",
            "no wall-clock pacing: realtime_factor 0, so ticks advance simulated time by timestep_ms only",
            "MuJoCo itself was not importable where the gate ran, so no trajectory of this package was compared "
            "with the real engine; the upstream simulator's viewer, elastic hoist, joystick and DDS/ROS2 bridges "
            "are not modelled either",
            "no physical Adam-Lite robot is modelled by this driver and nothing was validated against the hardware",
        ],
    }
    #: The sim backend's complete contract, served by the real ``mujoco`` module through the family's MuJoCo
    #: factory.  Engine: the upstream imports ``mujoco`` (simulate_python/pnd_mujoco.py:2), loads the scene with
    #: ``mujoco.MjModel.from_xml_path`` (:16) and steps it with ``mujoco.mj_step`` (:74); the model is the card's
    #: ``models[0]``, pnd_robots/adam_lite/scene.xml.  Level F1: rigid-body dynamics with contacts; the scene has a
    #: plane floor (scene.xml:16) and the robot has a collision capsule (adam_lite.xml:104), so MuJoCo resolves
    #: contacts.  Determinism none: the upstream has no seed argument and calls no seeding or random function
    #: (pnd_mujoco.py:41-82), and the MuJoCo bridge reports 'none' for mj_step and its reset takes no seed (the
    #: seed input is recorded, not used).  timestep_ms 1.0: config.py:21 sets SIMULATE_DT = 0.001 and
    #: pnd_mujoco.py:36 assigns it to model.opt.timestep; one tick is one mj_step (pnd_mujoco.py:74), with no
    #: frame skip.  realtime_factor 0 and clock lockstep: the upstream's own loop steps once per iteration and
    #: sleeps the rest of the timestep (pnd_mujoco.py:64-82), so that loop targets 1x; the served sim backend is
    #: the MuJoCo bridge, which advances only on cap.world.step.v1 and does not sleep.  reset full: the upstream
    #: states no reset, and the bridge restores the model defaults with mj_resetData + mj_forward.
    #: snapshot_restore true: the bridge serves mj_getState/mj_setState (integration profile), not an upstream
    #: method.  The gaps below are the sim backend's, not the fake's.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:adam_lite",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream takes no seed and calls no seeding function: it creates MjData from the "
                         "model defaults (simulate_python/pnd_mujoco.py:16-17) and its loop "
                         "(simulate_python/pnd_mujoco.py:41-82) has no seed argument; cap.world.reset.v1 restores "
                         "the model defaults with mj_resetData and takes no seed, and the MuJoCo bridge reports "
                         "determinism 'none' for mj_step",
            },
            #: 0.001 s: simulate_python/config.py:21, assigned to model.opt.timestep at
            #: simulate_python/pnd_mujoco.py:36.  One tick is one mujoco.mj_step (pnd_mujoco.py:74), no frame skip.
            "timestep_ms": 1.0,
            #: The upstream loop sleeps the rest of each 1 ms timestep (pnd_mujoco.py:64-82), so it targets 1x.
            #: The served backend is the MuJoCo bridge, which advances only on step and does not sleep; hence 0.
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: the scene's plane floor (pnd_robots/adam_lite/scene.xml:16) "
                "and the robot's collision geoms (pnd_robots/adam_lite/adam_lite.xml:104) are resolved by "
                "mujoco.mj_step (simulate_python/pnd_mujoco.py:74), but actuator, sensor and noise dynamics are not "
                "claimed beyond the model's direct <motor> controls (adam_lite.xml:294-319) and its sensors "
                "(adam_lite.xml:321-405); contact parameters are the MJCF defaults and were not measured on a device",
                "the served sim backend is the MuJoCo engine over the model, not the upstream viewer/DDS loop: "
                "upstream steps once per iteration and sleeps the rest of SIMULATE_DT "
                "(simulate_python/pnd_mujoco.py:64-82) with SIMULATE_DT 0.001 s (simulate_python/config.py:21), so "
                "its own loop targets 1x; the bridge advances only on cap.world.step.v1 and does not pace "
                "(realtime_factor 0, clock lockstep)",
                "the upstream states no seed, RNG or seeding call: it creates MjData from the model "
                "(simulate_python/pnd_mujoco.py:16-17) and its loop (simulate_python/pnd_mujoco.py:41-82) has no "
                "seed argument, so determinism is none and cap.world.reset.v1's seed input is recorded but not used",
                "the upstream states no reset, snapshot or restore entry point: MjData is created once "
                "(simulate_python/pnd_mujoco.py:16-17) and the loop only steps "
                "(simulate_python/pnd_mujoco.py:64-82); the served reset is the MuJoCo bridge's mj_resetData + "
                "mj_forward and the served snapshot/restore is its mj_getState/mj_setState integration profile, "
                "not an upstream method, and neither certifies callbacks, plugins or RNG",
                "the upstream viewer, elastic hoist, joystick and DDS/ROS2 bridges "
                "(simulate_python/pnd_mujoco.py:5-11, :21-33, :45-62, :85-90) are not part of this driver, so the "
                "served control is only data.ctrl and the state is qpos/qvel/ctrl/time, not the pnd_sdk_python or "
                "ROS 2 topic layer",
                "the upstream loads the scene named by config.ROBOT_SCENE, whose default is adam_u_omnipicker "
                "(simulate_python/config.py:1-2); this package serves models[0], "
                "pnd_robots/adam_lite/scene.xml, with no XML, mesh or physics edits, and the other four card scenes "
                "are not served",
                "no physical Adam-Lite robot is modelled and nothing was validated against the hardware: F3 is not "
                "claimed; MuJoCo itself was not importable where the fake gate ran, so no trajectory of this "
                "package was compared with the real engine",
            ],
        },
    }
