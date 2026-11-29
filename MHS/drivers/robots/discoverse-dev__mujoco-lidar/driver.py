"""OpenMHS driver for gh.discoverse-dev/mujoco-lidar: the Unitree G1 LiDAR scene (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene and the bridge derives the whole contract
from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [nu numbers]}}``; each ``ctrl`` is
bounded per actuator by the model's ``actuator_ctrlrange`` (29 position actuators, one per joint, whose range is the
joint range through ``inheritrange="1"``) and the bridge steps ``mj_step`` that many times.  ``cap.world.reset.v1``
runs ``mj_resetData``/``mj_forward`` and returns the model defaults; the state is
``{time_ms, qpos, qvel, ctrl, tick, timestep_ms, seed}``.

The card lists five scenes.  This package serves the card's main model, ``models/scene_g1.xml`` (``models[0]``), the
scene the G1 example loads (``examples/unitree_g1.py:15``): it includes the G1 MJCF model, which carries a site named
``lidar`` (``models/unitree_g1/g1_mjx_feetonly.xml:265``), and it has 29 position actuators whose control ranges are
the joint ranges (``:13``, ``:388-422``).  The LiDAR scan itself is not part of ``cap.world.*``: the upstream wrapper
turns two ray-angle arrays into a distance array of the same shape (``docs/en/API.md:33-47``), and neither the
standard nor this family carries that array.  It is therefore NOT COVERED (see RESULT.json); the package serves the
simulated world the scan would be taken in, not the range image.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The gate cannot install MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco``
module (fake.py); it reads the same model file for the model shape but its integration is a placeholder, not
MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's F0 contract; ``fidelity_by_backend["sim"]`` is the
real simulator's F1 contract (the real ``mujoco`` module loading the same scene with ``MjModel.from_xml_path`` and
stepping it with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file; ``sim.lock.json`` records the orchestrator's run of that backend.  The
model file is read from the read-only clone at the pinned commit; the package copies neither the model nor its assets
and never imports the upstream package.  Every Fact cites a line of the clone at commit
e6b879df4b96daaed30ef10fe02650d29048fa9b.  This package is model-authored and unreviewed: it is checked on the fake
backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "models/scene_g1.xml"
ROBOT = "models/unitree_g1/g1_mjx_feetonly.xml"
SHARED = "models/scene.xml"
EXAMPLE = "examples/unitree_g1.py"
#: The card's main scene, relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/discoverse-dev/mujoco-lidar/" + SCENE


class LidarScene(MujocoDriver):
    device_id = "mujoco-lidar"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "MuJoCo-LiDAR Unitree G1 scene (MuJoCo model)"
    vendor, model = "DISCOVERSE", "MuJoCo-LiDAR G1 scene"
    tags = ["mujoco", "simulation", "lidar", "unitree-g1", "world", "scene"]
    facts = [
        Fact("The card's main scene includes the Unitree G1 MJCF model", source="upstream_code", ref=f"{SCENE}:2"),
        Fact("The card's main scene also includes the shared obstacle and ground scene scene.xml", source="upstream_code",
             ref=f"{SCENE}:3"),
        Fact("The G1 model integrates with the Euler scheme at a 0.002 s timestep", source="upstream_code",
             ref=f"{ROBOT}:4"),
        Fact("The G1 model carries a site named 'lidar' on the torso at position 0 0 0.405", source="upstream_code",
             ref=f"{ROBOT}:265"),
        Fact("The body tree has a freejoint named floating_base_joint and 29 named hinge joints", source="upstream_code",
             ref=f"{ROBOT}:136-358"),
        Fact("The actuator section has 29 position actuators, one per leg, waist, arm and wrist joint",
             source="upstream_code", ref=f"{ROBOT}:388-422"),
        Fact("The position actuator default sets inheritrange to 1, so an actuator's ctrlrange is its joint range: "
             "the hip pitch -2.5307 to 2.8798, the hip roll -0.5236 to 2.9671 and the knee -0.087267 to 2.8798",
             source="upstream_code", ref=f"{ROBOT}:13-27"),
        Fact("The scene's home keyframe supplies a qpos and ctrl starting pose", source="upstream_code",
             ref=f"{SCENE}:5-21"),
        Fact("The included scene.xml adds a ground plane and four wall boxes around the robot", source="upstream_code",
             ref=f"{SHARED}:19-23"),
        Fact("The G1 example loads models/scene_g1.xml", source="upstream_code", ref=f"{EXAMPLE}:15"),
        Fact("The G1 example constructs MjLidarWrapper for that model with site_name 'lidar'", source="upstream_code",
             ref=f"{EXAMPLE}:66-71"),
        Fact("MjLidarWrapper takes the MuJoCo model and the name of the LiDAR site", source="vendor_doc",
             ref="docs/en/API.md:19-23"),
        Fact("MjLidarWrapper.trace_rays traces rays and returns a distance array with the same shape as the theta and "
             "phi ray angles", source="vendor_doc", ref="docs/en/API.md:33-47"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it parses the same
    #: MJCF for the model shape but integrates a placeholder first-order motion, so it has no rigid-body dynamics and
    #: cannot claim the model's F1.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores its zero state and mj_step applies "
                     "the same first-order update for the same ctrl sequence, so a run repeats exactly. The bridge's "
                     "reset accepts a seed for the class contract but does not use it. That repeatability is the "
                     "placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads the model's <option timestep=".002"> (models/unitree_g1/g1_mjx_feetonly.xml:4) and advances
        # data.time by it, so the stand-in's step is the model's 2 ms step, not a number of fake.py.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It reads the "
            "model file for the 29 position actuators, their control ranges and the qpos/qvel layout "
            "(models/unitree_g1/g1_mjx_feetonly.xml:13-27, :388-422) but integrates a placeholder first-order motion "
            "of each actuated joint toward its control target, so it computes no inertia, torque, gravity, contact, "
            "friction, equality or actuator dynamics and produces no MuJoCo trajectory",
            "the stand-in loads no mesh or texture of the asset directory (models/scene_g1.xml:2-3) and resolves "
            "no contact, equality, tendon, sensor or camera; the scene's ground plane and wall boxes "
            "(models/scene.xml:19-23) are not part of its state",
            "NOT COVERED: the LiDAR range image (one distance per ray, the same shape as the theta and phi arrays) "
            "and the point cloud that MjLidarWrapper.trace_rays produces; cap.world.step.v1 and cap.world.reset.v1 "
            "carry the world state only, so the scan, the scan patterns, the cpu/taichi/jax/warp backends, the cutoff "
            "distance and the sensor pose are not exposed by this package",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the fake was not compared with the real engine, and no physical G1 robot or LiDAR was modelled or "
            "validated: F3 is not claimed",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library, loads models/scene_g1.xml with MjModel.from_xml_path and
    #: steps it with mujoco.mj_step; the upstream G1 example loads that scene (examples/unitree_g1.py:15), builds
    #: the model (:126) and steps it (:171).  Each value cites the upstream line that states it; where the clone
    #: states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the library the example imports (examples/unitree_g1.py:5) and steps on the same scene
            # (examples/unitree_g1.py:15, :126, :171); models/scene_g1.xml:1 names the scene and :2 includes the G1
            # model, whose <option> selects the Euler integrator at .002 s
            # (models/unitree_g1/g1_mjx_feetonly.xml:4).
            "engine": "mujoco:scene_g1 (mujoco.mj_step on models/scene_g1.xml)",
            # F1: mj_step integrates the G1 rigid bodies and the model's explicit contact pairs
            # (models/unitree_g1/g1_mjx_feetonly.xml:377-382); the G1 default sets contype=0 and conaffinity=0
            # (:10), so the scene's wall boxes (models/scene.xml:19-23) do not contact the robot.  The model has
            # 29 position actuators (:388-422) and joint damping, frictionloss, armature and actuatorfrcrange
            # defaults (:12-27).  Not F2: the served state exposes no sensor or noise model and no actuator
            # dynamics beyond the model's ideal position servos; the model's sensors (:424-448) and site (:265) are
            # not read by the bridge.
            "fidelity_level": "F1",
            "determinism": {
                # The clone calls no seed for the MJCF physics.  Its np.random.seed calls are in example tests
                # that sample ray indices (examples/test/test_hfield.py:35, examples/test/test_speed.py:28), and
                # terrain_generator's seed is commented out (examples/terrain_generator.py:127) with unseeded numpy
                # draws at :132; none runs in this bridge.  The served reset is mj_resetData and ignores
                # cap.world.reset.v1's seed, so no seed selects or replays a trajectory.  The clone states no
                # determinism claim, so this contract makes none.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for the MJCF physics: the served "
                         "path calls no seed. Its np.random.seed calls are in example tests that sample ray indices "
                         "(examples/test/test_hfield.py:35, examples/test/test_speed.py:28), and "
                         "terrain_generator's seed is commented out (examples/terrain_generator.py:127) with "
                         "unseeded numpy draws at :132; none runs in this bridge. The bridge's reset restores the "
                         "model defaults with mj_resetData and ignores cap.world.reset.v1's seed, so no seed selects "
                         "or replays a trajectory. MuJoCo's repeatability from one state for a fixed build, model and "
                         "options is not stated by the clone and was not tested here",
            },
            # models/scene_g1.xml:2 includes the G1 model, whose <option timestep=".002">
            # (models/unitree_g1/g1_mjx_feetonly.xml:4) is the 2 ms physics step; the SDK bridge reads
            # model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181).  The G1 example overrides it to
            # 0.004 (examples/unitree_g1.py:133) for its controller loop; that loop is not the served backend,
            # and the gap below says so.
            "timestep_ms": 2.0,
            # The upstream example sleeps to hold near wall time (examples/unitree_g1.py:201-203), but the served
            # backend is the SDK bridge's step loop, which never sleeps
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568-570).  The clone states no realtime_factor, so the contract
            # says 0 and the gaps state that there is no wall-clock pacing.
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step, as it advances in the upstream loop at
            # examples/unitree_g1.py:171; the SDK bridge steps only when called
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568-570).
            "clock": "lockstep",
            # The SDK bridge reset is mj_resetData + mj_forward and restores the model defaults
            # (MHS/sdk/src/mhs/bridge/mujoco.py:526-528).  The upstream example resets to the home keyframe with
            # mj_resetDataKeyframe (examples/unitree_g1.py:129), which is not the served reset.
            "reset": "full",
            # The pinned real mujoco (sim.lock.json:44 resolves mujoco==3.17.0) provides
            # mj_getState/mj_setState/mj_stateSize, so the bridge restores mjSTATE_INTEGRATION
            # (MHS/sdk/src/mhs/bridge/mujoco.py:615-617).  The clone states nothing about snapshot/restore; see
            # gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with the model's explicit contacts only: mj_step integrates the G1 rigid "
                "bodies and the model's explicit contact pairs (foot/ground, hand/thigh and foot/foot) "
                "(models/unitree_g1/g1_mjx_feetonly.xml:377-382) with the model's 29 position actuators (:388-422) "
                "and joint damping, frictionloss, armature and actuatorfrcrange defaults (:12-27). The G1 default "
                "sets contype=0 and conaffinity=0 (:10), so the scene's wall boxes (models/scene.xml:19-23) and "
                "other geoms outside those explicit pairs do not contact the G1; contact, friction, inertia and "
                "actuator parameters are the model file's and were not validated against a physical G1. The "
                "bridge's world state carries time, qpos, qvel and ctrl plus its checkpoint, not the model's "
                "sensors (:424-448) or site (:265), so no sensor, camera or noise model is served and F2 is not "
                "claimed",
                "the upstream G1 example's controller loop is NOT COVERED: it overrides mj_model.opt.timestep to "
                "0.004 (examples/unitree_g1.py:133), uses ctrl_dt 0.02 (:131) and n_substeps 5 (:140), and drives "
                "data.ctrl from an ONNX policy (:96-105); this package loads the model at its stated 0.002 s step "
                "(models/unitree_g1/g1_mjx_feetonly.xml:4) and serves raw mj_step ticks with the caller's ctrl",
                "NOT COVERED: the LiDAR range image (one distance per ray, the same shape as the theta and phi "
                "arrays) and the point cloud that MjLidarWrapper.trace_rays produces; cap.world.step.v1 and "
                "cap.world.reset.v1 carry the world state only, so the scan, the scan patterns, the "
                "cpu/taichi/jax/warp backends, the cutoff distance and the sensor pose are not exposed by this "
                "package",
                "the served reset is mj_resetData + mj_forward and restores the model defaults, not the home "
                "keyframe the upstream example installs with mj_resetDataKeyframe (examples/unitree_g1.py:129)",
                "the clone states no determinism claim or seed control for the MJCF physics: the served path calls "
                "no seed. Its np.random.seed calls are in example tests that sample ray indices "
                "(examples/test/test_hfield.py:35, examples/test/test_speed.py:28), and terrain_generator's seed is "
                "commented out (examples/terrain_generator.py:127) with unseeded numpy draws at :132; none runs in "
                "this bridge. The served reset ignores cap.world.reset.v1's seed, so no seed replays a trajectory; "
                "MuJoCo's repeatability from one state for a fixed build, model and options is not stated by the "
                "clone and was not tested here",
                "no wall-clock pacing: realtime_factor 0 is the SDK bridge's lockstep deployment. The upstream G1 "
                "example sleeps to hold near wall time (examples/unitree_g1.py:201-203), but the served sim backend "
                "does not run that loop; simulated time advances only by the model's 2 ms mj_step "
                "(models/unitree_g1/g1_mjx_feetonly.xml:4)",
                "the clone states nothing about snapshot/restore; the served snapshot is the SDK bridge's MuJoCo "
                "integration-state codec (mj_getState/mj_setState; sim.lock.json:44 pins mujoco==3.17.0), and it "
                "does not certify callbacks, plugins, RNG or hardware fidelity",
                "no physical G1 robot or LiDAR was compared or measured: the clone is a simulation and LiDAR "
                "simulation library with no hardware record, and F3 is not claimed",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in (fake.py) and "
                "was not compared with this simulator",
            ],
        },
    }
