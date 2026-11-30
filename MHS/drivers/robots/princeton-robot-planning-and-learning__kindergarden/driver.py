"""OpenMHS driver for gh.princeton-robot-planning-and-learning/kindergarden.

The fake parses ``src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml``, the origin/main RBY1A
file: 24 motors, 35 position coordinates and 34 velocity coordinates.  Every motor inherits ``ctrlrange``
-3000000..3000000 from the root default class.  Real MuJoCo rejects that raw file.  Included geoms request
the classes ``visual`` and ``collision`` (``assets/base/geoms.xml:2-6``) while the model defines
``rby1a/visual`` and ``rby1a/collision`` (``rby1a_model_v1.2.xml:13-17``).  ``_insert_robot_into_xml``
(``robots/base.py:55-74,120-138``) rewrites name attributes, the compiler ``meshdir`` and include paths,
and does not map those classes.

The sim backend loads the pinned standalone file ``tidybot.xml``.  ``cap.world.step.v1`` writes
``action.ctrl`` and steps once.  The three base position actuators state no ``ctrlrange``, so those sim
controls are ``operator_required``.  The seven arm motors and the gripper general actuator keep the ranges
the model states.  ``site-limits.example.json`` supplies example operator bounds only.
``cap.world.reset.v1`` restores the model defaults.  ``model_path`` is the tidybot file the real engine
opens.  ``make_bridge`` points the fake at the RBY1A file, because the family has one ``model_path``.

The fake does not integrate its file, so the class-level fidelity is F0.  The sim entry is F1 for the raw
TidyBot model: one protocol tick is one 2 ms MuJoCo step, not the unserved task wrapper's 100 ms control
period.  Every Fact cites a line of the clone at commit 5b2dbac482142b879b48449b3fa2af63f641aed3.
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
RBY1A_ENV = "src/kinder/envs/dynamic3d/robots/rby1a_robot_env.py"
ROBOT_BASE = "src/kinder/envs/dynamic3d/robots/base.py"
_CLONE = "../../../../robots/princeton-robot-planning-and-learning/kindergarden/"
#: The file real MuJoCo loads.  The fake does not parse it.
MODEL_PATH = _CLONE + MODEL
#: The origin/main fake.  The stand-in parses this file; real MuJoCo rejects it.
FAKE_MODEL_PATH = _CLONE + RBY1A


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
        Fact("The card's four task-family entry classes subclass TidyBot3DEnv", source="upstream_code",
             ref=f"{TASK_FAMILIES}:118-147"),
        Fact("The dynamic3d env selects TidyBotRobotEnv or RBY1ARobotEnv from the task robot type",
             source="upstream_code", ref=f"{ENVS}:149-153"),
        Fact("TidyBotRobotEnv.reset inserts tidybot.xml into the task scene XML", source="upstream_code",
             ref=f"{ROBOT_ENV}:257-262"),
        Fact("The card's base_motion scene includes tidybot.xml", source="upstream_code",
             ref=f"{BASE_SCENE}:1-2"),
        Fact("The TidyBot model is the MJCF model tidybot, compiled in radians with meshdir ../assets",
             source="upstream_code", ref=f"{MODEL}:1-2"),
        Fact("The model sets no option timestep: its two <option> elements set integrator implicitfast, "
             "cone elliptic and impratio 10", source="upstream_code", ref=f"{MODEL}:4-5"),
        Fact("The model has three base joints: two slides (joint_x, joint_y) and a hinge (joint_th)",
             source="upstream_code", ref=f"{MODEL}:99-103"),
        Fact("The model has seven arm joints, joint_1 through joint_7", source="upstream_code",
             ref=f"{MODEL}:118-154"),
        Fact("The 2F85 gripper has eight joints", source="upstream_code", ref=f"{MODEL}:168-229"),
        Fact("A tendon and three equality constraints couple the gripper", source="upstream_code",
             ref=f"{MODEL}:270-282"),
        Fact("The model declares 11 actuators: three base position actuators, seven arm motors and one gripper "
             "general actuator", source="upstream_code", ref=f"{MODEL}:284-300"),
        Fact("The three base position actuators state no ctrlrange", source="upstream_code",
             ref=f"{MODEL}:286-288"),
        Fact("The seven arm motors state ctrlrange -200..200 for joints 1-4 and -100..100 for joints 5-7",
             source="upstream_code", ref=f"{MODEL}:290-296"),
        Fact("The gripper general actuator states ctrlrange 0..255", source="upstream_code",
             ref=f"{MODEL}:298-299"),
        Fact("The TidyBot model defines the base collision geom class base/collision", source="upstream_code",
             ref=f"{MODEL}:12"),
        Fact("The TidyBot model defines the gen3 collision geom class gen3/collision", source="upstream_code",
             ref=f"{MODEL}:21"),
        Fact("The TidyBot model defines the gripper collision geom class 2f85/collision", source="upstream_code",
             ref=f"{MODEL}:54"),
        Fact("The TidyBot model excludes named body pairs from contact", source="upstream_code",
             ref=f"{MODEL}:261-268"),
        Fact("The example base_motion scene adds a floor plane and a free cube that tidybot.xml does not contain",
             source="upstream_code", ref=f"{BASE_SCENE}:19-25"),
        Fact("TidyBot3DConfig defaults control_frequency to 10", source="upstream_code", ref=f"{ENVS}:60"),
        Fact("The environment constructor forwards control_frequency to the robot", source="upstream_code",
             ref=f"{ENVS}:190-192"),
        Fact("The base MuJoCo environment defines SIMULATION_TIMESTEP as 0.0005 s", source="upstream_code",
             ref=f"{MUJOCO_UTILS}:27"),
        Fact("A one-dimensional task action is held across the physics substeps of one control period",
             source="upstream_code", ref=f"{MUJOCO_UTILS}:152-180"),
        Fact("The base MuJoCo environment writes its SIMULATION_TIMESTEP into the XML option element before "
             "loading the model", source="upstream_code", ref=f"{MUJOCO_UTILS}:774-781"),
        Fact("The RBY1A model defines its visual and collision geom default classes as rby1a/visual and "
             "rby1a/collision", source="upstream_code", ref=f"{RBY1A}:13-17"),
        Fact("The RBY1A base geoms request the default classes visual and collision", source="upstream_code",
             ref=f"{RBY1A_GEOMS}:2-6"),
        Fact("RBY1ARobotEnv inserts the raw rby1a_model_v1.2.xml into the task scene XML", source="upstream_code",
             ref=f"{RBY1A_ENV}:104-108"),
        Fact("_rename_elements_recursively prefixes name attributes with the robot name", source="upstream_code",
             ref=f"{ROBOT_BASE}:55-74"),
        Fact("_insert_robot_into_xml sets compiler meshdir to an absolute assets path and rewrites relative "
             "include paths to absolute paths", source="upstream_code", ref=f"{ROBOT_BASE}:120-138"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The class-level contract describes the fake backend.  The stand-in does not integrate the model's
    #: equations, so its level stays F0.  The real engine's contract for tidybot.xml is the sim entry below.
    fidelity_level = "F0"
    fidelity = {
        "engine": "mujoco",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The fake is deterministic, but its placeholder first-order motion is not the model's dynamics; "
                     "a reset restores the placeholder defaults and no seed selects a different initial state.  The "
                     "real engine loads tidybot.xml; that contract is in fidelity_by_backend['sim'].",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "F0: the fake backend is a stand-in for the mujoco library, not the MuJoCo engine; it parses "
            "rby1a_model_v1.2.xml for the joint and actuator counts and the control ranges (24 motors, 35 qpos, "
            "34 qvel), then advances a placeholder first-order motion and computes no equations of motion, "
            "inertias, contacts, equality constraints or actuator dynamics, so its trajectories are not valid "
            "simulation results",
            "the fake does not resolve the model's included meshes or geom classes; it serves no task scene, "
            "objects, observations, rewards, goals or episode limits. Real MuJoCo rejects this raw file",
            "rby1a_model_v1.2.xml:4-5 states no option timestep (a commented line at :2 names 0.002); timestep_ms "
            "2.0 is this stand-in's placeholder, not a value it read from the MuJoCo library. The unserved "
            "dynamic3d wrapper writes 0.0005 s into a composed scene (mujoco_utils.py:27,774-781). The real "
            "engine's 2.0 ms library default is the sim contract, which loads tidybot.xml",
            "every RBY1A motor inherits ctrlrange -3000000..3000000 from the root default class "
            "(rby1a_model_v1.2.xml:11,267-296), so the fake publishes no operator_required control. The three "
            "operator_required base actuators belong to the sim model (tidybot.xml:286-288); "
            "site-limits.example.json:6-26 holds example operator bounds for that model only",
            "no wall-clock pacing: realtime_factor 0, ticks advance the placeholder by the declared step only",
            "this stand-in does not run the MuJoCo engine. Nothing was compared with a real TidyBot, and no "
            "hardware ran",
        ],
    }
    #: The contract of the real simulator, which loads standalone tidybot.xml (``model_path``). The fake parses RBY1A.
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
                "The sim backend loads standalone tidybot.xml (model_path). The fake parses the raw RBY1A file "
                "(24 motors, 35 qpos, 34 qvel) and does not open tidybot.xml. Real MuJoCo rejects that raw file: "
                "included geoms request class visual and collision (assets/base/geoms.xml:2-6) while the model "
                "defines rby1a/visual and rby1a/collision (rby1a_model_v1.2.xml:13-17). rby1a_robot_env.py:104-108 "
                "inserts that raw file through _insert_robot_into_xml (robots/base.py:55-74,120-138), which "
                "rewrites name attributes, the compiler meshdir and include paths and does not map geom class "
                "visual or collision onto rby1a/visual or rby1a/collision. tidybot.xml is a different model, and "
                "it is the file the sim backend loads",
                "F1, rigid-body dynamics with contacts: tidybot.xml:7-20 defines collision geom classes and "
                "tidybot.xml:106-233 uses them, and tidybot.xml:261-268 excludes named body pairs. The floor "
                "plane and the free cube of the example task scene are absent (base_motion.xml:19-25). Contacts "
                "among the robot's collision geoms are what the raw model contains; the scene floor and cube are "
                "not, no contact observation is served, and nothing was validated against a physical TidyBot",
                "The standalone model advances one 2 ms MuJoCo step per protocol tick. The unserved task wrapper "
                "defaults to a 100 ms control period of 200 × 0.5 ms (mujoco_utils.py:27,152-180,774-781; "
                "envs.py:60,190-192). tidybot.xml:4-5 states no option timestep, so 2.0 ms is the MuJoCo 3.3.7 "
                "library default (https://mujoco.readthedocs.io/en/3.3.7/XMLreference.html#option-timestep). "
                "No control-call accounting applies to the raw model: one protocol tick is one mj_step",
                "the three base position actuators state no ctrlrange (tidybot.xml:286-288), so their controls "
                "are operator_required. site-limits.example.json:6-26 supplies example operator bounds for "
                "action.ctrl[0], action.ctrl[1] and action.ctrl[2] on mhs://localhost/tidybot. Those values are "
                "not a range the model states",
                "the tested engine release for this raw model is MuJoCo 3.3.7 (sim.lock.json:63). "
                "pyproject.toml:29 states mujoco~=3.3.0",
                "no rendering or camera image is served from the raw model. No comparison with a real TidyBot "
                "was made, and no hardware ran",
            ],
        },
    }

    def make_bridge(self, native):
        """Point the fake at the RBY1A file. ``model_path`` stays tidybot.xml, which the sim backend loads.

        The family reads one class path. Real MuJoCo rejects the raw RBY1A file, and the fake's contract is
        that file, so the path is swapped for this call and restored before the method returns.
        """
        cls = type(self)
        saved = cls.model_path
        if self.backend != "sim":
            cls.model_path = FAKE_MODEL_PATH
        try:
            return super().make_bridge(native)
        finally:
            cls.model_path = saved
