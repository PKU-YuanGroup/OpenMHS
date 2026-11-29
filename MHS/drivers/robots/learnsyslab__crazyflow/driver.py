"""OpenMHS driver for gh.learnsyslab/crazyflow: the DroneReachPos-v0 Gymnasium vector environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment's spaces.  ``DroneReachPos-v0`` is registered with ``vector_entry_point=ReachPosEnv``
(``crazyflow/envs/__init__.py:11``), so the served environment is one world of that vector environment.  The default
``attitude`` action is a four-element ``Box`` ``[roll_rad, pitch_rad, yaw_rad, thrust_N]`` bounded by +-pi/2 for the
three attitudes and by ``4*thrust_min`` .. ``4*thrust_max`` for the collective thrust
(``crazyflow/envs/drone_env.py:35-41``); the observation is a ``Dict`` of ``pos`` (3), ``quat`` (4), ``vel`` (3),
``ang_vel`` (3) and ``difference_to_goal`` (3) (``crazyflow/envs/drone_env.py:112-120``,
``crazyflow/envs/reach_pos_env.py:48-51``).  The episode terminates when the drone's z position is below zero and
truncates at ``max_episode_time`` (10 s by default) (``crazyflow/envs/drone_env.py:66,190-196``).

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The gate does not install JAX, MuJoCo or the clone for the fake backend, and this module does not import the
clone at import time, so the ``fake`` backend is this package's own pure Python stand-in for one world (``fake.py``).
The ``sim`` backend is ``_build_sim_reach_pos``: it imports ``crazyflow`` (as ``tests/integration/test_envs.py:6`` does)
and constructs ``ReachPosEnv`` with that class's constructor defaults (``crazyflow/envs/reach_pos_env.py:20-31``).
That class is the ``vector_entry_point`` of ``DroneReachPos-v0`` (``crazyflow/envs/__init__.py:11``); the registration
names no ``entry_point``, so ``gymnasium.make`` cannot build it, and the user guide builds the environment with
``gymnasium.make_vec`` (``docs/user-guide/gymnasium-envs.md:21-23``).  ``crazyflow/__init__.py:10-19`` sets
``SCIPY_ARRAY_API`` and imports ``scipy`` before the rest of the package; this module does not assign that variable.
The wrapper returns the one world's reward, terminated and truncated as Python scalars
(``crazyflow/envs/drone_env.py:129`` and ``crazyflow/envs/drone_env.py:191``) and forwards the observation unchanged.
``env_module = "crazyflow.envs"`` is the module whose import runs that ``register`` call.  The real upstream was not
installed, imported or run here.  This package is model-authored and unreviewed; it is checked on the fake backend
here.

The class-level ``fidelity`` is the fake backend's contract: F0, because the fake is a single-world pure-Python
stand-in and does not take the upstream's JAX dynamics step.  ``fidelity_by_backend["sim"]`` is the real
environment's complete contract: the fitted ``so_rpy`` dynamics integrated by crazyflow's explicit Euler step in
JAX at 2 ms (F1), with its own determinism and gaps.  Every value cites a line of the clone at the pinned commit
70d09e455859580c45b0e4a06ee4a92efbbc2d6f, in a comment or a fact.
"""

from mhs.driver import Fact, GymnasiumDriver


def _one_element(value):
    """The Python scalar a length-1 array holds, or ``value`` when it has no ``item`` method."""
    item = getattr(value, "item", None)
    if callable(item):
        return item()
    return value


class _OneWorldStep:
    """``ReachPosEnv`` with the one world's reward and done flags as Python scalars.

    ``DroneEnv.step`` returns ``observation, reward, terminated, truncated, {}``
    (``crazyflow/envs/drone_env.py:129``).  ``reward``, ``terminated`` and ``truncated`` are per-world arrays
    (``crazyflow/envs/drone_env.py:127``; the reward is ``ReachPosEnv.reward``, ``crazyflow/envs/reach_pos_env.py:78-87``;
    ``terminated`` is ``pos[:, 0, 2] < 0``, ``crazyflow/envs/drone_env.py:191``).  The constructor default is one world
    (``crazyflow/envs/reach_pos_env.py:26``), so each of those arrays has one element.  ``.item()`` yields that element
    and does not change its value.  The observation and the empty info dict are forwarded as the environment returned
    them.
    """

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def reset(self, **kwargs):
        return self._env.reset(**kwargs)

    def step(self, action):
        observation, reward, terminated, truncated, info = self._env.step(action)
        return observation, _one_element(reward), _one_element(terminated), _one_element(truncated), info

    def close(self):
        return self._env.close()


