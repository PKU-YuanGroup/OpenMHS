"""OpenMHS driver for gh.ac-93/tactile_gym: the edge_follow-v0 PyBullet environment.

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives
``cap.world.step.v1`` (``{ticks, action}`` with ``action.values`` bounded by the environment's action space),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment's spaces
and methods.  The class is a legacy ``gym`` environment (``base_tactile_env.py:12``): ``reset`` takes no
seed/options and returns the observation, and ``step`` returns the four-tuple
``(observation, reward, done, info)`` (``base_tactile_env.py:166-185``); the bridge handles both the legacy
``seed``/``reset`` fallback and the four-tuple.  The card's helper expresses the interface; this is not a deviation.

The device is simulated (``mode = "simulated"``, R0: every effect of a step is confined to simulated state, which
MHS/spec/04-safety.md section 2.1 classifies as isolated simulation stepping).  There is no hardware backend, no serial port and no
robot API in the clone path used here, so the package fake in ``fake.py`` is the only declared backend.  The fake is
a pure Python kinematic stand-in because the acceptance gate does not install the upstream stack; the package never
imports the clone.  A backend name outside ``backends`` (``sim``) is served by ``gym.make(env_id)``
(``GymnasiumDriver.open_native``).  ``sim.lock.json`` records the orchestrator's 2026-11-28 run of that real upstream
backend; the package's own acceptance gate still checks the fake only.  ``env_module = "tactile_gym.rl_envs"`` makes
the bridge import that module before the lookup, and its module body runs the legacy-gym ``register`` call at
``tactile_gym/rl_envs/__init__.py:1-6``; the bridge then makes the id in the registry that holds it, which is legacy
``gym`` here.  The environment uses the legacy gym API (``tactile_gym/rl_envs/base_tactile_env.py:2,61-64,166-185``).
The dependency constraints pin ``gym==0.23.1``, a legacy-API release whose sdist builds under the gate's setuptools
(the 0.21.0 sdist's invalid ``extras_require`` is refused), and ``stable-baselines3==1.2.0``
(``requirements.txt:7`` allows any ``>=1.0``; its metadata requires ``gym>=0.17`` with no upper bound, so the gym pin
applies, while 1.8.0 pins ``gym==0.21.0`` exactly).  That path needs the upstream package and its simulator
dependencies; ``sim.lock.json`` records the orchestrator's run of it.

``env_kwargs`` supplies the deployment configuration: the class's own ``env_modes_default`` (``edge_follow_env.py:13-20``)
plus the ``tactile_sensor_name`` key the class reads at ``edge_follow_env.py:59`` but its default dict does not contain
(the demo sets it at ``examples/demo_edge_env.py:23``).  This is configuration, not a Fact or a Limit.

Every Fact cites a line of the clone at commit 28417ebaf52ac325200c4fbd351cd13c6a466f7d.  This package is
model-authored and unreviewed: the package's acceptance gate checks the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py"
BASE = "tactile_gym/rl_envs/base_tactile_env.py"
INIT = "tactile_gym/rl_envs/__init__.py"
ROBOT = "tactile_gym/robots/arms/robot.py"


class TactileEdgeFollow(GymnasiumDriver):
    device_id = "tactile_edge_follow"
    env_id = "edge_follow-v0"
    env_module = "tactile_gym.rl_envs"    # importing it runs register(...) at tactile_gym/rl_envs/__init__.py:3-6
    native = "tactile_gym.rl_envs.exploration.edge_follow.edge_follow_env:EdgeFollowEnv"
    backends = {"fake": ".fake:FakeEdgeFollowEnv"}
    action_space_ref = f"{ENV}:140"
    risk = "R0"   # isolated simulation stepping (MHS/spec/04-safety.md section 2.1)
    display_name = "tactile_gym edge_follow-v0 (PyBullet simulation)"
    vendor, model = "ac-93", "tactile_gym edge_follow-v0"
    tags = ["tactile", "edge-follow", "pybullet", "robot-arm", "exploration", "reinforcement-learning",
            "simulation", "gymnasium"]
    env_kwargs = {
        "env_modes": {
            "movement_mode": "xy",
            "control_mode": "TCP_velocity_control",
            "noise_mode": "fixed_height",
            "observation_mode": "oracle",
            "reward_mode": "dense",
            "arm_type": "mg400",
            "tactile_sensor_name": "tactip",
        },
    }
    facts = [
        Fact("Importing tactile_gym.rl_envs runs the module-level register call: line 1 imports register from "
             "gym.envs.registration and lines 3-6 call register(id='edge_follow-v0', entry_point=...), so importing "
             "the module makes the id available to gym.make", source="upstream_code", ref=f"{INIT}:1-6"),
        Fact("edge_follow-v0 is registered with entry point "
             "tactile_gym.rl_envs.exploration.edge_follow.edge_follow_env:EdgeFollowEnv",
             source="upstream_code", ref=f"{INIT}:3-6"),
        Fact("EdgeFollowEnv computes a simulation time step of 1/240 s, a control rate of 1/10 s and a velocity "
             "action repeat of floor(control_rate / sim_time_step)", source="upstream_code", ref=f"{ENV}:32-37"),
        Fact("The EdgeFollowEnv constructor's default max_steps is 250", source="upstream_code", ref=f"{ENV}:25"),
        Fact("The termination distance to the goal is 0.01 m", source="upstream_code", ref=f"{ENV}:67"),
        Fact("The mg400 branch sets the TCP limits x -0.150 to +0.150, y -0.11 to +0.11, z -0.1 to +0.1, roll and "
             "pitch 0 to 0 and yaw -pi to +pi", source="upstream_code", ref=f"{ENV}:71-79"),
        Fact("min_action and max_action are -0.25 and 0.25", source="upstream_code", ref=f"{ENV}:140"),
        Fact("The action space is a Box with low=min_action, high=max_action and shape (act_dim,)",
             source="upstream_code", ref=f"{ENV}:168-174"),
        Fact("get_act_dim returns 2 when movement_mode is xy", source="upstream_code", ref=f"{ENV}:478-480"),
        Fact("The oracle observation concatenates the TCP position, the TCP linear velocity, the goal position and "
             "the edge angle", source="upstream_code", ref=f"{ENV}:454-475"),
        Fact("The dense reward is -((1.0 * goal_dist) + (10.0 * edge_dist) + (1.0 * yaw_dist)) with yaw_dist 0",
             source="upstream_code", ref=f"{ENV}:440-451"),
        Fact("The edge angle is drawn uniformly from -pi to pi on every reset", source="upstream_code",
             ref=f"{ENV}:237-240"),
        Fact("The edge length is 0.105 for mg400/magician and 0.175 for the other arms, and the edge height is "
             "0.035", source="upstream_code", ref=f"{ENV}:208-216"),
        Fact("reset returns the starting observation", source="upstream_code", ref=f"{ENV}:333-336"),
        Fact("The observation space for observation_mode oracle is a Dict with one Box from -inf to +inf whose "
             "shape is the oracle observation shape", source="upstream_code", ref=f"{BASE}:76-91"),
        Fact("step returns (observation, reward, done, {}) - the legacy Gym API four-tuple, not the Gymnasium "
             "five-tuple", source="upstream_code", ref=f"{BASE}:166-185"),
        Fact("seed sets the environment RNG through gym.utils.seeding.np_random", source="upstream_code",
             ref=f"{BASE}:61-64"),
        Fact("close disconnects PyBullet and destroys the OpenCV windows", source="upstream_code", ref=f"{BASE}:69-74"),
        Fact("BaseTactileEnv imports pybullet and pybullet_utils.bullet_client", source="upstream_code",
             ref=f"{BASE}:4-5"),
        Fact("With show_gui false, BaseTactileEnv connects a PyBullet BulletClient in DIRECT mode",
             source="upstream_code", ref=f"{BASE}:50-59"),
        Fact("load_environment sets gravity to (0, 0, -9.81) and the PyBullet fixedTimeStep to "
             "self._sim_time_step", source="upstream_code", ref=f"{BASE}:125-130"),
        Fact("Robot.step_sim calls self._pb.stepSimulation once per simulation step", source="upstream_code",
             ref=f"{ROBOT}:131-141"),
        Fact("apply_action repeats a velocity command for velocity_action_repeat step_sim calls",
             source="upstream_code", ref=f"{ROBOT}:180-183"),
        Fact("BaseTactileEnv sets reset_limit to 1000", source="upstream_code", ref=f"{BASE}:33-35"),
        Fact("reset resets the task and the robot pose and returns the starting observation; when reset_counter "
             "reaches reset_limit it calls full_reset, which calls resetSimulation", source="upstream_code",
             ref=f"{ENV}:311-343"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The class-level contract is the FAKE backend's (the gate serves it): an analytic 2-D stand-in without
    #: PyBullet.  Its level is F0 because it does not integrate the upstream step, and its engine and gaps name what
    #: it leaves out.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeEdgeFollowEnv (pure Python 2-D kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed=...) or cap.world.seed.v1 fixes the fake's edge angle and start state through "
                     "Python's random.Random; upstream draws them with numpy's gym seeding generator "
                     "(base_tactile_env.py:61-64, edge_follow_env.py:237-240), so one seed does not give the same "
                     "trajectory on the two implementations",
        },
        #: The fake advances one control interval per bridge tick; it has no physics substeps.
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a pure Python 2-D kinematic stand-in for the PyBullet environment: it mirrors the "
            "public reset/seed/step/close surface and the two spaces, integrates the TCP at the control rate and "
            "computes the upstream dense reward from the goal and edge distances; it runs no rigid-body dynamics, "
            "contacts, robot arm IK or PyBullet physics",
            "the fake draws the edge angle and initial state with Python's random.Random; upstream draws them with "
            "numpy's generator (base_tactile_env.py:61-64, edge_follow_env.py:237-240), so a seed does not repeat "
            "the same trajectory on the two implementations",
            "the observation is the 10-value oracle vector only; the tactile image, visual image and extended "
            "feature observation modes are not modelled, and no tactile sensor is simulated",
            "the upstream environment is PyBullet rigid-body dynamics (F1); the fake declares F0 because it "
            "integrates no dynamics and was never compared with the upstream environment",
            "no wall-clock pacing: realtime_factor 0; the fake advances one control interval of 0.1 s per bridge "
            "tick, which upstream splits into 24 PyBullet physics steps of 1/240 s (edge_follow_env.py:32-37)",
            "snapshot and restore are not offered: the fake mirrors an environment with no get_state/set_state pair",
            "no physical robot arm or tactile sensor is modelled and the fake was never validated against hardware",
        ],
    }
    #: The sim backend is the real upstream ``gym.make('edge_follow-v0')`` environment.  Every value below is
    #: stated by the pinned source or disclosed as a gap:
    #: * engine: ``pybullet`` is imported at ``base_tactile_env.py:4-5``, the ``BulletClient`` is connected in
    #:   DIRECT mode for the default ``show_gui=False`` at ``:50-56``, and ``Robot.step_sim`` calls
    #:   ``self._pb.stepSimulation`` at ``tactile_gym/robots/arms/robot.py:131-141``.
    #: * fidelity_level F1: ``load_environment`` sets gravity and the fixed timestep (``base_tactile_env.py:125-130``)
    #:   and loads the plane and table URDFs (``:131-139``); the arm and tactile sensor are URDF bodies
    #:   (``tactile_gym/robots/arms/robot.py:102-110``) and the edge is a fixed-base URDF
    #:   (``edge_follow_env.py:218-229``).  Contact, actuator and tactile fidelity are gaps, not claims.
    #: * determinism none/parameter: ``BaseTactileEnv.seed`` assigns ``self.np_random`` through
    #:   ``gym.utils.seeding.np_random`` (``base_tactile_env.py:61-64``) and ``update_edge`` draws the edge angle from
    #:   it (``edge_follow_env.py:237-240``); ``reset`` takes no seed argument (``edge_follow_env.py:311``), so the
    #:   bridge's legacy fallback calls ``env.seed(seed)`` before ``env.reset()``.  That seed controls the
    #:   edge-angle draw only, not PyBullet: the pinned source sets no deterministic-overlap or single-thread physics
    #:   option (``base_tactile_env.py:128-130``), and the bridge's state hash counts the episode and tick, so
    #:   identical state hashes from the same seed are not established.
    #: * timestep_ms 1000/240 (about 4.1667 ms): ``_sim_time_step = 1/240`` s (``edge_follow_env.py:33``) is passed
    #:   to PyBullet as ``fixedTimeStep`` (``base_tactile_env.py:128-130``).  One bridge tick is one
    #:   ``EdgeFollowEnv.step``, which repeats the velocity action for ``_velocity_action_repeat = 24``
    #:   ``stepSimulation`` calls (``edge_follow_env.py:32-37``; ``robot.py:180-183``), a 100 ms control period
    #:   (``edge_follow_env.py:34``).  The 100 ms control period is not the physics timestep.
    #: * realtime_factor 0 and clock lockstep: the step loop calls ``stepSimulation`` without sleeping
    #:   (``robot.py:131-141`` and ``:180-183``); the source states no wall-clock pacing or clock mode.
    #: * reset partial: ``reset`` repositions the edge and goal, resets the robot pose and returns the start
    #:   observation (``edge_follow_env.py:311-336``), but it calls ``resetSimulation`` only every ``reset_limit`` 1000
    #:   resets (``base_tactile_env.py:33-35``; ``edge_follow_env.py:316-343``), so the PyBullet simulation clock and
    #:   caches persist across episodes.
    #: * snapshot_restore false: the served surface is ``seed``/``reset``/``step``/``close`` and there is no
    #:   ``get_state``/``set_state`` pair (``base_tactile_env.py:61-74`` and ``:166-185``;
    #:   ``edge_follow_env.py:311-336``).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "BaseTactileEnv.seed(seed) assigns self.np_random from gym.utils.seeding.np_random "
                         "(base_tactile_env.py:61-64); EdgeFollowEnv.update_edge draws the edge angle from it on "
                         "every reset (edge_follow_env.py:237-240), and reset itself takes no seed "
                         "(edge_follow_env.py:311), so the bridge's legacy fallback calls env.seed(seed) before "
                         "env.reset(). cap.world.seed.v1 stores the seed for the next reset, so seed_control is "
                         "parameter. That seed controls the edge-angle draw only, not PyBullet: the pinned source "
                         "sets no deterministic-overlap or single-thread physics option (base_tactile_env.py:128-130), "
                         "and the bridge's state hash counts the episode and tick, so the same seed and action "
                         "sequence is not established to repeat identical state hashes. No upstream trajectory was "
                         "run or compared here.",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body PyBullet dynamics with contacts, not F2: load_environment sets gravity and the fixed "
                "timestep (base_tactile_env.py:125-130) and loads the plane and table URDFs "
                "(base_tactile_env.py:131-139); the arm and tactile sensor are URDF bodies "
                "(tactile_gym/robots/arms/robot.py:102-110) and the edge is a fixed-base URDF "
                "(edge_follow_env.py:218-229). The arm is driven by PyBullet position/velocity motors with fixed "
                "gains (tactile_gym/robots/arms/mg400/mg400.py:26-28), the tactile sensor is simulated but was not "
                "validated against the physical sensor, and there is no noise model; contact and friction parameters "
                "are the engine and URDF defaults and were not validated against the physical robot or sensor, so F2 "
                "is not claimed",
                "one bridge tick is one EdgeFollowEnv.step of 100 ms (control_rate 1/10 s at "
                "edge_follow_env.py:34): apply_action repeats the velocity command for velocity_action_repeat = 24 "
                "PyBullet physics steps of 1/240 s each (edge_follow_env.py:32-37; "
                "tactile_gym/robots/arms/robot.py:180-183). timestep_ms is the 1000/240 ms physics step, not the "
                "100 ms control period",
                "no wall-clock pacing: realtime_factor 0; the step loop calls stepSimulation without sleeping "
                "(tactile_gym/robots/arms/robot.py:131-141 and :180-183), and the source states no realtime factor "
                "or clock mode. This contract declares realtime_factor 0 and clock lockstep because only step and "
                "reset calls advance simulation time",
                "no determinism claim: the reset seed controls only the edge-angle draw "
                "(base_tactile_env.py:61-64; edge_follow_env.py:237-240); the pinned source does not set a "
                "deterministic-overlap or single-thread PyBullet option (the only setPhysicsEngineParameter call "
                "is base_tactile_env.py:128-130; searched base_tactile_env.py, edge_follow_env.py and "
                "robots/arms/robot.py), and the bridge state hash counts the episode and tick, so identical state "
                "hashes from the same seed are not established. No upstream trajectory was run or compared",
                "reset is partial: it repositions the edge and goal and resets the robot pose "
                "(edge_follow_env.py:311-336), but it calls resetSimulation only every reset_limit 1000 resets "
                "(base_tactile_env.py:33-35; edge_follow_env.py:316-343), so the PyBullet simulation clock and "
                "caches persist across episodes",
                "snapshot and restore are not offered: the environment defines seed, reset, step and close and no "
                "get_state/set_state pair (base_tactile_env.py:61-74,166-185; edge_follow_env.py:311-336)",
                "the deployed observation_mode is oracle, so only the 10-value oracle vector is served "
                "(edge_follow_env.py:454-475; base_tactile_env.py:89-90); the simulated tactile image and camera "
                "image are not part of this contract",
                "no physical robot arm or tactile sensor was compared with the simulator",
                "the upstream source states no wall-clock duration for a step; this package measured none and "
                "declares no long_running duration",
            ],
        },
    }
