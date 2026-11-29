"""OpenMHS driver for gh.unitreerobotics/unitree_mujoco: the Unitree H2 MJCF scene (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene and the bridge derives the whole contract
from the model it loads.  The step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange``
(31 torque motors); the world state is the integration state of the model (``time``, ``qpos``, ``qvel``, ``ctrl``)
plus the tick count, and ``cap.world.reset.v1`` restores the model defaults (``mj_resetData`` + ``mj_forward``).

The package serves the card's ``unitree_robots/h2/scene.xml`` (models[2]), not models[0] ``h1/scene.xml``: the H1
model gives its ``not_use_joint`` motor no ``ctrlrange`` (``unitree_robots/h1/h1.xml:209``), so the bridge would
publish an unbounded control interval for that actuator and the gate cannot probe an envelope it cannot bound.  The
H2 scene states a ``ctrlrange`` for every one of its 31 motors and its model states the 1 ms integration step, so
both the step envelope and the fidelity timestep come from the clone.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The gate cannot install MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco``
module (fake.py); it reads the scene and its include for the joint count, actuator count, control ranges and timestep,
but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is therefore the fake's F0
contract.  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the
same scene; ``fidelity_by_backend["sim"]`` is that real simulator's F1 contract, and the fake's gaps are not inherited
by it.  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[2], relative to this package directory: the read-only clone under robots/ at the pinned commit.
SCENE = "unitree_robots/h2/scene.xml"
MODEL = "unitree_robots/h2/h2_mujoco.xml"
MODEL_PATH = "../../../../robots/unitreerobotics/unitree_mujoco/" + SCENE
README = "readme.md"
PY_SIM = "simulate_python/unitree_mujoco.py"
PY_CONFIG = "simulate_python/config.py"
PY_BRIDGE = "simulate_python/unitree_sdk2py_bridge.py"


class UnitreeH2(MujocoDriver):
    device_id = "unitree-h2"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree H2 (MuJoCo)"
    vendor, model = "Unitree Robotics", "H2"
    tags = ["h2", "humanoid", "mujoco", "robot", "simulation", "unitree"]
    facts = [
        Fact("The package's model is the MJCF scene unitree_robots/h2/scene.xml, whose root element is "
             "'<mujoco model=\"Unitree H2\">' and which includes h2_mujoco.xml", source="upstream_code",
             ref=f"{SCENE}:1-2"),
        Fact("h2_mujoco.xml declares '<compiler angle=\"radian\" meshdir=\"meshes/\"/>', so the joint ranges and "
             "the control ranges of the model are radians and its meshes are resolved from meshes/",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The model sets the integration step to 0.001 s", source="upstream_code", ref=f"{MODEL}:8"),
        Fact("The model's floating base is the joint floating_base_joint of type free", source="upstream_code",
             ref=f"{MODEL}:47"),
        Fact("The actuator block has 31 <motor> elements, one per actuated hinge joint, and every motor states a "
             "ctrlrange", source="upstream_code", ref=f"{MODEL}:241-277"),
        Fact("The leg motors state ctrlrange +-360 for the hip pitch, hip roll, hip yaw and knee, +-19 for the "
             "ankle roll and +-66.88 for the ankle pitch", source="upstream_code", ref=f"{MODEL}:242-254"),
        Fact("The waist motors state ctrlrange +-120 for the waist yaw and +-180 for the waist roll and waist "
             "pitch", source="upstream_code", ref=f"{MODEL}:256-258"),
        Fact("The arm motors state ctrlrange +-130 for the shoulder pitch, +-60 for the shoulder roll, shoulder "
             "yaw, elbow and wrist roll, and +-10 for the wrist pitch and wrist yaw", source="upstream_code",
             ref=f"{MODEL}:260-274"),
        Fact("The head motors state ctrlrange +-50 for the head pitch and head yaw", source="upstream_code",
             ref=f"{MODEL}:276-277"),
        Fact("The left hip pitch joint has range -2.4526 to 2.77542 rad", source="upstream_code",
             ref=f"{MODEL}:52"),
        Fact("The left ankle roll joint has range -0.349066 to 0.296706 rad", source="upstream_code",
             ref=f"{MODEL}:71"),
        Fact("The left wrist pitch joint has range -0.576 to 0.576 rad", source="upstream_code",
             ref=f"{MODEL}:181"),
        Fact("The repository describes itself as a simulator developed based on Unitree sdk2 and mujoco",
             source="vendor_doc", ref=f"{README}:3"),
        Fact("The unitree_robots directory holds the MJCF description files for the robots supported by "
             "unitree_sdk2", source="vendor_doc", ref=f"{README}:9"),
        Fact("The Python simulator loads the scene with mujoco.MjModel.from_xml_path and creates the MjData",
             source="upstream_code", ref=f"{PY_SIM}:15-16"),
        Fact("The Python simulator overrides the model timestep with config.SIMULATE_DT", source="upstream_code",
             ref=f"{PY_SIM}:31"),
        Fact("config.py sets SIMULATE_DT to 0.005 s", source="upstream_code", ref=f"{PY_CONFIG}:13"),
        Fact("UnitreeSdk2Bridge reads num_motor from mj_model.nu and its step from mj_model.opt.timestep",
             source="upstream_code", ref=f"{PY_BRIDGE}:40-44"),
        Fact("The Python simulator steps the loaded model with mujoco.mj_step once per loop iteration and sleeps the "
             "rest of the model timestep", source="upstream_code", ref=f"{PY_SIM}:59-67"),
        Fact("The H2 model declares a gyro noise of 5e-4 and an accelerometer noise of 1e-2 on its IMU sensors",
             source="upstream_code", ref=f"{MODEL}:385-386"),
        Fact("The H2 scene adds a plane floor geom for contact", source="upstream_code", ref=f"{SCENE}:16"),
        Fact("UnitreeSdk2Bridge maps a Unitree LowCmd motor command to data.ctrl as tau + kp*(q - sensordata) + "
             "kd*(dq - sensordata)", source="upstream_code", ref=f"{PY_BRIDGE}:111-123"),
        Fact("The Python simulator publishes and subscribes the DDS topics rt/lowcmd, rt/lowstate and "
             "rt/sportmodestate", source="upstream_code", ref=f"{PY_BRIDGE}:25-27"),
        Fact("The Python simulator needs unitree_sdk2_python and mujoco-python, installed with pip3", source="vendor_doc",
             ref=f"{README}:97-115"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (spec 05-fidelity section 2; driver-authoring.md, "Choosing the shape").  The fake
    #: is a stand-in ``mujoco`` module, not MuJoCo: it parses the scene and its include for the joint and actuator
    #: counts, the ctrlrange of each motor and the model's 1 ms timestep, but integrates a placeholder torque response,
    #: so the level is F0.  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not
    #: inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder torque response, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: the same reset state and ctrl sequence repeat the same "
                     "placeholder update. cap.world.reset.v1 restores the model defaults and accepts a seed for the "
                     "class contract but does not use it.",
        },
        # fake.py reads the model's <option timestep>; h2_mujoco.xml:8 states 0.001 s, so the stand-in advances 1 ms.
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake never calls MuJoCo (the real step is simulate_python/unitree_mujoco.py:59); "
            "it applies a placeholder torque response and models no mesh, texture, contact, constraint, gravity, "
            "inertia, actuator or sensor, so its trajectories are not MuJoCo results",
            "timestep_ms 1.0 is the model's <option timestep> (h2_mujoco.xml:8), not an integration the stand-in "
            "performs; the fake's step is one placeholder torque update per tick",
            "the fake's free-base reset starts at the pelvis body position (0 0 1.2) and identity quaternion; it does "
            "not run MuJoCo's qpos0 or forward kinematics, and its step does not clamp the joints to their model "
            "ranges",
            "snapshot and restore use the bridge's fallback state (time, qpos, qvel, ctrl) because the fake implements "
            "no mj_getState/mj_setState; the H2 scene adds no act, mocap or keyframe state beyond that",
            "no wall-clock pacing (realtime_factor 0); ticks advance simulated time by the fake's 1 ms step only",
            "the upstream Python simulator's DDS loop overrides the model timestep with config.SIMULATE_DT = 0.005 s "
            "(simulate_python/unitree_mujoco.py:31, simulate_python/config.py:13) and maps Unitree LowCmd messages "
            "into data.ctrl (simulate_python/unitree_sdk2py_bridge.py:111-123); no viewer, joystick, DDS channel or "
            "unitree_sdk2py message is modelled here",
            "no physical H2 is modelled or validated, and the fake was not compared with MuJoCo or with the robot: "
            "F3 is not claimed",
        ],
    }
    #: The sim backend's own contract.  ``backends`` does not list ``sim``, so ``MujocoDriver.open_native`` leaves
    #: ``native`` None and ``MujocoBridge`` imports the real ``mujoco`` library and steps the same H2 scene with
    #: ``mujoco.mj_step``.  Each value cites the upstream line that states it at the pinned commit; where the clone
    #: states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # simulate_python/unitree_mujoco.py:2 imports mujoco, :15-16 loads the scene with
            # MjModel.from_xml_path/MjData, and :59 steps it with mujoco.mj_step; the SDK bridge calls the same
            # library on the same model.
            "engine": "mujoco",
            # F1: the H2 MJCF is a rigid-body model with collision geoms and a floor (scene.xml:16) integrated by
            # MuJoCo (unitree_mujoco.py:59); direct-torque motors carry the model's ctrlrange (h2_mujoco.xml:241-277).
            "fidelity_level": "F1",
            "determinism": {
                # The upstream simulator and its bridge contain no seed or random-number call; the served reset
                # restores the model defaults and takes no seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream simulator has no seed or random-number call; the served reset restores the "
                         "model defaults with mj_resetData + mj_forward and accepts a seed for the class contract "
                         "but does not use it. The upstream states no determinism guarantee, so no seeded replay "
                         "claim is made; MuJoCo repeats a run only for a fixed build, model and options.",
            },
            # h2_mujoco.xml:8 states the model timestep 0.001 s and the SDK bridge reads model.opt.timestep. The
            # upstream DDS loop overrides it with config.SIMULATE_DT = 0.005 s (unitree_mujoco.py:31,
            # config.py:13), but that loop is not the served path (see gaps).
            "timestep_ms": 1.0,
            # The SDK MuJoCo bridge calls mj_step only inside cap.world.step.v1 and never sleeps; the upstream
            # loop's sleep pacing (unitree_mujoco.py:63-67) is not the served path (see gaps).
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step (unitree_mujoco.py:59).
            "clock": "lockstep",
            # The bridge resets with mj_resetData + mj_forward: full model defaults (time, qpos, qvel, ctrl).
            "reset": "full",
            # mujoco==3.17.0 (sim.lock.json) provides mj_getState/mj_setState, so the SDK bridge restores
            # mjSTATE_INTEGRATION; the upstream states no snapshot or restore API.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: simulate_python/unitree_mujoco.py:59 calls mujoco.mj_step on the "
                "scene loaded at :15-16, whose floor (scene.xml:16), contacts, inertias and direct-torque motors "
                "(h2_mujoco.xml:5 and :241-277) carry the MJCF parameters. No actuator, sensor or noise model is "
                "served beyond the model's direct motor ctrl, so F2 is not claimed",
                "the H2 model declares gyro and accelerometer noise (h2_mujoco.xml:385-386), but the served state is "
                "time, qpos, qvel and ctrl only; no sensor reading or noise is published",
                "the upstream DDS loop overrides the model timestep with config.SIMULATE_DT = 0.005 s "
                "(simulate_python/unitree_mujoco.py:31, simulate_python/config.py:13), maps LowCmd into data.ctrl "
                "(simulate_python/unitree_sdk2py_bridge.py:111-123) and sleeps the rest of each step "
                "(simulate_python/unitree_mujoco.py:63-67); this driver's sim backend is the SDK MuJoCo bridge, "
                "loads the scene directly, keeps the model's 0.001 s step (h2_mujoco.xml:8) and exposes data.ctrl. "
                "The upstream DDS, viewer and joystick loop is not the served path",
                "no wall-clock pacing (realtime_factor 0) and clock lockstep: the served step advances only inside "
                "cap.world.step.v1; the upstream loop's sleep pacing (simulate_python/unitree_mujoco.py:63-67) is "
                "not this driver's path",
                "reset is full: the SDK bridge's mj_resetData + mj_forward restores the model defaults, not a "
                "keyframe or the upstream loop; the upstream states no reset API",
                "snapshot_restore is the SDK bridge's MuJoCo integration-state codec (mj_getState/mj_setState, "
                "mujoco==3.17.0 in sim.lock.json), not a model or upstream feature; the upstream states no snapshot "
                "or restore API",
                "the upstream simulator contains no seed or random-number call and states no determinism guarantee; "
                "no seed selects or replays a trajectory",
                "contact, friction, inertia and actuator parameters are those of the MJCF files "
                "(h2_mujoco.xml:5 and :241-277) and were not compared with a physical H2; no physical device was "
                "measured, so F3 is not claimed",
            ],
        },
    }
