"""OpenMHS driver for gh.maximilianb2/pc-gym: the CSTR process-control environment (a Gymnasium family driver).

``pcgym.pcgym.make_env`` is a Gymnasium environment class (``gymnasium.Env``): ``cap.world.step.v1`` takes
``{ticks, action}``, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
bridge derives the action and observation spaces from the environment, so this package serves the configuration of the
README quick start: a CSTR with 100 steps over 25 simulated seconds, a normalised jacket-temperature action in
[-1, 1] and a three-value normalised observation [Ca, T, Ca_SP].  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The card names ``GymnasiumDriver``, and the family fits, with one difference from ``gymnasium.make``: pc-gym registers
no Gymnasium id and ``make_env`` requires an ``env_params`` dictionary (README.md:34-45), so the family's ``env_id``
path cannot construct the upstream environment.  ``make_bridge`` therefore passes the bridge an environment factory
(``pcgym.pcgym:make_env`` with the quick-start ``env_params``); the ``fake`` backend still passes the package's own
environment object, and no gate run opens pc-gym.  The upstream needs Python 3.11 or newer and numpy, casadi, jax,
equinox, diffrax, do-mpc and gymnasium (requirements.txt), which the gate does not install.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): a pure-Python RK4 stand-in
(``fake.py``), not the upstream environment.  ``fidelity_by_backend["sim"]`` is the real pc-gym environment's
contract: the CSTR balances of ``model_classes.py:46-63`` integrated at ``dt = tsim / N`` (``pcgym.py:104``) by
CasADi's CVODES integrator (``integrator.py:181-187``), which is the default ``integration_method`` (``pcgym.py:103``).
Every fact cites a line of the clone at the pinned commit (fbfb36bf84b494cd157cff88292e1fd1b864cee5).  This package
is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

PCGYM = "src/pcgym/pcgym.py"
MODELS = "src/pcgym/model_classes.py"
INTEGRATOR = "src/pcgym/integrator.py"
DOCS_CSTR = "docs/env/cstr.md"


def _quickstart_env_params():
    """The ``env_params`` of the README quick start (README.md:23-45), in the arrays ``make_env`` expects."""
    import numpy as np

    nsteps, tsim = 100, 25
    return {
        "N": nsteps,
        "tsim": tsim,
        "SP": {"Ca": [0.85 for _ in range(int(nsteps / 2))] + [0.9 for _ in range(int(nsteps / 2))]},
        "o_space": {"low": np.array([0.7, 300, 0.8]), "high": np.array([1, 350, 0.9])},
        "a_space": {"low": np.array([295]), "high": np.array([302])},
        "x0": np.array([0.8, 330, 0.8]),
        "model": "cstr",
    }


class PcGymCSTR(GymnasiumDriver):
    device_id = "pcgym-cstr"
    native = "pcgym.pcgym:make_env"
    backends = {"fake": ".fake:FakePcGymEnv"}
    action_space_ref = f"{PCGYM}:72"
    display_name = "pc-gym CSTR process-control environment"
    vendor, model = "maximilianb2", "pc-gym (cstr)"
    tags = ["cstr", "process-control", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("make_env is a Gymnasium environment class: the module imports gymnasium as gym and gymnasium's "
             "spaces, and the class subclasses gym.Env", source="upstream_code", ref=f"{PCGYM}:3-5"),
        Fact("Users create the environment with make_env(env_params), where env_params is a dictionary",
             source="upstream_code", ref=f"{PCGYM}:32"),
        Fact("env_params['model'] selects the process model by name, and the mapping binds 'cstr' to the cstr "
             "class", source="upstream_code", ref=f"{PCGYM}:146-147"),
        Fact("The cstr model's states are Ca and T and its single input is Tc", source="upstream_code",
             ref=f"{MODELS}:41-44"),
        Fact("The CSTR balances are dcadt = q/V * (Caf - ca) - k0 * exp(-EA/R/T) * ca and dTdt = q/V * (Ti - T) - "
             "deltaHr * rA / (rho * C) + UA * (Tc - T) / (rho * C * V)", source="upstream_code",
             ref=f"{MODELS}:46-63"),
        Fact("The cstr default parameters are q=100, V=100, rho=1000, C=0.239, deltaHr=-5e4, EA_over_R=8750, "
             "k0=7.2e10, UA=5e4, Ti=350 and Caf=1", source="upstream_code", ref=f"{MODELS}:25-34"),
        Fact("normalise_a and normalise_o default to True", source="upstream_code", ref=f"{PCGYM}:61-62"),
        Fact("With normalisation the action space is Box(low=-1, high=1) with a dimension per a_space input (one "
             "for the CSTR)", source="upstream_code", ref=f"{PCGYM}:70-72"),
        Fact("With normalisation the observation space is Box(low=-1, high=1) with a dimension per o_space bound "
             "(three in the README configuration)", source="upstream_code", ref=f"{PCGYM}:82-84"),
        Fact("The simulation timestep is dt = tsim / N", source="upstream_code", ref=f"{PCGYM}:104"),
        Fact("integration_method defaults to casadi when env_params does not set it", source="upstream_code",
             ref=f"{PCGYM}:103"),
        Fact("reset takes seed: int = 0 and **kwargs but never reads seed and never calls super().reset(seed=...); "
             "the module contains no np.random.seed call", source="upstream_code", ref=f"{PCGYM}:274-359"),
        Fact("The optional noise and uncertainty paths draw from numpy's global generator; the served README quick "
             "start enables neither", source="upstream_code", ref=f"{PCGYM}:267-477"),
        Fact("make_env defines reset and step and no get_state or set_state", source="upstream_code",
             ref=f"{PCGYM}:274-361"),
        Fact("The README quick-start configuration sets nsteps=100 time steps over T=25 simulation seconds, a "
             "jacket-temperature action range of 295 to 302, observation bounds [0.7, 300, 0.8] to [1, 350, 0.9], "
             "initial state [0.8, 330, 0.8] and model 'cstr'", source="vendor_doc", ref="README.md:23-45"),
        Fact("The README quick-start setpoint is 0.85 for the first 50 steps and 0.9 for the last 50",
             source="vendor_doc", ref="README.md:26-27"),
        Fact("step denormalises the action to the a_space range as (action + 1) * (high - low) / 2 + low",
             source="upstream_code", ref=f"{PCGYM}:382-385"),
        Fact("step advances the model's ODE with the integration engine: casadi_step when integration_method is "
             "casadi and jax_step when it is jax", source="upstream_code", ref=f"{PCGYM}:436-440"),
        Fact("The CasADi path discretises the ODE over dt with integrator('discrete_model', 'cvodes', dae, 0, "
             "delta_t)", source="upstream_code", ref=f"{INTEGRATOR}:181-187"),
        Fact("step writes the setpoint value for each SP key at index t into the state after each transition",
             source="upstream_code", ref=f"{PCGYM}:442-449"),
        Fact("step sets done when t reaches N-1", source="upstream_code", ref=f"{PCGYM}:459-460"),
        Fact("step returns (observation, reward, done, False, info)", source="upstream_code", ref=f"{PCGYM}:508"),
        Fact("With SP set and no custom reward the reward is -sum over the SP states of (state - setpoint)^2 "
             "scaled by r_scale", source="upstream_code", ref=f"{PCGYM}:544-560"),
        Fact("The CSTR documentation gives the observation space bounds as [[0.7,1],[300,350],[0.8,0.9]]",
             source="vendor_doc", ref=f"{DOCS_CSTR}:40-42"),
        Fact("The CSTR documentation describes the action as a ContinuousBox of [290,302], the jacket temperature "
             "in kelvin", source="vendor_doc", ref=f"{DOCS_CSTR}:49-50"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The class-level contract is the FAKE backend's (spec 05-fidelity section 2): fake.py:1-20 is a pure-Python
    #: RK4 stand-in for make_env, not pc-gym and not its CasADi/JAX integration.  F0 is the stand-in's level because
    #: it does not take the same step the simulator takes; the real simulator's complete contract is
    #: fidelity_by_backend["sim"] below.
    fidelity = {
        "engine": "analytic:FakePcGymEnv (pure-Python RK4 stand-in; no pc-gym, CasADi or JAX)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake is deterministic from its fixed quick-start x0: reset() ignores its seed argument "
                     "(fake.py:114-124) and step() is one explicit RK4 pass (fake.py:68-79 and :126-147), so the "
                     "same actions give the same state hashes and a seed changes nothing. The fake was not compared "
                     "with a real pc-gym trajectory.",
        },
        # fake.py:36-39 copies README.md:23-24 and pcgym.py:104.
        "timestep_ms": 250.0,
        # fake.py:126-147 contains no sleep or wall-clock pacing; the source states no wall-clock step duration.
        "realtime_factor": 0,
        # only step() advances fake.py's t (fake.py:139).
        "clock": "lockstep",
        # reset restores x0, t and done (fake.py:114-124).
        "reset": "full",
        # fake.py defines no get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "the fake is a stand-in, not the upstream environment: it re-implements the CSTR balances "
            "(model_classes.py:46-63) as one explicit RK4 step with 0.01 s substeps (fake.py:68-79), while upstream "
            "integrates the same balances through CasADi's CVODES integrator (integrator.py:181-187) by default "
            "(pcgym.py:103), so trajectories, state hashes and the reward stream need not match a real pc-gym run",
            "absence of dynamics beyond the copied CSTR balances: no rigid-body, contact, actuator, sensor or noise "
            "dynamics; no constraint, disturbance, uncertainty, custom-reward, partial-observation or rendering "
            "path; only the README quick start is served, and the other 18 models of pcgym.py:146-166 are not "
            "implemented",
            "the fake returns Python floats and lists; upstream returns numpy arrays and numpy float64 state",
            "timestep_ms 250 ms is the fake's own dt = tsim / N (fake.py:36-39); there is no wall-clock pacing and "
            "the source states no wall-clock step duration",
            "snapshot and restore are not offered: fake.py defines no get_state/set_state, and make_env exposes none "
            "either (pcgym.py:274-361)",
            "the fake was not compared with a real pc-gym run, and no physical device was modelled or compared",
        ],
    }
    #: The sim backend's own contract: the REAL pc-gym environment built by this package's make_bridge factory as
    #: pcgym.pcgym:make_env(env_params) with the README quick start.  Every value cites the pinned source
    #: fbfb36bf84b494cd157cff88292e1fd1b864cee5.
    #: engine: integration_method defaults to casadi (pcgym.py:103); the casadi branch calls casadi_step
    #: (pcgym.py:436-438), which discretises the ODE over dt with integrator('discrete_model', 'cvodes', dae, 0,
    #: dt) (integrator.py:181-187).
    #: fidelity_level F0: the deployed model is an analytic two-state lumped-parameter process model, the two ODE
    #: balances of model_classes.py:46-63 with a jacket-temperature input; it is not rigid-body dynamics with
    #: contacts, so F1 is not claimed (MHS/spec/05-fidelity.md section 2.3), and the gaps state the absent
    #: rigid-body, contact, actuator, sensor and noise dynamics.
    #: determinism none/none: reset(seed: int = 0, **kwargs) (pcgym.py:274) never reads seed and never calls
    #: super().reset(seed=...); the served README quick start sets no constraints, noise, uncertainty or
    #: disturbances, so step draws no random number (the np.random calls are the optional paths at
    #: pcgym.py:267-272, :294-327 and :464-477, and constraint setup samples the action space only when
    #: constraints are configured, pcgym.py:124).  The native CSTR trajectory is therefore deterministic, but the
    #: Gymnasium bridge's step hash includes an incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:
    #: 1388-1397 and :1862), so a reset on an existing endpoint changes the hash even with the same native state;
    #: no replay hash-equality is claimed.
    #: timestep_ms: the integration interval is dt = tsim / N (pcgym.py:104) with tsim=25 and N=100 from
    #: README.md:23-24, i.e. 0.25 s; casadi_step passes that env.dt to the integrator as tf = delta_t
    #: (integrator.py:102 and :180-187), and CVODES chooses its internal steps adaptively inside it.
    #: realtime_factor: step contains no sleep or wall-clock pacing (pcgym.py:361-508), and the source states no
    #: wall-clock step duration; 0 means not paced.
    #: clock lockstep: only step advances t and the state (pcgym.py:436-452); reset restores t = 0 (pcgym.py:290).
    #: reset full: reset restores t = 0, state = x0 and done = False (pcgym.py:290-339).
    #: snapshot_restore false: make_env defines reset and step (pcgym.py:274, :361) and no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "casadi:cvodes",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed: int = 0, **kwargs) (pcgym.py:274) ignores seed and does not call "
                         "super().reset(seed=seed); the served README quick start enables no constraints, noise, "
                         "uncertainty or disturbances, so step draws no random number (the np.random calls are the "
                         "optional paths at pcgym.py:267-272, :294-327 and :464-477, and constraint setup samples "
                         "the action space only when constraints are configured, pcgym.py:124). The native CSTR "
                         "trajectory is deterministic, but the Gymnasium bridge's step hash includes an "
                         "incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), "
                         "so a reset on an existing endpoint changes the hash even with the same native state; no "
                         "replay hash-equality claim is made.",
            },
            "timestep_ms": 250.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F0 analytic process model, not a rigid-body or contact model: the served CSTR is two lumped ODE "
                "balances (model_classes.py:46-63) with a jacket-temperature input; there are no rigid-body or "
                "contact dynamics, collisions, actuator dynamics, sensor model or noise model",
                "the served configuration is only the README quick start (README.md:23-45): N=100 steps over "
                "tsim=25 s, the 295-302 K jacket range and the README observation bounds; another model, plant or "
                "step count is a different configuration",
                "timestep_ms 250 ms is the integration interval dt = tsim / N (pcgym.py:104 with README.md:23-24), "
                "passed to the integrator as tf = delta_t (integrator.py:102 and :180-187); CVODES chooses its "
                "internal integration steps adaptively inside that interval, and the source states no fixed "
                "internal physics step. The source also states no wall-clock duration for a step, and "
                "realtime_factor 0 with clock lockstep means there is no wall-clock pacing",
                "reset accepts a seed and ignores it (pcgym.py:274-359), and the optional noise and uncertainty "
                "paths draw from numpy's global generator (pcgym.py:267-272, :294-327, :464-477), so a "
                "configuration that enables them is not made reproducible by that seed",
                "snapshot and restore are not offered: make_env defines reset and step (pcgym.py:274, :361) and the "
                "source states no get_state or set_state",
                "no specific physical CSTR or jacket was modelled, compared or validated; F3 is not claimed",
            ],
        },
    }

    def make_bridge(self, native):
        """Build the family bridge; pc-gym registers no id, so the sim path uses a make_env factory."""
        from mhs.bridge.gymnasium import GymnasiumBridge

        cls = type(self)
        spec = origin = None
        if native is None:
            spec = {"module": "pcgym.pcgym", "attr": "make_env",
                    "kwargs": {"env_params": _quickstart_env_params()}}
        else:
            origin = f"the {self.backend} backend {dict(cls.backends).get(self.backend)}"
        return GymnasiumBridge(env=native, env_id=None, env_spec=spec, seed=cls.seed,
                               device_id=self.device_id, autoreset=cls.autoreset, max_ticks=cls.max_ticks,
                               env_origin=origin, action_space_ref=cls.action_space_ref)
