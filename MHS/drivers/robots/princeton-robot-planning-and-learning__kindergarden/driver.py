"""OpenMHS driver for gh.princeton-robot-planning-and-learning/kindergarden: the TidyBot 3D model.

The device is the MJCF robot model ``src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml``, served as a
simulated world by :class:`mhs.driver.MujocoDriver`.  The model is loaded from the read-only upstream clone in place;
the package carries neither the model nor its meshes.  ``cap.world.step.v1`` writes ``action.ctrl`` to ``data.ctrl``,
bounded per actuator by the model's ``actuator_ctrlrange``: the three base position actuators state no range, so the
bridge publishes their controls as ``operator_required``; the seven arm motors are bounded to -200..200 or -100..100
and the gripper general actuator to 0..255.  ``site-limits.example.json`` fills those three controls with example
operator bounds only (the model states no range for them).  ``cap.world.step.v1`` steps ``mj_step``;
``cap.world.reset.v1`` restores
the model defaults with ``mj_resetData`` and ``mj_forward``.  The state is the bridge's integration state: time, qpos,
qvel, ctrl and the tick count.

Why the TidyBot model and not the card's models[2] RBY1A: the card's entry symbols are the TidyBot task-family classes
(``src/kinder/envs/dynamic3d/task_families.py:118-155``), and the dynamic3d environment selects ``TidyBotRobotEnv``
for a task whose robot type is ``tidybot`` (``envs.py:149-153``), which inserts ``tidybot.xml`` into the task scene
(``tidybot_robot_env.py:257-262``).  The RBY1A model is not usable as a raw model: its included geoms request the
default classes ``visual`` and ``collision`` (``assets/base/geoms.xml:2,6``) while the model's visual and collision
classes are defined as ``rby1a/visual`` and ``rby1a/collision`` (``rby1a_model_v1.2.xml:13-17``), so
``MjModel.from_xml_path`` rejects it.
The driver serves the model the card's own environments build.

The task card's entry classes are the Gymnasium task environments, not MuJoCo models; this driver serves the model
underneath the TidyBot environment, not the environment wrapper (objects, observations, rewards, goals and episode
limits are not served).  The card's mock path is ``upstream-sim``; the fake backend is this package's stand-in
``mujoco`` module (``fake.py``, a callable, which the gate treats as the upstream simulator).  It parses the model file
for the joint and actuator counts and the control ranges, but its integration is a placeholder, not the engine's; the
fidelity ``gaps`` say so, and the class-level fidelity is F0 while the sim backend is F1.

Every Fact cites a line of the clone at commit 5b2dbac482142b879b48449b3fa2af63f641aed3.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and no MuJoCo engine and no hardware ran.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml"
BASE_SCENE = "src/kinder/envs/dynamic3d/models/stanford_tidybot/base_motion.xml"
ROBOT_ENV = "src/kinder/envs/dynamic3d/robots/tidybot_robot_env.py"
ENVS = "src/kinder/envs/dynamic3d/envs.py"
TASK_FAMILIES = "src/kinder/envs/dynamic3d/task_families.py"
MUJOCO_UTILS = "src/kinder/envs/dynamic3d/mujoco_utils.py"
RBY1A = "src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml"
RBY1A_GEOMS = "src/kinder/envs/dynamic3d/models/rby1a/assets/base/geoms.xml"
#: The card's models[3] scene includes the chosen robot model; the clone is the read-only tree under robots/ at the pin.
MODEL_PATH = "../../../../robots/princeton-robot-planning-and-learning/kindergarden/" + MODEL


class TidyBotWorld(MujocoDriver):
    device_id = "tidybot"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "KinDER TidyBot 3D mobile manipulator (MuJoCo model)"
    vendor, model = "Princeton Robot Planning and Learning", "TidyBot 3D mobile manipulator"
    tags = ["kinder", "mujoco", "mobile-manipulator", "tidybot", "simulation", "world"]
    facts = [
        Fact("KinDER is a physical reasoning benchmark for robot learning and planning", source="vendor_doc",
             ref="README.md:7"),
        Fact("The package declares mujoco~=3.3.0 as a dependency", source="upstream_code",
             ref="pyproject.toml:29"),
        Fact("The card's four task-family entry classes are TidyBot 3D environments", source="upstream_code",
             ref=f"{TASK_FAMILIES}:118-155"),
        Fact("The dynamic3d environment selects TidyBotRobotEnv when the task's robot type is tidybot",
             source="upstream_code", ref=f"{ENVS}:149-153"),
        Fact("TidyBotRobotEnv.reset inserts tidybot.xml into the task scene XML", source="upstream_code",
             ref=f"{ROBOT_ENV}:257-262"),
        Fact("The card's base_motion scene includes tidybot.xml", source="upstream_code",
             ref=f"{BASE_SCENE}:1-2"),
        Fact("The TidyBot model is the MJCF model tidybot, compiled in radians with meshdir ../assets",
             source="upstream_code", ref=f"{MODEL}:1-2"),
        Fact("The model sets no option timestep: its two <option> elements name only the implicitfast integrator "
             "and the elliptic cone", source="upstream_code", ref=f"{MODEL}:4-5"),
        Fact("The model has three base joints: two slides (joint_x, joint_y) and a hinge (joint_th)",
             source="upstream_code", ref=f"{MODEL}:99-103"),
        Fact("The model has seven arm joints and an eight-joint 2F85 gripper coupled by a tendon and three "
             "equality constraints", source="upstream_code", ref=f"{MODEL}:115-282"),
        Fact("The model declares 11 actuators: three base position actuators, seven arm motors and one gripper "
             "general actuator", source="upstream_code", ref=f"{MODEL}:284-300"),
        Fact("The three base position actuators state no ctrlrange", source="upstream_code",
             ref=f"{MODEL}:286-288"),
        Fact("The seven arm motors state ctrlrange -200..200 for joints 1-4 and -100..100 for joints 5-7",
             source="upstream_code", ref=f"{MODEL}:290-296"),
        Fact("The gripper general actuator states ctrlrange 0..255", source="upstream_code",
             ref=f"{MODEL}:298-299"),
        Fact("The base MuJoCo environment defines SIMULATION_TIMESTEP as 0.0005 s", source="upstream_code",
             ref=f"{MUJOCO_UTILS}:27"),
        Fact("The base MuJoCo environment writes its SIMULATION_TIMESTEP into the XML option element before "
             "loading the model", source="upstream_code", ref=f"{MUJOCO_UTILS}:774-781"),
        Fact("The RBY1A model defines its visual and collision geom default classes as rby1a/visual and "
             "rby1a/collision", source="upstream_code", ref=f"{RBY1A}:13-17"),
        Fact("The RBY1A base geoms request the default classes visual and collision", source="upstream_code",
             ref=f"{RBY1A_GEOMS}:2-6"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The class-level contract describes the fake backend, which is a placeholder: it does not integrate the
    #: upstream's physics, so its honest fidelity level is F0.  The real engine's contract is the sim entry below.
    fidelity_level = "F0"
    fidelity = {
        "engine": "mujoco",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The fake is deterministic, but its placeholder first-order motion is not the model's dynamics; "
                     "a reset restores the placeholder defaults and no seed selects a different initial state.  The "
                     "real engine's contract is in fidelity_by_backend['sim'].",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "F0: the fake backend is a stand-in for the mujoco library, not the MuJoCo engine; it parses tidybot.xml "
            "for the joint and actuator counts and the control ranges, then advances a placeholder first-order "
            "motion and computes no equations of motion, inertias, contacts, equality constraints or actuator "
            "dynamics, so its trajectories are not valid simulation results",
            "the fake does not resolve the model's STL meshes, cameras or rendering; it serves no task scene, "
            "objects, observations, rewards, goals or episode limits",
            "the model states no <option timestep>; timestep_ms 2.0 is MuJoCo's library default, while the upstream "
            "dynamic3d environment writes 0.0005 s when it composes a scene (mujoco_utils.py:27,774-781), so the "
            "fake step is not the task step",
            "the three base position actuators state no ctrlrange, so their controls are operator_required rather "
            "than bounded (tidybot.xml:286-288); site-limits.example.json holds example operator bounds only, "
            "not a range the model states",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model step only",
            "the model was never loaded by the MuJoCo engine in this workspace, was never compared with a real "
            "TidyBot and ran on no hardware",
        ],
    }
    #: The contract of the real simulator (the ``mujoco`` module the bridge imports for ``--backend sim``).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "The real MuJoCo engine integrates tidybot.xml deterministically from one state; a reset "
                         "restores the model defaults with mj_resetData and no seed selects a different initial "
                         "state.  The model has no random element.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "the driver loads the raw robot model, not the task scene: the task config, fixtures, objects, "
                "observations, rewards, goals and episode limits of the dynamic3d environments are not served",
                "the model states no <option timestep>; 2.0 ms is MuJoCo's library default, while the upstream "
                "dynamic3d environment writes 0.0005 s when it composes a scene (mujoco_utils.py:27,774-781), so "
                "the task's step is 0.0005 s",
                "the three base position actuators state no ctrlrange, so their controls are operator_required "
                "(tidybot.xml:286-288); site-limits.example.json holds example operator bounds only, and a "
                "deployment must replace them in site-limits.json before a step can set them",
                "no rendering, camera image, sensor or contact observation is served; the model's cameras are not "
                "read",
                "the engine release is whatever the package's mujoco~=3.3.0 dependency (pyproject.toml:29) resolves "
                "to, so the exact numerics may differ between engine versions",
                "no comparison with a real TidyBot was made, and no hardware ran",
            ],
        },
    }
