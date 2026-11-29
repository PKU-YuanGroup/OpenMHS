# Facts and tags for gh.sea-bass/pyrobosim

Every fact cites the pinned clone at commit `d33280a4de8fc423662fdbe12f43b3bb1a3bf66d`.
`upstream_code` refs name `path/in/clone.py:LINE`; `vendor_doc` refs name a text file of the
clone. The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

## Scope

DEVIATION FROM THE CARD: the card names the `ros` family and the `RosDriver` helper, but the
clone describes PyRoboSim as a 2D mobile robot simulator with an *optional* ROS 2 interface
(`docs/source/index.rst:6`). The primary interface is the Python `World` object
(`pyrobosim/pyrobosim/core/world.py:26`), and the ROS 2 wrapper is a separate node that embeds
that object. A rosbridge driver would not control this world's reset, entity state or geometry
without requiring a ROS graph and a running wrapper. This package is therefore a direct `Driver`
over `pyrobosim.core.world:World`.

The package serves only the world-level interface: `cap.world.reset.v1`, open/close of a
location or hallway, the world inflation radius, and a read-only world state. Robot navigation,
pick/place, task plans, dynamics stepping, sensors, adding or removing world entities,
rendering and the optional ROS 2 interface are NOT COVERED.

The `fake` backend is the analytic package stand-in and imports no upstream code. The `sim`
backend opens the real upstream `World` with `WorldYamlLoader().from_file(...)` from the
packaged `roscon_2024_workshop_world.yaml` scene (`pyrobosim/pyrobosim/core/yaml_utils.py:93-108`),
unchanged: no entity is added, renamed, removed or unlocked, and the scene file is loaded from
the installed package's `data` folder. The scene is the upstream ROSCon 2024 workshop world
(`pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:1-2`) and declares the `table` and
`fridge` locations the package's conformance inputs name
(`pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:192-216`). No ROS 2 graph is used.

## Facts

