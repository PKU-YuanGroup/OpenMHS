"""OpenMHS driver for gh.google-deepmind/mujoco_playground: the dm_control acrobot MJCF as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the acrobot scene of the card (``models[0]``,
``mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml``) and the bridge derives the whole contract from the model
it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked against the
model's ``actuator_ctrlrange`` before it is written to ``data.ctrl``, then ``mj_step`` runs ``ticks`` times.
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).  The
device is simulated (R0): there is no hardware backend and no operator-required limit; the model's control range is
derived from the MJCF file itself.

The upstream is a suite of MJX environments (README.md:7).  The acrobot environment class is
``mujoco_playground._src.dm_control_suite.acrobot:Balance`` (acrobot.py:45); it loads this MJCF into
``mujoco.MjModel`` (acrobot.py:62-67) and adds the observation, reward and episode logic of a dm_control task
(acrobot.py:104-148).  This package serves the raw MuJoCo model contract, not the JAX environment: the reset restores
the model defaults and does not reproduce the environment's random qpos draw (acrobot.py:80-85).

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same model file for the actuator count, the control range, the joint dimensions and the time
step, but its integration is a placeholder, not MuJoCo's physics; the class-level ``fidelity`` is that stand-in's own
F0 contract and its ``gaps`` list every difference.  The real simulator's contract is ``fidelity_by_backend["sim"]``
(F1: the real ``mujoco`` library stepping the same MJCF), so an agent can tell the stand-in from the simulator.  A
backend name that ``backends`` does not list (``sim``) leaves ``native`` None, so the SDK's MuJoCo bridge imports the
real ``mujoco`` module and loads the same file; ``sim.lock.json`` records the 2026-11-28 run on that engine in its
container.  This package is model-authored and unreviewed: the acceptance gate checks the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/google-deepmind/mujoco_playground/" + MODEL
ACROBOT = "mujoco_playground/_src/dm_control_suite/acrobot.py"
SUITE_README = "mujoco_playground/_src/dm_control_suite/README.md"
COMMON = "mujoco_playground/_src/dm_control_suite/common.py"


class Acrobot(MujocoDriver):
    device_id = "acrobot"
    model_path = MODEL_PATH
    native = "mujoco_playground._src.dm_control_suite.acrobot:Balance"
    backends = {"fake": FakeMujoco}
    display_name = "DM Control acrobot (MuJoCo Playground)"
    vendor, model = "Google DeepMind", "acrobot"
    tags = ["acrobot", "dm-control", "mujoco", "playground", "simulation", "robot"]
    facts = [
        Fact("The repository is a suite of GPU-accelerated environments for robot learning and sim-to-real, built "
             "with MuJoCo MJX", source="vendor_doc", ref="README.md:7"),
        Fact("The suite includes the classic control environments from dm_control", source="vendor_doc",
             ref="README.md:11"),
        Fact("The dm_control suite is a re-implementation of the DeepMind Control Suite using MJX",
             source="vendor_doc", ref=f"{SUITE_README}:3"),
        Fact("acrobot-swingup is one of the implemented dm_control suite environments", source="vendor_doc",
             ref=f"{SUITE_README}:12"),
        Fact("The acrobot environment class is Balance, a subclass of mjx_env.MjxEnv", source="upstream_code",
             ref=f"{ACROBOT}:45"),
        Fact("The acrobot default config sets ctrl_dt=0.01, sim_dt=0.01, episode_length=1000 and action_repeat=1",
             source="upstream_code", ref=f"{ACROBOT}:32-42"),
        Fact("The environment reads the acrobot MJCF text, builds mujoco.MjModel.from_xml_string with the suite "
             "assets and writes sim_dt to model.opt.timestep", source="upstream_code", ref=f"{ACROBOT}:62-67"),
        Fact("The suite assets are all files of the xmls/common directory, read as bytes", source="upstream_code",
             ref=f"{COMMON}:21-29"),
        Fact("The acrobot MJCF is a model named acrobot that includes the visual, skybox and materials files",
             source="upstream_code", ref=f"{MODEL}:8-11"),
        Fact("The MJCF default sets joint damping to .05 and capsule geoms of mass 1", source="upstream_code",
             ref=f"{MODEL}:13-16"),
        Fact("The MJCF sets timestep 0.01 s, iterations 2 and ls_iterations 4, with constraint and eulerdamp disabled",
             source="upstream_code", ref=f"{MODEL}:18-20"),
        Fact("The model has a floor plane, a target site at z=4 and fixed and lookat cameras", source="upstream_code",
             ref=f"{MODEL}:22-27"),
        Fact("The model has two hinge joints named shoulder and elbow, a capsule arm for each, and a tip site at the "
             "far end of the lower arm", source="upstream_code", ref=f"{MODEL}:28-37"),
        Fact("The model has one motor actuator on the elbow joint with gear 2 and ctrlrange -1 to 1",
             source="upstream_code", ref=f"{MODEL}:41"),
        Fact("The environment's reset draws every qpos value uniformly from -pi to pi",
             source="upstream_code", ref=f"{ACROBOT}:80-85"),
        Fact("The environment steps through mjx_env.step with n_substeps and reports done when qpos or qvel contains "
             "NaN", source="upstream_code", ref=f"{ACROBOT}:104-110"),
        Fact("The observation concatenates the orientation vector and the joint velocities", source="upstream_code",
             ref=f"{ACROBOT}:112-116"),
        Fact("The orientation vector is the horizontal and vertical components of the two arm body z-axes",
             source="upstream_code", ref=f"{ACROBOT}:132-148"),
        Fact("The reward is a tolerance of the tip-to-target distance with bounds 0 to target_radius",
             source="upstream_code", ref=f"{ACROBOT}:118-130"),
        Fact("The reward margin is 0.0 for the sparse variant and 1.0 for the dense variant", source="upstream_code",
             ref=f"{ACROBOT}:60"),
        Fact("The action size is the model's number of actuators nu", source="upstream_code", ref=f"{ACROBOT}:154-156"),
        Fact("The package requires Python 3.11 or newer", source="vendor_doc", ref="pyproject.toml:12"),
        Fact("The runtime dependencies include mujoco-mjx>=3.6.0 and mujoco>=3.6.0", source="vendor_doc",
             ref="pyproject.toml:24-38"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it moves the
    #: actuated joint by a placeholder velocity and integrates no rigid-body dynamics.  The real simulator's own
    #: contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder joint integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same placeholder update for the same reset and ctrl sequence: "
                     "fake.py draws no random numbers, mj_resetData zeroes qpos, qvel, ctrl and time, and mj_step "
                     "sets the actuated joint's velocity from ctrl with fixed arithmetic. The reset seed is not "
                     "used; that repeatability is fake.py's, not MuJoCo's mj_step. The upstream environment's "
                     "random qpos reset (acrobot.py:80-85) is not reproduced.",
        },
        # fake.py reads the model's <option timestep="0.01"/> (acrobot.xml:18) into model.opt.timestep and advances
        # qpos by that step; the integration at that step is a placeholder, not MuJoCo's physics.
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "sets the actuated joint's qvel to ctrl * 0.01 (a placeholder coefficient) and integrates qpos at the "
            "model's step; it models no rigid-body dynamics, inertia, gravity, force, contact, constraint, friction, "
            "tendon or actuator dynamics",
            "the stand-in parses the card's MJCF and its <include> elements for the actuator count, the actuator "
            "ctrlrange, the joint dimensions and the option time step only (fake.py); it loads no mesh or texture, "
            "resolves no contact, constraint or tendon, does not apply the elbow motor's gear 2 (acrobot.xml:41) "
            "and only exposes its ctrlrange -1 to 1",
            "timestep_ms 10.0 copies the model's <option timestep=\"0.01\"> (acrobot.xml:18), which the stand-in "
            "reads; the stand-in's update at that step is a placeholder, not MuJoCo's mj_step",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge's snapshot uses its basic "
            "checkpoint profile (time, qpos, qvel, ctrl and actuator activation), not MuJoCo's full integration "
            "state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the model's step only",
            "the upstream environment's random qpos reset (acrobot.py:80-85), observation (acrobot.py:112-116 and "
            ":132-148), tolerance reward (acrobot.py:118-130) and NaN episode terminator (acrobot.py:104-110) are "
            "not served or reproduced",
            "MuJoCo itself was not importable where the fake gate runs, so the stand-in was not compared with the "
            "real engine or with the upstream Balance/MJX environment",
            "no physical acrobot is modelled and nothing was validated against hardware: F3 is not claimed",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``backends`` does not name ``sim``, so that backend leaves ``native`` None and the SDK's MuJoCo
    #: bridge imports the pinned real ``mujoco`` library and steps the same MJCF with ``mujoco.mj_step``.  Each value
    #: cites the upstream line that states it; where the clone states nothing, the gaps say so instead of inventing
    #: a value.  ``sim.lock.json`` records a 2026-11-28 run of this backend on linux/arm64.
    fidelity_by_backend = {
        "sim": {
            # The upstream imports mujoco (acrobot.py:22) and loads the MJCF into mujoco.MjModel (acrobot.py:64-67).
            # The environment then puts that model into MJX (acrobot.py:68-70) and steps it with mjx_env.step ->
            # mjx.step (acrobot.py:105; mjx_env.py:190-201); this package's sim backend runs the C mujoco library's
            # mj_step through the SDK bridge instead, which the gaps state.
            "engine": "mujoco",
            # F1: the MJCF is a rigid-body model with two hinge joints and capsule geoms (acrobot.xml:28-37), a
            # floor plane (acrobot.xml:24) and an integration option (acrobot.xml:18-20). Its constraints are
            # disabled (acrobot.xml:19) and its only actuator is a simple motor (acrobot.xml:41); contact and
            # actuator fidelity are gaps, and the acrobot model declares no sensor or noise model, so F2 is not
            # claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The acrobot environment's only random draw is Balance.reset: it splits the rng parameter and
                # draws qpos uniformly from -pi to pi (acrobot.py:80-85). The served reset is the bridge's
                # mj_resetData + mj_forward and takes no rng; the bridge publishes determinism none.
                "kind": "none",
                "seed_control": "none",
                "notes": "the acrobot environment states no determinism claim; its only random draw is its reset, "
                         "which takes a JAX rng and draws qpos uniformly from -pi to pi (acrobot.py:80-85). "
                         "cap.world.reset.v1 accepts a seed for the class contract but the served reset restores "
                         "the model defaults with mj_resetData and does not use it, so no seed selects a "
                         "trajectory. The SDK MuJoCo bridge publishes determinism none for its step and reset.",
            },
            # The served model's <option timestep="0.01"/> (acrobot.xml:18) is the integration step the bridge
            # reads from model.opt.timestep; one tick is one 10 ms physics step. The upstream environment reaches
            # the same value by overwriting model.opt.timestep with sim_dt (acrobot.py:67), whose default is 0.01
            # (acrobot.py:35); its ctrl_dt is also 0.01 (acrobot.py:34) and action_repeat is 1 (acrobot.py:37), so
            # n_substeps = round(ctrl_dt / sim_dt) = 1 (mjx_env.py:299-301) and its control step is one physics step.
            "timestep_ms": 10.0,
            # mjx_env.step is a jax.lax.scan over mjx.step with no sleep (mjx_env.py:190-201; acrobot.py:105); the
            # acrobot environment and mjx_env.step state no wall-clock pacing or realtime factor, and the served
            # bridge does not pace either.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step, as the upstream environment's
            # mjx_env.step is the only call that advances its model (acrobot.py:104-110). The acrobot environment
            # states no clock mode; lockstep is the served deployment.
            "clock": "lockstep",
            # The served reset is mj_resetData + mj_forward: every model default, not a keyframe (the MJCF declares
            # no <keyframe>). Upstream Balance.reset instead builds new data and draws qpos (acrobot.py:80-93),
            # which this package does not reproduce (gap).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==4.0.1) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION. Balance defines no get_state/set_state (its state entry points
            # are reset at acrobot.py:80 and step at :104), so snapshots are the bridge's, not an upstream feature.
            "snapshot_restore": True,
            "gaps": [
                "the served model is stepped by MuJoCo's rigid-body dynamics, but it disables its constraint solver "
                "(<flag constraint=\"disable\"/>, acrobot.xml:19) and its only actuator is a simple motor with gear "
                "2 and ctrlrange -1 to 1 (acrobot.xml:41); contact, constraint, friction and actuator fidelity are "
                "not claimed, and no sensor or noise model is declared, so F2 is not claimed",
                "the upstream environment puts the model into MJX (acrobot.py:68-70) and steps it with "
                "mjx_env.step -> mjx.step (acrobot.py:105; mjx_env.py:190-201), with impl \"warp\" by default "
                "(acrobot.py:39); this package's sim backend steps the raw MJCF with the C mujoco library's "
                "mj_step through the SDK bridge, not MJX, so no trajectory here is an MJX or Balance trajectory",
                "the upstream environment's reset draws every qpos uniformly from -pi to pi from its rng "
                "parameter (acrobot.py:80-85); the served reset is mj_resetData + mj_forward from the model "
                "defaults and takes no rng, so it does not reproduce that draw and no seed selects a trajectory "
                "(the cap.world.reset.v1 seed input is accepted for the class contract only)",
                "the upstream environment's observation (orientation vector and qvel, acrobot.py:112-116 and "
                ":132-148), tolerance reward (acrobot.py:118-130) and NaN episode terminator (acrobot.py:108-110) "
                "are not served; the world state is the bridge's time/qpos/qvel/ctrl/tick integration state",
                "snapshot and restore are the SDK bridge's integration-state codec (mj_getState/mj_setState), not "
                "an upstream feature: Balance's state entry points are reset (acrobot.py:80) and step "
                "(acrobot.py:104); the codec does not certify callbacks, plugins or RNG completeness",
                "the acrobot environment and the served bridge make no determinism claim, the served reset takes "
                "no rng, and neither the acrobot environment nor the bridge has wall-clock pacing or a realtime "
                "factor: realtime_factor 0 and clock lockstep are the served deployment (mjx_env.step is a "
                "jax.lax.scan, mjx_env.py:190-201), not upstream constants",
                "the clone states only the minimum versions mujoco-mjx>=3.6.0 and mujoco>=3.6.0 "
                "(pyproject.toml:33-34); the engine version served in the 2026-11-28 container run is the resolved "
                "mujoco==4.0.1 in sim.lock.json, outside the clone",
                "the MJCF is a simulation asset: its joint damping and geom mass are the values in the model file "
                "(acrobot.xml:13-16), its only actuator is the motor at :41, and contact, friction and inertia are "
                "MuJoCo's defaults or computed values for that file; no physical acrobot was compared, so F3 is "
                "not claimed",
            ],
        },
    }
