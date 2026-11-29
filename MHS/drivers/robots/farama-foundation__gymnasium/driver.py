"""OpenMHS driver for gh.farama-foundation/gymnasium: the CartPole-v1 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by
``Discrete(2)`` (0 or 1), ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import gymnasium (see fake.py), so the ``fake`` backend is the package's own pure Python CartPole.  A
backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver
.open_native); that path needs the upstream package (Python 3.11 or newer, numpy) and was not run here (README.md).

The class-level ``fidelity`` is the FAKE backend's own contract: ``fake.py`` is a pure Python stand-in that
re-implements the CartPole equations and euler step, never calls the upstream ``CartPoleEnv.step``, and was not
compared with it, so its level is F0.  The REAL simulator's complete contract is
``fidelity_by_backend["sim"]``: ``gymnasium.make("CartPole-v1")`` builds the upstream ``CartPoleEnv``, which
integrates the same equations with NumPy (F1).  Every constant and rule cites a line of the clone at the pinned
commit (d77197c284406e6094c9d1a74d4988a8749ce849).  This package is model-authored and unreviewed: it is checked on
the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

CARTPOLE = "gymnasium/envs/classic_control/cartpole.py"


class CartPole(GymnasiumDriver):
    device_id = "cartpole"
    env_id = "CartPole-v1"
    native = "gymnasium.envs.classic_control.cartpole:CartPoleEnv"
    backends = {"fake": ".fake:FakeCartPoleEnv"}
    action_space_ref = f"{CARTPOLE}:151"
    display_name = "Gymnasium CartPole-v1 (classic control)"
    vendor, model = "Farama Foundation", "CartPole-v1"
    tags = ["cartpole", "classic-control", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The action space is Discrete(2): the integer action 0 or 1", source="upstream_code",
             ref=f"{CARTPOLE}:151"),
        Fact("Action 1 pushes the cart with +force_mag and any other action with -force_mag", source="upstream_code",
             ref=f"{CARTPOLE}:171"),
        Fact("The physics constants are gravity 9.8, masscart 1.0, masspole 0.1, length 0.5 (half the pole's "
             "length), force_mag 10.0 and tau 0.02 s between state updates, integrated with the euler scheme",
             source="upstream_code", ref=f"{CARTPOLE}:125-133"),
        Fact("The failure thresholds are 12 degrees for the pole angle and 2.4 for the cart position",
             source="upstream_code", ref=f"{CARTPOLE}:136-137"),
        Fact("The episode terminates when the cart position or the pole angle passes its threshold",
             source="upstream_code", ref=f"{CARTPOLE}:199-204"),
        Fact("The observation is [cart position, cart velocity, pole angle, pole angular velocity] with the bounds "
             "+-4.8, +-inf, about +-0.418 rad (24 degrees) and +-inf", source="upstream_code",
             ref=f"{CARTPOLE}:44-51"),
        Fact("The reward is +1 for every step, including the step that terminates the episode, and 0 after it",
             source="upstream_code", ref=f"{CARTPOLE}:206-221"),
        Fact("CartPole-v1 is registered with max_episode_steps=500", source="upstream_code",
             ref="gymnasium/envs/__init__.py:26-32"),
        Fact("CartPoleEnv.step never truncates: the time limit is the TimeLimit wrapper that gymnasium.make adds",
             source="upstream_code", ref=f"{CARTPOLE}:226"),
        Fact("A reset draws the four state values uniformly from (-0.05, 0.05)", source="upstream_code",
             ref=f"{CARTPOLE}:238-243"),
        Fact("The reset option low or high replaces a bound of that draw (low must not exceed high)",
             source="upstream_code", ref="gymnasium/envs/classic_control/utils.py:35-44"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake.py`` is a pure Python stand-in: it re-implements the CartPole equations and euler step (fake.py:110-124)
    #: but never calls the upstream ``CartPoleEnv.step`` (gymnasium/envs/classic_control/cartpole.py:165-227), so its
    #: level is F0.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below and does not
    #: inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not the upstream environment: the real step is CartPoleEnv.step (cartpole.py:165-227).
        "engine": "analytic:FakeCartPoleEnv (pure Python stand-in; upstream CartPoleEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random at fake.py:96-100 and draws the four start values at :100.
            # Upstream reset calls super().reset(seed=seed) (cartpole.py:235), which seeds numpy's generator
            # (gymnasium/core.py:169-171), and draws from it (cartpole.py:243).
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 reseeds the fake's Python random.Random (fake.py:96-100), "
                     "which draws the four start values (fake.py:100); upstream reset calls super().reset(seed=seed) "
                     "(cartpole.py:235), which seeds numpy's generator (gymnasium/core.py:169-171), and draws from "
                     "it (cartpole.py:243), so one seed gives different trajectories on the two. cap.world.seed.v1 "
                     "stores the seed for the next reset, so seed_control is parameter",
        },
        # The fake copies tau = 0.02 s (cartpole.py:132) and applies it once per step (fake.py:120-123).
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics in a physics engine: no physics engine is integrated; the stand-in's only motion "
            "is the hand-copied euler step (fake.py:110-124), which re-implements cartpole.py:177-195 but is not the "
            "upstream implementation and was not compared with it",
            "the fake draws the start state from Python's random.Random and returns Python lists and floats; "
            "upstream seeds numpy's generator (cartpole.py:235; gymnasium/core.py:169-171), draws from it "
            "(cartpole.py:243), stores float64 state (cartpole.py:197) and returns a float32 observation "
            "(cartpole.py:227), so a seed and a trajectory can differ between the two",
            "the fake re-implements the 500-step TimeLimit truncation itself (fake.py:137-140) instead of the "
            "wrapper gymnasium.make adds (gymnasium/envs/__init__.py:26-32; gymnasium/wrappers/common.py:130-136); "
            "it has no PassiveEnvChecker, OrderEnforcing or renderer",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (the copied tau "
            "0.02 s, cartpole.py:132) only",
            "no physical device is modelled and the fake was never validated against one: F3 is not claimed",
            "snapshot and restore are not offered: the fake, like CartPoleEnv, exposes no get_state/set_state",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The sim backend is
    #: ``gymnasium.make("CartPole-v1")`` (GymnasiumDriver.open_native): it builds the registered CartPoleEnv
    #: (gymnasium/envs/__init__.py:26-32) and wraps it in a TimeLimit.  Every value below cites the upstream line
    #: that states it; where the clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: CartPoleEnv.step computes the equations with numpy (np.cos, np.sin, np.square) and applies
            # its own euler or semi-implicit euler integrator; there is no separate physics library
            # (cartpole.py:133 and :172-195).
            "engine": "custom:gymnasium.envs.classic_control.cartpole:CartPoleEnv (NumPy euler integration; no "
                      "separate physics engine)",
            # F1: rigid-body equations of motion for the cart and pole (cartpole.py:177-195), integrated with tau
            # 0.02 s (:132).  There is no contact, friction, actuator, sensor or noise model (see gaps), so F2 is
            # not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # CartPoleEnv.reset calls super().reset(seed=seed) (cartpole.py:235), which seeds self.np_random
                # with seeding.np_random(seed) (gymnasium/core.py:170-171); the four state values are then drawn
                # from self.np_random (cartpole.py:243).  step has no random draw (cartpole.py:165-227), so the
                # native trajectory is seeded.  No seeded hash-equality claim is made: the Gymnasium bridge mixes
                # the incrementing episode counter into its state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:
                # 1388-1396 and :1862), so two resets of one endpoint with the same seed return different state
                # hashes even though the native trajectory repeats.
                "kind": "none",
                "seed_control": "none",
                "notes": "the native CartPole trajectory is seeded: reset(seed) calls super().reset(seed=seed), "
                         "which seeds self.np_random (gymnasium/core.py:170-171), and draws the four state values "
                         "from it (cartpole.py:243); step has no random draw (cartpole.py:165-227). No seeded "
                         "hash-equality claim is made: the Gymnasium bridge includes the incrementing episode "
                         "counter in its state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396, :1862), so "
                         "two resets of one endpoint with the same seed return different state hashes even though "
                         "the native trajectory repeats. cap.world.seed.v1 stores a seed for the next reset; a "
                         "reset may also be given a seed directly",
            },
            # tau = 0.02 s between state updates (cartpole.py:132), applied once per euler step
            # (cartpole.py:186-190).
            "timestep_ms": 20.0,
            # step sleeps nowhere; only render_mode human calls render (cartpole.py:223-224), and metadata
            # render_fps 50 (cartpole.py:115-117) is the human renderer's rate, not a pacing of step.
            "realtime_factor": 0,
            # Only a step advances the state (cartpole.py:186-197); there is no background clock.
            "clock": "lockstep",
            # reset replaces all four state values and clears steps_beyond_terminated (cartpole.py:235-244); the
            # TimeLimit wrapper resets its elapsed count (gymnasium/wrappers/common.py:150-151).
            "reset": "full",
            # The served methods are reset (cartpole.py:229), step (:165) and close (:347); there is no
            # get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics only: step integrates the cart-pole equations of motion (cartpole.py:177-195) "
                "with an ideal push of +-force_mag (cartpole.py:171 and :131) on a frictionless track "
                "(cartpole.py:27). It has no contacts, friction, actuator, sensor or noise model, so F2 is not claimed",
                "no wall-clock pacing: realtime_factor 0; one tick advances simulated time by timestep_ms (tau "
                "0.02 s, cartpole.py:132) only. metadata render_fps 50 (cartpole.py:115-117) is the human "
                "renderer's rate, not a pacing of step",
                "the 500-step truncation is the gymnasium TimeLimit wrapper that make adds "
                "(gymnasium/envs/__init__.py:26-32; gymnasium/envs/registration.py:812-816; "
                "gymnasium/wrappers/common.py:130-136), not CartPoleEnv.step, which returns truncated False "
                "(cartpole.py:226-227)",
                "snapshot and restore are not offered: CartPoleEnv defines reset (cartpole.py:229), step (:165) and "
                "close (:347) and no get_state/set_state",
                "no physical device is modelled and no physical device was compared: F3 is not claimed",
                "the observation is a float32 array (cartpole.py:227) while the integrated state is float64 "
                "(cartpole.py:197); the bridge reports the observation the environment returns",
            ],
        },
    }
