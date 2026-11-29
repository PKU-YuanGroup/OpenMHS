"""OpenMHS driver for gh.farama-foundation/metaworld: the assembly-v3 Sawyer task (a Gymnasium family driver).

A ``GymnasiumDriver`` is configuration only: ``env_id`` names a registered environment and the bridge derives the
contract from the environment's spaces.  This package serves one Meta-World task, ``assembly-v3``
(``SawyerNutAssemblyEnvV3``), through the single-environment registration ``Meta-World/goal_observable``
(metaworld/__init__.py:696-706); the environment is built with ``env_kwargs`` naming the task and its construction
seed.  The bridge publishes ``cap.world.step.v1`` (a 4-element Box action in ``{-1, 1}``), ``cap.world.reset.v1``
and ``cap.world.seed.v1``.  The device is simulated (R0): no hardware backend exists and no operator-required bound is
declared.

The gate does not install metaworld, MuJoCo or numpy (metaworld/pyproject.toml), and package code never imports the
clone.  The ``fake`` backend is therefore a pure-Python stand-in for the upstream class (see fake.py); a backend
name that ``backends`` does not list (``sim``) is served by importing ``env_module = "metaworld"`` -- whose module
body calls ``register_mw_envs()`` (metaworld/__init__.py:823) and so registers ``Meta-World/goal_observable``
(metaworld/__init__.py:696-706) -- and then ``gymnasium.make(env_id, **env_kwargs)`` through
``GymnasiumDriver.open_native``.  That path was not run here.

``fidelity`` is the fake backend's contract (F0: a pure-Python kinematic stand-in, no MuJoCo).
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1: the MuJoCo model stepped through
``gymnasium.envs.mujoco.MujocoEnv``).  Every value cites a line of the clone at the pinned commit
(c0dafaf1557f31cad3b96ba2b62462f45638f5a5), or says in ``gaps`` where the upstream states nothing.  This package
is model-authored and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "metaworld/envs/sawyer_assembly_peg_v3.py"
BASE = "metaworld/sawyer_xyz_env.py"
SCENE = "metaworld/assets/scene/basic_scene.xml"
INIT = "metaworld/__init__.py"
DICT = "metaworld/env_dict.py"


class MetaWorldAssembly(GymnasiumDriver):
    device_id = "metaworld-assembly-v3"
    env_id = "Meta-World/goal_observable"
    env_module = "metaworld"  # importing it runs register_mw_envs() (metaworld/__init__.py:823)
    env_kwargs = {"env_name": "assembly-v3", "seed": 0}
    seed = 0
    native = "metaworld.envs.sawyer_assembly_peg_v3:SawyerNutAssemblyEnvV3"
    backends = {"fake": ".fake:FakeSawyerNutAssemblyEnvV3"}
    action_space_ref = f"{BASE}:239-243"
    display_name = "Meta-World assembly-v3 (Sawyer nut assembly, simulated)"
    vendor, model = "Farama Foundation", "Meta-World assembly-v3"
    tags = ["metaworld", "assembly-v3", "sawyer", "robotics", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The action space is a 4-element Box with each element from -1 to +1", source="upstream_code",
             ref=f"{BASE}:239-243"),
        Fact("step() requires a 4-element action, applies its first three elements through set_xyz_action and the "
             "last element through do_simulation", source="upstream_code", ref=f"{BASE}:580-596"),
        Fact("set_xyz_action clips every axis to [-1, 1] and multiplies it by action_scale before moving the mocap "
             "body", source="upstream_code", ref=f"{BASE}:320-336"),
        Fact("action_scale is 1.0 / 100 by default", source="upstream_code", ref=f"{BASE}:175-183"),
        Fact("The observation is one flat 39-element array that concatenates the current state, the previous state "
             "and the goal position", source="upstream_code", ref=f"{BASE}:513-527"),
        Fact("The 18-element current state is the hand position (3), the gripper distance clipped to 0..1 and 14 "
             "padded object values", source="upstream_code", ref=f"{BASE}:475-511"),
        Fact("step() returns (observation, reward, terminated, truncated, info), terminated is always False and "
             "truncated becomes True at curr_path_length == max_path_length", source="upstream_code",
             ref=f"{BASE}:631-642"),
        Fact("max_path_length is 500 steps by default", source="upstream_code", ref=f"{BASE}:153-154"),
        Fact("frame_skip is 5 by default", source="upstream_code", ref=f"{BASE}:175-183"),
        Fact("step() advances self.frame_skip MuJoCo frames per environment step", source="upstream_code",
             ref=f"{BASE}:591-596"),
        Fact("The MuJoCo scene physics timestep is 0.0025 s", source="upstream_code", ref=f"{SCENE}:2"),
        Fact("SawyerXYZEnv.reset(seed, options) ignores both arguments and resets curr_path_length to 0",
             source="upstream_code", ref=f"{BASE}:664-682"),
        Fact("seed(seed) seeds np_random and the action, observation and goal spaces", source="upstream_code",
             ref=f"{BASE}:275-290"),
        Fact("Meta-World/goal_observable is registered with an entry_point that selects the observable-goal class "
             "for env_name and passes seed=seed", source="upstream_code", ref=f"{INIT}:696-706"),
        Fact("Importing metaworld calls register_mw_envs() at module level, so the id is registered only after "
             "that import", source="upstream_code", ref=f"{INIT}:823"),
        Fact("assembly-v3 maps to SawyerNutAssemblyEnvV3", source="upstream_code", ref=f"{DICT}:26-27"),
        Fact("The goal_observable constructor seeds numpy before construction and calls env.seed(seed) after the "
             "first reset when a seed is given", source="upstream_code", ref=f"{DICT}:184-199"),
        Fact("reward_function_version is v2 by default", source="upstream_code", ref=f"{ENV}:19-24"),
        Fact("A successful assembly scores a reward of 10.0", source="upstream_code", ref=f"{ENV}:196-228"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").
    #: ``backends["fake"]`` is this package's pure-Python kinematic stand-in (fake.py), not MuJoCo: it translates
    #: the hand and never calls ``mujoco.mj_step``.  The real step is ``SawyerXYZEnv.step`` ->
    #: ``do_simulation`` (metaworld/sawyer_xyz_env.py:595), inherited from gymnasium.envs.mujoco.MujocoEnv
    #: (metaworld/sawyer_xyz_env.py:13 and :25).  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeSawyerNutAssemblyEnvV3 (pure-Python kinematic stand-in, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "fake.py draws no random numbers: reset restores its fixed start (fake.py:69-77) and step "
                     "applies the same kinematic hand translation to the same action sequence (fake.py:79-94), so "
                     "a run repeats exactly. It ignores reset's seed like upstream SawyerXYZEnv.reset "
                     "(metaworld/sawyer_xyz_env.py:664-682) and never reseeds, so cap.world.seed.v1 records a value "
                     "but cannot change the fake.",
        },
        # fake.py copies the scene's 2.5 ms physics timestep (metaworld/assets/scene/basic_scene.xml:2) and
        # frame_skip 5 (metaworld/sawyer_xyz_env.py:175-183, :595); it advances no physics, so this is the
        # copied step unit, not a fake integration step.
        "timestep_ms": 2.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure-Python kinematic stand-in with no MuJoCo dynamics, contacts, "
            "rigid-body integration, gripper or object motion; it translates the hand by action_scale and clips it "
            "to the task's hand bounds (fake.py:79-94) and returns the declared 39-element observation",
            "timestep_ms 2.5 copies the scene physics timestep (metaworld/assets/scene/basic_scene.xml:2) and "
            "frame_skip 5 (metaworld/sawyer_xyz_env.py:175-183, :595) without integrating physics; one fake step is "
            "one 12.5 ms control period, and the copied number is not a validated fake integration step",
            "no wall-clock pacing: realtime_factor 0; only commands advance the fake's tick count",
            "reset ignores its seed like upstream SawyerXYZEnv.reset (metaworld/sawyer_xyz_env.py:664-682), so the "
            "fake is repeatable without a seed but cap.world.seed.v1 cannot reseed it",
            "snapshot_restore is false: the fake has no get_state/set_state pair or checkpoint profile",
            "the fake was not compared with the upstream environment (metaworld, MuJoCo and numpy are not installed "
            "where the gate runs) or with a physical device; no hardware counterpart was measured",
        ],
    }
    #: The real simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  ``sim`` is not in ``backends``, so ``GymnasiumDriver.open_native``
    #: imports ``env_module`` and builds ``gymnasium.make("Meta-World/goal_observable", env_name="assembly-v3",
    #: seed=0)``, which returns the observable-goal subclass of ``SawyerNutAssemblyEnvV3``.  Its step is
    #: ``SawyerXYZEnv.step`` (metaworld/sawyer_xyz_env.py:580-642) -> ``do_simulation`` (:595) inherited from
    #: gymnasium.envs.mujoco.MujocoEnv (:13 and :25), which integrates the MuJoCo model with ``mj_step``.
    #: Every value cites the upstream line that states it; where the clone states nothing, the gaps say so.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo: the module imports mujoco (metaworld/sawyer_xyz_env.py:10), SawyerMocapBase is
            # gymnasium.envs.mujoco.MujocoEnv (:13 and :25), and step calls its do_simulation (:595). The
            # mj_step call itself is inside the installed gymnasium package, not a line of this clone.
            "engine": "mujoco:gymnasium.envs.mujoco.MujocoEnv",
            # F1: SawyerNutAssemblyEnvV3 loads sawyer_assembly_peg.xml
            # (metaworld/envs/sawyer_assembly_peg_v3.py:66-67), which includes basic_scene.xml
            # (metaworld/assets/sawyer_xyz/sawyer_assembly_peg.xml:3), and MuJoCo integrates its rigid bodies and
            # contacts through step/do_simulation (metaworld/sawyer_xyz_env.py:595). The model declares only the
            # gripper's two position servos (sawyer_assembly_peg.xml:22-25) and no sensor or noise model, so F2
            # is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "No whole-path determinism claim. Meta-World/goal_observable passes env_kwargs seed 0 to "
                         "the observable-goal wrapper (metaworld/__init__.py:696-706). The wrapper seeds global "
                         "numpy before construction and calls env.seed(seed) after the first reset "
                         "(metaworld/env_dict.py:184-199); the first reset draws the task start from global numpy "
                         "(metaworld/sawyer_xyz_env.py:711-719), while env.seed() seeds np_random and the spaces "
                         "(metaworld/sawyer_xyz_env.py:275-290) and _get_state_rand_vec uses np_random only when "
                         "seeded_rand_vec is true, which is False by default (:202, :702-710). The wrapper then "
                         "sets _freeze_rand_vec=True (metaworld/env_dict.py:196), so later resets reuse "
                         "_last_rand_vec. SawyerXYZEnv.reset ignores its seed and options "
                         "(metaworld/sawyer_xyz_env.py:664-682), so cap.world.seed.v1 and the seed of "
                         "cap.world.reset.v1 are recorded by the bridge but cannot reseed the environment; the "
                         "construction seed is the only seed control. No determinism test was run, and the MHS "
                         "Gymnasium bridge's state_hash includes the tick and an incrementing episode counter, so "
                         "successive resets of one endpoint do not compare even when the native trajectory repeats.",
            },
            # The scene's <option timestep='0.0025'> is the MuJoCo physics step
            # (metaworld/assets/scene/basic_scene.xml:2); step() calls do_simulation with n_frames=frame_skip
            # (metaworld/sawyer_xyz_env.py:177 and :595), so one cap.world.step.v1 tick is a 12.5 ms control
            # period (FID-015).
            "timestep_ms": 2.5,
            # step() calls do_simulation and the clone has no sleep or wall-clock pacing; the clone states no
            # realtime factor, so 0 declares that the served simulator is not paced.
            "realtime_factor": 0,
            # Simulated time advances only inside do_simulation (metaworld/sawyer_xyz_env.py:595); the clone
            # states no separate clock.
            "clock": "lockstep",
            # reset() sets curr_path_length=0, runs reset_model() and super().reset()
            # (metaworld/sawyer_xyz_env.py:664-682); the served reset restores the full task state.
            "reset": "full",
            # No checkpoint profile is configured, and the upstream exposes get_env_state/set_env_state
            # (metaworld/sawyer_xyz_env.py:87-107), not the bridge's JSON checkpoint pair.
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics only: MuJoCo integrates the task's rigid bodies and contacts, including "
                "the free RoundNut and the assembly peg; the model declares only the gripper's two position "
                "servos (metaworld/assets/sawyer_xyz/sawyer_assembly_peg.xml:10-25) and no sensor or noise model, "
                "so F2 is not claimed",
                "the physics timestep is 2.5 ms (metaworld/assets/scene/basic_scene.xml:2) but step() advances "
                "frame_skip=5 frames (metaworld/sawyer_xyz_env.py:175-183 and :595), so one cap.world.step.v1 tick "
                "is a 12.5 ms control period; timestep_ms names the physics timestep (FID-015)",
                "no wall-clock pacing: the clone states no realtime factor and step() calls no sleep; "
                "realtime_factor 0 and clock lockstep are the served deployment, not an upstream constant",
                "reset ignores its seed argument (metaworld/sawyer_xyz_env.py:664-682), so cap.world.seed.v1 and "
                "the seed of cap.world.reset.v1 are recorded but do not reseed the environment; only the "
                "construction seed controls the task's random start (metaworld/env_dict.py:184-199)",
                "snapshot_restore is false: no checkpoint profile is configured and the upstream exposes "
                "get_env_state/set_env_state (metaworld/sawyer_xyz_env.py:87-107), not the bridge's JSON checkpoint "
                "pair",
                "the engine step is the installed gymnasium.envs.mujoco.MujocoEnv.do_simulation "
                "(metaworld/sawyer_xyz_env.py:13, :25 and :595), not a line of this clone, so the exact mj_step "
                "call cannot be cited from the pin",
                "no specific physical Sawyer arm or assembly task was compared with the model, and no hardware "
                "counterpart was measured",
            ],
        },
    }
