"""OpenMHS driver for gh.ebim-benchmark/benchmark: the Task 1 cable-routing MuJoCo scene as a simulated world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's ``models[0]``,
``task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml``, and the bridge derives the contract
from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is
checked against the model's ``actuator_ctrlrange`` before it is written to ``data.ctrl``, then ``mj_step`` runs
``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world
state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``,
``seed``).  The device is simulated (R0): there is no hardware backend and no operator-required limit.

The upstream is the EBiM Benchmark Task 1 practice environment: a mobile dual-arm Franka FR3 platform with Robotiq
2F-85 grippers that routes a deformable cable across a fixture board (README.md:38-42).  ``teleop.session:
TeleopSession`` loads this MJCF into ``mujoco.MjModel`` (session.py:47-52) and advances it with ``mujoco.mj_step``
(session.py:153); the package serves the raw MuJoCo world, not the teleoperation stack, the task scoring or the
environment's home-keyframe setup.

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same model file for the explicit joint and actuator shape, the control ranges and the time
step, but its integration is a placeholder, not MuJoCo's physics; the class-level ``fidelity`` is that stand-in's F0
contract.  ``fidelity_by_backend["sim"]`` is the real simulator's own F1 contract: a backend name that ``backends``
does not list (``sim``) imports the real ``mujoco`` module, loads the same file with ``MjModel.from_xml_path``
(scene.py:29) and advances it with ``mujoco.mj_step`` (session.py:153); that path was not run here.  Both contracts
cite the upstream line that states each value at the pinned commit, and a value the clone does not state is named in
the gaps rather than invented.  The model file is read from the read-only clone at the pinned commit and is never
copied into this package or imported as code.  This package is model-authored and unreviewed: it is checked on the
fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml"
SESSION = "task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/session.py"
SCENE = "task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/scene.py"
README = "task1_mujoco/README.md"
ENVIRONMENT = "task1_mujoco/robotiq_duo_full_scene_minimal_core/environment.yml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/ebim-benchmark/benchmark/" + MODEL


class CableRoutingWorld(MujocoDriver):
    device_id = "ebim-task1-cable-routing"
    model_path = MODEL_PATH
    native = "teleop.session:TeleopSession"
    backends = {"fake": FakeMujoco}
    display_name = "EBiM Benchmark Task 1 cable routing (MuJoCo)"
    vendor, model = "EBiM Benchmark", "full_robot_board_cable_routing"
    tags = ["benchmark", "cable-routing", "dual-arm", "fr3", "manipulation", "mobile-base", "mujoco", "robot",
            "simulation"]
    facts = [
        Fact("Task 1 teleoperates a mobile dual-arm Franka FR3 platform with Robotiq 2F-85 grippers on a planar-drive "
             "base with a vertical spine to route a deformable cable across a fixture board", source="vendor_doc",
             ref=f"{README}:38-42"),
        Fact("Everything runs in a single MuJoCo process (main.py): robot, cable, board and physics live in one "
             "simulation", source="vendor_doc", ref=f"{README}:53-54"),
        Fact("The task environment pins mujoco==3.9.0", source="vendor_doc", ref=f"{ENVIRONMENT}:20"),
        Fact("The scene is the MuJoCo model full_robot_board_cable_routing", source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The model uses the implicitfast integrator with timestep 0.0005 s", source="upstream_code",
             ref=f"{MODEL}:7"),
        Fact("The scene activates the mujoco.elasticity.cable plugin", source="upstream_code", ref=f"{MODEL}:4"),
        Fact("The scene contains a cable composite with count 71 1 1 and initial none, described by its comment as 71 "
             "segments", source="upstream_code", ref=f"{MODEL}:947-949"),
        Fact("The cable initialization writes four qpos values at each cable segment's ball joint",
             source="upstream_code", ref=f"{SCENE}:113-121"),
        Fact("The actuator block declares a spine position actuator with ctrlrange 0 to 0.85, three base velocity "
             "actuators with ctrlrange -2.0 to 2.0 and -4.0 to 4.0, seven velocity actuators per FR3 arm with "
             "ctrlrange -8 to 8, -10 to 10 and -12 to 12, a position actuator per Robotiq gripper with ctrlrange 0 to "
             "0.8, caster and TMRV steer actuators with ctrlrange -3.14159 to 3.14159, and roll and drive actuators "
             "with ctrlrange -80 to 80", source="upstream_code", ref=f"{MODEL}:1030-1060"),
        Fact("The model has a home keyframe named home", source="upstream_code", ref=f"{MODEL}:1063"),
        Fact("TeleopSession is described as everything the input methods share and it owns the model and data",
             source="upstream_code", ref=f"{SESSION}:1-7"),
        Fact("TeleopSession loads the scene with scene.load_model and constructs mujoco.MjData from the model",
             source="upstream_code", ref=f"{SESSION}:47-52"),
        Fact("TeleopSession resets to the home keyframe when that key exists with mj_resetDataKeyframe and then calls "
             "mj_forward", source="upstream_code", ref=f"{SESSION}:53-56"),
        Fact("TeleopSession.step_once advances the physics with mujoco.mj_step", source="upstream_code",
             ref=f"{SESSION}:153"),
        Fact("scene.load_model loads the scene XML with mujoco.MjModel.from_xml_path", source="upstream_code",
             ref=f"{SCENE}:29"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it reads the model's
    #: explicitly declared joints, actuators, ctrlranges and ``<option timestep>`` (duo_full_scene_grasp.xml:7) but
    #: integrates a placeholder first-order motion, so it has no rigid-body dynamics and its level is F0.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (placeholder first-order integration, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData zeroes every array and mj_step applies the "
                     "same placeholder update for the same ctrl sequence, so a reset and ctrl sequence repeats exactly. "
                     "The bridge's reset accepts a seed for the class contract but does not use it. That repeatability "
                     "is fake.py's placeholder, not MuJoCo's mj_step (session.py:153)",
        },
        # fake.py reads the model's <option timestep="0.0005"> (duo_full_scene_grasp.xml:7) and advances data.time by it.
        "timestep_ms": 0.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It reads the "
            "scene's explicitly declared joints, actuators, ctrlranges and timestep but integrates a placeholder motion "
            "(a velocity actuator sets its joint velocity to the control value and a position actuator moves a fixed "
            "fraction toward it); it resolves no inertia, contact, friction, equality, tendon, actuator gain, sensor or "
            "noise model, so no trajectory here is a MuJoCo result",
            "the 71-count composite cable with initial none is counted but not expanded; MuJoCo generates its 70 "
            "segment bodies and 69 ball joints at compile time (4 qpos and 3 qvel each, scene.py:113-121), so the "
            "real model's arrays are 315 qpos and 246 qvel, while the fake exposes only the 39 explicitly declared "
            "joints",
            "cap.world.reset.v1 runs mj_resetData + mj_forward (the bridge contract), not the upstream home keyframe, "
            "cable layout, arm ready pose or spawn placement (session.py:53-57); the fake also zeroes the arrays "
            "instead of resolving qpos0",
            "the upstream grasp servo, clip guide, cable speed cap and cable plugin applied by step_once are not "
            "applied; only the bridge's mj_step loop is served",
            "no rendering, camera or image stream is exposed, and the keyboard, gamepad, VR, GELLO and ROS 2 "
            "teleoperation layers of the benchmark are not served",
            "snapshot and restore use the bridge's fallback copy of time/qpos/qvel/act/ctrl; the stand-in has no "
            "mj_getState/mj_setState, so this is not an exact integration-state snapshot",
            "MuJoCo itself was not importable where the gate ran, so no trajectory was compared with the real engine "
            "and the real-engine backend (sim) was not run",
            "no physical robot is modelled or driven and no hardware run is claimed",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend paragraph).
    #: A backend that ``backends`` does not name (``sim``) leaves ``native`` None, so the MujocoBridge imports the real
    #: ``mujoco`` library and advances the same file with ``mujoco.mj_step`` (session.py:153).  Each value cites the
    #: upstream line at the pinned commit where the upstream states it, or the SDK bridge line where the bridge owns
    #: the behaviour; where neither source states a value, the gaps say so rather than inventing one.  The fake
    #: backend's separate F0 contract is the class-level ``fidelity`` above.
    fidelity_by_backend = {
        "sim": {
            # Engine: mujoco is the library the upstream imports (session.py:13) and steps (session.py:153); the model
            # is <mujoco model="full_robot_board_cable_routing"> (duo_full_scene_grasp.xml:2), loaded with
            # mujoco.MjModel.from_xml_path (scene.py:29).  The upstream environment pins mujoco==3.9.0
            # (environment.yml:20); the served sim environment resolves mujoco==3.17.0 (sim.lock.json:38).  The
            # bridge loads the model with MjModel.from_xml_path (MHS/sdk/src/mhs/bridge/mujoco.py:164) and steps it
            # with mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568).
            "engine": "mujoco:full_robot_board_cable_routing (mujoco.mj_step on duo_full_scene_grasp.xml)",
            # F1: mj_step integrates the model's rigid bodies and contacts.  The model declares contact-enabled
            # geoms (duo_full_scene_grasp.xml:956) and its contact and equality sections (:1010-1028), and uses the
            # elasticity cable plugin (:3-4, :949-957).  Not F2: the model declares no <sensor> block and no noise
            # model, and the bridge publishes state, not sensor modalities.
            "fidelity_level": "F1",
            "determinism": {
                # The only seeding code in the clone is the optional board randomization: make_random_tier2_config
                # draws from np.random.default_rng(seed) (mnet_board.py:96) and --randomize-seed defaults to None,
                # "different every run" (cli.py:194), applied only when --randomize-board is set (session.py:94-97).
                # The served bridge does not run that randomization, and its reset ignores cap.world.reset.v1's seed
                # (it calls mj_resetData + mj_forward, MHS/sdk/src/mhs/bridge/mujoco.py:526-527).  The bridge's world
                # capabilities declare determinism "none" (MHS/sdk/src/mhs/bridge/mujoco.py:445), and the clone
                # states no determinism claim for the MJCF physics, so the contract makes none.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for the MJCF physics. Its only random "
                         "draw is the optional board randomization, which seeds np.random.default_rng(seed) "
                         "(mnet_board.py:96) with --randomize-seed defaulting to None, a different draw every run "
                         "(cli.py:194), and is applied only when --randomize-board is set (session.py:94-97). The "
                         "served bridge does not run that randomization, and its reset restores the model defaults "
                         "with mj_resetData and ignores cap.world.reset.v1's seed, so no seed selects or replays a "
                         "trajectory. The bridge's world capabilities declare determinism 'none', so no determinism "
                         "or replay claim is made",
            },
            # The served bridge reads the model's <option timestep="0.0005"> (duo_full_scene_grasp.xml:7) into
            # model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181), so one tick is 0.5 ms.  The upstream
            # TeleopSession overrides that value from the CLI (0.001 s for desktop/gello/ros_teleop, cli.py:228, :268,
            # :304; 0.002 s for VR, cli.py:249); the served raw model does not apply that override (see gaps).
            "timestep_ms": 0.5,
            # The served bridge calls mj_step in a plain loop with no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569),
            # so realtime_factor 0 is FID-013's "not wall-clock paced".  The upstream run loop paces itself at
            # LOOP_HZ = 500 (config.py:76) and sleeps to the loop period (run_desktop.py:473-475); this raw-world
            # driver does not serve that loop.
            "realtime_factor": 0,
            # Simulated time advances only inside the bridge's mj_step loop (MHS/sdk/src/mhs/bridge/mujoco.py:564-569),
            # which is the upstream step call (session.py:153); the model declares no clock.
            "clock": "lockstep",
            # The served bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-528),
            # restoring the full model defaults.  The upstream TeleopSession instead resets to the "home" keyframe
            # (session.py:53-56) and re-lays the cable and arm poses (session.py:57 and later); see gaps.
            "reset": "full",
            # The real mujoco module provides mj_getState/mj_setState/mj_stateSize (sim.lock.json:38 resolves
            # mujoco==3.17.0), so the bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-617,
            # :785-796).  The clone states nothing about snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts only: mj_step integrates the model's bodies and contact-enabled "
                "geoms (duo_full_scene_grasp.xml:956) and its contact and equality sections "
                "(duo_full_scene_grasp.xml:1010-1028) with its position and velocity actuators "
                "(duo_full_scene_grasp.xml:1030-1060). The model declares no <sensor> block and no noise model, and "
                "the bridge publishes state, not sensor modalities, so F2 is not claimed; contact, friction, inertia "
                "and actuator parameters are the model's and were not compared with a physical robot",
                "no physical device was compared: the upstream simulates a mobile dual-arm Franka FR3 platform with "
                "Robotiq 2F-85 grippers and a deformable cable (README.md:38-42), and F3 is not claimed for any of "
                "them; no hardware was attached or run",
                "the served reset is the SDK bridge's mj_resetData + mj_forward (full model defaults), not the upstream "
                "TeleopSession reset: the clone resets to the \"home\" keyframe (session.py:53-56) and then lays out "
                "the cable (session.py:57), sets the arm ready poses (session.py:87-89), places the base at the board "
                "(session.py:99-111) and seeds the arms and opens the grippers (session.py:113-115); those task-level "
                "initial states are not applied",
                "the served step is only the bridge's data.ctrl write and mj_step: the upstream step_once applies the "
                "grasp servo and clip guide before mj_step and the cable linear-speed cap and pose refresh after it "
                "(session.py:133-167); those upstream controllers and caps are not applied",
                "the served timestep is the model's <option timestep=\"0.0005\"> (duo_full_scene_grasp.xml:7), so "
                "timestep_ms 0.5; the upstream TeleopSession overrides it from its CLI, default 0.001 s for "
                "desktop/gello/ros_teleop (cli.py:228, :268, :304) and 0.002 s for VR (cli.py:249), and this "
                "raw-world driver does not apply that override",
                "the served bridge loads the raw MJCF with MjModel.from_xml_path and does not apply the upstream "
                "scene.load_model model-level overrides: the upstream default actuator base control disables "
                "wheel-ground collision for the caster and drive geoms (scene.py:30-33, 43-59), so those contacts are "
                "present in the served model; the CLI timestep override is not applied (see the timing gap)",
                "no wall-clock pacing: realtime_factor 0 (FID-013). The served bridge calls mj_step as fast as the "
                "caller steps and never sleeps. The upstream run loop instead paces itself at LOOP_HZ = 500 "
                "(config.py:76) and sleeps to its loop period (run_desktop.py:473-475); this driver does not serve "
                "that loop, and the clone states no frame-skip or decimation constant, only one step_once per loop "
                "(run_desktop.py:424)",
                "the clone states no determinism claim or seed control for the MJCF physics: its only seeding code is "
                "the optional --randomize-board draw from np.random.default_rng(seed) (mnet_board.py:96) whose "
                "--randomize-seed defaults to None, a different draw every run (cli.py:194), applied only when "
                "--randomize-board is set (session.py:94-97); the served bridge does not run that randomization, "
                "its reset ignores cap.world.reset.v1's seed, and the bridge's world capabilities declare determinism "
                "'none'; no seed selects or replays the served trajectory",
                "snapshot/restore is the SDK bridge's MuJoCo integration-state codec (mj_getState/mj_setState, "
                "mujoco==3.17.0 in sim.lock.json:38), not an upstream feature: the clone states nothing about snapshots, "
                "and the codec does not certify callbacks, plugins, RNG or hardware fidelity",
                "no rendering, camera or image stream is exposed, so the model's visual-only 3DMax room "
                "(duo_full_scene_grasp.xml:959-960) is not visible; the keyboard, gamepad, VR, GELLO and ROS 2 "
                "teleoperation layers, and the mnet board randomization and scoring, are not served",
            ],
        },
    }
