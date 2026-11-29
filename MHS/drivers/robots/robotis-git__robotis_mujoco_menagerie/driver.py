"""OpenMHS driver for gh.robotis-git/robotis_mujoco_menagerie: the ROBOTIS AI Worker FFW-BG2 MuJoCo scene.

A :class:`MujocoDriver` is configuration only: ``model_path`` names the card's main model (``models[0]``,
``robotis_ffw/scene_ffw_bg2.xml``) and the bridge derives the whole contract from the model it loads.  The scene
includes ``ffw_bg2.xml``.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is
checked against the model's ``actuator_ctrlrange`` before it is written to ``data.ctrl``, then ``mj_step`` runs
``ticks`` times.  The 19 position actuators have ``inheritrange="1"``, so their control ranges are the ranges of the
joints they drive (one lift slider, two head joints, seven joints per arm and one gripper actuator per hand).
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no operator-required limit.  The model file is read
from the read-only clone at the pinned commit (it is never copied into this package and never imported).  MuJoCo is
not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py).
It parses the same scene for the model shape but integrates a placeholder motion, not MuJoCo's physics; the
class-level ``fidelity`` is that F0 stand-in's contract.  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same file; ``fidelity_by_backend["sim"]`` is that simulator's own
F1 contract.  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "robotis_ffw/scene_ffw_bg2.xml"
ROBOT = "robotis_ffw/ffw_bg2.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/robotis-git/robotis_mujoco_menagerie/" + MODEL


class FfwBg2(MujocoDriver):
    device_id = "robotis-ffw-bg2"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "ROBOTIS AI Worker FFW-BG2 (MuJoCo model)"
    vendor, model = "ROBOTIS", "FFW-BG2"
    tags = ["robotis", "ffw-bg2", "ai-worker", "dual-arm", "mobile-manipulator", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The repository is a collection of models for the MuJoCo physics engine from ROBOTIS",
             source="vendor_doc", ref="README.md:2"),
        Fact("The models are designed for use with the MuJoCo physics engine", source="vendor_doc",
             ref="README.md:32"),
        Fact("The card's main model is the MJCF scene robotis_ffw/scene_ffw_bg2.xml, whose root element is "
             "<mujoco model=\"ffw_bg2 scene\">", source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The scene includes the robot model ffw_bg2.xml", source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The robot model's root element is <mujoco model=\"ffw_bg2\">", source="upstream_code",
             ref=f"{ROBOT}:1"),
        Fact("The model compiles with angles in radians and automatic limits", source="upstream_code",
             ref=f"{ROBOT}:2"),
        Fact("The <option> element sets integrator implicitfast, cone elliptic and impratio 10, and sets no "
             "timestep", source="upstream_code", ref=f"{ROBOT}:4"),
        Fact("The robot's first body is arm_base_link and its first joint is lift_joint", source="upstream_code",
             ref=f"{ROBOT}:142-144"),
        Fact("The model has 19 position actuators: one lift slider, two head joints, seven joints per arm and one "
             "gripper actuator per hand", source="upstream_code", ref=f"{ROBOT}:323-348"),
        Fact("Every position actuator declares inheritrange=\"1\" and names the joint it drives",
             source="upstream_code", ref=f"{ROBOT}:325-348"),
        Fact("The lift joint is a slide joint with range -0.5 to 0.0", source="upstream_code",
             ref=f"{ROBOT}:38-41"),
        Fact("The head joint ranges are -0.2317 to 0.6951 and -0.35 to 0.35", source="upstream_code",
             ref=f"{ROBOT}:49-52"),
        Fact("The left arm joint ranges are -3.14 to 3.14, 0 to 3.14, -3.14 to 3.14, -2.9361 to 1.0786, -3.14 to "
             "3.14, -1.57 to 1.57 and -1.8201 to 1.5804", source="upstream_code", ref=f"{ROBOT}:60-109"),
        Fact("The right arm joint ranges are -3.14 to 3.14, -3.14 to 0, -3.14 to 3.14, -2.9361 to 1.0786, -3.14 "
             "to 3.14, -1.57 to 1.57 and -1.5804 to 1.8201", source="upstream_code", ref=f"{ROBOT}:66-109"),
        Fact("The gripper joint ranges are 0 to 1.1, -1.1 to 0 and 0 to 1.1", source="upstream_code",
             ref=f"{ROBOT}:117-123"),
        Fact("The gripper fingers are coupled to the first gripper joint by six equality constraints with "
             "polycoef 0 -1 0 0 0 or 0 1 0 0 0", source="upstream_code", ref=f"{ROBOT}:375-383"),
        Fact("The model references 23 STL mesh files with scale 0.001", source="upstream_code",
             ref=f"{ROBOT}:10-32"),
        Fact("The scene adds a floor plane geom under the included robot model", source="upstream_code",
             ref=f"{MODEL}:19-22"),
        Fact("The robot bodies carry inertial mass and collision geoms; the base collision is a 0.2 x 0.2 x 0.1 box",
             source="upstream_code", ref=f"{ROBOT}:130-146"),
        Fact("arm_base_link is a direct child of worldbody with no free joint and lift_joint is its only joint, so "
             "the base is fixed to the world", source="upstream_code", ref=f"{ROBOT}:135-144"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure-Python stand-in for the ``mujoco`` library, not MuJoCo: it parses the
    #: served scene and its include for the joint dimensions and actuator control ranges, then integrates a
    #: placeholder first-order motion.  That is kinematic/analytic, so the level is F0 and its gaps must say that
    #: dynamics are absent (FID-005).  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below;
    #: it does not inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not MuJoCo: the real step is the pinned mujoco library's mj_step, supplied by the SDK bridge.
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers, and the bridge's reset zeroes every array with no seed "
                     "(fake.py:165-183), so the same reset and ctrl sequence repeats the placeholder motion exactly; "
                     "that repeatability is fake.py's first-order update (fake.py:191-200), not MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms), used because the model's
        # <option> element sets no timestep (robotis_ffw/ffw_bg2.xml:4).  The value is the stand-in's, not the
        # model's.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and models "
            "no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, contacts and "
            "actuator dynamics are not MuJoCo's (fake.py:191-200)",
            "the stand-in loads no mesh or texture of the asset directory and resolves no contact, equality, tendon "
            "or actuator constraint; the six gripper equality constraints "
            "(robotis_ffw/ffw_bg2.xml:375-383) are not applied",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the model states no timestep (robotis_ffw/ffw_bg2.xml:4), so no upstream line states it",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "MuJoCo itself was not importable where the gate ran, so no trajectory of this package was compared "
            "with the real engine",
            "only the card's models[0] scene is served; the other FFW scenes, OMX, OMY, OP3, OpenMANIPULATOR-X and "
            "TurtleBot3 models in the repository are not served by this package",
            "no physical robot is modelled and nothing was validated against the FFW-BG2 hardware",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  A backend that ``backends`` does not name (``sim``) leaves ``native``
    #: None, so MujocoBridge imports the pinned ``mujoco`` library (sim.lock.json:38 resolves mujoco==3.17.0) and
    #: steps the same scene with ``mujoco.mj_step``.  Each value cites the line that states it: the clone where it
    #: does; the pinned SDK bridge and sim.lock.json for behaviour the clone leaves to the engine; where the clone
    #: states nothing, the gaps say so and name the lines searched.
    #:
    #: ``engine``: MuJoCo, the engine this model collection is for (README.md:2 and :32).  The clone has no
    #: controller or step loop, so the SDK bridge supplies ``mujoco.mj_step`` on
    #: ``robotis_ffw/scene_ffw_bg2.xml`` (scene_ffw_bg2.xml:1-2; MHS/sdk/src/mhs/bridge/mujoco.py:164-181,
    #: :546-568).
    #: ``fidelity_level`` F1: the robot bodies carry inertial mass and collision geoms (ffw_bg2.xml:130-320), the
    #: scene adds a floor plane (scene_ffw_bg2.xml:19-22), the grippers have equality constraints
    #: (ffw_bg2.xml:375-383) and the model excludes 21 body pairs from contact (ffw_bg2.xml:351-373), driven by 19
    #: position actuators (ffw_bg2.xml:323-348).  The model declares no sensor or noise model, so F2 is not
    #: claimed.
    #: ``determinism`` none/none: the clone is an MJCF model collection with no seeding code or step loop
    #: (README.md:2); the bridge publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-462) and its
    #: reset is ``mj_resetData`` + ``mj_forward`` with no seed (:526-529), so no seed selects or replays a
    #: trajectory.  MuJoCo repeats a run from one state only for a fixed build, model and options, which the clone
    #: does not state.
    #: ``timestep_ms`` 2.0: ffw_bg2.xml:1-386 and scene_ffw_bg2.xml:1-23 (searched) have no ``<option timestep>``;
    #: ffw_bg2.xml:4 sets only the integrator, cone and impratio.  The bridge reads ``model.opt.timestep``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) from the pinned mujoco 3.17.0 (sim.lock.json:38), whose library
    #: default is 0.002 s.  The clone does not state the number (see gaps).
    #: ``realtime_factor`` 0 and ``clock`` lockstep: the clone states no step loop, frame-skip constant or pacing;
    #: the bridge calls ``mj_step`` only when the caller steps and does not sleep
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:546-568), so simulated time advances only in the served step.
    #: ``reset`` full: the served reset is ``mj_resetData`` + ``mj_forward``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), and the model file (robotis_ffw/ffw_bg2.xml:1-386) declares no
    #: keyframe.  ``snapshot_restore`` true: the pinned mujoco provides ``mj_getState``/``mj_setState``, so the
    #: bridge restores ``mjSTATE_INTEGRATION`` (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812); the model file
    #: states nothing about snapshots.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:ffw_bg2 (mujoco.mj_step on robotis_ffw/scene_ffw_bg2.xml)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone is an MJCF model collection with no seeding code or step loop (README.md:2); "
                         "the bridge publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-462) and its "
                         "reset restores the model defaults with mj_resetData + mj_forward and does not use the "
                         "seed (:526-529), so no seed selects or replays a trajectory in this model. MuJoCo "
                         "repeats a run from one state only for a fixed build, model and options, which this clone "
                         "does not state",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the collision geoms, body inertias, joint frictionloss/armature/damping "
                "and the position servos are the MJCF's (robotis_ffw/ffw_bg2.xml:35-125, :130-320, :323-348; "
                "robotis_ffw/scene_ffw_bg2.xml:19-22), and the model declares no sensor or noise model, so F2 is "
                "not claimed",
                "contact, joint friction and actuator parameters: the model states joint "
                "frictionloss/armature/damping (robotis_ffw/ffw_bg2.xml:35-125), body inertias and collision geoms "
                "(:130-320), the position servo kp/forcerange (:35-125) and control-range inheritance (:323-348), "
                "and contact exclusions/equalities (:351-383); it states no contact friction, condim, solref or "
                "solimp, so those are MuJoCo defaults. None was compared with a physical FFW-BG2, and no physical "
                "device was measured, so F3 is not claimed",
                "the pinned source does not state the timestep: robotis_ffw/ffw_bg2.xml:1-386 and "
                "robotis_ffw/scene_ffw_bg2.xml:1-23 (searched) have no <option timestep>; "
                "robotis_ffw/ffw_bg2.xml:4 sets only the integrator, cone and impratio. The served bridge reads "
                "model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) from the pinned mujoco==3.17.0 "
                "(sim.lock.json:38), whose library default is 0.002 s, so the 2 ms is the engine's default and not "
                "a value of the clone",
                "the clone states no step loop, frame-skip/decimation constant or wall-clock pacing: it is a model "
                "collection (README.md:2) with no controller, so the SDK bridge calls mj_step only when the caller "
                "steps and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); timing and clock come from "
                "the bridge, not an upstream environment",
                "the clone states no seed control or determinism claim; reset restores the model defaults with "
                "mj_resetData + mj_forward and takes no seed that changes a trajectory "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529), and the bridge publishes determinism none (:444-462)",
                "the served scene fixes arm_base_link to the world: the model declares no free joint "
                "(robotis_ffw/ffw_bg2.xml:135-144), so the mobile base cannot translate or rotate; only the lift "
                "slide and the arm, head and gripper joints move",
                "the clone states no snapshot or restore API; snapshot_restore is the SDK bridge's MuJoCo "
                "integration-state codec (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812) on the pinned "
                "mujoco==3.17.0 (sim.lock.json:38), not a model feature, and it does not certify callbacks, "
                "plugins, RNG or hardware fidelity",
                "no rendering is served: the bridge publishes time, qpos, qvel and ctrl "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:467-498), not the scene's skybox, checker floor, materials or a "
                "rendered image (robotis_ffw/scene_ffw_bg2.xml:6-17)",
                "this deployment serves only the card's models[0] scene, robotis_ffw/scene_ffw_bg2.xml; the other "
                "FFW scenes, OMX, OMY, OP3, OpenMANIPULATOR-X and TurtleBot3 models in the repository are not "
                "served by this package",
                "the model was not validated against a physical FFW-BG2: no physical device was measured, so F3 is "
                "not claimed",
            ],
        },
    }
