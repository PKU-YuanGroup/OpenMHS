# Facts and tags for gh.enac-drones/dronesim

Every fact cites its source at commit `158e40f4631e64d731f16f81641f629fa7b2a986`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| dronesim is a pyBullet and gym-pybullet-drones based heterogeneous multi vehicle control and simulation framework | vendor_doc | README.md:3 |
| BaseAviary subclasses gym.Env | upstream_code | dronesim/envs/BaseAviary.py:122 |
| CtrlAviary subclasses BaseAviary | upstream_code | dronesim/envs/CtrlAviary.py:7 |
| CtrlAviary's constructor defaults to one tello drone and gui=False | upstream_code | dronesim/envs/CtrlAviary.py:12-27 |
| With gui False, BaseAviary connects to PyBullet with p.DIRECT, so the sim backend needs no display | upstream_code | dronesim/envs/BaseAviary.py:333-334 |
| BaseAviary imports pybullet and pybullet_data | upstream_code | dronesim/envs/BaseAviary.py:14-15 |
| BaseAviary loads the plane from pybullet_data and each drone URDF from its own ../assets directory | upstream_code | dronesim/envs/BaseAviary.py:676-693 |
| The URDF parser reads each drone file from ../assets next to BaseAviary.py | upstream_code | dronesim/envs/BaseAviary.py:2048-2050 |
| BaseAviary imports dronesim.database.propeller_database and the dronesim.utils.utils helpers | upstream_code | dronesim/envs/BaseAviary.py:18-22 |
| README.md installs the checkout with pip3 install -e . | vendor_doc | README.md:8 |
| The quad-copter physics adds unseeded np.random.normal force and torque noise on every step | upstream_code | dronesim/envs/BaseAviary.py:1518-1525 |
| CtrlAviary's action space is a Dict with one Box per drone, its low from that drone's MIN_PWM and its high from MAX_PWM | upstream_code | dronesim/envs/CtrlAviary.py:111-116 |
| The default tello drone has four actuators (actuator_nr=4) | upstream_code | dronesim/assets/tello.urdf:30 |
| The tello URDF's PWM limit is 0 to 1 per actuator | upstream_code | dronesim/assets/tello.urdf:47 |
| CtrlAviary declares a per-drone observation Dict {state: Box(16), neighbors: MultiBinary(NUM_DRONES)} | upstream_code | dronesim/envs/CtrlAviary.py:156-208 |
| The observation state vector stacks position (3), quaternion (4), roll-pitch-yaw (3), velocity (3), angular velocity (3) and the last motor command (4 for tello); its docstring declares it (20,) | upstream_code | dronesim/envs/BaseAviary.py:764-783 |
| BaseAviary.reset() takes no seed or options argument | upstream_code | dronesim/envs/BaseAviary.py:406 |
| BaseAviary.step returns the four-value tuple obs, reward, done, info | upstream_code | dronesim/envs/BaseAviary.py:555 |
| BaseAviary.step advances the PyBullet simulation with p.stepSimulation for each aggregate physics step | upstream_code | dronesim/envs/BaseAviary.py:543 |
| CtrlAviary's default physics frequency is 240 Hz | upstream_code | dronesim/envs/CtrlAviary.py:21 |
| BaseAviary sets TIMESTEP = 1.0 / SIM_FREQ | upstream_code | dronesim/envs/BaseAviary.py:185-186 |
| BaseAviary uses gravity 9.8 m/s^2 | upstream_code | dronesim/envs/BaseAviary.py:182 |
| CtrlAviary returns reward -1 on every step | upstream_code | dronesim/envs/CtrlAviary.py:278 |
| CtrlAviary returns done False on every step: it declares no terminal state | upstream_code | dronesim/envs/CtrlAviary.py:293 |
| CtrlAviary returns info {'answer': 42} on every step | upstream_code | dronesim/envs/CtrlAviary.py:308-310 |
| BaseAviary.__init__ parses each URDF into a Drone and keeps the results in self.drones; the commented block that assigned self.L, self.COLLISION_H and self.COLLISION_Z_OFFSET is not executed | upstream_code | dronesim/envs/BaseAviary.py:198-219 |
| When initial_xyzs is None, BaseAviary.__init__ reads self.L, self.COLLISION_H and self.COLLISION_Z_OFFSET to set the default pose, so the default CtrlAviary() constructor raises AttributeError before _housekeeping loads the drones | upstream_code | dronesim/envs/BaseAviary.py:360-367 |
| The tello collision cylinder has length .041 m and origin z 0, so the default-pose formula gives z = .041/2 - 0 + .1 = 0.1205 and x = y = 0 for drone 0 | upstream_code | dronesim/assets/tello.urdf:69-72 |
| BaseAviary stores an explicit initial_xyzs unchanged | upstream_code | dronesim/envs/BaseAviary.py:373-374 |
| BaseAviary loads drone i at INIT_XYZS[i, :], so the explicit initial pose must be an array that supports row indexing | upstream_code | dronesim/envs/BaseAviary.py:687 |
| The upstream example defines INIT_XYZS as a NumPy (1, 3) array | upstream_code | examples/fly_hexa_6DOF.py:149 |
| The upstream example passes initial_xyzs=INIT_XYZS to CtrlAviary | upstream_code | examples/fly_hexa_6DOF.py:179 |
| The adjacency matrix starts as the identity and marks a pair of drones as neighbours when their distance is below NEIGHBOURHOOD_RADIUS | upstream_code | dronesim/envs/BaseAviary.py:901-921 |
| setup.py installs only the top-level dronesim package and requires numpy, scipy, Pillow, matplotlib, cycler, gym and pybullet | upstream_code | setup.py:5-15 |

