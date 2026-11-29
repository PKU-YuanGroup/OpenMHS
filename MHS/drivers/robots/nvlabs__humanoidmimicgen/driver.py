"""OpenMHS driver for gh.nvlabs/humanoidmimicgen: the Unitree G1 loco-manipulation MJCF as a simulated MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model, ``models[0]``
(``humanoidmimicgen/locomanipulation/models/assets/robots/unitree_g1/g1_29dof_rev_1_0.xml``), and the bridge loads
it with the MuJoCo engine, derives ``cap.world.step.v1``'s ``action.ctrl`` from the model's ``actuator_ctrlrange``
(29 motor actuators), writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves ``cap.world.reset.v1`` with
``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical G1 is driven.  The card's five entry
symbols are RoboSuite environments of the upstream package; this family serves the MJCF robot model the card lists
as ``models[0]``, not the environments' task, object or randomization logic.  The model file and its meshes are
read in place from the read-only clone at the pinned commit and are never copied, imported or installed.

MuJoCo is not installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py), which reads the same MJCF for the model shape and integrates a placeholder motion
instead of the engine's physics.  The class-level ``fidelity`` below is that stand-in's own F0 contract;
``fidelity_by_backend["sim"]`` is the real MuJoCo simulator's F1 contract for the same model, and each value cites
the upstream line that states it or says in its gaps that the clone states none.  Every Fact cites a line of the
clone at commit d82844dcec242c82d6b82628ccc45933c3ad5cbd.  This package is model-authored and unreviewed: it is
checked on the fake backend only, and nothing here ran the MuJoCo engine or a physical robot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "humanoidmimicgen/locomanipulation/models/assets/robots/unitree_g1/g1_29dof_rev_1_0.xml"
LEFT_HAND = "humanoidmimicgen/locomanipulation/models/assets/robots/unitree_g1/g1_threefinger_left_hand.xml"
RIGHT_HAND = "humanoidmimicgen/locomanipulation/models/assets/robots/unitree_g1/g1_threefinger_right_hand.xml"
ARENA = "humanoidmimicgen/locomanipulation/models/assets/arenas/ground_arena.xml"
G1_ROBOT = "humanoidmimicgen/locomanipulation/models/robots/manipulators/g1_robot.py"
HANDS = "humanoidmimicgen/locomanipulation/models/grippers/g1_threefinger_hands.py"
ENVS = "humanoidmimicgen/locomanipulation/envs"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/nvlabs/humanoidmimicgen/" + MODEL


class G1Locomanip(MujocoDriver):
    device_id = "g1-locomanip"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree G1 29-DOF loco-manipulation model (MuJoCo)"
    vendor, model = "NVIDIA / Unitree Robotics", "G1 29-DOF MJCF"
    tags = ["mujoco", "unitree", "g1", "humanoid", "loco-manipulation", "simulation", "robot"]
    facts = [
        Fact("The release packages nine G1 simulation environments and MuJoCo assets", source="vendor_doc",
             ref="README.md:21-22"),
        Fact("The project requires Linux and Python 3.10; an NVIDIA GPU and CUDA are needed only for WBC execution "
             "or EGL rendering, and recorded playback can run CPU-only", source="vendor_doc",
             ref="README.md:40-42"),
        Fact("MuJoCo is pinned to 3.2.6 and RoboSuite to 1.5.1", source="vendor_doc", ref="README.md:46"),
        Fact("The package requires Python 3.10 or newer and declares mujoco==3.2.6, numpy==1.26.4, "
             "robosuite==1.5.1 and robosuite-models==1.0.0 as dependencies", source="upstream_code",
             ref="pyproject.toml:10-25"),
        Fact("The card's primary model is the MJCF robot named g1_29dof_with_hand_rev_1_0 with angle unit radian",
             source="upstream_code", ref=f"{MODEL}:1-2"),
        Fact("The robot is attached to the world by a free joint named base on the root body", source="upstream_code",
             ref=f"{MODEL}:59-61"),
        Fact("The actuator block declares 29 motor actuators", source="upstream_code", ref=f"{MODEL}:390-419"),
        Fact("The twelve leg motors have control ranges -88 to 88 for hip pitch and hip yaw, -139 to 139 for hip roll "
             "and knee, and -50 to 50 for ankle pitch and ankle roll", source="upstream_code",
             ref=f"{MODEL}:391-402"),
        Fact("The three waist motors have control ranges -88 to 88 (yaw), -50 to 50 (roll) and -50 to 50 (pitch)",
             source="upstream_code", ref=f"{MODEL}:403-405"),
        Fact("The fourteen arm motors have control ranges -25 to 25 for shoulder pitch, shoulder roll, shoulder yaw "
             "and elbow, -30 to 30 for wrist roll, and -10 to 10 for wrist pitch and wrist yaw",
             source="upstream_code", ref=f"{MODEL}:406-419"),
        Fact("The model declares four IMU sensors: a gyroscope and an accelerometer on the torso site and another "
             "pair on the pelvis site", source="upstream_code", ref=f"{MODEL}:422-427"),
        Fact("The asset section references 33 mesh STL files under meshes/", source="upstream_code",
             ref=f"{MODEL}:23-57"),
        Fact("The G1 robot class is a RoboSuite LeggedManipulatorModel", source="upstream_code",
             ref=f"{G1_ROBOT}:14-15"),
        Fact("The G1 constructor loads robots/unitree_g1/g1_29dof_rev_1_0.xml", source="upstream_code",
             ref=f"{G1_ROBOT}:25-32"),
        Fact("The left three-finger hand is a separate MJCF model named g1_threefinger_left_hand",
             source="upstream_code", ref=f"{LEFT_HAND}:1"),
        Fact("The left hand MJCF declares seven position actuators", source="upstream_code",
             ref=f"{LEFT_HAND}:122-140"),
        Fact("The right three-finger hand is a separate MJCF model named g1_threefinger_right_hand",
             source="upstream_code", ref=f"{RIGHT_HAND}:1"),
        Fact("The right hand MJCF declares seven position actuators", source="upstream_code",
             ref=f"{RIGHT_HAND}:122-142"),
        Fact("The left hand gripper loads g1_threefinger_left_hand.xml", source="upstream_code",
             ref=f"{HANDS}:26-33"),
        Fact("The right hand gripper loads g1_threefinger_right_hand.xml", source="upstream_code",
             ref=f"{HANDS}:106-113"),
        Fact("LocoManipulationEnv is a RoboSuite ManipulationEnv", source="upstream_code",
             ref=f"{ENVS}/base.py:122-123"),
        Fact("GroundOnly is a pass-through subclass of LocoManipulationEnv", source="upstream_code",
             ref=f"{ENVS}/base.py:420-421"),
        Fact("LMSimpleEnv selects GroundArena as its arena", source="upstream_code",
             ref=f"{ENVS}/locomanip.py:92-93"),
        Fact("GroundArena loads arenas/ground_arena.xml", source="upstream_code",
             ref="humanoidmimicgen/locomanipulation/models/scenes/ground_arena.py:33-36"),
        Fact("The ground arena MJCF holds the floor plane and four fixed cameras (frontview, birdview, agentview, "
             "sideview)", source="upstream_code", ref=f"{ARENA}:14-27"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it parses the
    #: card's MJCF and moves each actuated hinge a placeholder fraction toward its control value.  The real
    #: simulator's contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        # Not MuJoCo.  The real simulator's step is mujoco.mj_step on the loaded MJCF; fake.py replaces the engine.
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number: mj_resetData restores the parsed model defaults and mj_step applies
            # the same fixed first-order update for the same ctrl sequence.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in has no RNG and no seed: its mj_resetData restores the parsed model defaults and "
                     "its mj_step applies the same fixed first-order update for the same ctrl sequence, so a reset "
                     "repeats the placeholder. That repeatability is fake.py's, not MuJoCo's mj_step.",
        },
        # 2.0 ms is fake.py's placeholder fallback (_TIMESTEP_S): the model sets no <option timestep>, so no
        # upstream line states the step (see gaps).
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo, and never "
            "calls mujoco.mj_step; it parses the card's MJCF for one free joint and 29 hinge joints (36 qpos, "
            "35 dof), the 29 motor actuators and their ctrlranges, then moves each actuated hinge a placeholder "
            "fraction toward its control value; it computes no inertias, contacts, friction, actuator or sensor "
            "dynamics, so no trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture (the model's asset section names 33 STL files at "
            "g1_29dof_rev_1_0.xml:23-57) and resolves no contact, tendon or equality constraint; the model's free "
            "base and collision geoms are not simulated",
            "timestep_ms 2.0 is the stand-in's placeholder fallback; the model sets no <option timestep> "
            "(g1_29dof_rev_1_0.xml:1-2 states only the model name and radian angle unit), so no upstream line "
            "states the step",
            "the stand-in has no keyframe and no scene: reset restores the parsed model defaults (free joint at "
            "the identity quaternion, zero hinge qpos and qvel), not an upstream environment start state",
            "the four IMU sensors of the model (g1_29dof_rev_1_0.xml:422-427) are not read or published; the "
            "bridge exposes only time, qpos, qvel and ctrl",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "the card's five entry symbols are RoboSuite environments; they are not imported or run, and their "
            "task, object, randomization and success logic is not modelled",
            "no physical G1 is modelled and nothing was validated against hardware; the stand-in was not compared "
            "with the real MuJoCo engine",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``backends`` does not name ``sim``, so that backend leaves ``native`` None and the SDK MuJoCo
    #: bridge imports the pinned real ``mujoco`` library and steps the card's MJCF with ``mujoco.mj_step``.  Each
    #: value cites the line that states it: the pinned clone where it does, and the SDK bridge or the sim lock for
    #: behavior the clone leaves to the engine; where the clone states nothing, the gaps say so instead of
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the model is MJCF for MuJoCo (g1_29dof_rev_1_0.xml:1 is <mujoco ...>), the clone imports
            # mujoco (humanoidmimicgen/locomanipulation/envs/base.py:22) and pins mujoco==3.2.6
            # (pyproject.toml:22); the G1 robot loads g1_29dof_rev_1_0.xml
            # (humanoidmimicgen/locomanipulation/models/robots/manipulators/g1_robot.py:25-32) and the served
            # MuJoCo bridge loads that model and steps it with mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:154-181, :546-570).
            "engine": "mujoco",
            # F1: a rigid-body MJCF with a free base (g1_29dof_rev_1_0.xml:59-61), body inertials (:63-64),
            # collision geoms (:71, :80) and 29 direct motor actuators (:390-419) stepped by MuJoCo.  The bridge
            # publishes no actuator, sensor or noise dynamics beyond the MJCF's direct motors and reads none of
            # the four IMU sensors (:422-427), so F2 is not claimed; no physical G1 was compared, so F3 is not
            # claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The clone's seeding code belongs to the RoboSuite environment reset this backend never calls:
                # LocoManipEnv.reset(seed) assigns self.env.rng = np.random.default_rng(seed) when a seed is
                # supplied (wbc/envs/locomanipulation/utils/locomanip_env.py:83-87), and
                # LocoManipulationEnv._reset_internal draws the robot initialization noise from self.rng
                # (humanoidmimicgen/locomanipulation/envs/base.py:154-175).  The served bridge reset is
                # mj_resetData + mj_forward and uses no seed (MHS/sdk/src/mhs/bridge/mujoco.py:522-529).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism or seed claim for the served raw MJCF; its only "
                         "seeding code is LocoManipEnv.reset(seed), which assigns "
                         "self.env.rng = np.random.default_rng(seed) when a seed is supplied "
                         "(wbc/envs/locomanipulation/utils/locomanip_env.py:83-87), and "
                         "LocoManipulationEnv._reset_internal, which draws the robot initialization noise from "
                         "self.rng (humanoidmimicgen/locomanipulation/envs/base.py:154-175); the MuJoCo bridge "
                         "reset restores the model defaults with mj_resetData + mj_forward and never calls that "
                         "reset (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), so no seed selects or replays a "
                         "trajectory. cap.world.reset.v1's seed is accepted for the class contract and does not "
                         "control the served reset",
            },
            # The whole model file (g1_29dof_rev_1_0.xml:1-431) has no <option timestep>, so the bridge reads
            # MuJoCo's library default 0.002 s from model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) with the pinned mujoco 3.2.6 (sim.lock.json:44).  2.0 is
            # that engine default, not a value the clone states (see gaps).  The WBC wrapper's
            # HMG_SIMULATION_TIMESTEP default 0.005 s (wbc/envs/locomanipulation/utils/locomanip_env.py:35) and
            # control_freq 20 (:50) are not applied by this raw-MJCF path.
            "timestep_ms": 2.0,
            # The served bridge calls mj_step as fast as the caller steps and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570).  The clone states no wall-clock pacing for the
            # locomanipulation environments; the WBC demo loop's time.sleep
            # (scripts/demo_random_action.py:286) is a different loop and is not served.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the MuJoCo family declares lockstep
            # (MHS/spec/05-fidelity.md:77) and the clone declares no independent clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults, not a keyframe (the model file has none).  The upstream environment's
            # _reset_internal (humanoidmimicgen/locomanipulation/envs/base.py:154-186) additionally samples
            # robot initialization noise and is not served.
            "reset": "full",
            # The SDK MuJoCo bridge captures and restores mjSTATE_INTEGRATION with mj_getState/mj_setState
            # (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812); the pinned mujoco 3.2.6
            # (sim.lock.json:44; pyproject.toml:22) provides them.  The upstream environment exposes get_state
            # (humanoidmimicgen/locomanipulation/envs/base.py:416-417) but no set_state, so this is the driver's
            # served mechanism, not an upstream feature.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts stepped by mujoco.mj_step on the bare robot MJCF: the model "
                "declares collision geoms (g1_29dof_rev_1_0.xml:71 and :80) but no floor or arena (the whole "
                "worldbody at :59-388 has no plane or floor geom), while the upstream environment composes a "
                "separate GroundArena (humanoidmimicgen/locomanipulation/envs/locomanip.py:92-93; "
                "humanoidmimicgen/locomanipulation/envs/base.py:188-199), so the ground contact and task scene are "
                "not served; contact and actuator parameters are the MJCF's and were not compared with a physical "
                "G1, so F3 is not claimed",
                "the served model is models[0] only: the three-finger hands are separate MJCF fragments "
                "(humanoidmimicgen/locomanipulation/models/grippers/g1_threefinger_hands.py:26-33 and :106-113) "
                "attached as the G1's default grippers (humanoidmimicgen/locomanipulation/models/robots/"
                "manipulators/g1_robot.py:145-147); the served file has 29 body actuators and no hand joints, so "
                "the seven position actuators of each hand (g1_threefinger_left_hand.xml:122-140, "
                "g1_threefinger_right_hand.xml:122-142) are not part of this world",
                "the pinned source does not state the timestep: the whole model file (g1_29dof_rev_1_0.xml:1-431, "
                "searched) has no <option timestep>, so timestep_ms 2.0 is the pinned mujoco 3.2.6 library default "
                "that the bridge reads from model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181; "
                "sim.lock.json:44; pyproject.toml:22), not a line of the clone; the clone's WBC wrapper states a "
                "different HMG_SIMULATION_TIMESTEP default of 0.005 s "
                "(wbc/envs/locomanipulation/utils/locomanip_env.py:35) and control_freq 20 (:50), which this "
                "raw-MJCF backend does not apply, and the clone states no frame skip or control period for the "
                "bare model",
                "the clone states no determinism or seed claim for the served raw MJCF: the upstream seeding code "
                "is LocoManipEnv.reset(seed) assigning self.env.rng = np.random.default_rng(seed) when a seed is "
                "supplied (wbc/envs/locomanipulation/utils/locomanip_env.py:83-87) and "
                "LocoManipulationEnv._reset_internal drawing robot initialization noise from self.rng "
                "(humanoidmimicgen/locomanipulation/envs/base.py:154-175), but the bridge reset is "
                "mj_resetData + mj_forward and never calls that reset "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529); no seed selects or replays a trajectory",
                "the upstream environment reset randomization (humanoidmimicgen/locomanipulation/envs/base.py:77-79 "
                "draws env.rng, called at humanoidmimicgen/locomanipulation/envs/locomanip_pnp.py:430 and "
                "humanoidmimicgen/locomanipulation/envs/locomanip_basic.py:174), scene and object placement "
                "(humanoidmimicgen/locomanipulation/utils/scene/scene.py:110 and :166 use env.rng), observation, "
                "reward, success and task logic are not served; the card's five entry symbols are RoboSuite "
                "environments that the package does not import or run",
                "no rendering, cameras or sensor publication: the four IMU sensors of the model "
                "(g1_29dof_rev_1_0.xml:422-427) are not read, the ground arena's four cameras "
                "(humanoidmimicgen/locomanipulation/models/assets/arenas/ground_arena.xml:14-27) are not part of "
                "the loaded model, and the bridge exposes only the integration state (time, qpos, qvel, ctrl, "
                "tick, timestep_ms, seed and native_checkpoint) with no sensor or camera values "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:475-498)",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; the clone states no pacing for the "
                "served environments, and the WBC demo loop's time.sleep (scripts/demo_random_action.py:286) is "
                "not served; the bridge calls mj_step without sleeping "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-570)",
                "snapshot_restore true is the SDK MuJoCo bridge's mj_getState/mj_setState integration-state "
                "codec for mujoco 3.2.6 (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812; sim.lock.json:44; "
                "pyproject.toml:22), not an upstream feature: the clone's environment class exposes get_state "
                "(humanoidmimicgen/locomanipulation/envs/base.py:416-417) but defines no set_state (the only "
                "set_state calls in the clone are sim.set_state_from_flattened at "
                "humanoidmimicgen/wbc/envs/locomanipulation/sync_env.py:150 and :160)",
                "no physical G1 is modelled or driven and no physical device was compared, so F3 is not claimed",
            ],
        },
    }
