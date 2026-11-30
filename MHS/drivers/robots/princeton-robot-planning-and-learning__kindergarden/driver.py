"""OpenMHS driver for gh.princeton-robot-planning-and-learning/kindergarden.

The fake backend keeps the original RBY1A model, ``src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml``,
under device ``rby1a``.  The class loads that file from the read-only clone.  ``cap.world.step.v1`` writes
``action.ctrl`` and steps; ``cap.world.reset.v1`` restores the model defaults.  Every one of the 24 motors inherits
``ctrlrange`` -3000000..3000000 from the root default class.

A source-backed sim path for that raw file is unavailable.  Included geoms request the classes ``visual`` and
``collision`` (``assets/base/geoms.xml:2-6``) while the model defines ``rby1a/visual`` and ``rby1a/collision``
(``rby1a_model_v1.2.xml:13-17``).  ``rby1a_robot_env.py:104-108`` inserts the raw file through
``_insert_robot_into_xml`` (``robots/base.py:55-74,125-138``), which rewrites include paths and ``name`` attributes
and does not map those geom classes.  Raw ``tidybot.xml`` is a distinct model.  ``fidelity_by_backend["sim"]``
describes that file.  This class's ``model_path`` does not open it.

The fake is a placeholder stand-in, so the class-level fidelity is F0.  The sim entry is F1 for the raw TidyBot
model.  Every Fact cites a line of the clone at commit 5b2dbac482142b879b48449b3fa2af63f641aed3.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml"
TIDYBOT = "src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml"
BASE_SCENE = "src/kinder/envs/dynamic3d/models/stanford_tidybot/base_motion.xml"
ROBOT_ENV = "src/kinder/envs/dynamic3d/robots/rby1a_robot_env.py"
TIDYBOT_ENV = "src/kinder/envs/dynamic3d/robots/tidybot_robot_env.py"
ROBOT_BASE = "src/kinder/envs/dynamic3d/robots/base.py"
ENVS = "src/kinder/envs/dynamic3d/envs.py"
MUJOCO_UTILS = "src/kinder/envs/dynamic3d/mujoco_utils.py"
RBY1A_GEOMS = "src/kinder/envs/dynamic3d/models/rby1a/assets/base/geoms.xml"
#: The card's models[2], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/princeton-robot-planning-and-learning/kindergarden/" + MODEL


class RBY1AWorld(MujocoDriver):
    device_id = "rby1a"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "KinDER RBY1A mobile manipulator (MuJoCo model)"
    vendor, model = "Princeton Robot Planning and Learning", "RBY1A mobile manipulator"
    tags = ["kinder", "mujoco", "mobile-manipulator", "rby1a", "simulation", "world"]
    facts = [
        Fact("KinDER is a physical reasoning benchmark for robot learning and planning", source="vendor_doc",
             ref="README.md:7"),
        Fact("The package declares mujoco~=3.3.0 as a dependency", source="upstream_code",
             ref="pyproject.toml:29"),
        Fact("The RBY1A model is the MJCF model rby1, compiled in radians with autolimits and eulerseq xyz",
             source="upstream_code", ref=f"{MODEL}:1-25"),
        Fact("The model sets no option timestep: its two <option> elements name only the implicitfast integrator and "
             "the elliptic cone; the only timestep text is a commented-out line", source="upstream_code",
             ref=f"{MODEL}:2-5"),
        Fact("The root default class gives every motor the control range -3000000 to 3000000 and ctrllimited true",
             source="upstream_code", ref=f"{MODEL}:10-11"),
        Fact("The model declares 24 motors: two wheel, six torso, seven left arm, seven right arm and two head "
             "motors, all without a local ctrlrange so the root default applies", source="upstream_code",
             ref=f"{MODEL}:267-296"),
        Fact("The model has one free root joint (world_j) and 28 hinge or slide joints: the two wheels, six torso "
             "joints, seven joints per arm, two fingers per gripper and two head joints", source="upstream_code",
             ref=f"{MODEL}:83-249"),
        Fact("The joint limits are stated per joint; examples are torso_0 -0.349066 to 0.349066 rad, torso_1 "
             "-1.0472 to 1.52173 rad and right_arm_4 -6.28319 to 6.28319 rad", source="upstream_code",
             ref=f"{MODEL}:100-153"),
        Fact("The two fingers of a gripper are coupled by an equality constraint", source="upstream_code",
             ref=f"{MODEL}:262-264"),
        Fact("The dynamic3d RBY1A robot environment inserts rby1a_model_v1.2.xml into the task scene XML",
             source="upstream_code", ref=f"{ROBOT_ENV}:104-108"),
        Fact("_insert_robot_into_xml rewrites include paths and name attributes", source="upstream_code",
             ref=f"{ROBOT_BASE}:55-74"),
        Fact("The dynamic3d env selects TidyBotRobotEnv or RBY1ARobotEnv from the task robot type",
             source="upstream_code", ref=f"{ENVS}:149-153"),
        Fact("TidyBot3DConfig defaults control_frequency to 10", source="upstream_code", ref=f"{ENVS}:60"),
        Fact("The environment constructor forwards control_frequency to the robot", source="upstream_code",
             ref=f"{ENVS}:191"),
        Fact("The base MuJoCo environment defines SIMULATION_TIMESTEP as 0.0005 s", source="upstream_code",
             ref=f"{MUJOCO_UTILS}:27"),
        Fact("A task step holds one action across the physics substeps of one control period", source="upstream_code",
             ref=f"{MUJOCO_UTILS}:152-180"),
        Fact("The base MuJoCo environment writes its SIMULATION_TIMESTEP into the XML option element before "
             "loading the model", source="upstream_code", ref=f"{MUJOCO_UTILS}:774-781"),
        Fact("The RBY1A model defines its visual and collision geom default classes as rby1a/visual and "
             "rby1a/collision", source="upstream_code", ref=f"{MODEL}:13-17"),
        Fact("The RBY1A base geoms request the default classes visual and collision", source="upstream_code",
             ref=f"{RBY1A_GEOMS}:2-6"),
        Fact("TidyBotRobotEnv.reset inserts tidybot.xml into the task scene XML", source="upstream_code",
             ref=f"{TIDYBOT_ENV}:257-262"),
        Fact("The TidyBot model is the MJCF model tidybot and states no option timestep", source="upstream_code",
             ref=f"{TIDYBOT}:1-5"),
        Fact("The TidyBot model defines base, gen3 and gripper collision geom classes", source="upstream_code",
             ref=f"{TIDYBOT}:7-20"),
        Fact("The TidyBot model excludes named body pairs from contact", source="upstream_code",
             ref=f"{TIDYBOT}:261-268"),
        Fact("The TidyBot model declares 11 actuators, and the three base position actuators state no ctrlrange",
             source="upstream_code", ref=f"{TIDYBOT}:284-300"),
        Fact("The example base_motion scene adds a floor plane and a free cube that tidybot.xml does not contain",
             source="upstream_code", ref=f"{BASE_SCENE}:19-25"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The class-level contract describes the fake backend.  The stand-in does not integrate the model's
    #: equations, so its level stays F0.  The raw TidyBot contract is the sim entry below.
    fidelity_level = "F0"
    fidelity = {
        "engine": "mujoco",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The fake is deterministic, but its placeholder first-order motion is not the model's dynamics; "
                     "a reset restores the placeholder defaults and no seed selects a different initial state.  The "
                     "raw TidyBot contract is in fidelity_by_backend['sim'].",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "F0: the fake backend is a stand-in for the mujoco library, not the MuJoCo engine; it parses "
            "rby1a_model_v1.2.xml for the joint and actuator counts and the control ranges, then advances a "
            "placeholder first-order motion and computes no equations of motion, inertias, contacts, equality "
            "constraints or actuator dynamics, so its trajectories are not valid simulation results",
            "the fake does not resolve the model's meshes or includes; it serves no task scene, objects, "
            "observations, rewards, goals or episode limits",
            "the RBY1A file states no option timestep (rby1a_model_v1.2.xml:2-5; the only timestep text is a "
            "commented-out line); timestep_ms 2.0 is this stand-in's placeholder for the MuJoCo library default. "
            "The unserved dynamic3d wrapper writes 0.0005 s into a composed scene (mujoco_utils.py:27,774-781)",
            "no wall-clock pacing: realtime_factor 0, ticks advance the placeholder by the declared step only",
            "real MuJoCo cannot load this raw file: included geoms request class visual and collision "
            "(assets/base/geoms.xml:2-6) while the model defines rby1a/visual and rby1a/collision "
            "(rby1a_model_v1.2.xml:13-17), and the insert does not remap those classes (robots/base.py:55-74). "
            "The fake parses the XML without resolving geom classes. Nothing was compared with a real RBY1A, and "
            "no hardware ran",
        ],
    }
    #: Raw tidybot.xml, a distinct model from the RBY1A file this class loads.  The sim backend of this class
    #: still opens model_path, which is the incompatible RBY1A file.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "Scoped to MuJoCo 3.3.7 (sim.lock.json:63) and the raw tidybot.xml model. "
                         "tidybot.xml:1-5,261-304 is a standalone MJCF: position, motor and general actuators, "
                         "contact exclusions and no random element. The bridge restores model defaults with "
                         "mj_resetData and mj_forward and returns the configured seed without using it to choose "
                         "state (MHS/sdk/src/mhs/bridge/mujoco.py:522-529). A step writes data.ctrl and calls "
                         "mj_step once per tick without reading the seed "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:546-569). A saved rollout of that raw model agreed at "
                         "nine points.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "the class model_path is rby1a_model_v1.2.xml, the original fake. A source-backed sim path for "
                "that file is unavailable: included geoms request class visual and collision "
                "(assets/base/geoms.xml:2-6) while the model defines rby1a/visual and rby1a/collision "
                "(rby1a_model_v1.2.xml:13-17). rby1a_robot_env.py:104-108 inserts the raw file through "
                "_insert_robot_into_xml (robots/base.py:55-74,125-138), which rewrites include paths and name "
                "attributes and does not map geom class visual or collision onto rby1a/visual or rby1a/collision. "
                "Raw tidybot.xml is a distinct model. The timing, determinism and contact statements in this "
                "contract describe that raw file. This class's model_path does not open it",
                "F1, rigid-body dynamics with contacts, for the raw TidyBot model only: tidybot.xml:7-20 defines "
                "collision geom classes and tidybot.xml:106-233 uses them, and tidybot.xml:261-268 excludes named "
                "body pairs. The floor plane and the free cube of the example task scene are absent "
                "(base_motion.xml:19-25). Contacts among the robot's collision geoms are what the raw model "
                "contains; the scene floor and cube are not, no contact observation is served, and nothing was "
                "validated against a physical TidyBot",
                "The standalone model advances one 2 ms MuJoCo step per protocol tick. The unserved task wrapper "
                "defaults to a 100 ms control period of 200 × 0.5 ms (mujoco_utils.py:27,152-180,774-781; "
                "envs.py:60,191). tidybot.xml:4-5 states no option timestep, so 2.0 ms is the MuJoCo 3.3.7 "
                "library default (https://mujoco.readthedocs.io/en/3.3.7/XMLreference.html#option-timestep). "
                "No control-call accounting applies to the raw model: one protocol tick is one mj_step",
                "the three base position actuators state no ctrlrange (tidybot.xml:286-288), so on that model "
                "their controls are operator_required. site-limits.example.json:6-26 supplies example operator "
                "bounds for action.ctrl[0], action.ctrl[1] and action.ctrl[2] on mhs://localhost/tidybot. Those "
                "values are not a range the model states. This class's device id is rby1a, so the served fake "
                "does not apply that overlay",
                "the tested engine release for the raw TidyBot record is MuJoCo 3.3.7 (sim.lock.json:63). "
                "pyproject.toml:29 states mujoco~=3.3.0",
                "no rendering or camera image is served from the raw model. No comparison with a real TidyBot "
                "was made, and no hardware ran",
            ],
        },
    }
