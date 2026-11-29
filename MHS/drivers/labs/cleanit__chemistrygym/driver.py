"""OpenMHS driver for gh.cleanit/chemistrygym: the ExtractWorld_0-v1 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
``cap.world.*`` contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where the
action is the environment's ``MultiDiscrete`` space shaped as ``{"values": [selector, multiplier]}``;
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated
(R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python stand-in for
``ExtractWorldEnv`` (see fake.py).  A backend name that ``backends`` does not list (``sim``) is served by importing
``env_module = "chemistrylab"``, whose module body runs the ``register(...)`` call that registers
``ExtractWorld_0-v1`` (chemistrylab/__init__.py:1-9), and then ``gym.make(env_id)`` (GymnasiumDriver.open_native).
The upstream environment implements the legacy gym API -- ``reset()`` takes no seed and ``step()`` returns the four
values ``(state, reward, done, {})`` (chemistrylab/extractworldgym/extractworld_v1_engine.py:50-67) -- so use
``gym==0.23.1`` for that legacy API. The package's tests exercise only the fake backend.

The class-level ``fidelity`` is the fake backend's contract: F0, the package's pure Python mass-transfer stand-in,
not chemistrylab.  The real simulator's own contract is ``fidelity_by_backend["sim"]``: the upstream environment steps
its own custom numpy extraction model in ``chemistrylab.extract_algorithms.separate``, which is analytic chemistry,
not rigid-body dynamics, so it is also F0 but with its own engine, determinism, timestep and gaps.  Every fact cites a
line of the clone at the pinned commit (f6536cbc30f06c8d326107a68725f46bb53cff15).  This package is model-authored
and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENGINE = "chemistrylab/extractworldgym/extractworld_v1_engine.py"
ENTRY = "chemistrylab/extractworldgym/extractworld_v1.py"
EXTRACTION = "chemistrylab/extract_algorithms/extractions/water_oil_v1.py"
SEPARATE = "chemistrylab/extract_algorithms/separate.py"
MATERIAL = "chemistrylab/chem_algorithms/material.py"
UTIL = "chemistrylab/chem_algorithms/util.py"
REGISTRATION = "chemistrylab/__init__.py"
DEMO = "tests/demo_ExtractWorld.py"


class ExtractWorld(GymnasiumDriver):
    device_id = "extractworld"
    env_id = "ExtractWorld_0-v1"
    env_module = "chemistrylab"                 # importing it runs register(...) (chemistrylab/__init__.py:1-9)
    native = "chemistrylab.extractworldgym.extractworld_v1:ExtractWorld_v1"
    backends = {"fake": ".fake:FakeExtractWorld"}
    display_name = "ChemistryLab ExtractWorld_0-v1"
    vendor, model = "cleanit", "ExtractWorld_v1"
    tags = ["chemistry", "extractworld", "reinforcement-learning", "simulation", "gymnasium", "gym"]
    facts = [
        Fact("ExtractWorld_0-v1 is registered with max_episode_steps=100", source="upstream_code",
             ref=f"{REGISTRATION}:8"),
        Fact("Importing chemistrylab runs the module-level register(...) call that registers ExtractWorld_0-v1; "
             "chemistrylab/__init__.py:1 imports register from gym.envs.registration", source="upstream_code",
             ref=f"{REGISTRATION}:1-9"),
        Fact("The upstream ExtractWorld demo imports chemistrylab before gym.make('ExtractWorld_0-v1')",
             source="upstream_code", ref=f"{DEMO}:1-7"),
        Fact("ExtractWorld_v1 is constructed with extraction='water_oil_2' and target_material='Na'",
             source="upstream_code", ref=f"{ENTRY}:44-49"),
        Fact("ExtractWorldEnv takes dt=0.01 s and stores it as self.dt (extractworld_v1_engine.py:18 and :26); the "
             "ExtractWorld_v1 subclass does not override it and step never reads the attribute",
             source="upstream_code", ref=f"{ENGINE}:18-26"),
        Fact("ExtractWorldEnv constructs Extraction without a dt argument (extractworld_v1_engine.py:33-36), so "
             "Extraction keeps its own dt=0.05 s default (water_oil_v1.py:15) and perform_action passes that "
             "self.dt to every vessel event queue (water_oil_v1.py:111)",
             source="upstream_code", ref=f"{ENGINE}:33-36"),
        Fact("ExtractWorld's step is the upstream's own custom numpy chemistry model: Extraction.perform_action "
             "(water_oil_v1.py:88-193) updates the vessels through Vessel event queues, which call separate.mix "
             "(separate.py:120-192) and separate.map_to_state (separate.py:44-118); no external physics engine is "
             "involved", source="upstream_code", ref=f"{SEPARATE}:44-118"),
        Fact("separate.map_to_state draws one np.random.rand() per layer pixel from numpy's global generator",
             source="upstream_code", ref=f"{SEPARATE}:89"),
        Fact("The observation_space assignment is commented out, so ExtractWorldEnv declares no observation space",
             source="upstream_code", ref=f"{ENGINE}:40"),
        Fact("reset() takes no seed argument, rebuilds the extraction vessels and returns the state, but does not "
             "restore self.n_steps", source="upstream_code", ref=f"{ENGINE}:25-55"),
        Fact("step() returns (state, reward, done, {}) and decrements n_steps, setting done when the counter reaches "
             "zero", source="upstream_code", ref=f"{ENGINE}:58-67"),
        Fact("After each step the state is regenerated by util.generate_state over the extraction vessels",
             source="upstream_code", ref=f"{ENGINE}:62"),
        Fact("ExtractWorldEnv defines reset, step, render and human_render and no get_state or set_state",
             source="upstream_code", ref=f"{ENGINE}:50-73"),
        Fact("Material.update_temperature only forwards to _update_properties, whose body returns an empty feedback "
             "list, so no thermal or pressure response is implemented", source="upstream_code",
             ref=f"{MATERIAL}:40-64"),
        Fact("separate.py fixes the Water, Oil and Air phase labels and colors and the density, polarity and "
             "partition constants as module-level arrays", source="upstream_code", ref=f"{SEPARATE}:6-38"),
        Fact("The layer map is a fixed 100-pixel vector", source="upstream_code", ref=f"{SEPARATE}:51"),
        Fact("generate_state returns one unnormalised [material matrix, solute matrix, layer vector] per vessel",
             source="upstream_code", ref=f"{UTIL}:73-132"),
        Fact("The action space is MultiDiscrete([self.n_actions, 5]): an operation selector plus a five-value "
             "multiplier", source="upstream_code", ref=f"{EXTRACTION}:56"),
        Fact("The multiplier is action[1] divided by 4, and 0 when action[1] is 0", source="upstream_code",
             ref=f"{EXTRACTION}:107"),
        Fact("action[0] routes to the nine operations documented by get_action_space: valve, three mixes, four "
             "transfers and done (8)", source="upstream_code", ref=f"{EXTRACTION}:109-190"),
        Fact("Every step starts with reward -1", source="upstream_code", ref=f"{EXTRACTION}:105"),
        Fact("done_reward is -100 when the second beaker holds no target material and otherwise 100 times the amount "
             "collected over the initial amount", source="upstream_code", ref=f"{EXTRACTION}:195-205"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's fidelity contract (spec 05-fidelity section 2).  F0: the stand-in is a pure Python
    #: mass-transfer placeholder and never runs the upstream extraction model.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit these engine, timestep or gaps.
    fidelity = {
        "engine": "analytic:FakeExtractWorld (pure Python mass-transfer stand-in; no chemistrylab)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "none",
            "notes": "ExtractWorldEnv.reset() accepts no seed and rebuilds a fixed vessel setup, so the seed that "
                     "cap.world.reset.v1 echoes labels the episode but does not change the initial state; the same "
                     "actions from a fresh reset repeat exactly",
        },
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake models the action interface and a simple mass transfer, not the "
            "chemistry; the vessel event queue, phase separation, spectra and thermodynamics of the upstream "
            "extraction are not implemented",
            "the upstream environment declares no observation_space (the assignment is commented out at "
            "extractworld_v1_engine.py:40); the fake returns a compact three-vessel state (three 4x10 material "
            "matrices, 4x4 solute matrices and 5-value layer vectors) instead of the upstream state (three "
            "total_num_material x 10 material matrices, total_num_material x total_num_material solute matrices and "
            "100-pixel layer vectors; material.py defines 26 direct Material subclasses at this commit), so "
            "observation sizes differ from the real environment",
            "the fake ignores the reset seed, matching the upstream reset() signature, so cap.world.reset.v1's seed "
            "only labels the episode",
            "the fake's timestep_ms 10 is a placeholder copied from ExtractWorldEnv's self.dt = 0.01 s "
            "(extractworld_v1_engine.py:18 and :26), which the upstream step never reads; the real non-Done step "
            "pushes the extraction queues with its own dt = 0.05 s (water_oil_v1.py:15 and :111), which the sim "
            "contract's gaps declare as an event-queue interval, not a fixed timestep",
            "no rendering: the fake does not implement render() or human_render(), and cap.world.render.v1 is not "
            "bound",
            "no physical device is modelled and the fake was never compared with a run of the upstream environment",
        ],
    }
    #: The SIM backend's own contract, served by ``gymnasium.make("ExtractWorld_0-v1")`` after importing
    #: ``chemistrylab``.  Each value cites the upstream line that states it at the pinned commit, or the SDK line for
    #: behavior the Gymnasium bridge owns.
    #: ``engine``: the step is the upstream's own custom numpy extraction model -- ``Extraction.perform_action``
    #: (water_oil_v1.py:88-193) updates the vessels through ``separate.mix`` (separate.py:120-192) and
    #: ``separate.map_to_state`` (separate.py:44-118); there is no external physics library.
    #: ``fidelity_level`` F0: the model is analytic chemistry, not rigid-body dynamics with contacts, so F1 is not
    #: claimed; the gaps state the missing dynamics (MHS/spec/05-fidelity.md section 2.3).
    #: ``determinism`` none: ``reset()`` accepts no seed (extractworld_v1_engine.py:50) and ``map_to_state`` draws
    #: an unseeded ``np.random.rand()`` per layer pixel (separate.py:89); nothing selects a seed, so a run does not
    #: repeat and ``cap.world.seed.v1`` cannot control it.
    #: ``timestep_ms`` 0: the model is event-driven, not a fixed-step integrator.  ``Extraction`` keeps its own
    #: default dt = 0.05 s (water_oil_v1.py:15) because ExtractWorldEnv passes no dt to it
    #: (extractworld_v1_engine.py:33-36); a non-Done action passes that self.dt to the vessel event queues
    #: (water_oil_v1.py:111), while the Done action pushes no queue and advances nothing
    #: (water_oil_v1.py:189-193).  The 0.05 s interval is therefore a nominal event-queue duration, not a fixed
    #: engine timestep; one tick has no fixed simulated duration, and the gaps state this.  The environment's own
    #: self.dt = 0.01 s (extractworld_v1_engine.py:18 and :26) is stored and never read.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: each non-Done step runs the extraction synchronously and the
    #: environment does not sleep (extractworld_v1_engine.py:58-67); only the demo sleeps between calls
    #: (tests/demo_ExtractWorld.py:33).
    #: ``reset`` partial: reset rebuilds the extraction vessels and state but does not restore self.n_steps
    #: (extractworld_v1_engine.py:25 and :50-55), so the environment's own step counter survives a reset.
    #: ``snapshot_restore`` false: the clone defines reset, step, render and human_render and no get_state/set_state
    #: (extractworld_v1_engine.py:50-73), and the driver configures no json_state_v1 checkpoint, so the Gymnasium
    #: bridge has no protocol snapshot support (MHS/sdk/src/mhs/bridge/gymnasium.py:992-997,1013-1015).
    fidelity_by_backend = {
        "sim": {
            "engine": "analytic:chemistrylab.extract_algorithms.separate (custom numpy extraction model)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset() accepts no seed (extractworld_v1_engine.py:50) and separate.map_to_state draws an "
                         "unseeded np.random.rand() for every layer pixel (separate.py:89); nothing seeds numpy's "
                         "generator, so the same actions from a fresh reset do not repeat and cap.world.seed.v1 "
                         "cannot control a run",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "reset is partial: reset rebuilds the extraction vessels and state but does not restore "
                "self.n_steps (extractworld_v1_engine.py:25 and :50-55), so the environment's own episode counter is not "
                "reset after an episode",
                "no fixed engine timestep: the model is event-driven. A non-Done action pushes the vessel event "
                "queues with Extraction.dt = 0.05 s (water_oil_v1.py:15,111), but a Done action pushes no queue and "
                "advances nothing (water_oil_v1.py:189-193); timestep_ms is 0 and one served tick has no fixed "
                "simulated duration",
                "absence of dynamics: no rigid-body, contact, fluid or thermal dynamics; the material amounts, phase "
                "separation and 100-pixel layer map are updated by the custom analytic model in separate.mix "
                "(separate.py:120-192) and separate.map_to_state (separate.py:44-118), not by a physics engine",
                "the served chemistry is one fixed scenario: water_oil_2 with target Na (extractworld_v1.py:43-49) "
                "and the fixed H2O, Na, Cl and C6H14 plus Air materials (extractworld_v1.py:8-29; "
                "water_oil_v1.py:71-79; vessel.py:48); no other chemistry, phase or initial amount is selectable. The "
                "phase "
                "densities, polarities and colors are not the separate.py:6-38 module defaults: the served calls pass "
                "each Material's values (vessel.py:455,465,475,542)",
                "temperature and pressure are static material attributes: Material.__init__ stores _temperature and "
                "_pressure (material.py:28-29) and util.generate_state reads them from each material (util.py:94-99); "
                "Material.update_temperature only calls _update_properties, whose body returns an empty feedback list "
                "(material.py:40-64), so no thermal or pressure response is modelled",
                "the observation has no declared observation_space (the assignment is commented out at "
                "extractworld_v1_engine.py:40); every step returns util.generate_state's unnormalised arrays (three "
                "vessels, each a total_num_material x 10 material matrix, a total_num_material x total_num_material "
                "solute matrix and a 100-value layer vector; util.py:73-132), whose size follows "
                "Material.__subclasses__() (material.py:583)",
                "the layer map is a fixed 100-pixel discretisation (n_vessel_pixels=100 at "
                "extractworld_v1_engine.py:20; the 100-entry vector is built in separate.py:51), not a continuous "
                "phase field",
                "random layer placement is unseeded: separate.map_to_state draws np.random.rand() per pixel "
                "(separate.py:89), reset accepts no seed (extractworld_v1_engine.py:50) and no seeding code exists, "
                "so a layer-dependent drain can vary from run to run",
                "no wall-clock pacing: realtime_factor 0; each non-Done step runs the extraction synchronously and the "
                "environment does not sleep (extractworld_v1_engine.py:58-67), while only the demo sleeps between "
                "calls (tests/demo_ExtractWorld.py:33)",
                "snapshot and restore are not offered: the clone defines reset, step, render and human_render and no "
                "get_state/set_state (extractworld_v1_engine.py:50-73), and the driver configures no json_state_v1 "
                "checkpoint, so the Gymnasium bridge has no protocol snapshot support "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:992-997,1013-1015)",
                "no physical device was compared and the model is not validated against a measured extraction; F3 is "
                "not claimed",
            ],
        },
    }
