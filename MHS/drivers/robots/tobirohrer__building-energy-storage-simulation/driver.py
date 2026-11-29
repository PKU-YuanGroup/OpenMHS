"""OpenMHS driver for gh.tobirohrer/building-energy-storage-simulation: a Gymnasium building-battery world.

A GymnasiumDriver is configuration only: the bridge derives the contract from the environment's spaces.  Upstream
the environment is not registered with ``gymnasium.make``: README.md:29-33 constructs ``BuildingSimulation()`` and
passes it to ``Environment`` (the constructor requires ``building_simulation``, environment.py:27-28).  ``env_id``
stays unset.  The ``fake`` backend is the package's own pure Python re-implementation (fake.py).  The ``sim``
backend is ``_build_sim_env``, which builds the upstream ``Environment`` instance.  A backend name that ``backends``
does not list is not served.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values}`` bounded by the environment's
``Box(-1, 1, (1,))`` (environment.py:45); ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` takes ``{seed}``.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): fake.py is a pure-Python
stand-in for the upstream environment, so it is F0 with its own engine, determinism and gaps.
``fidelity_by_backend["sim"]`` is the REAL simulator's own contract: ``Environment.step`` calls
``BuildingSimulation.simulate_one_step`` over the packaged profile rows and ``Battery.use``, an analytic energy model
with no physics engine (environment.py:104-110, building_simulation.py:86-97).  Every fact and rule cites a line of the
clone at the pinned commit (05b9197c8d6f600bed2a5b092db6de6f07bf3c65).  This package is model-authored and
unreviewed: the acceptance check in this tree is the fake backend, and neither backend was compared with a physical
device.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVIRONMENT = "building_energy_storage_simulation/environment.py"
SIMULATION = "building_energy_storage_simulation/building_simulation.py"
BATTERY = "building_energy_storage_simulation/battery.py"


def _build_sim_env(**_options):
    """Build the real upstream ``Environment`` for the ``sim`` backend.

    The clone has no ``gymnasium.register`` call.  README.md:29-33 constructs ``BuildingSimulation()`` and passes
    it to ``Environment``; the constructor requires that argument (environment.py:27-28).  The simulation defaults
    load the packaged CSV profiles (building_simulation.py:27-30) through ``pkg_resources`` (utils.py:2 and
    utils.py:6).  The import stays inside the factory so the fake backend does not load gymnasium.  The returned
    object is the upstream instance; nothing on it is wrapped, patched or replaced.
    """
    from building_energy_storage_simulation import BuildingSimulation, Environment

    return Environment(building_simulation=BuildingSimulation())


class BuildingEnergyStorageSimulation(GymnasiumDriver):
    device_id = "building-energy-storage-simulation"
    native = "building_energy_storage_simulation.environment:Environment"
    # `fake` is this package's stand-in.  `sim` constructs Environment (environment.py:10) through
    # `_build_sim_env`.  The sim entry is a callable, so the lock's string entry (`fake` only) still describes
    # the package's declared string backend and G2 compares a lock only when every entry is a string.
    backends = {"fake": ".fake:FakeEnvironment", "sim": _build_sim_env}
    action_space_ref = f"{ENVIRONMENT}:45"
    display_name = "Building Energy Storage Simulation (battery, solar and price-varying grid)"
    vendor, model = "Tobias Rohrer", "building-energy-storage-simulation"
    tags = ["building-energy", "battery", "solar", "energy-management", "reinforcement-learning", "simulation",
            "gymnasium"]
    facts = [
        Fact("The action space is Box(low=-1, high=1, shape=(1,)): one float per step, the fraction of the battery's "
             "maximum charge per time step", source="upstream_code", ref=f"{ENVIRONMENT}:45"),
        Fact("A step multiplies the action by max_battery_charge_per_timestep and passes the result to the battery",
             source="upstream_code", ref=f"{SIMULATION}:90"),
        Fact("The battery trims the charge or discharge amount to +-max_battery_charge_per_timestep and clamps the "
             "state of charge to 0..capacity", source="upstream_code", ref=f"{BATTERY}:34-52"),
        Fact("Electricity consumption is the battery energy plus the load minus the solar generation, and a negative "
             "value is trimmed to 0 so surplus solar energy is not fed into the grid", source="upstream_code",
             ref=f"{SIMULATION}:91-95"),
        Fact("The reward is -1 * electricity_consumption * electricity_price", source="upstream_code",
             ref=f"{ENVIRONMENT}:147-148"),
        Fact("The observation concatenates the battery state of charge with the load, solar and price forecasts, "
             "3*n+1 numbers in that order", source="upstream_code", ref=f"{ENVIRONMENT}:129-133"),
        Fact("The observation space is Box(-inf, inf, shape=(num_forecasting_steps*3+1,))", source="upstream_code",
             ref=f"{ENVIRONMENT}:49-52"),
        Fact("step returns terminated when step_count reaches max_timesteps and truncated is always False",
             source="upstream_code", ref=f"{ENVIRONMENT}:109-115"),
        Fact("Environment.reset() calls BuildingSimulation.reset()", source="upstream_code",
             ref=f"{ENVIRONMENT}:73"),
        Fact("BuildingSimulation.reset() resets the battery state of charge and sets step_count to 0",
             source="upstream_code", ref=f"{SIMULATION}:51-61"),
        Fact("With randomize_start_time_step the reset draws start_index from numpy's global uniform generator; the "
             "seed argument of reset is not used", source="upstream_code", ref=f"{ENVIRONMENT}:61-77"),
        Fact("The Environment constructor defaults max_timesteps to 2000 and num_forecasting_steps to 4",
             source="upstream_code", ref=f"{ENVIRONMENT}:29-30"),
        Fact("The constructor asserts that max_timesteps plus num_forecasting_steps is not greater than the profile "
             "length", source="upstream_code", ref=f"{ENVIRONMENT}:42-43"),
        Fact("The default profiles are loaded from the package's data/preprocessed CSVs: electricity_load_profile.csv, "
             "solar_generation_profile.csv and electricity_price_profile.csv", source="upstream_code",
             ref=f"{SIMULATION}:27-30"),
        Fact("BuildingSimulation converts a scalar electricity_price into a constant profile of the same length as the "
             "solar generation profile", source="upstream_code", ref=f"{SIMULATION}:38-41"),
        Fact("Environment.step takes the first element of an iterable action and passes it to the simulation without "
             "checking it against the action space; the OpenMHS runtime enforces the Box bound instead",
             source="upstream_code", ref=f"{ENVIRONMENT}:104-106"),
        Fact("The documented usage constructs Environment(building_simulation=simulation) and then calls env.reset() "
             "and env.step(1)", source="vendor_doc", ref="README.md:29-37"),
        Fact("The README documents the action interval [-1;1]: 1 is maximum charging defined by "
             "max_battery_charge_per_timestep, -1 maximum discharging and 0 neither", source="vendor_doc",
             ref="README.md:66-74"),
        Fact("The README documents the observation table: the state of charge in kWh, then n load, n solar and n "
             "price forecasts", source="vendor_doc", ref="README.md:78-83"),
        Fact("The README states that the episode ends when max_timesteps is reached", source="vendor_doc",
             ref="README.md:94-96"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    fidelity_level = "F0"
    #: The FAKE backend's contract (spec 05-fidelity FID-002).  fake.py is a pure-Python stand-in for Environment,
    #: BuildingSimulation and Battery; it never imports or steps the upstream, so it is F0 and its engine,
    #: determinism and gaps are its own.  The real simulator's complete contract is fidelity_by_backend["sim"] below
    #: and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeEnvironment (pure-Python re-implementation of Environment, BuildingSimulation and "
                  "Battery; no upstream import)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds its private random.Random (fake.py:198-201), and "
                     "cap.world.seed.v1 stores the seed for the next reset. The optional random start "
                     "(fake.py:203-212) and forecast noise (fake.py:242-249) draw from that private generator, so a "
                     "supplied seed repeats the fake; upstream reset(seed) ignores the seed and the optional random "
                     "paths use numpy's global generator (environment.py:61-77 and :136-144), so the same seed does "
                     "not repeat the simulator. The fake was not compared with the upstream environment.",
        },
        # fake.py:138-151 advances one synthesized profile row per step and states no duration for it.
        "timestep_ms": 0.0,
        # fake.py:215-225 contains no sleep or wall-clock pacing.
        "realtime_factor": 0,
        # only step() advances fake.py's step_count (fake.py:150); reset restores it (fake.py:134-136).
        "clock": "lockstep",
        # reset restores the battery state of charge and step_count (fake.py:134-136).
        "reset": "full",
        # fake.py defines no get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is an analytic stand-in, not the upstream environment; it re-implements "
            "the energy arithmetic (building_simulation.py:86-97 and battery.py:34-52) in pure Python and models no "
            "electrical, thermal, aging, efficiency, inverter or control dynamics, no forces or contacts, no "
            "actuator or sensor model, and no noise model in the served defaults",
            "the fake synthesizes placeholder profile rows, defaults and noise constants instead of loading the "
            "packaged data/preprocessed CSVs (building_simulation.py:27-30); every number in fake.py is test data, "
            "not the upstream CSV data",
            "the fake returns Python float lists where upstream returns a numpy array (environment.py:129-133), and "
            "it has no gymnasium wrapper or PassiveEnvChecker",
            "the fake's optional seed control is its own: reset(seed) seeds a private random.Random (fake.py:198-201), "
            "while upstream reset(seed) ignores the seed and the optional random paths use numpy's global generator "
            "(environment.py:61-77 and :136-144)",
            "timestep_ms is 0 because the fake gives one step no duration and consumes one synthesized profile row "
            "(fake.py:138-151); there is no wall-clock pacing, and only commands advance the fake (fake.py:215-225)",
            "no rendering (the fake render is a no-op, fake.py:194-196), no snapshot or restore (fake.py defines no "
            "get_state/set_state), and the fake was not compared with the upstream environment or a physical device",
        ],
    }
    #: The SIM backend's own contract: the real upstream Environment built by _build_sim_env as
    #: Environment(building_simulation=BuildingSimulation()) (README.md:29-33; environment.py:27-28).  Every value
    #: cites the pinned clone at 05b9197c8d6f600bed2a5b092db6de6f07bf3c65; a value the source does not state is
    #: recorded as a gap, not invented.  This entry replaces the fake contract for that backend (shallow merge).
    #: engine: the step is BuildingSimulation.simulate_one_step (environment.py:106), which indexes numpy profile
    #: rows and calls Battery.use (building_simulation.py:86-97; battery.py:24-52); no physics engine is stepped.
    #: fidelity_level F0: the model is analytic energy accounting with one state of charge, not rigid-body or
    #: actuator/sensor dynamics (environment.py:104-110; building_simulation.py:86-97).
    #: determinism none/none: reset accepts seed but never reads it (environment.py:61-77) and the served
    #: constructor leaves randomize_start_time_step and randomize_forecasts_in_observation at their False defaults
    #: (environment.py:31-32), so the served path draws no random number and its native state and actions repeat.
    #: The optional random start uses numpy's global generator (environment.py:74-76) and the optional forecast noise
    #: uses np.random.normal (environment.py:136-144); a seed does not control them.  The Gymnasium bridge includes
    #: an incrementing episode counter in its state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862),
    #: so successive resets of one endpoint do not produce identical state hashes; no whole-path replay equality is
    #: claimed.
    #: timestep_ms 0: the source states no duration for one time step; a step consumes one row of the load, solar
    #: and price profiles and increments step_count (building_simulation.py:86-96).
    #: realtime_factor 0 and clock lockstep: step is a direct call with no sleep or wall-clock pacing
    #: (environment.py:104-110), and only step advances step_count (building_simulation.py:96).
    #: reset full: reset restores the battery state of charge (battery.py:54-58) and step_count to 0
    #: (building_simulation.py:51-61); start_index stays at its default 0 (building_simulation.py:49) because the
    #: served constructor never randomizes it (environment.py:31-32).
    #: snapshot_restore false: the served methods are reset (environment.py:61) and step (environment.py:79), with
    #: no get_state/set_state in the class.
    fidelity_by_backend = {
        "sim": {
            "engine": "analytic:building_energy_storage_simulation.BuildingSimulation",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset accepts seed and options but never reads them (environment.py:61-77); the served "
                         "constructor leaves randomize_start_time_step and randomize_forecasts_in_observation False "
                         "(environment.py:31-32), so the native served path draws no random number and its state and "
                         "actions repeat. The optional random start uses numpy's global uniform generator "
                         "(environment.py:74-76) and the optional forecast noise uses np.random.normal "
                         "(environment.py:136-144); a seed does not control either, so those configurations are not "
                         "reproducible. The Gymnasium bridge's state hash includes an incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive resets of one "
                         "endpoint do not produce identical state hashes; no whole-path replay equality is claimed "
                         "and no upstream trajectory was run or compared.",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: the real simulator is analytic energy accounting, not a physical model. One "
                "step reads one row of the supplied load, solar and price profiles (building_simulation.py:86-88) "
                "and applies an ideal battery with only a state of charge (battery.py:14-22) whose charge and "
                "discharge are trimmed to +-max_battery_charge_per_timestep and clamped to 0..capacity "
                "(battery.py:34-52); there are no electrical, thermal, aging, efficiency, inverter or control "
                "dynamics, no forces or contacts, no actuator or sensor model, and no noise model in the served "
                "defaults",
                "the source states no duration for one time step: timestep_ms is 0, and a step consumes one row of "
                "the three profiles and increments step_count (building_simulation.py:86-96). The source also states "
                "no wall-clock step duration; realtime_factor 0 and clock lockstep mean only commands advance the "
                "world (environment.py:104-110)",
                "reset accepts seed and options but never reads them (environment.py:61-77); the served constructor "
                "leaves randomize_start_time_step and randomize_forecasts_in_observation at their False defaults "
                "(environment.py:31-32), so no random number is drawn on the served path. The optional random start "
                "(environment.py:74-76) and forecast noise (environment.py:136-144) use numpy's global generator and "
                "are not seeded",
                "no exact determinism claim: the native served path draws no random number and repeats, but the "
                "Gymnasium bridge's state hash includes an incrementing episode counter "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive resets of one endpoint "
                "return different hashes for the same native state; no whole-path replay equality is claimed",
                "reset restores the battery state of charge and step_count (battery.py:54-58, "
                "building_simulation.py:51-61) but does not reset start_index (building_simulation.py:49); the served "
                "constructor never randomizes it, so it stays 0",
                "render is a no-op (environment.py:54-59); snapshot and restore are not offered: Environment exposes "
                "reset (environment.py:61) and step (environment.py:79) and no get_state/set_state",
                "the served deployment is Environment(building_simulation=BuildingSimulation()) with the packaged "
                "CSV profiles (README.md:29-33; building_simulation.py:26-33; utils.py:5-7); another profile, "
                "battery capacity or step count is a different configuration",
                "no physical device was modelled, compared or validated: F3 is not claimed",
            ],
        },
    }
