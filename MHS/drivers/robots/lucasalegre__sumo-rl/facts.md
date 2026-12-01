# Facts and tags for gh.lucasalegre/sumo-rl

Every fact cites its source at commit `86f0fc41401eeca724b2e8878f5020dc6d70c9b4`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. Line numbers
under `MHS/` refer to OpenMHS main at `a110d4c8`.

This package implements the card's only entry symbol, `sumo_rl.environment.env:SumoEnvironment`, through the
`sumo-rl-v0` registration. Importing `sumo_rl.environment` runs that registration; the sim backend names it with
`env_module = "sumo_rl.environment"`. The upstream gym test creates that registration on the single-intersection
network (`tests/gym_test.py:8-14`); the driver configures the same net and route files as absolute paths into the
pinned clone, and the fake models a single traffic signal with two green phases and four controlled lanes. The tested
Debian Bookworm environment adds `sumo` and `sumo-tools`, recorded in
`sim.lock.json:environment.system_packages`. `sim.lock.json:environment.run_env` sets
`SUMO_HOME=/usr/share/sumo`. `sim.lock.json:gate` records the passing acceptance gate for the upstream SUMO backend.

| fact | source | ref |
|---|---|---|
| sumo-rl-v0 is registered with entry point sumo_rl.environment.env:SumoEnvironment and kwargs single_agent=True | upstream_code | sumo_rl/environment/__init__.py:6-10 |
| SumoEnvironment is a gymnasium.Env for traffic signal control with the SUMO simulator | upstream_code | sumo_rl/environment/env.py:51-56 |
| The environment module raises ImportError when SUMO_HOME is not set | upstream_code | sumo_rl/environment/env.py:8-12 |
| pyproject.toml declares sumolib>=1.14.0 and traci>=1.14.0 as the SUMO client libraries | upstream_code | pyproject.toml:19-20 |
| The README installs SUMO with apt (sumo, sumo-tools, sumo-doc) and sets SUMO_HOME to /usr/share/sumo | vendor_doc | README.md:35-45 |
| The constructor starts a temporary headless sumo instance to read traffic-light metadata. The default episode configuration also selects sumo because use_gui=False and render_mode=None | upstream_code | sumo_rl/environment/env.py:99-181 |
| The constructor starts SUMO with traci.start on the net file, builds the traffic signals from that connection and closes the temporary connection | upstream_code | sumo_rl/environment/env.py:166-181 |
| reset launches SUMO with the net and route files through traci.start; the constructor launches a temporary SUMO with the net file only | upstream_code | sumo_rl/environment/env.py:166-271 |
| The constructor requires net_file and route_file | upstream_code | sumo_rl/environment/env.py:96-97 |
| num_seconds, the simulated seconds of one episode, defaults to 20000 | upstream_code | sumo_rl/environment/env.py:102 |
| delta_time, the simulated seconds between actions, defaults to 5 and yellow_time defaults to 2 | upstream_code | sumo_rl/environment/env.py:106-107 |
| min_green defaults to 5 s and max_green defaults to 50 s | upstream_code | sumo_rl/environment/env.py:108-109 |
| The constructor defaults sumo_seed to 'random' | upstream_code | sumo_rl/environment/env.py:117 |
| A reset without a supplied seed retains the current sumo_seed | upstream_code | sumo_rl/environment/env.py:266-271 |
| sim_max_time is begin_time plus num_seconds | upstream_code | sumo_rl/environment/env.py:142 |
| reset closes the previous simulation, increments the episode, masks a supplied seed to 31 bits and starts SUMO again | upstream_code | sumo_rl/environment/env.py:263-271 |
| For single_agent the reset returns (observation, info) | upstream_code | sumo_rl/environment/env.py:280-281 |
| For single_agent step returns (observation, reward, terminated, truncated, info); terminated is always False and truncated is dones['__all__'] | upstream_code | sumo_rl/environment/env.py:305-313 |
| The episode truncates when sim_step is at least sim_max_time | upstream_code | sumo_rl/environment/env.py:341-344 |
| close stops the SUMO simulation and sets self.sumo to None | upstream_code | sumo_rl/environment/env.py:459-472 |
| sumo_seed is passed to SUMO as --seed unless it is 'random', which passes --random | upstream_code | sumo_rl/environment/env.py:228-231 |
| The action space is Discrete(num_green_phases), one action per green phase | upstream_code | sumo_rl/environment/traffic_signal.py:118 |
| The default reward is the change in cumulative vehicle delay, with waiting times divided by 100 | upstream_code | sumo_rl/environment/traffic_signal.py:232-236 |
| The default observation concatenates the one-hot green phase, a min-green flag, lane densities and lane queues | upstream_code | sumo_rl/environment/observations.py:38-43 |
| The observation space is Box from 0 to 1 with length num_green_phases + 1 + 2 * len(lanes) | upstream_code | sumo_rl/environment/observations.py:45-50 |
| The upstream gym test creates sumo-rl-v0 with the single-intersection network and num_seconds=100 | upstream_code | tests/gym_test.py:8-14 |
| The single-intersection network has two incoming lanes from the north and two from the west | upstream_code | sumo_rl/nets/single-intersection/single-intersection.net.xml:41-55 |
| The single-intersection network declares two green phases and two yellow phases | upstream_code | sumo_rl/nets/single-intersection/single-intersection.net.xml:58-63 |

