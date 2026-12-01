# Facts and tags for gh.leesweqq/drl_peg-in-hole_ur5

Every fact cites its source at commit `36f75b016315375918336db141ccd983a95acdef`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The environment is PegInHoleGymEnv(gym.Env) and its constructor connects a PyBullet GUI client | upstream_code | rlenv.py:13-16 |
| The observation space is a Dict with one Box field cam_image of shape (100, 100, 1), values 0 to 255, dtype uint8 | upstream_code | rlenv.py:32-40 |
| The camera image is 100 by 100 pixels | upstream_code | rlenv.py:22-23 |
| The action space is a Box of three elements, each from -0.005 to 0.005 | upstream_code | rlenv.py:42-43 |
| reset has the signature reset(self, seed=None, options=None) and draws the hole position with random.uniform from the module-level random generator | upstream_code | rlenv.py:97-113 |
| reset draws the hole position x from uniform(0.5, 0.6), y from uniform(0, 0.1) at z = 0.65 | upstream_code | rlenv.py:110-114 |
| The rest poses are [0, -1.57, 1.57, -1.5, -1.57, 0.0] and reset applies them, then steps the simulation 100 times | upstream_code | rlenv.py:90-104 |
| step increments the step counter, clips the action to the action-space bounds and moves the end effector by the action offset | upstream_code | rlenv.py:142-153 |
| step advances the PyBullet simulation 10 times after the motion command | upstream_code | rlenv.py:154 |
| The maximum episode length is max_steps = 500 | upstream_code | rlenv.py:25 |
| An episode is truncated when the step counter reaches max_steps | upstream_code | rlenv.py:175 |
| The reward is 10 * (-dist_xy - 0.5 * dist_z) plus 100 on insertion | upstream_code | rlenv.py:240-249 |
| Insertion succeeds when the end effector is within 0.01 of the hole in the XY plane and within 0.1 in Z | upstream_code | rlenv.py:257-262 |
| Collision is suppressed when the end effector is within 0.02 in XY and 0.15 in Z of the hole; otherwise contact with the table or the hole ends the episode | upstream_code | rlenv.py:179-191 |
| step returns the five-tuple (observation, reward, done, truncated, info) and info reports insertion_success | upstream_code | rlenv.py:142-177 |
| The camera projection uses a 60 degree field of view, near 0.01 and far 3.0 | upstream_code | rlenv.py:222-227 |
| close disconnects the PyBullet client | upstream_code | rlenv.py:267-268 |
| The upstream training and test entry points construct PegInHoleGymEnv() directly | upstream_code | main_rl.py:6-55 |
| The constructor loads the robot URDF from ./urdf/ur5_robotiq_85.urdf, relative to the process working directory | upstream_code | rlenv.py:61 |
| reset loads the hole URDF from ./urdf/box.urdf, relative to the process working directory | upstream_code | rlenv.py:115 |
| The usage section runs python main_rl.py | vendor_doc | README.md:109 |
| The project is a DRL environment built with PyBullet and Gymnasium that simulates a UR5 peg-in-hole insertion task | vendor_doc | README.md:5 |
| The camera captures 100x100 grayscale images as the visual observation | vendor_doc | README.md:7 |
| The README's main installation line installs pybullet, gymnasium, stable-baselines3, matplotlib and pandas | vendor_doc | README.md:81 |

Limits: the driver declares no `Limit` of its own. The only bound is the action space, which the Gymnasium bridge
derives from the environment: `action.values` has three elements with `-0.005 <= value <= 0.005` (rlenv.py:43), with
the source `upstream_code` and the environment's own space as ref. `ticks` is bounded by the bridge to 1..10000
(`GymnasiumDriver.max_ticks`). The device is simulated (R0), so no bound is `operator_required`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `analytic:rlenv.PegInHoleGymEnv (package fake backend)`,
level F0 because the fake backend is a kinematic stand-in with no forces or contacts; determinism `seeded` with
`seed_control` `parameter` (a property of the fake; upstream ignores the reset seed, rlenv.py:97-113); timestep 0 ms
because the fake models no simulated time; `realtime_factor` 0; clock `lockstep`; reset `full`; no snapshot and
restore. The class-level object describes the fake backend, which is the default reference view. The gaps state what
the fake does not model: rigid-body dynamics, inverse kinematics, contacts, the real OpenGL camera, upstream
determinism, wall-clock time, actuator/sensor/noise models, snapshots, and that the fake was never compared with a
real upstream run.

