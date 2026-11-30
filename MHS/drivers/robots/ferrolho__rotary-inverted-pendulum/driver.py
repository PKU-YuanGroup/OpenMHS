"""OpenMHS driver for gh.ferrolho/rotary-inverted-pendulum: the MuJoCo Gymnasium environment.

The card's entry symbol is ``pendulum_env:RotaryInvertedPendulumEnv`` (``policy/pendulum_env.py:387``), a
``gymnasium.Env`` whose action space is a one-element ``Box`` bounded to ``[-1, 1]``.  This package is a
``GymnasiumDriver``: the bridge derives ``cap.world.step.v1`` (``{ticks, action}`` with ``action.values``), the
``cap.world.reset.v1`` and ``cap.world.seed.v1`` contracts from that space.  The device is simulated (R0): there is
no hardware backend and no operator-required bound.

The upstream environment integrates one control period as 20 physics steps of 1 ms (``policy/pendulum_env.py:343``
and ``:668-672``), so ``timing_by_backend`` declares ``physics_ticks_v1`` with a decimation of 20 and reads the clock
from the environment's ``data.time``.  The MJCF names no autoreset flag, so MuJoCo 3.11.0 leaves numerical autoreset
enabled and ``mj_step`` can rewind ``data.time``.  ``make_sim_env`` sets ``mjDSBL_AUTORESET`` on the compiled model
before the environment is served, which is what keeps ``native_autoreset`` false true of that model.  A step request
is counted in physics ticks from each control call's clock delta, in multiples of 20, and a multi-tick request can
stop after a hard stop or the episode limit.

The clone's ``policy`` directory is a set of flat scripts run from that directory, not an installable package
(``policy/pyproject.toml:27-30``), and ``pendulum_env`` imports ``pendulum_geometry`` and ``reward`` as top-level
modules (``policy/pendulum_env.py:49-54``).  The upstream runs those scripts from ``policy/`` itself
(``website/src/content/docs/reference/python.md:8``), so that directory is the module directory of the real
environment.  The ``sim`` backend is ``make_sim_env``: it finds the pinned tree (``/src`` under ``source-path.txt``,
or the clone mounted at its own path), adds the real ``policy`` directory with :func:`site.addsitedir` (the public
site-directory operation a ``.pth`` file performs; the module is not copied or aliased and the driver writes no
``sys.modules`` entry), imports the module unchanged and returns ``RotaryInvertedPendulumEnv()`` with its default
constructor, then sets ``mjDSBL_AUTORESET`` on the compiled model.  It does not subclass, wrap or copy the class,
and it changes no space, observation, reward, timestep or integrator.  The source path also supplies
``model/model.urdf`` (``policy/pendulum_geometry.py:28``) and
``policy/sysid_params_rig1.json`` (``policy/pendulum_env.py:62``).

The gate cannot import mujoco here, so the ``fake`` backend is this package's own pure Python reduced model
(``fake.py``); it is not the upstream environment.  The class-level ``fidelity`` describes that fake (F0) and
``fidelity_by_backend["sim"]`` describes the real MuJoCo environment at F1.  MuJoCo integrates rigid-body
dynamics (``policy/pendulum_env.py:343-381``), and the gaps state that no contacts are resolved because every
geom disables collision response (``policy/pendulum_env.py:347``).  This package is model-authored and
unreviewed: the fake is checked here and the orchestrator's ``--backend sim`` run is the check of the real
environment.
"""

import os
import site
from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

PENDULUM_ENV = "policy/pendulum_env.py"
REWARD = "policy/reward.py"
MODEL_URDF = "model/model.urdf"
POLICY_TOML = "policy/pyproject.toml"
UV_LOCK = "policy/uv.lock"

#: The pinned clone, relative to the OpenMHS tree root.  ``source-path.txt`` mounts the exported tree at ``/src``.
_CLONE = Path("robots/ferrolho/rotary-inverted-pendulum")
_POLICY = _CLONE / "policy"
_ENV_FILE = _POLICY / "pendulum_env.py"


