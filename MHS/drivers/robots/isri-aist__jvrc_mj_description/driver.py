"""OpenMHS driver for gh.isri-aist/jvrc_mj_description: the JVRC1 humanoid MJCF model (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene (the card's ``models[0]``,
``xml/scene.xml``) and the bridge derives the whole contract from the model it loads.  The step action is
``data.ctrl``, one value per actuator, checked against the model's ``actuator_ctrlrange`` when the model limits the
control; this model's ``jvrc1`` motor class sets ``ctrllimited="false"`` (``xml/jvrc1.xml:13``) and its motors
state no control interval, so the bridge publishes ``action.ctrl`` as ``operator_required``: the endpoint refuses a step that sets
it (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it;
``site-limits.example.json`` is operator example data, not a bound of the model.
The world state is the integration state of the model (``time``,
``qpos``, ``qvel``, ``ctrl``) plus the tick count, and ``cap.world.reset.v1`` restores the model defaults with
``mj_resetData``/``mj_forward``.

The device is simulated (R0): there is no hardware backend and no physical motion.  The model's motors state no
control range, so the bridge publishes ``action.ctrl`` as ``operator_required``; ``site-limits.example.json`` is
operator example data, not a bound of the model.  The gate cannot install MuJoCo where it runs, so the ``fake``
backend is this package's stand-in ``mujoco`` module (fake.py): the class-level ``fidelity`` below is that stand-in's
F0 contract and says what it leaves out.  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file; ``fidelity_by_backend["sim"]`` is its complete F1 contract, each value
cited at the pinned commit, and it does not inherit the fake's engine, level or gaps.  That path was not run here.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of the clone at commit 8cfc65f5c5793582b55e0d5eb4726dfb3094a224.  This
package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "xml/scene.xml"
MODEL_PATH = "../../../../robots/isri-aist/jvrc_mj_description/" + MODEL
SCENE = "xml/scene.xml"
ROBOT = "xml/jvrc1.xml"
README = "README.md"
CMAKE = "CMakeLists.txt"
MM_CONFIG = "mc_mujoco/jvrc1.in.yaml"


class Jvrc1(MujocoDriver):
    device_id = "jvrc1"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "JVRC1 humanoid (MuJoCo)"
    vendor, model = "ISRI-AIST", "JVRC1"
    tags = ["humanoid", "jvrc1", "mujoco", "robot", "simulation", "whole-body"]
    facts = [
        Fact("The package's model is the MJCF scene xml/scene.xml, whose root element is '<mujoco "
             "model=\"jvrc1 scene\">' and which includes jvrc1.xml", source="upstream_code",
             ref=f"{SCENE}:1-3"),
        Fact("jvrc1.xml declares '<compiler angle=\"radian\" meshdir=\"../meshes\" texturedir=\"../meshes\"/>', so "
             "the joint ranges are radians and its meshes and textures resolve from ../meshes", source="upstream_code",
             ref=f"{ROBOT}:4"),
        Fact("The model sets '<option timestep=\"0.001\" iterations=\"50\" tolerance=\"1e-10\" solver=\"Newton\" "
             "jacobian=\"dense\" cone=\"pyramidal\"/>', so its integration step is 0.001 s", source="upstream_code",
             ref=f"{ROBOT}:8"),
        Fact("The model sets '<size njmax=\"500\" nconmax=\"100\"/>'", source="upstream_code", ref=f"{ROBOT}:6"),
        Fact("The jvrc1 default class gives its joints limited=\"true\" and damping=\"0.2\" and its motors "
             "ctrllimited=\"false\" forcelimited=\"false\"", source="upstream_code", ref=f"{ROBOT}:11-13"),
        Fact("The robot's root body PELVIS_S is placed at pos=\"0 0 1.4\" and has a freejoint named root",
             source="upstream_code", ref=f"{ROBOT}:206-207"),
        Fact("The R_HIP_P joint is a hinge with range -2.0944 to 0.785398 rad and armature 0.1925",
             source="upstream_code", ref=f"{ROBOT}:216"),
        Fact("The L_KNEE joint is a hinge with range 0 to 2.61799 rad and armature 0.1305", source="upstream_code",
             ref=f"{ROBOT}:265"),
        Fact("The contact section excludes adjacent pelvis, knee, waist, neck, shoulder, elbow and gripper body "
             "pairs from collision", source="upstream_code", ref=f"{ROBOT}:143-200"),
        Fact("Ten equality constraints couple the five distal finger joints of each hand to its thumb with "
             "polycoef values", source="upstream_code", ref=f"{ROBOT}:480-492"),
        Fact("The actuator section has one motor for each leg, waist, neck, shoulder, elbow, wrist and thumb joint, "
             "and no motor for the distal finger joints", source="upstream_code", ref=f"{ROBOT}:495-536"),
        Fact("The sensor section reads force and torque at both feet and both hands and a gyro and accelerometer "
             "at the imu site", source="upstream_code", ref=f"{ROBOT}:538-554"),
        Fact("The repository provides JVRC1 model files for MuJoCo and installs the files in the directory so that "
             "mc_mujoco can pick them up automatically", source="vendor_doc", ref=f"{README}:5"),
        Fact("The CMake build sets JVRC1_XML_MODEL_PATH to xml/jvrc1.xml and JVRC1_PDGAINS_PATH to "
             "pdgains/PDgains_sim.dat", source="upstream_code", ref=f"{CMAKE}:14-15"),
        Fact("The mc_mujoco configuration template sets xmlModelPath and pdGainsPath to the installed model and "
             "PD-gains paths", source="upstream_code", ref=f"{MM_CONFIG}:1-2"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its step is a placeholder first-order motion
    #: and it resolves no mesh, contact, equality, tendon or sensor.  The real simulator's own contract is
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
        # fake.py parses the model's <option timestep="0.001"/> (xml/jvrc1.xml:8, included by xml/scene.xml:3).
        # Its 2 ms fallback is used only when a model states none, and this model states one.
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and "
            "models no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories, "
            "contacts and actuator dynamics are not MuJoCo's",
            "the stand-in loads no mesh or texture of the clone's meshes/ directory and resolves no contact, "
            "equality, tendon or sensor: the contact exclusions of xml/jvrc1.xml:143-200, the ten finger equality "
            "constraints of xml/jvrc1.xml:480-492 and the foot/hand force-torque and imu sensors of "
            "xml/jvrc1.xml:538-554 are not applied",
            "the stand-in does not integrate the free base joint of xml/jvrc1.xml:206-207; only actuated hinge "
            "positions move",
            "timestep_ms 1.0 is the model's <option timestep=\"0.001\"/> (xml/jvrc1.xml:8) that fake.py parses; "
            "the first-order update using it is the placeholder, not MuJoCo's physics",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the parsed 1 ms step only",
            "no rendering is offered, no physical JVRC1 robot is modelled, and the fake was not compared with "
            "MuJoCo or with the hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Each
    #: value cites the upstream line that states it; where the clone states nothing, the gaps say so rather than
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # xml/scene.xml:1-3 is <mujoco model="jvrc1 scene"> including jvrc1.xml; xml/jvrc1.xml:2 is
            # <mujoco model="jvrc1"> and :8 sets the Newton solver and its options; README.md:5 gives the model
            # files for MuJoCo.  The clone has no controller or step loop; the SDK bridge supplies the step,
            # mujoco.mj_step.
            "engine": "mujoco:jvrc1 scene (mujoco.mj_step on xml/scene.xml)",
            # F1: a rigid-body MJCF with collision meshes and contact exclusions (xml/jvrc1.xml:208-210,
            # :143-200) and a free base (xml/jvrc1.xml:206-207), integrated by MuJoCo.  Not F2: the motors are
            # direct torque motors with ctrllimited=false and forcelimited=false (xml/jvrc1.xml:11-13, :495-536)
            # and no actuator or noise model beyond them is declared.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control and no determinism claim: its only <option> element
                # (xml/jvrc1.xml:8) sets the timestep and solver, and the repository has no controller or step
                # loop (README.md:5, CMakeLists.txt:14-15, mc_mujoco/jvrc1.in.yaml:1-2).  The bridge's reset is
                # mj_resetData + mj_forward and takes no seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for this model; "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model defaults "
                         "with mj_resetData and does not use it, so no seed reproduces or selects a trajectory. "
                         "MuJoCo repeats a run from one state only for a fixed build, model and options, which this "
                         "clone does not state",
            },
            # xml/jvrc1.xml:8 is <option timestep="0.001" .../>, so the physics step is 1 ms; the scene includes
            # jvrc1.xml (xml/scene.xml:3).
            "timestep_ms": 1.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as fast as the caller steps and
            # does not sleep, so simulated seconds per wall-clock second are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the model defaults (qpos0, qvel, ctrl, time), not a
            # keyframe; the clone declares no keyframe.
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION.  The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics and contacts only: the scene composes collision meshes and contacts "
                "(xml/jvrc1.xml:208-210, :143-200 excludes adjacent body pairs) and a free base "
                "(xml/jvrc1.xml:206-207); the motors are direct torque motors with ctrllimited=false and "
                "forcelimited=false (xml/jvrc1.xml:11-13, :495-536), so no actuator or noise dynamics model is "
                "declared and the declared sensors are not served by this bridge, so F2 is not claimed",
                "the sensor section (xml/jvrc1.xml:538-554) is not served by this bridge: the world state is time, "
                "qpos, qvel and ctrl, and no force/torque, gyro, accelerometer or noise reading is exposed",
                "the clone states no seed control or determinism claim: its only <option> element "
                "(xml/jvrc1.xml:8) sets the timestep and solver, and the served reset restores the model defaults "
                "with mj_resetData/mj_forward and takes no seed that changes a trajectory",
                "the clone states no step loop, controller or wall-clock pacing: the repository is a model "
                "description installed for mc_mujoco (README.md:5, CMakeLists.txt:14-15, "
                "mc_mujoco/jvrc1.in.yaml:1-2), and the SDK bridge calls mj_step as the caller steps; "
                "realtime_factor 0",
                "the model file's collision geometry, body inertias and actuator parameters were not compared with "
                "a physical JVRC1: the pelvis collision geom and inertial at xml/jvrc1.xml:208-210, further "
                "inertials and joint armature at :215-216, :264-265, the contact exclusions at :143-200 and the "
                "direct-torque motor defaults at :11-13, :495-536; no physical device was measured, so F3 is not "
                "claimed",
                "the pinned model states no friction coefficient: no friction attribute occurs in "
                "xml/jvrc1.xml:1-556 or xml/scene.xml:1-25, so contact friction is not a value the clone states "
                "and this contract cites none",
                "snapshot/restore is the SDK bridge's integration-state codec on the pinned mujoco library, not a "
                "model feature; the clone states nothing about snapshots and this does not certify callbacks, "
                "plugins, RNG or hardware fidelity",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl, not the scene's skybox, "
                "textures or a rendered image (the scene declares no camera, xml/scene.xml:1-25)",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator",
            ],
        },
    }
