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
``mujoco.mj_step``), with each value citing a line of the clone at the pinned commit.  That path was not run where the
gate runs.  This package is model-authored and unreviewed: it is checked on the fake backend only.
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
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same scene with ``mujoco.mj_step``.  Each
    #: value cites the upstream line that states it; where the clone states nothing, the gaps say so rather than
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: scene.xml:1-3 is <mujoco model="toddlerbot_2xc_scene"> including
            # toddlerbot_2xc.xml, and pyproject.toml:36-37 pins mujoco 3.3.4.  The clone has no controller or step
            # loop for the raw scene; the SDK bridge supplies the step, mujoco.mj_step.
            "engine": "mujoco:toddlerbot_2xc_scene (mujoco 3.3.4, mujoco.mj_step)",
            # F1: a rigid-body MJCF whose collision geoms meet the scene's floor (scene.xml:24-51), with 30 motor
            # actuators (toddlerbot_2xc.xml:562-593).  Not F2: the model declares no sensor or noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The served raw scene has no random state.  The upstream training environment receives a JAX rng
                # (mjx_env.py:837) split in reset (mjx_env.py:848-871) from train_cfg.seed (ppo_config.py:46,
                # train_mjx.py:830), but that environment is not served and the bridge reset does not use the seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism or seed claim for the raw scene this package serves; "
                         "MuJoCo repeats a run from one state only for a fixed build, model and options, which "
                         "the clone does not state. The upstream training environment resets from a JAX rng "
                         "(mjx_env.py:837-871) derived from train_cfg.seed (ppo_config.py:46, train_mjx.py:830), "
                         "but that environment and its domain randomization are not exposed: the bridge's reset "
                         "restores the model defaults with mj_resetData and does not use the seed input",
            },
            # scene.xml and its included robot model set no <option timestep> (scene.xml:2-3), so MuJoCo compiles
            # its library default 0.002 s.  The clone does not state the number (see gaps).  The upstream training
            # config states 0.005 s (mjx_config.py:21) and overrides opt.timestep with it (mjx_env.py:486-488),
            # but this package loads the raw scene and does not apply that override.
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing for the raw scene; the SDK bridge calls mj_step as fast as the
            # caller steps and does not sleep, so simulated seconds per wall-clock second are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the full model defaults (qpos, qvel, ctrl, time),
            # not a keyframe; the scene sets no keyframe.
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.3.4) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION.  The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and the 30 motors are the MJCF's (scene.xml:24-51; "
                "toddlerbot_2xc.xml:562-593) and step is mujoco.mj_step; no sensor or noise model is declared, "
                "so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(toddlerbot_2xc.xml:5-6, :31, :36-37, :562-593) and were not compared with a physical ToddlerBot; no "
                "physical device was measured",
                "the clone states no timestep for the raw scene: scene.xml and its included robot model set no "
                "<option timestep> (scene.xml:2-3), so the declared 2 ms is MuJoCo's library default, not an "
                "upstream value. The upstream training config sets 0.005 s (mjx_config.py:21), runs 4 frames per "
                "environment step (mjx_config.py:106) for a 0.02 s control period, and overrides opt.timestep "
                "(mjx_env.py:486-490); this package loads the scene as it is and applies none of that",
                "the upstream MJXEnv training environment (cartwheel_env.py:18) is not exposed: its motion "
                "reference, command sampling, observation, reward, domain randomization and episode terms remain "
                "upstream, and this package serves the raw cap.world.step.v1/cap.world.reset.v1 contract",
                "the clone states no determinism or seed claim for the served raw scene; the upstream training "
                "environment seeds a JAX rng from train_cfg.seed (ppo_config.py:46, train_mjx.py:830) and splits "
                "it in reset (mjx_env.py:837-871), but the bridge reset does not use the seed input and the scene "
                "declares no random state, so no seed reproduces or selects a trajectory",
                "no wall-clock pacing: realtime_factor 0, and the clone has no step loop or timing statement for "
                "the raw scene",
                "snapshot/restore is the SDK bridge's integration-state codec (sim.lock.json resolves "
                "mujoco==3.3.4), not a model feature; it does not certify callbacks, plugins, RNG or hardware "
                "fidelity",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator",
            ],
        },
    }
