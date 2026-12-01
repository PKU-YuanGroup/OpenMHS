# Facts and tags for gh.rlxai/rbot

Every fact cites its source at commit `47af3fc3780bd582837f48ce3785d3d68834a1b7`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone:LINE`). The driver reproduces the device
facts in the table below; the reference file is generated from the driver, not from this page. The
deployment section records the process choices with their source lines.

| fact | source | ref |
|---|---|---|
| The 2-D LiDAR is a Gazebo `gpu_lidar` sensor named `lidar_2d` on the absolute `/scan` topic with update rate 15 Hz. | upstream_code | `src/robot/rlai_description/urdf/gazebo/gazebo_sensors.urdf.xacro:39-44` |
| The sensor publishes 720 horizontal samples with resolution 1 and angle bounds -3.14159265 to 3.14159265 rad. | upstream_code | `src/robot/rlai_description/urdf/gazebo/gazebo_sensors.urdf.xacro:47-53` |
| The sensor range is 0.30 to 25.0 m with 0.01 resolution and Gaussian noise standard deviation 0.01. | upstream_code | `src/robot/rlai_description/urdf/gazebo/gazebo_sensors.urdf.xacro:55-63` |
| The sensor frame id is `lidar_2d_link`. | upstream_code | `src/robot/rlai_description/urdf/gazebo/gazebo_sensors.urdf.xacro:45` |
| The `ros_gz_bridge` maps the absolute `/scan` topic from `gz.msgs.LaserScan` to `sensor_msgs/msg/LaserScan` in the GZ_TO_ROS direction. | upstream_code | `src/simulation/rlai_gazebo/config/ros_gz_bridge.yaml:18-22` |
| The 2-D LiDAR mount comment names the topic `/scan` (LaserScan). | upstream_code | `src/robot/rlai_description/urdf/sensors/lidar_2d.urdf.xacro:5-8` |
| The architecture overview lists `/scan` as the 2D lidar signal consumed by the Nav2 costmaps and AMCL. | vendor_doc | `docs/architecture/overview.md:103` |
| The sensor testing guide checks laser data with `ros2 topic echo /scan --once`. | vendor_doc | `docs/sensors/testing-in-rich-worlds.md:21-25` |
| The README lists 2-D LiDAR among the simulated sensors. | vendor_doc | `README.md:50` |
| The top-level simulation launch exposes `lidar_2d_enabled` with default true. | upstream_code | `src/bringup/rlai_bringup/launch/simulation.launch.py:75` |
| The Gazebo launch starts the `ros_gz_bridge` node with `config/ros_gz_bridge.yaml`. | upstream_code | `src/simulation/rlai_gazebo/launch/gazebo.launch.py:235-246` |

The selected device is the simulated 2-D LiDAR. This package observes its `/scan` publication only; it does not
command the mobile base, does not expose the `/e_stop` toggle and declares no stop or safe-state binding.

The bridge refuses non-finite JSON numbers: a live scan whose no-return or out-of-range samples arrive as
non-finite values fails the observation instead of returning a substituted number (a package case covers it; model
review 2026-11-05).

## Deployment

The simulation launch starts the Gazebo server with `gz sim -r`, appends `-s` when the `headless` argument is true,
and appends the resolved world file (`src/simulation/rlai_gazebo/launch/gazebo.launch.py:95-101`). It builds the robot
description by running `xacro` on `robot.urdf.xacro`, passes the result to `robot_state_publisher` with
`use_sim_time` (`gazebo.launch.py:170-213`), spawns the model with `ros_gz_sim create -topic robot_description -name
rlai_bot` after a 3 s timer (`gazebo.launch.py:215-233`), and starts `ros_gz_bridge parameter_bridge` with
`config_file` and `use_sim_time` (`gazebo.launch.py:235-246`). The `rviz_enabled` argument defaults to false
(`gazebo.launch.py:153-157`), and the RViz node runs only under that condition (`gazebo.launch.py:263-274`). The
launch defaults `depth_camera_enabled` and `imu_enabled` to true (`gazebo.launch.py:147-152`).

The default world is `small_warehouse` (`gazebo.launch.py:129-132`). It names the world `small_warehouse`
(`src/simulation/rlai_gazebo/worlds/small_warehouse.sdf:15`), sets a 1 ms step and realtime factor 1.0
(`small_warehouse.sdf:17-20`), and loads the gz-sim physics and sensors systems with `render_engine` OGRE2
(`small_warehouse.sdf:22-28`). It declares a ground plane and four perimeter walls (`small_warehouse.sdf:69-190`).

The description package's manifest declares `robot_state_publisher`, `joint_state_publisher`,
`joint_state_publisher_gui`, `xacro` and `rviz2` (`src/robot/rlai_description/package.xml:12-16`). The control
package's manifest declares `ros2_control`, `ros2_controllers`, `controller_manager`, `diff_drive_controller`,
`joint_state_broadcaster` and `nav2_velocity_smoother` (`src/control/rlai_control/package.xml:12-17`). The Gazebo
package's manifest declares `gz_ros2_control`, `ros_gz_sim`, `ros_gz_bridge`, `rlai_description`, `rlai_control`,
`robot_state_publisher` and `xacro` (`src/simulation/rlai_gazebo/package.xml:12-18`). The robot description includes
the `gz_ros2_control` plugin and points it at `rlai_control/config/controllers.yaml`
(`src/robot/rlai_description/urdf/gazebo/gazebo_sensors.urdf.xacro:25-33`). The control launch spawns
`joint_state_broadcaster` and `diff_drive_controller` through `controller_manager`
(`src/control/rlai_control/launch/control.launch.py:49-69`).

The bridge maps `/clock` from `gz.msgs.Clock` to `rosgraph_msgs/msg/Clock`
(`src/simulation/rlai_gazebo/config/ros_gz_bridge.yaml:4-8`) and `/scan` from `gz.msgs.LaserScan` to
`sensor_msgs/msg/LaserScan` (`ros_gz_bridge.yaml:18-22`). The convenience `/e_stop` service is a
`std_srvs/srv/Trigger` that toggles a software stop and publishes zero `TwistStamped` while engaged
(`src/control/rlai_teleop/rlai_teleop/estop_node.py:7-14` and `:42-60`); it is not an idempotent stop and is not
exposed.

The scanned fields are a command output, not a resource state: the driver declares no `parameters`, no writes and no
state field sampled from a topic, so it declares no `volatile_fields`. The live deployment is
`rbot-small-warehouse`, and its live device id is `mhs://localhost/rbot_scan/sim/rbot-small-warehouse`. The scan
action has no input field and the device has no writable parameter, so no `site-limits.example.json` is shipped;
no limit is `operator_required`.

Tags (short lowercase keywords): `ros`, `ros2`, `gazebo`, `simulation`, `lidar`, `laser`, `scan`, `sensor`.
