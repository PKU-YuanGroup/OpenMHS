"""OpenMHS driver for gh.cram2/semantic_digital_twin: the panda single-cube MJCF scene in MuJoCo.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's model,
``resources/mjcf/mjx_single_cube_no_mesh.xml``, in the read-only clone.  The MuJoCo bridge loads the model with the
engine, derives ``cap.world.step.v1``'s ``action.ctrl`` from the model's ``actuator_ctrlrange``, writes ``data.ctrl``,
runs ``mj_step`` for ``ticks`` and serves ``cap.world.reset.v1`` with ``mj_resetData`` plus ``mj_forward``.  The world
state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``,
``seed``).

The scene is a seven-joint panda arm with a two-finger hand and a free-floating box on a plane.  It has 16 qpos values
and 15 degrees of freedom (seven arm hinges, two finger slides and the box's free joint) and 8 actuators: seven
position actuators for joint1 to joint7 and one general actuator for finger_joint1.  The two finger joints are coupled
by an equality constraint.  The integration step is 0.005 s with the implicitfast integrator.

The device is simulated (R0): there is no hardware backend and no physical robot is driven.  The ``sim`` backend is
the official MuJoCo engine loading the same MJCF through the MHS ``MujocoBridge``; the ``fake`` backend is this
package's stand-in ``mujoco`` module (fake.py), which reads the model shape and actuator control ranges from the same
MJCF text but integrates a placeholder motion instead of the engine's physics.  The class-level ``fidelity`` below
describes the fake (F0); ``fidelity_by_backend["sim"]`` describes the real engine (F1), and each contract's ``gaps``
state its differences.

Every Fact cites a line of the clone at commit 40a35e7e481b358cd7f9d939c7ff4e0c23826098.  This package is
model-authored and unreviewed: the fake gate is its evidence, and nothing here was validated against a physical robot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "resources/mjcf/mjx_single_cube_no_mesh.xml"
TEST = "test/test_adapters/test_multi_sim.py"
MJCF_ADAPTER = "src/semantic_digital_twin/adapters/mjcf.py"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/cram2/semantic_digital_twin/" + MODEL


class SemanticDigitalTwin(MujocoDriver):
    device_id = "semantic-digital-twin"
    model_path = MODEL_PATH
    #: A MuJoCo fake is the stand-in ``mujoco`` module itself, so the backend is the factory callable; G7 has no
    #: class surface to compare and reports its family warning.  The lock keeps the same entry as a string.
    backends = {"fake": fake_mujoco}
    display_name = "Semantic Digital Twin panda single-cube scene (MuJoCo)"
    vendor, model = "CRAM2", "panda scene (mjx_single_cube_no_mesh)"
    tags = ["mujoco", "mjcf", "semantic-digital-twin", "panda", "single-cube", "simulation"]
    facts = [
        Fact("The package is a world model that unifies kinematic information and semantic meaning for robotic "
             "world representations", source="upstream_code", ref="pyproject.toml:15"),
        Fact("The package's adapters import scenes in formats including URDF, USD and MJCF", source="vendor_doc",
             ref="README.md:44"),
        Fact("The scene is the MuJoCo MJCF model named 'panda scene'", source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The scene compiles angles in radians and derives limits automatically (autolimits true)",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The panda default class gives its joints the range -2.8973 to 2.8973 rad, armature 0.1 and damping 1",
             source="upstream_code", ref=f"{MODEL}:7"),
        Fact("The panda default class gives general actuators the control range -2.8973 to 2.8973 and force range "
             "-87 to 87", source="upstream_code", ref=f"{MODEL}:8"),
        Fact("The panda default class gives position actuators the force range -100 to 100", source="upstream_code",
             ref=f"{MODEL}:9"),
        Fact("The finger default class gives finger joints the slide type on axis 0 1 0 and the range 0 to 0.04 m",
             source="upstream_code", ref=f"{MODEL}:10-11"),
        Fact("The arm is the body chain link0 to link7 with the hinge joints joint1 to joint7", source="upstream_code",
             ref=f"{MODEL}:41-71"),
        Fact("joint2 has the range -1.7628 to 1.7628 rad", source="upstream_code", ref=f"{MODEL}:51"),
        Fact("joint4 has the range -3.0718 to -0.0698 rad", source="upstream_code", ref=f"{MODEL}:59"),
        Fact("joint6 has the range -0.0175 to 3.7525 rad", source="upstream_code", ref=f"{MODEL}:67"),
        Fact("The hand carries the two slide joints finger_joint1 and finger_joint2, both of the finger class",
             source="upstream_code", ref=f"{MODEL}:78-83"),
        Fact("An equality constraint couples finger_joint1 and finger_joint2", source="upstream_code",
             ref=f"{MODEL}:97"),
        Fact("The actuator section declares seven position actuators for joint1 to joint7 and one general actuator "
             "for finger_joint1", source="upstream_code", ref=f"{MODEL}:101-115"),
        Fact("actuator1 and actuator3 have the control range -2.8973 to 2.8973 rad and actuator2 has -1.7628 to "
             "1.7628 rad", source="upstream_code", ref=f"{MODEL}:101-106"),
        Fact("actuator4 has the control range -3.0718 to -0.0698 rad and actuator5 has -2.8973 to 2.8973 rad",
             source="upstream_code", ref=f"{MODEL}:107-110"),
        Fact("actuator6 has the control range -0.0175 to 3.7525 rad", source="upstream_code", ref=f"{MODEL}:111-112"),
        Fact("actuator7 is the position actuator for joint7 and states no control range of its own",
             source="upstream_code", ref=f"{MODEL}:113"),
        Fact("actuator8 is the general actuator for finger_joint1 with the control range 0 to 0.04 m",
             source="upstream_code", ref=f"{MODEL}:114-115"),
        Fact("The integration step is 0.005 s and the integrator is implicitfast with 5 iterations and 8 line-search "
             "iterations", source="upstream_code", ref=f"{MODEL}:118"),
        Fact("The custom numeric max_contact_points is 12", source="upstream_code", ref=f"{MODEL}:122-123"),
        Fact("The scene has a static plane floor and a free-floating box body of size 0.02 0.02 0.03 m",
             source="upstream_code", ref=f"{MODEL}:143-153"),
        Fact("The keyframes home, pickup and pickup1 each give 16 qpos values and 8 ctrl values", source="upstream_code",
             ref=f"{MODEL}:156-165"),
        Fact("The upstream test suite loads this exact MJCF file", source="upstream_code", ref=f"{TEST}:41"),
        Fact("The upstream MJCF adapter parses a scene with mujoco.MjSpec.from_file", source="upstream_code",
             ref=f"{MJCF_ADAPTER}:61"),
        Fact("The upstream MJCF adapter iterates the spec's actuators when building its world", source="upstream_code",
             ref=f"{MJCF_ADAPTER}:82"),
        Fact("The upstream MJCF adapter reads each actuator's ctrlrange into its world model", source="upstream_code",
             ref=f"{MJCF_ADAPTER}:415"),
        Fact("The upstream requirements list embreex for trimesh raycasting", source="upstream_code",
             ref="requirements.txt:15"),
        Fact("The upstream requirements list random_events", source="upstream_code", ref="requirements.txt:17"),
        Fact("The upstream pins mujoco 3.3.5", source="upstream_code", ref="requirements.txt:34"),
        Fact("The upstream simulation adapter imports the Multiverse mujoco connector", source="upstream_code",
             ref="src/semantic_digital_twin/adapters/multi_sim.py:11"),
        Fact("The package requires Python 3.10 or newer", source="upstream_code", ref="pyproject.toml:17"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: The contract of the analytic stand-in this package deploys (spec 05-fidelity F0), not of the MuJoCo engine.
    #: fake.py reads the 5 ms step and the eight actuator ranges from resources/mjcf/mjx_single_cube_no_mesh.xml:101-118
    #: but integrates a placeholder update, so this contract claims no dynamics.
    fidelity = {
        "engine": "analytic:MuJoCo API stand-in (no MuJoCo engine)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The stand-in applies one fixed placeholder update per tick from mj_resetData, so a fixed ctrl "
                     "sequence and tick count repeat it.  That is a stand-in trajectory, not a MuJoCo result.",
        },
        "timestep_ms": 5.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "F0: the fake is a kinematic analytic state update, not a physics simulation: it parses the model's "
            "integration step, joint dimensions and actuator control ranges and moves each actuated joint toward "
            "its control target; it computes no inertias, contacts, equality constraints or actuator dynamics",
            "the box's free joint and the finger equality constraint are not simulated: the box qpos values stay "
            "at zero, and only finger_joint1 is actuated, so finger_joint2 stays at zero instead of following it",
            "reset calls mj_resetData and starts from the model defaults (zero qpos in the stand-in), not from the "
            "home, pickup or pickup1 keyframes of the model",
            "the upstream simulation adapter uses the external Multiverse connector (mujoco_connector) in "
            "src/semantic_digital_twin/adapters/multi_sim.py:11, which this package neither installs nor runs; the "
            "package serves the MJCF model directly through the MujocoBridge",
            "no rendering, cameras or sensor publication: only the bridge's time, qpos, qvel and ctrl state is "
            "exposed",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's 5 ms step only",
            "the model is a simulation asset: no physical robot is modelled or controlled and nothing here was "
            "validated against hardware",
        ],
    }
    #: The real engine's contract (spec 05-fidelity FID-002).  The official MuJoCo engine (the clone pins 3.3.5 at
    #: requirements.txt:34) loads the same MJCF (resources/mjcf/mjx_single_cube_no_mesh.xml:1) through the MHS
    #: MujocoBridge; the model states the 5 ms step and implicitfast integrator at :118, the eight actuators at
    #: :101-115, and the floor and box contact scene at :141-153.  The bridge reads model.opt.timestep
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:180-181), resets with mj_resetData plus mj_forward (:522-529) and steps with
    #: mj_step (:546-570).  It was not validated against a physical robot.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:mjx_single_cube_no_mesh",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The MuJoCo bridge publishes determinism none: cap.world.reset.v1 restores the model "
                         "defaults with mj_resetData plus mj_forward and applies no reset seed "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529), the bridge capability declares none because a "
                         "state API does not establish callback, plugin or RNG determinism "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445), and reset has no seed control "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:690-691). Two fresh-endpoint trajectories matched in the "
                         "recorded eight-step check on 2026-11-29; that match is limited to that run and is not a "
                         "replay guarantee.",
            },
            "timestep_ms": 5.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "Contact is modelled between the box and floor. The Panda links and fingers have no collision geoms "
                "in this scene, so it cannot simulate finger-box grasp contact. The model includes position "
                "actuators and a finger equality constraint, with no sensor or noise model "
                "(resources/mjcf/mjx_single_cube_no_mesh.xml:72-84,96-115,143-152)",
                "the bridge resets with mj_resetData plus mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), "
                "starting from the model's reference configuration qpos0 (zero arm and finger coordinates and the "
                "box at its body pose 0.5 0 0.03, resources/mjcf/mjx_single_cube_no_mesh.xml:149-150), not from the "
                "home, pickup or pickup1 keyframes of the model (resources/mjcf/mjx_single_cube_no_mesh.xml:156-165)",
                "the package serves the MJCF directly through the MHS MujocoBridge; the upstream's own Multiverse "
                "connector (src/semantic_digital_twin/adapters/multi_sim.py:11) and its semantic world layer are not "
                "run",
                "no rendering, cameras or sensor publication: the bridge exposes only its world state (time, qpos, "
                "qvel, ctrl, tick, timestep and seed) and a native checkpoint "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:488-508), not camera images or sensor arrays",
                "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's 5 ms step only",
                "The scene models a simplified Panda arm and gripper "
                "(resources/mjcf/mjx_single_cube_no_mesh.xml:1,39-84). The endpoint controls only the simulation, "
                "and the model has no hardware validation.",
                "the pinned MJCF states no determinism property and the bridge publishes determinism none "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445); reset ignores the seed (MHS/sdk/src/mhs/bridge/"
                "mujoco.py:690-691). The two fresh-endpoint trajectories matched in the recorded eight-step check. "
                "No replay guarantee is declared.",
            ],
        },
    }
