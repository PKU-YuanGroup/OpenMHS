# Facts and tags for gh.semitable/robotic-warehouse

Every fact cites its source at commit `96fbc64e3eae5fee915e0d390f864fa06ddccd47`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The normal registration loop registers rware-{size}-{agents}ag{diff}-v2 with entry_point rware.warehouse:Warehouse for the tiny, small, medium and large layouts, the default, easy and hard difficulties and 1 to 19 agents; for tiny, 1 agent and the default difficulty the id is rware-tiny-1ag-v2 | upstream_code | rware/__init__.py:7-39 |
| Importing rware runs the module-level registration: rware/__init__.py imports register from gymnasium (line 3) and its top-level loop calls register(id=f"rware-{size}-{agents}ag{diff}-v2", entry_point="rware.warehouse:Warehouse", ...) at line 24, so importing rware makes rware-tiny-1ag-v2 available to gymnasium.make | upstream_code | rware/__init__.py:3-24 |
| The registered tiny layout uses column_height 8, shelf_rows 1, shelf_columns 3, n_agents 1, msg_bits 0, sensor_range 1, request_queue_size 1, max_inactivity_steps None, max_steps 500 and individual rewards | upstream_code | rware/__init__.py:27-38 |
| The Action enum has five actions: NOOP=0, FORWARD=1, LEFT=2, RIGHT=3 and TOGGLE_LOAD=4 | upstream_code | rware/warehouse.py:31-36 |
| The action space is a Tuple with one Discrete(len(Action)) per agent, which is a Tuple of one Discrete(5) for the registered one-agent layout | upstream_code | rware/warehouse.py:255-260 |
| The Direction enum has four values: UP=0, DOWN=1, LEFT=2 and RIGHT=3 | upstream_code | rware/warehouse.py:39-44 |
| The default observation space is built by _use_fast_obs: it flattens each per-agent sub-space of the slow observation space into a Box and returns a Tuple with one Box per agent | upstream_code | rware/warehouse.py:505-522 |
| The sensor window of an agent has (1 + 2 * sensor_range) ** 2 cells, which is a 3x3 window at the registered sensor_range 1 | upstream_code | rware/warehouse.py:432-437 |
| The grid height is (column_height + 1) * shelf_rows + 2 and its width is (2 + 1) * shelf_columns + 1; the goals are the two cells in the middle of the last row | upstream_code | rware/warehouse.py:294-306 |
| A reset recreates the shelves, spawns the agents at random grid locations with random directions and samples the request queue from the shelves using np_random | upstream_code | rware/warehouse.py:757-799 |
| step maps each tuple element to an Action and a forward move of an agent carrying a shelf into a standing shelf is cancelled to NOOP | upstream_code | rware/warehouse.py:804-844 |
| The registration names entry_point rware.warehouse:Warehouse (line 26) and gives the constructor arguments it uses (lines 27-38); the sim backend builds that class with those arguments | upstream_code | rware/__init__.py:24-38 |
| Warehouse.__init__ takes shelf_columns, column_height, shelf_rows, n_agents, msg_bits, sensor_range, request_queue_size, max_inactivity_steps, max_steps and reward_type as required arguments | upstream_code | rware/warehouse.py:146-157 |
| Warehouse.step returns a five-tuple whose reward element is list(rewards), one reward per agent; the registered layout has one agent, so the sim backend returns element 0 as the bridge's scalar reward | upstream_code | rware/warehouse.py:944-946 |
| A requested shelf delivered to a goal is replaced in the request queue by a uniformly sampled shelf that is not currently requested | upstream_code | rware/warehouse.py:905-918 |
| With RewardType.INDIVIDUAL the agent that delivers a requested shelf to a goal receives +1 | upstream_code | rware/warehouse.py:919-924 |
| The episode reports done when max_inactivity_steps or max_steps is reached; truncated is always False | upstream_code | rware/warehouse.py:936-942 |
| The environment metadata declares the render modes human and rgb_array at 10 frames per second | upstream_code | rware/warehouse.py:141-143 |

