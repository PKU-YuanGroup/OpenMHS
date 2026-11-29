"""OpenMHS driver for gh.openquadruped/spot_mini_mini: the SpotMicroEnv-v0 PyBullet quadruped environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
``cap.world.*`` contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with
``action.values`` bounded by the twelve-motor ``Box(-1, 1)`` action space (``spotmicro/spot_gym_env.py:280-282``),
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The observation is the
sixteen-value vector of ``Spot.GetObservation`` when contacts are enabled: roll, pitch, angular rate xyz, linear
acceleration xyz, four leg phases and four foot contacts (``spotmicro/spot.py:688-703``).  The device is simulated
(R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The card lists three entry symbols; this package serves the first one, ``spotmicro.spot_gym_env:spotGymEnv``, which
registers ``SpotMicroEnv-v0`` (``spotmicro/spot_gym_env.py:47-51``).  The Bezier variant is a subclass that drives the
motors from its own state machine and ignores the passed action, and the Minitaur environment belongs to a separate
``mini_bullet`` package.

The ``fake`` backend is this package's pure Python stand-in (fake.py) and does not import the clone.  A backend name
that ``backends`` does not list (``sim``) is served by ``gym.make("SpotMicroEnv-v0", render=False)`` after the bridge
imports ``env_module`` (GymnasiumDriver.open_native).  ``spotmicro.spot_gym_env`` is that module: its body imports
``gym.envs.registration.register`` and calls it for ``SpotMicroEnv-v0`` (``spotmicro/spot_gym_env.py:24``,
``:47-51``).  ``render=False`` selects ``BulletClient()`` with no connection mode instead of the GUI client
(``:103``, ``:264-268``).  The clone has no setup.py; the sim run puts the pinned tree on ``PYTHONPATH`` and installs
the legacy ``gym``, PyBullet and ``pkg_resources`` that module imports.  That sim path was not run in this workspace.

``fidelity`` is the fake backend's contract (F0: a pure Python kinematic stand-in, no PyBullet).
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1: PyBullet rigid-body dynamics with contacts)
and does not inherit the fake's gaps.  Every value of the sim contract cites a line of the clone at the pinned commit
(c7e4905be176c63fa0e68a09c177b937e916fa60) in a comment; a value the source does not state is called out in ``gaps``.
This package is model-authored and unreviewed: the acceptance gate checks the fake backend.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "spotmicro/spot_gym_env.py"
SPOT = "spotmicro/spot.py"
RANDOMIZER = "spotmicro/spot_env_randomizer.py"
DATA = "spotmicro/util/pybullet_data/__init__.py"
CLIENT = "spotmicro/util/bullet_client.py"


class SpotMicro(GymnasiumDriver):
    device_id = "spot-micro"
    env_id = "SpotMicroEnv-v0"
    #: spotmicro/spot_gym_env.py:24 imports register and :47-51 call it at module scope.  The bridge imports this
    #: module before gym.make only when it builds the environment itself; the fake entry is built directly.
    env_module = "spotmicro.spot_gym_env"
    native = "spotmicro.spot_gym_env:spotGymEnv"
    backends = {"fake": ".fake:FakeSpotGymEnv"}
    #: render defaults to True and opens BulletClient(connection_mode=pybullet.GUI) (spot_gym_env.py:103, :264-266).
    #: False builds BulletClient() with no connection mode (:267-268).
    env_kwargs = {"render": False}
    mode, risk = "simulated", "R0"
    display_name = "openquadruped spot_mini_mini SpotMicroEnv-v0 (PyBullet quadruped)"
    vendor, model = "openquadruped", "SpotMicroEnv-v0"
    tags = ["spot", "quadruped", "robot", "locomotion", "pybullet", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("SpotMicroEnv-v0 is registered with entry point spotmicro.spot_gym_env:spotGymEnv and "
             "max_episode_steps 1000", source="upstream_code", ref=f"{ENV}:47-51"),
        Fact("The register call is at module scope, so importing spotmicro.spot_gym_env registers SpotMicroEnv-v0",
             source="upstream_code", ref=f"{ENV}:47-51"),
        Fact("spot_gym_env imports register from gym.envs.registration", source="upstream_code", ref=f"{ENV}:24"),
        Fact("spot_gym_env imports pybullet, pybullet_data and pybullet_utils.bullet_client",
             source="upstream_code", ref=f"{ENV}:17-23"),
        Fact("spot_gym_env imports parse_version from pkg_resources", source="upstream_code", ref=f"{ENV}:21"),
        Fact("The class body compares gym.__version__ with 0.9.6 and keeps the new method names at or above that "
             "version", source="upstream_code", ref=f"{ENV}:705"),
        Fact("The constructor default render is True", source="upstream_code", ref=f"{ENV}:103"),
        Fact("render True builds BulletClient with connection_mode pybullet.GUI, and render False builds "
             "BulletClient with no connection mode", source="upstream_code", ref=f"{ENV}:264-268"),
        Fact("The vendored BulletClient treats a missing connection mode as SHARED_MEMORY and then DIRECT",
             source="upstream_code", ref=f"{CLIENT}:25-31"),
        Fact("The urdf_root default is pybullet_data.getDataPath()", source="upstream_code", ref=f"{ENV}:85"),
        Fact("reset loads plane.urdf from urdf_root", source="upstream_code", ref=f"{ENV}:319-320"),
        Fact("Spot.Reset loads assets/urdf/spot.urdf from spotmicro.util.pybullet_data.getDataPath()",
             source="upstream_code", ref=f"{SPOT}:375-376"),
        Fact("The vendored getDataPath returns the directory of spotmicro.util.pybullet_data",
             source="upstream_code", ref=f"{DATA}:3-6"),
        Fact("docs/requirements.txt pins pybullet==2.6.4, numpy==1.18.4 and gym==0.17.2",
             source="vendor_doc", ref="docs/requirements.txt:1-3"),
        Fact("spotGymEnv simulates the locomotion of a quadruped robot; its docstring says the action space is the "
             "desired motor angle for each motor", source="upstream_code", ref=f"{ENV}:62-69"),
        Fact("NUM_MOTORS is 12", source="upstream_code", ref=f"{ENV}:31"),
        Fact("The action bound _action_bound is 1", source="upstream_code", ref=f"{ENV}:240"),
        Fact("The action space is spaces.Box(-action_high, action_high) with action_high made of _action_bound for "
             "action_dim = NUM_MOTORS", source="upstream_code", ref=f"{ENV}:280-282"),
        Fact("The observation bounds come from Spot.GetObservationUpperBound() plus OBSERVATION_EPS and "
             "GetObservationLowerBound() minus OBSERVATION_EPS", source="upstream_code", ref=f"{ENV}:276-279"),
        Fact("The observation upper bound is 2*pi for roll and pitch, infinity for the three angular rates and three "
             "linear accelerations, 2.0 for the four leg phases and 1.0 for the four contacts",
             source="upstream_code", ref=f"{SPOT}:590-597"),
        Fact("The observation lower bound is minus the upper bound", source="upstream_code", ref=f"{SPOT}:600-602"),
        Fact("GetObservation appends roll, pitch, the angular twist xyz, the linear acceleration xyz, the leg phases "
             "and, when contacts are enabled, the four foot contacts", source="upstream_code", ref=f"{SPOT}:688-703"),
        Fact("The contacts constructor option defaults to True", source="upstream_code", ref=f"{ENV}:118"),
        Fact("is_fallen returns true when the dot product of the world up direction and the base's local up "
             "direction is below 0.55", source="upstream_code", ref=f"{ENV}:536-551"),
        Fact("_termination returns is_fallen() or whether the base distance exceeds _distance_limit",
             source="upstream_code", ref=f"{ENV}:553-556"),
        Fact("distance_limit defaults to float('inf')", source="upstream_code", ref=f"{ENV}:87"),
        Fact("The simulation time step is 0.01 s and the control period is _time_step * _action_repeat",
             source="upstream_code", ref=f"{ENV}:198-211"),
        Fact("action_repeat defaults to 1, and pd_control_enabled and accurate_motor_model_enabled default to False",
             source="upstream_code", ref=f"{ENV}:91-105"),
        Fact("seed calls gym.utils.seeding.np_random and returns [seed]", source="upstream_code", ref=f"{ENV}:382-384"),
        Fact("step returns a numpy observation, the reward, done and an empty info dictionary",
             source="upstream_code", ref=f"{ENV}:440"),
        Fact("env_randomizer defaults to a SpotEnvRandomizer instance", source="upstream_code", ref=f"{ENV}:107"),
        Fact("SpotEnvRandomizer seeds numpy's global generator with 0 in its constructor",
             source="upstream_code", ref=f"{RANDOMIZER}:37"),
        Fact("The constructor creates a pybullet_utils BulletClient, so the environment runs on PyBullet",
             source="upstream_code", ref=f"{ENV}:264-268"),
        Fact("The environment metadata declares the human and rgb_array render modes and 50 video frames per second",
             source="upstream_code", ref=f"{ENV}:72-75"),
    ]
    safe_state = ("the simulated spot world stops advancing: after an e-stop every step and reset is refused and the "
                  "last observation stays readable until mhs.safety.reset clears the latch; there is no hardware to "
                  "stop")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: ``fake.py`` is a pure Python kinematic stand-in: it integrates a placeholder tilt, gait phase and acceleration
    #: and never calls PyBullet's stepSimulation (the real step is spotmicro/spot.py:821-826), so its level is F0.
    #: The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeSpotGymEnv (placeholder kinematic integration, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's Python random.Random, and cap.world.seed.v1 stores the seed for "
                     "the next reset; that generator draws the placeholder initial tilt and gait phase "
                     "(fake.py:95-116), so the fake repeats for one seed. "
                     "Upstream seed(seed) calls gym.utils.seeding.np_random (spotmicro/spot_gym_env.py:382-384), but "
                     "the randomizer draws from numpy's global generator (spotmicro/spot_env_randomizer.py:37, "
                     ":42-81), so the same seed does not repeat the simulator's trajectory",
        },
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure Python kinematic stand-in with placeholder tilt, gait-phase, "
            "acceleration and reward values; it never calls PyBullet's stepSimulation (the real step is "
            "spotmicro/spot.py:821-826) and models no rigid bodies, contacts, gravity, motor model or actuator "
            "fidelity",
            "timestep_ms 10.0 copies the upstream _time_step 0.01 s (spotmicro/spot_gym_env.py:198) as a placeholder "
            "step; the fake integrates no physics at that timestep",
            "the fake models no friction, self-collision, terrain or height field, observation history, sensor noise, "
            "control or observation latency; upstream SpotEnvRandomizer randomizes mass, inertia, foot friction, "
            "battery voltage and motor damping at every reset (spotmicro/spot_env_randomizer.py:42-81)",
            "the fake reset returns (observation, info) and its step returns a five-tuple with the registered "
            "1000-step limit applied by the fake; upstream reset returns the observation only and step returns a "
            "four-tuple, and gym.make adds the TimeLimit wrapper (spotmicro/spot_gym_env.py:47-51, :380, :440)",
            "the fake seeds Python's random.Random; upstream seed(seed) seeds gym.utils.seeding.np_random "
            "(spotmicro/spot_gym_env.py:382-384) while the default SpotEnvRandomizer draws from numpy's global "
            "generator (spotmicro/spot_env_randomizer.py:37), so the same seed gives different trajectories",
            "no rendering, camera adjustment or GUI pacing is modelled; realtime_factor 0 and ticks advance "
            "simulated time by timestep_ms only",
            "no physical device is modelled and the fake was never validated against one",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  The ``sim`` backend is ``gym.make("SpotMicroEnv-v0", render=False)``: the registration is at
    #: spotmicro/spot_gym_env.py:47-51 and the constructor builds a pybullet_utils BulletClient at :264-268, whose
    #: missing connection mode tries SHARED_MEMORY and then DIRECT (spotmicro/util/bullet_client.py:25-31).
    #: * engine ``pybullet``: the module imports pybullet and pybullet_utils.bullet_client
    #:   (spotmicro/spot_gym_env.py:17-23), the constructor creates the client (:264-268), and every Spot.Step calls
    #:   stepSimulation (spotmicro/spot.py:824).
    #: * fidelity_level F1: PyBullet rigid-body dynamics with gravity, a ground plane, self-collision and contacts;
    #:   the motors are PyBullet's default position controller, not an actuator or sensor model, so F2 is not
    #:   claimed (spotmicro/spot_gym_env.py:89, :91, :93, :327, :339; spotmicro/spot.py:441-457).
    #: * determinism statistical: seed(seed) seeds gym.utils.seeding.np_random only
    #:   (spotmicro/spot_gym_env.py:382-384) and the constructor's reset passes it to Spot (:353), but the served path
    #:   never draws from it (Spot stores it at spotmicro/spot.py:228 and _AddSensorNoise is a no-op at :1080-1085).
    #:   Every reset calls SpotEnvRandomizer.randomize_env, which draws base and leg mass, battery voltage, motor
    #:   damping and foot friction from numpy's global generator, seeded once with 0 in the default randomizer's
    #:   constructor (spotmicro/spot_gym_env.py:107, :359-360; spotmicro/spot_env_randomizer.py:37, :42-81) and not
    #:   reseeded from the environment seed; the served defaults disable the accurate motor model (:91, :93), so the
    #:   battery-voltage and damping setters are no-ops (spotmicro/spot.py:1030-1036) and only the mass and
    #:   foot-friction draws affect the simulation, so a seed does not repeat a trajectory.
    #: * timestep_ms 10.0: _time_step is 0.01 s (spotmicro/spot_gym_env.py:198), set with setTimeStep (:318), and
    #:   action_repeat defaults to 1 (:105) so the control period is 0.01 s (:211); Spot.Step runs stepSimulation
    #:   once per action_repeat (spotmicro/spot.py:821-826).
    #: * realtime_factor 0 and clock lockstep: the only sleep is the GUI branch in step, and the served render=False
    #:   path skips it (spotmicro/spot_gym_env.py:416-423); the served reset passes default_motor_angles=None
    #:   (:355-357), so the reset-motion loop (spotmicro/spot.py:409-419) is skipped and only step calls
    #:   stepSimulation (:824).
    #: * reset partial: the served reset snaps the robot to its initial pose, zeroes its base and joint velocities,
    #:   clears the observation history and resets the episode counters (spotmicro/spot_gym_env.py:355-360, :372-380;
    #:   spotmicro/spot.py:390-408), but hard_reset defaults to False (:101, :285), so later resets do not call
    #:   resetSimulation, and Spot.Reset leaves prev_lin_twist, prev_ang_twist and prev_lin_acc from the previous
    #:   episode (spotmicro/spot.py:198-200), so the first observation's linear acceleration depends on it (see gaps).
    #: * snapshot_restore false: spotGymEnv defines reset, seed, step and render
    #:   (spotmicro/spot_gym_env.py:301, :382, :396, :442) and no get_state or set_state; this driver declares no
    #:   checkpoint_by_backend profile, so the bridge's snapshot_supported is false
    #:   (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "seed(seed) calls gym.utils.seeding.np_random and returns [seed] "
                         "(spotmicro/spot_gym_env.py:382-384), and the constructor's reset passes that np_random to "
                         "Spot (spotmicro/spot_gym_env.py:353); the served path never draws from it: Spot stores it "
                         "(spotmicro/spot.py:228) and _AddSensorNoise returns the observation unchanged "
                         "(spotmicro/spot.py:1080-1085), while SENSOR_NOISE_STDDEV is five zeros (spotmicro/spot.py:87). "
                         "Every reset calls SpotEnvRandomizer.randomize_env (spotmicro/spot_gym_env.py:359-360), which "
                         "draws base and leg mass, battery voltage, motor damping and foot friction from numpy's global "
                         "generator (spotmicro/spot_env_randomizer.py:42-81); the served defaults disable the accurate "
                         "motor model (spotmicro/spot_gym_env.py:93), so the battery-voltage and damping setters are "
                         "no-ops (spotmicro/spot.py:1030-1036) and only the mass and foot-friction draws affect the "
                         "simulation. That generator is seeded once with 0 in the default randomizer's constructor "
                         "(spotmicro/spot_gym_env.py:107; spotmicro/spot_env_randomizer.py:37) and is not reseeded "
                         "from the environment seed, so a seed does not repeat a trajectory and successive resets "
                         "draw new mass and foot-friction values; no seeded or exact replay is claimed",
            },
            "timestep_ms": 10.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts, not F2: Spot.Step calls PyBullet's stepSimulation "
                "(spotmicro/spot.py:824) on spot.urdf (spotmicro/spot.py:375-376) with gravity -9.81 "
                "(spotmicro/spot_gym_env.py:327), self-collision enabled (spotmicro/spot_gym_env.py:89, :339) and the "
                "plane (spotmicro/spot_gym_env.py:319-320). The motors use PyBullet's default position controller "
                "(spotmicro/spot.py:441-457) because pd_control_enabled and accurate_motor_model_enabled default to "
                "False (spotmicro/spot_gym_env.py:91, :93); no actuator or motor model is claimed",
                "no sensor, actuator or process noise is modelled: SENSOR_NOISE_STDDEV is five zeros "
                "(spotmicro/spot.py:87), observation_noise_stdev defaults to it (spotmicro/spot_gym_env.py:88) and "
                "Spot._AddSensorNoise returns the observation unchanged (spotmicro/spot.py:1080-1085)",
                "SpotEnvRandomizer draws base and leg mass, battery voltage, motor damping and foot friction at "
                "every reset (spotmicro/spot_gym_env.py:359-360; spotmicro/spot_env_randomizer.py:42-81). It draws "
                "from numpy's global generator, seeded 0 when the default instance is constructed "
                "(spotmicro/spot_env_randomizer.py:37), not from the environment seed, so the mass and foot-friction "
                "values change between resets and a seed does not control them; the served accurate_motor_model_enabled "
                "default is False (spotmicro/spot_gym_env.py:93), so the battery-voltage and damping setters do "
                "nothing (spotmicro/spot.py:1030-1036)",
                "reset is partial: hard_reset defaults to False (spotmicro/spot_gym_env.py:101) and is assigned only "
                "after the constructor's initial reset (spotmicro/spot_gym_env.py:254, :285), so later resets never "
                "call resetSimulation; they snap the robot to its initial pose, zero its base and joint velocities, "
                "clear the observation history and reset the episode counters (spotmicro/spot_gym_env.py:355-360, "
                ":372-380; spotmicro/spot.py:390-408), but Spot.Reset leaves the previous episode's prev_lin_twist, "
                "prev_ang_twist and prev_lin_acc (spotmicro/spot.py:198-200) in place, so the first observation's "
                "linear acceleration depends on the last episode, and the randomizer redraws mass and foot-friction "
                "values rather than restoring them",
                "snapshot_restore is false: spotGymEnv defines reset, seed, step and render "
                "(spotmicro/spot_gym_env.py:301, :382, :396, :442) but no get_state or set_state, and no checkpoint "
                "profile is declared",
                "no wall-clock pacing: the served render=False path selects BulletClient with no connection mode, "
                "which tries SHARED_MEMORY and then DIRECT (spotmicro/spot_gym_env.py:264-268; "
                "spotmicro/util/bullet_client.py:25-31); there is no GUI camera, and step sleeps only in the "
                "rendering branch (spotmicro/spot_gym_env.py:416-423). The served reset passes "
                "default_motor_angles=None (:355-357), so the reset-motion loop (spotmicro/spot.py:409-419) is "
                "skipped; only step calls stepSimulation (spotmicro/spot.py:821-826), so realtime_factor 0 and "
                "clock lockstep",
                "the source states no wall-clock duration for one step or for reset; no duration is claimed",
                "height_field defaults to False (spotmicro/spot_gym_env.py:115) and AutoStepper defaults to False "
                "(:117), so no terrain or open-loop gait state machine is part of the served deployment",
                "no physical device was compared with the simulator: F3 is not claimed and no validation record "
                "exists",
            ],
        },
    }
