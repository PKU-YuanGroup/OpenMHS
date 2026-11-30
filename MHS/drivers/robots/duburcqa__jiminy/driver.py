"""OpenMHS driver for gh.duburcqa/jiminy: the ``cartpole`` environment of ``gym_jiminy.envs``.

``CartPoleJiminyEnv`` is a Gymnasium environment whose physics is computed by the Jiminy engine on the toy cart-pole
URDF.  This is a ``GymnasiumDriver``: ``env_id`` names the registration and the bridge derives ``cap.world.step.v1``
(``{ticks, action}`` with a ``Discrete(3)`` action), ``cap.world.reset.v1`` (``{seed, options}``) and
``cap.world.seed.v1`` (``{seed}``) from the environment's spaces.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The ``cartpole`` id is registered only when ``gym_jiminy.envs`` is imported: line 1 imports
``gymnasium.envs.registration.register``, lines 3-12 import the environment classes, and lines 31-38 register the id.
``env_module`` names that module, so the sim backend imports it and then calls ``gymnasium.make('cartpole')``
(``GymnasiumDriver.open_native``) on the real ``CartPoleJiminyEnv``.

The real environment is the published ``jiminy-py``, ``gym-jiminy`` and ``gym-jiminy-zoo`` 1.8.13; the README installs
the precompiled distributions from PyPI (README.md:78-85) and the release version at the pin is CMakeLists.txt:5.  The
compiled Jiminy engine has Linux wheels only for x86_64 (manylinux.yml:20-26), so the sim run requests linux/amd64 in
the fix inputs; the wheel bundles its own eigenpy/hppfcl/pinocchio bindings (manylinux.yml:94-99).

The class-level ``fidelity`` describes the packaged fake (F0: a hand-written point-mass stand-in, not the Jiminy
engine).  ``fidelity_by_backend['sim']`` is the real environment's contract: level F1, because the engine integrates
the rigid-body cart-pole, with a gap that no contacts are resolved (the toy URDF has no collision geometry).
``timestep_ms`` is the 20 ms control period (``STEP_DT``).  The Euler cap is also 20 ms and ``Engine::step`` can take
a shorter interval, so a fixed physics step and repeat count are not established; the profile ``operating_notes`` and
the step notes name both numbers, and there is no ``timing_by_backend`` entry.  An endpoint opened on the real
simulator does not publish the fake's contract.  Every value cites a line of the clone at the pinned commit
(accdf3629d9d8c08bb97f2905f010f1616d2168a).  This package is model-authored and unreviewed: the fake gate is run here,
and the orchestrator's ``--backend sim`` run is the evidence for the real environment; this text does not claim that a
human checked it.
"""

from mhs.driver import Fact, GymnasiumDriver

CARTPOLE = "python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py"
ENV_INIT = "python/gym_jiminy/envs/gym_jiminy/envs/__init__.py"
URDF = "data/toys_models/cartpole/cartpole.urdf"
GENERIC = "python/gym_jiminy/common/gym_jiminy/common/envs/generic.py"
SENSORS = "core/src/hardware/basic_sensors.cc"
README = "README.md"
CMAKE = "CMakeLists.txt"
JIMINY_SETUP = "python/jiminy_py/setup.py"
COMMON_SETUP = "python/gym_jiminy/common/setup.py"
ENVS_SETUP = "python/gym_jiminy/envs/setup.py"
MANYLINUX = ".github/workflows/manylinux.yml"
WHEEL = "build_tools/cmake/buildPythonWheel.cmake"
CORE_INIT = "python/jiminy_py/src/jiminy_py/core/__init__.py"
EULER = "core/src/stepper/euler_explicit_stepper.cc"
MOTORS = "core/src/hardware/basic_motors.cc"
SIMULATOR = "python/jiminy_py/src/jiminy_py/simulator.py"
ENGINE_CC = "core/src/engine/engine.cc"
ROBOT_CC = "core/src/robot/robot.cc"
SENSOR_H = "core/include/jiminy/core/hardware/abstract_sensor.h"
#: Sim profile and step notes.  One control call requests STEP_DT 0.02 s.  The Euler cap is dtMax = CONTROL_DT,
#: also 0.02 s, and Engine::step can take a shorter interval, so these notes name both numbers.  The fake backend
#: does not use this text.
_SIM_STEP_NOTE = (
    "Control period 20 ms (STEP_DT 0.02 s, one simulator.step call; "
    "python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:20-23, "
    "python/gym_jiminy/common/gym_jiminy/common/envs/generic.py:810). "
    "Euler cap 20 ms (dtMax = CONTROL_DT; "
    "python/gym_jiminy/envs/gym_jiminy/envs/cartpole.py:139-147). "
    "timestep_ms is the 20 ms control period. The step output counts control ticks; "
    "the physics steps inside a tick are not counted."
)


