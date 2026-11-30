# Facts and tags for gh.avslab/bsk_rl

Every fact cites `upstream_code` at commit `e307f335a3f133ef6dc528a9bb3b2ceb06329605`; the same facts are written into
`driver.py` (`facts = [...]`), and `reference.json` is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| SatelliteTasking-v1 is registered to bsk_rl.gym:SatelliteTasking | upstream_code | src/bsk_rl/__init__.py:22-25 |
| SatelliteTasking is the single-satellite special case of GeneralSatelliteTasking and exposes the satellite's action space directly | upstream_code | src/bsk_rl/gym.py:582-604 |
| SatelliteTasking exposes the satellite's observation space directly | upstream_code | src/bsk_rl/gym.py:606-610 |
| SatelliteTasking refuses to be constructed with anything but exactly one satellite | upstream_code | src/bsk_rl/gym.py:595-599 |
| The multi-satellite base composes a Tuple of the satellites' action spaces | upstream_code | src/bsk_rl/gym.py:480-487 |
| The multi-satellite observation space composes the satellites' observation spaces and calls reset() when no simulator exists yet | upstream_code | src/bsk_rl/gym.py:489-505 |
| A satellite subclass defines observation_spec and action_spec, which determine its observation and action spaces | upstream_code | src/bsk_rl/sats/__init__.py:9-12 |
| The documented construction passes a configured satellite instance to gymnasium.make('SatelliteTasking-v1', ...) | upstream_code | src/bsk_rl/sats/__init__.py:32 |
| With a discrete action spec the satellite's action space is Discrete(sum of each action's n_actions) | upstream_code | src/bsk_rl/act/discrete_actions.py:34-37 |
| An integer action outside the discrete action space raises ValueError('Action index ... out of range') | upstream_code | src/bsk_rl/act/discrete_actions.py:84 |
| Downlink is a DiscreteFSWAction | upstream_code | src/bsk_rl/act/discrete_actions.py:218 |
| DiscreteFSWAction contributes one discrete action (n_actions=1) | upstream_code | src/bsk_rl/act/discrete_actions.py:139 |
| Image is a DiscreteAction and Image(n_ahead_image) contributes n_ahead_image discrete actions | upstream_code | src/bsk_rl/act/discrete_actions.py:244-272 |
| A list observation becomes Box(low=-1e16, high=1e16, shape=(len,)) and a scalar observation becomes a Box of shape (1,) | upstream_code | src/bsk_rl/obs/observations.py:43-48 |
| A Time observation returns the simulation time divided by its normalization, and the normalization is the time limit when norm is not set | upstream_code | src/bsk_rl/obs/observations.py:298-311 |
| The observation builder derives its space from the first observation it builds | upstream_code | src/bsk_rl/obs/observations.py:150-154 |
| reset stores self.seed, calls gymnasium's Env.reset(seed) and numpy.random.seed; a missing seed is time_ns() % 2**32 | upstream_code | src/bsk_rl/gym.py:341-346 |
| The reset options argument is unused | upstream_code | src/bsk_rl/gym.py:331-333 |
| Each reset sets latest_step_duration to 0.0 s | upstream_code | src/bsk_rl/gym.py:356 |
| reset returns the observation and the info mapping | upstream_code | src/bsk_rl/gym.py:408-411 |
| A step applies a non-no-action action through Satellite.set_action and then runs the simulator | upstream_code | src/bsk_rl/gym.py:514-527 |
| Satellite.set_action forwards the action to its action builder | upstream_code | src/bsk_rl/sats/satellite.py:320-326 |
| Each step measures latest_step_duration as the change in simulator time | upstream_code | src/bsk_rl/gym.py:525-527 |
| The step reward is the sum of the rewarder's reward_dict plus failure_penalty for each dead satellite | upstream_code | src/bsk_rl/gym.py:456-462 |
| The episode terminates when a satellite is not alive or its rewarder terminates | upstream_code | src/bsk_rl/gym.py:464-472 |
| The episode truncates when simulator time reaches time_limit or a rewarder truncates | upstream_code | src/bsk_rl/gym.py:474-478 |
| The step returns observation, reward, terminated, truncated and info | upstream_code | src/bsk_rl/gym.py:556-570 |
| info reports each satellite's requires_retasking and the last step duration as d_ts | upstream_code | src/bsk_rl/gym.py:443-454 |
| SatelliteTasking flattens the satellite's info entries to the top level of the step info | upstream_code | src/bsk_rl/gym.py:624-629 |
| A single-satellite step wraps the scalar action in a one-element list | upstream_code | src/bsk_rl/gym.py:617-619 |
| close deletes the simulator when one exists | upstream_code | src/bsk_rl/gym.py:576-579 |
| UniqueImageReward rewards each newly imaged target by its priority, once per target | upstream_code | src/bsk_rl/data/unique_image_data.py:192-199 |
| Importing bsk_rl runs the module-level gymnasium registrations, including SatelliteTasking-v1 | upstream_code | src/bsk_rl/__init__.py:1-30 |
| SatelliteTasking requires a configured satellite instance as its first constructor argument | upstream_code | src/bsk_rl/gym.py:582-595 |
| The upstream integration test configures SatelliteTasking-v1 with a DoNothingSatellite (Time observation, Drift action), UniformTargets(n_targets=0), NoReward, sim_rate=1.0, max_step_duration=10.0 and time_limit=100.0 | upstream_code | tests/integration/test_int_gym_env.py:12-31 |
| The served sim configuration's action space is Discrete(1), so it accepts only action index 0 | upstream_code | tests/integration/test_int_gym_env.py:37-38 |
| The simulator is a Basilisk SimulationBaseClass | upstream_code | src/bsk_rl/sim/simulator.py:21 |
| The simulator constructs the world model from the configured world type | upstream_code | src/bsk_rl/sim/simulator.py:155-165 |
| The simulator propagates for at most max_step_duration and stops earlier at an FSW event or the time limit | upstream_code | src/bsk_rl/sim/simulator.py:167-189 |
| The simulator passes sim_rate to each satellite's dynamics and FSW models | upstream_code | src/bsk_rl/sim/simulator.py:61-64 |
| The dynamics model creates its Basilisk task with dyn_rate as the task step | upstream_code | src/bsk_rl/sim/dyn/base.py:82-86 |
| The environment reports each step's elapsed simulation time as latest_step_duration | upstream_code | src/bsk_rl/gym.py:525-527 |
| reset deletes the previous simulator and constructs a new one with sim_rate, max_step_duration and time_limit | upstream_code | src/bsk_rl/gym.py:338-386 |
| The world model resolves the GGM03S gravity file and the de430 ephemeris directory through Basilisk's support-data fetcher | upstream_code | src/bsk_rl/sim/world.py:178-185 |
| The world model creates the SPICE interface with the ephemeris directory and an epoch message | upstream_code | src/bsk_rl/sim/world.py:187-191 |
| The upstream CI installs the large Basilisk support data with bskLargeData after pip install | upstream_code | .github/actions/build/action.yml:24-26 |

