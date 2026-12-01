# Facts and tags for gh.will0103/ros2-mobile-manipulator

Every fact cites the pinned clone at commit `6f49e8f3b306a864d8d139d2dc270afebecea819`, or a companion clone named in `task.json` (`companion:<alias>/path:LINE`). The driver facts are also in `facts = [...]` in `driver.py`; this page additionally records the deployment facts with their source lines. The reference file is generated from the driver, not from this page.

Tags: `ros`, `ros2`, `simulation`, `gazebo`, `mobile-base`, `mobile-manipulator`, `action`.

## Facts

| fact | source | ref |
|---|---|---|
| The node creates its MoveRobot action server on the relative name move_robot with a reentrant callback group. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:27-32 |
| The MoveRobot action goal declares three float64 fields: linear_vel_x, angular_vel_z and duration. | upstream_code | src/my_robot_interfaces/action/MoveRobot.action:1-5 |
| The MoveRobot action result declares a bool success and a string message. | upstream_code | src/my_robot_interfaces/action/MoveRobot.action:5-8 |
| The MoveRobot feedback declares an int64 progress value. | upstream_code | src/my_robot_interfaces/action/MoveRobot.action:9-11 |
| The goal response callback accepts every goal without inspecting its values. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:71-77 |
| The accept callback pushes every accepted goal handle onto goal_queue_. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:86-93 |
| The queue thread polls goal_queue_ at 1000 Hz and runs each popped goal's execute_callback to completion before it pops the next. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:95-115 |
| The execute loop publishes the goal's linear.x and angular.z on cmd_vel at 10 Hz and publishes a zero Twist on normal completion. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:119-158 |
| The execute loop checks is_canceling, publishes a zero Twist, sets success false and returns a canceled result. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:141-150 |
| The execute loop starts its duration from this->now(). | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:128-131 |
| The cancel response callback accepts every cancellation request without inspecting the goal handle. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:79-84 |
| The node constructor creates the MoveRobot action server and the joint, wheel and hand publishers; it creates no stop service and no stop action. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:20-34 |
| The bridge maps the ROS /cmd_vel topic to the Gazebo /model/my_robot/cmd_vel topic as geometry_msgs/msg/Twist in the ROS_TO_GZ direction. | upstream_code | src/my_robot_bringup/config/gazebo_bridge.yaml:19-23 |
| The bridge configuration names /clock, /joint_states, /tf, /cmd_vel, the two camera topics and the two joint command topics. | upstream_code | src/my_robot_bringup/config/gazebo_bridge.yaml:1-47 |
| The bringup launch starts robot_state_publisher, Gazebo, the robot spawner, ros_gz_bridge and RViz, but not the move_robot node. | upstream_code | src/my_robot_bringup/launch/project_robot_gazebo.launch.xml:1-27 |
| The bringup launch includes ros_gz_sim gz_sim.launch.py with project_world.sdf and -r. | upstream_code | src/my_robot_bringup/launch/project_robot_gazebo.launch.xml:10-12 |
| The bringup launch starts ros_gz_bridge parameter_bridge with the bridge configuration file. | upstream_code | src/my_robot_bringup/launch/project_robot_gazebo.launch.xml:19-21 |
| project_world.sdf names its world empty. | upstream_code | src/my_robot_bringup/worlds/project_world.sdf:2 |
| The world file loads the Physics, UserCommands, SceneBroadcaster, Contact and Sensors plugins. | upstream_code | src/my_robot_bringup/worlds/project_world.sdf:8-14 |
| The DiffDrive plugin names the left and right wheel joints and sets no topic element. | upstream_code | src/my_robot_description/urdf/mobile_base_gazebo.xacro:10-20 |
| The arm description loads joint position controllers on armbase_forearm_joint and forearm_hand_joint. | upstream_code | src/my_robot_description/urdf/arm_gazebo.xacro:14-29 |
| The README's Move Mobile Base example publishes /cmd_vel directly with ros2 topic pub -r 1. | vendor_doc | README.md:130-140 |
| A startup timer publishes forearm and hand joint positions through the joint command publishers; it is startup initialisation, not a stop path. | upstream_code | src/my_cpp_pkg/src/move_robot.cpp:33-68 |
| The README describes a ROS 2 Jazzy and Gazebo Harmonic mobile-manipulator simulation with a custom action server, goal queueing, progress feedback and goal cancellation. | vendor_doc | README.md:7-9 |
| The README's environment list names ROS 2 Jazzy and Gazebo Harmonic. | vendor_doc | README.md:86-88 |
| The README's install steps source /opt/ros/jazzy/setup.bash. | vendor_doc | README.md:103 |
| The README's send_goal example targets the /move_robot action with the MoveRobot interface. | vendor_doc | README.md:122-127 |
| my_robot_bringup depends on ament_cmake, ros_gz_sim and ros_gz_bridge. | upstream_code | src/my_robot_bringup/package.xml:10-16 |
| my_robot_bringup's license element is a TODO license declaration. | upstream_code | src/my_robot_bringup/package.xml:8 |
| The world sets a 1 ms maximum physics step, real_time_factor 1 and real_time_update_rate 1000, and loads the Physics, UserCommands, SceneBroadcaster, Contact and Sensors systems with render_engine ogre2. | upstream_code | src/my_robot_bringup/worlds/project_world.sdf:3-14 |
| The bringup launch starts robot_state_publisher, the ros_gz_sim gz_sim.launch.py include with -r, the ros_gz_sim create spawner, parameter_bridge and RViz; it does not start move_robot. | upstream_code | src/my_robot_bringup/launch/project_robot_gazebo.launch.xml:6-25 |
| The robot description loads a DiffDrive plugin. | upstream_code | src/my_robot_description/urdf/mobile_base_gazebo.xacro:10-20 |
| The robot description loads two joint position controller plugins. | upstream_code | src/my_robot_description/urdf/arm_gazebo.xacro:14-29 |
| The robot description loads a camera sensor. | upstream_code | src/my_robot_description/urdf/camera.xacro:30-55 |
| my_cpp_pkg depends on ament_cmake, rclcpp, rclcpp_action, std_msgs, my_robot_interfaces and geometry_msgs. | upstream_code | src/my_cpp_pkg/package.xml:10-16 |
| my_robot_interfaces depends on ament_cmake, rosidl_default_generators and rosidl_default_runtime. | upstream_code | src/my_robot_interfaces/package.xml:10-15 |
| my_robot_interfaces generates the MoveRobot action. | upstream_code | src/my_robot_interfaces/CMakeLists.txt:13-19 |
| SimulationRunner composes its transport namespace as /world/ followed by the world name. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:249 |
| SimulationRunner advertises the control service with OnWorldControl as its callback. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:325 |
| OnWorldControl copies the WorldControl request into a WorldControlState and calls OnWorldControlState. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1321-1328 |
| OnWorldControlState appends the control to worldControls and sets the Boolean reply to true. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1375-1377 |
| ProcessWorldControl calls SetPaused with the pause flag of each queued control. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1440-1443 |
| A queued control with multi_step on a paused world adds the steps and unpauses the world so that stepping can occur. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1445-1452 |
| SetPaused stops the real-time stopwatch while the runner is running and the world is paused. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1282-1284 |
| SetPaused stores the pause state in currentInfo.paused. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1290-1291 |
| Step publishes the world statistics. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1023-1024 |
| Step processes the world control messages. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:1063-1064 |
| The Run loop calls Step on every iteration and counts a processed iteration only while not paused. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:896-911 |
| The statistics publisher on the stats topic is limited to 10 messages per second. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:806-808 |
| PublishStats copies currentInfo.paused into the WorldStatistics message. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:534 |
| UpdateCurrentInfo assigns currentInfo.realTime from the real-time stopwatch on every update. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:418 |
| UpdateCurrentInfo advances the simulation time and the iteration count only while not paused. | upstream_code | companion:gz_sim/src/SimulationRunner.cc:423-429 |
| The Physics system steps the physics only when not paused. | upstream_code | companion:gz_sim/src/systems/physics/Physics.cc:1047-1051 |
| DiffDrive subscribes once, to the topic validTopic returns from a candidate list of an optional SDF topic and then /model/ followed by the model name and /cmd_vel. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:335-344 |
| validTopic returns the first candidate that AsValidTopic accepts. | upstream_code | companion:gz_sim/src/Util.cc:623-640 |
| DiffDrive's Configure sets enabled true. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:358 |
| OnCmdVel stores the Twist in targetVel while the system is enabled. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:637-644 |
| OnEnable stores the enable flag and, when disabled, zeros targetVel. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:647-656 |
| DiffDrive's PreUpdate returns early while paused. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:451-453 |
| DiffDrive's PostUpdate returns early while paused, before UpdateVelocity. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:501-505 |
| UpdateVelocity reads the stored targetVel linear x and angular z. | upstream_code | companion:gz_sim/src/systems/diff_drive/DiffDrive.cc:605-616 |
| The joint position controller's position callback stores the commanded position. | upstream_code | companion:gz_sim/src/systems/joint_position_controller/JointPositionController.cc:489-492 |
| The joint position controller's PreUpdate returns early while paused. | upstream_code | companion:gz_sim/src/systems/joint_position_controller/JointPositionController.cc:395-397 |
| defaultGuiConfigFile uses gui.config unless the caller passes playback or a custom path. | upstream_code | companion:gz_sim/src/gui/Gui.cc:58-73 |
| The default gui.config WorldControl plugin sets play_pause, step, start_paused and use_event. | upstream_code | companion:gz_sim/src/gui/gui.config:123-141 |
| The bridge maps ros_gz_interfaces/srv/ControlWorld to a gz.msgs.WorldControl request with a gz.msgs.Boolean reply. | upstream_code | companion:ros_gz/ros_gz_bridge/src/service_factories/ros_gz_interfaces.cpp:42-52 |
| The ControlWorld response's success is the gz Boolean reply's data. | upstream_code | companion:ros_gz/ros_gz_bridge/src/service_factories/ros_gz_interfaces.cpp:134-141 |
| For a failed gz request the ControlWorld response's success is false. | upstream_code | companion:ros_gz/ros_gz_bridge/src/service_factories/ros_gz_interfaces.cpp:170-178 |
| The service bridge converts each ROS request and sends it with gz Request and a callback that sends the ROS response. | upstream_code | companion:ros_gz/ros_gz_bridge/src/service_factory.hpp:56-86 |
| Node::Request with a callback requests a service using a non-blocking call. | upstream_code | companion:gz_transport/include/gz/transport/Node.hh:662-677 |
| The WorldStatistics conversion copies the gz header into the ROS header and copies paused. | upstream_code | companion:ros_gz/ros_gz_bridge/src/convert/ros_gz_interfaces.cpp:840-844 |
| ros_gz_interfaces WorldStatistics carries a header, sim_time, pause_time, real_time and the paused flag. | upstream_code | companion:ros_gz/ros_gz_interfaces/msg/WorldStatistics.msg:1-14 |
| ControlWorld takes a WorldControl request and answers bool success. | upstream_code | companion:ros_gz/ros_gz_interfaces/srv/ControlWorld.srv:1-3 |
| WorldControl's fields include pause, step and multi_step. | upstream_code | companion:ros_gz/ros_gz_interfaces/msg/WorldControl.msg:1-3 |
| The bridge README maps ros_gz_interfaces/msg/WorldStatistics to gz.msgs.WorldStatistics. | vendor_doc | companion:ros_gz/ros_gz_bridge/README.md:52 |
| The bridge README maps the ros_gz_interfaces/srv/ControlWorld service to gz.msgs.WorldControl and gz.msgs.Boolean. | vendor_doc | companion:ros_gz/ros_gz_bridge/README.md:86 |
| The bridge README's service example starts parameter_bridge with a /world/<name>/control ControlWorld argument. | vendor_doc | companion:ros_gz/ros_gz_bridge/README.md:261-265 |
| Without a configured QoS profile the bridge's publisher QoS is KeepLast with the publisher queue size. | upstream_code | companion:ros_gz/ros_gz_bridge/src/bridge_config.cpp:274-279 |
| The bridge's publisher allows its deadline, depth, durability, history, liveliness and reliability QoS to be overridden. | upstream_code | companion:ros_gz/ros_gz_bridge/src/factory.hpp:61-82 |

