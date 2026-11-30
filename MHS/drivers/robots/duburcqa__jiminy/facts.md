# Facts and tags for gh.duburcqa/jiminy

Every fact cites its source at commit `accdf3629d9d8c08bb97f2905f010f1616d2168a`. Every entry is `upstream_code`,
because the claims come from the source of the clone, not from a manual. The same facts are written into `driver.py`
(`facts = [...]`); `reference.json` and `REFERENCE.md` are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing gym_jiminy.envs imports register and the environment classes before registering anything, so the registration below happens at that import | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/__init__.py:1-12 |
| The environment is registered as 'cartpole' with max_episode_steps=500, order_enforce=False and disable_env_checker=True | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/__init__.py:31-38 |
| CartPoleJiminyEnv imports the compiled jiminy_py.core module and jiminy_py.simulator.Simulator | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:11-13 |
| CartPoleJiminyEnv resolves its URDF from the installed gym_jiminy.envs package data | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:103-110 |
| The environment step period STEP_DT is 0.02 s and CONTROL_DT is 0.02 s | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:20-23 |
| The failure thresholds are 2.4 for the cart position and 12 degrees for the pole angle | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:24-27 |
| The sampling ranges of cart position, pole angle, cart velocity and pole velocity are all 0.05 | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:28-35 |
| The constructor's continuous flag defaults to False, so the discrete action space is selected | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:82-84 |
| The two encoder sensors are 'slider' on slider_to_cart and 'pole' on cart_to_pole, attached in that order | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:117-121 |
| The EncoderSensor fieldnames are Q and V, so its measurement matrix has a position row then a velocity row | upstream_code | core/src/hardware/basic_sensors.cc:394 |
| The observation flattens the EncoderSensor measurement matrix with reshape((-1,)) | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:197-199 |
| The observation space is a Box with the symmetric position bounds [X_THRESHOLD, THETA_THRESHOLD] and the robot's velocity limit | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:158-169 |
| The three discrete commands are -command_limit, zero and +command_limit, where command_limit is the motor effort limit | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:131-134 |
| The action space is Discrete(len(AVAIL_CTRL)) when continuous is False | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:171-180 |
| The cart motor effort limit is 10 N | upstream_code | data/toys_models/cartpole/cartpole.urdf:25 |
| The cart is 1.0 kg | upstream_code | data/toys_models/cartpole/cartpole.urdf:37-40 |
| The pole is a 0.1 kg point mass at 1.0 m from its joint | upstream_code | data/toys_models/cartpole/cartpole.urdf:59-64 |
| The simulation uses the euler_explicit integrator with dtMax = CONTROL_DT | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:139-147 |
| A reset samples cart position and pole angle, then cart velocity and pole velocity, from the environment's np_random generator | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:184-195 |
| BaseJiminyEnv.reset(seed) calls _initialize_seed | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:560-562 |
| _initialize_seed builds np.random.SeedSequence(seed), derives an SFC64 state and seeds the engine | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:381-394 |
| A discrete action selects its force from AVAIL_CTRL | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:201-208 |
| The reward is 1.0 if the episode is not terminated and 0.0 otherwise | upstream_code | python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:210-216 |
| By default has_terminated returns terminated=False and truncates when the observation is out of bounds | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:1434-1464 |
| A step truncates when the observation is out of bounds or the simulation exceeds simulation_duration_max | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:843-849 |
| The default simulation_duration_max is 86400 s | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:125 |
| The render mode defaults to a viewer backend choice and the constructor does not create a viewer | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:172-198 |
| The viewer is created by render(), which the driver never calls | upstream_code | python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:898-917 |
| Pre-compiled jiminy_py and gym_jiminy binaries are distributed on PyPI and the README installs them with pip | vendor_doc | README.md:78-85 |
| The project version at the pinned commit is 1.8.13 | upstream_code | CMakeLists.txt:5 |
| The compiled distribution is named jiminy-py | upstream_code | python/jiminy_py/setup.py:44-46 |
| gym-jiminy requires jiminy-py~=1.8.13, h5py, numba>=0.56.0, gymnasium>=0.28,<1.1 and typing_extensions>=4.1.0 | upstream_code | python/gym_jiminy/common/setup.py:49-64 |
| gym-jiminy-zoo requires gym-jiminy[toolbox]~=1.8.13 | upstream_code | python/gym_jiminy/envs/setup.py:31-33 |
| The Linux release wheels are built only in manylinux_2_28_x86_64; the aarch64 container entry is commented out | upstream_code | .github/workflows/manylinux.yml:20-26 |
| The wheel build copies the dependency Python bindings into jiminy_py/core | upstream_code | .github/workflows/manylinux.yml:94-99 |
| The release workflow publishes the built wheels to PyPI | upstream_code | .github/workflows/manylinux.yml:217-236 |
| The release build produces a wheel only (python -m build --wheel), not an sdist | upstream_code | build_tools/cmake/buildPythonWheel.cmake:69-73 |
| jiminy_py.core requires the eigenpy, hppfcl and pinocchio modules | upstream_code | python/jiminy_py/src/jiminy_py/core/__init__.py:14-15 |
| jiminy_py.core imports those bindings as jiminy_py.core submodules and registers them under their top-level names when the system copies are absent | upstream_code | python/jiminy_py/src/jiminy_py/core/__init__.py:73-79 |

