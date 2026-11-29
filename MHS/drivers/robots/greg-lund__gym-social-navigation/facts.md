# Facts and tags for gh.greg-lund/gym-social-navigation

Every fact cites its source at commit `bdc8e72c0f7f738ebe99b6966b1c37af26a342af`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The package registers social-nav-train-env-v0 with kwargs test=False and social-nav-test-env-v0 with kwargs test=True; both use the entry point gym_social_navigation.envs:SocialNavEnv | upstream_code | gym_social_navigation/__init__.py:3-12 |
| Importing gym_social_navigation runs gym.envs.registration.register for both environment ids | upstream_code | gym_social_navigation/__init__.py:1-12 |
| setup includes package data for csv and npy files only | upstream_code | setup.py:5-8 |
| The constructor joins each pedestrian file onto the directory of this module | upstream_code | gym_social_navigation/envs/social_nav_env.py:40-41 |
| parse_data loads each pedestrian file with np.loadtxt | upstream_code | gym_social_navigation/envs/social_nav_env.py:74-75 |
| The environment uses data from the ETH Pedestrian dataset | vendor_doc | README.md:3 |
| The test flag selects the data/val files; otherwise the data/train files are used | upstream_code | gym_social_navigation/envs/social_nav_env.py:31-38 |
| The robot keeps 3 previous states per agent, tracks at most 4 agents within a 10-unit proximity radius, uses 4 path points and requires a normalised start-goal distance of at least 0.45 | upstream_code | gym_social_navigation/envs/social_nav_env.py:11-18 |
| The maximum robot velocity is 0.75 m/s, velocity is discretised by 0.25 m/s and the fixed steering angle is 30 degrees | upstream_code | gym_social_navigation/envs/social_nav_env.py:12-14 |
| An episode lasts 60 s | upstream_code | gym_social_navigation/envs/social_nav_env.py:19 |
| The dataset timestep is 0.4 s and the episode time is divided by it to give the step limit | upstream_code | gym_social_navigation/envs/social_nav_env.py:51-52 |
| The observation space is a Box of 3 + 2*num_agents*(agent_hist+1) + 2*num_path_points values with low 0 and high 1 | upstream_code | gym_social_navigation/envs/social_nav_env.py:55-58 |
| The action list has three left actions, four straight actions (including speed 0) and three right actions; the action space is Discrete(len(actions)) | upstream_code | gym_social_navigation/envs/social_nav_env.py:59-60 |
| The reward weights are alpha 3.5 for the change in path distance and beta 5 for the change in goal distance; the goal reward is 10, the collision penalty 20 and the out-of-bounds penalty 15 | upstream_code | gym_social_navigation/envs/social_nav_env.py:22-26 |
| The goal threshold is 0.05 and the collision distance is 0.30 | upstream_code | gym_social_navigation/envs/social_nav_env.py:27-28 |
| A reset picks a random dataset, a random start time and a random start and goal position | upstream_code | gym_social_navigation/envs/social_nav_env.py:192-205 |
| Step moves the pose with the fixed steering angle and timestep, then computes the reward from the change in goal distance and path distance | upstream_code | gym_social_navigation/envs/social_nav_env.py:224-263 |
| A collision ends the episode with -collision_penalty, reaching the goal with goal_reward, the time limit with the current reward and leaving the unit square with -out_of_bounds_penalty | upstream_code | gym_social_navigation/envs/social_nav_env.py:266-292 |
| The class derives from gym.Env | upstream_code | gym_social_navigation/envs/social_nav_env.py:1-6 |
| The observation and action spaces are gym.spaces.Box and gym.spaces.Discrete | upstream_code | gym_social_navigation/envs/social_nav_env.py:58-60 |

