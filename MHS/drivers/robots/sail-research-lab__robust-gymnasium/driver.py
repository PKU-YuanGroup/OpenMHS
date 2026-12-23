"""OpenMHS driver for gh.sail-research-lab/robust-gymnasium: the CartPole-v1 simulation.

The upstream class is ``robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv`` (entry symbol confirmed at the
card's file/line).  This is a Gymnasium family configuration: the class attributes name the environment and the
bridge derives ``cap.world.step.v1`` from the action and observation spaces, ``cap.world.reset.v1`` from ``reset`` and
``cap.world.seed.v1`` from the generator seed.  A step input is ``{ticks, action}`` with ``action`` = ``{index}``
bounded by ``Discrete(2)``; the device is simulated R0, so there is no hardware backend, no machine stop and no
operator-required limit.

The ``fake`` backend is the package's ``.fake:FakeCartPoleEnv`` and is the backend checked in this workspace.  The
``sim`` backend is ``.host:make_env``: the SDK's isolated child calls ``.host:make_env``, which imports and constructs
the pinned ``CartPoleEnv`` (``robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv``;
``MHS/sdk/docs/sim-host.md:45-51`` at OpenMHS 6accc1ab) with its default constructor arguments, without a stand-in,
wrapper or patch (``cartpole.py:11-19,118-121``).  The package's own
``make("CartPole-v1")`` cannot serve it: ``CartPoleEnv`` inherits ``gymnasium.Env`` (``cartpole.py:19``) while
``robust_gymnasium.make`` rejects the constructed class (``registration.py:752-783``), and the package's
``TimeLimit`` wrapper asserts ``robust_gymnasium.Env`` (``wrappers/common.py:89-105,121-128``,
``core.py:302-309``), so the 500-step ``TimeLimit`` the registration names (``envs/__init__.py:27-33``) is not
applied; the bare constructor's environment always reports ``truncated=False`` (``cartpole.py:231-232``).  The sim
stop is the host's built-in halt.  The README documents ``pip install -e .`` (``README.md:409-415,424-429``); the
clone ships packaging (``setup.py:45``, ``pyproject.toml:3-11``), but duplicate normalized extra names block the
metadata build (``pyproject.toml:36-46``), so the run uses the documented editable route's fallback, which imports
the pinned source from ``PYTHONPATH`` and installs the dependencies recorded in ``sim.lock.json``
(``environment.install``, ``environment.resolved``, ``environment.run_env``).  The fallback is legitimate for this
packaging defect.

The ``fidelity`` attribute describes the fake as deployed and ``fidelity_by_backend["sim"]`` the real environment
(spec 05-fidelity FID-002).  Every constant in the facts below cites a line of the clone at the pinned commit.  The
sim backend constructs the pinned CartPole entry class through the SDK's isolated host.  The package is
model-authored and the lock records ``reviewed_by: null``.  Line numbers under ``MHS/`` refer to OpenMHS commit
``6accc1ab``.
"""

from mhs.driver import Fact, GymnasiumDriver

CARTPOLE = "robust_gymnasium/envs/classic_control/cartpole.py"
ENVS = "robust_gymnasium/envs/__init__.py"
REGISTRATION = "robust_gymnasium/envs/registration.py"
CORE = "robust_gymnasium/core.py"
README = "README.md"
PYPROJECT = "pyproject.toml"

