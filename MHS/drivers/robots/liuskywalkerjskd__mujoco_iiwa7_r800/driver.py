"""OpenMHS driver for gh.liuskywalkerjskd/mujoco_iiwa7_r800: the KUKA LBR iiwa 7 R800 MuJoCo model.

A ``MujocoDriver`` is configuration only: ``model_path`` names the MJCF model (the card's ``models[0]``,
``iiwa7_mjcf/iiwa7_tuned.xml``) and the bridge derives the contract from the model it loads.  ``cap.world.step.v1``
takes ``{ticks, action: {ctrl: [7 numbers]}}``, bounded per actuator by the model's ``actuator_ctrlrange``
(the seven arm joints); ``cap.world.reset.v1`` takes ``{seed}`` and restores the model defaults.  The world state is
the integration state of the model (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The gate cannot install MuJoCo where it runs (no network, no pip), so the ``fake`` backend is this package's
stand-in ``mujoco`` module (fake.py).  It parses the model file for the model shape (seven hinge joints, seven
actuators and their control ranges) and advances a placeholder first-order motion, not MuJoCo's physics; the
fidelity ``gaps`` say so.  The class-level ``fidelity`` is that stand-in's F0 contract; ``fidelity_by_backend["sim"]``
is the real MuJoCo simulator's complete F1 contract.  A backend name that ``backends`` does not list imports the real
``mujoco`` module and loads the same file; that path was not run here.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of the clone at commit bf300255e9b511b6ad43ab40727347033a2619dd.
This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to the clone root.
MODEL = "iiwa7_mjcf/iiwa7_tuned.xml"
#: The same file, relative to this package (the clone under robots/ at the pinned commit stays read-only).
MODEL_PATH = "../../../../robots/liuskywalkerjskd/mujoco_iiwa7_r800/" + MODEL
README = "README.md"
TUNING = "TUNING_REPORT.md"
CONTROLLER = "iiwa7_controller/controller.py"


class Iiwa7MuJoCo(MujocoDriver):
    device_id = "iiwa7"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "KUKA LBR iiwa 7 R800 (MuJoCo MJCF)"
    vendor, model = "KUKA / liuskywalkerjskd iiwa7-mujoco", "LBR iiwa 7 R800"
    tags = ["arm", "iiwa7", "kuka", "manipulator", "mujoco", "robot", "simulation"]
    facts = [
        Fact("The package's model is the MJCF file iiwa7_mjcf/iiwa7_tuned.xml, whose root element is "
             "'<mujoco model=\"iiwa7_tuned\">'", source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The model declares angle=radian with autolimits=true, so its joint and control ranges are radians",
             source="upstream_code", ref=f"{MODEL}:23"),
        Fact("The model uses the implicitfast integrator with a timestep of 0.002 s", source="upstream_code",
             ref=f"{MODEL}:25"),
        Fact("The model header describes its tuning as a general actuator with gaintype=fixed, biastype=affine, "
             "gainprm=2000 and biasprm '0 -2000 -200' (PD kp=2000 kd=200), per-joint forcerange, armature 0.1 and "
             "seven contact excludes", source="upstream_code", ref=f"{MODEL}:14-20"),
        Fact("The iiwa default class gives every arm joint the axis 0 0 1, damping 0.5 and armature 0.1, and the "
             "default general actuators gaintype=fixed, biastype=affine, gainprm=2000 and biasprm '0 -2000 -200'",
             source="upstream_code", ref=f"{MODEL}:28-30"),
        Fact("The joint1 default class sets the joint range -2.96706 to 2.96706 rad and the matching ctrlrange, "
             "with a forcerange of -176 to 176", source="upstream_code", ref=f"{MODEL}:31-34"),
        Fact("The joint2 default class sets the joint range -2.09440 to 2.09440 rad and the matching ctrlrange, "
             "with a forcerange of -176 to 176", source="upstream_code", ref=f"{MODEL}:35-38"),
        Fact("The joint3_mid default class sets the joint range -2.96706 to 2.96706 rad and the matching ctrlrange, "
             "with a forcerange of -110 to 110", source="upstream_code", ref=f"{MODEL}:39-42"),
        Fact("The joint4_mid default class sets the joint range -2.09440 to 2.09440 rad and ref 1.5708, with the "
             "matching ctrlrange and a forcerange of -110 to 110", source="upstream_code", ref=f"{MODEL}:43-46"),
        Fact("The joint5_mid default class sets the joint range -2.96706 to 2.96706 rad and the matching ctrlrange, "
             "with a forcerange of -110 to 110", source="upstream_code", ref=f"{MODEL}:47-50"),
        Fact("The joint6_distal default class sets the joint range -2.09440 to 2.09440 rad and ref -1.5708, with "
             "the matching ctrlrange and a forcerange of -40 to 40", source="upstream_code", ref=f"{MODEL}:51-54"),
        Fact("The joint7_distal default class sets the joint range -3.05433 to 3.05433 rad and the matching "
             "ctrlrange, with a forcerange of -40 to 40", source="upstream_code", ref=f"{MODEL}:55-58"),
        Fact("The model has seven joints, iiwa_joint_1 to iiwa_joint_7, on the link bodies iiwa_link_1 to "
             "iiwa_link_7", source="upstream_code", ref=f"{MODEL}:102-153"),
        Fact("The model has seven general actuators, actuator1 to actuator7, on iiwa_joint_1 to iiwa_joint_7, each "
             "naming the matching joint default class so it takes that class's ctrlrange",
             source="upstream_code", ref=f"{MODEL}:174-182"),
        Fact("The arm's tool point is the site attachment_site at 0 0 0.05 on iiwa_link_7, 5 cm along its local +Z",
             source="upstream_code", ref=f"{MODEL}:147-153"),
        Fact("The model excludes seven non-adjacent body pairs from collision, from iiwa_link_0/iiwa_link_1 to "
             "iiwa_link_5/iiwa_link_7", source="upstream_code", ref=f"{MODEL}:164-172"),
        Fact("The model has one home keyframe whose qpos and ctrl are all zeros", source="upstream_code",
             ref=f"{MODEL}:184-190"),
        Fact("iiwa7_tuned.xml is the MuJoCo (MJCF) model of the KUKA LBR iiwa 7 R800, converted from the ROS "
             "iiwa_stack URDF and tuned to mujoco_menagerie/kuka_iiwa_14 engineering conventions",
             source="vendor_doc", ref=f"{README}:3-5"),
        Fact("The home keyframe matches the real robot's ready pose of J4 = -90 degrees and J6 = +90 degrees, with "
             "the other joints at 0 degrees", source="vendor_doc", ref=f"{README}:319-322"),
        Fact("Because iiwa7.xml sets ref=+1.5708 on J4 and ref=-1.5708 on J6, qpos zero is that home pose; the "
             "physical angle is qpos - ref", source="vendor_doc", ref=f"{README}:330-337"),
        Fact("The pose API takes a 7-vector [x, y, z, qx, qy, qz, qw] in the base frame, in metres and with the "
             "quaternion in xyzw order", source="vendor_doc", ref=f"{README}:131-141"),
        Fact("The controller drives only the seven arm joints: ARM_NV = 7 and ARM_NU = 7, so any gripper channel "
             "beyond them stays independent", source="upstream_code", ref=f"{CONTROLLER}:47-50"),
        Fact("The tuned model's forcerange is -176 to 176 N m for J1/J2, -110 to 110 N m for J3 to J5 and -40 to "
             "40 N m for J6/J7, from the iiwa7 datasheet", source="vendor_doc", ref=f"{TUNING}:21"),
        Fact("The clone also ships iiwa7_with_gripper.xml (the arm plus a Robotiq 2F-85 on the flange) and "
             "robotiq_2f85.xml (the standalone gripper)", source="vendor_doc", ref=f"{README}:188-197"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it
    #: parses iiwa7_mjcf/iiwa7_tuned.xml for the model shape and actuator control ranges and integrates a
    #: placeholder first-order joint motion.  That is kinematic/analytic, so the level is F0 and the gaps say that
    #: dynamics are absent (FID-041).  The real simulator's own complete contract is ``fidelity_by_backend["sim"]``
    #: below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "fake.py draws no random number: mj_resetData restores fixed zeros and mj_step applies the same "
                     "placeholder first-order update for the same ctrl sequence, so a reset repeats the stand-in "
                     "exactly. That repeatability is fake.py's, not MuJoCo's; cap.world.reset.v1 accepts a seed for "
                     "the class contract and ignores it, so no seed selects a different state.",
        },
        # fake.py parses the model's <option timestep="0.002"/> (iiwa7_mjcf/iiwa7_tuned.xml:25) and uses that value
        # as its step; the placeholder fraction is fake.py's own.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # The bridge offers snapshots on every backend; on the stand-in they use the basic profile (the stand-in has
        # no mj_getState/mj_setState/mj_stateSize), not MuJoCo's full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses "
            "iiwa7_mjcf/iiwa7_tuned.xml for the seven hinge joints, the seven actuators and their control ranges, "
            "then moves each actuated joint a placeholder fraction toward its control value; it computes no "
            "inertia, torque, contact, friction, actuator or sensor dynamics and never calls mujoco.mj_step, so no "
            "trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture and resolves no contact, equality or tendon constraint: the "
            "model's visual and collision meshes (iiwa7_mjcf/iiwa7_tuned.xml:68-95) and its seven contact excludes "
            "(iiwa7_mjcf/iiwa7_tuned.xml:164-172) are not simulated",
            "the stand-in does not apply the model's inertials (iiwa7_mjcf/iiwa7_tuned.xml:102-153), its damping "
            "0.5, armature 0.1, PD gains kp=2000 and kd=200 (iiwa7_mjcf/iiwa7_tuned.xml:14-20 and :28-30), or its "
            "per-joint forceranges (iiwa7_mjcf/iiwa7_tuned.xml:31-58)",
            "timestep_ms 2.0 is the model's <option timestep=\"0.002\"/> (iiwa7_mjcf/iiwa7_tuned.xml:25), which "
            "fake.py parses; the stand-in's integration is still a placeholder, not MuJoCo's implicitfast step",
            "snapshot and restore are the bridge's basic checkpoint profile (time, qpos, qvel, ctrl and actuator "
            "activation), because the stand-in has no mj_getState, mj_setState or mj_stateSize; MuJoCo's full "
            "integration state, warm-start and derived quantities are not preserved",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the parsed 2 ms step only",
            "no rendering, camera or sensor output is served; the stand-in exposes only the bridge's time, qpos, "
            "qvel and ctrl state",
            "only the card's first model is served: the composite iiwa7_with_gripper.xml (eight actuators, the "
            "gripper on ctrl[7]) and the standalone robotiq_2f85.xml are not served by this package "
            "(README.md:188-197)",
            "no physical iiwa7 robot is modelled and nothing was validated against KUKA hardware; MuJoCo itself "
            "was not importable where the gate ran, so the stand-in was not compared with the real engine",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  A backend that ``backends`` does not name (``sim``) leaves ``native`` None, so ``MujocoBridge``
    #: imports the installed ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Every value
    #: cites the line that states it for the served environment (the pinned clone for model data, the SDK bridge
    #: for bridge-owned behavior); where neither states it, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the clone's demo loop executes mujoco.mj_step (examples/demo_record.py:98); the served
            # bridge loads iiwa7_mjcf/iiwa7_tuned.xml (line 1) with mujoco.MjModel.from_xml_path and calls
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:163-172 and :568).  The upstream controller only
            # writes control signals (iiwa7_controller/controller.py:205-209 and :255-260).
            "engine": "mujoco",
            # F1: mj_step integrates the MJCF's rigid bodies, inertias, collision geoms and contacts.  The model
            # has seven jointed links with inertial elements (iiwa7_mjcf/iiwa7_tuned.xml:102-153), collision
            # meshes (iiwa7_mjcf/iiwa7_tuned.xml:68-95), seven contact excludes (:164-172) and seven general PD
            # actuators (:174-182).  No sensor, noise or external callback/plugin model is served, so F2 is not
            # claimed; the contact and actuator parameters are the model file's or MuJoCo's defaults and are not
            # validated against hardware (see gaps).
            "fidelity_level": "F1",
            "determinism": {
                # The pinned source states no seed control or determinism claim.  The served bridge reports
                # determinism "none" (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), stores its configured seed
                # (:103-114), and mj_resetData + mj_forward returns that seed without selecting a state
                # (:523-529).  No random call exists on the simulation path; no replay comparison was run.
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned source states no seed control and no determinism claim for its MuJoCo "
                         "simulation: the clone's demos call mujoco.mj_step (examples/demo_record.py:98) and no "
                         "seed or random function appears on the simulation path. The served bridge reports "
                         "determinism 'none' (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), stores its configured "
                         "seed (:103-114), and mj_resetData + mj_forward returns that seed without using it "
                         "(:523-529), so no seed selects or replays a trajectory. No replay comparison was run; "
                         "repeatability from one state is not established by the pinned source.",
            },
            # iiwa7_mjcf/iiwa7_tuned.xml:25 sets <option integrator="implicitfast" timestep="0.002"/>; the
            # served bridge reads model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and runs one
            # mj_step per tick (:562-570), so the physics step is 2 ms; the command's `ticks` input repeats that
            # engine step with the same ctrl, and the bridge adds no separate control period or frame skip.
            "timestep_ms": 2.0,
            # The served bridge never sleeps: a step command is the only thing that advances the loop
            # (MHS/sdk/src/mhs/bridge/mujoco.py:562-570).  The clone's demo loops compute a 30 fps frame skip
            # (examples/demo_record.py:71-75; examples/demo_ee_control.py:97-110) and the interactive viewer
            # sleeps to a control rate (examples/demo_spacemouse_teleop.py:419-427), but none of that is served,
            # so realtime_factor 0.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step loop
            # (MHS/sdk/src/mhs/bridge/mujoco.py:562-570); the bridge has no independent clock.
            "clock": "lockstep",
            # The served reset calls mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:523-529) and
            # restores qpos=qpos0, qvel=0, ctrl=0 and time=0.  qpos0 uses the model's ref values (J4=+1.5708,
            # J6=-1.5708; iiwa7_mjcf/iiwa7_tuned.xml:43-46 and :51-54), so the reset pose is the reference
            # (vertical) pose, not the all-zero home keyframe (:184-190).  The reset is still a full reset of the
            # model data.
            "reset": "full",
            # The SDK bridge offers mj_getState/mj_setState snapshots and restores mjSTATE_INTEGRATION when the
            # installed mujoco exposes the state API (MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and :785-812);
            # sim.lock.json resolves mujoco==3.17.0.  The pinned source states nothing about snapshot/restore.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mujoco.mj_step integrates the MJCF's rigid bodies, inertias, "
                "collision geoms and contacts (iiwa7_mjcf/iiwa7_tuned.xml:68-95, :102-153 and :164-172) and its "
                "seven general PD actuators (:174-182). The contact parameters (friction and solref/solimp, "
                "which the model leaves at MuJoCo's defaults), the seven contact excludes and the PD gains, "
                "forceranges, damping and armature are the model's or the engine's defaults; they are not "
                "validated against the physical iiwa7. The driver serves raw action.ctrl; no sensor, "
                "noise or external callback/plugin model is claimed, so F2 is not claimed",
                "the pinned source does not state which MuJoCo version or build its simulation was run with: the "
                "clone's demos call mujoco.mj_step (examples/demo_record.py:98) without naming an engine version, "
                "and the served environment resolves mujoco==3.17.0 from sim.lock.json, which is package metadata "
                "rather than an upstream statement",
                "timestep_ms 2.0 is the model's <option timestep=\"0.002\"/> (iiwa7_mjcf/iiwa7_tuned.xml:25); "
                "the clone's demos additionally run a 30 fps frame skip computed from FPS = 30 and "
                "model.opt.timestep (examples/demo_record.py:71-75; examples/demo_ee_control.py:97-110), but the "
                "served bridge applies no separate control period or frame skip: a step command's ticks input "
                "repeats the 2 ms mj_step with the same ctrl "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:562-570)",
                "no wall-clock pacing: the clone states no realtime factor for the served backend; its "
                "interactive viewer sleeps to a control rate (examples/demo_spacemouse_teleop.py:419-427), but "
                "the served bridge steps as fast as the caller steps and does not sleep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:562-570), so realtime_factor 0 and clock lockstep describe the "
                "served backend",
                "the pinned source states no determinism claim or seed control for this simulation: its demos "
                "call mujoco.mj_step (examples/demo_record.py:98) and no seed or random function appears on the "
                "simulation path. The served bridge reports determinism 'none' "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445), stores its configured seed (:103-114), and returns "
                "that seed from a reset that calls mj_resetData + mj_forward without using it (:523-529); no "
                "replay comparison was run",
                "the pinned source does not state the served reset: the bridge calls mj_resetData + mj_forward "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:523-529), restoring qpos=qpos0, qvel=0, ctrl=0 and time=0. "
                "qpos0 uses the model's ref values J4=+1.5708 and J6=-1.5708 (iiwa7_mjcf/iiwa7_tuned.xml:43-46 "
                "and :51-54), while the home keyframe qpos is all zeros (:184-190); the reset is the reference "
                "(vertical) pose, not the home keyframe, and the bridge exposes no keyframe reset",
                "snapshot_restore true is the SDK MuJoCo bridge's mj_getState/mj_setState integration checkpoint "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and :785-812), not an upstream feature; the pinned "
                "source states nothing about snapshot or restore",
                "only the card's first model is served: the composite iiwa7_with_gripper.xml (eight actuators, "
                "the gripper on ctrl[7]) and the standalone robotiq_2f85.xml are not served by this package "
                "(README.md:188-197)",
                "no rendering, camera or sensor output is served; the bridge exposes only time, qpos, qvel, ctrl, "
                "tick, timestep, seed and native_checkpoint (MHS/sdk/src/mhs/bridge/mujoco.py:488-508), while the "
                "upstream demos render with mujoco.Renderer (examples/demo_square.py:203)",
                "no physical iiwa7 is modelled and nothing was validated against KUKA hardware, so F3 is not "
                "claimed",
            ],
        },
    }
