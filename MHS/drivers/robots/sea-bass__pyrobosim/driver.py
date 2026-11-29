"""OpenMHS driver for the PyRoboSim world simulator (gh.sea-bass/pyrobosim).

DEVIATION FROM THE CARD: the card names the ``ros`` family and the
``RosDriver`` helper, but PyRoboSim describes itself as a 2D mobile robot
simulator with an *optional* ROS 2 interface (``docs/source/index.rst:6``).
The primary interface is the Python :class:`pyrobosim.core.world.World`
object, whose ``reset``, ``open_location``, ``close_location`` and
``set_inflation_radius`` methods are the simulator's world-level control.
The ROS 2 wrapper is a separate node that embeds that Python world; it is
not the interface this package controls.  The package therefore uses a
direct ``Driver`` over ``pyrobosim.core.world:World``.

Scope: world reset (``cap.world.reset.v1``), location/hallway open and close,
the world inflation radius, and a read-only world state.  Robot navigation,
pick/place, dynamics stepping, editing of world entities, sensors, rendering
and the optional ROS 2 interface are NOT COVERED.  The fake backend is an
analytic package stand-in; it never imports or runs the clone.  The sim backend
opens the upstream ``pyrobosim.core.world.World`` from the packaged
``roscon_2024_workshop_world.yaml`` scene, unchanged.  Rendering, a window and
the ROS 2 interface are not used.  This package is model-authored and
unreviewed.
"""

from mhs.driver import (
    Driver,
    DriverFailed,
    Fact,
    Field,
    Limit,
    action,
    estop,
    read,
    write,
)

#: ``World.reset`` treats a negative seed as "no fixed seed" and seeds NumPy
#: only for a non-negative one.  That comparison is the sourced lower bound.
_SEED_REF = "pyrobosim/pyrobosim/core/world.py:113"
_INFLATION_REF = "pyrobosim/pyrobosim/core/world.py:1257-1270"
_RESET_REF = "pyrobosim/pyrobosim/core/world.py:100-128"
_SHUTDOWN_REF = "pyrobosim/pyrobosim/core/world.py:130-143"
_OPEN_REF = "pyrobosim/pyrobosim/core/world.py:674-715"
_CLOSE_REF = "pyrobosim/pyrobosim/core/world.py:717-771"

_OPEN_RESULT = {
    "status": Field("string", description="Native ExecutionStatus name, for example SUCCESS"),
    "message": Field("string", description="Native result message, empty when the upstream set none"),
    "success": Field("boolean", description="True only when the native ExecutionResult is a success"),
}

#: The packaged upstream scene the sim backend loads.  It is the upstream's own ROSCon 2024
#: workshop world (``pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:1-2``) and the only
#: packaged scene that declares the ``table`` and ``fridge`` locations the package's conformance
#: inputs name (``pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:192-216``).  It is loaded
#: unchanged; no entity is added, renamed, removed, unlocked or otherwise edited by this package.
_SIM_SCENE = "roscon_2024_workshop_world.yaml"

