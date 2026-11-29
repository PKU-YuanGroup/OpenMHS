"""OpenMHS driver for gh.hshi74/toddlerbot: the ToddlerBot 2XC MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's ``models[0]``, the MJCF scene
``toddlerbot/descriptions/toddlerbot_2xc/scene.xml``, and the bridge derives the whole contract from the model it
loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [nu numbers]}}``; each ``ctrl`` element is checked against
the model's per-actuator ``actuator_ctrlrange`` before it is written to ``data.ctrl`` and ``mj_step`` runs ``ticks``
times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is
the bridge's ``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms`` and ``seed``.

The card's entry symbols are MJX training environments (the first is ``CartwheelEnv``, ``cartwheel_env.py:18``); this
package serves the raw MuJoCo scene those environments are built from, not the JAX environment, its motion reference,
its observation, reward or episode logic.  The device is simulated (R0): there is no hardware backend, no e-stop path
to a machine and no operator-required limit.  The model file is the system of record for the control envelope.

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same scene and its included robot model for the free joint, the hinge joints, the actuator
count, the control range and the option time step, but its integration is a placeholder, not MuJoCo's physics.  The
class-level ``fidelity`` is that stand-in's own F0 contract and its ``gaps`` list every difference.  A backend name
that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same file; its own complete
contract is ``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco==3.3.4`` stepping the scene with
``mujoco.mj_step``), with each value citing the upstream line, the SDK MuJoCo bridge or the sim lock that states it and
the gaps saying where the clone states nothing.  That path was not run where the gate runs.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "toddlerbot/descriptions/toddlerbot_2xc/scene.xml"
ROBOT = "toddlerbot/descriptions/toddlerbot_2xc/toddlerbot_2xc.xml"
ENV = "toddlerbot/locomotion/mjx_env.py"
CARTWHEEL = "toddlerbot/locomotion/cartwheel_env.py"
CONFIG = "toddlerbot/locomotion/mjx_config.py"

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/hshi74/toddlerbot/" + SCENE


class ToddlerBot2XC(MujocoDriver):
    device_id = "toddlerbot_2xc"
    model_path = MODEL_PATH
    native = "toddlerbot.locomotion.cartwheel_env:CartwheelEnv"
    backends = {"fake": FakeMujoco}
    display_name = "ToddlerBot 2XC scene (MuJoCo)"
    vendor, model = "Haochen Shi", "ToddlerBot 2XC"
    tags = ["humanoid", "locomotion", "mujoco", "simulation", "toddlerbot", "world", "scene"]
    facts = [
        Fact("ToddlerBot is a low-cost, open-source humanoid robot platform built for scalable policy learning and "
             "research in robotics and AI", source="vendor_doc", ref="README.md:12"),
        Fact("The upstream package is fully pip-installable on Python 3.10 or newer", source="vendor_doc",
             ref="README.md:16"),
        Fact("The upstream requires Python 3.10 or newer", source="vendor_doc", ref="pyproject.toml:14"),
        Fact("The upstream pins mujoco 3.3.4 and mujoco-mjx 3.3.4", source="vendor_doc",
             ref="pyproject.toml:36-37"),
        Fact("The card's primary scene is the MJCF model toddlerbot_2xc_scene and includes the robot model "
             "toddlerbot_2xc.xml", source="upstream_code", ref=f"{SCENE}:2-3"),
        Fact("The scene sets a statistic center and extent for the camera and adds a floor plane, four trackcom "
             "cameras and explicit floor contact pairs for the torso, head, pelvis and limb collision geoms",
             source="upstream_code", ref=f"{SCENE}:4-50"),
        Fact("The robot model compiles in radians with the mesh directory assets and autolimits enabled",
             source="upstream_code", ref=f"{ROBOT}:3"),
        Fact("The main default class sets the motor ctrlrange to -10 10", source="upstream_code",
             ref=f"{ROBOT}:31"),
        Fact("The actuator block declares 30 motors, from neck_yaw_drive through right_wrist_roll, one per actuated "
             "joint, and none of them overrides the main default class", source="upstream_code",
             ref=f"{ROBOT}:562-593"),
        Fact("The torso body carries the free joint torso_freejoint, so the robot base is not actuated",
             source="upstream_code", ref=f"{ROBOT}:34-35"),
        Fact("The environment base class is MJXEnv, a brax PipelineEnv subclass", source="upstream_code",
             ref=f"{ENV}:315"),
        Fact("The environment loads its MJCF with brax.io.mjcf and replaces the model's opt.timestep and opt.solver "
             "with cfg.sim.timestep and cfg.sim.solver", source="upstream_code", ref=f"{ENV}:484-491"),
        Fact("The card's first entry symbol is CartwheelEnv, registered with env_name cartwheel",
             source="upstream_code", ref=f"{CARTWHEEL}:18"),
        Fact("The cartwheel environment samples a zero command because the motion reference supplies the motion",
             source="upstream_code", ref=f"{CARTWHEEL}:44-48"),
        Fact("The default simulation config sets a 0.005 s time step and the Newton solver", source="upstream_code",
             ref=f"{CONFIG}:21-22"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder joint motion)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order joint update for the same reset and ctrl sequence; "
                     "fake.py draws no random numbers, and the bridge's reset restores the zeroed data with no "
                     "seed, so a run repeats exactly. That repeatability is the placeholder in fake.py, not "
                     "MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_DEFAULT`: a placeholder copy of MuJoCo's library default (2 ms), used because the
        # scene and its included robot model set no <option timestep> (scene.xml:2-3, toddlerbot_2xc.xml:2-3).
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated hinge at a placeholder velocity proportional to its control value and models no "
            "inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, contacts and "
            "actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh, texture or height field and resolves no contact, equality, tendon or "
            "sensor; the scene's floor contact pairs (scene.xml:24-51) and the robot model's equality constraints "
            "(toddlerbot_2xc.xml:594 and below) are not applied",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_DEFAULT); the scene and its included robot model set no <option timestep> "
            "(scene.xml:2-3, toddlerbot_2xc.xml:2-3), so no upstream line states it",
            "the upstream MJXEnv training environment (cartwheel_env.py:18) is not exposed: its motion reference, "
            "command sampling, observation, reward, domain randomization and episode terms remain upstream, and "
            "this package serves the raw cap.world.step.v1/cap.world.reset.v1 contract of the scene",
            "the upstream environment overrides opt.timestep with cfg.sim.timestep = 0.005 s (mjx_config.py:21, "
            "mjx_env.py:486-488) and runs cfg.action.n_frames = 4 physics frames per environment step "
            "(mjx_config.py:106, mjx_env.py:490); this package loads the scene file as it is, so the stand-in's "
            "placeholder 2 ms step is not that control period",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no physical ToddlerBot is modelled by this package and nothing was validated against hardware; the "
            "fake was not compared with MuJoCo or with the sim backend",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the card's scene with ``mujoco.mj_step``.
    #: Each value cites the line that states it: the upstream clone where it does, and the SDK bridge or the sim
    #: lock for behavior the clone leaves to the engine; where the clone states nothing, the gaps say so.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: scene.xml:2 is <mujoco model="toddlerbot_2xc_scene"> and line 3
            # includes toddlerbot_2xc.xml; pyproject.toml:36-37 and sim.lock.json:148-149 pin mujoco 3.3.4.
            # The served path is the SDK MujocoBridge, which loads the scene with MjModel.from_xml_path and calls
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:160-181, :546-568).  The clone's own MuJoCoSim
            # (toddlerbot/sim/mujoco_sim.py:467-479) is not constructed by this package.
            "engine": "mujoco:toddlerbot_2xc_scene (mujoco 3.3.4, mujoco.mj_step)",
            # F1: a rigid-body MJCF whose explicit floor contact pairs (scene.xml:24-51) and self-contact pairs
            # (toddlerbot_2xc.xml:625-691) are compiled with 30 motor actuators (toddlerbot_2xc.xml:562-593).
            # Not F2: neither file declares a <sensor> or a noise model (searched scene.xml:1-51 and
            # toddlerbot_2xc.xml:1-696).
            "fidelity_level": "F1",
            "determinism": {
                # The served raw scene declares no random state and the bridge publishes determinism none
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-462); its reset takes no seed and restores the model
                # defaults (MHS/sdk/src/mhs/bridge/mujoco.py:513-529).  The upstream training environment resets
                # from a JAX rng (mjx_env.py:837-871) derived from train_cfg.seed (ppo_config.py:46,
                # train_mjx.py:830), but that environment is not served (see gaps).
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned MJCF states no determinism or seed claim for the raw scene this package "
                         "serves; the bridge publishes determinism none and its reset restores the model defaults "
                         "with mj_resetData and mj_forward without using the reset seed (MHS/sdk/src/mhs/bridge/"
                         "mujoco.py:444-462, :513-529), so no seed selects or changes a trajectory",
            },
            # The pinned MJCF sets no <option timestep>: scene.xml:1-51 and its included robot model
            # toddlerbot_2xc.xml:1-696 (searched) have no <option>, so the bridge reads the pinned mujoco
            # 3.3.4 (sim.lock.json:148-149) library default 0.002 s from model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:180-181).  The clone's MuJoCoSim would set opt.timestep to its
            # own dt default 0.001 s (toddlerbot/sim/mujoco_sim.py:38, :86), and the training environment would
            # set 0.005 s with four frames per step (mjx_config.py:21, :106; mjx_env.py:486-490), but this
            # package constructs neither and loads the scene as it is (see gaps).
            "timestep_ms": 2.0,
            # The served bridge calls mj_step as fast as the caller steps and does not sleep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); simulated seconds per wall-clock second are not
            # modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the
            # full model defaults (qpos, qvel, ctrl, time), not the home keyframe the included robot model
            # declares at toddlerbot_2xc.xml:692-696.
            "reset": "full",
            # The pinned mujoco (sim.lock.json:148-149 resolves mujoco==3.3.4) provides mj_getState/mj_setState,
            # so the bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812).
            # The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the explicit floor pairs (scene.xml:24-51) and the robot's "
                "self-contact pairs (toddlerbot_2xc.xml:625-691) and 30 motors (toddlerbot_2xc.xml:562-593) are "
                "the MJCF's, and step is mujoco.mj_step; neither file declares a <sensor> or a noise model "
                "(searched scene.xml:1-51 and toddlerbot_2xc.xml:1-696), so F2 is not claimed",
                "the model states joint damping, armature and frictionloss (toddlerbot_2xc.xml:6, :14, :17, :20, "
                ":23, :26, :29, :116), the torso inertia (:36-37), the ctrlrange (:31) and the 30 motors "
                "(:562-593), but contact friction, solref and solimp are MuJoCo defaults: the collision class "
                "(:10-11) and the collision geoms (e.g. :40-42, :72) state none, and the scene's floor sets only "
                "condim=3 (scene.xml:16).  None of these was compared with a physical ToddlerBot, and no physical "
                "device was measured",
                "the pinned MJCF does not state the timestep: scene.xml:1-51 and toddlerbot_2xc.xml:1-696 "
                "(searched) have no <option timestep>, so the 2 ms is the pinned mujoco 3.3.4 library default "
                "that the bridge reads from model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181; "
                "sim.lock.json:148-149), not a line of the clone.  The clone's MuJoCoSim would set dt=0.001 s "
                "(mujoco_sim.py:38, :86) and 20 frames per control step (:37, :66, :467-479); the training "
                "environment sets 0.005 s (mjx_config.py:21) and four frames per environment step "
                "(mjx_config.py:106; mjx_env.py:486-490) for a 0.02 s control period.  This package constructs "
                "neither and applies none of that",
                "the upstream MJXEnv training environment (mjx_env.py:315; cartwheel_env.py:18) is not exposed: "
                "its motion reference, command sampling, observation, reward, domain randomization and episode "
                "terms remain upstream, including the JAX rng it splits in reset (mjx_env.py:837-871) from "
                "train_cfg.seed (ppo_config.py:46, train_mjx.py:830); this package serves the raw "
                "cap.world.step.v1/cap.world.reset.v1 contract",
                "the pinned MJCF states no determinism or seed claim for the served raw scene; the bridge "
                "publishes determinism none and its reset takes no seed (MHS/sdk/src/mhs/bridge/mujoco.py:444-462, "
                ":513-529), and neither the scene nor its included robot model declares random state (searched "
                "scene.xml:1-51 and toddlerbot_2xc.xml:1-696), so the seed neither selects nor changes a "
                "trajectory and no seeded replay is claimed",
                "no wall-clock pacing: realtime_factor 0; the served bridge calls mj_step as fast as the caller "
                "steps and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-568).  The clone's own MuJoCoSim "
                "has a step loop (mujoco_sim.py:467-479) but is not constructed here",
                "snapshot/restore is the SDK bridge's integration-state codec (sim.lock.json:148-149 resolves "
                "mujoco==3.3.4; MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812), not a model feature; it "
                "does not certify callbacks, plugins, RNG or hardware fidelity",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator",
            ],
        },
    }
