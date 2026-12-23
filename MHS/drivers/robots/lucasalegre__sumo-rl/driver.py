"""OpenMHS driver for gh.lucasalegre/sumo-rl: the SUMO traffic-signal environment (a Gymnasium family driver).

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment (``sumo-rl-v0``) and the
bridge derives the contract from the environment's spaces.  This package serves the single-agent Gymnasium API
(``kwargs={"single_agent": True}`` at registration) on the single-intersection network used by the upstream gym
test: the action space is ``Discrete(num_green_phases)`` and the observation space is
``Box(0, 1, shape=(num_green_phases + 1 + 2 * len(lanes),))``.  ``cap.world.step.v1`` takes ``{ticks, action}``
with ``action.index`` bounded by the action space, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): it has no hardware backend and no operator-required
limit.

The ``sim`` backend is the upstream registration: ``env_module = "sumo_rl.environment"`` imports the module whose
module-level ``register(...)`` call (``sumo_rl/environment/__init__.py:6-10``) makes ``sumo-rl-v0``, and
``env_kwargs`` gives the single-intersection net and route files of the upstream gym test (``tests/gym_test.py:8-14``)
as absolute paths into the pinned clone.  The tested Debian Bookworm environment adds ``sumo`` and ``sumo-tools``,
recorded in ``sim.lock.json:environment.system_packages``.  ``sim.lock.json:environment.run_env`` sets
``SUMO_HOME=/usr/share/sumo``.  The ``fake`` backend remains a pure-Python stand-in for ``SumoEnvironment`` (see
fake.py).

The ``fidelity`` attribute is the complete fidelity contract of the fake backend as deployed (spec 05-fidelity
FID-002): every member of ``device.schema.json`` that applies to a simulator without a physical counterpart.  The
real SUMO environment the ``sim`` backend opens is declared separately in ``fidelity_by_backend["sim"]``.  Every
constant and rule cites a line of the clone at the pinned commit (86f0fc41401eeca724b2e8878f5020dc6d70c9b4).  Line
numbers under ``MHS/`` refer to OpenMHS main at ``a110d4c8``.  This package is model-authored and unreviewed.
``sim.lock.json:gate`` records the passing acceptance gate for the upstream SUMO backend.
"""

from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

ENV = "sumo_rl/environment/env.py"
SIGNAL = "sumo_rl/environment/traffic_signal.py"
OBS = "sumo_rl/environment/observations.py"
REGISTER = "sumo_rl/environment/__init__.py"
NET = "sumo_rl/nets/single-intersection/single-intersection.net.xml"
ROUTE = "sumo_rl/nets/single-intersection/single-intersection.rou.xml"
TEST = "tests/gym_test.py"
README = "README.md"
PYPROJECT = "pyproject.toml"

#: The gate runs from /tmp and mounts the OpenMHS tree at its own absolute path; the clone is then at
#: ``<tree>/robots/lucasalegre/sumo-rl``.  The driver package is ``<tree>/MHS/drivers/robots/<package>``, so the
#: tree root is ``Path(__file__).resolve().parents[4]``.  The upstream test passes these files relative to its
#: checkout (tests/gym_test.py:12-13); the sim backend gives SUMO absolute paths, which the rules allow for files
#: the upstream resolves against its own checkout.
_TREE = Path(__file__).resolve().parents[4]
_CLONE = _TREE / "robots" / "lucasalegre" / "sumo-rl"
NET_FILE = str(_CLONE / NET)
ROUTE_FILE = str(_CLONE / ROUTE)


