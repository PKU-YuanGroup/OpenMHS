"""OpenMHS driver for gh.jjgoings/gym-muller_brown: the MullerBrownDiscrete-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from the
environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by
``Discrete(5)`` (0 to 4).  On the fake, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  On sim the reset accepts a protocol seed that is not used, returns the seed 0 and calls the native
``reset()`` without arguments, and ``cap.world.seed.v1`` is not bound.  The device is simulated (R0): no hardware
backend, no e-stop path to a machine and no operator-required limit.

The upstream clone is a legacy ``gym`` environment; the fake path never imports it and the fake gate may run
without ``gym``/``gymnasium``.  The ``fake`` backend is the package's own pure Python re-implementation (fake.py) of
``MullerBrownDiscreteEnv``.  The card's second entry symbol, ``MullerBrownContinuousEnv``, is a separate environment
and is not served by this package.  The ``sim`` backend is the upstream's own class, built by ``host.py`` inside
the SDK's isolated simulator host (``process_by_backend``): the factory imports ``gym_muller_brown``, which registers
``MullerBrownDiscrete-v0`` in the legacy ``gym`` registry (``gym_muller_brown/__init__.py:1-7``), and makes it.  On
sim the reset takes neither a seed nor options, because the native ``reset()`` has no parameters
(``gym_muller_brown/envs/muller_brown_discrete.py:117-120``), and the e-stop is the host's built-in halt.

``fidelity`` is the contract of the fake and ``fidelity_by_backend["sim"]`` the contract of the real class (spec
05-fidelity FID-002).  Every fact cites a line of the clone at the pinned commit
41467f4137008045c759a499cdcbb3aadf04f70c.  This package is model-authored and unreviewed (``reviewed_by`` stays
null).  ``sim.lock.json`` is the record of the gate on the real upstream class.
"""

from mhs.driver import Fact, GymnasiumDriver

DISCRETE = "gym_muller_brown/envs/muller_brown_discrete.py"


