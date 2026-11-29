OpenMHS is not affiliated with, endorsed by, or a reimplementation of Anthropic's MHS research preview.

# Facts and tags for gh.svengronauer/phoenix-drone-simulation

Every fact cites its source at commit `c5d690732976351f5bbea4161913d98c376a4f04`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| DroneHoverSimpleEnv-v0 is the hover task with PWM control at 100 Hz, simple physics, 100 Hz observations, 10% domain randomization, no aerodynamic effects and instant motor force | vendor_doc | README.md:30 |
| DroneHoverSimpleEnv-v0 is registered with max_episode_steps=500 | upstream_code | phoenix_drone_simulation/__init__.py:9-11 |
| Importing phoenix_drone_simulation runs the module-level register call that adds DroneHoverSimpleEnv-v0 to the gymnasium registry | upstream_code | phoenix_drone_simulation/__init__.py:1-12 |
| The CrazyFlie agent has four control channels (act_dim=4) | upstream_code | phoenix_drone_simulation/envs/agents.py:134 |
| The action space bounds each of the four control channels to [-1, 1] | upstream_code | phoenix_drone_simulation/envs/base.py:148-150 |
| The observation history keeps two (observation, action) pairs | upstream_code | phoenix_drone_simulation/envs/base.py:44 |
| The observation space is a Box bounded by +-1000 whose width is the history length times the observation plus action width | upstream_code | phoenix_drone_simulation/envs/base.py:143-149 |
| With observation noise enabled, the observation concatenates position, quaternion, linear velocity and angular rate | upstream_code | phoenix_drone_simulation/envs/hover.py:159 |
| The hover target is the position [0, 0, 1.0] | upstream_code | phoenix_drone_simulation/envs/hover.py:14 |
| The hover episode terminates when roll or pitch passes 60 degrees, altitude falls below 0.2 m or an angular rate passes 300 degrees per second | upstream_code | phoenix_drone_simulation/envs/hover.py:93-100 |
| The terminal penalty defaults to 100 | upstream_code | phoenix_drone_simulation/envs/hover.py:21 |
| The reward is minus the Euclidean distance to the target minus the action, angle, spin, velocity and terminal penalties | upstream_code | phoenix_drone_simulation/envs/hover.py:169-186 |
| A reset draws a position offset of +-0.25 m, roll and pitch of +-pi/6 rad, yaw of +-2pi rad, linear velocity of +-0.1 m/s and angular rate of +-200 deg/s (yaw +-20 deg/s) | upstream_code | phoenix_drone_simulation/envs/hover.py:200-228 |
| reset accepts a seed keyword but the body does not read it | upstream_code | phoenix_drone_simulation/envs/base.py:382-429 |
| The initial state is drawn with numpy's global random generator through np.random.uniform and np.random.normal | upstream_code | phoenix_drone_simulation/envs/hover.py:200-228 |
| Observation noise is enabled by default (observation_noise=1) | upstream_code | phoenix_drone_simulation/envs/hover.py:12 |
| Domain randomization defaults to 0.10 | upstream_code | phoenix_drone_simulation/envs/hover.py:13 |
| The simple hover environment uses SimplePhysics with the cf21x_sys_eq drone model and sim_freq=100 Hz | upstream_code | phoenix_drone_simulation/envs/hover.py:258-263 |
| The physics timestep is 1/SIM_FREQ | upstream_code | phoenix_drone_simulation/envs/base.py:98 |
| SimplePhysics.step_forward integrates thrust, gravity and torques with an explicit Euler step and writes the result back through the PyBullet client | upstream_code | phoenix_drone_simulation/envs/physics.py:127-199 |
| Only PyBulletPhysics.step_forward calls bc.stepSimulation; SimplePhysics does not | upstream_code | phoenix_drone_simulation/envs/physics.py:122-124 |
| The simple CrazyFlie agent disables first-order motor dynamics | upstream_code | phoenix_drone_simulation/envs/agents.py:486-493 |
| Observation noise draws from numpy's global generator through np.random.normal and np.random.uniform | upstream_code | phoenix_drone_simulation/envs/sensors.py:84-134 |
| Motor thrust noise is an Ornstein-Uhlenbeck process drawn from numpy's global generator through np.random.randn | upstream_code | phoenix_drone_simulation/envs/utils.py:104-107 |
| Domain randomization draws the physics parameters from numpy's global generator | upstream_code | phoenix_drone_simulation/envs/base.py:251-294 |

