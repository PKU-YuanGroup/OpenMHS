"""OpenMHS driver for gh.soltanilara/gym_av_aloha: the cube-transfer-v1 Gymnasium environment.

The upstream repository is a MuJoCo simulation of the ALOHA bimanual robot with eight registered Gymnasium
environments.  This package serves ``gym_av_aloha/cube-transfer-v1``: a simulated R0 world, driven only through
``cap.world.step.v1``, ``cap.world.reset.v1`` and ``cap.world.seed.v1``.  A GymnasiumDriver is configuration only;
the bridge derives the action schema from the environment's spaces.  With the default ``enable_av=True`` the action
and the ``agent_pos`` observation are 21-value vectors; ``CubeTransferEnv`` adds a 7-value ``environment_state``
(the bound cube pose).  The Gymnasium action space is an unbounded Box.  The environment still clips each accepted
command: ``set_joint_ctrl`` clips a joint command to that actuator's position ``ctrlrange``, and ``set_gripper_ctrl``
clips a gripper command to 0..1.  Those clips are declared as per-element limits on ``cap.world.step.v1``.

The package configures ``env_kwargs = {"cameras": {}}``: the registered default renders six 480x640 cameras, and
that pixel array is NOT COVERED by this package (fake.py returns no pixels).  The driver therefore publishes the
scalar observation only.  The ``fake`` backend is a pure-Python kinematic stand-in for ``CubeTransferEnv`` and
publishes fidelity F0: it stores the accepted action and does not integrate dynamics.  The ``sim`` backend
imports ``env_module`` (``gym_av_aloha``), which runs the module-level ``register(...)`` for
``gym_av_aloha/cube-transfer-v1``, then calls ``gymnasium.make("gym_av_aloha/cube-transfer-v1", cameras={})``.
That path is the MuJoCo environment, and its contract is ``fidelity_by_backend["sim"]`` (F1).  That upstream
package was not run here.

Every Fact cites a line of the clone at the pinned commit 3e8edfdf5e2ff9cfc6e330ab9f970417e0e2a77d.  The package is
model-authored and unreviewed: it is checked on the fake backend only, and its evidence is ``contract_checked``.
"""

from mhs.driver import Action, Fact, GymnasiumDriver, Limit

INIT = "gym_av_aloha/__init__.py"
SIM_ENV = "gym_av_aloha/env/sim_env.py"
SIM_CONFIG = "gym_av_aloha/env/sim_config.py"
CUBE = "gym_av_aloha/env/tasks/cube_transfer_env.py"
ROBOT = "gym_av_aloha/env/robot.py"
XML = "gym_av_aloha/assets/aloha.xml"
PYPROJECT = "pyproject.toml"

# (min, max, ref) in joint order: waist, shoulder, elbow, forearm_roll, wrist_angle, wrist_rotate.
# Each pair is the position ctrlrange of that default class. set_joint_ctrl clips the command to it.
_ARM = (
    (-3.14158, 3.14158, f"{XML}:37"),
    (-1.5, 1.25664, f"{XML}:41"),
    (-1.76278, 1.6057, f"{XML}:45"),
    (-1.57, 1.57, f"{XML}:49"),
    (-1.8675, 2.23402, f"{XML}:53"),
    (-3.14158, 3.14158, f"{XML}:57"),
)
# The gripper action is normalized. set_gripper_ctrl clips it to 0..1, then unnormalizes onto the finger actuator.
_GRIPPER = (0.0, 1.0, f"{ROBOT}:104")
# Middle-arm wrists, after the four joints that arm shares with the side arms.
_MIDDLE_TAIL = (
    (-1.8675, 2.23402, f"{XML}:61"),
    (-3.14158, 3.14158, f"{XML}:65"),
    (-3.14158, 3.14158, f"{XML}:69"),
)


