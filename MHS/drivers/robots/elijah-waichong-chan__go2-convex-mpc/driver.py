"""OpenMHS driver for gh.elijah-waichong-chan/go2-convex-mpc: the Unitree Go2 MJCF scene as a simulated MuJoCo world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary model, ``models[0]``
(``models/MJCF/go2/scene.xml``), which includes the robot model ``models/MJCF/go2/go2.xml``.  The bridge loads the
scene with the MuJoCo engine, derives ``cap.world.step.v1``'s ``action.ctrl`` from the model's
``actuator_ctrlrange`` (12 motor actuators: a hip, thigh and calf for each of the four legs), writes ``data.ctrl``,
runs ``mj_step`` for ``ticks``, and serves ``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world
state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``,
``seed``).

The device is simulated (R0): there is no hardware backend and no physical Go2 is driven.  The repository's control
stack (convex MPC, gait scheduler, swing-leg controller) is not served; this package is the MuJoCo world, not the
controller.  The model files are read in place from the read-only clone at the pinned commit and are never copied,
imported or installed.

MuJoCo is not installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py).  It reads the same scene and included model for the model shape and integrates a
placeholder motion instead of the engine's physics.  The class-level ``fidelity`` describes that FAKE backend (F0,
kinematic/analytic, no dynamics); ``fidelity_by_backend["sim"]`` is the REAL simulator's complete contract (F1,
``mujoco`` stepping the scene).  Every Fact cites a line of the clone at commit
1c63c6a762779887ab0431fd60db681dede6cb32; the sim contract's comments cite the upstream or SDK bridge line for
each value and say where the clone states nothing.  This package is model-authored and unreviewed: it is checked on
the fake backend only, and nothing here ran the MuJoCo engine or a physical robot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

SCENE = "models/MJCF/go2/scene.xml"
ROBOT = "models/MJCF/go2/go2.xml"
TERRAIN_SCENE = "models/MJCF/go2/scene_terrain.xml"
LOADER = "src/convex_mpc/mujoco_model.py"
DEMO = "examples/ex00_demo.py"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/elijah-waichong-chan/go2-convex-mpc/" + SCENE


class Go2ConvexMPC(MujocoDriver):
    device_id = "go2-convex-mpc"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "Unitree Go2 convex MPC scene (MuJoCo)"
    vendor, model = "elijah-waichong-chan", "Unitree Go2 MJCF scene"
    tags = ["mujoco", "unitree", "go2", "quadruped", "locomotion", "mpc", "simulation", "robot"]
    facts = [
        Fact("The repository implements a convex model predictive controller for the Unitree Go2 quadruped, "
             "including contact-force optimization, centroidal linearized dynamics, Raibert-style foot planning, "
             "swing-leg path generation and MuJoCo simulation", source="vendor_doc", ref="README.md:1-2"),
        Fact("The upstream MuJoCo model class resolves models/MJCF/go2/scene.xml and loads it with "
             "mujoco.MjModel.from_xml_path, then creates its data with mujoco.MjData", source="upstream_code",
             ref=f"{LOADER}:14-21"),
        Fact("The primary scene is the MJCF model 'go2 scene' and includes go2.xml from the same directory",
             source="upstream_code", ref=f"{SCENE}:1-2"),
        Fact("The scene adds a floor plane, two low boxes and a rising row of boxes along the x axis",
             source="upstream_code", ref=f"{SCENE}:19-31"),
        Fact("The robot model is named go2, is compiled in radians with meshdir assets and autolimits, and sets "
             "the elliptic friction cone with impratio 100", source="upstream_code", ref=f"{ROBOT}:1-4"),
        Fact("The quadruped root body base_link is at z=0.445 m and is attached to the world by a freejoint",
             source="upstream_code", ref=f"{ROBOT}:63-68"),
        Fact("The go2 default class gives its motor elements the control range -23.7 to 23.7",
             source="upstream_code", ref=f"{ROBOT}:10"),
        Fact("The knee default class overrides the motor control range to -45.43 to 45.43",
             source="upstream_code", ref=f"{ROBOT}:22-25"),
        Fact("The joint ranges are abduction -1.0472 to 1.0472 rad, front hip -1.5708 to 3.4907 rad, back hip "
             "-0.5236 to 4.5379 rad and knee -2.7227 to -0.83776 rad", source="upstream_code", ref=f"{ROBOT}:9-24"),
        Fact("The actuator block declares 12 motor actuators, one hip, thigh and calf per leg, named in FR, FL, RR "
             "and RL order", source="upstream_code", ref=f"{ROBOT}:222-235"),
        Fact("The model provides a home keyframe with 19 qpos values (a floating base plus 12 joints) and 12 ctrl "
             "values", source="upstream_code", ref=f"{ROBOT}:285-288"),
        Fact("The sensor section declares joint position, velocity and actuator force sensors for all 12 joints, "
             "plus IMU orientation, gyroscope, accelerometer, position and linear velocity at the imu site",
             source="upstream_code", ref=f"{ROBOT}:237-283"),
        Fact("The demos run the simulation at SIM_HZ 1000 with SIM_DT 1/1000 s", source="upstream_code",
             ref=f"{DEMO}:83-85"),
        Fact("The demos assign SIM_DT to model.opt.timestep before the simulation loop", source="upstream_code",
             ref=f"{DEMO}:185-186"),
        Fact("The demo loop advances each physics step with mj_step1, writes the held joint torques through "
             "set_joint_torque, then calls mj_step2", source="upstream_code", ref=f"{DEMO}:311-314"),
        Fact("The model wrapper looks up each leg's hip, thigh and calf actuator ids by name and writes torque[0], "
             "torque[1] and torque[2] to data.ctrl", source="upstream_code", ref=f"{LOADER}:30-39"),
        Fact("set_joint_torque assigns the 12-value torque vector in FL, FR, RL, RR leg order",
             source="upstream_code", ref=f"{LOADER}:41-46"),
        Fact("The second scene, scene_terrain.xml, includes go2.xml and adds two height fields and obstacle "
             "geometry; this package serves the primary scene.xml", source="upstream_code",
             ref=f"{TERRAIN_SCENE}:1-16"),
        Fact("The package requires Python 3.10 or newer below 3.11", source="upstream_code", ref="pyproject.toml:8"),
        Fact("The README recommends Linux for the project and states that other operating systems were not "
             "tested", source="vendor_doc", ref="README.md:67-68"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is this package's pure-Python stand-in for the ``mujoco`` module (fake.py), not MuJoCo.
    #: It parses models/MJCF/go2/scene.xml (which includes go2.xml) for the model shape and actuator ctrlranges and
    #: integrates a placeholder joint motion.  That is kinematic/analytic, so the level is F0 and the gaps must say
    #: that dynamics are absent (FID-041).  The real simulator's complete contract is ``fidelity_by_backend["sim"]``
    #: below; it does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, placeholder joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "fake.py draws no random number: mj_resetData restores fixed zeros and mj_step applies the same "
                     "placeholder first-order update for the same ctrl sequence, so a reset repeats the stand-in "
                     "exactly.  That repeatability is fake.py's, not MuJoCo's; no seed selects a different state.",
        },
        # fake.py `_FALLBACK_TIMESTEP` 0.002 s: a placeholder copy of MuJoCo's library default, used because the
        # served scene and its go2.xml include state no <option timestep> (models/MJCF/go2/go2.xml:4 carries only
        # cone and impratio).  It is the stand-in's step, not an upstream value.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # fake.py implements mj_stateSize/mj_getState/mj_setState, so the bridge's integration checkpoint works on
        # the stand-in; see gaps for what that does not certify.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses "
            "models/MJCF/go2/scene.xml and its go2.xml include for the 19 qpos and 18 dof coordinates, the 12 motor "
            "actuators and their ctrlranges, then moves each actuated hinge a placeholder fraction toward its "
            "control value; it computes no inertias, contacts, friction, actuator or sensor dynamics and never calls "
            "mujoco.mj_step, so no trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture and resolves no contact: the scene's floor and obstacle boxes "
            "(models/MJCF/go2/scene.xml:19-31), the robot's collision geoms (models/MJCF/go2/go2.xml:74-76 and "
            "below) and the model's damping, armature and frictionloss defaults (models/MJCF/go2/go2.xml:7-10) are "
            "not simulated; the free base stays at the stand-in's zero qpos and cannot stand or fall",
            "the served model states no <option timestep> (models/MJCF/go2/go2.xml:4 carries only cone and "
            "impratio), so timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default "
            "(fake.py _FALLBACK_TIMESTEP), not an upstream line",
            "the bridge's reset calls mj_resetData and the stand-in starts every array at zero, while the model's "
            "base_link default is z=0.445 m (models/MJCF/go2/go2.xml:64) and the home keyframe is not applied "
            "(models/MJCF/go2/go2.xml:285-288)",
            "the ctrl vector order is the model actuator order FR, FL, RR, RL (models/MJCF/go2/go2.xml:222-235), "
            "while the upstream set_joint_torque maps the 12-value vector in FL, FR, RL, RR order "
            "(src/convex_mpc/mujoco_model.py:41-46); a client must reorder, and the upstream MPC, gait and leg "
            "controllers are not served",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the stand-in's placeholder "
            "2 ms step only",
            "no rendering, cameras or sensor publication: the model's 36 joint sensors and five IMU sensors "
            "(models/MJCF/go2/go2.xml:237-283) are not exposed; only the bridge's time, qpos, qvel and ctrl state "
            "is published",
            "only the card's primary scene is served; the terrain scene scene_terrain.xml and the URDF description "
            "are not loaded by this package",
            "snapshot_restore uses the stand-in's mj_stateSize/mj_getState/mj_setState; it was not compared with "
            "MuJoCo's integration-state codec",
            "no physical Go2 is modelled or controlled and nothing was validated against the robot; MuJoCo itself "
            "was not installed where the gate ran, so the stand-in was not compared with the engine",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend that ``backends`` does not name (``sim``) leaves ``native`` None, so MujocoBridge
    #: imports the pinned ``mujoco`` library and steps models/MJCF/go2/scene.xml with ``mujoco.mj_step``.  Every
    #: value cites the line that states it (the clone, or the SDK bridge that executes for this backend); where the
    #: clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the clone imports mujoco (src/convex_mpc/mujoco_model.py:1), loads the MJCF with
            # mujoco.MjModel.from_xml_path (:20), creates MjData (:21), and the demos step it with mj_step1/mj_step2
            # (examples/ex00_demo.py:311-314).  The served bridge loads the same scene and steps it with
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:164,170,568).
            "engine": "mujoco",
            # F1: rigid-body dynamics with contacts.  The scene has a floor and obstacle boxes
            # (models/MJCF/go2/scene.xml:19-31); the robot declares collision geoms
            # (models/MJCF/go2/go2.xml:74-76 and below) and twelve direct motor actuators
            # (models/MJCF/go2/go2.xml:222-235).  No actuator, sensor or noise model beyond the MJCF is served, so
            # F2 is not claimed (the jointactuatorfrc sensors declare noise 0.01 at
            # models/MJCF/go2/go2.xml:264-275, but the driver does not read sensordata).
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control or determinism claim: no seed/random call exists on the
                # simulation path.  Initialization sets q_init and model.opt.timestep
                # (examples/ex00_demo.py:180-186) and the loop steps mj_step1/mj_step2 (:311-314) without drawing a
                # random number.  The bridge's reset is mj_resetData + mj_forward
                # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527) and takes no seed; the bridge publishes determinism
                # "none" (:444-460).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for its MuJoCo simulation: its "
                         "initialization (examples/ex00_demo.py:180-186) and step loop (:311-314) call no seed or "
                         "random function. cap.world.reset.v1 accepts a seed for the class contract but the served "
                         "reset restores the model defaults with mj_resetData + mj_forward and does not use it, so "
                         "no seed selects or replays a trajectory. No same-state repeated-hash comparison was run, "
                         "and the clone does not establish determinism of the pinned MuJoCo build, model and options",
            },
            # The pinned source states no physics timestep for the served model: models/MJCF/go2/scene.xml:1-33 has
            # no <option timestep>, the included models/MJCF/go2/go2.xml:4 sets only cone and impratio, and no
            # other loaded line states one.  The demos set model.opt.timestep to SIM_DT = 1/1000 s
            # (examples/ex00_demo.py:83-85 and :185-186), but the bridge loads the raw scene and does not run that
            # loop.  timestep_ms is 0 because no pinned line states the step, and the bridge reports the effective
            # model.opt.timestep in the world state (MHS/sdk/src/mhs/bridge/mujoco.py:179-181,496).
            "timestep_ms": 0.0,
            # The physics loop runs without a sleep (examples/ex00_demo.py:222-314); the only wall-clock pacing in
            # the clone is the separate replay viewer's REALTIME_FACTOR = 1 and time.sleep
            # (examples/ex00_demo.py:43-45; src/convex_mpc/mujoco_model.py:112-118), which this backend does not
            # serve.  The bridge's step loop calls mj_step with no sleep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569), so realtime_factor 0.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step (examples/ex00_demo.py:311-314;
            # MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the clone declares no independent clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the full
            # model defaults (time, qpos, qvel, ctrl).  The upstream demo instead writes an initial pinocchio pose
            # with update_with_q_pin (examples/ex00_demo.py:180-183) and has no reset command.
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:500-508,784-800).  The clone
            # states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mujoco.mj_step integrates the MJCF's rigid bodies and contacts "
                "(models/MJCF/go2/scene.xml:19-31; models/MJCF/go2/go2.xml:74-76 and below; "
                "examples/ex00_demo.py:311-314). The driver serves raw action.ctrl; the upstream MPC, gait "
                "scheduler, leg controller and torque saturation (README.md:1-2; examples/ex00_demo.py:303-314) "
                "are not served, and no actuator, sensor or noise model beyond the MJCF is claimed, so F2 is not "
                "claimed",
                "the pinned source does not state the physics timestep of the served model: models/MJCF/go2/"
                "scene.xml:1-33 has no <option timestep>, the included models/MJCF/go2/go2.xml:4 sets only cone and "
                "impratio, and no other loaded line states one. The upstream demos set model.opt.timestep to "
                "SIM_DT = 1/1000 s (examples/ex00_demo.py:83-85 and :185-186) and run the control loop every "
                "CTRL_DECIM = SIM_HZ // CTRL_HZ = 5 physics steps (examples/ex00_demo.py:88-96 and :226), but the "
                "bridge loads the raw scene, does not run that loop, and issues one mj_step per tick; timestep_ms "
                "is 0 because no pinned line states the step, and the bridge reports the effective "
                "model.opt.timestep in the world state",
                "the clone states no seed control or determinism claim; its initialization and step loop "
                "(examples/ex00_demo.py:180-186 and :311-314) draw no random number, and the served reset restores "
                "the model defaults with mj_resetData/mj_forward and takes no seed that changes a trajectory; no "
                "same-state repeated-hash comparison was run",
                "the bridge's reset is mj_resetData + mj_forward and starts from the model defaults; the upstream "
                "demo writes an initial pose through update_with_q_pin (examples/ex00_demo.py:180-183), and the "
                "model's home keyframe (models/MJCF/go2/go2.xml:285-288) is not applied",
                "the bridge's ctrl vector order is the model actuator order FR, FL, RR, RL "
                "(models/MJCF/go2/go2.xml:222-235), while the upstream set_joint_torque maps the 12-value vector in "
                "FL, FR, RL, RR order (src/convex_mpc/mujoco_model.py:41-46); a client must reorder",
                "no wall-clock pacing in the served backend: the physics loop does not sleep "
                "(examples/ex00_demo.py:222-314), the only pacing in the clone is the separate replay viewer's "
                "REALTIME_FACTOR = 1 and time.sleep (examples/ex00_demo.py:43-45; "
                "src/convex_mpc/mujoco_model.py:112-118), which is not served, and the bridge calls mj_step in a "
                "loop with no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569)",
                "no rendering, camera or sensor publication: the model's joint and IMU sensors and the "
                "jointactuatorfrc noise (models/MJCF/go2/go2.xml:237-283, noise 0.01 at "
                "models/MJCF/go2/go2.xml:264-275) are not read or exposed; the bridge publishes only its world "
                "state (time, qpos, qvel, ctrl, tick, timestep_ms, seed and the native checkpoint), not the "
                "model's sensor data",
                "only the card's primary scene is served; the terrain scene scene_terrain.xml and the URDF "
                "description are not loaded by this package",
                "snapshot/restore is the SDK bridge's MuJoCo integration-state codec (sim.lock.json resolves "
                "mujoco==3.17.0), not an upstream feature; it does not certify callbacks, plugins, RNG or hardware "
                "fidelity",
                "no physical Go2 is modelled or controlled and no physical device was compared, so F3 is not "
                "claimed; the fake backend is the separate F0 stand-in (fake.py) and was not compared with this "
                "simulator",
            ],
        },
    }
