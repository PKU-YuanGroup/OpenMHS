"""OpenMHS driver for gh.sanan222/lecasa: the SO101 arm MJCF model (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_xml`` is the card's robot MJCF and the bridge derives the whole contract
from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; ``ctrl`` is bounded per
actuator by the model's ``actuator_ctrlrange`` (six position actuators), and the world state is the integration state
of the model (``time``, ``qpos``, ``qvel``, ``ctrl``) plus the tick count.  ``cap.world.reset.v1`` restores the model
defaults with ``mj_resetData``/``mj_forward``.  The device is simulated (R0): there is no hardware backend, no e-stop
path to a machine and no operator-required limit.

This package serves the card's robot model, ``src/robot/so101_simplified.xml`` (card ``models[1]``), the model that
``src/main.py`` passes to the task controller as ``robot_xml_path``.  The card's scene model
(``configs/kitchen_configs/kitchen_robot_scene.xml``, ``models[0]``) is a RoboCasa kitchen export whose mesh and
texture files are absolute Windows paths outside the clone, so it is not self-contained; the robot model is (its
meshes are under ``src/robot/assets``).

The compiler sets ``meshdir="assets"`` (``so101_simplified.xml:3``) and each mesh ``file`` is already
``assets/<name>.stl`` (``:127``), so a path load looks for ``assets/assets/<name>.stl``, which the clone does not have.
That is the ``ValueError`` the sim gate reported while loading this file.

The teleoperator does not load the file that way: it builds ``MujocoXML(robot_xml_path)``
(``teleoperator.py:111``), and that constructor's ``resolve_asset_dependency`` joins each relative mesh file with
the XML file's directory and stores the absolute path (``mujoco_xml.py:90``, ``:116-120``).  An absolute mesh file
is not prefixed by ``meshdir``.  ``model_xml`` is the clone file with that same join.  Joints, actuators and every
other attribute stay as the file writes them.  ``_model_name`` still returns ``src/robot/so101_simplified.xml``, so
the derived ctrl limit stays ``src/robot/so101_simplified.xml:actuator_ctrlrange``.

The gate cannot install MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module
(fake.py).  It parses the same model text for the joint count, the actuator count and the per-actuator control ranges,
but its integration is a placeholder, not MuJoCo's physics; the class-level ``fidelity`` is therefore the fake's F0
contract and its ``gaps`` say what the stand-in leaves out.  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads ``model_xml`` with ``MjModel.from_xml_string``; its separate F1 contract
is ``fidelity_by_backend["sim"]``.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of the clone at commit 7dc0f63c0fc1519226262f0cc8cf48c6343043c0.  This
package is model-authored and unreviewed: it is checked on the fake backend only.
"""

import os
import re
from pathlib import Path

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[1], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "src/robot/so101_simplified.xml"
_CLONE = Path(__file__).resolve().parent / "../../../../robots/sanan222/lecasa"
MODEL_FILE = (_CLONE / MODEL).resolve()
ROBOT_XML = MODEL
MAIN = "src/main.py"
README = "README.md"
XML_PY = "src/mujoco_utils/mujoco_xml.py"
TELEOP = "src/tasks/teleoperator.py"
MJSIM = "src/mujoco_utils/mujoco_sim.py"
KITCHEN = "src/tasks/kitchen_simple.py"
#: so101_simplified.xml:127-139 names one STL per mesh element.
_MESH_COUNT = 13


