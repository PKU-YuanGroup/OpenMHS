"""OpenMHS driver for gh.mani-skill/maniskill: the TriFingerRotateCubeLevel0-v1 environment.

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives
``cap.world.step.v1`` (``{ticks, action}`` with an action derived from the environment's action space),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from it.  The task card's entry
symbol ``mani_skill.envs.tasks.rotate_cube:RotateCubeEnvLevel0`` is the upstream class; the default controller is
``pd_joint_delta_pos`` (the first controller config), whose nine joint deltas are normalised to the action space
[-1, 1].

The device is simulated (R0): there is no hardware backend, no machine e-stop path and no operator-required limit.
The ``fake`` backend is this package's pure-Python kinematic stand-in (fake.py).  The ``sim`` backend is the real
upstream environment, built by ``gymnasium.make(env_id)`` (``GymnasiumDriver.open_native``) after importing the module
whose decorator registers the id: ``env_module = "mani_skill.envs.tasks.rotate_cube"`` runs the ``@register_env`` at
``mani_skill/envs/tasks/rotate_cube.py:351``, whose ``gym.register`` call is
``mani_skill/utils/registration.py:242-249``.  ``env_kwargs`` selects the upstream PhysX CPU physics and disables
rendering (``mani_skill/envs/sapien_env.py:95-109``).  The pinned source does not state whether SAPIEN still needs a
Vulkan device to create the URDF render materials when rendering is disabled; the fix directory therefore asks for
the Mesa lavapipe image.  On 2026-10-29 the sim path was declared here and was not installed in this authoring
workspace.  ``sim.lock.json`` records the later real-simulator run (2026-11-29, SAPIEN 3.0.3).  The fake remains
the backend this package's check runs.

The ``fidelity`` attribute is the contract of the fake model as deployed (spec 05-fidelity FID-002).  The fake is
kinematic, so it declares F0 and says in its gaps that it has no rigid-body dynamics, contacts or actuators and that it
was never run against the upstream SAPIEN simulation.  ``fidelity_by_backend["sim"]`` is the real simulator's contract.
Every fact cites a line of the clone at the pinned commit 62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3.  This package is
model-authored and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

ROTATE_CUBE = "mani_skill/envs/tasks/rotate_cube.py"
TRIFINGER = "mani_skill/agents/robots/trifingerpro/trifingerpro.py"
PD_JOINT_POS = "mani_skill/agents/controllers/pd_joint_pos.py"
BASE_AGENT = "mani_skill/agents/base_agent.py"
GYM_UTILS = "mani_skill/utils/gym_utils.py"
SAPIEN_ENV = "mani_skill/envs/sapien_env.py"
SIM_TYPES = "mani_skill/utils/structs/types.py"
REGISTRATION = "mani_skill/utils/registration.py"
BACKEND = "mani_skill/envs/utils/system/backend.py"
TRIFINGER_URDF = "mani_skill/assets/robots/trifinger/trifingerpro.urdf"
TABLE_URDF = "mani_skill/assets/robots/trifinger/table_without_border.urdf"
#: Sim profile and step notes.  One env.step is five PhysX steps of 10 ms
#: (mani_skill/utils/structs/types.py:83-86, mani_skill/envs/sapien_env.py:279-282,
#: :1132-1137, :1236), a 50 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 10 ms (mani_skill/utils/structs/types.py:83-86; "
    "mani_skill/envs/sapien_env.py:475-477, :1236); one control call integrates five PhysX steps "
    "(mani_skill/envs/sapien_env.py:279-282, :1132-1137), a 50 ms control period. "
    "timestep_ms is that control period. The step output counts control ticks; the physics steps "
    "inside a tick are not counted, because elapsed_steps advances once per env.step "
    "(mani_skill/envs/sapien_env.py:490-492, :1057) and sim_timestep is the physics dt, not a clock "
    "of progress inside the call."
)


class TriFingerRotateCube(GymnasiumDriver):
    device_id = "trifinger-rotate-cube"
    env_id = "TriFingerRotateCubeLevel0-v1"
    #: Importing this module runs @register_env at mani_skill/envs/tasks/rotate_cube.py:351, which calls
    #: gym.register at mani_skill/utils/registration.py:242-249 for TriFingerRotateCubeLevel0-v1.
    env_module = "mani_skill.envs.tasks.rotate_cube"
    #: The upstream constructor's CPU and headless switches: physx_cpu is sapien.Device("cpu")
    #: (mani_skill/envs/utils/system/backend.py:58-60) and render_backend "none" sets render_device None
    #: (backend.py:87-88); the auto default also picks physx_cpu for one environment (sapien_env.py:232-236).
    env_kwargs = {"sim_backend": "physx_cpu", "render_backend": "none"}
    native = "mani_skill.envs.tasks.rotate_cube:RotateCubeEnvLevel0"
    backends = {"fake": ".fake:FakeRotateCubeEnv"}
    action_space_ref = f"{GYM_UTILS}:110-112"
    display_name = "ManiSkill TriFingerRotateCubeLevel0-v1 (simulated)"
    vendor, model = "ManiSkill", "TriFingerRotateCubeLevel0-v1"
    tags = ["mani-skill", "trifinger", "rotate-cube", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("TriFingerRotateCubeLevel0-v1 is registered with max_episode_steps=250", source="upstream_code",
             ref=f"{ROTATE_CUBE}:351"),
        Fact("The task's default robot is \"trifingerpro\"", source="upstream_code", ref=f"{ROTATE_CUBE}:57"),
        Fact("TriFingerPro's active joint list names the nine finger joints: base-to-upper, upper-to-middle and "
             "middle-to-lower for each of the 0, 120 and 240 degree fingers", source="upstream_code",
             ref=f"{TRIFINGER}:42-56"),
        Fact("The controller configs list pd_joint_delta_pos first", source="upstream_code",
             ref=f"{TRIFINGER}:144-145"),
        Fact("A control_mode of None selects the first supported control mode", source="upstream_code",
             ref=f"{BASE_AGENT}:106-109"),
        Fact("The pd_joint_delta_pos controller bounds each joint delta to -0.1 to 0.1 and applies it as a delta",
             source="upstream_code", ref=f"{TRIFINGER}:103-110"),
        Fact("PDJointPosControllerConfig normalises the action space by default", source="upstream_code",
             ref=f"{PD_JOINT_POS}:131"),
        Fact("A normalised action space is Box(-1, 1) with the shape of the controller's joint action space",
             source="upstream_code", ref=f"{GYM_UTILS}:110-112"),
        Fact("The environment's action space is the agent controller's action space and the single action space is "
             "its unbatched form", source="upstream_code", ref=f"{BASE_AGENT}:298-320"),
        Fact("The task's size parameter is 0.065 m and its goal_radius is 0.02 m", source="upstream_code",
             ref=f"{ROTATE_CUBE}:39-44"),
        Fact("Success requires the object-to-goal position distance below 0.02 m and the quaternion difference below "
             "0.1 rad", source="upstream_code", ref=f"{ROTATE_CUBE}:224-230"),
        Fact("The dense reward is clamped to -15 to 15 and set to 15 on success", source="upstream_code",
             ref=f"{ROTATE_CUBE}:340-341"),
        Fact("The normalised dense reward is dense/(2*15)+0.5, so it lies in 0 to 1", source="upstream_code",
             ref=f"{ROTATE_CUBE}:344-347"),
        Fact("The supported reward modes are normalized_dense, dense, sparse and none, in that order",
             source="upstream_code", ref=f"{SAPIEN_ENV}:128"),
        Fact("A reward_mode of None selects the first supported reward mode", source="upstream_code",
             ref=f"{SAPIEN_ENV}:298-300"),
        Fact("The simulation runs at sim_freq 100 Hz and control_freq 20 Hz; every control step contains "
             "sim_freq/control_freq simulation steps", source="upstream_code", ref=f"{SIM_TYPES}:83-86"),
        Fact("The control timestep is 1/control_freq and the simulation timestep is 1/sim_freq", source="upstream_code",
             ref=f"{SAPIEN_ENV}:474-482"),
        Fact("The supported observation modes start with state", source="upstream_code", ref=f"{SAPIEN_ENV}:124"),
        Fact("An obs_mode of None selects the first supported observation mode", source="upstream_code",
             ref=f"{SAPIEN_ENV}:284-286"),
        Fact("A state observation is the agent's proprioception plus the task's extra observations",
             source="upstream_code", ref=f"{SAPIEN_ENV}:547-552"),
        Fact("The default proprioception is the robot's qpos and qvel, plus a controller state when it is non-empty",
             source="upstream_code", ref=f"{BASE_AGENT}:339-347"),
        Fact("The RotateCube task adds goal_pos, goal_q, obj_p and obj_q to the extra observation", source="upstream_code",
             ref=f"{ROTATE_CUBE}:253-263"),
        Fact("A state observation is flattened with flatten_state_dict before it is returned", source="upstream_code",
             ref=f"{SAPIEN_ENV}:536-539"),
        Fact("Importing mani_skill.envs.tasks.rotate_cube runs the decorator at mani_skill/envs/tasks/rotate_cube.py:351, "
             "whose gym.register call is mani_skill/utils/registration.py:242-249", source="upstream_code",
             ref=f"{REGISTRATION}:242-249"),
        Fact("mani_skill/__init__.py:70 runs from .envs import *, so importing the registration module loads the envs "
             "package", source="upstream_code", ref="mani_skill/__init__.py:70"),
        Fact("The environment constructor defaults num_envs to 1 and sim_backend to auto", source="upstream_code",
             ref=f"{SAPIEN_ENV}:191-210"),
        Fact("sim_backend auto selects physx_cpu when num_envs is 1", source="upstream_code",
             ref=f"{SAPIEN_ENV}:232-236"),
        Fact("physx_cpu builds sapien.Device(\"cpu\") and torch.device(\"cpu\")", source="upstream_code",
             ref=f"{BACKEND}:58-60"),
        Fact("The Linux install requires sapien>=3.0.3", source="upstream_code", ref="setup.py:50"),
        Fact("render_backend \"none\" sets the render device to None", source="upstream_code", ref=f"{BACKEND}:87-88"),
        Fact("BaseEnv imports sapien.render and sapien.utils.viewer.control_window at module scope",
             source="upstream_code", ref=f"{SAPIEN_ENV}:10-13"),
        Fact("With render_backend none the scene creates no RenderSystem", source="upstream_code",
             ref=f"{SAPIEN_ENV}:1216-1224"),
        Fact("Sensors are set up only when the scene can render, and the viewer opens only for render_mode human",
             source="upstream_code", ref=f"{SAPIEN_ENV}:749-751"),
        Fact("The TriFingerPro URDF declares the finger materials", source="upstream_code",
             ref=f"{TRIFINGER_URDF}:16-29"),
        Fact("The table URDF declares a material and assigns it to the table visual", source="upstream_code",
             ref=f"{TABLE_URDF}:9-19"),
        Fact("The constructor resets with the fixed seeds 2022..2022+num_envs-1", source="upstream_code",
             ref=f"{SAPIEN_ENV}:318-325"),
        Fact("reset(seed) sets the main RNG, the episode RNG and torch's RNG for episode initialization",
             source="upstream_code", ref=f"{SAPIEN_ENV}:911-953"),
        Fact("TriFingerPro adds tip_poses (21 values) and tip_velocities (9 values) to the default qpos/qvel "
             "proprioception", source="upstream_code", ref=f"{TRIFINGER}:157-164"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch; the last world state stays readable")
    #: The contract of the fake model as deployed (spec 05-fidelity section 2).  The fake is a kinematic stand-in,
    #: not SAPIEN; the bridge derives no timestep for it (it has no ``dt`` attribute), so its one-step-per-call model
    #: uses the 50 ms control period of the real sim 100 Hz / control 20 Hz, written out from the cited lines.
    fidelity = {
        "engine": "gymnasium:TriFingerRotateCubeLevel0-v1 (custom kinematic stand-in)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the initial joints and the goal sample and the fake's "
                     "dynamics are deterministic, so this package repeats a trajectory for one seed; upstream draws "
                     "from torch/numpy generators, so a seed does not give the same trajectory on the two",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no rigid-body dynamics, contacts, friction, actuators or constraints: the fake moves the nine finger "
            "joints and the cube by a direct kinematic update (F0)",
            "the fake observation is a flat 32-value vector laid out like the default state observation (9 qpos, "
            "9 qvel, 3 goal_pos, 4 goal_q, 3 obj_p, 4 obj_q), but every value comes from the kinematic stand-in, not "
            "from SAPIEN/PhysX",
            "the fake samples initial joints and the goal with Python's random.Random while upstream uses "
            "torch/numpy generators, so one seed does not reproduce an upstream trajectory",
            "rendering, cameras, sensor data and visual observation modes are not modelled; the fake serves the "
            "default state observation only",
            "no wall-clock pacing: realtime_factor 0 and ticks advance simulated time by the 50 ms control step only",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state pair",
        ],
    }
    #: The sim backend is the real SAPIEN environment, not the fake; this entry overrides the class-level fake contract
    #: for that backend.  Each numeric/behavioural claim carries the clone line that states it where the clone states it;
    #: a value the pinned source does not state is named as such in the gaps.
    fidelity_by_backend = {
        "sim": {
            "engine": (
                "sapien:3.0.3 PhysX CPU (physx_cpu), TriFingerRotateCubeLevel0-v1 "
                "(mani_skill/envs/sapien_env.py:1221-1227; mani_skill/envs/utils/system/backend.py:58-60; "
                "setup.py:50). Recorded deployment sapien==3.0.3 (sim.lock.json:38,118). "
                "The pinned clone does not specify the bundled PhysX version."
            ),
            #: F1: PhysX rigid-body contacts on the dynamic cube (rotate_cube.py:102-109) and the PD joint actuators
            #: (trifingerpro.py:103-110); no validation against a physical TriFinger.
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": (
                    "reset(seed) sets the main RNG and the episode RNG and seeds torch's RNG for the episode "
                    "initialization (mani_skill/envs/sapien_env.py:911-922, :950-953); without a seed the episode "
                    "RNG is only reseeded when enhanced_determinism is enabled, and the served environment leaves "
                    "it false (:209, :1007-1012). The pinned replay guide reports that replaying actions can fail "
                    "due to non-determinism in simulation (docs/source/user_guide/datasets/replay.md:107), and the "
                    "Gymnasium bridge's state hash also carries an incrementing episode counter "
                    "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760). No bit-identical replay is claimed."
                ),
            },
            #: One env.step is one control call of sim_freq/control_freq = 5 PhysX steps
            #: (sapien_env.py:282, :1132-1137; types.py:83-86) of self.scene.px.timestep = 1/sim_freq
            #: (sapien_env.py:1236). sim_timestep is that dt (sapien_env.py:475-477). physics_ticks_v1 is
            #: not declared: elapsed_steps is a torch.Tensor that advances once per control call
            #: (sapien_env.py:490-492, :1057) and cannot establish physics progress inside the call.
            #: timestep_ms is the 50 ms control period, so ticks times timestep_ms is the simulated time.
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            #: Default single-environment reset (num_envs stays 1). The served path selects that environment,
            #: clears the episode counter and velocities, initializes the episode and resets the controllers.
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "A tick is one env.step control call that integrates five PhysX steps of 10 ms "
                "(sim_freq 100 Hz, control_freq 20 Hz), a 50 ms control period, and timestep_ms names that "
                "control period (mani_skill/utils/structs/types.py:83-86; mani_skill/envs/sapien_env.py:279-282, "
                ":474-482, :1132-1137, :1236). The steps inside a tick are not counted and the step output counts "
                "control ticks, because elapsed_steps is a torch.Tensor that advances once per control call "
                "(mani_skill/envs/sapien_env.py:490-492, :1057) and cannot establish physics progress inside that "
                "call; sim_timestep (mani_skill/envs/sapien_env.py:475-477) is the physics dt, not a clock.",
                "the default single-environment reset is full: with no options env_idx, reset selects "
                "torch.arange(0, num_envs) and the constructor default num_envs is 1 "
                "(mani_skill/envs/sapien_env.py:193,904-909), zeroes _elapsed_steps and calls _clear_sim_state "
                "and agent.reset (:927-938), zeroes dynamic-actor and articulation velocities (:1031-1040), "
                "then calls _initialize_episode and resets the controller (:950-972). RotateCube sets the cube "
                "pose, the goal pose and prev_norms, and _initialize_episode calls _initialize_agent "
                "(mani_skill/envs/tasks/rotate_cube.py:121-136; the robot qpos and pose are set at :236-251)",
                "rendering is disabled with render_backend=\"none\" (mani_skill/envs/sapien_env.py:102-109; "
                "mani_skill/envs/utils/system/backend.py:87-88), and the scene creates no RenderSystem when the "
                "render device is None (mani_skill/envs/sapien_env.py:1223-1224), so no rendered frames are served; "
                "the pinned source does not state whether SAPIEN still requires a Vulkan device to create the URDF "
                "render materials in this mode (searched sapien_env.py:10-13,102-109,1216-1224 and the URDF "
                "materials at mani_skill/assets/robots/trifinger/trifingerpro.urdf:16-29 and "
                "table_without_border.urdf:9-19), and the fix directory's graphics.txt requests Mesa's software "
                "Vulkan (lavapipe)",
                "no camera, sensor data or visual observation mode is served: obs_mode defaults to state "
                "(mani_skill/envs/sapien_env.py:124,284-286), sensors are set up only when the scene can render "
                "(:749-751), and the state observation is flattened (:536-539)",
                "no protocol snapshot: snapshot_restore is false and no checkpoint_by_backend is configured, although "
                "the environment exposes get_state/set_state (mani_skill/envs/sapien_env.py:1281-1320)",
                "no wall-clock pacing: realtime_factor 0",
                "contact, actuator and controller fidelity are SAPIEN PhysX and the PD controller's (dynamic cube "
                "with collision at mani_skill/envs/tasks/rotate_cube.py:102-109; pd_joint_delta_pos at "
                "mani_skill/agents/robots/trifingerpro/trifingerpro.py:103-110; normalised action space at "
                "mani_skill/agents/controllers/pd_joint_pos.py:131); not validated against a physical TriFinger",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        super()._fill_model(model, instance, problems)
        # The fake backend keeps the contract it already publishes.  These notes exist only on the sim model.
        # The family writes operating_notes and the step binding's timing notes only from a physics_ticks_v1
        # descriptor.  This backend does not declare one: elapsed_steps advances once per control call.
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
