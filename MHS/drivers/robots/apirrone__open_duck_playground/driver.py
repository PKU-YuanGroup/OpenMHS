"""OpenMHS driver for gh.apirrone/open_duck_playground: the Open Duck Mini V2 MuJoCo model.

A ``MujocoDriver`` is configuration only: ``model_path`` or ``model_xml`` names an MJCF scene of the read-only
clone and the MuJoCo bridge derives the contract from the loaded model.  ``cap.world.step.v1`` takes
``{ticks, action}`` with ``action.ctrl`` bounded per actuator by the model's ``actuator_ctrlrange``;
``cap.world.reset.v1`` restores the model defaults.  The device is simulated (R0): there is no hardware backend and no operator-required limit.

The card's first model is ``playground/open_duck_mini_v2/xmls/scene_rough_terrain_backlash.xml``, a scene that
includes the backlash variant of the Open Duck Mini V2 robot (14 position actuators).  MuJoCo is not installed
where the fake acceptance gate runs and package code never imports the clone, so the ``fake`` backend is this
package's own stand-in ``mujoco`` module (fake.py).  It reads the model file for the joint and actuator layout and
the inherited control ranges, but its integration is a placeholder and not MuJoCo's physics; the class-level
``fidelity`` is that stand-in's F0 contract and its ``gaps`` say so.  A backend name that ``backends`` does not
name (``sim``) is served by the real ``mujoco`` module through ``MujocoDriver.open_native``;
``fidelity_by_backend["sim"]`` is the real simulator's F1 contract.

The upstream never loads this scene by path: it passes the scene text to ``MjModel.from_xml_string`` with an asset
map (``mujoco_infer_base.py:10-11``, ``base.py:31-38``).  A path load prefixes the included robot's
``meshdir="assets"`` to the scene's ``assets/hfield.png`` and looks for ``assets/assets/hfield.png``.  The sim path
therefore hands the same scene to the bridge as ``model_xml``, with the include, mesh directory and height field
made absolute; the physics, observations and rewards are the upstream scene's, only the file lookups differ.

Every Fact cites a line of the clone at commit b9be205ac64488c23504ca42e5ec790337adeec3.  This package is
model-authored and unreviewed.
"""

from pathlib import Path

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0] and its included robot, as the clone names them.
MODEL = "playground/open_duck_mini_v2/xmls/scene_rough_terrain_backlash.xml"
SCENE = "playground/open_duck_mini_v2/xmls/scene_rough_terrain_backlash.xml"
ROBOT = "playground/open_duck_mini_v2/xmls/open_duck_mini_v2_backlash.xml"
README = "README.md"
INFER = "playground/open_duck_mini_v2/mujoco_infer.py"

#: The read-only clone's scene, robot and asset directory, resolved as the other MuJoCo drivers resolve their models.
CLONE = (Path(__file__).resolve().parent / "../../../../robots/apirrone/open_duck_playground").resolve()
SCENE_PATH = CLONE / MODEL
ROBOT_PATH = CLONE / ROBOT
ASSET_DIR = SCENE_PATH.parent / "assets"
HFIELD_PATH = ASSET_DIR / "hfield.png"


def _model_xml() -> str:
    """The upstream scene with its include, mesh directory and height field made absolute.

    MuJoCo applies the included robot's ``meshdir="assets"`` to the scene's ``assets/hfield.png`` when the scene is
    loaded by path, so it looks for ``assets/assets/hfield.png``.  The upstream loads the scene text with an asset
    map instead (``mujoco_infer_base.py:10-11``); the bridge's ``from_xml_string`` has no asset map, so this keeps
    the same scene text and only makes the files it names absolute.  The physics and all values are unchanged.
    """

    text = SCENE_PATH.read_text()
    include = f'<include file="{Path(ROBOT).name}"/>'
    if include not in text:
        raise ValueError(f"{MODEL} no longer includes {Path(ROBOT).name}")
    text = text.replace(include, f'<include file="{ROBOT_PATH}"/>\n'
                                 f'  <compiler angle="radian" meshdir="{ASSET_DIR}"/>')
    hfield = 'file="assets/hfield.png"'
    if hfield not in text:
        raise ValueError(f"{MODEL} no longer names assets/hfield.png")
    return text.replace(hfield, f'file="{HFIELD_PATH}"')


