"""OpenMHS driver for gh.aicrowd/real_robots: the REALRobot2020 Kuka tabletop simulation.

A GymnasiumDriver is configuration only: ``env_id`` names a registered
environment and the Gymnasium bridge derives the contract from the
environment's spaces.  The upstream class is ``real_robots.envs.env:REALRobotEnv``
(env.py:27), a legacy Gym environment whose ``action_type='joints'``
configuration exposes a ``Dict`` action space with a nine-element
``joint_command`` Box and a one-value ``render`` MultiBinary flag
(env.py:57-61).  ``cap.world.step.v1`` therefore takes
``{ticks, action}`` with ``action.joint_command`` as nine numbers in radians
and ``action.render`` as one 0/1 integer; ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is
simulated (R0): there is no hardware backend, no e-stop path to a machine and
no operator-required limit.

The sim backend is ``open_sim`` (``sim.py``). It calls ``gym.make(env_id)``
with the registration kwargs and re-publishes depth and the segmentation
masks as uint8 frames of their sample bytes, so the bridge serves them as
frame descriptors. ``env_module`` still names ``real_robots``, whose import
runs the registration loop. setup.py:24-31 declares gym and pybullet without
versions; the deployment record pins PyBullet 3.2.7 (sim.lock.json:36,57).
The class-level ``fidelity`` describes the fake, which is kinematic and uses
a smaller camera stand-in, so the package claims F0 and lists every difference
in ``gaps``. ``fidelity_by_backend["sim"]`` describes the real PyBullet
environment behind that factory. This package is model-authored and
unreviewed. The fake is checked by the gate. ``sim.lock.json`` is the record
of the gate on the real simulator.
"""

from mhs.driver import Fact, GymnasiumDriver

from .sim import open_sim

ENV = "real_robots/envs/env.py"
ROBOT = "real_robots/envs/robot.py"
README = "README.md"
ENVIRONMENT = "environment.md"
INIT = "real_robots/__init__.py"
VIDEOMAKER = "real_robots/videomaker.py"