## Limits

The driver declares no Limit and no site-limits overlay. The upstream action space is a property of the configured
satellite, not a fixed number of the environment: the discrete builder sums the `n_actions` of the actions in the
satellite's `action_spec` (`src/bsk_rl/act/discrete_actions.py:34-37`). The bridge therefore derives `action.index`
from the live environment that the fake backend serves, with no source and the reference
`action_space of the fake backend .fake:FakeSatelliteTasking`; that reference is deliberately not a `path:LINE` and G4
does not check it as one. The fake's configuration is test data (see `fake.py`), not a bound of the upstream
environment, so no Limit is authored from it. A deployment that replaces the fake with the real environment gets the
real satellite's action space and therefore the real bound. The served sim configuration's bound is the pinned
fixture's bound, action index 0 only: the integration test asserts `Discrete(1)` for that Drift fixture
(`tests/integration/test_int_gym_env.py:37-38`). The committed reference's `action.index` limit of 0..10 is the fake
backend's test configuration.

## Fidelity contract

The class-level `fidelity` describes the checked fake: `engine` is `bsk_rl:SatelliteTasking-v1`, `fidelity_level`
is `F0` because the fake models tasking state only, `timestep_ms` is 0 because an environment step is event-driven,
`realtime_factor` is 0, the clock is `lockstep`, reset is `full`, and snapshot/restore is false (the environment
class exposes no `get_state`/`set_state`). Determinism is `seeded` with `seed_control` `parameter`: reset accepts a
seed and the fake repeats a trajectory for the same seed and actions, but it uses Python's `random.Random` while
upstream seeds numpy's global generator, so the two do not share a random stream. The fake's gaps name the absent
Basilisk dynamics, the fake configuration, the fixed fake step duration and the random-stream difference.

