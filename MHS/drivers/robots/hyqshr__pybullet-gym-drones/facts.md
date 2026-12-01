# Facts and tags for gh.hyqshr/pybullet-gym-drones

Every fact cites its source at commit `19a318c92914402d57a4dc9d1cb28cb72db268b3`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing drone_envs runs from gym.envs.registration import register and registers the two ids with entry points drone_envs.envs:DroneNavigationV0 and drone_envs.envs:DroneNavigationV1 | upstream_code | drone_envs/__init__.py:1-10 |
| DroneNavigation-v0 is registered with id 'DroneNavigation-v0' and entry point 'drone_envs.envs:DroneNavigationV0' | upstream_code | drone_envs/__init__.py:2-5 |
| DroneNavigationV0.__init__ takes no arguments | upstream_code | drone_envs/envs/drone_env_v0.py:17 |
| The v0 config sets display to p.GUI | upstream_code | drone_envs/config.py:4 |
| The constructor connects with p.connect(config['display']), sets the timestep and then calls reset() | upstream_code | drone_envs/envs/drone_env_v0.py:51-62 |
| reset() takes no seed or options argument | upstream_code | drone_envs/envs/drone_env_v0.py:82 |
| step calls p.stepSimulation() with no physicsClientId, so the step path uses the process's default PyBullet client | upstream_code | drone_envs/envs/drone_env_v0.py:67 |
| apply_action calls p.applyExternalForce without a physicsClientId, so it too uses the process's default PyBullet client | upstream_code | drone_envs/resources/drone.py:29-35 |
| close() disconnects only the client the environment opened and offers no pause or stop | upstream_code | drone_envs/envs/drone_env_v0.py:121-122 |
| The action space is a 3-element Box with low [-0.1, -0.1, -0.1] and high [0.1, 0.1, 0.1] | upstream_code | drone_envs/envs/drone_env_v0.py:24-27 |
| The observation space is 9 elements: drone x and y in [-12, 12], z in [0, 12], each velocity in [-3, 3], goal x and y in [-9, 9] and goal z in [0, 9] | upstream_code | drone_envs/config.py:14-33 |
| A step applies the action, advances the pybullet simulation, reads the drone observation and returns the observation concatenated with the goal, the reward, done and reach_target | upstream_code | drone_envs/envs/drone_env_v0.py:64-76 |
| The simulation timestep is set to 1/30 s | upstream_code | drone_envs/envs/drone_env_v0.py:51-53 |
| Each thrust component is clipped to [-0.1, 0.1] and applied as an external force to link 4 in the link frame | upstream_code | drone_envs/resources/drone.py:19-35 |
| The drone is loaded at base position [0, 0, 0.1] | upstream_code | drone_envs/resources/drone.py:10-14 |
| The drone base link mass is 0.027 kg | upstream_code | drone_envs/resources/drone.urdf:11 |
| The drone observation is the base position followed by the base linear velocity | upstream_code | drone_envs/resources/drone.py:38-49 |
| A reset resets the simulation, reloads the plane and drone, draws a new goal and returns the initial observation | upstream_code | drone_envs/envs/drone_env_v0.py:82-97 |
| The goal is drawn with x and y uniform in [5, 9] or [-9, -5] and z uniform in [5, 9] | upstream_code | drone_envs/envs/drone_env_v0.py:135-142 |
| The reward is the decrease in distance to the goal; leaving x or y at +-12 or z at or below 0 or at or above 12 subtracts 1 and ends the episode, and a distance below 2 adds 50 and sets reach_target | upstream_code | drone_envs/envs/drone_env_v0.py:148-168 |
| seed() reseeds the environment random generator from gym.utils.seeding.np_random and returns the seed | upstream_code | drone_envs/envs/drone_env_v0.py:78-80 |
| The upstream run script creates the environment with gym.make(env_name) | upstream_code | run.py:87-92 |
| The project is a PyBullet and OpenAI Gym environment | vendor_doc | README.md:3 |

Limits: the driver declares none. The only input bounds are the upstream action space, which the bridge derives from
the environment (`Box` low `[-0.1, -0.1, -0.1]` and high `[0.1, 0.1, 0.1]`, so `action.values` is bounded per element),
and the bridge's `ticks` input (1 to `max_ticks`, 10000 by default). The device is simulated (R0), so no limit is
`operator_required` and there is no operator overlay (`site-limits.example.json` is not needed).