#: Fidelity of the real simulator, served only on ``backend="sim"``.  The class-level ``fidelity``
#: below describes the analytic fake.  Every statement cites the pinned clone line.
_SIM_FIDELITY = {
    "engine": "pyrobosim 5.0.1: 2D world model with collision geometry "
              "(docs/source/index.rst:6; pyrobosim/pyproject.toml:5-7; "
              "pyrobosim/pyrobosim/core/world.py:26-92)",
    "fidelity_level": "F0",
    "determinism": {
        "kind": "none",
        "seed_control": "reset_required",
        "notes": "World.reset(deterministic=False, seed=seed) calls np.random.seed(seed) and reloads the world "
                 "(pyrobosim/pyrobosim/core/world.py:100-125); the reset action echoes that seed.  A supplied "
                 "seed controls the inspected sampling path (pyrobosim/pyrobosim/core/world.py:846-868, "
                 "1145-1158; pyrobosim/pyrobosim/utils/polygon.py:216-233).  Matching endpoint hashes have yet "
                 "to be established.  The initial load and the other actions draw no seed from this driver.",
    },
    "timestep_ms": 0,
    "realtime_factor": 0,
    "reset": "partial",
    "snapshot_restore": False,
    "gaps": [
        "the driver serves the world-level interface only (reset, location/hallway open and close, the "
         "inflation radius and read-only state); it binds no step action and never advances simulated time, so "
         "timestep_ms is 0 and no dynamics or contact is integrated (pyrobosim/pyrobosim/core/world.py:26-92; "
         "pyrobosim/pyrobosim/core/dynamics.py:46-70)",
        "the scene is the packaged roscon_2024_workshop_world.yaml loaded unchanged; the driver adds no "
         "location, object or robot and builds no scene of its own (pyrobosim/pyrobosim/core/yaml_utils.py:93-108)",
        "World.reset reloads source_yaml_file and, with deterministic=False, resamples object and robot poses "
         "from the seeded global NumPy RNG.  Pose coordinates are omitted from served reads.  Sampling can still "
         "affect published entity membership or the result of closing a hallway.  Open and close draw no random "
         "values and operate on the current world.  The reload does not reapply the YAML params to the existing "
         "World and add_robot only raises the inflation radius to the robot radius, so the reset does not restore "
         "inflation_radius to the YAML value and a written value above the robot radius survives it "
         "(pyrobosim/pyrobosim/core/world.py:100-125, 674-715, 717-771, 758-766, 846-868, 947-962, 1110-1115, "
         "1145-1158, 1179-1190; pyrobosim/pyrobosim/core/yaml_utils.py:119-127)",
        "snapshot_restore is false: the driver binds no mhs.snapshot/mhs.restore, and the pinned source states "
         "no World snapshot or restore method (searched pyrobosim/pyrobosim/core/world.py:26-1811; the only "
         "snapshot in the core is robot.py:335-341, about planner graphs)",
        "no wall-clock pacing: the actions return when their world update is done; the YAML-started lidar "
         "sensor thread only computes measurements and is stopped by World.shutdown "
         "(pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:33; "
         "pyrobosim/pyrobosim/sensors/lidar.py:75-115; pyrobosim/pyrobosim/core/world.py:130-143)",
    ],
}


def _build_sim_world(**_options):
    """Open the real upstream ``World`` from the packaged, unchanged scene YAML.

    ``WorldYamlLoader.from_file`` reads the file, builds the world with the upstream constructors and
    stores the path as ``world.source_yaml_file`` so ``World.reset`` reloads that same file
    (``pyrobosim/pyrobosim/core/yaml_utils.py:93-108``, ``pyrobosim/pyrobosim/core/world.py:119-120``).
    Importing ``pyrobosim.core`` runs the plugin registration the scene needs: the ``rrt`` path planner
    (``pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:20``,
    ``pyrobosim/pyrobosim/navigation/rrt.py:20``, ``pyrobosim/pyrobosim/navigation/__init__.py:8-11``)
    and the ``lidar`` sensor (``pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:26``,
    ``pyrobosim/pyrobosim/sensors/lidar.py:21``, ``pyrobosim/pyrobosim/sensors/__init__.py:7-9``), because
    ``pyrobosim.core.robot`` imports both packages (``pyrobosim/pyrobosim/core/robot.py:19,27``).
    """
    from pyrobosim.core.yaml_utils import WorldYamlLoader
    from pyrobosim.utils.general import get_data_folder

    return WorldYamlLoader().from_file(get_data_folder() / _SIM_SCENE)