#: Sim-host bounds are package choices, not upstream numbers.  ``CartPoleEnv.reset`` accepts ``seed`` and
#: ``options`` (CARTPOLE:234-239), so the host forwards both; the profile's ``reset_kwargs`` matches both upstream
#: keyword-only parameters.  The stop is the SDK host's built-in halt: the host refuses to advance the simulation,
#: and it is not an upstream function (MHS/sdk/docs/sim-host.md, "The built-in halt").  The binding chooses a
#: 600-second startup wait bound for the package's eager imports: the SDK permits up to 3,600 seconds
#: (MHS/sdk/src/mhs/bridge/sim_host.py:276-284), and ``robust_gymnasium`` imports ``envs``, which imports
#: ``robust_maze``, ``robust_ma_mujoco`` and their dependencies (robust_gymnasium/__init__.py:23-26;
#: robust_gymnasium/envs/__init__.py:11-14).  The 60-second per-call host wait (MHS/sdk/docs/sim-host.md:83-87) is
#: distinct from a long-running step execution budget; this package declares no ``STEP_MAX_DURATION_MS`` or
#: long-running step action.  The other bounds are package choices: 60 s per step call, 120 s for a reset, 60 s to
#: close, 5 s per stop/read-back round trip and 60 s to settle a world call already in flight.  The fake backend is
#: not hosted and keeps the software latch.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class RobustCartPole(GymnasiumDriver):
    device_id = "robust-cartpole"
    env_id = "CartPole-v1"
    native = "robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv"
    backends = {"fake": ".fake:FakeCartPoleEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices; the comment on _HOST above states each one.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{CARTPOLE}:149"
    display_name = "robust-gymnasium CartPole-v1 (classic control)"
    vendor, model = "Safe RL Lab", "CartPole-v1"
    tags = ["cartpole", "classic-control", "robust-reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The action space is Discrete(2): the only valid actions are the integers 0 and 1",
             source="upstream_code", ref=f"{CARTPOLE}:149"),
        Fact("Action 1 applies a push of +force_mag and any other valid action applies -force_mag",
             source="upstream_code", ref=f"{CARTPOLE}:169"),
        Fact("The model constants are gravity 9.8, cart mass 1.0, pole mass 0.1, pole half-length 0.5, force "
             "magnitude 10.0, integration step 0.02 s and the euler integrator",
             source="upstream_code", ref=f"{CARTPOLE}:123-131"),
        Fact("The episode fails when the pole angle leaves 12 degrees or the cart position leaves 2.4",
             source="upstream_code", ref=f"{CARTPOLE}:134-135"),
        Fact("The observation bounds are twice the failure thresholds: cart position +-4.8, pole angle about "
             "+-0.418 rad, and the two velocity bounds are the float32 maximum",
             source="upstream_code", ref=f"{CARTPOLE}:134-150"),
        Fact("The observation has four elements: cart position, cart velocity, pole angle and pole angular "
             "velocity", source="upstream_code", ref=f"{CARTPOLE}:42-49"),
        Fact("step returns the state as a float32 numpy array", source="upstream_code",
             ref=f"{CARTPOLE}:232"),
        Fact("The episode terminates when the cart position or the pole angle crosses its threshold",
             source="upstream_code", ref=f"{CARTPOLE}:196-201"),
        Fact("The constructor's sutton_barto_reward default is False", source="upstream_code",
             ref=f"{CARTPOLE}:118-121"),
        Fact("When sutton_barto_reward is False every step pays 1.0, including the terminating step, and 0.0 "
             "after the episode; when it is True a non-terminal step pays 0.0 and a terminal or post-terminal "
             "step pays -1.0", source="upstream_code", ref=f"{CARTPOLE}:203-227"),
        Fact("CartPoleEnv.step always reports truncated=False; the episode length limit is the TimeLimit wrapper "
             "that make() adds", source="upstream_code", ref=f"{CARTPOLE}:231-232"),
        Fact("CartPole-v1 is registered with entry point "
             "robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv and max_episode_steps=500",
             source="upstream_code", ref=f"{ENVS}:27-33"),
        Fact("CartPoleEnv is declared as a gymnasium.Env subclass, not a robust_gymnasium.Env subclass",
             source="upstream_code", ref=f"{CARTPOLE}:19"),
        Fact("robust_gymnasium.make constructs the entry point and then raises TypeError unless it is an instance "
             "of the package's own robust_gymnasium.Env class", source="upstream_code",
             ref=f"{REGISTRATION}:769-781"),
        Fact("robust_gymnasium.Wrapper.__init__ asserts that the environment it wraps is a robust_gymnasium.Env, "
             "so the package's TimeLimit wrapper cannot wrap CartPoleEnv", source="upstream_code",
             ref=f"{CORE}:309"),
        Fact("The README installs the repository editable with pip install -e .", source="vendor_doc",
             ref=f"{README}:409-415"),
        Fact("pyproject.toml declares classic-control and classic_control in [project.optional-dependencies], two "
             "keys that normalize to the same extra name", source="upstream_code", ref=f"{PYPROJECT}:36-46"),
        Fact("reset() accepts the keyword-only seed and options arguments", source="upstream_code",
             ref=f"{CARTPOLE}:234-239"),
        Fact("reset() accepts options and uses the default bounds -0.05 and 0.05; it draws the four state values "
             "uniformly between low and high", source="upstream_code", ref=f"{CARTPOLE}:243-246"),
        Fact("The model is a cart on a frictionless track with an un-actuated pole joint; an action is a "
             "fixed-magnitude push", source="upstream_code", ref=f"{CARTPOLE}:25-35"),
    ]
    safe_state = ("the simulator stops advancing: after an e-stop no reset or step is accepted until "
                  "mhs.safety.reset clears the latch, while the last observation stays readable")
    #: The fidelity contract of the fake backend (spec 05-fidelity section 2).  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "robust_gymnasium:CartPole-v1",
        "fidelity_level": "F1",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed=...) and cap.world.seed.v1 fix the next reset, and the dynamics are deterministic, "
                     "so one implementation repeats a trajectory for the same seed and actions; the fake draws "
                     "initial states with Python's random.Random while upstream draws them with numpy's generator, "
                     "so the same seed need not give the same trajectory on the fake and upstream",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "frictionless point-mass cart-pole with an un-actuated joint: no contacts, friction, actuator dynamics, "
            "sensor model or measurement noise; the push is an ideal fixed-magnitude force",
            "no wall-clock pacing: realtime_factor 0, so ticks advance simulated time by timestep_ms only",
            "no physical device is modelled and the model was not validated against one",
            "the fake backend is a pure Python re-implementation using random.Random and Python floats instead of "
            "numpy's generator and float32 arrays; it was not compared with the upstream environment and is not "
            "the package",
            "the fake applies the registration's 500-step time limit itself; the sim backend cannot, because "
            "robust_gymnasium.make refuses CartPoleEnv and the package Wrapper asserts robust_gymnasium.Env "
            "(registration.py:769-781, core.py:309), so the upstream step always reports truncated=False "
            "(cartpole.py:231-232)",
            "snapshot and restore are not offered: CartPoleEnv exposes no get_state/set_state",
        ],
    }
    #: The real simulator's contract.  The host serves the pinned CartPoleEnv through the SDK's isolated host, with
    #: its default constructor arguments and without a stand-in, wrapper, patch or applied TimeLimit
    #: (cartpole.py:11-19,118-121,231-232; registration.py:752-783,813-828; wrappers/common.py:89-105,121-128;
    #: core.py:302-309).  The engine is the package release (robust_gymnasium/__init__.py:58) and the CartPole-v1
    #: entry class (envs/__init__.py:27-33), unwrapped.  F1 under the batch convention: the deployed model is the
    #: fixed-magnitude push, the coupled accelerations and Euler integration (cartpole.py:123-131,169-194);
    #: contacts and actuator dynamics are not modelled (gap below).  timestep 20 ms is tau = 0.02 s with one Euler
    #: update per native call (cartpole.py:130-131,163-194; MHS/sdk/src/mhs/bridge/gymnasium.py:3265-3284), so the
    #: integration interval and the control period are both 20 ms with no frame skip.  clock lockstep means one
    #: native state advance per executed bridge tick (MHS/sdk/src/mhs/bridge/gymnasium.py:3265-3284).
    #: realtime_factor 0: render_mode defaults to None, step's render call is guarded, and the only throttle
    #: (pygame's clock) is in the human render branch (cartpole.py:118-119,229-232,341-344).  reset full replaces
    #: self.state and clears steps_beyond_terminated (cartpole.py:234-251); the bridge clears tick, reward and
    #: terminal flags (MHS/sdk/src/mhs/bridge/gymnasium.py:3638-3647).  The returned observation is the four state
    #: variables (cartpole.py:42-49,168,232).  snapshot_restore False: the scalar CartPole class exposes
    #: no state checkpoint API (cartpole.py:118-357); the SDK ties protocol support to a configured checkpoint
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:2203-2211) and excludes checkpoints from this host profile
    #: (MHS/sdk/docs/sim-host.md:107-110).  The stop gap names the SDK host's built-in halt, not an upstream
    #: function.
    fidelity_by_backend = {
        "sim": {
            "engine": "robust_gymnasium 0.1.0 / CartPoleEnv (CartPole-v1 entry class, unwrapped)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "Reset samples the four initial state components through self.np_random.uniform. Step "
                         "updates the state by Euler integration. Reset and step convert the resulting state to "
                         "float32 observations. Replay equality is unverified. cap.world.seed.v1 queues a seed for "
                         "the next reset that omits an explicit seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3209-3218,3600-3620); the profile's reset_kwargs "
                         "matches both upstream keyword-only parameters (cartpole.py:234-239). The SDK state hash "
                         "also includes the episode counter, so replay comparisons must account for that counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3170-3179,3644-3647).",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "Idealized cart and rigid pole on a frictionless track, with an unactuated joint and an ideal "
                "fixed-magnitude push. There is no contact solver, friction, actuator dynamics, sensor model, or "
                "measurement noise.",
                "The headless backend has no wall-clock pacing. Each executed native step advances the equations by "
                "20 ms.",
                "The model represents a generic idealized cart-pole (cartpole.py:21-27,123-131). This package "
                "supplies no validation against a specific physical apparatus (RESULT.json:10 of this package on "
                "OpenMHS main 6c915c93).",
                "The host constructs the registered entry class directly, with its default constructor arguments and "
                "without a stand-in, wrapper or patch: the fork rejects the class after construction and before "
                "wrapper application (registration.py:752-783,813-828) because CartPoleEnv inherits gymnasium.Env "
                "(cartpole.py:11-19) while make requires robust_gymnasium.Env, and the package's TimeLimit wrapper "
                "asserts the same (wrappers/common.py:89-105,121-128; core.py:302-309), so the 500-step TimeLimit "
                "the registration declares (envs/__init__.py:27-33) is not applied and step always reports "
                "truncated=False (cartpole.py:231-232)",
                "Reset forwards the seed to the installed Gymnasium base class and draws the initial state from "
                "self.np_random. Replay equality is unverified.",
                "the sim stop is the SDK isolated host's built-in halt: the host refuses to advance the simulation; "
                "it is not an upstream function (MHS/sdk/docs/sim-host.md, 'The built-in halt')",
                "The scalar CartPole class exposes no state checkpoint API, and this isolated-process profile has no "
                "checkpoint binding.",
            ],
        },
    }
