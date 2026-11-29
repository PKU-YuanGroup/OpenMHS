"""OpenMHS driver for gh.amathislab/musclemimic_models: the MyoBimanualArm MuJoCo model.

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene that the card lists as ``models[0]``
(``musclemimic_models/model/arm/myoarm_bimanual.xml``) and the bridge derives the contract from the model it loads.
The step action is ``data.ctrl``, one number per muscle actuator, bounded per actuator by the model's
``actuator_ctrlrange`` (the default classes of the model set ``ctrlrange="-1 1"``); the state is the integration
state of the model (``time``, ``qpos``, ``qvel``, ``ctrl``) plus the tick count; ``cap.world.reset.v1`` restores
the model defaults with ``mj_resetData``.

The device is simulated (R0): there is no hardware backend and no e-stop path to a machine.  MuJoCo is not
installed and cannot be installed where the acceptance gate runs (no network, no pip), so the ``fake`` backend is
this package's stand-in ``mujoco`` module (fake.py).  It reads the same MJCF file (including its ``<include>``
elements) for the actuator count, the per-actuator control ranges, the joint count and the timestep, but its
integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's own F0
contract; the real simulator's contract is ``fidelity_by_backend["sim"]`` (F1, the ``mujoco`` library stepping the
same file), so an agent can tell the stand-in from the simulator.  A backend name that ``backends`` does not list
(``sim``) leaves ``native`` None, so the MuJoCo bridge imports the real ``mujoco`` module and steps the same
model.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this
package and never imported).  Every Fact cites a line of the clone at commit
001b723e1be89a055a4cf79d23e2e7aaf968fb40.  The package is model-authored and unreviewed: it is checked on the fake
backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "musclemimic_models/model/arm/myoarm_bimanual.xml"
ASSETS = "musclemimic_models/model/arm/assets/myoarm_bimanual_assets.xml"
REGISTRY = "musclemimic_models/__init__.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/amathislab/musclemimic_models/" + MODEL


class MyoBimanualArm(MujocoDriver):
    device_id = "myoarm-bimanual"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "MuscleMimic MyoBimanualArm (MuJoCo model)"
    vendor, model = "MuscleMimic Team", "MyoBimanualArm"
    tags = ["biomechanics", "bimanual", "mujoco", "muscle", "musculoskeletal", "simulation"]
    facts = [
        Fact("The card's main model is the MJCF scene myoarm_bimanual.xml, whose root element is "
             "'<mujoco model=\"MuscleMimic MyoBiamanualArm\">'", source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The repository registry maps the name bimanual to arm/myoarm_bimanual.xml and myofullbody to "
             "body/myofullbody.xml", source="upstream_code", ref=f"{REGISTRY}:10-13"),
        Fact("The upstream imports mujoco and load() builds the model with mujoco.MjModel.from_xml_path and "
             "returns it with mujoco.MjData(model); the module defines no controller, step loop or seed input",
             source="upstream_code", ref=f"{REGISTRY}:1-36"),
        Fact("The scene includes the shared scene file ../scene/musclemimic_scene.xml", source="upstream_code",
             ref=f"{MODEL}:19"),
        Fact("The scene includes the arm's asset and default-class definitions from "
             "./assets/myoarm_bimanual_assets.xml", source="upstream_code", ref=f"{MODEL}:20"),
        Fact("The arm is the fixed-base body named Bimanual, attached directly under worldbody at pos "
             "-.025 0.1 1", source="upstream_code", ref=f"{MODEL}:23-24"),
        Fact("The scene includes the kinematic chain ./assets/myoarm_bimanual_body.xml inside the Bimanual body",
             source="upstream_code", ref=f"{MODEL}:25"),
        Fact("The model sets the integration timestep to 0.002 s with <option timestep=\"0.002\"/>",
             source="upstream_code", ref=f"{ASSETS}:21"),
        Fact("The nested default class muscle sets the muscle control range -1 to 1 (ctrllimited true, "
             "ctrlrange \"-1 1\")", source="upstream_code", ref=f"{ASSETS}:37-38"),
        Fact("The default class upperarm_muscle repeats the -1 to 1 control range for the upper-arm muscle "
             "actuators", source="upstream_code", ref=f"{ASSETS}:53-54"),
        Fact("The default class forearm_muscle sets the -1 to 1 control range for the forearm muscle actuators",
             source="upstream_code", ref=f"{ASSETS}:57-58"),
        Fact("The MyoBimanualArm row of the model table lists 76 joints (36 with finger muscles disabled) and "
             "126 muscles (64 with finger muscles disabled)", source="vendor_doc", ref="README.md:127"),
        Fact("The README states that the minimum required MuJoCo version for both models is mujoco==3.2.1",
             source="vendor_doc", ref="README.md:154"),
        Fact("The arm model declares explicit contact pairs (each arm to the thorax and between the arms), joint "
             "equalities and frame velocity/angular sensors", source="upstream_code", ref=f"{ASSETS}:149-335"),
        Fact("The README states both musculoskeletal models combine MyoArm, MyoLegs and MyoTorso with Hill-type "
             "muscle actuators in MuJoCo", source="vendor_doc", ref="README.md:121"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it has no rigid-body dynamics.  The real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not inherit this engine or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence; "
                     "fake.py draws no random numbers and ignores the reset seed, and the bridge's reset zeroes "
                     "the data, so a run repeats exactly.  That repeatability is the placeholder in fake.py, not "
                     "MuJoCo's mj_step",
        },
        # fake.py reads the model's explicit <option timestep="0.002"/> (myoarm_bimanual_assets.xml:21) into
        # model.opt.timestep, so 2 ms is the model's value; the stand-in's integration at that step is a
        # placeholder, not MuJoCo's physics.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  Its "
            "mj_step moves each actuated joint a placeholder fraction of the distance toward its control target "
            "and models no inertia, gravity, force, contact, friction, muscle, tendon or actuator dynamics, so "
            "its trajectories, contacts and muscle forces are not MuJoCo's",
            "the stand-in parses the card's MJCF and its <include> elements for the actuator count, the "
            "per-actuator control ranges, the joint count and the timestep, but loads no mesh or texture and "
            "resolves no muscle, tendon, contact, equality or sensor model",
            "the stand-in's snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, "
            "ctrl and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the model's 2 ms step only",
            "MuJoCo itself was not importable where the gate ran (no network, no pip), so the fake was not "
            "compared with it",
            "only the card's models[0] (the bimanual arm) is served; the card's second model, "
            "musclemimic_models/model/body/myofullbody.xml, is not served by this package",
            "no physical device is modelled, the fake was not compared with hardware, and nothing was validated "
            "against hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the pinned ``mujoco`` library and steps the same model with ``mujoco.mj_step``.  Each
    #: value cites the upstream line that states it; where the clone states nothing, the gaps say so rather than
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: musclemimic_models/model/arm/myoarm_bimanual.xml:2 is
            # <mujoco model=...>, its root includes the scene and asset files (:19-20), and the upstream imports
            # mujoco and loads the model with MjModel.from_xml_path (musclemimic_models/__init__.py:4 and :25-27).
            # The clone has no controller or step loop; the SDK bridge supplies the step, mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568).
            "engine": "mujoco:MuscleMimic MyoBimanualArm (mujoco.mj_step on "
                      "musclemimic_models/model/arm/myoarm_bimanual.xml)",
            # F1: the MJCF is a rigid-body model with explicit contact pairs, joint equalities and frame sensors
            # (musclemimic_models/model/arm/assets/myoarm_bimanual_assets.xml:149-203, :204-227 and :228-335) and
            # Hill-type muscle actuators (there :936-1000 and :1601-1665; README.md:121).  Not F2: no noise model
            # is declared (no noise term in the model tree or musclemimic_models/__init__.py:1-36).
            "fidelity_level": "F1",
            "determinism": {
                # The clone has no seeding code or seed input (musclemimic_models/__init__.py:1-36); the
                # bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529) and does
                # not use the seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for this model; "
                         "cap.world.reset.v1 accepts a seed for the class contract but restores the model "
                         "defaults with mj_resetData and does not use it, so no seed reproduces or selects a "
                         "trajectory, and no seeded or exact determinism is claimed",
            },
            # The model states the integration timestep explicitly: <option timestep="0.002"/>
            # (musclemimic_models/model/arm/assets/myoarm_bimanual_assets.xml:21).  No frame-skip or
            # control-decimation constant appears in the clone, so the served step's ticks are physics ticks at 2 ms.
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as fast as the caller steps and
            # does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), so simulated seconds per wall-clock second
            # are not modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529): the full
            # model defaults, not a keyframe (the model tree declares no <keyframe>).
            "reset": "full",
            # The pinned mujoco (sim.lock.json:38 resolves mujoco==3.17.0) provides mj_getState/mj_setState,
            # mj_stateSize and mjSTATE_INTEGRATION, so the bridge restores the integration state; its basic
            # profile is the fallback.  The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics: step calls mujoco.mj_step on the MJCF's rigid bodies and explicit "
                "contact pairs (musclemimic_models/model/arm/assets/myoarm_bimanual_assets.xml:149-203), the joint "
                "equalities (:204-227), the frame sensors (:228-335) and the Hill-type muscle actuators "
                "(musclemimic_models/model/arm/assets/myoarm_bimanual_assets.xml:936-1000 and :1601-1665; "
                "README.md:121).  No noise model is declared (no noise term in the model tree or "
                "musclemimic_models/__init__.py:1-36), so sensor and noise dynamics are not claimed and F2 is "
                "not claimed",
                "contact, friction, inertia and muscle-actuator parameters are those of the model file and were "
                "not compared with a physical arm; no physical device was measured",
                "the clone states no seed control or determinism claim (musclemimic_models/__init__.py:1-36); the "
                "served reset restores the model defaults with mj_resetData/mj_forward and accepts a seed for the "
                "class contract, but no seed changes a trajectory",
                "no wall-clock pacing: the SDK bridge steps synchronously as fast as the caller requests "
                "(realtime_factor 0, clock lockstep); the clone states no frame-skip, control decimation, realtime "
                "factor or pacing constant (musclemimic_models/__init__.py:1-36; the model tree states the 2 ms "
                "<option timestep> but no frame-skip or decimation element or attribute)",
                "the clone has no controller, environment or reward (musclemimic_models/__init__.py:1-36; tests/ "
                "holds analysis scripts); this package serves the bare MJCF through the MuJoCo bridge, whose step "
                "is mujoco.mj_step",
                "snapshot/restore is the SDK bridge's integration-state codec, not a model feature; it does not "
                "certify callbacks, plugins, RNG or hardware fidelity",
                "the bridge exposes time, qpos, qvel and ctrl (MHS/sdk/src/mhs/bridge/mujoco.py:488-508), not the "
                "model's frame sensors, cameras or a rendered image",
                "only the card's models[0] (the bimanual arm) is served; the card's second model, "
                "musclemimic_models/model/body/myofullbody.xml, is not served by this package",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with the real "
                "simulator",
            ],
        },
    }