class RealRobot(GymnasiumDriver):
    """The REALRobot2020 R1 (extended observations) joints environment as a simulated R0 device."""

    device_id = "real-robots"
    env_id = "REALRobot2020-R1J3-v0"
    #: Importing real_robots runs the register loop at real_robots/__init__.py:16-28, so the bridge imports it
    #: before gym.make; the registration module is the package itself, not a submodule.
    env_module = "real_robots"
    env_kwargs = {"additional_obs": True, "objects": 3, "action_type": "joints"}
    native = "real_robots.envs.env:REALRobotEnv"
    #: ``sim`` is a callable, so the locked string backends stay the fake entry.
    #: Gate G2 compares backends only when every entry is a string.
    backends = {"fake": ".fake:FakeREALRobotEnv", "sim": open_sim}
    display_name = "REALRobot2020 Kuka iiwa tabletop (PyBullet simulation)"
    vendor, model = "AIcrowd", "REALRobot2020"
    tags = ["kuka", "iiwa", "manipulation", "pybullet", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The REALRobot environment is a standard gym environment with a 7DoF Kuka arm, a 2DoF gripper "
             "and a table with 3 objects", source="vendor_doc", ref=f"{README}:104-105"),
        Fact("The action is a vector of 9 joint positions in radians; the two gripper joints range from 0 to "
             "+pi/2 and are coupled so the second is at most twice the first", source="vendor_doc",
             ref=f"{ENVIRONMENT}:8-10"),
        Fact("The environment registers 18 REALRobot2020 ids and creates them through "
             "real_robots.envs:REALRobotEnv with additional_obs, objects and action_type keyword arguments",
             source="upstream_code", ref=f"{INIT}:16-28"),
        Fact("The module the bridge imports for env_id is real_robots itself: its import runs the "
             "gym.envs.registration.register loop before gym.make is called", source="upstream_code",
             ref=f"{INIT}:11-28"),
        Fact("Importing real_robots also copies real_robots/data/kuka_gripper_description into pybullet_data when "
             "that directory is absent, writing into the installed pybullet_data package", source="upstream_code",
             ref=f"{INIT}:48-67"),
        Fact("The environment imports pybullet_envs.scene_abstract and pybullet_envs.env_bases, and robot.py imports "
             "the top-level robot_bases module and pybullet_data", source="upstream_code", ref=f"{ROBOT}:1-3"),
        Fact("EyeCamera.renderTarget calls pybullet.getCameraImage with renderer=pybullet.COV_ENABLE_TINY_RENDERER "
             "and reshapes the 240x320 RGBA image and depth map", source="upstream_code", ref=f"{ENV}:553-567"),
        Fact("Importing real_robots reaches videomaker.py, which imports cv2 and interval at module scope; OpenCV "
             "is not declared in setup.py", source="upstream_code", ref=f"{VIDEOMAKER}:4-6"),
        Fact("REALRobotEnv defaults to render=False, objects=3, action_type='joints' and additional_obs=True",
             source="upstream_code", ref=f"{ENV}:36-37"),
        Fact("With action_type='joints' the action space is a Dict with 'joint_command' (the 9-joint Box) and "
             "'render' (MultiBinary(1))", source="upstream_code", ref=f"{ENV}:57-61"),
        Fact("Kuka builds a 9-element Box action space from min_joints and max_joints; the two gripper joints "
             "are limited to 0 and pi/2", source="upstream_code", ref=f"{ROBOT}:58-71"),
        Fact("Each step clamps the change of a joint to at most 0.2 rad for joints 1 to 5, 0.3 rad for joints "
             "6 and 7 and 0.1 rad for the two gripper joints", source="upstream_code", ref=f"{ENV}:314-321"),
        Fact("step_joints applies the joint command, advances the Bullet scene and returns "
             "(observation, reward, done, info)", source="upstream_code", ref=f"{ENV}:326-356"),
        Fact("The default reward function returns 0 for every observation", source="upstream_code",
             ref=f"{ENV}:11-12"),
        Fact("The intrinsic phase ends after 15e6 steps and an extrinsic trial after 10e3 steps",
             source="upstream_code", ref=f"{ENV}:32-34"),
        Fact("step_joints sets done when the timestep reaches intrinsic_timesteps or extrinsic_timesteps",
             source="upstream_code", ref=f"{ENV}:345-352"),
        Fact("The observation dictionary carries joint_positions, touch_sensors, retina and goal, and the "
             "extended form adds depth, mask, object_positions, goal_mask and goal_positions",
             source="upstream_code", ref=f"{ENV}:277-310"),
        Fact("The top camera image and the goal image are 240x320x3 arrays", source="vendor_doc",
             ref=f"{ENVIRONMENT}:39-40"),
        Fact("Kuka has 9 joints, 4 touch sensors and a 320 by 240 eye camera", source="upstream_code",
             ref=f"{ROBOT}:26-31"),
        Fact("The observation space declares joint_positions, touch_sensors, retina, depth, goal and, with "
             "additional_obs, mask, object_positions, goal_mask and goal_positions with the Kuka dimensions",
             source="upstream_code", ref=f"{ROBOT}:81-99"),
        Fact("The Bullet scene uses gravity 9.81, a timestep of 0.005 s and frame_skip 1", source="upstream_code",
             ref=f"{ENV}:202-204"),
        Fact("reset resets the simulation, sets gravity to (0, 0, -9.81), resets the timestep to 0 and returns "
             "the observation", source="upstream_code", ref=f"{ENV}:206-219"),
        Fact("The installation requires gym, pybullet and numpy (plus Click, tqdm, aicrowd-api, pillow and "
             "pyinterval); it declares no serial, VISA or socket dependency", source="upstream_code",
             ref="setup.py:24-31"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation stays readable")
    #: The complete fidelity contract of the model as deployed (spec 05-fidelity section 2).  The
    #: bridge derives the engine and timestep; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "pybullet:REALRobot2020",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake accepts reset(seed=...) and uses the seed for its synthetic tabletop object "
                     "positions; the upstream REALRobotEnv.reset() takes no seed (env.py:206) and the upstream "
                     "PyBullet path would not reproduce that seed, so only the fake is seeded",
        },
        "timestep_ms": 5.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic stand-in for the PyBullet model: no rigid-body dynamics, contacts, friction, object "
            "physics or rendered camera; joint positions follow the commanded targets with the upstream "
            "per-step clamp (env.py:314-321)",
            "the retina, depth, mask and goal arrays are 24x32 (three channels for images) instead of the "
            "device's 240x320x3 and 240x320 (robot.py:30-31,86-95); their values are synthetic test data, "
            "not camera or sensor readings",
            "the fake accepts reset(seed, options) and seeds its synthetic object positions; the upstream "
            "REALRobotEnv.reset() takes no seed (env.py:206), so the upstream PyBullet path does not reproduce "
            "the fake's seeded trajectories",
            "the fake returns zero goal_mask and goal_positions arrays; the upstream extended observation "
            "carries goal.mask and goal.final_state, which are None until a goal is set (env.py:97-98,307-309)",
            "no wall-clock pacing: realtime_factor 0, and ticks advance simulated time by timestep_ms only",
            "snapshot and restore are not offered: REALRobotEnv has no get_state/set_state",
            "no physical device is modelled and the model was never validated against one",
            "the fake was never compared with the upstream environment: gym and pybullet are not installed "
            "where the gate runs (setup.py:24-31)",
        ],
    }
    #: The real registered environment behind gym.make(env_id).  The class-level ``fidelity`` above is the fake's
    #: F0 contract; GymnasiumBridge selects this entry when the "sim" backend opens the registered class.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:REALRobot2020",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "REALRobotEnv.reset() takes no seed argument (env.py:206-219). The wrapper can call "
                         "legacy env.seed() before that unseeded native reset (sim.py:126-141). Seed control of "
                         "the physics transition is unverified (env.py:326-342). The saved run agreed at all nine "
                         "observations and state hashes, and that measurement is not a seed path",
            },
            "timestep_ms": 5.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "PyBullet rigid-body dynamics and contacts at a fixed 0.005 s timestep with frame_skip 1 "
                "(env.py:202-204); no actuator, friction or contact model was validated against the physical "
                "tabletop",
                "The deployed simulator uses PyBullet 3.2.7. The pin is the deployment record "
                "(sim.lock.json:36,57). setup.py:24-31 declares pybullet without a version",
                "The wrapper can call legacy env.seed() before the unseeded native reset. Seed control of the "
                "physics transition is unverified (sim.py:126-141, env.py:206-219,326-342)",
                "camera, depth and segmentation images use PyBullet's synthetic camera (env.py:553-567); they are "
                "not calibrated against a physical camera. The upstream depth box is a floating image and the "
                "mask boxes are integers (robot.py:88-95). The sim adapter packs depth as little-endian float32 "
                "bytes and mask and goal_mask as little-endian int32 bytes, and refuses a sample it cannot "
                "represent (sim.py:40-71,157-183). The bridge publishes a uint8 frame of at least 16384 samples "
                "as a frame descriptor, and cap.world.render.v1 serves those bytes as a lossless PNG "
                "(MHS/sdk/docs/bridges.md:290-320)",
                "The four touch readings take the maximum qualifying contact force at each skin patch "
                "(robot.py:131-163)",
                "goal_mask and goal_positions are None until a goal is set (env.py:97-98,307-309), although the "
                "declared spaces describe an image Box for goal_mask and a Dict of per-object Boxes for "
                "goal_positions (robot.py:74-78,94-97)",
                "no snapshot/restore: REALRobotEnv exposes no get_state/set_state",
                "the real simulator was not compared with the fake backend or a physical device, and no human "
                "review has checked this contract",
            ],
        },
    }