def _model_xml() -> str:
    """The robot MJCF with mesh files absolute, the join ``resolve_asset_dependency`` writes.

    ``so101_simplified.xml:3`` sets ``meshdir="assets"`` and ``:127`` names each mesh ``assets/<name>.stl``.
    A path load prefixes ``meshdir`` and looks for ``assets/assets/<name>.stl``, which the clone does not have.
    ``MujocoXML.resolve_asset_dependency`` joins a relative mesh file with the XML file's directory
    (``mujoco_xml.py:116-120``) before the model is built.  That directory join is ``src/robot/<file>``, the STL
    under ``src/robot/assets``.  Only the ``file`` attribute of each ``<mesh>`` changes.
    """

    text = MODEL_FILE.read_text()
    folder = str(MODEL_FILE.parent)
    found = 0

    def absolute(match: re.Match) -> str:
        nonlocal found
        relative = match.group(1)
        if os.path.isabs(relative):
            raise ValueError(f"{MODEL} mesh file {relative} is already absolute")
        target = os.path.abspath(os.path.join(folder, relative))
        if not os.path.isfile(target):
            raise ValueError(f"{MODEL} mesh file {relative} is not a file under {folder}")
        found += 1
        return match.group(0).replace(f'file="{relative}"', f'file="{target}"', 1)

    rewritten = re.sub(r'<mesh\b[^>]*\bfile="([^"]+)"', absolute, text)
    if found != _MESH_COUNT:
        raise ValueError(f"{MODEL} should name {_MESH_COUNT} mesh files, found {found}")
    return rewritten


MODEL_XML = _model_xml()