MODEL_XML = _model_xml()


class OpenDuckMiniV2(MujocoDriver):
    device_id = "open-duck-mini-v2"
    #: The upstream scene text with absolute asset paths; the included ``meshdir="assets"`` is why the sim path does
    #: not use ``model_path`` (a path load would look for ``assets/assets/hfield.png``).
    model_xml = MODEL_XML
    backends = {"fake": FakeMujoco}
    display_name = "Open Duck Mini V2 (MuJoCo rough terrain, backlash)"
    vendor, model = "apirrone (Open Duck Playground)", "Open Duck Mini V2"
    tags = ["biped", "humanoid", "locomotion", "mujoco", "open-duck-mini", "robot", "simulation"]
    facts = [
        Fact("The package serves the card's first model, the MJCF scene "
             "playground/open_duck_mini_v2/xmls/scene_rough_terrain_backlash.xml, whose root element is "
             "'<mujoco model=\"Open Duck Mini V2 rough terrain scene\">' and which includes "
             "open_duck_mini_v2_backlash.xml", source="upstream_code", ref=f"{SCENE}:1-3"),
        Fact("The rough scene's floor is a geom of type hfield that uses the hfield asset assets/hfield.png with "
             "size '10 10 .01 0.1', and the floor geom's friction is 1.0", source="upstream_code",
             ref=f"{SCENE}:22-28"),
        Fact("The robot model's root element is '<mujoco model=\"open_duck_mini_v2\">'", source="upstream_code",
             ref=f"{ROBOT}:4"),
        Fact("The robot's compiler element declares angle 'radian' and meshdir 'assets'", source="upstream_code",
             ref=f"{ROBOT}:9"),
        Fact("The robot option sets iterations 1, ls_iterations 5 and eulerdamp disable, and it sets no timestep",
             source="upstream_code", ref=f"{ROBOT}:6-8"),
        Fact("The sts3215 default class sets joint damping 0.56, frictionloss 0.068 and armature 0.027",
             source="upstream_code", ref=f"{ROBOT}:49"),
        Fact("The sts3215 default class sets the position actuator kp 17.11, kv 0.0 and forcerange -3.23 3.23",
             source="upstream_code", ref=f"{ROBOT}:50"),
        Fact("The backlash default class limits its hinge range to -0.008726646259971648 to "
             "0.008726646259971648 rad, commented as plus or minus 0.5 degrees", source="upstream_code",
             ref=f"{ROBOT}:52-55"),
        Fact("The robot base body has the free joint floating_base", source="upstream_code", ref=f"{ROBOT}:59-61"),
        Fact("The model has 14 position actuators, one for each actuated hinge joint, and every one sets "
             "inheritrange 1 and class sts3215", source="upstream_code", ref=f"{ROBOT}:497-512"),
        Fact("The left_hip_yaw hinge joint has range -0.5235987755982979 to 0.5235987755982997 rad",
             source="upstream_code", ref=f"{ROBOT}:118"),
        Fact("The left_hip_roll hinge joint has range -0.4363323129985815 to 0.43633231299858327 rad",
             source="upstream_code", ref=f"{ROBOT}:137"),
        Fact("The left_hip_pitch hinge joint has range -1.2217304763960306 to 0.5235987755982988 rad",
             source="upstream_code", ref=f"{ROBOT}:153"),
        Fact("The left_knee hinge joint has range -1.5707963267948966 to 1.5707963267948966 rad",
             source="upstream_code", ref=f"{ROBOT}:178"),
        Fact("The left_ankle hinge joint has range -1.5707963267948957 to 1.5707963267948974 rad",
             source="upstream_code", ref=f"{ROBOT}:199"),
        Fact("The neck_pitch hinge joint has range -0.3490658503988437 to 1.1344640137963364 rad",
             source="upstream_code", ref=f"{ROBOT}:229"),
        Fact("The head_pitch hinge joint has range -0.7853981633974483 to 0.7853981633974483 rad",
             source="upstream_code", ref=f"{ROBOT}:246"),
        Fact("The head_yaw hinge joint has range -2.792526803190927 to 2.792526803190927 rad",
             source="upstream_code", ref=f"{ROBOT}:256"),
        Fact("The head_roll hinge joint has range -0.523598775598218 to 0.5235987755983796 rad",
             source="upstream_code", ref=f"{ROBOT}:272"),
        Fact("The right_hip_yaw hinge joint has range -0.523598775598297 to 0.5235987755983006 rad",
             source="upstream_code", ref=f"{ROBOT}:328"),
        Fact("The right_hip_roll hinge joint has range -0.4363323129985797 to 0.43633231299858505 rad",
             source="upstream_code", ref=f"{ROBOT}:346"),
        Fact("The right_hip_pitch hinge joint has range -0.5235987755982988 to 1.2217304763960306 rad",
             source="upstream_code", ref=f"{ROBOT}:362"),
        Fact("The right_knee hinge joint has range -1.5707963267948966 to 1.5707963267948966 rad",
             source="upstream_code", ref=f"{ROBOT}:387"),
        Fact("The right_ankle hinge joint has range -1.5707963267948957 to 1.5707963267948974 rad",
             source="upstream_code", ref=f"{ROBOT}:409"),
        Fact("The sensor block names gyro, local_linvel, accelerometer, upvector, forwardvector, global_linvel, "
             "global_angvel, position, orientation, the left and right foot velocities and positions, and the "
             "left and right foot upvectors", source="upstream_code", ref=f"{ROBOT}:26-42"),
        Fact("The rough scene defines a home keyframe with a qpos list and a ctrl list; the ctrl list has the 14 "
             "actuator targets", source="upstream_code", ref=f"{SCENE}:32-74"),
        Fact("The README documents MuJoCo inference for open_duck_mini_v2 with mujoco_infer.py", source="vendor_doc",
             ref=f"{README}:31-38"),
        Fact("The inference script's default model path is playground/open_duck_mini_v2/xmls/scene_flat_terrain.xml",
             source="upstream_code", ref=f"{INFER}:254-257"),
        Fact("The upstream loads the scene from its text with mujoco.MjModel.from_xml_string and an asset map, not "
             "from a filesystem path", source="upstream_code",
             ref="playground/open_duck_mini_v2/mujoco_infer_base.py:10-11"),
        Fact("base.get_assets collects the xmls directory and its assets subdirectory into that asset map",
             source="upstream_code", ref="playground/open_duck_mini_v2/base.py:31-38"),
    ]

    def _model_name(self) -> str | None:
        """The served scene as the clone names it, for the derived actuator_ctrlrange citation."""
        return MODEL

    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.
    #: The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or
    #: these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; fake.py "
                     "draws no random numbers, and the bridge's reset restores zeroed data with no seed, so a run "
                     "repeats exactly. That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms), used because the model's
        # <option> element sets no timestep (open_duck_mini_v2_backlash.xml:6-8).  The value is the stand-in's, not
        # a model statement.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and models "
            "no inertia, torque, gravity, force, contact, friction or actuator dynamics, so its trajectories, "
            "contacts and actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh, texture or hfield asset, so the rough terrain height field "
            "(scene_rough_terrain_backlash.xml:22-28) and all collision geometry are absent and no contact is "
            "resolved; the backlash joints of the robot model (open_duck_mini_v2_backlash.xml:52-55) are not "
            "integrated",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the model states no timestep (open_duck_mini_v2_backlash.xml:6-8), so no upstream line "
            "states it",
            "the stand-in reset zeroes the arrays; it does not set the scene's home keyframe qpos and ctrl "
            "(scene_rough_terrain_backlash.xml:32-74), and the stand-in snapshot is the bridge's checkpoint profile, "
            "not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step "
            "only",
            "no rendering is offered, no physical Open Duck Mini V2 robot is modelled, and the fake was not compared "
            "with MuJoCo or with the hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library, compiles the same ``model_xml`` and steps it with
    #: ``mujoco.mj_step``.  The bridge owns the load, reset, step and checkpoint calls; the clone owns the model and
    #: its inference loop, which this bridge does not run.  Each value cites the clone line that states the model
    #: fact or the bridge line that executes the served call; where the clone states nothing, the gaps say so
    #: rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The upstream steps the loaded model with mujoco.mj_step(self.model, self.data)
            # (mujoco_infer.py:170; MJInferBase steps at mujoco_infer_base.py:19).  The served bridge compiles the
            # same rough-terrain backlash scene with MjModel.from_xml_string and calls the same mujoco.mj_step per
            # tick (MHS/sdk/src/mhs/bridge/mujoco.py:166, :568).
            "engine": "mujoco:mujoco.mj_step on open_duck_mini_v2 rough terrain backlash",
            # F1: a rigid-body MJCF with a free-floating base (open_duck_mini_v2_backlash.xml:59-61), position
            # actuators with kp/kv/forcerange (open_duck_mini_v2_backlash.xml:49-50 and :497-512), and two foot
            # collision geoms (open_duck_mini_v2_backlash.xml:20-21, :209, :419) meeting an hfield floor with
            # friction 1.0 (scene_rough_terrain_backlash.xml:22-28).  Not F2: the actuator and sensor models are
            # only the MJCF's position servos and sensors (open_duck_mini_v2_backlash.xml:26-42), and the served
            # inference path adds no sensor noise model.
            "fidelity_level": "F1",
            "determinism": {
                # No seeding code in the served path: mujoco_infer.py:156-239 runs mj_step on the loaded model
                # without drawing a random number, and mujoco_infer_base.py:8-19 constructs the model and data
                # without a seed.  The bridge's reset accepts a class seed but calls mj_resetData without using
                # it, and its step path draws nothing (MHS/sdk/src/mhs/bridge/mujoco.py:445, :522-529, :546-570).
                # The RL environments joystick.py/standing.py use jax.random for their own reset noise, but they
                # are not this backend.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control or determinism claim for the MuJoCo inference path; "
                         "mujoco_infer.py:156-239 steps the loaded model without drawing a random number, and "
                         "mujoco_infer_base.py:8-19 constructs it without a seed. cap.world.reset.v1 accepts a seed "
                         "for the class contract but the bridge restores the model defaults with mj_resetData and "
                         "does not use it (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), so no seed selects or "
                         "replays a trajectory; no deterministic replay was tested.",
            },
            # mujoco_infer_base.py:15 sets sim_dt = 0.002 s and :17 assigns it to model.opt.timestep on the same
            # scene; :16 sets decimation = 10, so the upstream policy runs every 20 ms of simulated time.
            # timestep_ms names that physics step (2 ms), not the control period.  The served model_xml sets no
            # <option timestep> (open_duck_mini_v2_backlash.xml:6-8), so the bridge compiles MuJoCo's library
            # default 0.002 s too and reads it from model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:178-181; the derived fidelity at
            # MHS/sdk/src/mhs/driver/families.py:2178-2189 publishes the same value).
            "timestep_ms": 2.0,
            # The served bridge advances only on cap.world.step.v1 and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570).  The upstream inference loop does sleep the remaining
            # model timestep after each mj_step (mujoco_infer.py:235-239), but this backend does not run that
            # viewer/policy loop; realtime_factor 0 means the served simulator is not wall-clock paced.  See the
            # gap below.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the bridge has no internal clock
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), and the upstream loop also steps once per iteration
            # (mujoco_infer.py:165-170).  The MuJoCo family declares clock lockstep.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: full model defaults
            # (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), not the upstream's home keyframe initialization
            # (mujoco_infer_base.py:118-128, scene_rough_terrain_backlash.xml:32-74).
            "reset": "full",
            # sim.lock.json resolves mujoco==4.0.1, whose mj_getState/mj_setState the bridge's integration
            # checkpoint uses (MHS/sdk/src/mhs/bridge/mujoco.py:608-616, :785-812).  The model file states
            # nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the contacts, the hfield floor "
                "(scene_rough_terrain_backlash.xml:22-28), the free base (open_duck_mini_v2_backlash.xml:59-61), "
                "the position actuators (open_duck_mini_v2_backlash.xml:49-50 and :497-512) and the backlash "
                "joints (open_duck_mini_v2_backlash.xml:52-55) are the MJCF's; the actuator model is the MJCF's "
                "position servo (kp 17.11, kv 0.0, forcerange -3.23 3.23) and the sensors are the MJCF's "
                "(open_duck_mini_v2_backlash.xml:26-42); the served inference path adds no sensor noise model, "
                "so F2 is not claimed",
                "only the two foot collision geoms (open_duck_mini_v2_backlash.xml:20-21, :209, :419) collide "
                "with the hfield floor; every other robot geom is visual-only (contype 0, conaffinity 0, "
                "open_duck_mini_v2_backlash.xml:17-18), so body and arm collisions are not modelled and the two "
                "feet are the only robot collision pair",
                "the model declares gyro, accelerometer, upvector, foot position and velocity and related sensors "
                "(open_duck_mini_v2_backlash.xml:26-42), but the served bridge publishes only the integration state "
                "(time, qpos, qvel, ctrl, tick, timestep_ms, seed and a native checkpoint) and no sensor reading "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:475-507); the served inference path adds no sensor noise model",
                "the MJCF sets no timestep (open_duck_mini_v2_backlash.xml:6-8); 2 ms is the upstream inference "
                "path's sim_dt at mujoco_infer_base.py:15, assigned to model.opt.timestep at :17, and also the "
                "MuJoCo library default the served bridge reads from the compiled model "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:178-181), so the model text itself states no value",
                "the clone states no seed control or determinism claim for the MuJoCo inference path "
                "(mujoco_infer.py:156-239 and mujoco_infer_base.py:8-19), so determinism.kind none is the absence of "
                "a claim; no deterministic replay was tested",
                "the upstream separates the physics step from the policy period: decimation = 10 "
                "(mujoco_infer_base.py:16) and the policy runs every 10 mj_step calls (mujoco_infer.py:170-174), a "
                "20 ms control period; cap.world.step.v1 advances the 2 ms physics step per tick and runs no policy",
                "the served reset restores model defaults (MHS/sdk/src/mhs/bridge/mujoco.py:522-529); the upstream "
                "sets qpos and ctrl from the scene's home keyframe before its loop (mujoco_infer_base.py:118-128, "
                "scene_rough_terrain_backlash.xml:32-74)",
                "no wall-clock pacing in the served backend (realtime_factor 0): the bridge steps only on command "
                "and never sleeps (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), while the upstream inference loop "
                "sleeps the remaining model timestep after each mj_step (mujoco_infer.py:235-239)",
                "the upstream's viewer, ONNX policy, action filter, motor-speed limits, observation and reward "
                "pipeline (mujoco_infer.py:33-43 and :156-239) are not served; this backend steps the MuJoCo world "
                "and exposes its integration state",
                "snapshot/restore is the SDK bridge's integration-state codec (sim.lock.json resolves mujoco "
                "4.0.1; MHS/sdk/src/mhs/bridge/mujoco.py:608-616, :785-812), not a model feature; it does not "
                "certify callbacks, plugins, RNG or hardware fidelity",
                "the model's inertia, damping, frictionloss, armature, actuator gains and ranges were not measured "
                "against a physical Open Duck Mini V2: no physical device was compared, so F3 is not claimed",
            ],
        },
    }
