# Facts and tags for gh.tudelft-cns-atm/bluesky-gym

Every fact cites its source at commit `8d7d79c63a3dab5de0e7bd8c2afb74737377f2e5`. The same facts are written into
`driver.py` (`facts = [...]`); `reference.json` is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| DescentEnv-v0 is registered with entry point bluesky_gym.envs.descent_env:DescentEnv and max_episode_steps=300 | upstream_code | bluesky_gym/__init__.py:6-10 |
| register_envs is defined in the module body and the DescentEnv-v0 register call is inside that function; importing bluesky_gym does not call register_envs | upstream_code | bluesky_gym/__init__.py:1-10 |
| The documented setup calls bluesky_gym.register_envs() and then gym.make | vendor_doc | README.md:22-26 |
| The training example passes render_mode=None to gym.make | vendor_doc | README.md:43 |
| DescentEnv.__init__ defaults render_mode to None | upstream_code | bluesky_gym/envs/descent_env.py:47 |
| When bs.sim is None the constructor calls bs.init(mode='sim', detached=True) | upstream_code | bluesky_gym/envs/descent_env.py:67-68 |
| The environment imports bluesky as bs | upstream_code | bluesky_gym/envs/descent_env.py:4 |
| The package declares bluesky-simulator>=1.0.7 as a dependency | upstream_code | pyproject.toml:10 |
| The README says BlueSky-Gym is built on BlueSky and Gymnasium | vendor_doc | README.md:3 |
| pygame.display.set_mode runs only when render_mode is human | upstream_code | bluesky_gym/envs/descent_env.py:211-214 |
| DescentEnv is a gymnasium.Env subclass | upstream_code | bluesky_gym/envs/descent_env.py:31 |
| The action space is a Box from -1 to 1 with shape (1,) | upstream_code | bluesky_gym/envs/descent_env.py:61 |
| The observation space is a Dict of altitude, vz, target_altitude and runway_distance, each a Box from -inf to +inf | upstream_code | bluesky_gym/envs/descent_env.py:52-59 |
| ACTION_2_MS is 12.5 | upstream_code | bluesky_gym/envs/descent_env.py:17 |
| _get_action multiplies the action by ACTION_2_MS and its comment says the result is metres per second | upstream_code | bluesky_gym/envs/descent_env.py:145-147 |
| A non-negative action sets the target altitude to 1000000 (a climb command) and a negative action sets it to 0 (a descent command) before setting the selected vertical speed | upstream_code | bluesky_gym/envs/descent_env.py:154-159 |
| The environment sends BlueSky the stack command 'DT 1;FF'; the clone does not state the unit of the DT value | upstream_code | bluesky_gym/envs/descent_env.py:71 |
| ACTION_FREQUENCY is 30 | upstream_code | bluesky_gym/envs/descent_env.py:29 |
| step calls bs.sim.step() ACTION_FREQUENCY times before it reads the observation | upstream_code | bluesky_gym/envs/descent_env.py:187-194 |
| A reset calls super().reset(seed=seed) and then draws the initial altitude with np.random.randint(ALT_MIN, ALT_MAX) and the target altitude as that altitude plus np.random.randint(-TARGET_ALT_DIF, TARGET_ALT_DIF); the clone calls no np.random.seed | upstream_code | bluesky_gym/envs/descent_env.py:161-170 |
| DescentEnv defines reset, step and close and no get_state or set_state | upstream_code | bluesky_gym/envs/descent_env.py:161-276 |
| ALT_MIN is 2000, ALT_MAX is 4000 and TARGET_ALT_DIF is 500 | upstream_code | bluesky_gym/envs/descent_env.py:23-25 |
| A reset calls bs.traf.cre('KL001', actype='A320', acalt=alt_init, acspd=AC_SPD) and switches VNAV off; it does not delete existing traffic or call bs.sim.reset (the only reset call is commented out at :199) | upstream_code | bluesky_gym/envs/descent_env.py:161-181 |
| AC_SPD is 150 | upstream_code | bluesky_gym/envs/descent_env.py:27 |
| The observation normalisation constants are ALT_MEAN 1500, ALT_STD 3000, VZ_MEAN 0, VZ_STD 5, RWY_DIS_MEAN 100 and RWY_DIS_STD 200 | upstream_code | bluesky_gym/envs/descent_env.py:10-15 |
| The observation divides (altitude - ALT_MEAN) by ALT_STD, (vz - VZ_MEAN) by VZ_STD, (target_altitude - ALT_MEAN) by ALT_STD and (runway_distance - RWY_DIS_MEAN) by RWY_DIS_STD | upstream_code | bluesky_gym/envs/descent_env.py:104-107 |
| runway_distance is DEFAULT_RWY_DIS (200) minus the great-circle distance from 52N 4E to the aircraft times NM2KM (1.852) | upstream_code | bluesky_gym/envs/descent_env.py:94-101 |
| The reward is abs(target_altitude - altitude) * ALT_DIF_REWARD_SCALE while the runway is ahead and the altitude is positive, CRASH_PENALTY when the altitude is zero or below, and altitude * RWY_ALT_DIF_REWARD_SCALE when the runway is reached | upstream_code | bluesky_gym/envs/descent_env.py:127-143 |
| ALT_DIF_REWARD_SCALE is -5/3000, CRASH_PENALTY is -100 and RWY_ALT_DIF_REWARD_SCALE is -50/3000 | upstream_code | bluesky_gym/envs/descent_env.py:19-21 |
| A terminated step deletes every aircraft from the BlueSky traffic | upstream_code | bluesky_gym/envs/descent_env.py:200-203 |
| close sends 'quit' to the BlueSky stack | upstream_code | bluesky_gym/envs/descent_env.py:276-277 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the fake
environment (`Box(-1, 1, (1,))`: `action.values` from -1 to 1, with no source and the ref
`action_space of the fake backend .fake:FakeDescentEnv`), and `ticks` (1 to `max_ticks`, 10000 by default). The
device is simulated (R0), so no limit is `operator_required`.

