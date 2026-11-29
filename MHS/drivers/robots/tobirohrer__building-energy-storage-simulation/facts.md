# Facts and tags for gh.tobirohrer/building-energy-storage-simulation

Every fact cites its source at commit `05b9197c8d6f600bed2a5b092db6de6f07bf3c65`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The action space is Box(low=-1, high=1, shape=(1,)): one float per step, the fraction of the battery's maximum charge per time step | upstream_code | building_energy_storage_simulation/environment.py:45 |
| A step multiplies the action by max_battery_charge_per_timestep and passes the result to the battery | upstream_code | building_energy_storage_simulation/building_simulation.py:90 |
| The battery trims the charge or discharge amount to +-max_battery_charge_per_timestep and clamps the state of charge to 0..capacity | upstream_code | building_energy_storage_simulation/battery.py:34-52 |
| Electricity consumption is the battery energy plus the load minus the solar generation, and a negative value is trimmed to 0 so surplus solar energy is not fed into the grid | upstream_code | building_energy_storage_simulation/building_simulation.py:91-95 |
| The reward is -1 * electricity_consumption * electricity_price | upstream_code | building_energy_storage_simulation/environment.py:147-148 |
| The observation concatenates the battery state of charge with the load, solar and price forecasts, 3*n+1 numbers in that order | upstream_code | building_energy_storage_simulation/environment.py:129-133 |
| The observation space is Box(-inf, inf, shape=(num_forecasting_steps*3+1,)) | upstream_code | building_energy_storage_simulation/environment.py:49-52 |
| step returns terminated when step_count reaches max_timesteps and truncated is always False | upstream_code | building_energy_storage_simulation/environment.py:109-115 |
| Environment.reset() calls BuildingSimulation.reset() | upstream_code | building_energy_storage_simulation/environment.py:73 |
| BuildingSimulation.reset() resets the battery state of charge and sets step_count to 0 | upstream_code | building_energy_storage_simulation/building_simulation.py:51-61 |
| With randomize_start_time_step the reset draws start_index from numpy's global uniform generator; the seed argument of reset is not used | upstream_code | building_energy_storage_simulation/environment.py:61-77 |
| The Environment constructor defaults max_timesteps to 2000 and num_forecasting_steps to 4 | upstream_code | building_energy_storage_simulation/environment.py:29-30 |
| The constructor asserts that max_timesteps plus num_forecasting_steps is not greater than the profile length | upstream_code | building_energy_storage_simulation/environment.py:42-43 |
| The default profiles are loaded from the package's data/preprocessed CSVs: electricity_load_profile.csv, solar_generation_profile.csv and electricity_price_profile.csv | upstream_code | building_energy_storage_simulation/building_simulation.py:27-30 |
| BuildingSimulation converts a scalar electricity_price into a constant profile of the same length as the solar generation profile | upstream_code | building_energy_storage_simulation/building_simulation.py:38-41 |
| Environment.step takes the first element of an iterable action and passes it to the simulation without checking it against the action space; the OpenMHS runtime enforces the Box bound instead | upstream_code | building_energy_storage_simulation/environment.py:104-106 |
| The documented usage constructs Environment(building_simulation=simulation) and then calls env.reset() and env.step(1) | vendor_doc | README.md:29-37 |
| The README documents the action interval [-1;1]: 1 is maximum charging defined by max_battery_charge_per_timestep, -1 maximum discharging and 0 neither | vendor_doc | README.md:66-74 |
| The README documents the observation table: the state of charge in kWh, then n load, n solar and n price forecasts | vendor_doc | README.md:78-83 |
| The README states that the episode ends when max_timesteps is reached | vendor_doc | README.md:94-96 |

The clone never registers an environment id. The sim backend builds the upstream class the way README.md:29-33
does: `BuildingSimulation()` (its defaults load the packaged CSVs, `building_simulation.py:27-30`, through
`pkg_resources` at `utils.py:2` and `utils.py:6`) passed to `Environment`, whose constructor requires
`building_simulation` (`environment.py:27-28`). The returned object is that upstream instance.

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the
environment (`Box(-1, 1, (1,))`: `action.values` from -1 to 1 per element, source `upstream_code`, ref
`building_energy_storage_simulation/environment.py:45`, the line where the clone states the bound), and `ticks` (1 to
`max_ticks`, 10000 by default). The device is simulated (R0), so no limit is `operator_required`.

Fidelity contract: the class-level `fidelity` is the FAKE backend's contract, not the simulator's. It is F0 (a pure
Python stand-in for `Environment`, `BuildingSimulation` and `Battery`), engine `analytic:FakeEnvironment (...)`,
determinism `seeded` with `seed_control` `parameter` because `reset(seed)` seeds the fake's private `random.Random`,
`timestep_ms` 0 (the fake gives one step no duration), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot
and restore. Its gaps say the profile rows are placeholders, that it returns Python lists where upstream returns numpy
arrays, and that it was never compared with the upstream environment.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract, each value cited at the pinned commit:

- engine `analytic:building_energy_storage_simulation.BuildingSimulation`: a step calls
  `BuildingSimulation.simulate_one_step` (`environment.py:106`), which indexes numpy profile rows
  (`building_simulation.py:86-88`) and calls `Battery.use` (`building_simulation.py:90`, `battery.py:24-52`); no
  physics engine is stepped.
- fidelity level F0: analytic energy accounting with one state of charge, no forces, contacts, actuator or sensor
  dynamics (`environment.py:104-110`, `building_simulation.py:86-97`).
- determinism `none` with `seed_control` `none`: `reset` accepts `seed` and `options` but never reads them
  (`environment.py:61-77`), and the served constructor leaves `randomize_start_time_step` and
  `randomize_forecasts_in_observation` at their False defaults (`environment.py:31-32`), so the native served path
  draws no random number and its state and actions repeat. The optional random start (`environment.py:74-76`) and
  forecast noise (`environment.py:136-144`) use numpy's global generator and are not seed-controlled. The Gymnasium
  bridge's state hash includes an incrementing episode counter (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397` and
  `:1862`), so successive resets of one endpoint do not produce identical state hashes; no whole-path replay equality
  is claimed and no upstream trajectory was run or compared.
- `timestep_ms` 0: the source states no duration for one time step; a step consumes one row of the load, solar and
  price profiles and increments `step_count` (`building_simulation.py:86-96`).
- `realtime_factor` 0 and clock `lockstep`: a step is a direct call with no sleep or wall-clock pacing
  (`environment.py:104-110`), and only commands advance the world.
- reset `full`: reset restores the battery state of charge (`battery.py:54-58`) and `step_count` to 0
  (`building_simulation.py:51-61`); `start_index` stays at its default 0 (`building_simulation.py:49`) because the
  served constructor never randomizes it.
- `snapshot_restore` false: `Environment` exposes `reset` (`environment.py:61`) and `step` (`environment.py:79`) and no
  `get_state`/`set_state`.

The sim gaps say the model is analytic energy accounting only, that the source states no step duration and no
whole-path replay hash equality (the Gymnasium bridge's state hash counts an incrementing episode), that render is a
no-op, that snapshot and restore are not offered, and that no physical device was modelled or compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: building-energy, battery, solar, energy-management, reinforcement-learning, simulation, gymnasium
