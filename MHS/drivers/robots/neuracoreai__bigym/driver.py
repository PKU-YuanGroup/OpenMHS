"""OpenMHS driver for gh.neuracoreai/bigym: the ``DrawerTopOpen`` cupboard task (a Gymnasium family driver).

BiGym is a MuJoCo/Gymnasium benchmark whose tasks are instantiated directly (README.md:82), not registered with
``gymnasium.make``.  This driver names the concrete task class ``bigym.envs.cupboards:DrawerTopOpen`` and serves the
``cap.world.step.v1``, ``cap.world.reset.v1`` and ``cap.world.seed.v1`` contract through the Gymnasium family bridge.
The device is a simulator (R0): there is no hardware backend, no physical e-stop and no operator-required bound.

The action space is built by the environment's configured action mode at construction time
(``bigym/bigym_env.py:106-108``), so it is not a fixed property of the task class.  This package models the default
H1 configuration with ``JointPositionActionMode(floating_base=True, absolute=False)`` and the Robotiq 2F85 gripper:
the fake's 15-element Box is a stand-in for that configuration.  The bridge derives the served limits from that Box;
they are the fake's, not a citation of the upstream space, because no single upstream line states all the bounds.
Other action modes, floating-DOF sets, robots, control frequencies or gripper configurations change the shape and
bounds.  Nothing in the package calls ``gymnasium.register`` (``bigym/__init__.py:3-5`` only reads the installed
version; ``bigym/envs/__init__.py:1`` is a docstring), so ``gymnasium.make('bigym:DrawerTopOpen')`` cannot build the
task.  The ``sim`` backend is ``_build_sim_env``: it imports the installed ``bigym.envs.cupboards:DrawerTopOpen``
and constructs it with ``JointPositionActionMode(floating_base=True, absolute=False)``.  ``action_mode`` is
required (``bigym/bigym_env.py:53-55``); ``absolute`` defaults to False and ``floating_base`` to True
(``bigym/action_modes.py:188-194``).  The environment tests construct with ``action_mode_class(floating_base=True)``
(``tests/test_envs.py:47-48``).  The import stays inside the factory, so the fake backend does not load MuJoCo.
The returned object is that upstream instance.  ``sim.lock.json`` records a run of the sim backend on the real
upstream.  The class-level ``fidelity`` is the fake backend's F0 contract, and ``fidelity_by_backend["sim"]`` is the
real MuJoCo simulator's own F1 contract.

The fake backend is an analytic task-level stand-in (fidelity F0), not a recording and not the upstream MuJoCo
model.  It uses the upstream success, failure, reward, termination and truncation predicates on a small fake state.
This package is model-authored and unreviewed: the fake backend is what this workspace checks.
"""

from mhs.driver import Fact, GymnasiumDriver


def _build_sim_env(**_options):
    """Build the installed upstream ``DrawerTopOpen`` for the ``sim`` backend.

    The package never registers an id, so ``gym.make('bigym:DrawerTopOpen')`` raises ``NameNotFound``.
    ``BiGymEnv`` requires ``action_mode`` and otherwise takes its defaults (``bigym/bigym_env.py:53-61``): no
    cameras (``bigym/utils/observation_config.py:49-55``), ``render_mode=None``, and the H1 robot.  The deployed
    action mode is ``JointPositionActionMode(floating_base=True, absolute=False)``
    (``bigym/action_modes.py:188-194``).  The import is inside the factory so loading this module for the fake
    backend does not import MuJoCo.  The returned object is the upstream instance; nothing on it is wrapped,
    patched or replaced, and no attribute of the imported package is assigned.
    """
    from bigym.action_modes import JointPositionActionMode
    from bigym.envs.cupboards import DrawerTopOpen as UpstreamDrawerTopOpen

    return UpstreamDrawerTopOpen(
        action_mode=JointPositionActionMode(floating_base=True, absolute=False),
    )