Configuration: `env_id = "rware-tiny-1ag-v2"`, `env_module = "rware"` (importing the module registers the id,
`rware/__init__.py:3-24`), and no `env_kwargs` (the registration itself supplies the tiny layout's constructor
arguments, `rware/__init__.py:27-38`). The `fake` backend is the package's own `.fake:FakeWarehouse`; the `sim`
backend is the callable factory `_build_sim_warehouse`, which imports `rware.warehouse:Warehouse` (the registration
entry point, `rware/__init__.py:24-26`), builds it with those registration arguments, and returns
`_SingleAgentReward`, which converts the per-agent `list(rewards)` returned by `Warehouse.step`
(`rware/warehouse.py:946`) to the one scalar the Gymnasium bridge carries. The served tiny layout is built with
`n_agents=1` (`driver.py:77`, matching `rware/__init__.py:19,25,31`), so element 0 is the whole reward.

Limits: the driver declares none. This is a simulated R0 device. The action space is a Tuple of one
`Discrete(5)` per agent; the Gymnasium bridge publishes a Tuple's structure but no per-element bounds (the bridge
docstring calls this a simulation-only residual), so the fake validates the action itself and an action outside
0..4 fails instead of being refused with `MHS.SAFETY.ENVELOPE_VIOLATION`. The `ticks` input keeps the bridge's
schema bound 1..10000. No bound is `operator_required`.

Fidelity contract (`driver.py`): the class-level `fidelity` is the **fake** backend's own contract. Engine
`analytic:FakeWarehouse` is a pure Python stand-in that never calls `Warehouse.step` (`rware/warehouse.py:804-946`);
the level is F0 (no continuous dynamics), determinism is `seeded` with `seed_control` `parameter` (the fake reseeds
Python's `random.Random`, `fake.py:148-174`, while upstream reset seeds numpy's `np_random`,
`rware/warehouse.py:758-760`, and samples at `:781-800`), timestep 0 (upstream states no simulated timestep; one tick
is one discrete transition, `rware/warehouse.py:933-946`), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. Its gaps say what the stand-in leaves out. `fidelity_by_backend["sim"]` is the **real
simulator's** complete contract: engine `custom:rware.warehouse:Warehouse` (pure Python/NumPy discrete grid world, no
physics engine; class at `rware/warehouse.py:140`, imports at `:5-8`, step at `:804-946`), level F0, determinism `none`
with `seed_control` `parameter` (reset seeds `np_random`, `rware/warehouse.py:758-760`, `:781-800`, `:916`, and
`cap.world.seed.v1` stores the seed for the next reset, `MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436`,
`:1796-1797`; the bridge's state hash counts an incrementing episode and tick,
`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`, `:1862`, so two seeded resets of one endpoint do not produce
identical state hashes), timestep 0
(`:933-946`; `render_fps` 10 at `:141-143` is the render rate only), `realtime_factor` 0 (no sleep or pacing,
`:804-946`; the only `time.sleep` is commented out at `:1051`), clock `lockstep`, reset `full` (`:757-802`), no
snapshot and restore (the Gymnasium bridge serves protocol snapshots only with an explicit `json_state_v1` checkpoint
profile and this driver declares no `checkpoint_by_backend`, `MHS/sdk/src/mhs/bridge/gymnasium.py:991-1015`; the
Warehouse lifecycle is reset, step, render, close and seed at `:757`, `:804`, `:948`, `:958` and `:962` and has no
`get_state`/`set_state`). The environment fills an abstract sensor window (`rware/warehouse.py:691-719`) and models
no physical sensor or sensor noise. Both gap lists state that no physical device was compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (the environment has no native stop); after
it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: rware, warehouse, multi-robot, reinforcement-learning, simulation, gymnasium
