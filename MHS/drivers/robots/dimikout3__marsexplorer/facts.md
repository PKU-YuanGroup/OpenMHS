# Facts and tags for gh.dimikout3/marsexplorer

Every fact cites its source at commit `6533a9a05bde1050bc639ee40096240680ad6f2d`, relative to the clone root
`robots/dimikout3/marsexplorer`. The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The gym environment explorer-v01 is registered with entry point mars_explorer.envs:Explorer when mars_explorer is imported | upstream_code | mars-explorer/mars_explorer/__init__.py:1-6 |
| Explorer subclasses the legacy gym.Env | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:12 |
| The action space is Discrete(4): four integer actions 0, 1, 2 and 3 | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:32 |
| The observation space is a Box with minimum 0 and maximum 1 | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:33 |
| The default map is 21 by 21 cells | upstream_code | mars-explorer/mars_explorer/envs/settings.py:5 |
| Action 0 moves one cell on the first axis, action 1 the opposite way, action 2 one cell on the second axis and action 3 the opposite way | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:111-120 |
| A move outside the map sets out_of_bounds and a move into an obstacle sets collision | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:128-141 |
| The step reward is the number of newly explored cells minus the movement cost | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:178-182 |
| The default movement cost is 0.2 | upstream_code | mars-explorer/mars_explorer/envs/settings.py:7 |
| The episode ends when timeStep is greater than max_steps | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:187 |
| The default max_steps is 400 | upstream_code | mars-explorer/mars_explorer/envs/settings.py:25 |
| The episode ends with bonus_reward when more than 95 percent of the map is explored | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:189-191 |
| The default bonus_reward is 400 | upstream_code | mars-explorer/mars_explorer/envs/settings.py:26 |
| A collision or an out-of-bounds move ends the episode with collision_reward or out_of_bounds_reward | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:192-197 |
| The default collision_reward and out_of_bounds_reward are -400 | upstream_code | mars-explorer/mars_explorer/envs/settings.py:27-28 |
| The lidar scans 32 channels with a range of 6 cells | upstream_code | mars-explorer/mars_explorer/envs/settings.py:31-32 |
| The default initial position is [0, 0] | upstream_code | mars-explorer/mars_explorer/envs/settings.py:4 |
| The default configuration places 12 obstacles with margins [1, 1] and obstacle size [2, 2] | upstream_code | mars-explorer/mars_explorer/envs/settings.py:12-23 |
| reset() takes no arguments and returns the initial observation | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:38-92 |
| step() returns the legacy four-tuple (observation, reward, done, info) | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:207-216 |
| reset() has no seed parameter and the class defines no seed() method | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:38 |
| Obstacle positions are drawn with numpy's global random generator (np.random.randint) | upstream_code | mars-explorer/mars_explorer/utils/randomMapGenerator.py:71-72 |
| The lidar resolution default is 200 samples | upstream_code | mars-explorer/mars_explorer/utils/lidarSensor.py:6-7 |
| setup.py declares gym>=0.9.6, numpy>=1.19.2 and pygame>=2.0.0 and sets py_modules=[] with no packages | upstream_code | mars-explorer/setup.py:8-14 |
| The upstream README installs the nested project with pip install -e mars-explorer | upstream_code | README.md:25 |
| setup.sh installs the nested project with pip install -e mars-explorer | upstream_code | setup.sh:3 |
| randomMapGenerator.py and lidarSensor.py import matplotlib.pyplot at module import | upstream_code | mars-explorer/mars_explorer/utils/randomMapGenerator.py:1-2 |
| lidarSensor.py and randomMapGenerator.py use np.int, which NumPy removed in 1.24 | upstream_code | mars-explorer/mars_explorer/utils/lidarSensor.py:26 |
| The clone's conda environment pins Python 3.8.5, numpy 1.19.2 and matplotlib 3.3.2 | upstream_code | setup/enviroment.yml:38-57 |
| The clone's conda environment pins legacy gym 0.17.3 | upstream_code | setup/enviroment.yml:103 |
| Viewer.__init__ calls pygame.display.set_mode | upstream_code | mars-explorer/mars_explorer/render/viewer.py:15 |
| render() constructs the Viewer on its first call; reset() and step() never do | upstream_code | mars-explorer/mars_explorer/envs/explorer.py:100-106 |