Limits: The checked fake keeps four action values in -1..1. The Gymnasium bridge derives these unchanged action bounds with source `upstream_code` and ref `phoenix_drone_simulation/envs/base.py:148-150`, where the same-span ones assignment and Box construction state the bounds. The selected environment and width were source-reviewed separately; symbolic shapes alone do not prove a width. `ticks` remains the SDK bridge budget (1 to max_ticks, 10000 by default), not a device limit. This simulated R0 package declares no operator-required hardware limit.

Fidelity contract (`driver.py`): the class-level `fidelity = {...}` is the FAKE backend's contract. Its engine is
`analytic:FakeDroneHoverEnv`, a pure-Python reimplementation; its level is F0 because it never calls the upstream
`SimplePhysics.step_forward` (physics.py:127-199) or PyBullet `stepSimulation` (only PyBulletPhysics does, at
physics.py:123); its determinism is `seeded` with `seed_control` `parameter` because it uses
`random.Random(seed)`; `timestep_ms` 10 ms copies hover.py:263 and base.py:98; `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. Its gaps say what the stand-in leaves out: the upstream's own
dynamics step, contacts, drag, ground effect, aerodynamics, observation noise, the gyro filter, motor thrust noise,
10% domain randomization, wall-clock pacing, snapshot/restore and any comparison with the simulator or a physical
device.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract. Its engine is
`custom:phoenix_drone_simulation.envs.physics:SimplePhysics` (numpy explicit Euler, PyBullet client for state and
quaternion helpers, no `stepSimulation`); its level is F1 for the rigid-body dynamics at physics.py:158-182, with
contacts, drag and ground effect as gaps; its determinism is `statistical` with `seed_control` `none` because
`reset(seed)` accepts but does not read seed (base.py:382-431), the reset state and 10% domain randomization draw
from numpy's global generator (hover.py:203-228, base.py:251-294), and observation and motor-thrust noise do the same
(sensors.py:84-134, utils.py:104-107); nominal `timestep_ms` is 10 ms (hover.py:263, base.py:98,
aggregate_phy_steps=1 at hover.py:255), but the default 10% domain randomization redraws `self.time_step` by +-10%
at each reset (base.py:259-265), so the deployed step is not fixed; `realtime_factor` 0 because step contains no
sleep (base.py:433-475); clock `lockstep`, reset `partial` because the reset restores the PyBullet state and calls
the drone and task resets (base.py:397-431) but leaves the OU thrust-noise state (agents.py:206; utils.py:98-107)
and the sensor gyro bias (sensors.py:68,130-134) intact; no snapshot and restore (base.py:382, 433, 400-405). Its
gaps state the absent contacts, drag, ground effect, actuator dynamics, the unseeded sensor/noise model, the
randomized timestep, the persistent noise state across reset, no wall-clock pacing, no quantitative validation
record in the pinned source (the README cites sim-to-real experiments and a publication, but no metrics or evidence
are in the clone) and that the fake is a separate F0 stand-in that was not compared with this simulator.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: drone, quadrotor, crazyflie, reinforcement-learning, simulation, gymnasium

The card also lists DroneHoverBulletEnv, DroneTakeOffSimpleEnv, DroneTakeOffBulletEnv, DroneCircleSimpleEnv and
DroneCircleBulletEnv. This package serves only DroneHoverSimpleEnv-v0, the first confirmed entry symbol; serve another
by changing `env_id`, `native`, the facts and the fake.

Sim path: `env_module = "phoenix_drone_simulation"`. The registrations are not entry points of the distribution; they
run when that module is imported (`phoenix_drone_simulation/__init__.py:1` imports `register`, and the call at
`:8-12` registers `DroneHoverSimpleEnv-v0`). The README does the same import before `gym.make`
(`README.md:78-79`). No `env_kwargs`: the constructor defaults are the registered environment
(`hover.py:253-266`), and `render_mode` stays unset so `use_graphics` is false and PyBullet connects in `DIRECT`
mode (`base.py:82`, `base.py:175-178`). A `render_mode="human"` make would open a GUI.
