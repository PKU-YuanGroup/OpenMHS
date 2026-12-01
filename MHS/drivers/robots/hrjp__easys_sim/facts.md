# Facts and tags for gh.hrjp/easys_sim

Every fact cites the read-only clone at `65f5daeb8fb82970ea03b5a0cc7a24509ea8c5c5`.
`upstream_code` is a code, launch, SDF or YAML line of the clone; `vendor_doc` is text of the clone.
The driver supplies the generated class facts, and `facts.md` also documents deployment details; `reference.json` is generated from the driver.
The deployment facts below document `sim.lock.draft.json` and `sim.deployment.json`.

The chosen device is the shipped camera pipeline: the Gazebo camera feed bridged as a ROS 2
`sensor_msgs/msg/Image` on `/camera`, and the `balloon_detect` node's annotated
`sensor_msgs/Image` output on `image_processed`. The package captures complete pixels as
bounded local PNG artifacts. It does not run or claim the OpenCV detector.

| fact | source | ref |
|---|---|---|
| The README states Ubuntu 22.04, ROS 2 Humble and Gazebo Garden. | vendor_doc | README.md:4-7 |
| The README's manual setup installs `libgz-sim7-dev` and `ros-humble-ros-gzgarden` and clones the separate Easys_ros repository next to Easys_sim. | vendor_doc | README.md:11-22 |
| The simulation launch includes the ros_gz_sim Gazebo launch and starts the ros_gz_bridge parameter_bridge node with bridge_topic.yaml. | upstream_code | Easys_description/launch/sim.launch.xml:7-15 |
| The simulation launch's default world is warehouse_world_easys.sdf; the warehouse world includes a MovAi Warehouse from fuel.ignitionrobotics.org. | upstream_code | Easys_description/launch/sim.launch.xml:3-10; Easys_description/world/warehouse_world_easys.sdf:61-68 |
| The Under Water Robocon launch defaults to ai_challenge.sdf, includes the simulation launch and starts the balloon_detect node. | upstream_code | uw_robocon_sim/launch/joy_sim.launch.xml:1-10 |
| ai_challenge.sdf sets a 1 ms physics step and a real-time factor of 1.0, loads the physics, user-command, scene-broadcaster and buoyancy systems, and includes the local pool, balloons and easys_a1_assembly models. | upstream_code | uw_robocon_sim/world/ai_challenge.sdf:10-30,61-84 |
| The buoyancy system uses a uniform fluid density of 1000. | upstream_code | uw_robocon_sim/world/ai_challenge.sdf:26-30 |
| The easys_a1_assembly includes easys_a1.sdf and adds the odometry publisher, four thruster and hydrodynamics plugins. | upstream_code | Easys_description/model/easys_a1_assembly.sdf:3-87 |
| The Easys_description and uw_robocon_sim colcon hooks prepend their installed model and world directories to GZ_SIM_RESOURCE_PATH. | upstream_code | Easys_description/hooks/hook.sh.in:1-2; uw_robocon_sim/hooks/hook.sh.in:1-2 |
| bridge_topic.yaml maps ROS `/camera` to Gazebo `/camera` with ROS type `sensor_msgs/msg/Image` and Gazebo type `gz.msgs.Image`. | upstream_code | Easys_description/config/ros_gz_bridge/bridge_topic.yaml:38-42 |
| The Easys camera sensor is named `camera`, type `camera`, with width 320, height 240, horizontal FOV 1.047, update rate 30 Hz and Gazebo topic `camera`; the model uses the `gz-sim-sensors-system` plugin with the ogre2 render engine. | upstream_code | Easys_description/model/easys_a1.sdf:260-283 |
| `balloon_detect` imports `Image` from `sensor_msgs.msg`, subscribes to the absolute `/camera` topic with queue size 10 and creates an Image publisher on the relative `image_processed` topic with queue size 10. | upstream_code | balloon_detect/balloon_detect/balloon_detect.py:3-17 |
| `image_callback` converts the received frame from RGB to HSV, builds a red mask from two hue bands and blue and yellow masks, and passes each mask with the label Red, Blue or Yellow to `mask2boudingbox`. | upstream_code | balloon_detect/balloon_detect/balloon_detect.py:20-55 |
| `mask2boudingbox` finds the external contours of the mask it is given and, for each contour whose area exceeds 50, draws a green rectangle and the color label on the current frame. | upstream_code | balloon_detect/balloon_detect/balloon_detect.py:91-108 |
| `image_callback` converts the annotated frame back to an Image with `cv2_to_imgmsg` and encoding `rgb8`, passing no header, and publishes it with `self.publisher`. | upstream_code | balloon_detect/balloon_detect/balloon_detect.py:85-89 |
| The Under Water Robocon launch includes the simulation launch and starts the `balloon_detect` node. | upstream_code | uw_robocon_sim/launch/joy_sim.launch.xml:5-10 |
| bridge_topic.yaml maps four thruster command topics from `std_msgs/msg/Float64` to `gz.msgs.Double`. | upstream_code | Easys_description/config/ros_gz_bridge/bridge_topic.yaml:2-24 |
| bridge_topic.yaml also maps `/tf` as `tf2_msgs/msg/TFMessage` (Gazebo `gz.msgs.Pose_V`) and `/imu` as `sensor_msgs/msg/Imu` (Gazebo `gz.msgs.IMU`). | upstream_code | Easys_description/config/ros_gz_bridge/bridge_topic.yaml:26-36 |
| The simulation launch also starts `robot_state_publisher`, `joy_node`, the Easys_ros nodes `joy2cmd`, `Easys_controller` and `thruster_output_converter`, and `rviz2`. | upstream_code | Easys_description/launch/sim.launch.xml:17-41 |
| The README's manual setup clones the separate Easys_ros repository next to Easys_sim. | vendor_doc | README.md:11-19 |
| The `balloon_detect` package manifest declares only test dependencies; the node imports rclpy, sensor_msgs, cv_bridge, cv2 and numpy, which the manifest does not name. | upstream_code | balloon_detect/package.xml:10-18; balloon_detect/balloon_detect/balloon_detect.py:1-6 |
| The `easys` model declares a camera sensor named `camera` with width 320, height 240, update rate 30 Hz and Gazebo topic `camera`, like `easys_a1`. | upstream_code | Easys_description/model/easys.sdf:268-283 |
| The `balloon_detect` package manifest leaves its licence as `TODO: License declaration`. | upstream_code | balloon_detect/package.xml:8 |
| The upstream Dockerfile uses `hrjp/ros2:humble_cuda` as its base image. | upstream_code | docker/humble/Dockerfile:1 |

