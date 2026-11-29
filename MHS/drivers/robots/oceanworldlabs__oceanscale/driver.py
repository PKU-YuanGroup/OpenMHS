"""OpenMHS driver for gh.oceanworldlabs/oceanscale: the ``ROVEnv`` station-keeping environment (a Gymnasium family
driver).

A GymnasiumDriver is configuration only: the bridge derives the whole contract from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` where ``action`` is an object with a six-element ``values`` array
bounded element-wise by the action space ``Box(-1.0, 1.0, (6,))``; ``cap.world.reset.v1`` takes ``{seed, options}``
and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to
a machine and no operator-required limit.

OceanScale registers no ``gymnasium.make`` id (the clone has no ``register(`` call).  The documented usage constructs
``ROVEnv`` directly (``oceanscale/rov_env.py:10``), so ``env_id`` stays ``None``.  ``fake`` is this package's pure
Python stand-in (``fake.py``): the fake gate does not install the clone.  ``sim`` is ``_build_sim_env``.  It imports
``oceanscale.rov_env`` and constructs ``ROVEnv(n_envs=1)``.  ``n_envs`` defaults to 64 (``oceanscale/rov_env.py:86``);
the class documents one world as ``n_envs=1`` (``oceanscale/rov_env.py:78-79``), and the hover demo builds that one
world (``oceanscale/cli.py:706``).  ``step`` still returns length-1 arrays for that one world
(``oceanscale/rov_env.py:440``).  The wrapper's ``.item()`` returns each of those scalars and does not change its
value; the observation is forwarded as ``step`` returned it.  ``device`` stays at its default ``None``, so
``resolve_warp_device`` selects cuda when Warp reports a CUDA device and cpu otherwise
(``oceanscale/devices.py:37-43`` and ``:59-60``).  The import sits inside the factory, so the fake backend does not
import the clone.  ``sim.lock.json`` records a 2026-11-28 run of this sim backend on linux/arm64 CPU, which is the
``cpu`` return at ``oceanscale/devices.py:37-40``.  The README requirements table still lists CUDA 12.8+
(``README.md:14-20``).  Notes from before that run that say the simulator was not run are historical.

``fidelity`` is the fake backend's contract (F0: a kinematic placeholder, no Newton or Warp).
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1: ``SolverSemiImplicit.step`` at
``oceanscale/rov_env.py:401``).  Every Fact cites a line of the clone at the pinned commit
(84f6cc4ce3dcf7cb4a53e2e9d2e81f541b0c63f2).  This package is model-authored and unreviewed.  The acceptance gate
checks the fake backend.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

ROV_ENV = "oceanscale/rov_env.py"
TIER1 = "oceanscale/hydro/tier1.py"
README = "README.md"
DEVICES = "oceanscale/devices.py"

#: ``cap.world.step.v1`` is long-running and not cancellable.  ``max_duration_ms`` 600000 is the binding's execution
#: budget (CORE-100, MHS/spec/core.md).  It is not a duration the simulator states.  The same number is also the
#: endpoint's cap on the caller's response deadline (CORE-103, ``hello.limits.max_command_deadline_ms``); that cap
#: bounds only the wait for a response, and it is not what this field means.  When the execution budget passes, the
#: server records ``unknown`` while the native call continues (SAFE-017, MHS/spec/04-safety.md).  This synchronous
#: bridge cannot interrupt that call.  The upstream states no wall-clock duration for ``_build``
#: (``oceanscale/rov_env.py:204`` and ``:213``, called from ``:294-295``) or for ``SolverSemiImplicit.step``
#: (``oceanscale/rov_env.py:401``).  ``mvp.py:237-239`` is the first step of ``UnifiedDemo`` (constructed at
#: ``mvp.py:184``), not of ``ROVEnv``.  Seen on the real simulator on 2026-11-28 in the container of ``sim.lock.json``
#: (linux/arm64, CPU, 2 cores): reset 7.1 s, the first step 2.1 s, every later step under 0.01 s.  With the class
#: bound of 5000 ms that first step ended ``unknown``.  Those times are one run, not a bound.
STEP_MAX_DURATION_MS = 600_000
#: ``DEFAULT_DT = 1/240`` s (``oceanscale/hydro/tier1.py:43``), which ``ROVEnv``'s ``dt`` argument defaults to
#: (``oceanscale/rov_env.py:89``).  The fake copies that default.  The sim path passes ``self.dt`` to
#: ``SolverSemiImplicit.step`` (``oceanscale/rov_env.py:401``).
TIMESTEP_MS = 1000.0 / 240.0
#: Text shared by both fidelity contracts.  600000 stays the declared budget; it is not a simulator bound.
_EXECUTION_BUDGET_GAP = (
    "max_duration_ms 600000 on cap.world.step.v1 is the binding's execution budget (CORE-100), not a duration the "
    "simulator states and not the caller's response deadline (CORE-103 caps deadline_ms at 600000). When the budget "
    "passes, the server records unknown while the native call, which this synchronous bridge cannot interrupt, "
    "runs on (SAFE-017)"
)


def _one_element(value):
    """The Python scalar a length-1 array holds, or ``value`` when it has no ``item`` method."""
    item = getattr(value, "item", None)
    if callable(item):
        return item()
    return value


class _OneEnvStep:
    """``ROVEnv`` with the one world's reward and done flags as Python scalars.

    ``ROVEnv.step`` returns ``observation, reward, terminated, truncated, info`` (``oceanscale/rov_env.py:440``).
    With ``n_envs=1`` each of ``reward``, ``terminated`` and ``truncated`` is a length-1 array
    (``oceanscale/rov_env.py:346-347`` and ``:414-421``).  ``.item()`` yields that element and does not change its
    value.  The observation stays the ``(n_envs, 26)`` array ``_get_flat_obs`` returned
    (``oceanscale/rov_env.py:672-674``), and ``info`` is forwarded as the environment returned it.
    """

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def reset(self, **kwargs):
        return self._env.reset(**kwargs)

    def step(self, action):
        observation, reward, terminated, truncated, info = self._env.step(action)
        return observation, _one_element(reward), _one_element(terminated), _one_element(truncated), info

    def close(self):
        return self._env.close()


def _build_sim_env(**_options):
    """Build ``ROVEnv(n_envs=1)`` for the ``sim`` backend.

    The clone has no ``register(`` call, and the usage example constructs the class directly
    (``oceanscale/rov_env.py:10``), so ``gymnasium.make`` has no id to build.  ``n_envs`` defaults to 64
    (``oceanscale/rov_env.py:86``).  One world is the shape the class documents (``oceanscale/rov_env.py:78-79``)
    and the shape the hover demo builds (``oceanscale/cli.py:706``).  ``device`` is omitted, so the constructor's
    ``None`` goes through ``resolve_warp_device`` (``oceanscale/rov_env.py:108``, ``oceanscale/devices.py:59-60``):
    cuda when Warp reports a CUDA device, otherwise cpu (``oceanscale/devices.py:37-43``).  Every other constructor
    argument keeps its default, including ``sensor_noise_std`` 0.02 (``oceanscale/rov_env.py:93``).  The import is
    inside this function: the fake backend runs where OceanScale is not installed.
    """
    from oceanscale.rov_env import ROVEnv

    return _OneEnvStep(ROVEnv(n_envs=1))


class OceanScaleROV(GymnasiumDriver):
    device_id = "oceanscale-rov"
    env_id = None
    native = "oceanscale.rov_env:ROVEnv"
    backends = {"fake": ".fake:FakeROVEnv", "sim": _build_sim_env}
    action_space_ref = f"{ROV_ENV}:164"
    #: Declaring the action publishes ``long_running`` and ``max_duration_ms``.  The family keeps the step input
    #: descriptions and the required ``action`` itself (DRV-010: this subclass declares attributes and no methods).
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    display_name = "OceanScale ROVEnv (GPU-batched station keeping)"
    vendor, model = "OceanWorld Labs", "OceanScale ROVEnv"
    tags = ["oceanworldlabs", "oceanscale", "underwater-robotics", "rov", "station-keeping", "reinforcement-learning",
            "simulation", "gymnasium"]
    facts = [
        Fact("The observation is a 26-element flat vector: position error (3), orientation quaternion xyzw (4), "
             "linear velocity (3), angular velocity (3), depth error (1), roll and pitch heading error (2), the "
             "previous six-dimensional action (6) and the previous hydro wrench (4)", source="upstream_code",
             ref=f"{ROV_ENV}:62-70"),
        Fact("The observation space is an unbounded 26-element Box and the action space is a 6-element Box with "
             "element-wise bounds -1.0 and +1.0", source="upstream_code", ref=f"{ROV_ENV}:163-164"),
        Fact("The action is a six-degree-of-freedom wrench command (surge, sway, heave, roll, pitch, yaw) in "
             "[-1, +1] per DOF, mapped to the thrusters through the T_matrix pseudoinverse", source="upstream_code",
             ref=f"{ROV_ENV}:72-73"),
        Fact("The default integration step is DEFAULT_DT = 1/240 s", source="upstream_code", ref=f"{TIER1}:43"),
        Fact("reset calls _build when the environment has not been built", source="upstream_code",
             ref=f"{ROV_ENV}:294-295"),
        Fact("_build finalizes the Newton model with scene.finalize", source="upstream_code",
             ref=f"{ROV_ENV}:204"),
        Fact("_build constructs the integrator as newton.solvers.SolverSemiImplicit", source="upstream_code",
             ref=f"{ROV_ENV}:213"),
        Fact("ROVEnv.step launches the Warp kernel tier1_zero_wrench and then calls the Tier-1 wrench methods",
             source="upstream_code", ref=f"{ROV_ENV}:372-387"),
        Fact("ROVEnv.step advances the Newton state with self.solver.step and self.dt", source="upstream_code",
             ref=f"{ROV_ENV}:401"),
        Fact("ROVEnv's dt argument defaults to DEFAULT_DT", source="upstream_code", ref=f"{ROV_ENV}:89"),
        Fact("init_pos_noise_std and init_yaw_noise_std are uniform half-ranges, not standard deviations",
             source="upstream_code", ref=f"{ROV_ENV}:75-76"),
        Fact("A reset samples a position offset per axis uniformly in [-init_pos_noise_std, +init_pos_noise_std] and "
             "a yaw offset uniformly in [-init_yaw_noise_std, +init_yaw_noise_std] with the environment's np_random "
             "generator", source="upstream_code", ref=f"{ROV_ENV}:806-812"),
        Fact("reset() seeds the environment's np_random generator through gymnasium's Env.reset",
             source="upstream_code", ref=f"{ROV_ENV}:285-293"),
        Fact("The default target position is [0.0, 0.0, -1.5] m", source="upstream_code", ref=f"{ROV_ENV}:137-139"),
        Fact("A reset option target_position replaces the target position", source="upstream_code",
             ref=f"{ROV_ENV}:299-303"),
        Fact("The reward is 0.5*exp(-position_error/1.0) + 0.3*exp(-velocity_norm/0.5) + "
             "0.2*exp(-action_norm/1.0), always in (0, 1]", source="upstream_code", ref=f"{ROV_ENV}:785-789"),
        Fact("The episode truncates when the step count reaches max_episode_steps", source="upstream_code",
             ref=f"{ROV_ENV}:414-416"),
        Fact("The episode terminates when the ROV is more than 5.0 m from its target", source="upstream_code",
             ref=f"{ROV_ENV}:418-421"),
        Fact("step always returns batched shapes: observation (n_envs, 26) and reward and flags (n_envs,)",
             source="upstream_code", ref=f"{ROV_ENV}:346-347"),
        Fact("The environment adds Gaussian noise of sensor_noise_std to every observation entry, drawn from "
             "torch.randn_like rather than the seeded generator", source="upstream_code", ref=f"{ROV_ENV}:768-769"),
        Fact("Each environment models one free-body sphere (an ROV proxy) with 6-DOF hydrodynamic forces computed "
             "by the Tier-1 kernels", source="upstream_code", ref=f"{ROV_ENV}:59-60"),
        Fact("OceanScale is an alpha GPU-native underwater-robotics simulator built on Newton and Warp",
             source="vendor_doc", ref=f"{README}:7-8"),
        Fact("The README requirements table lists Linux x86_64 and an NVIDIA GPU with CUDA 12.8+ as the supported "
             "platform", source="vendor_doc", ref=f"{README}:14-20"),
        Fact("The install pulls CUDA-enabled wheels of warp-lang, newton and torch", source="upstream_code",
             ref="pyproject.toml:27-30"),
        Fact("default_warp_device returns cuda only when Warp reports a CUDA device; otherwise it aliases the names "
             "cuda and cuda:0 to the cpu device and returns cpu", source="upstream_code", ref=f"{DEVICES}:8-43"),
        Fact("resolve_warp_device with no requested device returns default_warp_device", source="upstream_code",
             ref=f"{DEVICES}:59-60"),
        Fact("ROVEnv passes its device argument through resolve_warp_device", source="upstream_code",
             ref=f"{ROV_ENV}:108"),
        Fact("The bluerov2-hover demo constructs one ROVEnv world with n_envs=1", source="upstream_code",
             ref="oceanscale/cli.py:706"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (FID-002, FID-005).  Its motion is a kinematic acceleration and linear drag,
    #: so the level is F0.  The bridge's lockstep clock and the copied ``DEFAULT_DT`` are written out here.
    fidelity = {
        "engine": "analytic:FakeROVEnv",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset uses a Python random.Random seeded by reset(seed) or cap.world.seed.v1 and "
                     "draws the same uniform half-ranges as ROVEnv (oceanscale/rov_env.py:806-812). It omits the "
                     "torch.randn_like sensor noise on the observation step returns (oceanscale/rov_env.py:739-740), "
                     "so this seeded claim is the fake's and not the upstream simulator's",
        },
        "timestep_ms": TIMESTEP_MS,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates the action as a kinematic acceleration with linear drag and "
            "models no forces, contacts, Newton bodies or Warp kernels",
            "the fake returns one flat 26-vector and a scalar reward; ROVEnv.step always returns batched shapes "
            "(oceanscale/rov_env.py:346-347) and n_envs defaults to 64 (oceanscale/rov_env.py:86)",
            "the fake omits the unseeded Gaussian sensor noise ROVEnv adds with torch.randn_like "
            "(oceanscale/rov_env.py:739-740), so a seed repeats the fake and does not repeat the upstream simulator",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by timestep_ms only",
            "no physical device is modelled and the fake was not compared with a measured vehicle",
            "snapshot and restore are not offered",
            _EXECUTION_BUDGET_GAP,
        ],
    }
    #: The sim backend's own contract.  Each value is the upstream line that states it, at the pinned commit.
    #: ``engine`` is ``newton.solvers.SolverSemiImplicit``, constructed at ``oceanscale/rov_env.py:213`` and called
    #: at ``:401``; the model is ``scene.finalize`` at ``:204``.
    #: ``fidelity_level`` F1: one free-body sphere with 6-DOF hydrodynamic forces (``oceanscale/rov_env.py:59-60``)
    #: integrated by that step.  Contact and actuator fidelity are gaps, not claims (FID-005).
    #: ``determinism`` statistical: the observation ``step`` returns adds ``torch.randn_like`` noise
    #: (``oceanscale/rov_env.py:739-740``; default ``sensor_noise_std`` 0.02 at ``:93``).  ``reset(seed)`` seeds
    #: ``np_random`` (``:293``) and the reset offsets use it (``:806-812``); that seed does not control the noise.
    #: ``timestep_ms`` is ``DEFAULT_DT`` of 1/240 s (``oceanscale/hydro/tier1.py:43``, ``oceanscale/rov_env.py:89``)
    #: passed as ``self.dt`` (``oceanscale/rov_env.py:401``).
    #: ``realtime_factor`` 0 and ``clock`` lockstep: the step integrates ``self.dt`` and returns
    #: (``oceanscale/rov_env.py:401`` and ``:440``).  The Gymnasium family does not pace to the wall clock.
    #: ``reset`` full: the served reset resets every index (``oceanscale/rov_env.py:311``).
    #: ``snapshot_restore`` false: the served methods are ``close``, ``reset`` and ``step``
    #: (``oceanscale/rov_env.py:277``, ``:285`` and ``:346``).
    fidelity_by_backend = {
        "sim": {
            "engine": "newton.solvers.SolverSemiImplicit",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "reset(seed) seeds np_random through gymnasium Env.reset (oceanscale/rov_env.py:293) and "
                         "the reset offsets use that generator (oceanscale/rov_env.py:806-812). The observation step "
                         "returns adds torch.randn_like noise when sensor_noise_std is positive "
                         "(oceanscale/rov_env.py:739-740; the default is 0.02 at oceanscale/rov_env.py:93), which "
                         "that seed does not control, so one seed does not repeat a trajectory",
            },
            "timestep_ms": TIMESTEP_MS,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact fidelity is not claimed: SolverSemiImplicit.step (oceanscale/rov_env.py:401) integrates "
                "one free-body sphere (oceanscale/rov_env.py:59-60 and :190) and the served defaults add no second body",
                "actuator fidelity is not claimed: the wrench is mapped through the T_matrix pseudoinverse "
                "(oceanscale/rov_env.py:359-366) and Tier-1 kernels (oceanscale/rov_env.py:381-387); the coefficients "
                "are BlueROV2Heavy defaults (oceanscale/rov_env.py:48-52) and were not checked against a vehicle",
                "the served constructor is ROVEnv(n_envs=1); device is left None, so resolve_warp_device returns cpu "
                "when Warp reports no CUDA device (oceanscale/devices.py:37-40, :59-60, oceanscale/rov_env.py:108). "
                "README.md:14-20 lists CUDA 12.8+ as the supported platform",
                "use_fluid and use_domain_randomization stay False (oceanscale/rov_env.py:95 and :99); those force "
                "paths are not the served deployment",
                "reset of one index through env_ids (oceanscale/rov_env.py:305-309) is not the served reset, which "
                "resets every index (oceanscale/rov_env.py:311)",
                "no wall-clock pacing: step calls SolverSemiImplicit.step with self.dt and returns "
                "(oceanscale/rov_env.py:401 and :440); realtime_factor 0 and clock lockstep are this family's deployment",
                "snapshot and restore are not offered: the served lifecycle is close, reset and step "
                "(oceanscale/rov_env.py:277, :285 and :346)",
                "the source states no wall-clock duration for _build or for a step. On 2026-11-28 (sim.lock.json, "
                "linux/arm64, CPU, 2 cores) reset took 7.1 s and the first step 2.1 s; those times are one run, not "
                "a bound. A cold first step is what that run showed. mvp.py:237-239 describes UnifiedDemo, "
                "constructed at mvp.py:184, not ROVEnv",
                _EXECUTION_BUDGET_GAP,
            ],
        },
    }