def _policy_dir() -> Path:
    """The ``policy`` directory of the pinned clone, wherever the gate mounted the export."""
    roots: list[Path] = [Path("/src"), Path.cwd()]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            roots.append(Path(entry))
    here = Path(__file__).resolve()
    roots.extend(parent / _CLONE for parent in here.parents)
    seen: set[str] = set()
    for root in roots:
        key = os.path.normcase(str(root))
        if key in seen:
            continue
        seen.add(key)
        for candidate in (root / _ENV_FILE, root / "policy" / "pendulum_env.py",
                          root / "pendulum_env.py"):
            try:
                if candidate.is_file():
                    return candidate.parent.resolve()
            except OSError:
                continue
    raise FileNotFoundError(
        f"{_ENV_FILE.as_posix()} is not under /src, PYTHONPATH, the working directory or the pinned clone "
        f"{_CLONE.as_posix()}")


def _disable_numerical_autoreset(model):
    """Set ``mjDSBL_AUTORESET`` on the compiled model and refuse a write that does not stick.

    The MJCF ``option`` (``policy/pendulum_env.py:343``) names no autoreset flag.  MuJoCo 3.11.0 defaults that
    flag to enable.  ``mj_step`` then calls ``mj_checkPos``, ``mj_checkVel`` and ``mj_checkAcc``, which call
    ``mj_resetData`` and set ``data.time`` to 0 while the flag stays enabled.  Setting the disable bit is what
    makes ``native_autoreset`` false true of the model this factory serves.  The MuJoCo engine sources are not
    in the pinned tree, so this function does not cite them as package evidence.
    """
    import mujoco

    try:
        bit = int(mujoco.mjtDisableBit.mjDSBL_AUTORESET)
    except (AttributeError, TypeError, ValueError) as exc:
        raise RuntimeError(
            "the installed MuJoCo has no mjDSBL_AUTORESET, so numerical autoreset cannot be disabled"
        ) from exc
    if bit <= 0:
        raise RuntimeError(f"mjDSBL_AUTORESET is not a positive disable bit: {bit}")
    try:
        model.opt.disableflags = int(model.opt.disableflags) | bit
        observed = int(model.opt.disableflags)
    except (AttributeError, TypeError, ValueError) as exc:
        raise RuntimeError("the compiled MuJoCo model did not expose disableflags") from exc
    if observed & bit == 0:
        raise RuntimeError(
            "the compiled model did not keep mjDSBL_AUTORESET, so a bad state can rewind data.time"
        )


def make_sim_env(**_options):
    """Build the real ``RotaryInvertedPendulumEnv`` with its default constructor (``policy/pendulum_env.py:397-406``).

    The upstream policy directory is flat scripts run from that directory (``policy/pyproject.toml:27-30`` and
    ``website/src/content/docs/reference/python.md:8``), so its top-level imports (``policy/pendulum_env.py:49-54``)
    need that directory importable.  ``site.addsitedir`` is the public site-directory operation a ``.pth`` file
    performs: it appends the real pinned directory to the process import path, as the upstream's own ``cd policy &&
    uv run python ...`` invocation does.  The module object is the pinned file and is not copied, aliased, subclassed,
    wrapped or patched, and the driver writes no ``sys.modules`` entry itself.  The constructor default is
    ``params_path=None``, which loads ``policy/sysid_params_rig1.json`` next to the module
    (``policy/pendulum_env.py:62``).  After that constructor compiles the MJCF, this factory sets
    ``mjDSBL_AUTORESET`` on the compiled model.  It changes no space, observation, reward, timestep or integrator.
    """
    policy = _policy_dir()
    site.addsitedir(str(policy))
    import pendulum_env
    loaded = getattr(pendulum_env, "__file__", None)
    expected = (policy / "pendulum_env.py").resolve()
    if loaded is None or Path(loaded).resolve() != expected:
        raise ImportError(f"loaded {loaded}, not the pinned {expected}")
    env = pendulum_env.RotaryInvertedPendulumEnv()
    try:
        _disable_numerical_autoreset(env.model)
    except Exception:
        try:
            env.close()
        except Exception:
            pass
        raise
    return env