def _build_sim_reach_pos(**_options):
    """Build ``ReachPosEnv()`` for the ``sim`` backend.

    ``register(id="DroneReachPos-v0", vector_entry_point=ReachPosEnv)`` (``crazyflow/envs/__init__.py:11``) names no
    ``entry_point``, so ``gymnasium.make`` cannot build the id.  The integration test imports ``crazyflow`` before
    ``gymnasium.make_vec`` (``tests/integration/test_envs.py:6-13``).  That import runs ``crazyflow/__init__.py``,
    which sets ``SCIPY_ARRAY_API`` to ``"1"`` and imports ``scipy`` before the rest of the package
    (``crazyflow/__init__.py:10-19``), then imports ``crazyflow.envs``, which registers the id.  This function does
    not assign the variable.  ``ReachPosEnv()`` uses the constructor defaults: ``num_envs`` 1, ``max_episode_time``
    10.0, ``Dynamics.so_rpy``, ``freq`` 500 and ``device`` ``"cpu"`` (``crazyflow/envs/reach_pos_env.py:20-31``).
    The import is inside this function: the fake backend runs where JAX and MuJoCo are not installed.
    """
    import crazyflow  # noqa: F401 - tests/integration/test_envs.py:6; package init sets SCIPY_ARRAY_API
    from crazyflow.envs.reach_pos_env import ReachPosEnv

    return _OneWorldStep(ReachPosEnv())


