# Facts and tags for gh.mattchantk/gym-maze

Every fact cites its source at commit `83176811b49b5538a6213520612f44fb1bc49114`; the same facts are
written into `driver.py` (`facts = [...]`). The reference file is generated from the driver, not from
this page.

| fact | source | ref |
|---|---|---|
| MazeEnvSample5x5 loads the pre-generated maze file maze2d_5x5.npy, a 5x5 world | upstream_code | gym_maze/envs/maze_env.py:111-112 |
| The action space is Discrete(2*len(maze_size)), so the 5x5 sample maze has four integer actions | upstream_code | gym_maze/envs/maze_env.py:44 |
| ACTION lists the four directions N, S, E, W | upstream_code | gym_maze/envs/maze_env.py:14 |
| An integer action is an index into ACTION; step calls move_robot with that direction | upstream_code | gym_maze/envs/maze_env.py:73-77 |
| If the destination is blocked, move_robot does not move the robot | upstream_code | gym_maze/envs/maze_view_2d.py:97-103 |
| is_open requires the destination to be inside the grid and allows the move when either side of the shared wall is open | upstream_code | gym_maze/envs/maze_view_2d.py:442-453 |
| The observation space is a two-element Box of integers from 0 to maze_size-1 | upstream_code | gym_maze/envs/maze_env.py:46-49 |
| The entrance is cell (0, 0) and the goal is the last cell, maze_size - (1, 1) | upstream_code | gym_maze/envs/maze_view_2d.py:39-43 |
| reset puts the robot back at the entrance, sets state to zeros(2), clears steps_beyond_done, sets done False and returns the state | upstream_code | gym_maze/envs/maze_env.py:92-97 |
| A step gives reward 1 and done True at the goal, otherwise reward -0.1/(maze_size[0]*maze_size[1]) and done False | upstream_code | gym_maze/envs/maze_env.py:79-84 |
| step returns the legacy four-tuple (state, reward, done, info) and has no truncated flag | upstream_code | gym_maze/envs/maze_env.py:88-90 |
| MazeEnv.seed seeds a numpy random generator and returns [seed] | upstream_code | gym_maze/envs/maze_env.py:69-71 |
| reset takes no arguments and returns the fixed zero state; it does not draw from the generator set by seed | upstream_code | gym_maze/envs/maze_env.py:92-97 |
| step moves the robot on the fixed maze data and does not draw from a random generator | upstream_code | gym_maze/envs/maze_env.py:73-90 |
| maze-v0 is registered to MazeEnvSample5x5 with max_episode_steps=2000 | upstream_code | gym_maze/__init__.py:4-8 |
| Importing gym_maze runs that registration: line 1 imports register from gym.envs.registration and lines 4-8 register maze-v0 in the legacy gym registry | upstream_code | gym_maze/__init__.py:1-8 |
| MazeEnvSample5x5 defaults enable_render to True and passes it through to MazeEnv | upstream_code | gym_maze/envs/maze_env.py:111-112 |
| MazeView2D always calls pygame.init and pygame.display.set_caption, and calls pygame.display.set_mode only when enable_render is true | upstream_code | gym_maze/envs/maze_view_2d.py:14-36 |
| The upstream package declares gym, pygame and numpy as install requirements | upstream_code | setup.py:12 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the
environment (`Discrete(4)`: `action.index` from 0 to 3, with no source and the reference
`action_space of the fake backend .fake:FakeMazeEnvSample5x5`). The device is simulated (R0), so no
limit is `operator_required`.

Fidelity contract: `driver.py` `fidelity` is the FAKE backend's contract. The fake is a pure-Python
grid stand-in with no gym, pygame or numpy, so it is F0; engine
`analytic:FakeMazeEnvSample5x5`, determinism `exact` with `seed_control` `none` (its `seed()` stores a
Python generator that reset and step never draw from), `timestep_ms` 0 (event driven),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot/restore. Its gaps name the missing
dynamics, wall-clock pacing and rendering, the fact that it was never compared with the upstream
environment, its emulation of the registered 2000-step TimeLimit, the fixed 5x5 sample only, and that
no physical device is modelled.

`fidelity_by_backend["sim"]` is the REAL simulator's own contract: `maze-v0` builds
`MazeEnvSample5x5` on the fixed `maze2d_5x5.npy` maze, and `MazeEnv.step` calls
`MazeView2D.move_robot` (numpy grid transitions, no physics engine), so it is also F0. It is
deterministic (`exact`, `seed_control` `none`): the maze is fixed, `MazeEnv.seed` installs an
`np_random` generator (the constructor also calls it with no seed), and reset and step never draw from
it. `timestep_ms` 0 is the event-driven value: the pinned source states no timestep or frame-skip
constant and the pygame clock is never ticked, so one step has no simulated duration. `realtime_factor`
0 and clock `lockstep`; reset `full`; snapshot/restore false (no get_state/set_state and no checkpoint
profile). The gaps say what the real simulator does not model (dynamics, contacts, actuators, sensors,
wall-clock pacing, rendering through the served contract, the random/portal/loop variants) and record
that the 2000-step TimeLimit cap is surfaced as `terminated` plus `info["TimeLimit.truncated"]`, not as
the MHS `truncated` flag, because the legacy gym wrapper folds it into `done` and the bridge's
four-tuple path maps `done` to `terminated`. No physical device was compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (there is no native stop); after
it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays
readable.

Tags: maze, grid-world, reinforcement-learning, simulation, gym