class SumoRL(GymnasiumDriver):
    device_id = "sumo-rl"
    env_id = "sumo-rl-v0"
    #: Importing this module runs the module-level register(...) that creates sumo-rl-v0
    #: (sumo_rl/environment/__init__.py:3-10); the bridge imports it before gymnasium.make.
    env_module = "sumo_rl.environment"
    #: The configuration of the upstream gym test (tests/gym_test.py:8-14) and the single-intersection network;
    #: the paths are absolute so the sim environment does not depend on the gate's /tmp working directory.  The
    #: fake backend ignores them.
    env_kwargs = {
        "net_file": NET_FILE,
        "route_file": ROUTE_FILE,
        "num_seconds": 100,
    }
    seed = 0
    native = "sumo_rl.environment.env:SumoEnvironment"
    backends = {"fake": ".fake:FakeSumoEnvironment"}
    display_name = "SUMO-RL traffic signal control (single intersection, simulated)"
    vendor, model = "Lucas Alegre", "sumo-rl-v0"
    tags = ["sumo-rl", "sumo", "traffic-signal-control", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("sumo-rl-v0 is registered with entry point sumo_rl.environment.env:SumoEnvironment and kwargs "
             "single_agent=True", source="upstream_code", ref=f"{REGISTER}:6-10"),
        Fact("SumoEnvironment is a gymnasium.Env for traffic signal control with the SUMO simulator",
             source="upstream_code", ref=f"{ENV}:51-56"),
        Fact("The environment module raises ImportError when SUMO_HOME is not set", source="upstream_code",
             ref=f"{ENV}:8-12"),
        Fact("pyproject.toml declares sumolib>=1.14.0 and traci>=1.14.0 as the SUMO client libraries",
             source="upstream_code", ref=f"{PYPROJECT}:19-20"),
        Fact("The README installs SUMO with apt (sumo, sumo-tools, sumo-doc) and sets SUMO_HOME to "
             "/usr/share/sumo", source="vendor_doc", ref=f"{README}:35-45"),
        Fact("The constructor starts a temporary headless sumo instance to read traffic-light metadata. The "
             "default episode configuration also selects sumo because use_gui=False and render_mode=None",
             source="upstream_code", ref=f"{ENV}:99-181"),
        Fact("The constructor starts SUMO with traci.start on the net file, builds the traffic signals from that "
             "connection and closes the temporary connection", source="upstream_code", ref=f"{ENV}:166-181"),
        Fact("reset launches SUMO with the net and route files through traci.start; the constructor launches a "
             "temporary SUMO with the net file only", source="upstream_code", ref=f"{ENV}:166-271"),
        Fact("The constructor requires net_file and route_file", source="upstream_code", ref=f"{ENV}:96-97"),
        Fact("num_seconds, the simulated seconds of one episode, defaults to 20000", source="upstream_code",
             ref=f"{ENV}:102"),
        Fact("delta_time, the simulated seconds between actions, defaults to 5 and yellow_time defaults to 2",
             source="upstream_code", ref=f"{ENV}:106-107"),
        Fact("min_green defaults to 5 s and max_green defaults to 50 s", source="upstream_code",
             ref=f"{ENV}:108-109"),
        Fact("The constructor defaults sumo_seed to 'random'", source="upstream_code", ref=f"{ENV}:117"),
        Fact("A reset without a supplied seed retains the current sumo_seed", source="upstream_code",
             ref=f"{ENV}:266-271"),
        Fact("sim_max_time is begin_time plus num_seconds", source="upstream_code", ref=f"{ENV}:142"),
        Fact("reset closes the previous simulation, increments the episode, masks a supplied seed to 31 bits and "
             "starts SUMO again", source="upstream_code", ref=f"{ENV}:263-271"),
        Fact("For single_agent the reset returns (observation, info)", source="upstream_code", ref=f"{ENV}:280-281"),
        Fact("For single_agent step returns (observation, reward, terminated, truncated, info); terminated is "
             "always False and truncated is dones['__all__']", source="upstream_code", ref=f"{ENV}:305-313"),
        Fact("The episode truncates when sim_step is at least sim_max_time", source="upstream_code",
             ref=f"{ENV}:341-344"),
        Fact("close stops the SUMO simulation and sets self.sumo to None", source="upstream_code",
             ref=f"{ENV}:459-472"),
        Fact("sumo_seed is passed to SUMO as --seed unless it is 'random', which passes --random",
             source="upstream_code", ref=f"{ENV}:228-231"),
        Fact("The action space is Discrete(num_green_phases), one action per green phase", source="upstream_code",
             ref=f"{SIGNAL}:118"),
        Fact("The default reward is the change in cumulative vehicle delay, with waiting times divided by 100",
             source="upstream_code", ref=f"{SIGNAL}:232-236"),
        Fact("The default observation concatenates the one-hot green phase, a min-green flag, lane densities and "
             "lane queues", source="upstream_code", ref=f"{OBS}:38-43"),
        Fact("The observation space is Box from 0 to 1 with length num_green_phases + 1 + 2 * len(lanes)",
             source="upstream_code", ref=f"{OBS}:45-50"),
        Fact("The upstream gym test creates sumo-rl-v0 with the single-intersection network and num_seconds=100",
             source="upstream_code", ref=f"{TEST}:8-14"),
        Fact("The single-intersection network has two incoming lanes from the north and two from the west",
             source="upstream_code", ref=f"{NET}:41-55"),
        Fact("The single-intersection network declares two green phases and two yellow phases",
             source="upstream_code", ref=f"{NET}:58-63"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The bridge derives the
    #: engine, the determinism kind and the lockstep clock; they are written out so the whole contract reads in one
    #: place.  The real SUMO environment is declared in ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "sumo-rl:SUMO traffic signal control",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "A reset seed is masked to 31 bits and passed to SUMO as --seed (env.py:228-231, :269-270); "
                     "cap.world.seed.v1 queues a seed for the next reset that omits an explicit seed.  The fake "
                     "masks a supplied seed to 31 bits and initializes lane loads with random.Random using the "
                     "stored seed (fake.py:82-83,95-102); the real SUMO path is declared in "
                     "fidelity_by_backend['sim'].",
        },
        "timestep_ms": 5000.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake is an analytic/kinematic stand-in and models no vehicle dynamics, car-following, lane "
            "changing, routing, traffic-signal timing or TraCI interaction; the SUMO engine itself models traffic "
            "dynamics, and the real sim contract is declared separately in fidelity_by_backend['sim']",
            "no wall-clock pacing: realtime_factor 0, and each cap.world.step.v1 tick advances simulated time by "
            "timestep_ms (delta_time 5 s, env.py:106 and :143) only",
            "no physical intersection or traffic light is modelled, and the model was never validated against "
            "SUMO or a real intersection",
            "the fake backend is a pure-Python stand-in that returns Python floats (upstream returns float32 "
            "numpy arrays from TraCI), models one traffic signal with two green phases and four controlled lanes "
            "(the single-intersection network of tests/gym_test.py:8-14), and was not compared with the upstream "
            "environment",
            "snapshot and restore are not offered: SumoEnvironment exposes no get_state/set_state, and a reset "
            "closes and restarts the SUMO simulation (env.py:263-271)",
            "the sim backend is not this fake: it is declared in fidelity_by_backend['sim'] (SUMO through traci)",
        ],
    }
    #: The fidelity contract of the real simulator the ``sim`` backend opens (spec 05-fidelity section 2).  It
    #: overrides the fake contract selected above; F1 means SUMO's interacting vehicle dynamics, not a rigid-body
    #: contact engine.  The sim backend is the upstream registration plus the single-intersection files of the
    #: upstream test, run headless and without a camera.
    fidelity_by_backend = {
        "sim": {
            "engine": "Eclipse SUMO via TraCI, using SUMO-RL 1.4.5.",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "A supplied reset seed is masked to 31 bits and passed as --seed (env.py:269-271, "
                         ":228-231). A reset without an explicit seed uses a pending seed if present "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224), otherwise the first reset defaults to 0 "
                         "and later resets retain the last native seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3581-3596). The binding controls the seed passed to "
                         "SUMO and makes no replay-equality claim.",
            },
            "timestep_ms": 5000.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "SUMO advances individual vehicle traffic through one signalized intersection with two fixed "
                "routes and probabilistic inflows. SUMO-RL commands the phase and models yellow timing. The "
                "pinned clone does not identify the deployed car-following or lane-changing algorithms. No "
                "rigid-body contacts, physical actuator dynamics, or sensor noise are claimed "
                "(env.py:419-435; single-intersection.rou.xml:2-5; traffic_signal.py:163-203, :297-319; "
                "observations.py:36-50)",
                "no wall-clock pacing: realtime_factor 0. simulationStep() advances SUMO and getTime() reads its "
                "clock (env.py:285-288, :297-324, :419-423). The configured control interval is 5,000 ms "
                "(env.py:106); the upstream code assumes a nominal 1,000 ms native step and leaves the engine step "
                "length unset (env.py:212-235; traffic_signal.py:163-176,191-201).",
                "Each completed transition represents one 5,000 ms control period. This binding does not emit a "
                "simulated-duration receipt field (MHS/sdk/src/mhs/bridge/gymnasium.py:3242-3245,3272-3299; "
                "MHS/sdk/src/mhs/server.py:7447-7455).",
                "The SDK software latch blocks new step and reset calls and leaves the last published state "
                "readable. An in-flight call can finish. Episode shutdown uses SumoEnvironment.close(), including "
                "before a subsequent reset (env.py:263-273, :459-476; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3129-3141,3249-3278,3835-3866).",
                "The Debian SUMO executable version is unverified. The sumolib and traci pins identify the Python "
                "clients.",
                "The tested Debian Bookworm environment adds sumo and sumo-tools, recorded in "
                "sim.lock.json:environment.system_packages.",
                "sim.lock.json:environment.constraints lists the run pins for Gymnasium, PettingZoo, NumPy, pandas, "
                "Pillow, sumolib, and traci, including both SUMO clients at 1.15.0. environment.resolved lists the "
                "installed Python distributions.",
                "The configured simulator runs headless. Its default observation is a one-dimensional float32 "
                "feature vector, so the bridge exposes no camera or cap.world.render.v1 (env.py:99, :122, "
                ":133-136; observations.py:36-50; MHS/sdk/src/mhs/bridge/gymnasium.py:2976-3008).",
                "This binding declares no checkpoint profile and exposes no protocol snapshot or restore. Reset "
                "starts a fresh SUMO episode and rebuilds the traffic-signal state "
                "(MHS/sdk/src/mhs/driver/families.py:1923-1925; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214; env.py:259-281).",
                "the real observation is the default one-hot phase, min-green flag, lane densities and lane queues "
                "(observations.py:36-50); no smaller array is substituted",
            ],
        },
    }
