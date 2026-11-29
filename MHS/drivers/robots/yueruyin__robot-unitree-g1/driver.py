"""OpenMHS driver for gh.yueruyin/robot-unitree-g1: the G1 humanoid MJCF scene (a MuJoCo family driver).

The card's entry symbol is ``deploy.deploy_mujoco53:main`` (``deploy/deploy_mujoco53.py:1915``).  That function is a
viewer-coupled script: it takes a positional config argument, loads the MJCF named by
``deploy/config/g1_53.yaml`` with ``mujoco.MjModel.from_xml_path``, assigns ``model.opt.timestep`` from the config,
opens ``mujoco.viewer.launch_passive`` and runs its own policy and controller loop.  It exposes no reset, step or seed
function of its own.  This package therefore serves the card's ``models[0]``, ``resources/g1/scene53.xml``, through
``MujocoDriver``: the bridge loads the scene, takes the step action from ``data.ctrl`` (53 motor actuators, none of
which declares a ``ctrlrange``) and derives the world state from the model and data arrays.

The motors declare no ``ctrlrange``, so the bridge publishes ``action.ctrl`` as ``operator_required``: the endpoint refuses a step that sets
it (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it;
``site-limits.example.json`` is operator example data, not a bound of the model.

The device is simulated (R0, ``world.sim``): there is no hardware backend and no physical stop.  MuJoCo is not
installed and cannot be installed where the acceptance gate runs (no network, no pip), so the
``fake`` backend is this package's stand-in ``mujoco`` module (fake.py).  It parses the same scene and its include for
the joint shape, the 53 actuators, the free bodies, the drawer slides and the deployed 0.002 s step, but its integration
is a placeholder, not MuJoCo's physics; the class-level ``fidelity`` describes that stand-in and is F0.  A backend name
that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same scene;
``fidelity_by_backend["sim"]`` is that real simulator's own complete contract (engine ``mujoco``, F1).  The two
contracts are different implementations and are published separately, so an agent can tell the stand-in from the
engine.  ``sim.lock.json`` records the orchestrator's run of the ``sim`` backend; this session ran only the fake
backend and did not re-open the real engine.

The model files are read from the read-only upstream clone at the pinned commit (they are never copied into this
package and never imported).  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/yueruyin/robot-unitree-g1/resources/g1/scene53.xml"

README = "README.md"
SCRIPT = "deploy/deploy_mujoco53.py"
CONFIG = "deploy/config/g1_53.yaml"
SCENE = "resources/g1/scene53.xml"
ROBOT = "resources/g1/g1_53dof.xml"


class UnitreeG1(MujocoDriver):
    device_id = "g1"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree G1 humanoid (MuJoCo scene g1_53dof)"
    vendor, model = "Yueruyin", "Unitree G1 (53 DOF, MuJoCo scene)"
    tags = ["unitree", "g1", "humanoid", "mujoco", "simulation", "whole-body", "legged"]
    facts = [
        Fact("The project describes itself as a control-system implementation for the Unitree G1 humanoid simulated "
             "with the MuJoCo physics engine, covering whole-body control, walking, squatting, arms and fingers",
             source="vendor_doc", ref=f"{README}:5"),
        Fact("The project advertises full 53-degree-of-freedom whole-body control of the G1", source="vendor_doc",
             ref=f"{README}:12"),
        Fact("The documented way to run the simulation is `python deploy/deploy_mujoco53.py`", source="vendor_doc",
             ref=f"{README}:65"),
        Fact("The deployment script imports mujoco and mujoco.viewer", source="upstream_code", ref=f"{SCRIPT}:6-7"),
        Fact("main() requires a positional config_file argument for the deployment config", source="upstream_code",
             ref=f"{SCRIPT}:1919"),
        Fact("main loads the MJCF named by the config with mujoco.MjModel.from_xml_path(xml_path), builds MjData, and "
             "overwrites model.opt.timestep with config.simulation_dt", source="upstream_code",
             ref=f"{SCRIPT}:1937-1939"),
        Fact("main opens a passive MuJoCo viewer over the model and data", source="upstream_code",
             ref=f"{SCRIPT}:1993"),
        Fact("The simulation loop advances the model with mujoco.mj_step(model, data)", source="upstream_code",
             ref=f"{SCRIPT}:2044"),
        Fact("The config points xml_path at resources/g1/scene53.xml", source="upstream_code", ref=f"{CONFIG}:3"),
        Fact("The config sets simulation_dt to 0.002 s", source="upstream_code", ref=f"{CONFIG}:8"),
        Fact("The scene model is named g1_53dof scene and includes g1_53dof.xml", source="upstream_code",
             ref=f"{SCENE}:1-2"),
        Fact("The scene worldbody contains a plane floor named floor", source="upstream_code", ref=f"{SCENE}:35-37"),
        Fact("The scene adds free-floating box1 and box2 bodies to the included robot", source="upstream_code",
             ref=f"{SCENE}:39-58"),
        Fact("The scene adds two drawer slide joints with range -0.8 to 0", source="upstream_code",
             ref=f"{SCENE}:114-126"),
        Fact("The scene adds a free-floating glass_panel body", source="upstream_code", ref=f"{SCENE}:132-133"),
        Fact("The included robot model is named g1_53dof and its compiler uses radians with meshes under meshes/",
             source="upstream_code", ref=f"{ROBOT}:1-2"),
        Fact("The robot pelvis body sits at 0.80 -1.55 0.763 and carries a free joint named floating_base_joint",
             source="upstream_code", ref=f"{ROBOT}:96-100"),
        Fact("The actuator section declares one motor actuator per robot joint (53 motors) and none of them carries a "
             "ctrlrange attribute", source="upstream_code", ref=f"{ROBOT}:812-887"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract.  ``backends["fake"]`` is this package's stand-in for the ``mujoco`` module
    #: (fake.py), not MuJoCo, so it has no dynamics and publishes F0.  The real MuJoCo engine that the implicit
    #: ``sim`` backend imports is described by ``fidelity_by_backend["sim"]`` below, which replaces every member of
    #: this object on that backend (a shallow merge over this common mapping).
    fidelity = {
        "engine": "analytic:FakeMujoco (placeholder velocity integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "The stand-in has no random draw and its placeholder step is plain arithmetic, but this "
                     "contract makes no determinism claim: the MuJoCo bridge's cap.world.reset.v1 restores the "
                     "parsed qpos0 and zeros (fake.py:mj_resetData) and does not use a seed, the reset seed input is "
                     "accepted for the class contract and the receipt returns the configured seed, and the "
                     "placeholder motion is not MuJoCo's physics.",
        },
        # 2.0 ms is the deployed simulation_dt 0.002 s (deploy/config/g1_53.yaml:8), which the upstream assigns to
        # model.opt.timestep (deploy/deploy_mujoco53.py:1939); the stand-in copies it in fake.py (_DEFAULT_TIMESTEP).
        "timestep_ms": 2.0,
        # The bridge steps only on a command and never sleeps: no wall-clock pacing.
        "realtime_factor": 0,
        "clock": "lockstep",
        # fake.py:mj_resetData restores the parsed qpos0 and zeros.
        "reset": "full",
        # The bridge offers snapshot/restore; with no mj_getState/mj_setState in the stand-in it uses its basic
        # profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a package stand-in for the mujoco library, not MuJoCo; it "
            "parses resources/g1/scene53.xml and its include for the free joints, the 53 hinge joints, the 53 motor "
            "actuators, their (absent) ctrlranges and the 0.002 s deployed step, then gives each actuated hinge or "
            "slide a placeholder velocity proportional to its control value (gain 1e-4, fake.py:28) and holds every "
            "other joint where the model puts it; it computes no inertia, torque, gravity, contact, friction, "
            "constraint, damping, joint range or actuator dynamics and produces no MuJoCo trajectory",
            "no contact or collision: the stand-in loads no STL mesh or texture and resolves no collision or "
            "contact; the scene's boxes, cup, cabinets, glass panel and table geometry, the floor and the robot's "
            "collision geoms are not applied (resources/g1/scene53.xml:35-158), and the three scene free bodies and "
            "the two drawer slides are held fixed while MuJoCo would simulate them",
            "the world state carries the full 83 qpos and 79 qvel values of the scene (3 scene free bodies, 2 drawer "
            "slides, the robot free base and 53 robot hinges) and 53 controls; the stand-in never moves the free "
            "bodies or the slide joints",
            "the 53 motors declare no ctrlrange (resources/g1/g1_53dof.xml:812-887), so the bridge publishes "
            "action.ctrl operator_required: a step that sets it is refused until the site's site-limits.json bounds "
            "it, and site-limits.example.json is operator example data, not a model bound; the model constrains "
            "joint positions and torques, not the motor control value",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile: only time, qpos, qvel, act and ctrl are restored, not MuJoCo's full integration state",
            "the upstream deployment loop overwrites the model timestep from its config and runs a learned policy "
            "(deploy/config/g1_53.yaml:2) and arm, finger and squat controllers in a passive viewer "
            "(deploy/deploy_mujoco53.py:1996-2098); the fake serves only the model's step with the caller's "
            "53-element control vector",
            "the fake was not compared with the real engine: MuJoCo is not importable where the acceptance gate "
            "runs, and no trajectory of the stand-in was compared with a MuJoCo run",
            "no physical humanoid is modelled and nothing was validated against Unitree G1 hardware; F3 is not "
            "claimed",
        ],
    }
    #: The REAL simulator's contract: the implicit ``sim`` backend imports the real ``mujoco`` module and loads the
    #: same scene through ``MujocoBridge``.  These members replace the fake contract above field for field on that
    #: backend (``_SimDriver.fidelity_for`` shallow-merges the selected backend's entry last).
    fidelity_by_backend = {
        "sim": {
            # The served ``sim`` backend is the SDK's MujocoBridge, which imports the real ``mujoco`` module
            # (MHS/sdk/src/mhs/bridge/mujoco.py:137-152) and loads the card's scene with
            # mujoco.MjModel.from_xml_path (MHS/sdk/src/mhs/bridge/mujoco.py:160-166).  The upstream uses the
            # same engine on the same scene: it loads the MJCF at deploy/deploy_mujoco53.py:1937 and steps it
            # with mujoco.mj_step at :2044.  MuJoCo is the engine by its real name.
            "engine": "mujoco",
            # F1 (MHS/spec/05-fidelity.md:115): the served scene is a rigid-body MJCF whose worldbody declares a
            # plane floor (resources/g1/scene53.xml:35-37) and collision geoms (resources/g1/scene53.xml:39-238),
            # and the SDK bridge integrates it with mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:546-571).
            # Not F2: no actuator, sensor or noise fidelity is claimed.  The 53 motors state no ctrlrange
            # (resources/g1/g1_53dof.xml:812-887) and the four IMU sensors with noise and cutoff
            # (resources/g1/g1_53dof.xml:890-895) are not exposed by the served state.  F3 would need a
            # validation record against a physical device, which this package does not have.
            "fidelity_level": "F1",
            "determinism": {
                # The pinned source states no seed and no determinism claim: deploy_mujoco53.py calls no numpy or
                # random seeding function; its unseeded draws are np.random.normal at
                # deploy/deploy_mujoco53.py:479 and Python's random in the RRT planner at
                # deploy/rrt/RRT_star.py:78-82.  The served step runs neither.  The SDK bridge publishes
                # determinism "none" (MHS/sdk/src/mhs/bridge/mujoco.py:439-462) and its reset is mj_resetData +
                # mj_forward without the seed input (MHS/sdk/src/mhs/bridge/mujoco.py:521-529), so no seed selects
                # or replays a trajectory.  No repeat-run state-hash comparison is stated.
                "kind": "none",
                "seed_control": "none",
                "notes": "The pinned source states no seed and no determinism claim: deploy_mujoco53.py calls no "
                         "numpy or random seeding function, and the deployment's two random draws are unseeded: "
                         "np.random.normal(0, 0.001, dq.shape) in the arm IK (deploy/deploy_mujoco53.py:479) and "
                         "Python's random in the RRT planner (deploy/rrt/RRT_star.py:78-82).  The served step runs "
                         "neither.  The MuJoCo bridge publishes determinism none; its reset restores the model "
                         "defaults with mj_resetData and mj_forward and does not use the reset seed input, and no "
                         "repeat-run state-hash comparison is stated.",
            },
            # The clone does not state the physics timestep of the served scene: resources/g1/scene53.xml:1-240
            # and its include resources/g1/g1_53dof.xml:1-934 declare no <option> element (searched), and the
            # 0.002 s simulation_dt at deploy/config/g1_53.yaml:8 is assigned to model.opt.timestep only by the
            # upstream deploy script at deploy/deploy_mujoco53.py:1939, which this driver does not run.  The SDK
            # bridge reads model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:178-181) from the pinned mujoco
            # 3.17.0 (sim.lock.json:38), whose library default is 0.002 s; the gap says the clone does not state
            # the number.  The fake's 2.0 ms is its own placeholder, not this engine value.
            "timestep_ms": 2.0,
            # The SDK bridge's step loop runs mj_step once per tick and never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-571), so simulated seconds per wall-clock second are not
            # modelled.  The upstream's own loop sleeps for the rest of simulation_dt after each mj_step
            # (deploy/deploy_mujoco53.py:2094-2098) and recomputes its learned 50 Hz policy every
            # control_decimation steps (deploy/config/g1_53.yaml:9-10,
            # deploy/deploy_mujoco53.py:1595-1596); this driver serves the raw model step, not that paced loop.
            "realtime_factor": 0,
            # The SDK bridge advances data.time only inside mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-571) and exposes it as time_ms
            # (MHS/sdk/src/mhs/bridge/mujoco.py:489-496); the bridge has no background clock and never sleeps, so
            # simulated time moves only on commands.
            "clock": "lockstep",
            # The SDK bridge's reset calls mujoco.mj_resetData and then mujoco.mj_forward
            # (MHS/sdk/src/mhs/bridge/mujoco.py:521-529) and returns the configured seed; it does not use the reset
            # seed input, so the reset is full but not seed-controlled.  The upstream script has no reset and
            # performs one initial mj_forward at deploy/deploy_mujoco53.py:1963.
            "reset": "full",
            # The SDK bridge supports mhs.snapshot/mhs.restore through MuJoCo's
            # mj_getState/mj_setState/mj_stateSize integration state
            # (MHS/sdk/src/mhs/bridge/mujoco.py:502, :608-618, :785-812); the pinned mujoco 3.17.0 provides that API
            # (sim.lock.json:38).  The upstream script has no snapshot or restore call.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: the SDK bridge assigns the caller's control vector to "
                "data.ctrl and calls mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:546-571) on "
                "resources/g1/scene53.xml, whose worldbody has a plane floor and collision geoms "
                "(resources/g1/scene53.xml:35-238, the floor at :35-37); the upstream deploys the same scene and "
                "engine (deploy/deploy_mujoco53.py:1937, :2044).  Actuator, sensor and noise fidelity are not "
                "claimed, so F2 is not claimed: the 53 motor actuators state no ctrlrange "
                "(resources/g1/g1_53dof.xml:812-887) and the four IMU sensors with noise and cutoff "
                "(resources/g1/g1_53dof.xml:890-895) are not exposed by the served state",
                "the pinned source does not state the timestep of the scene the sim backend serves: "
                "resources/g1/scene53.xml:1-240 and resources/g1/g1_53dof.xml:1-934 declare no <option> element "
                "(searched), and the 0.002 s simulation_dt at deploy/config/g1_53.yaml:8 is assigned to "
                "model.opt.timestep only by the upstream deploy script at deploy/deploy_mujoco53.py:1939, which "
                "this driver does not run.  The declared 2.0 ms is the library default of the pinned mujoco 3.17.0 "
                "(sim.lock.json:38) that the SDK bridge reads from model.opt.timestep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:178-181), not a value the clone states",
                "no wall-clock pacing in this driver: realtime_factor 0 and clock lockstep; the SDK bridge's step "
                "loop calls mujoco.mj_step once per tick and never sleeps "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-571).  The upstream loop sleeps for the rest of simulation_dt "
                "(deploy/deploy_mujoco53.py:2094-2098) and recomputes its learned 50 Hz policy every "
                "control_decimation steps (deploy/config/g1_53.yaml:9-10, "
                "deploy/deploy_mujoco53.py:1595-1596); this driver serves the raw model step, not that 1x-paced "
                "viewer loop",
                "reset is full: the SDK bridge calls mujoco.mj_resetData and then mujoco.mj_forward "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:521-529), restoring the MJCF model defaults.  The upstream script "
                "never resets the data and has no reset API; its single initial mj_forward is at "
                "deploy/deploy_mujoco53.py:1963.  The reset seed input is accepted for the class contract but the "
                "bridge does not use it and returns its configured seed",
                "snapshot_restore is true because the SDK bridge uses MuJoCo's mj_getState/mj_setState "
                "integration-state API (MHS/sdk/src/mhs/bridge/mujoco.py:502, :608-618, :785-812); the pinned "
                "mujoco 3.17.0 provides the API (sim.lock.json:38), and the upstream script has no snapshot or "
                "restore call, so the upstream states no such behaviour",
                "the pinned source states no seed: deploy_mujoco53.py calls no seeding function, and the "
                "deployment's random draws are the unseeded np.random.normal(0, 0.001, dq.shape) IK perturbation "
                "(deploy/deploy_mujoco53.py:479) and Python's random in the RRT planner "
                "(deploy/rrt/RRT_star.py:78-82), neither of which the served step runs; no determinism or seed "
                "control is claimed and no repeat-run state-hash comparison is stated",
                "the world state exposes time_ms, qpos, qvel, ctrl, tick, timestep_ms, seed and a native checkpoint "
                "only (MHS/sdk/src/mhs/bridge/mujoco.py:489-499); derived arrays (body poses, contact forces, "
                "actuator forces) and the four IMU sensors (resources/g1/g1_53dof.xml:890-895) are not served",
                "the upstream deployment loads a learned policy from pre_train/g1/policy.pt "
                "(deploy/config/g1_53.yaml:2) and runs arm, finger and squat controllers plus an interactive command "
                "queue (deploy/deploy_mujoco53.py:1956-1960, :1977-1978, :2047); this driver serves the model's "
                "direct 53-element control input, not that controller stack",
                "the 53 motors declare no ctrlrange (resources/g1/g1_53dof.xml:812-887), so action.ctrl is "
                "operator_required (MHS/sdk/src/mhs/bridge/mujoco.py:234-277): the endpoint refuses a step that "
                "sets it until the site's site-limits.json bounds it, and site-limits.example.json is operator "
                "example data, not a model bound",
                "no physical Unitree G1 was compared; F3 validation against hardware is not claimed",
            ],
        },
    }
