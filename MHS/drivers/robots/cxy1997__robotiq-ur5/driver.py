"""OpenMHS driver for gh.cxy1997/robotiq-ur5: the UR5 and Robotiq 85 MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's model, ``xmls/lab_env.xml``, and the bridge
derives the whole contract from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action}``; the action is
``action.ctrl``, one number per active actuator, written to ``data.ctrl`` and integrated by ``mj_step`` for each tick.
``cap.world.reset.v1`` calls ``mj_resetData`` + ``mj_forward`` and returns the model defaults.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The model declares twelve ``motor`` actuators and no ``ctrlrange`` (``xmls/lab_env.xml:232-243``),
so the bridge publishes ``action.ctrl`` as ``operator_required``: the endpoint refuses a step that sets
it (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it;
``site-limits.example.json`` is operator example data, not a bound of the model.  The model's
``<option timestep="0.02">`` (``xmls/lab_env.xml:4``) gives a 20 ms lockstep time step.

The device is simulated (R0): there is no hardware backend, no physical UR5 or Robotiq gripper is driven, and there is
no operator-required bound.  MuJoCo and mujoco-py are not installed where the acceptance gate runs, so
``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py): it parses the same MJCF file for the joint
and actuator shape but integrates a placeholder motion, not MuJoCo's physics.  The class-level ``fidelity`` is that
stand-in's F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract (the real ``mujoco`` module
stepping the same file with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the
real ``mujoco`` module and loads the same file; the orchestrator's recorded run of that backend is in
``sim.lock.json``.  The author's gate could not import MuJoCo, so the sim contract cites the upstream model and SDK
bridge lines that state its values and says where the clone states nothing.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  The upstream ``environment.py`` is a task environment around the model: its reset applies
``initial_pos`` and ``joint_pos``, its step maps a four-element action to three joint angles and a gripper sequence,
and its state is two cropped camera images plus a grasp/danger vector.  The MuJoCo family serves the model and its
integration state, not that task interface; the fidelity ``gaps`` say so.  Every Fact cites a line of the clone at
commit 6c6d53f6a7d525f83e103ce594f166520d9390ee.  This package is model-authored and unreviewed: it is checked on the
fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "xmls/lab_env.xml"
MODEL_PATH = "../../../../robots/cxy1997/robotiq-ur5/" + MODEL
ENVIRONMENT = "environment.py"
LAB = "xmls/lab_env.xml"
README = "README.md"


class RobotiqUR5(MujocoDriver):
    device_id = "robotiq-ur5"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "UR5 with Robotiq 85 gripper (MuJoCo scene)"
    vendor, model = "cxy1997", "UR5 + Robotiq 85"
    tags = ["gripper", "manipulation", "mujoco", "robot", "robotiq", "simulation", "ur5"]
    facts = [
        Fact("The README describes the repository as 'Simulator of UR5 robotic arm with Roboriq gripper, built with "
             "MuJoJo'", source="vendor_doc", ref=f"{README}:2"),
        Fact("The README requires MuJoCo 1.5.0 and mujoco-py", source="vendor_doc", ref=f"{README}:5-6"),
        Fact("The README's Python usage is 'from environment import lab_env'", source="vendor_doc",
             ref=f"{README}:9"),
        Fact("The lab_env constructor loads xmls/lab_env.xml as the real-world simulator and xmls/light_env.xml to "
             "locate the gripper", source="upstream_code", ref=f"{ENVIRONMENT}:75-79"),
        Fact("The upstream reset writes 42 qpos values from initial_pos and then overwrites the first three with the "
             "selected task's joint_pos values", source="upstream_code", ref=f"{ENVIRONMENT}:89-92"),
        Fact("The upstream step maps action[0], action[1] and action[2] to qpos[0], qpos[1] and qpos[2] over "
             "-30 to 45 degrees, -105 to -50 degrees and 0 to 180 degrees, and uses action[3] for the number of "
             "gripper closing steps", source="upstream_code", ref=f"{ENVIRONMENT}:103-111"),
        Fact("The upstream get_state renders 960 by 720 images from workbench_camera and upper_camera, crops "
             "214 by 214 windows, adds Gaussian noise, and returns the two images plus the six-element vector "
             "[x1, y1, x2, y2, grasped, danger]", source="upstream_code", ref=f"{ENVIRONMENT}:170-188"),
        Fact("The upstream safety_check steps the simulation, sums the absolute movement of the first six joints "
             "and compares it with safety_threshold", source="upstream_code", ref=f"{ENVIRONMENT}:190-198"),
        Fact("The safety_threshold is 0.01", source="upstream_code", ref=f"{ENVIRONMENT}:33"),
        Fact("The model root element is '<mujoco model=\"ur5\">' and its compiler element declares angle radian and "
             "meshdir meshes", source="upstream_code", ref=f"{LAB}:1-2"),
        Fact("The option element sets gravity 0 0 0, an elliptic cone and timestep 0.02 s", source="upstream_code",
             ref=f"{LAB}:4"),
        Fact("The global default class gives joints frictionloss 1 and damping 1 and motors gear 0.8",
             source="upstream_code", ref=f"{LAB}:12-19"),
        Fact("The arm is a chain of six hinge joints named joint1 to joint6", source="upstream_code",
             ref=f"{LAB}:74-106"),
        Fact("The right gripper finger has hinge joints joint7_1 with range 0 to 0.872664626 rad, joint8_1 and "
             "joint9_1 with range 0 to 2.967059728 rad, and joint10_1 with range 0 to 1 rad", source="upstream_code",
             ref=f"{LAB}:119-137"),
        Fact("The left gripper finger has hinge joints joint7_2 with range 0 to 0.872664626 rad, joint8_2 and "
             "joint9_2 with range 0 to 2.967059728 rad, and joint10_2 with range 0 to 1 rad", source="upstream_code",
             ref=f"{LAB}:143-161"),
        Fact("Four target bodies each declare three slide joints free_x, free_y and free_z and one ball joint "
             "free_ball", source="upstream_code", ref=f"{LAB}:173-207"),
        Fact("The actuator section declares twelve motor actuators: gravity_1 to gravity_4 on free_z_1 to free_z_4 "
             "with gear '1 0 0 0 0 0', close_1 and close_2 on joint7_1 and joint7_2 with gear '0.2 0 0 0 0 0', "
             "joint1_motor with gear 1.2, and joint2_motor to joint6_motor", source="upstream_code",
             ref=f"{LAB}:232-243"),
        Fact("No active actuator element of the model declares a ctrlrange attribute", source="upstream_code",
             ref=f"{LAB}:232-243"),
        Fact("The model declares the cameras workbench_camera and upper_camera", source="upstream_code",
             ref=f"{LAB}:42-49"),
        Fact("The model declares four touch sensors on target_site_1 to target_site_4", source="upstream_code",
             ref=f"{LAB}:247-251"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch, and the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it parses the same
    #: MJCF for the joint and actuator shape but integrates a placeholder first-order motion, so it has no
    #: rigid-body dynamics and cannot claim the model's F1.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: its mj_resetData restores its zero state and its mj_step "
                     "applies the same first-order update for the same ctrl sequence, so a run repeats exactly. The "
                     "bridge's reset accepts a seed for the class contract but does not use it. That repeatability is "
                     "the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads the model's <option timestep="0.02"> (xmls/lab_env.xml:4) and advances data.time by it.
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "model for the 14 one-DOF joints, the four target bodies, the twelve actuators and the absent ctrlrange "
            "(xmls/lab_env.xml:74-207, :232-243), then moves each actuated joint by a placeholder fraction of the "
            "remaining distance to its control target; it computes no inertia, torque, gravity, contact, friction, "
            "equality or actuator dynamics, so it produces no MuJoCo trajectory",
            "the stand-in loads no STL mesh or texture and resolves no contact, equality, tendon, sensor or camera; "
            "the model's four ball joints and four target bodies keep their placeholder zero qpos, not the model's "
            "qpos0 (a ball joint's MuJoCo default is the identity quaternion), and its touch sensors "
            "(xmls/lab_env.xml:247-251) and cameras (:42-49) are not read",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the upstream environment.py task interface is NOT COVERED: its reset applies initial_pos (:16-23) and "
            "joint_pos (:24-27, :89-92), its step maps a four-element action to three joint angles and a gripper "
            "sequence (:103-141), and get_state returns two cropped noisy 214 by 214 camera images plus the "
            "grasp/danger vector (:170-188); the MuJoCo bridge instead exposes mj_resetData/mj_step and the model "
            "integration state, so the camera arrays and the task-level outputs are not served",
            "the model declares no actuator ctrlrange (xmls/lab_env.xml:232-243), so the bridge publishes "
            "action.ctrl operator_required: a step that sets it is refused until the site's site-limits.json bounds "
            "it, and site-limits.example.json is operator example data, not a model bound; the values are simulated "
            "controls in the model's units",
            "the published timestep_ms 20 ms is read from the model option, but the fake's state advance is a "
            "placeholder and does not establish MuJoCo timing or determinism; no wall-clock pacing is modelled",
            "the fake was not compared with MuJoCo or a measured UR5 or Robotiq 85; no physical device is modelled, "
            "and this author's gate could not import MuJoCo (the recorded run of the sim backend is sim.lock.json)",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library and steps the same model with ``mujoco.mj_step``; the
    #: upstream lab_env steps its MuJoCo MjSim the same way (environment.py:2, :75-76, :121).  Each value cites the
    #: upstream model line or the SDK bridge line that states it; where neither states it, the gaps say so rather
    #: than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The served bridge loads the model with mujoco.MjModel.from_xml_path and steps it with mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:164, :568); the model is '<mujoco model="ur5">'
            # (xmls/lab_env.xml:1).  The upstream uses MuJoCo through mujoco_py (environment.py:2, :75-76) and
            # steps it (environment.py:121, :193).  The recorded sim environment installs the modern ``mujoco``
            # wheel (sim.lock.json), not the README's MuJoCo 1.5.0 and mujoco-py (README.md:5-6); see gaps.
            "engine": "mujoco:ur5 (mujoco.mj_step on xmls/lab_env.xml)",
            # F1: mj_step integrates the model's rigid bodies and contacts (xmls/lab_env.xml:1, :21-207) with
            # direct-torque motors (:232-243).  Not F2: the model declares touch sensors (:247-251) and cameras
            # (:42-49) but no noise model, and the bridge exposes no sensor readings or images; the contact and
            # actuator parameters are the model's effective ones (model file plus MuJoCo defaults) and are not
            # validated.
            "fidelity_level": "F1",
            "determinism": {
                # The clone calls no seed for the MJCF physics; its only random draw is np.random.randn in the
                # task-level image noise (environment.py:236-241, called at :184-185), which this bridge does not run.
                # The served reset is mj_resetData and ignores cap.world.reset.v1's seed.  The clone states no
                # determinism claim, so the contract makes none; the bridge likewise declares determinism "none" for
                # its step and reset (MHS/sdk/src/mhs/bridge/mujoco.py:444-460) and the family derives kind none
                # (MHS/sdk/src/mhs/driver/families.py:2188).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for the MJCF physics: it calls no "
                         "seed, and its only random draw is np.random.randn in the task-level image noise "
                         "(environment.py:236-241, called at :184-185), which the served MuJoCo bridge does not run. "
                         "The bridge's reset restores the model defaults with mj_resetData and ignores "
                         "cap.world.reset.v1's seed, so no seed selects or replays a trajectory. MuJoCo repeats a "
                         "run from one state for a fixed build, model and options, but the clone does not state it",
            },
            # The model's <option timestep="0.02"> (xmls/lab_env.xml:4) is the 20 ms physics step; the bridge reads
            # the same model option into model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) and reports
            # it as timestep_ms (line 496).
            "timestep_ms": 20.0,
            # The upstream advances MuJoCo with self.sim.step and calls no sleep (environment.py:121, :193); the
            # clone states no realtime factor, and 0 is the SDK bridge's lockstep deployment, not an upstream
            # constant: the family derives realtime_factor 0 (MHS/sdk/src/mhs/driver/families.py:2190) and the
            # bridge's step loop has no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-568).
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step; the upstream lab_env advances it inside
            # self.sim.step (environment.py:121, :193) and the model declares no clock.  The family declares
            # lockstep (MHS/sdk/src/mhs/driver/families.py:2191).
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward and restores the full model defaults (qpos, qvel, ctrl,
            # time) (MHS/sdk/src/mhs/bridge/mujoco.py:526-527; the family derives reset full at
            # MHS/sdk/src/mhs/driver/families.py:2192).  The upstream lab_env.reset writes qpos from
            # initial_pos/joint_pos and ctrl[0:4] but does not reset qvel or time (environment.py:81-94), so it is
            # not the served full reset.
            "reset": "full",
            # The real mujoco module provides mj_getState/mj_setState/mj_stateSize, so the bridge restores
            # mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:500-503, :607-617, :785-812); the family derives
            # snapshot_restore True (MHS/sdk/src/mhs/driver/families.py:2193).  The clone states nothing about
            # snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the model's rigid bodies and contacts "
                "(xmls/lab_env.xml:1, :21-207) with direct-torque motors (:232-243) and the joint damping, "
                "frictionloss and gear defaults (:12-19); the contact and actuator parameters are the model's "
                "effective ones (model file plus MuJoCo defaults), not calibrated or validated against a physical "
                "UR5 or Robotiq 85. The model sets gravity 0 0 0 (:4); it declares touch sensors (:247-251) and "
                "cameras (:42-49) but no noise model, and the "
                "bridge exposes the integration state (time, qpos, qvel, ctrl, tick, timestep_ms and seed) and the "
                "checkpoint, not sensor readings or image arrays, so F2 is not claimed",
                "the upstream environment.py task interface is NOT COVERED: its reset applies initial_pos (:16-23) "
                "and joint_pos (:24-27, :89-92), its step maps a four-element action to three joint angles and a "
                "gripper sequence (:103-141), and get_state renders 960 by 720 camera images, crops two 214 by 214 "
                "windows, adds unseeded Gaussian noise and returns them with the grasp/danger vector (:170-188, "
                ":236-241); the MuJoCo bridge instead exposes mj_resetData/mj_step and the model integration "
                "state, so the camera arrays and task-level outputs are not served",
                "the upstream task reset is not served: lab_env.reset writes qpos from initial_pos/joint_pos and "
                "ctrl[0:4] but does not reset qvel or time (environment.py:81-94), whereas the served reset is the "
                "bridge's mj_resetData + mj_forward full reset",
                "the clone states no determinism claim or seed control for the MJCF physics: it calls no seed, and "
                "its only random draw is np.random.randn in the task-level image noise (environment.py:236-241, "
                "called at :184-185), which the served bridge does not run. The served reset ignores "
                "cap.world.reset.v1's seed, so no seed replays a trajectory; MuJoCo may repeat a fixed run but the "
                "clone does not state it",
                "no wall-clock pacing: realtime_factor 0 is the SDK bridge's lockstep deployment; the clone states "
                "no realtime factor and calls no sleep (the time import at environment.py:5 is not used for pacing), "
                "and simulated time advances only by the model's 20 ms mj_step (xmls/lab_env.xml:4)",
                "the clone states nothing about snapshot/restore; the served snapshot is the SDK bridge's MuJoCo "
                "integration-state codec (mj_getState/mj_setState), and it does not certify callbacks, plugins, "
                "RNG or hardware fidelity",
                "the served model declares no actuator ctrlrange (xmls/lab_env.xml:232-243), so action.ctrl is "
                "operator_required and site-limits.example.json is operator example data, not a model bound; the "
                "values are simulated controls and nothing was validated against a physical UR5 or Robotiq 85",
                "the upstream requires MuJoCo 1.5.0 and mujoco-py (README.md:5-6; environment.py:2), while the "
                "recorded sim environment installs the modern mujoco wheel (sim.lock.json: pip install mujoco, "
                "mujoco 3.17.0); the engine is MuJoCo, but not the upstream's exact build",
                "no physical UR5 or Robotiq 85 was compared or measured: the upstream is a simulator repository "
                "(README.md:2) with no hardware record, and F3 is not claimed",
            ],
        },
    }
