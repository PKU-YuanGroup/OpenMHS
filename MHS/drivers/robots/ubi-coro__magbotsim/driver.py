"""OpenMHS driver for gh.ubi-coro/magbotsim: the StateBasedPushBoxEnv-v0 Gymnasium environment.

The package serves one environment of the magbotsim family as a simulated world.  ``env_id`` names the registered
Gymnasium environment and the bridge derives the whole ``cap.world.*`` contract from its action and observation
spaces: ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` bounded per element by the action
space, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is
simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The upstream environment needs Python 3.11 or newer, numpy, MuJoCo and shapely (pyproject.toml:9 and :22-30).  The
``fake`` backend is the package's own pure Python kinematic stand-in for ``StateBasedPushBoxEnv`` and does not import
the clone.  A backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id,
**env_kwargs)`` (GymnasiumDriver.open_native) after the bridge imports ``env_module``.  Importing ``magbotsim`` runs
``register_gymnasium_envs()`` (magbotsim/__init__.py:91), which registers ``StateBasedPushBoxEnv-v0``
(magbotsim/__init__.py:58-62).  ``env_kwargs`` passes ``render_mode=None``: the constructor's default is ``'human'``
(state_based_push_box_env.py:94), and ``reset`` and ``step`` always call ``render()`` (basic_single_agent_env.py:156
and :256), which opens a window viewer.  ``None`` builds no viewer (basic_magbot_env.py:313-314); that is the mode
the environment's own example and tests use.  The upstream package was not run here.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): the pure Python kinematic
stand-in in ``fake.py`` never calls MuJoCo and is F0.  ``fidelity_by_backend["sim"]`` is the REAL simulator's own
complete contract: MuJoCo rigid-body dynamics with contacts stepped by ``mujoco.mj_step``, so it is F1.  Every
upstream constant and rule cites a line of the clone at the pinned commit (694e8582164de71fe58c7ef36c68fd4f2b57e054);
bridge-owned state-hash and checkpoint behavior is supported by the SDK.  This package is model-authored and
unreviewed: it is checked on the fake backend only, and a run on the real simulator is needed to confirm the sim
contract.
"""

from mhs.driver import Fact, GymnasiumDriver

GLOBAL_PUSHING = "magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py"
SINGLE_AGENT = "magbotsim/rl_envs/basic_single_agent_env.py"
BASIC = "magbotsim/basic_magbot_env.py"