`fidelity_by_backend["sim"]` is the contract of the real simulator. `engine` is Basilisk's
`SimulationBaseClass` (`src/bsk_rl/sim/simulator.py:21`, constructed at `src/bsk_rl/gym.py:377-386`).
`fidelity_level` is `F1`: the model integrates Basilisk rigid-body spacecraft dynamics (a spacecraft hub with
gravity, aerodynamic drag, reaction wheels and thrusters). No contacts are resolved: the served model is a
free-flying body with no collision geometry or contact response (`src/bsk_rl/sim/dyn/base.py:325-343`, `:519`,
`:526-552`, `:578-581`; `src/bsk_rl/sim/dyn/ground_imaging.py:25-54`).
Determinism is `none` with `seed_control` `parameter`: reset seeds the configured orbit, epoch, attitude and
satellite-component draws (`src/bsk_rl/gym.py:341-346`; `src/bsk_rl/utils/orbital.py:83-90`, `:132-153`;
`src/bsk_rl/utils/attitude.py:20-21`; `src/bsk_rl/sim/dyn/base.py:270-271`, `:589`, `:715`; epoch via
`src/bsk_rl/sim/world.py:158`), and this configuration draws no targets
(`tests/integration/test_int_gym_env.py:24`; the draws at `src/bsk_rl/scene/targets.py:87,148` do not run). The repeatability test compares generated arguments (`tests/integration/test_int_gym_env.py:56-70`).
The bridge state hash includes the episode count and `cap.world.seed.v1` defers the seed until reset
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761`, `:1791-1800`, `:2225-2228`).
A saved probe on 2026-11-30, two reset-seeded runs, found matching endpoint state hashes and observations at
nine points. That bounded result leaves `determinism.kind` at `none`.
`timestep_ms` is 10000, the nominal control period of one `env.step`. Basilisk dynamics and world tasks are
scheduled at 1 s (`src/bsk_rl/sim/dyn/base.py:83-86`, `src/bsk_rl/sim/world.py:101-104`,
`src/bsk_rl/sim/simulator.py:61-64`). The served factory sets `max_step_duration` to 10.0, so one call propagates
nominally ten 1 s integration steps (`tests/integration/test_int_gym_env.py:12-31`). One step of that fixture
returns a Time observation of 0.1, which is 10 s of the 100 s limit (`src/bsk_rl/obs/observations.py:298-311`;
`tests/integration/test_int_gym_env.py:45-47`). Both numbers are in the served `gaps`. The stock Gymnasium family
publishes no operating notes for a backend without a timing declaration. The steps inside a call are not counted
and the step output counts control ticks: the untimed bridge loops `env.step` once per tick and does not read
the Basilisk clock
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3296`, `:3467-3468`). Earlier stops are general simulator behavior:
`Simulator.run` propagates for at most `max_step_duration` and can stop at the environment time limit or an
event (`src/bsk_rl/sim/simulator.py:167-189`). The served `Drift()` schedules its timed terminal event at the
current `sim_time` plus the default duration 1e9 s, later than the 10 s cap, and the served 100 s episode cap
aligns with that 10 s control period (`src/bsk_rl/act/discrete_actions.py:142-159`, `:181-189`;
`tests/integration/test_int_gym_env.py:26-28`, `:49-54`). Termination or truncation can end a multi-tick
request between control calls (`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`). The environment records the
elapsed time as `latest_step_duration` (`src/bsk_rl/gym.py:525-527`).
`reset` is full (`src/bsk_rl/gym.py:338-386`) and snapshot/restore is false because the class exposes
reset/step/close but no `get_state`/`set_state` (`src/bsk_rl/gym.py:315-411`, `:576-579`). Its gaps state the
missing contact response, the selected spacecraft model (orbit, attitude and subsystems; the served `Time`/`Drift`
task exercises no imaging or downlink), the nominal 10 s `Drift` step, that earlier stops are general
simulator behavior, and that termination or truncation can end a multi-tick request between control calls,
no wall-clock pacing, no snapshots, the integration test's DoNothingSatellite configuration
(`tests/integration/test_int_gym_env.py:12-31`) whose action space is Discrete(1), the support-data resolution
(the locked deployment supplies five files in the mounted cache; reset needs them resolvable; Basilisk can also
use a local cache or fetch them; `src/bsk_rl/sim/world.py:178-191`; `.github/actions/build/action.yml:24-26`;
`Basilisk/utilities/supportDataTools/dataFetcher.py:82-85`, `:243-262`), and that the pinned source has no
state-hash equality test. The saved probe's nine matching endpoint hashes and observations do not change
`determinism.kind`, which stays `none`.