Fidelity contract. The class-level `fidelity` is the FAKE backend's contract: engine
`analytic:FakeDescentEnv (pure-Python kinematic stand-in, no BlueSky)` (`fake.py:81` and `:146-159`), level F0, and
determinism `seeded` with `seed_control` `parameter` (the fake's `reset(seed)` reseeds Python's `random.Random`,
`fake.py:106-117`). Its timestep is 30000 ms per fake tick (the copied `ACTION_FREQUENCY` 30 and `DT 1` period,
`descent_env.py:29` and `:71`; the clone states no unit for `DT`), `realtime_factor` 0, clock `lockstep`, reset
`full`, no snapshot or restore. Its gaps record the absence of BlueSky and dynamics, the placeholder runway
geometry, the fake's ignored selected-altitude switch and the difference from numpy's random stream.

`fidelity_by_backend["sim"]` is the REAL simulator's contract. Engine `bluesky-simulator:bs.sim.step (BlueSky
air-traffic simulation)`: `README.md:3` (built on BlueSky), `pyproject.toml:10` (`bluesky-simulator>=1.0.7`),
`descent_env.py:4` (import bluesky as bs), `:68` (`bs.init(mode='sim', detached=True)`) and `:189`
(`bs.sim.step()`). Level F0: the agent commands a selected altitude and vertical speed (`descent_env.py:145-159`)
and BlueSky advances a kinematic aircraft-performance model (`:187-189`); the served `DescentEnv` constructs no
force, contact, actuator, sensor or noise model (the clone's wind and uncertainty wrappers are not applied), so F1/F2
are not claimed. Determinism `statistical` with `seed_control` `none`: `reset(seed)` calls
`super().reset(seed=seed)` (`:163`), but the altitude and target are drawn with `np.random.randint` from numpy's
global generator (`:169-170`) and the clone calls no `np.random.seed`, so the seed does not control the reset; the
draws are uniform over the stated ranges (`:23-25` and `:169-170`), which is the declared statistical distribution. Timestep
1000 ms is BlueSky's engine step: `DT 1` sets the simulation timestep (`:71`), whose unit is seconds
(bluesky-simulator 1.1.1 at the sim.lock version, `sim.lock.json:34`; `bluesky/core/simtime.py:20-30`,
`bluesky/simulation/simulation.py:47-48` and `bluesky/stack/basecmds.py:200-205`). One `cap.world.step.v1` tick runs
`ACTION_FREQUENCY` 30 of those engine steps (`:29` and `:187-189`), a 30000 ms control period; the package has no
`operating_notes` field, so the repeat is disclosed in the gaps. `realtime_factor` 0 and clock `lockstep`: step runs
30 `bs.sim.step()` calls and returns without a sleep or wall-clock loop (`:187-194`), and the constructor sets FF
fast-forward (`:71`). Reset `partial`: it clears the episode totals and redraws the start, but it does not call
`bs.sim.reset()` (the only call is commented out at `:199`) and `bs.traf.cre` refuses an existing KL001 (`:172`;
bluesky-simulator 1.1.1, `bluesky/traffic/traffic.py:208-210`), so a reset after a truncated episode keeps the old
aircraft and BlueSky state. Snapshot and restore are not offered: the served lifecycle is reset, step and close
(`:161`, `:183` and `:276`) with no `get_state`/`set_state`, and the driver declares no `checkpoint_by_backend`. The
sim gaps state the absent rigid-body/contact/actuator/sensor/noise model, the DT unit and 30-step control period, the
unseeded reset, the partial reset, the absent snapshot support, the unapplied wind and noise wrappers, and that no
physical aircraft was compared (F3 is not claimed).

Safety: simulated R0 device. An e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable. No hardware run was made and the model is unreviewed.

Tags: air-traffic-management, bluesky, descent, vertical-control, reinforcement-learning, simulation, gymnasium
