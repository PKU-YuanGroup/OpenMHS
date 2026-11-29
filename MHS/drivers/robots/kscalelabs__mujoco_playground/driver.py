"""OpenMHS driver for gh.kscalelabs/mujoco_playground: the K-Bot feet-only flat terrain scene as a simulated world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary scene, ``models[0]``
``playground/kbot/xmls/scene_mjx_feetonly_flat_terrain.xml``, which includes the robot model
``playground/kbot/xmls/kbot.xml``.  The bridge loads the scene with the MuJoCo engine, derives
``cap.world.step.v1``'s ``action.ctrl`` from the model's ``actuator_ctrlrange`` (20 position actuators whose
``inheritrange`` of 1 makes each control range the matching joint range), writes ``data.ctrl``, runs ``mj_step``
for ``ticks``, and serves ``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical K-Bot is driven.  The scene and its
include are read from the read-only clone at the pinned commit and are not copied into this package.  MuJoCo is not
installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py), which reads the model shape from the same scene but integrates a placeholder motion instead of the
engine's physics.

The two backends publish two contracts, because they are different implementations.  The class-level ``fidelity``
below is the FAKE backend's contract: F0, an analytic stand-in that never calls MuJoCo.
``fidelity_by_backend["sim"]`` is the REAL simulator's contract: MuJoCo rigid-body dynamics (F1) on the same
MJCF.  ``reference.json``
is generated on the fake backend, so it publishes the class-level fake contract.  A backend name that ``backends``
does not list (``sim``) leaves ``native`` None, so the SDK's MuJoCo bridge imports the real ``mujoco`` module and
loads the same file.  ``kbot.xml`` declares no ``<option timestep>``, so the engine's default 0.002 s applies and
the bridge reads it from the loaded model; the sim gaps say that the upstream does not state that number.

Every Fact cites a line of the clone at commit 9762ac537cf8d03197ce8bfeaf116f56687f3c19.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and nothing here ran the MuJoCo engine or a
physical robot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

SCENE = "playground/kbot/xmls/scene_mjx_feetonly_flat_terrain.xml"
ROBOT = "playground/kbot/xmls/kbot.xml"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/kscalelabs/mujoco_playground/" + SCENE


class KbotFlat(MujocoDriver):
    device_id = "kbot-flat"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "K-Bot feet-only flat terrain scene (MuJoCo)"
    vendor, model = "K-Scale Labs", "kbot feetonly flat terrain scene"
    tags = ["mujoco", "kbot", "humanoid", "feet-only", "flat-terrain", "simulation"]
    facts = [
        Fact("The README names the project the K-Scale Mujoco Playground Library", source="vendor_doc",
             ref="README.md:14"),
        Fact("The setup script names the distribution kscale-mujoco-playground and requires Python 3.12 or newer",
             source="upstream_code", ref="setup.py:27-36"),
        Fact("The K-Bot flat terrain scene is the MJCF model 'kbot feetonly flat terrain scene' and includes "
             "kbot.xml from the same directory", source="upstream_code", ref=f"{SCENE}:1-2"),
        Fact("The included robot model is named k-bot_sim", source="upstream_code", ref=f"{ROBOT}:1"),
        Fact("The model compiles joint and actuator angles in radians", source="upstream_code", ref=f"{ROBOT}:30"),
        Fact("The robot default class gives every position actuator inheritrange 1, so its control range is the "
             "matching joint range", source="upstream_code", ref=f"{ROBOT}:3-4"),
        Fact("The motor_00, motor_02, motor_03 and motor_04 default classes set joint armatures of 0.0005, 0.002, "
             "0.005 and 0.007, friction losses of 0.1, 0.1, 0.3 and 0.1, actuator force ranges of -14 to 14, -17 "
             "to 17, -60 to 60 and -120 to 120, and position gains of 20, 20, 50 and 100", source="upstream_code",
             ref=f"{ROBOT}:5-20"),
        Fact("The floating base body is placed at z 1.08006263 and carries the free joint named floating_base",
             source="upstream_code", ref=f"{ROBOT}:64-65"),
        Fact("The left arm hinge ranges are: shoulder pitch 0 to 3.141593 rad, shoulder roll -3.630285 to "
             "0.479966 rad, shoulder yaw -1.570796 to 1.570796 rad, elbow -2.530727 to 0 rad and wrist -3.141593 "
             "to 3.141593 rad", source="upstream_code", ref=f"{ROBOT}:68-84"),
        Fact("The right arm hinge ranges are: shoulder pitch -3.141593 to 0 rad, shoulder roll -0.479966 to "
             "3.630285 rad, shoulder yaw -1.570796 to 1.570796 rad, elbow 0 to 2.530727 rad and wrist -3.141593 "
             "to 3.141593 rad", source="upstream_code", ref=f"{ROBOT}:93-109"),
        Fact("The left leg hinge ranges are: hip pitch -1.570796 to 1.570796 rad, hip roll -3.185226 to 0.349066 "
             "rad, hip yaw -1.570796 to 1.570796 rad, knee 0 to 2.094395 rad and ankle -0.698132 to 0.698132 rad",
             source="upstream_code", ref=f"{ROBOT}:118-134"),
        Fact("The right leg hinge ranges are: hip pitch -1.570796 to 1.570796 rad, hip roll -0.349066 to 3.185226 "
             "rad, hip yaw -1.570796 to 1.570796 rad, knee -2.094395 to 0 rad and ankle -0.698132 to 0.698132 rad",
             source="upstream_code", ref=f"{ROBOT}:144-160"),
        Fact("The actuator section declares 20 position actuators, one for each hinge joint, in the motor_02, "
             "motor_03 and motor_04 default classes", source="upstream_code", ref=f"{ROBOT}:175-196"),
        Fact("The scene's floor is a plane with friction 0.6 and condim 3", source="upstream_code",
             ref=f"{SCENE}:22-25"),
        Fact("The scene's keyframe block is commented out, so the model has no home or standing keyframe",
             source="upstream_code", ref=f"{SCENE}:27-30"),
        Fact("The model declares an accelerometer, a gyro, a magnetometer and frame sensors at the imu site",
             source="upstream_code", ref=f"{ROBOT}:198-206"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its step moves each
    #: actuated joint toward its control target and integrates no rigid-body dynamics.  The real simulator's own
    #: contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, placeholder joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            # fake.py draws no random numbers: mj_resetData restores the parsed model defaults and mj_step updates
            # each actuated joint with fixed arithmetic.  This is the stand-in's repeatability, not MuJoCo's.
            "notes": "the stand-in repeats the same placeholder update for the same reset and ctrl sequence: "
                     "fake.py draws no random numbers, mj_resetData restores the parsed model defaults, and "
                     "mj_step moves each actuated joint toward its control target with fixed arithmetic. The "
                     "reset seed is not used; that repeatability is fake.py's, not MuJoCo's mj_step. The upstream "
                     "ZBot environment's JAX random reset (playground/zbot/joystick.py:164-195) is not served.",
        },
        # Placeholder: neither the served scene nor kbot.xml declares <option timestep>, so fake.py falls back to
        # the MuJoCo engine default 0.002 s; the upstream states no timestep for this MJCF (see the gaps).
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses "
            "the scene and its included kbot.xml for the fallback step, the 27 qpos and 26 dof coordinates and "
            "the 20 actuator ctrlranges, then moves each actuated joint toward its control target; it computes "
            "no inertias, contacts, friction, meshes or actuator dynamics, so no trajectory here is a MuJoCo "
            "result",
            "the served scene and kbot.xml declare no <option timestep>, so timestep_ms 2.0 is MuJoCo's engine "
            "default copied by the stand-in; the upstream states no timestep for this MJCF and the number is not "
            "a value of the model file",
            "the stand-in loads no mesh or texture: the meshes under playground/kbot/xmls/meshes and the scene's "
            f"floor plane ({SCENE}:22-25) are not resolved, so there are no contacts or friction",
            "the stand-in's reset restores the model defaults (the free body at its XML pose z 1.08006263 with "
            "an identity quaternion and zero hinge angles), not a keyframe; the scene's keyframe block is "
            f"commented out ({SCENE}:27-30)",
            "no wall-clock pacing: realtime_factor 0; ticks advance the stand-in's simulated time by its "
            "placeholder step only",
            "no rendering, cameras or sensor publication: the model's tracking camera and its accelerometer, "
            f"gyro, magnetometer and frame sensors ({ROBOT}:171 and :198-206) are not exposed, only the bridge's "
            "time, qpos, qvel and ctrl state is",
            "snapshot_restore is the stand-in's own mj_stateSize/mj_getState/mj_setState codec for time, qpos, "
            "qvel and ctrl, not MuJoCo's integration checkpoint",
            "the fake was not compared with the real MuJoCo simulator, and no physical K-Bot was modelled or "
            "compared; F3 is not claimed",
        ],
    }
    #: The REAL simulator's contract for the implicit ``sim`` backend: ``backends`` does not name ``sim``, so that
    #: backend leaves ``native`` None and the SDK's MuJoCo bridge imports the real ``mujoco`` library and loads the
    #: same scene with ``MjModel.from_xml_path``; the step is ``mujoco.mj_step`` and the reset is ``mj_resetData``.
    #: Each value cites the upstream line that states it; where the clone states nothing, the gaps say so instead
    #: of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The upstream runner imports mujoco and mujoco.mjx (playground/common/runner.py:17-23), and the
            # served scene is an MJCF whose root element is <mujoco> (playground/kbot/xmls/
            # scene_mjx_feetonly_flat_terrain.xml:1).  The SDK bridge steps the loaded model with mujoco.mj_step.
            "engine": "mujoco",
            # F1: rigid bodies, hinge joints and collision geoms (playground/kbot/xmls/kbot.xml:68-160 and
            # :136/:162), a floor plane with friction 0.6 and condim 3 (scene_mjx_feetonly_flat_terrain.xml:22-25)
            # and position actuators (:175-196).  No sensor or noise value is published, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The raw MJCF has no random draw.  The clone declares --seed (playground/zbot/runner.py:36) but
                # its evaluation loop derives the key from the episode index
                # (jax.random.PRNGKey(episode), playground/common/runner.py:223), and the ZBot reset draws from
                # that key (playground/zbot/joystick.py:164-195); the served reset applies neither.
                "kind": "none",
                "seed_control": "none",
                "notes": "the served scene is the raw MJCF and declares no random draw; the clone declares "
                         "--seed (playground/zbot/runner.py:36) but its evaluation loop derives the key from the "
                         "episode index (jax.random.PRNGKey(episode), playground/common/runner.py:223), and the "
                         "ZBot reset draws from that key (playground/zbot/joystick.py:164-195). The served reset "
                         "applies neither: cap.world.reset.v1 accepts a seed for the class contract, but the "
                         "reset calls mj_resetData on the model defaults and no seed selects a trajectory. The "
                         "SDK MuJoCo bridge publishes determinism none for its step and reset.",
            },
            # The served scene and kbot.xml declare no <option timestep>.  The upstream ZBot joystick config sets
            # sim_dt 0.002 s (playground/zbot/joystick.py:21-22) and ZBotEnv assigns it to model.opt.timestep
            # (playground/zbot/base.py:42), but that is a different robot's environment.  For the served MJCF,
            # 2.0 ms is MuJoCo's library default, not a value the upstream states.
            "timestep_ms": 2.0,
            # Neither the clone nor the served MJCF states a frame-skip or realtime constant for this scene; the
            # bridge does not pace.
            "realtime_factor": 0,
            "clock": "lockstep",
            # The served reset is mj_resetData + mj_forward from the model defaults; the scene's keyframe block is
            # commented out (scene_mjx_feetonly_flat_terrain.xml:27-30), so no keyframe is applied.
            "reset": "full",
            # The SDK MuJoCo bridge serves mj_stateSize/mj_getState/mj_setState; this is not an upstream feature.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts is MuJoCo's: the model has inertials and hinge joints "
                "(playground/kbot/xmls/kbot.xml:68-160), collision geoms (playground/kbot/xmls/kbot.xml:136 and "
                ":162) and a floor plane with friction 0.6 and condim 3 "
                "(playground/kbot/xmls/scene_mjx_feetonly_flat_terrain.xml:22-25). The actuator model is a "
                "position servo with kp and forcerange (playground/kbot/xmls/kbot.xml:5-20 and :175-196), and "
                "the bridge publishes no sensor or noise value, so F2 is not claimed",
                "the served scene and kbot.xml declare no <option timestep>; timestep_ms 2.0 is MuJoCo's engine "
                "default, not a value the upstream states for this MJCF. The upstream ZBot joystick config sets "
                "sim_dt 0.002 s (playground/zbot/joystick.py:21-22) and ZBotEnv assigns it to model.opt.timestep "
                "(playground/zbot/base.py:42), but that environment is a different robot and is not served",
                "the upstream runner imports mujoco and mujoco.mjx (playground/common/runner.py:17-23); this "
                "package's sim backend steps the raw MJCF with the C mujoco library's mj_step through the SDK "
                "bridge, not MJX, and the clone has no K-Bot Python environment, so no trajectory here is an "
                "upstream environment or MJX result",
                "no wall-clock pacing: realtime_factor 0; the bridge steps synchronously when cap.world.step.v1 "
                "asks for ticks. The upstream states no frame-skip or realtime factor for this scene; clock "
                "lockstep and realtime_factor 0 are the served deployment",
                "reset is the bridge's mj_resetData + mj_forward from the model defaults, not a keyframe: the "
                "scene's keyframe block is commented out "
                "(playground/kbot/xmls/scene_mjx_feetonly_flat_terrain.xml:27-30). The reset ignores the "
                "cap.world.reset.v1 seed",
                "snapshot_restore is the SDK MuJoCo bridge's mj_getState/mj_setState integration checkpoint, not "
                "an upstream feature; external callbacks, plugins and RNG completeness are not covered",
                "no rendering, cameras or sensor publication: the model's tracking camera "
                "(playground/kbot/xmls/kbot.xml:171) and accelerometer, gyro, magnetometer and frame sensors "
                "(playground/kbot/xmls/kbot.xml:198-206) are declared, but the bridge serves only time, qpos, "
                "qvel, ctrl and the integration counters",
                "no physical K-Bot was modelled, controlled or compared: the model is a simulation asset, no "
                "hardware run exists and no validation record is claimed, so F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator; its "
                "contract is the class-level fidelity",
            ],
        },
    }
