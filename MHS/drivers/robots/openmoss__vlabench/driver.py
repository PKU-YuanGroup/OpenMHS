"""OpenMHS driver for gh.openmoss/vlabench: the xArm7 MuJoCo scene of the VLABench clone (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names an MJCF scene of the card and the bridge derives the
whole contract from the model it loads.  The card lists two robot scenes (``models[0]`` the Franka panda scene and
``models[1]`` the xArm7 scene); this package serves ``models[1]`` because every one of its eight actuators states a
``ctrlrange`` (``xarm7.xml:33`` and ``:173-179``), while the panda model leaves its seven arm actuators without a
control range.  The step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange``, and the
state is the integration state of the model plus the tick count; ``cap.world.reset.v1`` resets the data to the model
defaults.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The card's entry symbol is an environment wrapper, ``VLABench.envs.dm_env:LM4ManipDMEnv`` (a dm_control composer
Environment), not a model file: the MuJoCo family serves the listed MJCF scene, so the bridge's native object is the
``mujoco`` library and the package does not load the upstream environment or its task scene.  The model file is read
from the read-only clone at the pinned commit; neither the model nor its mesh assets are copied into this package and
the clone is never imported or run.

The gate cannot install MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same model file for the model shape (actuator count, control ranges, joint count, time step)
but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's F0
contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract (the real ``mujoco`` module stepping the
same scene with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file; the orchestrator's recorded run of that backend is in ``sim.lock.json``.
The author's gate could not import MuJoCo, so the sim contract cites the clone's lines and says in its gaps where the
clone states nothing.  Every Fact cites a line of the clone at commit cf588fe60c0c7282174fe979f5913170cfe69017.  This
package is model-authored and unreviewed: it is checked on the fake backend only, and no hardware run is claimed.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "VLABench/assets/robots/xarm7/xarm7.xml"
SCENE = "VLABench/assets/robots/xarm7/scene.xml"
CONFIG = "VLABench/configs/robot_config.json"
DM_ENV = "VLABench/envs/dm_env.py"
ENV_FACTORY = "VLABench/envs/__init__.py"
#: The card's models[1], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/openmoss/vlabench/" + SCENE


class VLABenchXArm7(MujocoDriver):
    device_id = "vlabench-xarm7"
    model_path = MODEL_PATH
    native = "VLABench.envs.dm_env:LM4ManipDMEnv"
    backends = {"fake": FakeMujoco}
    display_name = "VLABench xArm7 (MuJoCo scene)"
    vendor, model = "OpenMoss", "VLABench xArm7"
    tags = ["vlabench", "xarm7", "manipulation", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The card's entry symbol LM4ManipDMEnv is a dm_control composer.Environment subclass that overrides "
             "reset and step", source="upstream_code", ref=f"{DM_ENV}:7-41"),
        Fact("The card lists the xarm7 scene as models[1]: its root is '<mujoco model=\"xarm7 scene\">' and it "
             "includes xarm7.xml", source="upstream_code", ref=f"{SCENE}:1-2"),
        Fact("The xarm7 model root is '<mujoco model=\"xarm7\">' and its compiler sets autolimits=true",
             source="upstream_code", ref=f"{MODEL}:1-2"),
        Fact("The robot config maps the xarm robot to xarm7/xarm7.xml and gives it 8 default_qpos values",
             source="upstream_code", ref=f"{CONFIG}:8-12"),
        Fact("The model sets no option timestep: its <option> element carries only integrator=implicitfast",
             source="upstream_code", ref=f"{MODEL}:4"),
        Fact("The model has 8 actuators: act1 to act7 on the seven arm joints and a gripper actuator on the split "
             "tendon", source="upstream_code", ref=f"{MODEL}:171-180"),
        Fact("The default class xarm7 states a general ctrlrange of -6.28319 to 6.28319 for the arm actuators",
             source="upstream_code", ref=f"{MODEL}:30-33"),
        Fact("act2 states ctrlrange -2.059 to 2.0944, act4 -0.19198 to 3.927, act6 -1.69297 to 3.14159 and the "
             "gripper 0 to 255", source="upstream_code", ref=f"{MODEL}:173-179"),
        Fact("The model has 13 hinge joints: joint1 to joint7, the left and right driver, finger and inner-knuckle "
             "joints", source="upstream_code", ref=f"{MODEL}:64-136"),
        Fact("The gripper tendon couples the left and right driver joints with coef 0.5", source="upstream_code",
             ref=f"{MODEL}:158-161"),
        Fact("The scene adds a floor plane and a cylindrical pad to the xarm7 model", source="upstream_code",
             ref=f"{SCENE}:19-22"),
        Fact("The env factory loads the robot from robot_config and constructs LM4ManipDMEnv(task, time_limit, "
             "reset_wait_step)", source="upstream_code", ref=f"{ENV_FACTORY}:42-54"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the model integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it
    #: parses the MJCF text for the eight actuator control ranges (xarm7.xml:30-33, :171-180), the 13 hinge joints
    #: (:64-136) and the model step, then integrates a placeholder first-order motion of each actuated joint toward
    #: its control target.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below; it does not
    #: inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number: mj_resetData restores its zero arrays and mj_step applies the same
            # fixed first-order update for the same ctrl sequence.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in has no RNG and no seed: its mj_resetData restores its zero arrays and its mj_step "
                     "applies the same fixed first-order update for the same ctrl sequence, so a reset repeats the "
                     "placeholder. The bridge's reset accepts a seed for the class contract but does not use it. That "
                     "repeatability is fake.py's placeholder update, not MuJoCo's mj_step",
        },
        # fake.py reads the model's step: the model sets no <option timestep> (xarm7.xml:4), so fake.py uses the
        # 0.002 s MuJoCo library default as a placeholder.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # fake.py has no mj_getState/mj_setState; the bridge falls back to its time/qpos/qvel/act/ctrl checkpoint.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "MJCF for the eight actuator control ranges (xarm7.xml:30-33, :171-180), the 13 hinge joints (:64-136) "
            "and the tendon (:158-161), then integrates a placeholder first-order motion of each actuated joint "
            "toward its control target; it resolves no contact, friction, inertia, equality, tendon, actuator or "
            "sensor dynamics and produces no MuJoCo trajectory",
            "the stand-in loads no mesh or texture (xarm7.xml:11-26) and resolves neither the scene's floor and "
            "cylinder (scene.xml:19-22) nor the model's equality constraints (xarm7.xml:165-169)",
            "timestep_ms 2.0 is the stand-in's placeholder fallback: the model sets no <option timestep> "
            "(xarm7.xml:4), so no upstream line states the step",
            "the stand-in has no keyframe and no scene: reset restores the parsed model defaults (zero qpos and "
            "qvel), not the upstream environment's start state; the upstream reset applies reset_wait_step steps "
            "and disables gravity and fluid during them (dm_env.py:19-30)",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the package serves the xarm7 MuJoCo model, not the dm_control environment LM4ManipDMEnv or a task "
            "scene: rendering, the environment's rgb/depth/segmentation/point-cloud observations (dm_env.py:118-160), "
            "the reset wait steps and the random layout of the environment are not modelled",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the placeholder 2 ms only",
            "the fake was not compared with MuJoCo, which is not installed where the fake gate runs, and no physical "
            "robot is modelled or was validated",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``backends`` does not name ``sim``, so that backend leaves ``native`` None and the SDK MuJoCo
    #: bridge imports the real ``mujoco`` library, loads the card's xarm7 scene with ``MjModel.from_xml_path`` and
    #: steps it with ``mujoco.mj_step``.  Every value cites the upstream line that states it; where the clone states
    #: nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the clone's package declares mujoco as a core requirement (setup.py:7-13, line 10) and the
            # served model is the MJCF scene at scene.xml:1-2 (which includes xarm7.xml, whose root is xarm7.xml:1).
            # The SDK MuJoCo bridge loads that scene with mujoco.MjModel.from_xml_path and steps it with
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:160-181, :546-568); it does not load or run the
            # upstream dm_control environment (dm_env.py:3, :7, :35-41), which is listed in the gaps.
            "engine": "mujoco:VLABench xarm7 scene (mujoco.mj_step on VLABench/assets/robots/xarm7/scene.xml)",
            # F1 (MHS-005 section 2.3): the MJCF declares rigid bodies, 13 hinge joints, collision geoms, a tendon
            # and eight actuators (xarm7.xml:1-2, :30-33, :64-136, :158-161, :171-180), with a floor and a cylinder
            # in the scene (scene.xml:19-22); mujoco.mj_step integrates them
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568).  F2 is not claimed because the served model declares no
            # sensor or noise model and no actuator dynamics beyond the model's direct actuators; the first gap
            # states the actuator and sensor/noise limitation.  F3 is not claimed because no physical device was
            # compared.
            "fidelity_level": "F1",
            "determinism": {
                # The clone's only seeding code is the evaluation loop's np.random.seed(seed) and random.seed(seed)
                # with seed default 42 (VLABench/evaluation/evaluator/base.py:111, :122-124); the served MuJoCo
                # bridge reset is mj_resetData + mj_forward and does not use cap.world.reset.v1's seed
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-461, :522-529), and the upstream environment's reset also
                # takes no seed (dm_env.py:19-30).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism or seed claim for the served MJCF physics. Its seeding code "
                         "is the evaluation loop's np.random.seed(seed) and random.seed(seed) with seed default 42 "
                         "(VLABench/evaluation/evaluator/base.py:111, :122-124), which seeds the task layout and the "
                         "global Python/numpy RNGs; the environment reset takes no seed (VLABench/envs/dm_env.py:19-30). "
                         "The served MuJoCo bridge reset restores the model defaults with mj_resetData + mj_forward and "
                         "never uses cap.world.reset.v1's seed, so no seed selects or replays a trajectory. MuJoCo may "
                         "repeat a fixed run, but the clone states no such claim",
            },
            # xarm7.xml:4 carries only integrator="implicitfast" and no <option timestep>; scene.xml:1-24 has no
            # <option timestep> either.  The bridge reads the compiled model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496), and MuJoCo supplies its library default because the
            # XML states none.  The pinned source does not state that default, so timestep_ms is 0.0 (not stated)
            # and the bridge reports the effective value in the world state; the upstream task's
            # control_timestep = physics_timestep * NUM_SUBSTEPS with NUM_SUBSTEPS = 100
            # (VLABench/tasks/dm_task.py:25, :62) is a 100-substep control period, not the integration step.  See
            # gaps.
            "timestep_ms": 0.0,
            # The served bridge calls mj_step as fast as the caller steps and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the upstream step (dm_env.py:35-41) and the evaluation
            # loop state no wall-clock pacing, so realtime_factor is 0.
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the clone declares no independent clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults.  The upstream reset (dm_env.py:19-30) additionally runs reset_wait_step steps and
            # changes gravity and fluid, which is not the served reset; see gaps.
            "reset": "full",
            # The pinned MuJoCo (sim.lock.json:59 resolves mujoco==3.17.0) provides mj_getState/mj_setState/
            # mj_stateSize, so the bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-617,
            # :785-812).  The upstream environment exposes no snapshot API, and no physical device was compared;
            # see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the xarm7 MJCF (xarm7.xml:1-2, :64-136, :171-180) "
                "and the scene's floor and cylinder (scene.xml:19-22), but the served state exposes no sensor, "
                "actuator or noise model beyond the model's direct actuators; the environment's rgb, depth, "
                "segmentation and point-cloud observations (dm_env.py:118-160) are not served, so F2 is not claimed",
                "the served model is the raw MJCF scene (scene.xml:1-2 and xarm7.xml:1), not the upstream dm_control "
                "environment LM4ManipDMEnv or a task scene: the environment's reset_wait_step, gravity and fluid "
                "changes (dm_env.py:19-30, :153-169), task layout and random initialization (envs/__init__.py:42-54) "
                "and distractors (dm_env.py:12) are not modelled",
                "the pinned source does not state the physics timestep: xarm7.xml:4 sets only "
                "integrator=\"implicitfast\" and no <option timestep>, scene.xml:1-24 has no <option timestep>, and "
                "dm_env.py:35-41 calls the dm_control step without a step size; the environment's self.timestep "
                "(dm_env.py:10) is an episode step counter, and the upstream task's "
                "control_timestep = physics_timestep * NUM_SUBSTEPS with NUM_SUBSTEPS = 100 "
                "(VLABench/tasks/dm_task.py:25, :62) is a 100-substep control period, not the integration step. "
                "timestep_ms is 0 because no upstream line states the step; the bridge reports the effective "
                "model.opt.timestep in the world state (MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496)",
                "no seed controls the served reset: the bridge reset is mj_resetData + mj_forward and does not use "
                "the reset input's seed (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), and the upstream environment's "
                "reset also takes no seed (dm_env.py:19-30); the clone's only seeding code seeds the evaluation "
                "task layout and the global Python/numpy RNGs "
                "(VLABench/evaluation/evaluator/base.py:111, :122-124), not this physics",
                "no wall-clock pacing: realtime_factor 0; the served mj_step advances simulated time by the model's "
                "effective timestep per tick and never sleeps "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-568), and the clone states no wall-clock factor for the model",
                "snapshot/restore is the SDK MuJoCo bridge's integration-state checkpoint, not an upstream feature: "
                "the bridge uses mj_getState/mj_setState (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812), the "
                "environment exposes no get_state/set_state (dm_env.py:1-237 searched), and restoring a checkpoint is "
                "not a physical replay claim",
                "no physical xArm hardware is modelled or was compared, so F3 is not claimed; the fake backend is the "
                "separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
