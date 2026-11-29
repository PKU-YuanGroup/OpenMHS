"""OpenMHS driver for gh.autobio-bench/autobio: the DexHand021 right hand MJCF (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's first model
(``autobio/model/hand/dexhand021_right.xml``, ``models[0]``) and the bridge derives the contract from the model it
loads.  The step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (twelve position
actuators); the world state is the integration state of the model (``time``, ``qpos``, ``qvel``, ``ctrl``) plus the
tick count, and ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.

The device is simulated (R0): the model is a MuJoCo simulation asset, there is no hardware backend, and no
operator-required limit is declared.  MuJoCo is not installed and cannot be installed where the acceptance gate runs
(no network, no pip), so the ``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the
same model file for the joint shape, the twelve actuators, their explicit control ranges and the 10 ms option step,
but its integration is a placeholder first-order motion, not MuJoCo's physics.  The class-level ``fidelity`` is that
stand-in's own F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract (MuJoCo stepping the
same file with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file.  The orchestrator's recorded run of that backend is in ``sim.lock.json``;
this author's gate could not import MuJoCo, so the sim contract cites the upstream lines that state its values and
says where the clone states nothing.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line or line range of the clone at commit
08504213356cbfe9a82bcd33a43cd282945a45df.  This package is model-authored and unreviewed: it is checked on the fake
backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under labs/ at the pinned commit.
MODEL = "autobio/model/hand/dexhand021_right.xml"
MODEL_PATH = "../../../../labs/autobio-bench/autobio/" + MODEL
README = "README.md"
AUTOBIO_README = "autobio/README.md"


class AutobioDexhand(MujocoDriver):
    device_id = "autobio-dexhand021-right"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "AutoBio DexHand021 right hand (MuJoCo model)"
    vendor, model = "AutoBio", "DexHand021 right"
    tags = ["autobio", "dexhand", "dexhand021", "hand", "mujoco", "robot", "simulation"]
    facts = [
        Fact("AutoBio is a simulation and benchmark for robotic automation in a digital biology laboratory",
             source="vendor_doc", ref=f"{README}:3"),
        Fact("The autobio package installs mujoco==3.3.0 and its model/ folder holds simulation-ready lab assets and "
             "scenes in the MJCF language", source="vendor_doc", ref=f"{AUTOBIO_README}:12-20"),
        Fact("The served model is 'dexhand021_right_sim'", source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The model uses radian angles, resolves its meshes from ../../assets and uses autolimits; its option "
             "element sets the implicitfast integrator, a 0.01 s timestep, an elliptic cone and impratio 10",
             source="upstream_code", ref=f"{MODEL}:3-5"),
        Fact("The base body rh_base carries no joint, so the hand is fixed to the world frame",
             source="upstream_code", ref=f"{MODEL}:37-40"),
        Fact("The hand has 19 hinge joints: four for the thumb, index, ring and little finger and three for the "
             "middle finger", source="upstream_code", ref=f"{MODEL}:42-144"),
        Fact("Every joint range starts at zero; for example rh_thj1 is 0 to 2.2 rad and rh_ffj1 is 0 to 0.3 rad",
             source="upstream_code", ref=f"{MODEL}:42-65"),
        Fact("Seven equality constraints couple joint pairs; the ring and little finger base joints are tied to the "
             "index base joint with polycoef '0 1' and '0 2'", source="upstream_code", ref=f"{MODEL}:201-205"),
        Fact("The model has twelve position actuators: seven act on joints and five act on tendon transmissions",
             source="upstream_code", ref=f"{MODEL}:208-220"),
        Fact("Each actuator has an explicit ctrlrange; rh_thj1 is 0 to 2.2, rh_fft1 is 0 to 0.3, and the other "
             "actuators are 0 to 1.3", source="upstream_code", ref=f"{MODEL}:209-220"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its integration is a placeholder and it has
    #: no rigid-body dynamics.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below; it does not
    #: inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: its mj_resetData restores its zero state and its mj_step "
                     "applies the same first-order update for the same ctrl sequence, so a run repeats exactly. The "
                     "bridge's reset accepts a seed for the class contract but does not use it. That repeatability is "
                     "the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads this model's <option timestep="0.01"> (model:5) and advances data.time by that step.
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "model for the 19 hinge joints, the twelve position actuators, their explicit ctrlranges and the 0.01 s "
            "option step (model:5, :42-144, :208-220), then moves each directly actuated joint by a placeholder "
            "fraction of the remaining distance to its control target; it computes no inertia, torque, contact, "
            "friction, equality or actuator dynamics and so produces no MuJoCo trajectory",
            "the stand-in has no transmission model: the five tendon actuators keep their ctrl values but move no "
            "joint, and the seven equality constraints (model:198-205), joint damping, armature and frictionloss "
            "defaults (model:6-9), joint ranges and actuator force ranges are not applied",
            "the stand-in loads no STL mesh or texture and resolves no collision or contact; the hand base is fixed "
            "and the model has no free joint",
            "the fake reset restores zeros and ignores the reset seed; a real MjData reset restores the model's own "
            "qpos0, which fake.py does not parse",
            "the stand-in declares no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, ctrl and actuator activation), not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; the fake advances simulated time by the 10 ms step only",
            "the fake was not compared with MuJoCo or a measured DexHand021, and only the right hand model "
            "(models[0]) is served",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the SDK
    #: ``MujocoBridge`` imports the real ``mujoco`` library and steps the same model with ``mujoco.mj_step``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:137-152,163-164,568).  The upstream ``Manager`` is not constructed by
    #: this driver; its lines are cited only as context about the upstream code or where they explain a difference
    #: from the served bridge.  Where the clone or the SDK states nothing, the gaps say so rather than inventing a
    #: value.
    fidelity_by_backend = {
        "sim": {
            # The served bridge imports the real mujoco (MHS/sdk/src/mhs/bridge/mujoco.py:137-152), loads this XML
            # (bridge/mujoco.py:163-164) and steps it with mujoco.mj_step (bridge/mujoco.py:568).  The upstream
            # installs mujoco (autobio/README.md:12), imports it (autobio/simulation.py:5), and names the model
            # dexhand021_right_sim (model:2).
            "engine": "mujoco:dexhand021_right_sim (mujoco.mj_step on autobio/model/hand/dexhand021_right.xml)",
            # F1: the served mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568) integrates the model's rigid bodies,
            # contacts and equality constraints (model:37-206), with position servos (model:208-220).  Not F2: the
            # model declares no sensor or noise model (its only sensor block is commented out, model:222-228).
            "fidelity_level": "F1",
            "determinism": {
                # The served bridge publishes determinism "none": "A state API does not establish callback,
                # plugin or RNG determinism" (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), and its reset accepts but
                # does not use the reset seed (bridge/mujoco.py:522-529; families.py:2100-2104).  The clone states
                # no determinism claim or seed control for this MJCF asset; its seeding calls are
                # task/evaluation-level (task.py:60-63, evaluate.py:60) and do not reach the hand or the solver.
                "kind": "none",
                "seed_control": "none",
                "notes": "the served bridge publishes determinism 'none' (MHS/sdk/src/mhs/bridge/mujoco.py:444-445) "
                         "and its reset restores the model defaults without using cap.world.reset.v1's seed "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529; "
                         "MHS/sdk/src/mhs/driver/families.py:2100-2104). The clone states no determinism claim or "
                         "seed control for this MJCF asset; its seeding calls are task/evaluation-level "
                         "(autobio/task.py:60-63, autobio/evaluate.py:60) and do not seed the hand or the solver, "
                         "so no seed selects or replays a trajectory",
            },
            # model:5 sets timestep="0.01"; the served bridge reads model.opt.timestep when it loads the model
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and each tick is one mj_step (bridge/mujoco.py:564-568).
            # The upstream Task reads the same option (task.py:31), but the served path is the bridge.
            "timestep_ms": 10.0,
            # The served _step loop runs mj_step in a for-loop with no sleep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569), so simulated time is not wall-clock paced.  The upstream
            # Manager.step also has no sleep (simulation.py:193-197); the only frame pacing is run_passive's
            # interactive viewer (simulation.py:208-227,237-272).
            "realtime_factor": 0,
            # Simulated time advances only when the served _step calls mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the bridge derives clock "lockstep"
            # (MHS/sdk/src/mhs/driver/families.py:2191), and MHS-005 section 2.1 declares the MuJoCo family
            # lockstep (MHS/spec/05-fidelity.md:77).
            "clock": "lockstep",
            # cap.world.reset.v1 calls mj_resetData then mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529),
            # restoring the full model defaults (qpos, qvel, ctrl, time).  Upstream Manager.reset is the same reset
            # plus a constraint pass and system resets (simulation.py:183-191), but it is not the served path.
            "reset": "full",
            # The served bridge supports snapshot/restore: snapshot() captures the world with mjSTATE_INTEGRATION
            # when mj_getState/mj_setState/mj_stateSize are available
            # (MHS/sdk/src/mhs/bridge/mujoco.py:500-503,608-617), and restore() calls mj_setState
            # (bridge/mujoco.py:786-797).  The clone uses the same state API for logging and rendering
            # (serialize.py:39,96,108; evaluator.py:108-117); it has no MHS snapshot/restore contract of its own.
            # See gaps for what the codec does not certify.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the served mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568) integrates "
                "the model's rigid bodies, contacts and seven equality constraints (model:198-205), with position "
                "servos (model:208-220) and the joint damping, armature and frictionloss defaults (model:6-9). The "
                "model declares no sensor or noise model (its only sensor block is commented out, model:222-228), "
                "so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file (model:6-9, "
                ":56-155 and :208-220) and no physical DexHand021 was compared or measured; the upstream is a "
                "simulation benchmark (README.md:3) of MJCF assets (autobio/README.md:20), not a hardware record",
                "the clone states no determinism claim or seed control for this MJCF asset; its seeding calls are "
                "task/evaluation-level (autobio/task.py:60-63, autobio/evaluate.py:60), which randomize task objects "
                "or evaluation episodes and do not seed the hand or the solver, and the served reset ignores "
                "cap.world.reset.v1's seed (MHS/sdk/src/mhs/bridge/mujoco.py:522-529)",
                "the served step is the SDK bridge's mj_step only (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); "
                "upstream Manager.step also calls mj_rnePostConstraint (simulation.py:193-195), so the upstream "
                "manager's post-step pass is not part of the served step",
                "no wall-clock pacing: realtime_factor 0; the served _step loop calls mj_step with no sleep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569), and the only frame pacing is the interactive "
                "run_passive viewer (simulation.py:208-227,237-272), not this backend",
                "the served state exposes time, qpos, qvel and ctrl (MHS/sdk/src/mhs/bridge/mujoco.py:475-506); no "
                "sensor, camera, rendered image or contact report is exposed. Snapshot/restore is the SDK bridge's "
                "MuJoCo integration-state codec (bridge/mujoco.py:608-617,786-797); the clone has no MHS "
                "snapshot/restore contract of its own, and the codec does not certify callbacks, plugins, RNG or "
                "hardware fidelity",
                "the model's <size nkey=\"5\"> (model:4) declares nkey=5, but the file contains no <keyframe> "
                "element; the served reset restores the mj_resetData defaults "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529) rather than a keyframe",
                "only the right-hand model (models[0]; driver.py:31-32 and task.json:28-54) is served, not the "
                "card's shadow-hand models or the vortex mixer model, and no physical device is driven",
            ],
        },
    }
