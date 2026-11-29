# Facts and tags for gh.maximecb/gym-miniworld

Every fact cites its source at commit `c660156dd73994e55ad81a4e2925582399446aba`. The same facts are written into
`driver.py` (`facts = [...]`); the reference files are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing miniworld.envs runs gym.register, which registers MiniWorld-Maze-v0 to miniworld.envs.maze:Maze | upstream_code | miniworld/envs/__init__.py:59-62 |
| Maze restricts the action space to Discrete(move_forward + 1), the three movement actions | upstream_code | miniworld/envs/maze.py:70-71 |
| MiniWorldEnv numbers turn_left 0, turn_right 1 and move_forward 2 in its Actions enumeration | upstream_code | miniworld/miniworld.py:452-457 |
| The default observation is a 60 by 80 RGB image with 3 channels | upstream_code | miniworld/miniworld.py:473-491 |
| The observation space is Box(low=0, high=255, shape=(obs_height, obs_width, 3), dtype=uint8) | upstream_code | miniworld/miniworld.py:488-491 |
| Every step renders a fresh observation from the agent camera | upstream_code | miniworld/miniworld.py:716-717 |
| The base step truncates when step_count reaches max_episode_steps and reports reward 0 on that step | upstream_code | miniworld/miniworld.py:719-724 |
| Maze defaults max_episode_steps to num_rows * num_cols * 24 and its default grid is 8 by 8 | upstream_code | miniworld/envs/maze.py:48-58 |
| The sparse reward is 1.0 - 0.2 * (step_count / max_episode_steps) | upstream_code | miniworld/miniworld.py:1012-1017 |
| Maze adds the sparse reward and sets termination when the agent is near the red box | upstream_code | miniworld/envs/maze.py:155-162 |
| The default movement parameters are forward_step 0.15, forward_drift 0 and turn_step 15, with randomization ranges 0.12-0.17, -0.05-0.05 and 10-20 | upstream_code | miniworld/params.py:123-125 |
| Domain randomization is disabled by default (domain_rand=False) | upstream_code | miniworld/miniworld.py:478 |
| reset takes the gymnasium seed parameter and options, seeds the random generator and rebuilds the agent, the entities and the rooms | upstream_code | miniworld/miniworld.py:544-563 |
| Maze places the red Box and then the agent in the generated world | upstream_code | miniworld/envs/maze.py:148-153 |
| Motion is kinematic: move_agent and turn_agent change the agent position and direction directly and a move is rejected when intersect() reports a collision | upstream_code | miniworld/miniworld.py:620-668 |
| The default Box size is 0.8 and its bounding radius is sqrt(sx * sx + sz * sz) / 2 | upstream_code | miniworld/entity.py:391-402 |
| The agent has a bounding radius of 0.4 | upstream_code | miniworld/entity.py:469-470 |
| near() compares the distance with both radii plus 1.1 * max_forward_step | upstream_code | miniworld/miniworld.py:965-975 |
| The constructor opens a 1 by 1 hidden pyglet window and allocates frame buffers, so the real environment needs an OpenGL context | upstream_code | miniworld/miniworld.py:507-518 |
| The README documents PYOPENGL_PLATFORM=egl for offscreen rendering | vendor_doc | README.md:101-108 |
| miniworld.opengl sets pyglet.options['headless'] to True when PYOPENGL_PLATFORM is egl | upstream_code | miniworld/opengl.py:85-86 |
| MiniWorld is a minimalistic 3D interior environment simulator for reinforcement learning and robotics research | vendor_doc | README.md:19-21 |
| The upstream lists its physics as very basic, not sufficient for robot arms or manipulation | vendor_doc | README.md:43-45 |
| The package requirements are Python >=3.8, numpy>=1.22.0, pyglet>=1.5.27,<2.0 and gymnasium>=0.29.1 | upstream_code | setup.py:48-62 |

