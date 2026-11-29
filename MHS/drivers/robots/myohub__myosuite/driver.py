"""OpenMHS driver for gh.myohub/myosuite: the Baoding challenge environment (a Gymnasium family driver).

The card's entry symbol used here is ``myosuite.envs.myo.tasks.challenge.baoding:BaodingEnv``, the class behind the
registered ``myoChallengeBaodingP1-v1`` environment.  A GymnasiumDriver is configuration only: ``env_id`` names the
environment and the bridge derives the action and observation contract from the environment's spaces.  The action
space is a normalized Box with one value per muscle actuator, so ``cap.world.step.v1`` takes ``{ticks, action}`` with
``action = {values: [...]}``; ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.
The device is simulated (R0): there is no hardware backend, no path to a physical e-stop and no operator-required
limit.

The gate cannot import MyoSuite, MuJoCo, gymnasium or numpy (see fake.py), so the ``fake`` backend is the package's own
kinematic stand-in for ``BaodingEnv``.  A backend name that ``backends`` does not list (``sim``) is served by
``gymnasium.make("myoChallengeBaodingP1-v1")`` (GymnasiumDriver.open_native) after the bridge imports ``env_module``.
Importing ``myosuite.envs.myo.tasks.challenge`` runs the module-level ``_reg`` call that registers
``myoChallengeBaodingP1-v1`` (``myosuite/envs/myo/tasks/challenge/__init__.py:500-511``); ``register_env`` then calls
``gymnasium.register`` (``myosuite/core/registry.py:146``).  Importing the package does the same thing:
``register_all_envs`` imports that module (``myosuite/__init__.py:83``, called at ``myosuite/__init__.py:123``).  That
path needs the upstream package and its MuJoCo assets and was not run here.

The class-level ``fidelity`` describes the fake backend (spec 05-fidelity FID-002): it is F0, a kinematic stand-in
with no dynamics, and its gaps say so.  ``fidelity_by_backend["sim"]`` is the real simulator's own contract: MuJoCo
rigid-body dynamics with contacts and the hand's muscle actuators (F1).  Every fidelity value cites a line of the
clone at the pinned commit.  This package is model-authored and unreviewed: the acceptance gate checks the fake
backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

BAODING = "myosuite/envs/myo/tasks/challenge/baoding.py"
GYM_ENV = "myosuite/envs/gymnasium_env.py"
REGISTRY = "myosuite/envs/myo/tasks/challenge/__init__.py"
MODEL = "myosuite/envs/myo/assets/hand/myohand_baoding.xml"
HAND_ASSETS = "myosuite/envs/myo/assets/hand/assets/myohand_assets.xml"


class Baoding(GymnasiumDriver):
    device_id = "myosuite-baoding"
    env_id = "myoChallengeBaodingP1-v1"
    #: Importing the challenge package runs _reg(...) at module scope (challenge/__init__.py:500-511), which
    #: calls register_env and then gymnasium.register (myosuite/core/registry.py:146) for this id.
    env_module = "myosuite.envs.myo.tasks.challenge"
    native = "myosuite.envs.myo.tasks.challenge.baoding:BaodingEnv"
    backends = {"fake": ".fake:FakeBaodingEnv"}
    display_name = "MyoSuite Baoding balls (myoChallengeBaodingP1-v1)"
    vendor, model = "MyoHub", "myoChallengeBaodingP1-v1"
    tags = ["baoding", "musculoskeletal", "reinforcement-learning", "simulation", "gymnasium", "myosuite"]
    facts = [
        Fact("Importing myosuite.envs.myo.tasks.challenge runs the module-level _reg call that registers "
             "myoChallengeBaodingP1-v1; register_env then calls gymnasium.register",
             source="upstream_code", ref=f"{REGISTRY}:500"),
        Fact("register_env passes the id, entry point and step limit to gymnasium.register",
             source="upstream_code", ref="myosuite/core/registry.py:146"),
        Fact("myoChallengeBaodingP1-v1 is registered with entry point BaodingEnv, model hand/myohand_baoding.xml "
             "and max_episode_steps=200", source="upstream_code", ref=f"{REGISTRY}:501-505"),
        Fact("The normalized action space is a symmetric Box from -ones to +ones with one value per actuator",
             source="upstream_code", ref=f"{BAODING}:202-209"),
        Fact("The default observation keys are hand_pos, object1_pos, object1_velp, object2_pos, object2_velp, "
             "target1_pos, target2_pos, target1_err and target2_err", source="upstream_code",
             ref=f"{BAODING}:66-75"),
        Fact("act (the muscle activations) is appended to the observation when the model has muscle actuators",
             source="upstream_code", ref=f"{BAODING}:197-200"),
        Fact("hand_pos is qpos[:-14], the hand coordinates before the two balls' free joints; the ball velocities are "
             "qvel[-12:-9] and qvel[-6:-3] times the control timestep", source="upstream_code",
             ref=f"{BAODING}:279-283"),
        Fact("target1_err and target2_err are the target position minus the ball position", source="upstream_code",
             ref=f"{BAODING}:288-289"),
        Fact("The observation space is an unbounded Box: the observations are physical quantities with no common "
             "bound and are not clipped", source="upstream_code", ref=f"{GYM_ENV}:466-479"),
        Fact("step returns the Gymnasium five-tuple and always passes False for truncated; the TimeLimit wrapper "
             "owns the step limit", source="upstream_code", ref=f"{GYM_ENV}:535-542"),
        Fact("reset restores qpos and qvel from the initial state and returns the observation",
             source="upstream_code", ref=f"{BAODING}:505-515"),
        Fact("The episode is done when a ball's height is below the constructor option drop_th",
             source="upstream_code", ref=f"{BAODING}:313-327"),
        Fact("The MuJoCo model timestep is 0.0025 s", source="upstream_code", ref=f"{MODEL}:14"),
        Fact("The control timestep is the model timestep times frame_skip", source="upstream_code",
             ref=f"{BAODING}:141"),
        Fact("The baoding scene adds one free joint for each of the two balls, after the hand body",
             source="upstream_code", ref=f"{MODEL}:22-31"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop the runtime latches and refuses step and reset "
                  "until mhs.safety.reset clears it; the last observation stays readable and no native stop exists "
                  "because the device is simulated")
    #: The fake backend's contract (spec 05-fidelity section 2).  The bridge derives the engine, the determinism
    #: kind, the lockstep clock and the step time from the environment; the override states the kinematic F0 model
    #: of this package and records what it does not model.  The sim backend is a different implementation and
    #: publishes its own contract below; the two are deliberately not the same.
    fidelity = {
        "engine": "analytic:myosuite-baoding-stand-in",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's initial ball offset and its later steps are "
                     "a deterministic function of the action; the fake uses Python's random.Random, not the upstream "
                     "environment's numpy generator, so a seed does not give the same trajectory on both",
        },
        "timestep_ms": 25.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no dynamics: the fake backend is a kinematic stand-in that moves two ball coordinates by a fixed "
            "placeholder response; no MuJoCo integration, contacts, tendons, muscles or actuator forces are modelled",
            "the observation vector has the real shape (hand coordinates, two ball positions and velocities, two "
            "target positions and errors, muscle activations) but placeholder values; it is not comparable with a "
            "MyoSuite rollout",
            "the nominal control interval is 25 ms (model timestep 0.0025 s times frame_skip 10); a deployment that "
            "overrides frame_skip changes it",
            "the fake was never compared with the upstream environment; MyoSuite, MuJoCo and gymnasium were not "
            "importable where the gate ran",
            "the sim backend is the separate real implementation: gymnasium.make builds the registered MyoSuite "
            "environment in MuJoCo, not this stand-in, and publishes its own contract in fidelity_by_backend['sim']",
            "no rendering and no snapshot or restore: the bridge leaves cap.world.render.v1 unbound and the fake "
            "exposes no get_state or set_state",
        ],
    }
    #: The real simulator's own contract, for the ``sim`` backend that ``gymnasium.make`` builds after importing
    #: ``env_module``.  It does not inherit the fake contract above: the two are different implementations.  Native
    #: values cite a line of the clone at the pinned commit (2d08f42dfec85278566c95b1d09f5bd67662b3d6); the
    #: determinism limitation cites the SDK Gymnasium bridge that serves the backend.
    fidelity_by_backend = {
        "sim": {
            # myosuite/envs/myo/tasks/challenge/baoding.py:12 imports mujoco, :139 builds the model, and
            # myosuite/envs/gymnasium_env.py:510 advances it with mujoco.mj_step.  The engine by its real name is
            # MuJoCo.
            "engine": "mujoco",
            # F1: mj_step integrates the hand and the two free-joint balls with rigid contacts, and the hand's 39
            # actuators are MuJoCo muscle actuators (myosuite/envs/myo/assets/hand/assets/myohand_assets.xml:499-538).
            # No sensor or noise model is active, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                # baoding.py:502 calls gymnasium.Env.reset(self, seed=seed); :509 passes the seeded np_random to
                # reset_task, which draws at :348-415.  The registered P1 passes fixed goal ranges and no object
                # mass/size/friction range (challenge/__init__.py:504-510; baoding.py:99-101), so the served draws
                # are constant.  cap.world.seed.v1 stores the seed for the next reset
                # (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436 and :1796-1802), so seed_control is parameter.
                # No seeded MHS determinism is claimed: the Gymnasium bridge state hash includes the episode counter
                # (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), which reset increments (:1862), so successive
                # resets of one endpoint with the same seed do not produce identical state hashes.
                "notes": f"reset(seed) calls gymnasium.Env.reset(self, seed=seed) ({BAODING}:502), and reset_task "
                         f"draws from that seeded np_random ({BAODING}:509 and :348-415); the registered P1 passes "
                         f"fixed goal ranges and no object mass, size or friction range ({REGISTRY}:504-510; "
                         f"{BAODING}:99-101), so those draws are constant.  cap.world.seed.v1 stores the seed for "
                         "the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436 and :1796-1802), so "
                         "seed_control is parameter.  No seeded MHS determinism is claimed: the "
                         "Gymnasium bridge state hash includes the episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), which reset increments (:1862), so "
                         "successive resets of one endpoint with the same seed do not produce identical state "
                         "hashes.",
            },
            # The integrator step is model.opt.timestep = 0.0025 s (MODEL:14); baoding.py:141 computes
            # _ctrl_dt = model.opt.timestep * frame_skip, and frame_skip defaults to 10 (baoding.py:93) because the
            # P1 registration passes none (REGISTRY:504-510).  gymnasium_env.py:509-510 runs frame_skip mj_step
            # substeps per environment step, so the physics step is 2.5 ms and the control period is 25 ms
            # (stated in the gaps below).
            "timestep_ms": 2.5,
            # Step calls mujoco.mj_step synchronously (myosuite/envs/gymnasium_env.py:510); the environment never
            # sleeps or paces to a wall clock.
            "realtime_factor": 0,
            # Only a command advances data.time, through mj_step (baoding.py:456, gymnasium_env.py:510); there is no
            # background simulator thread.
            "clock": "lockstep",
            # reset calls mj_resetData and restores the initial qpos and qvel (baoding.py:505-507).
            "reset": "full",
            # The served environment defines step (baoding.py:438), reset (baoding.py:485) and close
            # (gymnasium_env.py:594), not a get_state; the driver declares no checkpoint_by_backend, so the bridge
            # serves no protocol snapshot or restore.
            "snapshot_restore": False,
            "gaps": [
                f"contacts are MuJoCo rigid contacts: the two balls are rigid spheres with condim 4 ({MODEL}:23-31) "
                "and the hand is the fixed musculoskeletal model; soft-tissue and skin deformation, adhesion, wear "
                "and contact parameters calibrated against a human hand are not modelled",
                f"the 39 hand actuators are MuJoCo muscle actuators ({HAND_ASSETS}:499-538) driven through the "
                f"sigmoid activation map ({BAODING}:251-254); the muscle model is not validated against a measured "
                "human hand, and the registered myoChallengeBaodingP1-v1 adds no noise, fatigue or sarcopenia "
                f"wrapper ({REGISTRY}:25-47 and :500-511)",
                f"no sensor or noise model: the observations are MuJoCo state quantities read directly ({BAODING}:"
                "277-289) with no observation noise, delay or sensor calibration, so F2 is not claimed",
                "no physical device was compared: the hand and ball model is a biomechanical simulation, not a "
                "validated hardware twin, so F3 is not claimed",
                f"no wall-clock pacing: step calls mujoco.mj_step synchronously and never sleeps ({GYM_ENV}:510), "
                "so realtime_factor is 0; the upstream states no realtime factor and no wall-clock duration for a "
                "step",
                f"timestep_ms 2.5 is the MuJoCo physics integration step (model.opt.timestep 0.0025 s at "
                f"{MODEL}:14); the served registration passes no frame_skip ({REGISTRY}:504-510), so BaodingEnv's "
                f"default frame_skip 10 ({BAODING}:93) applies and one environment step calls mj_step(model, data, "
                f"10) ({GYM_ENV}:509-510), a 25 ms control period (model timestep times frame_skip at "
                f"{BAODING}:141).  The driver declares no timing_by_backend physics-tick accounting, so "
                "cap.world.step.v1 ticks are control steps, not the 2.5 ms physics step that timestep_ms names",
                f"snapshot and restore are not offered: the environment has no get_state; set_state ({GYM_ENV}:"
                "639-653) only writes qpos and qvel, and the driver declares no checkpoint_by_backend",
            ],
        },
    }
