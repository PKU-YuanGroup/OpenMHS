"""OpenMHS driver for gh.farama-foundation/highwayenv: the highway-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``highway-v0`` registers ``HighwayEnv`` (highway_env/__init__.py:46-49); its action
space is ``DiscreteMetaAction`` with five meta-actions and its observation space is a Kinematics Box of shape
(5, 5).  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by 0 to 4,
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated
(R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import highway_env (the environment needs gymnasium, numpy, pandas, pygame-ce and noise), so the
``fake`` backend is the package's own pure Python kinematic stand-in (fake.py): it reproduces the interface of
``HighwayEnv``, the spaces of the default configuration, the five meta-actions, the reward structure and the 40 s
truncation, but it is kinematic (fidelity F0) and does not model the road network or the other vehicles' dynamics.
The class-level ``fidelity`` is that stand-in's contract; ``fidelity_by_backend["sim"]`` publishes the real
environment's contract instead: ``highway_env``'s own modified bicycle and IDM/MOBIL models (not an external physics
engine), the 1/15 s simulation substep inside a 1 s policy step, a scene ``np_random`` seeded by reset (no
determinism claim), full reset and no snapshot/restore.  A backend name that ``backends`` does not list (``sim``) is
served by importing
``env_module = "highway_env"``, whose module body runs ``_register_highway_envs()`` (highway_env/__init__.py:193)
and so registers ``highway-v0`` (:46-49), and then ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native).  The
package's FAQ explains that a ``NameNotFound`` means HighwayEnv was not imported, and that importing it registers
the environments (docs/faq.md:8-17).  The sim path needs the upstream package and its declared dependencies; the
orchestrator's run is recorded in sim.lock.json.

The card lists five entry symbols: this package implements ``HighwayEnv`` (``highway-v0``), the base environment of
the repository; ``ExitEnv``/``ConnectedLaneExitEnv`` (``exit-v0``/``exit-v1``), ``HighwayEnvFast``
(``highway-fast-v0``) and ``IntersectionEnv`` (``intersection-v0``) are the other registered environments of the
clone and are not implemented here.

Every Fact cites a line of the clone at the pinned commit (2a268f348f10f4d1ac83f96bc8a53d2fa50dd3b0).  This package
is model-authored and unreviewed: it is checked on the fake backend only, and nothing here was validated against a
device.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "highway_env/__init__.py"
HIGHWAY = "highway_env/envs/highway_env.py"
ABSTRACT = "highway_env/envs/common/abstract.py"
ACTION = "highway_env/envs/common/action.py"
OBSERVATION = "highway_env/envs/common/observation.py"
KINEMATICS = "highway_env/vehicle/kinematics.py"
BEHAVIOR = "highway_env/vehicle/behavior.py"
OBJECTS = "highway_env/vehicle/objects.py"
GRAPHICS = "highway_env/envs/common/graphics.py"


class HighwayEnv(GymnasiumDriver):
    device_id = "highway"
    env_id = "highway-v0"
    #: Importing the package runs _register_highway_envs() at highway_env/__init__.py:193, which registers highway-v0
    #: in gymnasium's registry at :46-49; the package FAQ says that is why an unimported package makes gym.make fail
    #: with NameNotFound (docs/faq.md:8-17).
    env_module = "highway_env"
    native = "highway_env.envs.highway_env:HighwayEnv"
    #: The fake copies the upstream DiscreteMetaAction space: ACTIONS_ALL (action.py:204) has the five indexes 0 to 4
    #: and DiscreteMetaAction.space returns Discrete(len(self.actions)) (action.py:252-253).  Citing the span makes the
    #: derived action.index bounds upstream_code at the line that states them.
    action_space_ref = f"{ACTION}:204-253"
    backends = {"fake": ".fake:FakeHighwayEnv"}
    display_name = "HighwayEnv highway-v0 (farama-foundation/highwayenv)"
    vendor, model = "Farama Foundation", "highway-v0"
    tags = ["highway", "autonomous-driving", "traffic-simulation", "reinforcement-learning", "simulation",
            "gymnasium"]
    facts = [
        Fact("highway-v0 registers highway_env.envs.highway_env:HighwayEnv", source="upstream_code",
             ref=f"{INIT}:46-49"),
        Fact("Importing highway_env runs _register_highway_envs() at module scope, so the ids exist in "
             "gymnasium's registry only after that import", source="upstream_code", ref=f"{INIT}:193"),
        Fact("The package FAQ says a gymnasium NameNotFound means HighwayEnv was not imported yet, and that "
             "importing it registers the environments", source="vendor_doc", ref="docs/faq.md:8-17"),
        Fact("The action space is DiscreteMetaAction with five meta-actions: 0 LANE_LEFT, 1 IDLE, 2 LANE_RIGHT, "
             "3 FASTER and 4 SLOWER", source="upstream_code", ref=f"{ACTION}:204"),
        Fact("The action space is Discrete(len(actions)), five when both lateral and longitudinal actions are "
             "enabled", source="upstream_code", ref=f"{ACTION}:252-253"),
        Fact("The Kinematics observation has the features presence, x, y, vx and vy and observes five vehicles by "
             "default", source="upstream_code", ref=f"{OBSERVATION}:166-172"),
        Fact("The Kinematics observation space is Box(-inf, inf, shape=(vehicles_count, len(features))), a "
             "(5, 5) array in the default configuration", source="upstream_code", ref=f"{OBSERVATION}:207-213"),
        Fact("The default configuration has 4 lanes, 50 vehicles, 1 controlled vehicle and an episode duration of "
             "40 s", source="upstream_code", ref=f"{HIGHWAY}:35-39"),
        Fact("The simulation runs at 15 Hz and the policy at 1 Hz", source="upstream_code", ref=f"{ABSTRACT}:114-115"),
        Fact("Each policy step adds 1 / policy_frequency to the simulated time", source="upstream_code",
             ref=f"{ABSTRACT}:276"),
        Fact("One policy step runs int(simulation_frequency // policy_frequency) = 15 substeps of "
             "1 / simulation_frequency = 1/15 s each", source="upstream_code", ref=f"{ABSTRACT}:289-309"),
        Fact("Vehicle.step integrates a modified bicycle model with a first-order steering response over dt",
             source="upstream_code", ref=f"{KINEMATICS}:132-155"),
        Fact("IDMVehicle.act applies the MOBIL lane-change policy and the IDM longitudinal acceleration",
             source="upstream_code", ref=f"{BEHAVIOR}:93-137"),
        Fact("Collisions are geometric: handle_collisions sets crashed and an impact offset when vehicle rectangles "
             "intersect; no contact forces are integrated", source="upstream_code", ref=f"{OBJECTS}:95-123"),
        Fact("real_time_rendering defaults to False", source="upstream_code", ref=f"{ABSTRACT}:125"),
        Fact("An open pygame viewer throttles with clock.tick(simulation_frequency) when real_time_rendering is "
             "true", source="upstream_code", ref=f"{GRAPHICS}:174-178"),
        Fact("The episode terminates when the ego vehicle has crashed, or when offroad_terminal is set and the "
             "vehicle is off the road", source="upstream_code", ref=f"{HIGHWAY}:141-147"),
        Fact("The episode is truncated when the simulated time reaches the configured duration",
             source="upstream_code", ref=f"{HIGHWAY}:149-151"),
        Fact("The reward weights are collision_reward -1, right_lane_reward 0.1 and high_speed_reward 0.4, with "
             "reward_speed_range [20, 30] and normalize_reward set", source="upstream_code", ref=f"{HIGHWAY}:42-49"),
        Fact("With normalize_reward the weighted reward is mapped from [collision_reward, high_speed_reward + "
             "right_lane_reward] to [0, 1] and multiplied by the on-road term", source="upstream_code",
             ref=f"{HIGHWAY}:110-120"),
        Fact("Vehicles of the default configuration are created at 25 m/s", source="upstream_code",
             ref=f"{HIGHWAY}:81-86"),
        Fact("The straight road network is built with speed_limit 30 m/s", source="upstream_code",
             ref=f"{HIGHWAY}:61-64"),
        Fact("The environment resets itself in AbstractEnv.__init__", source="upstream_code", ref=f"{ABSTRACT}:91"),
        Fact("reset(seed, options) forwards the seed to gym.Env.reset and rebuilds the spaces and the scene",
             source="upstream_code", ref=f"{ABSTRACT}:234-249"),
        Fact("highway-fast-v0 is the same environment with simulation_frequency 5, 3 lanes, 20 vehicles and a "
             "duration of 30 s", source="upstream_code", ref=f"{HIGHWAY}:162-175"),
        Fact("The repository registers exit-v0 and exit-v1 (ExitEnv and ConnectedLaneExitEnv) before highway-v0",
             source="upstream_code", ref=f"{INIT}:36-43"),
        Fact("The repository registers intersection-v0, intersection-v1 and intersection-v2 around IntersectionEnv",
             source="upstream_code", ref=f"{INIT}:55-67"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (the gate serves this backend).  F0: the stand-in has no dynamics; it reproduces
    #: the interface and the spaces, not the road scene and the vehicle dynamics of the clone.  The real simulator's
    #: contract is ``fidelity_by_backend["sim"]`` and does not inherit these gaps.
    fidelity = {
        # Not the clone's model: the fake is pure Python kinematics (fake.py).  The real engine path is the clone's
        # Vehicle.step and Road.step (highway_env/vehicle/kinematics.py:132-155; highway_env/road/road.py:479-491).
        "engine": "analytic:FakeHighwayEnv (pure Python kinematic stand-in, no road network, IDM/MOBIL or physics engine)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            # The clone's reset(seed) calls gym.Env.reset through super().reset (abstract.py:234), which seeds
            # gymnasium's np_random; the fake reseeds Python's random.Random instead.
            "notes": "The fake's reset(seed) reseeds Python's random.Random. The clone's reset(seed) calls gym.Env.reset "
                     "(abstract.py:234), which seeds gymnasium's np_random, and the road and vehicles draw from it "
                     "(highway_env.py:61-65, :81-98; behavior.py:66-69), so one seed gives different scenes and "
                     "trajectories on the two",
        },
        # One fake tick advances one policy step of 1 s; the clone's simulation substep is 1/15 s
        # (abstract.py:114-115, :276, :289-309).
        "timestep_ms": 1000.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no vehicle dynamics: the fake is kinematic (F0), the ego vehicle keeps its speed for one policy step "
            "and the other vehicles drift at fixed speeds; the clone integrates its modified bicycle model over 15 "
            "simulation substeps per policy step (kinematics.py:132-155; abstract.py:289-309)",
            "no road network or lane geometry: a lane is an index 0 to 3, a collision is a distance check on the "
            "target lane when the ego changes lane, and the (5, 5) Kinematics observation is a flat 25-number "
            "stand-in (observation.py:166-172, 207-213; objects.py:95-123)",
            "the reward applies the default weights to the stand-in's speed and lane (highway_env.py:42-49) but "
            "the values of any particular episode are not the clone's",
            "the fake returns the Kinematics observation as a flat 25-number list, the clone returns a (5, 5) "
            "float32 numpy array",
            "no rendering, no pygame viewer, no record-video wrapper and no manual control",
            "one tick is one policy step: it advances the simulated time by 1 s (policy_frequency 1 Hz), not by "
            "the clone's 1/15 s simulation substep (abstract.py:114-115, :276, :289-309)",
            "the fake seeds Python's random.Random; the clone's reset(seed) seeds gymnasium's np_random "
            "(abstract.py:234) and the scene draws from it (highway_env.py:61-65, :81-98), so one seed gives "
            "different scenes and trajectories on the two",
            "no physical vehicle is modelled and the fake was not compared with the upstream environment: F3 is not "
            "claimed",
        ],
    }
    #: The REAL simulator's contract, for the environment that gymnasium.make("highway-v0") opens.  Each value is the
    #: upstream line that states it at the pinned commit; a value the clone does not state is named in ``gaps``.
    #: ``engine``: the clone steps its own code, not an external physics engine.  Vehicle.step is the modified bicycle
    #: model (highway_env/vehicle/kinematics.py:14-20 and :132-155), IDMVehicle.act the IDM/MOBIL behaviour
    #: (highway_env/vehicle/behavior.py:12-18 and :93-137), and Road.step walks the vehicles and checks collisions
    #: (highway_env/road/road.py:474-491).
    #: ``fidelity_level`` F0: kinematic/analytic motion with geometric collision checks, no rigid-body dynamics or
    #: contact forces (objects.py:95-123), so F1 is not claimed; no actuator, sensor or noise model, so F2 is not.
    #: ``determinism`` none/parameter: reset(seed) forwards the seed to gym.Env.reset (abstract.py:234), the road is
    #: built with that np_random (highway_env.py:61-65) and the scene draws from road.np_random
    #: (highway_env/vehicle/kinematics.py:76-104; behavior.py:66-69).  The reset also samples info["action"] from
    #: the action space's separate, unseeded generator (abstract.py:248; action.py:252-253), and the served bridge's
    #: state hash counts an episode that increments on every reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,
    #: :1862), so no whole-path hash equality is claimed: kind none, seed control parameter.
    #: ``timestep_ms``: the 1/15 s simulation substep (abstract.py:114, :289-309); one cap.world.step.v1 tick is one
    #: policy step of 1 s = 15 substeps (abstract.py:276, :291-309), named in ``gaps``.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: step/_simulate never sleep (abstract.py:276-309), and
    #: real_time_rendering is False by default; only an open pygame viewer is throttled (abstract.py:125;
    #: highway_env/envs/common/graphics.py:174-178).
    #: ``reset`` full: reset clears time/steps/done and rebuilds the road and vehicles (abstract.py:234-251;
    #: highway_env.py:55-57).  ``snapshot_restore`` False: the clone defines no get_state/set_state; its lifecycle is
    #: reset (abstract.py:234), step (:261) and close (:348).
    fidelity_by_backend = {
        "sim": {
            "engine": ("highway_env:Vehicle.step (modified bicycle kinematics and Road.step; IDM/MOBIL behaviour; "
                       "no external physics engine)"),
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gym.Env.reset through super().reset (abstract.py:234), which seeds "
                         "gymnasium's np_random; the road is built with that generator (highway_env.py:61-65) and "
                         "the scene draws from road.np_random (kinematics.py:76-104; behavior.py:66-69), so a "
                         "seeded native scene repeats. reset also samples info['action'] from the action space's "
                         "separate, unseeded generator (abstract.py:248; action.py:252-253), and the served bridge's "
                         "state hash includes an episode counter that increments on every reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive resets of one "
                         "endpoint with the same seed do not produce identical state hashes. No whole-path replay "
                         "comparison was run, and the clone states no determinism guarantee. "
                         "cap.world.seed.v1 stores the seed for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436), so seed_control is parameter, but "
                         "determinism kind is none, not seeded.",
            },
            "timestep_ms": 1000.0 / 15.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of rigid-body dynamics and contact forces: vehicles follow the clone's modified bicycle "
                "model (kinematics.py:132-155) and IDM/MOBIL policies (behavior.py:93-137); collisions are "
                "rectangular-geometry checks that set crashed/impact (objects.py:95-123), so F1 is not claimed",
                "no actuator, sensor or noise model: actions are the five DiscreteMetaAction meta-actions "
                "(action.py:199-253) mapped to target speed and lane by the controlled vehicle "
                "(controller.py:89-133), and observations are ground-truth Kinematics features "
                "(observation.py:163-213), so F2 is not claimed",
                "timestep_ms 1000/15 = 66.666... ms is the 1/simulation_frequency simulation substep "
                "(abstract.py:114, :289-309); one cap.world.step.v1 tick is one policy step of 1 s = 15 substeps "
                "(abstract.py:276, :291-309), so ticks are policy steps, not physics substeps",
                "no wall-clock pacing: step and _simulate never sleep (abstract.py:276-309); real_time_rendering is "
                "False by default (abstract.py:125) and only throttles an open pygame viewer (graphics.py:174-178), "
                "so realtime_factor is 0 and the clock is lockstep",
                "snapshot_restore is false: the clone defines no get_state/set_state and the lifecycle is reset "
                "(abstract.py:234), step (:261) and close (:348); the clone states no snapshot or restore API",
                "no determinism claim: the clone states no determinism guarantee; reset(seed) seeds the "
                "environment's np_random and the scene draws from it "
                "(abstract.py:234; highway_env.py:61-65; kinematics.py:76-104; behavior.py:66-69), but the reset "
                "also samples info['action'] from the action space's unseeded generator (abstract.py:248; "
                "action.py:252-253) and the bridge state hash includes an episode counter that increments on every "
                "reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive resets of one endpoint "
                "with the same seed do not produce identical state hashes; no replay comparison was run",
                "no physical vehicle is modelled and no measured vehicle was compared: F3 is not claimed",
            ],
        },
    }