class MullerBrownDiscrete(GymnasiumDriver):
    device_id = "muller-brown"
    env_id = "MullerBrownDiscrete-v0"
    native = "gym_muller_brown.envs:MullerBrownDiscreteEnv"
    backends = {"fake": ".fake:FakeMullerBrownDiscreteEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices, not upstream numbers.  ``reset_kwargs`` is empty because the native
    #: reset() has no parameters (DISCRETE:117-120).  The stop is the SDK host's built-in halt: the class has no
    #: pause or stop (MHS/sdk/docs/sim-host.md).  The fake backend is not hosted and keeps the software latch.
    process_by_backend = {
        "sim": {"mode": "isolated_process_v1", "reset_kwargs": [], "stop": {"builtin": "halt"},
                "readback": {"builtin": "halt"}, "source_refs": [], "start_timeout_s": 300.0,
                "step_timeout_s": 30.0, "reset_timeout_s": 30.0, "close_timeout_s": 30.0, "stop_timeout_s": 5.0,
                "settle_timeout_s": 30.0},
    }
    action_space_ref = f"{DISCRETE}:18"
    display_name = "gym-muller_brown discrete Muller-Brown potential"
    vendor, model = "jjgoings", "gym-muller_brown"
    tags = ["muller-brown", "potential-energy-surface", "gridworld", "reinforcement-learning", "simulation",
            "gymnasium"]
    #: The kwargs of the registered MullerBrownDiscrete-v0 (gym_muller_brown/__init__.py:3-7); the fake also
    #: defaults to this 5 by 5 grid.
    env_kwargs = {"m": 5, "n": 5}
    facts = [
        Fact("MullerBrownDiscrete-v0 is registered with env_kwargs m=5 and n=5, so the environment opens on a 5 by 5 "
             "grid by default", source="upstream_code", ref="gym_muller_brown/__init__.py:3-7"),
        Fact("m and n are the number of grid points along the x and y axes", source="vendor_doc", ref="README.md:42"),
        Fact("The grid extent is x from -1.5 to 1 and y from -0.5 to 2", source="upstream_code",
             ref=f"{DISCRETE}:14"),
        Fact("The x and y grid coordinates are linspace over that extent with m and n points", source="upstream_code",
             ref=f"{DISCRETE}:15-16"),
        Fact("The observation space is MultiDiscrete([m, n]) and the action space is Discrete(5)", source="upstream_code",
             ref=f"{DISCRETE}:17-18"),
        Fact("Actions 0, 1, 2, 3 and 4 are up one grid point (+y), down (-y), left (-x), right (+x) and do nothing",
             source="vendor_doc", ref="README.md:71-76"),
        Fact("The action table is {0: [0, 1], 1: [0, -1], 2: [-1, 0], 3: [1, 0], 4: [0, 0]}", source="upstream_code",
             ref=f"{DISCRETE}:19"),
        Fact("The potential sums four exponential terms with A [-200, -100, -170, 15], a [-1, -1, -6.5, 0.7], "
             "b [0, 0, 11, 0.6], c [-10, -10, -6.5, 0.7], x0 [1, 0, -0.5, -1] and y0 [0, 0.5, 1.5, 1]",
             source="upstream_code", ref=f"{DISCRETE}:75-80"),
        Fact("Each term is A[k] * exp(a[k]*(x-x0[k])**2 + b[k]*(x-x0[k])*(y-y0[k]) + c[k]*(y-y0[k])**2), summed over "
             "the four terms", source="upstream_code", ref=f"{DISCRETE}:82-87"),
        Fact("An on-grid step rewards old_energy - new_energy, the decrease in potential energy", source="upstream_code",
             ref=f"{DISCRETE}:103-110"),
        Fact("An off-grid move is penalized by a reward of -100 and leaves the agent at its current position",
             source="upstream_code", ref=f"{DISCRETE}:113-115"),
        Fact("step always returns done=False: the environment has no pre-set endpoint", source="upstream_code",
             ref=f"{DISCRETE}:105"),
        Fact("reset() draws the starting state from observation_space.sample()", source="upstream_code",
             ref=f"{DISCRETE}:117-120"),
        Fact("The README describes a discretized 2-D Muller-Brown potential in a gym-compatible format, a GridWorld "
             "variant with no pre-set endpoint", source="vendor_doc", ref="README.md:7-10"),
        Fact("The README defines the potential over X = [-1.5, 1.0] and Y = [-0.5, 2.0]", source="vendor_doc",
             ref="README.md:88"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the grid state is kept and stays readable")
    fidelity_level = "F0"
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The bridge derives the engine,
    #: the determinism kind and the lockstep clock; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "gymnasium:MullerBrownDiscrete-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed=...) seeds the observation space's Python RNG and the step rule is "
                     "deterministic, so a fresh world repeats a trajectory for the same seed and actions; the "
                     "upstream reset() takes no seed and samples an unseeded observation_space (the imported "
                     "gym.utils.seeding is unused), so seeded repeatability is a property of the fake, not of the "
                     "upstream class, and a seed does not give the same trajectory on the two",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic/analytic grid world: the agent moves between the m by n grid points of an analytic "
            "Muller-Brown potential; there are no continuous dynamics, no forces, no contacts and no actuator, "
            "sensor or noise model, and timestep_ms is 0 because one tick is one grid move with no physical duration",
            "no wall-clock pacing: realtime_factor 0; only commands advance the world and ticks do not model "
            "elapsed time",
            "the fake draws the start state with a seeded Python random.Random and evaluates the energy with "
            "math.exp, while the upstream class samples numpy's observation space (unseeded) and uses numpy float "
            "arithmetic, so a seed does not repeat the same trajectory on the two and numbers can differ in the "
            "last bits",
            "render/plotPES and matplotlib are not modelled and cap.world.render.v1 is unbound; snapshot/restore "
            "are not offered because the upstream class has no get_state()/set_state() pair (its set_state() only "
            "sets the agent position)",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The contract of the real upstream class, which the sim backend makes through the legacy gym registry.
    fidelity_by_backend = {
        "sim": {
            "engine": "gym:MullerBrownDiscrete-v0",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset() accepts no seed and samples the MultiDiscrete observation space "
                         f"({DISCRETE}:17,117-120). A protocol seed does not control that draw. Given a starting "
                         f"cell and action, step() makes no random draw ({DISCRETE}:101-115)",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "an analytic grid world, not a dynamics simulation: the agent moves between the m by n grid points "
                f"of the analytic Muller-Brown potential ({DISCRETE}:19,101-115); there are no continuous "
                "dynamics, forces, contacts, actuators, sensors or noise",
                "one protocol tick calls step(action) once. The call applies a grid transition, which may leave "
                "the cell unchanged. It advances no physical time and has no physics substeps or frame skip",
                "no wall-clock pacing: realtime_factor 0; only commands advance the world",
                "the runtime is the legacy gym release the simulator record installs; the pinned upstream names "
                "gym without a release (setup.py:5)",
                "the e-stop on this backend is the simulator host's built-in halt: the host refuses to advance the "
                "simulation; the upstream class has no stop or pause",
                f"render() draws a matplotlib figure ({DISCRETE}:60-63) and is not bound: cap.world.render.v1 is "
                "not served",
                "no protocol snapshot or restore: this backend configures no checkpoint profile; the class's "
                f"set_state() only sets the agent position ({DISCRETE}:89-90)",
                "this package claims no behavioural equivalence between the fake and sim backends, and no "
                "physical system is modelled",
            ],
        },
    }
