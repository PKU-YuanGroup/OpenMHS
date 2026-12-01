# Facts and tags for gh.gustavo-moura/itomori

Every fact cites its source at commit `0c2da173bf989736f919772d3c6cbc2fea098b72`. All facts are `upstream_code`
except the README install fact, which is `vendor_doc`: the clone is the simulator and a code or document line is the
evidence. The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the
driver, not from this page.

| fact | source | ref |
|---|---|---|
| itomori/Navigation2DEnv-v0 is registered with entry point itomori.envs:Navigation2DEnv and max_episode_steps=300 | upstream_code | itomori/__init__.py:3-7 |
| Importing itomori executes both module-level register calls, so the id is in the gymnasium registry before gymnasium.make | upstream_code | itomori/__init__.py:1-13 |
| hello_world.py imports itomori, then makes itomori/Navigation2DEnv-v0 with rgb_array rendering and an explicit map | upstream_code | hello_world.py:4-12 |
| navigation2d.py imports gymnasium, matplotlib, numpy, pygame, gymnasium.spaces and scipy.stats.norm at module scope | upstream_code | itomori/envs/navigation2d.py:4-13 |
| itomori.envs.utils imports yaml at module scope and navigation2d imports euclidean_distance from it (itomori/envs/navigation2d.py:12) | upstream_code | itomori/envs/utils.py:3 |
| The constructor defaults render_mode to 'human' and accepts only 'human' or 'rgb_array' | upstream_code | itomori/envs/navigation2d.py:21-39 |
| The constructor's default map_filepath is the relative path itomori/navigation2d_config/maps/10x10/10x10_NoObstacle.json | upstream_code | itomori/envs/navigation2d.py:22 |
| default_uav_args sets velocity_initial 0, velocity_min 0, velocity_max 50, velocity_change_min -10, velocity_change_max 100, angle_initial 0, angle_change_min -10, angle_change_max 10, delta_T 0.1, gps_uncertainty_initial 0.5 and gps_uncertainty_increment 0.02 | upstream_code | itomori/envs/configs.py:2-13 |
| load_uav_args documents velocity in m/s, angle change in degrees/s, velocity change in m/s**2, delta_T in s and GPS uncertainty in m | upstream_code | itomori/envs/navigation2d.py:133-140 |
| The observation space is a Dict of origin (x, y in 0..50), destination (x, y in 0..size) and agent_location (x, y in 0..size; velocity in velocity_min..velocity_max; angle unbounded and risk/GPS uncertainty in 0..inf) | upstream_code | itomori/envs/navigation2d.py:79-98 |
| The action space is a Box(2) of [angle change, velocity change] with low [angle_change_min, velocity_change_min] and high [angle_change_max, velocity_change_max], dtype float | upstream_code | itomori/envs/navigation2d.py:100-111 |
| The starting agent location is [origin x, origin y, velocity_initial, angle_initial] | upstream_code | itomori/envs/navigation2d.py:55-62 |
| _move unpacks the action as ac, vc = action, so the first action value is the angle change and the second the velocity change | upstream_code | itomori/envs/navigation2d.py:325 |
| A step sets velocity to v + velocity_change*delta_T clipped to [velocity_min, velocity_max] and the angle to a + angle_change*delta_T clipped to [angle_change_min, angle_change_max] | upstream_code | itomori/envs/navigation2d.py:329-335 |
| A step then advances x by v_next*cos(angle_next)*delta_T + velocity_change*cos(angle_next)*delta_T**2/2 (sin for y) and clips each coordinate to [0, size] | upstream_code | itomori/envs/navigation2d.py:337-343 |
| reset sets timestep 0, previous_agent_location None, the agent at the starting location with risk from chance_constraint and the current gps_uncertainty, and the history to that one location | upstream_code | itomori/envs/navigation2d.py:217-235 |
| step increments timestep, adds gps_uncertainty_increment to gps_uncertainty, appends the new location to the history, and returns observation, reward, terminated, truncated=False and info | upstream_code | itomori/envs/navigation2d.py:237-261 |
| destination_tolerance is 1.5 m | upstream_code | itomori/envs/navigation2d.py:46 |
| is_done is true when the distance to the destination is below destination_tolerance or the agent failed | upstream_code | itomori/envs/navigation2d.py:202-212 |
| is_outofbounds is true when any coordinate is <= 0 or >= size | upstream_code | itomori/envs/navigation2d.py:214-215 |
| is_failed is true when the agent is out of bounds or its segment hits an obstacle | upstream_code | itomori/envs/navigation2d.py:194-200 |
| The reward is distance_weight*distance + steps_weight*len(agent_location_history) + risk_weight*risk, and math.inf when the agent failed | upstream_code | itomori/envs/navigation2d.py:349-369 |
| reward_weights defaults to distance 0.9, steps 0.1 and risk 0, and the constructor asserts that the weights sum to 1 | upstream_code | itomori/envs/navigation2d.py:24-42 |
| A map JSON declares size in m, origin [x, y], destination [x, y] and a list of polygon obstacles | upstream_code | itomori/envs/navigation2d.py:162-166 |
| The 10x10_NoObstacle.json map has size 10, origin [1, 1], destination [9, 9] and no obstacles | upstream_code | itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json:1-6 |
| step always returns truncated=False | upstream_code | itomori/envs/navigation2d.py:255 |
| reset calls _render_frame when render_mode is 'human' | upstream_code | itomori/envs/navigation2d.py:232-233 |
| step calls _render_frame when render_mode is 'human' | upstream_code | itomori/envs/navigation2d.py:258-259 |
| _render_frame initializes pygame and opens the display with pygame.display.set_mode | upstream_code | itomori/envs/navigation2d.py:388-392 |
| The shipped default no-obstacle map is at itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json, not at the constructor's default itomori/navigation2d_config/... path (navigation2d.py:22) | upstream_code | itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json:1-6 |
| README documents pip install -e . for this package | vendor_doc | README.md:62-68 |
| setup.py calls setup() twice, first for itomori 1.0.0 with find_packages() and then for itomori 0.0.1 without packages | upstream_code | setup.py:3-18 |
| Neither setup call declares the map JSON as package data | upstream_code | setup.py:3-18 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(2)`: `action.values` from `[-10, -10]` to `[10, 100]` for the default `uav_args`, with no source and the ref
`action_space of the fake backend .fake:FakeNavigation2DEnv`), and `ticks` (1 to `max_ticks`, 10000 by default). The
device is simulated (R0), so no limit is `operator_required`. The numbers in `default_uav_args` are constructor
defaults, not device bounds: a deployment may pass a different `uav_args` and the action space follows it.

Fidelity contract (`driver.py`): the class-level `fidelity = {...}` is the fake's, engine
`itomori:Navigation2DEnv-v0`, level F0 (a kinematic point model with no mass, force, actuator, contact or noise model;
the gaps say so), determinism `seeded` with `seed_control` `parameter` (the environment draws no random numbers, so a
reset always starts at the map origin), timestep 100 ms (`delta_T = 0.1` s, `configs.py:11`), `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot and restore. The gaps name the fake's coverage (the shipped 10x10
no-obstacle map only) and the upstream default `map_filepath` mismatch.

