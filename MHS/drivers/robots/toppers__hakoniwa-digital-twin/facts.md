# Facts and scope for gh.toppers/hakoniwa-digital-twin

Every fact cites the pinned clone at commit `1a2c15b8aade01696a81207c8f28a77013497384`.
`upstream_code` refs name `path/in/clone:LINE`; a bounded range is used where the statement spans adjacent
lines. The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the
driver, not from this page.

The selected device is the concrete ROS 2 `infra_sensor_urg` node `lidar_subscriber`, not the repository's
Unity/Hakoniwa demo as a whole. The driver observes the node's published position estimate; it does not start
the node, feed its LiDAR/IMU inputs or step its estimator.

## Facts

| fact | source | ref |
|---|---|---|
| LIDARSubscriber is an rclpy Node constructed with the name 'lidar_subscriber'. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:62-64 |
| The constructor declares the ROS 2 parameter 'act_mode' with the default string 'sim' and reads it once through get_parameter. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:66-73 |
| With act_mode == 'sim' the node subscribes to '/LiDARSensor2D_scan' and '/TB3RoboModel_imu'; otherwise it subscribes to '/scan' and '/tb3_imu'. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:66-92 |
| The constructor initialises the node's scan_mode flag to False. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:63-103 |
| The node imports geometry_msgs.msg.Twist. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:5 |
| The node creates a publisher for Twist on the absolute topic '/TB3RoboAvatar_cmd_pos' with queue size 10. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:78 |
| The LaserScan and Imu subscriptions use one QoS profile with depth 10, BEST_EFFORT reliability and VOLATILE durability. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:80-92 |
| listener_callback runs the estimator while the estimator reports scan mode or the node's scan_mode flag is set, each time with scan_count_max=lidar_param_scan_count_max and value_threshold=lidar_param_segment_threshold; otherwise it sets x and y to 0.0. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:121-133 |
| listener_callback then fills Twist linear.x and linear.y with x and y, linear.z with 0.0 and angular.x, angular.y and angular.z with the stored angle_x, angle_y and angle_z, and publishes the message at the end of every call. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:121-142 |
| listener_imu stores the roll, pitch and yaw that euler_from_quaternion computes from the Imu orientation as angle_x, angle_y and angle_z. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:105-116 |
| euler_from_quaternion computes roll and yaw with np.arctan2 and pitch with np.arcsin. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:20-38 |
| The pinned lidar_params literals are lidar_param_scan_count_max = 50 and lidar_param_segment_threshold = 0.05. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_params.py:4-5 |
| write_pos adds 0.075 to the filtered x average when a non-None result is supplied; with no result it returns the stored average without the offset. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:121-141 |
| The estimator constructor initialises average_x, average_y and average_r to 0.0. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:65 |
| is_scan_mode returns True until scan() sets finalized, which scan() does only after it has collected scan_count_max scans. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:227-242 |
| run returns write_pos(None) while scan() reports that the environment scan has not finished. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:249-252 |
| KeyboardMonitor maps the keyboard input 's' to True and 'p' to False. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:148-157 |
| main connects the keyboard monitor's mode_changed signal to LIDARSubscriber.set_scan_mode. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:173-176 |
| set_scan_mode only assigns self.scan_mode under the node lock; it does not create a ROS service or action endpoint. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:144-146 |
| The README starts the node with 'ros2 run infra_sensor_urg lidar_subscriber --ros-args -p act_mode:=real' and says to pass act_mode:=sim for tests. | vendor_doc | README.md:417-420 |
| The README says the robot-position estimate is delivered on RobotAvator_cmd_pos and shows a ros2 topic echo of /TB3RoboAvatar_cmd_pos with linear and angular components. | vendor_doc | README.md:451-465 |
| The README asks the operator to wait about 30 seconds for the environment scan, then place the robot and enter s at the node's terminal. | vendor_doc | README.md:434-443 |
| The infra_sensor_tg15 node also creates a Twist publisher on '/TB3RoboAvatar_cmd_pos'. | upstream_code | real/sensors/workspace/src/infra_sensor_tg15/infra_sensor_tg15/lidar_subscriber.py:18 |
| tb3_controller_node subscribes to TB3RoboAvatar_cmd_pos with sensor_callback_pos. | upstream_code | real/robot/workspace/src/tb3_controller/src/tb3_controller.cpp:92-94 |
| sensor_callback_pos takes linear.x as the robot position and, in the MOVE state between 0.5 and 0.8, stops the motor unless the signal state is blue. | upstream_code | real/robot/workspace/src/tb3_controller/src/tb3_controller.cpp:164-194 |
| tb3_controller_node publishes its Twist on /TB3RoboModel_cmd_vel when act_mode is 'sim' and on /tb3_cmd_vel otherwise. | upstream_code | real/robot/workspace/src/tb3_controller/src/tb3_controller.cpp:57-76 |
| The README starts tb3_controller_node with act_mode:=real. | vendor_doc | README.md:476 |
| The infra_sensor_urg package manifest declares the licence TOPPERS. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/package.xml:3-8 |