class JiminyCartPole(GymnasiumDriver):
    device_id = "jiminy-cartpole"
    env_id = "cartpole"
    env_module = "gym_jiminy.envs"  # importing it runs register(...) at ENV_INIT:31-38
    native = "gym_jiminy.envs:CartPoleJiminyEnv"
    backends = {"fake": ".fake:FakeCartPoleJiminyEnv"}
    display_name = "Jiminy CartPole (gym_jiminy)"
    vendor, model = "duburcqa", "CartPoleJiminyEnv"
    tags = ["cartpole", "classic-control", "reinforcement-learning", "simulation", "gymnasium", "jiminy"]
    facts = [
        Fact("Importing gym_jiminy.envs imports register and the environment classes before registering anything, so "
             "the registration below happens at that import", source="upstream_code", ref=f"{ENV_INIT}:1-12"),
        Fact("The environment is registered as 'cartpole' with max_episode_steps=500, order_enforce=False and "
             "disable_env_checker=True", source="upstream_code", ref=f"{ENV_INIT}:31-38"),
        Fact("CartPoleJiminyEnv imports the compiled jiminy_py.core module and jiminy_py.simulator.Simulator",
             source="upstream_code", ref=f"{CARTPOLE}:11-13"),
        Fact("CartPoleJiminyEnv resolves its URDF from the installed gym_jiminy.envs package data",
             source="upstream_code", ref=f"{CARTPOLE}:103-110"),
        Fact("The environment step period STEP_DT is 0.02 s and CONTROL_DT is 0.02 s",
             source="upstream_code", ref=f"{CARTPOLE}:20-23"),
        Fact("The failure thresholds are 2.4 for the cart position and 12 degrees for the pole angle",
             source="upstream_code", ref=f"{CARTPOLE}:24-27"),
        Fact("The sampling ranges of cart position, pole angle, cart velocity and pole velocity are all 0.05",
             source="upstream_code", ref=f"{CARTPOLE}:28-35"),
        Fact("The constructor's continuous flag defaults to False, so the discrete action space is selected",
             source="upstream_code", ref=f"{CARTPOLE}:82-84"),
        Fact("The two encoder sensors are 'slider' on slider_to_cart and 'pole' on cart_to_pole, attached in that "
             "order", source="upstream_code", ref=f"{CARTPOLE}:117-121"),
        Fact("The EncoderSensor fieldnames are Q and V, so its measurement matrix has a position row then a "
             "velocity row", source="upstream_code", ref=f"{SENSORS}:394"),
        Fact("The observation flattens the EncoderSensor measurement matrix with reshape((-1,))",
             source="upstream_code", ref=f"{CARTPOLE}:197-199"),
        Fact("The observation space is a Box with the symmetric position bounds [X_THRESHOLD, THETA_THRESHOLD] and "
             "the robot's velocity limit", source="upstream_code", ref=f"{CARTPOLE}:158-169"),
        Fact("The three discrete commands are -command_limit, zero and +command_limit, where command_limit is the "
             "motor effort limit", source="upstream_code", ref=f"{CARTPOLE}:131-134"),
        Fact("The action space is Discrete(len(AVAIL_CTRL)) when continuous is False", source="upstream_code",
             ref=f"{CARTPOLE}:171-180"),
        Fact("The cart motor effort limit is 10 N", source="upstream_code", ref=f"{URDF}:25"),
        Fact("The cart is 1.0 kg", source="upstream_code", ref=f"{URDF}:37-40"),
        Fact("The pole is a 0.1 kg point mass at 1.0 m from its joint", source="upstream_code", ref=f"{URDF}:59-64"),
        Fact("The simulation uses the euler_explicit integrator with dtMax = CONTROL_DT", source="upstream_code",
             ref=f"{CARTPOLE}:139-147"),
        Fact("A reset samples cart position and pole angle, then cart velocity and pole velocity, from the "
             "environment's np_random generator", source="upstream_code", ref=f"{CARTPOLE}:184-195"),
        Fact("BaseJiminyEnv.reset(seed) calls _initialize_seed", source="upstream_code", ref=f"{GENERIC}:560-562"),
        Fact("_initialize_seed builds np.random.SeedSequence(seed), derives an SFC64 state and seeds the engine",
             source="upstream_code", ref=f"{GENERIC}:381-394"),
        Fact("A discrete action selects its force from AVAIL_CTRL", source="upstream_code", ref=f"{CARTPOLE}:201-208"),
        Fact("The reward is 1.0 if the episode is not terminated and 0.0 otherwise", source="upstream_code",
             ref=f"{CARTPOLE}:210-216"),
        Fact("By default has_terminated returns terminated=False and truncates when the observation is out of "
             "bounds", source="upstream_code", ref=f"{GENERIC}:1434-1464"),
        Fact("A step truncates when the observation is out of bounds or the simulation exceeds "
             "simulation_duration_max", source="upstream_code", ref=f"{GENERIC}:843-849"),
        Fact("The default simulation_duration_max is 86400 s", source="upstream_code", ref=f"{GENERIC}:125"),
        Fact("The render mode defaults to a viewer backend choice and the constructor does not create a viewer",
             source="upstream_code", ref=f"{GENERIC}:172-198"),
        Fact("The viewer is created by render(), which the driver never calls", source="upstream_code",
             ref=f"{GENERIC}:898-917"),
        Fact("Pre-compiled jiminy_py and gym_jiminy binaries are distributed on PyPI and the README installs them "
             "with pip", source="vendor_doc", ref=f"{README}:78-85"),
        Fact("The project version at the pinned commit is 1.8.13", source="upstream_code", ref=f"{CMAKE}:5"),
        Fact("The compiled distribution is named jiminy-py", source="upstream_code", ref=f"{JIMINY_SETUP}:44-46"),
        Fact("gym-jiminy requires jiminy-py~=1.8.13, h5py, numba>=0.56.0, gymnasium>=0.28,<1.1 and "
             "typing_extensions>=4.1.0", source="upstream_code", ref=f"{COMMON_SETUP}:49-64"),
        Fact("gym-jiminy-zoo requires gym-jiminy[toolbox]~=1.8.13", source="upstream_code", ref=f"{ENVS_SETUP}:31-33"),
        Fact("The Linux release wheels are built only in manylinux_2_28_x86_64; the aarch64 container entry is "
             "commented out", source="upstream_code", ref=f"{MANYLINUX}:20-26"),
        Fact("The wheel build copies the dependency Python bindings into jiminy_py/core",
             source="upstream_code", ref=f"{MANYLINUX}:94-99"),
        Fact("The release workflow publishes the built wheels to PyPI", source="upstream_code", ref=f"{MANYLINUX}:217-236"),
        Fact("The release build produces a wheel only (python -m build --wheel), not an sdist",
             source="upstream_code", ref=f"{WHEEL}:69-73"),
        Fact("jiminy_py.core requires the eigenpy, hppfcl and pinocchio modules",
             source="upstream_code", ref=f"{CORE_INIT}:14-15"),
        Fact("jiminy_py.core imports those bindings as jiminy_py.core submodules and registers them under their "
             "top-level names when the system copies are absent", source="upstream_code", ref=f"{CORE_INIT}:73-79"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop neither step nor reset is accepted until "
                  "mhs.safety.reset clears the latch, and the last state stays readable")
    #: The fidelity contract of the packaged fake (the backend the fake gate serves).  It is a hand-written
    #: point-mass state update, not the Jiminy engine, so it is F0 and the gaps say what is absent.
    fidelity = {
        "engine": "python:point-mass cart-pole stand-in (no Jiminy engine)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds Python's random.Random from reset(seed) or cap.world.seed.v1, so one seed and "
                     "one action sequence repeat a fake trajectory; upstream derives its generator from numpy "
                     f"SeedSequence/SFC64 ({GENERIC}:383-388), so a seed gives different trajectories on the two",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake is a hand-written point-mass state update, not the Jiminy engine; it integrates no "
            "rigid-body dynamics, contacts, friction, actuator forces or sensors, and its only physics is the "
            "textbook cart-pole equation in fake.py",
            "the fake seeds Python random.Random; upstream's BaseJiminyEnv._initialize_seed derives a numpy "
            f"SeedSequence/SFC64 state ({GENERIC}:383-388), so one seed gives different trajectories on the two",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (STEP_DT 0.02 s, "
            f"{CARTPOLE}:20-21) only",
            "the fake does not load the toy URDF or run the Jiminy robot: the upstream motor effort limit and encoder "
            f"sensors ({CARTPOLE}:107-124) are constants of the stand-in, and it was never compared with a real "
            "gym_jiminy run",
            "no physical device is modelled and the model was never validated against one",
            "snapshot and restore are not offered: CartPoleJiminyEnv defines no get_state/set_state",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002), selected for backend "sim" only.  The registration
    #: at ENV_INIT:31-38 makes gymnasium.make build CartPoleJiminyEnv (cartpole.py:38).  Level F1: the engine
    #: integrates the rigid-body cart-pole, and the gaps say that no contacts are resolved.  ``timestep_ms`` is the
    #: 20 ms control period (STEP_DT 0.02 s).  The profile operating_notes and the step notes name that period and
    #: the 20 ms Euler cap.  There is no timing_by_backend entry: a fixed physics step and repeat count are not
    #: established.
    fidelity_by_backend = {
        "sim": {
            "engine": "jiminy:cartpole",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset seeds the environment sampler and the engine: BaseJiminyEnv.reset calls "
                         f"_initialize_seed when a seed is supplied ({GENERIC}:560-562), which builds "
                         "np.random.SeedSequence(seed), sets the environment SFC64 state and calls simulator.seed "
                         f"({GENERIC}:381-394); Simulator.seed stores randomSeedSeq and resets the engine "
                         f"({SIMULATOR}:525-561); Engine::reset reseeds its generator and Robot::reset resets the "
                         f"sensors with that generator ({ENGINE_CC}:753-764; {ROBOT_CC}:109-142). CartPole reset "
                         "samples the initial state from np_random and a discrete action selects its force from "
                         f"AVAIL_CTRL ({CARTPOLE}:184-208). The CartPole encoders use the default empty noise and "
                         f"bias settings ({SENSOR_H}:68-74). That seed route and the measured match support the "
                         "seeded claim",
            },
            # Control period: one simulator.step(step_dt) of STEP_DT 0.02 s (cartpole.py:20-23, generic.py:810).
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact and actuator fidelity are not modelled: the toy URDF has no collision geometry "
                f"({URDF}:1-81) and its only motor is a jiminy.SimpleMotor whose effort is the clamped command "
                f"with no actuator dynamics ({CARTPOLE}:113-116; {MOTORS}:83-125); the engine still integrates the "
                f"rigid-body cart-pole ({CARTPOLE}:124, {CARTPOLE}:11-13, {CARTPOLE}:103-110, {CARTPOLE}:139-147)",
                "A tick is one control call of 20 ms (simulator.step(self.step_dt) with STEP_DT 0.02 s; "
                f"{CARTPOLE}:20-23, {GENERIC}:810), and timestep_ms names that control period. Explicit Euler is "
                "capped at 20 ms (dtMax = CONTROL_DT) and the engine can take a shorter interval, so a fixed "
                "physics step and repeat count are not established, the physics steps inside a tick are not "
                f"counted, and the step output counts control ticks ({CARTPOLE}:139-147; {GENERIC}:805-811; "
                f"{EULER}:6-22; {ENGINE_CC}:1176, {ENGINE_CC}:2062-2088, {ENGINE_CC}:2220-2228)",
                "no contacts are resolved: the toy URDF defines visual geometry and joints and has no collision "
                f"geometry ({URDF}:1-81), while the engine still integrates the rigid-body cart-pole "
                f"({CARTPOLE}:103-124, {CARTPOLE}:139-147)",
                "the registration adds gymnasium's 500-step TimeLimit "
                f"({ENV_INIT}:31-38); BaseJiminyEnv.has_terminated returns terminated=False and truncates when the "
                f"observation leaves its box ({GENERIC}:1434-1464), and a step truncates at simulation_duration_max "
                f"= 86400 s ({GENERIC}:843-849, {GENERIC}:125)",
                "reset is a full reset: it stops the episode "
                f"({GENERIC}:552), resets the simulator ({GENERIC}:599), then samples cart position and pole angle, "
                f"then cart velocity and pole velocity, from the seeded np_random generator ({CARTPOLE}:184-195; "
                f"{GENERIC}:658), re-seeding when a seed is supplied ({GENERIC}:560-562), rather than replaying a "
                "recorded episode",
                "snapshot and restore are not offered: the driver declares no checkpoint_by_backend, so the "
                "Gymnasium bridge publishes snapshot_restore=False, and the pinned CartPoleJiminyEnv/BaseJiminyEnv "
                "define no get_state/set_state methods",
                "rendering is not exercised: the constructor resolves a default render_mode from the viewer backend "
                f"but creates no viewer ({GENERIC}:127, {GENERIC}:172-198), and the viewer is created only by render() "
                f"({GENERIC}:898-917; {SIMULATOR}:763-780), which the bridge never calls",
                "the served environment is the registered 'cartpole' only "
                f"({ENV_INIT}:31-38), not the other ids registered by the same module",
                "no wall-clock pacing: realtime_factor 0 and only ticks advance simulated time "
                f"({GENERIC}:810; the Gymnasium bridge calls env.step once per tick)",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        """Name the 20 ms control period and the 20 ms Euler cap on the sim profile and the step input.

        The family writes operating_notes from a physics_ticks_v1 descriptor. This backend does not declare
        one: the engine can take an interval shorter than the 20 ms cap, so a fixed physics step and repeat
        count are not established. The notes below are those two numbers, and they are not written for the fake.
        """
        super()._fill_model(model, instance, problems)
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