## Command

The package binds one ROS 2 native action, `/move_robot` with type `my_robot_interfaces/action/MoveRobot`. The goal fields are mapped unchanged: `linear_vel_x` (m/s), `angular_vel_z` (rad/s) and `duration` (s). The result mapping exposes the upstream `bool success` and `string message`. The receipt also reports `sent_linear_vel_x`, `sent_angular_vel_z` and `sent_duration`: the goal handed to rosbridge, not a measurement and not a motion confirmation. The device resource reads no topic.

The pinned source states no numeric bound for any of the three goal fields. The package uses `Limit.operator_required` for each one. Until the operator supplies a deployed envelope in `site-limits.json`, an invocation is refused with `MHS.SAFETY.LIMITS_UNSET`. `site-limits.example.json` is an example overlay, not a device fact.

## Cancellation

The `move_robot` binding declares `cancellable: false`: `mhs.operations.cancel` refuses a running goal with `MHS.OPERATION.NOT_CANCELLABLE`. An MHS cancel of a running goal could never end `cancelled` on this device. The SDK's ROS bridge reports a cancelled goal `cancelled` only when the device's declared safe state is confirmed again within its 200 ms interruption budget, and `unknown` otherwise, or `completed` when the goal finished first (`MHS/sdk/src/mhs/bridge/ros.py:1276-1350` at OpenMHS main `b84e505a`). This device's only confirmed safe state is the paused world. A goal cancel does not pause it, and the read-back needs a discarded first statistics sample and two more, while gz-sim publishes at most ten statistics messages a second (`SimulationRunner.cc:806-808`). The node's own cancel ends only the goal it names: the execute loop checks it once per 100 ms, after the duration check (`move_robot.cpp:127-150`); a queued goal reaches that check only when the queue thread pops it, and the other queued goals still run (`:79-84`, `:95-115`). The upstream's native cancel stays available to ROS clients outside MHS.

