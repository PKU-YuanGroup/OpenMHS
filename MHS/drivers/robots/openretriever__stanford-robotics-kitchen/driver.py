"""OpenMHS driver for gh.openretriever/stanford-robotics-kitchen: the kitchen's Panda MJCF model as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model (``models[0]``,
``src/retriever_src_kitchen/_scene/output/robots/panda.xml``) and the bridge derives the whole contract from the
model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked
against the model's ``actuator_ctrlrange`` (nine actuators: seven arm torque motors and two gripper position
actuators) before it is written to ``data.ctrl``, then ``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1``
restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration
state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): the repository's own documentation says it has no real-device or hardware access
(README.md:104) and no physical robot is driven.  The scene metadata names Panda as the controlled robot
(scene.json:9), and the README calls it a controllable Franka Panda (README.md:13).

MuJoCo is not installed and cannot be installed where the gate runs (no network, no pip), so ``backends["fake"]``
is this package's stand-in ``mujoco`` module (fake.py).  It reads the same MJCF file for the actuator control ranges
and the qpos/qvel dimensions, but its integration is a placeholder, not MuJoCo's physics.  The class-level
``fidelity`` is the fake's F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract.  Its
values are cited to the upstream lines that state them; the physics timestep and the determinism kind are recorded
as gaps because the pinned source states neither.  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same model file; that path was not run where this package was
authored.  This package is model-authored and unreviewed: the acceptance gate checks the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "src/retriever_src_kitchen/_scene/output/robots/panda.xml"
SCENE = "src/retriever_src_kitchen/_scene/scene.json"
MANIFEST = "src/retriever_src_kitchen/_scene/output/robots/manifest.json"
MOTION_DEMO = "src/retriever_src_kitchen/_scene/motion_demo.py"
BUILD_SCENE = "src/retriever_src_kitchen/_scene/build_scene.py"
PYPROJECT = "pyproject.toml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/openretriever/stanford-robotics-kitchen/" + MODEL


class StanfordRoboticsKitchen(MujocoDriver):
    device_id = "stanford-robotics-kitchen"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "Stanford Robotics Kitchen Panda (MuJoCo model)"
    vendor, model = "OpenRetriever", "Franka Panda"
    tags = ["stanford", "kitchen", "panda", "franka", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The repository is an installable reconstruction of the Stanford Robotics Center kitchen for MuJoCo "
             "and Retriever, with the scene, portable robot assets, scripted simulation tasks and a five-Flow "
             "Retriever pipeline", source="vendor_doc", ref="README.md:3-5"),
        Fact("The reconstruction is an estimated visual reconstruction, not a surveyed digital twin",
             source="vendor_doc", ref="README.md:9"),
        Fact("The controllable robot is a Franka Panda; the Mobile ALOHA is visual-only staging", source="vendor_doc",
             ref="README.md:13"),
        Fact("The scene metadata names Panda as the controlled robot", source="vendor_doc", ref=f"{SCENE}:9"),
        Fact("The scene metadata records that the scene has no hardware access", source="vendor_doc",
             ref=f"{SCENE}:14"),
        Fact("The Panda manifest entry names panda.xml as its MJCF file", source="vendor_doc",
             ref=f"{MANIFEST}:2-4"),
        Fact("panda.xml is an MJCF model named 'panda' and interprets angles in radians", source="upstream_code",
             ref=f"{MODEL}:1-2"),
        Fact("panda.xml declares seven torque motor actuators for the seven arm joints: joints 1 to 5 have "
             "ctrlrange -80 to 80 and joints 6 and 7 have ctrlrange -12 to 12", source="upstream_code",
             ref=f"{MODEL}:3-10"),
        Fact("panda.xml declares two position actuators for the gripper fingers: one ctrlrange is 0 to 0.04 and "
             "the other is -0.04 to 0", source="upstream_code", ref=f"{MODEL}:11-12"),
        Fact("The seven arm joints are hinges with ranges joint1 +-2.8973, joint2 +-1.7628, joint3 +-2.8973, "
             "joint4 -3.0718 to -0.0698, joint5 +-2.8973, joint6 -0.0175 to 3.7525 and joint7 +-2.8973",
             source="upstream_code", ref=f"{MODEL}:151-205"),
        Fact("The two gripper finger joints are slides with ranges 0 to 0.04 and -0.04 to 0", source="upstream_code",
             ref=f"{MODEL}:232-242"),
        Fact("create_scene constructs native MuJoCo state but starts no clock, policy or server", source="vendor_doc",
             ref="README.md:85-86"),
        Fact("The tested stack pins MuJoCo 3.3.1 and Retriever Core 0.0.4", source="vendor_doc",
             ref="README.md:112-113"),
        Fact("The repository documents no real-device or hardware access and no implicit simulator, viewer, socket "
             "or network startup during import", source="vendor_doc", ref="README.md:104-106"),
        Fact("The scene metadata names MuJoCo as the physics engine", source="vendor_doc", ref=f"{SCENE}:8"),
        Fact("The simulation optional dependency pins mujoco==3.3.1", source="upstream_code",
             ref=f"{PYPROJECT}:15-17"),
        Fact("The kitchen scene builder sets the physics timestep to 0.002 s and the implicitfast integrator",
             source="upstream_code", ref=f"{BUILD_SCENE}:24"),
        Fact("panda.xml sets no <option> block, so the standalone model file states no timestep or integrator",
             source="upstream_code", ref=f"{MODEL}:1-3"),
        Fact("Each arm joint sets damping, frictionloss and armature", source="upstream_code",
             ref=f"{MODEL}:151-205"),
        Fact("The finger pad collision geoms set friction, solref and condim, so MuJoCo resolves contacts",
             source="upstream_code", ref=f"{MODEL}:232-247"),
        Fact("panda.xml declares a force and a torque sensor at the gripper frame", source="upstream_code",
             ref=f"{MODEL}:262-265"),
        Fact("The scripted cup-transfer demo resets with mujoco.mj_resetData and then mujoco.mj_forward",
             source="upstream_code", ref=f"{MOTION_DEMO}:99-102"),
        Fact("The scripted cup-transfer demo advances physics with mujoco.mj_step inside a loop and never sleeps or "
             "paces to the wall clock", source="upstream_code", ref=f"{MOTION_DEMO}:136-146"),
        Fact("The scripted cup-transfer demo sets its own model timestep to 0.001 s", source="upstream_code",
             ref=f"{MOTION_DEMO}:59"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2).  It describes the stand-in in fake.py, not MuJoCo:
    #: ``mj_step`` is a placeholder velocity proportional to the control value (fake.py:198-205), so the level is F0.
    #: The real simulator's contract is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (placeholder velocity integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The stand-in has no randomness: mj_resetData restores its plain Python state and mj_step is a "
                     "fixed velocity update from the controls (fake.py:183-205). cap.world.reset.v1 accepts a seed "
                     "only for the class contract and the bridge records it without using it, so no seed controls "
                     "this state. This is the fake's determinism, not a MuJoCo trajectory.",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake is not MuJoCo and never calls mj_step; it integrates a placeholder joint "
            "velocity proportional to each control value (fake.py:198-205), so there are no rigid-body dynamics, "
            "contacts, friction, equality, tendon or actuator constraints, and it loads no mesh, texture, camera or "
            "sensor",
            "timestep_ms 2.0 is a placeholder from MuJoCo's 2 ms library default; panda.xml sets no <option "
            "timestep> (panda.xml:1-3) and the fake never validates the engine default",
            "the fake exposes the bridge's basic checkpoint (plain Python qpos/qvel/ctrl/time), not a MuJoCo "
            "integration-state snapshot; snapshot_restore is true only for that stand-in state",
            "the fake reads the model's actuator ctrlranges and joint dimensions from panda.xml (panda.xml:3-12 and "
            ":151-242) but its motion is not the model's dynamics",
            "no wall-clock pacing: realtime_factor 0; time advances by timestep_ms only inside a step",
            "only the card's first model, the fixed-base Panda arm panda.xml, is served; the tiago.xml and "
            "ur5e.xml robot models, the kitchen scene files and the Mobile ALOHA staging are other models and are "
            "not part of this driver",
            "the upstream scripted demonstrations and the five-Flow Retriever pipeline are not served; this driver "
            "exposes only the model's ctrl vector and integration state",
            "there is no viewer, rendering, camera or sensor output",
            "no physical Franka Panda or Mobile ALOHA is modelled and nothing here was validated against hardware",
            "the fake was not compared with the MuJoCo engine or the upstream scene; MuJoCo was never imported "
            "where the gate ran",
        ],
    }
    #: The SIM backend's own contract: the real ``mujoco`` module loads panda.xml through MujocoBridge.  A value is
    #: cited to the upstream line that states it; when the pinned source states none, the value is 0 (timestep) or
    #: "none" (determinism) and the gap list says so (546fd4b108f093f776a1a7c5919547233945dc88):
    #: * engine mujoco 3.3.1: panda.xml:1 is the served MJCF model, README.md:112-113 pins MuJoCo 3.3.1,
    #:   pyproject.toml:15-17 pins ``mujoco==3.3.1`` in the simulation extra and scene.json:8 names MuJoCo as the
    #:   physics.  The served step is the SDK bridge's ``mujoco.mj_step`` (MHS/sdk/src/mhs/bridge/mujoco.py:564-569);
    #:   upstream motion_demo.py:145 makes the same engine call on its composed scene.
    #: * fidelity_level F1: panda.xml gives the links inertial mass and inertia (panda.xml:150, :155, :160, ...),
    #:   collision geoms (panda.xml:148-153), damping, frictionloss and armature on the joints (panda.xml:151-205)
    #:   and contact parameters on the finger pads (panda.xml:232-247), so MuJoCo integrates rigid bodies with
    #:   contacts.  No actuator, sensor or noise model was validated against a physical Panda, so F2 is not claimed.
    #: * determinism none / seed_control none: the pinned source states no determinism claim or seed control for the
    #:   served model.  The step is ``mujoco.mj_step`` and the reset is ``mj_resetData`` + ``mj_forward``
    #:   (MHS/sdk/src/mhs/bridge/mujoco.py:564-569, :526-527), with no RNG in panda.xml; the reset seed is recorded,
    #:   not used.  The bridge publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-445) and no
    #:   repeated-hash test on the real simulator is recorded for this package, so exact is not claimed.
    #: * timestep_ms 0: the pinned source does not state the physics timestep of the served panda.xml.  panda.xml:1-3
    #:   has no <option> block; build_scene.py:24 sets 0.002 s and implicitfast only for the composed kitchen scene,
    #:   and motion_demo.py:59 sets 0.001 s only for the scripted demo.  timestep_ms is 0 because no upstream line
    #:   states the served step; the bridge reports the effective ``model.opt.timestep`` at run time
    #:   (MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496).
    #: * realtime_factor 0 and clock lockstep: create_scene starts no clock (README.md:85-86); the upstream demo
    #:   advances only by calling ``mj_step`` in its loop (motion_demo.py:136-146) and never sleeps or paces to the
    #:   wall clock.  The SDK bridge also calls mj_step in a loop with no sleep
    #:   (MHS/sdk/src/mhs/bridge/mujoco.py:564-569).
    #: * reset full: ``mj_resetData`` + ``mj_forward`` (MHS/sdk/src/mhs/bridge/mujoco.py:526-527); the upstream
    #:   demo does the same and then overwrites qpos with its initial pose (motion_demo.py:99-102).
    #: * snapshot_restore true: the SDK MuJoCo bridge serves mhs.snapshot/mhs.restore over the MuJoCo
    #:   integration-state checkpoint; the upstream clone states no snapshot API, so this is the driver's served
    #:   capability, not an upstream claim.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:3.3.1 (panda.xml)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The pinned source states no determinism claim or seed control for the served model: the "
                         "step is the SDK bridge's mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:564-569) and "
                         "the reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), with no "
                         "RNG in panda.xml, so cap.world.reset.v1's seed is recorded but not used.  The bridge "
                         "publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), and no "
                         "repeated-hash test on the real simulator is recorded for this package, so kind none is "
                         "claimed, not exact.",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: MuJoCo integrates the model's inertial bodies and collision "
                "geoms (panda.xml:148-153 and :232-247), but the contact parameters are the MJCF's and MuJoCo's "
                "defaults and no contact or actuator trajectory was compared with a physical Panda, so F2/F3 are "
                "not claimed",
                "the model's force and torque sensors (panda.xml:262-265) are not exposed as observation or "
                "artifacts and there is no sensor noise model, so F2 is not claimed",
                "the pinned source does not state the physics timestep or the integrator of the served panda.xml: "
                "panda.xml:1-268 has no <option> block, and the only <option timestep> lines in the clone are "
                "build_scene.py:24 (0.002 s and implicitfast) for the composed kitchen scene and the generated "
                "kitchen.xml:3 and kitchen-sim.xml:3; motion_demo.py:59 sets 0.001 s only for the scripted demo.  "
                "timestep_ms is 0 because no upstream line states the served step; the bridge reports the effective "
                "model.opt.timestep in the world state (MHS/sdk/src/mhs/bridge/mujoco.py:179-181, :496)",
                "the upstream's scripted cup-transfer demo sets its own model timestep to 0.001 s "
                "(motion_demo.py:59) and a 1/50 s control period (motion_demo.py:23); that controller and its "
                "initial pose (motion_demo.py:99-102) are not served",
                "reset restores the MJCF model defaults with mj_resetData + mj_forward (motion_demo.py:99-102); "
                "the demo's reset then overwrites qpos with its initial pose (motion_demo.py:101), which this "
                "driver does not do",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; create_scene starts no clock "
                "(README.md:85-86) and the demo only calls mj_step in a loop (motion_demo.py:136-146). The "
                "upstream states no realtime factor",
                "snapshot and restore are the SDK bridge's MuJoCo integration-state checkpoint; the upstream "
                "clone states no snapshot or restore API, so this is the driver's served capability and it does "
                "not certify plugins, callbacks or RNG state",
                "only the card's first model, panda.xml, is served; the kitchen scene, tiago.xml and ur5e.xml, the "
                "scripted demonstrations, the five-Flow pipeline and the Mobile ALOHA staging are not",
                "there is no viewer, rendering, camera image or sensor output in the served contract",
                "no physical Franka Panda or Mobile ALOHA was compared: the upstream says no hardware access "
                "(README.md:104 and scene.json:14) and calls the reconstruction estimated, not a surveyed digital "
                "twin (README.md:9)",
                "the pinned source states no determinism claim or seed control for this model: panda.xml, "
                "build_scene.py, motion_demo.py and README.md contain no seed, RNG or determinism statement "
                "(searched), and no repeated-hash test on the real simulator is recorded for this package.  The SDK "
                "bridge publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-445); the served step and "
                "reset use no RNG, but that does not establish bit-identical state hashes for the pinned MuJoCo "
                "build, model and options, so the exact kind is not claimed",
            ],
        },
    }
