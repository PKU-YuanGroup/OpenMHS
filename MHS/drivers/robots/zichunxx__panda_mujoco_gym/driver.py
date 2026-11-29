"""OpenMHS driver for gh.zichunxx/panda_mujoco_gym: the Franka Panda pick-and-place MuJoCo scene as a simulated world.

A MujocoDriver (configuration only) over the scene the pick-and-place environment loads,
``panda_mujoco_gym/assets/pick_and_place.xml`` (panda_mujoco_gym/envs/pick_and_place.py:4), which includes the Panda
robot model ``panda_mocap.xml`` (panda_mujoco_gym/assets/pick_and_place.xml:8).  The driver loads the scene from the
read-only clone in place, as the environment does (panda_mujoco_gym/envs/panda_env.py:89): its
``<compiler meshdir="./meshes/">`` (panda_mujoco_gym/assets/pick_and_place.xml:2) then resolves to the
``assets/meshes/`` files the robot include declares (panda_mujoco_gym/assets/panda_mocap.xml:43-112).  The package
also carries copies (``model.xml`` and ``panda_mocap.xml``) for reference, but they have no ``meshes/`` directory
beside them, so the driver does not load them.

The bridge serves ``cap.world.step.v1`` and ``cap.world.reset.v1`` on the model.  A step takes ``ticks`` and
``action.ctrl``, one value per actuator, bounded per actuator by the model's ``actuator_ctrlrange`` -- the control range
the environment itself reads (panda_mujoco_gym/envs/panda_env.py:83-84).  The model has 9 actuators, 16 generalized
coordinates and 15 degrees of freedom (panda_mujoco_gym/envs/panda_env.py:75-81).

The card's acceptance backend is the fake, which does not need the MuJoCo engine: ``backends["fake"]`` is a stand-in
``mujoco`` module (``fake.py``).  It reads the integration step, the dimension counts and the actuator ctrlranges of
the same upstream scene and advances a minimal state.  It does not reproduce the engine's dynamics, so the class-level
``fidelity`` below is the fake's own F0 contract and its ``gaps`` state every difference.  ``--backend sim`` names no
``backends`` entry, so the bridge imports the real ``mujoco`` the upstream requirements pin (requirements.txt:1) and
loads the scene with it; ``fidelity_by_backend["sim"]`` below is that real simulator's complete contract (F1).

Every Fact cites a line of the clone at the pinned commit (e9881d993234875ee1d55d717176bf7999bdb583).  This package is
model-authored and unreviewed: the acceptance gate here checks the fake backend only, and nothing here ran the MuJoCo
engine.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
#: The scene is loaded there so its relative ``meshdir`` and include resolve as they do for the environment.
MODEL = "panda_mujoco_gym/assets/pick_and_place.xml"
MODEL_PATH = "../../../../robots/zichunxx/panda_mujoco_gym/" + MODEL


class FrankaPanda(MujocoDriver):
    device_id = "franka-panda"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "Franka Panda pick-and-place scene (panda_mujoco_gym)"
    vendor, model = "zichunxx", "Franka Panda pick-and-place MuJoCo scene (pick_and_place.xml)"
    tags = ["mujoco", "franka", "panda", "manipulation", "pick-and-place", "simulation"]
    facts = [
        Fact("The repository provides three manipulation tasks - push, slide and pick-and-place - for the Franka "
             "Emika Panda arm, implemented on the MuJoCo physics engine", source="vendor_doc", ref="README.md:3"),
        Fact("The pick-and-place environment loads its scene from assets/pick_and_place.xml", source="upstream_code",
             ref="panda_mujoco_gym/envs/pick_and_place.py:4"),
        Fact("The scene includes the robot model panda_mocap.xml from the same directory", source="upstream_code", ref="panda_mujoco_gym/assets/pick_and_place.xml:8"),
        Fact("The environment builds the MuJoCo model with MjModel.from_xml_path, from the scene path in the assets "
             "directory beside the meshes", source="upstream_code", ref="panda_mujoco_gym/envs/panda_env.py:89"),
        Fact("The robot model's asset block declares the collision and visual mesh files (link0.stl, link0_0.obj and "
             "so on) that the scene's ./meshes/ mesh directory resolves to", source="upstream_code",
             ref="panda_mujoco_gym/assets/panda_mocap.xml:43-112"),
        Fact("The scene sets the integrator to Euler, noslip_iterations to 3, the timestep to 0.002 s and the cone "
             "to pyramidal", source="upstream_code", ref="panda_mujoco_gym/assets/pick_and_place.xml:4"),
        Fact("The scene compiles with the radian angle unit, the ./meshes/ mesh directory and automatic limits",
             source="upstream_code", ref="panda_mujoco_gym/assets/pick_and_place.xml:2"),
        Fact("The scene adds a free object body at (0.4, 0, 0.2) whose box geom has mass 0.1 and size 0.02 m, and a "
             "target site at the same position", source="upstream_code", ref="panda_mujoco_gym/assets/pick_and_place.xml:30-38"),
        Fact("The robot model declares the seven arm joints joint1 to joint7", source="upstream_code",
             ref="panda_mujoco_gym/assets/panda_mocap.xml:142-204"),
        Fact("The default class panda gives every arm joint armature 0.1, damping 1, axis 0 0 1 and the range -2.8973 "
             "to 2.8973 rad, and its actuators the ctrlrange -2.8973 to 2.8973 and forcerange -87 to 87",
             source="upstream_code", ref="panda_mujoco_gym/assets/panda_mocap.xml:5-8"),
        Fact("The default class finger gives the gripper finger joints a slide joint on axis 0 1 0 with the range 0 to "
             "0.04 m", source="upstream_code", ref="panda_mujoco_gym/assets/panda_mocap.xml:7-9"),
        Fact("The two actuator sections declare seven general actuators for the arm joints and two for the gripper "
             "fingers, and the finger actuators have the ctrlrange 0 to 0.04", source="upstream_code",
             ref="panda_mujoco_gym/assets/panda_mocap.xml:269-283"),
        Fact("The robot model welds the mocap body panda_mocap to the end-effector body ee_center_body, so the end "
             "effector is driven by a mocap pose and not by joint position commands", source="upstream_code",
             ref="panda_mujoco_gym/assets/panda_mocap.xml:266"),
        Fact("The environment states that the model has 9 actuators (7 arm and 2 gripper joints), 16 generalized "
             "coordinates (9 arm and gripper plus the 7 of the object's free joint) and 15 degrees of freedom",
             source="upstream_code", ref="panda_mujoco_gym/envs/panda_env.py:75-81"),
        Fact("The environment takes its control range from the model's actuator_ctrlrange", source="upstream_code",
             ref="panda_mujoco_gym/envs/panda_env.py:83-84"),
        Fact("The environment action is three Cartesian displacements plus a gripper command unless the gripper is "
             "blocked", source="upstream_code", ref="panda_mujoco_gym/envs/panda_env.py:152-173"),
        Fact("The pick-and-place environment sets n_substeps to 25, uses the distance threshold 0.05 and "
             "samples the object and the goal in a 0.3 m range with a 0.2 m height range", source="upstream_code",
             ref="panda_mujoco_gym/envs/pick_and_place.py:13-23"),
        Fact("The package registers the three tasks, each with a sparse and a dense reward, with 50 steps per "
             "episode", source="upstream_code", ref="panda_mujoco_gym/__init__.py:6-16"),
        Fact("A step clips the action to the action-space bounds before applying it and advancing physics",
             source="upstream_code", ref="panda_mujoco_gym/envs/panda_env.py:121-128"),
        Fact("The physics-step helper runs ten calls to mj_step with nstep=n_substeps",
             source="upstream_code", ref="panda_mujoco_gym/envs/panda_env.py:256-258"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a stand-in ``mujoco`` module, not MuJoCo: it reads the scene's step, coordinate
    #: counts and actuator ctrlranges, advances time, and lets each qpos follow its qvel (which stays zero); it
    #: computes no dynamics.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below and
    #: does not inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not the upstream engine: the real step is MuJoCo, mujoco.mj_step (panda_mujoco_gym/envs/panda_env.py:258).
        "engine": "analytic:fake_mujoco (stand-in mujoco module; time advances, qpos follows qvel, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number; the bridge's reset zeroes time, qpos, qvel and ctrl.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random number: cap.world.reset.v1 zeroes time, qpos, qvel and ctrl, and "
                     "the same reset and command sequence repeats the same placeholder advance (fake.py mj_step). "
                     "The bridge records a seed, but the fake uses none; the repeatability is fake.py's placeholder, "
                     "not a MuJoCo result",
        },
        # The scene states <option ... timestep="0.002"> (panda_mujoco_gym/assets/pick_and_place.xml:4); fake.py
        # reads it as the duration of its placeholder advance, so the number is upstream and the integration is not.
        "timestep_ms": 2.0,
        # The stand-in never sleeps, and the bridge advances it only inside cap.world.step.v1 (lockstep).
        "realtime_factor": 0,
        "clock": "lockstep",
        # The stand-in has no mj_getState/mj_setState, so the bridge snapshots the basic time/qpos/qvel/ctrl profile.
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in mujoco module, not the MuJoCo engine; it parses the "
            "integration step, the joint counts and the actuator ctrlranges of the upstream scene and advances time "
            "(every qpos follows its qvel, which stays zero); it computes no equations of motion, contacts, mocap "
            "welds or actuator dynamics, so a ctrl vector changes nothing but data.ctrl",
            "the package carries copies of the two XML files only (model.xml and panda_mocap.xml); the scene's 33 MB "
            "of meshes are not copied into the package, so the driver loads the upstream scene in place and needs "
            "the clone's panda_mujoco_gym/assets/meshes/ beside it",
            "the clone's environments are MuJoCoRobotEnv subclasses of a reinforcement-learning library with "
            "observations, rewards, a mocap-driven end effector and goal sampling (panda_mujoco_gym/envs/panda_env.py); "
            "this package serves the raw model, not those environments, and that library is not carried",
            "the model drives the end effector through the mocap weld; a ctrl vector moves the arm joints, which "
            "the environment's own action mode does not use",
            "snapshot and restore use the bridge's copied time/qpos/qvel/ctrl fallback, not mjSTATE_INTEGRATION",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's timestep only",
            "the model was never validated against a physical Franka arm, and the fake was not compared with the "
            "real simulator",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  ``backends`` does not name ``sim``, so ``MujocoDriver.open_native``
    #: leaves ``native`` None and ``MujocoBridge`` imports the real ``mujoco`` and steps the pinned scene with
    #: ``mujoco.mj_step``.  Every value below cites the upstream line that states it at the pinned commit; where the
    #: clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # panda_env.py:1 imports mujoco, :89 builds MjModel.from_xml_path and :258 steps with mj_step;
            # requirements.txt:1 pins mujoco==2.3.3.
            "engine": "mujoco",
            # F1: the scene has a floor plane (pick_and_place.xml:28), a free box object with friction 1 and
            # condim 6 (pick_and_place.xml:34-37) and the robot's collision meshes (panda_mocap.xml:15-16),
            # integrated by mujoco.mj_step (panda_env.py:258).  Not F2: the model declares no sensor or noise model,
            # and the bridge publishes only the physical state time, qpos, qvel and ctrl (plus counters and
            # checkpoint metadata).
            "fidelity_level": "F1",
            "determinism": {
                # The clone has no seed call: its environment only draws the goal and object offsets from
                # self.np_random (panda_env.py:289, :292 and :299), which Gymnasium seeds in the inherited
                # reset(seed) outside the clone.  The served backend is the bare MJCF, and its reset is
                # mj_resetData + mj_forward, so no seed selects or replays a trajectory.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone contains no seed call and states no determinism guarantee: its environment "
                         "draws the goal and object offsets from self.np_random (panda_mujoco_gym/envs/panda_env.py:289, "
                         ":292 and :299), which Gymnasium seeds in the inherited reset(seed), but the served backend "
                         "steps the bare MJCF and cap.world.reset.v1 restores the model defaults with mj_resetData + "
                         "mj_forward without using the seed, so no seed selects or replays a trajectory",
            },
            # pick_and_place.xml:4 states timestep="0.002" and the bridge reads model.opt.timestep.  The upstream
            # environment instead advances ten mj_step calls of nstep=25 per env step (panda_env.py:256-258,
            # pick_and_place.py:15), a 0.5 s control period; the served step is one 2 ms physics step per tick.
            "timestep_ms": 2.0,
            # The clone states no real-time factor, and the served bridge does not sleep; README.md:49's
            # time.sleep(0.2) is caller code in the example loop, not the environment or the bridge.
            "realtime_factor": 0,
            # Simulated time advances only inside mj_step (panda_env.py:258); the model declares no clock.
            "clock": "lockstep",
            # The served reset is mj_resetData + mj_forward: the full model defaults.  The upstream environment's
            # _reset_sim sets time/qvel and re-samples the object (panda_env.py:242-254), which this reset does not.
            "reset": "full",
            # The pinned mujoco==2.3.3 (requirements.txt:1) has no mj_getState/mj_setState/mj_stateSize, so the
            # bridge uses its basic checkpoint profile (time/qpos/qvel/ctrl and actuator activation), not
            # mjSTATE_INTEGRATION.  The model file states no snapshot or restore API.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: MuJoCo integrates the scene's floor plane "
                "(panda_mujoco_gym/assets/pick_and_place.xml:28), the free box object with friction 1 and condim 6 "
                "(panda_mujoco_gym/assets/pick_and_place.xml:34-37), the robot's collision meshes "
                "(panda_mujoco_gym/assets/panda_mocap.xml:15-16 and :138-253) and its nine general actuators with "
                "their gain and bias parameters (panda_mujoco_gym/assets/panda_mocap.xml:269-283) with mujoco.mj_step "
                "(panda_mujoco_gym/envs/panda_env.py:258).  No sensor or noise model is declared and the bridge "
                "publishes only the physical state time, qpos, qvel and ctrl (plus counters and checkpoint "
                "metadata), so F2 is not claimed",
                "the served backend is the SDK MuJoCo bridge on the raw pick_and_place scene, not the upstream "
                "Gymnasium environments: their four-dimensional Cartesian-plus-gripper action is mapped through the "
                "mocap weld (panda_mujoco_gym/envs/panda_env.py:152-173), their observations, rewards and goal "
                "sampling are computed in Python (panda_mujoco_gym/envs/panda_env.py:145-150, :175-229 and :287-302), "
                "and their neutral joint pose (panda_mujoco_gym/envs/panda_env.py:47 and :105-119) and object "
                "placement (panda_mujoco_gym/envs/panda_env.py:251 and :297-302) are not performed.  A "
                "cap.world.step.v1 action.ctrl drives the nine model actuators directly",
                "the upstream environment advances 250 physics steps per env step: _mujoco_step calls "
                "mj_step(..., nstep=self.n_substeps) ten times (panda_mujoco_gym/envs/panda_env.py:256-258) with "
                "n_substeps=25 (panda_mujoco_gym/envs/pick_and_place.py:15), a 0.5 s control period at the 2 ms "
                "timestep; the served step advances exactly one 2 ms mj_step per tick.  timestep_ms names the physics "
                "timestep (FID-015), not that control period",
                "the clone contains no seed call and states no determinism guarantee: its environment draws the goal "
                "and object offsets from self.np_random (panda_mujoco_gym/envs/panda_env.py:289, :292 and :299), "
                "which Gymnasium seeds in the inherited reset(seed), but the served bare-model reset is "
                "mj_resetData + mj_forward and ignores the seed, so no seed selects or replays a trajectory",
                "reset is full for the model defaults (mj_resetData + mj_forward): the upstream environment's reset "
                "sets time and qvel and samples the object (panda_mujoco_gym/envs/panda_env.py:242-254), and the "
                "scene declares no keyframe, so this reset is not the environment's start state",
                "no wall-clock pacing: realtime_factor 0; the served bridge calls mj_step only for the requested "
                "ticks and does not sleep.  README.md:49's time.sleep(0.2) is in the caller example, not in the "
                "environment, and the clone states no real-time factor.  The model declares no clock either; clock "
                "lockstep is the served bridge's behaviour (time advances only inside mj_step, panda_env.py:258)",
                "snapshot and restore are the SDK bridge's basic checkpoint profile (time/qpos/qvel/ctrl and actuator "
                "activation), not mjSTATE_INTEGRATION: the pinned mujoco==2.3.3 (requirements.txt:1) has no "
                "mj_getState/mj_setState/mj_stateSize.  The model file states no snapshot or restore API, and the "
                "clone's environment code adds none",
                "no rendering or camera stream: the scene's watching camera "
                "(panda_mujoco_gym/assets/pick_and_place.xml:26) and its visual meshes are not served, and the bridge "
                "exposes only the physical state time, qpos, qvel and ctrl (plus counters and checkpoint metadata)",
                "the clone's other two scenes (push.xml and slide.xml) and the registered Gymnasium tasks are not "
                "served; the package loads only assets/pick_and_place.xml from the clone "
                "(panda_mujoco_gym/envs/pick_and_place.py:4, panda_mujoco_gym/envs/panda_env.py:89)",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(panda_mujoco_gym/assets/panda_mocap.xml:5-9, :15-31, :126-243 and :269-283; "
                "panda_mujoco_gym/assets/pick_and_place.xml:34-37) and were not compared with a physical Franka arm; "
                "no physical device was measured, so F3 is not claimed",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
