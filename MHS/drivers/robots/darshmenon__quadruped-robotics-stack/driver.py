"""OpenMHS driver for gh.darshmenon/quadruped-robotics-stack: the Go2 MuJoCo parkour scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's first model,
``training/envs/go2_parkour_scene.xml``, a flat scene with the floating-base Go2, its five-joint arm and a two-finger
gripper, plus parkour obstacles that are parked underground by default (``go2_parkour_scene.xml:15-20``).  The bridge
derives the contract from the loaded model: ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}`` with one
``ctrl`` element per actuator, each checked against the model's ``actuator_ctrlrange`` before it is written to
``data.ctrl``, and then ``mj_step`` runs ``ticks`` times; ``cap.world.reset.v1`` restores the model defaults with
``mj_resetData`` + ``mj_forward``.  The published world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The upstream entry class ``training.envs.go2_mujoco_env:Go2MujocoEnv`` was confirmed at ``go2_mujoco_env.py:206``: it
loads the MJCF with ``mujoco.MjModel.from_xml_path`` (``go2_mujoco_env.py:215-216``), sets ``model.opt.timestep`` to
``SIM_DT`` (``go2_mujoco_env.py:217``) and advances the model with ``mujoco.mj_step`` four times per policy step
(``go2_mujoco_env.py:871-873``).  It points ``SCENE_XML`` at ``training/envs/go2_scene.xml`` (``go2_mujoco_env.py:11``),
while this package follows the card and the MuJoCo playbook by serving ``models[0]``, the parkour variant.  Both scenes
contain the same robot, arm and actuator block; the served variant adds the parked obstacles and is not the flat scene
the training environment loads.  The difference is recorded in the sim backend's fidelity ``gaps`` below.

The class-level ``fidelity`` is the FAKE backend's contract: ``fake.py`` is an analytic stand-in for the ``mujoco``
library, not MuJoCo, so its level is F0.  The real simulator's contract is ``fidelity_by_backend["sim"]``: the pinned
``mujoco`` library stepping the served MJCF with ``mujoco.mj_step`` (F1).

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit; the model file is the system of record for the control envelope.

MuJoCo is not installed and cannot be installed where the acceptance gate runs (no network, no pip), so
``backends["fake"]`` is this package's stand-in ``mujoco`` module (``fake.py``).  It parses the same MJCF text and takes
the actuator count, the per-actuator control ranges, the joint dimensions and the option time step from that tree, but
its integration is a placeholder, not MuJoCo's physics; the class-level fidelity ``gaps`` state every difference.  A
backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same file; that
path was not run here, and its contract is ``fidelity_by_backend["sim"]``, not the fake's.

The model file is read from the read-only upstream clone at the pinned commit; it is never copied into this package and
the clone is never imported.  Every Fact cites a line of that clone at
fe3c2e7457f9caaaa30b5669daba184394173a5f.  This package is model-authored and unreviewed: it is checked on the fake
backend only, and nothing here ran the MuJoCo engine or a physical Go2.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to the clone root.
MODEL = "training/envs/go2_parkour_scene.xml"
#: The same file through the read-only clone below the repository root (never imported, never copied).
MODEL_PATH = "../../../../robots/darshmenon/quadruped-robotics-stack/" + MODEL

ENV = "training/envs/go2_mujoco_env.py"
SCENE = "training/envs/go2_parkour_scene.xml"


class Go2ParkourScene(MujocoDriver):
    device_id = "go2_parkour"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree Go2 MuJoCo parkour scene"
    vendor, model = "Unitree Robotics", "Go2"
    tags = ["unitree", "go2", "quadruped", "mujoco", "simulation", "parkour", "robot"]
    facts = [
        Fact("The repository is a ROS2 + Gazebo + MuJoCo workspace for simulating and walking quadruped robots",
             source="vendor_doc", ref="README.md:8"),
        Fact("The README identifies Go2 as the only fully working robot", source="vendor_doc", ref="README.md:18"),
        Fact("The Python requirements include gymnasium 0.29 or newer and mujoco 3.0 or newer", source="upstream_code",
             ref="requirements.txt:4-8"),
        Fact("The MuJoCo environment points SCENE_XML at training/envs/go2_scene.xml", source="upstream_code",
             ref=f"{ENV}:11"),
        Fact("Go2MujocoEnv is the Gymnasium environment class the training code constructs", source="upstream_code",
             ref=f"{ENV}:206"),
        Fact("Go2MujocoEnv loads the MJCF with mujoco.MjModel.from_xml_path and builds the data with mujoco.MjData",
             source="upstream_code", ref=f"{ENV}:215-216"),
        Fact("Go2MujocoEnv sets model.opt.timestep to SIM_DT", source="upstream_code", ref=f"{ENV}:217"),
        Fact("SIM_DT is 0.005 s and CTRL_DECIMATION is 4, so one policy step is 0.02 s", source="upstream_code",
             ref=f"{ENV}:78-80"),
        Fact("ACT_DIM is 19", source="upstream_code", ref=f"{ENV}:74"),
        Fact("The action space is a Box from -1.0 to 1.0 with one element per action dimension", source="upstream_code",
             ref=f"{ENV}:326-327"),
        Fact("The step writes the control vector to data.ctrl and calls mujoco.mj_step once per decimation step",
             source="upstream_code", ref=f"{ENV}:871-873"),
        Fact("The parkour scene sets the integration time step to 0.005 s in its option element", source="upstream_code",
             ref=f"{SCENE}:4"),
        Fact("The floating base body starts at 0 0 0.42 and carries the root free joint", source="upstream_code",
             ref=f"{SCENE}:23-24"),
        Fact("The arm and two-finger gripper add seven joints after the twelve leg joints and must stay the last child "
             "of base", source="upstream_code", ref=f"{SCENE}:121-125"),
        Fact("The scene declares nineteen position actuators, one per leg, arm and gripper joint, each with a ctrlrange",
             source="upstream_code", ref=f"{SCENE}:164-189"),
        Fact("The four hip actuators have ctrlrange -1.0472 to 1.0472", source="upstream_code",
             ref=f"{SCENE}:166-169"),
        Fact("The front thigh actuators have ctrlrange -1.5708 to 3.4907 and the rear thigh actuators -0.5236 to "
             "4.5379", source="upstream_code", ref=f"{SCENE}:171-174"),
        Fact("The four calf actuators have ctrlrange -2.7227 to -0.83776", source="upstream_code",
             ref=f"{SCENE}:176-179"),
        Fact("The five arm joints have ctrlrange -1.5708 to 1.5708 and the two finger joints 0 to 0.025 and -0.025 "
             "to 0", source="upstream_code", ref=f"{SCENE}:183-189"),
        Fact("The parkour hurdles and platforms are parked at z -5 by default and the parkour environment rewrites "
             "their position and size at reset", source="upstream_code", ref=f"{SCENE}:15-20"),
    ]
    safe_state = ("the simulation is held: after an e-stop the runtime refuses every step and reset until "
                  "mhs.safety.reset clears the latch, and the model data stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake.py`` is a pure-Python stand-in for the ``mujoco`` module, not MuJoCo: it parses the served MJCF for the
    #: nineteen actuator control ranges, the joint dimensions and the option time step, then integrates a placeholder
    #: joint motion.  That is kinematic/analytic, so the level is F0 and its gaps must say that dynamics are absent
    #: (FID-005).  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit
    #: this engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random number and the bridge reset restores its defaults with "
                     "mj_resetData, so the same reset state and ctrl sequence repeat the placeholder motion exactly; "
                     "that repeatability is fake.py's first-order update, not a MuJoCo trajectory, and no seed "
                     "selects a different one",
        },
        # fake.py reads <option timestep=0.005> from the served scene (go2_parkour_scene.xml:4) and advances data.time
        # by that value; the value is the model's, but the stand-in's motion over it is a placeholder.
        "timestep_ms": 5.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # The bridge offers snapshots on every backend; on the stand-in they use its basic profile (no
        # mj_getState/mj_setState/mj_stateSize, see fake.py), not MuJoCo's full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "served MJCF and takes the nineteen actuator control ranges, the joint dimensions and the option time "
            "step from that tree, then moves each actuated joint toward its ctrl target at a placeholder rate; it "
            "computes no inertia, torque, contact, friction, actuator, sensor or noise dynamics, so no trajectory "
            "here is a MuJoCo result",
            "the stand-in resolves no mesh, height field, contact, equality or sensor constraint: the parkour "
            "hurdles, the floor and the Go2's collision geoms are not simulated physically, and the robot cannot "
            "stand or walk in the fake",
            "the stand-in does not apply the model's damping, armature, joint range, actuator gain or bias "
            "parameters; it treats every position actuator as a direct target for its joint",
            "timestep_ms 5.0 is the served scene's <option timestep=0.005> (go2_parkour_scene.xml:4), which fake.py "
            "reads; the value is the model's, but the stand-in's motion over that step is a placeholder",
            "snapshot and restore use the bridge's basic checkpoint profile (time, qpos, qvel, ctrl and actuator "
            "activation) because the stand-in has no mj_getState, mj_setState or mj_stateSize; a restore is not "
            "the engine's full integration state",
            "the upstream environment layer is not served: Go2MujocoEnv's 76-value observation (go2_mujoco_env.py:70), "
            "reward, curriculum, domain randomisation, push and rendering are not part of cap.world.*; the state "
            "carries only time, qpos, qvel and ctrl",
            "the fake was not compared with MuJoCo; MuJoCo is not installed where the fake gate runs",
            "no physical Go2 is modelled and nothing was validated against the hardware",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend that ``backends`` does not name (``sim``) leaves ``native`` None, so MujocoBridge
    #: imports the pinned ``mujoco`` library (sim.lock.json resolves mujoco==3.17.0) and steps the served
    #: go2_parkour_scene.xml with ``mujoco.mj_step``.  Every value cites the upstream line or the SDK bridge line
    #: that states it; where neither states it, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the served file is an MJCF model (go2_parkour_scene.xml:1); MujocoDriver hands it to the SDK's
            # MujocoBridge, which loads it with mujoco.MjModel.from_xml_path and MjData and advances it with
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:164-172 and :568); the upstream environment does the
            # same (go2_mujoco_env.py:215-216 and :873).
            "engine": "mujoco:go2_parkour_scene (mujoco.mj_step on training/envs/go2_parkour_scene.xml)",
            # F1: MuJoCo integrates the articulated rigid-body Go2 and its contacts.  The scene has inertial bodies
            # and joints (go2_parkour_scene.xml:23-161), a floor and obstacle geoms with contact parameters
            # (:8, :13, :17-20), and nineteen position actuators (:164-189); the upstream step calls mj_step four
            # times per policy step (go2_mujoco_env.py:871-873).  No actuator, sensor or noise model beyond the MJCF
            # is claimed, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The served sim backend is the SDK's MujocoBridge, not Go2MujocoEnv: reset is mj_resetData +
                # mj_forward (:526-527) and step is mj_step (:568), neither of which draws a random number.  The
                # bridge stores a configured seed as state metadata and its reset input is accepted only for the
                # class contract; the reset does not use it (:529, and the "MuJoCo reset has no seed control" check
                # at :690-691).  The upstream Go2MujocoEnv.reset(seed=...) path (:799-800) and its command,
                # domain-randomisation, push and reach draws (:591-593, :705-712, :725-726, :833, :657-663) are not
                # served, so a seed does not select a different trajectory here.  No replay/determinism test
                # established bit-identical MHS state hashes, and the bridge advertises determinism "none" for step
                # and reset (:444-460), so no exact or seeded claim is made.
                "kind": "none",
                "seed_control": "none",
                "notes": "the served sim backend is the SDK's MujocoBridge, not Go2MujocoEnv: its reset is "
                         "mj_resetData + mj_forward and its step is mj_step, and neither draws a random number "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529, :568). The bridge publishes a configured seed "
                         "as state metadata, and its reset accepts a seed only for the class contract without using "
                         "it (the SDK records that a MuJoCo reset has no seed control). The upstream "
                         "Go2MujocoEnv.reset(seed=...) path that seeds self.np_random (go2_mujoco_env.py:799-800) "
                         "and its command, domain-randomisation, push and reach draws (go2_mujoco_env.py:591-593, "
                         ":705-712, :725-726, :833, :657-663) are not served, so a seed does not select a different "
                         "trajectory here. No replay or determinism test established bit-identical MHS state hashes, "
                         "and the bridge advertises determinism 'none' for step and reset, so no exact or seeded "
                         "claim is made.",
            },
            # The served bridge reads model.opt.timestep from the scene's <option timestep="0.005">
            # (go2_parkour_scene.xml:4) and publishes 5 ms (MHS/sdk/src/mhs/bridge/mujoco.py:180-181, :496).  The
            # upstream environment independently sets the same value from SIM_DT=0.005 s (go2_mujoco_env.py:78,
            # :217); CTRL_DECIMATION is 4 (:79) and CTRL_DT is SIM_DT * CTRL_DECIMATION (:80), so the upstream
            # control period is 20 ms while the physics timestep named here is 5 ms (FID-015).
            "timestep_ms": 5.0,
            # The upstream step calls mj_step synchronously and never sleeps; only render_mode human blocks
            # (go2_mujoco_env.py:871-873 and :892-893).  The SDK bridge does not pace either (mujoco.py:564-570),
            # so 0.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; there is no background clock
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-570; go2_mujoco_env.py:871-873).
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward, restoring the full model defaults
            # (MHS/sdk/src/mhs/bridge/mujoco.py:524-529).  The upstream environment reset also calls mj_resetData
            # (:824) and mj_forward (:836) before its randomisation.
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState/mj_stateSize,
            # so the bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-615, :785-810).  The
            # clone states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the served bridge integrates the MJCF and its contacts with mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:568; go2_parkour_scene.xml:8, :13, :17-20). The upstream "
                "Go2MujocoEnv observation (76 values, go2_mujoco_env.py:70), reward, curriculum, domain randomisation "
                "(:705-712), push (:717-727) and rendering (:908-917) are not part of the cap.world.* contract served "
                "here, which exposes only the raw ctrl and the bridge's time/qpos/qvel state (mujoco.py:446-462, "
                ":475-478); no observation noise model is served, so F2 is not claimed",
                "the served model is the card's models[0], training/envs/go2_parkour_scene.xml, while the upstream "
                "entry class loads training/envs/go2_scene.xml (go2_mujoco_env.py:11); both carry the same robot, arm "
                "and actuator block, but the flat training scene is not served",
                "the parkour hurdles and platforms are parked at z -5 in the file (go2_parkour_scene.xml:15-20) and "
                "Go2MujocoParkourEnv rewrites their position and size at reset (go2_mujoco_parkour_env.py:25, "
                ":66-71, :85-134); this driver serves the file as written and does not run that environment reset, "
                "so the terrain is not rewritten",
                "the served reset is the bridge's mj_resetData + mj_forward on the model, not Go2MujocoEnv.reset "
                "(go2_mujoco_env.py:799-860): the upstream curriculum update (:802-823), command/gait/reach sampling "
                "(:816-840), domain randomisation (:825, :705-712), leg-joint noise (:833), ctrl defaults (:835) and "
                "initial pose (:827-834) are not applied. The served reset also ignores its seed input (the bridge "
                "has no seed control), so the upstream seeded draws are absent and the served determinism is 'none', "
                "not the upstream environment's seeded trajectory",
                "timestep_ms 5.0 is the served scene's <option timestep=\"0.005\"> (go2_parkour_scene.xml:4), which "
                "the bridge reads from model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181, :496); the "
                "upstream environment independently sets the same value from SIM_DT=0.005 s (go2_mujoco_env.py:78, "
                ":217). Upstream applies one action for CTRL_DECIMATION=4 physics steps, a 20 ms control period "
                "(go2_mujoco_env.py:79-80 and :871-873); this driver's step takes an explicit ticks count and runs one "
                "mj_step per tick, so the caller chooses the control period",
                "no wall-clock pacing: realtime_factor 0; the served step runs mj_step synchronously "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-570) and upstream only the human renderer blocks "
                "(go2_mujoco_env.py:892-893)",
                "snapshot/restore is the SDK bridge's MuJoCo integration-state codec "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:608-615, :785-810), not a model feature; it does not certify "
                "callbacks, plugins, RNG or hardware fidelity",
                "actuator and contact fidelity are the model file's, not a calibrated model: the nineteen position "
                "actuators are ideal PD targets with the kp/kv values and ctrlrange written in "
                "go2_parkour_scene.xml:164-189, with no torque limit, actuator delay, backlash or noise, and the "
                "contact model uses the file's condim/friction values (go2_parkour_scene.xml:8, :13, :17-20, :44, "
                ":66, :88, :110) without contact-parameter calibration; neither was validated against a physical Go2",
                "no physical Go2 is modelled or was compared with this simulation, and no validation metric exists, "
                "so F3 is not claimed",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
