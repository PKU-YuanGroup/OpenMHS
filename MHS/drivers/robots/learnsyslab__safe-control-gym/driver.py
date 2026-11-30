"""OpenMHS driver for gh.learnsyslab/safe-control-gym: the CartPole environment (a Gymnasium family driver).

The upstream repository is a PyBullet/Gymnasium benchmark, not a hardware device.  ``GymnasiumDriver`` is configuration
only: ``env_id`` names the registered environment and the bridge derives the contract from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values: [force]}`` bounded by the one-dimensional
``Box(-10, 10)``, ``cap.world.reset.v1`` takes ``{seed}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated
(R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python CartPole in ``fake.py``; the class-level ``fidelity`` describes
that fake and is honestly F0 (it integrates a two-link approximation, not PyBullet's physics).  The ``sim`` backend is
``_build_sim_cartpole``: it imports ``safe_control_gym.envs`` (whose module body runs the upstream ``register`` call)
and calls the upstream registry's ``make('cartpole')``, which instantiates ``CartPole`` with its constructor defaults.
The upstream package registers only in its own ``Registry``, never with ``gymnasium.register``, so ``env_module`` and
``gymnasium.make`` cannot build the id; the factory is the package's published class, not a copy or a wrapper.

``fidelity_by_backend["sim"]`` is the real PyBullet environment's contract (PyBullet 3.2.7 for the recorded
deployment, F1 articulated cart-pole dynamics with an ideal slider force and no resolved body contacts, a 20 ms
physics step at the constructor defaults, where one control call integrates that one step, a seed-controlled native
reset but no determinism kind because the bridge's state hash counts episodes, DIRECT/headless, no snapshots).
The stock family publishes no operating notes for this untimed backend; the sim gaps carry the 1 x 20 ms
disclosure and say that the legacy episode limit can shorten a multi-tick request.
Every fact cites a line of the clone at the
pinned commit 6b5391d014f36fdfa0f9d22d92c77387e5274308.  This package is model-authored and unreviewed:
the fake is checked here (evidence contract_checked, never an MHS-Device level) and the orchestrator's
``--backend sim`` run is the check of the real environment; the upstream was not installed, imported or run here.
"""

from mhs.driver import Fact, GymnasiumDriver

CARTPOLE = "safe_control_gym/envs/gym_control/cartpole.py"
BENCHMARK = "safe_control_gym/envs/benchmark_env.py"
REGISTRATION = "safe_control_gym/envs/__init__.py"


def _build_sim_cartpole(**_options):
    """Build the registered ``CartPole`` for the ``sim`` backend through the upstream registry.

    ``safe_control_gym/envs/__init__.py:5-7`` calls ``register(idx='cartpole', entry_point=...CartPole, ...)``; the
    module-level ``registry`` (``registration.py:138-139``) is the upstream's own ``Registry``, not gymnasium's, so
    ``gymnasium.make`` cannot see the id and ``env_module`` has nothing to import it into.  Importing the package here
    runs that registration, then ``registration.make`` (``registration.py:123-125``) calls ``Spec.make``
    (``registration.py:61-69``), which loads the entry point and instantiates ``CartPole`` with the constructor
    defaults (no kwargs); ``BenchmarkEnv`` defaults ``gui=False`` and ``output_dir=os.getcwd()``
    (``benchmark_env.py:54-57``, ``:129-131``), and ``CartPole`` then connects PyBullet DIRECT
    (``cartpole.py:173-178``).  The returned object is the upstream instance; the import is inside the function so the
    fake backend never loads the clone.
    """
    import safe_control_gym.envs  # noqa: F401 - runs the register(...) call at envs/__init__.py:5-7
    from safe_control_gym.utils.registration import make

    return make("cartpole")


