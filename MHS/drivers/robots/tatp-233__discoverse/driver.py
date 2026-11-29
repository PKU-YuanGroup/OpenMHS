"""OpenMHS driver for gh.tatp-233/discoverse: the MMK2 floor scene as a simulated MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's MJCF scene ``models/mjcf/mmk2_floor.xml``
(the card's ``models[1]``; ``models[0]`` is not well-formed XML at line 37, so it cannot be loaded by a standard XML
parser).  The scene includes ``mobile_chassis/mmk2/mmk2_options.xml`` and ``mmk2_dependencies.xml`` and the mobile
base, lift, head, two six-joint arms and two grippers from ``mobile_chassis/mmk2/mmk2.xml`` and
``mmk2_control.xml``: 28 qpos, 27 dof and 19 actuators.  The bridge loads the scene with the MuJoCo engine, derives
``cap.world.step.v1``'s ``action.ctrl`` from the model's ``actuator_ctrlrange``, writes ``data.ctrl``, runs
``mj_step`` for ``ticks``, and serves ``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.

The device is simulated (R0): there is no hardware backend and no physical MMK2 is driven.  The scene and its
includes are read in place from the read-only clone at the pinned commit and are not copied into this package.
MuJoCo is not installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py), which reads the same scene for the joint dimensions and control ranges and integrates
a placeholder motion instead of the engine's physics.  The class-level ``fidelity`` is that stand-in's F0 contract;
``fidelity_by_backend["sim"]`` is the real MuJoCo contract (the engine loads the same scene and steps it with
``mujoco.mj_step``).  The ``gaps`` of each contract state every difference.

Every Fact cites a line of the clone at commit d67f47c084aba0e0cf422a8725235f8b9238655a.  The card's five entry
symbols are real-robot policy environments (``AIRBOTMMK2Env`` / ``AIRBOTPlayWithCameraEnv``); they are confirmed in
the clone and are not imported or run.  This family serves the MJCF scene.  This package is model-authored and
unreviewed: it is checked on the fake backend only, and nothing here ran the MuJoCo engine or a physical robot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "models/mjcf/mmk2_floor.xml"
OPTIONS = "models/mjcf/mobile_chassis/mmk2/mmk2_options.xml"
DEPENDENCIES = "models/mjcf/mobile_chassis/mmk2/mmk2_dependencies.xml"
CONTROL = "models/mjcf/mobile_chassis/mmk2/mmk2_control.xml"
SENSOR = "models/mjcf/mobile_chassis/mmk2/mmk2_sensor.xml"
ARM = "models/mjcf/manipulator/airbot_play/airbot_play_dependencies.xml"
BASE = "discoverse/robots_env/mmk2_base.py"
SIMULATOR = "discoverse/envs/simulator.py"
#: The card's models[1] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/tatp-233/discoverse/" + SCENE


class MMK2(MujocoDriver):
    device_id = "mmk2-floor"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "MMK2 mobile manipulator floor scene (MuJoCo)"
    vendor, model = "TATP-233 / DISCOVERSE", "MMK2 floor scene"
    tags = ["mujoco", "discoverse", "mmk2", "mobile manipulator", "dual arm", "simulation"]
    facts = [
        Fact("The core installation includes MuJoCo, OpenCV and NumPy", source="vendor_doc", ref="README.md:64"),
        Fact("The project requires Python 3.8 or newer", source="upstream_code", ref="pyproject.toml:10"),
        Fact("The package declares mujoco 3.2.0 or newer as a core dependency", source="upstream_code",
             ref="pyproject.toml:40"),
        Fact("MMK2Cfg names the MJCF scene mjcf/mmk2_floor.xml", source="upstream_code", ref=f"{BASE}:8"),
        Fact("MMK2Cfg sets the timestep to 0.0025 s and the decimation to 4", source="upstream_code",
             ref=f"{BASE}:9-10"),
        Fact("MMK2Base declares 28 qpos and 19 control values for the scene", source="upstream_code",
             ref=f"{BASE}:60-61"),
        Fact("MMK2Cfg's init_state gives the base position and orientation and zero positions for the slide, head, "
             "arm and gripper joints", source="upstream_code", ref=f"{BASE}:18-27"),
        Fact("MMK2Base.resetState sets the configured init pose and ctrl after mj_resetData", source="upstream_code",
             ref=f"{BASE}:186-190"),
        Fact("MMK2Base.updateControl clips the action to the actuator ctrlrange", source="upstream_code",
             ref=f"{BASE}:192-193"),
        Fact("MMK2Base.getObservation publishes images, depth, joint positions and the base pose (position and "
             "orientation)", source="upstream_code", ref=f"{BASE}:198-209"),
        Fact("SimulatorBase copies config.timestep onto model.opt.timestep after loading the model",
             source="upstream_code", ref=f"{SIMULATOR}:220"),
        Fact("SimulatorBase sets delta_t to the model timestep times the decimation", source="upstream_code",
             ref=f"{SIMULATOR}:88-89"),
        Fact("SimulatorBase.step runs updateControl and mj_step decimation times per call", source="upstream_code",
             ref=f"{SIMULATOR}:639-642"),
        Fact("SimulatorBase.resetState calls mj_resetData and mj_forward", source="upstream_code",
             ref=f"{SIMULATOR}:555-557"),
        Fact("SimulatorBase.reset takes no seed", source="upstream_code", ref=f"{SIMULATOR}:601-606"),
        Fact("SimulatorBase.step takes only an action", source="upstream_code", ref=f"{SIMULATOR}:639"),
        Fact("The only wall-clock sleep in SimulatorBase is the render loop's config.sync wait", source="upstream_code",
             ref=f"{SIMULATOR}:425-430"),
        Fact("The scene is the MJCF model named mmk2", source="upstream_code", ref=f"{SCENE}:1"),
        Fact("The scene includes mmk2_options.xml and mmk2_dependencies.xml", source="upstream_code",
             ref=f"{SCENE}:3-4"),
        Fact("The scene adds a plane geom named floor", source="upstream_code", ref=f"{SCENE}:22"),
        Fact("The scene attaches a body named mmk2 to the world with an unnamed free joint", source="upstream_code",
             ref=f"{SCENE}:23-24"),
        Fact("The scene includes mobile_chassis/mmk2/mmk2.xml inside that body", source="upstream_code",
             ref=f"{SCENE}:25"),
        Fact("The scene's actuator section includes mmk2_control.xml", source="upstream_code", ref=f"{SCENE}:29-30"),
        Fact("The scene's sensor section includes mmk2_sensor.xml", source="upstream_code", ref=f"{SCENE}:33-34"),
        Fact("The scene has a home keyframe with 28 qpos values", source="upstream_code", ref=f"{SCENE}:37-38"),
        Fact("The included options set the RK4 integrator and the Newton solver and state no timestep",
             source="upstream_code", ref=f"{OPTIONS}:2"),
        Fact("The dependencies include the Airbot Play dependency file", source="upstream_code",
             ref=f"{DEPENDENCIES}:3"),
        Fact("The slide_joint default gives the lift the joint range -0.04 to 0.87 m and the position actuator the "
             "same ctrlrange with kp 50000", source="upstream_code", ref=f"{DEPENDENCIES}:6-8"),
        Fact("The head yaw joint range is -0.5 to 0.5 rad and the head pitch joint range is -1.18 to 0.16 rad, "
             "with matching position ctrlranges", source="upstream_code", ref=f"{DEPENDENCIES}:10-16"),
        Fact("The wheel default gives both wheel motors the ctrlrange and forcerange -35 to 35", source="upstream_code",
             ref=f"{DEPENDENCIES}:18-20"),
        Fact("The control fragment declares two wheel motors, the lift, head yaw and head pitch, and seven position "
             "actuators per arm", source="upstream_code", ref=f"{CONTROL}:3-24"),
        Fact("The two gripper position actuators have the ctrlrange 0 to 1", source="upstream_code",
             ref=f"{CONTROL}:16-24"),
        Fact("The Airbot Play joint ctrlranges are joint1 -3.151 to 2.089, joint2 -2.963 to 0.181, joint3 -0.094 to "
             "3.161, joint4 -3.012 to 3.012, joint5 -1.859 to 1.859 and joint6 -3.017 to 3.017 rad",
             source="upstream_code", ref=f"{ARM}:11-33"),
        Fact("The sensor fragment publishes joint positions, tendon positions, joint velocities and tendon "
             "velocities for the controlled joints", source="upstream_code", ref=f"{SENSOR}:3-40"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it parses the scene
    #: for the dimensions and control ranges but integrates a placeholder first-order motion, so it has no rigid-body
    #: dynamics and cannot claim the model's F1.  The real simulator's contract is ``fidelity_by_backend["sim"]``.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores its zero state and mj_step applies "
                     "the same first-order update for the same ctrl sequence, so a run repeats exactly. The bridge's "
                     "reset accepts a seed for the class contract but does not use it. That repeatability is the "
                     "placeholder in fake.py, not MuJoCo's mj_step (discoverse/envs/simulator.py:642)",
        },
        # fake.py reads the scene's options and falls back to 0.002 s because the served model states no timestep
        # (models/mjcf/mobile_chassis/mmk2/mmk2_options.xml:2); that is placeholder test data, not a model value.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "scene and its includes for the 28 qpos, 27 dof, 19 actuators and their control ranges, then moves each "
            "actuated joint toward its control value; it computes no inertias, contacts, tendons, equalities or "
            "actuator and sensor dynamics, so no trajectory here is a MuJoCo result",
            "the meshes and textures are not loaded by the stand-in; no contact, equality, tendon, sensor or camera "
            "is resolved, so the scene's floor (models/mjcf/mmk2_floor.xml:22) is not part of its state",
            "the model file states no <option timestep> (models/mjcf/mobile_chassis/mmk2/mmk2_options.xml:2); the "
            "stand-in falls back to 2.0 ms as placeholder test data, not a value the model states.  MMK2Cfg sets "
            "0.0025 s and decimation 4 (discoverse/robots_env/mmk2_base.py:9-10); this package does not apply that "
            "configuration",
            "the bridge's reset calls mj_resetData and starts from the model defaults, not from the upstream "
            "init_state (discoverse/robots_env/mmk2_base.py:18-27 and :186-190) or the home keyframe of "
            "models/mjcf/mmk2_floor.xml:37-38; a client that wants a pose must send its ctrl and step",
            "the upstream step applies the action for decimation=4 substeps (discoverse/robots_env/mmk2_base.py:10 "
            "and discoverse/envs/simulator.py:639-642); the bridge applies ctrl at every tick with no decimation, so "
            "one bridge tick is one placeholder fake step, not one upstream step",
            "the upstream updateControl path clips a control to the actuator ctrlrange "
            "(discoverse/robots_env/mmk2_base.py:192-193); the bridge refuses an out-of-range ctrl before writing it, "
            "which is the safer direction but a different contract",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the placeholder timestep only",
            "no rendering, cameras or sensor publication: the 19 joint sensors are not exposed as an observation, "
            "only the bridge's time, qpos, qvel and ctrl state is",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the model is a simulation asset for the MMK2: no physical robot is modelled or controlled and nothing "
            "here was validated against the hardware or compared with the real engine",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend ``backends`` does not name (``sim``) leaves ``native`` None, so the MujocoBridge
    #: imports the real ``mujoco`` library, loads models/mjcf/mmk2_floor.xml with MjModel.from_xml_path and steps
    #: it with mujoco.mj_step.  The upstream SimulatorBase loads the same class of MJCF and steps it the same way
    #: (discoverse/envs/simulator.py:12, :215-220 and :639-642).  Each value cites the upstream line that states it;
    #: where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the library the upstream imports and steps (discoverse/envs/simulator.py:12 and :642);
            # the served bridge imports the same library (MHS/sdk/src/mhs/bridge/mujoco.py:142) and calls
            # mujoco.mj_step (mujoco.py:568).  The package declares mujoco>=3.2.0 as a core dependency
            # (pyproject.toml:40).
            "engine": "mujoco:mmk2_floor (mujoco.mj_step on models/mjcf/mmk2_floor.xml)",
            # F1: mj_step integrates the MMK2 rigid bodies, the floor plane (models/mjcf/mmk2_floor.xml:22) and
            # their contacts; the model's 19 actuators (models/mjcf/mobile_chassis/mmk2/mmk2_control.xml:3-24)
            # apply the position and motor gains and control ranges the XML states.  Not F2: the contract
            # declares no sensor or noise model and the bridge exposes only time, qpos, qvel, ctrl and its
            # checkpoint; the sensors (models/mjcf/mobile_chassis/mmk2/mmk2_sensor.xml:3-75) are declared but
            # not read by the bridge.
            "fidelity_level": "F1",
            "determinism": {
                # The upstream states no determinism claim or seed control: reset takes no seed
                # (discoverse/envs/simulator.py:601-606) and step takes only an action (:639), and neither path
                # draws a random number.  The served reset ignores cap.world.reset.v1's seed, and the SDK bridge
                # publishes determinism none for its step and reset (MHS/sdk/src/mhs/bridge/mujoco.py:444-445).
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned upstream states no determinism claim or seed control for the MJCF physics: "
                         "reset() takes no seed (discoverse/envs/simulator.py:601-606) and step(action=None) takes "
                         "only an action (:639); updateControl and mj_step (:640-642) and resetState (:555-557) "
                         "draw no random number. The served reset restores the model defaults with mj_resetData + "
                         "mj_forward and ignores cap.world.reset.v1's seed, so no seed selects or replays a "
                         "trajectory; the SDK bridge also publishes determinism none for its step and reset "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445). No same-state repeated-hash comparison was "
                         "run, so bit-identical replay is not established",
            },
            # The pinned source states no physics timestep for the served model: models/mjcf/mmk2_floor.xml and
            # its nine includes contain no <option timestep>, and the only <option> element names the RK4
            # integrator and the Newton solver (models/mjcf/mobile_chassis/mmk2/mmk2_options.xml:2).  The bridge
            # reads the compiled model.opt.timestep at run time (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and
            # reports it in the world state, so no source line fixes a number here; 0 marks that the source
            # states none (see the gap).  The upstream MMK2Cfg sets 0.0025 s and decimation 4
            # (discoverse/robots_env/mmk2_base.py:9-10), SimulatorBase copies the timestep onto the model
            # (discoverse/envs/simulator.py:220) and steps four substeps (:639-642); this package applies neither.
            "timestep_ms": 0.0,
            # The served backend is the bridge's lockstep step loop, which never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569).  The only wall-clock sleep in the upstream is the
            # render loop's config.sync wait (discoverse/envs/simulator.py:425-430), which this backend does not
            # run.
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step, as it advances in the upstream step loop
            # (discoverse/envs/simulator.py:639-642); the bridge calls mj_step in its step loop and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569).
            "clock": "lockstep",
            # The served reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527) and
            # restores the model defaults.  The upstream MMK2Base.resetState sets the configured init pose and
            # ctrl after mj_resetData (discoverse/robots_env/mmk2_base.py:186-190); for the pinned MMK2Cfg those
            # values are the same all-zero pose and zero ctrl as the model defaults, so the initial state
            # matches (see gaps).
            "reset": "full",
            # The real mujoco module provides mj_getState/mj_setState/mj_stateSize, so the bridge restores
            # mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and :785-812).  The clone states
            # nothing about snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts only: mujoco.mj_step (discoverse/envs/simulator.py:642) "
                "integrates the MMK2 bodies, the floor plane (models/mjcf/mmk2_floor.xml:22) and their contacts; "
                "the model's 19 actuators (models/mjcf/mobile_chassis/mmk2/mmk2_control.xml:3-24) apply the "
                "position and motor gains and control ranges the XML states.  The contact parameters and the "
                "actuator gains and force ranges are the model file's (models/mjcf/manipulator/airbot_play/"
                "airbot_play_dependencies.xml:9-33 and models/mjcf/mobile_chassis/mmk2/mmk2_dependencies.xml:6-20 "
                "and models/mjcf/mobile_chassis/mmk2/mmk2_control.xml:3-24); they were not measured against a "
                "physical MMK2.  The contract declares no sensor or noise model and the bridge exposes only time, "
                "qpos, qvel, ctrl and its checkpoint, so F2 is not claimed; the sensor fragment "
                "(models/mjcf/mobile_chassis/mmk2/mmk2_sensor.xml:3-75) is declared but not read",
                "the pinned source does not state the physics timestep of the served model: the scene "
                "models/mjcf/mmk2_floor.xml and every include of its tree (mmk2_options.xml:2, "
                "mmk2_dependencies.xml:1-69, mmk2.xml:1-67, head.xml, arm_left.xml, arm_right.xml, "
                "mmk2_control.xml:1-26, mmk2_sensor.xml:1-75 and "
                "models/mjcf/manipulator/airbot_play/airbot_play_dependencies.xml:1-69) contain no <option "
                "timestep>; the only <option> element names the RK4 integrator and the Newton solver "
                "(models/mjcf/mobile_chassis/mmk2/mmk2_options.xml:2).  The SDK bridge reads the compiled "
                "model.opt.timestep at run time (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and reports it in the "
                "world state, so the effective step is the engine's, not a number this contract can cite; "
                "timestep_ms is 0 to mark that the pinned source states none.  MMK2Cfg sets 0.0025 s and "
                "decimation 4 (discoverse/robots_env/mmk2_base.py:9-10), SimulatorBase copies the timestep onto "
                "the model (discoverse/envs/simulator.py:220) and steps four substeps (:639-642); this driver "
                "loads the model directly and applies neither, so one bridge tick is one mj_step, not one "
                "upstream 10 ms control step",
                "the served reset is mj_resetData + mj_forward and restores the model defaults; it does not read "
                "MMK2Cfg.init_state or the home keyframe (models/mjcf/mmk2_floor.xml:37-38).  For the pinned "
                "MMK2Cfg the configured init pose and ctrl (discoverse/robots_env/mmk2_base.py:18-27 and :186-190) "
                "are the same all-zero pose and zero ctrl as the model defaults, so the initial state matches; a "
                "different init_state would not be applied",
                "the upstream updateControl path clips a control to the actuator ctrlrange "
                "(discoverse/robots_env/mmk2_base.py:192-193); the bridge refuses an out-of-range ctrl before "
                "writing it, which is the safer direction but a different contract",
                "the pinned upstream states no determinism claim or seed control: reset takes no seed "
                "(discoverse/envs/simulator.py:601-606) and step takes only an action (:639), and neither path "
                "draws a random number.  The served reset ignores cap.world.reset.v1's seed, so no seed replays a "
                "trajectory, and the SDK bridge publishes determinism none for its step and reset "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445).  No same-state repeated-hash comparison was run, so "
                "bit-identical replay is not established",
                "no wall-clock pacing: realtime_factor 0 is the bridge's lockstep deployment.  The upstream's only "
                "sleep is the render loop's config.sync wait (discoverse/envs/simulator.py:425-430), which this "
                "backend does not run; simulated time advances only by the model's mj_step, which the bridge calls "
                "in its step loop without sleeping (MHS/sdk/src/mhs/bridge/mujoco.py:564-569)",
                "no rendering, camera, depth or sensor publication: the bridge exposes only time, qpos, qvel and "
                "ctrl; upstream MMK2Base.getObservation publishes images, depth, joint positions and the base pose "
                "(position and orientation) (discoverse/robots_env/mmk2_base.py:198-209) from the sensors "
                "(models/mjcf/mobile_chassis/mmk2/mmk2_sensor.xml:3-75); the base linear velocity and gyro values "
                "are computed in post_load_mjcf (discoverse/robots_env/mmk2_base.py:104-109) but are not returned "
                "by getObservation",
                "the clone states nothing about snapshot/restore; the served snapshot is the SDK bridge's MuJoCo "
                "integration-state codec (mj_getState/mj_setState, MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and "
                ":785-812), and it does not certify callbacks, plugins, RNG or hardware fidelity",
                "the model is a simulation asset for the MMK2: no physical robot was compared or measured and F3 is "
                "not claimed",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in (fake.py) and "
                "was not compared with this simulator",
            ],
        },
    }