## History

2026-10-29, the original fake-only gate, authored by deepseek-v4.1-flash:1017 (`reviewed_by` stays null). It passed
on the fake backend (`python3 -m mhs.driver check MHS/drivers/robots/avslab__bsk_rl --backend fake`, evidence
`contract_checked`, never an MHS-Device level). No hardware was attached and the sim backend was not run. bsk_rl
and Basilisk are not installed where that gate runs, so the checked model is `fake.py`. The derived `action.index`
limit 0..10 is the fake's test configuration (one Downlink plus ten Image actions). The stand-in fidelity is F0,
`timestep_ms` 0, determinism seeded, `snapshot_restore` false. Expected warnings: `G6.NO_NATIVE_CALL` for
`cap.world.seed.v1` and four `G8.NO_UNIT` (ticks, `action.index` and seed twice).

2026-10-30, model review by claude-opus-5-5 (a model and not a human; `reviewed_by` stays null): accepted, and the
reviewer changed no file. After the registry rebuild refreshed `task.json`, the reviewer re-ran the gate.

2026-11-02, model review by gpt-6 (a model and not a human; `reviewed_by` stays null): metadata synchronization
only. `task.json` was copied after a rank-only change (77 to 76). No source entry, contract, safety decision,
attribution or human signature changed.

2026-11-28, the first simulator run. deepseek-v4.1-flash:1017 authored the original sim values (`reviewed_by`
stays null).

2026-11-29, the first review and correction round (`reviewed_by` stays null). An independent review found 6 sim
fidelity values unsupported, and grok-4.7 applied the corrections. deepseek-v4.1-flash:1017 re-checked all 20 sim
fidelity values (10 fields and 10 gap entries): 9 were kept, 8 were corrected (the determinism kind and notes,
`timestep_ms`, and five gap entries), 3 gap entries were removed as facts rather than omissions, and 0 values were
newly turned into gaps.

2026-11-29, the confirmation review held this package because the level and the tick value had been withheld. Both
open questions filed as OpenMHS issue 30 apply to this package and are not decided: the level of a model without
contact resolution, and `timestep_ms` when a tick is a control call. The package declares what recorded packages on
main declare.

2026-11-29, the second round, applied by grok-4.7 (`reviewed_by` stays null): F1, with the gap that no contacts
are resolved, and `timestep_ms` 10000 as the nominal control period of ten 1 s task steps. That declaration leaves
FID-015's sentence "timestep_ms MUST name the physics timestep" unmet.

2026-11-30, the public launcher (`mhs sim serve`) served the real simulator at default limits, achieved CL3, and
reported one optional `SAFE-028` failure. `sim.lock.json` is the record of the gate on the real simulator, written after the
second round; the launcher runs since then matched its gate digest.

2026-11-30, this third round, applied by grok-4.7 (`reviewed_by` stays null). Earlier stops are qualified as
general simulator behavior: the served `Drift()` event is at the current time plus 1e9 s and the 100 s episode
cap aligns with the 10 s control period, and termination or truncation can end a multi-tick request between
control calls. The saved probe's nine matching endpoint hashes and observations are recorded, and
`determinism.kind` stays `none`. No family-method override is present. The stock Gymnasium family publishes no
operating notes for an untimed backend. The 1 s Basilisk task step and the nominal 10000 ms control period stay
in the served `gaps` of `fidelity_by_backend["sim"]`. The fake gate was re-run after these edits.

## Safety

Simulated R0 device. There is no hardware backend and no native stop: the e-stop is the runtime's software latch, and
after it no step or reset is accepted until `mhs.safety.reset` clears the latch; the world state stays readable. No
operator-required bound exists.

Tags: satellite, tasking, astrodynamics, basilisk, reinforcement-learning, simulation, gymnasium
