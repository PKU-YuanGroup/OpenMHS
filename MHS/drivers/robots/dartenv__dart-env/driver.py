"""OpenMHS driver for gh.dartenv/dart-env: the Copy-v0 algorithmic tape environment (a Gymnasium family driver).

The upstream clone is an old gym package; ``gym.envs.algorithmic.copy_:CopyEnv`` is the class the card names, and
``Copy-v0`` is its registration (``gym/envs/__init__.py:6-11``).  A GymnasiumDriver is configuration only: ``env_id``
names the environment and the bridge derives the contract from the environment's spaces.  ``cap.world.step.v1``
takes ``{ticks, action}`` with the action ``{items: [movement, write_flag, character]}``, ``cap.world.reset.v1``
takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import the clone (it is a legacy gym package and package code never imports upstream code), so the
``fake`` backend is the package's own pure Python tape environment (see fake.py).  A backend name that ``backends``
does not list (``sim``) is served by ``gym.make(env_id)`` (GymnasiumDriver.open_native); that path needs the
upstream package and its numpy/six dependencies and was not run here.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): the fake is a pure Python
event-driven analytic tape and write head that never integrates the upstream step, so it is F0.
``fidelity_by_backend["sim"]`` is the REAL simulator's complete contract: the legacy gym
``gym.envs.algorithmic.copy_:CopyEnv`` (Copy-v0), also F0 because its step is a discrete analytic transition
(``algorithmic_env.py:162-196``).  Its tape draw is seeded by ``gym.utils.seeding.np_random``
(``algorithmic_env.py:91-93``), but the deployed bridge's state hash also counts the episode and tick and reset
does not reset the class-level curriculum, so the sim contract claims no whole-path determinism.  Every clone
constant and rule cites a line of the clone at the pinned commit 43e5f8c17b534e180e2340ec2ef405950ad7f542; the
bridge-owned determinism and snapshot notes cite the SDK.  This package is model-authored and unreviewed: it is
checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ALGORITHMIC = "gym/envs/algorithmic/algorithmic_env.py"
COPY_ENV = "gym/envs/algorithmic/copy_.py"
REGISTRATION = "gym/envs/__init__.py"


class DartEnvCopy(GymnasiumDriver):
    device_id = "dart-env"
    env_id = "Copy-v0"
    native = "gym.envs.algorithmic:CopyEnv"
    backends = {"fake": ".fake:FakeCopyEnv"}
    display_name = "dart-env Copy-v0 (algorithmic tape world)"
    vendor, model = "dartenv", "Copy-v0"
    tags = ["algorithmic", "copy", "gym", "reinforcement-learning", "simulation", "world-model"]
    #: The environment is episodic and its own time limit can be shorter than one long command sequence; the first
    #: step after a terminal flag starts the next episode instead of being refused with a precondition error.
    autoreset = True
    facts = [
        Fact("Copy-v0 is registered with entry point gym.envs.algorithmic:CopyEnv and max_episode_steps=200",
             source="upstream_code", ref=f"{REGISTRATION}:6-11"),
        Fact("The action space is a three-tuple of Discrete spaces: left or right movement, a write flag with 2 "
             "values, and a character in 0 .. base - 1", source="upstream_code", ref=f"{ALGORITHMIC}:74-80"),
        Fact("The observation space is Discrete(base + 1): the character under the read head, and the blank index "
             "base when the head is out of bounds", source="upstream_code", ref=f"{ALGORITHMIC}:81-83"),
        Fact("The movements are left and right and the read head starts at index 0", source="upstream_code",
             ref=f"{ALGORITHMIC}:244-245"),
        Fact("The observation is the input character at the read head; a position below 0 or past the tape returns "
             "the blank index base", source="upstream_code", ref=f"{ALGORITHMIC}:251-261"),
        Fact("A correct write earns +1, a wrong character earns -0.5 and ends the episode, and a step without a "
             "write earns 0", source="upstream_code", ref=f"{ALGORITHMIC}:162-188"),
        Fact("The episode also ends when the write head reaches the target length, and a step that passes the "
             "time limit earns -1 and ends the episode", source="upstream_code", ref=f"{ALGORITHMIC}:186-192"),
        Fact("The time limit is input_width + len(target) + 4 steps", source="upstream_code",
             ref=f"{ALGORITHMIC}:198-203"),
        Fact("A reset draws a tape length of randint(3) + min_length and derives the target from that tape",
             source="upstream_code", ref=f"{ALGORITHMIC}:219-230"),
        Fact("The Copy task's target is the input tape itself", source="upstream_code", ref=f"{COPY_ENV}:12-13"),
        Fact("The minimum tape length starts at 2 (AlgorithmicEnv's starting_min_length default)",
             source="upstream_code", ref=f"{ALGORITHMIC}:49"),
        Fact("The environment raises min_length by one after its promotion window and caps it at 30",
             source="upstream_code", ref=f"{ALGORITHMIC}:205-217"),
        Fact("AlgorithmicEnv.seed seeds the environment from gym.utils.seeding", source="upstream_code",
             ref=f"{ALGORITHMIC}:91-93"),
        Fact("CopyEnv's constructor defaults are base=5 and chars=True", source="upstream_code",
             ref=f"{COPY_ENV}:9"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2; the gate serves this backend).  F0: a pure Python
    #: stand-in that re-implements the tape and write head and never imports or steps the upstream environment.
    fidelity = {
        "engine": "analytic:FakeCopyEnv (pure Python tape and write head, no gym or numpy)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's tape; the dynamics of the tape and write "
                     "head are deterministic, so one implementation repeats a trajectory for the same seed and "
                     "actions.  This package's fake draws tapes with Python's random.Random and upstream with "
                     "numpy's RandomState (algorithmic_env.py:91-93), so one seed gives different tapes on the two",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is an algorithmic input tape and write head, not a physical device: no rigid-body "
            "dynamics, contacts, actuators, sensors or noise are modelled",
            "the fake copies the upstream class-level curriculum: reset reinitializes the episode state, but "
            "AlgorithmicEnv.min_length and reward_shortfalls persist across resets (algorithmic_env.py:64, :73, "
            ":205-217), so a replay must start from the same curriculum state",
            "event-driven analytic model: timestep_ms 0 means no wall-clock or simulated duration advances; one "
            "step is one discrete transition, and only commands advance the world",
            "the fake draws tapes with Python's random.Random while upstream draws them with numpy's RandomState "
            "from gym.utils.seeding, so a seed does not give the same tape on the two implementations",
            "the registered TimeLimit wrapper with max_episode_steps=200 is not modelled; the environment's own "
            "time limit (input_width + len(target) + 4, at most 68 with the 30-character cap) ends an episode first",
            "the fake is a re-implementation of CopyEnv and AlgorithmicEnv and was not compared with the upstream "
            "environment, which was never imported or installed where the gate ran",
            "no rendering, PassiveEnvChecker or OrderEnforcing wrapper is modelled; the bridge serves the raw "
            "environment API",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "the published action limits are taken from the fake's Tuple of Discrete spaces (movement 0..1, write "
            "flag 0..1, character 0..4); their provenance names that fake, not an upstream_code citation",
            "autoreset is enabled: after terminated or truncated, the next step starts a new episode, while the "
            "output still reports the terminal flags of the last tick",
        ],
    }
    #: The REAL upstream simulator's contract: the legacy gym ``Copy-v0`` environment that the ``sim`` backend
    #: opens with ``gym.make``.  It is F0 like the fake, but it is a different implementation with its own seeding,
    #: step and gaps.  Every value cites the clone at the pinned commit.
    fidelity_by_backend = {
        "sim": {
            # gym.make("Copy-v0") resolves the registration (gym/envs/__init__.py:6-11) to
            # gym.envs.algorithmic.copy_:CopyEnv (copy_.py:8), a TapeAlgorithmicEnv/AlgorithmicEnv subclass
            # (algorithmic_env.py:242, :42), and adds the registered TimeLimit(200) wrapper
            # (gym/envs/registration.py:94-96).  The served step is the Python analytic transition of
            # algorithmic_env.py:162-196.  It steps no physics engine or physics library; numpy.RandomState is only
            # the tape RNG (gym/utils/seeding.py:11-19, algorithmic_env.py:227-228 and :263-264).
            "engine": "gym:gym.envs.algorithmic.copy_:CopyEnv (Copy-v0; pure Python analytic tape, no physics engine)",
            # F0 (spec 05-fidelity section 2.3): positions and state transitions are modelled directly.  step()
            # changes only the read head, write head, time and reward (algorithmic_env.py:162-196), and reset() only
            # the episode state (algorithmic_env.py:219-230); there is no force, contact, actuator or sensor
            # integration.
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                # The native RNG path is seeded: AlgorithmicEnv.seed calls seeding.np_random(seed) and stores the
                # returned RandomState (algorithmic_env.py:91-93; gym/utils/seeding.py:11-19); reset draws the tape
                # length with self.np_random.randint(3) (algorithmic_env.py:227) and each character with
                # self.np_random.randint(base) (algorithmic_env.py:263-264); step has no random draw (:162-196).
                # cap.world.seed.v1 stores the seed for the next reset
                # (MHS/sdk/src/mhs/bridge/gymnasium.py:1435 and :1796-1797), so seed_control is parameter.
                # No whole-path replay equality is claimed: the bridge's state hash includes the episode and tick
                # counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), the episode counter increments on every
                # reset (:1861-1862), and reset does not reset the class-level curriculum (algorithmic_env.py:64,
                # :73, :205-217) or the RNG stream unless a seed is supplied.  Successive resets of one endpoint
                # therefore do not compare, and no upstream trajectory or replay test was run here.
                "notes": "AlgorithmicEnv.seed calls gym.utils.seeding.np_random(seed) and stores the returned "
                         "numpy.random.RandomState (algorithmic_env.py:91-93; gym/utils/seeding.py:11-19). reset "
                         "draws the tape length with self.np_random.randint(3) (algorithmic_env.py:227) and each "
                         "character with self.np_random.randint(base) (algorithmic_env.py:263-264); step has no "
                         "random draw (:162-196). "
                         "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. "
                         "No whole-path replay equality is claimed: the deployed bridge's state_hash includes the "
                         "episode and tick counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), the episode "
                         "counter increments on every reset (:1861-1862), and reset does not reset the class-level "
                         "curriculum (algorithmic_env.py:64, :73, :205-217) or the RNG stream unless a seed is "
                         "supplied. Successive resets of one endpoint therefore do not compare, and no upstream "
                         "trajectory or replay test was run here.",
            },
            # The upstream states no physics timestep and no frame-skip constant: one step is one discrete
            # transition, and self.time increments by one per step (algorithmic_env.py:162-196, :168, :190).  0 is
            # the spec's event-driven analytic value (MHS-005 section 2.1 / FID-013), not a measured duration.
            "timestep_ms": 0,
            # step() and reset() never sleep or pace to the wall clock (algorithmic_env.py:162-196, :219-230), so
            # the simulator is not wall-clock paced: realtime_factor 0 (MHS-005 section 2.1 / FID-013).
            "realtime_factor": 0,
            # Only commands advance the world: self.time is reset to 0 (algorithmic_env.py:226) and advances only
            # inside step (algorithmic_env.py:168); there is no background clock.
            "clock": "lockstep",
            # reset reinitializes the episode variables: last_action, last_reward, both heads, episode total reward,
            # time, input_data and target (algorithmic_env.py:220-230).  It is partial, not full: the class-level
            # curriculum counters AlgorithmicEnv.min_length and reward_shortfalls persist (algorithmic_env.py:64,
            # :73, :205-217), and the np_random stream continues unless a seed is supplied.  Both are named in gaps.
            "reset": "partial",
            # CopyEnv and its bases define reset (algorithmic_env.py:219), step (:162) and seed (:91) and no
            # get_state/set_state; this driver also declares no checkpoint_by_backend, so the Gymnasium bridge's
            # snapshot_supported is false (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015).  The served backend offers
            # no snapshot or restore.
            "snapshot_restore": False,
            # The registered TimeLimit(200) wrapper is present (gym/envs/__init__.py:6-11,
            # gym/envs/registration.py:94-96) but inert: the environment's own time limit is input_width +
            # len(target) + 4 (algorithmic_env.py:198-203); CopyEnv's target is the input tape (copy_.py:12-13), so
            # this is 2 * input_width + 4, at most 68 because min_length is capped at 30 (:205-217) and randint(3)
            # is at most 2 (:227).  This is a fact about the served environment, not an omitted model, so it is not
            # in gaps.
            "gaps": [
                "the sim backend is the legacy gym Copy-v0 algorithmic tape and write head, not a physical device: "
                "no rigid-body dynamics, contacts, actuators, sensors or noise are modelled "
                "(algorithmic_env.py:162-196, :219-230)",
                "no physical device was compared with this model and the pinned source states no such validation "
                "(searched gym/envs/algorithmic/algorithmic_env.py, gym/envs/algorithmic/copy_.py, "
                "gym/envs/__init__.py and gym/wrappers/time_limit.py): F3 is not claimed",
                "the upstream states no physics timestep or frame-skip constant: step is one discrete transition "
                "that increments self.time by one (algorithmic_env.py:162-196, :168), reset sets self.time to 0 "
                "(:226), and neither sleeps, so timestep_ms 0 (event-driven analytic) and realtime_factor 0 are "
                "not upstream wall-clock constants",
                "no wall-clock pacing: neither step nor reset sleeps (algorithmic_env.py:162-196, :219-230); "
                "realtime_factor 0 and clock lockstep are what this driver serves",
                "the reset is partial: it reinitializes the episode variables (algorithmic_env.py:220-230) but the "
                "class-level curriculum counters AlgorithmicEnv.min_length and reward_shortfalls persist "
                "(algorithmic_env.py:64, :73, :205-217), and without a seed the np_random stream continues "
                "(algorithmic_env.py:227); a replay must start from the same curriculum and RNG state",
                "determinism is not claimed: the native tape draw is seeded (algorithmic_env.py:91-93, :227, "
                ":263-264), but the deployed bridge's state_hash includes the episode and tick counters "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), the episode counter increments on every reset "
                "(:1861-1862), and reset does not reset the class-level curriculum or the RNG stream, so successive "
                "resets of one endpoint do not compare and no upstream trajectory or replay test was run",
                "the bridge derives the Tuple action schema with structure but no per-element limits "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1086-1089), so the three action elements are checked by the "
                "environment's own assert (algorithmic_env.py:163), not by the runtime envelope; an invalid element "
                "fails the step as a device fault rather than an envelope refusal",
                "this driver sets autoreset = True: after terminated or truncated, the next step starts a new "
                "episode, while the output still reports the terminal flags of the last tick "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1486-1489)",
                "snapshot and restore are not offered: this driver declares no checkpoint_by_backend, so the "
                "Gymnasium bridge's snapshot_supported is false (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015), "
                "and CopyEnv and its bases define reset (algorithmic_env.py:219), step (:162) and seed (:91) and no "
                "get_state or set_state",
            ],
        },
    }