An e-stop during a goal still interrupts the MHS operation and requests the world pause (see Stop), but it need not end the ROS goal, which may keep running to its duration on the node clock. While that goal has no terminal result the bridge does not confirm the stop: the e-stop stays latched, its receipt is not `completed`, and the background retry confirms the pause after the goal has ended. The strict end-to-end check sends its e-stop after its goals completed.

## Stop

The node has no stop service or stop action (`move_robot.cpp:20-34`). Action cancellation cancels only the running goal; goals already in `goal_queue_` remain (`move_robot.cpp:86-115`, `:141-150`). That is not the stop.

The e-stop is the gz-sim 8.15.0 WorldControl pause on `/world/empty/control`, bridged by ros_gz 1.0.25 as `ros_gz_interfaces/srv/ControlWorld`. The reply is true for any queued request (`SimulationRunner.cc:1375-1377`) and confirms nothing. `ProcessWorldControl` calls `SetPaused` later (`:1440-1443`). Confirmation is the E2 read-back: `WorldStatistics.paused` on `/world/empty/stats` (`PublishStats` copies `currentInfo.paused` at `:534`), two samples that arrived at least 40 ms apart after a discarded first sample, within 600 ms. `estop_latency_ms` is 1500, which covers the 400 ms control timeout and the 600 ms read-back bound. Freshness is the arrival time of those samples. `sim_time` and the iteration count advance only while not paused (`SimulationRunner.cc:423-429`). `real_time` is assigned from the stopwatch on every update (`:418`), and `SetPaused` stops that stopwatch while the runner is running and paused (`:1282-1284`). `safety_status` reports the retained confirmation from that window, with no fresh observation of an external unpause.

