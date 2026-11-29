"""OpenMHS driver for gh.nonejou072/robopal: the DianaMed arm model of the framework (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF model and the MuJoCo bridge loads it with
``mujoco.MjModel.from_xml_path``, writes ``cap.world.step.v1``'s ``action.ctrl`` to ``data.ctrl`` (bounded per
actuator by the model's ``actuator_ctrlrange``), steps ``mj_step``, and serves ``cap.world.reset.v1`` with
``mj_resetData`` + ``mj_forward``.  The model is the DianaMed manipulator template of the clone
(robopal/assets/models/manipulators/DianaMed/DianaMed.xml): seven limited joints, seven motors and a timestep of
0.0005 s.  The environment class of the task card that builds its robot from this manipulator is
``robopal.envs.manipulation_tasks.demo_cube_drawer:DrawerCubeEnv`` (default robot ``DianaDrawerCube``, a
``DianaMed`` subclass, robopal/robots/diana_med.py), which is why it is ``native``.

``model_path`` points into the pinned clone (relative to this directory) instead of copying the model: the package
carries no duplicate of an upstream asset and its meshes, and with mujoco installed the bridge loads the upstream
file unchanged.  What this package does NOT serve is the environment on top of the model: the spliced gripper and
task objects of ``DrawerCubeEnv``, its observations, rewards, the goal and its episode limit.

The gate environment has no mujoco, so ``backends["fake"]`` is the package's stand-in module in fake.py (a callable,
which the gate treats as the upstream simulator: native calls are not recorded for it).  The stand-in reads the same
model file and offers the MuJoCo API the bridge calls, but it integrates a placeholder model: it is not MuJoCo and
its trajectories are not the model's.  The class-level ``fidelity`` is that stand-in's own F0 contract; the real
simulator's contract is ``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco`` library stepping the same file).
This package is model-authored and unreviewed; nothing here ran in MuJoCo.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "robopal/assets/models/manipulators/DianaMed/DianaMed.xml"
#: The model file of the pinned clone; the driver directory is four levels below the repository root.
MODEL_PATH = "../../../../robots/nonejou072/robopal/" + MODEL


class DianaMedWorld(MujocoDriver):
    device_id = "diana-med"
    model_path = MODEL_PATH
    native = "robopal.envs.manipulation_tasks.demo_cube_drawer:DrawerCubeEnv"
    backends = {"fake": fake_mujoco}
    vendor, model = "NoneJou072", "robopal DianaMed manipulator (MJCF)"
    display_name = "robopal DianaMed arm world"
    tags = ["mujoco", "simulation", "robot arm", "robopal", "reinforcement learning", "world"]
    facts = [
        Fact("robopal is a robot simulation framework on the MuJoCo physics engine", source="vendor_doc",
             ref="README.md:15"),
        Fact("The framework offers Gymnasium style single-arm and PettingZoo style bimanual environments",
             source="vendor_doc", ref="README.md:22"),
        Fact("The model integrates with a timestep of 0.0005 s, the implicitfast integrator and gravity "
             "-9.81 m/s^2", source="upstream_code", ref=f"{MODEL}:6"),
        Fact("The arm has seven limited joints: j1 -2.56..2.56 rad, j2 -1.57..1.57, j3 -2.56..2.56, j4 0.0..3.05, "
             "j5 -3.05..3.05, j6 -3.14..3.14 and j7 -3.14..3.14 (one line per joint)", source="upstream_code",
             ref=f"{MODEL}:24-53"),
        Fact("The seven motors a1..a7 command those joints and their ctrlrange is -80.0 to 80.0",
             source="upstream_code", ref=f"{MODEL}:70-76"),
        Fact("The arm geoms are visual only (contype 0, conaffinity 0) except the collision geom of the last link, "
             "so the template model has almost no contacts", source="upstream_code", ref=f"{MODEL}:21-56"),
        Fact("The DrawerCubeEnv manipulation environment builds its robot from the DianaDrawerCube class by "
             "default", source="upstream_code",
             ref="robopal/envs/manipulation_tasks/demo_cube_drawer.py:9-18"),
        Fact("DianaDrawerCube derives from DianaMed, the robot class whose manipulator is the DianaMed template",
             source="upstream_code", ref="robopal/robots/diana_med.py:129"),
        Fact("A robot class splices its manipulator, gripper and scene into one MJCF model with RobotGenerator and "
             "saves that model for the environment", source="upstream_code", ref="robopal/robots/base.py:53-70"),
        Fact("In a spliced scene the arm joints and actuators are prefixed (0_j1..0_j7, 0_a1..0_a7)", 
             source="upstream_code", ref="robopal/robots/diana_med.py:25-26"),
        Fact("The DrawerCubeEnv environment runs at a control frequency of 20 Hz with the CARTIK controller and "
             "limits an episode to 50 steps", source="upstream_code",
             ref="robopal/envs/manipulation_tasks/demo_cube_drawer.py:16-35"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the model state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake.py``
    #: is this package's stand-in for the ``mujoco`` module, not MuJoCo: it has no rigid-body dynamics, so the level
    #: is F0.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below and does not inherit this
    #: engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same update for the same reset and ctrl sequence: its mj_step "
                     "(fake.py:98-105) adds ctrl/INERTIA*dt to qvel and qvel*dt to qpos, draws no random number, "
                     "and mj_resetData (fake.py:86-91) zeroes time, qpos, qvel and ctrl with no seed.  That "
                     "repeatability is the placeholder's, not MuJoCo's mj_step",
        },
        # fake.py reads <option timestep="0.0005"> from the model (DianaMed.xml:6) and uses it as its step, so the
        # value is the model's, not invented; the dynamics that advance it are still the stand-in's.
        "timestep_ms": 0.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  Its mj_step "
            "(fake.py:98-105) integrates ctrl as a ctrl/INERTIA acceleration and advances qpos by qvel*dt; it "
            "models no inertia, gravity, contacts, friction, constraints, actuator dynamics or the real solver, "
            "so its trajectories are not valid simulation results",
            "the stand-in reads the model's timestep, joint count and motor ctrlranges from the MJCF "
            "(DianaMed.xml:6 and :70-76), but it does not enforce the model's joint ranges (DianaMed.xml:24-53); "
            "the runtime's only limit is the actuator ctrlrange the bridge derives",
            "no contacts, sensors, cameras or rendering: the arm geoms are visual only except the last link's "
            "collision geom (DianaMed.xml:21-56), and the stand-in has no contact solver at all",
            "no wall-clock pacing: realtime_factor 0; a tick advances simulated time by the model's 0.0005 s step only",
            "no physical DianaMed arm is modelled or validated: F3 is not claimed, and the fake was not compared "
            "with MuJoCo or with a physical device",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library (sim.lock.json resolves mujoco==3.17.0) and steps the same
    #: model with ``mujoco.mj_step``, the engine robopal itself uses.  Each value cites the source line that states
    #: it; where the pinned source states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # robopal imports mujoco (robopal/envs/base.py:7) and its step calls mujoco.mj_step on the model
            # (robopal/envs/base.py:109); the file is <mujoco model="DianaMed"> (DianaMed.xml:1).  The sim backend
            # is the SDK MujocoBridge: it loads the same file with MjModel.from_xml_path and steps it with
            # mujoco.mj_step(model, data) (MHS/sdk/src/mhs/bridge/mujoco.py:164 and :568).
            "engine": "mujoco:mujoco.mj_step (DianaMed MJCF)",
            # F1: the MJCF declares seven limited joints with inertials and damping (DianaMed.xml:23-54), seven
            # motors with ctrlrange (DianaMed.xml:70-76) and link7's collision geom (DianaMed.xml:56); the served
            # step is mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568).  Not F2: the model declares no sensor, noise
            # or actuator model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone's only seeding code is reset's np.random.seed(seed) (robopal/envs/base.py:124), used by
                # DrawerCubeEnv.reset_object's np.random.uniform block placement (demo_cube_drawer.py:120-121),
                # which this backend does not serve.  The served reset is the bridge's mj_resetData + mj_forward
                # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527) and draws nothing; the template model has no random
                # element.  The reset input's seed is accepted for the class contract but a MuJoCo reset does not
                # use it (MHS/sdk/src/mhs/driver/families.py:2100-2104).  The pinned source does not state MuJoCo's
                # trajectory determinism and no replay comparison of the sim backend was run, so no kind is
                # claimed (MHS-005 section 3.1; the SDK bridge declares "none" at
                # MHS/sdk/src/mhs/bridge/mujoco.py:444-445).
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream environment's reset seeds np.random with the reset seed "
                         "(robopal/envs/base.py:124) and DrawerCubeEnv.reset_object draws the green block x/y from "
                         "np.random.uniform (demo_cube_drawer.py:120-121).  This backend serves only the template "
                         "model: cap.world.reset.v1 restores the model defaults with mj_resetData + mj_forward "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-527) and takes no seed that changes a trajectory, "
                         "and the model has no random element.  The served reset and step draw no random number, "
                         "but the pinned source does not state MuJoCo's trajectory determinism and no replay "
                         "comparison of the sim backend was run, so no determinism kind is claimed",
            },
            # <option timestep="0.0005"> (DianaMed.xml:6), read by the bridge from model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181).  The upstream environment's control step is 20 Hz
            # (demo_cube_drawer.py:16) with _n_substeps = int(control_timestep/model_timestep)
            # (robopal/envs/robot.py:55), i.e. 100 physics steps or 50 ms per control step; the bridge steps one
            # physics step per tick (see gaps).
            "timestep_ms": 0.5,
            # No sleep or wall-clock pacing in the served step loop (MHS/sdk/src/mhs/bridge/mujoco.py:546-570);
            # the upstream step also has no sleep (robopal/envs/base.py:101-112), and the environment's dt is
            # _n_substeps * model timestep (robopal/envs/robot.py:135), not a wall-clock rate.
            "realtime_factor": 0,
            # Simulated time advances only when mj_step is called (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the
            # bridge has no free-running loop.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward and clears the tick counter
            # (MHS/sdk/src/mhs/bridge/mujoco.py:526-528), the model defaults; the upstream reset does the same
            # before its object and init-pose reset (robopal/envs/base.py:126 and :132).
            "reset": "full",
            # The bridge snapshots and restores the MuJoCo integration state with mj_stateSize/mj_getState/
            # mj_setState (MHS/sdk/src/mhs/bridge/mujoco.py:500-505 and :785-812); the upstream class implements
            # the same state codec (robopal/envs/base.py:373-392), and sim.lock.json resolves mujoco==3.17.0.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the served model is the seven-joint DianaMed arm with the model's "
                "inertials, damping, joint ranges and direct motor torques (DianaMed.xml:23-54 and :70-76).  It "
                "declares no sensor, noise or actuator dynamics beyond the direct torque, so F2 is not claimed",
                "the served model is the DianaMed manipulator template only: the gripper, task objects (drawer, "
                "green block), the spliced scene, the reward, the goal and the 50-step episode limit of "
                "DrawerCubeEnv are not served (robopal/envs/manipulation_tasks/demo_cube_drawer.py:9-35; "
                "robopal/robots/diana_med.py:129; robopal/robots/base.py:53-70)",
                "contact fidelity is limited by the model: all arm geoms are visual only (contype 0, conaffinity 0) "
                "except link7's collision geom (DianaMed.xml:21-56), and the template has no floor, gripper or task "
                "object, so there is almost nothing to contact",
                "the upstream control step applies one action over 100 physics substeps: DrawerCubeEnv runs at "
                "control_freq 20 Hz (demo_cube_drawer.py:16), RobotEnv sets _n_substeps = "
                "int(control_timestep/model_timestep) = 100 at the model's 0.0005 s (robopal/envs/robot.py:55), and "
                "MujocoEnv.step passes that count to mj_step (robopal/envs/base.py:109); a served tick is one "
                "mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:564-569) and the bridge does not apply that frame skip "
                "or the environment's controller chain: ManipulateEnv.step turns the 4-value action into an "
                "end-effector target and a gripper command "
                "(robopal/envs/manipulation_tasks/robot_manipulate.py:73-90), and the CARTIK controller "
                "(demo_cube_drawer.py:18) maps the target to joint torques "
                "(robopal/controllers/task_ik_controller.py:39-68)",
                "the upstream environment's reset seeds np.random (robopal/envs/base.py:124) and its reset_object "
                "draws the green block x/y (demo_cube_drawer.py:120-121), and it also sets the robot init joint "
                "positions (robopal/envs/base.py:128 and :170-174).  The served reset restores the model defaults "
                "with mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527; the upstream reset does "
                "the same at robopal/envs/base.py:126 and :132), draws nothing and takes no seed that changes a "
                "trajectory, so the environment's seeded reset is not served",
                "no wall-clock pacing (the clone states no realtime factor): realtime_factor 0, the served step "
                "loop has no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), and the upstream step has no sleep "
                "(robopal/envs/base.py:101-112)",
                "no rendering, sensors or cameras are served: the bridge exposes only the model state (time_ms, "
                "qpos, qvel, ctrl, tick, timestep_ms and seed; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:490-497), not the renderer of robopal/envs/base.py:144-155",
                "determinism is not established: the pinned source does not state MuJoCo's trajectory determinism "
                "(robopal/envs/base.py:101-132 searched; the SDK bridge declares determinism none at "
                "MHS/sdk/src/mhs/bridge/mujoco.py:444-445) and the package ran no replay comparison of the sim "
                "backend; the served reset and step draw no random number "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:526-527 and :564-570) and the template model has no random "
                "element, but bit-identical hashes through mj_step are not demonstrated",
                "no physical DianaMed arm is modelled or compared: F3 is not claimed, and the model's parameters "
                "were not validated against hardware",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
