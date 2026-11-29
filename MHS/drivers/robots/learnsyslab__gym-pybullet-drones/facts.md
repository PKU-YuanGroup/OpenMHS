# Facts and tags for gh.learnsyslab/gym-pybullet-drones

Every fact cites its source at commit `7ebad1ecabd28a7000add2d05f888aa2e837c2cc`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing gym_pybullet_drones runs the module-level register call: line 1 imports register from gymnasium.envs.registration and lines 3-6 call register(id='ctrl-aviary-v0', entry_point='gym_pybullet_drones.envs:CtrlAviary'), so the id exists only after that import | upstream_code | gym_pybullet_drones/__init__.py:1-6 |
| ctrl-aviary-v0 is registered with entry point gym_pybullet_drones.envs:CtrlAviary and no keyword arguments | upstream_code | gym_pybullet_drones/__init__.py:3-6 |
| CtrlAviary defaults to drone model CF2X, one drone, physics PYB (PyBullet), pyb_freq 240 Hz, ctrl_freq 240 Hz, no GUI and no recording | upstream_code | gym_pybullet_drones/envs/CtrlAviary.py:12-26 |
| The gravity constant is 9.8 m/s^2 | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:74 |
| The CF2X drone's parameters come from its URDF: arm 0.0397 m, kf 3.16e-10, km 7.94e-12, thrust2weight 2.25, maximum speed 30 km/h, motor mass 0.027 kg | upstream_code | gym_pybullet_drones/assets/cf2x.urdf:5-11 |
| The thrust-to-weight constants give hover RPM sqrt(G*M/(4*KF)) and maximum RPM sqrt(thrust2weight*G*M/(4*KF)) | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:116-119 |
| The action space is a Box of shape (NUM_DRONES, 4): the commanded propeller speeds of each drone, bounded by 0 and MAX_RPM | upstream_code | gym_pybullet_drones/envs/CtrlAviary.py:74-86 |
| The action is clipped to [0, MAX_RPM] before it is applied, so an out-of-range command is clamped by the environment itself | upstream_code | gym_pybullet_drones/envs/CtrlAviary.py:121-140 |
| The observation space is a Box of shape (NUM_DRONES, 20): position, quaternion, roll-pitch-yaw, linear velocity, angular velocity and the clipped motor commands; z has a lower bound of 0, the quaternion components are bounded by +-1, the angles by +-pi and the motor commands by 0 and MAX_RPM | upstream_code | gym_pybullet_drones/envs/CtrlAviary.py:90-102 |
| The observation of a drone is the horizontal stack of its position, quaternion, rpy, velocity, angular velocity and last clipped action | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:541-561 |
| CtrlAviary's reward is the dummy value -1, its terminated flag is False, its truncated flag is False and its info is {'answer': 42} | upstream_code | gym_pybullet_drones/envs/CtrlAviary.py:142-200 |
| ctrl-aviary-v0 is registered without max_episode_steps, so make() adds no TimeLimit and the environment never truncates | upstream_code | gym_pybullet_drones/__init__.py:3-6 |
| A reset re-creates the PyBullet simulation and zeroes the kinematic state: the drones start at their initial XYZ positions with identity attitude and no velocity | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:220-258 |
| Without initial_xyzs every drone starts on the x axis at multiples of 4*arm at the default initial height z = COLLISION_H/2 - COLLISION_Z_OFFSET + 0.1, so the single drone of ctrl-aviary-v0 starts at x=0, y=0, not at the 3-D origin | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:194-205 |
| The simulation timestep is 1/pyb_freq = 1/240 s and pyb_freq must be a multiple of ctrl_freq | upstream_code | gym_pybullet_drones/envs/BaseAviary.py:77-83 |
| The drone models are the enumerations CF2X, CF2P and RACE and the physics backends are PYB, DYN, PYB_GND, PYB_DRAG, PYB_DW and PYB_GND_DRAG_DW | upstream_code | gym_pybullet_drones/utils/enums.py:3-21 |

Limits: none are declared. The action space of the environment is the whole envelope of the device, and the bridge
derives the step action's per-element bounds from it (Box low 0, high MAX_RPM, CtrlAviary.py:74-86); the device is
simulated at R0, so the driver declares no safety limit and no operator-required bound.

Safety: a simulator has no hardware stop; the family serves an e-stop as a latch that refuses further steps and
resets until `mhs.safety.reset`, and `safe_state` says that. The package declares no `estop_physical_ref` (it is an
R2+ hardware requirement).

Fidelity: `driver.py` publishes two contracts. The class-level `fidelity` is the fake backend's F0 contract (a pure
Python vertical force-balance stand-in that never calls PyBullet; `fake.py:86-100`). `fidelity_by_backend["sim"]` is
the real simulator's F1 contract: PyBullet (imported at `gym_pybullet_drones/envs/BaseAviary.py:12`, stepped at
`:368-370`, default `Physics.PYB` at `gym_pybullet_drones/envs/CtrlAviary.py:18`) integrates the ground plane and the
CF2X URDF under gravity (`BaseAviary.py:478-491`) at the 1/240 s physics timestep (`BaseAviary.py:77-83`, `:481`).
The simulator is not wall-clock paced: `p.setRealTimeSimulation(0)` (`BaseAviary.py:480`), `gui=False` connects with
`p.DIRECT` (`CtrlAviary.py:21`; `BaseAviary.py:168-170`), and only a step calls `p.stepSimulation`
(`BaseAviary.py:368-370`), so the clock is lockstep. The reset accepts a seed and re-creates the simulation at the
fixed initial poses (`BaseAviary.py:220-255`); the served methods are reset, step and close (`BaseAviary.py:220-258`,
`:259-383`, `:416-421`), so snapshot/restore is false. The sim contract makes no determinism claim: the seed does not
select a trajectory because CtrlAviary draws no random numbers and starts from the fixed initial poses, and the MHS
bridge hashes an incrementing episode counter into its step state hash
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397`, `:1862`), so successive resets of one endpoint do not return the
same state-hash sequence. The served defaults do not include the optional ground-effect, drag,
downwash or DYN physics (`CtrlAviary.py:18`, `BaseAviary.py:343-370`), the commanded RPM is applied directly as
forces and a yaw torque without actuator dynamics (`BaseAviary.py:693-711`), the observation has no sensor noise
(`BaseAviary.py:541-561`) and no camera output (`BaseAviary.py:38`, `:133-140`), and no physical drone was compared
(no F3).

Tags: quadrotor, drone, ctrl-aviary, pybullet, reinforcement-learning, simulation, gymnasium

Sim path: `env_module = "gym_pybullet_drones"` names the module whose import runs the module-level registration at
`gym_pybullet_drones/__init__.py:1-6`. `pyproject.toml` has no entry-point table (`pyproject.toml:1-30`), so
`gymnasium.make("ctrl-aviary-v0")` finds the id only after that import. The registration passes no keyword arguments
(`gym_pybullet_drones/__init__.py:3-6`); `CtrlAviary` defaults to `gui=False` and connects with `p.DIRECT`
(`gym_pybullet_drones/envs/CtrlAviary.py:21`, `gym_pybullet_drones/envs/BaseAviary.py:168-170`). The package requires
Python `^3.12` (`pyproject.toml:14`); the README creates that interpreter (`README.md:26`) and the CI job uses it
(`.github/workflows/test.yml:21`). Past Python 3.10, pybullet has no pre-built wheel and is built with a compiler
(`README.md:29-31`).
