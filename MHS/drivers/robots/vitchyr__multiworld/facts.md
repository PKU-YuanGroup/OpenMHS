# Facts and tags for gh.vitchyr/multiworld

Every fact cites its source at commit `12a05bfa4139f90741608ba409edebb95d7ef9ab`. The same facts are written into
`driver.py` (`facts = [...]`); the reference files are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The ACTIONS list defines five actions, in order (-1, 0), (0, 1), (1, 0), (0, -1) and (0, 0) | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:13 |
| The action space is Discrete(nA), where nA is the length of the ACTIONS list | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:39-45 |
| Importing multiworld.envs.gridworlds runs register from gym.envs.registration and registers GoalGridworld-v0 with entry point multiworld.envs.gridworlds.goal_gridworld:GoalGridworld and no keyword arguments | upstream_code | multiworld/envs/gridworlds/__init__.py:1-5 |
| The constructor's default grid is 10 rows by 10 columns | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:35-36 |
| The observation space is a Dict with the members observation, achieved_goal and desired_goal; each member is a Box of shape (rows, columns, 1) with low 0 and high 1 | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:46-49 |
| A reset draws the agent cell and the goal cell from one random permutation of all grid cells, so the two cells are distinct, and starts the step count at 0 | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:69-76 |
| move_agent adds the action's offset to the agent row and column and keeps the old cell when the move would leave the grid | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:88-102 |
| An episode ends after 41 steps: the step count is incremented and done becomes true when the count is greater than 40 | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:104-115 |
| The reward is the negative sum of squared differences between the achieved and desired flattened observations | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:176-177 |
| The achieved observation image is 1 at the agent cell and 0.2 at each in-bounds diagonal neighbour | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:128-138 |
| The desired observation image is 0.2 at every in-bounds cell of the goal's 3 x 3 neighbourhood and 1 at the goal cell itself | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:140-151 |
| The step info carries success 0, the step count and the done flag | upstream_code | multiworld/envs/gridworlds/goal_gridworld.py:113-125 |

## Limits

The driver declares no limit of its own. The only device bounds are derived by the Gymnasium bridge from the
environment itself: `action.index` is bounded from 0 to 4 by `spaces.Discrete(5)` (`goal_gridworld.py:45`), and
`ticks` is bounded by the family's `max_ticks` setting, which is a runtime configuration rather than a property of
this environment. The device is simulated at R0, so no limit is `operator_required`.

## Fidelity contract

Two backends are served and they are different implementations, so `driver.py` publishes two contracts.

The class-level `fidelity` is the **fake** backend's contract (the gate and `reference.json` are generated on that
backend). It is F0: the pure-Python stand-in is an event-driven analytic grid, `timestep_ms` 0, `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot/restore. Its engine names the stand-in, not the upstream environment. Its
determinism is `seeded` with `seed_control` `parameter` because the fake seeds Python's `random.Random` from
`reset(seed)`. Its `gaps` say that the fake re-implements the upstream class and was not compared with it, that it
uses `random.Random` while upstream uses numpy's global generator, and that it offers no rendering.

`fidelity_by_backend["sim"]` is the **real upstream simulator's** contract (the family's default `gym.make` after
`env_module` is imported). It is F0: `GoalGridworld` is a pure-Python analytic grid over numpy arrays
(`goal_gridworld.py:22`, `:128-151`) whose step is its own code (`:104-125`), with cell transitions and no forces or
contacts (`:88-102`). Determinism is `none` with `seed_control` `none`: `reset()` takes no seed argument
(`goal_gridworld.py:66`) and draws from numpy's global generator (`:71` and `:83`); the bridge's legacy-gym reset
path may call gym's per-environment `seed()`, but `reset()` and `step()` never read the `self.np_random` it stores,
and the Gymnasium bridge's state hash also counts an incrementing episode
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1394` and `:1862`). `timestep_ms` is 0.0 as MHS-005's event-driven analytic
value: one step applies one action offset and increments the count (`:88-102`, `:104-115`), the class has no time
variable, and the pinned source states no physics timestep or frame-skip constant (searched `goal_gridworld.py:1-200`
for a time, dt or frame-skip name; there is none). `realtime_factor` is 0 because `step` returns immediately and the
class has no wall clock (`:104-125`), and the Gymnasium bridge's step path adds no pacing
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1453-1510`); clock is `lockstep`; reset is `full` (`:69-86`); and
`snapshot_restore` is false because this package configures no `checkpoint_by_backend` profile, so the Gymnasium
bridge's snapshot route is not configured (`MHS/sdk/src/mhs/bridge/gymnasium.py:992-998` and `:1013-1015`), and the
class has reset and step and no `get_state`/`set_state`. The `gaps` state the unstated timing values (the search
above), the absence of dynamics, the reset seed that does not control the draws, the observation-space shape versus
the flattened 100-float arrays returned by reset and step (`:46-50`, `:79-80`, `:118-119`, `:124-125`), the unserved
OpenCV renderer (`:19`, `:180-200`), the absence of snapshot/restore, and that no physical device was compared.

## Entry symbols

This package implements one device class, the card's first confirmed entry symbol,
`multiworld.envs.gridworlds.goal_gridworld:GoalGridworld` (the `GoalGridworld-v0` registration). The card's other
entry symbols are MuJoCo Sawyer environments and are not covered here:

- `multiworld.envs.mujoco.sawyer_xyz.sawyer_push_nips:SawyerPushAndReachXYEasyEnv`
  (`multiworld/envs/mujoco/sawyer_xyz/sawyer_push_nips.py:511`)
- `multiworld.envs.mujoco.sawyer_xyz.sawyer_door_hook:SawyerDoorHookEnv`
  (`multiworld/envs/mujoco/sawyer_xyz/sawyer_door_hook.py:19`)
- `multiworld.envs.mujoco.sawyer_xyz.sawyer_pick_and_place:SawyerPickAndPlaceEnvYZ`
  (`multiworld/envs/mujoco/sawyer_xyz/sawyer_pick_and_place.py:434`)
- `multiworld.envs.mujoco.sawyer_xyz.sawyer_reach:SawyerReachXYEnv`
  (`multiworld/envs/mujoco/sawyer_xyz/sawyer_reach.py:222`)

They need `mujoco-py` and the MuJoCo 2.1 binaries (the card's `install.system_deps`) and are actuated robot arms,
not the selected grid world. The card's `models` list is the MuJoCo XML scene set for those environments and is not
used by this package.

## Safety

Simulated R0 device. There is no hardware backend, no actuator and no physical stop path. An e-stop is the
runtime's software latch: after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the
grid state stays readable.

## Tags

multiworld, goal-gridworld, gridworld, goal-conditioned, reinforcement-learning, simulation, gym
