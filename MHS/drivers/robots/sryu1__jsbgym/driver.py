"""OpenMHS driver for gh.sryu1/jsbgym: a JSBGym fixed-wing flight-control environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{values: [aileron, elevator, rudder]}`` bounded per element by the environment's ``Box(-1, +1, (3,))``,
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.

The environment is the FlightGear-disabled Cessna 172 HeadingControlTask variant: 11 observation values (the nine
base flight state variables plus altitude and track error), three normalised control-surface commands, a 60 s
episode at 5 agent interactions per second (12 JSBSim integration steps of 1/60 s each), and no truncation from
``step``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required bound.

The local fake gate has no gymnasium, jsbsim or numpy, so ``fake`` stays this package's pure-Python kinematic
stand-in (fake.py).  ``sim`` is ``gymnasium.make(env_id)`` through GymnasiumDriver.open_native after the bridge
imports ``env_module`` ``jsbgym``.  That import runs the module-level ``register`` loop
(jsbgym/__init__.py:18-29), which places ``C172-HeadingControlTask-Shaping.STANDARD-NoFG-v0`` in the gymnasium
registry.  The upstream environment was not executed in this workspace.

The class-level ``fidelity`` attribute describes the fake backend actually deployed by this package (spec
05-fidelity FID-002): F0 kinematics of the pure-Python stand-in, not the JSBSim aerodynamics of the upstream
environment.  ``fidelity_by_backend["sim"]`` is the real simulator's separate contract: ``NoFGJsbSimEnv`` steps
``jsbsim.FGFDMExec`` (F1 flight dynamics).  Each contract's gaps state what that backend does not model.  Every
cited line is in the clone at the pinned commit (80adc75514ac2cf2d7120cc436a1cbfa49ba0bc8).  This package is
model-authored and unreviewed; it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVIRONMENT = "jsbgym/environment.py"
TASKS = "jsbgym/tasks.py"
PROPERTIES = "jsbgym/properties.py"


class JsbGym(GymnasiumDriver):
    device_id = "jsbgym"
    env_id = "C172-HeadingControlTask-Shaping.STANDARD-NoFG-v0"
    env_module = "jsbgym"  # importing it runs gym.envs.registration.register at jsbgym/__init__.py:29
    native = "jsbgym.environment:NoFGJsbSimEnv"
    backends = {"fake": ".fake:FakeNoFGJsbSimEnv"}
    action_space_ref = f"{PROPERTIES}:93-101"
    display_name = "JSBGym Cessna 172 heading-control environment (FlightGear disabled)"
    vendor, model = "sryu1", "C172-HeadingControlTask-Shaping.STANDARD-NoFG-v0"
    tags = ["fixed-wing", "flight-control", "jsbsim", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("JSBGym provides reinforcement learning environments for the control of fixed-wing aircraft using "
             "the JSBSim flight dynamics model and implements the Gymnasium interface", source="vendor_doc",
             ref="README.md:8"),
        Fact("The documented use is gym.make(ENV_ID), then env.reset() and env.step(action), which returns "
             "observation, reward, terminated, truncated and info", source="vendor_doc", ref="README.md:67-73"),
        Fact("The FlightGear-disabled Cessna 172 HeadingControlTask environment is registered as "
             "C172-HeadingControlTask-Shaping.STANDARD-NoFG-v0", source="vendor_doc", ref="README.md:129"),
        Fact("The observation is an 11-tuple: altitude, pitch, roll, body velocities u, v, w, body rates p, q, r, "
             "altitude error and track error", source="vendor_doc", ref="README.md:158-172"),
        Fact("Actions are 3-tuples of floats in the range [-1, +1] describing the aileron, elevator and rudder "
             "commands", source="vendor_doc", ref="README.md:174-180"),
        Fact("The state space is a Box built from each state variable's min and max with dtype float64",
             source="upstream_code", ref=f"{TASKS}:231-234"),
        Fact("The action space is a Box built from each action variable's min and max with dtype float64",
             source="upstream_code", ref=f"{TASKS}:236-239"),
        Fact("The HeadingControlTask action variables are the aileron, elevator and rudder commands",
             source="upstream_code", ref=f"{TASKS}:279"),
        Fact("The altitude bound is -1400 to 85000 ft, the pitch bound is -pi/2 to pi/2 and the roll bound is "
             "-pi to pi", source="upstream_code", ref=f"{PROPERTIES}:19-26"),
        Fact("The body-frame velocity bounds u, v and w are -2200 to 2200 ft/s",
             source="upstream_code", ref=f"{PROPERTIES}:40-48"),
        Fact("The body-rate bounds p, q and r are -2*pi to 2*pi rad/s",
             source="upstream_code", ref=f"{PROPERTIES}:58-66"),
        Fact("The aileron, elevator and rudder command bounds are -1.0 to 1.0",
             source="upstream_code", ref=f"{PROPERTIES}:93-101"),
        Fact("The task's nine base state variables are altitude, pitch, roll, u, v, w, p, q and r",
             source="upstream_code", ref=f"{TASKS}:98-108"),
        Fact("The HeadingControlTask state adds the altitude error and the track error to the nine base variables",
             source="upstream_code", ref=f"{TASKS}:301-307"),
        Fact("The altitude error is bounded by the altitude bounds and the track error is bounded -180 to 180 deg",
             source="upstream_code", ref=f"{TASKS}:270-278"),
        Fact("The initial altitude is 5000 ft", source="upstream_code", ref=f"{TASKS}:97"),
        Fact("The initial heading is 270 deg", source="upstream_code", ref=f"{TASKS}:256"),
        Fact("The default episode time is 60 s", source="upstream_code", ref=f"{TASKS}:257"),
        Fact("The default agent interaction frequency is 5 Hz", source="upstream_code", ref=f"{ENVIRONMENT}:35"),
        Fact("The episode step budget is ceil(episode_time_s * step_frequency_hz) agent steps and steps_left is "
             "bounded 0 to that budget", source="upstream_code", ref=f"{TASKS}:295-299"),
        Fact("Each task step decrements steps_left and the task terminates when steps_left is zero or less, the "
             "last assessment reward is below MIN_STATE_QUALITY, or the altitude error exceeds "
             "MAX_ALTITUDE_DEVIATION_FT", source="upstream_code", ref=f"{TASKS}:418-431"),
        Fact("MIN_STATE_QUALITY is 0.0 and MAX_ALTITUDE_DEVIATION_FT is 1000 ft",
             source="upstream_code", ref=f"{TASKS}:262-263"),
        Fact("JSBSim integrates at 60 Hz and the environment runs JSBSIM_DT_HZ // agent_interaction_freq "
             "integration steps per agent step", source="upstream_code", ref=f"{ENVIRONMENT}:25-57"),
        Fact("The environment rejects an agent interaction frequency above JSBSIM_DT_HZ",
             source="upstream_code", ref=f"{ENVIRONMENT}:50-55"),
        Fact("The environment constructs the task with the agent interaction frequency and then takes the "
             "observation and action spaces from the task", source="upstream_code", ref=f"{ENVIRONMENT}:59-62"),
        Fact("step() calls the task for sim_steps_per_agent_step integration steps and returns observation, reward, "
             "terminated, False and info", source="upstream_code", ref=f"{ENVIRONMENT}:96-100"),
        Fact("reset(seed, options) seeds the environment, reinitialises or creates the simulation and returns the "
             "first observation and an info dict", source="upstream_code", ref=f"{ENVIRONMENT}:102-134"),
        Fact("NoFGJsbSimEnv is the training variant: it constructs the simulation with "
             "allow_flightgear_output=False", source="upstream_code", ref=f"{ENVIRONMENT}:225-246"),
        Fact("The package registers every aircraft/task/shaping setting and uses NoFGJsbSimEnv as the entry point "
             "when FlightGear is disabled", source="upstream_code", ref="jsbgym/__init__.py:18-29"),
        Fact("Those register calls run when the jsbgym module is imported, so the id is absent from the gymnasium "
             "registry until that import", source="upstream_code", ref="jsbgym/__init__.py:18-29"),
        Fact("Environment ids are built as aircraft-task-shaping-FG or NoFG-v0", source="upstream_code",
             ref="jsbgym/utils.py:39-51"),
        Fact("The simulation constructs an in-process jsbsim.FGFDMExec and sets sim_dt to 1/sim_frequency_hz",
             source="upstream_code", ref="jsbgym/simulation.py:39-46"),
    ]
    safe_state = ("the simulation stops advancing: step, reset and seed are refused after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation stays readable")
    #: The FAKE backend's contract (spec 05-fidelity FID-002): a pure-Python kinematic stand-in.  The bridge would
    #: derive the engine, determinism kind and lockstep clock from the backend; they are written out so the fake's
    #: whole contract reads in one place.  F0 is claimed because the stand-in integrates its own kinematic equations
    #: and never runs the JSBSim FDM.  The REAL simulator's contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeNoFGJsbSimEnv (pure-Python kinematic stand-in, no JSBSim)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 selects the seed the next reset records; the default "
                     "HeadingControlTask initial conditions are fixed and the fake's transition is deterministic, "
                     "so the same seed and actions repeat the same trajectory.  The seed does not reproduce a JSBSim "
                     "run: the fake backend is a separate kinematic stand-in and was not compared with JSBSim or a "
                     "physical Cessna 172.",
        },
        "timestep_ms": 200.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a hand-written kinematic stand-in, not JSBSim: no aerodynamic forces, no "
            "flight-dynamics integration, no contacts and no actuator, sensor or noise model; the upstream "
            "jsbsim.FGFDMExec is never executed, so fidelity level F0 is claimed for what this package deploys",
            "the observation is an 11-number Python list from the stand-in's own equations, not the JSBSim "
            "outputs listed in facts.md, and it was never compared with a JSBSim run",
            "the reward is a placeholder function of the stand-in's altitude and track errors; the upstream "
            "assessors and potential-based shaping rewards are not reproduced",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only; JSBSim "
            "has an optional set_simulation_time_factor (simulation.py:209-224) that the fake does not implement",
            "timestep_ms 200 is one stand-in agent step, matching the upstream agent interaction period of 12 "
            "JSBSim integration steps of 1/60 s each (environment.py:25-57); the fake does not integrate 12 physics "
            "steps, so its own step is the whole 200 ms",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "the seed is accepted and recorded, but the default HeadingControlTask initial conditions are fixed, "
            "so the seed alone does not change the first observation",
            "the fake has no rendering, no FlightGear output and none of the upstream visualisers",
        ],
    }
    #: The REAL simulator's contract (``--backend sim``), shallow-merged over the fake contract by
    #: ``_SimDriver.fidelity_for``.  Every value cites the pinned clone in the comment above it; a value the upstream
    #: does not state is named as unstated in ``gaps`` instead of being invented.
    fidelity_by_backend = {
        "sim": {
            # Simulation constructs jsbsim.FGFDMExec (simulation.py:39) and Simulation.run calls jsbsim.run()
            # (simulation.py:193); task_step calls sim.run() once per integration step (tasks.py:150-152).
            "engine": "jsbsim:FGFDMExec (JSBSim flight dynamics model)",
            # F1: JSBSim integrates the aircraft's flight dynamics (README.md:8; simulation.py:39 and :193), while
            # the package adds no actuator, sensor or observation-noise model (tasks.py:147-155 and :212).  Contact
            # is not exercised because every episode raises the landing gear (tasks.py:216-226); F2/F3 are not
            # claimed.
            "fidelity_level": "F1",
            # reset(seed) forwards the seed to gymnasium's Env.reset (environment.py:108), but the served
            # HeadingControlTask takes fixed initial conditions (tasks.py:387-398) and draws no random numbers.
            # The clone states no seed control over the JSBSim FDM and no repeated-run comparison, so no
            # determinism kind is claimed; the missing evidence is a gap below.
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) passes the seed to gymnasium's Env.reset (environment.py:108), and the "
                         "bridge's cap.world.seed.v1 stores that seed for the next reset, so a seed can be set at "
                         "any time.  The served HeadingControlTask returns fixed initial conditions "
                         "(tasks.py:387-398) and draws no random numbers, so the seed does not change its start "
                         "state.  The pinned source states no bit-identical replay guarantee for the JSBSim FDM "
                         "and no repeated-run comparison exists, so this contract makes no determinism claim.  "
                         "The fake backend is a different, separate contract.",
            },
            # The served NoFGJsbSimEnv sets JSBSIM_DT_HZ = 60 (environment.py:234; the base class has the same
            # default at :25); Simulation sets sim_dt = 1/sim_frequency_hz (simulation.py:46) and
            # jsbsim.set_dt(dt) (simulation.py:151), so the integration step is 1000/60 ms.  One agent step is
            # JSBSIM_DT_HZ // agent_interaction_freq = 12 of those steps, 200 ms
            # (environment.py:35 and :57; tasks.py:150-152).
            "timestep_ms": 1000.0 / 60.0,
            # Unpaced by default: wall_clock_dt starts None (simulation.py:50) and run() sleeps only when it is set
            # (simulation.py:194-195); NoFGJsbSimEnv never calls set_simulation_time_factor (simulation.py:209-224).
            "realtime_factor": 0,
            # Simulated time advances only inside task_step's sim.run() calls (tasks.py:150-152).
            "clock": "lockstep",
            # reset creates or reinitialises the Simulation from the task's initial conditions
            # (environment.py:109-115) and resets the episode state (tasks.py:450-454).
            "reset": "full",
            # The environment defines step (environment.py:70), reset (environment.py:102) and close
            # (environment.py:209) and no get_state/set_state (searched the class body at environment.py:11-256);
            # no checkpoint backend is configured for this driver.
            "snapshot_restore": False,
            "gaps": [
                "F1 flight dynamics, not F2: the three normalized control commands are written directly into JSBSim "
                "properties (tasks.py:147-148; properties.py:93-101) and the state is read directly from JSBSim "
                "properties (tasks.py:155 and :212); the package adds no actuator, sensor or observation-noise model",
                "contact fidelity is not claimed: _new_episode_init raises the landing gear at every episode start "
                "(tasks.py:216-226; simulation.py:246-249) and the task terminates once the altitude error exceeds "
                "1000 ft (tasks.py:263 and :421-431), so the served episodes exercise no ground contact",
                "timestep_ms 16.6667 is the JSBSim integration step 1/60 s (environment.py:234; "
                "simulation.py:46 and :151); one cap.world.step.v1 tick is one agent interaction of 12 such steps, "
                "200 ms (environment.py:35 and :57; tasks.py:150-152).  The upstream states no wall-clock duration "
                "for a step or reset, so none is declared (searched README.md and the jsbgym package)",
                "no wall-clock pacing by default: Simulation.wall_clock_dt starts None (simulation.py:50) and run() "
                "sleeps only when it is set (simulation.py:194-195); set_simulation_time_factor "
                "(simulation.py:209-224) is optional and NoFGJsbSimEnv does not call it, so realtime_factor is 0",
                "snapshot and restore are not offered: the environment defines step (environment.py:70), reset "
                "(environment.py:102) and close (environment.py:209) and no get_state/set_state (searched the class "
                "body at environment.py:11-256); no checkpoint backend is configured",
                "determinism is not claimed: the pinned source passes the reset seed to gymnasium's Env.reset "
                "(environment.py:108) but the served HeadingControlTask takes fixed initial conditions "
                "(tasks.py:387-398) and draws no random numbers; the clone states no seed control over the JSBSim "
                "FDM and no test repeats a run and compares state hashes (searched environment.py, tasks.py, "
                "simulation.py and README.md); the bridge's state hash also includes its episode and tick counters "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so identical state hashes from the same "
                "seed are not established",
                "the Cessna 172 is a JSBSim model, not a measured aircraft (aircraft.py:23; README.md:88), and the "
                "pinned source states no validation against a physical Cessna 172; F3 is not claimed and no "
                "physical device was compared with this simulator",
                "this contract is the sim backend only: the fake backend is the separate F0 stand-in and was not "
                "compared with this simulator",
            ],
        },
    }
