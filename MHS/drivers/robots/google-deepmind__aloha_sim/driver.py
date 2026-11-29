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
    #: it at pyproject.toml:18) and steps the same model with ``mujoco.mj_step``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:568).  Each value cites the upstream line that states it, or the SDK bridge
    #: line for bridge-owned behaviour; where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: aloha_pbr.xml:17 is <mujoco model="aloha">, the clone imports mujoco
            # at aloha_sim/viewer.py:48, requires it at pyproject.toml:18 and the asset README states MuJoCo 3.1.1
            # or later at aloha_sim/assets/aloha/README.md:3.  The clone's task environments step a dm_control
            # composer environment (aloha_sim/viewer.py:200 and :299); the served bare model has no step loop in
            # the clone, so the SDK bridge supplies the step, mujoco.mj_step at
            # MHS/sdk/src/mhs/bridge/mujoco.py:568.
            "engine": "mujoco:aloha (mujoco.mj_step on aloha_sim/assets/aloha/aloha_pbr.xml)",
            # F1: a rigid-body MJCF with actual collision geoms (aloha_pbr.xml:129-135 and :180-184, built from the
            # collision defaults at :107-115) whose two finger pairs are coupled by equality constraints
            # (aloha_pbr.xml:299-301), driven by 14 position actuators (joint_position_actuators.xml:19-33) with
            # gains in aloha_pbr.xml:50-96.  Not F2: the model declares no sensor (<sensor> is absent) or noise
            # model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone seeds its task environments (task_suite.py:102 and :148; the tests use
                # np.random.RandomState(seed=123) at aloha_sim/tasks/test/aloha2_task_test.py:51, and README.md:162
                # says random_seed = 42 + episode_index), but this package serves the bare MJCF, not that environment.
                # The bridge's reset is mj_resetData + mj_forward and takes no seed
                # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), and the bridge reports no determinism claim
                # (MHS/sdk/src/mhs/bridge/mujoco.py:445), so no seed selects or replays a trajectory.  The clone
                # states no determinism guarantee for this model.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone's task environment accepts a random_state seed (aloha_sim/task_suite.py:102 and "
                         ":148; its tests use np.random.RandomState(seed=123) at "
                         "aloha_sim/tasks/test/aloha2_task_test.py:51, and README.md:162 says random_seed = 42 + "
                         "episode_index), but this package serves the bare MJCF, not that environment: "
                         "cap.world.reset.v1 restores the model defaults with mj_resetData and does not use the "
                         "seed (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), and the bridge reports no determinism "
                         "claim (MHS/sdk/src/mhs/bridge/mujoco.py:445).  The clone states no determinism guarantee "
                         "for the model itself",
            },
            # The pinned source states no physics timestep: aloha_pbr.xml:20 is <option cone="elliptic"
            # impratio="10"/> with no timestep, and the clone's task environment declares a 0.02 s control period
            # (task_suite.py:40), not the integrator step.  timestep_ms is 0 because no upstream line states the
            # step; the bridge reports the effective model.opt.timestep at runtime
            # (MHS/sdk/src/mhs/bridge/mujoco.py:180-181 and :496), compiled from the pinned MuJoCo library's own
            # default (sim.lock.json resolves mujoco==3.17.0).
            "timestep_ms": 0.0,
            # The served bridge calls mj_step in a loop with no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569);
            # the clone's viewer loop (aloha_sim/viewer.py:293-305) and its 0.01 s pause sleep (:364) are not this
            # backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the model declares no clock, and the viewer's loop
            # (aloha_sim/viewer.py:299) is not served.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the full
            # model defaults (qpos, qvel, ctrl, time), not the task environment's HOME_QPOS/HOME_CTRL and prop
            # placement (aloha_sim/tasks/base/aloha2_task.py:380-390) or the neutral_pose keyframe
            # (joint_position_actuators.xml:36-43).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:502 and :793).  The
            # model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the MJCF has collision geoms (aloha_pbr.xml:129-135 and :180-184, "
                "built from the collision defaults at :107-115), the finger equality (aloha_pbr.xml:299-301) and 14 "
                "position servos (joint_position_actuators.xml:19-33) with their gains (aloha_pbr.xml:50-96); it "
                "declares no sensor or noise model, so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file (collision and "
                "friction defaults aloha_pbr.xml:107-115, body inertials such as :126-131, joint damping, armature "
                "and frictionloss and actuator gains :49-96; actuators joint_position_actuators.xml:19-33) and "
                "were not compared with a physical ALOHA; no physical device was measured, so F3 is not claimed",
                "the pinned source does not state the physics timestep: aloha_pbr.xml:20 sets cone and impratio but "
                "no timestep, the task environment declares a 0.02 s control period (task_suite.py:40), which is not "
                "the integrator step and is not served, and the clone states no frame-skip constant.  timestep_ms "
                "is 0 because no upstream line states the step; the bridge reports the effective model.opt.timestep "
                "at runtime (MHS/sdk/src/mhs/bridge/mujoco.py:180-181 and :496)",
                "the clone's task environment seeds its prop randomization through create_task_env(random_state=...) "
                "(task_suite.py:102 and :148; aloha_sim/tasks/base/aloha2_task.py:390) and its tests use "
                "np.random.RandomState(seed=123) (aloha_sim/tasks/test/aloha2_task_test.py:51), but the served bare "
                "MJCF has no randomization and the bridge reset (mj_resetData + mj_forward, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:526-527) does not use the seed; the clone states no determinism "
                "guarantee for this model",
                "reset is full for the model defaults (mj_resetData + mj_forward, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the task environment's reset instead writes HOME_QPOS "
                "and HOME_CTRL and runs its prop placers (aloha_sim/tasks/base/aloha2_task.py:380-390), and the "
                "neutral_pose keyframe (joint_position_actuators.xml:36-43) is not applied",
                "no wall-clock pacing: realtime_factor 0, and the served bridge steps as fast as it is called "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the clone's viewer loop with its own sleeps "
                "(aloha_sim/viewer.py:293-305 and :364) is not this backend",
                "snapshot and restore are the SDK bridge's integration-state codec (mj_getState/mj_setState, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:502 and :793), not a model feature; the clone defines no "
                "restore, and its physics.get_state() is read as an observation "
                "(aloha_sim/tasks/base/aloha2_task.py:459), not a snapshot/restore pair",
                "the upstream is a model description plus task environments; this package serves the bare MJCF "
                "through the MuJoCo bridge, so the task rewards, observations, cameras, prop randomization and "
                "rendering are not served (task environment: aloha_sim/tasks/base/aloha2_task.py:364-365, :380-390 "
                "and :459; cameras in the model: aloha_pbr.xml:122-123; bridge state: "
                "MHS/sdk/src/mhs/bridge/mujoco.py:488-498)",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl, not the scene's textures, "
                "cameras or a rendered image (MHS/sdk/src/mhs/bridge/mujoco.py:488-498)",
            ],
        },
    }
