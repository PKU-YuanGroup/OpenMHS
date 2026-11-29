"""OpenMHS driver for gh.huggingface/lerobot-humanoid: the LeRobot humanoid MJCF scene as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model (``models[0]``,
``lerobot-humanoid-model/models/bipedal_plateform/mjcf/scene.xml``) and the bridge derives the whole contract from
the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; every ``ctrl`` element is
checked against the model's ``actuator_ctrlrange`` (one element per position actuator) before it is written to
``data.ctrl``, then ``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults with
``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit; the control envelope is the model's own.

The repository is a workspace of five independent Git repositories (README.md:11): design, hardware, model,
runtime and identification.  This package serves the model repository's primary MJCF scene (README.md:40); the
runtime and identification stacks that consume those assets (README.md:41-42) are not part of it.  The model
directory is a git submodule: the pinned superproject commit records ``lerobot-humanoid-model`` as a gitlink
(``160000 commit ea23cbac9b79833eff974d9196a7edb8043effb6``), so no Fact cites a line inside it (gate G4 reads
the superproject tree and would report REF_MISSING).  The driver still loads the model from the read-only clone.

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same MJCF file for the actuator control ranges, the joint dimensions and the option time
step, but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's
own F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's complete F1 contract (the ``mujoco``
library stepping the same scene with ``mj_step``), so an agent can tell the two backends apart.  A backend name
that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same model file; that
path was not run here.  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "lerobot-humanoid-model/models/bipedal_plateform/mjcf/scene.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/huggingface/lerobot-humanoid/" + MODEL


class LerobotHumanoid(MujocoDriver):
    device_id = "lerobot-humanoid"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "LeRobot humanoid bipedal platform (MuJoCo simulation)"
    vendor, model = "Hugging Face LeRobot", "bipedal_plateform"
    tags = ["huggingface", "lerobot", "humanoid", "bipedal", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The workspace groups the full LeRobot humanoid project from design to deployment, including "
             "mechanical/control co-design, hardware build assets, robot model assets, the runtime and "
             "deployment stack, and simulation-based identification", source="vendor_doc", ref="README.md:3-9"),
        Fact("Each folder of the workspace is an independent Git repository with its own history and remotes",
             source="vendor_doc", ref="README.md:11"),
        Fact("The project aims to build an open and practical low-cost humanoid robot that people can reproduce",
             source="vendor_doc", ref="README.md:15"),
        Fact("The hardware cost target is less than USD 5,000, depending on sourcing, shipping and taxes",
             source="vendor_doc", ref="README.md:19"),
        Fact("The design prioritizes 3D-printed custom mechanical parts that are printable and documented",
             source="vendor_doc", ref="README.md:21"),
        Fact("The lerobot-humanoid-model repository provides versioned MJCF/URDF robot model assets and Python "
             "helpers (lerobot_humanoid_models) that the runtime and identification repositories consume",
             source="vendor_doc", ref="README.md:40"),
        Fact("The lerobot-humanoid-runtime repository makes the robot move in simulation and on real hardware, "
             "with controllers, calibration, policy execution and deployment", source="vendor_doc",
             ref="README.md:41"),
        Fact("The lerobot-humanoid-identification repository replays real logs and tunes simulator parameters with "
             "batched replay and CMA-ES identification", source="vendor_doc", ref="README.md:42"),
        Fact("The workspace was initially developed by Virgile Batto during his time at Hugging Face LeRobot",
             source="vendor_doc", ref="README.md:97"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is fake.py's stand-in for the ``mujoco`` library, not MuJoCo: it reads the MJCF shape
    #: (joint dimensions, the twelve actuator ctrlranges and the option timestep) but integrates a placeholder
    #: velocity, so its level is F0 and these gaps say what it leaves out.  The real simulator's complete contract
    #: is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    #: Every value cites the ``lerobot-humanoid-model`` submodule at its pinned commit
    #: ea23cbac9b79833eff974d9196a7edb8043effb6; the package's facts cite only superproject lines because gate G4
    #: cannot read into the gitlink, so these citations are comments, not Fact refs.
    fidelity = {
        "engine": "analytic:stand-in mujoco module (placeholder velocity integration, no MuJoCo)",
        "fidelity_level": "F0",
        #: The stand-in has no RNG and reset restores zeros; the served reset takes no seed.  The upstream model
        #: states no seeding code or RNG either (scene.xml and robot.xml contain none), so no replay claim is made.
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "the stand-in is deterministic but does not reproduce MuJoCo; cap.world.reset.v1 restores "
                     "zeros and takes no seed, and the upstream model states no seeding code",
        },
        #: scene.xml:3 sets <option timestep="0.002">, which the stand-in reads and advances by (2 ms).
        "timestep_ms": 2.0,
        #: The stand-in does not sleep; scene.xml:3 states a fixed timestep, not a wall-clock pacing.
        "realtime_factor": 0,
        #: Only commands advance the stand-in's data.time: the bridge's step calls mj_step, reset sets it to 0.
        "clock": "lockstep",
        #: The served reset calls mj_resetData + mj_forward (full); the upstream model states no reset procedure.
        "reset": "full",
        #: The MuJoCo bridge serves snapshots; the stand-in has no mj_getState/mj_setState, so this is the bridge's
        #: basic checkpoint profile (time, qpos, qvel, ctrl, act), not MuJoCo's full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It reads the "
            "scene for the joint dimensions, the twelve actuator control ranges and the option timestep "
            "(scene.xml:3, :10-21; robot.xml:21) but integrates a placeholder velocity proportional to each "
            "control value, so trajectories, gravity, contacts, friction and actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh or texture and resolves no contact, equality, tendon or actuator "
            "constraint; the scene includes robot.xml (scene.xml:8) with capsule collision geoms (robot.xml:13-14, "
            ":196, :392-397, :505, :725-730, :773, :788) and a floor plane (scene.xml:25), none of which it "
            "simulates",
            "cap.world.reset.v1 restores zeros and identity quaternions; the stand-in has no mj_getState/"
            "mj_setState, so the bridge's native checkpoint is the basic profile (time, qpos, qvel, ctrl and "
            "actuator activation), not the full integration state",
            "the upstream model states no seeding code or RNG (scene.xml and robot.xml contain none) and the fake "
            "restores a fixed start state; the served reset takes no seed, so determinism is 'none' for both "
            "backends and no seeded replay is claimed",
            "no wall-clock pacing: realtime_factor 0 and clock lockstep; the stand-in advances only when a command "
            "calls mj_step, by the 2 ms scene timestep (scene.xml:3)",
            "MuJoCo itself was not importable where the gate ran, so no trajectory of this package was compared "
            "with the real engine",
            "only the first card model, the bipedal_plateform scene, is served; the no-arms and lerobot_humanoide "
            "variants and the identification copies are other devices and are not part of this driver",
            "the upstream runtime, identification and hardware stacks are not part of this driver; it exposes only "
            "the MuJoCo ctrl vector and integration state, with no viewer or rendering, and it does not expose the "
            "model's IMU sensors (robot.xml:936-941)",
            "no physical robot is modelled and nothing was validated against the LeRobot humanoid hardware",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  The ``sim`` backend is the real ``mujoco`` library loading the same scene (the bridge imports
    #: ``mujoco`` when ``backends`` does not name the backend) and stepping it with ``mujoco.mj_step``.  The bridge
    #: loads the scene with ``mujoco.MjModel.from_xml_path`` (MHS/sdk/src/mhs/bridge/mujoco.py:164) and calls
    #: ``mujoco.mj_step`` (line 568); scene.xml:1 and the included robot.xml:4 are the MJCF declarations.  The
    #: model repository's helper is a separate consumer: it loads robot.xml with ``mujoco.MjSpec.from_file``
    #: (lerobot-humanoid-model/src/lerobot_humanoid_models/bipedal_plateform/constants.py:22-24) and requires
    #: ``mujoco`` and ``mjlab`` (lerobot-humanoid-model/README.md:25), so it is not the served path.  Every value
    #: below cites the submodule at its pinned commit ea23cbac9b79833eff974d9196a7edb8043effb6, or the SDK bridge
    #: for behavior the clone leaves to it; the gaps say where the clone states nothing.
    fidelity_by_backend = {
        "sim": {
            #: The bridge loads the MJCF with ``mujoco.MjModel.from_xml_path`` and steps it with ``mj_step``
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:164, :568); scene.xml:1 and robot.xml:4 are the MJCF model
            #: declarations, not the bridge itself.
            "engine": "mujoco",
            #: F1: rigid-body dynamics with contacts.  Gravity and the fixed step are scene.xml:3; the floor plane
            #: is scene.xml:25; the robot carries a free root joint (robot.xml:21), capsule collision geoms
            #: (robot.xml:13-14 and the named collision geoms) and inertial parameters (robot.xml:22); the bridge
            #: calls ``mj_step`` (MHS/sdk/src/mhs/bridge/mujoco.py:568).  The bridge's step observation is
            #: time/qpos/qvel (line 478), not the model's sensors (robot.xml:936-941), and the model declares no
            #: noise, so F2 is not claimed.
            "fidelity_level": "F1",
            #: scene.xml and robot.xml declare no RNG or seed control, and the bridge's reset does not use a seed:
            #: it accepts ``seed`` for the class contract but calls only ``mj_resetData`` + ``mj_forward``
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:526-529).  kind 'none' and seed_control 'none' are therefore the
            #: truthful claim; cap.world.reset.v1 restores the model defaults.
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "scene.xml and robot.xml declare no seeding code or RNG and cap.world.reset.v1 accepts a "
                         "seed for the class contract but restores the model defaults with mj_resetData and does "
                         "not use it; no seeded or exact replay is claimed",
            },
            #: scene.xml:3 sets <option timestep="0.002">; the bridge reads model.opt.timestep
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) and publishes 2 ms (line 496).
            "timestep_ms": 2.0,
            #: The upstream model states no wall-clock realtime factor; the bridge's step loop calls mj_step
            #: synchronously and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569).  0 is the served
            #: deployment, not an upstream constant.
            "realtime_factor": 0,
            #: Only cap.world.step.v1 advances data.time through mj_step
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); reset restores data.time to 0 with mj_resetData
            #: (lines 526-529), so the clock is lockstep.
            "clock": "lockstep",
            #: The served reset restores the model defaults with mj_resetData + mj_forward
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:526-529), which is full.  The upstream model file states no reset
            #: procedure.
            "reset": "full",
            #: The MuJoCo bridge serves world snapshots and restores them
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :635-637, :785-812): the integration profile when the
            #: installed MuJoCo exposes mj_getState/mj_setState (the real-simulator run pinned mujoco==3.17.0,
            #: sim.lock.json:38), otherwise the documented basic profile.  The upstream model states no snapshot
            #: procedure.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: the simulator is the mujoco library stepping the MJCF "
                "(scene.xml:3 gravity and 2 ms timestep; scene.xml:25 floor plane; robot.xml:21 free root joint and "
                "the collision geoms at robot.xml:13-14, :196, :392-397, :505, :725-730, :773, :788; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:568 calls mj_step).  The actuator gains and joint "
                "frictionloss/armature are the model file's (scene.xml:10-21, robot.xml:8-9) and were not compared "
                "with the physical robot",
                "the model's sensors (gyro, velocimeter, accelerometer and subtreeangmom at robot.xml:936-941) are "
                "not exposed by cap.world.step.v1 (the bridge's observation is time/qpos/qvel, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:475-478), and the model states no sensor noise model, so F2 is "
                "not claimed",
                "no physical device was compared: F3 is not claimed.  The upstream identification repository "
                "performs MJWarp replay and CMA-ES parameter identification (README.md:42) using real logs "
                "(README.md:63), but those identified parameters are not applied to this scene here",
                "scene.xml and robot.xml declare no seeding code or RNG and the bridge's reset does not use the "
                "accepted seed, so determinism is 'none' (not 'seeded' and not 'exact'); the bridge stores the "
                "configured seed but mj_resetData does not use it (MHS/sdk/src/mhs/bridge/mujoco.py:114, :526-529)",
                "the upstream model states no wall-clock realtime factor or pacing; realtime_factor 0 and clock "
                "lockstep describe the synchronous mj_step deployment "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569), where only commands advance data.time",
                "the upstream model file states no reset or snapshot procedure; the served reset is the bridge's "
                "mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-529) and snapshot_restore is the "
                "bridge's checkpoint (lines 608-617, :635-637, :785-812; integration profile when the state API is "
                "present, else the basic profile)",
                "only the first card model, the bipedal_plateform scene, is served; the no-arms and "
                "lerobot_humanoide variants and the identification copies are other devices and are not part of "
                "this driver",
                "the upstream runtime, identification and hardware stacks are not part of this driver; it exposes "
                "the raw MuJoCo ctrl vector and integration state, not the runtime's controllers, observations, "
                "rewards or policies, and it offers no viewer or rendering",
                "no physical LeRobot humanoid is modelled or validated by this simulator run",
            ],
        },
    }
