"""OpenMHS driver for gh.erwincoumans/tiny-differentiable-simulator: the CartpolePyTinyDiffSim-v0 environment.

A GymnasiumDriver for the legacy Gym environment ``tds_environments.cartpole_tds_env:CartpolePyTinyDiffSim``, a
wrapper around ``pytinydiffsim.CartpoleEnv``.  The bridge derives the whole contract from the environment's spaces:
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action`` ``{values: [force]}`` bounded element by element by
the one-dimensional ``Box(-10, 10)``, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The fake backend never imports the upstream package: the wrapper imports the compiled extension ``pytinydiffsim``, the
legacy ``gym`` package and ``numpy`` (python/tds_environments/cartpole_tds_env.py:2-6).  Package code never imports the
clone, so the ``fake`` backend is this package's own pure Python cart-pole (fake.py).  A backend name that ``backends``
does not list (``sim``) is served by ``gym.make(env_id)`` through GymnasiumDriver.open_native: ``env_module`` names
``tds_environments``, whose import runs the registration at python/tds_environments/__init__.py:1-17, and the bridge
then makes the id in the registry that holds it (the legacy ``gym`` registry here).  That path needs the compiled
extension and the legacy ``gym`` distribution the clone imports but does not declare (setup.py:291-293).
``gym==0.23.1`` supplies the legacy registry's ``env_specs`` attribute that the registration helper reads
(python/tds_environments/__init__.py:6).  It was not run here.

The class-level ``fidelity`` is the fake backend's contract (spec 05-fidelity FID-002): ``fake.py`` is an analytic
stand-in, so it is F0.  ``fidelity_by_backend["sim"]`` is the real simulator's contract: the registered legacy Gym
environment wraps ``pytinydiffsim.CartpoleEnv``, whose step runs the TDS ``forward_dynamics`` and
``integrate_euler``.  Every constant and rule cites a line of the clone at the pinned commit
(8381b8c9ad7f0a959548e4982eb8a63431a842d2).  This package is model-authored and unreviewed; the local check is on
the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVFILE = "python/tds_environments/cartpole_tds_env.py"
REGISTRY = "python/tds_environments/__init__.py"
CXX = "examples/environments/cartpole_environment2.h"
URDF = "examples/environments/cartpole_urdf.h"


class CartpoleTinyDiffSim(GymnasiumDriver):
    device_id = "cartpole-tds"
    env_id = "CartpolePyTinyDiffSim-v0"
    env_module = "tds_environments"    # importing it runs register(...) at python/tds_environments/__init__.py:1-17
    native = "tds_environments.cartpole_tds_env:CartpolePyTinyDiffSim"
    backends = {"fake": ".fake:FakeCartpolePyTinyDiffSim"}
    display_name = "Tiny Differentiable Simulator CartPole (CartpolePyTinyDiffSim-v0)"
    vendor, model = "Erwin Coumans", "Tiny Differentiable Simulator"
    tags = ["cartpole", "tds", "differentiable-simulation", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("CartpolePyTinyDiffSim is registered as CartpolePyTinyDiffSim-v0 with entry point "
             "tds_environments.cartpole_tds_env:CartpolePyTinyDiffSim and max_episode_steps 200",
             source="upstream_code", ref=f"{REGISTRY}:12-17"),
        Fact("Importing tds_environments runs its module-level register(...) call, so CartpolePyTinyDiffSim-v0 is "
             "in the legacy gym registry after the import", source="upstream_code", ref=f"{REGISTRY}:1-17"),
        Fact("The wrapper imports the legacy gym package, its spaces and gym.utils.seeding, and subclasses gym.Env",
             source="upstream_code", ref=f"{ENVFILE}:2-9"),
        Fact("The wrapper creates pytinydiffsim.CartpoleEnv", source="upstream_code", ref=f"{ENVFILE}:14"),
        Fact("The action space is a one-dimensional Box bounded by +-force_mag, and force_mag is 10",
             source="upstream_code", ref=f"{ENVFILE}:30-35"),
        Fact("x_threshold is 0.4 and theta_threshold_radians is 12 degrees; the observation space is a four-element "
             "Box with high [x_threshold*2, float32 max, theta_threshold*2, float32 max]",
             source="upstream_code", ref=f"{ENVFILE}:19-28"),
        Fact("step passes action[0] to the wrapped environment and returns the legacy four-value (observation, "
             "reward, done, info) tuple with reward 1.0 and the done flag", source="upstream_code",
             ref=f"{ENVFILE}:65-73"),
        Fact("reset takes no seed argument and returns the wrapped environment's reset state as the observation",
             source="upstream_code", ref=f"{ENVFILE}:75-79"),
        Fact("seed masks the seed to 32 bits, seeds the wrapped environment and returns [seed]",
             source="upstream_code", ref=f"{ENVFILE}:49-55"),
        Fact("The compiled step2 returns the observation in [q0, q1, qd0, qd1] order when COMPATIBILITY is not "
             "defined", source="upstream_code", ref=f"{CXX}:221-242"),
        Fact("A reset draws every state value uniformly from -0.05 to 0.05 with std::rand",
             source="upstream_code", ref=f"{CXX}:182-192"),
        Fact("The seed method calls std::srand(s) for the wrapped environment",
             source="upstream_code", ref=f"{CXX}:216-219"),
        Fact("The simulation timestep is 1/60 s", source="upstream_code", ref=f"{CXX}:27"),
        Fact("The world gravity is (0, 0, -10)", source="upstream_code", ref=f"{CXX}:37"),
        Fact("The constructor sets action_high_ = 10 and action_low_ = -action_high_",
             source="upstream_code", ref=f"{CXX}:172-173"),
        Fact("The C++ step clips the action to action_low_ and action_high_",
             source="upstream_code", ref=f"{CXX}:285-291"),
        Fact("The C++ step sets reward 1 and done when the cart position is beyond +-0.4 or the pole angle is "
             "beyond +-12 degrees", source="upstream_code", ref=f"{CXX}:298-307"),
        Fact("The cart has mass 1 and the pole has mass 0.1 with its inertial origin at 0.5 m",
             source="upstream_code", ref=f"{URDF}:38-65"),
        Fact("The pole is a 1.0 m box with iyy 0.00835", source="upstream_code", ref=f"{URDF}:52-65"),
    ]
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (spec 05-fidelity section 2).  ``fake.py`` integrates a standard analytic
    #: cart-pole with the URDF masses and the clone's 1/60 s timestep (examples/environments/cartpole_environment2.h:27);
    #: it never calls the upstream's own step, so the level is F0 (the authoring guide: a stand-in is F0 unless it
    #: integrates the upstream's own dynamics).  The real simulator's contract is ``fidelity_by_backend["sim"]``.
    fidelity = {
        "engine": "analytic:FakeCartpolePyTinyDiffSim (standard cart-pole equations, no TDS)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset draws the four state values from Python's random.Random, seeded by "
                     "reset(seed) or the pending seed that cap.world.seed.v1 records for the next reset, so one fake "
                     "seed repeats the fake's trajectory. The upstream simulator seeds C++ std::rand with std::srand "
                     "(examples/environments/cartpole_environment2.h:216-219) and draws the reset state with std::rand "
                     "(examples/environments/cartpole_environment2.h:182-192), so one seed does not repeat the same "
                     "trajectory on the two implementations",
        },
        # The fake copies dt 1/60 s (examples/environments/cartpole_environment2.h:27) as a placeholder.
        "timestep_ms": 1000.0 / 60.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of the TDS dynamics: the fake integrates a standard analytic cart-pole with the URDF masses "
            "(placeholder equations in fake.py), not tds::forward_dynamics and tds::integrate_euler "
            "(examples/environments/cartpole_environment2.h:86-93) or the parsed URDF multibody "
            "(examples/environments/cartpole_environment2.h:46-53); its forces and trajectories are not the "
            "simulator's, and it was never compared with the upstream engine",
            "the fake draws the initial state with Python's random.Random while upstream draws it from C++ std::rand "
            "(examples/environments/cartpole_environment2.h:182-192): one seed does not repeat the same trajectory "
            "on the two implementations",
            "observations are Python lists; upstream returns numpy arrays (python/tds_environments/cartpole_tds_env.py:73)",
            "the TimeLimit wrapper that gym.make adds for CartpolePyTinyDiffSim-v0 (max_episode_steps 200) is not "
            "reproduced: the fake reports terminated only from the environment's own x and theta thresholds",
            "no rendering and no snapshot/restore are offered: the fake has no renderer and the environment exposes "
            "no get_state/set_state",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the 1/60 s timestep only",
            "no physical device is modelled and the fake was never validated against one",
        ],
    }
    #: The sim backend's own contract.  ``GymnasiumDriver`` opens the registered legacy Gym environment
    #: (python/tds_environments/__init__.py:12-17); its wrapper creates ``pytinydiffsim.CartpoleEnv``
    #: (python/tds_environments/cartpole_tds_env.py:14) and each served step reaches ``step2``
    #: (python/pytinydiffsim.inl:1125-1126), which runs ``tds::forward_dynamics`` and ``tds::integrate_euler``
    #: on the parsed URDF multibody (examples/environments/cartpole_environment2.h:46-53, :86-93).
    #: engine: ``tds::forward_dynamics`` and ``tds::integrate_euler`` of the Tiny Differentiable Simulator.
    #: fidelity_level F1: one rigid-body multibody integrated from gravity
    #: (examples/environments/cartpole_environment2.h:37) and the applied force (:81-82); contact, actuator and
    #: sensor fidelity are gaps below, so F2 is not claimed.
    #: determinism none: the native path is seeded -- ``seed(s)`` calls ``std::srand(s)``
    #: (examples/environments/cartpole_environment2.h:216-219), ``reset`` draws every state value with
    #: ``std::rand`` (:182-192), the wrapper masks the seed to 32 bits
    #: (python/tds_environments/cartpole_tds_env.py:49-55) and the legacy Gym bridge calls that ``seed``,
    #: while ``step`` draws no random numbers (:80-93, :285-308).  No MHS determinism claim is made: the
    #: Gymnasium bridge's state hash includes the incrementing episode counter
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397, :1862), so successive resets of one endpoint can
    #: return different hashes for an identical native trajectory.
    #: timestep_ms: ``dt`` is 1/60 s (:27) and ``num_timesteps`` is 1 (:26), so one served tick integrates one
    #: 1/60 s physics step.
    #: realtime_factor 0: the step loop (:80-93) has no sleep and the source states no wall-clock pacing; the only
    #: frame-rate constant is render metadata (python/tds_environments/cartpole_tds_env.py:10) and the Gymnasium
    #: family does not pace either.
    #: clock lockstep: simulated time advances only when ``step`` is called (:80-93).
    #: reset full: the wrapper's reset (python/tds_environments/cartpole_tds_env.py:75-79) calls ``reset2``
    #: (python/pytinydiffsim.inl:1125), which replaces all four state values (:182-193).
    #: snapshot_restore false: the pybind class exposes reset, step, rollout, update_weights, seed,
    #: init_neural_network and policy (python/pytinydiffsim.inl:1123-1131) and the wrapper's close deletes the
    #: environment (python/tds_environments/cartpole_tds_env.py:144-146); there is no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "tds:Tiny Differentiable Simulator (tds::forward_dynamics + tds::integrate_euler)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the native path is seeded: seed(s) calls std::srand(s) on the wrapped CartpoleEnv "
                         "(examples/environments/cartpole_environment2.h:216-219) and reset draws every state value "
                         "with std::rand (examples/environments/cartpole_environment2.h:182-192); the wrapper masks "
                         "the seed to 32 bits (python/tds_environments/cartpole_tds_env.py:49-55), and the legacy Gym "
                         "bridge passes the reset seed through that seed method. step draws no random numbers "
                         "(examples/environments/cartpole_environment2.h:80-93 and :285-308), so the C++ trajectory "
                         "repeats from one seed on the same build. No MHS determinism claim is made: the Gymnasium "
                         "bridge's state hash includes the incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397, :1862), so successive resets of one "
                         "endpoint can return different hashes for the same native trajectory",
            },
            "timestep_ms": 1000.0 / 60.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact fidelity is not claimed: each step calls tds::forward_dynamics and tds::integrate_euler "
                "(examples/environments/cartpole_environment2.h:86-93) and no contact solver or world.step, so "
                "contacts between the cart, the pole and the slide bar are not simulated",
                "actuator fidelity is not claimed: the action is clipped to +-10 "
                "(examples/environments/cartpole_environment2.h:285-291) and written directly to mb_->tau_[0] "
                "(examples/environments/cartpole_environment2.h:81-82); there is no motor, servo or actuator "
                "dynamics, so F2 is not claimed",
                "sensor fidelity is not claimed: the observation is the exact multibody state copied after the step "
                "(examples/environments/cartpole_environment2.h:95-102; "
                "python/tds_environments/cartpole_tds_env.py:73), with no sensor model or measurement noise",
                "the wrapper's declared observation-space order is [x, x_dot, theta, theta_dot] "
                "(python/tds_environments/cartpole_tds_env.py:19-28), while the compiled step2 returns "
                "[q0, q1, qd0, qd1] (examples/environments/cartpole_environment2.h:221-242); the driver serves the "
                "returned order unchanged",
                "the 200-step episode limit is the gym TimeLimit wrapper's max_episode_steps 200 "
                "(python/tds_environments/__init__.py:12-17), not the CartpoleEnv's own done flag, which uses only "
                "the x and theta thresholds (examples/environments/cartpole_environment2.h:298-307)",
                "no snapshot or restore: the pybind class exposes reset, step, rollout, update_weights, seed, "
                "init_neural_network and policy (python/pytinydiffsim.inl:1123-1131) and the wrapper's close "
                "deletes the environment (python/tds_environments/cartpole_tds_env.py:144-146); there is no "
                "get_state/set_state",
                "no wall-clock pacing: realtime_factor 0; the step loop has no sleep "
                "(examples/environments/cartpole_environment2.h:80-93) and the only frame-rate constant is render "
                "metadata (python/tds_environments/cartpole_tds_env.py:10), not a wall-clock factor, so a served "
                "tick advances simulated time by 1/60 s only",
                "identical MHS state hashes across successive seeded resets are not established: the native reset "
                "is seeded (std::srand/std::rand, examples/environments/cartpole_environment2.h:216-219 and "
                ":182-192) and step draws no random numbers (:80-93, :285-308), but the Gymnasium bridge's state "
                "hash includes the incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397, "
                ":1862), so successive seeded resets of one endpoint can return different state hashes for an "
                "identical native trajectory",
                "no physical device is modelled and the simulator was never compared with one: F3 is not claimed",
            ],
        },
    }
