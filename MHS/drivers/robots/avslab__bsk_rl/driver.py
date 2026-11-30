"""OpenMHS driver for gh.avslab/bsk_rl: the SatelliteTasking-v1 Gymnasium environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by
the environment's discrete action space, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The upstream action space is a property of the satellite configuration, not a fixed number of the environment: a
satellite subclass names an ``action_spec`` and the discrete builder sums each action's ``n_actions``
(``src/bsk_rl/act/discrete_actions.py:34-37``).  The package therefore declares no Limit of its own; the bridge
derives ``action.index`` from the live environment that the fake backend serves (a test configuration, see ``fake.py``
and the notes of ``RESULT.json``), exactly as the Gymnasium family does for any environment.

Package code never imports bsk_rl at module import, so the ``fake`` backend is the package's own pure Python
tasking stand-in.  ``backends["sim"]`` is a callable that imports the installed upstream package lazily and builds
the registered environment with the minimal satellite configuration of the upstream integration test
(``tests/integration/test_int_gym_env.py:12-31``): SatelliteTasking's first argument is a configured satellite
object (``src/bsk_rl/gym.py:582-595``), which the JSON ``env_kwargs`` of a GymnasiumDriver cannot carry.

The class-level ``fidelity`` is the contract of the analytic fake (F0, no physics).  ``fidelity_by_backend["sim"]``
is the contract of the real Basilisk environment; the gate publishes the selected backend's contract.  The sim
model integrates Basilisk rigid-body spacecraft dynamics and resolves no contacts, so its level is F1 and a gap
states that omission.  ``timestep_ms`` is 10000, the nominal control period of one ``env.step``: ten task steps
of 1 s (``sim_rate`` 1.0, ``max_step_duration`` 10.0).  The integration steps inside the call are not counted.
Earlier stops are general simulator behavior: the served ``Drift`` event is at the current time plus 1e9 s and
the 100 s episode cap aligns with the 10 s period.  Termination or truncation can end a multi-tick request
between control calls.  Every Fact cites a line of the clone
at the pinned commit (e307f335a3f133ef6dc528a9bb3b2ceb06329605); the fake's configuration numbers are test data
and are not facts or limits.  The served sim configuration's action space is ``Discrete(1)`` (action index 0
only).  This package is model-authored and unreviewed: the fake gate was run where it was written, and the
orchestrator's ``--backend sim`` run is the check of the real environment.
"""

from mhs.driver import Fact, GymnasiumDriver

GYM = "src/bsk_rl/gym.py"
ACT = "src/bsk_rl/act/discrete_actions.py"
OBS = "src/bsk_rl/obs/observations.py"
REGISTER = "src/bsk_rl/__init__.py"
SAT = "src/bsk_rl/sats/satellite.py"
SATS_DOC = "src/bsk_rl/sats/__init__.py"
DATA = "src/bsk_rl/data/unique_image_data.py"
TEST_ENV = "tests/integration/test_int_gym_env.py"
SIMULATOR = "src/bsk_rl/sim/simulator.py"
DYN_BASE = "src/bsk_rl/sim/dyn/base.py"
WORLD = "src/bsk_rl/sim/world.py"
CI_BUILD = ".github/actions/build/action.yml"


def _build_sim_env(**_options):
    """Build the real ``SatelliteTasking-v1`` environment for the ``sim`` backend.

    ``SatelliteTasking``'s first argument is a configured satellite *object*, not a JSON value
    (``src/bsk_rl/gym.py:582-595``), so this callable factory is used instead of ``env_kwargs``.  The satellite and
    environment configuration is the upstream integration test's own minimal configuration
    (``tests/integration/test_int_gym_env.py:12-31``): an ``ImagingSatellite`` subclass with a ``Time`` observation
    and a single ``Drift`` action, a zero-target ``UniformTargets`` scenario, ``NoReward`` and the test's rates.
    Nothing on the returned environment is wrapped or replaced.
    """
    import gymnasium as gym
    import numpy as np

    from bsk_rl import act, data, obs, sats
    from bsk_rl.scene import UniformTargets
    from bsk_rl.utils.orbital import random_orbit

    class DoNothingSatellite(sats.ImagingSatellite):
        observation_spec = [obs.Time()]
        action_spec = [act.Drift()]

    return gym.make(
        "SatelliteTasking-v1",
        satellite=DoNothingSatellite(
            "Sputnik",
            sat_args=DoNothingSatellite.default_sat_args(oe=random_orbit),
        ),
        scenario=UniformTargets(n_targets=0),
        rewarder=data.NoReward(),
        sim_rate=1.0,
        max_step_duration=10.0,
        time_limit=100.0,
        disable_env_checker=True,
        dtype=np.float32,
    )


