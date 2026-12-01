# Facts and tags for gh.nplan/gym-line-follower

Every fact cites its source at commit `11b3dd8fe791c02bc36cbbf91c686825776b3025`. Line references under `MHS/` refer
to OpenMHS main at `75188b9a`. The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The package registers LineFollower-v0 (entry point gym_line_follower.envs:LineFollowerEnv) and LineFollowerCamera-v0 (entry point gym_line_follower.envs:LineFollowerCameraEnv) | upstream_code | gym_line_follower/__init__.py:3-12 |
| The action space is a Box of two motor-power values with low -1.0 and high 1.0 | upstream_code | gym_line_follower/envs/line_follower_env.py:80 |
| The constructor defaults are gui=True, nb_cam_pts=8, sub_steps=10, sim_time_step=1/250 s, max_track_err=0.3, power_limit=0.4 and max_time=60 s | upstream_code | gym_line_follower/envs/line_follower_env.py:31-33 |
| The constructor passes p.GUI when gui is true and p.DIRECT when gui is false | upstream_code | gym_line_follower/envs/line_follower_env.py:104 |
| reset() takes no arguments, so the native reset accepts neither seed nor options | upstream_code | gym_line_follower/envs/line_follower_env.py:127 |
| The default observation type is points_latch | upstream_code | gym_line_follower/envs/line_follower_env.py:31-32 |
| reset's package directory is dirname(dirname(__file__)) | upstream_code | gym_line_follower/envs/line_follower_env.py:58 |
| reset calls build_track_plane(..., path=self.local_dir) and then loads track_plane.urdf from that directory | upstream_code | gym_line_follower/envs/line_follower_env.py:149-150 |
| build_track_plane writes track_plane.generated.obj and track_plane.generated.mtl into its path and calls Track.render to write track_texture.generated.png | upstream_code | gym_line_follower/track_plane_builder.py:52-73 |
| The track renderer writes to the supplied save path with cv2.imwrite | upstream_code | gym_line_follower/track.py:332-333 |
| LineFollowerBot loads follower_bot.urdf from the package directory | upstream_code | gym_line_follower/line_follower_bot.py:77 |
| follower_bot.urdf's chassis visual geometry is the chassis.dae mesh | upstream_code | gym_line_follower/follower_bot.urdf:33 |
| The README installs the tree editable with pip3 install -e and says it is installed in place | vendor_doc | README.md:37-42 |
| The README's custom-environment example passes gui=False | vendor_doc | README.md:108 |
| setup() names no packages, package_dir or package_data on a flat layout with media/ and gym_line_follower/ | upstream_code | setup.py:3-10 |
| Importing gym_line_follower runs the legacy gym.envs.registration.register calls for both ids | upstream_code | gym_line_follower/__init__.py:1-12 |
| BulletClient first tries a process-global pybullet.connect(SHARED_MEMORY) without a client id and falls back to the requested connection mode | upstream_code | gym_line_follower/bullet_client.py:9-14 |
| The constructor calls the module-level pybullet.resetDebugVisualizerCamera and pybullet.configureDebugVisualizer after creating the per-instance client, so it also uses implicit client selection | upstream_code | gym_line_follower/envs/line_follower_env.py:104-107 |
| With randomize true, reset draws the track with Track.generate(..., seed=None) and the start-yaw offset with np.random.uniform | upstream_code | gym_line_follower/envs/line_follower_env.py:142-147 |
| Track.generate seeds the global Python and NumPy generators | upstream_code | gym_line_follower/track.py:184-213 |
| One environment step returns the legacy four-value (observation, reward, done, info) tuple | upstream_code | gym_line_follower/envs/line_follower_env.py:239 |
| The points_latch observation space is 2*nb_cam_pts values, with x in [0.0, 0.3] and y in [-0.2, 0.2] for each point | upstream_code | gym_line_follower/envs/line_follower_env.py:89-92 |
| A step scales every action by self.speed_limit before applying it | upstream_code | gym_line_follower/envs/line_follower_env.py:171-172 |
| self.speed_limit is the power_limit constructor argument | upstream_code | gym_line_follower/envs/line_follower_env.py:71 |
| One environment step runs sub_steps simulation steps and then reads the follower bot position | upstream_code | gym_line_follower/envs/line_follower_env.py:179-184 |
| With the constructor defaults sub_steps=10 and sim_time_step=1/250 s, one environment step advances 0.04 s of simulated time | upstream_code | gym_line_follower/envs/line_follower_env.py:31-32 |
| A reset generates a track and, when randomize is true, adds a start-yaw offset drawn uniformly from (-0.2, 0.2) rad | upstream_code | gym_line_follower/envs/line_follower_env.py:142-147 |
| The reward is -0.2 per step plus 1000/nb_checkpoints * (1 - track_err/max_track_err)^2 for every checkpoint reached | upstream_code | gym_line_follower/envs/line_follower_env.py:211-218 |
| The episode ends when the track is done, the progress deviates by more than 0.5, the track error exceeds max_track_err, or the step counter exceeds max_steps; a failed episode gets reward -100 | upstream_code | gym_line_follower/envs/line_follower_env.py:220-234 |
| seed() uses gym.utils.seeding.np_random and returns the seed as a one-element list | upstream_code | gym_line_follower/envs/line_follower_env.py:323-325 |
| LineFollowerCameraEnv subclasses LineFollowerEnv and forces obsv_type='camera' | upstream_code | gym_line_follower/envs/line_follower_env.py:342-345 |
| The camera observation space is a 240 x 320 x 3 uint8 image | upstream_code | gym_line_follower/envs/line_follower_env.py:101-102 |
| The observation is 8 line points as x, y pairs in the robot's coordinate frame, with x in (0, 0.3) and y in (-0.2, 0.2) | vendor_doc | README.md:74-77 |
| The follower starts at the beginning of a closed-loop track and the episode ends when the loop is complete or the follower leaves the line | vendor_doc | README.md:63-67 |

