"""OpenMHS driver for gh.vikashplus/franka_sim: the bimanual Franka Panda MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's first model,
``bi-franka_panda.xml``: a fixed torso with a left arm from assets/chain0.xml and a right arm from
assets/chain1.xml (bi-franka_panda.xml:23-35), 18 one-DOF joints in all and 16 position actuators.  The bridge loads
the model with the MuJoCo engine, derives ``cap.world.step.v1``'s ``action.ctrl`` from each actuator's
``ctrlrange``, writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves ``cap.world.reset.v1`` with
``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): it advances a model, drives no physical Franka and has no hardware backend.  The
model is read from the read-only clone at the pinned commit and is neither copied into this package nor imported.
MuJoCo is not installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py), which reads the model shape from the same MJCF text but integrates a placeholder motion
instead of the engine's physics.  The class-level ``fidelity`` is that stand-in's own F0 contract; the real
simulator's complete contract is ``fidelity_by_backend["sim"]`` (F1, the real ``mujoco`` library stepping the same
file), so an agent can tell the stand-in from the simulator.  The ``sim`` backend is the family default: a backend
name that ``backends`` does not list imports the real ``mujoco`` module and loads the same file; the fake gate does not
install it, and ``sim.lock.json`` records a container run of that backend.

Every Fact cites a line of the clone at commit b54d271388cf9b179d3fb6cff7a430040afca33f.  This package is
model-authored and unreviewed: its acceptance gate checks the fake backend, and no physical Franka robot was run.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "bi-franka_panda.xml"
MODEL_PATH = "../../../../robots/vikashplus/franka_sim/" + MODEL
SCENE = "bi-franka_panda.xml"
CHAIN0 = "assets/chain0.xml"
CHAIN1 = "assets/chain1.xml"
ASSETS = "assets/assets.xml"
ACTUATOR0 = "assets/actuator0.xml"
ACTUATOR1 = "assets/actuator1.xml"
README = "README.md"


class FrankaSim(MujocoDriver):
    device_id = "franka-sim"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Franka Panda bimanual MuJoCo scene"
    vendor, model = "Vikash Kumar", "Franka Panda (bi-franka_panda v200)"
    tags = ["arm", "bimanual", "franka", "manipulator", "mujoco", "panda", "robot", "simulation"]
    facts = [
        Fact("The repository is a collection of MuJoCo models of the Franka Panda ('Franka panda mujoco models')",
             source="vendor_doc", ref=f"{README}:2"),
        Fact("The README says the models adjust the default joint positions, with an offset of -pi/2 on joint6 and "
             "-pi/4 on joint7", source="vendor_doc", ref=f"{README}:10"),
        Fact("The README says the joint4 range was reduced to avoid the gimbal-lock configuration",
             source="vendor_doc", ref=f"{README}:11"),
        Fact("The README says the joint limits were adjusted to avoid hitting the limits during operation with the "
             "hardware", source="vendor_doc", ref=f"{README}:12"),
        Fact("The README credits the robot meshes and specs to franka_ros and the Franka control_parameters page",
             source="vendor_doc", ref=f"{README}:17-21"),
        Fact("The card's first model is the MJCF scene whose root element is "
             "'<mujoco model=\"bi-franka_panda v200\">'", source="upstream_code", ref=f"{SCENE}:1"),
        Fact("The bi-franka scene includes assets/basic_scene.xml, assets/assets.xml and assets/gripper_assets.xml, "
             "and sets an empty compiler meshdir", source="upstream_code", ref=f"{SCENE}:10-13"),
        Fact("The bi-franka scene is a torso with a leftarm that includes assets/chain0.xml and a rightarm that "
             "includes assets/chain1.xml", source="upstream_code", ref=f"{SCENE}:23-35"),
        Fact("The bi-franka scene includes the left arm actuator set assets/actuator0.xml and the two-arm actuator "
             "set assets/actuator1.xml", source="upstream_code", ref=f"{SCENE}:41-42"),
        Fact("The compiler angle is radian, so the joint ranges of the model are radians", source="upstream_code",
             ref=f"{ASSETS}:10"),
        Fact("The model sets an explicit option timestep of 0.002 s", source="upstream_code", ref=f"{ASSETS}:12"),
        Fact("The panda default class gives its position actuators ctrllimited true and forcelimited true, and the "
             "joint default is limited true with axis 0 0 1", source="upstream_code", ref=f"{ASSETS}:42-44"),
        Fact("The finger default class gives its joints damping 100 and armature 5, and its position actuators a "
             "user tuple", source="upstream_code", ref=f"{ASSETS}:61-64"),
        Fact("The left arm is seven hinge joints with ranges -2.8973 to 2.8973 (panda0_joint1), -1.7628 to 1.7628 "
             "(panda0_joint2), -2.8973 to 2.8973 (panda0_joint3), -3.0718 to -0.4 (panda0_joint4), -2.8973 to "
             "2.8973 (panda0_joint5), -1.6573 to 2.1127 (panda0_joint6) and -2.8973 to 2.8973 (panda0_joint7)",
             source="upstream_code", ref=f"{CHAIN0}:16-46"),
        Fact("The right arm is seven hinge joints with ranges -2.9671 to 2.9671 (panda1_joint1), -1.8326 to 1.8326 "
             "(panda1_joint2), -2.9671 to 2.9671 (panda1_joint3), -3.0718 to -0.4 (panda1_joint4), -2.9671 to "
             "2.9671 (panda1_joint5), -1.6573 to 2.1127 (panda1_joint6) and -2.8973 to 2.8973 (panda1_joint7)",
             source="upstream_code", ref=f"{CHAIN1}:14-46"),
        Fact("panda0_finger_joint1 and panda0_finger_joint2 are slide joints with range 0 to 0.04 m",
             source="upstream_code", ref=f"{CHAIN0}:62-88"),
        Fact("panda1_finger_joint1 and panda1_finger_joint2 are slide joints with range 0 to 0.04 m",
             source="upstream_code", ref=f"{CHAIN1}:60-84"),
        Fact("The left arm has seven position actuators, panda0_joint1 to panda0_joint7, with ctrlranges -2.9671 to "
             "2.9671, -1.8326 to 1.8326, -2.9671 to 2.9671, -3.1416 to 0.0, -2.9671 to 2.9671, -1.66 to 2.1817 and "
             "-2.9671 to 2.9671", source="upstream_code", ref=f"{ACTUATOR0}:11-17"),
        Fact("The right arm has seven position actuators, panda1_joint1 to panda1_joint7, with ctrlranges -2.9671 to "
             "2.9671, -1.8326 to 1.8326, -2.9671 to 2.9671, -3.1416 to 0.0, -2.9671 to 2.9671, -0.0873 to 3.8223 "
             "and -0.0873 to 3.8223", source="upstream_code", ref=f"{ACTUATOR1}:10-16"),
        Fact("The right arm's two finger joints have position actuators panda1_leftfinger and panda1_rightfinger "
             "with ctrlrange 0 to 0.04", source="upstream_code", ref=f"{ACTUATOR1}:17-18"),
        Fact("The model declares a Franka_wrist_cam camera and an end_effector site on panda0_link7",
             source="upstream_code", ref=f"{CHAIN0}:52-53"),
        Fact("The model's mesh assets are STL files under meshes/collision and meshes/visual, with a 1.01 scale on "
             "the dark visual meshes", source="upstream_code", ref=f"{ASSETS}:16-38"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch, and the integration state stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its step is a placeholder
    #: first-order motion, so the level is F0.  The real simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, determinism or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random number: one reset state and ctrl sequence repeat the same "
                     "first-order update (fake.py mj_step).  cap.world.reset.v1 restores the stand-in's zeroed "
                     "data and takes no seed that changes it; the repeatability is fake.py's placeholder, not a "
                     "MuJoCo result",
        },
        # The model states the 2 ms step (assets/assets.xml:12, <option timestep="0.002"/>); fake.py reads it as
        # the duration of its placeholder motion, so the number is upstream and the integration is not.
        "timestep_ms": 2.0,
        # The stand-in never sleeps: a tick advances its placeholder motion only (realtime_factor 0), and the
        # bridge advances it only inside cap.world.step.v1 (lockstep).
        "realtime_factor": 0,
        "clock": "lockstep",
        # The bridge's mujoco_basic_v1 checkpoint restores time, qpos, qvel and ctrl for the stand-in (its own
        # mj_getState/mj_setState are not selected: fake.py has no component state flags), so reset and snapshot
        # are full inside the stand-in, not the engine's integration state.
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control value and models "
            "no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, contacts and "
            "actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh or texture of the asset directory and resolves no contact, equality or "
            "tendon constraint: the STL meshes of assets/assets.xml:16-38 are not read, and the collision geoms of "
            "assets/assets.xml:52-54 and the ground plane of assets/basic_scene.xml:37 produce no contact",
            "the stand-in does not enforce joint limits, while MuJoCo stops a joint at its range.  The bridge "
            "bounds ctrl by each actuator's ctrlrange, and several ctrlranges are wider than the joint range (for "
            "example panda0_joint1 at assets/actuator0.xml:11 against assets/chain0.xml:16), so a fake step can "
            "pass a joint range that MuJoCo would clamp",
            "the stand-in's snapshot uses the bridge's mujoco_basic_v1 checkpoint (time, qpos, qvel, ctrl), not "
            "mjSTATE_INTEGRATION of the engine: fake.py defines mj_stateSize/mj_getState/mj_setState but no "
            "component state flags, so the bridge cannot use the integration profile; a snapshot is exact only "
            "inside the stand-in",
            "no rendering or sensor publication: the Franka_wrist_cam camera (assets/chain0.xml:52) and the "
            "jointpos/jointvel sensors (assets/assets.xml:70-85, assets/gripper_assets.xml:22-27) are not exposed; "
            "the bridge publishes only time, qpos, qvel and ctrl",
            "no wall-clock pacing (realtime_factor 0); ticks advance the stand-in's placeholder step only",
            "the fake was not compared with a MuJoCo trajectory, and no physical Franka robot is modelled or "
            "validated against the hardware",
        ],
    }
    #: The real simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: fidelity_by_backend paragraph).  ``backends`` does not list ``sim``, so ``MujocoDriver.open_native`` leaves
    #: ``native`` None and ``MujocoBridge`` imports the real ``mujoco`` library and steps the pinned
    #: ``bi-franka_panda.xml`` with ``mujoco.mj_step``.  Every value below cites the upstream line that states it
    #: at the pinned commit; where the clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The repository is "Franka panda mujoco models" (README.md:2) and the scene is a MuJoCo MJCF
            # document: bi-franka_panda.xml:1 is <mujoco model="bi-franka_panda v200">; sim.lock.json resolves
            # mujoco==3.17.0.  The clone has no controller or step loop; the SDK's MujocoBridge supplies the
            # step, mujoco.mj_step, on the model's own timestep.
            "engine": "mujoco:bi-franka_panda v200",
            # F1: a rigid-body MJCF with collision geoms (the panda_col default sets contype/conaffinity 1 at
            # assets/assets.xml:52-54 and the arm geoms use it, e.g. assets/chain0.xml:14), a ground plane
            # (assets/basic_scene.xml:37) and finger contacts with condim 6 (assets/assets.xml:63), stepped by
            # MuJoCo.  Not F2: the model declares position servos and joint sensors but no noise model, and the
            # bridge publishes no sensor or actuator state.
            "fidelity_level": "F1",
            "determinism": {
                # The clone has no seed, random-number or randomisation code: the served MJCF declares a timestep
                # (assets/assets.xml:12) and no seed or randomisation element; the bridge's reset restores the
                # model defaults with mj_resetData + mj_forward.  No seed selects or replays a trajectory.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism guarantee; the served "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model defaults "
                         "with mj_resetData + mj_forward and does not use it, so no seed reproduces or selects a "
                         "trajectory.  MuJoCo repeats a run only for one engine build, model and options, which "
                         "this clone does not state",
            },
            # assets/assets.xml:12 is <option timestep="0.002"/> and the bridge reads model.opt.timestep; the
            # clone states no frame-skip or control-decimation constant.
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing statement; the SDK bridge calls mj_step only for the ticks a
            # cap.world.step.v1 request asks for and does not sleep, so realtime_factor is 0 (not paced).
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the full model defaults (time, qpos, qvel, ctrl);
            # the scene declares no keyframe.
            "reset": "full",
            # mujoco==3.17.0 (sim.lock.json) provides mj_getState/mj_setState, so the bridge restores
            # mjSTATE_INTEGRATION; the model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and the position servos are the MJCF's (the panda_col "
                "collision default at assets/assets.xml:52-54 and the arm geoms that use it, e.g. "
                "assets/chain0.xml:14, ground plane at assets/basic_scene.xml:37, finger contacts at "
                "assets/assets.xml:63, kp/forcerange at assets/actuator0.xml:11-17 and assets/actuator1.xml:10-18); "
                "the model also declares jointpos/jointvel sensors (assets/assets.xml:70-85, "
                "assets/gripper_assets.xml:22-27) but no noise model, and the bridge publishes no sensor or actuator "
                "state, so F2 is not claimed",
                "contact, friction, inertia and actuator parameters come from the model file where it states "
                "them (masses at assets/chain0.xml:14 and below, the right arm's collision geoms at "
                "assets/chain1.xml:12 and below, finger friction at assets/assets.xml:63, position gains at "
                "assets/actuator0.xml:11-17); the panda_col arm collision default and the ground geom "
                "(assets/assets.xml:52-54, assets/basic_scene.xml:37) state no friction, condim, solref or "
                "solimp, so those are MuJoCo defaults.  None was compared with a physical Franka; no physical "
                "device was measured, so F3 is not claimed",
                "the clone states no seed control, randomisation or determinism guarantee; the served reset "
                "restores the model defaults with mj_resetData + mj_forward and takes no seed that changes a "
                "trajectory",
                "no wall-clock pacing: the clone states no real-time factor and no frame-skip or control-decimation "
                "constant; assets/assets.xml:12 declares only the 2 ms timestep, so realtime_factor is 0 and the "
                "bridge does not pace to the wall clock",
                "the clone states no reset or snapshot/restore semantics; the served reset is the SDK bridge's "
                "mj_resetData + mj_forward and the served snapshot is the bridge's mjSTATE_INTEGRATION codec, not "
                "a model feature; neither certifies callbacks, plugins, RNG or hardware fidelity",
                "the upstream is a model collection with no controller, environment or step loop; this package "
                "serves the bare MJCF through the MuJoCo bridge, whose step is mujoco.mj_step",
                "no rendering or sensor publication: the bridge exposes time, qpos, qvel and ctrl, not the "
                "Franka_wrist_cam camera (assets/chain0.xml:52) or the jointpos/jointvel sensors "
                "(assets/assets.xml:70-85, assets/gripper_assets.xml:22-27)",
                "the left gripper has no actuator: assets/actuator0.xml declares only the seven left arm actuators, "
                "so the two left finger joints (assets/chain0.xml:62 and :88) are unactuated; only the right "
                "finger joints have the two position actuators of assets/actuator1.xml:17-18",
                "several actuator ctrlranges are wider than the joint range (for example panda0_joint1 ctrlrange "
                "-2.9671 to 2.9671 at assets/actuator0.xml:11 against the joint range -2.8973 to 2.8973 at "
                "assets/chain0.xml:16), so a ctrl inside the served envelope can drive the position servo against "
                "its joint limit",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator; no physical Franka robot was measured and nothing was validated against the hardware",
            ],
        },
    }