class BskSatelliteTasking(GymnasiumDriver):
    device_id = "satellite_tasking"
    env_id = "SatelliteTasking-v1"
    #: Importing bsk_rl runs the registrations at src/bsk_rl/__init__.py:17-30, including SatelliteTasking-v1.
    env_module = "bsk_rl"
    native = "bsk_rl.gym:SatelliteTasking"
    backends = {"fake": ".fake:FakeSatelliteTasking", "sim": _build_sim_env}
    display_name = "bsk_rl SatelliteTasking-v1 (satellite tasking simulation)"
    vendor, model = "AVS Lab", "SatelliteTasking-v1"
    tags = ["satellite", "tasking", "astrodynamics", "basilisk", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("SatelliteTasking-v1 is registered to bsk_rl.gym:SatelliteTasking", source="upstream_code",
             ref=f"{REGISTER}:22-25"),
        Fact("SatelliteTasking is the single-satellite special case of GeneralSatelliteTasking and exposes the "
             "satellite's action space directly", source="upstream_code", ref=f"{GYM}:582-604"),
        Fact("SatelliteTasking exposes the satellite's observation space directly", source="upstream_code",
             ref=f"{GYM}:606-610"),
        Fact("SatelliteTasking refuses to be constructed with anything but exactly one satellite",
             source="upstream_code", ref=f"{GYM}:595-599"),
        Fact("The multi-satellite base composes a Tuple of the satellites' action spaces", source="upstream_code",
             ref=f"{GYM}:480-487"),
        Fact("The multi-satellite observation space composes the satellites' observation spaces and calls reset() "
             "when no simulator exists yet", source="upstream_code", ref=f"{GYM}:489-505"),
        Fact("A satellite subclass defines observation_spec and action_spec, which determine its observation and "
             "action spaces", source="upstream_code", ref=f"{SATS_DOC}:9-12"),
        Fact("The documented construction passes a configured satellite instance to "
             "gymnasium.make('SatelliteTasking-v1', ...)", source="upstream_code", ref=f"{SATS_DOC}:32"),
        Fact("With a discrete action spec the satellite's action space is Discrete(sum of each action's n_actions)",
             source="upstream_code", ref=f"{ACT}:34-37"),
        Fact("An integer action outside the discrete action space raises ValueError('Action index ... out of "
             "range')", source="upstream_code", ref=f"{ACT}:84"),
        Fact("Downlink is a DiscreteFSWAction", source="upstream_code", ref=f"{ACT}:218"),
        Fact("DiscreteFSWAction contributes one discrete action (n_actions=1)", source="upstream_code",
             ref=f"{ACT}:139"),
        Fact("Image is a DiscreteAction and Image(n_ahead_image) contributes n_ahead_image discrete actions",
             source="upstream_code", ref=f"{ACT}:244-272"),
        Fact("A list observation becomes Box(low=-1e16, high=1e16, shape=(len,)) and a scalar observation becomes a "
             "Box of shape (1,)", source="upstream_code", ref=f"{OBS}:43-48"),
        Fact("A Time observation returns the simulation time divided by its normalization, and the normalization is "
             "the time limit when norm is not set", source="upstream_code", ref=f"{OBS}:298-311"),
        Fact("The observation builder derives its space from the first observation it builds", source="upstream_code",
             ref=f"{OBS}:150-154"),
        Fact("reset stores self.seed, calls gymnasium's Env.reset(seed) and numpy.random.seed; a missing seed is "
             "time_ns() % 2**32", source="upstream_code", ref=f"{GYM}:341-346"),
        Fact("The reset options argument is unused", source="upstream_code", ref=f"{GYM}:331-333"),
        Fact("Each reset sets latest_step_duration to 0.0 s", source="upstream_code", ref=f"{GYM}:356"),
        Fact("reset returns the observation and the info mapping", source="upstream_code", ref=f"{GYM}:408-411"),
        Fact("A step applies a non-no-action action through Satellite.set_action and then runs the simulator",
             source="upstream_code", ref=f"{GYM}:514-527"),
        Fact("Satellite.set_action forwards the action to its action builder", source="upstream_code",
             ref=f"{SAT}:320-326"),
        Fact("Each step measures latest_step_duration as the change in simulator time", source="upstream_code",
             ref=f"{GYM}:525-527"),
        Fact("The step reward is the sum of the rewarder's reward_dict plus failure_penalty for each dead satellite",
             source="upstream_code", ref=f"{GYM}:456-462"),
        Fact("The episode terminates when a satellite is not alive or its rewarder terminates",
             source="upstream_code", ref=f"{GYM}:464-472"),
        Fact("The episode truncates when simulator time reaches time_limit or a rewarder truncates",
             source="upstream_code", ref=f"{GYM}:474-478"),
        Fact("The step returns observation, reward, terminated, truncated and info", source="upstream_code",
             ref=f"{GYM}:556-570"),
        Fact("info reports each satellite's requires_retasking and the last step duration as d_ts",
             source="upstream_code", ref=f"{GYM}:443-454"),
        Fact("SatelliteTasking flattens the satellite's info entries to the top level of the step info",
             source="upstream_code", ref=f"{GYM}:624-629"),
        Fact("A single-satellite step wraps the scalar action in a one-element list", source="upstream_code",
             ref=f"{GYM}:617-619"),
        Fact("close deletes the simulator when one exists", source="upstream_code", ref=f"{GYM}:576-579"),
        Fact("UniqueImageReward rewards each newly imaged target by its priority, once per target",
             source="upstream_code", ref=f"{DATA}:192-199"),
        Fact("Importing bsk_rl runs the module-level gymnasium registrations, including SatelliteTasking-v1",
             source="upstream_code", ref=f"{REGISTER}:1-30"),
        Fact("SatelliteTasking requires a configured satellite instance as its first constructor argument",
             source="upstream_code", ref=f"{GYM}:582-595"),
        Fact("The upstream integration test configures SatelliteTasking-v1 with a DoNothingSatellite (Time "
             "observation, Drift action), UniformTargets(n_targets=0), NoReward, sim_rate=1.0, "
             "max_step_duration=10.0 and time_limit=100.0", source="upstream_code", ref=f"{TEST_ENV}:12-31"),
        Fact("The served sim configuration's action space is Discrete(1), so it accepts only action index 0",
             source="upstream_code", ref=f"{TEST_ENV}:37-38"),
        Fact("The simulator is a Basilisk SimulationBaseClass", source="upstream_code", ref=f"{SIMULATOR}:21"),
        Fact("The simulator constructs the world model from the configured world type", source="upstream_code",
             ref=f"{SIMULATOR}:155-165"),
        Fact("The simulator propagates for at most max_step_duration and stops earlier at an FSW event or the time "
             "limit", source="upstream_code", ref=f"{SIMULATOR}:167-189"),
        Fact("The simulator passes sim_rate to each satellite's dynamics and FSW models", source="upstream_code",
             ref=f"{SIMULATOR}:61-64"),
        Fact("The dynamics model creates its Basilisk task with dyn_rate as the task step", source="upstream_code",
             ref=f"{DYN_BASE}:82-86"),
        Fact("The environment reports each step's elapsed simulation time as latest_step_duration",
             source="upstream_code", ref=f"{GYM}:525-527"),
        Fact("reset deletes the previous simulator and constructs a new one with sim_rate, max_step_duration and "
             "time_limit", source="upstream_code", ref=f"{GYM}:338-386"),
        Fact("The world model resolves the GGM03S gravity file and the de430 ephemeris directory through Basilisk's "
             "support-data fetcher", source="upstream_code", ref=f"{WORLD}:178-185"),
        Fact("The world model creates the SPICE interface with the ephemeris directory and an epoch message",
             source="upstream_code", ref=f"{WORLD}:187-191"),
        Fact("The upstream CI installs the large Basilisk support data with bskLargeData after pip install",
             source="upstream_code", ref=f"{CI_BUILD}:24-26"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The bridge derives the engine,
    #: the determinism kind and the lockstep clock; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "bsk_rl:SatelliteTasking-v1",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) seeds the checked stand-in's random generator and the tasking rules are "
                     "deterministic, so one implementation repeats a trajectory for the same seed and actions; "
                     "upstream seeds numpy's global generator (src/bsk_rl/gym.py:346) while the fake uses Python's "
                     "random.Random, so a seed does not give the same trajectory on the two implementations",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the checked model is the package's analytic stand-in: it models the tasking state (action index, "
            "stored data and simulated time) directly and has no orbital, attitude, power, thermal, sensor or "
            "actuator dynamics, so its fidelity level is F0",
            "the upstream environment propagates a Basilisk astrodynamics and FSW simulation; that engine is not "
            "imported by this package and was not run here",
            "the fake's satellite is a test configuration (one Downlink and ten Image actions with a Time "
            "observation); every number in fake.py is test data, and the concrete action count belongs to that "
            "configuration, not to the upstream environment, whose action space is the configured satellite's",
            "timestep_ms is 0 because an environment step is event-driven: upstream steps end at FSW events or at "
            "max_step_duration, while the fake advances a fixed number of simulated seconds per step",
            "the fake uses Python's random.Random while upstream seeds numpy's global generator, so a seed does not "
            "give the same trajectory on the two implementations",
            "snapshot and restore are not offered: upstream exposes no get_state/set_state, so the bridge declares "
            "snapshot_restore false and replay is not available",
            "the sim backend is the real bsk_rl/Basilisk environment; this class-level F0 contract describes the "
            "package's analytic fake only, and fidelity_by_backend['sim'] carries the real simulator's contract",
        ],
    }
    #: The real environment's contract, selected when the gate runs --backend sim.  The class-level contract above
    #: describes the fake; FID-002 says the contract must describe the model as deployed, so the sim backend
    #: publishes this one instead.  The level is F1: the model integrates rigid-body dynamics, and a gap states
    #: that no contacts are resolved.  ``timestep_ms`` is the nominal 10000 ms control period of one env.step
    #: (ten 1 s task steps).  There is no ``timing_by_backend`` entry: the untimed bridge does not read a
    #: Basilisk physics clock and does not count the integration steps inside a call.  Earlier stops are
    #: general simulator behavior; the served Drift event is at the current time plus 1e9 s and the 100 s
    #: episode cap aligns with the 10 s period.  Termination or truncation can end a multi-tick request
    #: between control calls.  The served gaps name the 1 s task step and the nominal 10000 ms period.
    #: Each remaining value is cited to the line that supports it.
    fidelity_by_backend = {
        "sim": {
            "engine": (
                "basilisk:bsk_rl SatelliteTasking-v1 (Simulator subclasses "
                "SimulationBaseClass.SimBaseClass at src/bsk_rl/sim/simulator.py:21; constructed at "
                "src/bsk_rl/gym.py:377-386)"
            ),
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": (
                    "reset(seed) stores the seed, calls gymnasium's Env.reset(seed) and numpy.random.seed "
                    "(src/bsk_rl/gym.py:341-346). That seeds the configured orbit, epoch, attitude and "
                    "satellite-component draws (src/bsk_rl/utils/orbital.py:83-90, :132-153; "
                    "src/bsk_rl/utils/attitude.py:20-21; src/bsk_rl/sim/dyn/base.py:270-271, :589, :715; "
                    "epoch via src/bsk_rl/sim/world.py:158). This configuration draws no targets: "
                    "UniformTargets is constructed with n_targets=0 (tests/integration/test_int_gym_env.py:24), "
                    "so the draws at src/bsk_rl/scene/targets.py:87,148 do not run. The "
                    "environment's repeatability test compares generated arguments, not Basilisk state hashes "
                    "(tests/integration/test_int_gym_env.py:56-70). The bridge state hash includes the episode "
                    "count (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761); cap.world.seed.v1 only stores a "
                    "pending seed (MHS/sdk/src/mhs/bridge/gymnasium.py:1791-1800) that reset applies while "
                    "advancing the episode (MHS/sdk/src/mhs/bridge/gymnasium.py:2225-2228), so no seeded replay "
                    "claim is made. cap.world.seed.v1 still selects the seed of the next reset."
                ),
            },
            # Nominal control period of one env.step: ten 1 s task steps (sim_rate 1.0, max_step_duration 10.0).
            "timestep_ms": 10000.0,
            "realtime_factor": 0,
            "clock": "lockstep",  # env.step calls simulator.run synchronously (src/bsk_rl/gym.py:525-527)
            "reset": "full",  # deletes and rebuilds the simulator (src/bsk_rl/gym.py:338-386)
            "snapshot_restore": False,  # no get_state/set_state on the environment
            "gaps": [
                "The selected spacecraft model propagates orbit and attitude and instantiates spacecraft "
                "subsystems. The served Time/Drift task exercises no imaging or downlink, and the model has no "
                "contact, friction or collision response (src/bsk_rl/sim/dyn/base.py:526-552; "
                "src/bsk_rl/sim/dyn/ground_imaging.py:25-54; tests/integration/test_int_gym_env.py:12-31)",
                "Earlier stops are general simulator behavior: Simulator.run propagates for at most "
                "max_step_duration and can stop at the environment time limit or an event "
                "(src/bsk_rl/sim/simulator.py:167-189). The served Drift() schedules its timed terminal "
                "event at the current sim_time plus the default duration 1e9 s, later than the 10 s cap, "
                "and the served 100 s episode cap aligns with that 10 s control period "
                "(src/bsk_rl/act/discrete_actions.py:142-159, :181-189; "
                "tests/integration/test_int_gym_env.py:26-28, :49-54)",
                "no wall-clock pacing: realtime_factor is 0 and steps run as fast as the CPU executes them "
                "(src/bsk_rl/sim/simulator.py:167-189)",
                "no protocol snapshot or restore: the environment class exposes reset, step and close but no "
                "get_state/set_state (src/bsk_rl/gym.py:315-411, :576-579)",
                "The locked offline deployment supplies five support files in the mounted cache. Reset requires "
                "the support files to be resolvable. Basilisk can also use an existing local cache or fetch "
                "support data in a networked installation (src/bsk_rl/sim/world.py:178-191; "
                ".github/actions/build/action.yml:24-26; "
                "Basilisk/utilities/supportDataTools/dataFetcher.py:82-85, :243-262)",
                "the served configuration is the upstream integration test's DoNothingSatellite: a Time "
                "observation and one Drift action (tests/integration/test_int_gym_env.py:12-31), so the live "
                "action space is Discrete(1) and the imaging/downlink tasking paths are not exercised; the fake's "
                "11-action test configuration is test data, not the simulator's space",
                "the pinned source does not establish bit-identical state hashes for the Basilisk engine: it "
                "seeds numpy's global generator (src/bsk_rl/gym.py:341-346) and its test for this environment "
                "compares generated arguments (tests/integration/test_int_gym_env.py:56-70), but the source has "
                "no replay or state-hash equality test; determinism is therefore none",
                "No contacts are resolved: the served model is a free-flying Basilisk spacecraft hub with gravity, "
                "aerodynamic drag, reaction wheels and thrusters, and the imaging dynamics add an instrument, "
                "storage and a transmitter, with no collision geometry or contact response "
                "(src/bsk_rl/sim/dyn/base.py:325-343, :519, :526-552, :578-581; "
                "src/bsk_rl/sim/dyn/ground_imaging.py:25-54)",
                "One tick is one control call, one env.step; the Basilisk task step is 1 s (sim_rate 1.0 is "
                "dyn_rate and the world task step; src/bsk_rl/sim/dyn/base.py:83-86; "
                "src/bsk_rl/sim/world.py:101-104; src/bsk_rl/sim/simulator.py:61-64), a call propagates "
                "nominally ten of them, 10000 ms, which is what timestep_ms names (max_step_duration 10.0; "
                "tests/integration/test_int_gym_env.py:26-28), and the steps inside a call are not counted and "
                "the step output counts control ticks, because an untimed call loops native env.step once per "
                "tick and does not read the Basilisk clock (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3296, "
                ":3467-3468; src/bsk_rl/gym.py:525-527). Termination or truncation can end a multi-tick "
                "request between control calls: the untimed loop breaks when the episode is already "
                "terminated or truncated (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282)",
            ],
        },
    }