## Deployment

Colcon builds and installs `Easys_description`, `uw_robocon_sim` and `balloon_detect` in the ROS 2 Jazzy image. The
deployment starts three processes: a `gz sim` server, the deployment's `ros_gz_bridge` `parameter_bridge` with
`bridge_topic.yaml`, and `balloon_detect`. The record explicitly starts `gz sim -r -s --headless-rendering` on the
Robocon default world and skips the upstream launch and its auxiliary nodes. The upstream documents Ubuntu 22.04, ROS 2
Humble and Gazebo Garden (README.md:4-7). The recorded deployment uses `ros:jazzy-ros-base`, Gazebo Harmonic and
`linux/arm64`, with the listed deployment dependencies. The deployment file records that distro and engine difference as
a gap. `ai_challenge.sdf` is self-contained, so the no-network gate and endpoint fetch no Fuel model. The two description
packages' hooks set `GZ_SIM_RESOURCE_PATH` when `/env/ws/setup.sh` is sourced, so `model://` includes resolve inside the
container; `sim.lock.draft.json` also repeats the two installed model directories in `run_env`. The record requests
headless EGL and software rendering through `EGL_PLATFORM=surfaceless` and `LIBGL_ALWAYS_SOFTWARE=1`. Comparative
image quality and timing were not measured.

`ready.topics` lists `/camera` and `/image_processed`. `/camera` is the Gazebo camera through the bridge;
`/image_processed` is published by `balloon_detect` after it receives a frame. The detector does not assign or propagate
a header; its published header values depend on the installed `cv_bridge`. The full YAML configures mappings for `/tf`,
`/imu`, the four thruster topics and `/camera`. The launch includes no controller that originates thruster commands, and
the driver subscribes only to the two image topics.

The configured physics step is 1 ms and the camera update rate is 30 Hz in simulation time (ai_challenge.sdf:10-13,
easys_a1.sdf:268-283). Delivered frame rate and latency are unmeasured. The pinned SDF does not establish which
rigid-body backend the deployed Gazebo server loads; the deployment file records that as an operator-required gap.
The camera is fixed to the vehicle's `base_link` and follows whatever motion the simulation produces
(easys_a1.sdf:266-290). The record launches no vehicle controller. The world's scene contains the local pool and
balloons, but the deployment makes no claim that a balloon is in view at a given capture.

## Tags

`ros`, `ros2`, `gazebo`, `simulation`, `camera`, `image`, `balloon`, `underwater`

## Scope and limits

The camera is passive: it commands no motion, exposure, focus or gain, and the pinned clone
declares no acknowledged ROS stop, pause, reset or world-step service. The four thruster
command publications, `/imu`, `/tf`, Gazebo physics and world control are NOT COVERED. The
driver declares no numeric input bound; `site-limits.example.json` repeats the closed `camera`
selector (`camera`, `detected`) for the class and live device ids and adds no bound. The driver
has no resource state field, so `volatile_fields` is empty: the image capture is an action, not
a continuously sampled state field.

The fake returns a 2x2 placeholder frame, not the sensor's 320x240 image. All fake numbers,
pixels, frame ids and stamps are test data, not facts. The detector assigns no header to its
output, so the fake answers `/image_processed` with a zero stamp and an empty frame id; only the
Under Water Robocon launch starts the detector. The fake evidence is contract_checked; the live
Gazebo, bridge and detector run is the sim record, not the fake.

Model review (2026-11-05): four detector facts were narrowed to their lines, the `/tf` and
`/imu` fact no longer says "from Gazebo", and four facts were added (the other nodes of the
simulation launch, the separate Easys_ros repository, the `easys` model's camera and the
`balloon_detect` manifest's TODO licence).
