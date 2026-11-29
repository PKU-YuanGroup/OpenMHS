"""OpenMHS driver for gh.jumpei-arima/navigation_simulator_for_mobile_robot: the Nsmr-v1 navigation simulator.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives
``cap.world.step.v1`` (``{ticks, action}`` with ``action.values`` bounded by the environment's Box action space),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment object.
The device is simulated (R0): it has no hardware backend, no machine to stop and no operator-required limit.

The upstream package is a legacy ``gym`` environment (``gym>=0.10.5``, ``requirements.txt:1``) with numpy
(``requirements.txt:2``) and a Cython raycasting extension (``setup.py:13-15``).  The ``fake`` backend is this
package's pure Python stand-in for ``NsmrGymEnv``; package code does not import the clone.  A backend name that
``backends`` does not list (``sim``) is served by ``gym.make(env_id)`` through GymnasiumBridge.
``env_module = "nsmr.envs"`` makes the bridge import that module before the lookup, and its module body runs the
legacy-gym ``register`` call at ``nsmr/envs/__init__.py:1-11``.  ``reset`` returns only the observation and
``step`` returns the four-tuple (``nsmr/envs/NsmrGymEnv.py:53-72``).  That sim path was not run in this workspace.

Every Fact and every fidelity constant cites a line of the clone at the pinned commit
(4727fa696f363e88d757c0896f1c3f0dacc83af3).  The class-level ``fidelity`` is the fake backend's contract (an F0
pure-Python stand-in that copies the kinematic step but not the raycasting, noise, collision or renderer code);
``fidelity_by_backend["sim"]`` is the real upstream simulator's own contract (F0: the kinematic ``NSMR`` unicycle
with the Cython ``Raycasting`` extension).  This package is model-authored and unreviewed.  The checks run here use
the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "nsmr/envs/NsmrGymEnv.py"
SIM = "nsmr/envs/nsmr.py"
ROBOT = "nsmr/robots/robot.json"


class NsmrGym(GymnasiumDriver):
    device_id = "nsmr-gym"
    env_id = "Nsmr-v1"
    env_module = "nsmr.envs"    # importing it runs register(...) at nsmr/envs/__init__.py:1-11
    native = "nsmr.envs.NsmrGymEnv:NsmrGymEnv"
    backends = {"fake": ".fake:FakeNsmrGymEnv"}
    action_space_ref = f"{ROBOT}:3-6"
    display_name = "NSMR Nsmr-v1 (2D mobile robot navigation simulator)"
    vendor, model = "Jumpei Arima", "Nsmr-v1"
    tags = ["navigation", "mobile-robot", "lidar", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("Importing nsmr.envs runs the module-level register call: line 1 imports register from "
             "gym.envs.registration and lines 7-11 call register(id='Nsmr-v1', "
             "entry_point='nsmr.envs.NsmrGymEnv:NsmrGymEnv', max_episode_steps=500), so importing the module "
             "makes the id available to gym.make",
             source="upstream_code", ref="nsmr/envs/__init__.py:1-11"),
        Fact("Nsmr-v1 is registered with entry_point nsmr.envs.NsmrGymEnv:NsmrGymEnv and max_episode_steps=500",
             source="upstream_code", ref="nsmr/envs/__init__.py:7-11"),
        Fact("The observation space is a Dict of a lidar Box with num_range elements from min_range to max_range "
             "and a target Box with bounds [0.0, -1.0, -1.0] to [100.0, 1.0, 1.0]", source="upstream_code",
             ref=f"{ENV}:119-127"),
        Fact("The action space is a Box of two values, linear velocity between min_linear_velocity and "
             "max_linear_velocity and angular velocity between min_angular_velocity and max_angular_velocity, both "
             "read from the robot configuration", source="upstream_code", ref=f"{ENV}:128-134"),
        Fact("The bundled robot configuration sets radius 0.3, linear velocity limits 0.0 and 1.0, and angular "
             "velocity limits -1.0 and 1.0", source="upstream_code", ref=f"{ROBOT}:2-6"),
        Fact("The bundled robot configuration sets linear acceleration 0.5 and angular acceleration 1.0",
             source="upstream_code", ref=f"{ROBOT}:7-8"),
        Fact("The bundled lidar configuration has 720 rays, range 0.1 to 30.0, max_angle 1.5707963267948966 and "
             "angle_increment 0.004363323129985824", source="upstream_code", ref=f"{ROBOT}:17-22"),
        Fact("NsmrGymEnv constructs NSMR with only robot and layout", source="upstream_code", ref=f"{ENV}:25"),
        Fact("NSMR's constructor default timestep is dt=0.1 s and it is stored as the simulator's DT",
             source="upstream_code", ref=f"{SIM}:12-18"),
        Fact("NSMR.update runs add_bias, stuck, check_action, state_transition and add_noise in that order",
             source="upstream_code", ref=f"{SIM}:71-77"),
        Fact("check_action limits the change of each velocity by max_linear_acceleration*DT or "
             "max_angular_acceleration*DT and then clamps both to the robot's velocity limits",
             source="upstream_code", ref=f"{SIM}:79-86"),
        Fact("state_transition integrates the unicycle pose in closed form and normalizes the heading",
             source="upstream_code", ref=f"{SIM}:88-98"),
        Fact("reset_pose draws a random pose until it is collision free and a random target",
             source="upstream_code", ref=f"{SIM}:48-59"),
        Fact("reset_noise_param draws the noise parameters from numpy's global random module",
             source="upstream_code", ref=f"{SIM}:61-69"),
        Fact("get_lidar returns num_range readings from the Raycasting map, with oversight and range noise",
             source="upstream_code", ref=f"{SIM}:139-152"),
        Fact("get_relative_target_position returns [distance, sin(theta), cos(theta)]",
             source="upstream_code", ref=f"{SIM}:154-162"),
        Fact("The reward is goal_reward when the distance is below the robot radius, -collision_penalty on a "
             "collision and otherwise alpha times the distance change; a stop_penalty is subtracted when there is "
             "no progress, and beta/(2*pi)*abs(theta) for the heading error", source="upstream_code",
             ref=f"{ENV}:83-98"),
        Fact("is_done is true at max_steps, on a collision or after the goal", source="upstream_code",
             ref=f"{ENV}:100-108"),
        Fact("reset returns only the observation and step returns the legacy 4-tuple (observation, reward, done, "
             "info)", source="upstream_code", ref=f"{ENV}:53-72"),
        Fact("NsmrGymEnv.seed assigns self.np_random and returns [seed]", source="upstream_code",
             ref=f"{ENV}:113-115"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (spec 05-fidelity section 2).  The stand-in copies the upstream's closed-form
    #: kinematic step (fake.py:127-153; nsmr/envs/nsmr.py:88-98) but never calls the upstream NSMR, the Cython
    #: Raycasting extension or the noise, collision and renderer code, so its engine and gaps say that.
    fidelity = {
        "engine": "analytic:FakeNsmrGymEnv (pure Python 2D kinematic stand-in; no Cython Raycasting)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws its start pose and target from Python's random.Random(seed) (fake.py:191-196), "
                     "so one seed repeats its trajectory; the upstream NsmrGymEnv.seed only assigns self.np_random "
                     "while NSMR draws from numpy's global random module (NsmrGymEnv.py:113-115; nsmr.py:61-69, "
                     "100-124, 139-152, 164-169), so the seeded control is the fake's and not the upstream "
                     "simulator's",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "partial",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake copies the upstream's closed-form 2D unicycle step and its acceleration "
            "and velocity clamps (fake.py:127-153; nsmr.py:79-98) but has no rigid-body dynamics, contacts, forces "
            "or actuator model, and it never calls the upstream NSMR or the Cython Raycasting extension",
            "the fake does not raycast the bundled 10 m x 10 m map; it returns the real 720 lidar values "
            "(robot.json:18) as placeholder readings all at max_range (fake.py:160-165), so its observations are "
            "not the upstream's occupancy raycast (nsmr/obs/raycasting.pyx:23-81)",
            "the fake does not model the upstream sensor and actuator noise, the stuck state, the lidar oversight "
            "events or collisions (fake.py:167-189; nsmr.py:100-152); its trajectories are not compared with the "
            "upstream's",
            "reset is partial: the fake clears t, pose, target, noise state and goal but keeps its previous velocity "
            "command, which its acceleration limit reads (fake.py:117-149)",
            "no rendering: the fake's render returns None (fake.py:156-158) while the upstream uses Renderer "
            "(NsmrGymEnv.py:30-33, 74-75)",
            "no wall-clock pacing: realtime_factor 0, only commands advance simulated time (100 ms per tick)",
            "snapshot and restore are not offered: the fake exposes no get_state or set_state",
            "no physical device is modelled and the fake was not compared with the upstream simulator",
        ],
    }
    #: The sim backend is the family's default ``gym.make("Nsmr-v1")`` after ``env_module`` runs the registration
    #: (nsmr/envs/__init__.py:1-11); this is the real upstream simulator's complete contract.  Every value cites the
    #: clone at the pinned commit; a value the upstream does not state is recorded in ``gaps``.
    fidelity_by_backend = {
        "sim": {
            # NSMR.update runs the closed-form 2D unicycle transition (nsmr.py:71-77, 88-98) and the lidar is the
            # Cython Raycasting extension (nsmr/obs/raycasting.pyx:23-81); there is no external physics engine.
            "engine": "custom:NSMR (2D kinematic unicycle; Cython nsmr.obs.Raycasting)",
            # F0 from the level table: state_transition integrates the pose in closed form (nsmr.py:88-98) and
            # is_collision is an occupancy lookup (nsmr.py:129-137); there are no rigid-body dynamics or contacts.
            "fidelity_level": "F0",
            "determinism": {
                # NsmrGymEnv.seed assigns self.np_random (NsmrGymEnv.py:113-115); NSMR draws every random value from
                # numpy's global module (nsmr.py:61-69, 100-124, 139-152, 164-169), which that seed does not control.
                "kind": "statistical",
                "seed_control": "none",
                "notes": "NsmrGymEnv.seed assigns self.np_random and returns [seed] (NsmrGymEnv.py:113-115), but "
                         "NSMR draws reset poses and targets, noise parameters, biases, stuck timing and lidar noise "
                         "from numpy's global random module (nsmr.py:61-69, 100-124, 139-152, 164-169), which the "
                         "seed does not control; a reset/seed value is recorded but the simulator is statistical "
                         "and a run is not reproducible from it",
            },
            # NSMR is constructed without dt (NsmrGymEnv.py:25), so its default dt=0.1 s applies (nsmr.py:12-18) and
            # every update integrates that DT (nsmr.py:79-98).  The clone states no simulation frame-skip or
            # action-repeat constant; the renderer's 20-ray skip is render-only (renderer.py:6).
            "timestep_ms": 100.0,
            # step advances one update per call and never sleeps (NsmrGymEnv.py:62-72); the clone states no realtime
            # factor, so 0 is the defined "not paced" value (MHS/spec/05-fidelity.md FID-013).
            "realtime_factor": 0,
            # Only a command advances simulated time: step increments t and calls NSMR.update once
            # (NsmrGymEnv.py:62-72); there is no free-running loop or external clock.
            "clock": "lockstep",
            # reset clears t, pose, noise parameters and episode flags (NsmrGymEnv.py:53-60), but NSMR.pre_action,
            # the acceleration-limit state, is initialized only in set_config (nsmr.py:35) and updated in update
            # (nsmr.py:77); reset does not clear it or numpy's random stream, so the reset is partial.
            "reset": "partial",
            # NsmrGymEnv defines reset, step, render, close and seed (NsmrGymEnv.py:53-115) and no get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: NSMR.state_transition integrates the 2D unicycle pose in closed form "
                "(nsmr.py:88-98) and is_collision is an occupancy-grid lookup (nsmr.py:129-137) that returns "
                "false outside the map; no rigid-body dynamics, contacts, forces, actuator dynamics or 3D geometry "
                "are modelled, so F1 is not claimed",
                "the lidar is a 2D occupancy-map raycast through the Cython Raycasting extension "
                "(raycasting.pyx:23-81) with range, position, heading and oversight noise (nsmr.py:139-152); it "
                "models no beam divergence, reflectance, 3D scene, latency or a real lidar",
                "the actuator is the commanded linear/angular velocity after acceleration and velocity clamps "
                "(nsmr.py:79-86); velocity bias, heading drift and stuck/escape events are stochastic model terms "
                "(nsmr.py:100-124), not measured actuator dynamics",
                "NsmrGymEnv.seed only assigns self.np_random (NsmrGymEnv.py:113-115); NSMR draws from numpy's global "
                "generator (nsmr.py:61-69, 100-124, 139-152, 164-169), so cap.world.seed.v1 and reset(seed) do not "
                "make a run repeat; no seeded or exact determinism is claimed",
                "reset is partial: NsmrGymEnv.reset clears t, pose, noise parameters and episode flags "
                "(NsmrGymEnv.py:53-60) but not NSMR.pre_action (nsmr.py:35, 77), and it does not reset numpy's "
                "random stream; the first post-reset step starts from the previous velocity command",
                "no wall-clock pacing: the clone states no simulation wall-clock duration, realtime factor or "
                "step/action-repeat constant (its 50 fps video metadata and Renderer.SKIP_RENDER=20 are "
                "render-only: NsmrGymEnv.py:12; renderer.py:6); a step is one 100 ms update and commands alone "
                "advance the model (NsmrGymEnv.py:62-72; nsmr.py:71-98)",
                "snapshot and restore are not offered: the environment defines reset, step, render, close and seed "
                "(NsmrGymEnv.py:53-115) and no get_state/set_state",
                "the served environment is the bundled default robot and simple_map (NsmrGymEnv.py:14-16) on a "
                "10 m x 10 m occupancy grid (nsmr/layouts/simple_map.json:2-4); other robots and layouts are not "
                "the deployed simulator",
                "no physical mobile robot is modelled and the simulator was not validated against one; F3 is not "
                "claimed",
            ],
        },
    }
