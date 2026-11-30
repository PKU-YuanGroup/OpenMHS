"""OpenMHS Gymnasium driver for the UR reach environment of gh.darshmenon/ur3_ros2_pick_and_place.

DEVIATION FROM THE CARD: the card names RosDriver (family ros), but the card's
confirmed entry symbols are Gymnasium environment classes, not a ROS topic or
service surface.  The repository also contains ROS policy nodes, yet the
selected entry point ``mujoco_ur_rl_ros2.envs.ur_reach_env:URReachEnv`` is a
``gymnasium.Env`` driven through ``reset`` and ``step``.  A Gymnasium
environment does not become a ROS transport driver because the repository
contains ROS code, so this package uses ``GymnasiumDriver`` and serves the
catalogue's ``cap.world.step.v1``, ``cap.world.reset.v1`` and
``cap.world.seed.v1`` classes.

The upstream environment builds its scene from MuJoCo Menagerie files under
``$MUJOCO_MENAGERIE_PATH`` or ``~/mujoco_menagerie`` (ur_reach_env.py:11-23).
The ``sim`` backend below imports the environment package installed from the
pinned subproject and constructs that same ``URReachEnv``; the Menagerie files
are the upstream's published models, supplied by the package's sim asset manifest
and named through ``MUJOCO_MENAGERIE_PATH``.  The fake remains the package's F0
analytic stand-in and is not a physics claim.

Every Fact cites the pinned clone at e58ea6178d8d8195beb92387ba365227840a96a9.
No hardware was attached, no ROS graph was started and no MuJoCo simulation
was run while writing this package; the sim-gate run is the evidence for the
real environment.
"""

from mhs.driver import Fact, GymnasiumDriver


# One hinge and one geom.  No <flag autoreset>, so a compiled model leaves numerical
# autoreset enabled.  The probe below is this library's failure path, not the robot.
# It runs in a child process: the serving process never installs the warning callback.
_AUTORESET_PROBE_XML = (
    "<mujoco><option timestep=\"0.002\"/>"
    "<worldbody><body><joint type=\"hinge\"/><geom size=\"0.1\"/></body></worldbody></mujoco>"
)


def _autoreset_bit(mujoco):
    """The compiled disable bit, or a refusal if this MuJoCo has no such flag."""
    try:
        bit = int(mujoco.mjtDisableBit.mjDSBL_AUTORESET)
    except (AttributeError, TypeError, ValueError) as exc:
        raise RuntimeError(
            "the installed MuJoCo has no mjDSBL_AUTORESET, so numerical autoreset cannot be disabled"
        ) from exc
    if bit <= 0:
        raise RuntimeError(f"mjDSBL_AUTORESET is not a positive disable bit: {bit}")
    return bit


def _set_autoreset_disabled(model, bit):
    """Set the bit on a compiled model and refuse a write that does not stick."""
    try:
        model.opt.disableflags = int(model.opt.disableflags) | bit
        observed = int(model.opt.disableflags)
    except (AttributeError, TypeError, ValueError) as exc:
        raise RuntimeError("the compiled MuJoCo model did not expose disableflags") from exc
    if observed & bit == 0:
        raise RuntimeError(
            "the compiled model did not keep mjDSBL_AUTORESET, so a bad state can rewind data.time"
        )


def _clock_near(left, right):
    return abs(float(left) - float(right)) < 1e-6