| fact | source | ref |
|---|---|---|
| PyRoboSim is a 2D mobile robot simulator for behavior prototyping with an optional ROS 2 interface. | vendor_doc | docs/source/index.rst:6 |
| World is the core world modeling class and holds the robots, rooms, hallways, locations, object spawns and objects. | upstream_code | pyrobosim/pyrobosim/core/world.py:26-63 |
| World.reset(deterministic=False, seed=-1) reloads the source YAML file (or the stored source snapshot), marks the world changed and returns True; its docstring says a seed of -1 means no fixed seed. | upstream_code | pyrobosim/pyrobosim/core/world.py:100-128 |
| World.reset treats seed < 0 as no fixed seed and otherwise calls np.random.seed(seed) before the reload. | upstream_code | pyrobosim/pyrobosim/core/world.py:113-117 |
| World.shutdown starts a robot.cancel_actions thread for every robot whose is_busy() is true, joins those threads, then stops every robot's sensor threads. | upstream_code | pyrobosim/pyrobosim/core/world.py:130-143 |
| Robot.is_busy is true only while executing_action, executing_plan or executing_nav is set, whereas is_moving also counts a non-zero dynamics velocity. | upstream_code | pyrobosim/pyrobosim/core/robot.py:243-257 |
| RobotDynamics2D.reset keeps the current pose when pose is None and replaces the velocity with the supplied array, whose default is [0.0, 0.0, 0.0]. | upstream_code | pyrobosim/pyrobosim/core/dynamics.py:96-107 |
| World.set_inflation_radius stores inflation_radius and updates the collision polygons of every location, room and hallway plus the world polygons; its docstring names meters but states no numeric bound. | upstream_code | pyrobosim/pyrobosim/core/world.py:1257-1270 |
| World.open_location resolves a string through get_entity_by_name, accepts only a Location or Hallway, reports an already-open entity as SUCCESS, refuses a locked one, and otherwise sets it open recursively, updates polygons and marks the world changed. | upstream_code | pyrobosim/pyrobosim/core/world.py:674-715 |
| World.close_location applies the same name, type and lock checks, refuses to close a hallway that a robot occupies, and otherwise sets the entity closed recursively and marks the world changed. | upstream_code | pyrobosim/pyrobosim/core/world.py:717-771 |
| World.get_locations returns the world's Location list, optionally filtered by category. | upstream_code | pyrobosim/pyrobosim/core/world.py:1440-1450 |
| World.get_room_names returns the name of every room in self.rooms. | upstream_code | pyrobosim/pyrobosim/core/world.py:1318-1324 |
| World.get_hallway_names returns the name of every hallway in self.hallways. | upstream_code | pyrobosim/pyrobosim/core/world.py:1344-1350 |
| World.get_hallway_by_name resolves a stored entity only when it is a Hallway. | upstream_code | pyrobosim/pyrobosim/core/world.py:1352-1368 |
| World.get_entity_by_name resolves any name through the name_to_entity map. | upstream_code | pyrobosim/pyrobosim/core/world.py:1677-1684 |
| World.get_object_names returns the object names, optionally filtered by category. | upstream_code | pyrobosim/pyrobosim/core/world.py:1623-1633 |
| World.get_robot_names returns the robot names. | upstream_code | pyrobosim/pyrobosim/core/world.py:1652-1658 |
| An Entity declares is_open = True and is_locked = False as class attributes. | upstream_code | pyrobosim/pyrobosim/core/types.py:43-46 |
| The world YAML schema documents inflation_radius as the collision padding radius around rooms, hallways and locations and does not give a numeric range. | vendor_doc | docs/source/yaml/world_schema.rst:11 |
| WorldYamlLoader.from_file reads a world YAML, builds it with the upstream constructors, and stores the path as world.source_yaml_file. | upstream_code | pyrobosim/pyrobosim/core/yaml_utils.py:93-108 |
| World.reset(deterministic=False) reloads world.source_yaml_file, so a reset restores the packaged scene file. | upstream_code | pyrobosim/pyrobosim/core/world.py:119-120 |
| The packaged ROSCon 2024 workshop scene declares the locations table (category table) and fridge (category storage, is_open true) that the package's conformance inputs name. | upstream_code | pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:192-216 |
| The ROSCon 2024 workshop scene asks for the 'rrt' path planner. | upstream_code | pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:20 |
| RRTPlanner registers itself under the plugin name 'rrt' when pyrobosim.navigation.rrt is imported. | upstream_code | pyrobosim/pyrobosim/navigation/rrt.py:20 |
| pyrobosim.navigation imports a_star, prm, rrt and world_graph, running their plugin registration. | upstream_code | pyrobosim/pyrobosim/navigation/__init__.py:8-11 |
| The ROSCon 2024 workshop scene asks for the 'lidar' sensor and sets start_sensor_threads true. | upstream_code | pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:26-33 |
| Lidar2D registers itself under the plugin name 'lidar' when pyrobosim.sensors.lidar is imported. | upstream_code | pyrobosim/pyrobosim/sensors/lidar.py:21 |
| pyrobosim.sensors imports fov and lidar, running their plugin registration. | upstream_code | pyrobosim/pyrobosim/sensors/__init__.py:7-9 |
| Robot starts its sensor threads in its constructor when start_sensor_threads is true. | upstream_code | pyrobosim/pyrobosim/core/robot.py:138-140 |
| pyrobosim.core.robot imports the navigation types and the sensors package, so importing pyrobosim.core runs both plugin registrations before the scene is loaded. | upstream_code | pyrobosim/pyrobosim/core/robot.py:19-28 |
| RobotDynamics2D.step takes the timestep dt as a per-call argument and no world-level physics step exists; this driver binds no step action. | upstream_code | pyrobosim/pyrobosim/core/dynamics.py:46-70 |

## Limits

`cap.world.reset.v1` takes `seed`, an integer. `World.reset` treats `seed < 0` as "no fixed seed"
and calls `np.random.seed(seed)` only otherwise (`pyrobosim/pyrobosim/core/world.py:113-117`),
so the driver declares `min=0` from that comparison and no maximum. The world inflation radius
has no numeric range in the clone (`pyrobosim/pyrobosim/core/world.py:1257-1270`,
`docs/source/yaml/world_schema.rst:11`); the driver declares that write `operator_required`, and
`site-limits.example.json` shows the operator-supplied example range. Until an operator supplies
it, every inflation-radius write is refused with `MHS.SAFETY.LIMITS_UNSET`.