class MagBotSimPushBox(GymnasiumDriver):
    device_id = "magbotsim-push-box"
    env_id = "StateBasedPushBoxEnv-v0"
    env_module = "magbotsim"  # importing it runs register_gymnasium_envs() at magbotsim/__init__.py:91
    # human is the constructor default and opens a GLFW window on the first render(); None builds no viewer
    # (state_based_push_box_env.py:94, basic_magbot_env.py:313-314).
    env_kwargs = {"render_mode": None}
    native = ("magbotsim.rl_envs.object_manipulation.pushing.state_based_push_box_env:"
              "StateBasedPushBoxEnv")
    backends = {"fake": ".fake:FakeStateBasedPushBoxEnv"}
    display_name = "MagBotSim state-based push-box environment"
    vendor, model = "ubi-coro", "magbotsim StateBasedPushBoxEnv-v0"
    tags = ["magbotsim", "magnetic-robotics", "reinforcement-learning", "simulation", "gymnasium",
            "push-box"]
    facts = [
        Fact("StateBasedPushBoxEnv-v0 is registered with max_episode_steps=25",
             source="upstream_code", ref="magbotsim/__init__.py:58-62"),
        Fact("Importing magbotsim calls register_gymnasium_envs(), which performs that registration",
             source="upstream_code", ref="magbotsim/__init__.py:91"),
        Fact("The constructor defaults render_mode to human",
             source="upstream_code", ref="magbotsim/rl_envs/object_manipulation/pushing/state_based_push_box_env.py:94"),
        Fact("render_mode None initializes no viewer",
             source="upstream_code", ref="magbotsim/rl_envs/object_manipulation/pushing/state_based_push_box_env.py:36-37"),
        Fact("A viewer collection is created only when render_mode is not None",
             source="upstream_code", ref=f"{BASIC}:313-314"),
        Fact("reset calls render() after the forward step",
             source="upstream_code", ref=f"{SINGLE_AGENT}:156"),
        Fact("step calls render() after the control cycles",
             source="upstream_code", ref=f"{SINGLE_AGENT}:256"),
        Fact("A step runs one mujoco.mj_step per control cycle, num_cycles times",
             source="upstream_code", ref=f"{SINGLE_AGENT}:227-230"),
        Fact("The MuJoCo model is built with MjModel.from_xml_string and MjData",
             source="upstream_code", ref=f"{BASIC}:292-294"),
        Fact("The pushing environment drives the movers through MoverImpedanceController instances",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:300-311"),
        Fact("Before each MuJoCo step the action's acceleration is written to data.ctrl and the impedance "
             "controllers update their actuator forces",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:878-893"),
        Fact("The reset samples the mover start, object start and object goal positions from the environment's "
             "numpy generator",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:688-728"),
        Fact("The observation requests noisy mover position and velocity and adds Gaussian noise to the object "
             "position",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:1178-1212"),
        Fact("get_mover_qpos and get_mover_qvel add Gaussian noise from rng_noise when add_noise is true",
             source="upstream_code", ref=f"{BASIC}:945-965"),
        Fact("The observation space is a Dict with the keys observation, achieved_goal and desired_goal",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:272-286"),
        Fact("With learn_jerk and learn_mover_c_rotation false, the observation array is num_movers*4 values: "
             "the (x,y) position and (x,y) velocity of each mover",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:1157-1158"),
        Fact("When learn_pose is false, achieved_goal is the object's (x,y) position (2 values) and desired_goal "
             "the desired (x,y) position (2 values)",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:1162-1175"),
        Fact("The action space is a Box of num_movers*2 values bounded by -a_max_xy and a_max_xy",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:288-298"),
        Fact("a_max_xy defaults to 10.0", source="upstream_code", ref=f"{GLOBAL_PUSHING}:129"),
        Fact("max_position_err defaults to 0.05 m and is the position threshold for goal achievement",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:142"),
        Fact("The per-step penalty is -0.01, the collision penalty -10.0 and the at-goal reward 1.0",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:144-146"),
        Fact("compute_reward applies the per-step penalty, replaces it with the collision penalty on a collision, "
             "and with the at-goal reward when the goal is reached without a collision",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:1134-1142"),
        Fact("The episode terminates on a mover collision or a wall collision (or early termination when "
             "configured)", source="upstream_code", ref=f"{GLOBAL_PUSHING}:953"),
        Fact("The environment's compute_truncated always returns False: the time limit is the Gymnasium "
             "TimeLimit wrapper", source="upstream_code", ref=f"{GLOBAL_PUSHING}:955-974"),
        Fact("The default layout is a 4x3 grid of tiles when layout_tiles is None",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:155-157"),
        Fact("The default number of control cycles applied per step is 40",
             source="upstream_code", ref=f"{GLOBAL_PUSHING}:124"),
        Fact("The default MuJoCo option sets timestep=0.001 s",
             source="upstream_code", ref=f"{BASIC}:1340"),
        Fact("The environment takes cycle_time from model.opt.timestep",
             source="upstream_code", ref=f"{BASIC}:297"),
        Fact("reset(seed) seeds the gymnasium RNG and rng_noise, and passes options to _reset_callback",
             source="upstream_code", ref=f"{SINGLE_AGENT}:134-140"),
        Fact("The reset options mover_xy_start_pos, object_xy_start_pos and object_xy_goal_pos override the "
             "sampled positions", source="upstream_code", ref=f"{GLOBAL_PUSHING}:690-700"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure Python kinematic stand-in: it integrates the commanded acceleration once per
    #: world tick, pushes the box on contact and never calls MuJoCo (fake.py:105-141).  The REAL simulator's complete
    #: contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, determinism note or gaps.
    fidelity = {
        # Not the upstream engine: the real step is mujoco.mj_step (basic_single_agent_env.py:227-230).
        "engine": "analytic:FakeStateBasedPushBoxEnv (pure Python kinematic stand-in, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random (fake.py:92-100) and is deterministic "
                     "afterwards, so one seed repeats a trajectory of this package. Upstream reset(seed) calls "
                     "gymnasium Env.reset and reseeds rng_noise (basic_single_agent_env.py:134-140), and its reset "
                     "draws the start and goal positions from np_random "
                     "(state_based_global_pushing_env.py:688-728); the fake's noise-free observations and Python "
                     "RNG mean one seed does not replay both",
        },
        # Placeholder: 40.0 ms copies the upstream control period of 40 cycles of the 0.001 s MuJoCo timestep
        # (basic_single_agent_env.py:85 and :227; basic_magbot_env.py:1340). The fake does one kinematic update
        # per tick and runs no 40 substeps.
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates the commanded acceleration once per world tick and pushes the "
            "box kinematically (fake.py:105-141); it never calls mujoco.mj_step "
            "(basic_single_agent_env.py:227-230) and models no rigid-body dynamics, contact solver, friction, "
            "magnetic/actuator force, sensor or observation-noise model",
            "timestep_ms 40.0 copies the upstream control period of 40 cycles of the 0.001 s MuJoCo timestep "
            "(basic_single_agent_env.py:85 and :227; basic_magbot_env.py:1340) as a placeholder; the fake performs "
            "one kinematic update per tick and runs no 40 substeps",
            "the fake reseeds Python's random.Random while upstream reset(seed) reseeds gymnasium's np_random and "
            "rng_noise (basic_single_agent_env.py:134-140), and the fake observations are noise-free while upstream "
            "adds seeded Gaussian noise (state_based_global_pushing_env.py:1178-1179 and :1211-1212; "
            "basic_magbot_env.py:945-946 and :964-965), so one seed does not repeat both",
            "the fake's start positions, goal, workspace, contact radius and push gain are test data (fake.py), not "
            "the upstream model, so its trajectories were not compared with the upstream environment",
            "no rendering: the fake has no MuJoCo viewer and no 2D matplotlib view",
            "no wall-clock pacing: realtime_factor 0; one tick advances the fake's placeholder state only",
            "snapshot and restore are not offered: the fake exposes reset and step only",
            "no physical device is modelled and the stand-in was not validated against one: F3 is not claimed",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  The ``sim`` backend is the Gymnasium family default:
    #: ``gymnasium.make("StateBasedPushBoxEnv-v0", render_mode=None)`` after ``env_module`` imports ``magbotsim``
    #: (magbotsim/__init__.py:58-62 and :91).  Every upstream value cites the line that states it, bridge-owned
    #: behavior is supported by the SDK, and where the clone states nothing, the gaps say so.
    #:
    #: ``engine``: MuJoCo.  The environment builds ``MjModel``/``MjData`` from its generated XML
    #: (basic_magbot_env.py:292-294) and every control cycle calls ``mujoco.mj_step``
    #: (basic_single_agent_env.py:227-230).
    #: ``fidelity_level`` F1: MuJoCo rigid-body dynamics with contacts.  An ideal impedance controller with fixed
    #: translational and rotational stiffness writes the mover actuator forces
    #: (state_based_global_pushing_env.py:300-311 and :878-893) and observations are ideal mover position/velocity
    #: plus Gaussian noise (:1178-1179 and :1211-1212), not calibrated actuator or sensor dynamics, so F2 is not
    #: claimed.
    #: ``determinism`` none: reset(seed) calls gymnasium Env.reset and reseeds rng_noise
    #: (basic_single_agent_env.py:134-140); the reset draws the mover start, object start and object goal from
    #: np_random (state_based_global_pushing_env.py:688-728); cap.world.seed.v1 stores the seed for the next reset,
    #: so seed_control is parameter.  The Gymnasium bridge hashes an incrementing episode counter
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and :1862), so successive seeded resets of one endpoint do not
    #: produce identical state hashes, and the source states no bit-exact replay guarantee for the MuJoCo solver.
    #: ``timestep_ms`` 1.0 is the physics integration step: the generated model's default option sets
    #: timestep="0.001" s (basic_magbot_env.py:1340) and cycle_time is model.opt.timestep (:297); the served
    #: constructor passes no custom XML (state_based_global_pushing_env.py:220).  One environment step runs
    #: num_cycles 40 (state_based_push_box_env.py:96; basic_single_agent_env.py:227) such steps, a 40 ms control
    #: period; the 40 ms period is not the timestep.
    #: ``realtime_factor`` 0: the step loop calls mj_step and render without sleeping (basic_single_agent_env.py:227-256).
    #: ``clock`` lockstep: only commands advance the state, no free-running thread exists
    #: (MHS/spec/05-fidelity.md:77; basic_single_agent_env.py:227-256).
    #: ``reset`` full: reset reseeds when a seed is supplied, samples new positions, reloads the model, calls
    #: mj_forward and renders (basic_single_agent_env.py:134-159; state_based_global_pushing_env.py:688-740).
    #: ``snapshot_restore`` false: this driver declares no ``checkpoint_by_backend``, and the Gymnasium bridge
    #: serves protocol snapshots only with an explicit profile (MHS/sdk/docs/gym-checkpoints.md:3 and :32); the
    #: clone defines no get_state/set_state and its lifecycle is reset (basic_single_agent_env.py:116), step (:181)
    #: and close (basic_magbot_env.py:358).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:StateBasedPushBoxEnv-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset and reseeds rng_noise "
                         "(basic_single_agent_env.py:134-140); the reset draws the mover start, object start and "
                         "object goal from np_random (state_based_global_pushing_env.py:688-728), and the "
                         "observations add Gaussian noise from rng_noise (state_based_global_pushing_env.py:1178-1179 "
                         "and :1211-1212; basic_magbot_env.py:945-946 and :964-965). cap.world.seed.v1 stores the "
                         "seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1435), so seed_control "
                         "is parameter. However, the Gymnasium bridge's "
                         "state hash includes an incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and :1862), so successive seeded resets of "
                         "one endpoint do not produce identical state hashes; the source states no bit-exact replay "
                         "guarantee for the MuJoCo solver, and no trajectory was repeated here. Determinism is "
                         "therefore not claimed",
            },
            "timestep_ms": 1.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: MuJoCo integrates the generated model "
                "(basic_magbot_env.py:292-294; basic_single_agent_env.py:227-230). The mover is driven by an ideal "
                "impedance controller with fixed translational and rotational stiffness "
                "(state_based_global_pushing_env.py:300-311) that writes the commanded acceleration before each step "
                "(:878-893), and the observation is ideal mover position/velocity plus Gaussian noise "
                "(state_based_global_pushing_env.py:1178-1179 and :1211-1212; basic_magbot_env.py:945-946 and "
                ":964-965), not calibrated actuator or sensor dynamics, so F2 is not claimed",
                "timestep_ms 1.0 is the physics integration step: the generated model's default option sets "
                "timestep=\"0.001\" s (basic_magbot_env.py:1340) and cycle_time is model.opt.timestep (:297); the "
                "served constructor passes custom_model_xml_strings=None "
                "(state_based_global_pushing_env.py:220). One environment step runs num_cycles 40 "
                "(state_based_push_box_env.py:96; basic_single_agent_env.py:227) such steps, a 40 ms control period; "
                "one cap.world.step.v1 tick is that whole environment step, not one 1 ms physics step, and this "
                "package does not declare timing_by_backend",
                "no wall-clock pacing: realtime_factor 0; the step loop calls mj_step and render without sleeping "
                "(basic_single_agent_env.py:227-256), and clock is lockstep",
                "a reset without a seed does not reseed the environment: reset(seed=None) calls "
                "super().reset(seed=None) and leaves rng_noise unchanged (basic_single_agent_env.py:134-137), so a "
                "reset that supplies no seed continues both RNG streams instead of restarting them; the bridge "
                "supplies a seed only on the first reset or when one is given "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1792-1802)",
                "snapshot and restore are not offered: this driver declares no checkpoint_by_backend, and the "
                "Gymnasium bridge serves protocol snapshots only with an explicit profile "
                "(MHS/sdk/docs/gym-checkpoints.md:3 and :32); the clone defines no get_state/set_state and its "
                "lifecycle is reset (basic_single_agent_env.py:116), step (:181) and close "
                "(basic_magbot_env.py:358)",
                "rendering is not served: env_kwargs render_mode None builds no viewer "
                "(state_based_push_box_env.py:94; basic_magbot_env.py:313-314), and cap.world.render.v1 is unbound",
                "the source states no wall-clock duration for a step or reset, so no wall-clock timing is claimed",
                "no determinism claim: reset(seed) seeds gymnasium's np_random and rng_noise "
                "(basic_single_agent_env.py:134-140) and the RNG draws are seeded, but the Gymnasium bridge's state "
                "hash includes an incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and "
                ":1862), so successive seeded resets of one endpoint do not produce identical state hashes; the "
                "source states no bit-exact replay guarantee for the MuJoCo solver, and no trajectory was repeated "
                "here",
                "no physical MagBot was modelled or compared with this simulator: F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
