"""OpenMHS driver for gh.vikashplus/adroit: the Adroit hand MJCF as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model
(``models[0]``, ``Adroit_hand.xml``) and the bridge derives the whole contract from the model it loads.
``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked against the
model's ``actuator_ctrlrange`` (one element per position actuator) before it is written to ``data.ctrl``, then
``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` +
``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``,
``tick``, ``timestep_ms``, ``seed``).

The repository is a set of MuJoCo models, not a Python SDK: the README describes the 28-DOF Adroit platform
(24-DOF ShadowHand plus a 4-DOF arm) and this package serves the hand model ``Adroit_hand.xml``.  The model's
chain has 24 hinge joints and 24 position actuators; the forearm is bolted to the world through the ``hand
mount`` body (the base free joint of ``resources/chain.xml`` is commented out) and the only free body is a
small ball.  The 4-DOF arm of the README is therefore not part of this model.

The device is simulated (R0): there is no hardware backend and no operator-required limit.  ``backends["fake"]``
is this package's stand-in ``mujoco`` module (fake.py).  It reads the same model file for the model shape (joint
dimensions, actuator count and per-actuator control ranges) but its integration is a placeholder, not MuJoCo's
physics; the class-level ``fidelity`` is that stand-in's own F0 contract.  A backend name that ``backends``
does not list (``sim``) imports the pinned real ``mujoco`` library and loads the same file; that backend's
contract is ``fidelity_by_backend["sim"]`` (F1), and sim.lock.json records its 2026-11-28 run.

The model file is read from the read-only clone at the pinned commit (it is never copied into this package and
never imported).  Every Fact cites a line of the clone at commit c98c9c92fc9729e92a10c8db79588348897d8fe3.
This package is model-authored and unreviewed: the acceptance gate checks the fake backend; sim.lock.json records
the separate real-simulator run.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/vikashplus/adroit/Adroit_hand.xml"
SCENE = "Adroit_hand.xml"
ASSETS = "resources/assets.xml"
ACTUATORS = "resources/joint_position_actuation.xml"
CHAIN = "resources/chain.xml"
README = "README.md"


class AdroitHand(MujocoDriver):
    device_id = "adroit"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Adroit 24-DOF hand (MuJoCo model)"
    vendor, model = "Vikash Kumar (Adroit)", "Adroit_hand"
    tags = ["adroit", "dexterous-hand", "mujoco", "robot", "shadow-hand", "simulation", "tendon-driven"]
    facts = [
        Fact("Adroit is a 28 degree of freedom system: a 24 degree of freedom ShadowHand and a 4 degree of "
             "freedom arm", source="vendor_doc", ref=f"{README}:6"),
        Fact("The Adroit platform is tendon-driven and pneumatically actuated; the README describes the hand "
             "as a system with 24 degrees of freedom and 40 tendons", source="vendor_doc", ref=f"{README}:3"),
        Fact("Adroit_hand.xml includes resources/assets.xml and resources/joint_position_actuation.xml; the "
             "tendon torque actuation include is commented out", source="upstream_code", ref=f"{SCENE}:12-14"),
        Fact("The model declares <compiler angle=\"radian\"/>", source="upstream_code", ref=f"{ASSETS}:11"),
        Fact("The model's <option> element sets the physics timestep to 0.002 s", source="upstream_code",
             ref=f"{ASSETS}:22"),
        Fact("The hand mount body at the world origin includes resources/chain.xml and declares no joint of "
             "its own", source="upstream_code", ref=f"{SCENE}:32-36"),
        Fact("The chain's base free joint is commented out, so the forearm and hand are fixed to the hand "
             "mount", source="upstream_code", ref=f"{CHAIN}:14"),
        Fact("The only free joint of the scene belongs to the ball body at pos .1 -.1 .25",
             source="upstream_code", ref=f"{SCENE}:38-41"),
        Fact("A weld equality connects the mocap1 body to the forearm body", source="upstream_code",
             ref=f"{SCENE}:46"),
        Fact("The position actuators name one joint and an explicit ctrlrange each; A_WRJ1 has ctrlrange "
             "-0.52 to 0.17 and kp 50, and A_WRJ0 has ctrlrange -0.79 to 0.61 and kp 50",
             source="upstream_code", ref=f"{ACTUATORS}:14-37"),
        Fact("The Adroit default class sets general actuators to ctrllimited=\"true\" with ctrlrange -1 1",
             source="upstream_code", ref=f"{ASSETS}:88"),
        Fact("WRJ1 is a hinge joint with range -0.524 to 0.175 rad", source="upstream_code",
             ref=f"{CHAIN}:26"),
        Fact("THJ0 is a hinge joint with range -1.571 to 0 rad", source="upstream_code",
             ref=f"{CHAIN}:219"),
        Fact("The tendon section declares fixed tendons from T_WRJ1r to T_THJ0l with ranges",
             source="upstream_code", ref=f"{ASSETS}:132-290"),
        Fact("The mesh assets are named with the file paths ../Adroit/resources/meshes/*.stl",
             source="upstream_code", ref=f"{ASSETS}:34-44"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake``
    #: is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; "
                     "fake.py draws no random numbers and ignores the reset seed, and the bridge's reset restores "
                     "the stand-in's zeroed state, so a run repeats exactly.  That repeatability is the placeholder "
                     "in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads the model's explicit <option timestep="0.002"/> (resources/assets.xml:22) into
        # model.opt.timestep; 2 ms is the model's value, but the integration at that step is a placeholder.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  Its mj_step "
            "moves each actuated hinge a placeholder fraction of the distance toward its control target "
            "(fake.py _STEP_FRACTION 0.25) and models no inertia, gravity, force, contact, friction, tendon or "
            "actuator dynamics, so its trajectories, contacts and tendon forces are not MuJoCo's",
            "the stand-in parses the card's MJCF and its <include> elements for the joint dimensions, the actuator "
            "count, the per-actuator control ranges and the 2 ms timestep (resources/assets.xml:22), but loads no "
            "mesh or texture and resolves no contact, equality, tendon or sensor model",
            "the stand-in's snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the model's 2 ms step only",
            "the fake was not compared with MuJoCo or with a physical device; sim.lock.json records the separate "
            "real-simulator run",
            "the model comments out its base free joint (resources/chain.xml:14), so the hand is fixed to the world "
            "and the only free body is the ball (Adroit_hand.xml:38-41), whose free-joint dynamics the fake does "
            "not integrate",
            "no physical Adroit hand or arm is modelled, and nothing was validated against hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Each
    #: value cites the upstream line or the SDK line that states it; where the clone states nothing, the gaps say
    #: so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MJCF for MuJoCo: Adroit_hand.xml:1 is <mujoco>, its header names MuJoCoV2.0 (Adroit_hand.xml:4), and
            # the clone's README calls this the Mujoco Model (README.md:5-6).  The clone has no controller or step
            # loop; the sim backend leaves native None (MHS/sdk/src/mhs/driver/families.py:2152-2157), so the SDK
            # bridge loads Adroit_hand.xml with MjModel.from_xml_path and steps it with mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:163-172 and :546-570), with pinned mujoco==3.3.3 (sim.lock.json).
            "engine": "mujoco:Adroit_hand (mujoco.mj_step on Adroit_hand.xml)",
            # F1: a rigid-body MJCF with inertial bodies (resources/chain.xml:12-13 and :24-25), collision geoms
            # (resources/assets.xml:71-73) and explicit contact pairs (resources/assets.xml:92-119), the weld
            # equality (Adroit_hand.xml:45-47) and 24 position servos
            # (resources/joint_position_actuation.xml:14-37).  Not F2: the model declares joint-position and touch
            # sensors (resources/assets.xml:293-350) but no noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone is MJCF and README text only (Adroit_hand.xml:1, README.md:5-6) and has no seeding code
                # or determinism statement.  The bridge publishes determinism none for its step and reset
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), and its reset is mj_resetData + mj_forward and does
                # not use the seed (mujoco.py:522-529 and MHS/sdk/src/mhs/driver/families.py:2100-2103).
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned clone states no seed control and no determinism claim for this model; "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model defaults "
                         "with mj_resetData and mj_forward and does not use it, so no seed selects or reproduces a "
                         "trajectory.  No repeat or replay comparison was run here, so bit-identical state hashes "
                         "are not established and the kind is none",
            },
            # The model states the integration timestep explicitly: <option timestep="0.002"/>
            # (resources/assets.xml:22).  The bridge reads model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and one mj_step integrates it (mujoco.py:564-569).  No
            # frame-skip, control-decimation or control-frequency constant appears in the clone, so the served
            # step's ticks are physics ticks at 2 ms.
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as fast as the caller steps and does
            # not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), so simulated seconds per wall-clock second are
            # not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults, not a keyframe (the model file declares no <keyframe>).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.3.3) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:606-617 and :785-805).  The
            # model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "no noise or sensor-dynamics model: the model declares joint-position and touch sensors "
                "(resources/assets.xml:293-350) but no noise model, so F2 is not claimed.  The step itself is "
                "MuJoCo's rigid-body dynamics on the MJCF's bodies (resources/chain.xml:12-13 and :24-25), "
                "collision geoms (resources/assets.xml:71-73; resources/chain.xml:16,28) and explicit contact pairs "
                "(resources/assets.xml:92-119), the weld equality (Adroit_hand.xml:45-47) and the 24 position "
                "servos (resources/joint_position_actuation.xml:14-37)",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(resources/assets.xml:57-60 for friction and joint damping, :92-119 for the contact pairs, "
                "resources/chain.xml:13,25 for body inertias, and kp at "
                "resources/joint_position_actuation.xml:14-37) and were not compared with a physical Adroit; no "
                "physical device was measured",
                "the clone (Adroit_hand.xml:1, README.md:5-6 and its included MJCF files) states no seed control or "
                "determinism claim; the served reset restores the model defaults with mj_resetData/mj_forward and "
                "takes no seed that changes a trajectory (MHS/sdk/src/mhs/bridge/mujoco.py:522-529)",
                "the clone states no frame-skip, control decimation, realtime factor or wall-clock pacing; its "
                "legacy apirate=200 (resources/assets.xml:24) is not read by the bridge, and realtime_factor 0 and "
                "clock lockstep are the SDK bridge's synchronous step, not upstream constants",
                "the model comments out its base free joint (resources/chain.xml:14), so the 4-DOF arm described "
                "in README.md:6 is not present in this scene: the hand is fixed to the world and the only free body "
                "is the ball (Adroit_hand.xml:38-41)",
                "snapshot/restore is the SDK bridge's integration-state codec, not a model feature; it does not "
                "certify callbacks, plugins, RNG or hardware fidelity "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:607-617; MHS/sdk/src/mhs/driver/families.py:2137-2140)",
                "the bridge publishes the integration state (time, qpos, qvel, ctrl, tick, timestep_ms, seed and "
                "native_checkpoint) and not the model's joint-position or touch sensors or a rendered image "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:488-508); the model declares no camera",
                "the upstream is a model description with no controller, environment or reward: the pinned clone "
                "contains only MJCF, README, LICENSE and model/image assets; this package serves the bare MJCF "
                "through the MuJoCo bridge, whose step is mujoco.mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-570)",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
