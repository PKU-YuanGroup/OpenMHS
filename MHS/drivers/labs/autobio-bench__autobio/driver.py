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
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library and steps the same model with ``mujoco.mj_step``, the step
    #: the upstream Manager takes (autobio/simulation.py:193-195).  Each value cites the upstream line that states
    #: it; where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the library the upstream installs (autobio/README.md:12) and imports (simulation.py:5), and
            # the model is dexhand021_right_sim (model:2).
            "engine": "mujoco:dexhand021_right_sim (mujoco.mj_step on autobio/model/hand/dexhand021_right.xml)",
            # F1: mujoco.mj_step (simulation.py:194) integrates the model's rigid bodies, contacts and equality
            # constraints, with position servos (model:208-220).  Not F2: the model declares no sensor or noise
            # model (its sensor block is commented out, model:222-228).
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control or determinism claim for this MJCF asset.  Its only seeding call
                # is the task-level np.random.seed (task.py:60-63), which randomizes task objects; it does not seed
                # MuJoCo.  The bridge's reset is mj_resetData + mj_forward and takes no seed for this model.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for this MJCF asset. The only "
                         "seeding call is Task.reset's np.random.seed (autobio/task.py:60-63), which belongs to "
                         "task-level object randomization and does not seed the hand or the solver. The served "
                         "reset restores the model defaults and does not use cap.world.reset.v1's seed, so no seed "
                         "selects or replays a trajectory. MuJoCo repeats a run from one state for a fixed build, "
                         "model and options, but the clone does not state that",
            },
            # model:5 sets timestep="0.01"; Task.__init__ reads model.opt.timestep (task.py:31), and the SDK bridge
            # reads the same model option.
            "timestep_ms": 10.0,
            # Manager.step is one mj_step and mj_rnePostConstraint with no sleep (simulation.py:193-197); the frame
            # pacing in run_passive (simulation.py:208-227) is the interactive viewer, not this backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step (simulation.py:193-195); the model
            # declares no clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward: the full model defaults (qpos, qvel, ctrl, time).
            # Upstream Manager.reset is the same reset followed by mj_rnePostConstraint and system resets
            # (simulation.py:183-191).
            "reset": "full",
            # The pinned mujoco provides mj_getState/mj_setState (the clone's serializer already calls mj_getState,
            # serialize.py:106-110), so the bridge restores mjSTATE_INTEGRATION.  The model/clone states nothing
            # about snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mujoco.mj_step (simulation.py:194) integrates the model's rigid "
                "bodies, contacts and seven equality constraints (model:198-205), with position servos "
                "(model:208-220) and the joint damping, armature and frictionloss defaults (model:6-9). The model "
                "declares no sensor or noise model (its sensor block is commented out, model:222-228), so F2 is "
                "not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file (model:6-9, "
                ":56-155 and :208-220) and no physical DexHand021 was compared or measured; the upstream is a "
                "simulation benchmark (README.md:3) of MJCF assets (autobio/README.md:20), not a hardware record",
                "the clone states no determinism claim or seed control for this MJCF asset; the only seeding call "
                "is the task-level np.random.seed (autobio/task.py:60-63), which randomizes task objects and does "
                "not seed the hand or the solver, and the served reset ignores cap.world.reset.v1's seed",
                "the served step is the SDK bridge's mj_step only; upstream Manager.step also calls "
                "mj_rnePostConstraint (simulation.py:193-195), which updates derived constraint and kinematic "
                "quantities that this driver does not expose",
                "no wall-clock pacing: realtime_factor 0; Manager.step calls mj_step with no sleep "
                "(simulation.py:193-197), and the frame pacing in run_passive (simulation.py:208-227) belongs to "
                "the interactive viewer, not this backend",
                "the served state is time, qpos, qvel and ctrl; no sensor, camera, rendered image or contact report "
                "is exposed. Snapshot/restore is the SDK bridge's MuJoCo integration-state codec; the clone states "
                "nothing about snapshots and it does not certify callbacks, plugins, RNG or hardware fidelity",
                "the model's <size nkey=\"5\"> (model:4) declares keyframe capacity, but the file contains no "
                "<keyframe> element; the served reset restores the mj_resetData defaults rather than a keyframe",
                "only the right-hand model (models[0]) is served, not the card's shadow-hand models or the vortex "
                "mixer model, and no physical device is driven",
            ],
        },
    }