def _probe_numerical_autoreset(mujoco, bit):
    """Refuse this MuJoCo unless a bad qpos rewinds the clock only while autoreset is enabled.

    Call this only from the probe process.  It swaps MuJoCo's process-global warning
    callback (python/mujoco/callbacks.cc:173, set at :434 and read at :520).  The lock
    inside each call does not cover this get-then-set pair, so two overlapping calls in
    the serving process can leave a no-op handler installed after both return.

    MuJoCo 3.17.0 ``mj_checkPos`` / ``mj_checkVel`` / ``mj_checkAcc`` call ``mj_resetData``
    when the bit is clear (src/engine/engine_forward.c:57-114).  ``mj_resetData`` sets
    ``data.time`` to 0 (src/engine/engine_io.c:1397) and ``mj_step`` then continues
    (engine_forward.c:2001-2011), so one bad step ends near a single timestep.  With the
    bit set, the same step warns and advances ``data.time`` by one timestep.
    """
    previous = mujoco.get_mju_user_warning()
    mujoco.set_mju_user_warning(lambda _message: None)
    try:
        enabled = mujoco.MjModel.from_xml_string(_AUTORESET_PROBE_XML)
        if int(enabled.opt.disableflags) & bit:
            raise RuntimeError("the probe model compiled with numerical autoreset already disabled")
        timestep = float(enabled.opt.timestep)
        enabled_data = mujoco.MjData(enabled)
        enabled_data.time = 1.0
        enabled_data.qpos[0] = float("nan")
        mujoco.mj_step(enabled, enabled_data)
        if not _clock_near(enabled_data.time, timestep):
            raise RuntimeError(
                "with numerical autoreset left enabled, a bad qpos did not rewind data.time "
                f"to one timestep (time={float(enabled_data.time)}, timestep={timestep})"
            )
        disabled = mujoco.MjModel.from_xml_string(_AUTORESET_PROBE_XML)
        _set_autoreset_disabled(disabled, bit)
        disabled_data = mujoco.MjData(disabled)
        disabled_data.time = 1.0
        disabled_data.qpos[0] = float("nan")
        mujoco.mj_step(disabled, disabled_data)
        qpos = float(disabled_data.qpos[0])
        # NaN is not equal to itself.  mj_resetData would have replaced it with a finite qpos0.
        advanced = _clock_near(disabled_data.time, 1.0 + timestep)
        if not advanced or qpos == qpos:
            raise RuntimeError(
                "with mjDSBL_AUTORESET set, a bad qpos still rewound the clock or cleared qpos "
                f"(time={float(disabled_data.time)}, qpos={qpos})"
            )
    finally:
        mujoco.set_mju_user_warning(previous)


_AUTORESET_PROBE_ENV = "MHS_UR_REACH_AUTORESET_PROBE"


def _autoreset_probe_child():
    """Entry point of the probe process.  Do not call this in the serving process."""
    import mujoco

    _probe_numerical_autoreset(mujoco, _autoreset_bit(mujoco))


def _probe_failure_path_isolated():
    """Run the failure-path probe in a child, away from the serving process.

    The compiled flag check on the deployed model stays in the caller.  Only the
    child installs the no-op warning handler, so an interleaving of two factory
    calls cannot restore that handler into the process that serves the model.
    """
    import os
    import subprocess
    import sys

    env = os.environ.copy()
    env[_AUTORESET_PROBE_ENV] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    parent_path = os.pathsep.join(sys.path)
    prior = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = parent_path if not prior else parent_path + os.pathsep + prior
    try:
        completed = subprocess.run(
            [sys.executable, __file__],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("the numerical-autoreset failure-path probe did not finish") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "no output").strip().splitlines()
        tail = detail[-1] if detail else "no output"
        raise RuntimeError("numerical autoreset failure-path probe failed: " + tail[:400])


def _require_no_numerical_autoreset(model):
    """Disable numerical autoreset on the deployed model and verify flag and failure path.

    The compiled ``mjDSBL_AUTORESET`` bit is set and checked on ``model`` in this
    process.  The one-joint failure-path probe runs in a child process.
    """
    import mujoco

    bit = _autoreset_bit(mujoco)
    _set_autoreset_disabled(model, bit)
    _probe_failure_path_isolated()