## Safety

The device is simulated at R1: the package commands no robot motion. The native stop first zeroes
every robot's dynamics velocity with `RobotDynamics2D.reset()`
(`pyrobosim/pyrobosim/core/dynamics.py:96-107`), then calls `World.shutdown`
(`pyrobosim/pyrobosim/core/world.py:130-143`), which cancels busy robot actions and stops sensor
threads (they stay stopped after a safety reset), and zeroes the velocities again. `World.shutdown`
joins its cancel threads without a timeout; when it outlasts the 1 s default e-stop budget the
e-stop reports `MHS.SAFETY.SAFE_STATE_UNREACHED` with the latch held (model review 2026-11-04 moved
the velocity reset ahead of the blocking shutdown). This is a software stop in
the simulator, not a physical emergency stop. `World.shutdown` only visits robots whose
`is_busy()` is true; `Robot.cancel_actions` waits for an in-flight `executing_action` (for
example a pick or place) to return instead of interrupting it
(`pyrobosim/pyrobosim/core/robot.py:1062-1084`), so the stop is not proof of immediate quiescence
for such an action. The driver does not prevent an external client from issuing new work after
the stop. No hardware exists and no hardware run is claimed.

## Fidelity

`fidelity_by_backend` selects the contract of the opened backend; the class-level `fidelity`
stays the fake's.

- **fake**: analytic package stand-in, engine `analytic:package fake (no physics)`, level F0,
  determinism `none`, `timestep_ms: 0`, `realtime_factor: 0` (not paced), reset `full` and no
  snapshot/restore. It imports neither pyrobosim nor NumPy and runs no physics. Its entity
  names, open states and inflation radius are placeholders; they are not the world YAML.
- **sim**: engine `pyrobosim 5.0.1: 2D world model with collision geometry` (`docs/source/index.rst:6`,
  `pyrobosim/pyproject.toml:5-7`, `pyrobosim/pyrobosim/core/world.py:26-92`), level F0,
  determinism `none`. The reset seed route stays `seed_control: reset_required`: `World.reset`
  calls `np.random.seed(seed)` and reloads (`pyrobosim/pyrobosim/core/world.py:100-125`). A
  supplied seed controls the inspected sampling path
  (`pyrobosim/pyrobosim/core/world.py:846-868, 1145-1158`,
  `pyrobosim/pyrobosim/utils/polygon.py:216-233`). Matching endpoint hashes have yet to be
  established. The sim backend's initial `World` construction is unseeded. `timestep_ms: 0`
  because the driver binds no step and no
  world-level physics clock exists (`pyrobosim/pyrobosim/core/dynamics.py:46-70`),
  `realtime_factor: 0` (not paced), reset `partial` because `World.reset` reloads the scene
  entities but does not reapply the world's YAML params to the existing `World`; `add_robot`
  only raises the inflation radius to the robot radius (0.1 m at
  `pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:15`), so a written value above
  0.1 m survives (`pyrobosim/pyrobosim/core/yaml_utils.py:119-127`,
  `pyrobosim/pyrobosim/core/world.py:1110-1115`), and no snapshot/restore (the driver binds
  neither and the pinned `World` class states no snapshot or restore method). Gaps disclose
  the world-level-only scope, the unchanged packaged scene, that pose coordinates are omitted
  from served reads while sampling can still affect published entity membership or the result
  of closing a hallway, and that open and close draw no random values and operate on the
  current world (`pyrobosim/pyrobosim/core/world.py:758-766, 947-962, 1179-1190`), the
  partial reset, the absent snapshot API and the YAML-started lidar thread that only
  computes measurements and is stopped by `World.shutdown`
  (`pyrobosim/pyrobosim/sensors/lidar.py:75-115`, `pyrobosim/pyrobosim/core/world.py:130-143`).

## Tags

`simulation`, `mobile-robot`, `world`, `navigation`, `ros2-optional`
