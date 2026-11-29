"""OpenMHS driver for gh.nimazareian/quadruped-rl-locomotion: the Unitree Go1 torque MJCF scene (MuJoCo family).

A ``MujocoDriver`` is configuration only: ``model_path`` names the MJCF scene and the bridge derives the whole
contract from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [12 numbers]}}``; every
``ctrl`` element is checked against the model's ``actuator_ctrlrange`` (the torque motors state ``-1.0 1.0``) before
``data.ctrl`` is written, then ``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults
with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).  The device is simulated (R0): there is no hardware backend,
no e-stop path to a machine and no operator-required limit.

The package serves the card's ``unitree_go1/scene_torque.xml`` (models[1]), not models[0]: the upstream
``Go1MujocoEnv`` constructor defaults ``ctrl_type`` to ``"torque"`` and builds ``scene_{ctrl_type}.xml`` from it
(go1_mujoco_env.py:32-33), so the torque scene is the model the upstream environment loads by default.  Both scenes
state a control range for every actuator; this package keeps the default one.

``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py).  It reads the scene and its include for
the 12 motors, their control ranges, the free base, the 12 hinge joints and the 2 ms step, but its integration is a
placeholder torque response, not MuJoCo's physics; the class-level ``fidelity`` is the fake's F0 contract and its
``gaps`` list every difference.  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco``
module (requirements.txt:7 pins 2.3.0) and loads the same scene; ``fidelity_by_backend["sim"]`` is that model's F1
contract.  This package is model-authored and unreviewed.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[1], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "unitree_go1/scene_torque.xml"
MODEL_PATH = "../../../../robots/nimazareian/quadruped-rl-locomotion/" + MODEL
SCENE = "unitree_go1/scene_torque.xml"
ROBOT = "unitree_go1/go1_torque.xml"
ENV = "go1_mujoco_env.py"
README = "README.md"
MODEL_README = "unitree_go1/README.md"


class QuadrupedRl(MujocoDriver):
    device_id = "quadruped-rl-locomotion"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    mode, risk = "simulated", "R0"
    display_name = "Unitree Go1 quadruped (MuJoCo torque scene)"
    vendor, model = "nimazareian/quadruped-rl-locomotion", "Unitree Go1"
    tags = ["go1", "mujoco", "quadruped", "reinforcement-learning", "robot", "simulation", "unitree"]
    facts = [
        Fact("The repository is a custom Gymnasium environment for training quadruped locomotion with "
             "reinforcement learning in the MuJoCo simulator, set up for the Unitree Go1 robot", source="vendor_doc",
             ref=f"{README}:3"),
        Fact("The repository provides two MJCF models for the Go1: one tuned for position control with a "
             "proportional controller and one that directly takes torque values", source="vendor_doc",
             ref=f"{README}:5"),
        Fact("The environment imports MujocoEnv from gymnasium.envs.mujoco", source="upstream_code", ref=f"{ENV}:2"),
        Fact("The class Go1MujocoEnv subclasses that MujocoEnv", source="upstream_code", ref=f"{ENV}:21"),
        Fact("The Go1MujocoEnv constructor defaults ctrl_type to 'torque' and builds ./unitree_go1/scene_{ctrl_type}.xml, "
             "so its default model is unitree_go1/scene_torque.xml", source="upstream_code", ref=f"{ENV}:32-33"),
        Fact("The environment performs an action every 10 frames and its comment states dt 0.002 s, so one action "
             "covers 0.02 s (50 Hz)", source="upstream_code", ref=f"{ENV}:37"),
        Fact("The environment limits an episode to 15.0 s", source="upstream_code", ref=f"{ENV}:53"),
        Fact("The desired velocity is vx 0.5 m/s, vy 0 and wz 0 rad/s", source="upstream_code", ref=f"{ENV}:80-82"),
        Fact("An episode is healthy while the trunk height is between 0.22 and 0.65 m", source="upstream_code",
             ref=f"{ENV}:93"),
        Fact("The healthy roll and pitch ranges are +-10 degrees", source="upstream_code", ref=f"{ENV}:94-95"),
        Fact("The action is 12 torque values", source="upstream_code", ref=f"{ENV}:119"),
        Fact("The scene root is '<mujoco model=\"go1 scene\">' and it includes go1_torque.xml", source="upstream_code",
             ref=f"{SCENE}:1-2"),
        Fact("The robot model declares '<compiler angle=\"radian\" meshdir=\"assets\" autolimits=\"true\"/>', so its "
             "joint ranges are radians and its meshes are resolved from assets/", source="upstream_code",
             ref=f"{ROBOT}:2"),
        Fact("The model selects an elliptic friction cone with impratio 100", source="upstream_code",
             ref=f"{ROBOT}:4"),
        Fact("The global default sets a motor with ctrllimited true and ctrlrange -1.0 to 1.0", source="upstream_code",
             ref=f"{ROBOT}:7"),
        Fact("The robot trunk is a body at 0 0 0.445 with a free joint and mass 5.204 kg", source="upstream_code",
             ref=f"{ROBOT}:83-88"),
        Fact("The joint default classes give the abduction joints range -0.863 to 0.863, the hip joints -0.686 to "
             "4.501 and the knee joints -2.818 to -0.888 rad", source="upstream_code", ref=f"{ROBOT}:14-23"),
        Fact("The actuator block has 12 <motor> elements, one per leg joint; the hip and thigh motors state gear 23 "
             "and the calf motors gear 35", source="upstream_code", ref=f"{ROBOT}:212-228"),
        Fact("The home keyframe states qpos '0 0 0.30 1 0 0 0 0 0.9 -1.8 0 0.9 -1.8 0 0.9 -1.8 0 0.9 -1.8' and ctrl "
             "all zeros", source="upstream_code", ref=f"{ROBOT}:230-233"),
        Fact("The scene adds a plane geom named floor with a checker groundplane material", source="upstream_code",
             ref=f"{SCENE}:14-21"),
        Fact("The MJCF description is a simplified robot description of the Go1 derived from the publicly available "
             "Unitree URDF description", source="vendor_doc", ref=f"{MODEL_README}:7-11"),
        Fact("The model package requires MuJoCo 2.2.2 or later and is released under a BSD-3-Clause License",
             source="vendor_doc", ref=f"{MODEL_README}:3-27"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fidelity contract of the fake as deployed (spec 05-fidelity FID-002).  The fake stands in for the mujoco
    #: module and integrates a placeholder torque response, so it is F0; ``fidelity_by_backend["sim"]`` below is the
    #: contract of the real MuJoCo model.
    fidelity = {
        "engine": "mujoco:go1 scene",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "none",
            "notes": "the fake has no RNG: its transition is plain arithmetic on the MJCF's model shape. "
                     "Reset accepts the seed argument, restores a fixed start and echoes the configured seed 0 "
                     "(MHS/sdk/src/mhs/driver/families.py:2176-2183; "
                     "MHS/sdk/src/mhs/bridge/mujoco.py:103, :114, :522-529). The upstream reset draws qpos "
                     "noise and a desired velocity from numpy's generator (go1_mujoco_env.py:417-453), which the "
                     "fake does not model",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "F0, not the upstream's physics: the fake is a stand-in for the mujoco library and applies a "
            "placeholder torque response with no contact, gravity, inertia, constraint, actuator or sensor "
            "dynamics; it resolves only the scene and its include for the 12 motors, the -1.0 to 1.0 ctrlrange, "
            "the free base, the 12 hinge joints and the 2 ms step (unitree_go1/scene_torque.xml:1-2, "
            "unitree_go1/go1_torque.xml:7, :212-228)",
            "the fake loads no mesh, texture or material: the scene's floor and the robot's STL meshes "
            "(unitree_go1/scene_torque.xml:12-21, unitree_go1/go1_torque.xml:2) are not read",
            "the fake integrates only the actuated hinge joints; the free base stays at its initial pose, and "
            "snapshot/restore use the bridge's fallback state (time, qpos, qvel, act, ctrl) because the fake "
            "implements no mj_getState/mj_setState",
            "the upstream Go1MujocoEnv wraps the scene in gymnasium.envs.mujoco.MujocoEnv with frame_skip=10, a "
            "15 s episode limit, a reset to the home keyframe with 0.1 noise and a 50 Hz action rate "
            "(go1_mujoco_env.py:32-41, :53, :145-169, :417-440); this driver loads the scene directly through the "
            "MuJoCo bridge and exposes data.ctrl and the integration state instead",
            "the torque model commands the motors through gear 23 (hip and thigh) or 35 (calf) "
            "(unitree_go1/go1_torque.xml:212-228); the fake applies a placeholder torque scale, so actuator "
            "dynamics and the gearbox are not modelled",
            "no rendering, viewer, joystick, wall-clock pacing or training loop is modelled; the package is a local "
            "MuJoCo world, not the upstream reinforcement-learning environment or a physical Go1",
        ],
    }
    #: The real MuJoCo model's contract (spec 05-fidelity FID-002).  The sim backend imports the real ``mujoco``
    #: module (requirements.txt:7 pins 2.3.0) and loads the same scene (unitree_go1/scene_torque.xml:1).  The
    #: model's <option> (unitree_go1/go1_torque.xml:4) sets no timestep, so the pinned source's model files state
    #: no physics step; the upstream wrapper comment at go1_mujoco_env.py:37 gives 0.002 s and loading the scene
    #: with the pinned engine yields its 0.002 s default, so ``timestep_ms`` is 2.0 from that comment and the
    #: pinned engine default, and the gap says the model files do not state it.  The bridge steps ``mj_step``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:546-569) and resets with ``mj_resetData`` + ``mj_forward`` (:522-529);
    #: its capabilities publish determinism ``none`` (:449-462).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:go1 scene",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "MuJoCo integrates the fixed MJCF with mj_step and the bridge resets with mj_resetData + "
                         "mj_forward; the model has no random term. The seed input is accepted for the class "
                         "contract and the receipt echoes the configured seed 0 "
                         "(MHS/sdk/src/mhs/driver/families.py:2175-2184; "
                         "MHS/sdk/src/mhs/bridge/mujoco.py:522-529). The bridge does not claim bit-identical replay, "
                         "and the upstream reset noise (go1_mujoco_env.py:417-440) is not part of this reset",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1: MuJoCo rigid-body dynamics with contacts, not F2/F3: the contact pair is the floor plane "
                "(unitree_go1/scene_torque.xml:19-22) and the robot collision geoms "
                "(unitree_go1/go1_torque.xml:25-29, :88-97), and the torque drive is the motor gears "
                "(unitree_go1/go1_torque.xml:212-228); friction and actuator fidelity are unvalidated, and the "
                "model was never validated against a physical Go1",
                "the pinned source's model files do not state the physics timestep: the robot model's <option> "
                "(unitree_go1/go1_torque.xml:4) sets only cone and impratio, and neither the scene "
                "(unitree_go1/scene_torque.xml:1-22) nor the robot model (unitree_go1/go1_torque.xml:1-233) sets "
                "a timestep; the upstream wrapper comment at go1_mujoco_env.py:37 states dt=0.002 s for the same "
                "scene and loading it with the pinned MuJoCo 2.3.0 (requirements.txt:7) yields the engine default "
                "0.002 s, so timestep_ms is 2.0 from that comment and the pinned engine default; the served model "
                "files themselves state no physics step",
                "one tick is one mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:546-569); the upstream Go1MujocoEnv "
                "repeats frame_skip=10 such steps per action (go1_mujoco_env.py:37) and computes the reward and "
                "48-value observation (go1_mujoco_env.py:145-169, :383-415); the bridge exposes data.ctrl, qpos, "
                "qvel and time instead, so this is not the RL episode",
                "the bridge resets to the model defaults with mj_resetData + mj_forward "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529), not the upstream reset_model, which adds uniform noise "
                "in [-0.1, 0.1] to qpos and 0.1-scale Gaussian noise to ctrl (go1_mujoco_env.py:117, :417-428) and "
                "samples a desired velocity from a fresh numpy generator (:431, :449-453); the upstream 15 s "
                "episode limit (go1_mujoco_env.py:53) is not applied",
                "the scene is unitree_go1/scene_torque.xml (go1_mujoco_env.py:32-33 defaults ctrl_type to "
                "'torque'); the position-control scene and the pretrained models are not served",
                "snapshot/restore stays supported through the bridge's basic profile, which covers time, qpos, "
                "qvel, activation and control (MHS/sdk/src/mhs/bridge/mujoco.py:488-506, :608-617, :803-812). "
                "The pinned MuJoCo 2.3.0 header "
                "(https://raw.githubusercontent.com/google-deepmind/mujoco/2.3.0/include/mujoco/mujoco.h, "
                "mjVERSION_HEADER 230 at line 27; the simulation and initialization API at lines 125-210) "
                "declares mj_step, mj_forward, mj_resetData and mj_copyData and does not declare mj_getState, "
                "mj_setState or mj_stateSize, so 2.3.0 serves that basic profile rather than the integration-state "
                "codec; the upstream environment exposes no get_state/set_state",
                "no rendering, viewer or wall-clock pacing: realtime_factor 0 and only ticks advance simulated "
                "time (MHS/sdk/src/mhs/bridge/mujoco.py:546-569); the upstream render modes and default camera "
                "config (go1_mujoco_env.py:10-18, :24-30) are not used",
            ],
        },
    }
