# Facts and tags for gh.confeitohs/arcle

Every fact cites its source at commit `311be9db018ed5f17fff2f7891251f965ea7aa2e`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| RawARCEnv's constructor defaults are data_loader ARCLoader(), max_grid_size (30, 30), colors 10 and max_trial -1 | upstream_code | arcle/envs/arcenv.py:17 |
| The observation space is a Dict of trials_remain, terminated, input, input_dim, grid and grid_dim | upstream_code | arcle/envs/base.py:121-131 |
| The state document carries trials_remain (max_trial), terminated 0, the zero-padded input and grid, input_dim and grid_dim | upstream_code | arcle/envs/base.py:155-166 |
| The action space is a Dict of a selection Box constructed from scalar bounds 0 and 1 over the (H, W) grid and an operation Discrete over the operation count | upstream_code | arcle/envs/base.py:134-138 |
| The color operation uses action['selection'] as the (H, W) mask of the grid, so the selection must be a two-dimensional ndarray | upstream_code | arcle/actions/color.py:71-77 |
| RawARCEnv's operations are ten color operations (0-9), resize_to_answer (10) and submit (11) | upstream_code | arcle/envs/arcenv.py:26-41 |
| The reward is 1 only when the last operation is submit and the visible grid equals the answer; otherwise it is 0 | upstream_code | arcle/envs/arcenv.py:51-58 |
| step applies the operation, increments action_steps, updates info steps and returns the state, reward, terminated, truncated and info | upstream_code | arcle/envs/arcenv.py:60-76 |
| A submit decrements trials_remain, terminates when the grid equals the answer, and terminates when trials_remain reaches 0 | upstream_code | arcle/envs/base.py:172-183 |
| reset passes seed and options to gym.Env.reset, accepts prob_index, subprob_index, adaptation and reset_on_submit, and draws the problem from the data loader | upstream_code | arcle/envs/base.py:69-108 |
| The reset info carries the zero-padded input and answer with their dimensions | upstream_code | arcle/envs/base.py:145-153 |
| Importing arcle.envs registers ARCLE/RawARCEnv-v0 with entry point arcle.envs.arcenv:RawARCEnv and without max_episode_steps | upstream_code | arcle/envs/__init__.py:5-10 |
| reset calls gym.Env.reset(seed=...) but then draws the sub-problem with the global numpy random generator | upstream_code | arcle/envs/base.py:98-104 |
| Loader.pick uses the global numpy random generator when its rng is None, so reset(seed) does not select the problem index | upstream_code | arcle/loaders/loader.py:45-51 |
| RawARCEnv.step returns self.truncated | upstream_code | arcle/envs/arcenv.py:76 |
| reset sets self.truncated to False | upstream_code | arcle/envs/base.py:73 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`action.selection` 0 to 1 per cell and `action.operation` 0 to 11, with no source and the ref
`action_space of the fake backend .fake:FakeRawARCEnv` on the fake; on the sim backend the wrapper described below
gives the same scalar 0..1 selection bound), and `ticks` (1 to `max_ticks`, 10000 by default). The device
is simulated (R0), so no limit is `operator_required`.

Sim backend: `_build_sim_env` imports `arcle.envs` (whose `register(...)` calls create the id at
`arcle/envs/__init__.py:5-10`) and builds `ARCLE/RawARCEnv-v0` with `gymnasium.make` and the constructor defaults
(`arcle/envs/arcenv.py:17`). The returned environment is wrapped only at the action-space view: the upstream builds
`spaces.Box(0, 1, (self.H, self.W), dtype=np.int8)` from one scalar 0/1 pair (`arcle/envs/base.py:134-138`), but
gymnasium broadcasts that pair to one stored entry per cell, so the bridge would publish 900 per-cell limits and the
conformance suite's 256-element SAFE-014 probe budget would skip the required test. The wrapper publishes the same
single 0..1 bound (the runtime applies a scalar limit to every cell, exactly as the package fake's Box already does)
and reshapes the bridge's flat 900-value selection list to the (30, 30) `int8` ndarray the color operation uses as a
mask (`arcle/actions/color.py:71-77`); no bound, action value or environment behaviour changes.

Fidelity contract: the class-level `fidelity = {...}` describes the fake (engine `custom:RawARCEnv pure-Python fake
(no physics)`, level F0, determinism `seeded` with `seed_control` `parameter`, timestep 0 ms, `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot and restore). `fidelity_by_backend["sim"]` describes the real environment:
engine `gymnasium:ARCLE/RawARCEnv-v0`, level F0 (discrete ARC grid transitions, no physics or dynamics), determinism
`none` with `seed_control` `none` because reset(seed) does not control the global NumPy problem and
sub-problem draws (`arcle/loaders/loader.py:47-53`, `arcle/envs/base.py:87-106`) and two seeded sim runs on fresh
endpoints differed (measured 2026-11-29), timestep 0 ms (event-driven
analytic model; one tick is one operation), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and
restore. The gaps say what is not modelled, that the reset seed does not control default problem or sub-problem
selection when both indices are unspecified (`arcle/loaders/loader.py:47-53`, `arcle/envs/base.py:87-106`), and
that no physical device is modelled and the model was never validated against one.

Sim install: the card's `pip install .` builds a Poetry wheel that walks the whole `arcle` tree (`pyproject.toml:9`)
and resolves the Mini-ARC submodule's absolute `flask/bin/python3` symlink (`arcle/arcs/Mini-ARC/flask/pyvenv.cfg:1`,
`home = /Library/Frameworks/Python.framework/Versions/3.10/bin`), which poetry-core rejects as outside the project;
`work/sim-fix/robots__confeitohs__arcle/editable.txt` installs the pinned tree editable instead, so the gate imports
the real `arcle` package and its submodule data from `/src`. The id is registered by `arcle/envs/__init__.py:5-10`;
the sim factory imports that module (the class still names it in `env_module` for the registered id).

Safety: simulated R0 device. The e-stop is the runtime's software latch (the upstream class has no native stop);
after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: arc, arc-agi, reinforcement-learning, simulation, gymnasium
