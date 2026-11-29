"""OpenMHS driver for gh.zihanwang0422/muarm: the panda_pick_place MuJoCo scene (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_xml`` is a small wrapper around the MJCF scene (the card's
``models[0]``, ``learning/assets/panda_pick_place.xml``) and the bridge derives the whole contract from the model it
loads.  The step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (eight general
actuators: seven arm joints and one gripper tendon), the world state is the integration state of the model
(``time``, ``qpos``, ``qvel``, ``ctrl``) plus the tick count, and ``cap.world.reset.v1`` restores the model defaults.

The wrapper is needed because the included robot model declares ``<compiler ... meshdir="assets">``
(models/franka_emika_panda/panda.xml:2) and MuJoCo resolves that mesh directory against the top-level scene's
directory: loading ``learning/assets/panda_pick_place.xml`` by path makes it look for ``learning/assets/assets``,
which the clone does not contain.  The upstream environment avoids the path and builds the model from an XML string
with the scene included and the mesh bytes passed as assets (learning/robots/panda.py:3-5,64-79).  The wrapper here
does the same with ``model_xml``: it includes the upstream scene by absolute path and restates the asset directory in
a compiler placed after the include, which MuJoCo applies last.  It never copies the scene.  ``_model_name`` keeps
the derived ctrlrange ref ``learning/assets/panda_pick_place.xml:actuator_ctrlrange`` because the base method reads
``model_path``, which the wrapper replaces.

The device is simulated (R0): there is no hardware backend and no operator-required limit.  The acceptance gate runs
without MuJoCo installed, so the ``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It reads the
same model file for the model shape (joint dimensions, actuator count, per-actuator control ranges, time step) but its
integration is a placeholder, not MuJoCo's physics; ``fidelity_by_backend["fake"]`` is that stand-in's F0 contract.  A
backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads ``model_xml`` with
``MjModel.from_xml_string``; ``fidelity_by_backend["sim"]`` is that real simulator's F1 contract.  Declaring both
backends there, instead of in the common ``fidelity`` mapping, keeps either contract from inheriting the other's
fields.  The fake expands the same absolute include and ignores the compiler, so the wrapper leaves its shape
unchanged.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of the clone at commit 9d328f16df05b5a6199ebd0c59048d58c6cd6326, and the
fidelity comments cite the upstream lines that state each value, or name the gap when the clone states none.  The
card's entry symbols are Gymnasium environment classes; this package serves the card's first MJCF model directly, so
the driver declares no ``native`` class.  It is model-authored and unreviewed: the acceptance gate checks the fake
backend only.
"""

from pathlib import Path

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "learning/assets/panda_pick_place.xml"
PANDA = "models/franka_emika_panda/panda.xml"
SCENE = "models/franka_emika_panda/scene.xml"
#: The clone root and the scene and asset directory panda.xml's ``meshdir`` names (panda.xml:2), as absolute paths
#: for the wrapper: ``from_xml_string`` has no file directory to resolve a relative include against.
CLONE = Path(__file__).resolve().parent / "../../../../robots/zihanwang0422/muarm"
MODEL_PATH = (CLONE / MODEL).resolve()
MESH_DIR = (CLONE / "models/franka_emika_panda/assets").resolve()
#: MuJoCo resolves the included panda.xml's ``meshdir="assets"`` against the top-level scene's directory, so a load
#: of ``learning/assets/panda_pick_place.xml`` by path looks for ``learning/assets/assets`` (absent).  The upstream
#: loader builds the model from an XML string instead (learning/robots/panda.py:3-5,64-79); this wrapper includes the
#: upstream scene by absolute path and restates the asset directory in a compiler AFTER the include, which is the
#: compiler MuJoCo applies last.  The fake expands the same include and ignores the compiler, so its shape is
#: unchanged.
MODEL_XML = (
    '<mujoco model="panda_pick_place">\n'
    f'  <include file="{MODEL_PATH}"/>\n'
    f'  <compiler angle="radian" autolimits="true" meshdir="{MESH_DIR}"/>\n'
    '</mujoco>'
)