class PyrobosimWorld(Driver):
    device_id = "pyrobosim"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R1"
    native = "pyrobosim.core.world:World"
    # The fake is a package entry point; the sim entry is a callable so the unchanged
    # driver.lock.json (which names only the fake, G2) stays authoritative for the fake surface.
    backends = {"fake": ".fake:FakePyrobosim", "sim": _build_sim_world}
    display_name = "PyRoboSim world simulator"
    vendor = "sea-bass"
    model = "PyRoboSim World"
    tags = ["simulation", "mobile-robot", "world", "navigation", "ros2-optional"]
    facts = [
        Fact("PyRoboSim is a 2D mobile robot simulator for behavior prototyping with an optional ROS 2 "
             "interface.", source="vendor_doc", ref="docs/source/index.rst:6"),
        Fact("World is the core world modeling class and holds the robots, rooms, hallways, locations, "
             "object spawns and objects.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/world.py:26-63"),
        Fact("World.reset(deterministic=False, seed=-1) reloads the source YAML file (or the stored source "
             "snapshot), marks the world changed and returns True; its docstring says a seed of -1 means no "
             "fixed seed.", source="upstream_code", ref=_RESET_REF),
        Fact("World.reset treats seed < 0 as no fixed seed and otherwise calls np.random.seed(seed) before "
             "the reload.", source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:113-117"),
        Fact("World.shutdown starts a robot.cancel_actions thread for every robot whose is_busy() is true, "
             "joins those threads, then stops every robot's sensor threads.", source="upstream_code",
             ref=_SHUTDOWN_REF),
        Fact("Robot.is_busy is true only while executing_action, executing_plan or executing_nav is set, "
             "whereas is_moving also counts a non-zero dynamics velocity.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/robot.py:243-257"),
        Fact("RobotDynamics2D.reset keeps the current pose when pose is None and replaces the velocity with "
             "the supplied array, whose default is [0.0, 0.0, 0.0].", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/dynamics.py:96-107"),
        Fact("World.set_inflation_radius stores inflation_radius and updates the collision polygons of every "
             "location, room and hallway plus the world polygons; its docstring names meters but states no "
             "numeric bound.", source="upstream_code", ref=_INFLATION_REF),
        Fact("World.open_location resolves a string through get_entity_by_name, accepts only a Location or "
             "Hallway, reports an already-open entity as SUCCESS, refuses a locked one, and otherwise sets "
             "it open recursively, updates polygons and marks the world changed.", source="upstream_code",
             ref=_OPEN_REF),
        Fact("World.close_location applies the same name, type and lock checks, refuses to close a hallway "
             "that a robot occupies, and otherwise sets the entity closed recursively and marks the world "
             "changed.", source="upstream_code", ref=_CLOSE_REF),
        Fact("World.get_locations returns the world's Location list, optionally filtered by category.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1440-1450"),
        Fact("World.get_room_names returns the name of every room in self.rooms.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1318-1324"),
        Fact("World.get_hallway_names returns the name of every hallway in self.hallways.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1344-1350"),
        Fact("World.get_hallway_by_name resolves a stored entity only when it is a Hallway.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1352-1368"),
        Fact("World.get_entity_by_name resolves any name through the name_to_entity map.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1677-1684"),
        Fact("World.get_object_names returns the object names, optionally filtered by category.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:1623-1633"),
        Fact("World.get_robot_names returns the robot names.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/world.py:1652-1658"),
        Fact("An Entity declares is_open = True and is_locked = False as class attributes.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/types.py:43-46"),
        Fact("The world YAML schema documents inflation_radius as the collision padding radius around rooms, "
             "hallways and locations and does not give a numeric range.", source="vendor_doc",
             ref="docs/source/yaml/world_schema.rst:11"),
        Fact("WorldYamlLoader.from_file reads a world YAML, builds it with the upstream constructors, and stores "
             "the path as world.source_yaml_file.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/yaml_utils.py:93-108"),
        Fact("World.reset(deterministic=False) reloads world.source_yaml_file, so a reset restores the packaged "
             "scene file.", source="upstream_code", ref="pyrobosim/pyrobosim/core/world.py:119-120"),
        Fact("The packaged ROSCon 2024 workshop scene declares the locations table (category table) and fridge "
             "(category storage, is_open true) that the package's conformance inputs name.",
             source="upstream_code", ref="pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:192-216"),
        Fact("The ROSCon 2024 workshop scene asks for the 'rrt' path planner.",
             source="upstream_code",
             ref="pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:20"),
        Fact("RRTPlanner registers itself under the plugin name 'rrt' when pyrobosim.navigation.rrt is imported.",
             source="upstream_code", ref="pyrobosim/pyrobosim/navigation/rrt.py:20"),
        Fact("pyrobosim.navigation imports a_star, prm, rrt and world_graph, running their plugin registration.",
             source="upstream_code", ref="pyrobosim/pyrobosim/navigation/__init__.py:8-11"),
        Fact("The ROSCon 2024 workshop scene asks for the 'lidar' sensor and sets start_sensor_threads true.",
             source="upstream_code",
             ref="pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:26-33"),
        Fact("Lidar2D registers itself under the plugin name 'lidar' when pyrobosim.sensors.lidar is imported.",
             source="upstream_code", ref="pyrobosim/pyrobosim/sensors/lidar.py:21"),
        Fact("pyrobosim.sensors imports fov and lidar, running their plugin registration.",
             source="upstream_code", ref="pyrobosim/pyrobosim/sensors/__init__.py:7-9"),
        Fact("Robot starts its sensor threads in its constructor when start_sensor_threads is true.",
             source="upstream_code", ref="pyrobosim/pyrobosim/core/robot.py:138-140"),
        Fact("pyrobosim.core.robot imports the navigation types and the sensors package, so importing "
             "pyrobosim.core runs both plugin registrations before the scene is loaded.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/robot.py:19-28"),
        Fact("RobotDynamics2D.step takes the timestep dt as a per-call argument and no world-level physics "
             "step exists; this driver binds no step action.", source="upstream_code",
             ref="pyrobosim/pyrobosim/core/dynamics.py:46-70"),
    ]
    safe_state = (
        "Every robot's dynamics velocity is zeroed, World.shutdown cancels busy simulated robot actions and "
        "stops sensor threads (they stay stopped after a safety reset), and the velocities are zeroed again; it "
        "does not destroy the world, lock the entities or prevent an external client from issuing new work."
    )
    fidelity = {
        "engine": "analytic:package fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "The fake has no random generator: it records the reset seed but its placeholder "
                     "world state does not vary with it. A live run forwards the seed to World.reset.",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a pure-Python analytic stand-in: it runs no pyrobosim physics, navigation, "
            "planning, robot dynamics or ROS node, and never imports or executes the clone",
            "every room, hallway, location, object and robot name, every open state and the inflation "
            "radius in the fake are placeholders, not the world YAML or the upstream simulator state",
            "only the world-level reset, location/hallway open and close, inflation-radius configuration "
            "and read-only state are served; robot navigation, pick/place, task plans, dynamics stepping, "
            "sensors, world-entity editing, rendering and the optional ROS 2 interface are NOT COVERED",
            "World.shutdown only cancels robots whose is_busy() is true; Robot.cancel_actions waits for an "
            "in-flight executing_action such as a pick or place to return instead of interrupting it, so "
            "the stop is not proof of immediate quiescence for that action",
            "World.shutdown joins its cancel threads without a timeout; when it outlasts the 1 s default e-stop "
            "budget the e-stop reports MHS.SAFETY.SAFE_STATE_UNREACHED with the latch held while the native "
            "shutdown continues; the fake's shutdown returns at once",
            "the clone states no numeric bound for the world inflation radius; the driver declares it "
            "operator_required and the example overlay is an operator example, not a device bound",
            "World.reset reloads source_yaml_file when it is set and otherwise the in-memory source "
            "snapshot; the fake models only a fixed placeholder initial state",
        ],
    }
    #: The real simulator's contract, selected on ``backend="sim"`` only.  The class-level ``fidelity``
    #: above stays the fake's contract, so the fake endpoint never publishes the simulator's claims.
    fidelity_by_backend = {"sim": _SIM_FIDELITY}

    def fidelity_for(self, backend=None):
        """The fidelity contract of the opened backend (the fake unless this is the sim backend)."""
        selected = self.backend if backend is None else backend
        out = dict(type(self).fidelity or {})
        out.update(dict(type(self).fidelity_by_backend.get(selected, {})))
        return out

    @read("world_state", type="object", description="Names and open states of the simulated world entities",
          properties={
              "rooms": Field("array", items=Field("string"), description="Room names"),
              "hallways": Field("object", description="Map of hallway name to its open state"),
              "locations": Field("object", description="Map of location name to its open state"),
              "objects": Field("array", items=Field("string"), description="Object names"),
              "robots": Field("array", items=Field("string"), description="Robot names"),
          })
    def world_state(self):
        return self._world_state()

    @read("inflation_radius", unit="m", description="Collision-padding radius around world entities")
    def inflation_radius(self):
        return self.native.inflation_radius

    @write("inflation_radius", unit="m", description="Set the collision-padding radius around world entities",
           limit=Limit.operator_required(
               "The clone states no numeric range for the world inflation radius; the operator supplies the "
               "accepted range before this write is allowed."))
    def set_inflation_radius(self, value):
        self.native.set_inflation_radius(value)

    @action(cap="cap.world.reset.v1",
            input={"seed": Field("integer", unit="1", description="Seed recorded for this reset",
                                 limit=Limit(min=0, source="upstream_code", ref=_SEED_REF))},
            description="Reload the world's source YAML and reseed NumPy with the supplied seed")
    def reset_world(self, seed):
        ok = self.native.reset(deterministic=False, seed=seed)
        if ok is not True:
            raise DriverFailed("MHS.DEVICE.FAULTED", f"World.reset returned {ok!r} instead of True")
        return {"observation": self._world_state(), "seed": seed}

    @action(name="x-cap.sea-bass.open_location.v1",
            input={"location": Field("string", description="Name of the location or hallway to open")},
            output=_OPEN_RESULT, risk="R1",
            description="Open a storage location or hallway in the simulated world")
    def open_location(self, location):
        return self._execution_receipt(self.native.open_location(location))

    @action(name="x-cap.sea-bass.close_location.v1",
            input={"location": Field("string", description="Name of the location or hallway to close")},
            output=_OPEN_RESULT, risk="R1",
            description="Close a storage location or hallway in the simulated world")
    def close_location(self, location):
        return self._execution_receipt(self.native.close_location(location))

    @estop
    def stop(self):
        # Zero every robot's dynamics velocity first: World.shutdown joins its
        # cancel threads without a timeout and Robot.cancel_actions waits for an
        # in-flight action, so the non-blocking part of the stop must not wait
        # behind it (model review 2026-11-04).  Then cancel busy robot actions,
        # stop the sensor threads, and zero the velocities again.
        self._zero_velocities()
        self.native.shutdown()
        self._zero_velocities()

    def teardown(self):
        # The packaged scene starts a lidar sensor thread
        # (pyrobosim/pyrobosim/data/roscon_2024_workshop_world.yaml:33; the
        # Robot constructor starts it, pyrobosim/pyrobosim/core/robot.py:138-140); World.shutdown joins
        # that thread (pyrobosim/pyrobosim/core/world.py:130-143).  Only the sim backend owns it; the
        # fake's close behaviour is unchanged.
        if self.backend == "sim":
            self.native.shutdown()

    def _zero_velocities(self):
        for name in list(self.native.get_robot_names()):
            robot = self.native.get_robot_by_name(name)
            if robot is not None:
                robot.dynamics.reset()

    def _world_state(self):
        locations = {item.name: bool(item.is_open) for item in self.native.get_locations()}
        hallways = {}
        for name in self.native.get_hallway_names():
            hallway = self.native.get_hallway_by_name(name)
            hallways[name] = bool(hallway.is_open) if hallway is not None else False
        return {
            "rooms": list(self.native.get_room_names()),
            "hallways": hallways,
            "locations": locations,
            "objects": list(self.native.get_object_names()),
            "robots": list(self.native.get_robot_names()),
        }

    @staticmethod
    def _execution_receipt(result):
        status = getattr(result.status, "name", str(result.status))
        message = result.message or ""
        if not result.is_success():
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               message or f"the native execution result was {status}")
        return {"status": status, "message": message, "success": True}