def make_sim_env(*, render_mode=None, **options):
    """Build the pinned upstream ``URReachEnv`` from its installed ``envs`` package.

    This is the upstream constructor, called with the one keyword it accepts
    (ur_reach_env.py:31).  No class, observation, reward or action is replaced.
    After compile, ``mjDSBL_AUTORESET`` is set on this model and checked in the
    serving process.  A one-joint probe, in its own process, checks that a bad
    ``qpos`` rewinds ``data.time`` only while that bit is clear.  A model that
    can still rewind the clock is not served.  The serving process does not
    install MuJoCo's process-global warning callback.
    The upstream ``_menagerie()`` lookup (ur_reach_env.py:11-23) reads
    ``MUJOCO_MENAGERIE_PATH``, which run-env.json points at the read-only asset
    mount of the unchanged Menagerie files.
    """
    if options:
        raise TypeError(f"the pinned URReachEnv takes no options besides render_mode: {sorted(options)}")
    from envs.ur_reach_env import URReachEnv

    env = URReachEnv(render_mode=render_mode)
    try:
        _require_no_numerical_autoreset(env.model)
    except Exception:
        try:
            env.close()
        except Exception:
            pass
        raise
    return env


class URReach(GymnasiumDriver):
    """The UR5e reach Gymnasium environment behind the ``cap.world.*`` classes."""

    device_id = "ur-reach"
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    native = "mujoco_ur_rl_ros2.envs.ur_reach_env:URReachEnv"
    backends = {"fake": ".fake:FakeURReachEnv", "sim": make_sim_env}
    # Pinned step integrates exactly five times (ur_reach_env.py:100-104); reset uses
    # mj_resetData and mj_forward without mj_step (ur_reach_env.py:81-98).  The upstream
    # constructor and the Menagerie option leave numerical autoreset enabled
    # (ur_reach_env.py:52, universal_robots_ur5e/ur5e.xml:4).  make_sim_env sets
    # mjDSBL_AUTORESET on the compiled model in this process and runs the bad-state
    # probe in a child (driver.py:32-200) before physics-tick accounting, which is the sim backend
    # only.  The fake keeps main's untimed step: ticks stay optional and count environment
    # calls.  The deployment must have no external stepper.
    timing_by_backend = {
        "sim": {
            "mode": "physics_ticks_v1",
            "control_decimation": 5,
            "physics_timestep_attr": "model.opt.timestep",
            "physics_clock_attr": "data.time",
            "native_autoreset": False,
            "reset_advances_physics": False,
            "source_refs": [
                "mujoco_ur_rl_ros2/envs/ur_reach_env.py:52-56",
                "mujoco_ur_rl_ros2/envs/ur_reach_env.py:81-98",
                "mujoco_ur_rl_ros2/envs/ur_reach_env.py:100-119",
                "driver.py:32-200",
            ],
        },
    }

    tags = ["gymnasium", "mujoco", "simulation", "ur5e", "reach", "rl"]
    display_name = "UR5e reach Gymnasium environment"
    vendor = "darshmenon"
    model = "UR5e"

    # The fake copies the upstream action-space bounds; cite the line that
    # writes -1.0 and 1.0 (the shape is six from ur_reach_env.py:55).
    action_space_ref = "mujoco_ur_rl_ros2/envs/ur_reach_env.py:65"

    facts = [
        Fact(
            "URReachEnv is a Gymnasium environment (a gym.Env subclass) for a UR5e reach task.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:26-27",
        ),
        Fact(
            "URReachEnv resolves MuJoCo Menagerie models from $MUJOCO_MENAGERIE_PATH or "
            "~/mujoco_menagerie and raises FileNotFoundError when that directory is absent.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:11-23",
        ),
        Fact(
            "URReachEnv models six UR5e joints and composes a 15-number observation from six joint "
            "positions, six joint velocities and three target coordinates.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:55-61",
        ),
        Fact(
            "The action space is a six-element Box with low -1.0 and high 1.0; the six inputs are scaled "
            "position-servo targets (universal_robots_ur5e/ur5e.xml:10-11,124-130).",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:55-66",
        ),
        Fact(
            "Each upstream action is scaled by 0.5 onto the six arm position-servo targets and advances the "
            "MuJoCo model with five mj_step calls (universal_robots_ur5e/ur5e.xml:10-11,124-130).",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:100-104",
        ),
        Fact(
            "URReachEnv stores the model timestep multiplied by five as its _dt attribute.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:56",
        ),
        Fact(
            "On reset the environment restores the MuJoCo data and samples the target radius from 0.2 to "
            "0.55, the azimuth from -pi/2 to pi/2 and the elevation from 0.1 to pi/2.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:81-93",
        ),
        Fact(
            "The step reward is the negative end-effector-to-target distance plus 1.0 when that distance "
            "is below 0.05.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:106-111",
        ),
        Fact(
            "The episode terminates when the end-effector-to-target distance is below 0.02 and truncates "
            "after the simulated time exceeds 10.0 s.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:113-114",
        ),
        Fact(
            "render() lazily launches a passive MuJoCo viewer when render_mode is human, and close() closes that viewer.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:121-129",
        ),
        Fact(
            "The reach environment imports numpy, mujoco and gymnasium at module scope.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/ur_reach_env.py:4-8",
        ),
        Fact(
            "The envs package initialiser imports the reach, pick-place, dual-arm and shared-arm environments.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/__init__.py:1-4",
        ),
        Fact(
            "The sibling shared-arm environment imports stable_baselines3's VecEnv at module scope, so importing the "
            "envs package requires stable-baselines3 as well as the simulator imports.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/envs/shared_arm_env.py:4",
        ),
        Fact(
            "The environment modules are packages under mujoco_ur_rl_ros2/envs, and the subproject's setup.py installs "
            "the packages found there while declaring only setuptools.",
            source="upstream_code",
            ref="mujoco_ur_rl_ros2/setup.py:9-18",
        ),
    ]

    safe_state = (
        "The software latch refuses subsequent world steps; it does not reset the episode or resample the target. "
        "An in-flight native step is not a physical stop; the simulated environment has no hardware output."
    )

    # The deployed package fake is a deterministic, analytic stand-in.  It is
    # not the upstream MuJoCo simulator, so its timestep is zero and the
    # physics gaps below are part of the contract rather than an implicit claim.
    fidelity_by_backend = {
        "fake": {
            "engine": "analytic:package stand-in (no MuJoCo physics)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "the fake seeds a Python random.Random from reset(seed); it exposes no state snapshot",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the fake is a package stand-in: it does not run MuJoCo, load the universal_robots_ur5e/ur5e.xml "
                "and robotiq_2f85/2f85.xml Menagerie models, or model contacts, a gripper or rigid-body dynamics",
                "the upstream environment needs MuJoCo and a mujoco_menagerie checkout at $MUJOCO_MENAGERIE_PATH "
                "or ~/mujoco_menagerie (ur_reach_env.py:11-23); the fake never imports or runs that simulator",
                "the fake returns a 15-number observation (six placeholder joint positions, six placeholder joint "
                "velocities, three placeholder target coordinates) matching the upstream size, but the values are "
                "test data and do not reproduce MuJoCo state",
                "the fake does not model the upstream reward, termination or truncation criteria; it reports a "
                "placeholder distance reward and returns terminated and truncated as false",
                "the fake has no physics timestep, contacts, rendering or viewer and no wall-clock pacing; upstream "
                "_dt is the model timestep times five (ur_reach_env.py:56)",
                "the fake exposes no get_state/set_state, so the bridge cannot take exact snapshots and declares "
                "seeded rather than exact determinism",
            ],
        },
        "sim": {
            "engine": "mujoco:envs.ur_reach_env.URReachEnv",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none", "seed_control": "parameter",
                "notes": "the upstream reset seeds Gymnasium's np_random and draws the target "
                         "(ur_reach_env.py:81-98, including the draws at 86-88) and the step path draws no random "
                         "values (ur_reach_env.py:100-119). Two fresh endpoints matched on the recorded seeded "
                         "eight-step trajectory. The MHS Gymnasium bridge includes an incrementing episode counter "
                         "in state_hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761,2225-2228), so subsequent "
                         "resets on one endpoint change the hash. No replay guarantee is declared",
            },
            # The upstream multiplies model.opt.timestep by five for its control period
            # (ur_reach_env.py:56); the externally pinned Menagerie ur5e.xml (the sim.lock.json assets) sets no
            # <option timestep>, so MuJoCo's library default 0.002 s physics timestep applies.  The number is not
            # a line of the clone; timing_by_backend names model.opt.timestep and the bridge verifies this value
            # at open time.
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the model and its meshes are external Menagerie assets pinned by the package's sim asset manifest "
                "(sim.lock.json), not files of the upstream clone; the clone states only that _menagerie() loads "
                "universal_robots_ur5e/ur5e.xml and robotiq_2f85/2f85.xml (ur_reach_env.py:11-23,35-36), so the "
                "exact collision, inertia and actuator parameters were not read from the pinned clone",
                "physics_ticks_v1 fixes five physics steps per native control call (ur_reach_env.py:52-56,100-104). "
                "The Menagerie option and the upstream constructor leave numerical autoreset enabled "
                "(universal_robots_ur5e/ur5e.xml:4, ur_reach_env.py:52). make_sim_env sets mjDSBL_AUTORESET on the "
                "compiled model in the serving process and refuses to serve unless that bit sticks. A one-joint "
                "failure-path probe runs in its own process, so the serving process does not install MuJoCo's "
                "process-global warning callback: with the bit clear, a bad qpos rewinds data.time through "
                "mj_resetData; with the bit set, the same step warns and advances data.time by one timestep "
                "(driver.py:32-200; MuJoCo 3.17.0 src/engine/engine_forward.c:57-114,2001-2011 and "
                "src/engine/engine_io.c:1397). The bridge checks for out-of-band clock changes and verifies the "
                "net advance per opaque native call (MHS/sdk/src/mhs/bridge/gymnasium.py:3375-3411). A hidden "
                "discontinuity that "
                "preserves the expected net delta is outside that check. The pinned clone does not state the 2 ms "
                "value: the compiled external ur5e.xml sets no <option timestep> (universal_robots_ur5e/ur5e.xml:4), "
                "so the engine's 0.002 s default applies. The saved live receipt verified 2 ms physics, five "
                "completed ticks and a 10 ms control call",
                "MuJoCo resolves contacts using the Menagerie geometry and friction parameters, including 0.7 and "
                "0.6 on the gripper pads (robotiq_2f85/2f85.xml:45-53,151-158). The six arm inputs are scaled "
                "position-servo targets (universal_robots_ur5e/ur5e.xml:9-25,124-130), and the step does not "
                "command a gripper channel (ur_reach_env.py:55,100-104). The observation exposes ideal joint state "
                "and target position (ur_reach_env.py:75-79). Contact and actuator parameters have no hardware "
                "calibration here. The external models are loaded and compiled at ur_reach_env.py:35-38,52",
                "no wall-clock pacing; the pinned render() has only a human viewer branch (ur_reach_env.py:121-125) "
                "although the class metadata advertises rgb_array (ur_reach_env.py:29), and the environment exposes "
                "no get_state/set_state, so mhs.snapshot and mhs.restore are not supported",
                "Two fresh endpoints matched on the recorded seeded eight-step trajectory. Subsequent resets on one "
                "endpoint increment the hash's episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761,"
                "2225-2228). No replay guarantee is declared. The reset seeds Gymnasium's np_random and draws the "
                "target (ur_reach_env.py:81-98) and step draws no random values (ur_reach_env.py:100-119)",
            ],
        },
    }


if __name__ == "__main__":
    import os
    import sys

    if os.environ.get(_AUTORESET_PROBE_ENV) == "1":
        try:
            _autoreset_probe_child()
        except Exception as exc:
            sys.stderr.write(f"{type(exc).__name__}: {exc}\n")
            sys.exit(1)