`cap.world.step.v1` is declared long-running. The binding declares 50,000 ms (`STEP_MAX_DURATION_MS` and `actions` in
`driver.py`; CORE-100 at `MHS/spec/core.md:231-235`), ten times the catalogue default of 5,000 ms at
`MHS/spec/capabilities.json:421-423`, which a gate run without the declaration exceeded. The budget is the binding's
execution bound, not a safety `Limit` and not a duration the upstream states. The bridge implicitly resets on the first
step only if the endpoint has not already reset the world (`MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258`). When the
bridge performs its initial implicit reset, the step includes loading the plane, drone and goal
(`drone_envs/envs/drone_env_v0.py:82-97,135-145`). The host waits up to 120 seconds per reset RPC and 60 seconds per
step RPC (`process_by_backend` in `driver.py`; `MHS/sdk/src/mhs/bridge/sim_host.py:834-846`). A response deadline can
return `running`, and a world call that outlives its host wait remains owned (`MHS/sdk/docs/sim-host.md:69-73`). The
caller's response deadline is still `deadline_ms` (CORE-103), and the declaration changes no physics, observation,
reward or action.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `analytic`, level F0 (a kinematic point-mass stand-in with
no rigid-body dynamics, contacts, gravity, drag, actuator, sensor or noise model), determinism `seeded` with
`seed_control` `parameter`, timestep 1000/30 ms (`1/30` s, `drone_env_v0.py:53`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. The gaps say that the checked fake is not the upstream pybullet
model, that it was never compared with it, and that DroneNavigation-v1 and rendering are not covered.

The sim backend publishes a separate contract (`fidelity_by_backend["sim"]`): engine `pybullet:DroneNavigation-v0`.
The recorded run uses PyBullet distribution 3.2.7 (`sim.lock.json`). Level F1: the environment integrates
rigid-body dynamics and does not configure gravity (`drone_env_v0.py:51-67,82-97`). It resolves contacts through the
drone cylinder, plane box and goal cylinder collision geometries (`drone.urdf:31-36`, `simpleplane.urdf:17-29`,
`simplegoal.urdf:17-26`), with the drone URDF mass and inertia at `drone.urdf:9-14`; the plane declares lateral
friction 4 (`simpleplane.urdf:27-29`), and each thrust component is applied as a direct clipped external force at
link 4 with no motor, propeller or drag model (`drone.py:19-35`). Determinism `none`: construction creates the RNG
without a supplied seed (`drone_env_v0.py:49`), reset draws the goal (`:78-91,135-142`), and the hosted reset path
never calls the separate `seed()` method (`MHS/sdk/src/mhs/bridge/gymnasium.py:3606-3626`). Configured timestep 1/30
s, one explicit physics call per control tick, no environment-level frame skip (`drone_env_v0.py:51-53,67`); the
effective post-reset interval after `p.resetSimulation` at `:84` is an evidence gap until it is confirmed for
PyBullet 3.2.7. The explicit step path supports `clock` `lockstep` and `realtime_factor` 0. Reset `full` (`:82-97`);
this hosted backend exposes no MHS checkpoint or restore (`MHS/sdk/docs/sim-host.md:93-96`). The v0 observation
exposes simulator base position and linear velocity plus goal coordinates, with no sensor or observation-noise model
(`drone.py:38-49`, `drone_env_v0.py:64-76`). The upstream v0 GUI is active (`drone_env_v0.py:51,99-119`;
`config.py:4`). The hosted endpoint exposes no render capability (`MHS/sdk/docs/sim-host.md:95-98`). Its gaps name
the unmodelled actuator/contact detail, the unseeded goal, the bridge's implicit reset with the package-selected
50,000 ms budget (`drone_env_v0.py:82-97,135-145`; the catalogue default is 5,000 ms at
`MHS/spec/capabilities.json:421-423`), the host's built-in halt (`MHS/sdk/docs/sim-host.md:100-108`) and the absence
of hardware validation.

Safety: simulated R0 device. The fake's e-stop is the runtime's software latch (no native stop exists); after it no
step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable. On the sim backend
the stop is the isolated host's built-in halt (`{"builtin": "halt"}`), which refuses step and reset in the child
process; it is not an upstream function. `close()` only disconnects the environment's own client
(`drone_env_v0.py:121-122`).

Tags: drone, navigation, reinforcement-learning, simulation, pybullet, gym

Coverage: this package serves DroneNavigation-v0 only. The second registered environment, DroneNavigation-v1
(`drone_envs/__init__.py:7-10`), adds a 16 x 16 camera and 30 obstacle cubes and would need its own driver and fake.
The fake's trajectories were not compared with the upstream model. The sim backend is `.host:make_env`; each driver
gets its own child process because the constructor opens one process-global GUI client (`drone_env_v0.py:51`,
`config.py:4`) and the step path names no `physicsClientId` (`drone_env_v0.py:67`, `drone.py:29-35`). The factory
`make_env` in this package's `host.py` imports `drone_envs`, which runs the registrations at
`drone_envs/__init__.py:1-5`, and returns `gym.make("DroneNavigation-v0")`, the construction at `run.py:87-92`.

Line numbers under `MHS/` are those of OpenMHS main at 2b057e79.
