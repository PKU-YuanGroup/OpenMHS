# Facts and tags for gh.mahyaret/gym-panda

Every fact cites its source at commit `92c769fcd4d910b5913f99f96aa7cb1231a9d069`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| PandaEnv is registered as panda-v0 with entry point gym_panda.envs:PandaEnv | upstream_code | gym_panda/__init__.py:3-6 |
| Importing gym_panda runs the register call that creates panda-v0 | upstream_code | gym_panda/__init__.py:1-6 |
| The action space is a four-element Box with every element between -1 and 1 | upstream_code | gym_panda/envs/panda_env.py:22 |
| The observation space is declared as a five-element Box with every element between -1 and 1 | upstream_code | gym_panda/envs/panda_env.py:23 |
| A step moves the hand target by action[0], action[1] and action[2] times 0.005 | upstream_code | gym_panda/envs/panda_env.py:28-31 |
| The fourth action element is the position target of finger joints 9 and 10 | upstream_code | gym_panda/envs/panda_env.py:32-41 |
| The hand state is link 11 and the finger state is joints 9 and 10 | upstream_code | gym_panda/envs/panda_env.py:34-47 |
| The observation is the hand position followed by the two finger positions as a float32 array | upstream_code | gym_panda/envs/panda_env.py:65-66 |
| The episode ends with reward 1 when the object is above z = 0.45, otherwise the reward is 0 and done is false | upstream_code | gym_panda/envs/panda_env.py:51-56 |
| MAX_EPISODE_LEN is 20*100 | upstream_code | gym_panda/envs/panda_env.py:13 |
| A step after MAX_EPISODE_LEN ends the episode with reward 0 | upstream_code | gym_panda/envs/panda_env.py:58-62 |
| A reset draws the object start uniformly in x 0.5 to 0.8 and y -0.2 to 0.2 at z = 0.05 | upstream_code | gym_panda/envs/panda_env.py:87-88 |
| A reset sets gravity to -10 and loads the plane, Panda, table and tray in PyBullet | upstream_code | gym_panda/envs/panda_env.py:73-85 |
| A reset puts the seven arm joints at fixed rest poses and both fingers at 0.08 | upstream_code | gym_panda/envs/panda_env.py:77-82 |
| A step calls PyBullet's stepSimulation once | upstream_code | gym_panda/envs/panda_env.py:43 |
| The constructor takes no arguments and opens a PyBullet GUI client | upstream_code | gym_panda/envs/panda_env.py:18-21 |
| reset() takes no arguments | upstream_code | gym_panda/envs/panda_env.py:68 |
| render() returns an image with 960 columns and 720 rows | upstream_code | gym_panda/envs/panda_env.py:106-115 |
| close() disconnects the PyBullet client | upstream_code | gym_panda/envs/panda_env.py:121-122 |
| The README's PD example states that PyBullet's default timestep is 240 Hz | vendor_doc | README.md:65 |

Limits: the driver declares none. The only bound of the action is the environment's own `Box([-1]*4, [1]*4)`
(`panda_env.py:22`), which the bridge derives into per-element limits on `action.values` with the source
`upstream_code` and the ref `gym_panda/envs/panda_env.py:22`; `ticks` is bounded to 1 through the family's
`max_ticks` (10000). The device is simulated (R0), so no limit is `operator_required` and there is no
`site-limits.example.json`.

## Sim backend

`PandaEnv` uses the implicit PyBullet client for construction, stepping, reset, rendering and disconnect
(`gym_panda/envs/panda_env.py:18-23,25-116,121-122`). The `sim` backend is `.host:make_env` in the SDK isolated
simulator host: the SDK gives each sim driver its own child process and fences further world calls with its built-in
halt (`MHS/sdk/docs/sim-host.md:47-51,100-106`). The child imports `gym_panda` (which runs the registration at
`gym_panda/__init__.py:1-6`) and returns `gym.make('panda-v0')` from the legacy `gym` registry, as `README.md:39-41`
does; the factory follows that usage
exactly, with both imports inside the child and no directory change, constructor kwargs, package-added wrapper or
patch. `driver.py`'s `env_module = "gym_panda"` names the same registering import. The profile's `reset_kwargs` is
empty because `reset()` takes no arguments (`panda_env.py:68`). The sim e-stop is the host's built-in halt, which
refuses to advance the simulation; it is not an upstream function (`PandaEnv` has no pause and `close` only
disconnects, `panda_env.py:121-122`). The host bounds (`start_timeout_s` 600, `step_timeout_s` 120, `reset_timeout_s`
300, `close_timeout_s` 60, `stop_timeout_s` 5, `settle_timeout_s` 60) are package choices, not upstream numbers.
The constructor opens a PyBullet GUI and exposes no headless option (`panda_env.py:18-21`). This Linux run supplies
its X display through Xvfb (the record's display, `sim.lock.json`). The registration (`gym_panda/__init__.py:3-6`) passes no kwargs, so
`env_kwargs` cannot select a headless client. The hosted backend publishes no frame descriptors or render capability
(`MHS/sdk/docs/sim-host.md:95-98`), although `render()` returns the 720x960 RGB array (`panda_env.py:106-116`).

Fidelity contract (`driver.py`, `fidelity = {...}`): the checked fake's contract, engine `fake:gym-panda-kinematic`,
level F0 (a kinematic stand-in that integrates no PyBullet dynamics), determinism `seeded` with `seed_control`
`parameter` (the fake draws the object start from `random.Random(seed)`), timestep 1000/240 ms (about 4.17 ms) from
the README's statement that PyBullet's default is 240 Hz (`README.md:65`), `realtime_factor` 0, clock `lockstep`,
reset `full`, no snapshot and restore. The real PyBullet environment the sim backend opens publishes F1 separately in
`fidelity_by_backend["sim"]` (`driver.py`): engine PyBullet 3.2.7, the recorded run's version (`sim.lock.json`; setup.py:14 leaves pybullet
unversioned), one `stepSimulation` per step (`panda_env.py:43`) at 240 Hz (`README.md:65`), determinism `none`
because `reset()` takes no arguments and draws from the global random module (`panda_env.py:68,87`), reset `full` (it
reloads gravity and every URDF, `panda_env.py:70-93`), no snapshot and restore (only `_get_state`,
`panda_env.py:118-119`), with the GUI display, the host halt, the unbound render and the unvalidated contacts
disclosed as gaps. The clock is `lockstep`: one native step makes one `stepSimulation` call, with no environment-level
frame skip (`panda_env.py:25-66`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3282`), so the documented default gives a
control and physics interval of 1000/240 ≈ 4.167 ms. The recorded linux/arm64 run used `gym==0.23.1` for the
legacy API that `panda_env.py:66,68,93` uses, and `pybullet==3.2.7` (`sim.lock.json`); upstream
`setup.py:13-14` packages `gym_panda` and declares all three dependencies unversioned, so no separate requirements
file or source-path override is needed for the recorded install. Line numbers under `MHS/` are those of OpenMHS main at
2b057e79.

Safety: simulated R0 device. On the fake the e-stop is the runtime's software latch; on the sim backend it is the
isolated simulator host's built-in halt, which refuses to advance the simulation. Neither is an upstream function
(`PandaEnv` has no pause; `close` only disconnects, `panda_env.py:121-122`). After it no step or reset is accepted
until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state stays readable.
The simulator represents a Franka Emika Panda using the supplied URDF (`README.md:8`; `panda_env.py:78`). This
contract has no physical-device validation.

Tags: franka-panda, pybullet, grasping, reinforcement-learning, simulation, gym
