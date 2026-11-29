"""OpenMHS driver for gh.vikashplus/unitree_sim: the Unitree A1 quadruped as a MuJoCo model (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene of the card (``models[0]``, ``a1.xml``)
and the bridge derives the whole contract from the model it loads.  The step action is ``data.ctrl``, bounded per
actuator by the model's ``actuator_ctrlrange`` (12 position actuators, one per hinge joint), and the state is the
integration state of the model (``time_ms``, ``qpos``, ``qvel``, ``ctrl``) plus the tick count;
``cap.world.reset.v1`` resets the data to the model defaults (``mj_resetData``, which restores ``qpos0``).

The device is simulated (R0): there is no hardware backend and no path to a physical robot.  The gate cannot install
MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the
same model file for the model shape (12 actuators, their control ranges, 19 qpos and 18 qvel values of the floating
base and the 12 hinges) but its integration is a placeholder, not MuJoCo's physics; the class-level ``fidelity`` is
that stand-in's own F0 contract.  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco``
module and loads the same file; ``fidelity_by_backend["sim"]`` is that simulator's own F1 contract, and the separate
real-simulator run is recorded in ``sim.lock.json``.  The fake and the sim backend are different implementations, so
an agent can tell the stand-in from the simulator in the manifest.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of it at commit 21b5524e7c5586565de5e789e94bb69efd36db69.  This package
is model-authored and unreviewed: the acceptance gate checks the fake backend; ``sim.lock.json`` records the separate
real-simulator run.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "a1.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/vikashplus/unitree_sim/" + MODEL


class UnitreeA1(MujocoDriver):
    device_id = "unitree_a1"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree A1 quadruped (MuJoCo model)"
    vendor, model = "Vikash Kumar", "Unitree A1"
    tags = ["unitree", "a1", "quadruped", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The repository describes itself as 'MuJoCo models for Unitree Robots'", source="vendor_doc",
             ref="README.md:2"),
        Fact("The card's main model is the MJCF scene a1.xml, whose root element is '<mujoco model=\"unitree_a1\">'",
             source="upstream_code", ref="a1.xml:10"),
        Fact("The model uses radian angles (<compiler angle=\"radian\"/>) and sets size njmax 500 and nconmax 100",
             source="upstream_code", ref="a1.xml:11-12"),
        Fact("The model header states that it is under the Apache License, Version 2.0", source="upstream_code",
             ref="a1.xml:7"),
        Fact("The torso body a1_torso has a free joint (<freejoint/>), so the model has a floating base",
             source="upstream_code", ref="a1.xml:36-42"),
        Fact("The robot has 12 hinge joints, three per leg (hip, thigh and calf): FR_hip, FR_thigh, FR_calf, then "
             "the same for FL, RR and RL", source="upstream_code", ref="a1.xml:43-123"),
        Fact("The joint ranges are hip -0.802851 to 0.802851, thigh -1.0472 to 4.18879 and calf -2.69653 to "
             "-0.916298", source="upstream_code", ref="a1.xml:45-55"),
        Fact("The model has 12 position actuators, one per hinge joint, with kp 60 on hip and thigh and kp 93.3 on "
             "calf", source="upstream_code", ref="a1.xml:126-139"),
        Fact("Every actuator sets ctrlrange to its joint range", source="upstream_code",
             ref="a1.xml:127-138"),
        Fact("The unitree default class sets ctrllimited true for position actuators", source="upstream_code",
             ref="a1.xml:26"),
        Fact("a1.xml includes basic_scene.xml", source="upstream_code", ref="a1.xml:33"),
        Fact("basic_scene.xml has a <mujocoinclude> root", source="upstream_code", ref="basic_scene.xml:1"),
        Fact("basic_scene.xml defines a ground plane geom of size 5 5 10", source="upstream_code",
             ref="basic_scene.xml:20"),
        Fact("The five mesh assets are STL files under meshes/a1", source="upstream_code", ref="a1.xml:14-18"),
        Fact("The repository also contains aliengo.xml, whose root is '<mujoco model=\"unitree_aliengo\">'",
             source="upstream_code", ref="aliengo.xml:9"),
        Fact("The repository also contains laikago.xml, whose root is '<mujoco model=\"unitree_laikago\">'",
             source="upstream_code", ref="laikago.xml:9"),
    ]
    safe_state = ("the simulation holds its state: after an e-stop no step or reset runs until mhs.safety.reset "
                  "clears the latch; the last integration state stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo, so its level is F0.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it inherits neither this engine nor these
    #: gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same placeholder first-order update for the same reset and ctrl "
                     "sequence; fake.py draws no random numbers and ignores the reset seed, and the bridge's reset "
                     "restores the stand-in's zeroed state, so a run repeats exactly. That repeatability is the "
                     "placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py's _TIMESTEP_S is 2 ms, a placeholder for the library default because a1.xml declares no
        # <option timestep> (a1.xml:10-12).  The fake does not step MuJoCo's physics at it.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated hinge a placeholder fraction of the distance toward its control target "
            "(fake.py _STEP_FRACTION 0.01) and models no inertia, gravity, force, contact, friction, actuator, "
            "equality or tendon dynamics, so its trajectories and contacts are not MuJoCo's",
            "the stand-in parses the card's MJCF and its <include> element for the actuator count, the "
            "per-actuator control ranges, the joint dimensions and the free-joint start pose, but loads no mesh "
            "or texture and resolves no contact geometry",
            "the free base is not integrated by the stand-in: gravity, the ground plane and contacts do not move it",
            "the model sets no <option timestep> (a1.xml:10-12), so the stand-in uses 2 ms as a placeholder; a real "
            "MuJoCo load applies the library default, which the clone does not state",
            "the stand-in's snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "MuJoCo itself was not importable where the gate ran, so no trajectory of this package was compared "
            "with the real engine; sim.lock.json records the separate real-simulator run",
            "the package serves the card's models[0] a1.xml only; aliengo.xml and laikago.xml are not served",
            "no physical Unitree A1 is modelled and nothing was validated against the hardware",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library and loads the same model; the step is ``mujoco.mj_step``.
    #: Every value cites the line that states it: the upstream clone where it does, and the SDK bridge or the sim
    #: lock for behavior the clone leaves to the engine; where the clone states nothing, the gaps say so.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: a1.xml:10 is <mujoco model="unitree_a1">.  The clone has no controller
            # or step loop; the SDK bridge loads the file with the pinned mujoco 3.17.0 (sim.lock.json:38) and
            # supplies the step, mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:160-181, :546-568).
            "engine": "mujoco:unitree_a1",
            # F1: a floating-base rigid body with inertial masses and collision geoms (a1.xml:36-59), an included
            # ground plane (a1.xml:33; basic_scene.xml:20) and 12 position servos (a1.xml:126-139).  The model
            # declares no sensor or noise model, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The clone is MJCF and README text only (a1.xml:10, README.md:2): no seeding code, no noise or
                # random element, and no determinism statement.  The served reset is mj_resetData + mj_forward and
                # takes no seed; the bridge publishes determinism none
                # (MHS/sdk/src/mhs/bridge/mujoco.py:445, :522-529).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for this model: a1.xml declares "
                         "no random or noise element and the repository has no Python code. cap.world.reset.v1 "
                         "accepts a seed for the class contract but restores the model defaults with mj_resetData "
                         "and mj_forward and does not use it, so no seed reproduces or selects a trajectory. The "
                         "served step is mj_step and no same-state repeated-hash comparison was run, so no higher "
                         "determinism kind is claimed",
            },
            # The pinned source states no physics timestep: a1.xml:1-141 and basic_scene.xml:1-22 have no <option
            # timestep> (a1.xml:10-12 goes from <mujoco> to <asset>).  timestep_ms is 0 because no upstream line
            # states the step; the bridge reads and reports the effective model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496) from the pinned mujoco 3.17.0 (sim.lock.json:38).
            "timestep_ms": 0.0,
            # The clone has no step loop, frame skip or pacing constant; the SDK bridge calls mj_step as fast as the
            # caller steps and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-568), so simulated seconds per
            # wall-clock second are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults, not a keyframe (a1.xml declares no <keyframe>).
            "reset": "full",
            # The pinned mujoco (sim.lock.json:38) provides mj_getState/mj_setState, so the bridge restores
            # mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:607-617, :785-812).  The model file states
            # nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics: the sim backend calls mujoco.mj_step on the MJCF's floating base, "
                "inertial masses and collision geoms (a1.xml:36-59), the included ground plane (a1.xml:33, "
                "basic_scene.xml:20) and the 12 position servos (a1.xml:126-139). The model declares no sensor "
                "or noise model, so F2 is not claimed",
                "the model states joint damping, armature and frictionloss, the geom contact settings contype, "
                "conaffinity, condim, margin, solref and solimp, the body inertials and collision geoms, and the "
                "position servo kp and ctrlrange (a1.xml:24-26, :36-59, :126-139), but it states no contact "
                "friction coefficient: no friction attribute occurs in a1.xml:1-141 or basic_scene.xml:1-22, so "
                "contact friction is not a value this contract states. None of these parameters was compared with "
                "a physical Unitree A1, and nothing was validated against hardware",
                "the clone states no seed control or determinism claim: a1.xml declares no random or noise "
                "element and the repository has no Python code; the served reset restores the model defaults "
                "with mj_resetData/mj_forward and takes no seed that changes a trajectory",
                "the pinned source does not state the physics timestep: a1.xml:1-141 and basic_scene.xml:1-22 "
                "have no <option timestep> or integrator setting (a1.xml:10-12 goes from <mujoco> to <asset>), "
                "and the clone has no step loop; timestep_ms is 0 because no upstream line states the step, and "
                "the bridge reports the effective model.opt.timestep in the world state "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496) from the pinned mujoco 3.17.0 "
                "(sim.lock.json:38)",
                "the clone states no frame-skip, control decimation, realtime factor or wall-clock pacing; "
                "realtime_factor 0 and clock lockstep are the SDK bridge's synchronous step, not upstream "
                "constants. No wall-clock pacing",
                "the model has no controller, environment, reward or sensor; this package serves the bare MJCF "
                "through the MuJoCo bridge, whose step is mujoco.mj_step",
                "the clone states no reset, snapshot or restore behavior; reset full and snapshot_restore true "
                "are what the SDK MuJoCo bridge serves (mj_resetData/mj_forward and the mujoco integration-state "
                "codec), not model features; that codec does not certify callbacks, plugins, RNG or hardware "
                "fidelity",
                "the bridge exposes time, qpos, qvel and ctrl, not rendered images, meshes or textures; the sim "
                "backend loads the model's mesh assets, but the observation carries only the integration state",
                "the fake backend is the separate F0 stand-in (fake.py) and no trajectory of this simulator was "
                "compared with it; no physical Unitree A1 was measured either",
            ],
        },
    }