The observation is the flat `EncoderSensor` matrix: row Q is the slider then the pole joint, row V is the slider then
the pole velocity (`core/src/hardware/basic_sensors.cc:394`, `cartpole.py:117-121`), and `reshape((-1,))` flattens it
row by row (`cartpole.py:197-199`). The four values are therefore `[cart position, pole angle, cart velocity, pole
velocity]`, not the OpenAI Gym order `[cart position, cart velocity, pole angle, pole velocity]`.

The action space is not the OpenAI Gym `Discrete(2)`. `AVAIL_CTRL` is a three-element tuple of the motor effort limit,
zero and the opposite effort (`cartpole.py:131-134`); with the 10 N joint effort limit (`cartpole.urdf:25`) action 0
applies -10 N, action 1 applies 0 N and action 2 applies +10 N. The docstring table at `cartpole.py:54-58` still
describes two actions; the code at `cartpole.py:177-180` and `:208` is authoritative and is what the bridge derives.

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Discrete(3)`: `action.index` from 0 to 2, with no source and the ref
`action_space of the fake backend .fake:FakeCartPoleJiminyEnv`), and `ticks` (1 to `max_ticks`,
10000 by default). The device is simulated (R0), so no limit is `operator_required`.

Termination and truncation: the default `BaseJiminyEnv.has_terminated` returns `terminated=False` and truncates when
the observation leaves the Box of `cartpole.py:158-169` (`generic.py:1434-1464`); a step also truncates at
`simulation_duration_max` (`generic.py:843-849`, default 86400 s at `generic.py:125`), and the registration adds the
500-step limit that `gymnasium.make` applies through its `TimeLimit` wrapper (`__init__.py:31-38`). The reward is
computed from `terminated` only (`cartpole.py:210-216`), so the truncating step still pays 1.0.

Fidelity contract of the fake (`driver.py`, `fidelity = {...}`): engine
`python:point-mass cart-pole stand-in (no Jiminy engine)`, level F0 (a hand-written point-mass state update, not the
rigid-body Jiminy engine: no contacts, friction, actuator, sensor or noise model), determinism `seeded` with
`seed_control` `parameter`, timestep 20 ms (`STEP_DT = 0.02` s, `cartpole.py:20-21`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled and that the fake was never
compared with the upstream environment.

Fidelity contract on the real simulator (`driver.py`, `fidelity_by_backend["sim"]`): engine `jiminy:cartpole`,
level F1. Jiminy integrates the rigid-body cart-pole (`cartpole.py:103-124`, `:139-147`; `cartpole.urdf:1-81`).
No contacts are resolved: the toy URDF defines visual geometry and joints and has no collision geometry
(`cartpole.urdf:1-81`). Contact and actuator fidelity are not modelled because the toy URDF has no collision
geometry (`cartpole.urdf:1-81`) and its only motor is a `SimpleMotor` whose effort is the clamped command without
actuator dynamics (`cartpole.py:113-116`, `core/src/hardware/basic_motors.cc:83-125`); the engine still integrates the
rigid-body cart-pole (`cartpole.py:124`, `:11-13`, `:103-110`, `:139-147`). Determinism is `seeded` with
`seed_control` `parameter`. Reset seeds the environment sampler and the engine (`generic.py:381-394`, `:560-562`;
`cartpole.py:184-208`; `python/jiminy_py/src/jiminy_py/simulator.py:525-561`; `core/src/engine/engine.cc:753-764`;
`core/src/robot/robot.cc:109-142`), and the CartPole encoders use the default empty noise and bias settings
(`core/include/jiminy/core/hardware/abstract_sensor.h:68-74`). That seed route and the measured match support the
seeded claim. `timestep_ms` is 20, the control period: one tick is one control call of `simulator.step(step_dt)`
with `STEP_DT` 0.02 s (`cartpole.py:20-23`, `generic.py:810`). Explicit Euler is capped at 20 ms
(`dtMax = CONTROL_DT`, `cartpole.py:139-147`) and the engine can take a shorter interval
(`generic.py:805-811`; `core/src/stepper/euler_explicit_stepper.cc:6-22`; `core/src/engine/engine.cc:1176`,
`:2062-2088`, `:2220-2228`), so a fixed physics step and repeat count are not established. The physics steps inside
a tick are not counted and the step output counts control ticks. The 20 ms period applies to a completed call.
A failed call can abort before that period without a reported substep count: `Engine::step` raises and aborts
integration (`core/src/engine/engine.cc:2340-2384`) and `BaseJiminyEnv.step` stops the simulation and propagates
the exception (`generic.py:808-814`). The stock family publishes no operating notes for an untimed backend.
There is no `timing_by_backend` entry for sim.
`realtime_factor` 0, clock
`lockstep`, reset `full` (`generic.py:552`, `:599`, `:658`; `cartpole.py:184-195`), no snapshot and restore (no
`checkpoint_by_backend`; the pinned environment defines no `get_state`/`set_state`), the registration's 500-step
`TimeLimit` (`__init__.py:31-38`) with truncation out of bounds or at `simulation_duration_max`
(`generic.py:1434-1464`, `:843-849`, `:125`), no rendering exercised (the constructor resolves `render_mode` but
creates no viewer, `generic.py:127`, `:172-198`; the viewer is created by `render()`, `generic.py:898-917`,
`python/jiminy_py/src/jiminy_py/simulator.py:763-780`), no wall-clock pacing (`generic.py:810`; only ticks advance the
simulation), and only the registered `cartpole` id served (`__init__.py:31-38`).

History: the original fake-only gate on 2026-10-29 did not run the sim backend. The first simulator run was recorded
on 2026-11-28 (historical run). On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (kept 11,
corrected 7, turned 0 into gaps). An independent review on 2026-11-29 found 4 values unsupported and a model
(grok-4.7) applied the first correction round.

The confirmation review of 2026-11-29 held this package for two open questions of the specification: the level of a
model without contact resolution, and `timestep_ms` when a tick is a control call. Both are filed as OpenMHS issue
30 and are not decided. The package declares what recorded packages on main declare (F1 with the stated gap that no
contacts are resolved; the 20 ms control period, with the control call and the Euler cap in the fidelity gaps), which
leaves FID-015's sentence "timestep_ms MUST name the physics timestep" unmet. A model (grok-4.7) applied this second
round. The present `sim.lock.json` is the record of the simulator rerun made on 2026-11-29 after those corrections.
A later confirmation review on 2026-11-29 did not object to the fidelity level or to the tick interval. It held the
package for a defect of the package itself: `_SIM_STEP_NOTE` was unused after the family override was removed, and
it duplicated the served sim gap without the early-abort qualification at `generic.py:808` (a failed
`simulator.step` stops the simulation and raises). A model (grok-4.7) applied this third round on 2026-11-29 by
deleting `_SIM_STEP_NOTE`.

Sim install: `env_module = "gym_jiminy.envs"` is the module whose import runs the registration (`__init__.py:1-12`,
`:31-38`); the real distributions are the published 1.8.13 wheels (README.md:78-85, `CMakeLists.txt:5`,
`python/jiminy_py/setup.py:44-46`, `python/gym_jiminy/common/setup.py:49-64`,
`python/gym_jiminy/envs/setup.py:31-33`). The compiled engine has Linux wheels only for
`manylinux_2_28_x86_64` (`.github/workflows/manylinux.yml:20-26`) and they are published
(`.github/workflows/manylinux.yml:217-236`); the release build emits a wheel only
(`build_tools/cmake/buildPythonWheel.cmake:69-73`), and the wheel carries its own eigenpy/hppfcl/pinocchio bindings
(`.github/workflows/manylinux.yml:94-99`, `python/jiminy_py/src/jiminy_py/core/__init__.py:14-15`, `:73-79`). The
sim-fix inputs therefore select `linux/amd64` (`platform.txt`), install `jiminy-py`, `gym-jiminy`,
`gym-jiminy-zoo` and `gym-jiminy-toolbox` 1.8.13 (`requirements.txt`;
`python/gym_jiminy/envs/gym_jiminy/envs/atlas.py:21` imports the toolbox), keep `gymnasium` in the `<1.1` range, the
Panda3D 1.10 line and `trimesh` 4.x (`constraints.txt`; `python/jiminy_py/setup.py:104-111,118-120`,
`python/jiminy_py/src/jiminy_py/robot.py:18-19`) and make the fresh venv writable for numba's in-tree `cache=True`
files (`python/gym_jiminy/common/gym_jiminy/common/utils/misc.py:52`, `writable-env.txt`).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: cartpole, classic-control, reinforcement-learning, simulation, gymnasium, jiminy
