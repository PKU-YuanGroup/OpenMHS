"""OpenMHS driver for gh.svengronauer/phoenix-drone-simulation: the DroneHoverSimpleEnv-v0 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from its spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` as the four
normalized motor commands in [-1, 1], ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The ``fake`` backend is this package's pure Python implementation of the simplified hover dynamics (fake.py).  A
backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` after the bridge
imports ``env_module`` (GymnasiumDriver.open_native).  Importing ``phoenix_drone_simulation`` runs the module-level
``register`` call (phoenix_drone_simulation/__init__.py:8-12).  The documented use imports that module before
``gym.make`` (README.md:78-79).  The upstream package was not run here.

Every Fact cites a line of the clone at the pinned commit c5d690732976351f5bbea4161913d98c376a4f04.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

HOVER = "phoenix_drone_simulation/envs/hover.py"
BASE = "phoenix_drone_simulation/envs/base.py"
AGENTS = "phoenix_drone_simulation/envs/agents.py"
PHYSICS = "phoenix_drone_simulation/envs/physics.py"
SENSORS = "phoenix_drone_simulation/envs/sensors.py"
UTILS = "phoenix_drone_simulation/envs/utils.py"


class DroneHover(GymnasiumDriver):
    device_id = "phoenix-hover"
    env_id = "DroneHoverSimpleEnv-v0"
    env_module = "phoenix_drone_simulation"  # importing it runs register(...) at phoenix_drone_simulation/__init__.py:8
    native = "phoenix_drone_simulation.envs.hover:DroneHoverSimpleEnv"
    backends = {"fake": ".fake:FakeDroneHoverEnv"}
    action_space_ref = 'phoenix_drone_simulation/envs/base.py:148-150'
    display_name = "Phoenix Drone Simulation DroneHoverSimpleEnv-v0"
    vendor, model = "Sven Gronauer", "CrazyFlie 2.1 / DroneHoverSimpleEnv-v0"
    tags = ["drone", "quadrotor", "crazyflie", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("DroneHoverSimpleEnv-v0 is the hover task with PWM control at 100 Hz, simple physics, 100 Hz "
             "observations, 10% domain randomization, no aerodynamic effects and instant motor force",
             source="vendor_doc", ref="README.md:30"),
        Fact("DroneHoverSimpleEnv-v0 is registered with max_episode_steps=500", source="upstream_code",
             ref="phoenix_drone_simulation/__init__.py:9-11"),
        Fact("Importing phoenix_drone_simulation runs the module-level register call that adds "
             "DroneHoverSimpleEnv-v0 to the gymnasium registry",
             source="upstream_code", ref="phoenix_drone_simulation/__init__.py:1-12"),
        Fact("The CrazyFlie agent has four control channels (act_dim=4)", source="upstream_code",
             ref=f"{AGENTS}:134"),
        Fact("The action space bounds each of the four control channels to [-1, 1]", source="upstream_code",
             ref=f"{BASE}:148-150"),
        Fact("The observation history keeps two (observation, action) pairs", source="upstream_code",
             ref=f"{BASE}:44"),
        Fact("The observation space is a Box bounded by +-1000 whose width is the history length times the "
             "observation plus action width", source="upstream_code", ref=f"{BASE}:143-149"),
        Fact("With observation noise enabled, the observation concatenates position, quaternion, linear velocity "
             "and angular rate", source="upstream_code", ref=f"{HOVER}:159"),
        Fact("The hover target is the position [0, 0, 1.0]", source="upstream_code", ref=f"{HOVER}:14"),
        Fact("The hover episode terminates when roll or pitch passes 60 degrees, altitude falls below 0.2 m or an "
             "angular rate passes 300 degrees per second", source="upstream_code", ref=f"{HOVER}:93-100"),
        Fact("The terminal penalty defaults to 100", source="upstream_code", ref=f"{HOVER}:21"),
        Fact("The reward is minus the Euclidean distance to the target minus the action, angle, spin, velocity and "
             "terminal penalties", source="upstream_code", ref=f"{HOVER}:169-186"),
        Fact("A reset draws a position offset of +-0.25 m, roll and pitch of +-pi/6 rad, yaw of +-2pi rad, linear "
             "velocity of +-0.1 m/s and angular rate of +-200 deg/s (yaw +-20 deg/s)", source="upstream_code",
             ref=f"{HOVER}:200-228"),
        Fact("reset accepts a seed keyword but the body does not read it", source="upstream_code",
             ref=f"{BASE}:382-429"),
        Fact("The initial state is drawn with numpy's global random generator through np.random.uniform and "
             "np.random.normal", source="upstream_code", ref=f"{HOVER}:200-228"),
        Fact("Observation noise is enabled by default (observation_noise=1)", source="upstream_code",
             ref=f"{HOVER}:12"),
        Fact("Domain randomization defaults to 0.10", source="upstream_code", ref=f"{HOVER}:13"),
        Fact("The simple hover environment uses SimplePhysics with the cf21x_sys_eq drone model and sim_freq=100 Hz",
             source="upstream_code", ref=f"{HOVER}:258-263"),
        Fact("The physics timestep is 1/SIM_FREQ", source="upstream_code", ref=f"{BASE}:98"),
        Fact("SimplePhysics.step_forward integrates thrust, gravity and torques with an explicit Euler step and "
             "writes the result back through the PyBullet client", source="upstream_code", ref=f"{PHYSICS}:127-199"),
        Fact("Only PyBulletPhysics.step_forward calls bc.stepSimulation; SimplePhysics does not",
             source="upstream_code", ref=f"{PHYSICS}:122-124"),
        Fact("The simple CrazyFlie agent disables first-order motor dynamics", source="upstream_code",
             ref=f"{AGENTS}:486-493"),
        Fact("Observation noise draws from numpy's global generator through np.random.normal and np.random.uniform",
             source="upstream_code", ref=f"{SENSORS}:84-134"),
        Fact("Motor thrust noise is an Ornstein-Uhlenbeck process drawn from numpy's global generator through "
             "np.random.randn", source="upstream_code", ref=f"{UTILS}:104-107"),
        Fact("Domain randomization draws the physics parameters from numpy's global generator",
             source="upstream_code", ref=f"{BASE}:251-294"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (FID-002, FID-005).  fake.py is a pure-Python reimplementation of the simplified
    #: equations; it never calls the upstream SimplePhysics.step_forward (physics.py:130-199) or PyBullet's
    #: stepSimulation (physics.py:123), so its level is F0 and its engine is not the simulator's.  The real
    #: simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeDroneHoverEnv (pure-Python reimplementation; no SimplePhysics or PyBullet step)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws its reset from random.Random(seed) and its step is deterministic, so one seed "
                     "and action sequence repeat a fake trajectory. The upstream reset accepts but ignores seed "
                     "(base.py:382-431) and draws from numpy's global generator (hover.py:203-228), so the same seed "
                     "does not repeat an upstream run",
        },
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of the upstream's own dynamics step: the fake reimplements the simplified equations in pure "
            "Python and never calls SimplePhysics.step_forward (physics.py:130-199) or PyBullet's stepSimulation "
            "(physics.py:123), so this is an F0 stand-in and its integration can differ from the simulator's",
            "no contacts, collisions, drag, ground effect or aerodynamic model: the fake's only ground is the "
            "z >= 0 clip (physics.py:180-182), and it has no PyBullet client or URDF state",
            "no observation noise, gyro filter or sensor model, no motor thrust noise and no 10% domain "
            "randomization: the fake returns the noiseless observation and draws only its reset distribution "
            "(hover.py:12-13; sensors.py:84-134; utils.py:104-107; base.py:251-294)",
            "the fake uses Python floats and random.Random(seed), while upstream uses numpy float64 and numpy's "
            "global generator, so one seed repeats the fake but not the upstream simulator "
            "(base.py:382-431; hover.py:203-228)",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by timestep_ms (10 ms) only",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "the fake was not compared with the upstream PyBullet/SimplePhysics environment and no physical device "
            "is modelled; nothing was validated",
        ],
    }
    #: The REAL simulator's complete contract, selected on ``--backend sim``.  The sim backend is the family
    #: default: gymnasium.make("DroneHoverSimpleEnv-v0") after env_module registers it
    #: (phoenix_drone_simulation/__init__.py:8-12).  Every value cites the pinned upstream line that states it;
    #: where the clone states nothing, the gaps say so.
    #:
    #: engine: DroneHoverSimpleEnv passes physics='SimplePhysics' (hover.py:261).  SimplePhysics.step_forward
    #: integrates the forces and torques itself with numpy (physics.py:127-199); the PyBullet client is created in
    #: base.py:175-192 and used for state/quaternion helpers, but only PyBulletPhysics calls stepSimulation
    #: (physics.py:122-124), not SimplePhysics.
    #: fidelity_level: F1, rigid-body dynamics (physics.py:158-182) with contacts, drag and ground effect absent;
    #: actuator dynamics is disabled for this environment (hover.py:254-266; agents.py:486-493), so F2 is not
    #: claimed.
    #: determinism: statistical, seed_control none.  reset accepts seed but does not read it (base.py:382-431); the
    #: reset state and domain randomization draw from numpy's global generator (hover.py:203-228; base.py:251-294),
    #: and observation and motor-thrust noise do the same (sensors.py:84-134; utils.py:104-107).
    #: timestep_ms: sim_freq=100 (hover.py:263) gives TIME_STEP = 1/SIM_FREQ = 0.01 s (base.py:98), and
    #: aggregate_phy_steps=1 (hover.py:255), so one env step is one SimplePhysics step (base.py:457-465).  The
    #: default 10% domain randomization redraws self.time_step by +-10% at each reset (base.py:259-265), so 10 ms
    #: is the nominal value; the gaps say it is not fixed.
    #: realtime_factor: 0, because step only loops aggregate_phy_steps and returns; it contains no sleep
    #: (base.py:433-475), and the served environment states no wall-clock step duration.
    #: clock lockstep: only step advances iteration and the state (base.py:457-465).
    #: reset partial: reset restores the saved state, resets the drone and task, applies domain randomization and
    #: returns the initial history (base.py:382-431), but the OU thrust-noise state (agents.py:206; utils.py:98-107)
    #: and the sensor gyro bias (sensors.py:68,130-134) are not reset and persist into the next episode.
    #: snapshot_restore false: the served environment defines reset (base.py:382) and step (base.py:433) and no
    #: get_state/set_state; the internal PyBullet saveState/restoreState (base.py:400-405) is not an MHS snapshot.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:phoenix_drone_simulation.envs.physics:SimplePhysics (numpy explicit Euler; "
                      "PyBullet client for state, no stepSimulation)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "none",
                "notes": "reset(seed) accepts but never reads seed (base.py:382-431), so cap.world.reset.v1's "
                         "seed does not control a trajectory. The reset state and the 10% domain randomization "
                         "draw from numpy's global generator (hover.py:203-228; base.py:251-294), and the "
                         "observation and motor-thrust noise do too (sensors.py:84-134; utils.py:104-107), so "
                         "runs vary; the served environment exposes no seed that controls its reset or step",
            },
            "timestep_ms": 10.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics only: SimplePhysics integrates thrust, gravity and torques with an "
                "explicit Euler step (physics.py:158-182) and never calls PyBullet's stepSimulation, which only "
                "PyBulletPhysics does (physics.py:122-124); contacts, collisions, drag and ground effect are not "
                "modelled, and the ground is only the z >= 0 clip (physics.py:180-182)",
                "actuator fidelity is not claimed: DroneHoverSimpleEnv disables first-order motor dynamics "
                "(hover.py:254-266; agents.py:486-493) and applies an ideal PWM-to-thrust map with an "
                "Ornstein-Uhlenbeck thrust-noise term (agents.py:278-293; utils.py:104-107), so F2 is not claimed",
                "sensor noise is modelled but unseeded: observation_noise defaults to 1 (hover.py:12) and "
                "SensorNoise adds Gaussian and uniform noise plus a gyro bias from numpy's global generator "
                "(sensors.py:84-134); the 10% domain randomization also draws from that generator at reset "
                "(hover.py:13; base.py:251-294)",
                "timestep_ms 10.0 is the nominal TIME_STEP = 1/SIM_FREQ (base.py:98) from sim_freq=100 "
                "(hover.py:263) with aggregate_phy_steps=1 (hover.py:255); domain randomization redraws "
                "self.time_step by +-10% at each reset (base.py:259-265), so the deployed step is not fixed",
                "reset(seed) accepts but does not read seed (base.py:382-431), so no seed via cap.world.reset.v1 "
                "or cap.world.seed.v1 controls this simulator; runs vary (statistical, seed_control none)",
                "no wall-clock pacing: step loops aggregate_phy_steps and returns without sleeping "
                "(base.py:433-475), so realtime_factor 0; the served environment states no wall-clock step "
                "duration",
                "snapshot_restore is false: the served environment defines reset (base.py:382) and step "
                "(base.py:433) and no get_state/set_state; the internal PyBullet saveState/restoreState "
                "(base.py:400-405) is not an MHS snapshot route",
                "reset is partial: base.py:397-431 restores the saved PyBullet state and resets the drone "
                "(agents.py:377-386) and task, but neither the OU thrust-noise state (agents.py:206; "
                "utils.py:98-107) nor the sensor gyro bias (sensors.py:68,130-134) is reset, so noise-process "
                "state carries into the next episode",
                "no F3 validation record: the model is based on the CrazyFlie 2.1 datasheet (README.md:11) and "
                "the README states sim-to-real transfer experiments with a publication (README.md:10-11; "
                "README.md:181-185), but the pinned source contains no quantitative comparison of this environment "
                "with a physical device (no metrics, protocol or evidence); the nominal parameters are the upstream "
                "URDF values (phoenix_drone_simulation/envs/assets/cf21x_sys_eq.urdf:10-17; parsed at "
                "agents.py:226-257) redrawn by the 10% domain randomization (hover.py:13; base.py:251-294)",
                "the fake backend is a separate F0 pure-Python stand-in and was not compared with this simulator",
            ],
        },
    }