class MuArmPandaPickPlace(MujocoDriver):
    device_id = "muarm-panda-pick-place"
    #: The wrapper includes the upstream scene, so the bridge loads ``model_xml`` with ``from_xml_string``; the
    #: inherited ``model_path`` stays None (a set path would take precedence and fail on the missing meshdir).
    model_xml = MODEL_XML
    backends = {"fake": FakeMujoco}
    display_name = "muarm Franka Panda pick-and-place (MuJoCo)"
    vendor, model = "zihanwang0422", "muarm panda_pick_place"
    tags = ["arm", "franka", "manipulation", "mujoco", "panda", "robot", "simulation"]
    facts = [
        Fact("The package's model is the MJCF scene panda_pick_place, whose root element is "
             "'<mujoco model=\"panda_pick_place\">'", source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The pick_place scene includes ../../models/franka_emika_panda/scene.xml", source="upstream_code",
             ref=f"{MODEL}:2"),
        Fact("The pick_place scene adds a target site and a pick_obj body with a freejoint and a box geom",
             source="upstream_code", ref=f"{MODEL}:4-8"),
        Fact("The included scene.xml includes panda.xml", source="upstream_code", ref=f"{SCENE}:2"),
        Fact("panda.xml declares the radian angle unit, autolimits and the assets mesh directory",
             source="upstream_code", ref=f"{PANDA}:2"),
        Fact("panda.xml sets the implicitfast integrator in its option element and states no timestep",
             source="upstream_code", ref=f"{PANDA}:4"),
        Fact("The panda default class sets joint armature 0.1, damping 1, axis 0 0 1 and range -2.8973 to 2.8973",
             source="upstream_code", ref=f"{PANDA}:9"),
        Fact("The panda default general actuator sets ctrlrange -2.8973 to 2.8973 and forcerange -87 to 87",
             source="upstream_code", ref=f"{PANDA}:10"),
        Fact("The finger default class makes its joints slide with range 0 to 0.04", source="upstream_code",
             ref=f"{PANDA}:11-12"),
        Fact("joint2 overrides the default joint range to -1.7628 to 1.7628", source="upstream_code",
             ref=f"{PANDA}:144"),
        Fact("joint4 overrides the default joint range to -3.0718 to -0.0698", source="upstream_code",
             ref=f"{PANDA}:159"),
        Fact("joint6 overrides the default joint range to -0.0175 to 3.7525", source="upstream_code",
             ref=f"{PANDA}:178"),
        Fact("The model has eight general actuators: actuator1 to actuator7 act on joint1 to joint7, and actuator8 "
             "acts on the split tendon of the two finger joints", source="upstream_code", ref=f"{PANDA}:264-278"),
        Fact("actuator2, actuator4 and actuator6 override the default ctrlrange with -1.7628 to 1.7628, -3.0718 to "
             "-0.0698 and -0.0175 to 3.7525", source="upstream_code", ref=f"{PANDA}:266-273"),
        Fact("actuator8 has ctrlrange 0 to 255 on the split tendon and forcerange -100 to 100", source="upstream_code",
             ref=f"{PANDA}:275-277"),
        Fact("The two finger joints are coupled by an equality constraint", source="upstream_code",
             ref=f"{PANDA}:260-261"),
        Fact("The model has a home keyframe with qpos '0 0 0 -1.57079 0 1.57079 -0.7853 0.04 0.04' and ctrl "
             "'0 0 0 -1.57079 0 1.57079 -0.7853 255'", source="upstream_code", ref=f"{PANDA}:280-281"),
        Fact("The upstream environment says it builds the model from an XML string, avoiding relative-path include "
             "issues when the XML is not co-located with the robot assets", source="upstream_code",
             ref="learning/robots/panda.py:3-5"),
        Fact("That loader includes scene.xml in its XML string and passes an assets dictionary of the mesh files to "
             "mujoco.MjModel.from_xml_string", source="upstream_code", ref="learning/robots/panda.py:64-79"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure-Python stand-in for the ``mujoco`` module, not MuJoCo: it parses the MJCF
    #: for the model shape but integrates a placeholder first-order motion and resolves no mesh, contact, equality
    #: or tendon constraint, so it cannot claim the real model's F1.  The REAL simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below; both are declared per backend so neither inherits the other's fields.
    fidelity_level = "F0"
    fidelity_by_backend = {
        "fake": {
            # Not MuJoCo: the real step is mujoco.mj_step (learning/envs/base_env.py:132-133) on the same model.
            "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "the stand-in draws no random numbers: its mj_resetData restores its zero state and its mj_step "
                         "applies the same first-order update for the same ctrl sequence, so a run repeats exactly. The "
                         "bridge's reset accepts a seed for the class contract but does not use it. That repeatability is "
                         "the placeholder in fake.py, not MuJoCo's mj_step (learning/envs/base_env.py:132-133)",
            },
            # fake.py advances by 2.0 ms because panda.xml:4 states only the integrator and no <option timestep>; it is
            # a marked placeholder for the MuJoCo library default, not a value the clone states.
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
                "model for the joint dimensions, actuator count and per-actuator control ranges, then moves each "
                "actuated joint by a placeholder fraction of the remaining distance to its control target; it computes "
                "no inertia, torque, gravity, contact, friction, equality or actuator dynamics, so it produces no "
                "MuJoCo trajectory (the real step is learning/envs/base_env.py:132-133)",
                "the stand-in loads no mesh or texture and resolves no contact, equality or tendon constraint; the "
                "pick_obj box and the finger equality (learning/assets/panda_pick_place.xml:5-8; "
                "models/franka_emika_panda/panda.xml:260-261) are not applied, and the split-tendon gripper is not "
                "coupled",
                "timestep_ms 2.0 is a placeholder for the MuJoCo library default: panda.xml:4 states only the "
                "implicitfast integrator and no <option timestep>, so the clone states no time step",
                "no wall-clock pacing: realtime_factor 0; the fake advances data.time only inside its placeholder "
                "mj_step and never sleeps",
                "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
                "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
                "the bridge reset zeroes the model data; the upstream learning environment resets to the home keyframe "
                "when one exists (learning/envs/base_env.py:105-116) and calls the task reset and goal sampling with "
                "np_random (learning/envs/base_env.py:118-119), which this package does not serve",
                "the upstream environment's 4-D [dx, dy, dz, grip] action in [-1, 1] "
                "(learning/robots/panda.py:85 and :127-128) is mapped through inverse kinematics to data.ctrl "
                "(learning/robots/panda.py:153-168); this package serves the raw per-actuator ctrl instead",
                "no rendering is offered and no physical Franka Panda robot is modelled; nothing was validated against "
                "hardware, so F3 is not claimed",
                "the fake was not compared with MuJoCo: MuJoCo itself was not importable where the gate ran",
            ],
        },
        #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
        #: ``fidelity_by_backend`` paragraph).  ``sim`` is not in ``backends``: ``MujocoDriver`` leaves ``native`` None
        #: for that name, so the bridge imports the real ``mujoco`` library and steps ``model_xml`` with
        #: ``mujoco.mj_step``.  Every value below cites the upstream line that states it; where the clone states
        #: nothing, the gaps say so rather than inventing a value.
        "sim": {
            # MuJoCo is the library the upstream loads (learning/robots/panda.py:79,
            # mujoco.MjModel.from_xml_string) and steps (learning/envs/base_env.py:132-133, mujoco.mj_step); the
            # bridge loads the scene through model_xml with the real module and steps it with mj_step
            # (mhs/bridge/mujoco.py:161-172 and :564-570).
            "engine": "mujoco:panda_pick_place (mujoco.mj_step on learning/assets/panda_pick_place.xml)",
            # F1: mj_step integrates the model's rigid bodies and contacts (learning/assets/panda_pick_place.xml:1-10;
            # models/franka_emika_panda/panda.xml:138-278).  Not F2: the model has no <sensor> elements and no noise
            # model, the served state is time/qpos/qvel/ctrl only (mhs/bridge/mujoco.py:475-498), and the only
            # actuator model is the model's general actuators (panda.xml:264-278); the upstream environment's IK
            # controller and task observations are not served.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no determinism claim or seed control for the MJCF physics.  Its only seeding is
                # gymnasium Env.reset(seed=seed) for the task generator (learning/envs/base_env.py:102-103), whose
                # draws (learning/envs/base_env.py:118-119; learning/envs/tasks/pick_place.py:24-39) this package
                # does not run.  The served reset is mj_resetData + mj_forward and ignores cap.world.reset.v1's
                # seed (mhs/bridge/mujoco.py:522-529), so no seed selects or replays a trajectory, and no replay
                # comparison was run to support exact.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for the MJCF physics: reset seeds "
                         "gymnasium's np_random for the task reset and goal sampling "
                         "(learning/envs/base_env.py:102-103 and :118-119; learning/envs/tasks/pick_place.py:24-39), "
                         "and this package serves neither. The served reset restores the model defaults with "
                         "mj_resetData and mj_forward and ignores cap.world.reset.v1's seed, so no seed selects or "
                         "replays a trajectory. Whether mj_step repeats bit-exactly is not established by the clone "
                         "and was not tested here, so no exact or seeded claim is made",
            },
            # No timestep_ms here: the pinned source states no physics timestep.  panda.xml:4 sets only
            # integrator="implicitfast"; learning/assets/panda_pick_place.xml:1-10,
            # models/franka_emika_panda/scene.xml:1-23 and models/franka_emika_panda/panda.xml:1-4 contain no
            # <option timestep>, and the clone's other <option timestep> elements belong to models this package
            # does not serve (models/franka_emika_panda/mjx_scene.xml:6;
            # panda_mujoco_gym/panda_mujoco_gym/assets/pick_and_place.xml:4, push.xml:4 and slide.xml:4).  The
            # bridge reads the compiled model's opt.timestep at load (mhs/bridge/mujoco.py:179-181) and the derived
            # fidelity publishes it; the source gap is the timestep entry below, not a literal claimed here.
            # The upstream step loop calls mj_step n_substeps times without sleeping
            # (learning/envs/base_env.py:130-133); the demo's real-time helper sleeps outside the environment
            # (learning/play.py:43-53).  realtime_factor 0 is the SDK bridge's lockstep deployment, whose step loop
            # does not sleep either (mhs/bridge/mujoco.py:559-570).
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step and reset (mhs/bridge/mujoco.py:564-570 and
            # :522-529); the upstream env advances it inside step (learning/envs/base_env.py:130-133) and declares
            # no clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward (mhs/bridge/mujoco.py:522-529) and restores the full
            # model defaults (qpos, qvel, ctrl, time).  The upstream reset restores keyframe 0 when one exists and
            # calls its task reset (learning/envs/base_env.py:105-123), so the upstream task reset is not the served
            # reset.
            "reset": "full",
            # The real mujoco module provides mj_getState/mj_setState/mj_stateSize, so the bridge can restore the
            # integration state (mhs/bridge/mujoco.py:607-617,635-637,785-812).  The served upstream model and
            # environments state nothing about snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "no sensor or noise model, and no actuator model beyond the model file's general actuators: the "
                "served state reports only time, qpos, qvel and ctrl (mhs/bridge/mujoco.py:475-498), the model file "
                "has no <sensor> elements, and its actuators are the general actuators at "
                "models/franka_emika_panda/panda.xml:264-278; F2 is not claimed. mj_step does integrate the model's "
                "rigid bodies and contacts (learning/assets/panda_pick_place.xml:1-10; "
                "models/franka_emika_panda/panda.xml:138-278) with the implicitfast integrator (panda.xml:4)",
                "the pinned source does not state the physics timestep: learning/assets/panda_pick_place.xml:1-10, "
                "models/franka_emika_panda/scene.xml:1-23 and models/franka_emika_panda/panda.xml:1-4 contain no "
                "<option timestep>; panda.xml:4 sets only integrator=\"implicitfast\". The clone's other "
                "<option timestep> elements belong to models this package does not serve "
                "(models/franka_emika_panda/mjx_scene.xml:6; "
                "panda_mujoco_gym/panda_mujoco_gym/assets/pick_and_place.xml:4, push.xml:4 and slide.xml:4). The "
                "served bridge reads model.opt.timestep from the compiled model at load "
                "(mhs/bridge/mujoco.py:179-181) and the derived fidelity publishes it; it is the engine's compiled "
                "default for this XML, not a value the pinned source states. The upstream environment's control "
                "period is model.opt.timestep * n_substeps with n_substeps default 20 "
                "(learning/envs/base_env.py:49 and :65), and one upstream step calls mj_step n_substeps times "
                "(learning/envs/base_env.py:130-133), while one bridge tick is one mj_step",
                "no wall-clock pacing: realtime_factor 0; the environment step loop calls mj_step without sleeping "
                "(learning/envs/base_env.py:130-133), the bridge's step loop does not sleep either "
                "(mhs/bridge/mujoco.py:559-570), and the demo's real-time helper sleeps outside the environment "
                "(learning/play.py:43-53). Simulated time advances only by the model's mj_step, whose value the "
                "source does not state (see the timestep gap)",
                "reset is full for the served bridge state, but it is not the upstream reset: the bridge calls "
                "mj_resetData + mj_forward (mhs/bridge/mujoco.py:522-529), while MuJocoRobotEnv.reset restores "
                "keyframe 0 when one exists (learning/envs/base_env.py:105-116) and calls the task reset and goal "
                "sampling with np_random (learning/envs/base_env.py:118-119; "
                "learning/envs/tasks/pick_place.py:24-39), which this package does not serve",
                "determinism is not claimed and no seed control is established: the clone states no bit-exact replay "
                "or seed control for the MJCF physics. Its seed controls the task reset and goal draw "
                "(learning/envs/base_env.py:102-103 and :118-119; learning/envs/tasks/pick_place.py:24-39), which "
                "this package does not run; the served reset ignores cap.world.reset.v1's seed "
                "(mhs/bridge/mujoco.py:522-529), so no seed selects or replays a trajectory. A replay test was not "
                "run, so exact is not claimed either",
                "the upstream environment's 4-D [dx, dy, dz, grip] action in [-1, 1] "
                "(learning/robots/panda.py:127-128) is mapped through inverse kinematics to data.ctrl "
                "(learning/robots/panda.py:153-168); this package serves the raw per-actuator ctrl and the model's "
                "ctrlrange instead, and the task, reward, termination and observation spaces of FrankaPandaEnv are "
                "not served",
                "the served upstream model and environments state nothing about snapshot/restore; the served "
                "snapshot is the SDK bridge's MuJoCo integration-state codec (mj_getState/mj_setState, "
                "mhs/bridge/mujoco.py:607-617,635-637,785-812), and it does not certify callbacks, plugins, RNG or "
                "hardware fidelity",
                "the served model's contact, friction and inertia parameters and actuator force and control ranges "
                "are those of the model file (learning/assets/panda_pick_place.xml:5-8; "
                "models/franka_emika_panda/scene.xml:21; models/franka_emika_panda/panda.xml:10, :136-251 and "
                ":264-278), the model has no <sensor> elements, and none of it was validated against a physical "
                "Franka Panda: F3 is not claimed and no physical device was compared",
            ],
        },
    }

    def _model_name(self) -> str:
        """The upstream scene the wrapper includes: the base reads ``model_path``, which the wrapper replaces."""
        return MODEL