## Deployment facts

The table above is the driver's endpoint contract. These facts are the pinned source lines behind the recorded live
deployment; they are not extra driver bindings.

| fact | source | ref |
|---|---|---|
| The sensor run script sources `/opt/ros/humble/setup.bash`. | upstream_code | real/sensors/run_nodes.bash:3 |
| The node creates a Twist publisher, a LaserScan subscription and an Imu subscription, then initialises flags and a lock; it creates no ROS timer, service or action server. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:78-103 |
| The node publishes `/TB3RoboAvatar_cmd_pos` only at the end of `listener_callback`, which runs for each LaserScan. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:121-142 |
| The node's `main` creates a `QApplication`, starts a ROS spin thread and a keyboard thread, and enters the Qt event loop. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:162-180 |
| The estimator constructor constructs a `LiDARPlotter` and calls `show()`. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:70-71 |
| The plotter module imports PyQt5 and matplotlib's Qt5Agg backend. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_plotter.py:1-7 |
| `KeyboardMonitor` reads standard input; `set_scan_mode` only assigns `self.scan_mode` under the lock; `main` connects the monitor signal to it. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:144-176 |
| The README's virtual-test setup names the virtual URG sensor as Unity and lists RosProxy. | vendor_doc | README.md:108-115 |
| The README's individual run procedure starts the Hakoniwa drone simulator, ShmProxy and RosProxy before the sensor node. | vendor_doc | README.md:379-385 |
| The real URG path uses `urg_node2` against a USB HOKUYO URG-04LX-UG01. | vendor_doc | README.md:93-95, real/sensors/drivers/Hokuyo/urg/README.md:48-73 |
| The estimator initialises `average_x`, `average_y` and `average_r` to 0.0; `is_scan_mode` returns True until `finalized`; `run` returns `write_pos(None)` while the environment scan is unfinished. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:65,227-252 |
| `run` selects a significant segment and returns `write_pos(self.target_robot)`; with no valid target `write_pos(None)` returns the stored averages. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:244-313 |
| The `infra_sensor_urg` manifest declares only test dependencies and no `<depend>`, `<build_depend>` or `<exec_depend>` entry. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/package.xml:1-16 |
| The node imports rclpy, sensor_msgs, geometry_msgs, PyQt5, numpy and scipy. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:1-18; real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/pos_estimator.py:1-14 |
| The LaserScan filter initialises its accumulator from the first scan's range count and averages each index. | upstream_code | real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_filter.py:16-41 |

## Scope

The package binds one ROS 2 topic observation: a fresh `geometry_msgs/msg/Twist` subscribed on the absolute
`/TB3RoboAvatar_cmd_pos` topic and served as `cap.sensing.read.v1`. The `values` object exposes `x`, `y` and
`z` in metres and `roll`, `pitch` and `yaw` in radians. The optional `fields` input selects a subset of those
six channel names; an unrecognised name is ignored. The observation is stamped with the driver's local receive
time because `geometry_msgs/msg/Twist` has no header.

The node's input topics are not bound. `act_mode` is a startup parameter read once in the constructor; the
pinned source creates no ROS service, action or runtime parameter callback that changes the topic choice.
`set_scan_mode` is reached only through the interactive PyQt keyboard monitor (`s`/`p`), so this package
exposes no `cap.device.configure.v1` action and does not send keyboard input. Without that input the bound
estimate is not one: x and y are 0.0 while the estimator collects its 50 environment scans and, after the
message that completes the scan, 0.0 again until an operator enters `s` (`p` returns to 0.0); z is always 0.0.
The clone's `infra_sensor_tg15` node publishes on the same topic, and `tb3_controller_node`, which the README
starts with `act_mode:=real` against a TurtleBot3, subscribes to it as its position input. This package
only subscribes. `cap.sensing.read.v1` is the
catalogue class that fits this read-only sensor; the registry also lists `cap.device.configure.v1`, but no
source-backed runtime configure endpoint exists at this pin.

The node publishes only when it receives a scan; a deployment that starts the node under another namespace or
with `act_mode:=real` must expose the corresponding resolved topic to rosbridge. The package does not infer a
ROS graph, QoS match, remapping or publisher liveness from the declaration.

## Volatile state