class DroneReachPos(GymnasiumDriver):
    device_id = "crazyflow-drone-reach-pos"
    env_id = "DroneReachPos-v0"
    env_module = "crazyflow.envs"  # importing it runs register(...) (crazyflow/envs/__init__.py:11)
    native = "crazyflow.envs.reach_pos_env:ReachPosEnv"
    backends = {"fake": ".fake:FakeReachPosEnv", "sim": _build_sim_reach_pos}
    display_name = "Crazyflow DroneReachPos-v0 (JAX drone simulation)"
    vendor, model = "LearnSysLab", "Crazyflow DroneReachPos-v0"
    tags = ["crazyflow", "drone", "quadrotor", "reach-position", "reinforcement-learning", "simulation",
            "gymnasium", "jax", "mujoco"]
    facts = [
        Fact("DroneReachPos-v0 is registered with vector_entry_point=ReachPosEnv",
             source="upstream_code", ref="crazyflow/envs/__init__.py:11"),
        Fact("The DroneReachPos-v0 registration names vector_entry_point and does not name an entry_point",
             source="upstream_code", ref="crazyflow/envs/__init__.py:11"),
        Fact("The user guide builds a registered Crazyflow environment with gymnasium.make_vec",
             source="vendor_doc", ref="docs/user-guide/gymnasium-envs.md:21-23"),
        Fact("ReachPosEnv defaults to one world, max_episode_time 10.0, Dynamics.so_rpy, frequency 500 and device cpu",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:20-31"),
        Fact("Importing crazyflow raises when scipy is already imported and SCIPY_ARRAY_API is not \"1\", then sets "
             "SCIPY_ARRAY_API to \"1\" before importing scipy",
             source="upstream_code", ref="crazyflow/__init__.py:10-17"),
        Fact("DroneEnv is a gymnasium.vector.VectorEnv and declares autoreset_mode NEXT_STEP",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:48-60"),
        Fact("The number of worlds defaults to 1",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:26"),
        Fact("The action space is batched over the number of worlds",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:110-111"),
        Fact("The fitted so_rpy command interface is [roll_rad, pitch_rad, yaw_rad, thrust_N]",
             source="upstream_code", ref="crazyflow/dynamics/so_rpy/dynamics.py:8"),
        Fact("With attitude control the action space is a Box whose roll, pitch and yaw bounds are +-pi/2 and whose "
             "collective thrust bounds are 4*thrust_min and 4*thrust_max",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:35-41"),
        Fact("The default drone of DroneEnv is cf2x_L250",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:68"),
        Fact("For cf2x_L250 the per-motor thrust bounds are 0.012817578393224994 N and 0.12 N",
             source="upstream_code", ref="crazyflow/dynamics/so_rpy/params.toml:28-29"),
        Fact("The cf2x_L250 mass is 0.0328 kg, acc_coef is 0.0 and cmd_f_coef is 1.023224599403443",
             source="upstream_code", ref="crazyflow/dynamics/so_rpy/params.toml:22-31"),
        Fact("The gravity vector is [0, 0, -9.81] m/s^2",
             source="upstream_code", ref="crazyflow/dynamics/params.toml:3"),
        Fact("The observation space is a Dict of pos (3), quat (4), vel (3) and ang_vel (3), batched by world",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:112-120"),
        Fact("ReachPosEnv adds difference_to_goal (3) to the observation Dict",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:48-51"),
        Fact("DroneEnv.reset(seed) seeds the simulation, resets it and returns the observation and an empty info",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:157-165"),
        Fact("ReachPosEnv samples the goal before resetting the simulation; the options goal_pos_min and goal_pos_max "
             "override the goal bounds",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:54-60"),
        Fact("The default goal box is [-1, -1, 0.5] to [1, 1, 1.5]",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:94-96"),
        Fact("The reset position box defaults to [-1, -1, 1] to [1, 1, 2] and the velocity box to -1 to 1 m/s",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:24-35"),
        Fact("The reset randomization draws positions and velocities uniformly from those boxes",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:108-109"),
        Fact("DroneEnv.step applies the action, advances the simulation by n_substeps, resets the worlds marked done "
             "and returns observation, reward, terminated, truncated and an empty info",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:122-129"),
        Fact("The episode terminates when the drone z position is below zero",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:190-191"),
        Fact("The episode truncates when the simulation time reaches max_episode_time",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:195-196"),
        Fact("max_episode_time defaults to 10.0 s",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:66"),
        Fact("The ReachPos reward is exp(-2 * distance) and -1 when the episode terminated",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:83-87"),
        Fact("The environment frequency defaults to 500 Hz",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:69"),
        Fact("The simulation frequency defaults to 500 Hz",
             source="upstream_code", ref="crazyflow/sim/sim.py:87"),
        Fact("n_substeps is sim.freq // freq",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:106"),
        Fact("The MuJoCo model's timestep option is 1 / freq",
             source="upstream_code", ref="crazyflow/sim/sim.py:293"),
        Fact("The attitude action is clipped to the action space bounds before it is applied",
             source="upstream_code", ref="crazyflow/envs/drone_env.py:132-150"),
        Fact("The default simulation state has an identity quaternion [0, 0, 0, 1] and zero position, velocity and "
             "angular velocity",
             source="upstream_code", ref="crazyflow/sim/data.py:44-52"),
        Fact("seed sets the JAX rng key of the simulation",
             source="upstream_code", ref="crazyflow/sim/sim.py:276-282"),
        Fact("Sim.seed replaces the simulation's JAX rng key with jax.random.key(seed)",
             source="upstream_code", ref="crazyflow/sim/sim.py:760-764"),
        Fact("ReachPosEnv creates its goal jax_key once at construction from np_random and splits it on every "
             "reset, so reset(seed) does not reset the goal key",
             source="upstream_code", ref="crazyflow/envs/reach_pos_env.py:45-60"),
        Fact("The step pipeline selects so_rpy_dynamics for Dynamics.so_rpy",
             source="upstream_code", ref="crazyflow/sim/sim.py:652-658"),
        Fact("The integrator default is explicit Euler",
             source="upstream_code", ref="crazyflow/sim/integration.py:16-20"),
        Fact("The explicit Euler integrator advances the state by dt = 1 / freq",
             source="upstream_code", ref="crazyflow/sim/integration.py:23-33"),
        Fact("The default so_rpy dynamics are a fitted second-order RPY model; motor spin-up dynamics are not "
             "modelled",
             source="upstream_code", ref="crazyflow/dynamics/so_rpy/dynamics.py:1-6"),
        Fact("MuJoCo/MJX supplies collision queries, forward kinematics and rendering",
             source="vendor_doc", ref="docs/user-guide/mujoco.md:3"),
        Fact("The JAX dynamics pipeline writes sim.data and never touches sim.mjx_data",
             source="vendor_doc", ref="docs/user-guide/mujoco.md:92"),
        Fact("Sim.reset with no mask restores the default data for every world and keeps the rng key",
             source="upstream_code", ref="crazyflow/sim/sim.py:684-692"),
        Fact("Sim.step advances n_steps through the jit step pipeline",
             source="upstream_code", ref="crazyflow/sim/sim.py:413-417"),
    ]
    autoreset = True
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (the gate serves this backend).  It is F0: ``fake.py`` is a pure-Python,
    #: single-world stand-in and does not take the upstream's JAX dynamics step.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]``; it replaces this one field for field and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeReachPosEnv",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 seeds the fake's Python random.Random, which draws the "
                     "initial position, velocity and goal, and the fake step is deterministic, so the fake repeats "
                     "a trajectory for the same seed and actions. Upstream reset(seed) replaces the simulation's "
                     "JAX rng key (crazyflow/envs/drone_env.py:157-163; crazyflow/sim/sim.py:276-282), but "
                     "ReachPosEnv's goal key is separate and is not reset by the seed "
                     "(crazyflow/envs/reach_pos_env.py:45-60), so one seed gives different trajectories on the two",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates an ideal thrust/gravity translation with semi-implicit Euler "
            "and sets the quaternion directly from the commanded roll, pitch and yaw; it has no fitted second-order "
            "rotational dynamics, no rotor dynamics, no contacts and no JAX or MuJoCo/MJX step",
            "one world of a batched vector environment: the upstream spaces carry a leading world dimension and "
            "the fake keeps that dimension but contains one world and one drone",
            "the fake draws its initial state and goal with Python's random.Random; upstream draws the initial "
            "state and goal from JAX generators, and ReachPosEnv's goal key is not reset by reset(seed), so one "
            "seed does not replay both",
            "the fake was never compared with a JAX/MuJoCo run and no physical device is modelled",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (2 ms) only",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The sim backend's complete contract.  ``ReachPosEnv()`` defaults to ``Dynamics.so_rpy``
    #: (``crazyflow/envs/reach_pos_env.py:28``), and ``DroneEnv`` builds ``Sim`` with that dynamics
    #: (``crazyflow/envs/drone_env.py:92``).  The step pipeline selects ``so_rpy_dynamics`` for it and the
    #: integrator default, explicit Euler (``crazyflow/sim/sim.py:164-171`` and ``:652-681``,
    #: ``crazyflow/sim/integration.py:16-20``), which advances the state by ``dt = 1 / freq``
    #: (``crazyflow/sim/integration.py:23-33``).  The pipeline is JAX (``crazyflow/sim/sim.py:413-417``); MuJoCo/MJX
    #: supplies collision queries, forward kinematics and rendering, not the dynamics state
    #: (``docs/user-guide/mujoco.md:3`` and ``:92-100``).  F1: the served step models forces and integrates the
    #: rigid-body state, but contact and actuator fidelity remain gaps (``crazyflow/dynamics/so_rpy/dynamics.py:1-6``
    #: says motor spin-up is not modelled).  Determinism is statistical: ``reset(seed)`` replaces the simulation's
    #: JAX rng key (``crazyflow/envs/drone_env.py:157-163``, ``crazyflow/sim/sim.py:276-282`` and ``:760-764``) and
    #: the reset position and velocity use it (``crazyflow/envs/reach_pos_env.py:101-110``), but ReachPosEnv's goal key
    #: is created once at construction from ``np_random`` (``crazyflow/envs/reach_pos_env.py:45-47``) and split on
    #: every reset (``:54-60``), so one seed does not repeat the goal or a whole trajectory; the goal is uniform in
    #: the default box (``:94-96``).  ``timestep_ms`` is ``1 / freq`` with the Sim default ``freq`` 500
    #: (``crazyflow/sim/sim.py:87`` and ``:542``), which applies here because ``DroneEnv`` does not pass its own
    #: ``freq`` to ``Sim`` (``crazyflow/envs/drone_env.py:92``); the explicit Euler step uses
    #: ``dt = 1 / data.core.freq`` (``crazyflow/sim/integration.py:33``).  The MuJoCo spec option is set to the same
    #: ``1 / freq`` (``crazyflow/sim/sim.py:293``) but it does not advance the JAX state.
    #: ``n_substeps = sim.freq // freq`` is 1 at those defaults (``crazyflow/envs/drone_env.py:69`` and ``:106``).
    #: There is no wall-clock pacing: ``Sim.step`` only advances ``n_steps`` (``crazyflow/sim/sim.py:190-193`` and
    #: ``:413-417``).  ``reset`` is full because ``Sim.reset`` with no mask restores the default data for every world
    #: (``crazyflow/sim/sim.py:684-692``), but it keeps the rng key (``:688-691``) and ReachPosEnv splits its goal
    #: key on every reset (``crazyflow/envs/reach_pos_env.py:54-60``), so the random state is not restored;
    #: ``snapshot_restore`` is false because the served object exposes reset, step and close and no
    #: get_state/set_state (``crazyflow/sim/sim.py:180-193`` and ``:284-287``).
    fidelity_by_backend = {
        "sim": {
            "engine": "jax:crazyflow.dynamics.so_rpy (fitted second-order RPY dynamics, explicit Euler integration)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "reset(seed) calls Sim.seed, which replaces the simulation's JAX rng key "
                         "(crazyflow/envs/drone_env.py:157-163; crazyflow/sim/sim.py:276-282 and :760-764), and "
                         "the reset position and velocity are drawn from that key "
                         "(crazyflow/envs/reach_pos_env.py:101-110). ReachPosEnv samples its goal from a separate "
                         "jax_key that is created once at construction from np_random "
                         "(crazyflow/envs/reach_pos_env.py:45-47) and split on every reset (:54-60), so reset(seed) "
                         "repeats the initial pose but not the goal or a whole trajectory; the goal is uniform in "
                         "the default box [-1, -1, 0.5] to [1, 1, 1.5] (crazyflow/envs/reach_pos_env.py:94-96)",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact and collision response are not modelled by the served step beyond a floor position clamp "
                "at z = -0.001: the pipeline integrates the fitted so_rpy dynamics, never calls mjx.step, and clips "
                "the position and velocity at the floor (crazyflow/sim/sim.py:172-174 and :728-735); MuJoCo/MJX "
                "supplies collision queries, forward kinematics and rendering only "
                "(docs/user-guide/mujoco.md:3 and :92-100), so contact fidelity is not claimed",
                "actuator and rotor dynamics are not modelled: so_rpy is a fitted second-order RPY model and motor "
                "spin-up is not modelled (crazyflow/dynamics/so_rpy/dynamics.py:1-6), and the rotor acceleration "
                "stays zero (crazyflow/sim/dynamics.py:35-51); actuator, sensor and noise fidelity are not claimed, "
                "so F2 is not claimed",
                "one world of a batched vector environment is served: ReachPosEnv() uses its constructor defaults "
                "(one world, one drone per world, device cpu, Dynamics.so_rpy, environment frequency 500 and "
                "simulation frequency 500) (crazyflow/envs/reach_pos_env.py:20-31, crazyflow/envs/drone_env.py:92 "
                "and crazyflow/sim/sim.py:87); num_envs is configurable upstream but the batched worlds are not "
                "deployed here",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; Sim.step only advances n_steps and "
                "contains no sleep (crazyflow/sim/sim.py:190-193 and :413-417)",
                "reset does not restore the random state: Sim.reset keeps the rng key "
                "(crazyflow/sim/sim.py:688-691) and ReachPosEnv splits its goal key on every reset "
                "(crazyflow/envs/reach_pos_env.py:54-60), so a reset draws a new goal and one seed does not "
                "reproduce the previous goal; the rest of the reset restores the default data",
                "snapshot and restore are not offered: the served environment exposes reset, step and close and no "
                "get_state or set_state (crazyflow/sim/sim.py:180-193 and :284-287)",
                "the pinned source does not state a wall-clock duration for a reset or a step: Sim.step advances "
                "a step count and Sim.time is steps / freq (crazyflow/sim/sim.py:190-193 and :550-552), so no "
                "step duration is declared",
                "no physical device was compared and F3 validation is not claimed",
            ],
        },
    }