## Sim backend registration and installation

`MarsExplorer.env_module = "mars_explorer"`: importing that package executes
`from gym.envs.registration import register` (`mars-explorer/mars_explorer/__init__.py:1`) and registers
`explorer-v01` with entry point `mars_explorer.envs:Explorer` (`:3-6`). The bridge imports `env_module` before
`gym.make(env_id)` and then makes the id in the legacy `gym` registry that holds it. The upstream is the nested
project `mars-explorer/setup.py:3-15`; `README.md:25` and `setup.sh:3` install it with `pip install -e mars-explorer`.
`setup.py:14` sets `py_modules=[]` and names no `packages`, so a non-editable wheel publishes no `mars_explorer`
module; `driver.py` therefore calls `site.addsitedir("/src/mars-explorer")`, which is the `.pth` effect of the
upstream's own editable install. The gate's `editable.txt` keeps that tree at `/src`.
`requirements.txt` installs the real package from `./mars-explorer` (dependency declaration `setup.py:8-12`) and the
undeclared `matplotlib` import (`randomMapGenerator.py:2`, `lidarSensor.py:2`); `constraints.txt` pins legacy
`gym==0.23.1` (legacy `gym.Env`, `reset()` and four-value `step()`) and `numpy==1.23.5` (the last release before
`np.int` was removed in 1.24). The clone's own conda pins (Python 3.8.5, gym 0.17.3, numpy 1.19.2, matplotlib 3.3.2)
are recorded above; the gate runs Python 3.10, so the nearest releases with cp310 linux/arm64 wheels are used.

## Fidelity contract

`driver.py` publishes two contracts. The class-level `fidelity` describes the package's fake (the pure Python grid
world in `fake.py`): engine `analytic:mars-explorer pure Python grid-world fake`, level F0 because the fake
integrates no physics, determinism `none` because its map comes from Python's `random.Random` and `reset()` takes no
seed, `timestep_ms` 0 (one discrete transition per step), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore, and gaps that say it is a re-implementation whose random stream differs from upstream.
`fidelity_by_backend["sim"]` describes the real environment that the registration builds: engine
`gym:explorer-v01`, level F0 (one step attempts a move to an adjacent cell; a blocked or out-of-bounds attempt
leaves position unchanged and ends the episode; lidar is geometric ray casting, with no force, contact, actuator
or sensor-noise dynamics; `mars-explorer/mars_explorer/envs/explorer.py:111-141,155-173,185-197`;
`mars-explorer/mars_explorer/utils/lidarSensor.py:20-68`), determinism `none`
(the map is drawn from numpy's global RNG, `randomMapGenerator.py:71-72`, `:38-39`, and `reset()` takes no seed,
`explorer.py:38`; the MHS seed does not control the map), `timestep_ms` 0 (one step is one control transition;
`explorer.py:164-173`, `:207-216`), `realtime_factor` 0, clock `lockstep`, reset `full` (`explorer.py:38-92`), no
snapshot and restore, and the real gaps: a blocked or out-of-bounds move leaves position unchanged and ends the
episode, the MHS seed not controlling the map, no wall-clock pacing, the bridge serializes the 21 x 21 x 1
observation as nested lists
(441 numbers) and does not bind rendering (`mars-explorer/mars_explorer/envs/explorer.py:33,78-81,100-108`,
`mars-explorer/mars_explorer/envs/settings.py:5`, `MHS/sdk/src/mhs/bridge/gymnasium.py:1525-1530`, generated action
list `REFERENCE.md:27-91`), and no validation against a device.
The sim contract does not publish the fake's contract.

Limits: the driver declares none. The only bound is the action space, which the Gymnasium bridge derives from
`Discrete(4)` (`action.index` from 0 to 3, source `upstream_code`, ref
`mars-explorer/mars_explorer/envs/explorer.py:32`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is
simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the last
observation stays readable. The bridge's `autoreset` is on: a step after a terminal state starts the next episode
(the upstream environment ends an episode at `explorer.py:185-197`; the wrapper resets before the next action).

Tags: mars, exploration, grid-world, lidar, reinforcement-learning, simulation, gym