Limits: the driver declares none. The action bound (`action.index` 0 to 9) and the `ticks` bound (1 to 10000) are
derived by the Gymnasium bridge from the fake environment's `Discrete(10)` action space and the bridge's
`max_ticks`; the bridge gives the action bound no source and the ref
`action_space of the fake backend .fake:FakeSocialNavEnv`, and neither bound is a driver `Limit`. The device is
simulated (R0), so there is no operator-required bound. The upstream action list is built from `dv` and `max_vel` in
`social_nav_env.py:59`; the fake reproduces the same ten values.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the FAKE backend, while
`fidelity_by_backend["sim"]` describes the REAL simulator. The fake contract is engine
`analytic:FakeSocialNavEnv` (a pure Python stand-in that never calls `SocialNavEnv.step`,
`social_nav_env.py:219-294`), level F0, determinism `seeded` with `seed_control` `parameter` (the fake's
`reset(seed=...)` at `fake.py:144-148`), timestep 400 ms copied from `social_nav_env.py:51`, `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot and restore; its gaps say the fake has no dynamics, uses synthetic
two-agent test data rather than the ETH dataset, draws its start and goal from a narrow safe band, provides no
rendering or wall-clock pacing, and was not compared with the upstream environment or a physical device. The sim
contract is engine `custom:gym_social_navigation.envs.SocialNavEnv` (NumPy Dubins-car kinematic updates,
`social_nav_env.py:224-241`; no physics engine), level F0, determinism `none` with `seed_control` `none` because
`reset(self)` takes no seed or options (`social_nav_env.py:186`) and draws from numpy's global generator
(`social_nav_env.py:117-121`, `:138`, `:192` and `:200`), and the bridge's reset seed cannot seed that generator;
timestep 400 ms (`social_nav_env.py:51`), `realtime_factor` 0, clock `lockstep` (`social_nav_env.py:247`), reset
`full` (`social_nav_env.py:186-208`), no snapshot and restore (`social_nav_env.py:186`, `:219` and `:296`), and
gaps for the absent physics and contact dynamics (the only contact is the distance test at
`social_nav_env.py:266-275`), the replayed rather than reactive pedestrian traces
(`social_nav_env.py:67-109`, with the robot's only interaction being that collision check and the reset
start-clearance check at `:128-135`), the absence of wall-clock pacing and seed control, the difference that the
driver sets `autoreset = True` (upstream requires an explicit `reset()`, `social_nav_env.py:219-294`), the unserved
rendering (`social_nav_env.py:296-317`), no snapshot/restore, and no comparison with a physical device (F3 is not
claimed).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable. There is no hardware
backend and no hardware claim.

Sim path (`driver.py`): `env_module = "gym_social_navigation"` because importing that module runs
`register(...)` at `gym_social_navigation/__init__.py:1-12`. `backends["sim"]` is `make_sim_env`. The fake
backend is still `.fake:FakeSocialNavEnv` and does not import the clone. `setup.py:5-8` lists package data
for `*.csv` and `*.npy` only, so the installed wheel omits the `.txt` traces. `social_nav_env.py:8` accepts
only `test`, `social_nav_env.py:40-41` joins each file onto the directory of that module, and
`social_nav_env.py:75` loads it with `np.loadtxt`. `make_sim_env` executes the pinned
`gym_social_navigation/envs/social_nav_env.py` by path (the clone at `robots/greg-lund/gym-social-navigation`,
or `/src` when the install left the export there) and calls `SocialNavEnv(test=False)`. Those are the entry
point and kwargs at `gym_social_navigation/__init__.py:3-7`, so the constructor reads `data/train`
(`social_nav_env.py:35-38`). The loaded module is not inserted into the import table, and the import path is left unchanged. The
registration sets no `max_episode_steps` (`__init__.py:3-7`). `reset(self)` takes no seed
(`social_nav_env.py:186`) and `step` returns `(observation, reward, done, info)` (`social_nav_env.py:219-294`).
The class subclasses `gym.Env` (`social_nav_env.py:1-6`). `setup.py:10` declares unpinned `gym`, `numpy` and
`matplotlib`. `render` draws with pyplot (`social_nav_env.py:296-317`) and is not called by the factory.

Tags: social-navigation, pedestrian, dubins-car, reinforcement-learning, simulation, gym
