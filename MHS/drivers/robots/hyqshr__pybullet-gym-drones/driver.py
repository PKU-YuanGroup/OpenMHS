"""OpenMHS driver for gh.hyqshr/pybullet-gym-drones: the DroneNavigation-v0 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from its spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with a 3-element ``action.values`` bounded
by the Box action space ``[-0.1, 0.1]`` on each axis, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The upstream class is an old-style ``gym.Env``: ``reset()`` returns the
observation, ``step(action)`` returns a 4-tuple ``(observation, reward, done, info)`` and ``seed(seed)`` reseeds the
environment; the Gymnasium bridge has explicit fallbacks for both shapes (mhs/bridge/gymnasium.py).  The device is
simulated (R0), so it has no hardware backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python kinematic stand-in (fake.py).  The ``sim`` backend is
``.host:make_env``, which the isolated simulator host (``isolated_process_v1``) imports and calls in its own child
process: that factory imports ``drone_envs`` (whose module body runs the legacy-gym ``register`` calls at
drone_envs/__init__.py:1-10) and returns ``gym.make('DroneNavigation-v0')``, the same construction as run.py:91.
The child is needed because the argument-less constructor opens one process-global PyBullet GUI client
(drone_envs/envs/drone_env_v0.py:17,51 and drone_envs/config.py:4) and the step path names no ``physicsClientId``
(drone_envs/envs/drone_env_v0.py:67; drone_envs/resources/drone.py:29-35); each gate driver therefore gets its own
process.  The sim stop is the host's built-in halt, not an upstream function: the environment has no pause and
``close`` only disconnects its own client (drone_envs/envs/drone_env_v0.py:121-122).  The child needs a virtual X
display because the constructor connects with ``p.connect(config["display"])`` at drone_env_v0.py:51, the v0 config
sets that display to ``p.GUI`` (drone_envs/config.py:4) and the class has no headless switch (drone_env_v0.py:17).

Every step runs synchronously in that child, and the bridge implicitly resets on the first step only if the endpoint
has not already reset the world (mhs/bridge/gymnasium.py:3255-3258); the reset reloads the plane, drone and goal in
the GUI client (drone_envs/envs/drone_env_v0.py:82-97).  The binding declares a 50,000 ms endpoint execution budget
(CORE-100, MHS/spec/core.md:231-235).  The host waits up to 120 seconds per reset RPC and 60 seconds per step RPC
(``process_by_backend``; MHS/sdk/src/mhs/bridge/sim_host.py:834-846).  A response deadline can return ``running``,
and a world call that outlives its host wait remains owned (MHS/sdk/docs/sim-host.md:69-73).  The budget is not a
duration the simulator states and not a safety limit, and it changes no physics, observation, reward or action.

This package covers DroneNavigation-v0 only.  The second registered environment, DroneNavigation-v1
(drone_envs/__init__.py:7-10), adds a 16 x 16 camera and 30 obstacle cubes and is not covered.

The ``fidelity`` attribute is the fidelity contract of the model as deployed on the checked fake backend (spec
05-fidelity FID-002): analytic, level F0, seeded, 1/30 s timestep, lockstep clock, full reset, no snapshot.
``fidelity_by_backend["sim"]`` publishes the real PyBullet contract (F1) instead of the fake's F0 contract.  Every
Fact cites a line of the clone at the pinned commit 19a318c92914402d57a4dc9d1cb28cb72db268b3.  The package is
model-authored and unreviewed.

Line numbers under ``MHS/`` are those of OpenMHS main at 2b057e79.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

V0 = "drone_envs/envs/drone_env_v0.py"
CONFIG = "drone_envs/config.py"
DRONE = "drone_envs/resources/drone.py"
URDF = "drone_envs/resources/drone.urdf"
REGISTER = "drone_envs/__init__.py"

#: ``cap.world.step.v1`` execution budget (CORE-100, MHS/spec/core.md:231).  The bridge implicitly resets on the first
#: step only if the endpoint has not already reset the world (MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258), and
#: the reset reloads the plane, drone and goal in the GUI client (drone_envs/envs/drone_env_v0.py:82-97).  The
#: binding declares a 50,000 ms endpoint budget, ten times the 5,000 ms class bound that a gate run without it
#: exceeded.  Host RPCs have separate reset and step timeouts
#: (MHS/sdk/src/mhs/bridge/sim_host.py:834-846).  A response deadline can return ``running``, and a native call that
#: exceeds its host wait remains owned (MHS/sdk/docs/sim-host.md:69-73).  The budget is not a duration the simulator
#: states and not a safety limit; the caller's response deadline stays the request's ``deadline_ms`` (CORE-103).
STEP_MAX_DURATION_MS = 50_000

#: Sim-host bounds are package choices, not upstream numbers.  ``reset()`` takes neither ``seed`` nor ``options``
#: (drone_envs/envs/drone_env_v0.py:82), so ``reset_kwargs`` is empty.  The environment publishes no pause or stop:
#: ``close`` only calls ``p.disconnect(self.client)`` on the client it opened (drone_envs/envs/drone_env_v0.py:121-122),
#: so the sim stop is the SDK host's built-in halt (MHS/sdk/docs/sim-host.md, "The built-in halt"), not an upstream
#: function.  The bounds leave room for importing torch, opening the GUI and resetting; they are not measurements.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class DroneNavigationV0(GymnasiumDriver):
    device_id = "drone-navigation-v0"
    env_id = "DroneNavigation-v0"
    #: Importing the module runs the legacy-gym register(...) calls for both ids (drone_envs/__init__.py:1-10).
    env_module = "drone_envs"
    native = "drone_envs.envs:DroneNavigationV0"
    backends = {"fake": ".fake:FakeDroneNavigationV0", "sim": ".host:make_env"}
    #: Declaring the step action publishes ``long_running`` and ``max_duration_ms`` while the simulator family keeps
    #: the bridge-derived step input, including its required ``action``.  ``max_duration_ms`` is the binding's
    #: execution budget (CORE-100), not the class's 5 s default and not a safety limit; the action stays
    #: non-cancellable because the class constraint is non-cancellable and the synchronous bridge cannot interrupt it.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    #: The sim profile uses the SDK's built-in halt.  The fake backend stays in the endpoint process and keeps its
    #: software latch.  The per-call bounds are this package's choices (the sim-host docs say so); the child imports
    #: torch and pybullet and opens a GUI, so the start bound is generous.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    display_name = "Pybullet-Gym-Drone DroneNavigation-v0"
    vendor, model = "hyqshr", "DroneNavigation-v0"
    tags = ["drone", "navigation", "reinforcement-learning", "simulation", "pybullet", "gym"]
    facts = [
        Fact("Importing drone_envs runs from gym.envs.registration import register and registers the two ids with "
             "entry points drone_envs.envs:DroneNavigationV0 and drone_envs.envs:DroneNavigationV1",
             source="upstream_code", ref=f"{REGISTER}:1-10"),
        Fact("DroneNavigation-v0 is registered with id 'DroneNavigation-v0' and entry point "
             "'drone_envs.envs:DroneNavigationV0'", source="upstream_code", ref=f"{REGISTER}:2-5"),
        Fact("DroneNavigationV0.__init__ takes no arguments", source="upstream_code", ref=f"{V0}:17"),
        Fact("The v0 config sets display to p.GUI", source="upstream_code", ref=f"{CONFIG}:4"),
        Fact("The constructor connects with p.connect(config['display']), sets the timestep and then calls reset()",
             source="upstream_code", ref=f"{V0}:51-62"),
        Fact("reset() takes no seed or options argument", source="upstream_code", ref=f"{V0}:82"),
        Fact("step calls p.stepSimulation() with no physicsClientId, so the step path uses the process's default "
             "PyBullet client", source="upstream_code", ref=f"{V0}:67"),
        Fact("apply_action calls p.applyExternalForce without a physicsClientId, so it too uses the process's default "
             "PyBullet client", source="upstream_code", ref=f"{DRONE}:29-35"),
        Fact("close() disconnects only the client the environment opened and offers no pause or stop",
             source="upstream_code", ref=f"{V0}:121-122"),
        Fact("The action space is a 3-element Box with low [-0.1, -0.1, -0.1] and high [0.1, 0.1, 0.1]",
             source="upstream_code", ref=f"{V0}:24-27"),
        Fact("The observation space is 9 elements: drone x and y in [-12, 12], z in [0, 12], each velocity in "
             "[-3, 3], goal x and y in [-9, 9] and goal z in [0, 9]", source="upstream_code",
             ref=f"{CONFIG}:14-33"),
        Fact("A step applies the action, advances the pybullet simulation, reads the drone observation and returns "
             "the observation concatenated with the goal, the reward, done and reach_target", source="upstream_code",
             ref=f"{V0}:64-76"),
        Fact("The simulation timestep is set to 1/30 s", source="upstream_code", ref=f"{V0}:51-53"),
        Fact("Each thrust component is clipped to [-0.1, 0.1] and applied as an external force to link 4 in the "
             "link frame", source="upstream_code", ref=f"{DRONE}:19-35"),
        Fact("The drone is loaded at base position [0, 0, 0.1]", source="upstream_code", ref=f"{DRONE}:10-14"),
        Fact("The drone base link mass is 0.027 kg", source="upstream_code", ref=f"{URDF}:11"),
        Fact("The drone observation is the base position followed by the base linear velocity", source="upstream_code",
             ref=f"{DRONE}:38-49"),
        Fact("A reset resets the simulation, reloads the plane and drone, draws a new goal and returns the initial "
             "observation", source="upstream_code", ref=f"{V0}:82-97"),
        Fact("The goal is drawn with x and y uniform in [5, 9] or [-9, -5] and z uniform in [5, 9]",
             source="upstream_code", ref=f"{V0}:135-142"),
        Fact("The reward is the decrease in distance to the goal; leaving x or y at +-12 or z at or below 0 or at or "
             "above 12 subtracts 1 and ends the episode, and a distance below 2 adds 50 and sets reach_target",
             source="upstream_code", ref=f"{V0}:148-168"),
        Fact("seed() reseeds the environment random generator from gym.utils.seeding.np_random and returns the seed",
             source="upstream_code", ref=f"{V0}:78-80"),
        Fact("The upstream run script creates the environment with gym.make(env_name)", source="upstream_code",
             ref="run.py:87-92"),
        Fact("The project is a PyBullet and OpenAI Gym environment", source="vendor_doc", ref="README.md:3"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    fidelity = {
        "engine": "analytic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the goal draw comes from the environment generator seeded by seed(); the kinematic update has "
                     "no randomness, so one seed and one action sequence give the same observations in this package's "
                     "fake, while the upstream pybullet model is not modelled and was not compared",
        },
        "timestep_ms": 1000.0 / 30.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the checked fake is a kinematic point-mass stand-in: no rigid-body orientation, gravity, contacts, drag, "
            "actuator, sensor or noise model; it does not reproduce the upstream pybullet model (README.md:3)",
            "the fake advances velocity and position with dt = 1/30 s from the base link mass 0.027 kg and ignores the "
            "plane, the goal body and collisions, so its trajectories differ from the upstream simulator and were "
            "never compared with it",
            "no wall-clock pacing: realtime_factor 0 and only cap.world.step.v1 advances simulated time",
            "DroneNavigation-v1 (the 16 x 16 camera and the 30 obstacle cubes) and rendering are not modelled; this "
            "package covers DroneNavigation-v0 only",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state",
        ],
    }
    #: The contract of the real PyBullet environment the sim backend opens.  The fake stays F0; this entry is F1
    #: because PyBullet integrates the drone URDF's rigid body and its contacts with the plane
    #: (drone_envs/resources/drone.urdf:9-14, drone_envs/resources/plane.py:7-10).  The goal draw is not seeded:
    #: the constructor creates np_random with no seed (drone_envs/envs/drone_env_v0.py:49), reset() takes no seed
    #: (drone_env_v0.py:82), and the host's reset signature is therefore empty.  The simulator run pins PyBullet
    #: distribution 3.2.7 (sim.lock.json).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:DroneNavigation-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "Construction creates the RNG with gym.utils.seeding.np_random() and no supplied seed "
                         "(drone_envs/envs/drone_env_v0.py:49). reset draws the goal "
                         "(drone_env_v0.py:78-91,135-142), and the hosted reset path never calls the separate seed() "
                         "method (MHS/sdk/src/mhs/bridge/gymnasium.py:3606-3626).",
            },
            "timestep_ms": 1000.0 / 30.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: the environment integrates rigid-body dynamics and does not configure gravity "
                "(drone_envs/envs/drone_env_v0.py:51-67,82-97). It resolves contacts through the drone cylinder, "
                "plane box and goal cylinder collision geometries (drone_envs/resources/drone.urdf:31-36, "
                "drone_envs/resources/simpleplane.urdf:17-29, drone_envs/resources/simplegoal.urdf:17-26), with the "
                "drone URDF mass 0.027 kg and its inertia (drone_envs/resources/drone.urdf:9-14). The plane URDF "
                "declares lateral friction 4 (drone_envs/resources/simpleplane.urdf:27-29). The v0 environment leaves "
                "other contact settings to PyBullet (drone_envs/envs/drone_env_v0.py:51-67,82-97) and applies each "
                "thrust component, clipped to [-0.1, 0.1], as an external force at link 4 in the link frame "
                "(drone_envs/resources/drone.py:19-35), with no motor, propeller or drag model.",
                "The served reset does not reseed the goal draw: the constructor builds the generator without a seed "
                "(drone_envs/envs/drone_env_v0.py:49), reset() takes no seed (drone_env_v0.py:82) and the goal is "
                "drawn in reset_goal_position (drone_env_v0.py:135-142). The upstream seed(seed) method "
                "(drone_env_v0.py:78-80) is not on the bridge's reset path, so the first goal of each new environment "
                "is not reproducible.",
                "No wall-clock pacing. Configured timestep 1/30 s, one explicit physics call per control tick, no "
                "environment-level frame skip (drone_envs/envs/drone_env_v0.py:51-53,67). The explicit step path "
                "supports clock lockstep and realtime_factor 0. The effective post-reset interval after "
                "p.resetSimulation at :84 is an evidence gap until it is confirmed for PyBullet 3.2.7.",
                "The bridge implicitly resets on the first step only if the endpoint has not already reset the world "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258). When the bridge performs its initial implicit reset, "
                "the step includes loading the plane, drone and goal (drone_envs/envs/drone_env_v0.py:82-97,135-145). "
                "The binding declares 50,000 ms (STEP_MAX_DURATION_MS in this driver), ten times the catalogue default "
                "5,000 ms (MHS/spec/capabilities.json:421-423). The budget changes no simulation result.",
                "The v0 observation exposes simulator base position and linear velocity plus goal coordinates, with "
                "no sensor or observation-noise model (drone_envs/resources/drone.py:38-49, "
                "drone_envs/envs/drone_env_v0.py:64-76). The upstream v0 GUI is active "
                "(drone_envs/envs/drone_env_v0.py:51,99-119; drone_envs/config.py:4). The hosted endpoint exposes no "
                "render capability (MHS/sdk/docs/sim-host.md:95-98).",
                "This hosted backend exposes no MHS checkpoint or restore (MHS/sdk/docs/sim-host.md:93-96). The sim "
                "stop is the SDK host's built-in halt, not an upstream pause (MHS/sdk/docs/sim-host.md:100-108); "
                "close only disconnects its client (drone_env_v0.py:121-122).",
                "Not validated against a physical drone: the environment was not compared with hardware, and the "
                "endpoint records no physical validation.",
            ],
        },
    }
