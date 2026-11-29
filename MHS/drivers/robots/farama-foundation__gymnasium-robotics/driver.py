"""OpenMHS driver for gh.farama-foundation/gymnasium-robotics: the FetchSlide-v4 environment (Gymnasium family).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where ``action`` is ``{values: [dx, dy, dz,
gripper]}`` bounded element by element by ``Box(-1.0, 1.0, (4,), float32)``; ``cap.world.reset.v1`` takes ``{seed,
options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no
e-stop path to a machine and no operator-required limit.

The gate in this workspace cannot import the upstream package (it needs Python 3.11 or newer, MuJoCo, numpy and the
MuJoCo model assets; pyproject.toml:11, :26-35 and :55-63), so the ``fake`` backend is this package's own pure Python
FetchSlide stand-in (fake.py).  A backend name that ``backends`` does not list (``sim``) is served by
``gymnasium.make(env_id)`` (GymnasiumDriver.open_native) after importing ``env_module``; importing
``gymnasium_robotics`` runs its module-level ``register_robotics_envs()`` call
(gymnasium_robotics/__init__.py:1264), which registers FetchSlide-v4 at :33-38.  That path needs the upstream
package and was not run here.

The class-level ``fidelity`` is this package's FAKE backend's contract (spec 05-fidelity FID-002): fake.py is a pure
Python kinematic stand-in, so its level is F0.  ``fidelity_by_backend["sim"]`` is the real simulator's own contract:
``gymnasium.make`` builds FetchSlide-v4, whose MuJoCo model (gymnasium_robotics/envs/assets/fetch/slide.xml:4, physics
timestep 0.002 s) is stepped with ``mujoco.mj_step(nstep=20)`` (gymnasium_robotics/envs/robot_env.py:341), so F1.
Every constant and rule cites a line of the clone at the pinned commit (b8da02a89191daf8f004e7f7510ff655f7a90100).
This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

SLIDE = "gymnasium_robotics/envs/fetch/slide.py"
FETCH = "gymnasium_robotics/envs/fetch/fetch_env.py"
ROBOT = "gymnasium_robotics/envs/robot_env.py"
REGISTRY = "gymnasium_robotics/__init__.py"
MODEL = "gymnasium_robotics/envs/assets/fetch/slide.xml"


class FetchSlide(GymnasiumDriver):
    device_id = "fetch-slide"
    env_id = "FetchSlide-v4"
    #: Importing gymnasium_robotics runs register_robotics_envs() at gymnasium_robotics/__init__.py:1264, which
    #: registers FetchSlide-v4 (gymnasium_robotics/__init__.py:33-38) before the bridge calls gymnasium.make.
    env_module = "gymnasium_robotics"
    native = "gymnasium_robotics.envs.fetch.slide:MujocoFetchSlideEnv"
    backends = {"fake": ".fake:FakeFetchSlideEnv"}
    action_space_ref = f"{ROBOT}:87"
    display_name = "Gymnasium-Robotics FetchSlide-v4 (Fetch mobile manipulator)"
    vendor, model = "Farama Foundation", "FetchSlide-v4"
    tags = ["fetch", "fetch-slide", "mujoco", "robotics", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing gymnasium_robotics runs register_robotics_envs() at module scope, which registers "
             "FetchSlide-v4 with gymnasium.register",
             source="upstream_code", ref=f"{REGISTRY}:1264"),
        Fact("FetchSlide-v4 is registered with entry point "
             "gymnasium_robotics.envs.fetch.slide:MujocoFetchSlideEnv and max_episode_steps=50",
             source="upstream_code", ref=f"{REGISTRY}:33-38"),
        Fact("The action space is Box(-1.0, 1.0, (4,), float32): the Cartesian displacement dx, dy, dz of the end "
             "effector and a gripper command", source="upstream_code", ref=f"{SLIDE}:53"),
        Fact("The action vector has four entries, created with n_actions=4",
             source="upstream_code", ref=f"{FETCH}:69"),
        Fact("The position control is scaled by 0.05 before it is applied to the simulation",
             source="upstream_code", ref=f"{FETCH}:92"),
        Fact("A control step applies the same action for 20 simulator substeps of 0.002 s, a control frequency of "
             "25 Hz (a 40 ms control step)", source="upstream_code", ref=f"{SLIDE}:49"),
        Fact("On reset the gripper starts at global (x,y,z) = [1, 0.75, 0.41] m and the robot base is fixed at "
             "[0.405, 0.48, 0]", source="upstream_code", ref=f"{SLIDE}:132"),
        Fact("The puck has a fixed height z = 0.42 m; its initial x,y offset from the gripper is drawn uniformly "
             "from [-0.1, 0.1] m until the 2D Euclidean distance is greater than 0.1 m",
             source="upstream_code", ref=f"{SLIDE}:134"),
        Fact("The target is drawn by adding an offset uniformly in [-0.3, 0.3] m to the initial gripper x,y and "
             "its height is 0.42 m", source="upstream_code", ref=f"{SLIDE}:137"),
        Fact("The constructor sets target_offset [0.4, 0, 0], target_range 0.3, obj_range 0.1 and "
             "distance_threshold 0.05", source="upstream_code", ref=f"{SLIDE}:181-184"),
        Fact("The sparse reward is -1 until the puck is within 0.05 m of the target and 0 then; the dense reward "
             "is the negative Euclidean distance", source="upstream_code", ref=f"{SLIDE}:115-117"),
        Fact("The episode is truncated at max_episode_steps (50 by default) and never terminated: the task is "
             "continuing", source="upstream_code", ref=f"{SLIDE}:142-143"),
        Fact("The observation array is 25 values of the gripper and puck state",
             source="upstream_code", ref=f"{SLIDE}:67"),
        Fact("The desired goal and the achieved goal are each a 3-dimensional array (3,) of the puck position",
             source="upstream_code", ref=f"{SLIDE}:97-105"),
        Fact("The gripper is locked in a closed configuration because the puck does not need to be grasped",
             source="upstream_code", ref=f"{SLIDE}:47"),
        Fact("The observation space is a Dict of desired_goal, achieved_goal and observation Boxes whose shapes "
             "are copied from the reset observation", source="upstream_code", ref=f"{ROBOT}:88-98"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity FID-002/FID-005).  fake.py is the pure Python kinematic
    #: stand-in: it applies the documented position scale (fetch_env.py:92) and a placeholder puck push, and it
    #: never calls mujoco.mj_step (robot_env.py:341), so its level is F0 (kinematic/analytic, no dynamics).
    #: The real simulator's contract is ``fidelity_by_backend["sim"]`` and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeFetchSlideEnv (pure Python kinematic stand-in, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 seeds the fake's Python random.Random and fixes the initial "
                     "puck and target, so the fake repeats a trajectory for the same seed and actions; upstream "
                     "seeds numpy's generator through gymnasium Env.reset (robot_env.py:177) and draws the object "
                     "and target from it (fetch_env.py:389-391 and :155-159), so one seed gives different "
                     "trajectories on the fake and the simulator",
        },
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake has no MuJoCo contact solver, friction, actuator, sensor or noise model; "
            "the puck push is a placeholder rule, so contacts and sliding are not modelled",
            "the fake's step is one 40 ms control period copied from slide.py:49 (20 x 0.002 s); it does not run "
            "MuJoCo substeps or use the model's timestep (slide.xml:4)",
            "the fake draws the initial puck and the target with Python's random.Random while upstream uses "
            "numpy's generator: one seed does not repeat the same trajectory on the two implementations",
            "observations are Python lists of floats; the upstream environment returns numpy arrays (float64)",
            "rendering, PassiveEnvChecker and the TimeLimit wrapper that gymnasium.make adds are not reproduced; "
            "the fake truncates at max_episode_steps=50 itself",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The sim backend's own contract.  Each value cites the upstream line that states it at the pinned commit.
    #: engine: MuJoCo loads the FetchSlide model with mujoco.MjModel.from_xml_path (robot_env.py:293), allocates
    #: mjData (:294) and advances it with mujoco.mj_step(nstep=self.n_substeps) (robot_env.py:341); the model is
    #: fetch/slide.xml (slide.py:8-9).
    #: fidelity_level F1: the scene is rigid-body dynamics with contacts; the table and puck geoms carry contact
    #: friction (slide.xml:19 and :24, slide.py:45).  No actuator, sensor or noise model beyond MuJoCo's defaults is
    #: served, so F2 is not claimed (spec 05-fidelity section 2.3).
    #: determinism seeded: reset(seed) calls Gymnasium Env.reset (robot_env.py:177) and the object start
    #: (fetch_env.py:389-391) and the target (fetch_env.py:155-159) are drawn from self.np_random;
    #: cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter.
    #: timestep_ms 2.0 is the model's physics timestep <option timestep="0.002"> (slide.xml:4).  The control period
    #: is 40 ms: n_substeps=20 (slide.py:178) is applied as mj_step(nstep=20) (robot_env.py:341), and dt is
    #: model.opt.timestep * n_substeps (robot_env.py:338); slide.py:49 states 25 Hz and dt=0.002 s.
    #: realtime_factor 0: step does not sleep; render_fps 25 (robot_env.py:39) is metadata, not pacing.  clock
    #: lockstep: simulated time advances only inside step (robot_env.py:341).
    #: reset full: reset calls mj_resetData and restores the initial qpos/qvel (robot_env.py:305-315) and then
    #: resamples the object and the goal (fetch_env.py:375-402, robot_env.py:181).
    #: snapshot_restore false: the served lifecycle is step (robot_env.py:114), reset (:154) and close (:327);
    #: there is no get_state or set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset (robot_env.py:177), which seeds np_random, and the "
                         "object start (fetch_env.py:389-391) and the target (fetch_env.py:155-159) are drawn from "
                         "that generator; cap.world.seed.v1 stores the seed for the next reset.  MuJoCo repeats a "
                         "trajectory for the same build, seed and actions; the fake backend is a separate F0 "
                         "stand-in drawing from Python's random.Random, so one seed does not replay both.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics: the server steps the MuJoCo model with mujoco.mj_step(nstep=20) "
                "(robot_env.py:341) at the model's 0.002 s physics timestep (slide.xml:4) for a 40 ms control "
                "period (20 x 0.002 s, slide.py:49 and :178); contacts and friction are MuJoCo's (slide.xml:19 "
                "and :24)",
                "no actuator, sensor or noise model beyond the model's defaults is claimed, so F2 is not claimed; "
                "the gripper is blocked closed (block_gripper=True, slide.py:177), so grasping is not modelled",
                "the physics, contact, friction and actuator parameters are those of "
                "gymnasium_robotics/envs/assets/fetch/slide.xml; no physical Fetch manipulator was compared and "
                "no F3 validation is claimed",
                "no wall-clock pacing: realtime_factor 0; a step advances simulated time only (robot_env.py:341), "
                "and the source states no wall-clock duration for one step",
                "snapshot and restore are not offered: the environment defines reset (robot_env.py:154), step "
                "(:114) and close (:327), not get_state or set_state",
            ],
        },
    }