Limits: the driver declares none. The only bound on an input is the action space, which the bridge derives from the
environment's two-element Box (no source, ref `action_space of the fake backend .fake:FakeLineFollowerEnv`), plus
`ticks` (1 to `max_ticks`, 10000 by default). The device is simulated (R0), so no limit is `operator_required`. The
constructor defaults above (power limit, maximum track error, maximum time) are configuration of the upstream
environment, not bounds the driver may impose; a deployment can pass different constructor values to `LineFollowerEnv`,
so they are written as facts about the defaults only.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the fake backend: engine
`analytic:line-follower-kinematics`, level F0 (kinematic unicycle, no rigid-body dynamics, contacts, motor, sensor or
noise model), determinism `seeded` with `seed_control` `parameter`, timestep 40 ms (`sub_steps = 10` times
`sim_time_step = 1/250` s), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. The gaps say
what is not modelled and that the fake track is a fixed circle rather than the randomised Bezier loop. The package's
fake tests exercise the kinematic backend and provide no comparison with the upstream simulator.

`fidelity_by_backend["sim"]` publishes the real contract instead: engine `pybullet 3.2.7:LineFollower-v0`, level F1
(rigid-body dynamics and contacts of `follower_bot.urdf` and `track_plane.urdf`, with no actuator, sensor or noise
validation), determinism `none` with `seed_control` `none` (`reset()` at `line_follower_env.py:127` takes no seed and
never reads `self.np_random`; with `randomize=True` at `:32` it draws the track at `:142-143` and the start yaw at
`:147` from the global generators, while `seed()` at `:323-325` only replaces `self.np_random`), timestep 40 ms (one
environment step = `sub_steps = 10` PyBullet steps of `sim_time_step = 1/250` s at `:31-32,179-184`; the physics
timestep is 4 ms), `realtime_factor` 0, clock `lockstep`, reset `partial`, no snapshot and restore. 3.2.7 is the tested
dependency version (`sim.lock.json`, `environment.resolved`); upstream leaves PyBullet unversioned (`setup.py:5-6`).
Reset reloads the physics scene and robot but is partial: it leaves `self.observation` intact, and the `points_latch`
step reuses the previous observation or its initially empty value (`line_follower_env.py:127-169,189-193`). Repeating a
requested seed gives no reproducibility guarantee. The SDK bridge discards a valid requested seed and returns `0` in the
reset receipt (`MHS/sdk/src/mhs/bridge/gymnasium.py:3481-3503`). The upstream track and start yaw use global RNGs
(`gym_line_follower/track.py:184-192,209-213`). Its gaps record that no physical validation record exists for the
contact, motor and sensor models, the unseeded reset, the 40 ms control period, the generated files written into the
package directory, and the SDK host's built-in halt.

The tested deployment settings are Linux/arm64, Python 3.10 and no display; the recorded pins are Gym 0.17.2, NumPy
1.23.5, SciPy 1.15.3, PyBullet 3.2.7, `opencv-python-headless` 4.8.1.78 and Shapely 1.8.5.post1 (`sim.lock.json`,
`environment.platform`, `environment.python`, `environment.constraints` and `environment.resolved`; no
`environment.display`). The deployment uses `opencv-python-headless` to provide `cv2` and installs SciPy because
`track.py:7` imports it and `setup.py` omits it (`sim.lock.json`, `environment.resolved`). Upstream documents an
editable install (`README.md:37-42`). The recorded deployment requests editable mode and imports the pinned source from
`/src` through the editable fallback (`sim.lock.json`, `environment.install`; `environment.source_on_path` is true).

Safety: simulated R0 device. The fake backend's e-stop is the runtime's software latch. The sim backend runs in the
SDK isolated simulator host and its e-stop is the SDK's `builtin:halt`, which fences new steps and resets. An
in-flight world call can finish before read-back confirms the stop. `mhs.safety.reset` releases a confirmed halt
(`MHS/sdk/docs/sim-host.md:102-108,123-128`). That stop is not an upstream function (`LineFollowerEnv` publishes no
pause or stop, and `close()` only closes a matplotlib plot at `line_follower_env.py:317-321`). After either stop no
step or reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the
state stays readable.

Tags: line-follower, differential-drive, reinforcement-learning, simulation, gym