Limits: this driver declares none. The only bound is the action space, which the gymnasium bridge derives from the
environment (`CtrlAviary.py:111-116`): one Box per drone whose elements are the drone's PWM limits, and for the
default tello that is 0 to 1 per actuator (`tello.urdf:47`), four actuators (`tello.urdf:30`). The default (`fake`)
contract publishes those numbers as `action.values` limits with no source and ref `action_space of the fake backend
.fake:FakeCtrlAviary` (a derived limit, not a driver-declared one). The `sim` backend derives the same PWM bounds from
the real upstream Dict; the bridge aliases its numeric key `"0"` to `mhs_key_0`
(`MHS/sdk/src/mhs/bridge/gymnasium.py:94-118`), so its live surface is `action.mhs_key_0`, while the committed
reference remains the fake/default view (G5 reports the parity difference as a warning). The device is simulated, so
no limit is `operator_required` and no site-limits overlay is needed. `ticks` is bounded by the catalogue class and the
family's `max_ticks` (1 to 10000).

The default one-tello world is what this package serves on both backends. The action bound depends on the configured
drone model, so another model or a multi-drone world needs its own fake and contract; the fidelity `gaps` say so. The
fake publishes the single tello's four PWM commands as one Box(4) instead of upstream's numeric-keyed Dict; for one
drone the four commands are the same, the bridge maps the native key to `mhs_key_0` on the sim backend, and the
fake's `step` also accepts the upstream Dict form.

Installation: `README.md:8` installs the checkout with `pip3 install -e .`, and the editable install is required
because `setup.py:5` lists only the top-level `dronesim` package while the modules live below `dronesim/` with no
`__init__.py` (`BaseAviary.py:18-22`, `CtrlAviary.py:5`) and the constructor loads the tello URDF from
`dronesim/assets` relative to its own file (`BaseAviary.py:2048-2050`, `:684-686`). A non-editable install leaves the
subpackages and assets out of site-packages.