The driver's main resource declares no state field. `parameters` is empty, `commands['cap.sensing.read.v1']` is a
fresh subscription, and `call()` flattens the returned Twist into a per-call `values` object; no topic value is
projected into resource state. `volatile_fields` is therefore empty. `/TB3RoboAvatar_cmd_pos` is created at
`real/sensors/workspace/src/infra_sensor_urg/infra_sensor_urg/lidar_subscriber.py:78` and filled and published at
`:121-142`; that continuous publication is not part of any state hash. The fake's values are placeholders and do not
establish the deployment's values.

## Live deployment

The record builds `infra_sensor_urg` and starts the upstream `lidar_subscriber` with `act_mode:=sim`
(`lidar_subscriber.py:66-73`). The node publishes only when a LaserScan arrives (`:121-142`); the pinned tree has no
scan publisher, and the README's sim input is the external Unity/Hakoniwa virtual URG behind RosProxy
(`README.md:108-115,379-385`). The recorded process therefore supplies the missing input as a fixed 12-point
synthetic ring on `/LiDARSensor2D_scan` at 10 Hz from a stock `ros2 topic pub`, then execs the upstream node. No
`/TB3RoboModel_imu` is published, so `listener_imu` does not run and the angular channels stay 0.0
(`lidar_subscriber.py:88-92,105-116`). The fixed ring has no significant segment, so the node's estimator keeps
`average_x` and `average_y` at 0.0 and publishes `(0.0, 0.0)` after its 50-scan environment scan
(`pos_estimator.py:65,227-252,289-313`). The node imports PyQt5 and constructs and shows a `LiDARPlotter`
(`lidar_subscriber.py:10-11,163`; `pos_estimator.py:70-71`); the record sets `QT_QPA_PLATFORM=offscreen`, uses
no display or GPU and starts no separate GUI client. The simulator entry script drops standard input, so the wrapper
keeps an open pipe on it; `KeyboardMonitor` (`lidar_subscriber.py:148-157`) blocks and no operator enters `s` or `p`;
`set_scan_mode` creates no ROS endpoint (`:144-146,173-176`). `geometry_msgs/msg/Twist` has no header, so the
driver's `sampled_at` is the local receive time, not the publisher's sample time.

The package declares no numeric input limit. Its only input is the optional `fields` string array; the example
overlay bounds it with an operator `allowed` list of the six recognized channel names, for both the base device id
and the live `/sim/hakoniwa-infra-sensor` id. The driver's declared limits are unchanged; the overlay is operator
data and may only narrow.

## Fidelity contract

`driver.py` describes the deployed fake: engine `canned:ROS 2 /TB3RoboAvatar_cmd_pos transcript (no estimator,
LiDAR or physics)`, level F0, determinism `none`, `timestep_ms: 0` (event-driven canned responses with no
estimator or physics step), `realtime_factor: 0` (not paced), reset `none`, and no snapshot/restore. The fake
answers the declared subscription with placeholder Twist messages and runs no `infra_sensor_urg` node, LiDAR
filter, circle fit, PyQt plotter or ROS graph. Its pose values are test data and do not establish estimator
accuracy, tracking or a physical position. The recorded deployment starts the pinned node against a fixed synthetic
LaserScan; the upstream Unity/Hakoniwa simulator is outside the clone and is not part of the record. No hardware is
contacted.

## Safety

The selected node is a passive position publisher. This package binds only its published estimate and declares
no actuation, motion command, native stop, reset or safe-state action. The stock e-stop therefore latches in
software and reports no native stop (`native: null`); this is not a physical emergency stop and no safe-state
achievement is claimed. A catalogue-confirmed read class remains available during the software latch. RosDriver
refuses every hardware backend without a human hardware review; the recorded deployment uses the simulated backend
and no hardware backend is declared.

The device is R0. Its only bound class, `cap.sensing.read.v1`, is R0 in the capability catalogue
(`MHS/spec/appendix-a-capabilities.md:72` at OpenMHS main `b84e505a`), and a read has no physical effect; a device's
risk class is the highest class risk of what it binds (SAFE-007). The card's earlier floor R1 came from the
scan-derived candidate `cap.device.configure.v1`, for which the node offers no runtime configuration: `act_mode` is a
startup parameter read once in the constructor (`lidar_subscriber.py:66-73`), the node creates one publisher and two
subscriptions (`:78-92`), and `set_scan_mode`, reached only from the keyboard monitor (`:173-176`), only assigns a flag
under a lock (`:144-146`). The registry override `ros-cl2-20261201.json` lists the reviewed class, and the card's floor follows it. At R0 the
conformance suite does not require the e-stop to reach the device (SAFE-028): the package serves no effect for it to
stop.

## Tags

`ros`, `ros2`, `lidar`, `position`, `sensor`, `hakoniwa`, `simulation`
