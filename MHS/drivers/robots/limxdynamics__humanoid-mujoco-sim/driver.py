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
    #: The real simulator's complete contract, served by the real ``mujoco`` module.  Each value cites the pinned
    #: upstream: MuJoCo loads and steps the model (simulator.py:10, :25, :84); the step is model.opt.timestep
    #: (simulator.py:45), which the HU_D03_03 MJCF sets to 0.001 s (humanoid-description/HU_D03_description/xml/
    #: HU_D03_03.xml:16).  The upstream has no seed argument or seeding call (simulator.py:20-26, :186-237).  Its
    #: own loop steps once per iteration, paces with Rate(self.fps) where fps = 1/model.opt.timestep, and syncs the
    #: viewer every 20 frames (simulator.py:45-46, :79-84, :134-139); the served sim backend is the bridge, which
    #: advances only on step and does not sleep, hence realtime_factor 0 and clock lockstep.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:HU_D03_03",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The upstream takes no seed and calls no seeding function: it creates MjData from the "
                         "model defaults (simulator.py:20-26) and its entry point has no seed argument "
                         "(simulator.py:186-237). cap.world.reset.v1 restores the model defaults with mj_resetData "
                         "and takes no seed. The MuJoCo bridge reports determinism 'none'; a state API does not "
                         "establish callback, plugin or RNG completeness.",
            },
            #: 0.001 s: humanoid-description/HU_D03_description/xml/HU_D03_03.xml:16, read as model.opt.timestep at
            #: simulator.py:45.  One tick is one mujoco.mj_step (simulator.py:84), with no frame skip.
            "timestep_ms": 1.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: the model's floor, inertials, friction, joint limits and "
                "equality constraints are MuJoCo's, but no actuator, sensor or noise dynamics are claimed beyond the "
                "direct motor controls; the MJCF leaves the sensornoise flag commented out "
                "(humanoid-description/HU_D03_description/xml/HU_D03_03.xml:17-19)",
                "the served sim backend is the MuJoCo engine over the model, not the upstream viewer loop: the "
                "upstream calls one mj_step per iteration and sleeps at Rate(self.fps) with fps = "
                "1/model.opt.timestep (simulator.py:45-46, :79-84, :139), so its own loop is wall-clock paced at 1x; "
                "the bridge advances only on cap.world.step.v1 and does not pace (realtime_factor 0, clock lockstep)",
                "the upstream exchanges RobotCmd, RobotState and ImuData with the LimX SDK and computes ctrl as "
                "Kp * (q_cmd - q) + Kd * (dq_cmd - dq) + tau (simulator.py:69, :105-115, :132); this driver exposes "
                "only the MuJoCo ctrl vector and integration state, not that topic layer, so the served control is "
                "raw ctrl",
                "the upstream viewer, the kinematic_projection helper and the virtual joystick are not part of this "
                "driver; it has no rendering (simulator.py:41-43, :134-136, :141-184)",
                "the upstream states no reset: MjData is created once from the model defaults (simulator.py:26); the "
                "served reset restores those defaults with mj_resetData + mj_forward",
                "snapshot and restore are served by the MuJoCo bridge (mj_getState/mj_setState integration profile), "
                "not by an upstream method",
                "the upstream states no seed control: its constructor and entry point take no seed "
                "(simulator.py:20-26, :186-237), so determinism is 'none' and a seed does not select a trajectory",
                "the card's other model, HU_D04_01, is not served; this package serves models[0] only",
                "no physical robot is modelled and nothing was validated against the HU_D03 hardware; F3 is not "
                "claimed",
            ],
        },
    }