Fidelity contract (`driver.py`, `fidelity = {...}`): the class-level contract describes the fake, engine
`dronesim:pybullet-CtrlAviary (package fake: analytic kinematics)`, level F0 (the fake is kinematic; no forces,
contacts, actuator, sensor or noise model), determinism `seeded` with `seed_control` `parameter`, timestep 4.1667 ms
(`freq=240`, `BaseAviary.py:185-186`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.
The upstream `reset()` takes no seed (`BaseAviary.py:406`), so the bridge's legacy reset fallback calls it without one.
The default fake uses no RNG, so a seed repeats the fake trajectory.

The sim backend publishes its own contract through `fidelity_by_backend["sim"]` (`driver.py`): engine
`pybullet:Physics.PYB (dronesim CtrlAviary)` (`CtrlAviary.py:20`, `BaseAviary.py:14`), level F1 (PyBullet rigid-body
dynamics with contacts: the drone URDF is loaded with collision geometry and the plane is loaded from pybullet_data,
`BaseAviary.py:680-693`, `tello.urdf:68-73`; the step calls `p.stepSimulation`, `BaseAviary.py:543`), determinism
`statistical` with `seed_control` `none` (the quad-copter physics adds unseeded `np.random.normal` force noise
(sigma 0.01) and torque noise (sigma 0.001) per actuator on every step, `BaseAviary.py:1518-1525`, and reset takes no
seed, `:406`; the bridge records a seed for the next reset
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1799,2160-2161`), but the noise uses the global NumPy stream, so the seed
does not control the trajectory), timestep 4.1667 ms (`CtrlAviary.py:21`, `BaseAviary.py:185-186`, and
`p.setTimeStep` at `:675`), `realtime_factor` 0 (`p.setRealTimeSimulation(0)`, `BaseAviary.py:674`), clock `lockstep`
(the Gymnasium family declares it, `MHS/sdk/src/mhs/driver/families.py:2078`; the served world advances only through
`p.stepSimulation`, `BaseAviary.py:543`), reset `full` (`p.resetSimulation` and `_housekeeping`,
`BaseAviary.py:416-424`). The endpoint configures no checkpoint profile and therefore exposes no MHS snapshot/restore
(`driver.py:73-223` declares no `checkpoint_by_backend` and sets `snapshot_restore` false;
`MHS/sdk/src/mhs/bridge/gymnasium.py:1214-1220,1234-1237`). Its gaps record that the propeller forces are applied as external
forces (`BaseAviary.py:1528-1536`), that the served default sets `wind = 0` (`BaseAviary.py:1544`) so the wind-drag
block is not applied and the PYB branch calls only `_physics` (`BaseAviary.py:522-524`), not `_groundEffect` or
`_downwash`, that the state Box declares 16 values while `_getDroneStateVector` returns 16 values plus the last
motor command, 20 for tello (`CtrlAviary.py:156-208,225-230`, `BaseAviary.py:659-662,775-790`; the bridge publishes
the 20 values it receives and does not truncate them, `MHS/sdk/src/mhs/bridge/gymnasium.py:1525-1533`), that only the
default one-tello world is built
(`CtrlAviary.py:12-27`), and that the model was never validated against a physical drone.

The sim backend builds the real `CtrlAviary` class with its headless defaults (`CtrlAviary.py:12-27`,
`BaseAviary.py:333-334`); it is the upstream F1 PyBullet model, not the fake. It passes one constructor argument,
`initial_xyzs`, because the upstream default `initial_xyzs=None` branch reads `self.L`, `self.COLLISION_H` and
`self.COLLISION_Z_OFFSET` (`BaseAviary.py:360-367`) after the constructor stopped assigning them and put the parsed
values in `self.drones` (`BaseAviary.py:198-219`), so `CtrlAviary()` raises
`AttributeError: 'CtrlAviary' object has no attribute 'L'`. The value is the pose that branch defines for the default
one-tello world, `(0, 0, .041/2 - 0 + .1) = (0, 0, 0.1205)` (`tello.urdf:69-72`), as a `(1, 3)` NumPy array because
the constructor stores it unchanged (`BaseAviary.py:373-374`) and `_housekeeping` indexes it as `INIT_XYZS[i, :]`
(`BaseAviary.py:687`); the upstream examples pass an array the same way (`examples/fly_hexa_6DOF.py:149,179`).

Safety: simulated world (mode `simulated`, risk R0, catalogue classes `cap.world.step.v1`, `cap.world.reset.v1` and
`cap.world.seed.v1` are R0). There is no hardware backend and no native stop path to a machine. The e-stop is the
runtime's software latch; after it no step, reset or seed is accepted until `mhs.safety.reset` clears the latch, and
the world state stays readable.

Tags: dronesim, pybullet, gym, quadrotor, multi-drone, simulation, world-sim
