"""OpenMHS driver for gh.suhrudhsarathy/drone_sim: the SimpleDroneEnv legacy Gym quadcopter simulator.

A GymnasiumDriver is configuration only: the family bridge derives ``cap.world.step.v1`` (``{ticks, action}`` with
the action ``{values: [w1, w2, w3, w4]}`` bounded by the environment's ``Box(0, 1, (4,))``), ``cap.world.reset.v1``
(``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment's spaces.  The environment is a
legacy Gym environment (``gym.Env``; its ``step`` returns the four-value tuple and its ``reset`` takes no seed), which
the bridge serves through the same ``cap.world.*`` classes.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The upstream environment is not registered with ``gym.make``: the clone has no ``register`` call, and
``drone_sim/gym/test.py:5`` constructs ``SimpleDroneEnv()`` directly.  The ``fake`` backend is the package's own
pure-Python re-implementation (fake.py) and does not import the clone.  The ``sim`` backend is ``_build_sim_env``,
which imports ``drone_sim.gym.simple_drone_env:SimpleDroneEnv`` and constructs it the same way.  The ``native``
class is the card's entry symbol; gate G7 checks the fake against it.

The class-level ``fidelity`` is the FAKE backend's contract (F0: a pure-Python stand-in that re-implements the
equations but never calls the upstream ``Drone.step``/``Drone.update``).  ``fidelity_by_backend["sim"]`` is the
real simulator's complete contract (F1: the clone's own numpy rigid-body update ``drone_sim.sim.drone:Drone.update``
called from ``SimpleDroneEnv.step``).  Every constant and rule cites a line of the clone at the pinned commit
(1a324f178a5719676bdb0caaa2a2d545a7158fdd).  This package is model-authored and unreviewed.  The sim factory was
not executed in this session and no physical device was compared.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "drone_sim/gym/simple_drone_env.py"
DRONE = "drone_sim/sim/drone.py"
PARAMS = "drone_sim/sim/parameters.py"


def _build_sim_env(**_options):
    """Build the upstream ``SimpleDroneEnv`` for the ``sim`` backend.

    The clone never calls ``gym.register``.  ``drone_sim/gym/test.py:5`` constructs ``SimpleDroneEnv()`` with the
    constructor default ``goal_position=[0, 5, 5]`` (``simple_drone_env.py:14``).  ``__init__`` also builds a
    matplotlib ``Graphics`` figure (``simple_drone_env.py:24``, ``visualiser.py:12-14``) before any ``render``
    call.  The import stays inside the factory so the fake backend does not load gym, numpy or matplotlib.  The
    returned object is the upstream instance; nothing on it is wrapped, patched or replaced.
    """
    from drone_sim.gym.simple_drone_env import SimpleDroneEnv

    return SimpleDroneEnv()


class SimpleDrone(GymnasiumDriver):
    device_id = "drone-sim"
    native = "drone_sim.gym.simple_drone_env:SimpleDroneEnv"
    # `fake` is this package's stand-in.  `sim` constructs SimpleDroneEnv (simple_drone_env.py:11, test.py:5)
    # through `_build_sim_env`.  The sim entry is a callable, so the lock's string entry (`fake` only) still
    # describes the package's declared string backend and G2 compares a lock only when every entry is a string.
    backends = {"fake": ".fake:FakeSimpleDroneEnv", "sim": _build_sim_env}
    # The upstream states the action bounds at simple_drone_env.py:35.  The fake copies that Box(0, 1, (4,)), so the
    # step bounds are upstream_code with that ref instead of the fake's action space (driver-authoring.md section 5).
    action_space_ref = f"{ENV}:35"
    display_name = "drone_sim SimpleDroneEnv (legacy Gym quadcopter)"
    vendor, model = "Suhrudh Sarathy", "SimpleDroneEnv"
    tags = ["drone", "quadcopter", "rigid-body", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The environment class SimpleDroneEnv subclasses gym.Env", source="upstream_code", ref=f"{ENV}:11"),
        Fact("The gym test constructs SimpleDroneEnv() with no arguments", source="upstream_code",
             ref="drone_sim/gym/test.py:5"),
        Fact("SimpleDroneEnv.__init__ constructs a Graphics object and adds the drone to it", source="upstream_code",
             ref=f"{ENV}:24-25"),
        Fact("The action space is a Box of four float32 values in [0, 1]", source="upstream_code", ref=f"{ENV}:35"),
        Fact("The observation space is a Box of shape (3, 3) whose low and high are both -inf", source="upstream_code",
             ref=f"{ENV}:30-36"),
        Fact("The environment constructs Drone(0, 0, 2, enable_death=False) and sets init_position to [0, 0, 2]",
             source="upstream_code", ref=f"{ENV}:19-28"),
        Fact("The environment stores the module constant NULL_ROT and step multiplies the action by it before "
             "Drone.step", source="upstream_code", ref=f"{ENV}:40-46"),
        Fact("NULL_ROT = 620.2943", source="upstream_code", ref=f"{PARAMS}:15"),
        Fact("Drone.step maps four values to w1 = v0, w2 = -v1, w3 = v2, w4 = -v3 and then calls update",
             source="upstream_code", ref=f"{DRONE}:117-122"),
        Fact("The observation has three rows: [x, y, z], [ax, ay, az] and [p, q, r]", source="upstream_code",
             ref=f"{ENV}:50-56"),
        Fact("The reward is 1 - dist(current, init_position) / dist(goal_position, init_position)",
             source="upstream_code", ref=f"{ENV}:58-62"),
        Fact("A roll or pitch beyond 60 degrees or a z below 0 sets done, resets the drone and subtracts 5 from the "
             "reward; a distance below 0.01 from init_position sets done and adds 10", source="upstream_code",
             ref=f"{ENV}:64-78"),
        Fact("Step returns (observation, reward, done, info), the legacy four-value API", source="upstream_code",
             ref=f"{ENV}:84"),
        Fact("Reset takes no seed and no options; it calls Drone.__reset__ and returns the observation",
             source="upstream_code", ref=f"{ENV}:86-97"),
        Fact("Drone.__reset__ restores the position (0, 0, 0.5) and zeroes the angles, velocities and p, q, r",
             source="upstream_code", ref=f"{DRONE}:101-115"),
        Fact("The simulation advances by a fixed step DT = 0.004 between updates", source="upstream_code",
             ref=f"{PARAMS}:4"),
        Fact("The drone parameters are mass 0.468, K = 2.980e-6, B = 1.140e-7, L = 0.225 and G = 9.8",
             source="upstream_code", ref=f"{PARAMS}:8-13"),
        Fact("The inertia is IXX = IYY = 4.856e-3 and IZZ = 8.801e-3", source="upstream_code",
             ref=f"{PARAMS}:18-20"),
        Fact("The drag coefficients are AX = AY = AZ = 0.25", source="upstream_code", ref=f"{PARAMS}:23-25"),
        Fact("Thrust is K times the sum of the four squared rotor speeds along body z", source="upstream_code",
             ref=f"{DRONE}:163-169"),
        Fact("The torque is [L*K*(w1^2-w3^2), L*K*(w2^2-w4^2), B*(w1^2-w2^2+w3^2-w4^2)]", source="upstream_code",
             ref=f"{DRONE}:171-177"),
        Fact("Acceleration is gravity plus (1/mass) times the rotated thrust plus (1/mass) times the drag force",
             source="upstream_code", ref=f"{DRONE}:183-185"),
        Fact("p, q and r are overwritten with the angular acceleration from the inertia and the torque",
             source="upstream_code", ref=f"{DRONE}:187-197"),
        Fact("update integrates with Euler steps: angle += angular velocity*DT, velocity += acceleration*DT and "
             "position += the updated velocity*DT", source="upstream_code", ref=f"{DRONE}:209-228"),
        Fact("normalise_theta keeps an angle in the -pi to pi range", source="upstream_code", ref=f"{DRONE}:231-241"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    fidelity_level = "F0"
    #: The FAKE backend's contract (spec 05-fidelity section 2.3, F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  fake.py re-implements the equations in pure Python and never calls the upstream step
    #: ``Drone.step`` (drone_sim/sim/drone.py:117-122) or ``Drone.update`` (drone_sim/sim/drone.py:199-228), so it
    #: is an F0 stand-in, not the simulator.  The real simulator's complete contract is ``fidelity_by_backend``.
    fidelity = {
        # Not the upstream step.  The real step is the clone's own numpy rigid-body update Drone.update
        # (drone_sim/sim/drone.py:199-228), called from Drone.step (:117-122) and SimpleDroneEnv.step (:42-46).
        "engine": "analytic:FakeSimpleDroneEnv (pure-Python reimplementation; not the upstream Drone.update step)",
        # F0: the fake re-implements the equations itself and never runs the upstream numpy step.
        "fidelity_level": "F0",
        "determinism": {
            # The clone has no seeding code: reset takes no seed and restores the same fixed state
            # (simple_drone_env.py:86-97; drone.py:101-115), and the served environment attaches no sensor
            # (simple_drone_env.py:19-25), so the fake is a deterministic fixed sequence.  The bridge records a
            # seed, but the upstream reset ignores it.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake has no randomness: its reset restores the upstream fixed state "
                     "(simple_drone_env.py:86-88; drone.py:101-115) and its step is the same arithmetic on the same "
                     "inputs. The bridge records a seed, but the upstream reset takes no seed and ignores it, so it "
                     "does not change the trajectory. The fake uses Python floats and nested lists instead of the "
                     "upstream numpy arrays, so it is deterministic but was not compared with an upstream run",
        },
        # 4 ms copies the upstream DT = 0.004 (drone_sim/sim/parameters.py:4); the fake advances that fixed step.
        "timestep_ms": 4.0,
        # Neither backend paces to the wall clock: SimpleDroneEnv.step calls Drone.step once and returns
        # (simple_drone_env.py:42-46 and :84); PLT_PAUSE is only a plotting pause (parameters.py:56).
        "realtime_factor": 0,
        # Only step advances the state (simple_drone_env.py:42-46 and :84); there is no background clock.
        "clock": "lockstep",
        # Partial: SimpleDroneEnv.reset calls Drone.__reset__ (simple_drone_env.py:86-88), which restores position,
        # angles, velocities and p, q, r but leaves acceleration and rotor speeds (drone.py:101-115); reset returns
        # the acceleration row unchanged (simple_drone_env.py:89-95).
        "reset": "partial",
        # The clone exposes reset, step, render and dist (simple_drone_env.py:86-108) and no get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of the upstream's own dynamics step: the fake re-implements the equations in pure Python and "
            "never calls drone_sim.sim.drone.Drone.update (drone.py:199-228) or Drone.step (drone.py:117-122); it is "
            "an F0 stand-in, its integration can diverge from the upstream numpy step, and it was not compared with "
            "an upstream run",
            "the fake uses Python floats and nested lists, not the upstream's numpy arrays; observations are lists "
            "rather than the upstream np.array (simple_drone_env.py:50-56)",
            "the fake does not render: upstream render() calls the matplotlib Graphics window "
            "(simple_drone_env.py:99-101; visualiser.py:12-14)",
            "no contact, ground or obstacle model, in the fake or upstream: a z below 0 or a tilt beyond 60 degrees "
            "simply resets the drone (simple_drone_env.py:64-78); there is no collision geometry",
            "the rotor speed is an ideal input (action * NULL_ROT, simple_drone_env.py:45-46); there is no motor, "
            "battery, aerodynamic or sensor-noise model in the served environment, which attaches no sensor "
            "(simple_drone_env.py:19-25)",
            "timestep_ms 4.0 copies the upstream DT = 0.004 (parameters.py:4) as the fake's fixed step; the fake "
            "does not integrate through the upstream step",
            "reset is partial: Drone.__reset__ leaves acceleration and rotor speeds unchanged (drone.py:101-115), "
            "and the reset observation reads the unchanged acceleration (simple_drone_env.py:89-95)",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by 4 ms only, and PLT_PAUSE "
            "(parameters.py:56) is a plotting pause",
            "snapshot and restore are not offered: the clone exposes reset, step, render and dist and no "
            "get_state/set_state (simple_drone_env.py:86-108)",
            "seed control is nominal: reset takes no seed and restores the same fixed state "
            "(simple_drone_env.py:86-97; drone.py:101-115), so the bridge records the seed but it does not change "
            "the trajectory",
            "no physical device is modelled and the fake was not compared with a physical device",
        ],
    }
    #: The REAL simulator's complete contract, selected on ``--backend sim``.  The factory ``_build_sim_env``
    #: constructs the upstream ``SimpleDroneEnv`` (simple_drone_env.py:11; drone_sim/gym/test.py:5).  Every value
    #: cites the pinned line that states it; the class-level ``fidelity`` above is the fake's and is not inherited
    #: into this complete entry (the override is a top-level merge).
    #:
    #: engine: the clone steps its own numpy rigid-body update Drone.update (drone.py:199-228) from Drone.step
    #: (drone.py:117-122) and SimpleDroneEnv.step (simple_drone_env.py:42-46); the numerical dependency is
    #: numpy (requirements.txt:2), and requirements.txt:1-2 lists only matplotlib and numpy, so no physics engine
    #: is stepped.
    #: fidelity_level: F1, rigid-body dynamics with a declared step and no contacts (drone.py:163-228;
    #: simple_drone_env.py:64-78); contact and actuator fidelity are gaps and no sensor/noise model is served
    #: (simple_drone_env.py:19-25), so F2 is not claimed.
    #: determinism: the served reset and step use no RNG; reset takes no seed and restores a fixed position,
    #: angles and velocities (simple_drone_env.py:86-97; drone.py:101-115), and the served environment attaches no
    #: sensor (simple_drone_env.py:19-25). exact is not claimed: the Gymnasium bridge's state hash includes the
    #: episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive resets of one endpoint
    #: do not produce identical state hashes.
    #: timestep_ms: DT = 0.004 s (parameters.py:4), applied once per Drone.step (drone.py:117-122) and once per
    #: SimpleDroneEnv.step (simple_drone_env.py:42-46).
    #: realtime_factor 0 and clock lockstep: SimpleDroneEnv.step calls Drone.step once and returns without sleeping
    #: (simple_drone_env.py:42-46 and :84); nothing advances the state between commands.  PLT_PAUSE is a plotting
    #: pause, not step pacing (parameters.py:56).
    #: reset partial: reset calls Drone.__reset__ (simple_drone_env.py:86-88), which restores position, angles,
    #: velocities and p, q, r but leaves acceleration and rotor speeds (drone.py:101-115), and reset returns the
    #: acceleration row (simple_drone_env.py:89-95).
    #: snapshot_restore false: the clone defines reset, step, render and dist and no get_state/set_state
    #: (simple_drone_env.py:86-108).
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:drone_sim.sim.drone:Drone (numpy Euler integration; no external physics engine)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the served reset and step use no RNG: reset takes no seed and restores the same fixed "
                         "position, angles and velocities (simple_drone_env.py:86-97; drone.py:101-115), and the "
                         "served environment attaches no sensor (simple_drone_env.py:19-25). The bridge records a "
                         "seed and its legacy fallback calls env.seed(seed) before reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1805-1811), but the served reset and step draw no "
                         "random numbers, so the trajectory does not depend on the seed. exact is not claimed: the "
                         "Gymnasium bridge's state hash counts the episode and tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive resets of one "
                         "endpoint do not produce identical state hashes. No replay equality was tested and no "
                         "physical device was compared, so this is not a hardware-equivalence claim",
            },
            "timestep_ms": 4.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics only: Drone.update integrates the rotor thrust and torque, gravity and "
                "linear drag with Euler steps (drone.py:163-228), and there is no contact, ground or obstacle "
                "model; a z below 0 or a tilt beyond 60 degrees simply resets the drone "
                "(simple_drone_env.py:64-78), so contact fidelity is not claimed",
                "actuator fidelity is not claimed: the rotor speed is an ideal input (action * NULL_ROT, "
                "simple_drone_env.py:45-46), with no motor, battery, blade or aerodynamic model beyond the "
                "quadratic thrust and drag constants (drone.py:163-185; parameters.py:8-25)",
                "no sensor or noise model is served: SimpleDroneEnv attaches only a Body and no sensor "
                "(simple_drone_env.py:19-25), so the noisy GPS/IMU classes in sensors.py are not part of this "
                "environment and F2 is not claimed",
                "no determinism claim: the served reset and step use no RNG and reset takes no seed "
                "(simple_drone_env.py:86-97; drone.py:101-115); the bridge's legacy fallback may call env.seed(seed) "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1805-1811), but no served step draws a random number. The "
                "Gymnasium bridge's state hash includes the episode and tick "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive resets of one endpoint do "
                "not produce identical state hashes. Exact replay, cross-build equality and seed control were not "
                "established",
                "timestep_ms 4.0 is DT = 0.004 (parameters.py:4); the upstream states no frame-skip or "
                "control-decimation constant, and a tick is one Drone.step (drone.py:117-122; "
                "simple_drone_env.py:42-46)",
                "no wall-clock pacing (realtime_factor 0): SimpleDroneEnv.step calls Drone.step once and returns "
                "(simple_drone_env.py:42-46 and :84); PLT_PAUSE is a plotting pause (parameters.py:56), and no "
                "realtime factor is stated",
                "reset is partial: Drone.__reset__ leaves acceleration and rotor speeds unchanged "
                "(drone.py:101-115), and reset returns the unchanged acceleration row (simple_drone_env.py:89-95)",
                "snapshot_restore is false: the clone defines reset, step, render and dist and no get_state or "
                "set_state (simple_drone_env.py:86-108)",
                "no physical device is modelled or compared: the parameters are upstream defaults "
                "(parameters.py:8-25) and no F3 validation record exists",
                "the fake backend is a separate F0 pure-Python stand-in and was not compared with this simulator",
            ],
        },
    }
