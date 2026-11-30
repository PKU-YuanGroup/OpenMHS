"""OpenMHS driver for gh.yzqin/dexpoint-release: the DexPoint Allegro relocation simulation.

``AllegroRelocateRLEnv`` is a legacy ``gym.Env`` built in-process on SAPIEN
(``dexpoint/env/rl_env/relocate_env.py:16``): it has no transport, no serial port and no vendor SDK, so the card's
``family-config`` / ``GymnasiumDriver`` shape is the right one.  The class attributes only configure the family; the
``cap.world.step/reset/seed`` contract is derived from the environment's spaces by the gymnasium bridge.

The clone registers no Gymnasium id (its documented path constructs the class directly,
``example/example_use_state_only_env.py:22``), so ``backends["sim"]`` is ``_build_sim_env``: it imports the published
class and returns ``AllegroRelocateRLEnv()`` with the constructor defaults.  Those defaults are the default task
(``use_gui=False``, ``frame_skip=10``, the allegro_hand_xarm6_wrist_mounted_face_front robot, YCB and
``tomato_soup_can``; ``dexpoint/env/rl_env/relocate_env.py:17-19``) and state-only observations
(``use_visual_obs=False``; ``dexpoint/env/sim_env/relocate_env.py:14``).  The engine is SAPIEN at the 0.005 s
timestep (``dexpoint/env/sim_env/relocate_env.py:29``); a Vulkan renderer is created only when ``use_gui`` or
offscreen rendering is requested (``dexpoint/env/sim_env/constructor.py:33-40``), so this default backend is
headless.

The package is installed editable (``README.md:34``): ``setup.py:17`` uses ``find_packages()``, while the environment
lives under ``dexpoint/env`` (no ``__init__.py``, so a wheel omits it) and the robot/YCB assets are resolved from the
package root (``dexpoint/utils/common_robot_utils.py:99-107``, ``dexpoint/utils/ycb_object_utils.py:7-10``), which
``setup.py:19-27`` does not ship as package data.  The ``fake`` backend is this package's own pure-Python kinematic
stand-in (``fake.py``); the class-level ``fidelity`` describes that stand-in (F0), while
``fidelity_by_backend["sim"]`` describes the real SAPIEN environment (F1, no determinism claim).

Every Fact cites a line of the clone at the pinned commit (17f1e238bb120d92baabe8207494d48476fea289).  This package
is model-authored and unreviewed; the fake is checked here and the orchestrator's ``--backend sim`` run is the check
of the real environment.
"""

from mhs.driver import Fact, GymnasiumDriver

RELOCATE = "dexpoint/env/rl_env/relocate_env.py"
RL_BASE = "dexpoint/env/rl_env/base.py"
SIM_RELOCATE = "dexpoint/env/sim_env/relocate_env.py"
SIM_BASE = "dexpoint/env/sim_env/base.py"
YCB_UTILS = "dexpoint/utils/ycb_object_utils.py"
ROBOT_UTILS = "dexpoint/utils/common_robot_utils.py"
CONSTRUCTOR = "dexpoint/env/sim_env/constructor.py"
RENDER_UTILS = "dexpoint/utils/render_scene_utils.py"
#: Sim profile and step notes.  One control call is frame_skip 10 scene steps of 5 ms
#: (dexpoint/env/sim_env/relocate_env.py:28-29, dexpoint/env/rl_env/relocate_env.py:17,
#: dexpoint/env/rl_env/base.py:113, :155-164), a 50 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 5 ms (dexpoint/env/sim_env/relocate_env.py:28-29); one control call integrates "
    "frame_skip 10 scene steps of that timestep (dexpoint/env/rl_env/relocate_env.py:17; "
    "dexpoint/env/rl_env/base.py:113, :155-164), a 50 ms control period. timestep_ms is that control "
    "period. The step output counts control ticks; the physics steps inside a tick are not counted, "
    "because current_step increments once per control call (dexpoint/env/rl_env/base.py:164) and the "
    "pinned path establishes no readable elapsed physics clock (the scene timestep is read at "
    "dexpoint/env/rl_env/base.py:113 and :181)."
)


