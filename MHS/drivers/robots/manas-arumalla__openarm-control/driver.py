"""OpenMHS driver for gh.manas-arumalla/openarm-control: the OpenArm v2 unscrew scene (a MuJoCo world).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary model,
``v2/openarm_mujoco_v2/unscrew_scene.xml``, which attaches ``openarm_pedestal.xml`` and, through it,
``openarm_v20_bimanual.xml``.  The bridge loads the flattened scene with the MuJoCo engine, derives
``cap.world.step.v1``'s ``action.ctrl`` from each actuator's ``ctrlrange`` in MuJoCo's compile order (the scene's
``cap_lift_drive``, then the 16 arm position actuators copied from the attach), writes ``data.ctrl``, runs
``mj_step`` for ``ticks`` and serves ``cap.world.reset.v1`` with
``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical arm is driven.  The scene and its attached
models are read from the read-only clone at the pinned commit and are not copied into this package.  MuJoCo is not
installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py), which reads the same model tree but integrates a placeholder first-order motion instead of the engine's
physics.  That backend publishes fidelity level F0 (kinematic stand-in, no dynamics).  A backend name ``backends``
does not list (``sim``) imports the real ``mujoco`` module and steps the same scene; that path has its own F1
contract in ``fidelity_by_backend``, and each of its values cites the upstream line that states it.

The card's entry symbols are Gymnasium task environment classes, not MJCF files; the family-config ``MujocoDriver``
serves the card's models[0] as a raw simulated world, and the task environment's observations, reward and episode
logic are not served (RESULT.json notes).

Every Fact cites a line of the clone at commit 14ea59faad6706b9add5d7f8d386e43239a6360f.  This package is
model-authored and unreviewed.  The acceptance gate checks the fake backend only.  ``sim.lock.json`` records a
simulator run on 2026-11-28; this package does not re-execute it, and no physical arm was run.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

SCENE = "v2/openarm_mujoco_v2/unscrew_scene.xml"
PEDESTAL = "v2/openarm_mujoco_v2/openarm_pedestal.xml"
BIMANUAL = "v2/openarm_mujoco_v2/openarm_v20_bimanual.xml"
#: The card's models[0] relative to this package directory: the read-only clone at the pinned commit.
MODEL_PATH = "../../../../robots/manas-arumalla/openarm-control/" + SCENE


class OpenArmUnscrew(MujocoDriver):
    device_id = "openarm-unscrew"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "OpenArm v2 unscrew scene (MuJoCo)"
    vendor, model = "Manas Reddy Arumalla", "openarm_v20_unscrew MJCF"
    tags = ["mujoco", "openarm", "unscrew", "bottle-opening", "robot-arm", "simulation"]
    facts = [
        Fact("The repository is a control, motion-planning, bimanual-coordination and reinforcement-learning "
             "platform for the Enactic OpenArm v2 (7-DOF x 2 plus grippers) in MuJoCo", source="vendor_doc",
             ref="README.md:11-13"),
        Fact("The package maps the scene name 'unscrew' to v2/openarm_mujoco_v2/unscrew_scene.xml",
             source="upstream_code", ref="openarm_control/config.py:38-71"),
        Fact("The unscrew scene is the MJCF model openarm_v20_unscrew with a 0.002 s integration timestep",
             source="upstream_code", ref=f"{SCENE}:14-18"),
        Fact("The unscrew scene declares openarm_pedestal.xml as an attachable model asset and attaches model "
             "arm_pedestal in its worldbody", source="upstream_code", ref=f"{SCENE}:33-43"),
        Fact("The pedestal model declares openarm_v20_bimanual.xml as an attachable model asset and attaches model "
             "bimanual at a frame 0.698 m above the pedestal origin", source="upstream_code",
             ref=f"{PEDESTAL}:44-54"),
        Fact("The bimanual model is the MJCF model openarm_v20_visual with 16 position actuators, eight per arm "
             "(seven joints and one finger)", source="upstream_code", ref=f"{BIMANUAL}:349-365"),
        Fact("The left arm control ranges are joint1 -3.49066 to 1.39626 rad, joint2 -3.31613 to 0.174533 rad, "
             "joint3 -1.5708 to 1.5708 rad, joint4 0 to 2.44346 rad, joint5 -1.5708 to 1.5708 rad, joint6 "
             "-0.785398 to 0.785398 rad, joint7 -1.5708 to 1.5708 rad and the finger 0 to 0.7854",
             source="upstream_code", ref=f"{BIMANUAL}:350-357"),
        Fact("The right arm control ranges are joint1 -1.39626 to 3.49066 rad, joint2 -0.174533 to 3.31613 rad, "
             "joint3 -1.5708 to 1.5708 rad, joint4 0 to 2.44346 rad, joint5 -1.5708 to 1.5708 rad, joint6 "
             "-0.785398 to 0.785398 rad, joint7 -1.5708 to 1.5708 rad and the finger -0.7854 to 0",
             source="upstream_code", ref=f"{BIMANUAL}:358-365"),
        Fact("The scene adds the cap_lift_drive position actuator on the cap_lift joint with control range 0 to "
             "0.12", source="upstream_code", ref=f"{SCENE}:82"),
        Fact("The cap has a hinge turn joint and a slide lift joint with a 0 to 0.12 range", source="upstream_code",
             ref=f"{SCENE}:60-61"),
        Fact("The ready keyframe states nq = 20 as left arm coordinates 0-8, right arm coordinates 9-17, cap_turn "
             "18 and cap_lift 19", source="upstream_code", ref=f"{SCENE}:85-91"),
        Fact("Each hand's two finger joints are coupled by a joint equality constraint", source="upstream_code",
             ref=f"{BIMANUAL}:345-348"),
        Fact("The arm joint classes motor_DM8009, motor_DM4340, motor_DM4310 and motor_DM3507 default to hinge "
             "joints, and the finger class defaults to a limited hinge joint", source="upstream_code",
             ref=f"{BIMANUAL}:22-40"),
        Fact("The package requires Python 3.10 or newer, pins mujoco==3.8.1 and depends on numpy",
             source="upstream_code", ref="pyproject.toml:10-23"),
        Fact("The unscrew demo loads the scene with mujoco.MjModel.from_xml_path, creates MjData and resets to the "
             "ready keyframe", source="upstream_code", ref="openarm_control/demos/demo_unscrew.py:27-31"),
        Fact("The headless unscrew demo advances the loaded model in a loop of mujoco.mj_step calls and does not "
             "sleep", source="upstream_code", ref="openarm_control/demos/demo_unscrew.py:43-44"),
        Fact("The interactive unscrew demo runs the task with dt_realtime=True and then keeps calling "
             "mujoco.mj_step while the viewer is open", source="upstream_code",
             ref="openarm_control/demos/demo_unscrew.py:57-61"),
        Fact("The unscrew scene's table top and bottle stand, body, neck, cap and knob geoms set contype 1 and "
             "conaffinity 1", source="upstream_code", ref=f"{SCENE}:47-67"),
        Fact("The implementation log states that the physics mj_step is bit-identical, unlike numpy BLAS results "
             "that change when torch is imported", source="upstream_code",
             ref="docs/IMPLEMENTATION_LOG.md:1040"),
        Fact("The implementation log describes the single-arm unscrew scene as a clamped bottle whose threaded cap "
             "has a turn hinge, a lift slide and a lift actuator", source="vendor_doc",
             ref="docs/IMPLEMENTATION_LOG.md:1285-1287"),
        Fact("The OpenArm v2 MuJoCo model under v2/openarm_mujoco_v2 (meshes and MJCF) is attributed to Enactic, "
             "Inc. under Apache-2.0", source="vendor_doc", ref="docs/MODELS.md:61-62"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: Fidelity of the backend the gate opens (fake.py).  F0: positions follow the control target directly.
    #: There are no forces and no contacts (spec 05-fidelity, F0 row).  ``fidelity_by_backend["sim"]`` is the
    #: real engine.  The 2 ms step is the scene's own option (unscrew_scene.xml:18), which the stand-in reads.
    fidelity = {
        "engine": "analytic:stand-in mujoco module (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The stand-in repeats the same first-order update for the same ctrl sequence from the zeroed "
                     "reset.  It draws no random numbers and takes no seed.  That repeatability is the placeholder "
                     "in fake.py, not MuJoCo's mj_step.",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "no dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  Its mj_step moves "
            "each actuated joint a fixed fraction of the way toward its control target.  It parses the scene, "
            "follows openarm_pedestal.xml and openarm_v20_bimanual.xml, and takes the 2 ms step, the 20 qpos "
            "coordinates, the 20 dof coordinates and the 17 actuator ctrlranges from that tree.  ctrl index order "
            "is MuJoCo 3.8.1's compile order for this scene (cap_lift_drive from unscrew_scene.xml:82, then the "
            "16 arm actuators from openarm_v20_bimanual.xml:349-365).  It computes no forces, inertias, contacts, "
            "tendons, finger equalities or actuator dynamics, so no trajectory here is a MuJoCo result",
            "the meshes and textures under v2/openarm_mujoco_v2/assets are not loaded by the stand-in; a real "
            "engine load needs them beside the scene, which the pinned clone provides",
            "the bridge's reset calls mj_resetData and starts from the model defaults (zero qpos in the stand-in), "
            "not from the ready keyframe of unscrew_scene.xml:85-91; a client that wants that pose must send its "
            "qpos and step",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's 2 ms step only",
            "no rendering, cameras or sensor publication: the scene's tablecam and frontcam are not exposed as an "
            "observation, only the bridge's time, qpos, qvel and ctrl state is",
            "the upstream task logic on top of the model (UnscrewTask, the demo controller and its rewards) is not "
            "served; this package exposes the raw model through the stand-in",
            "the stand-in snapshot covers time, qpos, qvel and ctrl only; MuJoCo's mjSTATE_INTEGRATION also covers "
            "act, warm-start and mocap fields, which this model does not use",
            "the model is a simulation asset for OpenArm: no physical arm is modelled or controlled and nothing "
            "here was validated against the hardware",
        ],
    }
    #: The real simulator (backend ``sim``: the pinned mujoco module stepping unscrew_scene.xml).  Each value
    #: cites the upstream line that states it.  Entries replace the fake contract for that backend only.
    fidelity_by_backend = {
        "sim": {
            # unscrew_scene.xml:14 is `<mujoco model="openarm_v20_unscrew">`.  demo_unscrew.py:44 steps it
            # with mujoco.mj_step.  pyproject.toml:22 pins mujoco==3.8.1.
            "engine": "mujoco:openarm_v20_unscrew",
            # F1, not F0: a rigid-body MJCF (unscrew_scene.xml:14) whose geoms declare contact
            # (unscrew_scene.xml:47-67) and whose position actuators declare kp and kv (unscrew_scene.xml:82,
            # openarm_v20_bimanual.xml:350-365), integrated by mujoco.mj_step (demo_unscrew.py:44).  Not F2:
            # the scene declares cameras (unscrew_scene.xml:40-41) and no sensor noise model.
            "fidelity_level": "F1",
            "determinism": {
                # kind exact: docs/IMPLEMENTATION_LOG.md:1040 states that the physics mj_step is bit-identical.
                # seed_control none: demo_unscrew.py:29-30 resets with mj_resetDataKeyframe and passes no seed.
                "kind": "exact",
                "seed_control": "none",
                "notes": "docs/IMPLEMENTATION_LOG.md:1040 states that the physics mj_step is bit-identical.  "
                         "The unscrew scene declares no random draw.  seed_control is none: the demo reset "
                         "(openarm_control/demos/demo_unscrew.py:29-30) is mj_resetDataKeyframe to the ready "
                         "keyframe and takes no seed, and the bridge reset does not use one either.",
            },
            # unscrew_scene.xml:18 is `<option timestep="0.002"/>` (2 ms).
            "timestep_ms": 2.0,
            # demo_unscrew.py:43-44 calls mj_step in a loop and does not sleep, so the served path is not paced.
            "realtime_factor": 0,
            # The same headless loop advances simulated time only when the caller steps.
            "clock": "lockstep",
            # demo_unscrew.py:29-31 replaces the whole data state (keyframe, then mj_forward): a full reset.
            # The bridge's full reset is mj_resetData, which the gaps distinguish from that keyframe.
            "reset": "full",
            # The bridge restores mjSTATE_INTEGRATION when the module pinned at pyproject.toml:22 provides it.
            # This repository does not call mj_getState itself.
            "snapshot_restore": True,
            "gaps": [
                "contact and actuator fidelity are the MJCF's and were not validated against a physical arm: "
                "the table top and the bottle geoms set contype 1 and conaffinity 1 (unscrew_scene.xml:47-67), "
                "cap_lift_drive is a position actuator with kp and kv (unscrew_scene.xml:82), and the 16 arm "
                "actuators are position servos with kp and kv (openarm_v20_bimanual.xml:350-365).  This is "
                "rigid-body MuJoCo stepped by mujoco.mj_step (demo_unscrew.py:44), not an F2 sensor or noise "
                "model: the scene declares tablecam and frontcam (unscrew_scene.xml:40-41) and no sensor noise",
                "the served reset is the bridge's mj_resetData to the model defaults.  The upstream demo resets "
                "to the ready keyframe with mj_resetDataKeyframe and then mj_forward (demo_unscrew.py:29-31); "
                "this contract does not apply that keyframe",
                "no rendering or camera stream is served.  The scene declares tablecam and frontcam "
                "(unscrew_scene.xml:40-41); the bridge state is time, qpos, qvel and ctrl",
                "UnscrewTask and the demo's scripted unscrew are not served (demo_unscrew.py:41).  The served "
                "step is the raw model advanced by mujoco.mj_step (demo_unscrew.py:44)",
                "the headless demo advances only when it calls mj_step and does not sleep (demo_unscrew.py:43-44), "
                "which is this lockstep clock with realtime_factor 0.  The interactive viewer passes "
                "dt_realtime=True (demo_unscrew.py:58) and that paced loop is not what this contract serves",
                "no physical OpenArm is modelled or controlled.  The engine is the pinned MuJoCo 3.8.1 "
                "(pyproject.toml:22) loading v2/openarm_mujoco_v2/unscrew_scene.xml, not a hardware validation",
            ],
        },
    }