Sim backend: `backends["sim"]` is `.host:make_env` and `process_by_backend["sim"]` declares `isolated_process_v1`,
so the SDK simulator host builds and drives the environment in a child process the endpoint owns
(`MHS/sdk/docs/sim-host.md:1-42`) instead of opening a second in-process PyBullet GUI client. The factory imports
`rlenv` and constructs `PegInHoleGymEnv()` the way `main_rl.py:6,20` does; the upstream training and test entry
points construct `PegInHoleGymEnv()` directly (`main_rl.py:6,20,55`; `rlenv.py:13-14`). The constructor opens a
process-global PyBullet GUI client (`rlenv.py:14-16`); PyBullet refuses a second local GUI client in one process
(`examples/pybullet/pybullet.c:486-495` in the bullet3 clone of the corpus at `d3afe76132fc`), and the isolated
simulator host gives the environment its own child process (`MHS/sdk/docs/sim-host.md:45-52`). The sim stop
is the host's built-in halt: the host refuses to advance the simulation, and that refusal is not an upstream function
(`rlenv.py:264-268` has no stop, and close only disconnects). The factory changes the host child's working directory
to the directory containing the imported `rlenv` module (`host.py`) because the constructor loads
`./urdf/ur5_robotiq_85.urdf` and each reset loads `./urdf/box.urdf`, relative to the process working directory
(`rlenv.py:28-29,45,61,115`); the README's example command is `python main_rl.py` (`README.md:109`), and
the child is the driver's own process. The pinned tree has no packaging files, and `main_rl.py:6` imports the
top-level `rlenv` module (`rlenv.py:13`), so the recorded run has the tree on `PYTHONPATH` (`sim.lock.json`: `source_on_path`).
The recorded run uses Xvfb for the upstream PyBullet GUI (`sim.lock.json`: `display`). The camera requests
`ER_BULLET_HARDWARE_OPENGL` (`rlenv.py:229-235`).

Fidelity contract on the sim backend (`driver.py`, `fidelity_by_backend["sim"]`): engine
`pybullet 3.2.7:PegInHoleGymEnv`, the engine and class shown by `rlenv.py:1,13-16`; the recorded run uses
PyBullet 3.2.7 (`sim.lock.json`). Level F1: PyBullet integrates rigid-body dynamics with
the scene loads and physics loop (`rlenv.py:54-62,92-95,153-160`) and the environment queries table and hole contacts
(`rlenv.py:179-191`); hole contact is qualified below. Determinism `none` (the reset seed does not control the hole
draw; replay from the same seed and action sequence is unverified, `rlenv.py:97-117`). `timestep_ms` is 41.6667 ms
per control call, an estimate: the pinned task leaves the physics interval at the engine default and runs ten
physics steps per control call (`rlenv.py:92-95,154`). In the bullet3 clone of the OpenMHS corpus
(`robots/bulletphysics/bullet3`, master at `d3afe76132fc`), `examples/SharedMemory/PhysicsServerCommandProcessor.cpp:1749`
initializes the interval to 1/240 s, which gives 4.1667 ms per physics step and 41.6667 ms per control call. The
interval in the pinned PyBullet 3.2.7 wheel remains unverified. `realtime_factor` 0 with no
wall-clock pacing in the reset or step loop (`rlenv.py:92-104,153-156`). Clock `lockstep` because only reset and
step advance the world (`rlenv.py:92-104,142-156`). Reset `partial`: the episode counter is cleared, the existing arm
is driven toward rest, and the hole is replaced in the existing physics world (`rlenv.py:97-117`); the plane, table
and robot loaded by the constructor stay in place (`rlenv.py:28-30,54-62`). No snapshot/restore: the class at
`rlenv.py:13-268` defines no state save or restore method, and the isolated simulator host profile does not combine
with JSON checkpoints (`MHS/sdk/docs/sim-host.md:93-98`). The gaps disclose the hole URDF mesh path
(`urdf/box.urdf:9,19`, `urdf/hole.STL` present), the Xvfb GUI/OpenGL deployment, the relative URDF paths, and that
the sim stop is the host's built-in halt.

Recorded run: emulated `linux/amd64`, Python 3.10, with `pybullet==3.2.7`, `gymnasium==1.0.0`, `numpy<2` and
`matplotlib==3.9.4` (`sim.lock.json`: `platform`, `python`, `constraints`). The clone imports Gymnasium and its spaces
(`rlenv.py:6-8`), subclasses `gym.Env` (`rlenv.py:13`) and returns the two- and five-tuples (`rlenv.py:117,177`);
`rlenv.py:3,237` imports NumPy and reshapes the camera image; `rlenv.py:10` imports `matplotlib.pyplot` at module
load. Line numbers under `MHS/` are those of OpenMHS main at 2b057e79.

Safety: simulated R0 device. The `fake` backend's e-stop is the runtime's software latch (no native stop exists);
the `sim` backend's e-stop is the SDK isolated simulator host's built-in halt, which refuses to advance the
simulation (`MHS/sdk/docs/sim-host.md:100-106`) because the upstream has no stop (`rlenv.py:264-268`). In both cases
no step or reset is accepted after an e-stop until `mhs.safety.reset` clears the latch (a simulator needs no operator
for that), and the state stays readable.

Tags: peg-in-hole, ur5, pybullet, reinforcement-learning, simulation, gymnasium