class CartPole(GymnasiumDriver):
    device_id = "cartpole"
    env_id = "cartpole"
    native = "safe_control_gym.envs.gym_control.cartpole:CartPole"
    #: ``fake`` is this package's pure Python stand-in.  ``sim`` is a callable, so the lock's string backends stay
    #: ``{"fake": ".fake:FakeCartPole"}`` (gate G2 compares only an all-string mapping); the callable imports the
    #: upstream package and calls its own registry factory, so the fake run never loads the clone.
    backends = {"fake": ".fake:FakeCartPole", "sim": _build_sim_cartpole}
    display_name = "Safe-Control-Gym CartPole (PyBullet)"
    vendor, model = "LearnSysLab", "safe-control-gym cartpole"
    tags = ["cartpole", "safe-control-gym", "pybullet", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The environment is registered under the id 'cartpole' with entry point "
             "'safe_control_gym.envs.gym_control.cartpole:CartPole'", source="upstream_code",
             ref=f"{REGISTRATION}:5-7"),
        Fact("Importing safe_control_gym runs the registrations: its __init__ imports safe_control_gym.envs, whose "
             "module body calls register(...)", source="upstream_code", ref="safe_control_gym/__init__.py:1-5"),
        Fact("register stores the Spec in the module-level Registry; make(idx) calls registry.make, which calls "
             "Spec.make", source="upstream_code", ref="safe_control_gym/utils/registration.py:85-89"),
        Fact("Spec.make loads the entry point and instantiates it with the kwargs it is given; make('cartpole') "
             "passes none", source="upstream_code", ref="safe_control_gym/utils/registration.py:61-69"),
        Fact("The module-level registry is the upstream's own Registry singleton, not gymnasium's registration table",
             source="upstream_code", ref="safe_control_gym/utils/registration.py:111-139"),
        Fact("BenchmarkEnv's constructor defaults gui to False", source="upstream_code",
             ref=f"{BENCHMARK}:54-57"),
        Fact("BenchmarkEnv uses os.getcwd() as output_dir when none is passed", source="upstream_code",
             ref=f"{BENCHMARK}:129-131"),
        Fact("CartPole connects PyBullet's DIRECT client when GUI is false and disables URDF file caching",
             source="upstream_code", ref=f"{CARTPOLE}:173-180"),
        Fact("CartPole.reset adds pybullet_data's data path to the PyBullet search path", source="upstream_code",
             ref=f"{CARTPOLE}:285"),
        Fact("CartPole.reset writes the randomized URDF into output_dir, loads it and removes it", source="upstream_code",
             ref=f"{CARTPOLE}:298-306"),
        Fact("The package declares python ^3.10 and its dependency ranges in [tool.poetry.dependencies]",
             source="upstream_code", ref="pyproject.toml:8-34"),
        Fact("pyproject.toml selects the poetry.core.masonry.api build backend", source="upstream_code",
             ref="pyproject.toml:38-40"),
        Fact("The README installs the repository with pip install -e . and says to install libgmp-dev for pycddlib",
             source="vendor_doc", ref="README.md:57-76"),
        Fact("CartPole extends BenchmarkEnv, the benchmark's base gymnasium environment", source="upstream_code",
             ref=f"{CARTPOLE}:29"),
        Fact("CartPole is a physics-based environment that uses PyBullet", source="upstream_code", ref=f"{CARTPOLE}:1-8"),
        Fact("The action space is a one-element Box with low -10 and high 10; the physical action bounds are also "
             "-10 and 10 and the action unit is N unless normalized_rl_action_space is set", source="upstream_code",
             ref=f"{CARTPOLE}:439-447"),
        Fact("A control action is denormalized when needed, disturbed, and clipped to the physical action bounds "
             "before it is applied", source="upstream_code", ref=f"{CARTPOLE}:479-500"),
        Fact("The state and observation labels are x, x_dot, theta and theta_dot with units m, m/s, rad and rad/s",
             source="upstream_code", ref=f"{CARTPOLE}:475-477"),
        Fact("The state and observation spaces are Box spaces bounded by +-4.8 for x, +-20 for x_dot, "
             "+-pi for theta and +-20 for theta_dot; the state bound is twice the failure threshold",
             source="upstream_code", ref=f"{CARTPOLE}:449-473"),
        Fact("The failure thresholds are +-2.4 for the cart position and +-90 degrees (pi/2 rad) for the pole angle",
             source="upstream_code", ref=f"{CARTPOLE}:452-454"),
        Fact("The stabilization goal tolerance is 0.05 in the state norm", source="upstream_code",
             ref=f"{CARTPOLE}:115-123"),
        Fact("The episode terminates when the cart position or the pole angle passes its threshold, or when the "
             "stabilization goal is reached", source="upstream_code", ref=f"{CARTPOLE}:654-672"),
        Fact("The default reward is the exponential of the negative quadratic state error plus an action penalty, "
             "so it lies in (0, 1]", source="upstream_code", ref=f"{CARTPOLE}:611-635"),
        Fact("The default physics and control frequencies are both 50 Hz", source="upstream_code",
             ref=f"{BENCHMARK}:64-65"),
        Fact("The control timestep is 1/ctrl_freq = 0.02 s and the physics timestep is 1/pyb_freq; the default "
             "frequencies give one physics step per control step", source="upstream_code", ref=f"{BENCHMARK}:143-145"),
        Fact("The default episode length is 5 s", source="upstream_code", ref=f"{BENCHMARK}:66"),
        Fact("after_step marks the episode done at the control-step limit and records info['TimeLimit.truncated'] "
             "when it was not already done", source="upstream_code", ref=f"{BENCHMARK}:497-501"),
        Fact("The initial state is randomized by default (randomized_init=True)", source="upstream_code",
             ref=f"{BENCHMARK}:69"),
        Fact("The initial-state randomization draws x, x_dot, theta and theta_dot uniformly from (-0.05, 0.05)",
             source="upstream_code", ref=f"{CARTPOLE}:88-112"),
        Fact("BenchmarkEnv.seed seeds numpy's generator and the action space and returns the seed",
             source="upstream_code", ref=f"{BENCHMARK}:193-214"),
        Fact("reset accepts an optional seed and passes it to before_reset, which reseeds when it is not None",
             source="upstream_code", ref=f"{CARTPOLE}:266-279"),
        Fact("step returns the legacy (observation, reward, done, info) tuple; done covers failure, goal and the "
             "time limit", source="upstream_code", ref=f"{CARTPOLE}:238-264"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop the runtime refuses step, reset and seed calls "
                  "until mhs.safety.reset clears the latch, and the last state stays readable")
    # The upstream reset takes only a seed (CartPole.reset(seed=None), cartpole.py:266); it has no options argument,
    # so the family's default {seed, options} input is narrowed to the one input the environment accepts.
    _RESET_INPUTS = {
        "seed": {"type": "integer", "minimum": 0, "description": "Seed of the environment's random generator"},
    }
    #: The fake's contract (spec 05-fidelity FID-002).  The bridge derives the engine, the determinism kind and the
    #: lockstep clock; the whole contract is written out so it reads in one place.  The fake integrates a two-link
    #: approximation with Euler at the control timestep, not PyBullet's physics, so its honest level is F0.
    fidelity = {
        "engine": "analytic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "cap.world.seed.v1 sets the seed of the next reset and cap.world.reset.v1 accepts a seed; "
                     "reset(seed) replaces the fake's Python random.Random, so the fake is deterministic for a fixed "
                     "seed and action sequence.  It draws with Python's random.Random while upstream draws from "
                     "numpy's generator, so one seed gives different trajectories on the two",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "analytic F0: the fake integrates a two-link rigid-body approximation with fixed-step Euler, not "
            "PyBullet; the URDF contacts, damping, solver, cart/pole collision geometry, inertial randomization and "
            "PyBullet's joint/contact behaviour are not modelled, and the fake was never compared with the upstream "
            "environment",
            "no actuator, sensor, noise or disturbance model: the force is an ideal clipped input and no observation, "
            "action or dynamics disturbance is applied",
            "no wall-clock pacing: realtime_factor 0, so ticks advance simulated time by timestep_ms (20 ms) only",
            "no rendering, GUI, video recording, symbolic model, constraint evaluation or adversarial control",
            "snapshot and restore are not offered: the fake has no get_state/set_state pair and the bridge binds no "
            "checkpoint profile",
            "the fake draws initial states with Python's random.Random while upstream uses numpy's generator, and "
            "the fake returns the modern five-tuple while upstream returns the legacy four-tuple, so one seed gives "
            "different trajectories on the two",
        ],
    }
    #: The real environment's contract.  The served factory passes no kwargs, so CartPole keeps the constructor
    #: defaults: pyb_freq and ctrl_freq are both 50 Hz and one control step runs one PyBullet step of 1/50 s
    #: (benchmark_env.py:54-86, :143-145; cartpole.py:283), not the README's 1000 Hz headless benchmark configuration.
    #: The engine is PyBullet, connected DIRECT when GUI is false (cartpole.py:173-180, :281-285).  setup.py:18
    #: depends on pybullet with no version; the recorded deployment pins PyBullet 3.2.7 (sim.lock.json:37,112).
    #: The level is F1: the step applies an ideal TORQUE_CONTROL force on the slider and then calls stepSimulation,
    #: so the model integrates rigid-body dynamics (cartpole.py:552-583).  It resolves no body contacts: loadURDF
    #: sets no self-collision flag and the template supplies collision boxes and no ground plane (cartpole.py:301-304;
    #: assets/cartpole_template.urdf:4-76); the gaps say so.  A tick is that one physics step: the served defaults set
    #: pyb_freq and ctrl_freq to 50 Hz, so PYB_STEPS_PER_CTRL is 1 and both the physics timestep and the control
    #: period are 20 ms (benchmark_env.py:64-65, :143-145; cartpole.py:283).  There is no timing_by_backend entry.
    #: The pinned source stores PYB_TIMESTEP and increments pyb_step_counter, and it does not expose a time-valued
    #: physics clock (benchmark_env.py:145, :329, :463), so the stock family publishes no operating notes and no
    #: step-binding timing notes for this untimed backend (families.py:1975-1989).  The sim gaps carry the 1 x 20 ms
    #: disclosure.  The legacy episode limit can shorten a multi-tick request (benchmark_env.py:497-502;
    #: MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282).
    #: reset(seed) reseeds numpy's Generator before the initial state is drawn (benchmark_env.py:193-214, :340-341;
    #: cartpole.py:286-330), but the MHS Gymnasium bridge includes an incrementing episode counter and the tick in
    #: every state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so a second reset on one endpoint
    #: changes the hash even when the native trajectory repeats; the pinned source has no replay or state-hash
    #: equality test, so no determinism kind is claimed.  reset() rebuilds the world with p.resetSimulation
    #: (cartpole.py:279-306) and the class exposes no get_state/set_state pair, so there is no snapshot.  gui defaults
    #: to False and the connection is DIRECT (benchmark_env.py:57, cartpole.py:173-178), so no renderer is bound.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "cap.world.seed.v1 sets the seed used by the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1789-1800) and CartPole.reset(seed) passes it to "
                         "before_reset, which calls BenchmarkEnv.seed and replaces numpy's Generator "
                         "(benchmark_env.py:193-214, :340-341); the initial state and the inertial randomization "
                         "(when enabled) draw from that generator (cartpole.py:286-330).  The world is rebuilt with "
                         "p.resetSimulation, PyBullet is not wall-clock paced (cartpole.py:281-284) and the physics "
                         "step is fixed at 1/50 s by the constructor defaults (benchmark_env.py:64-65, :143-145) and "
                         "p.setTimeStep (cartpole.py:283), one PyBullet step per 20 ms control step.  No determinism "
                         "kind is claimed: the MHS Gymnasium bridge includes an incrementing episode counter and the "
                         "tick in every state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so "
                         "successive resets of one endpoint return different hashes for the same seeded native "
                         "trajectory, and the pinned source has no replay or state-hash equality test; no comparison "
                         "with a physical cart-pole was made",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The served default integrates articulated cart-pole dynamics with an ideal force at the slider and "
                "resolves no body contacts: loadURDF sets no self-collision flag and the template supplies cart and "
                "pole collision boxes and no ground plane (cartpole.py:281-322, :552-583; "
                "assets/cartpole_template.urdf:4-76)",
                "the URDF is a simplified cart-pole template and reset() replaces the pole inertia with a slender-rod "
                "estimate, then overrides the cart and pole masses (cartpole.py:292-322, :764); the mass, inertia, "
                "joint limits and geometry were not identified against a physical cart-pole "
                "(assets/cartpole_template.urdf:20-76)",
                "the force is applied to the slider joint through TORQUE_CONTROL and the served default applies no "
                "motor/gear dynamics, sensor noise or disturbance (cartpole.py:479-500, :532-600; "
                "benchmark_env.py:54-86); the input is an ideal clipped force",
                "contact, friction and solver parameters are not set by the served path: the only engine-parameter "
                "call disables file caching (cartpole.py:180), reset sets damping, mass and joint motors but no "
                "friction, contact or solver parameter (cartpole.py:307-322), the served loadURDF call enables no "
                "self-collision and the template has no ground plane (cartpole.py:301-304; "
                "assets/cartpole_template.urdf:1-78), so the contact path is not part of the served episode's stated "
                "model and no contact model was identified or validated",
                "gui defaults to False and the environment connects PyBullet DIRECT (benchmark_env.py:57, "
                "cartpole.py:173-178); the bridge leaves cap.world.render.v1 unbound "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1814) and no frame is produced",
                "no snapshot/restore: reset() rebuilds the world with p.resetSimulation and the class exposes no "
                "get_state/set_state pair (cartpole.py:279-306)",
                "upstream step returns the legacy four-tuple (cartpole.py:238-264) and records the time limit only "
                "in info['TimeLimit.truncated'] (benchmark_env.py:497-502); the bridge maps the four-tuple's done to "
                "terminated and leaves truncated false (MHS/sdk/src/mhs/bridge/gymnasium.py:2016-2041), so a "
                "time-limit end appears as terminated, while the fake returns the five-tuple and a separate truncated "
                "flag (fake.py:140)",
                "One tick is one control call that integrates one physics step of 20 ms (1 x 20 ms): the served defaults "
                "set pyb_freq and ctrl_freq to 50 Hz, so PYB_STEPS_PER_CTRL is 1, the physics timestep and the control "
                "period are both 20 ms, and timestep_ms names that physics timestep (benchmark_env.py:64-65, :143-145; "
                "cartpole.py:283, :532-583), and those physics steps are not counted because the pinned source stores "
                "PYB_TIMESTEP and increments pyb_step_counter by PYB_STEPS_PER_CTRL (benchmark_env.py:145, :329, :463) "
                "and does not expose a time-valued physics clock, so timing_by_backend is not declared and the stock "
                "family publishes no operating notes and no step-binding timing notes for this untimed backend "
                "(MHS/sdk/src/mhs/driver/families.py:1975-1989) and the step output counts control ticks. The legacy "
                "episode limit can shorten a multi-tick request, because after_step sets done when ctrl_step_counter "
                "reaches CTRL_STEPS (benchmark_env.py:497-502) and the untimed step loop breaks when the episode has "
                "ended (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282), and there is no wall-clock pacing "
                "(realtime_factor 0 and p.setRealTimeSimulation(0) at cartpole.py:284)",
                "no determinism kind is claimed: the MHS state hash includes an incrementing episode counter and the "
                "tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so a second reset on one endpoint "
                "changes the hash even when the seeded native trajectory repeats, and the pinned source has no replay "
                "or state-hash equality test",
                "no validation against a physical cart-pole was performed and no physical device is modelled",
            ],
        },
    }