Limits: the driver declares none. The only input bound is the action space, which the bridge derives from the
environment (`Discrete(2)` on the configured single-intersection network: `action.index` from 0 to 1, with no source
and the ref `action_space of the fake backend .fake:FakeSumoEnvironment`). `ticks` is bounded by the catalogue class
and `max_ticks` (1 to 10000 by default). The device is simulated (R0), so no limit is `operator_required`; there is
nothing for an operator overlay to fill and no `site-limits.example.json`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `sumo-rl:SUMO traffic signal control`, level F0 (the
fake is an analytic/kinematic stand-in without vehicle dynamics), determinism `seeded` with `seed_control`
`parameter` (a reset seed is masked to 31 bits and passed to SUMO as `--seed`, while the upstream default is
`random`), timestep 5000 ms (one environment step advances `delta_time` 5 s), `realtime_factor` 0, clock `lockstep`,
reset `full`, no snapshot and restore. The gaps say what the fake does not model and that it was not compared with
the upstream environment.

The sim backend's contract is declared separately in `fidelity_by_backend["sim"]`: engine Eclipse SUMO via TraCI,
using SUMO-RL 1.4.5, level F1 for its microscopic vehicle dynamics, determinism `none` with `seed_control`
`parameter` (a supplied reset seed is masked to 31 bits and passed as `--seed`; a reset without an explicit seed uses
a pending seed if present, otherwise the first reset defaults to `0` and later resets retain the last native seed; the
binding controls the seed passed to SUMO and makes no replay-equality claim), timestep 5000 ms, `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot and restore, headless and with no camera or render binding. Its timing gap
records that one binding tick is a 5,000 ms control call, that the upstream loop assumes a nominal 1,000 ms native
step from five `simulationStep()` calls for five simulated seconds, and that the pinned source does not explicitly set
or verify that engine default. Its gaps state that the e-stop is the SDK software latch rather than a SUMO pause, that
the Debian SUMO executable version is unverified, and that the run pins for the SUMO clients are recorded in
`sim.lock.json:environment.constraints`.

The sim path in `driver.py` is `env_module = "sumo_rl.environment"` (the module whose body runs the registration at
`sumo_rl/environment/__init__.py:6-10`) plus `env_kwargs` with the absolute net and route paths of
`tests/gym_test.py:8-14`. The pinned tree is installed with `pip install .` (`sim.lock.json:environment.install`)
using its declared dependencies (`pyproject.toml:13-21`). The absolute clone paths select the scenario XML files used
in `tests/gym_test.py:12-13`. The recorded run uses Linux ARM64 and Python 3.10 (`sim.lock.json:environment.platform`
and `environment.python`). It runs headless with no Xvfb, so `environment.display` is omitted.
`sim.lock.json:environment.constraints` lists the run pins for Gymnasium, PettingZoo, NumPy, pandas, Pillow,
`sumolib`, and `traci`, including both SUMO clients at 1.15.0. `environment.resolved` lists the installed Python
distributions.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable. The package declares no
hardware backend and no physical stop path.

Tags: sumo-rl, sumo, traffic-signal-control, reinforcement-learning, simulation, gymnasium
