"""OpenMHS driver for gh.ll7/robot_sf_ll7: the Robot SF single-robot Gymnasium environment.

Robot SF is a social-navigation simulation and benchmarking package.  ``RobotEnv`` is its Gymnasium environment
facade: a differential-drive robot takes commanded linear and angular accelerations in a crowd, and ``reset`` /
``step`` return the fused sensor observation and the Gymnasium five-tuple.  A ``GymnasiumDriver`` is configuration
only: ``env_id`` names the upstream environment and the bridge derives the ``cap.world.*`` contract from the
environment's spaces.  Here the action space is the robot's ``Box`` of two acceleration commands and the step action
is ``{"values": [linear_acceleration, angular_acceleration]}``; ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.

The device is simulated (R0): there is no hardware backend, no physical stop path and no operator-required limit.
The ``fake`` backend is the package's own kinematic stand-in.  A backend name that ``backends`` does not list would
be served by ``gymnasium.make(env_id)``, but the id ``robot`` is only an entry of Robot SF's own catalog
(``robot_sf/gym_env/env_registry.py:165-174``).  ``register_env`` writes that catalog's ``_REGISTRY``
(``env_registry.py:94-116``) and the module never calls ``gymnasium.register``, so ``gymnasium.make('robot')`` raises
``NameNotFound``.  The ``sim`` backend is ``_build_sim_env``, which calls the catalog's factory
``make_robot_env`` (``env_registry.py:169``) and returns the ``RobotEnv`` that factory builds
(``environment_factory.py:262-268``, ``:672-688``).  The import stays inside the factory, so the fake backend never
loads the clone.  The sim entry is a callable, so the lock's string entry (``fake`` only) is still what G2 compares.

``fidelity`` is the fake backend's contract (F0: a kinematic placeholder, no social-force pedestrians).
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1: ``pysocialforce.Simulator``, whose
``compute_forces`` is ``fast-pysf/pysocialforce/simulator.py:308-314`` and which ``step_once`` calls at
``robot_sf/sim/simulator.py:2070``).  Every fact cites a line of the clone at commit
53721be3248600e08641a9816d094b605e3c93e4.  This package is model-authored and unreviewed: this workspace checks
the fake backend, and the orchestrator's ``--backend sim`` run is the evidence for the real ``RobotEnv``.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

REGISTRY = "robot_sf/gym_env/env_registry.py"
ROBOT_ENV = "robot_sf/gym_env/robot_env.py"
ENV_UTIL = "robot_sf/gym_env/env_util.py"
SENSOR_FUSION = "robot_sf/sensor/sensor_fusion.py"
RANGE_SENSOR = "robot_sf/sensor/range_sensor.py"
DRIVE = "robot_sf/robot/differential_drive.py"
ROBOT_STATE = "robot_sf/robot/robot_state.py"
SIM_CONFIG = "robot_sf/sim/sim_config.py"
FACTORY = "robot_sf/gym_env/environment_factory.py"
PYSF_SIM = "fast-pysf/pysocialforce/simulator.py"
PYSF_FORCES = "fast-pysf/pysocialforce/forces.py"
OCCUPANCY = "robot_sf/nav/occupancy.py"
PED_ROBOT_FORCE = "robot_sf/ped_npc/ped_robot_force.py"

#: ``cap.world.step.v1`` is long-running and not cancellable.  ``max_duration_ms`` 600000 is the binding's execution
#: budget (CORE-100, MHS/spec/core.md).  It is not a duration the simulator states.  The same number is also the
#: endpoint's cap on the caller's response deadline (CORE-103, ``hello.limits.max_command_deadline_ms``); that cap
#: bounds only the wait for a response, and it is not what this field means.  When the execution budget passes, the
#: server records ``unknown`` while the native call continues (SAFE-017, MHS/spec/04-safety.md).  This synchronous
#: bridge cannot interrupt that call.  ``RobotEnv.step`` calls ``simulator.step_once`` and then ``state.step``
#: (``robot_sf/gym_env/robot_env.py:1162`` and ``:1164``).  ``oracle_force_trace_enabled`` defaults to false
#: (``robot_sf/sim/sim_config.py:277``), so ``step_once`` calls ``pysf_sim.compute_forces``
#: (``robot_sf/sim/simulator.py:2070``).  ``SocialForce.__call__`` calls ``@njit(fastmath=True) social_force``
#: (``fast-pysf/pysocialforce/forces.py:227-247``).  ``PedRobotForceConfig.is_active`` defaults to true
#: (``robot_sf/ped_npc/ped_robot_force.py:24``) and ``PedRobotForce.__call__`` calls
#: ``@numba.njit(fastmath=True) ped_robot_force`` (``:67`` and ``:82``).  Those decorators do not pass
#: ``cache=True``.  ``reset_state`` (``robot_sf/sim/simulator.py:1848``) does not call ``compute_forces``, and
#: ``RobotState.reset`` (``robot_sf/robot/robot_state.py:106-114``) does not read the occupancy collision properties
#: that ``RobotState.step`` reads (``:127-129``).  ``docs/performance_notes.md:90`` measures ``first_step_sec`` as
#: the cold first step after reset, and ``:286`` names FastPysf JIT overhead on first use.  The source states no
#: wall-clock duration.  Seen on the real simulator on 2026-11-28 in the container of ``sim.lock.json``
#: (linux/arm64, 2 cores): reset 0.04 s, the first step 4.13 s, then 0.23 s, 0.01 s and 0.01 s.  With the class
#: bound of 5000 ms that first step can end ``unknown``.  Those times are one run on one machine, not a bound.
STEP_MAX_DURATION_MS = 600_000
#: Text shared by both fidelity contracts.  600000 stays the declared budget; it is not a simulator bound.
_EXECUTION_BUDGET_GAP = (
    "max_duration_ms 600000 on cap.world.step.v1 is the binding's execution budget (CORE-100), not a duration the "
    "simulator states and not the caller's response deadline (CORE-103 caps deadline_ms at 600000). When the budget "
    "passes, the server records unknown while the native call, which this synchronous bridge cannot interrupt, "
    "runs on (SAFE-017)"
)


def _build_sim_env(**_options):
    """Build the real upstream ``RobotEnv`` for the ``sim`` backend.

    The import is inside the factory so the fake backend never imports Robot SF.  The id ``robot`` is a catalog
    entry (``env_registry.py:165-174``), and ``register_env`` stores it on the module ``_REGISTRY``
    (``env_registry.py:94-116``).  That module does not call ``gymnasium.register``, so ``gymnasium.make('robot')``
    raises ``NameNotFound``.  The catalog names ``make_robot_env`` as the factory (``env_registry.py:169``).  Called
    with no arguments it keeps ``debug`` false (``environment_factory.py:529``), so ``BaseEnv`` does not construct a
    ``SimulationView`` (``base_env.py:249-250``).  ``create_robot_env`` selects ``RobotEnv`` when image observations
    are off (``environment_factory.py:262-268``) and ``make_robot_env`` returns that instance
    (``environment_factory.py:672-688``).  The returned object is not wrapped, patched or replaced.
    """
    from robot_sf.gym_env.environment_factory import make_robot_env

    return make_robot_env()


class RobotSF(GymnasiumDriver):
    device_id = "robot_sf"
    env_id = "robot"
    native = "robot_sf.gym_env.robot_env:RobotEnv"
    #: ``fake`` is this package's stand-in.  ``sim`` calls ``make_robot_env`` (environment_factory.py:672-688),
    #: which returns the real ``RobotEnv``.  The sim entry is a callable, so the lock's string entry (``fake``
    #: only) still describes the package's declared string backend and G2 compares a lock only when every entry
    #: is a string.
    backends = {"fake": ".fake:FakeRobotEnv", "sim": _build_sim_env}
    #: Declaring the action publishes ``long_running`` and ``max_duration_ms``.  The family keeps the step input
    #: descriptions and the required ``action`` itself (DRV-010: this subclass declares attributes and no methods).
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    display_name = "Robot SF social navigation simulation (RobotEnv)"
    vendor, model = "ll7", "Robot SF"
    tags = ["social-navigation", "robot", "pedestrian", "gymnasium", "simulation"]
    risk = "R0"
    fidelity_level = "F0"
    facts = [
        Fact("Robot SF registers the single-robot environment under the env id \"robot\" with RobotEnv as its "
             "class, and calls it the primary supported training/evaluation environment", source="upstream_code",
             ref=f"{REGISTRY}:165-174"),
        Fact("register_env stores the catalog entry on the module-level _REGISTRY and does not call "
             "gymnasium.register", source="upstream_code", ref=f"{REGISTRY}:94-116"),
        Fact("The catalog names make_robot_env as the factory for the env id robot", source="upstream_code",
             ref=f"{REGISTRY}:169"),
        Fact("make_robot_env defaults debug to false", source="upstream_code", ref=f"{FACTORY}:529"),
        Fact("create_robot_env selects RobotEnv when image observations are off and returns that instance",
             source="upstream_code", ref=f"{FACTORY}:262-268"),
        Fact("make_robot_env builds the environment with EnvironmentFactory.create_robot_env and returns that "
             "instance", source="upstream_code", ref=f"{FACTORY}:672-688"),
        Fact("BaseEnv constructs a SimulationView only when debug or record_video is set", source="upstream_code",
             ref="robot_sf/gym_env/base_env.py:249-250"),
        Fact("RobotEnv is the Gymnasium environment facade and the public environment API for simulation episodes",
             source="upstream_code", ref=f"{ROBOT_ENV}:526-531"),
        Fact("The default DifferentialDriveSettings sets max_linear_speed 2.0, max_angular_speed 1.0, "
             "max_linear_accel 1.0 and max_angular_accel 1.0", source="upstream_code", ref=f"{DRIVE}:29-44"),
        Fact("The linear speed is clipped to min_linear_speed, which is 0.0 when allow_backwards is false",
             source="upstream_code", ref=f"{DRIVE}:103-108"),
        Fact("The action space is a Box over commanded linear and angular accelerations, with "
             "low [-max_linear_decel, -max_angular_accel] and high [max_linear_accel, max_angular_accel]",
             source="upstream_code", ref=f"{DRIVE}:335-343"),
        Fact("The robot observation space is a Box with low [min_linear_speed, -max_angular_speed] and "
             "high [max_linear_speed, max_angular_speed]: the linear and angular speed", source="upstream_code",
             ref=f"{DRIVE}:315-323"),
        Fact("Commanded accelerations are clipped to the acceleration bounds, integrated over the timestep, and "
             "the resulting speeds are clipped to min_linear_speed..max_linear_speed and "
             "-max_angular_speed..max_angular_speed", source="upstream_code", ref=f"{DRIVE}:181-193"),
        Fact("The default simulation timestep is time_per_step_in_secs 0.1 s and the default simulation duration "
             "is sim_time_in_secs 200.0 s", source="upstream_code", ref=f"{SIM_CONFIG}:257-261"),
        Fact("max_sim_steps is the ceiling of sim_time_limit divided by the timestep", source="upstream_code",
             ref=f"{ROBOT_STATE}:63-68"),
        Fact("A simulation step increments the timestep, adds the timestep to the elapsed time and sets is_timeout "
             "at max_sim_steps", source="upstream_code", ref=f"{ROBOT_STATE}:120-130"),
        Fact("is_terminal is true when the route is complete, the time limit expired or the robot collided with a "
             "pedestrian, obstacle or robot", source="upstream_code", ref=f"{ROBOT_STATE}:70-82"),
        Fact("RobotEnv.step returns (observation, reward, terminated, truncated, info) and always reports "
             "truncated False", source="upstream_code", ref=f"{ROBOT_ENV}:1264-1270"),
        Fact("RobotEnv.reset applies the seed through global_reset_seed and _apply_reset_seed and forwards seed "
             "and options to gymnasium Env.reset", source="upstream_code", ref=f"{ROBOT_ENV}:1272-1284"),
        Fact("The environment action space is the robot factory's action space, and its observation space is "
             "fused_sensor_space of the robot observation, a target sensor and a LiDAR sensor",
             source="upstream_code", ref=f"{ENV_UTIL}:363-378"),
        Fact("The default LiDAR scanner has max_scan_dist 10.0 and num_rays 272", source="upstream_code",
             ref=f"{RANGE_SENSOR}:146-148"),
        Fact("The fused observation space is a Dict of drive_state and rays Box members", source="upstream_code",
             ref=f"{SENSOR_FUSION}:71-89"),
        Fact("RobotEnv.step calls simulator.step_once and then state.step", source="upstream_code",
             ref=f"{ROBOT_ENV}:1161-1164"),
        Fact("oracle_force_trace_enabled defaults to false", source="upstream_code",
             ref=f"{SIM_CONFIG}:277"),
        Fact("When the oracle force trace is off, Simulator.step_once calls pysf_sim.compute_forces",
             source="upstream_code", ref="robot_sf/sim/simulator.py:2068-2070"),
        Fact("robot_sf imports pysocialforce.Simulator as PySFSimulator", source="upstream_code",
             ref="robot_sf/sim/simulator.py:33"),
        Fact("The pedestrian simulator is constructed as PySFSimulator", source="upstream_code",
             ref="robot_sf/sim/simulator.py:618-632"),
        Fact("pysocialforce.Simulator.compute_forces sums the registered forces", source="upstream_code",
             ref=f"{PYSF_SIM}:308-314"),
        Fact("make_forces registers DesiredForce, SocialForce and ObstacleForce, and adds the group forces when "
             "enable_group is set", source="upstream_code", ref=f"{PYSF_SIM}:90-111"),
        Fact("SocialForce.__call__ calls the social_force function decorated with @njit(fastmath=True)",
             source="upstream_code", ref=f"{PYSF_FORCES}:227-247"),
        Fact("A missing obstacle-force law resolves to DEFAULT_OBSTACLE_FORCE_LAW", source="upstream_code",
             ref="fast-pysf/pysocialforce/config.py:201-202"),
        Fact("DEFAULT_OBSTACLE_FORCE_LAW is legacy_shifted_gradient_v1", source="upstream_code",
             ref="fast-pysf/pysocialforce/config.py:132-139"),
        Fact("ObstacleForce.__call__ returns before a kernel when there are no obstacles; the legacy law calls "
             "all_obstacle_forces", source="upstream_code", ref=f"{PYSF_FORCES}:445-466"),
        Fact("all_obstacle_forces is decorated with @njit(fastmath=True, nogil=True)", source="upstream_code",
             ref=f"{PYSF_FORCES}:545-546"),
        Fact("PedRobotForceConfig.is_active defaults to true", source="upstream_code",
             ref=f"{PED_ROBOT_FORCE}:21-24"),
        Fact("PedRobotForce.__call__ calls ped_robot_force, which is decorated with @numba.njit(fastmath=True)",
             source="upstream_code", ref=f"{PED_ROBOT_FORCE}:59-82"),
        Fact("make_robot_env defaults peds_have_obstacle_forces to true", source="upstream_code",
             ref=f"{FACTORY}:520-524"),
        Fact("_make_ped_forces keeps ObstacleForce unless peds_have_obstacle_forces is false, and appends "
             "PedRobotForce when prf_config.is_active", source="upstream_code",
             ref="robot_sf/sim/simulator.py:283-312"),
        Fact("The default pedestrian model is social_force_default", source="upstream_code",
             ref=f"{SIM_CONFIG}:294"),
        Fact("For a non-HSFM pedestrian model, _step_pedestrians calls pysf_sim.peds.step",
             source="upstream_code", ref="robot_sf/sim/simulator.py:1534-1548"),
        Fact("PedState.step advances pedestrians by one integration step", source="upstream_code",
             ref="fast-pysf/pysocialforce/scene.py:371-384"),
        Fact("SceneConfig defaults enable_group to true and integration_scheme to semi_implicit_euler",
             source="upstream_code", ref="fast-pysf/pysocialforce/config.py:409-415"),
        Fact("RobotState.reset sets the collision flags false and returns sensors.next_obs",
             source="upstream_code", ref=f"{ROBOT_STATE}:106-114"),
        Fact("RobotState.step sets the collision flags from the occupancy collision properties and returns "
             "sensors.next_obs", source="upstream_code", ref=f"{ROBOT_STATE}:127-133"),
        Fact("The occupancy module documents Numba-jitted circle helpers and says it is not an occupancy grid",
             source="upstream_code", ref=f"{OCCUPANCY}:1-12"),
        Fact("is_obstacle_collision calls circle_collides_any_lines, and is_pedestrian_collision calls "
             "_circle_collides_any_points when pedestrian coordinates are an ndarray", source="upstream_code",
             ref=f"{OCCUPANCY}:301-341"),
        Fact("get_obstacle_lines returns an ndarray of obstacle segments", source="upstream_code",
             ref="robot_sf/sim/simulator.py:2093-2100"),
        Fact("use_occupancy_grid defaults to false", source="upstream_code",
             ref="robot_sf/gym_env/env_config.py:80"),
        Fact("_build_occupancy_grid returns None unless use_occupancy_grid and grid_config are both set",
             source="upstream_code", ref=f"{ROBOT_ENV}:731-750"),
        Fact("RobotEnv.step updates the occupancy grid only when occupancy_grid is not None",
             source="upstream_code", ref=f"{ROBOT_ENV}:1172-1173"),
        Fact("The default LiDAR scan_noise is [0.005, 0.002]", source="upstream_code",
             ref=f"{RANGE_SENSOR}:149"),
        Fact("range_postprocessing draws np.random.random and says scan_noise [0.0, 0.0] is what a caller passes "
             "for deterministic output", source="upstream_code", ref=f"{RANGE_SENSOR}:656-680"),
        Fact("raycast is decorated with @numba.njit(nogil=True)", source="upstream_code",
             ref=f"{RANGE_SENSOR}:567-568"),
        Fact("global_reset_seed restores the process random and numpy state after the reset and names "
             "scan_noise [0.0, 0.0] for a deterministic step checker", source="upstream_code",
             ref=f"{ENV_UTIL}:63-84"),
        Fact("_apply_reset_seed rebuilds the crowd from the episode seed", source="upstream_code",
             ref=f"{ROBOT_ENV}:695-705"),
        Fact("DifferentialDriveMotion.move updates pose from wheel-speed odometry of the integrated acceleration",
             source="upstream_code", ref=f"{DRIVE}:140-156"),
        Fact("BaseEnv.close releases the simulation view and closes the Gymnasium environment",
             source="upstream_code", ref="robot_sf/gym_env/base_env.py:90-101"),
        Fact("first_step_sec measures the cold first step after reset", source="upstream_code",
             ref="docs/performance_notes.md:90-93"),
        Fact("The performance notes name FastPysf compilation, JIT overhead on first use, as a known bottleneck",
             source="upstream_code", ref="docs/performance_notes.md:281-286"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fake backend's contract (FID-002).  Its motion is a kinematic unicycle, so the level is F0 and the
    #: gaps name the absence of dynamics.  The bridge's lockstep clock and the 100 ms timestep are written out.
    fidelity = {
        "engine": "robot_sf:RobotEnv-kinematic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the initial pose and the kinematics are deterministic, "
                     "so one implementation repeats a trajectory for the same seed and actions; this package's fake "
                     "draws the pose with Python's random.Random, while upstream seeds Python and numpy through "
                     "global_reset_seed (robot_sf/gym_env/env_util.py:63-84) and rebuilds the crowd from the seed "
                     "(robot_sf/gym_env/robot_env.py:695-705), so a seed gives different trajectories on the two",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic unicycle model only: no social-force pedestrians, no obstacles, no contacts and no collision "
            "or route-completion terminal condition; the reward is 0 and only the simulated time limit terminates "
            "an episode",
            "the observation is a reduced standing of the fused space: drive_state carries the two robot speeds "
            "and a target vector, and rays carries 8 constant ranges, while the real environment returns a Dict "
            "with 272 LiDAR rays by default (robot_sf/sensor/range_sensor.py:148) and a stacked target vector",
            "the pose is integrated with a simple unicycle Euler step, not the wheel-speed odometry of "
            "DifferentialDriveMotion.move",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "no rendering, recording, telemetry, planner, sensor noise or snapshot/restore; no physical device is "
            "modelled and the model was never validated against one",
            "the fake backend was never compared with the upstream environment (Robot SF was not importable where "
            "the gate ran), so trajectories can differ from upstream's numpy and PySocialForce streams",
            _EXECUTION_BUDGET_GAP,
        ],
    }
    #: The sim backend's own contract.  Each value is the upstream line that states it, at the pinned commit.
    #: ``engine`` is ``pysocialforce.Simulator`` (``fast-pysf/pysocialforce/simulator.py:276``), imported at
    #: ``robot_sf/sim/simulator.py:33``, constructed at ``:618``, and stepped through ``compute_forces``
    #: (``fast-pysf/pysocialforce/simulator.py:308-314``, called at ``robot_sf/sim/simulator.py:2070``).
    #: ``fidelity_level`` F1: pedestrians are integrated under the registered social forces
    #: (``robot_sf/sim/simulator.py:2070`` and ``:1548``, ``fast-pysf/pysocialforce/scene.py:371``).  Contact and
    #: the robot's actuator are gaps, not claims (FID-005).  F0 would say this deployment has no dynamics.
    #: ``determinism`` statistical: the default ``scan_noise`` is ``[0.005, 0.002]``
    #: (``robot_sf/sensor/range_sensor.py:149``) and ``range_postprocessing`` draws ``np.random.random``
    #: (``:656-680``).  ``global_reset_seed`` restores the process RNG after reset
    #: (``robot_sf/gym_env/env_util.py:63-84``).  ``_apply_reset_seed`` rebuilds the crowd from the seed
    #: (``robot_sf/gym_env/robot_env.py:695-705``).  That seed does not control later scan noise.
    #: ``timestep_ms`` is ``time_per_step_in_secs`` 0.1 s (``robot_sf/sim/sim_config.py:260``).
    #: ``realtime_factor`` 0 and ``clock`` lockstep: ``make_robot_env`` defaults ``debug`` false
    #: (``environment_factory.py:529``), ``BaseEnv`` builds a ``SimulationView`` only when ``debug`` or
    #: ``record_video`` is set (``base_env.py:249-250``), and ``step_once`` returns after the force and motion
    #: update (``robot_sf/sim/simulator.py:2034-2091``).  The Gymnasium family does not pace to the wall clock.
    #: ``reset`` full: ``RobotEnv.reset`` calls ``simulator.reset_state`` and ``state.reset``
    #: (``robot_sf/gym_env/robot_env.py:1272-1293``).
    #: ``snapshot_restore`` false: the served lifecycle is ``step``, ``reset`` and ``close``
    #: (``robot_sf/gym_env/robot_env.py:1127``, ``:1272``, ``robot_sf/gym_env/base_env.py:90``).
    fidelity_by_backend = {
        "sim": {
            "engine": "pysocialforce.Simulator",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "reset(seed) rebuilds the crowd through _apply_reset_seed "
                         "(robot_sf/gym_env/robot_env.py:695-705) inside global_reset_seed, which restores the "
                         "process random and numpy state afterwards (robot_sf/gym_env/env_util.py:63-84). The "
                         "default scan_noise is [0.005, 0.002] (robot_sf/sensor/range_sensor.py:149) and "
                         "range_postprocessing draws np.random.random (robot_sf/sensor/range_sensor.py:656-680). "
                         "The source says scan_noise [0.0, 0.0] is what a deterministic step checker passes, and "
                         "make_robot_env() does not set that, so one seed does not repeat a later observation",
            },
            "timestep_ms": 100.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact fidelity is not claimed: a terminal collision is a geometric circle check "
                "(robot_sf/robot/robot_state.py:70-82 and :127-129; robot_sf/nav/occupancy.py:1-12 and :301-316), "
                "and the served step has no impulse or constraint solver",
                "actuator fidelity is not claimed: the robot is a kinematic differential drive. "
                "DifferentialDriveMotion.move integrates clipped accelerations into wheel-speed odometry "
                "(robot_sf/robot/differential_drive.py:140-156 and :181-193)",
                "pedestrian motion is social-force integration. step_once calls compute_forces "
                "(robot_sf/sim/simulator.py:2070) and, for the default social_force_default model "
                "(robot_sf/sim/sim_config.py:294), pysf_sim.peds.step (robot_sf/sim/simulator.py:1534-1548, "
                "fast-pysf/pysocialforce/scene.py:371-384). SceneConfig defaults integration_scheme to "
                "semi_implicit_euler and enable_group to true (fast-pysf/pysocialforce/config.py:409-415). "
                "PedRobotForceConfig.is_active defaults to true (robot_sf/ped_npc/ped_robot_force.py:24). "
                "This is disk social-force integration, not a rigid multibody contact engine",
                "the raster occupancy grid is off on the served path: use_occupancy_grid defaults to false "
                "(robot_sf/gym_env/env_config.py:80), _build_occupancy_grid returns None unless that flag and "
                "grid_config are both set (robot_sf/gym_env/robot_env.py:740-750), and RobotEnv.step updates a "
                "grid only when occupancy_grid is not None (robot_sf/gym_env/robot_env.py:1172-1173)",
                "the default LiDAR scan_noise is [0.005, 0.002] (robot_sf/sensor/range_sensor.py:149). "
                "range_postprocessing draws np.random.random (robot_sf/sensor/range_sensor.py:677-680) and says "
                "[0.0, 0.0] is the deterministic setting (robot_sf/sensor/range_sensor.py:670-672). "
                "make_robot_env() keeps the default",
                "no wall-clock pacing: make_robot_env defaults debug to false "
                "(robot_sf/gym_env/environment_factory.py:529) and BaseEnv builds a SimulationView only when "
                "debug or record_video is set (robot_sf/gym_env/base_env.py:249-250). step_once returns after "
                "the force and motion update (robot_sf/sim/simulator.py:2070-2091). realtime_factor 0 and "
                "clock lockstep are this family's deployment",
                "snapshot and restore are not offered: the served lifecycle is step, reset and close "
                "(robot_sf/gym_env/robot_env.py:1127, :1272, robot_sf/gym_env/base_env.py:90)",
                "the source states no wall-clock duration for a step. docs/performance_notes.md:90-93 measures "
                "first_step_sec as the cold first step after reset, and :286 names FastPysf JIT overhead on "
                "first use. On 2026-11-28 (sim.lock.json, linux/arm64, 2 cores) one run measured reset 0.04 s, "
                "the first step 4.13 s, then 0.23 s, 0.01 s and 0.01 s. With the class bound of 5000 ms that "
                "first step can end unknown. Those times are one run on one machine, not a bound",
                _EXECUTION_BUDGET_GAP,
            ],
        },
    }