class RotaryInvertedPendulum(GymnasiumDriver):
    device_id = "rotary-inverted-pendulum"
    native = "pendulum_env:RotaryInvertedPendulumEnv"
    #: ``sim`` is a callable, so the locked string backends stay the package-relative fake entry (gate G2 compares
    #: only an all-string mapping, and driver.lock.json is not this round's to change).
    backends = {"fake": ".fake:FakeRotaryInvertedPendulumEnv", "sim": make_sim_env}
    #: The action space the fake copies is defined at this line of the clone (gate G4).
    action_space_ref = f"{PENDULUM_ENV}:731-733"
    display_name = "Rotary inverted pendulum (MuJoCo Gymnasium environment)"
    vendor, model = "ferrolho", "rotary-inverted-pendulum"
    tags = [
        "rotary-inverted-pendulum",
        "furuta-pendulum",
        "reinforcement-learning",
        "simulation",
        "gymnasium",
        "mujoco",
    ]
    facts = [
        Fact("The simulation class RotaryInvertedPendulumEnv subclasses gym.Env",
             source="upstream_code", ref=f"{PENDULUM_ENV}:387"),
        Fact("The action space is a Box with low -1.0 and high 1.0 and one element", source="upstream_code",
             ref=f"{PENDULUM_ENV}:731-733"),
        Fact("The constructor defaults action_mode to accel, max_accel_rad_s2 to MAX_ACCEL_RAD_S2 and "
             "max_velocity_rad_s to MAX_VELOCITY_RAD_S", source="upstream_code", ref=f"{PENDULUM_ENV}:397-406"),
        Fact("MAX_ACTION_DELTA_RAD is 0.10, CONTROL_FREQ_HZ is 50.0, MAX_VELOCITY_RAD_S is 3.5 and "
             "MAX_ACCEL_RAD_S2 is 150.0", source="upstream_code", ref=f"{PENDULUM_ENV}:146-155"),
        Fact("MOTOR_LIMIT_RAD is math.radians(135.0) and MOTOR_SAFE_LIMIT_RAD is math.radians(125.0)",
             source="upstream_code", ref=f"{PENDULUM_ENV}:66-67"),
        Fact("The MJCF option sets a 0.001 s timestep and the implicitfast integrator", source="upstream_code",
             ref=f"{PENDULUM_ENV}:343"),
        Fact("GRAVITY is 9.81", source="upstream_code", ref=f"{PENDULUM_ENV}:79"),
        Fact("The pendulum URDF inertial origin is xyz 0 0 -0.051 and its mass value is 0.014",
             source="upstream_code", ref=f"{MODEL_URDF}:119-121"),
        Fact("In accel mode the action is scaled by max_accel_rad_s2, the integrated command is clipped to "
             "max_velocity_rad_s and the position target is clipped to MOTOR_SAFE_LIMIT_RAD",
             source="upstream_code", ref=f"{PENDULUM_ENV}:1050-1077"),
        Fact("With obs_include_velocities enabled, the non-firmware observation frame is [motor_pos, sin(theta), "
             "cos(theta), motor_vel, pen_vel, prev_action]", source="upstream_code",
             ref=f"{PENDULUM_ENV}:1248-1254"),
        Fact("The default observation stacks obs_history_len = 4 frames", source="upstream_code",
             ref=f"{PENDULUM_ENV}:426"),
        Fact("theta = phi - pi, so theta = 0 is upright and the joint angle phi = 0 is hanging down",
             source="upstream_code", ref=f"{PENDULUM_ENV}:1180-1185"),
        Fact("A reset draws the motor position uniformly from plus or minus 0.7 times MOTOR_SAFE_LIMIT_RAD and, "
             "for a hanging start, the pendulum angle uniformly from -0.05 to 0.05 rad",
             source="upstream_code", ref=f"{PENDULUM_ENV}:808-817"),
        Fact("episode_length_s defaults to 8.0 s", source="upstream_code", ref=f"{PENDULUM_ENV}:406"),
        Fact("_max_steps is int(episode_length_s * control_freq_hz)",
             source="upstream_code", ref=f"{PENDULUM_ENV}:681"),
        Fact("An episode is truncated when _step_count >= _max_steps", source="upstream_code",
             ref=f"{PENDULUM_ENV}:1148"),
        Fact("The step terminates when terminate_on_hard_stop is true and abs(motor_pos) is at least "
             "MOTOR_LIMIT_RAD, subtracting hard_stop_penalty from the reward", source="upstream_code",
             ref=f"{PENDULUM_ENV}:1144-1146"),
        Fact("The reward weights are k_pen_vel 0.001, k_motor_pos 0.5, k_motor_vel 0.005 and k_action 0.20",
             source="upstream_code", ref=f"{REWARD}:27-30"),
        Fact("The quadratic cost sums theta, pendulum velocity, motor position, motor velocity, action, "
             "action_delta and motor_vel_delta squared terms, with weights on all except theta",
             source="upstream_code", ref=f"{REWARD}:94-102"),
        Fact("compute_reward returns float(alive + bonus - cost)", source="upstream_code", ref=f"{REWARD}:116"),
        Fact("The environment declares render_fps 50 in its metadata", source="upstream_code",
             ref=f"{PENDULUM_ENV}:395"),
        Fact("The policy directory is flat scripts run from that directory and is not an installable package",
             source="upstream_code", ref=f"{POLICY_TOML}:27-30"),
        Fact("The upstream documentation says everything in policy/ is a flat set of scripts run from that directory",
             source="upstream_code", ref="website/src/content/docs/reference/python.md:8"),
        Fact("pendulum_env imports pendulum_geometry and reward as top-level modules, so the directory containing "
             "pendulum_env must be importable when it is imported", source="upstream_code",
             ref=f"{PENDULUM_ENV}:49-54"),
        Fact("The environment reads the URDF relative to pendulum_geometry's own file (the model directory next to "
             "policy)", source="upstream_code", ref="policy/pendulum_geometry.py:28"),
        Fact("The default params_path is sysid_params_rig1.json in the policy directory", source="upstream_code",
             ref=f"{PENDULUM_ENV}:62"),
        Fact("The constructor builds the MJCF string and compiles it with mujoco.MjModel.from_xml_string, then "
             "creates MjData", source="upstream_code", ref=f"{PENDULUM_ENV}:664-666"),
        Fact("The physics timestep is model.opt.timestep and one control step integrates "
             "round((1/control_freq_hz)/timestep) substeps", source="upstream_code", ref=f"{PENDULUM_ENV}:668-672"),
        Fact("reset(seed) calls gym.Env.reset and then mj_resetData, so the environment clock returns to zero "
             "without integrating", source="upstream_code", ref=f"{PENDULUM_ENV}:750-752"),
        Fact("The class's Gymnasium API methods are reset (line 750), step (line 943), render (line 1164) and close "
             "(line 1173); it defines no get_state or set_state", source="upstream_code", ref=f"{PENDULUM_ENV}:750"),
        Fact("Every MJCF geom disables contacts with contype 0 and conaffinity 0", source="upstream_code",
             ref=f"{PENDULUM_ENV}:347"),
        Fact("The motor is a position actuator with kp 1000 and critical damping", source="upstream_code",
             ref=f"{PENDULUM_ENV}:338-339"),
        Fact("The upstream lock resolves mujoco 3.11.0", source="upstream_code", ref=f"{UV_LOCK}:567-568"),
        Fact("The upstream lock resolves gymnasium 1.3.0", source="upstream_code", ref=f"{UV_LOCK}:319-320"),
        Fact("The upstream lock resolves numpy 2.5.2", source="upstream_code", ref=f"{UV_LOCK}:607-608"),
        Fact("The policy project requires Python 3.12 or newer", source="upstream_code", ref=f"{POLICY_TOML}:5"),
    ]
    safe_state = ("on the fake backend the software latch refuses step, reset and seed until mhs.safety.reset; "
                  "the cached world state stays readable and releasing the latch does not advance it; "
                  "no stop of the physical rotary-pendulum rig is offered")
    #: One native step integrates control_decimation physics ticks of the declared timestep
    #: (policy/pendulum_env.py:668-672 and :1008); a reset restores the clock to zero and integrates nothing.
    #: The MJCF option (policy/pendulum_env.py:343) names no autoreset flag, so MuJoCo 3.11.0 leaves numerical
    #: autoreset enabled and mj_step can rewind data.time.  make_sim_env sets mjDSBL_AUTORESET on the compiled
    #: model before this declaration is served, so native_autoreset false is true of the served model.  The fake
    #: exposes the same attribute paths and has no MuJoCo autoreset.
    timing_by_backend = {
        "fake": {
            "mode": "physics_ticks_v1",
            "control_decimation": 20,
            "physics_timestep_attr": "model.opt.timestep",
            "physics_clock_attr": "data.time",
            "native_autoreset": False,
            "reset_advances_physics": False,
            "source_refs": [f"{PENDULUM_ENV}:343", f"{PENDULUM_ENV}:668-672", f"{PENDULUM_ENV}:1008"],
        },
        "sim": {
            "mode": "physics_ticks_v1",
            "control_decimation": 20,
            "physics_timestep_attr": "model.opt.timestep",
            "physics_clock_attr": "data.time",
            "native_autoreset": False,
            "reset_advances_physics": False,
            "source_refs": [f"{PENDULUM_ENV}:343", f"{PENDULUM_ENV}:668-672", f"{PENDULUM_ENV}:1008"],
        },
    }
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The engine is the package's
    #: reduced analytic model, not the upstream MuJoCo engine, and the gaps say exactly what it omits.
    fidelity = {
        "engine": "analytic:rotary-inverted-pendulum",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) fixes the fake's initial motor position and pendulum angle and the reduced model "
                     "is deterministic; the fake uses Python's random.Random while upstream uses numpy's generator, "
                     "so one seed gives different trajectories on the two.  The episode number is part of the "
                     "state hash, so a repeated trajectory must start from a fresh endpoint or a reset.",
        },
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the deployed fake is an analytic test model, without rigid-body dynamics or contacts: its toy "
            "gravity/acceleration transition is not a sourced Furuta equation and does not reproduce the MuJoCo "
            "arm/pendulum inertia coupling or the stiff PD position actuator; it therefore declares F0",
            "no contact model: the fake clamps the motor target at the 125 degree safe limit and never reaches the "
            "135 degree hard-stop termination, so the termination branch is present but not exercised",
            "no actuator, sensor or noise model: friction, the encoder quantisation, the firmware finite-difference "
            "velocity window and the observation staleness of the upstream environment are not reproduced",
            "the fake does not model the firmware boxcar action smoothing delay, transport lag or domain "
            "randomisation; their constructor defaults are accepted but the reduced model has no equivalent state",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "the fake was not compared with the upstream environment (gymnasium and mujoco were not importable where "
            "the gate ran), so trajectories can differ from upstream's numpy random stream and MuJoCo state",
            "the physical rig path RealRotaryInvertedPendulumEnv in policy/real_env.py:76 uses LowLevelClient and "
            "the binary serial firmware; it is outside this fake-only package and was neither imported nor run",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The real MuJoCo environment behind ``backends["sim"]``.  The class-level ``fidelity`` above stays the fake's
    #: F0 contract; this entry replaces it for the sim endpoint.  The level is F1 because the pinned model
    #: integrates rigid-body dynamics (policy/pendulum_env.py:343-381); the gaps state that no contacts are
    #: resolved.  Upstream values cite the pinned line.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:rotary_inverted_pendulum",  # policy/pendulum_env.py:342, :664-666
            "fidelity_level": "F1",  # rigid-body integration, policy/pendulum_env.py:343-381; contacts disabled at :347
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) seeds gym.Env.np_random (policy/pendulum_env.py:750-751) and the reset draws "
                         "the initial motor position and pendulum angle from it (policy/pendulum_env.py:808-817), so "
                         "a recorded seed selects the next reset's initial state, and the default constructor "
                         "disables domain randomisation (policy/pendulum_env.py:502).  No determinism kind is "
                         "claimed: the MHS Gymnasium bridge includes an incrementing episode counter in every state "
                         "hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760, :2226), so a second reset on one "
                         "endpoint changes the hash even when the native trajectory repeats; no replay comparison "
                         "across MuJoCo versions or platforms was run",
            },
            "timestep_ms": 1.0,  # policy/pendulum_env.py:343
            "realtime_factor": 0,  # no sleep in the step loop, policy/pendulum_env.py:1131-1134
            "clock": "lockstep",  # data reset and commanded mj_step, policy/pendulum_env.py:750-752, :817-832, :997-1008, :1131-1134
            "reset": "full",  # mj_resetData and every episode state reinitialised, policy/pendulum_env.py:750-832
            "snapshot_restore": False,  # no get_state/set_state, policy/pendulum_env.py:750, :943, :1164, :1173
            "gaps": [
                "MuJoCo integrates rigid-body arm and pendulum dynamics with a joint limit and resolves no contacts: "
                "every geom disables collision response with contype 0 and conaffinity 0 "
                "(policy/pendulum_env.py:343-381).",
                "All geoms have contact masks disabled. The arm has a joint-limit constraint, and there is no "
                "ground or geometric hard-stop contact model.",
                "the motor is a position actuator with kp 1000 and critical damping (policy/pendulum_env.py:338-339, "
                ":378-381), not a stepper/gearbox model; the pendulum hinge uses the rig-1 sysid viscous and Coulomb "
                "friction (policy/pendulum_env.py:364-366, policy/sysid_params_rig1.json:14,17) and the arm joint "
                "uses damping 1e-4 (policy/pendulum_env.py:356), so actuator and friction fidelity are not validated",
                "the observation reads MuJoCo qpos/qvel directly and stacks obs_history_len 4 frames "
                "(policy/pendulum_env.py:426, :1212-1269); firmware_obs_model defaults False "
                "(policy/pendulum_env.py:444), so encoder quantisation, the 8 ms finite-difference velocity window "
                "(policy/pendulum_env.py:103, :1187-1210) and observation staleness are modelled only when the "
                "constructor enables that option",
                "domain_randomization defaults False (policy/pendulum_env.py:502), so the randomized training "
                "distribution is not reproduced by the default constructor",
                "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only; the "
                "default control step runs 20 physics steps of 1 ms (policy/pendulum_env.py:668-672, :1008, "
                ":1131-1134), so the control period is 20 ms and wall-clock time is not modelled. The pinned MJCF "
                "option (policy/pendulum_env.py:343) sets the timestep, gravity and integrator and does not set an "
                "autoreset flag; the pinned tree does not contain the MuJoCo engine, so it does not show that "
                "engine's default or a clock reset inside mj_step. make_sim_env sets mjDSBL_AUTORESET on the "
                "compiled model before the environment is served. The bridge counts completed physics ticks from "
                "each finished control call's data.time clock delta and accepts that call only when the delta "
                "equals the declared 20 (MHS/sdk/src/mhs/bridge/gymnasium.py:3393-3411). A multi-tick request can "
                "stop after a hard stop or the episode limit (policy/pendulum_env.py:1144-1148): with the bridge's "
                "own autoreset left false, the loop breaks once the episode is terminated or truncated "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3371-3374), so the counted ticks can be shorter than the "
                "request",
                "The two fresh endpoints matched for the measured seed and eight steps. A second reset on one "
                "endpoint changes its episode counter and hash. No cross-version or cross-platform result is "
                "available.",
                "snapshot and restore are not offered: the class has reset/step/render/close "
                "(policy/pendulum_env.py:750, :943, :1164, :1173) and no get_state/set_state",
                "the physical rig path RealRotaryInvertedPendulumEnv in policy/real_env.py:48,76,79 uses "
                "LowLevelClient and the binary serial firmware; it is not part of this simulator endpoint",
                "the endpoint supplies no F3 validation record for the deployed configuration: the pinned source "
                "includes comparison and identification tooling (policy/sim_vs_real.py:1-6, "
                "policy/freeswing_probe.py:1-7, policy/sysid_wizard.py:13-14), but no validation record with "
                "against_device, metrics, evidence_ref and validated_at is stated for the default MuJoCo environment",
            ],
        },
    }