`project_world.sdf` names its only world `empty` (`:2`). A different world name does not serve these endpoints, and the e-stop fails closed.

## Operator bridges

The bringup launch starts `parameter_bridge` with `gazebo_bridge.yaml` (`project_robot_gazebo.launch.xml:19-21`). That file names `/clock`, `/joint_states`, `/tf`, `/cmd_vel`, the camera topics and the two joint commands (`gazebo_bridge.yaml:1-47`). It does not name `/world/empty/control` or `/world/empty/stats`. The package declares those two as `operator_bridges` and never starts them. The operator runs `parameter_bridge` with:

- `/world/empty/control@ros_gz_interfaces/srv/ControlWorld`
- `/world/empty/stats@ros_gz_interfaces/msg/WorldStatistics[gz.msgs.WorldStatistics`

Without them the e-stop fails closed. Bridging a name the launch already bridges would be a second path; these two names are not in the launch config.

## Deployment processes

The live record starts the smallest set that serves the driver's bindings: a headless `gz sim -s -r --headless-rendering` server on `project_world.sdf` (world `empty`, `project_world.sdf:2`), a supervisor that waits for the gz statistics topic, starts a control-only `ros_gz_bridge parameter_bridge` for `/world/empty/control`, sends one pause-false `ControlWorld` request through that bridge to prime gz-transport service discovery, then starts a statistics-only `parameter_bridge` for `/world/empty/stats` and keeps both bridges alive, and `ros2 run my_cpp_pkg move_robot`. The two bridge arguments are the `operator_bridges` above (companion:ros_gz/ros_gz_bridge/README.md:86 and :52). gz-sim answers any queued control request with true and applies the pause flag later with `SetPaused` (companion:gz_sim/src/SimulationRunner.cc:1375-1377, :1440-1443), so the warm-up's pause-false request leaves the world running and does not confirm the e-stop. The upstream launch is not used because it starts RViz, a GUI (`project_robot_gazebo.launch.xml:25`), together with `robot_state_publisher`, the `create` spawner and `parameter_bridge` (`:6-21`). The launch does not start `move_robot`, so the action server is started directly. The record builds `my_robot_interfaces` (the MoveRobot action definition) and `my_cpp_pkg` (the `move_robot` executable); `my_robot_bringup` and `my_robot_description` are not built because no launch, robot description or spawner is used, and the world file is read from the exported source.

