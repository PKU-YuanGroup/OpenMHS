"""OpenMHS driver for gh.osurobotics/kinovagrasping: the kinovagripper-v0 grasping environment.

The upstream package registers the legacy gym environment ``kinovagripper-v0`` whose entry class is
``gym_kinova_gripper.envs:KinovaGripper_Env``.  The class is a MuJoCo / mujoco-py simulation of a Kinova
j2s7s300 arm with a three-finger gripper; its ``reset`` needs the object shape keys and the hand orientation as
positional arguments and its ``step`` returns the legacy four-tuple.  The fake backend is a pure-Python
analytic stand-in for the bridge's ``reset(seed=..., options=...)`` / five-tuple contract; its model as deployed
is F0: joint and hand positions are integrated directly, without MuJoCo, contacts or forces.

The ``sim`` backend is the registered environment itself, built and driven in the SDK isolated simulator host
(``.host:make_env``).  The gate puts the pinned ``gym-kinova-gripper`` directory on ``PYTHONPATH``
(``source-path.txt``; the record's ``environment.source_on_path`` names that relative directory), so both
``gym_kinova_gripper`` and ``classifier_network`` import from the pinned project.  The nested ``setup.py:3-6``
declares only ``gym`` and no packages, so a normal install would expose neither.  The factory imports ``gym`` and
the registering ``gym_kinova_gripper`` package
(``gym-kinova-gripper/gym_kinova_gripper/__init__.py:1-7``) and returns ``gym.make("kinovagripper-v0")``; the
upstream caller constructs the same id with no arguments (``teleop.py:16``).  ``kinova_gripper_env.py:36``
imports the sibling ``classifier_network`` when Gym loads the registered class.  The factory does not change
``sys.path``.  It changes the child's working directory to the pinned project because the constructor opens
``./shape_orientations/<file>`` (``kinova_gripper_env.py:263``) and reset uses relative CSV and coordinate paths
(``:1157-1168``, ``:1245-1247``); the upstream's own setup enters that directory to run its scripts
(``setup.md:78``).

The clone documents MuJoCo 1.50 and a manually built mujoco-py 1.50.1.0 (``README.md:10``, ``:31-38``); this
deployment uses the public MuJoCo 2.1.0 Linux x86-64 native library and the PyPI ``mujoco-py==2.1.2.14``
binding, and the package text says so.

Both backends expose reset and step; the fake also exposes seed.  The sim's ``reset_kwargs=[]`` matches the
native signature ``reset(self, shape_keys, hand_orientation, ...)`` (``kinova_gripper_env.py:1310``), which
accepts neither ``seed`` nor ``options``; ``reset_defaults`` supplies its required keyword arguments, and the
sim omits the seed binding (``MHS/sdk/docs/sim-host.md:26-38``; ``MHS/sdk/src/mhs/bridge/gymnasium.py:2174-2179,
3069-3118``).  ``action_space`` stays the upstream ``Box`` of four velocity commands bounded by -0.8 and 0.8
(``kinova_gripper_env.py:128``); ``observation_space`` is the 48-element Box declared at
``kinova_gripper_env.py:211-237``, while ``_get_obs`` returns the 82-value local vector documented at ``:440-454``;
the sim contract states that mismatch rather than changing the upstream value.  The device is simulated (R0):
there is no hardware backend, no physical effect and no operator-required limit.  This package is model-authored
and unreviewed.

MHS source line numbers refer to OpenMHS main at ``9b97607c``, which includes the ``reset_defaults`` changes
relative to ``cee7e0bd``.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py"
REGISTER = "gym-kinova-gripper/gym_kinova_gripper/__init__.py"
SETUP = "gym-kinova-gripper/setup.py"
DESCRIPTION = "gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/"
HAND_MODEL = DESCRIPTION + "j2s7s300_end_effector_v1_mbox.xml"
CUBE_MODEL = DESCRIPTION + "j2s7s300_end_effector_v1.xml"
CUBES_MODEL = DESCRIPTION + "j2s7s300_end_effector_v1_CubeS.xml"

#: The isolated-host bounds are package choices, not upstream numbers.  ``reset_kwargs`` is empty because the
#: native signature is ``reset(self, shape_keys, hand_orientation, ...)`` (kinova_gripper_env.py:1310) and
#: accepts neither ``seed`` nor ``options``; ``reset_defaults`` supplies its required keyword arguments.  The
#: package combines the teleoperation's ``env.reset(hand_orientation="random", shape_keys=['CubeM','CubeS'])``
#: (teleop.py:74) with ``obj_params=['Cube','M']`` (kinova_gripper_env.py:1061-1070) as a deployment choice;
#: the shape/size loop in ``KinovaGripper_Env.test_self`` reaches that pair (``B`` loads
#: j2s7s300_end_effector_v1_bbox.xml, ``M`` loads j2s7s300_end_effector_v1_mbox.xml and ``S`` loads
#: j2s7s300_end_effector_v1.xml at :1061-1070) but omits the two required reset arguments in the current
#: signature (:1581-1583, :1621-1623).  For CubeM, ``"random"`` samples normal, rotated or top (:1186-1222); any other
#: string, including ``"top"``, leaves the selector at its normal initial value.  The shape keys populate the
#: object lookup and drive schedule generation if the CSV needs creation (:807-818, :895-898, :966-981,
#: :1149-1175); different valid keys change that lookup and the generated schedule, and an empty or invalid
#: list fails upstream (:812-817).  The explicit object pair selects the medium-box model for this deployment
#: (:1061-1070), which defines its box inline (j2s7s300_end_effector_v1_mbox.xml:149-154).  On the first reset,
#: while ``obj_keys`` is empty, ``select_object`` reads the populated objects.csv (:966-981, :1165-1168), and
#: an absent or empty CSV is generated from the shape keys (:969-975, :895-964); the explicit pair bypasses
#: ``get_object``'s pop-and-rewrite path (:986-999, :1171-1175) and leaves the keys cached across later resets.
#: Without ``obj_params``, objects.csv:39967 ends in CubeS, so the first reset selects the CSV-mapped CubeS
#: model, whose j2s7s300_end_effector_v1_CubeS.xml comments out the ``<include file="/objects.xml"/>``
#: (:149-153); the explicit small-cube override j2s7s300_end_effector_v1.xml has the active absolute include
#: (:162).  Every reset still rewrites the selected MJCF and recreates MjSim through ``write_xml``
#: (:875-879, :1281), and :1002-1003 belongs to the CSV-selected branch.  The sim stop is the SDK host's
#: built-in halt, not an upstream function: ``close`` only drops the viewer (kinova_gripper_env.py:1478-1480).
#: The factory changes the child's working directory to the pinned nested project because the upstream opens
#: those files relative to the process (setup.md:78, kinova_gripper_env.py:263).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "reset_defaults": {"shape_keys": ["CubeM", "CubeS"], "hand_orientation": "random",
                       "obj_params": ["Cube", "M"]},
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [f"{ENV}:1310", "gym-kinova-gripper/teleop.py:74", "setup.md:78", f"{ENV}:263"],
}


class KinovaGrasping(GymnasiumDriver):
    device_id = "kinovagripper"
    env_id = "kinovagripper-v0"
    native = "gym_kinova_gripper.envs:KinovaGripper_Env"
    #: Importing gym_kinova_gripper runs the register(...) call at gym-kinova-gripper/gym_kinova_gripper/__init__.py:3-6.
    env_module = "gym_kinova_gripper"
    backends = {"fake": ".fake:FakeKinovaGripperEnv", "sim": ".host:make_env"}
    #: The sim bounds are host call timeouts chosen by the package, not upstream numbers.  Construction and the
    #: first host reply are the slow part: torch/gpytorch imports through classifier_network.py:16-19 and
    #: mujoco-py's one-time cymj build when the extension is not loaded (installed
    #: mujoco_py/builder.py:89-110, :503-504), then the MJCF load (kinova_gripper_env.py:62) and MjSim
    #: construction (:102).  A reset rewrites and reloads the MJCF (:875-879), reads objects.csv (:966-999),
    #: samples a coordinate line (:1011-1044) and calls forward() (:703).  There is no STEP_MAX_DURATION_MS or
    #: long-running action declaration; the earlier log fails at G3 and the current log reports aggregate gate
    #: durations, so neither establishes a longest measured step.  The fake backend has no process profile and
    #: stays in the endpoint with its software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 1500.0, "step_timeout_s": 120.0, "reset_timeout_s": 600.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{ENV}:128"
    display_name = "Kinova j2s7s300 grasping environment (kinovagripper-v0)"
    vendor, model = "OSU Robotics", "Kinova j2s7s300 + three-finger gripper (MuJoCo model)"
    tags = ["grasping", "kinova", "j2s7s300", "gym", "mujoco", "reinforcement-learning", "simulation"]

    facts = [
        Fact("The action space is a Box whose low is -0.8 and whose high is 0.8 on every element",
             source="upstream_code", ref=f"{ENV}:128"),
        Fact("The constructor default frame_skip is 15", source="upstream_code", ref=f"{ENV}:51"),
        Fact("The default hand model declares a timestep of 0.01 s", source="upstream_code",
             ref=f"{HAND_MODEL}:10"),
        Fact("The environment sets max_episode_steps to 30", source="upstream_code", ref=f"{ENV}:123"),
        Fact("The gym registration is kinovagripper-v0 with max_episode_steps 100", source="upstream_code",
             ref=f"{REGISTER}:3-6"),
        Fact("Importing gym_kinova_gripper runs the register(...) call that creates kinovagripper-v0",
             source="upstream_code", ref=f"{REGISTER}:1-6"),
        Fact("reset takes shape_keys and hand_orientation as positional arguments", source="upstream_code",
             ref=f"{ENV}:1310"),
        Fact("The upstream teleoperation resets with hand_orientation 'random' and shape_keys "
             "['CubeM','CubeS']", source="upstream_code", ref="gym-kinova-gripper/teleop.py:74"),
        Fact("step returns the observation, reward, done flag and info as a four-tuple", source="upstream_code",
             ref=f"{ENV}:1552"),
        Fact("seed stores the numpy random generator and returns the seed in a list", source="upstream_code",
             ref=f"{ENV}:1487-1489"),
        Fact("An action whose length is 4 is padded with two zeros to 6 values", source="upstream_code",
             ref=f"{ENV}:1502-1503"),
        Fact("The local observation documentation runs from index 0 to index 81", source="upstream_code",
             ref=f"{ENV}:440-454"),
        Fact("The observation_space Box is built from 48 values even though _get_obs documents 82",
             source="upstream_code", ref=f"{ENV}:229-237"),
        Fact("The object-height target is 0.2", source="upstream_code", ref=f"{ENV}:634"),
        Fact("The lift reward is 50.0 and done becomes true when the object z is within 0.005 of the target or "
             "above it", source="upstream_code", ref=f"{ENV}:661-663"),
        Fact("Python 3.7 and MuJoCo 1.50 are the documented requirements", source="vendor_doc",
             ref="README.md:7-10"),
        Fact("The module imports the sibling classifier_network at import time", source="upstream_code",
             ref=f"{ENV}:36"),
        Fact("The module imports mujoco_py, glfw, matplotlib, scipy and torch at import time",
             source="upstream_code", ref=f"{ENV}:17-38"),
        Fact("The constructor opens ./shape_orientations/<file> relative to the process working directory",
             source="upstream_code", ref=f"{ENV}:263"),
        Fact("The shape keys populate the object lookup and drive schedule generation if the CSV needs creation",
             source="upstream_code", ref=f"{ENV}:807-818"),
        Fact("The explicit small-cube override selects j2s7s300_end_effector_v1.xml, whose line 162 is an "
             "active absolute include of /objects.xml", source="upstream_code", ref=f"{CUBE_MODEL}:162"),
        Fact("The CSV-mapped CubeS model is j2s7s300_end_effector_v1_CubeS.xml, where the /objects.xml include "
             "is commented out", source="upstream_code", ref=f"{CUBES_MODEL}:149-153"),
        Fact("objects.csv ends in CubeS, so omitting obj_params selects the CSV-mapped CubeS model on the "
             "first reset", source="upstream_code", ref="gym-kinova-gripper/objects.csv:39967"),
        Fact("The medium-box model defines its box inline", source="upstream_code", ref=f"{HAND_MODEL}:149-154"),
        Fact("The shapes and sizes in KinovaGripper_Env.test_self include Cube and M", source="upstream_code",
             ref=f"{ENV}:1581-1583"),
        Fact("test_self calls reset with only obj_params, omitting shape_keys and hand_orientation, which the "
             "current signature requires", source="upstream_code", ref=f"{ENV}:1621-1623"),
        Fact("The constructor unpickles kinova_description/gc_model.pkl with pickle.load", source="upstream_code",
             ref=f"{ENV}:248"),
        Fact("The pinned gc_model.pkl records _sklearn_version at pickle offset 500 and 0.22.2.post1 at offset 523",
             source="upstream_code", ref=f"{ENV}:248"),
        Fact("reset selects the object coordinate row with numpy's global random generator", source="upstream_code",
             ref=f"{ENV}:1044"),
        Fact("A random hand orientation for CubeM samples normal, rotated or top with numpy's global random "
             "generator; any other string leaves normal", source="upstream_code", ref=f"{ENV}:1186-1222"),
        Fact("A reset reads objects.csv while obj_keys is empty, and the explicit object pair bypasses "
             "get_object's pop-and-rewrite path", source="upstream_code", ref=f"{ENV}:1165-1175"),
        Fact("An absent or empty objects.csv is generated from the shape keys", source="upstream_code",
             ref=f"{ENV}:966-975"),
        Fact("get_object pops an object key, truncates and rewrites objects.csv, and loads the mapped model",
             source="upstream_code", ref=f"{ENV}:986-1005"),
        Fact("write_xml rewrites the selected MJCF hand euler in the package directory and reloads MjSim",
             source="upstream_code", ref=f"{ENV}:875-879"),
        Fact("The native reset returns the state vector alone", source="upstream_code", ref=f"{ENV}:1381-1410"),
        Fact("The medium-box model declares object-ground and object-finger friction pairs",
             source="upstream_code", ref=f"{HAND_MODEL}:150-165"),
        Fact("The medium-box model declares velocity servos for the sliders and fingers and motor actuators for "
             "the sliders", source="upstream_code", ref=f"{HAND_MODEL}:211-222"),
        Fact("The medium-box model declares nine joint-position channels and 17 rangefinders without configured "
             "sensor noise", source="upstream_code", ref=f"{HAND_MODEL}:244-291"),
        Fact("The rangefinder reader returns 17 values", source="upstream_code", ref=f"{ENV}:552-561"),
        Fact("The step loop runs its frame skips without wall-clock pacing", source="upstream_code",
             ref=f"{ENV}:1495-1552"),
        Fact("One native step call runs frame_skip=15 MuJoCo steps", source="upstream_code",
             ref=f"{ENV}:1516-1535"),
        Fact("get_sim_state returns qpos and set_sim_state sets qpos and calls forward", source="upstream_code",
             ref=f"{ENV}:346-353"),
        Fact("The constructor sets _viewer to None", source="upstream_code", ref=f"{ENV}:108"),
        Fact("render() and render_img() each create MjViewer only when called", source="upstream_code",
             ref=f"{ENV}:1414-1427"),
        Fact("classifier_network imports gpytorch and its variational modules at import time",
             source="upstream_code", ref="gym-kinova-gripper/classifier_network.py:16-19"),
        Fact("_set_state assigns qpos and calls forward", source="upstream_code", ref=f"{ENV}:692-703"),
        Fact("close only drops the viewer and makes no simulator call", source="upstream_code",
             ref=f"{ENV}:1478-1480"),
        Fact("The nested setup.py declares only gym and names no packages or modules", source="upstream_code",
             ref=f"{SETUP}:6"),
        Fact("The export root requirements.txt lists torch, gpytorch, numpy, pandas, matplotlib, tensorboardX "
             "and gym without versions", source="upstream_code", ref="requirements.txt:1-9"),
        Fact("The upstream setup says its scripts must run from inside the gym-kinova-gripper directory",
             source="vendor_doc", ref="setup.md:78"),
    ]

    #: The sim halt fences new world calls, lets an in-flight call finish and confirms by read-back; safety reset
    #: releases the confirmed halt (MHS/sdk/docs/sim-host.md:139-167), and the last observation stays readable
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3290-3320).
    safe_state = ("the simulation stops advancing: on the fake backend no step or reset is accepted after an "
                  "e-stop until mhs.safety.reset clears the latch; on the sim backend the SDK host fences new step "
                  "and reset calls after e-stop. A call already in flight can finish, and halt readback confirms "
                  "once world calls are idle. mhs.safety.reset releases the confirmed halt. The endpoint's last "
                  "observation remains readable; the world state is kept (that halt is not an upstream function)")
    #: Fidelity contract of the model as deployed by the fake (spec 05-fidelity section 2).  The fake is
    #: kinematic (F0): one bridge tick integrates the four velocity commands for frame_skip model steps.
    fidelity = {
        "engine": "analytic:kinovagripper-v0-fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) fixes the placeholders of the initial hand and object pose and the integration "
                     "is arithmetic, so one implementation repeats a trajectory; the fake draws with Python's "
                     "random.Random and was not compared with the upstream numpy stream",
        },
        "timestep_ms": 150.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is analytic (F0): it does not run MuJoCo and models no rigid-body dynamics, contacts, "
            "friction, actuator forces, sensor noise or the grasp classifier",
            "the upstream environment is legacy gym: reset(shape_keys, hand_orientation) needs two positional "
            "arguments and step returns a four-tuple (kinova_gripper_env.py:1310, :1552); the fake implements the "
            "gymnasium reset(seed, options) and five-tuple API the bridge calls, and the two required legacy "
            "arguments are accepted through reset options instead",
            "the fake returns the 48-element observation declared by observation_space "
            "(kinova_gripper_env.py:211-237); the local _get_obs() documentation describes 82 elements "
            "(kinova_gripper_env.py:440-454), which the fake does not reproduce",
            "the initial hand/object pose, object size and finger distances are placeholders, not samples from "
            "the upstream coordinate files or object XML models",
            "the 30-step class attribute and the 100-step gym registration are not enforced as a time limit; the "
            "fake only reports done from the lift-reward rule (kinova_gripper_env.py:661-663)",
            "MuJoCo 1.50, mujoco-py, a C compiler and a MuJoCo licence key are required upstream "
            "(README.md:7-10); the fake was never compared with the upstream simulator",
        ],
    }

    #: The sim backend is the registered environment on MuJoCo 2.1.0 through mujoco-py 2.1.2.14, F1.  The stop is
    #: the host's built-in halt, not an upstream call.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:MuJoCo 2.1.0 via mujoco-py 2.1.2.14",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the native reset is reset(shape_keys, hand_orientation, ...) and accepts neither seed "
                         "nor options (kinova_gripper_env.py:1310); the bridge discards a supplied seed for this "
                         "profile and returns the neutral seed field 0 (MHS/sdk/src/mhs/bridge/gymnasium.py:"
                         "3651-3673).  The deployed reset draws the CubeM orientation with np.random.rand() "
                         "(:1208-1220) and samples a row from one of the three populated "
                         "with_noise/train_coords files with np.random.randint() (:1044, :1231-1247); the "
                         "alternate SciPy/NumPy position fallback (:821-849, :1248-1251) is outside that "
                         "populated-file path.  The native seed() stores a separate self.np_random "
                         "(:1487-1489).  The deployed native step and its reward/observation path show no "
                         "additional random draw (:438-534, :631-685, :1495-1552), while bridge autoreset repeats "
                         "the reset draws (MHS/sdk/src/mhs/bridge/gymnasium.py:3442-3452, :3651-3673, "
                         ":3776-3802).",
            },
            "timestep_ms": 150.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the deployment runs MuJoCo 2.1.0 with mujoco-py 2.1.2.14, while the clone documents MuJoCo 1.50 "
                "and a manually built mujoco-py 1.50.1.0 (README.md:10, :31-38; setup.md:5, :45-57); the public "
                "Linux x86-64 MuJoCo 2.1.0 asset in the run inputs replaces the keyed 1.50 library, and "
                "mujoco-py 2.1.2.14 builds and links cymj "
                "against libmujoco210, retaining the load_model_from_path, MjSim and MjViewer APIs the clone "
                "imports (kinova_gripper_env.py:21-22, :62, :102, :1414-1427; installed "
                "mujoco_py/__init__.py:1-12, utils.py:61-80, builder.py:70-79, :204-217, :267-281, :503-504); "
                "the deployment sets MUJOCO_PY_FORCE_CPU=1 so mujoco-py skips its NVIDIA-driver probe; "
                "with no GPU it builds the Linux CPU/OSMesa shim against the archive's libglewosmesa.so and "
                "Mesa's software OSMesa (installed mujoco_py/builder.py:70-79, :267-281).  Numerical equivalence "
                "with the documented stack was not verified",
                "the declared observation Box has 48 values (kinova_gripper_env.py:229-237) while _get_obs "
                "returns the 82-value local vector documented at :440-454; the bridge publishes the upstream "
                "value unchanged, so the observation is neither clipped nor reshaped to the Box and the Box "
                "does not bound it",
                "the medium-box model integrates rigid bodies and contacts with explicitly parameterized "
                "object-ground and object-finger friction pairs and velocity servos plus slider "
                "gravity-compensation motors (j2s7s300_end_effector_v1_mbox.xml:150-165, :211-222; "
                "kinova_gripper_env.py:1510-1535), but the package has no measured match to physical contact "
                "or actuator response",
                "the medium-box model declares nine joint-position channels and 17 rangefinders without "
                "configured sensor noise (j2s7s300_end_effector_v1_mbox.xml:244-291); the reset's with_noise "
                "refers to stored starting poses, not sensor noise (kinova_gripper_env.py:552-561, "
                ":1231-1255)",
                "the class attribute max_episode_steps 30 (kinova_gripper_env.py:123) is not applied by step; the "
                "registration configures 100 and installed Gym 0.17.2's TimeLimit wrapper adds that limit and "
                "sets done at call 100 (gym-kinova-gripper/gym_kinova_gripper/__init__.py:3-6; installed "
                "gym/envs/registration.py:84-100, gym/wrappers/time_limit.py:14-25).  Native done comes from the "
                "lift rule (kinova_gripper_env.py:661-666, :1545-1552); the bridge's legacy four-tuple path publishes "
                "terminated=bool(done) and truncated=false, preserving Gym's TimeLimit.truncated marker in info "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3611-3636)",
                "every reset rewrites the selected MJCF's hand euler in the pinned package directory "
                "(kinova_gripper_env.py:875-879) and recreates MjSim (:875-879, :1281); the first reset reads "
                "the populated objects.csv while obj_keys is empty (:966-981, :1165-1168), and an absent or "
                "empty CSV can still be generated (:969-975, :895-964).  The pinned explicit object pair "
                "bypasses the pop-and-rewrite path (:986-999, :1171-1175) and leaves the keys cached across later "
                "resets; :1002-1003 belongs to the CSV-selected branch.  The simulated model therefore is the "
                "upstream's runtime file, not an immutable copy, and the deployment makes the pinned source "
                "mount writable for this reason",
                "the native reset requires shape_keys and hand_orientation (kinova_gripper_env.py:1310); the "
                "package combines the teleoperation's shape_keys ['CubeM','CubeS'] and hand_orientation "
                "'random' (teleop.py:74) with obj_params ['Cube','M'] (the medium-box branch at :1061-1070) as "
                "a deployment choice, not a call the upstream makes in one piece: the shape/size loop in "
                "KinovaGripper_Env.test_self reaches that pair but omits the two required reset arguments in "
                "the current signature (:1581-1583, :1621-1623).  For CubeM, 'random' samples normal, rotated or "
                "top (:1186-1222); any other string, including 'top', leaves the selector at normal.  The shape "
                "keys populate the object lookup and drive schedule generation if the CSV needs creation "
                "(:807-818, :895-898, :966-981, :1149-1175); different valid keys change that lookup and the "
                "generated schedule, and an empty or invalid list fails upstream (:812-817).  The explicit pair "
                "selects the medium-box model for this deployment (:1061-1070), which defines its box inline "
                "(j2s7s300_end_effector_v1_mbox.xml:149-154); without obj_params, objects.csv:39967 ends in "
                "CubeS and the first reset selects the CSV-mapped CubeS model, whose "
                "j2s7s300_end_effector_v1_CubeS.xml comments out the /objects.xml include (:149-153), while "
                "the explicit small-cube branch uses j2s7s300_end_effector_v1.xml with the active absolute "
                "include (:162)",
                "reset is full: it creates a new MjSim and assigns the initial state (kinova_gripper_env.py:"
                "875-880, :1331-1347, :1367-1410); Gym 0.17.2's wrapper resets its counter and passes the native "
                "result through (installed gym/wrappers/time_limit.py:23-25), the native reset returns states "
                "alone (:1381-1410) and the upstream caller supplies its own done=False (main_DDPGfD.py:158), and "
                "the child sends one result that the bridge stores as the observation "
                "with empty info and both terminal flags cleared (MHS/sdk/src/mhs/bridge/sim_host_child.py:"
                "198-215, :607-610; MHS/sdk/src/mhs/bridge/gymnasium.py:3804-3823).  Its tuple branch would "
                "take the first member as the observation and use the second only if it were a mapping",
                "render() and render_img() each create an MjViewer and a GLFW window when called "
                "(kinova_gripper_env.py:1414-1419, :1424-1427; installed mujoco_py/mjviewer.py:15, :27-28, "
                ":110, :136-137; opengl_context.pyx:88-99), and the constructor leaves _viewer None (:108); the "
                "served reset and step paths never invoke either rendering entry point, and the isolated "
                "backend binds no render capability (MHS/sdk/src/mhs/driver/families.py:1893-1895).  The "
                "deployment sets no display (the run inputs declare none): the served reset and step paths never "
                "call either entry point, so no X server is needed",
                "one request tick executes one native control call of 15 MuJoCo steps at 10 ms each, for a "
                "150 ms control period (kinova_gripper_env.py:51, :130, :1516-1535; "
                "j2s7s300_end_effector_v1_mbox.xml:10; installed mujoco_py/mjsim.pyx:68-78, :115-129), and the "
                "step loop runs its frame skips without wall-clock pacing (kinova_gripper_env.py:1495-1552; "
                "MHS/spec/05-fidelity.md:76, :169-174).  clock is lockstep: the native loop advances only when "
                "called (kinova_gripper_env.py:1516-1535) and the bridge dispatches one native step per tick "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3442-3460); reset creates a fresh simulation and calls "
                "forward() after positioning (kinova_gripper_env.py:692-703, :875-880)",
                "the served backend has no checkpoint profile.  Upstream's get_sim_state and set_sim_state are "
                "position helpers.  They do not capture the complete environment, wrapper and RNG state "
                "(kinova_gripper_env.py:346-353; MHS/sdk/src/mhs/driver/families.py:2005-2019, :2112-2116)",
                "the sim e-stop is the isolated simulator host's built-in halt, not an upstream function; "
                "close() only drops the viewer (kinova_gripper_env.py:1478-1480)",
            ],
        },
    }
