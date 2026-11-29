"""OpenMHS driver for gh.google-deepmind/mujoco_menagerie: the AgileX PiPER model (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene (the card's ``models[0]``,
``agilex_piper/scene.xml``) and the bridge derives the whole contract from the model it loads.  The step action is
``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (seven position actuators); the world state
is the integration state of the model (``time``, ``qpos``, ``qvel``, ``ctrl``) plus the tick count, and
``cap.world.reset.v1`` restores the model defaults.

The device is simulated (R0): there is no hardware backend and no operator-required limit.  The gate cannot install
MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the
same model file for the model shape (joint count, actuator count, per-actuator control ranges) but its integration is
a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's own F0 contract; the real
simulator's contract is ``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco`` library stepping the same file), so
an agent can tell the stand-in from the simulator.  A backend name that ``backends`` does not list (``sim``) imports
the real ``mujoco`` module and loads the same file.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of the clone at commit 0059d4335f8156206f63a35662313385f7ad6d74.  This
package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "agilex_piper/scene.xml"
MODEL_PATH = "../../../../robots/google-deepmind/mujoco_menagerie/" + MODEL
SCENE = "agilex_piper/scene.xml"
PIPER = "agilex_piper/piper.xml"
README = "agilex_piper/README.md"


class MenageriePiper(MujocoDriver):
    device_id = "menagerie-piper"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "AgileX PiPER (MuJoCo Menagerie)"
    vendor, model = "Google DeepMind (MuJoCo Menagerie)", "AgileX PiPER"
    tags = ["agilex", "arm", "manipulator", "menagerie", "mujoco", "piper", "robot", "simulation"]
    facts = [
        Fact("The package's model is the MJCF scene agilex_piper/scene.xml, whose root element is "
             "'<mujoco model=\"piper_scene\">' and which includes piper.xml", source="upstream_code",
             ref=f"{SCENE}:1-2"),
        Fact("piper.xml declares '<compiler angle=\"radian\" meshdir=\"assets\"/>', so the joint ranges of the model "
             "are radians and its meshes are resolved from assets/", source="upstream_code", ref=f"{PIPER}:2"),
        Fact("The model uses the implicitfast integrator with an elliptic friction cone and impratio 10, and its "
             "<option> element sets no timestep", source="upstream_code", ref=f"{PIPER}:4"),
        Fact("The piper default class sets frictionloss 0.3 and armature 0.005 on its joints and gives its position "
             "actuators inheritrange 1 and forcerange -100 to 100", source="upstream_code", ref=f"{PIPER}:8-9"),
        Fact("The finger default class inherits the piper class and overrides the joints to type slide with "
             "frictionloss 0 and the position actuators to forcerange -10 to 10", source="upstream_code",
             ref=f"{PIPER}:10-13"),
        Fact("The body base_link sets childclass piper, so the joints and geoms below it use the piper defaults",
             source="upstream_code", ref=f"{PIPER}:120"),
        Fact("joint1 is a hinge with range -2.618 to 2.618 rad", source="upstream_code", ref=f"{PIPER}:128"),
        Fact("joint2 is a hinge with range 0 to 3.14 rad", source="upstream_code", ref=f"{PIPER}:134"),
        Fact("joint3 is a hinge with range -2.697 to 0 rad", source="upstream_code", ref=f"{PIPER}:171"),
        Fact("joint4 is a hinge with range -1.832 to 1.832 rad", source="upstream_code", ref=f"{PIPER}:204"),
        Fact("joint5 is a hinge with range -1.22 to 1.22 rad", source="upstream_code", ref=f"{PIPER}:214"),
        Fact("joint6 is a hinge with range -3.14 to 3.14 rad", source="upstream_code", ref=f"{PIPER}:226"),
        Fact("joint7 is a slide joint with range 0 to 0.035 m", source="upstream_code", ref=f"{PIPER}:232"),
        Fact("joint8 is a slide joint with range -0.035 to 0 m", source="upstream_code", ref=f"{PIPER}:240"),
        Fact("The model has seven position actuators: joint1 to joint6, and a gripper actuator on joint7",
             source="upstream_code", ref=f"{PIPER}:262-269"),
        Fact("The gripper actuator of joint7 has kp 40 and kv 5; joint1 to joint3 have kp 80 and kv 5, joint4 has "
             "kp 40 and kv 5, and joint5 and joint6 have kp 10 and kv 1.5", source="upstream_code",
             ref=f"{PIPER}:263-269"),
        Fact("joint7 and joint8 are coupled by an equality constraint with polycoef '0 -1 0 0 0', so the right "
             "finger mimics the left", source="upstream_code", ref=f"{PIPER}:258-259"),
        Fact("The model has a home keyframe with qpos '0 1.57 -1.3485 0 0 0 0 0' and ctrl '0 1.57 -1.3485 0 0 0 0'",
             source="upstream_code", ref=f"{PIPER}:272-273"),
        Fact("The package's description is a simplified MJCF of the AgileX PiPER, derived from the publicly "
             "available PiPER ROS model", source="vendor_doc", ref=f"{README}:12"),
        Fact("The model adds position controlled actuators", source="vendor_doc", ref=f"{README}:29"),
        Fact("The scene adds a textured groundplane, a skybox and haze", source="vendor_doc", ref=f"{README}:31"),
        Fact("The model requires MuJoCo 2.3.4 or later", source="vendor_doc", ref=f"{README}:4"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; fake.py "
                     "draws no random numbers, and the bridge's reset restores the zeroed data with no seed, so a "
                     "run repeats exactly. That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms), used because the model's
        # <option> element sets no timestep (agilex_piper/piper.xml:4). The value is the stand-in's, not the model's.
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
            "the stand-in loads no mesh or texture of the asset directory and resolves no contact, equality or "
            "tendon constraint; the joint7/joint8 finger equality (agilex_piper/piper.xml:258-259) is not applied",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the model states no timestep (agilex_piper/piper.xml:4), so no upstream line states it",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "no rendering is offered, no physical PiPER robot is modelled, and the fake was not compared with "
            "MuJoCo or with the AgileX hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Each
    #: value cites the line that states it: the upstream clone where it does, and the SDK bridge or the sim lock
    #: for behavior the clone leaves to the engine; where the clone states nothing, the gaps say so.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: piper.xml:1 is <mujoco model="piper_description"> and scene.xml:1-2
            # is <mujoco model="piper_scene"> including it.  The clone states no MuJoCo version (README.md:4 only
            # gives the minimum 2.3.4); sim.lock.json:38 pins mujoco==3.17.0.  The clone has no controller or step
            # loop; the SDK bridge loads the scene and supplies the step, mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:160-181, :546-568).
            "engine": "mujoco:piper_scene (mujoco.mj_step on agilex_piper/scene.xml)",
            # F1: a rigid-body MJCF whose collision geoms (piper.xml:124 and below) meet the scene's floor
            # (scene.xml:19), with position servos (piper.xml:262-269). Not F2: the model declares no sensor or
            # noise model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control and no determinism claim. The bridge's reset is mj_resetData +
                # mj_forward and takes no seed, and its capabilities publish determinism none
                # (MHS/sdk/src/mhs/bridge/mujoco.py:449-462, :526-529), so no seed selects or replays a trajectory.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for this model; "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model defaults "
                         "with mj_resetData and does not use it, so no seed reproduces or selects a trajectory. "
                         "MuJoCo repeats a run from one state only for a fixed build, model and options, which this "
                         "clone does not state",
            },
            # piper.xml:4 is <option integrator="implicitfast" cone="elliptic" impratio="10"/> with no timestep;
            # the bridge reads model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) from the pinned
            # mujoco 3.17.0 (sim.lock.json:38), whose library default is 0.002 s.  The clone does not state the
            # number (see gaps).
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as fast as the caller steps and
            # does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-568), so simulated seconds per wall-clock second
            # are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the full
            # model defaults (qpos, qvel, ctrl, time), not the home keyframe at piper.xml:272-273.
            "reset": "full",
            # The pinned mujoco (sim.lock.json:38 resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :785-812). The model
            # file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and the position servos are the MJCF's (collision geoms and "
                "floor at piper.xml:124 and scene.xml:19; kp/kv at piper.xml:263-269), and no actuator, sensor or "
                "noise model beyond them is declared, so F2 is not claimed",
                "the model sets joint frictionloss and armature (piper.xml:8-13), the body inertias (:121-127, "
                ":132-133, :169-170, :202-203, :212-213, :224-225, :230-231, :238-239), the base/link1 contact "
                "exclude (:254-255) and the position servo inheritrange, forcerange and kp/kv (:9-13, :262-269); "
                "the collision geoms' contact friction, condim, solref and solimp are MuJoCo defaults because the "
                "collision class (:17-19) and geoms (:124, :130, :167, :200, :210, :222, :228, :234-235, :242-243) "
                "state none. None of these parameters was compared with a physical PiPER, and no physical device "
                "was measured",
                "the pinned source does not state the timestep: piper.xml:1-275 and scene.xml:1-21 (searched) "
                "have no <option timestep>; piper.xml:4 sets only the integrator, cone and impratio, so the 2 ms "
                "is the pinned mujoco 3.17.0 library default that the bridge reads from model.opt.timestep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:180-181; sim.lock.json:38), not a line of the clone",
                "the clone states no seed control or determinism claim; the served reset restores the model "
                "defaults with mj_resetData/mj_forward, not the home keyframe (piper.xml:272-273), and takes no seed "
                "that changes a trajectory",
                "no wall-clock pacing: realtime_factor 0, and the clone has no step loop or timing statement",
                "snapshot/restore is the SDK bridge's integration-state codec, not a model feature; it does not "
                "certify callbacks, plugins, RNG or hardware fidelity",
                "the upstream is a model description with no controller, environment or reward; this package serves "
                "the bare MJCF through the MuJoCo bridge, whose step is mujoco.mj_step",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:467-498), not the scene's textures, skybox, lights or a "
                "rendered image (scene.xml:4-15, :19)",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real simulator",
            ],
        },
    }