class DrawerTopOpen(GymnasiumDriver):
    device_id = "bigym-drawer-top-open"
    env_id = "bigym:DrawerTopOpen"
    native = "bigym.envs.cupboards:DrawerTopOpen"
    # `fake` is this package's stand-in.  `sim` constructs bigym.envs.cupboards:DrawerTopOpen
    # (bigym/envs/cupboards.py:34) through `_build_sim_env`.  The sim entry is a callable, so the lock's
    # string entry (`fake` only) still describes the package's declared string backend.
    backends = {"fake": ".fake:FakeDrawerTopOpen", "sim": _build_sim_env}
    display_name = "BiGym DrawerTopOpen (H1 analytic fake)"
    vendor, model = "NeuracoreAI", "BiGym v4.1.0 DrawerTopOpen"
    tags = ["bigym", "cupboards", "drawer", "manipulation", "mobile-manipulation", "h1", "mujoco", "gymnasium",
            "simulation"]
    facts = [
        Fact("DrawerTopOpen succeeds when the last normalized joint value of the base cabinet's drawer state is "
             "within TOLERANCE of 1", source="upstream_code", ref="bigym/envs/cupboards.py:34-38"),
        Fact("TOLERANCE is 0.1", source="upstream_code", ref="bigym/envs/cupboards.py:11"),
        Fact("The cupboard task base selects the counter_base_wall_3x1 preset and exposes its first BaseCabinet as "
             "cabinet_drawers", source="upstream_code", ref="bigym/envs/cupboards.py:14-25"),
        Fact("The first BaseCabinet of that preset enables big drawer 1 and small drawers 3 and 4",
             source="upstream_code", ref="bigym/envs/presets/counter_base_wall_3x1.yaml:3-7"),
        Fact("BaseCabinet.get_state returns the normalized position of every joint of the cabinet body",
             source="upstream_code", ref="bigym/envs/props/cabintets.py:21-28"),
        Fact("BiGymEnv is a Gymnasium environment whose default robot is H1", source="upstream_code",
             ref="bigym/bigym_env.py:34-48"),
        Fact("The control frequency is bounded to 20..500 Hz and the physics timestep is 0.002 s",
             source="upstream_code", ref="bigym/bigym_env.py:25-28"),
        Fact("The control_frequency constructor parameter defaults to CONTROL_FREQUENCY_MAX",
             source="upstream_code", ref="bigym/bigym_env.py:53-59"),
        Fact("The environment takes round(500/control_frequency) physics substeps per control call",
             source="upstream_code", ref="bigym/bigym_env.py:95-98"),
        Fact("The action space is built by the configured action mode with action_scale equal to the substep count",
             source="upstream_code", ref="bigym/bigym_env.py:106-108"),
        Fact("JointPositionActionMode builds a Box from the floating-base delta bounds, the limb control range and "
             "the gripper range", source="upstream_code", ref="bigym/action_modes.py:208-232"),
        Fact("The H1 floating-base delta ranges are -0.01..0.01 for translation and -0.05..0.05 for rotation",
             source="upstream_code", ref="bigym/robots/configs/h1.py:126-127"),
        Fact("The H1 limb delta action range is -0.1..0.1", source="upstream_code",
             ref="bigym/robots/configs/h1.py:145-147"),
        Fact("The Robotiq 2F85 gripper control range is 0..1", source="upstream_code",
             ref="bigym/robots/configs/robotiq.py:7-10"),
        Fact("The observation space is a Dict with proprioception and proprioception_grippers; a floating base adds "
             "floating-base position and accumulated-action arrays", source="upstream_code",
             ref="bigym/bigym_env.py:252-288"),
        Fact("The default ObservationConfig has no cameras, proprioception on and privileged information off",
             source="upstream_code", ref="bigym/utils/observation_config.py:49-55"),
        Fact("reset(seed, options) updates the seed, resets physics, action and robot, calls _on_reset and returns "
             "(observation, info)", source="upstream_code", ref="bigym/bigym_env.py:392-406"),
        Fact("step rejects an action with a wrong shape or outside the action space before stepping",
             source="upstream_code", ref="bigym/bigym_env.py:449-465"),
        Fact("step returns (observation, reward, terminated, truncated, info)", source="upstream_code",
             ref="bigym/bigym_env.py:420-447"),
        Fact("terminate is success or fail and truncate is not is_healthy", source="upstream_code",
             ref="bigym/bigym_env.py:163-171"),
        Fact("reward is success times SPARSE_REWARD_FACTOR", source="upstream_code",
             ref="bigym/bigym_env.py:494-496"),
        Fact("fail is true when the pelvis position norm exceeds MAX_DISTANCE_FROM_ORIGIN", source="upstream_code",
             ref="bigym/bigym_env.py:478-492"),
        Fact("MAX_DISTANCE_FROM_ORIGIN is 10", source="upstream_code", ref="bigym/bigym_env.py:30"),
        Fact("The cupboards reset robot position is [-0.2, 0, 0]", source="upstream_code",
             ref="bigym/envs/cupboards.py:17"),
        Fact("The README says tasks are instantiated directly", source="vendor_doc", ref="README.md:82"),
        Fact("bigym/__init__.py reads the installed distribution version and does not register a Gymnasium id",
             source="upstream_code", ref="bigym/__init__.py:3-5"),
        Fact("The envs package init is a docstring and does not register a Gymnasium id",
             source="upstream_code", ref="bigym/envs/__init__.py:1"),
        Fact("BiGymEnv requires an ActionMode; observation config, render mode, start seed, control frequency and "
             "robot class have defaults", source="upstream_code", ref="bigym/bigym_env.py:53-61"),
        Fact("JointPositionActionMode defaults to delta positions, does not block until the target is reached, and "
             "enables the floating base", source="upstream_code", ref="bigym/action_modes.py:188-194"),
        Fact("The environment tests construct a task with action_mode_class(floating_base=True) and pass that "
             "action mode to the task class", source="upstream_code", ref="tests/test_envs.py:47-48"),
        Fact("bigym_env imports BiGymRenderer", source="upstream_code", ref="bigym/bigym_env.py:20"),
        Fact("BiGymRenderer imports MujocoRenderer, WindowViewer, OffScreenViewer and BaseRender from "
             "gymnasium.envs.mujoco.mujoco_rendering", source="upstream_code",
             ref="bigym/bigym_renderer.py:6-10"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract.  The class-level ``fidelity`` describes the analytic stand-in; the real
    #: simulator's contract is ``fidelity_by_backend["sim"]`` below.  F0: no rigid-body dynamics.  See the gaps.
    fidelity = {
        "engine": "analytic:bigym-DrawerTopOpen",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) accepts and records a seed and the fake's state transitions are deterministic, "
                     "so the same seed and actions repeat the bridge state hashes; the fake does not draw its "
                     "initial state from the seed, while upstream seeds numpy, so this is not a claim that a seed "
                     "gives the same trajectory as the upstream MuJoCo model",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no rigid-body dynamics, contacts, actuators or sensors: the fake integrates the floating base as a "
            "point, uses its x and y values for the 10 m failure distance, and moves the last drawer with the "
            "mean arm action, so forces, collisions and trajectories are not modelled and do not match MuJoCo",
            "no wall-clock pacing: realtime_factor 0; one fake control step is mapped to 2 ms because the default "
            "control frequency is 500 Hz and PHYSICS_DT is 0.002 s (bigym/bigym_env.py:25-28), not because the "
            "fake measures time",
            "the observation arrays are shorter than upstream's: the fake returns 4 proprioception values instead "
            "of len(robot.qpos)+len(robot.qvel) (the H1 model and action mode determine the real length), 2 "
            "gripper values, and 3 floating-base position and accumulated-action values; the observation lengths "
            "are stand-ins",
            "the action space is a 15-element stand-in for the default H1 "
            "JointPositionActionMode(floating_base=True, absolute=False) and Robotiq 2F85 configuration (3 "
            "floating-base, 10 arm/wrist and 2 gripper values); upstream builds it from the loaded model at "
            "construction time, so other action modes, robots, floating-DOF sets, control frequencies or gripper "
            "configurations change the shape and bounds, and this fake was not compared with the upstream "
            "environment",
            "the fake backend does not import gymnasium, MuJoCo, dm_control or mojo and replays no recorded traffic; "
            "the sim backend imports the installed upstream inside its factory and was not run where this package "
            "was authored",
            "the fake has no simulation health monitor: truncation stays false unless a test sets its health flag; "
            "camera, depth and privileged observations and rendering are not modelled because the default "
            "ObservationConfig has no cameras",
        ],
    }
    #: The real simulator's own contract (G5, MHS/spec/05-fidelity.md).  The sim backend opens the installed
    #: ``bigym.envs.cupboards:DrawerTopOpen`` with ``JointPositionActionMode(floating_base=True, absolute=False)``
    #: (``_build_sim_env`` above; ``action_mode`` is required at ``bigym/bigym_env.py:53-55`` and the two flags are
    #: the defaults at ``bigym/action_modes.py:188-194``).  Every upstream value below is cited to the pinned
    #: commit (14beb30318ad14c5d6723175c2ee2281129792af); bridge-owned behavior is cited to the SDK, and where the
    #: upstream states no constant, the gap says so.
    #:
    #: engine: MuJoCo.  ``bigym/bigym_env.py:8`` imports ``mujoco``; ``:100`` constructs ``Mojo(...,
    #: timestep=PHYSICS_DT)``; ``bigym/action_modes.py:90`` says the action mode step is responsible for calling
    #: ``mujoco.mj_step``; ``JointPositionActionMode.step`` calls ``self._mojo.step()`` at
    #: ``bigym/action_modes.py:250`` and the remaining substeps call it at ``bigym/bigym_env.py:471``, with
    #: ``mujoco.mj_rnePostConstraint`` at ``:472``.
    #: fidelity_level: F1.  The upstream steps the loaded MuJoCo model (same lines) and simulates rigid bodies with
    #: contacts; the MJCF declares the actuators and the upstream defines no sensor or noise model, and no actuator
    #: parameter was validated, so F2 is not claimed.
    #: determinism: none, seed_control parameter.  ``reset(seed)`` calls ``_update_seed``
    #: (``bigym/bigym_env.py:392-406``), which records the seed and calls ``np.random.seed``
    #: (``bigym/bigym_env.py:371-390``); ``cap.world.seed.v1`` stores the seed of the next reset.  The constructor
    #: draws ``start_seed`` from numpy when it is None (``:84-88``) and ``_update_seed`` draws the next seed before
    #: reseeding (``:387-390``), so only a seeded reset is reproducible from that seed.  ``DrawerTopOpen`` adds no
    #: reset randomness (``bigym/envs/cupboards.py:34-38``) and the step path draws no random number, so the native
    #: trajectory repeats for one seed; no seeded MHS determinism is claimed because the Gymnasium bridge's state
    #: hash includes an incrementing episode counter (``MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397``) and
    #: ``reset`` increments it (``:1862``), so successive seeded resets of one endpoint do not produce identical
    #: state hashes.  The upstream makes no bit-identical cross-platform claim, and no upstream trajectory was run
    #: or compared here.
    #: timestep_ms: 2.0.  ``PHYSICS_DT = 0.002`` s (``bigym/bigym_env.py:28``) is the Mojo timestep
    #: (``bigym/bigym_env.py:100``); the wrapper writes that argument into the MJCF ``option.timestep`` before
    #: compiling (mojo-mujoco-wrapper 0.1.1, the version resolved in ``sim.lock.json``).  ``CONTROL_FREQUENCY_MAX``
    #: is 500 Hz (``:25``), the constructor default is ``CONTROL_FREQUENCY_MAX`` (``:59``) and one control call takes
    #: ``int(np.round(CONTROL_FREQUENCY_MAX / control_frequency))`` substeps (``:96-98``): the default control
    #: period is one 2 ms physics step.  timestep_ms names the physics timestep (FID-015), not a measured duration.
    #: realtime_factor: 0 and clock lockstep.  ``step`` runs its substeps synchronously when it is called
    #: (``bigym/bigym_env.py:420-447`` and ``:466-472``); the upstream states no wall-clock pacing constant and
    #: contains no sleep.
    #: reset: full.  ``reset`` resets physics, the action and the robot and calls ``_on_reset``
    #: (``bigym/bigym_env.py:392-406``); ``DrawerTopOpen`` adds no reset override of its own
    #: (``bigym/envs/cupboards.py:34-38``).
    #: snapshot_restore: false.  The lifecycle is ``reset``, ``step`` and ``close`` (``bigym/bigym_env.py:392``,
    #: ``:420`` and ``:498``) and the environment defines no ``get_state``/``set_state``; the state helpers on the
    #: cabinet (``bigym/envs/props/cabintets.py:21-28``) are one prop, not a world snapshot.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:bigym.envs.cupboards.DrawerTopOpen",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) records the seed and calls np.random.seed (bigym/bigym_env.py:371-390, "
                         ":392-406), and cap.world.seed.v1 stores the seed of the next reset, so seed_control is "
                         "parameter. The constructor draws start_seed from numpy when none is supplied (:84-88) "
                         "and _update_seed draws the next seed before reseeding (:387-390), so only a seeded reset "
                         "is reproducible from that seed. DrawerTopOpen adds no reset randomness "
                         "(bigym/envs/cupboards.py:34-38) and the served step path draws no random number, so the "
                         "native trajectory repeats for one seed; no seeded MHS determinism is claimed because "
                         "the Gymnasium bridge's state hash includes an incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and reset increments it (:1862), so "
                         "successive seeded resets of one endpoint do not produce identical state hashes. The "
                         "upstream makes no bit-identical cross-platform claim, and no upstream trajectory was "
                         "run or compared here.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact and actuator fidelity are the loaded MJCF's and are not validated: the step runs the "
                "loaded MuJoCo model through self._mojo.step (bigym/action_modes.py:250, "
                "bigym/bigym_env.py:471-472); the H1 model declares direct motor actuators "
                "(bigym/envs/xmls/h1/h1.xml:204-223), the floating base inserts MuJoCo position actuators "
                "(bigym/robots/floating_base.py:62-79) and the gripper uses a general actuator "
                "(bigym/envs/xmls/robotiq_2f85/2f85.xml:163-165), but no actuator gain, limit or contact "
                "parameter was validated and the upstream defines no sensor or noise model, so F2 is not claimed",
                "no MHS determinism claim: reset(seed) seeds numpy's global generator "
                "(bigym/bigym_env.py:371-390) and DrawerTopOpen adds no reset randomness "
                "(bigym/envs/cupboards.py:34-38), so the native trajectory repeats for one seed, but the "
                "Gymnasium bridge's state hash includes an incrementing episode counter "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and reset increments it (:1862), so successive "
                "seeded resets of one endpoint do not produce identical state hashes; no whole-path replay "
                "equality is claimed and no upstream trajectory was run or compared here",
                "no physical device was compared: the served task is the upstream BiGym benchmark environment "
                "(README.md:14-17), and this contract was not validated against a real H1, cabinet, gripper or "
                "measured trajectory, so F3 is not claimed",
                "no wall-clock pacing: realtime_factor 0; step runs round(500/control_frequency) physics "
                "substeps synchronously when called and contains no sleep (bigym/bigym_env.py:25, :95-98, "
                ":420-447, :466-472)",
                "snapshot and restore are not offered: the environment lifecycle is reset, step and close "
                "(bigym/bigym_env.py:392, :420, :498) and it defines no get_state/set_state; BaseCabinet's "
                "get_state/set_state (bigym/envs/props/cabintets.py:21-28) cover one prop, not the world",
                "the sim factory constructs DrawerTopOpen with JointPositionActionMode(floating_base=True, "
                "absolute=False) (driver.py _build_sim_env; action_mode is required at bigym/bigym_env.py:53-55 "
                "and the flags default at bigym/action_modes.py:188-194); the action space is built from the "
                "loaded H1 model at construction (bigym/bigym_env.py:106-108, bigym/action_modes.py:208-232), so "
                "other action modes, robots, floating-DOF sets, control frequencies or gripper configurations "
                "change the served shape and bounds",
                "the default ObservationConfig has no cameras and privileged information is off "
                "(bigym/utils/observation_config.py:49-55), so the served default observation has no "
                "camera/depth/privileged data or rendering; its arrays are the model's qpos/qvel and action state "
                "(bigym/bigym_env.py:252-288, :332-348)",
                "the upstream states no wall-clock duration for construction or a step; timestep_ms 2.0 is the "
                "physics timestep (bigym/bigym_env.py:28, :100) and the default control period of one such step "
                "(bigym/bigym_env.py:25, :59, :95-98), not a measured duration",
            ],
        },
    }