def _build_sim_env(**_options):
    """Build the real ``AllegroRelocateRLEnv()`` with its constructor defaults for the ``sim`` backend.

    The clone has no ``register``/``gym.register`` call; its own example constructs the class directly
    (``example/example_use_state_only_env.py:22``).  The constructor defaults are ``use_gui=False``,
    ``frame_skip=10``, the allegro_hand_xarm6_wrist_mounted_face_front robot, ``object_category="YCB"`` and
    ``object_name="tomato_soup_can"`` (``dexpoint/env/rl_env/relocate_env.py:17-19``); ``use_visual_obs`` defaults to
    False (``dexpoint/env/sim_env/relocate_env.py:14``), and a renderer is only created when ``use_gui`` or offscreen
    rendering is requested (``dexpoint/env/sim_env/constructor.py:33-40``), so the default path is headless.  The
    import is inside this function: the fake backend never imports SAPIEN.
    """
    from dexpoint.env.rl_env.relocate_env import AllegroRelocateRLEnv

    return AllegroRelocateRLEnv()


class DexPointAllegroRelocate(GymnasiumDriver):
    device_id = "dexpoint_allegro_relocate"
    native = "dexpoint.env.rl_env.relocate_env:AllegroRelocateRLEnv"
    #: ``sim`` is a callable: the clone registers no id, so the bridge gets the upstream class this factory builds.
    backends = {"fake": ".fake:FakeAllegroRelocateRLEnv", "sim": _build_sim_env}
    action_space_ref = f"{RL_BASE}:401-402"
    display_name = "DexPoint Allegro relocation (SAPIEN manipulation simulation)"
    vendor, model = "Yuzhe Qin et al.", "DexPoint 0.4.0"
    tags = ["dexpoint", "dexterous-manipulation", "allegro", "sapien", "simulation", "reinforcement-learning",
            "point-cloud"]
    facts = [
        Fact("The repository contains the simulated environment and training code for DexPoint",
             source="vendor_doc", ref="README.md:11-12"),
        Fact("The environment is constructed in-process from its Python class with keyword arguments, with no "
             "transport setup", source="upstream_code", ref="example/example_use_state_only_env.py:14-22"),
        Fact("AllegroRelocateRLEnv is the concrete environment; LabRelocateEnv and BaseRLEnv are its parents",
             source="upstream_code", ref=f"{RELOCATE}:16"),
        Fact("The constructor defaults the robot to allegro_hand_xarm6_wrist_mounted_face_front, the object "
             "category to YCB and the object to tomato_soup_can", source="upstream_code", ref=f"{RELOCATE}:17-19"),
        Fact("The default robot's configuration declares hand_dof 16 and arm_dof 6",
             source="upstream_code", ref="dexpoint/utils/common_robot_utils.py:53-56"),
        Fact("The action space is Box(low=-1, high=1) with shape (action_dim,)", source="upstream_code",
             ref=f"{RL_BASE}:400-402"),
        Fact("action_dim returns the robot's degree-of-freedom count", source="upstream_code", ref=f"{RL_BASE}:78-80"),
        Fact("The oracle state concatenates robot qpos (dof), palm position (3), object pose (7), object-to-tip "
             "offsets (12), contact flags (5), target offset (3), target quaternion (4) and target "
             "angle (1)", source="upstream_code", ref=f"{RELOCATE}:87-91"),
        Fact("For a state-only environment obs_dim is the length of the oracle state", source="upstream_code",
             ref=f"{RL_BASE}:314-319"),
        Fact("The observation space is a Box from -infinity to +infinity with obs_dim elements",
             source="upstream_code", ref=f"{RL_BASE}:404-408"),
        Fact("The SAPIEN scene timestep is 0.005 s", source="upstream_code", ref=f"{SIM_RELOCATE}:28-29"),
        Fact("One control step advances frame_skip simulation steps: control_time_step is the scene timestep times "
             "frame_skip", source="upstream_code", ref=f"{RL_BASE}:111-113"),
        Fact("The horizon is 200 control steps", source="upstream_code", ref=f"{RELOCATE}:155-157"),
        Fact("OBJECT_LIFT_LOWER_LIMIT is -0.03", source="upstream_code", ref=f"{RELOCATE}:13"),
        Fact("An episode is done when object_lift is below OBJECT_LIFT_LOWER_LIMIT",
             source="upstream_code", ref=f"{RELOCATE}:152-153"),
        Fact("step applies the action, updates the cached state and returns (observation, reward, done, info); at "
             "the horizon it sets done and info['TimeLimit.truncated']", source="upstream_code",
             ref=f"{RL_BASE}:204-217"),
        Fact("reset re-seeds when a seed is given, resets the internal state and returns the new observation",
             source="upstream_code", ref=f"{RELOCATE}:124-150"),
        Fact("The object start pose is drawn uniformly in x and y from (-0.1, 0.1) times randomness_scale at the "
             "object height", source="upstream_code", ref=f"{SIM_RELOCATE}:81-88"),
        Fact("The target pose is drawn uniformly in x and y from (-0.2, 0.2) times randomness_scale at height "
             "0.25", source="upstream_code", ref=f"{SIM_RELOCATE}:91-100"),
        Fact("seed installs the random generator and returns [seed]", source="upstream_code", ref=f"{RL_BASE}:57-59"),
        Fact("The reward gives 0.5 on contact, 10 times the lift clipped to 0..0.2, a 1.0 bonus above 0.02 lift "
             "plus 1/(0.04 + target distance), and divides the total by 10", source="upstream_code",
             ref=f"{RELOCATE}:100-122"),
        Fact("The thumb's finger reward scale is 0.04 and the other three tips use 0.01", source="upstream_code",
             ref=f"{RELOCATE}:52-53"),
        Fact("The package requires numpy, transforms3d, gym 0.25.2, sapien 2.1.0, open3d, imageio and torch, and "
             "declares Python 3.8 or newer", source="upstream_code", ref="setup.py:18-27"),
        Fact("The installation instructions download day.ktx and place it at assets/misc/ktx/day.ktx",
             source="vendor_doc", ref="README.md:37-39"),
        Fact("The README installs the package editable with pip install -e .", source="vendor_doc",
             ref="README.md:34"),
        Fact("setup.py uses find_packages(), and the environment class is in dexpoint/env/rl_env/relocate_env.py, a "
             "directory without an __init__.py, so an ordinary wheel leaves the env modules out",
             source="upstream_code", ref="setup.py:17"),
        Fact("The constructor defaults use_gui=False, frame_skip=10, the allegro_hand_xarm6_wrist_mounted_face_front "
             "robot, object_category YCB and object_name tomato_soup_can", source="upstream_code",
             ref=f"{RELOCATE}:17-19"),
        Fact("LabRelocateEnv defaults use_visual_obs=False, so the state-only path requests no offscreen renderer",
             source="upstream_code", ref=f"{SIM_RELOCATE}:13-14"),
        Fact("The engine is created unconditionally and a VulkanRenderer only when use_gui or offscreen rendering "
             "is requested", source="upstream_code", ref=f"{CONSTRUCTOR}:33-40"),
        Fact("The robot URDF and YCB meshes are resolved from the assets directory beside the dexpoint package",
             source="upstream_code", ref=f"{ROBOT_UTILS}:99-107"),
        Fact("The YCB root is the assets/ycb directory beside the dexpoint package", source="upstream_code",
             ref=f"{YCB_UTILS}:7-10"),
        Fact("render_scene_utils imports open3d at module scope and is imported by the environment module",
             source="upstream_code", ref=f"{RENDER_UTILS}:5"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation and state stay readable")
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The deployed backend is the
    #: pure-Python kinematic stand-in in fake.py, so the level is F0: it has no rigid-body dynamics or contacts.
    fidelity = {
        "engine": "analytic:dexpoint-allegro-relocate-stand-in",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the object and target draw, and the stand-in is "
                     "deterministic after that; the fake draws with Python's random module while upstream draws "
                     "with numpy's generator, so one seed gives different poses on the two",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no dynamics: the stand-in advances a step counter and integrates the first three action values into "
            "a palm position; it models no rigid-body motion, contact, friction, actuator or sensor, and the "
            "object and target stay at their reset poses",
            "the observation has the upstream layout but its fingertip offsets, contact flags, object height and "
            "quaternion are fixed placeholders that no collision engine computes, and only the first three action "
            "values move the palm; the hand values are recorded as qpos",
            "the initial object and target poses use Python's random module, upstream uses numpy's generator, so "
            "a seed gives different poses on the two",
            "timestep_ms 50.0 is the upstream control step (0.005 s scene timestep x the constructor default "
            "frame_skip 10 at dexpoint/env/rl_env/relocate_env.py:17); the stand-in only counts steps",
            "the stand-in was never compared with a SAPIEN run; the sim backend is the real SAPIEN/PhysX model "
            "described by fidelity_by_backend['sim']",
            "no rendering, visual observation, imagination buffers or passive environment checker is modelled",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002), selected for ``--backend sim``.  The sim factory
    #: builds the published class with its constructor defaults; the class-level ``fidelity`` above stays the fake's
    #: honest F0 contract.  Each value cites the pinned source or the bridge code that executes it:
    #: * engine ``sapien:2.1.0``: ``setup.py:23`` pins ``sapien==2.1.0``, ``dexpoint/env/sim_env/base.py:6`` imports
    #:   ``sapien.core`` and ``dexpoint/env/sim_env/relocate_env.py:28`` creates the scene from ``self.engine``.
    #:   The clone does not name the physics backend below SAPIEN, so no PhysX version is claimed.
    #: * fidelity_level F1: ``BaseRLEnv.setup`` loads the xArm6/Allegro URDF and collects collision links
    #:   (``dexpoint/env/rl_env/base.py:87-113``); ``arm_sim_step`` advances the scene ten times per control step
    #:   (``dexpoint/env/rl_env/base.py:161-164``) and ``update_cached_state`` reads contact impulses
    #:   (``dexpoint/env/rl_env/relocate_env.py:67-80``, ``dexpoint/env/sim_env/base.py:90-114``).  The actuator is an
    #:   ideal PD drive and no sensor or measurement-noise model is present, so F2/F3 are not claimed.
    #: * determinism none, seed_control parameter: ``reset(seed)`` calls ``self.seed(seed)``
    #:   (``dexpoint/env/rl_env/relocate_env.py:124-127``); the executed ``seed`` is ``BaseRLEnv.seed``
    #:   (``dexpoint/env/rl_env/base.py:57-59``), which seeds numpy's ``RandomState``
    #:   (``dexpoint/utils/random_utils.py:10-18``) before the object and target draws
    #:   (``dexpoint/env/sim_env/relocate_env.py:81-101``).  ``cap.world.seed.v1`` stores the seed and applies it to
    #:   the next reset (``MHS/sdk/src/mhs/bridge/gymnasium.py:1791-1800``, ``:2160-2166``).  But the bridge's state
    #:   hash includes an incrementing episode counter and the tick
    #:   (``MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761``, ``:2226``), so successive seeded resets of one endpoint
    #:   do not produce identical state hashes; contact-solver replay equality was not tested.
    #: * timestep_ms 50.0: the control period, so ``ticks`` times ``timestep_ms`` is the simulated time.
    #:   ``LabRelocateEnv.__init__`` calls ``self.scene.set_timestep(0.005)``
    #:   (``dexpoint/env/sim_env/relocate_env.py:29``).  The constructor default ``frame_skip`` is 10
    #:   (``dexpoint/env/rl_env/relocate_env.py:17``); ``setup`` selects ``arm_sim_step``
    #:   (``dexpoint/env/rl_env/base.py:115-119``) and that step runs ``frame_skip`` ``scene.step`` calls
    #:   (``dexpoint/env/rl_env/base.py:161-164``), ten steps of 5 ms.  ``physics_ticks_v1`` is not
    #:   declared.  The scene exposes its timestep (``dexpoint/env/rl_env/base.py:113``, ``:181``) and
    #:   ``current_step`` increments once per control call (``dexpoint/env/rl_env/base.py:164``).  The
    #:   pinned path establishes no readable elapsed physics clock, so the steps inside a tick are not
    #:   counted and the step output counts control ticks.  The profile ``operating_notes`` and the step
    #:   notes name both numbers.
    #: * realtime_factor 0 and clock lockstep: ``arm_sim_step`` advances the scene only when called and contains no
    #:   sleep (``dexpoint/env/rl_env/base.py:141-164``); the bridge runs one ``env.step`` per requested tick
    #:   (``MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282``).
    #: * reset partial: ``reset_internal`` restores the packed scene and rerandomises the object and target
    #:   (``dexpoint/env/rl_env/base.py:186-192``); ``reset`` then restores joint positions, the position drive
    #:   target and the robot pose (``dexpoint/env/rl_env/relocate_env.py:129-149``).  The step path writes a
    #:   drive-velocity target (``dexpoint/env/rl_env/base.py:155-164``) and later resets unpack the packed
    #:   scene (``dexpoint/env/rl_env/base.py:186-192``).  Those lines leave the contents of that packed state
    #:   unestablished, so coverage of drive-velocity targets is unverified and the level is ``partial``.
    #: * snapshot_restore false: the clone has no public ``get_state``/``set_state`` method and the driver declares
    #:   no ``checkpoint_by_backend``; ``scene.pack``/``unpack`` are used only inside ``reset_internal``
    #:   (``dexpoint/env/rl_env/base.py:186-192``).
    fidelity_by_backend = {
        "sim": {
            "engine": "sapien:2.1.0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) re-seeds the environment's numpy RandomState before the object and target "
                         "poses are drawn (dexpoint/env/rl_env/relocate_env.py:124-127, "
                         "dexpoint/env/rl_env/base.py:57-59, dexpoint/utils/random_utils.py:10-18, "
                         "dexpoint/env/sim_env/relocate_env.py:81-101), and step draws no random number; "
                         "cap.world.seed.v1 stores the seed for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1791-1800, :2160-2166). No MHS determinism is "
                         "claimed: the Gymnasium bridge's state hash counts an incrementing episode and the tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so successive seeded resets of one "
                         "endpoint do not produce identical state hashes, and replay equality of the contact solver "
                         "was not tested here.",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "A tick is one control call that integrates frame_skip 10 scene steps of 5 ms, a 50 ms control "
                "period, and timestep_ms names that control period: the scene is created and its timestep set to "
                "0.005 s (dexpoint/env/sim_env/relocate_env.py:28-29), the constructor default frame_skip is 10 "
                "(dexpoint/env/rl_env/relocate_env.py:17), setup selects arm_sim_step "
                "(dexpoint/env/rl_env/base.py:115-119) and that step writes the drive targets, runs frame_skip "
                "scene.step calls and increments current_step once (dexpoint/env/rl_env/base.py:155-164). The "
                "physics steps inside a tick are not counted and the step output counts control ticks, because "
                "current_step increments once per control call (dexpoint/env/rl_env/base.py:164), the bridge runs "
                "one env.step per requested tick and adds one to the output tick per call "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282, :3296, :3467-3468), and the pinned path "
                "establishes no readable elapsed physics clock: the scene members this environment reads are the "
                "timestep interval (dexpoint/env/rl_env/base.py:113, :181) and a search of dexpoint/env found no "
                "elapsed-time attribute",
                "F1, not F3: the rigid-body scene uses the engine's contact solver plus the code's hand-set PD "
                "gains, collision materials and densities (dexpoint/utils/common_robot_utils.py:119-149, "
                "dexpoint/utils/ycb_object_utils.py:77-81, dexpoint/env/sim_env/relocate_env.py:129-130, :165); none "
                "of these were identified from or validated against the physical Allegro hand and xArm6, and no "
                "sensor or measurement-noise model is simulated",
                "the default scene is state-only: LabRelocateEnv defaults use_visual_obs to False "
                "(dexpoint/env/sim_env/relocate_env.py:13-15), and setup then chooses the oracle state and skips "
                "add_default_scene_light (dexpoint/env/rl_env/base.py:121-127), so day.ktx is not loaded on this "
                "path and no camera, RGB, depth or point-cloud observation is bound; a Vulkan renderer is created "
                "only when use_gui or offscreen rendering is requested (dexpoint/env/sim_env/constructor.py:33-40)",
                "no snapshot/restore: the environment has no public get_state/set_state; reset_internal uses "
                "scene.pack/unpack internally only (dexpoint/env/rl_env/base.py:186-192) and the bridge binds no "
                "checkpoint profile",
                "no wall-clock pacing: realtime_factor 0 and only commands advance simulated time",
                "the episode ends when object_lift falls below -0.03 m (dexpoint/env/rl_env/relocate_env.py:13, "
                ":152-153); at 200 control steps the upstream puts TimeLimit.truncated in info "
                "(dexpoint/env/rl_env/relocate_env.py:155-157, dexpoint/env/rl_env/base.py:212-217) and the legacy "
                "4-tuple makes the bridge report that done flag as terminated, not truncated "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028)",
                "the upstream was not compared with a physical robot and no real-world trajectory was recorded",
                "the pinned source pins SAPIEN 2.1.0 (setup.py:23) and creates a sapien.Engine "
                "(dexpoint/env/sim_env/constructor.py:33) but does not name the underlying physics backend, its "
                "version or its solver settings, so this contract claims no PhysX version",
                "no determinism claim: reset(seed) seeds numpy's RandomState before the object and target draws "
                "(dexpoint/env/rl_env/relocate_env.py:124-127, dexpoint/env/rl_env/base.py:57-59, "
                "dexpoint/utils/random_utils.py:10-18, dexpoint/env/sim_env/relocate_env.py:81-101) and step draws "
                "no random number, but the Gymnasium bridge's state hash includes an incrementing episode counter "
                "and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2226), so successive seeded resets of one "
                "endpoint do not produce identical state hashes; the contact solver's reproducibility and replay "
                "equality were not tested here",
                "Reset restores packed scene state, resamples object and goal poses, and reinitializes the robot "
                "pose and position targets. Coverage of drive-velocity targets is unverified "
                "(dexpoint/env/rl_env/base.py:186-192, dexpoint/env/rl_env/relocate_env.py:129-149; the step path "
                "writes the drive-velocity target at dexpoint/env/rl_env/base.py:155-164)",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        super()._fill_model(model, instance, problems)
        # The fake backend keeps the contract it already publishes.  These notes exist only on the sim model.
        # The family writes operating_notes and the step binding's timing notes only from a physics_ticks_v1
        # descriptor.  This backend does not declare one: the pinned path has no readable elapsed physics clock.
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step.title = _SIM_STEP_NOTE
        step.semantics = {"notes": _SIM_STEP_NOTE}
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
