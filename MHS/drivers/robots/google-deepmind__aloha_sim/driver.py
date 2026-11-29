"""OpenMHS driver for gh.google-deepmind/aloha_sim: the ALOHA bimanual arm as a MuJoCo model (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene of the card (``models[0]``,
``aloha_sim/assets/aloha/aloha_pbr.xml``) and the bridge derives the whole contract from the model it loads.  The
step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (14 position actuators,
seven per arm), and the state is the integration state of the model (``time``, ``qpos``, ``qvel``) plus the tick
count; ``cap.world.reset.v1`` resets the data to the model defaults.

The device is simulated (R0): there is no hardware backend.  The gate cannot install MuJoCo where it runs, so the
``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the same model file for the model
shape (actuator count, control ranges, joint count) but its integration is a placeholder, not MuJoCo's physics.  The
class-level ``fidelity`` is that stand-in's own F0 contract; a backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same file, and ``fidelity_by_backend["sim"]`` is that simulator's
own contract (F1).  ``sim.lock.json`` records a run of that path; the fake gate never imports MuJoCo.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of it at commit d02904607cca1bf6dfb72f30b522506ac7ca0f91.  This
package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "aloha_sim/assets/aloha/aloha_pbr.xml"
ACTUATORS = "aloha_sim/assets/aloha/joint_position_actuators.xml"
SCENE = "aloha_sim/assets/aloha/scene_pbr.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/google-deepmind/aloha_sim/" + MODEL


class Aloha(MujocoDriver):
    device_id = "aloha"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "ALOHA bimanual arm (MuJoCo model)"
    vendor, model = "Google DeepMind", "ALOHA bimanual arm"
    tags = ["aloha", "bimanual", "manipulation", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The card's main model is the MJCF scene aloha_pbr.xml, whose root element is '<mujoco model=\"aloha\">'",
             source="upstream_code", ref=f"{MODEL}:17"),
        Fact("The scene_pbr.xml scene includes aloha_pbr.xml", source="upstream_code", ref=f"{SCENE}:26"),
        Fact("aloha_pbr.xml includes the actuator definitions of joint_position_actuators.xml", source="upstream_code",
             ref=f"{MODEL}:304"),
        Fact("The model has 14 position actuators, seven per arm: waist, shoulder, elbow, forearm_roll, wrist_angle, "
             "wrist_rotate and finger", source="upstream_code", ref=f"{ACTUATORS}:19-33"),
        Fact("The control range of an actuator comes from the default class of its element: waist, forearm_roll and "
             "wrist_rotate +-3.14158, shoulder -1.85005 to 1.25664, elbow -1.76278 to 1.6057, wrist_angle -1.8675 to "
             "2.23402, finger 0.002 to 0.037", source="upstream_code", ref=f"{MODEL}:50-96"),
        Fact("The finger control range 0.002 to 0.037 m is described as the limits the real robot enforces in "
             "software on its gripper travel", source="upstream_code", ref=f"{MODEL}:75-96"),
        Fact("The model sets no option timestep: its <option> element carries only cone and impratio",
             source="upstream_code", ref=f"{MODEL}:20"),
        Fact("The two fingers of one gripper are coupled by an equality constraint", source="upstream_code",
             ref=f"{MODEL}:299-301"),
        Fact("The model has a neutral_pose keyframe with one qpos value per joint and one ctrl value per actuator",
             source="upstream_code", ref=f"{ACTUATORS}:36-43"),
        Fact("The 16 qpos values are the eight joints of each arm (six hinges and two finger slides); the 14 ctrl "
             "values are the seven actuators of each arm", source="upstream_code", ref=f"{ACTUATORS}:37-42"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; fake.py "
                     "draws no random numbers, and the bridge's reset restores the zeroed data with no seed, so a "
                     "run repeats exactly. That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms), used because the model's
        # <option> element sets no timestep (aloha_sim/assets/aloha/aloha_pbr.xml:20). The value is the stand-in's,
        # not the model's.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and models "
            "no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, contacts and "
            "actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh or texture of the asset directory and resolves no contact, equality or "
            "tendon constraint; the left/right finger equality (aloha_sim/assets/aloha/aloha_pbr.xml:299-301) is "
            "not applied",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the model states no timestep (aloha_sim/assets/aloha/aloha_pbr.xml:20), so no upstream "
            "line states it",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "no rendering is offered, no physical ALOHA robot is modelled, and the fake was not compared with "
            "MuJoCo or with the ALOHA hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library (sim.lock.json resolves mujoco==3.17.0; the clone requires
    #: it at pyproject.toml:18) and steps the same model with ``mujoco.mj_step``.  Each value cites the upstream
    #: line that states it; where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: aloha_pbr.xml:17 is <mujoco model="aloha">, the clone imports mujoco
            # at aloha_sim/viewer.py:48, requires it at pyproject.toml:18 and the asset README states MuJoCo 3.1.1
            # or later at aloha_sim/assets/aloha/README.md:3. The clone has no controller or step loop; the SDK
            # bridge supplies the step, mujoco.mj_step.
            "engine": "mujoco:aloha (mujoco.mj_step on aloha_sim/assets/aloha/aloha_pbr.xml)",
            # F1: a rigid-body MJCF with collision geoms (aloha_pbr.xml:107-115) whose two finger pairs are
            # coupled by equality constraints (aloha_pbr.xml:299-301), driven by 14 position actuators
            # (joint_position_actuators.xml:19-33). Not F2: the model declares no sensor or noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone seeds its task environments (task_suite.py:102 and :148; the tests use
                # np.random.RandomState(seed=123) at tasks/test/aloha2_task_test.py:51, and README.md:162 says
                # random_seed = 42 + episode_index), but this package serves the bare MJCF, not that environment.
                # The bridge's reset is mj_resetData + mj_forward and takes no seed, so no seed selects or replays
                # a trajectory. The clone states no determinism guarantee for this model.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone's task environment accepts a random_state seed (aloha_sim/task_suite.py:102 and "
                         ":148; its tests use np.random.RandomState(seed=123) at "
                         "aloha_sim/tasks/test/aloha2_task_test.py:51, and README.md:162 says random_seed = 42 + "
                         "episode_index), but this package serves the bare MJCF, not that environment: "
                         "cap.world.reset.v1 restores the model defaults with mj_resetData and does not use the "
                         "seed, so no seed selects or replays a trajectory. The clone states no determinism "
                         "guarantee for the model itself",
            },
            # aloha_pbr.xml:20 is <option cone="elliptic" impratio="10"/> with no timestep; MuJoCo then compiles
            # its library default 0.002 s. The clone's task environment declares control_timestep 0.02 s
            # (task_suite.py:40), which is a control period, not this physics timestep, and it is not served here.
            # The clone states no frame-skip constant (see gaps).
            "timestep_ms": 2.0,
            # The served bridge calls mj_step as fast as the caller steps and does not sleep; the clone's viewer
            # loop (aloha_sim/viewer.py:293-305) and its 0.01 s pause sleep (:364) are not this backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the model declares no clock, and the
            # viewer's free-running loop (aloha_sim/viewer.py:299) is not served.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the full model defaults (qpos, qvel, ctrl, time), not
            # the task environment's HOME_QPOS/HOME_CTRL and prop placement
            # (aloha_sim/tasks/base/aloha2_task.py:380-390) or the neutral_pose keyframe
            # (joint_position_actuators.xml:36-43).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION. The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and collision geoms (aloha_pbr.xml:107-115), the finger "
                "equality (aloha_pbr.xml:299-301) and the position servos (joint_position_actuators.xml:19-33) are "
                "the MJCF's, and no actuator, sensor or noise model beyond them is declared, so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(aloha_pbr.xml:50-96; joint_position_actuators.xml:19-33) and were not compared with a physical "
                "ALOHA; no physical device was measured, so F3 is not claimed",
                "the clone states no timestep: aloha_pbr.xml:20 sets cone and impratio but no timestep, so the "
                "declared 2 ms is MuJoCo's library default and not an upstream value. The clone's task environment "
                "declares control_timestep 0.02 s (task_suite.py:40), which is not the physics timestep and is not "
                "served, and the clone states no frame-skip constant",
                "the clone's task environment seeds its prop randomization through create_task_env(random_state=...) "
                "(task_suite.py:102 and :148) and its tests use np.random.RandomState(seed=123) "
                "(tasks/test/aloha2_task_test.py:51), but the served bare MJCF has no randomization and the bridge "
                "reset does not use the seed; the clone states no determinism guarantee for this model",
                "reset is full for the model defaults (mj_resetData + mj_forward): the task environment's reset "
                "instead writes HOME_QPOS and HOME_CTRL and runs its prop placers "
                "(aloha_sim/tasks/base/aloha2_task.py:380-390), and the neutral_pose keyframe "
                "(joint_position_actuators.xml:36-43) is not applied",
                "no wall-clock pacing: realtime_factor 0, and the served bridge steps as fast as it is called; the "
                "clone's viewer loop with its own sleeps (aloha_sim/viewer.py:293-305 and :364) is not this backend",
                "snapshot and restore are the SDK bridge's integration-state codec (mj_getState/mj_setState), not a "
                "model feature; the clone states no snapshot or restore API",
                "the upstream is a model description plus task environments; this package serves the bare MJCF "
                "through the MuJoCo bridge, so the task rewards, observations, cameras, prop randomization and "
                "rendering are not served",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl, not the scene's textures, "
                "cameras or a rendered image",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
