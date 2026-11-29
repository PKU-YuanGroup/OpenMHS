"""OpenMHS driver for gh.vikashplus/robohive: the FrankaReachFixed-v0 environment (a Gymnasium family driver).

The environment is ``robohive.envs.arms.reach_base_v0:ReachBaseV0`` registered by robohive as
``FrankaReachFixed-v0`` (robohive/envs/arms/__init__.py:21-24).  A GymnasiumDriver is configuration only: the bridge
derives the contract from the environment's spaces and serves ``cap.world.step.v1`` with ``{ticks, action}``, where
the action is a ``Box`` over the normalized joint commands (``{"values": [...]}``), ``cap.world.reset.v1`` with
``{seed, options}`` and ``cap.world.seed.v1`` with ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python kinematic stand-in for the registered environment (see fake.py).
``backends`` names only that fake.  A backend name the class does not list (``sim``) is served by
``gymnasium.make("FrankaReachFixed-v0")`` (GymnasiumDriver.open_native) after the bridge imports ``env_module``.
Importing ``robohive.envs.arms`` runs the module-level ``register(id='FrankaReachFixed-v0', ...)``
(robohive/envs/arms/__init__.py:21-31).  Importing any ``robohive`` submodule first runs ``robohive/__init__.py``,
which imports that same module again (robohive/__init__.py:41).  That path needs the upstream package, MuJoCo and the
scene assets and was not run here.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): fake.py is a pure Python
kinematic stand-in, never calls MuJoCo and is F0.  ``fidelity_by_backend["sim"]`` is the REAL simulator's complete
contract: the registered environment steps MuJoCo through dm_control's Physics
(robohive/physics/mj_sim_scene.py:50-54), so it is F1.  Every rule and number cites a line of the clone at the pinned
commit (6c14798e48b9904dd8c9151837a1d2468b87bcf3).  This package is model-authored and unreviewed: it is checked on
the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

REACH = "robohive/envs/arms/reach_base_v0.py"
ENV_BASE = "robohive/envs/env_base.py"
ARMS_INIT = "robohive/envs/arms/__init__.py"
ROBOT = "robohive/robot/robot.py"
SIM_SCENE = "robohive/physics/sim_scene.py"
MJ_SIM_SCENE = "robohive/physics/mj_sim_scene.py"
SCENE = "robohive/envs/arms/franka/assets/franka_reach_v0.xml"


class FrankaReachFixed(GymnasiumDriver):
    device_id = "robohive-franka-reach"
    env_id = "FrankaReachFixed-v0"
    #: Importing this module runs register(id='FrankaReachFixed-v0', ...) at module scope (arms/__init__.py:21).
    env_module = "robohive.envs.arms"
    native = "robohive.envs.arms.reach_base_v0:ReachBaseV0"
    backends = {"fake": ".fake:FakeReachBaseV0"}
    display_name = "RoboHive FrankaReachFixed-v0 (MuJoCo manipulation environment)"
    vendor, model = "Vikash Kumar (vikashplus)", "FrankaReachFixed-v0"
    tags = ["robohive", "franka", "reach", "manipulation", "reinforcement-learning", "mujoco", "simulation",
            "gymnasium"]
    facts = [
        Fact("Importing robohive.envs.arms runs register(id='FrankaReachFixed-v0', "
             "entry_point='robohive.envs.arms.reach_base_v0:ReachBaseV0') at module scope",
             source="upstream_code", ref=f"{ARMS_INIT}:21-23"),
        Fact("FrankaReachFixed-v0 is registered with entry point robohive.envs.arms.reach_base_v0:ReachBaseV0 and "
             "max_episode_steps=50", source="upstream_code", ref=f"{ARMS_INIT}:21-24"),
        Fact("ReachBaseV0 declares the observation keys qp_robot, qv_robot and reach_err", source="upstream_code",
             ref=f"{REACH}:17-19"),
        Fact("The observation is the full qpos and qvel as qp_robot and qv_robot plus reach_err, the target site "
             "position minus the robot site position", source="upstream_code", ref=f"{REACH}:74-81"),
        Fact("The dense reward weights are reach -1.0, bonus 4.0 and penalty -50", source="upstream_code",
             ref=f"{REACH}:22-26"),
        Fact("The reach task uses far_th 1.0 and counts a bonus below 0.1 and 0.05: solved is reach_dist < 0.050 and "
             "done is reach_dist > 1.0", source="upstream_code", ref=f"{REACH}:85-96"),
        Fact("The environment normalizes actions by default (normalize_act=True) and builds the action space as "
             "gym.spaces.Box(-1, 1) of sim.model.nu elements", source="upstream_code", ref=f"{ENV_BASE}:97-99"),
        Fact("The observation space is a gym.spaces.Box of -10 to 10 for every element of the observation vector",
             source="upstream_code", ref=f"{ENV_BASE}:139"),
        Fact("MujocoEnv.step clips the action to the action space before it is sent to the robot",
             source="upstream_code", ref=f"{ENV_BASE}:254-260"),
        Fact("Under gymnasium, reset returns (observation, {})", source="upstream_code", ref=f"{ENV_BASE}:512-513"),
        Fact("Under gymnasium, the step result is the five-tuple (obs, reward, terminal, False, info)",
             source="upstream_code", ref=f"{ENV_BASE}:279-282"),
        Fact("The registration comment gives 50 steps of 40 skips at 2 ms, i.e. a 0.08 s environment step and a 4 s "
             "episode", source="upstream_code", ref=f"{ARMS_INIT}:24"),
        Fact("ReachBaseV0 defaults frame_skip to 40", source="upstream_code", ref=f"{REACH}:53"),
        Fact("dt is the model timestep multiplied by frame_skip", source="upstream_code", ref=f"{ENV_BASE}:521-522"),
        Fact("The observation vector is built by concatenating the declared observation keys, so its width is the "
             "sum of the key lengths", source="upstream_code", ref=f"{ENV_BASE}:334"),
        Fact("A reset samples the target site position uniformly from target_xyz_range with the environment random "
             "generator", source="upstream_code", ref=f"{REACH}:100-103"),
        Fact("The default simulation backend is MuJoCo: SimBackend.get_sim_backend returns MUJOCO when sim_backend "
             "is unset or 'MUJOCO', and only an explicit 'MUJOCO_PY' requests mujoco_py", source="upstream_code",
             ref=f"{SIM_SCENE}:26-33"),
        Fact("SimScene.get_sim builds DMSimScene for the MUJOCO backend", source="upstream_code",
             ref=f"{SIM_SCENE}:64-69"),
        Fact("DMSimScene loads the scene as a dm_control.mujoco.Physics and advances it with Physics.step(substeps)",
             source="upstream_code", ref=f"{MJ_SIM_SCENE}:37-54"),
        Fact("The FrankaReachFixed-v0 scene is a MuJoCo rigid-body model of a Franka arm, a table and a target site",
             source="upstream_code", ref=f"{SCENE}:20-40"),
        Fact("The environment loads that scene into MuJoCo with SimScene.get_sim in its constructor",
             source="upstream_code", ref=f"{ENV_BASE}:58-62"),
        Fact("MujocoEnv.step clips the action, then calls robot.step with step_duration=self.dt and "
             "realTimeSim=self.mujoco_render_frames", source="upstream_code", ref=f"{ENV_BASE}:260-265"),
        Fact("mujoco_render_frames defaults to False, so the served environment does not request realTimeSim",
             source="upstream_code", ref=f"{ENV_BASE}:84"),
        Fact("robot.step advances the simulation with sim.advance over int(step_duration/sim.step_duration) frames "
             "and sleeps only when the robot is hardware or realTimeSim is true", source="upstream_code",
             ref=f"{ROBOT}:682-700"),
        Fact("A reset calls sim.reset(), writes the feasible qpos and qvel and runs sim.forward",
             source="upstream_code", ref=f"{ROBOT}:755-761"),
        Fact("MujocoEnv exposes get_env_state and set_env_state for the full environment state",
             source="upstream_code", ref=f"{ENV_BASE}:546-599"),
        Fact("MujocoEnv.__init__ calls self.seed(seed)", source="upstream_code", ref=f"{ENV_BASE}:56"),
        Fact("MujocoEnv.seed stores the input seed and creates np_random with gym.utils.seeding.np_random(seed)",
             source="upstream_code", ref=f"{ENV_BASE}:483-489"),
        Fact("The FrankaReachFixed-v0 registration passes model_path, config_path, the site names and "
             "target_xyz_range, not seed", source="upstream_code", ref=f"{ARMS_INIT}:25-31"),
        Fact("The fixed variant's target_xyz_range has low and high both [0.2, 0.3, 1.2], so its target sample is "
             "constant", source="upstream_code", ref=f"{ARMS_INIT}:30"),
        Fact("MujocoEnv._reset forwards the reset seed to robot.reset", source="upstream_code",
             ref=f"{ENV_BASE}:496-504"),
        Fact("Robot.reset accepts **kwargs, including the seed, and its body never reseeds np_random",
             source="upstream_code", ref=f"{ROBOT}:713-780"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  fake.py is a pure Python kinematic stand-in: it moves joints by a fixed gain and never calls
    #: MuJoCo, so the level is F0.  The 80 ms step copies the registered environment's 40 frames of 2 ms
    #: (robohive/envs/arms/__init__.py:24; robohive/envs/arms/reach_base_v0.py:53; robohive/envs/env_base.py:520-522)
    #: but the fake's update is placeholder kinematics.  The REAL simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not MuJoCo: the real step is dm_control's Physics.step (robohive/physics/mj_sim_scene.py:50-54).
        "engine": "analytic:FakeReachBaseV0 (placeholder kinematics, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "The fake's reset(seed) reseeds Python's random.Random and cap.world.seed.v1 stores the seed "
                     "for the next reset, so seed_control is parameter. Upstream seeds np_random with "
                     "gym.utils.seeding.np_random in MujocoEnv.seed (robohive/envs/env_base.py:483-489), which the "
                     "fake does not use, so one seed does not replay both backends",
        },
        "timestep_ms": 80.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake never calls MuJoCo; it moves each joint by a fixed gain per normalized "
            "action (fake.py) and models no rigid-body dynamics, contacts, actuator forces or sensor noise",
            "the fake's kinematics, joint count 9, actuator count 9 and 21-element observation are placeholder "
            "test data, not the real Franka scene model, which lives in the git submodule "
            "robohive/simhive/franka_sim",
            "the fake reseeds Python's random.Random on reset; upstream ReachBaseV0.reset draws the target from "
            "self.np_random (robohive/envs/arms/reach_base_v0.py:100-103), which upstream seeds only in the "
            "constructor (robohive/envs/env_base.py:56 and :483-489), so one seed does not replay both backends",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "snapshot and restore are not offered by this package on either backend; upstream MujocoEnv has "
            "get_env_state/set_env_state (robohive/envs/env_base.py:546-599) that this driver does not wire",
            "no physical device is modelled and the fake was not compared with a measured robot: F3 is not claimed",
            "the observation is a state vector of joint positions, joint velocities and the reach error; images, "
            "contact forces and sensor noise are not part of this contract",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The ``sim`` backend is the Gymnasium family
    #: default: gymnasium.make("FrankaReachFixed-v0") after env_module imports robohive.envs.arms
    #: (robohive/envs/arms/__init__.py:21-24).  Every value below cites the upstream line that states it.
    #: engine: default MUJOCO backend (robohive/physics/sim_scene.py:26-33), built as DMSimScene over
    #: dm_control.mujoco.Physics (robohive/physics/sim_scene.py:64-69; robohive/physics/mj_sim_scene.py:37-54) and
    #: loaded with SimScene.get_sim (robohive/envs/env_base.py:58-62); the model is a MuJoCo rigid-body scene of a
    #: Franka arm, a table and a target site (robohive/envs/arms/franka/assets/franka_reach_v0.xml:20-40).
    #: fidelity_level F1: Physics.step integrates the rigid-body model and its contacts
    #: (robohive/physics/mj_sim_scene.py:50-54).  F2 is not claimed: the contract describes no identified actuator
    #: model, sensor model or noise model, and no physical arm was compared.
    #: determinism none: MujocoEnv.__init__ calls self.seed(seed) (robohive/envs/env_base.py:56), which sets
    #: np_random with gym.utils.seeding.np_random (robohive/envs/env_base.py:483-489), but the registration passes
    #: no seed (robohive/envs/arms/__init__.py:25-31) and reset(seed) forwards the seed to robot.reset
    #: (robohive/envs/env_base.py:496-504), which never reseeds np_random (robohive/robot/robot.py:713-780).
    #: ReachBaseV0.reset draws the target from self.np_random before the base reset
    #: (robohive/envs/arms/reach_base_v0.py:100-103); this fixed variant's draw is constant because low == high
    #: (robohive/envs/arms/__init__.py:30), but no seed controls the generator, so no seeded replay is claimed.
    #: timestep_ms 2: the included model sets <option timestep="0.002"/>
    #: (robohive/simhive/franka_sim/assets/assets.xml:12, included by
    #: robohive/envs/arms/franka/assets/franka_reach_v0.xml:14); one environment step is frame_skip 40 of those
    #: physics steps (robohive/envs/arms/reach_base_v0.py:53), i.e. dt = model timestep * frame_skip = 80 ms
    #: (robohive/envs/env_base.py:520-522).
    #: realtime_factor 0 and clock lockstep: step advances only through sim.advance
    #: (robohive/robot/robot.py:682-685), and the sleep path runs only for hardware or realTimeSim
    #: (robohive/robot/robot.py:695-700), which is off by default (robohive/envs/env_base.py:84 and :260-265).
    #: reset full: robot.reset calls sim.reset(), writes qpos/qvel and runs sim.forward
    #: (robohive/robot/robot.py:755-761), and ReachBaseV0.reset sets the target
    #: (robohive/envs/arms/reach_base_v0.py:100-103).
    #: snapshot_restore false: this package declares no checkpoint_by_backend; the environment's own
    #: get_env_state/set_env_state (robohive/envs/env_base.py:546-599) are not served.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:dm_control.mujoco.Physics (robohive DMSimScene)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The constructor calls self.seed(seed) (robohive/envs/env_base.py:56), which sets "
                         "np_random with gym.utils.seeding.np_random (robohive/envs/env_base.py:483-489), but the "
                         "FrankaReachFixed-v0 registration passes no seed (robohive/envs/arms/__init__.py:25-31) "
                         "and this driver passes none. reset(seed) forwards the seed to robot.reset "
                         "(robohive/envs/env_base.py:496-504), which never reseeds np_random "
                         "(robohive/robot/robot.py:713-780), so cap.world.reset.v1's seed does not control the "
                         "generator. ReachBaseV0.reset draws the target from self.np_random before the base reset "
                         "(robohive/envs/arms/reach_base_v0.py:100-103); this fixed variant's draw is constant "
                         "because low == high (robohive/envs/arms/__init__.py:30). No seeded replay claim is made.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: MuJoCo steps the Franka scene, whose includes name the "
                "robot chain, the table and the actuator XML (robohive/envs/arms/franka/assets/"
                "franka_reach_v0.xml:13-18 and :20-40); the position-servo gains, force ranges and control ranges "
                "are explicit model values (robohive/simhive/franka_sim/assets/actuator0.xml:11-17) and the "
                "collision classes set contype, conaffinity and the finger friction/solref/condim "
                "(robohive/simhive/franka_sim/assets/assets.xml:52-63), but neither was identified or validated "
                "against a physical arm; the contract describes no identified actuator model, sensor model or "
                "noise model, so F2 is not claimed",
                "the observation is qpos, qvel and reach_err (robohive/envs/arms/reach_base_v0.py:17-19 and :74-80); "
                "camera images, contact forces and sensor noise are not returned by FrankaReachFixed-v0",
                "the served variant is the fixed target [0.2, 0.3, 1.2] (robohive/envs/arms/__init__.py:30); the "
                "random-target variant is not served",
                "determinism is not claimed: the registration passes no seed and reset(seed) is not applied to "
                "np_random (robohive/envs/arms/__init__.py:25-31; robohive/envs/env_base.py:496-504; "
                "robohive/robot/robot.py:713-780; robohive/envs/arms/reach_base_v0.py:100-103)",
                "one environment step advances 40 physics steps: frame_skip 40 "
                "(robohive/envs/arms/reach_base_v0.py:53) times the model's 2 ms physics step "
                "(robohive/simhive/franka_sim/assets/assets.xml:12) gives dt = 80 ms "
                "(robohive/envs/env_base.py:520-522); timestep_ms names the 2 ms physics step, not the 80 ms "
                "control period, and cap.world.step.v1 advances whole environment steps",
                "no wall-clock pacing: realtime_factor 0; the sleep path runs only for hardware or realTimeSim "
                "(robohive/robot/robot.py:695-700), which is off by default (robohive/envs/env_base.py:84)",
                "snapshot and restore are not served: this package declares no checkpoint_by_backend; upstream "
                "MujocoEnv has get_env_state/set_env_state (robohive/envs/env_base.py:546-599) that this driver "
                "does not wire",
                "the backend selection reads the sim_backend environment variable; the default served backend is "
                "MUJOCO over dm_control and an explicit MUJOCO_PY would use mujoco_py instead "
                "(robohive/physics/sim_scene.py:26-33)",
                "the 50-step episode limit belongs to the TimeLimit wrapper that gymnasium.make adds around the "
                "registered environment (robohive/envs/arms/__init__.py:24)",
                "no physical Franka arm is attached or compared with this scene, and no trajectory was validated "
                "against a measured robot: F3 is not claimed",
            ],
        },
    }
