"""OpenMHS driver for gh.arise-initiative/robosuite_models: the Aloha bimanual MJCF model (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's first model,
``robosuite_models/assets/robots/aloha/robot.xml``: a fixed-base Aloha body with two six-joint arms and twelve
``motor`` actuators.  The bridge loads the model with the MuJoCo engine, derives ``cap.world.step.v1``'s
``action.ctrl`` from each actuator's ``ctrlrange``, writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves
``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state
(``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical Aloha is driven.  The model is read from
the read-only clone at the pinned commit and is neither copied into this package nor imported.  MuJoCo is not
installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py), which reads the model shape from the same file but integrates a placeholder motion instead of the
engine's physics.  The class-level ``fidelity`` is therefore the stand-in's F0 contract; the real simulator's
contract is ``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco`` library stepping the same file).  A backend
name that ``backends`` does not list (``sim``) leaves ``native`` None, so the MuJoCo bridge imports the real
``mujoco`` module and loads the same file.

Every Fact cites a line of the clone at commit 2d63a6b4319bda772420daf10594ce0de5bd793d.  This package is
model-authored and unreviewed: the acceptance gate checks the fake backend only, and no physical Aloha was
compared.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "robosuite_models/assets/robots/aloha/robot.xml"
WRAPPER = "robosuite_models/robots/manipulators/aloha_robot.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/arise-initiative/robosuite_models/" + MODEL


class Aloha(MujocoDriver):
    device_id = "robosuite-aloha"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "robosuite_models Aloha bimanual arm (MuJoCo model)"
    vendor, model = "ARISE-Initiative", "Aloha"
    tags = ["aloha", "bimanual", "manipulation", "mujoco", "robosuite", "robot", "simulation"]
    facts = [
        Fact("The repository is a collection of robot models tailored to robosuite", source="vendor_doc",
             ref="README.md:3"),
        Fact("The card's first model is the MJCF document whose root element is '<mujoco model=\"aloha\">'",
             source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The Aloha wrapper loads the same file through robosuite_model_path_completion(\"robots/aloha/"
             "robot.xml\")", source="upstream_code", ref=f"{WRAPPER}:20"),
        Fact("The Aloha wrapper describes the robot as bimanual with two arms and lists the arms right and left",
             source="upstream_code", ref=f"{WRAPPER}:11-17"),
        Fact("The right arm is a chain of six hinge joints named right/waist, right/shoulder, right/elbow, "
             "right/forearm_roll, right/wrist_angle and right/wrist_rotate", source="upstream_code",
             ref=f"{MODEL}:92-116"),
        Fact("The left arm is the matching chain of six hinge joints named left/waist, left/shoulder, left/elbow, "
             "left/forearm_roll, left/wrist_angle and left/wrist_rotate", source="upstream_code",
             ref=f"{MODEL}:139-164"),
        Fact("The actuator section declares twelve motor actuators, one per joint; the control ranges are waist -5 "
             "to 5, shoulder -50 to 50, elbow -50 to 50, forearm_roll -5 to 5, wrist_angle -1 to 1 and wrist_rotate "
             "-1 to 1, repeated for the left arm", source="upstream_code", ref=f"{MODEL}:188-201"),
        Fact("The model sets no option timestep: the compiler and option elements are inside an XML comment at "
             "lines 2-4, so no <option timestep> element is active", source="upstream_code", ref=f"{MODEL}:2-4"),
        Fact("The finger default classes, with a slide joint range and a position ctrlrange, are inside an XML "
             "comment at lines 34-43, so those finger defaults are not active in this model", source="upstream_code",
             ref=f"{MODEL}:34-43"),
        Fact("The Aloha wrapper attaches the AlohaGripper to the right and left arms by default; the gripper is not "
             "part of robot.xml", source="upstream_code", ref=f"{WRAPPER}:26-35"),
        Fact("The model declares its six visual meshes as STL files with a 0.001 scale under meshes/",
             source="upstream_code", ref=f"{MODEL}:60-65"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch, and the integration state stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake.py`` is a pure-Python stand-in for the ``mujoco`` library, not MuJoCo: it parses the served robot.xml
    #: for the twelve joints, the twelve actuator ctrlranges and the step, then integrates a placeholder first-order
    #: joint motion.  That is kinematic/analytic, so the level is F0 and its gaps must say that dynamics are absent
    #: (FID-005).  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit
    #: this engine or these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers, and the bridge's reset zeroes every array with no "
                     "seed, so the same reset and ctrl sequence repeats the stand-in's placeholder motion exactly; "
                     "that repeatability is fake.py's first-order update, not MuJoCo's mj_step",
        },
        # fake.py `_FALLBACK_TIMESTEP`: a placeholder copy of MuJoCo's library default (2 ms), used because the
        # model states no <option timestep> (robot.xml:2-4). The value is the stand-in's, not a model value.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the stand-in moves each actuated joint a fixed fraction of the distance toward "
            "its control value and models no inertia, gravity, force, contact, friction, equality or actuator "
            "dynamics; it never calls MuJoCo's mj_step, so no trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture and resolves no contact: the six STL meshes of the model are "
            "not read, and the two contact exclusions (robot.xml:183-186) are not applied",
            "the served robot.xml is the bare two-arm model; the AlohaGripper that the robosuite wrapper attaches "
            "to each arm (aloha_robot.py:26-35) is not part of this MJCF, so no finger joint or gripper actuator is "
            "served",
            "the model states no <option timestep> (robot.xml:2-4), so timestep_ms 2.0 is the stand-in's placeholder "
            "copy of MuJoCo's library default (fake.py _FALLBACK_TIMESTEP), not an upstream value",
            "no rendering, camera or sensor publication: the two wrist cameras of the model (robot.xml:120 and "
            ":168) are not exposed, and only the bridge's time, qpos, qvel and ctrl state is published",
            "the stand-in was not compared with MuJoCo; MuJoCo is not installed where the fake gate runs",
            "no physical Aloha robot is modelled and nothing was validated against the hardware",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend that ``backends`` does not name (``sim``) leaves ``native`` None, so MujocoBridge
    #: imports the pinned ``mujoco`` library (setup.py:17 requires mujoco>=3.2.0) and steps robot.xml:1 with
    #: ``mujoco.mj_step``.  The clone is a model repository: aloha_robot.py:19-20 only loads that MJCF, and the
    #: clone states no step loop, seed, timestep or frame-skip constant.  Values the clone does not state are called
    #: out in ``gaps`` rather than invented.
    fidelity_by_backend = {
        "sim": {
            # MJCF for MuJoCo: robot.xml:1 is <mujoco model="aloha"> and setup.py:17 makes mujoco>=3.2.0 the
            # engine dependency. The clone has no controller or step loop; the SDK bridge supplies mujoco.mj_step.
            "engine": "mujoco:aloha (mujoco.mj_step on robosuite_models/assets/robots/aloha/robot.xml)",
            # F1: rigid bodies with inertial mass and diagonal inertia (robot.xml:81-119 and :134-168), collision
            # geoms (robot.xml:89 and below) and two contact excludes (robot.xml:183-186), driven by twelve motor
            # actuators (robot.xml:188-201). Not F2: the model declares no sensor or noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control and no determinism claim. The bridge's reset is mj_resetData +
                # mj_forward and takes no seed, so no seed selects or replays a trajectory.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control or determinism claim for this model; "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model defaults "
                         "with mj_resetData and does not use it, so no seed reproduces or selects a trajectory. "
                         "MuJoCo repeats a run from one state only for a fixed build, model and options, which this "
                         "clone does not state",
            },
            # The model sets no <option timestep>: robot.xml:2-4 comments out the only <option> element, so MuJoCo
            # compiles its library default 0.002 s. The clone does not state the number (see gaps).
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as fast as the caller steps and does
            # not sleep, so simulated seconds per wall-clock second are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the full model defaults (time, qpos, qvel, ctrl). The
            # model declares no keyframe or home pose (robot.xml:1-204).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION. The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and the motor ctrlranges are the MJCF's (robot.xml:183-186 "
                "and :188-201), and no actuator, sensor or noise model beyond the direct motors is declared, so F2 "
                "is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file (robot.xml:81-119, "
                ":134-168, :183-186, :188-201) and were not compared with a physical Aloha; no physical device was "
                "measured and F3 is not claimed",
                "the clone states no timestep: robot.xml:2-4 comments out the only <option> element, so the declared "
                "2 ms is MuJoCo's compiled default (the engine dependency is setup.py:17) and not an upstream value",
                "the clone states no seed control or determinism claim; the served reset restores the model defaults "
                "with mj_resetData/mj_forward and takes no seed that changes a trajectory",
                "the clone states no step loop, frame-skip/decimation constant or wall-clock pacing; it is a model "
                "repository (README.md:3) whose Aloha wrapper only loads robot.xml (aloha_robot.py:19-20), so timing, "
                "clock and determinism come from the SDK bridge and MuJoCo, not from an upstream environment",
                "the model's intended contact options (<option cone=\"elliptic\" impratio=\"10\">) are inside the "
                "XML comment at robot.xml:2-4, so MuJoCo runs with its compiled contact defaults, not those options",
                "the served MJCF is the bare two-arm model with a fixed base (robot.xml:80) and no floor, table, "
                "object or other environment body (the floor geom is commented out at robot.xml:78-79); the "
                "AlohaGripper that the robosuite wrapper attaches to each arm (aloha_robot.py:26-35) is not part of "
                "this MJCF, so no finger joint or gripper actuator is served",
                "no rendering, camera or sensor publication: the two wrist cameras of the model (robot.xml:120 and "
                ":168) are not served as images or artifacts, and only the bridge's time, qpos, qvel and ctrl world "
                "state is published",
                "snapshot/restore is the SDK bridge's MuJoCo integration-state codec, not a model feature; it does "
                "not certify callbacks, plugins, RNG or hardware fidelity",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
