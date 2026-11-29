"""OpenMHS driver for gh.embomaster/polysim: the Unitree G1 29-DoF MuJoCo scene (a MuJoCo family driver).

The card's entry symbol ``humanoidverse.simulator.mujoco.mujoco:MuJoCo`` exists at line 15 of the clone: a
``BaseSimulator`` wrapper that needs a Hydra config, Torch, ``mujoco`` and (unless headless) a viewer, and whose
``load_assets`` reads ``config.robot.asset``.  It is not imported or run here.  This package serves the card's
``models[0]``, ``humanoidverse/data/robots/g1/scene_29dof.xml``, through ``MujocoDriver``: the bridge loads the MJCF,
takes the step action from ``data.ctrl`` (29 motors, bounded per actuator by the model's ``ctrlrange``) and derives
the world state from the model and data arrays.  The scene includes ``g1_29dof_old.xml``, the 29-DoF G1 model with a
floating base.

The device is simulated (R0, ``world.sim``): there is no hardware backend, no physical stop and no operator-required
limit.  MuJoCo is not installed and cannot be installed where the acceptance gate runs (no network, no pip), so the
``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It parses the same MJCF for the joint shape,
the 29 actuators, their explicit control ranges, the free base pose and the option step, but its integration is a
placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's own F0 contract and its ``gaps``
say what it leaves out.  The real simulator's contract is ``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco``
library stepping the same file with ``mujoco.mj_step``); it cites the upstream step, frame-skip and seeding lines and
does not inherit the fake's engine or gaps.  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file; that path was not run here.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line or line range of the clone at commit
0fdb349785479b5c0c30d3c676fae67025b8d34a.  This package is model-authored and unreviewed: it is checked on the fake
backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "humanoidverse/data/robots/g1/scene_29dof.xml"
ROBOT = "humanoidverse/data/robots/g1/g1_29dof_old.xml"
CONFIG = "humanoidverse/config/simulator/mujoco.yaml"
SIM2SIM = "sim2real/config/g1_29dof_hist.yaml"
SIMULATOR = "humanoidverse/simulator/mujoco/mujoco.py"
README = "README.md"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/embomaster/polysim/" + MODEL


class G1Sim(MujocoDriver):
    device_id = "g1_mujoco"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree G1 29-DoF (PolySim MuJoCo scene)"
    vendor, model = "Embodied Master (PolySim)", "Unitree G1 29-DoF"
    tags = ["unitree", "g1", "humanoid", "29dof", "mujoco", "simulation", "polysim"]
    facts = [
        Fact("PolySim is a whole-body-control training platform that integrates multiple heterogeneous simulators",
             source="vendor_doc", ref=f"{README}:15"),
        Fact("The TODO list marks sim2sim in MuJoCo released and sim2real videos with the Unitree SDK on G1 still "
             "unchecked", source="vendor_doc", ref=f"{README}:48-49"),
        Fact("The MuJoCo environment section installs mujoco and torch with pip", source="vendor_doc",
             ref=f"{README}:219"),
        Fact("The MuJoCo simulator config sets _target_ to humanoidverse.simulator.mujoco.mujoco.MuJoCo, the "
             "simulator name to mujoco, fps 200, control_decimation 4, substeps 1 and gravity 0 0 -9.81",
             source="upstream_code", ref=f"{CONFIG}:5-18"),
        Fact("The class MuJoCo extends BaseSimulator", source="upstream_code", ref=f"{SIMULATOR}:15"),
        Fact("setup derives sim_dt as 1 / sim.fps and sim_substeps from sim.substeps", source="upstream_code",
             ref=f"{SIMULATOR}:57-58"),
        Fact("load_assets loads the MJCF with mujoco.MjModel.from_xml_path, overwrites opt.timestep with 0.005 s and "
             "constructs an MjData", source="upstream_code", ref=f"{SIMULATOR}:147-150"),
        Fact("The simulation loop writes the PD torques to data.ctrl and calls mujoco.mj_step", source="upstream_code",
             ref=f"{SIMULATOR}:524-526"),
        Fact("The scene declares the model g1_29dof scene and includes g1_29dof_old.xml", source="upstream_code",
             ref=f"{MODEL}:1-2"),
        Fact("The included model declares g1_29dof and the compiler angle unit radian with meshdir meshes",
             source="upstream_code", ref=f"{ROBOT}:1-2"),
        Fact("The world body pelvis starts at 0 0 0.793 and carries the free joint floating_base_joint",
             source="upstream_code", ref=f"{ROBOT}:63-66"),
        Fact("The actuator section has 29 motor actuators, one per hinge joint, each with an explicit ctrlrange",
             source="upstream_code", ref=f"{ROBOT}:386-420"),
        Fact("The control ranges are -88 88 for the hips and waist yaw, -139 139 for the knees, -50 50 for the "
             "ankles and waist roll/pitch, -25 25 for the shoulders, elbows and wrist rolls, and -5 5 for wrist "
             "pitch/yaw", source="upstream_code", ref=f"{ROBOT}:387-419"),
        Fact("The Sim2Sim config points ROBOT_SCENE at ../humanoidverse/data/robots/g1/scene_29dof.xml",
             source="upstream_code", ref=f"{SIM2SIM}:2"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the model state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its integration is a
    #: placeholder, so it cannot claim the real engine's F1.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder velocity integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores the parsed qpos0 and zeros and "
                     "mj_step applies the same placeholder update for the same ctrl sequence, so a run repeats "
                     "exactly. cap.world.reset.v1 accepts a seed for the class contract but the stand-in does not "
                     "use it. That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py `_DEFAULT_TIMESTEP`: a placeholder copy of MuJoCo's library default (2 ms), used because the scene
        # and the included robot model declare no <option timestep> (scene_29dof.xml:1-2; g1_29dof_old.xml:1-2).
        # It is the stand-in's placeholder, not an upstream value; the upstream class overwrites the loaded model
        # to 0.005 s (humanoidverse/simulator/mujoco/mujoco.py:148), which this stand-in does not run.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "MJCF for the free base, the 29 hinge joints, the 29 motor actuators, their explicit ctrlranges and the "
            "included model file, then gives each actuated hinge a placeholder velocity proportional to its control "
            "value and holds the free base where the model puts it; it computes no inertia, torque, gravity, contact, "
            "friction, constraint, damping or actuator dynamics and produces no MuJoCo trajectory",
            "the stand-in loads no STL mesh or texture and resolves no collision or contact; the model's floor "
            "(scene_29dof.xml:21), collision geoms, sites, sensors and default classes are parsed only for the joint "
            "and actuator shape",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_DEFAULT_TIMESTEP); the scene and the included robot model declare no <option timestep> "
            "(scene_29dof.xml:1-2; g1_29dof_old.xml:1-2), and the upstream class's 0.005 s overwrite "
            "(humanoidverse/simulator/mujoco/mujoco.py:148) is not run by the stand-in",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the upstream class humanoidverse.simulator.mujoco.mujoco:MuJoCo needs Hydra, Torch and a viewer and is "
            "not imported or run by this package; its control loop, PD controller, terrain setup, sensors, rewards "
            "and terminations are not exposed here",
            "no wall-clock pacing: realtime_factor 0; the stand-in advances simulated time by its placeholder step "
            "only",
            "MuJoCo itself was not importable where the gate ran, so no trajectory of this package was compared with "
            "the real engine, and no physical G1 is modelled or validated against the Unitree hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library, loads the card's scene with ``MjModel.from_xml_path`` and
    #: steps it with ``mujoco.mj_step``.  Each value cites the upstream line that states it; where the clone or the
    #: served direct-load path states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the library the upstream imports and steps: humanoidverse/simulator/mujoco/mujoco.py:11
            # imports it and :526 calls mujoco.mj_step after writing data.ctrl; load_assets loads the MJCF with
            # MjModel.from_xml_path at :147.  The card's served scene is scene_29dof.xml.
            "engine": "mujoco:g1_29dof (mujoco.mj_step on humanoidverse/data/robots/g1/scene_29dof.xml)",
            # F1: mj_step integrates the G1 rigid bodies and the scene's floor contacts (scene_29dof.xml:21) with the
            # model's 29 direct-torque motor actuators and joint damping/frictionloss/armature defaults
            # (g1_29dof_old.xml:5-19, :386-420); there is no actuator, sensor or noise model beyond them, so F2 is
            # not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The upstream defines seeding(seed) at humanoidverse/utils/common.py:100-108 (random, numpy, torch,
                # PYTHONHASHSEED and CUDA), but its only call in the MuJoCo entry point is commented out at
                # humanoidverse/hydra_server.py:160-165; the env reset/domain randomization draw from unseeded torch
                # RNG (humanoidverse/envs/legged_base_task/legged_robot_base.py:866, :889, :895) and torch.randint
                # (:103, :321).  The served reset is mj_resetData + mj_forward and ignores the reset seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream defines seeding(seed) at humanoidverse/utils/common.py:100-108, but its only "
                         "call in the MuJoCo entry point is commented out (humanoidverse/hydra_server.py:160-165), so "
                         "config.seed 0 (humanoidverse/config/base.yaml:10) is not applied. The environment reset and "
                         "domain randomization draw from unseeded torch RNG "
                         "(humanoidverse/envs/legged_base_task/legged_robot_base.py:866, :889, :895) and "
                         "torch.randint (:103, :321), and the served reset restores model defaults without using "
                         "cap.world.reset.v1's seed. No seed therefore selects or replays a trajectory; MuJoCo's "
                         "mj_step is deterministic for a fixed build, model and options, but the upstream states no "
                         "seed-controlled or exact replay claim",
            },
            # The upstream's physics step is mujoco.py:148 (model.opt.timestep = 0.005 s) and its setup derives
            # sim_dt = 1/fps (mujoco.py:57) with fps 200 (mujoco.yaml:15).  The environment applies one action over
            # control_decimation 4 physics steps (mujoco.yaml:16;
            # humanoidverse/envs/legged_base_task/legged_robot_base.py:235), a 20 ms control period; timestep_ms is
            # the physics step (FID-015).
            "timestep_ms": 5.0,
            # No wall-clock pacing: the upstream physics loop calls simulate_at_each_physics_step without sleeping
            # (humanoidverse/envs/legged_base_task/legged_robot_base.py:234-240;
            # humanoidverse/simulator/mujoco/mujoco.py:496-526).  The only viewer sync is mujoco.py:529-530.  The
            # sim2real BaseSimulator's rclpy rate.sleep (sim2real/sim_env/base_sim.py:201) is a different upstream
            # path and is not this backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step, as it advances in the upstream loop at
            # legged_robot_base.py:235-240 / mujoco.py:526.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward and restores the full model defaults; the upstream
            # create_envs also calls mj_resetData and then writes the configured base init position/quaternion
            # (mujoco.py:242-248), which is not the served reset.
            "reset": "full",
            # The clone states nothing about snapshot/restore.  The served sim backend is the SDK bridge's MuJoCo
            # integration-state codec, which needs the real module's mj_getState/mj_setState/mj_stateSize;
            # sim.lock.json resolves mujoco==3.17.0.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the model's rigid bodies and the scene's floor "
                "contacts (scene_29dof.xml:21) with 29 direct-torque motor actuators (g1_29dof_old.xml:386-420) and "
                "the model's joint damping, frictionloss and armature defaults (g1_29dof_old.xml:5-19). There is no "
                "actuator, sensor or noise model beyond the motor torque, so F2 is not claimed",
                "the served model is loaded directly by the SDK MuJoCo bridge, which does not run the upstream MuJoCo "
                "class: the upstream load_assets overwrites model.opt.timestep with 0.005 s (mujoco.py:148), its "
                "control loop applies one action over control_decimation 4 physics steps (mujoco.yaml:16; "
                "legged_robot_base.py:235), and simulate_at_each_physics_step applies its own PD torques to a 23-action "
                "default pose (mujoco.py:189, :501-524). This package serves raw 29-actuator ctrl through mj_step and "
                "does not expose that loop, the PD controller, action delay, terrain setup, sensors, rewards or "
                "terminations. Because the scene and included model declare no <option timestep> "
                "(scene_29dof.xml:1-2; g1_29dof_old.xml:1-2), the direct load takes MuJoCo's library default 2 ms, "
                "while 5 ms is the upstream class's own step constant; a real simulator run must confirm the "
                "timestep the served bridge reports",
                "the served reset restores the model defaults with mj_resetData + mj_forward, not the upstream "
                "create_envs base init position/quaternion (mujoco.py:242-248) and not the randomized environment "
                "reset/domain randomization (legged_robot_base.py:852-895); cap.world.reset.v1's seed is recorded but "
                "does not change the reset",
                "the clone states nothing about snapshot/restore; the served snapshot is the SDK bridge's MuJoCo "
                "integration-state codec (mj_getState/mj_setState), not a model feature, and it does not certify "
                "callbacks, plugins, RNG or hardware fidelity",
                "no seed control: the upstream seeding(seed) helper (humanoidverse/utils/common.py:100-108) is not "
                "called by the MuJoCo entry point (the call is commented out at humanoidverse/hydra_server.py:160-165) "
                "and the reset/domain randomization use unseeded torch RNG (legged_robot_base.py:866, :889, :895)",
                "no wall-clock pacing: realtime_factor 0; the upstream physics loop does not sleep "
                "(legged_robot_base.py:234-240; mujoco.py:496-526), and the only viewer sync is mujoco.py:529-530. "
                "The sim2real BaseSimulator's rclpy rate.sleep (sim2real/sim_env/base_sim.py:201) is not this backend",
                "contact, friction, inertia and actuator parameters are the MJCF's (g1_29dof_old.xml:5-19, :386-420; "
                "scene_29dof.xml:21, :27) and were not compared with a physical Unitree G1: no physical device was "
                "measured and F3 is not claimed",
                "the upstream is a training/control stack around the model; this package serves the bare MJCF through "
                "the MuJoCo bridge and does not expose its observations, rewards, terminations or domain "
                "randomization",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real simulator",
            ],
        },
    }
