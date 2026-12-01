"""OpenMHS driver for gh.jerome-graves/yertle: the Yertle quadruped locomotion environment (Gymnasium family).

``learning.yertle_env:YertleEnv`` is a standard ``gymnasium.Env`` that loads the repository's
``simulation/yertle.urdf`` in PyBullet.  A ``GymnasiumDriver`` is configuration only: the bridge derives the whole
contract from the environment's spaces, so ``cap.world.step.v1`` takes ``{ticks, action}`` with
``action.values`` as the 12 joint residuals bounded by the environment's ``Box(-1, 1, (12,))``,
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is
simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The environment is not registered with ``gymnasium.make`` anywhere in the clone: the only registrations are the
Isaac Lab entries in ``isaac_lab/__init__.py``, whose entry point is the external ``isaaclab.envs`` package.  The
``sim`` backend is therefore ``.host:make_env``, which the SDK isolated simulator host imports and calls in its
child process: the factory constructs ``YertleEnv()`` with the defaults at ``learning/yertle_env.py:131-134``.  The
upstream smoke test also constructs the class directly (``learning/smoke_test.py:18``).  The recorded install uses
the pinned checkout on ``PYTHONPATH`` after the editable build fails (``sim.lock.json:28-34,54``).  The checkout
layout preserves ``simulation/yertle.urdf`` beside ``learning/`` (``learning/yertle_env.py:47-49``).  The clone is
packaged (``pyproject.toml:1-28``) and the README's own run is from the checkout (``README.md:122-125``).  Nothing
on the environment is wrapped, patched or subclassed.  The child is used because the ``p.connect(p.DIRECT)`` client
is process-global in this environment (``learning/yertle_env.py:166-171``, ``:174-178``), and the e-stop is the
host's built-in halt: ``builtin:halt`` fences new step and reset calls and confirms after any in-flight call
finishes (``MHS/sdk/docs/sim-host.md:100-107``); the native class exposes ``close()`` for disconnect
(``learning/yertle_env.py:126-400``).

The ``fake`` backend is a pure Python stand-in for the environment interface; it is checked by the fake gate and
integrates none of the upstream's PyBullet dynamics, so its fidelity contract is F0.  ``fidelity_by_backend["sim"]``
publishes the real PyBullet contract (F1).  The fake was never compared with a PyBullet run.

Every Fact cites a line of the clone at the pinned commit 9d04e2d2c1da07d5845807bd36b242b1d0eff843.  Line numbers under
``MHS/`` refer to OpenMHS main at ``75188b9a``.  This package is model-authored and unreviewed: the acceptance gate
checks the fake backend, and sim.lock.json records the gate run of the sim backend on the real upstream.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "learning/yertle_env.py"
README = "README.md"
SMOKE = "learning/smoke_test.py"
PYPROJECT = "pyproject.toml"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset(seed, options)`` is the native signature
#: (learning/yertle_env.py:247).  The sim stop is the SDK host's built-in halt, not an attribute of the environment:
#: the SDK's ``builtin:halt`` fences new step and reset calls and confirms after any in-flight call finishes
#: (MHS/sdk/docs/sim-host.md:100-107, :141-145), and the native class exposes ``close()`` for disconnect
#: (learning/yertle_env.py:126-400).  The fake backend is not hosted.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class Yertle(GymnasiumDriver):
    device_id = "yertle"
    env_id = None  # no gymnasium id is registered for this environment in the clone
    native = "learning.yertle_env:YertleEnv"
    backends = {"fake": ".fake:FakeYertleEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  They leave room for a PyBullet import and DIRECT connection, one
    #: reset that loads the URDF and its meshes, and one step of four physics steps.  The fake backend has no
    #: process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{ENV}:151"
    display_name = "Yertle quadruped locomotion environment (PyBullet)"
    vendor, model = "Jerome Graves", "Yertle"
    tags = ["quadruped", "locomotion", "reinforcement-learning", "simulation", "gymnasium", "pybullet"]
    facts = [
        Fact("YertleEnv is a Gymnasium environment for the Yertle quadruped that loads simulation/yertle.urdf in "
             "PyBullet and exposes the standard Gymnasium API", source="upstream_code", ref=f"{ENV}:1-4"),
        Fact("The module resolves simulation/yertle.urdf from the repository root beside the learning package",
             source="upstream_code", ref=f"{ENV}:47-49"),
        Fact("YertleEnv subclasses gym.Env", source="upstream_code", ref=f"{ENV}:126"),
        Fact("The constructor defaults config and render_mode to None", source="upstream_code", ref=f"{ENV}:131"),
        Fact("The upstream smoke test constructs YertleEnv directly instead of using gymnasium.make",
             source="upstream_code", ref=f"{SMOKE}:18"),
        Fact("The README's own run installs the two requirement files and runs python -m learning.smoke_test from "
             "the checkout", source="vendor_doc", ref=f"{README}:122-125"),
        Fact("The root pyproject.toml declares [project] yertle and its dependencies but has no [build-system] and "
             "no package list", source="upstream_code", ref=f"{PYPROJECT}:1-16"),
        Fact("The robot has 12 actuated joints: the four leg prefixes lf, rf, lb and rb times the three segments "
             "shoulder, thigh and shin", source="upstream_code", ref=f"{ENV}:47-51"),
        Fact("The action space is one residual per actuated joint: a Box with low -1.0 and high 1.0",
             source="upstream_code", ref=f"{ENV}:150-151"),
        Fact("The default action_scale is 0.4 rad", source="upstream_code", ref=f"{ENV}:83-84"),
        Fact("A step adds the scaled action residual to DEFAULT_STANCE and clips each target to the joint soft "
             "limits", source="upstream_code", ref=f"{ENV}:278-281"),
        Fact("The standing pose is shoulder 0.0, thigh -0.6 and shin 0.9 rad, repeated for the four legs",
             source="upstream_code", ref=f"{ENV}:65-71"),
        Fact("The per-joint soft limits are shoulder -45 to 45 degrees, thigh -90 to 20 degrees and shin 13 to 90 "
             "degrees", source="upstream_code", ref=f"{ENV}:56-63"),
        Fact("The observation space is a 48-dimensional Box of unbounded floats", source="upstream_code",
             ref=f"{ENV}:153-156"),
        Fact("The observation concatenates base linear velocity, base angular velocity, projected gravity, the "
             "velocity command, joint positions relative to the stance, joint velocities times 0.1 and the previous "
             "action", source="upstream_code", ref=f"{ENV}:332-343"),
        Fact("The default command ranges are vx 0.15 to 0.35 m/s, vy -0.1 to 0.1 m/s and yaw -0.4 to 0.4 rad/s",
             source="upstream_code", ref=f"{ENV}:91-95"),
        Fact("The simulation steps at 1/240 s and the control loop runs four physics steps per environment step "
             "(60 Hz), and an episode is 12 s", source="upstream_code", ref=f"{ENV}:78-81"),
        Fact("The maximum number of environment steps is int(episode_seconds / (sim_timestep * "
             "control_decimation))", source="upstream_code", ref=f"{ENV}:140"),
        Fact("A step sets truncated when the step count reaches the maximum", source="upstream_code",
             ref=f"{ENV}:297-299"),
        Fact("The termination thresholds are 0.08 m base height and 0.7 rad tilt (about 40 degrees)",
             source="upstream_code", ref=f"{ENV}:97-99"),
        Fact("A step reports terminated when the base height is below min_base_height or the tilt exceeds max_tilt",
             source="upstream_code", ref=f"{ENV}:378-381"),
        Fact("The reward uses exponential kernels for linear and yaw velocity tracking, a forward-progress term "
             "clipped to +-0.5 and penalties on energy, action rate, orientation and height",
             source="upstream_code", ref=f"{ENV}:355-376"),
        Fact("A fall subtracts 5.0 from the reward", source="upstream_code", ref=f"{ENV}:380-381"),
        Fact("reset(seed) replaces the numpy generator, samples a new velocity command, resets the joints to "
             "DEFAULT_STANCE and returns (observation, {})", source="upstream_code", ref=f"{ENV}:247-268"),
        Fact("reset accepts the keyword-only seed and options", source="upstream_code", ref=f"{ENV}:247"),
        Fact("Domain randomisation is on by default: base-mass scale 0.85 to 1.15, foot friction 0.6 to 1.2, "
             "observation noise 0.02 and random pushes every 150 steps of 0.25 m/s", source="upstream_code",
             ref=f"{ENV}:114-120"),
        Fact("The environment connects a PyBullet GUI client only when render_mode is human and a DIRECT (headless) "
             "client otherwise", source="upstream_code", ref=f"{ENV}:166-171"),
        Fact("The reset path calls PyBullet without a client id", source="upstream_code",
             ref=f"{ENV}:174-178"),
        Fact("step clips residual actions to [-1, 1], scales and adds them to DEFAULT_STANCE, clips the resulting "
             "targets to the joint soft limits, runs control_decimation physics steps, and returns the Gymnasium "
             "five-tuple", source="upstream_code", ref=f"{ENV}:278-299"),
        Fact("render() returns a 640 by 480 RGB array when render_mode is rgb_array", source="upstream_code",
             ref=f"{ENV}:385-394"),
        Fact("If its stored client is still connected, close() disconnects it and clears the stored ID",
             source="upstream_code", ref=f"{ENV}:397-400"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity FID-002).  The fake is a stand-in
    #: that integrates none of the upstream's PyBullet dynamics, so its level is F0.  The real PyBullet contract is
    #: published separately in ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:yertle-interface-stand-in",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's Python random.Random before the command and observation noise "
                     "are drawn, and the fake is deterministic for the same seed and actions; upstream uses "
                     "numpy's default_rng, so one seed does not give the same values on the two implementations",
        },
        "timestep_ms": 1000.0 / 60.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a pure Python stand-in for the PyBullet environment: it models no rigid-body dynamics, "
            "ground contact, foot friction, position servo, URDF inertia override or fall; base velocity is a "
            "first-order stand-in for the sampled command and joint motion is a first-order approach to the "
            "clipped targets",
            "the fake never falls, so terminated is always false and only the default episode length truncates",
            "the observation composition and reward formula follow learning/yertle_env.py:332-382, but the values "
            "come from the fake and were never compared with a PyBullet run",
            "upstream draws the command, mass/friction and observation noise from numpy's default_rng; the fake "
            "uses Python's random.Random, so a seed gives different values on the two",
            "no rendering: render() and the 640x480 rgb_array frame are not modelled "
            "(learning/yertle_env.py:385-395), and the bridge does not bind cap.world.render.v1",
            "no wall-clock pacing: realtime_factor 0; the fake advances one control step per bridge tick",
            "the fake was never compared with the upstream environment; the sim backend builds the real "
            "YertleEnv from the pinned export at /src in the isolated simulator host",
            "no physical Yertle is modelled and no hardware run was made",
        ],
    }
    #: The fidelity contract of the real PyBullet environment the sim backend opens (spec 05-fidelity FID-002).
    #: F1: rigid-body dynamics with contacts.  The engine is upstream's PyBullet import
    #: (learning/yertle_env.py:44-45); the resolved version 3.2.7 is recorded in sim.lock.json:45.
    #: ``timestep_ms`` is the 1/60 s control period under this batch's convention: one ``cap.world.step.v1`` tick
    #: calls ``YertleEnv.step`` once and integrates four 1/240 s physics steps (learning/yertle_env.py:78-80,
    #: :291-292).  ``determinism.kind`` is ``none`` pending native replay evidence: the reset seed controls the
    #: environment's NumPy draws, and the SDK stages a seed for reset
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3220-3224, :3606-3626).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "An explicit reset seed replaces the NumPy generator before reset draws friction, mass and "
                         "the velocity command. Later push and observation-noise draws use the same generator. "
                         "Native replay equality is unverified "
                         "(learning/yertle_env.py:180-181, :210, :243-268, :301-313, :345-346)",
            },
            "timestep_ms": 1000.0 / 60.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The model uses mesh contacts (simulation/yertle.urdf:44-47, :109-112), isotropic inertia "
                "estimates and PyBullet position control (learning/yertle_env.py:174-236, :283-292). Observations "
                "use simulator base and joint state, projected gravity and additive Gaussian noise "
                "(learning/yertle_env.py:316-346). The package supplies no physical-device validation.",
                "One SDK tick calls YertleEnv.step once. It integrates four 4.167 ms physics steps for a 16.667 ms "
                "control period, which is the published timestep_ms (learning/yertle_env.py:78-80, :291-292).",
                "domain randomisation draws the base mass scale, foot friction, observation noise and pushes from "
                "numpy's default_rng seeded by reset(seed) (learning/yertle_env.py:180-181, :210, :243-250, "
                ":301-313, :345-346). Replay equality is unverified.",
                "No protocol snapshot or restore is exposed by the isolated host (MHS/sdk/docs/sim-host.md:93-98). "
                "Reset reconstructs the world (learning/yertle_env.py:174-191, :247-268).",
                "no wall-clock pacing: realtime_factor 0; PyBullet advances only when the caller steps it "
                "(learning/yertle_env.py:291-292)",
                "With render_mode=None, the environment opens a DIRECT client and render() returns None "
                "(learning/yertle_env.py:131, :166-171, :385-395). The host exposes no cap.world.render.v1 "
                "(MHS/sdk/docs/sim-host.md:95-98).",
                "The recorded install uses the pinned checkout on PYTHONPATH after the editable build fails "
                "(sim.lock.json:28-34,54). The checkout layout preserves simulation/yertle.urdf beside learning/ "
                "(learning/yertle_env.py:47-49; README.md:122-125; pyproject.toml:1-28).",
                "The SDK's builtin:halt fences new step and reset calls and confirms after any in-flight call "
                "finishes (MHS/sdk/docs/sim-host.md:100-107, :141-145). The native class exposes close() for "
                "disconnect (learning/yertle_env.py:126-400).",
                "The backend models Yertle from its URDF (learning/yertle_env.py:47-49, :184-191). The package "
                "supplies no comparison with measurements from a physical Yertle.",
            ],
        },
    }
