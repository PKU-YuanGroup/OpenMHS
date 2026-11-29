"""OpenMHS driver for gh.chemgymrl/chemgymrl: the GenWurtzExtract-v2 chemistry bench (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}``; the action is
``{index}`` because the bench's action space is ``gym.spaces.Discrete``, ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The gate never imports the upstream package or the clone, so the ``fake`` backend is the package's own stand-in for
``chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2`` (see fake.py).  A backend name that ``backends`` does
not list (``sim``) is served by importing ``env_module = "chemistrylab"``, whose module body runs the ``register``
call at chemistrylab/__init__.py:15-18, and then ``gymnasium.make("GenWurtzExtract-v2")``
(GymnasiumDriver.open_native); that path needs the upstream package installed and was not run here.

``fidelity`` is the fake backend's contract: the package stand-in is F0 and runs no chemistrylab dynamics.
``fidelity_by_backend["sim"]`` is the real upstream simulator's own contract (F0: an event-driven chemistry model
whose engine is ``chemistrylab`` with numba layer-separation kernels).  Every upstream constant and rule below cites
a line of the clone at the pinned commit (ab8227b6b33f13617b7e551bdf6b894df7eec68d); the Gymnasium bridge behavior
cites the SDK.  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "chemistrylab/__init__.py"
BENCH = "chemistrylab/benches/general_bench.py"
EXTRACT = "chemistrylab/benches/extract_bench.py"
CHARACTERIZATION = "chemistrylab/benches/characterization_bench.py"
REACTION = "chemistrylab/reactions/available_reactions/chloro_wurtz.json"


class GenWurtzExtract(GymnasiumDriver):
    device_id = "genwurtz-extract"
    env_id = "GenWurtzExtract-v2"
    env_module = "chemistrylab"                    # importing it runs register(...) at chemistrylab/__init__.py:15-18
    native = "chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2"
    backends = {"fake": ".fake:FakeGeneralWurtzExtract"}
    display_name = "ChemGymRL GenWurtzExtract-v2 extraction bench"
    vendor, model = "ChemGymRL", "GenWurtzExtract-v2"
    tags = ["chemistry", "extraction", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing chemistrylab runs a module-level registration: chemistrylab/__init__.py imports register "
             "from gymnasium (line 11) and calls register(id='GenWurtzExtract-v2', "
             "entry_point='chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2') at lines 15-18, so importing "
             "chemistrylab makes the id available to gymnasium.make", source="upstream_code", ref=f"{INIT}:11-18"),
        Fact("GenWurtzExtract-v2 is registered with entry point "
             "chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2", source="upstream_code",
             ref=f"{INIT}:15-18"),
        Fact("The registration passes only id and entry_point: there is no max_episode_steps wrapper, so the "
             "environment's own max_steps is the only step bound", source="upstream_code", ref=f"{INIT}:15-18"),
        Fact("GenBench defaults max_steps to 50", source="upstream_code", ref=f"{BENCH}:68"),
        Fact("The episode ends when the selected Action is terminal or the step counter reaches max_steps",
             source="upstream_code", ref=f"{BENCH}:213"),
        Fact("GenBench counts n_actions as one action per parameter row of every Action",
             source="upstream_code", ref=f"{BENCH}:85"),
        Fact("GenBench builds a discrete action space as gym.spaces.Discrete(self.n_actions)",
             source="upstream_code", ref=f"{BENCH}:99"),
        Fact("GeneralWurtzExtract_v2 has nine Action entries and its amounts parameters hold five rows each "
             "(np.linspace(0.2, 1, 5).reshape([5, 1])); the last Action holds one row, so the flattened list has "
             "5 + 5 + 5 + 5 + 5 + 5 + 5 + 5 + 1 = 41 discrete actions",
             source="upstream_code", ref=f"{EXTRACT}:166-179"),
        Fact("A discrete action is an index into the flattened (Action, parameter row) list, not into the nine "
             "Action entries", source="upstream_code", ref=f"{BENCH}:229"),
        Fact("The last parameter row of GeneralWurtzExtract_v2 is terminal", source="upstream_code",
             ref=f"{EXTRACT}:178"),
        Fact("The extraction bench's shelf has three working vessels", source="upstream_code", ref=f"{EXTRACT}:165"),
        Fact("GeneralWurtzExtract_v2 observes layers and targets", source="upstream_code", ref=f"{EXTRACT}:186"),
        Fact("CharacterizationBench measures 100 layer values per vessel and a target vector whose length is the "
             "number of targets", source="upstream_code", ref=f"{CHARACTERIZATION}:66-70"),
        Fact("encode_target returns a one-hot vector over the targets", source="upstream_code",
             ref=f"{CHARACTERIZATION}:177-186"),
        Fact("The chloro-wurtz reaction file lists seven products", source="upstream_code", ref=f"{REACTION}:9-16"),
        Fact("GeneralWurtzExtract_v2 loads the chloro-wurtz PRODUCTS as its targets", source="upstream_code",
             ref=f"{EXTRACT}:181"),
        Fact("The observation space is gym.spaces.Box(0, 1, observation_shape, dtype=np.float32)",
             source="upstream_code", ref=f"{BENCH}:90"),
        Fact("reset accepts seed and options, reseeds numpy's global generator and the action space, draws a "
             "target uniformly from targets, and returns (observation, {})", source="upstream_code",
             ref=f"{BENCH}:235-240"),
        Fact("step applies the selected action, advances every working vessel and returns "
             "(state, reward, done, False, {})", source="upstream_code", ref=f"{BENCH}:201-222"),
        Fact("Most actions advance a vessel by dt=0.01 s; the two solvent pours and the final mixing action use "
             "dt=0 and the final Action is terminal", source="upstream_code", ref=f"{EXTRACT}:169-178"),
        Fact("The bench metadata declares rgb_array rendering at 10 frames per second", source="upstream_code",
             ref=f"{EXTRACT}:152-155"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    fidelity_level = "F0"
    #: The class-level contract is the FAKE backend's (fake.py:1-17: a pure Python stand-in that models the
    #: interface, not the chemistry).  The real simulator's complete contract is ``fidelity_by_backend["sim"]``
    #: below.  The bridge derives the lockstep clock; the whole fake contract is written out so it reads in one place.
    fidelity = {
        "engine": "analytic:FakeGeneralWurtzExtract (stand-in, no chemistrylab dynamics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) uses Python's random.Random(seed) to choose the target and resets its "
                     "placeholder vessel fills to fixed values; upstream reset(seed) seeds numpy's global generator "
                     "and the action space (general_bench.py:235-240), so one seed does not select the same target "
                     "in the fake and upstream, and no trajectory was compared with the upstream environment",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a stand-in, not the upstream chemistry simulator: it does not model vessels, material "
            "amounts, spectra, events or the reward generator, and its layer and target values are placeholders; "
            "it does not run the upstream numba layer-separation kernels (vessel.py:524,553; separate.py:20,175)",
            "the fake advances a step counter and updates placeholder vessel fills and mix counters only; upstream "
            "is event-driven, not a fixed-timestep integrator, because each Action carries its own dt (0.01 s for "
            "most actions, 0 for the solvent pours and the final mix), so timestep_ms is declared 0 for both backends",
            "the action count follows the flattened (Action, parameter row) list and the terminal flag of the last "
            "Action, but the fake does not execute the named events",
            "no physical device is modelled and the model was never validated against one",
            "reset options are accepted and ignored, as the upstream reset does not read them",
            "no rendering, no snapshot or restore (the environment exposes no get_state/set_state), and no "
            "wall-clock pacing",
            "the fake returns the full observation shape (three vessels, each with 100 layer values and a "
            "seven-element target one-hot) but the values are placeholder data",
        ],
    }
    #: The sim backend's own contract: the REAL upstream simulator, not the stand-in above.  The upstream values are
    #: read from the pinned source at ab8227b6b33f13617b7e551bdf6b894df7eec68d; the bridge state-hash behavior cites
    #: the SDK.
    #: engine: a step applies vessel events and the numba layer-separation kernels
    #: (chemistrylab/extract_algorithms/separate.py:20,175, called from chemistrylab/vessel.py:524,553); no physics
    #: engine is stepped.
    #: fidelity_level F0: the bench applies discrete vessel state transitions (general_bench.py:201-222) and an
    #: analytic layer map (separate.py:20-22,175-177, called from vessel.py:553); it has no rigid-body, contact,
    #: actuator or sensor dynamics, so F0 of MHS-005 section 2.3 is the claim.
    #: determinism none/none: reset(seed) calls np.random.seed(seed), seeds the action space and draws the target
    #: with np.random.choice (general_bench.py:235-240), but separate.map_to_state draws np.random.rand inside a
    #: numba nopython kernel (separate.py:20,126); numba's RNG is not seeded by numpy's global seed, so the same
    #: seed does not repeat the layer map.  cap.world.seed.v1 stores a seed for the next reset, but no trajectory
    #: repeatability is established; the Gymnasium bridge also mixes an incrementing episode counter into its state
    #: hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397,1862).
    #: timestep_ms 0.0: event-driven; each Action carries dt 0.01 s or 0 (extract_bench.py:169-178), passed to
    #: push_event_to_queue (general_bench.py:184,189).  There is no fixed integration interval.
    #: realtime_factor 0: step has no sleep or wall-clock pacing (general_bench.py:201-222); render_fps 10
    #: (extract_bench.py:152-155) is a rendering rate, and the source states no wall-clock step duration.
    #: clock lockstep: only step advances the vessel state (general_bench.py:201-222); reset restores the start
    #: (general_bench.py:224-240).
    #: reset full: reset sets steps=0, calls shelf.reset(target) and rebuilds the action list (general_bench.py:224-240).
    #: snapshot_restore false: GenBench defines step (general_bench.py:192) and reset (:235) and no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "chemistrylab:GenWurtzExtract-v2 (numba layer-separation kernels)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed) calls np.random.seed(seed), seeds the action space and draws the target with "
                         "np.random.choice (general_bench.py:235-240), but separate.map_to_state draws np.random.rand "
                         "(separate.py:126) inside a numba nopython kernel (separate.py:20); numba's RNG state is not "
                         "seeded by numpy's global seed, so the same seed does not repeat the layer placement. "
                         "cap.world.seed.v1 stores a seed for the next reset but cannot make the trajectory "
                         "reproducible; the Gymnasium bridge also includes an incrementing episode counter in its "
                         "state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397,1862). No upstream "
                         "trajectory was run or compared here.",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F0 analytic chemistry, not a physical device: the bench applies discrete vessel events "
                "(extract_bench.py:169-178; general_bench.py:201-222) and an analytic layer map "
                "(separate.py:20-22,175-177), and models no rigid-body dynamics, contacts, continuum fluid mechanics, "
                "robot actuators or sensors",
                "the chemistry is simplified separation bookkeeping: mixing and layer placement are the numba "
                "separate.mix and separate.map_to_state model (vessel.py:524,553; separate.py:20,175), not a "
                "first-principles thermodynamic or kinetic solver. GeneralWurtzExtract_v2 passes no default_events "
                "and its actions are drain/pour/mix (extract_bench.py:169-178,183-189), so the Reaction solve_ivp "
                "path (reaction.py:227) is not stepped by this bench",
                "the observation is a computed characterization, not a sensor reading: layers from "
                "separate.map_to_state and a one-hot target (characterization_bench.py:66-70,150-154,177-186; "
                "extract_bench.py:186), with no spectra in this bench's observation list and no sensor noise",
                "timestep_ms is 0 because the environment is event-driven: each Action carries dt 0.01 s or 0 "
                "(extract_bench.py:169-178), passed to push_event_to_queue (general_bench.py:184,189); there is no "
                "fixed integration interval",
                "the layer map is not reproducible from the reset seed: separate.map_to_state draws np.random.rand "
                "(separate.py:126) inside a numba nopython kernel (separate.py:20,175) whose RNG state is not seeded "
                "by reset's np.random.seed (general_bench.py:237), so the same seed does not repeat the layer "
                "placement; the Gymnasium bridge's state hash also includes an incrementing episode counter "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397,1862)",
                "no wall-clock pacing: realtime_factor 0; step contains no sleep (general_bench.py:201-222) and the "
                "upstream states no wall-clock duration for a step. The metadata's render_fps 10 "
                "(extract_bench.py:152-155) is a rendering rate, not a step rate",
                "reset accepts options but does not read them (general_bench.py:235-240)",
                "snapshot and restore are not offered: GenBench defines step (general_bench.py:192) and reset "
                "(general_bench.py:235) and no get_state/set_state",
                "no physical device is modelled and no physical device was compared; F3 is not claimed",
            ],
        },
    }
