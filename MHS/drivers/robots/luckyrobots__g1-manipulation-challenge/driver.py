"""OpenMHS driver for gh.luckyrobots/g1-manipulation-challenge: the G1 pick-and-place MuJoCo scene.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's first model (``scene.xml``) and the
MuJoCo bridge derives the contract from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl}}``
with one control value per actuator; the 29 body position actuators are in default class ``g1``, whose
``<position inheritrange="1"/>`` (``g1.xml:9-10``) makes each control range the matching joint range.  The 14 finger
position actuators carry no class, no ``ctrlrange`` and no ``inheritrange`` (``g1.xml:435-449``), so MuJoCo leaves
their control unclamped and the bridge publishes ``action.ctrl[29]`` to ``action.ctrl[42]`` as ``operator_required``
(see the paragraph below).
``cap.world.reset.v1`` runs
``mj_resetData``/``mj_forward`` and returns the model defaults; the world state is
``{time_ms, qpos, qvel, ctrl, tick, timestep_ms, seed}``.

The card's models are ``scene.xml`` (the scene, ``models[0]``) and ``g1.xml`` (the robot it includes); the package
serves the scene, which adds the brown source table, the target table, the red cylinder with its free joint and the
fixed cameras (``scene.xml:1-8,49-96``).  The model is read from the read-only clone in place; the package copies
neither the model nor its mesh assets and never imports or runs upstream code.  The 5 ms step is the MJCF's own
option (``g1.xml:4``) and is also set explicitly by the upstream runner (``run.py:527``).

MuJoCo is not installed and cannot be installed where the acceptance gate runs (no network, no pip), so
``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py); it parses the same MJCF for the joint
layout, the actuator list and their control ranges, but its integration is a placeholder first-order motion, not
MuJoCo's physics.  The class-level ``fidelity`` is therefore the fake stand-in's F0 contract; the real simulator's
complete contract is ``fidelity_by_backend["sim"]`` (F1).  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same file; its run is recorded in sim.lock.json.

The bridge publishes one limit per control channel: the inherited joint range for each of the 29 body actuators
(``upstream_code``) and ``operator_required`` for the 14 finger actuators, so the endpoint refuses a step that sets a
finger control (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it.
``site-limits.example.json`` is the operator example the gate serves: the finger joint ranges
(``g1.xml:254-289,347-382``), operator data, not bounds the model states.  (Model review 2026-11-05: the author's
stand-in gave the finger actuators those joint ranges as an envelope published as the model's ctrlrange, and a bridge
subclass left them unbounded on a real model; both are gone with the SDK's treatment of actuators without a control
range.)  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "scene.xml"
ROBOT = "g1.xml"
README = "README.md"
RUN = "run.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/luckyrobots/g1-manipulation-challenge/" + SCENE


class LuckyRobotsG1(MujocoDriver):
    device_id = "luckyrobots-g1"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Lucky Robots G1 pick-and-place scene (MuJoCo model)"
    vendor, model = "Lucky Robots", "G1 pick-and-place (g1_table_red_block)"
    tags = ["g1", "humanoid", "luckyrobots", "manipulation", "mujoco", "pick-and-place", "simulation", "world"]
    facts = [
        Fact("The scene is a MuJoCo scene named g1_table_red_block with the G1 robot, a ground plane, a brown "
             "table, a target table, a red cylindrical block on a free joint, and head, wrist and fixed cameras",
             source="upstream_code", ref=f"{SCENE}:1-5"),
        Fact("The scene includes g1.xml", source="upstream_code", ref=f"{SCENE}:8"),
        Fact("The robot model is g1_29dof_rev_1_0, which compiles angles in radians, resolves meshes from assets "
             "and uses autolimits", source="upstream_code", ref=f"{ROBOT}:1-2"),
        Fact("The model integrates with the implicitfast scheme at a 0.005 s timestep, with a pyramidal cone and "
             "gravity 0 0 -9.81", source="upstream_code", ref=f"{ROBOT}:4-6"),
        Fact("The upstream runner also sets model.opt.timestep to 0.005, which it says must match training",
             source="upstream_code", ref=f"{RUN}:527"),
        Fact("The robot base body pelvis is at -0.6 0 0.79 and carries the freejoint floating_base_joint",
             source="upstream_code", ref=f"{ROBOT}:81-85"),
        Fact("The G1 has 29 actuated body degrees of freedom: 12 leg, 3 waist and 14 arm joints",
             source="vendor_doc", ref=f"{README}:66-69"),
        Fact("The position actuator default class g1 sets inheritrange 1, so an actuator of that class takes its "
             "control range from the matching joint range", source="upstream_code", ref=f"{ROBOT}:9-10"),
        Fact("The joint ranges are explicit, for example the left hip pitch joint is -2.5307 to 2.8798 rad",
             source="upstream_code", ref=f"{ROBOT}:93"),
        Fact("The actuator section has 29 position actuators of class g1 for the body joints and then 14 position "
             "actuators for the finger joints", source="upstream_code", ref=f"{ROBOT}:400-449"),
        Fact("The 14 finger actuators have a joint but no class, ctrlrange or inheritrange", source="upstream_code",
             ref=f"{ROBOT}:435-449"),
        Fact("The right finger joints have explicit ranges: thumb 0 is -1.0472 to 1.0472, thumb 1 -1.0472 to "
             "0.724312, index 0 0 to 1.5708 and index 1 0 to 1.74533", source="upstream_code",
             ref=f"{ROBOT}:347-382"),
        Fact("The red block is a free body at 0.0 0.026 0.85 with the freejoint red_block_joint and a cylinder of "
             "radius 0.02 and half-height 0.035", source="upstream_code", ref=f"{SCENE}:80-84"),
        Fact("The source table top is a 0.8 by 0.5 m box at z 0.713 and the target table top is a 0.7 by 0.5 m "
             "box at z 0.613", source="upstream_code", ref=f"{SCENE}:49-65"),
        Fact("The head camera head_cam is on the torso", source="upstream_code", ref=f"{ROBOT}:207"),
        Fact("The wrist camera wrist_cam is on the right palm", source="upstream_code", ref=f"{ROBOT}:344"),
        Fact("The upstream runner loads scene.xml, sets the 0.005 s timestep and initializes qpos x -0.6, z 0.76 "
             "and the default joint positions before stepping with mj_step", source="upstream_code",
             ref=f"{RUN}:524-538"),
        Fact("The upstream runner writes the 29 body actuator targets and the right finger targets into data.ctrl, "
             "closing the grip to 0.8, -0.9, -1.5, 1.4, 1.5, 1.4 and 1.5 and opening it to 0.0",
             source="upstream_code", ref=f"{RUN}:442-462"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is fake.py's stand-in for the ``mujoco`` library, not MuJoCo: it parses the same scene
    #: and its g1.xml include for the joint layout, the actuator list and control ranges, but integrates a
    #: placeholder first-order motion.  It therefore has no rigid-body dynamics and cannot claim the model's F1.
    #: The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this
    #: engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        #: The stand-in draws no random numbers: its mj_resetData restores the MJCF model defaults and its mj_step
        #: applies the same first-order update for the same ctrl sequence.  The bridge's reset accepts a seed for
        #: the class contract but does not use it (fake.py:268-292).  That repeatability is the placeholder, not
        #: MuJoCo's mj_step.
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores the model defaults and mj_step "
                     "applies the same first-order update for the same ctrl sequence, so a run repeats exactly. "
                     "The bridge's reset accepts a seed for the class contract but does not use it. That "
                     "repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        #: fake.py reads the model's <option timestep="0.005"> (g1.xml:4) and advances data.time by it.
        "timestep_ms": 5.0,
        #: The stand-in does not sleep; the model states a fixed step, not a wall-clock pacing.
        "realtime_factor": 0,
        #: Only commands advance the stand-in's data.time: the bridge's step calls mj_step, reset sets it to 0.
        "clock": "lockstep",
        #: The served reset calls mj_resetData + mj_forward and restores the full model defaults (fake.py:268-274).
        "reset": "full",
        #: The MuJoCo bridge serves snapshots; the stand-in has no mj_getState/mj_setState/mj_stateSize, so this is
        #: the bridge's basic checkpoint profile (time, qpos, qvel, act and ctrl), not the full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "scene and its g1.xml include for the two free joints, the 43 hinge joints, the 43 position actuators, "
            "the 29 inherited control ranges (the 14 finger actuators have none) and the 0.005 s option step "
            "(g1.xml:4, :81-85, :400-449; scene.xml:80-81), then moves each actuated joint a placeholder fraction "
            "of the remaining distance to its control target; it computes no inertia, torque, contact, friction, "
            "gravity, equality, damping, armature or actuator-force dynamics and produces no MuJoCo trajectory",
            "the stand-in loads no mesh or texture and resolves no collision or contact, so the red cylinder's "
            "free joint is carried in qpos/qvel but the cylinder never falls, rolls or is grasped; the two tables, "
            "the ground and the robot links do not collide (scene.xml:38-39, :49-92)",
            "the stand-in applies no joint limit, no actuator force range, no sensor or camera model and no "
            "implicitfast integration (g1.xml:4-6); it carries 57 qpos and 55 qvel values (two free joints and 43 "
            "hinge joints) and 43 control values",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge's snapshot is the basic "
            "checkpoint profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the published timestep_ms 5.0 is read from the model's option (g1.xml:4) and advances the stand-in's "
            "data.time, but the fake's state advance is a placeholder and does not establish MuJoCo timing or "
            "determinism; no wall-clock pacing is modelled",
            "the bridge reset restores the MJCF model defaults (pelvis at -0.6 0 0.79, g1.xml:81), while run.py "
            "resets to a custom pose (x -0.6, z 0.76 and the default joint positions from model_config.json, "
            "run.py:637-645); the driver uses mj_resetData, not the runner's pose",
            "the 14 finger actuators have no ctrlrange in the MJCF (g1.xml:435-449), so the bridge publishes "
            "action.ctrl[29] to [42] operator_required: a step that sets them is refused until the site's "
            "site-limits.json bounds them; the example overlay's finger joint ranges (g1.xml:254-289,347-382) are "
            "operator data, not bounds the model states",
            "NOT COVERED: the RGB camera images of head_cam, wrist_cam, overhead, side_view and tracking, and the "
            "ONNX walker, croucher, rotator and right-reacher policies, the keyboard controller, the grip toggle and "
            "the model_config.json action scales; cap.world.step.v1 and cap.world.reset.v1 carry the world state "
            "and the actuator targets only",
            "MuJoCo itself was not importable where the fake gate ran, so no trajectory of this package was "
            "compared with the real engine; the sim backend (real mujoco) is recorded separately in sim.lock.json",
            "no physical G1 is modelled and nothing was validated against hardware",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``backends`` does not name ``sim``, so ``MujocoDriver.open_native`` leaves ``native`` None and
    #: the bridge imports the real ``mujoco`` library and steps the same scene with ``mujoco.mj_step`` (run.py:42
    #: and :667; the served model is scene.xml, whose root is at scene.xml:1 and which includes g1.xml at :8).
    #: Every value below cites the upstream line that states it; where the clone states nothing, the gaps say so
    #: rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            #: ``mujoco`` is the library run.py imports (run.py:42) and steps with ``mujoco.mj_step`` (run.py:667);
            #: the served model is the MJCF scene g1_table_red_block (scene.xml:1) with its g1.xml include (:8).
            "engine": "mujoco:g1_table_red_block",
            #: F1: mj_step integrates the model's rigid bodies and contacts (g1.xml:1-6; scene.xml:1, :8, :38-39,
            #: :49-92) with the model's position actuators (g1.xml:400-449).  Not F2: the served observation is
            #: time/qpos/qvel and the world state adds ctrl, tick, timestep_ms, seed and the native checkpoint; it
            #: exposes no sensor reading or noise value.  The MJCF's four IMU sensors with cutoff/noise
            #: (g1.xml:459-464) are compiled but not returned.
            "fidelity_level": "F1",
            #: The MuJoCo bridge advertises determinism "none" (MHS/sdk/src/mhs/bridge/mujoco.py:444-460): a state
            #: API does not establish RNG or callback completeness, so no exact or seeded claim is made.  The
            #: pinned source states no determinism claim and no seed control either: run.py:1-697 and the MJCF
            #: files contain no seed handling or RNG call that selects the physics (the four IMU sensors declare
            #: noise, g1.xml:459-464, but sensor readings are not exposed).  The served reset calls mj_resetData
            #: and ignores cap.world.reset.v1's seed.
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the MuJoCo bridge advertises determinism none because a state API does not establish "
                         "RNG or callback completeness; the pinned source states no determinism claim or seed "
                         "control either: run.py:1-697 and the MJCF files contain no seed handling or RNG call "
                         "that selects the physics (the four IMU sensors declare noise, g1.xml:459-464, but "
                         "sensor readings are not exposed), and the served reset restores the model defaults "
                         "with mj_resetData and ignores cap.world.reset.v1's seed; no seed selects or replays "
                         "a trajectory",
            },
            #: The model's <option timestep="0.005"> (g1.xml:4) is the 5 ms physics step; run.py sets the same value
            #: (run.py:527) and the bridge reads model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181,
            #: :564-570).
            "timestep_ms": 5.0,
            #: The upstream loop is wall-clock-paced (run.py:659-669), but that loop is not the served backend: the
            #: MuJoCo bridge calls mj_step synchronously and never sleeps (MHS/sdk/src/mhs/bridge/mujoco.py:546-570).
            #: 0 is the deployed lockstep factor (FID-013).
            "realtime_factor": 0,
            #: Simulated time advances only inside the served mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:564-570); the
            #: upstream loop advances sim_time after the same mj_step (run.py:663-669).
            "clock": "lockstep",
            #: The bridge reset is mj_resetData + mj_forward and restores the full model defaults (qpos, qvel, ctrl,
            #: time; MHS/sdk/src/mhs/bridge/mujoco.py:522-529).  The upstream run.py reset writes a custom pose and
            #: clears its controller state (run.py:637-655), so the upstream task reset is not the served full reset.
            "reset": "full",
            #: The real mujoco module provides mj_getState/mj_setState/mj_stateSize, so the bridge restores
            #: mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:635-670, :785-812).  The pinned source states
            #: nothing about snapshot/restore, so upstream does not validate the checkpoint profile.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: mj_step integrates the scene's rigid bodies and contacts "
                "(g1.xml:1-6; scene.xml:1, :8, :38-39, :49-92) with the model's position actuators "
                "(g1.xml:400-449). F2 is not claimed: the served observation is time, qpos and qvel and the world "
                "state adds ctrl, tick, timestep_ms, seed and the native checkpoint, so no sensor reading, actuator "
                "force or noise value is exposed; the MJCF's four IMU sensors with cutoff/noise (g1.xml:459-464) "
                "are compiled but not returned",
                "the served deployment loads scene.xml directly and does not run run.py's set_armature "
                "(run.py:485-505, called at :528), which overwrites model.dof_armature for the 29 body joints; the "
                "MJCF's own armature values (g1.xml:93-382) are what the served model uses",
                "timestep_ms 5.0 is the model's <option timestep=\"0.005\"> (g1.xml:4), also set by run.py:527. "
                "run.py decimates the policy by 4 (decimation = 4, run.py:623) and updates the target every fourth "
                "physics step (run.py:664-669), a 20 ms control period; cap.world.step.v1 applies the action at "
                "every 5 ms tick and does not run that decimation",
                "no wall-clock pacing in the served backend: realtime_factor 0 and clock lockstep; the bridge's "
                "step loop calls mj_step without a sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), while the "
                "upstream runner paces its loop to wall time (run.py:659-669, max_catchup 0.05), but that loop is "
                "not served",
                "the pinned source states no determinism claim or seed control: run.py:1-697 and the MJCF files "
                "contain no seed handling or RNG call that selects the physics (the four IMU sensors declare noise, "
                "g1.xml:459-464, but sensor readings are not exposed); the served reset calls mj_resetData and "
                "ignores cap.world.reset.v1's seed, so no seeded or exact replay is claimed",
                "reset is full for the served bridge (mj_resetData + mj_forward; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:522-529). The upstream run.py reset writes a custom pose "
                "(x -0.6, z 0.76 and model_config.json joint positions) and clears the controller state "
                "(run.py:637-655), so the upstream task reset is not served",
                "snapshot_restore is the bridge's native MuJoCo checkpoint (mj_getState/mj_setState/"
                "mj_stateSize, mjSTATE_INTEGRATION; MHS/sdk/src/mhs/bridge/mujoco.py:635-670, :785-812); the "
                "pinned source documents no snapshot or restore procedure, so upstream does not validate the "
                "checkpoint profile",
                "the 14 finger actuators have no ctrlrange (g1.xml:435-449), so the bridge publishes "
                "action.ctrl[29] to [42] operator_required; the example overlay's finger joint ranges "
                "(g1.xml:254-289,347-382) are operator data, not bounds the model states",
                "the upstream runner's ONNX walker, croucher, rotator and right-reacher policies, the keyboard and "
                "viewer controller, the grip toggle and the model_config.json action scales, and the RGB cameras "
                "head_cam, wrist_cam, overhead, side_view and tracking (g1.xml:83, :207, :344; scene.xml:95-96) are "
                "NOT COVERED; cap.world.step.v1 and cap.world.reset.v1 carry the integration state and actuator "
                "targets only",
                "no physical G1 is modelled and no trajectory was compared with hardware: F3 is not claimed",
            ],
        },
    }
