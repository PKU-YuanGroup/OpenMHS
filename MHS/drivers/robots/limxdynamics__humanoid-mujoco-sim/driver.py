"""OpenMHS driver for gh.limxdynamics/humanoid-mujoco-sim: the LimX HU_D03 humanoid MJCF as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model (``models[0]``,
``humanoid-description/HU_D03_description/xml/HU_D03_03.xml``) and the bridge derives the whole contract from the
model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked
against the model's ``actuator_ctrlrange`` (one element per motor actuator) before it is written to ``data.ctrl``,
then ``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` +
``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``,
``tick``, ``timestep_ms``, ``seed``).  The device is simulated (R0): there is no hardware backend and no
operator-required limit; the model's control ranges are derived from the MJCF file itself.

The upstream repository is a MuJoCo viewer around the LimX low-level SDK: ``simulator.py`` loads an MJCF by robot
type, steps it, receives ``RobotCmd`` from the SDK and publishes ``RobotState``/``ImuData`` back (README.md:5,
simulator.py:25-26, :69, :84, :132).  This package serves the MuJoCo model, not the SDK topic layer.

The model file is read from the read-only clone at the pinned commit (it is never copied into this package and never
imported).  The card's model files live in the ``humanoid-description`` submodule, which the pinned superproject
commit records as a gitlink (``git ls-tree`` shows ``160000 commit``), so no Fact cites a line inside it: gate G4
reads the superproject tree and would report REF_MISSING.  The driver still loads the model from the checkout path.
Every Fact below cites a line of the superproject at commit
``4a1f297725660172e590a239020cc08fb3798aa3``.

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same model file for the actuator count, the control ranges and the joint dimensions, but its
integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's F0 contract.  A
backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same model
file; ``fidelity_by_backend["sim"]`` is the real engine's F1 contract.  The fake and the sim backend are different
implementations, so an agent can tell the stand-in from the simulator in the manifest.  This package is model-authored
and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "humanoid-description/HU_D03_description/xml/HU_D03_03.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/limxdynamics/humanoid-mujoco-sim/" + MODEL


class LimxHumanoid(MujocoDriver):
    device_id = "limx-hu-d03"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "LimX HU_D03 humanoid (MuJoCo simulation)"
    vendor, model = "LimX Dynamics", "HU_D03_03"
    tags = ["limx", "hu-d03", "humanoid", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The repository is a MuJoCo simulation environment for LimX humanoid robots (HU_D03, HU_D04) used to "
             "visualize models, test motion controllers and validate RL policies before deploying to hardware",
             source="vendor_doc", ref="README.md:5"),
        Fact("The prerequisites are Linux x86_64; the bundled prebuild/kinematic_projection helper is x86_64-only "
             "and simulation functionality is limited on aarch64", source="vendor_doc", ref="README.md:12-14"),
        Fact("The README installs the LimX motion control SDK wheel from limxsdk-lowlevel/python3/amd64",
             source="vendor_doc", ref="README.md:27"),
        Fact("The available models are HU_D03_03 and HU_D04_01", source="vendor_doc", ref="README.md:32"),
        Fact("The upstream loads the model with mujoco.MjModel.from_xml_path(asset_path) and creates MjData from it",
             source="upstream_code", ref="simulator.py:25-26"),
        Fact("The upstream takes the actuator count from model.nu and the joint count from model.njnt",
             source="upstream_code", ref="simulator.py:29-32"),
        Fact("The upstream takes the integration step from model.opt.timestep", source="upstream_code",
             ref="simulator.py:45"),
        Fact("The upstream subscribes its simulation-side callback with robot.subscribeRobotCmdForSim",
             source="upstream_code", ref="simulator.py:69"),
        Fact("The simulation loop calls mujoco.mj_step(model, data) on every iteration", source="upstream_code",
             ref="simulator.py:84"),
        Fact("For the non-floating-base branch the upstream computes data.ctrl from the received RobotCmd as "
             "Kp * (q_cmd - q) + Kd * (dq_cmd - dq) + tau", source="upstream_code", ref="simulator.py:105-115"),
        Fact("The upstream publishes the robot state to the LimX SDK with publishRobotStateForSim",
             source="upstream_code", ref="simulator.py:132"),
        Fact("The upstream initializes the LimX SDK robot with robot.init(robot_ip) before starting the simulation",
             source="upstream_code", ref="simulator.py:218"),
        Fact("The upstream selects the model from the ROBOT_TYPE environment variable and passes it to "
             "SimulatorMujoco", source="upstream_code", ref="simulator.py:229-236"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (the gate serves this backend).  The stand-in in fake.py is not MuJoCo and its
    #: integration is a placeholder, so the level is F0 (driver-authoring.md, the fidelity_by_backend paragraph;
    #: 05-fidelity.md FID-002 and FID-041).  The real simulator's contract is ``fidelity_by_backend["sim"]`` and
    #: does not inherit these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (placeholder integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "The stand-in makes no random draw, but its placeholder motion is not the engine's physics and "
                     "it has no seed control; cap.world.reset.v1 restores its defaults without using the reset seed.",
        },
        #: 1.0 ms copies the MJCF option timestep 0.001 s (humanoid-description/HU_D03_description/xml/HU_D03_03.xml:16,
        #: which simulator.py:45 reads as model.opt.timestep).  The stand-in steps that value (fake.py:195-204).
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo: it reads the "
            "model file for the actuator control ranges and the qpos/qvel dimensions but integrates a placeholder "
            "velocity proportional to each control value, so trajectories, contacts, friction and actuator dynamics "
            "are not MuJoCo's",
            "no mesh or texture of the model's asset directory is loaded by the stand-in and no contact, equality, "
            "tendon or actuator constraint of the model is resolved; the free base is not integrated",
            "the stand-in has no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile: time, qpos, qvel, ctrl and actuator activation are restored, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0, so ticks advance simulated time by timestep_ms only",
            "MuJoCo itself was not importable where the fake gate ran, so no fake trajectory was compared with the "
            "real engine",
            "the upstream simulator exchanges RobotCmd, RobotState and ImuData with the LimX SDK (simulator.py:69, "
            ":132); this package exposes only the MuJoCo ctrl vector and integration state, not that topic layer",
            "the upstream viewer, the kinematic_projection helper and the virtual joystick are not part of this "
            "driver; it has no rendering",
            "no physical robot is modelled and nothing was validated against the HU_D03 hardware",
        ],
    }
    #: The real simulator's complete contract, served by the real ``mujoco`` module.  The upstream citations establish
    #: the model and its step: MuJoCo loads and steps the model (simulator.py:25, :84); the step is
    #: model.opt.timestep (simulator.py:45), which the HU_D03_03 MJCF sets to 0.001 s
    #: (humanoid-description/HU_D03_description/xml/HU_D03_03.xml:16); the upstream has no seed argument or seeding
    #: call (simulator.py:20-26, :186-237) and no reset, snapshot or restore method (simulator.py:20-26, :79-139).
    #: The served bridge owns the rest: it reads model.opt.timestep
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:179-181), runs one mj_step per tick (bridge/mujoco.py:564-569), resets with
    #: mj_resetData + mj_forward (bridge/mujoco.py:522-529), publishes determinism 'none' (bridge/mujoco.py:444-445;
    #: driver/families.py:2188), snapshots with mj_getState/mj_setState (bridge/mujoco.py:606-617, :635-637,
    #: :785-812), and advances only on cap.world.step.v1 without sleeping, hence realtime_factor 0 and clock
    #: lockstep (bridge/mujoco.py:546-570; driver/families.py:2190-2191).  Its own upstream loop steps once per
    #: iteration, paces with Rate(self.fps) where fps = 1/model.opt.timestep, and syncs the viewer every 20 frames
    #: (simulator.py:45-46, :79-84, :134-139).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:HU_D03_03",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The upstream takes no seed and calls no seeding function: it creates MjData from the "
                         "model defaults (simulator.py:20-26) and its entry point has no seed argument "
                         "(simulator.py:186-237). The bridge's cap.world.reset.v1 restores the model defaults with "
                         "mj_resetData and does not use the reset seed (MHS/sdk/src/mhs/bridge/mujoco.py:522-529; "
                         "the seed input is accepted for the class contract and unused, driver/families.py:2100-2104), "
                         "and it publishes determinism 'none' (bridge/mujoco.py:444-445; driver/families.py:2188); "
                         "a state API does not establish callback, plugin or RNG completeness.",
            },
            #: 0.001 s: humanoid-description/HU_D03_description/xml/HU_D03_03.xml:16.  The bridge reads it as
            #: model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181), as the upstream does (simulator.py:45).
            #: One tick is one mujoco.mj_step in the bridge (bridge/mujoco.py:564-569), with no frame skip.
            "timestep_ms": 1.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                f"F1 rigid-body dynamics with contacts: the model's floor ({MODEL}:86), inertials ({MODEL}:91), "
                f"geom friction ({MODEL}:12), joint limits ({MODEL}:102-125) and equality constraints "
                f"({MODEL}:395-404) are MuJoCo's, and the actuators are direct <motor> torques ({MODEL}:406-443); "
                f"no actuator, sensor or noise dynamics are claimed: the model's sensors are ideal zero-noise IMU "
                f"and joint sensors ({MODEL}:445-525) that the bridge does not expose (the served state is "
                f"qpos/qvel/ctrl/time; MHS/sdk/src/mhs/bridge/mujoco.py:488-508), and the MJCF leaves the sensornoise "
                f"flag commented out ({MODEL}:17-19)",
                "the served sim backend is the MuJoCo engine over the model, not the upstream viewer loop: the "
                "upstream calls one mj_step per iteration and sleeps at Rate(self.fps) with fps = "
                "1/model.opt.timestep (simulator.py:45-46, :79-84, :139; the SDK rate limiter is "
                "limxsdk-lowlevel/include/limxsdk/ability/rate.h:29-64), so its own loop is wall-clock paced at 1x; "
                "the bridge advances only on cap.world.step.v1 and has no wall-clock pacing "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-570; driver/families.py:2190-2191), so realtime_factor 0 and "
                "clock lockstep",
                "the upstream exchanges RobotCmd, RobotState and ImuData with the LimX SDK (simulator.py:69, "
                ":87-102, :132) and computes ctrl as Kp * (q_cmd - q) + Kd * (dq_cmd - dq) + tau "
                "(simulator.py:105-115); this driver exposes only the MuJoCo ctrl vector and integration state, not "
                "that topic layer, so the served control is raw ctrl",
                "the upstream viewer, the kinematic_projection helper and the virtual joystick are not part of this "
                "driver; it has no rendering (simulator.py:41-43, :134-136, :141-184; the joystick is "
                "README.md:55-64)",
                "the upstream states no reset: MjData is created once from the model defaults (simulator.py:20-26) "
                "and the run loop has no reset call (simulator.py:79-139); the served reset restores those defaults "
                "with mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529)",
                "snapshot and restore are served by the MuJoCo bridge (mj_getState/mj_setState integration profile; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:18-22, :606-617, :785-812), not by an upstream method "
                "(simulator.py has none)",
                "the upstream states no seed control: its constructor and entry point take no seed "
                "(simulator.py:20-26, :186-237), the bridge publishes determinism 'none' and its reset does not use "
                "the reset seed (MHS/sdk/src/mhs/bridge/mujoco.py:444-445, :522-529; driver/families.py:2100-2104, "
                ":2188), so a seed does not select a trajectory",
                "the card's other model, HU_D04_01, is not served; this package serves models[0] only "
                "(task.json:35-38; driver.py:36)",
                "no physical robot is modelled and nothing was validated against the HU_D03 hardware; F3 is not "
                "claimed",
            ],
        },
    }