class LecasaSo101(MujocoDriver):
    device_id = "lecasa-so101"
    #: from_xml_path prefixes meshdir="assets" onto file="assets/<name>.stl" (so101_simplified.xml:3 and :127).
    #: The bridge uses model_xml when model_path is unset.  The string is the clone file with those mesh paths
    #: made absolute, the join MujocoXML.resolve_asset_dependency does (mujoco_xml.py:116-120).
    model_xml = MODEL_XML
    backends = {"fake": FakeMujoco}
    display_name = "LeCasa SO101 arm (MuJoCo)"
    vendor, model = "sanan222 (LeCasa)", "SO101 simplified"
    tags = ["arm", "lecasa", "manipulator", "mujoco", "robot", "robocasa", "simulation", "so101"]
    facts = [
        Fact("The LeCasa README describes the project as a Real2Sim2Real platform for joint-level teleoperation, "
             "dataset collection, Vision-Language-Action policy training and evaluation in both simulation and real "
             "robots", source="vendor_doc", ref=f"{README}:3"),
        Fact("The README says the work focuses on single- and multi-stage tasks in RoboCasa kitchen environments "
             "using the SO101 arm, with policies trained through the LeRobot framework", source="vendor_doc",
             ref=f"{README}:4"),
        Fact("main.py resolves the robot model from src/robot/so101_simplified.xml and passes it to the task "
             "controller as robot_xml_path", source="upstream_code", ref=f"{MAIN}:231-247"),
        Fact("The model file declares '<mujoco model=\"so101_simplified\">'", source="upstream_code",
             ref=f"{ROBOT_XML}:2"),
        Fact("The model compiler declares angle='radian', meshdir='assets' and autolimits='true', so its joint "
             "ranges are radians and a range implies the limit", source="upstream_code", ref=f"{ROBOT_XML}:3"),
        Fact("Each mesh asset names its file as assets/<name>.stl, from assets/waveshare_mounting_plate_so101_v2.stl "
             "through assets/base_so101_v2.stl", source="upstream_code", ref=f"{ROBOT_XML}:127-139"),
        Fact("MujocoXML.__init__ calls resolve_asset_dependency after parsing the MJCF file",
             source="upstream_code", ref=f"{XML_PY}:90"),
        Fact("MujocoXML.resolve_asset_dependency joins a relative mesh file with the directory of the XML file and "
             "stores that absolute path", source="upstream_code", ref=f"{XML_PY}:116-120"),
        Fact("The teleoperator loads the robot MJCF with MujocoXML(self.robot_xml_path)",
             source="upstream_code", ref=f"{TELEOP}:111"),
        Fact("The default joint class sets damping 0.60, frictionloss 0.052 and armature 0.028",
             source="upstream_code", ref=f"{ROBOT_XML}:6"),
        Fact("The default geom class sets contype 0, conaffinity 0 and friction '2.0 0.8 0.3'",
             source="upstream_code", ref=f"{ROBOT_XML}:7"),
        Fact("The base body is at the origin with quat '1 0 0 0'", source="upstream_code", ref=f"{ROBOT_XML}:13"),
        Fact("shoulder_pan is a hinge joint with range -1.9198621771937616 to 1.9198621771937634 rad and damping "
             "0.60", source="upstream_code", ref=f"{ROBOT_XML}:29"),
        Fact("shoulder_lift is a hinge joint with range -1.7453292519943224 to 1.7453292519943366 rad and damping "
             "0.60", source="upstream_code", ref=f"{ROBOT_XML}:47"),
        Fact("elbow_flex is a hinge joint with range -1.69 to 1.69 rad and damping 0.60", source="upstream_code",
             ref=f"{ROBOT_XML}:59"),
        Fact("wrist_flex is a hinge joint with range -1.6580628494556928 to 1.6580627293335335 rad and damping "
             "0.60", source="upstream_code", ref=f"{ROBOT_XML}:77"),
        Fact("wrist_roll is a hinge joint with range -2.7438472969992493 to 2.841206309382605 rad and damping "
             "0.60", source="upstream_code", ref=f"{ROBOT_XML}:93"),
        Fact("gripper is a hinge joint with range -0.17453297762778586 to 1.7453291995659765 rad and damping 0.60",
             source="upstream_code", ref=f"{ROBOT_XML}:111"),
        Fact("The model has six position actuators named shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, "
             "wrist_roll and gripper; each sets kp 17.8, forcerange -3.35 to 3.35 and a ctrlrange that rounds its "
             "joint range to five decimals", source="upstream_code", ref=f"{ROBOT_XML}:157-162"),
        Fact("The model's equality section is empty", source="upstream_code", ref=f"{ROBOT_XML}:165"),
        Fact("Eight collision geoms override the default contype 0/conaffinity 0 with contype 1 and conaffinity 1, "
             "from the under_arm mesh through the moving jaw", source="upstream_code", ref=f"{ROBOT_XML}:64-116"),
        Fact("The model file has no <option> element, so it states no timestep and MuJoCo's library default applies",
             source="upstream_code", ref=f"{ROBOT_XML}:1-165"),
        Fact("The teleoperator constructor takes port, calibration_file, robot_xml_path, layout_id, style_id, "
             "task_name and fps=30, and derives control_freq and control_period from fps",
             source="upstream_code", ref=f"{TELEOP}:39-56"),
        Fact("Each teleoperation loop applies the mapped ctrl, calls mujoco.mj_step ten times per control step and "
             "then sleeps to the control period", source="upstream_code", ref=f"{TELEOP}:655-672"),
        Fact("reset_environment calls mj_resetData, reapplies object placements and sets the initial robot pose",
             source="upstream_code", ref=f"{TELEOP}:472-483"),
        Fact("MjSim.step calls mujoco.mj_step", source="upstream_code", ref=f"{MJSIM}:251-253"),
        Fact("MjSim.get_state and set_state capture and restore time, qpos and qvel", source="upstream_code",
             ref=f"{MJSIM}:263-277"),
        Fact("The kitchen environment takes seed=None by default and constructs np.random.RandomState(seed)",
             source="upstream_code", ref=f"{KITCHEN}:47-61"),
    ]
    def _model_name(self) -> str:
        """The clone names the model ``src/robot/so101_simplified.xml``.  The base reads ``model_path``, which is unset."""

        return MODEL

    safe_state = ("an e-stop latches the runtime and no further step or reset reaches the model until "
                  "mhs.safety.reset clears the latch; time, qpos, qvel and ctrl remain readable and unchanged")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``fake`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its step is a
    #: placeholder first-order motion, so its level is F0.  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; "
                     "fake.py draws no random numbers and the bridge's reset restores the zeroed data with no seed, "
                     "so a run repeats exactly.  That repeatability is the placeholder in fake.py, not MuJoCo's "
                     "mj_step",
        },
        # fake.py:24-25 ``_TIMESTEP_S`` 0.002 is a placeholder copy of MuJoCo's library default, used because the
        # model file has no <option> element (src/robot/so101_simplified.xml:1-165).  The value is the stand-in's,
        # not the model's.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and models "
            "no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, contacts and "
            "actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh or texture of src/robot/assets and resolves no contact, equality or tendon "
            "constraint: the model's equality section is empty (src/robot/so101_simplified.xml:165) and the stand-in "
            "does not use the eight collision geoms that set contype/conaffinity 1 "
            "(src/robot/so101_simplified.xml:64-116)",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py:24-25); the "
            "model states no <option timestep> (src/robot/so101_simplified.xml:1-165), so no upstream line states it",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "the fake was not compared with MuJoCo, and no physical SO101 robot is modelled",
            "the card's scene model configs/kitchen_configs/kitchen_robot_scene.xml is not served: its mesh and "
            "texture files are absolute Windows paths outside the clone, so the self-contained robot model is "
            "served; the kitchen objects and fixtures of that scene are not modelled",
            "no rendering is offered, so the model's wrist_camera (src/robot/so101_simplified.xml:96) and the "
            "scene's cameras are not served",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Each
    #: value cites the line that states it for the served environment (the upstream MJCF, or the SDK MuJoCo bridge
    #: for bridge-owned behavior); where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo (src/robot/so101_simplified.xml:2).  The served sim backend is the SDK
            # MujocoBridge: it loads model_xml with MjModel.from_xml_string and reads model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:160-181), then executes mujoco.mj_step per requested tick
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568).  The upstream teleoperator's mj_step loop
            # (src/tasks/teleoperator.py:660-661) and MjSim.step (src/mujoco_utils/mujoco_sim.py:251-253) are
            # upstream provenance, not the served step.
            "engine": "mujoco:so101_simplified (mujoco.mj_step on src/robot/so101_simplified.xml)",
            # F1: the model has seven inertial bodies with mass/inertia (src/robot/so101_simplified.xml:13, :30,
            # :48, :60, :78, :94, :112), eight collision geoms with contype/conaffinity 1
            # (:64, :68, :72, :84, :88, :100, :104, :116) and six position actuators with kp and forcerange
            # (:157-162).  Not F2: the model declares no sensor or noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control or determinism claim for the robot model: the teleoperator
                # constructor takes no seed (src/tasks/teleoperator.py:39) and its reset calls mj_resetData without
                # one (src/tasks/teleoperator.py:472-483).  The served bridge publishes determinism none because a
                # state API does not establish callback, plugin or RNG determinism
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-462); its reset accepts the class seed but calls
                # mj_resetData/mj_forward and does not use it (MHS/sdk/src/mhs/bridge/mujoco.py:522-529;
                # MHS/sdk/src/mhs/driver/families.py:2100-2104).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control or determinism claim for the robot simulation: the "
                         "teleoperator constructor takes no seed (src/tasks/teleoperator.py:39) and "
                         "reset_environment calls mj_resetData without one (src/tasks/teleoperator.py:472-483). "
                         "The SDK MuJoCo bridge publishes determinism none because a state API does not establish "
                         "callback, plugin or RNG determinism (MHS/sdk/src/mhs/bridge/mujoco.py:444-462); its reset "
                         "accepts the class seed but restores the model defaults with mj_resetData/mj_forward and "
                         "does not use it (MHS/sdk/src/mhs/bridge/mujoco.py:522-529; "
                         "MHS/sdk/src/mhs/driver/families.py:2100-2104), so no seed reproduces or selects a "
                         "trajectory, and no same-state replay comparison is provided",
            },
            # The model file has no <option> element (src/robot/so101_simplified.xml:1-165), so MuJoCo compiles its
            # library default timestep; the bridge reads it from model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:178-181), and sim.lock.json:38 pins mujoco==3.17.0, whose default
            # is 0.002 s.  The upstream teleoperator's ten mj_step calls per control step
            # (src/tasks/teleoperator.py:660-661) repeat this engine step; they do not set it.
            "timestep_ms": 2.0,
            # The served bridge calls mj_step as the caller requests ticks and does not sleep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570).  The upstream teleoperator sleeps to its control period
            # (src/tasks/teleoperator.py:670-672), but this driver does not run that loop, so the model is not
            # wall-clock paced.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults, not the upstream reset's extra object placements and initial robot pose
            # (src/tasks/teleoperator.py:472-483).
            "reset": "full",
            # The pinned mujoco (sim.lock.json:38 resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge's snapshot_exact path stores and restores mjSTATE_INTEGRATION
            # (MHS/sdk/src/mhs/bridge/mujoco.py:608-618, :785-812).  Snapshot support is a bridge feature; the model
            # file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics and contacts only: the model has mass/inertia "
                "(src/robot/so101_simplified.xml:13-112), eight collision geoms with contype/conaffinity 1 "
                "(:64-116) and six position actuators with kp and forcerange (:157-162); it declares no sensor or "
                "noise model, so F2 is not claimed",
                "friction, damping, frictionloss and armature parameters are those of the model file "
                "(src/robot/so101_simplified.xml:6-7, :64-116, :157-162); the collision geoms set "
                "contype/conaffinity and two also set friction, solref and solimp (:104, :116), but the model "
                "states no <option> contact solver settings, so MuJoCo's compiled contact options apply.  None of "
                "these contact or actuator parameters was compared with a physical SO101; no physical device was "
                "measured, so F3 is not claimed",
                "the pinned source does not state the timestep for the served model: "
                "src/robot/so101_simplified.xml:1-165 contains no <option> element.  The declared 2 ms is the "
                "pinned mujoco 3.17.0 library default read by the bridge from model.opt.timestep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:178-181; sim.lock.json:38), not an upstream value.  The upstream "
                "teleoperator calls mj_step ten times per control step at the default 30 Hz "
                "(src/tasks/teleoperator.py:39, :55-56, :660-661), a 20 ms simulated interval per 1/30 s wall "
                "period; the served driver applies ticks directly and does not run that loop",
                "no wall-clock pacing: realtime_factor 0.  The served bridge calls mj_step as the caller requests "
                "ticks and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the upstream teleoperation "
                "loop's time.sleep(max(0, control_period - elapsed)) (src/tasks/teleoperator.py:670-672) is not "
                "the served step, so its pacing is not reproduced",
                "the upstream reset also reapplies object placements and sets the initial robot pose "
                "(src/tasks/teleoperator.py:480-483); the served reset is mj_resetData + mj_forward to the model "
                "defaults (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), not that initial pose, and the kitchen scene "
                "is not served",
                "snapshot/restore is the SDK bridge's integration-state codec on the pinned mujoco 3.17.0, not a "
                "model feature (MHS/sdk/src/mhs/bridge/mujoco.py:608-618, :785-812; sim.lock.json:38); the bridge "
                "codec does not certify callbacks, plugins, RNG or hardware fidelity.  The clone's "
                "MjSim.get_state/set_state cover only time, qpos and qvel "
                "(src/mujoco_utils/mujoco_sim.py:263-277) and are not the served path",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:467-498), not the model's wrist_camera "
                "(src/robot/so101_simplified.xml:96) or the scene's overhead camera "
                "(configs/kitchen_configs/kitchen_robot_scene.xml:1606); the card's scene model "
                "configs/kitchen_configs/kitchen_robot_scene.xml is not served (its first absolute Windows asset path "
                "is line 8 and those files are outside the clone), so the kitchen objects and fixtures are not "
                "modelled",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator",
            ],
        },
    }