Limits: the driver declares none. The only bound is the environment's action space, which the Gymnasium bridge derives
from the fake's `Discrete(3)`. The fake copies the upstream space, so `action_space_ref` cites the Maze action-space
table (`action.index` 0 to 2; `miniworld/envs/maze.py:18-24`); the same file restricts the space with
`spaces.Discrete(move_forward + 1)` at `miniworld/envs/maze.py:70-71`, and `MiniWorldEnv.Actions` numbers those
actions at `miniworld/miniworld.py:452-457`, so the derived bound is `upstream_code`. `ticks` is bounded by the catalogue
class (`cap.world.step.v1`: 1 to 10000) and the reset `seed` by its non-negative catalogue constraint; those are class
constraints, not limits of this device. There is no `operator_required` bound because the simulated device has no
writable state and no numeric action input besides the discrete action.

Fidelity contract (`driver.py`): this package serves two different implementations and publishes two contracts.

- `fidelity` (the fake backend, the contract `reference.json` is generated from): engine
  `analytic:FakeMazeEnv (pure Python kinematic stand-in; upstream MiniWorldEnv.step not called)`, level F0. It reseeds
  Python's `random.Random`, returns a 3x4x3 coarse RGB stand-in instead of the real 60x80x3 image
  (`miniworld/miniworld.py:473-474`, `:488-491`), generates no maze or collision geometry and was not compared with the
  upstream simulator; the gaps name all of that.
- `fidelity_by_backend["sim"]` (the real simulator opened by `gymnasium.make("MiniWorld-Maze-v0")`): engine
  `custom:miniworld.MiniWorldEnv` (Python/NumPy kinematic entity updates, pyglet/OpenGL rendering, no physics engine;
  `README.md:22-23`, `setup.py:59-63`, `miniworld/miniworld.py:507-508`, `:620-668`, `:670-730` and `:1177-1221`), level
  F0 (positions and state transitions are set directly at `miniworld/miniworld.py:620-668` and `:670-730`; the upstream
  calls its physics very basic at `README.md:43-45`), determinism `none` with `seed_control` `parameter` (`reset` calls
  `gymnasium.Env.reset(seed=seed)` at `miniworld/miniworld.py:551`, and the maze and placement draw from
  `self.np_random` at `miniworld/envs/maze.py:112-120` and `miniworld/miniworld.py:878-901`; `domain_rand` is False at
  `miniworld/miniworld.py:478`, so `step` has no randomness and the native state repeats for a seed. The Gymnasium
  bridge `state_hash` counts the episode and tick (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397` and `:1862`), so
  successive resets of one endpoint do not produce identical hashes, and no whole-path determinism is claimed;
  `cap.world.seed.v1` stores the seed for the next reset (`MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436` and
  `:1796-1802`), so `seed_control` is `parameter`). `timestep_ms` 0: upstream states no simulated timestep and one step
  is one discrete action (`miniworld/miniworld.py:670-730`); the only timing constant is metadata `render_fps` 30 for
  rendering/video (`miniworld/miniworld.py:443-448`). `realtime_factor` 0 (no wall-clock pacing), clock `lockstep`,
  reset `full` (`miniworld/miniworld.py:551-604`), no snapshot/restore (the Gymnasium bridge serves snapshots only with
  an explicit `json_state_v1` checkpoint profile, `MHS/sdk/src/mhs/bridge/gymnasium.py:991-998` and `:1013-1015`,
  which this driver does not declare; the clone defines `reset`, `step`, `render_obs` and `close` and no
  `get_state`/`set_state`), and gaps stating the missing dynamics, the ideal rendered camera with no noise, lens or
  exposure model, the unestablished whole-path hash equality, and that no physical device was compared.

`timestep_ms` 0 is not a physics timestep: the upstream states none. `realtime_factor` 0 is not a measurement: the
upstream states no wall-clock pacing and `step` never sleeps.

Safety: simulated R0 device. The e-stop is the runtime's software latch (the upstream environment exposes no stop
method); after it no step or reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no
operator for that), and the state stays readable.

Tags: miniworld, maze, navigation, reinforcement-learning, simulation, gymnasium