def _clip_limits() -> dict[str, Limit]:
    """Clips ``set_ctrl`` applies, in action order (``sim_env.py:249-257``)."""
    # left 6 joints, left gripper, right 6 joints, right gripper, middle 4 joints, 3 middle wrists.
    specs = (*_ARM, _GRIPPER, *_ARM, _GRIPPER, *_ARM[:4], *_MIDDLE_TAIL)
    return {
        f"action.values[{index}]": Limit(min=low, max=high, source="upstream_code", ref=ref)
        for index, (low, high, ref) in enumerate(specs)
    }


class AVAlohaCubeTransfer(GymnasiumDriver):
    device_id = "av-aloha-cube-transfer"
    env_id = "gym_av_aloha/cube-transfer-v1"
    env_module = "gym_av_aloha"  # importing it runs register(...) at gym_av_aloha/__init__.py:19
    env_kwargs = {"cameras": {}}
    native = "gym_av_aloha.env.tasks.cube_transfer_env:CubeTransferEnv"
    backends = {"fake": ".fake:FakeCubeTransferEnv"}
    display_name = "gym_av_aloha cube-transfer-v1 (MuJoCo ALOHA simulation)"
    vendor, model = "Soltanilara", "gym_av_aloha/cube-transfer-v1"
    tags = ["aloha", "bimanual", "mujoco", "simulation", "reinforcement-learning", "gymnasium"]
    actions = {"cap.world.step.v1": Action(name="step", limits=_clip_limits())}
    facts = [
        Fact("cube-transfer-v1 is registered with entry point "
             "gym_av_aloha.env.tasks.cube_transfer_env:CubeTransferEnv", source="upstream_code",
             ref=f"{INIT}:19-21"),
        Fact("The cube-transfer-v1 register(...) call is at module level in gym_av_aloha, so the id is in the "
             "gymnasium registry only after that module is imported", source="upstream_code",
             ref=f"{INIT}:1-25"),
        Fact("The registration marks cube-transfer-v1 nondeterministic=True because rendered observations differ "
             "even after seeding", source="upstream_code", ref=f"{INIT}:22-24"),
        Fact("The default camera set has six cameras, each rendered at 480x640 pixels", source="upstream_code",
             ref=f"{SIM_CONFIG}:7-14"),
        Fact("AVAlohaEnv adds a pixels observation only when len(cameras) > 0", source="upstream_code",
             ref=f"{SIM_ENV}:151-163"),
        Fact("AV_STATE_DIM is 21 and AV_ACTION_DIM is 21; STATE_DIM and ACTION_DIM are 14", source="upstream_code",
             ref=f"{SIM_CONFIG}:25-28"),
        Fact("With enable_av=True the action space is a Box with low -inf, high inf and shape (action_dim,)",
             source="upstream_code", ref=f"{SIM_ENV}:167-172"),
        Fact("The agent_pos observation is a Box with low -inf, high inf and shape (state_dim,), and the "
             "observation space is a Dict", source="upstream_code", ref=f"{SIM_ENV}:144-165"),
        Fact("With enable_av=True get_obs builds agent_pos from the left joint positions, left gripper, right joint "
             "positions, right gripper and middle joint positions", source="upstream_code",
             ref=f"{SIM_ENV}:179-197"),
        Fact("CubeTransferEnv adds an environment_state Box with shape (ENV_STATE_DIM,) to the observation and "
             "rebuilds the observation space as a Dict", source="upstream_code", ref=f"{CUBE}:39-45"),
        Fact("ENV_STATE_DIM is 7", source="upstream_code", ref=f"{CUBE}:15"),
        Fact("CubeTransferEnv.get_obs sets environment_state to the bound cube joint qpos, a 7-value pose",
             source="upstream_code", ref=f"{CUBE}:47-50"),
        Fact("CubeTransferEnv sets max_reward to 4", source="upstream_code", ref=f"{CUBE}:25"),
        Fact("CubeTransferEnv.get_reward returns a reward from 0 to 4 from cube, gripper and table contacts",
             source="upstream_code", ref=f"{CUBE}:57-92"),
        Fact("reset(seed, options) passes seed and options to gym.Env.reset, resets the physics, optionally "
             "randomizes the light and prompt, restores the fixed arm poses and returns observation and info",
             source="upstream_code", ref=f"{SIM_ENV}:307-344"),
        Fact("CubeTransferEnv.reset draws the cube position uniformly from x [-0.05, 0.05], y [0.05, 0.15], z 0 "
             "with the global np.random generator", source="upstream_code", ref=f"{CUBE}:94-105"),
        Fact("step applies the action as control over n_ctrl_steps, each advancing SIM_PHYSICS_ENV_STEP_RATIO "
             "physics steps, and returns observation, reward, terminated, truncated and info", source="upstream_code",
             ref=f"{SIM_ENV}:269-288"),
        Fact("step interpolates the previous control to the action with np.linspace over n_ctrl_steps+1 points, "
             "drops the first point, and at each substep calls set_ctrl, which clips, then "
             "self.physics.step(nstep=SIM_PHYSICS_ENV_STEP_RATIO)", source="upstream_code",
             ref=f"{SIM_ENV}:269-277"),
        Fact("terminated is reward == max_reward and info is_success is the same comparison", source="upstream_code",
             ref=f"{SIM_ENV}:282-286"),
        Fact("SIM_PHYSICS_DT is 0.002 s and SIM_DT is 0.04 s from 20 physics steps", source="upstream_code",
             ref=f"{SIM_CONFIG}:19-22"),
        Fact("The default fps is 25", source="upstream_code", ref=f"{SIM_ENV}:38"),
        Fact("step_dt is 1/fps and n_ctrl_steps is round(step_dt/SIM_DT)", source="upstream_code",
             ref=f"{SIM_ENV}:66-67"),
        Fact("SimRobotArm.set_joint_ctrl clips joint control to the actuator ctrlrange", source="upstream_code",
             ref=f"{ROBOT}:91-94"),
        Fact("AVAlohaEnv.set_ctrl sends indices 0:6 to the left joints, 6 to the left gripper, 7:13 to the right "
             "joints, 13 to the right gripper and, when enable_av, 14:21 to the middle joints",
             source="upstream_code", ref=f"{SIM_ENV}:249-257"),
        Fact("SimRobotArm.set_gripper_ctrl clips the gripper command to 0..1 and then unnormalizes it onto the "
             "gripper actuator ctrlrange", source="upstream_code", ref=f"{ROBOT}:99-105"),
        Fact("The environment's render_fps is 1/SIM_DT and its only render mode is rgb_array", source="upstream_code",
             ref=f"{SIM_ENV}:27"),
        Fact("The upstream package requires Python ^3.10 and mujoco 3.3.3, dm-control ^1.0.31 and datasets 3.3.2",
             source="upstream_code", ref=f"{PYPROJECT}:9-12"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: Fidelity of the model as deployed (spec 05-fidelity FID-002, FID-005).  This object is the fake: it stores
    #: the accepted action, so the level is F0.  The MuJoCo environment is ``fidelity_by_backend["sim"]``.
    fidelity = {
        "engine": "analytic:cube-transfer kinematic fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) seeds gymnasium's np_random, but CubeTransferEnv.reset draws the cube position "
                     "from the global np.random generator (cube_transfer_env.py:94-105), so upstream seed control "
                     "is imperfect for that draw; the fake uses Python's random.Random(seed) for the cube pose and "
                     "a fixed arm pose, so it repeats a trajectory for one seed.  The registration declares the "
                     "default rendered setup nondeterministic (__init__.py:22-24); this driver configures "
                     "cameras={} and makes no claim about rendered frames.",
        },
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is kinematic (F0) and has no dynamics: it stores the accepted 21-value action as "
            "agent_pos and a 7-value cube pose as environment_state, with no contacts, actuators, sensors or "
            "noise. The upstream environment integrates rigid-body dynamics with "
            "self.physics.step(nstep=SIM_PHYSICS_ENV_STEP_RATIO) (sim_env.py:277): 20 steps of SIM_PHYSICS_DT "
            "0.002 s per SIM_DT 0.04 s environment step (sim_config.py:19-22). timestep_ms 40 is that "
            "environment step; the fake does not integrate it",
            "the fake cannot show the upstream substep response: step interpolates the previous control to the "
            "commanded action with np.linspace, then set_ctrl clips each sample, before physics.step "
            "(sim_env.py:269-277). The fake stores the accepted action and does not interpolate or substep",
            "pixel observations are NOT COVERED: the registered default renders six 480x640 RGB cameras "
            "(480x640x3 per camera); this driver configures cameras={} and the fake returns no pixels, so vision "
            "and the lighting model are not modelled",
            "reward and termination are simplified: the fake returns reward 0 and never terminates, while "
            "CubeTransferEnv computes 0 to 4 from cube, gripper and table contacts and terminates at max_reward 4",
            "the fake does not clip an accepted action: it stores the commanded 21 values as agent_pos. The endpoint "
            "refuses a value outside the cited clips (each joint's position ctrlrange, each gripper 0..1) before "
            "the call. Upstream SimRobotArm applies those same clips inside set_joint_ctrl and set_gripper_ctrl",
            "reset options (randomize_light, prompt, distractors) are accepted and ignored by the fake; only the "
            "seeded cube placement and the fixed arm pose are modelled",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "snapshot and restore are not offered: AVAlohaEnv has set_state but no get_state/get_state_dict pair, "
            "so the bridge cannot snapshot",
            "the fake was not compared with a real MuJoCo run: mujoco 3.3.3 and dm-control 1.0.31 are not "
            "installed where the gate runs, and no physical device is modelled",
        ],
    }
    #: The real simulator.  Each claim cites the pinned line that states it.  ``self.physics.step`` is the
    #: rigid-body step (F1); the class contract above stays the fake's.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset(seed) passes the seed to gym.Env.reset (sim_env.py:308), which seeds np_random, "
                         "but CubeTransferEnv.reset draws the cube position from the global np.random generator "
                         "(cube_transfer_env.py:103), so the seed does not reproduce that draw. The registration "
                         "sets nondeterministic=True because rendered observations differ after seeding "
                         "(__init__.py:22-24); this driver sets cameras={} and adds pixels only when "
                         "len(cameras) > 0 (sim_env.py:151-152), and makes no claim about rendered frames.",
            },
            "timestep_ms": 40.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid-body dynamics (F1): AVAlohaEnv builds a dm_control Physics from the MJCF (sim_env.py:86) "
                "and step calls self.physics.step(nstep=SIM_PHYSICS_ENV_STEP_RATIO) (sim_env.py:277). One "
                "environment step is SIM_DT 0.04 s, which is SIM_PHYSICS_ENV_STEP_RATIO steps of SIM_PHYSICS_DT "
                "0.002 s (sim_config.py:19-22); timestep_ms 40 is that environment step. The MJCF option "
                "timestep is SIM_PHYSICS_DT (sim_env.py:72)",
                "before each physics substep, step interpolates the previous control to the action with "
                "np.linspace and set_ctrl clips the sample (sim_env.py:269-277): joints to the actuator "
                "ctrlrange (robot.py:93) and grippers to 0..1 (robot.py:104). The reward reads MuJoCo contacts "
                "(cube_transfer_env.py:63-80). Contact parameters and actuator gains are those of the MJCF and "
                "were not validated against a physical ALOHA",
                "pixels are not served on this deployment: env_kwargs sets cameras={}, and AVAlohaEnv adds a "
                "pixels observation only when len(cameras) > 0 (sim_env.py:151-152). The registered default is "
                "six 480x640 cameras (sim_config.py:7-14)",
                "seed control does not cover the cube pose: CubeTransferEnv.reset draws it with np.random.uniform "
                "(cube_transfer_env.py:103) after super().reset(seed) (sim_env.py:308)",
                "reset replaces the physics state (sim_env.py:313) and restores the fixed arm poses "
                "(sim_env.py:324-337); it is a full reset of the simulated world",
                "no wall-clock pacing: realtime_factor 0, and step returns after the physics substeps "
                "(sim_env.py:275-277) without sleeping; ticks advance simulated time by timestep_ms only",
                "snapshot and restore are not offered: set_state writes joint positions (sim_env.py:223-230) and "
                "the class has no get_state",
            ],
        },
    }