No robot model is spawned. The action server is real, the world pause is real, and the e-stop is the world pause; the DiffDrive plugin, the joint position controllers and the camera in the robot description (`mobile_base_gazebo.xacro:10-20`, `arm_gazebo.xacro:14-29`, `camera.xacro:30-55`) are not simulated. The server runs headless with Mesa EGL; the world loads the Sensors system with render_engine ogre2 (`project_world.sdf:12-14`) but no model with a sensor is spawned. The physics step is 1 ms and the target real-time factor is 1 (`project_world.sdf:3-6`); the action execute loop runs at 10 Hz and times the goal with `this->now()` (`move_robot.cpp:127-131`), and its queue thread polls at 1000 Hz (`move_robot.cpp:97`). The periods differ, and the driver samples none of them.

The record uses the ROS 2 Jazzy binary packages. Their patch versions may differ from the companion pins (gz-sim 8.15.0, ros_gz 1.0.25, gz-transport 13.6.0); rosbridge cannot read versions, and the companion citations describe the pinned sources, not the installed binaries.

## Volatile state

The driver declares no `parameters` and no `reads`: the device resource is empty. The e-stop's `/world/empty/stats` samples are a safety read-back, not a device state field, and the `sent_linear_vel_x`, `sent_angular_vel_z` and `sent_duration` fields of the action receipt are the transmitted goal, not sampled state. There is therefore no volatile state field to declare and `volatile_fields` is absent.

## No unpause

No re-enable is declared. `mhs.safety.reset` releases the latch and leaves the world paused.

DiffDrive stores the Twist in `targetVel` while enabled (`DiffDrive.cc:637-644`; Configure sets `enabled` true at `:358`). `PreUpdate` and `PostUpdate` return while paused (`:451-453`, `:501-505`) before `UpdateVelocity` reads the stored linear x and angular z (`:605-616`), so the stored twist resumes when the world runs. The joint position controller stores the commanded position (`JointPositionController.cc:489-492`) and returns while paused (`:395-397`). The `move_robot` loop times the goal with `this->now()` (`move_robot.cpp:128-131`) and keeps publishing the goal Twist at 10 Hz; the clone contains no `use_sim_time`, so the queue keeps running on the node clock while the world is paused and overwrites a zero Twist. The bringup launch does not start `move_robot`.

The xacro sets no DiffDrive topic (`mobile_base_gazebo.xacro:10-20`). DiffDrive subscribes once, to the topic `validTopic` returns from an optional SDF topic and then `/model/<name>/cmd_vel` (`DiffDrive.cc:335-344`). `validTopic` returns the first candidate `AsValidTopic` accepts (`Util.cc:623-640`), so this model subscribes only to `/model/<name>/cmd_vel`. The bridge maps ROS `/cmd_vel` to `/model/my_robot/cmd_vel`.

Operator recovery is outside MHS: zero the `/cmd_vel` stream, stop or let the `move_robot` queue drain, reset the arm targets, then unpause from the GUI or with a ControlWorld request whose pause flag is false. The world SDF embeds no GUI plugin. gz-sim's default GUI file is `gui.config` when the caller passes neither playback nor a custom path (`Gui.cc:58-73`), and that file's WorldControl plugin sets `play_pause` and `step` (`gui.config:123-141`). A `multi_step` control unpauses the world (`SimulationRunner.cc:1445-1452`). Any other client of the control service can unpause it. MHS does not watch the flag after the confirmation window. `safety_status` reports that retained confirmation and does not subscribe again or read a fresh statistics sample.

## Companions

The three companions are the same pins as linorobot2 and VRX, profile `ros2-jazzy-gzsim8`: gz-sim `446a44335a45b704b4d36dabcc5508ee34eeb3d8` (`gazebosim__gz-sim@gz-sim8_8.15.0`), ros_gz `b87d7523400a695a10d47ca7b8cb5fa86d5b8d9d` (`gazebosim__ros_gz@1.0.25`), gz-transport `35fef7ea10c2e133498e9010bd2e397a0ce0c3bf` (`gazebosim__gz-transport@gz-transport13_13.6.0`). This unit records `gh.will0103/ros2-mobile-manipulator` on each of those three `needed_by` lists in a companions-root copy. The read-only `work/companions/LOCK.json` is not edited here.

The package licence element is a TODO (`package.xml:8`). `license_spdx` stays `NOASSERTION` and `publish_review` stays `required`.

## What this page does not claim

No hardware is attached. The fake evidence is `contract_checked` only. `sim.deployment.json` describes the live deployment; a `sim.lock.json` record is written only after the live gate passes. `reviewed_by` stays null.
