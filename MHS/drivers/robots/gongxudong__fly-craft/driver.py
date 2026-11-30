"""OpenMHS driver for gh.gongxudong/fly-craft: the FlyCraft-v0 Gymnasium environment.

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values}`` of the
three-element Box of the default ``guidance_law_mode`` configuration, ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The gate never imports or runs the clone.  Upstream FlyCraft needs platform-specific compiled ``*.so``/``*.dll``
libraries and is documented as Linux/Windows only (README.md:74), so the ``fake`` backend is this package's own
pure Python stand-in (fake.py).  The ``sim`` backend is the real upstream environment: importing ``flycraft`` runs
its module-level registration (flycraft/__init__.py:8-11) and the bridge calls ``gymnasium.make("FlyCraft-v0")``;
``FlyCraftEnv.reset`` then
constructs the compiled flight model, which loads the committed Linux x86-64 libraries
(flycraft/planes/f16_plane.py:35-38, flycraft/planes/utils/f16Classes.py:122-126, :194-198).  The run inputs ask
for linux/amd64 for those objects; the driver never imports or patches the clone itself.

The ``fidelity`` attribute is the contract of the model as deployed on the fake backend (spec 05-fidelity
FID-002).  It is F0: the fake models the spaces and the reset/step/reward/termination protocol, not the F16 flight
dynamics.  ``fidelity_by_backend["sim"]`` publishes the real environment's contract instead: level F1, because
the compiled ControlLaw and PlaneModel integrate the F16 state and resolve no contacts, and ``timestep_ms`` is
the 100 ms control period of one ``stepsim`` call.  The compiled libraries do not state an inner physics step or
a repeat count, the profile notes and the step notes say so, and there is no ``timing_by_backend`` entry.  This
package is model-authored and unreviewed: the fake gate was run here; the orchestrator's sim run is the evidence
for the sim path, which this session did not run.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "flycraft/env.py"
TASK = "flycraft/tasks/velocity_vector_control_task.py"
PLANE = "flycraft/planes/f16_plane.py"
TERMINATION = "flycraft/terminations/termination_base.py"
TIMEOUT = "flycraft/terminations/timeout_termination.py"
CONFIG = "flycraft/configs/NMR.json"
#: Sim profile and step notes.  One control call is one stepsim at stepTime 100 ms.  The compiled libraries do
#: not state a physics step or a repeat count.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Control period 100 ms: one control call runs one PlaneModel.stepsim initialized with "
    "stepTime = 1/step_frequence (flycraft/planes/f16_plane.py:35-38, :112-145; "
    "flycraft/planes/utils/f16Classes.py:145, :244, :259-267; flycraft/configs/NMR.json:8). "
    "The pinned f16cl.so and f16model.so do not state a physics step or a repeat count "
    "(flycraft/planes/utils/f16Classes.py:122-126, :194-198). "
    "timestep_ms is that 100 ms control period. The step output counts control ticks; "
    "the steps inside a tick are not counted."
)


class FlyCraft(GymnasiumDriver):
    device_id = "flycraft"
    env_id = "FlyCraft-v0"
    env_module = "flycraft"  # importing it runs register(...) at flycraft/__init__.py:8-11
    native = "flycraft.env:FlyCraftEnv"
    backends = {"fake": ".fake:FakeFlyCraftEnv"}
    action_space_ref = f"{PLANE}:161-172"
    display_name = "FlyCraft-v0 (fixed-wing UAV velocity vector control)"
    vendor, model = "Xudong Gong", "FlyCraft-v0"
    tags = ["fixed-wing", "uav", "velocity-vector-control", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("FlyCraft is a goal-conditioned reinforcement learning environment for fixed-wing UAV velocity vector "
             "control based on Gymnasium", source="vendor_doc", ref="README.md:3"),
        Fact("FlyCraft-v0 is registered with entry point flycraft.env:FlyCraftEnv", source="upstream_code",
             ref="flycraft/__init__.py:8-10"),
        Fact("Importing flycraft runs the module-level register(...) call that registers FlyCraft-v0",
             source="upstream_code", ref="flycraft/__init__.py:8-11"),
        Fact("FlyCraft-Level-Turn-v0 is registered with entry point flycraft.env_level_turn:FlyCraftLevelTurnEnv",
             source="upstream_code", ref="flycraft/__init__.py:13-15"),
        Fact("FlyCraftEnv is a gymnasium.Env subclass", source="upstream_code", ref=f"{ENV}:20"),
        Fact("The observation space is a Dict of three Boxes named observation, desired_goal and achieved_goal",
             source="upstream_code", ref=f"{ENV}:34-40"),
        Fact("The observation vector is ordered phi, theta, psi, v, mu, chi, p, h", source="upstream_code",
             ref=f"{ENV}:36"),
        Fact("The observation lower bounds are phi -180, theta -90, psi -180, v 0, mu -90, chi -180, p -300 and h 0",
             source="upstream_code", ref=f"{TASK}:454"),
        Fact("The observation upper bounds are phi 180, theta 90, psi 180, v 1000, mu 90, chi 180, p 300 and h 20000",
             source="upstream_code", ref=f"{TASK}:464"),
        Fact("The desired and achieved goal vector is [v, mu, chi] with bounds v 0 to 1000, mu -90 to 90 and chi "
             "-180 to 180", source="upstream_code", ref=f"{TASK}:467-474"),
        Fact("The action space is a Box built from F16Plane.get_action_lower_bounds and get_action_higher_bounds "
             "for the configured control mode", source="upstream_code", ref=f"{ENV}:54-59"),
        Fact("In guidance_law_mode the action is [p, nz, pla] with bounds p -180 to 180, nz -4 to 9 and pla 0 to 1",
             source="upstream_code", ref=f"{PLANE}:161-172"),
        Fact("In end_to_end_mode the action is [ail, ele, rud, pla] with bounds ail -21.5 to 21.5, ele -25 to 25, "
             "rud -30 to 30 and pla 0 to 1", source="upstream_code", ref=f"{PLANE}:163-174"),
        Fact("The plane's step time is 1/step_frequence seconds", source="upstream_code",
             ref=f"{PLANE}:144-145"),
        Fact("The default NMR configuration sets step_frequence to 10", source="upstream_code",
             ref=f"{CONFIG}:8"),
        Fact("The default NMR configuration uses guidance_law_mode, h0 5000, v0 200, step_frequence 10 and "
             "max_simulate_time 40", source="upstream_code", ref=f"{CONFIG}:3-9"),
        Fact("reset(seed, options) reseeds the task and goal sampler when a seed is given, resets the plane and the "
             "task, and returns (observation, info)", source="upstream_code", ref=f"{ENV}:91-107"),
        Fact("The goal sampler draws a random goal from the environment's numpy Generator", source="upstream_code",
             ref="flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51"),
        Fact("step(action) returns (observation, reward, terminated, truncated, info)", source="upstream_code",
             ref=f"{ENV}:234"),
        Fact("The timeout termination reports terminated and truncated when step_cnt >= max_episode_steps - 1",
             source="upstream_code", ref=f"{TIMEOUT}:22-26"),
        Fact("max_episode_steps is max_simulate_time times step_frequence", source="upstream_code",
             ref=f"{TERMINATION}:106-107"),
        Fact("F16Plane.reset constructs ControlLaw in guidance_law_mode and PlaneModel in every mode",
             source="upstream_code", ref=f"{PLANE}:35-38"),
        Fact("ControlLaw loads f16cl.so with ctypes.CDLL from the platform-selected library directory",
             source="upstream_code", ref="flycraft/planes/utils/f16Classes.py:122-126"),
        Fact("PlaneModel loads f16model.so with ctypes.CDLL from the platform-selected library directory",
             source="upstream_code", ref="flycraft/planes/utils/f16Classes.py:194-198"),
        Fact("PlaneModel.step passes the four control-surface/throttle commands to the C++ stepsim",
             source="upstream_code", ref="flycraft/planes/utils/f16Classes.py:259-267"),
        Fact("The observation is the plane state vector, not a sensor measurement", source="upstream_code",
             ref=f"{ENV}:74-79"),
        Fact("The crash termination is only a height check against h0, not contact or collision geometry",
             source="upstream_code", ref="flycraft/terminations/crash_termination.py:30-33"),
        Fact("Upstream needs dynamic *.so/*.dll libraries and documents Linux or Windows only",
             source="vendor_doc", ref="README.md:74"),
    ]
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The bridge derives the
    #: engine, determinism and lockstep clock; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "flycraft:analytic-stand-in (F16 flight model absent)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws the goal from Python's random.Random(seed) and its state update is "
                     "deterministic, so one seed plus one action sequence repeats a trajectory on this fake; "
                     "upstream draws from numpy's Generator through its goal sampler, so a seed gives different "
                     "trajectories on the two implementations",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the F16 flight dynamics, control law and aerodynamic model are not modelled by the fake; its "
            "observation update is a kinematic placeholder and makes no claim about forces, motion or contacts",
            "the reward and termination rules of the fake are simplified: upstream combines the dense reward with "
            "reach-target, crash, extreme-state, timeout, continuously-move-away, continuously-roll and "
            "negative-overload/big-phi terminations; the fake models only the timeout truncation",
            "the fake draws a uniform goal with Python's random.Random; upstream uses numpy's Generator and the "
            "configured goal sampler (fixed goal, random range or the available-goals file) with optional noise",
            "timestep_ms 100 is the default NMR.json step_frequence of 10 Hz; a custom_config or config_file can "
            "change step_frequence, and the contract does not follow it",
            "the fake serves the default guidance_law_mode action [p, nz, pla]; an end_to_end_mode configuration "
            "(the four values ail, ele, rud, pla) is not modelled",
            "the upstream environment needs platform-specific compiled libraries and is documented as Linux or "
            "Windows only; it was never imported or run here, so the fake was not compared with it and returns "
            "Python lists where upstream returns float32 numpy arrays",
            "snapshot and restore are not offered: FlyCraftEnv exposes no get_state/set_state",
        ],
    }
    #: The real upstream environment's contract (spec 05-fidelity FID-002).  Importing flycraft registers FlyCraft-v0
    #: (flycraft/__init__.py:8-11); gymnasium.make builds flycraft.env:FlyCraftEnv, whose constructor reads the
    #: default NMR.json and only stores the plane (flycraft/env.py:24-59).  reset constructs the compiled
    #: ControlLaw/PlaneModel (flycraft/env.py:96, flycraft/planes/f16_plane.py:35-38), which load the committed
    #: Linux x86-64 flight-model libraries (flycraft/planes/utils/f16Classes.py:122-126, :194-198).
    #: Level F1: ControlLaw and PlaneModel integrate the F16 state (flycraft/planes/f16_plane.py:35-38,
    #: flycraft/planes/utils/f16Classes.py:259-267).  No contacts are resolved: the Python sources show no
    #: collision geometry and the crash termination is a height check
    #: (flycraft/terminations/crash_termination.py:20, :30-33).  ``timestep_ms`` is the 100 ms control period of
    #: one stepsim call.  The profile operating_notes and the step notes name that period and state that the
    #: compiled libraries do not give a physics step or a repeat count.  There is no timing_by_backend entry.
    fidelity_by_backend = {
        "sim": {
            # ControlLaw loads f16cl.so (flycraft/planes/utils/f16Classes.py:122-126); PlaneModel loads f16model.so
            # (:194-198).  Both C++ models get the environment's stepTime (f16Classes.py:145, :244).
            "engine": "custom:flycraft-f16 (upstream C++ ControlLaw and PlaneModel)",
            # F1: the control law integrates (f16_plane.py:37) and PlaneModel.step calls stepsim
            # (f16Classes.py:259-267).  The contact gap says what of rigid-body dynamics with contacts is absent.
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the bridge passes a supplied seed to FlyCraftEnv.reset, defaulting to 0 on the first "
                         "reset (MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2166); reset calls super().reset(seed) "
                         "and, when seed is not None, points the task and goal sampler at that numpy Generator "
                         "(flycraft/env.py:91-94), which the goal draws use "
                         "(flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51).  The "
                         "pinned source contains no replay or state-hash equality test, and the bridge's state hash "
                         "includes an incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so no seeded determinism kind is "
                         "claimed; a later reset(seed=None) keeps the previous Generator.",
            },
            # Control period: one stepsim at stepTime = 1/step_frequence = 100 ms
            # (flycraft/planes/f16_plane.py:35-38, :143-145; flycraft/planes/utils/f16Classes.py:145, :244; NMR.json:8).
            # The compiled libraries do not state a physics step or a repeat count.
            "timestep_ms": 100.0,
            # no sleep in flycraft/env.py:112-234; the Gymnasium family derives 0.
            "realtime_factor": 0,
            # the Gymnasium family declares lockstep.
            "clock": "lockstep",
            # FlyCraftEnv.reset rebuilds the plane and resets the task (flycraft/env.py:96-97).
            "reset": "full",
            # no get_state/set_state; see the snapshot gap.
            "snapshot_restore": False,
            "gaps": [
                "No contacts are resolved: the served model is free-flying, the pinned Python sources of "
                "ControlLaw and PlaneModel show no collision geometry, and the crash termination is only a height "
                "check against h0 (flycraft/planes/f16_plane.py:35-38; flycraft/planes/utils/f16Classes.py:122-126, "
                ":194-198, :206-216, :259-267; flycraft/terminations/crash_termination.py:20, :30-33)",
                "The endpoint runs the upstream C++ F16 flight model and control law. The endpoint supplies no "
                "physical-aircraft validation record or source-backed contact model "
                "(flycraft/planes/utils/f16Classes.py:122-126, :194-198, :206-216, :259-267; README.md:346)",
                "The served crash predicate uses aircraft height. Terrain and contact response are not evidenced "
                "by the Python wrapper or the available source for the compiled model "
                "(flycraft/terminations/crash_termination.py:30-39)",
                "The default task samples uniform goals without additive goal noise. The Python observation uses "
                "plane state directly. The configuration supplies no explicit sensor-noise or wind/gust model, "
                "and binary internals are unverified (flycraft/configs/NMR.json:17, :26; "
                "flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-78; "
                "flycraft/env.py:74-79)",
                "A tick is one control call: FlyCraftEnv.step calls F16Plane.step once, which calls ControlLaw.step "
                "once and PlaneModel.stepsim once, both initialized with stepTime = 1/step_frequence = 100 ms "
                "(flycraft/env.py:133; flycraft/planes/f16_plane.py:35-38, :112-145; "
                "flycraft/planes/utils/f16Classes.py:145, :244, :259-267; flycraft/configs/NMR.json:8). The pinned "
                "clone ships f16cl.so and f16model.so compiled and does not state their physics step or repeat "
                "count, so the steps inside a tick are not counted and the step output counts control ticks; "
                "timestep_ms names that 100 ms control period",
                "reset constructs a new ControlLaw and PlaneModel and samples a new goal "
                "(flycraft/env.py:96-97, flycraft/planes/f16_plane.py:35-38, "
                "flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51); it is a full "
                "reset, not a replay of the previous episode",
                "The timeout first becomes eligible at step 399 and returns both `terminated=True` and "
                "`truncated=True` if reached. Other configured termination rules can end and truncate an episode "
                "earlier (flycraft/terminations/timeout_termination.py:22-26, "
                "flycraft/terminations/termination_base.py:106-107, flycraft/configs/NMR.json:8-9, "
                "flycraft/env.py:168-199, flycraft/terminations/crash_termination.py:30-33)",
                "snapshot and restore are not offered: FlyCraftEnv exposes no get_state/set_state, the C++ "
                "saveStates/loadStates functions only have ctypes signatures "
                "(flycraft/planes/utils/f16Classes.py:229-230), and the driver configures no JSON checkpoint "
                "profile, so the bridge declares snapshot_restore=False",
                "no wall-clock pacing: realtime_factor 0, and only cap.world.step.v1 advances simulated time "
                "(no sleep in flycraft/env.py:112-234; the Gymnasium family declares realtime_factor 0 and lockstep "
                "at MHS/sdk/src/mhs/driver/families.py:2077-2078)",
                "rendering is not part of the contract: FlyCraftEnv defines no render method "
                "(flycraft/env.py:20-234) and the driver passes no render_mode",
                "no seeded determinism claim: a supplied seed reseeds the numpy Generator used by the task and "
                "goal sampler (flycraft/env.py:91-94, "
                "flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51), but the pinned "
                "source contains no replay or state-hash equality test, and the MHS Gymnasium bridge includes an "
                "incrementing episode counter in every state hash "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so a second reset on one endpoint changes "
                "the hash even when the native trajectory repeats",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        """Name the 100 ms control period on the sim profile and the step capability.

        The family writes operating_notes and the step binding's timing notes only from a physics_ticks_v1
        descriptor. This backend does not declare one: the compiled libraries do not state a physics step or a
        repeat count, and the constructed environment has no readable physics clock. The notes name the 100 ms
        control period and that absence. They are not written for the fake.
        """
        super()._fill_model(model, instance, problems)
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        step.title = _SIM_STEP_NOTE
        step.semantics = {"notes": _SIM_STEP_NOTE}
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
