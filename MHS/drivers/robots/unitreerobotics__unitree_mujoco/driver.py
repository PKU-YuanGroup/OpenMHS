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
    #: ``mujoco.mj_step``.  Each value cites the line that states it for the served SDK bridge or for the upstream
    #: code and model it loads; where the clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The served sim backend is the SDK MuJoCo bridge, not the upstream DDS loop: it imports the real
            # mujoco module and loads the same H2 scene.  simulate_python/unitree_mujoco.py:2 imports mujoco,
            # :15-16 loads the scene with MjModel.from_xml_path/MjData and :59 steps it with mujoco.mj_step; the
            # SDK bridge loads that model with MjModel.from_xml_path and steps it with mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:154-181 and :546-570).
            "engine": "mujoco",
            # F1: the H2 MJCF is a rigid-body model with collision geoms and a floor (scene.xml:16) integrated by
            # MuJoCo (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); direct-torque motors carry the model's ctrlrange
            # (h2_mujoco.xml:241-277).
            "fidelity_level": "F1",
            "determinism": {
                # The upstream Python simulator and bridge contain no seed or random-number call; the SDK bridge
                # advertises no determinism guarantee (MHS/sdk/src/mhs/bridge/mujoco.py:444-460), and the served
                # reset restores the model defaults without using the accepted seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream Python simulator and bridge contain no seed or random-number call; the served "
                         "reset restores the model defaults with mj_resetData + mj_forward "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529) and accepts a seed for the class contract but "
                         "does not use it. The upstream states no determinism guarantee, so no seeded replay claim "
                         "is made.",
            },
            # h2_mujoco.xml:8 states the model timestep 0.001 s; the SDK bridge reads model.opt.timestep and runs
            # one mj_step per `ticks` unit (MHS/sdk/src/mhs/bridge/mujoco.py:154-181 and :546-570).  The upstream
            # DDS loop overrides the step with config.SIMULATE_DT = 0.005 s (simulate_python/unitree_mujoco.py:31,
            # simulate_python/config.py:13), but that loop is not the served path (see gaps).
            "timestep_ms": 1.0,
            # The SDK bridge calls mj_step only inside cap.world.step.v1 and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the upstream loop's sleep pacing
            # (simulate_python/unitree_mujoco.py:63-67) is not the served path (see gaps).
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); no thread advances it.
            "clock": "lockstep",
            # The SDK bridge resets with mj_resetData + mj_forward: full model defaults
            # (MHS/sdk/src/mhs/bridge/mujoco.py:522-529).
            "reset": "full",
            # The SDK bridge snapshots and restores the world (MHS/sdk/src/mhs/bridge/mujoco.py:608-637 and
            # :785-812): the integration-state codec when the engine provides mj_getState/mj_setState, else its
            # basic time/qpos/qvel/act/ctrl fallback.  The upstream states no snapshot or restore API.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: the SDK bridge calls mujoco.mj_step on the H2 MJCF scene "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the floor (scene.xml:16), collision geoms "
                "(e.g. h2_mujoco.xml:49), body inertias (e.g. h2_mujoco.xml:51), joint damping, armature and "
                "frictionloss (h2_mujoco.xml:5) and direct-torque motors (h2_mujoco.xml:241-277) carry the model's "
                "parameters.  No actuator, sensor or noise model is served beyond the model's direct motor ctrl, so "
                "F2 is not claimed",
                "the H2 model declares gyro and accelerometer noise (h2_mujoco.xml:385-386), but the served state "
                "carries no sensor reading and no noise is published; it is time, qpos, qvel and ctrl (plus tick, "
                "timestep, seed and the native checkpoint)",
                "the upstream DDS loop overrides the model timestep with config.SIMULATE_DT = 0.005 s "
                "(simulate_python/unitree_mujoco.py:31, simulate_python/config.py:13), maps LowCmd into data.ctrl "
                "(simulate_python/unitree_sdk2py_bridge.py:111-123) and sleeps the rest of each step "
                "(simulate_python/unitree_mujoco.py:63-67); this driver's sim backend is the SDK MuJoCo bridge, "
                "which loads the scene directly, keeps the model's 0.001 s step (h2_mujoco.xml:8) and exposes "
                "data.ctrl.  The upstream DDS, viewer and joystick loop is not the served path",
                "no wall-clock pacing (realtime_factor 0) and clock lockstep: the served step advances only inside "
                "cap.world.step.v1, which writes data.ctrl and runs `ticks` mj_step calls of the model's 1 ms step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the upstream loop's sleep pacing "
                "(simulate_python/unitree_mujoco.py:63-67) is not this driver's path",
                "reset is full: the SDK bridge's mj_resetData + mj_forward restores the model defaults "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529), not a keyframe or the upstream loop; the upstream "
                "states no reset API",
                "snapshot/restore is the SDK bridge's world codec (MHS/sdk/src/mhs/bridge/mujoco.py:608-637 and "
                ":785-812), not a model or upstream feature; the upstream states no snapshot or restore API",
                "the upstream Python simulator and bridge contain no seed or random-number call and state no "
                "determinism guarantee; no seed selects or replays a trajectory",
                "the H2 MJCF states joint damping, armature and frictionloss (h2_mujoco.xml:5), body inertias "
                "(e.g. h2_mujoco.xml:51), collision geoms and the floor (scene.xml:16) and direct motor ctrlrange "
                "(h2_mujoco.xml:241-277); none of these parameters was compared with a physical H2; no physical "
                "device was measured, so F3 is not claimed",
                "the pinned H2 MJCF states no contact friction, condim, solref or solimp (searched "
                "unitree_robots/h2/scene.xml and h2_mujoco.xml); the source does not state those contact "
                "parameters, and they were not compared with a physical H2",
            ],
        },
    }