`fidelity_by_backend["sim"]` publishes the real environment's contract instead: engine
`itomori:Navigation2DEnv-v0 (kinematic point model)`, level F0 because the upstream is also a kinematic point model
with no dynamics (`navigation2d.py:306-347`), determinism `none` (reset forwards `seed` to Gymnasium and the SDK's
next-reset seed capability remains supported, but the reset does not restore accumulated GPS uncertainty;
`navigation2d.py:151-154, 217-250, 325-347`; `configs.py:12-13`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,
3581-3596`), a 100 ms timestep (`configs.py:11`) and `realtime_factor` 0.4 as the nominal four-frame-per-second
render ceiling (`:17`, `:258-259`, `:549-557`; actual throughput can be lower), and gaps for the missing dynamics,
the fixed GPS-uncertainty increment (`:242`) that also carries across resets (`:153`, `:225`), the chance-constraint
risk (`:601-658`), the explicit map path (the default at `:22` does not exist), the pygame window opened by
reset/step in human mode (`:232-233`, `:258-259`, `:388-392`, served under the Xvfb display), each step advancing
100 ms of simulated time with synchronous human rendering limiting completed steps to at most four per second, no
snapshots, the infinite reward of a step that enters the failure state, which the bridge reports as a device fault
(`navigation2d.py:194-212,349-352`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3460-3462`), and the runtime's
software-latch stop (the environment publishes no stop or pause, `navigation2d.py:16-761`).

Sim path: the bridge imports `itomori` first (`itomori/__init__.py:1-13` registers the id; `hello_world.py:4-12` uses
it), then `gymnasium.make("itomori/Navigation2DEnv-v0", map_filepath=...)` with the shipped map file
(`itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json:1-6`). The driver leaves `render_mode` unset,
so the upstream `human` default (`navigation2d.py:21`) runs with the virtual display. The record states the install the
recorded run used (`sim.lock.json`: `install`); `README.md:62-68` documents the editable install. Line numbers under
`MHS/` are those of OpenMHS main at 2b057e79.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.


Tags: uav, navigation, risk-aware, reinforcement-learning, simulation, gymnasium
