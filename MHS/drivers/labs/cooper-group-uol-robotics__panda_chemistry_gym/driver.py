"""OpenMHS driver for gh.cooper-group-uol-robotics/panda_chemistry_gym: the Capping-v1 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{values}`` bounded by ``Box(-1, 1)`` with four elements (three end-effector displacements and the gripper),
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated
(R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The fake gate never imports PyBullet, gym, gym_robotics or numpy (the upstream needs Python 3.8 and those packages,
README.md "Installation Requirements"), so the ``fake`` backend is the package's own pure Python kinematic stand-in.
The ``sim`` backend is ``_build_sim_capping`` below: it imports ``custom_envs`` (whose module body registers
``Capping-v1``, ``custom_envs/__init__.py:6-19``), enters the clone root while the upstream constructor resolves its
``Objects/`` meshes (``custom_envs/envs/Insertion_Tasks/Capping/Capping_Task.py:50-51,73-74,98-99,129-130``), and
returns the environment the registration's own ``gym.make`` builds (the real ``Capping_Env`` with the sparse/ee
kwargs and the 100-step limit).  That path needs the real legacy ``gym``, ``gym_robotics``, PyBullet and the mesh
files. The package's tests exercise only the fake backend.

The upstream class is the old Gym API: ``RobotTaskEnv.reset(seed)`` returns an observation, not a
``(observation, info)`` pair, and ``step`` returns a four-tuple ``(observation, reward, done, info)`` with ``done``
always False (``core.py:269-298``).  The bridge accepts both shapes; the fake applies the registration's 100-step
limit through ``done``, so the bridge reports the time-limit step as ``terminated``.  The class-level ``fidelity``
is the fake stand-in's own F0 contract; ``fidelity_by_backend["sim"]`` is the real PyBullet simulator's complete F1
contract (spec 05-fidelity FID-002).  Every fact cites a line of the clone at the pinned commit
10e82317010f662f5f8f0602e068447d170d9bb0.  This package is model-authored and unreviewed: it is checked on the fake
backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

CAPPING = "custom_envs/envs/Insertion_PandaTasks/Capping/Capping_PandaTask.py"
TASK = "custom_envs/envs/Insertion_Tasks/Capping/Capping_Task.py"
PANDA = "custom_envs/envs/robots/panda.py"
CORE = "panda_chemistry_gym/core.py"
PYBULLET = "panda_chemistry_gym/pybullet.py"
REGISTRY = "custom_envs/__init__.py"


def _build_sim_capping(**_options):
    """Build the real registered ``Capping_Env`` for the ``sim`` backend.

    ``custom_envs/__init__.py:6-19`` is a module-level registration: importing ``custom_envs`` runs
    ``register(id="Capping{}{}-v1", entry_point="custom_envs.envs:Capping_Env", kwargs=..., ...)`` in the legacy
    ``gym`` registry, and the ee/sparse instance is ``Capping-v1`` with ``reward_type="sparse"`` and
    ``control_type="ee"`` (``custom_envs/__init__.py:8-19``).  The upstream constructor builds every object mesh path
    from ``os.getcwd() + "/Objects/..."`` (``custom_envs/envs/Insertion_Tasks/Capping/Capping_Task.py:50-51`` and the
    same pattern at :73-74, :98-99 and :129-130), while the gate runs in a temporary working directory; this factory
    therefore computes the clone root from ``custom_envs.__file__``, enters it only for construction and restores
    the previous directory afterwards. It returns the object the registration's own ``gym.make("Capping-v1")``
    builds (the upstream ``Capping_Env`` of ``Capping_PandaTask.py:15-19`` with the registration's kwargs and
    100-step limit); no
    upstream class, module, method or object is patched or replaced.
    """
    import os
    from pathlib import Path

    import custom_envs  # its module body registers Capping-v1
    import gym

    clone = Path(custom_envs.__file__).resolve().parent.parent
    previous = os.getcwd()
    os.chdir(clone)
    try:
        return gym.make("Capping-v1")
    finally:
        os.chdir(previous)


class Capping(GymnasiumDriver):
    device_id = "panda-chemistry-capping"
    env_id = "Capping-v1"
    env_module = "custom_envs"                  # importing it runs register(...) at custom_envs/__init__.py:6-19
    native = "custom_envs.envs:Capping_Env"
    backends = {"fake": ".fake:FakeCappingEnv", "sim": _build_sim_capping}
    display_name = "panda_chemistry_gym Capping-v1 (PyBullet Franka Panda)"
    vendor, model = "Cooper Group UoL Robotics", "Capping-v1"
    tags = ["panda", "pybullet", "capping", "insertion", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Capping_Env builds a PyBullet simulation and a Panda robot with the gripper enabled, base position "
             "[-0.6, 0, 0], ee control and the Capping task", source="upstream_code", ref=f"{CAPPING}:15-19"),
        Fact("Capping_Env is registered as Capping{}{}-v1 in both control and reward variants, with "
             "max_episode_steps=100; the ee/sparse instance is Capping-v1", source="upstream_code",
             ref=f"{REGISTRY}:8-19"),
        Fact("Importing custom_envs runs its module-level registration: line 6 imports register from "
             "gym.envs.registration and lines 14-19 register Capping-v1 in the legacy gym registry",
             source="upstream_code", ref=f"{REGISTRY}:6-19"),
        Fact("Capping._create_scene builds the cap mesh paths as os.getcwd()+'/Objects/...', "
             "so the upstream constructor resolves those meshes relative to the "
             "process working directory", source="upstream_code", ref=f"{TASK}:50-51"),
        Fact("In ee control the Panda action space is Box(-1.0, 1.0) with four values: three displacement values "
             "and one gripper value (3 + 1 because the gripper is not blocked)", source="upstream_code",
             ref=f"{PANDA}:22-24"),
        Fact("Panda.set_action clips the action to the action space low and high before using it",
             source="upstream_code", ref=f"{PANDA}:44-46"),
        Fact("In ee control the first three action values are an end-effector displacement scaled by 0.05",
             source="upstream_code", ref=f"{PANDA}:64-68"),
        Fact("The gripper action value is scaled by 0.2 and added to the current finger width",
             source="upstream_code", ref=f"{PANDA}:56-59"),
        Fact("The Panda observation is seven values: end-effector position (3), end-effector velocity (3) and "
             "finger width (1)", source="upstream_code", ref=f"{PANDA}:83-93"),
        Fact("The Capping task observation is nine values: cap base position (3), rotation (3) and velocity (3)",
             source="upstream_code", ref=f"{TASK}:152-159"),
        Fact("RobotTaskEnv._get_obs concatenates the robot and task observations and returns a dict with the keys "
             "observation, achieved_goal and desired_goal", source="upstream_code", ref=f"{CORE}:258-267"),
        Fact("The observation space is a Dict of three float32 Boxes bounded -200.0 to 200.0, for observation, "
             "desired_goal and achieved_goal; the action space is a Box(-1.0, 1.0) with the robot action shape",
             source="upstream_code", ref=f"{CORE}:245-253"),
        Fact("The achieved goal is six values: cap position (3) and end-effector position (3)",
             source="upstream_code", ref=f"{TASK}:162-166"),
        Fact("The desired goal is six values: cap target position (3) and vial end-effector position (3)",
             source="upstream_code", ref=f"{TASK}:191-195"),
        Fact("Capping.reset adds random xy offsets in [0, 0.05) to the cap and cap holder, to the vial and vial "
             "holder, and twice to the goal", source="upstream_code", ref=f"{TASK}:169-188"),
        Fact("The Capping task draws those placement offsets from Python's global random module, not from a seeded "
             "numpy generator", source="upstream_code", ref=f"{TASK}:172-173"),
        Fact("RobotTaskEnv.reset(seed) seeds the task's np_random generator, resets the robot and task, and returns "
             "the observation instead of an (observation, info) pair", source="upstream_code", ref=f"{CORE}:269-274"),
        Fact("The Capping task distance_threshold defaults to 0.015", source="upstream_code", ref=f"{TASK}:21"),
        Fact("is_success returns True when distance(achieved_goal, desired_goal) is below the task's "
             "distance_threshold", source="upstream_code", ref=f"{TASK}:198-201"),
        Fact("The reward is -1.2 while the cap touches the cap holder, otherwise -distance to the goal, and 1.0 "
             "when the task is already successful", source="upstream_code", ref=f"{TASK}:204-222"),
        Fact("RobotTaskEnv.step applies the robot action, advances the simulation, and returns (observation, "
             "reward, done, info) with done always False; success is only info['is_success']",
             source="upstream_code", ref=f"{CORE}:289-298"),
        Fact("The PyBullet wrapper defaults to 50 substeps, sets a 1/500 s physics timestep, gravity -9.81 m/s^2, "
             "and runs one physics step per substep", source="upstream_code", ref=f"{PYBULLET}:25-54"),
        Fact("One PyBullet.step() therefore advances 50 * (1/500) = 0.1 s of simulated time, the control interval",
             source="upstream_code", ref=f"{PYBULLET}:46-54"),
        Fact("The environment is simulated only: close() disconnects the PyBullet client and no hardware transport "
             "exists", source="upstream_code", ref=f"{PYBULLET}:56-58"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The class-level contract is the FAKE backend's (fake.py: a pure Python kinematic stand-in).  It is F0 because
    #: the fake never calls PyBullet: its step moves the end-effector and finger width by fixed scales and keeps the
    #: cap fixed (fake.py EE_SCALE, FINGER_SCALE and CAP_POSITION), so it does not integrate the upstream's dynamics.
    #: The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.  The bridge derives the
    #: lockstep clock; the whole fake contract is written out so it reads in one place.
    fidelity = {
        "engine": "analytic:FakeCappingEnv (pure Python kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random and draws its placement jitter from it; "
                     "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. The "
                     "upstream simulator's reset(seed) does not control Capping's global-random offsets "
                     "(Capping_Task.py:172-173), so this seeded claim is the fake's only and no trajectory was "
                     "compared with the upstream environment",
        },
        # Placeholder: 2.0 ms copies the upstream physics timestep (pybullet.py:39-40); the fake integrates no
        # physics and its one discrete kinematic update per tick does not model that step or the 100 ms control
        # interval (pybullet.py:38,49-54).
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake backend is a kinematic stand-in: it moves the end-effector and finger "
            "width and keeps the cap fixed, without PyBullet contact dynamics, collision response, mass, friction or "
            "the mesh scene, so it cannot reproduce the cap-holder contact reward or a physical insertion; the cap "
            "and goal are placeholders",
            "timestep_ms 2.0 is the upstream physics timestep (pybullet.py:39-40) copied as a placeholder; the fake "
            "advances one discrete kinematic step per tick, integrates no physics and does not model the upstream "
            "2 ms step or the 100 ms control interval of 50 substeps (pybullet.py:38,49-54)",
            "the fake follows the old Gym API of the upstream class (reset returns an observation, step a "
            "four-tuple with done always False) and applies the registration's 100-step limit through done, so the "
            "bridge reports the 100th tick as terminated rather than truncated",
            "no wall-clock pacing (realtime_factor 0); the fake was not compared with the upstream PyBullet "
            "environment, and the model was never validated against a physical Panda or a laboratory task",
            "snapshot and restore are not offered: the fake exposes reset, step and close only, so "
            "cap.world.snapshot.v1 is not bound",
            "the fake has no render method, so upstream rendering (human or rgb_array at 720 x 480, core.py:303-345) "
            "is not exposed by the cap.world.* classes",
        ],
    }
    #: The sim backend's own contract: the REAL upstream simulator built by ``_build_sim_capping``, not the
    #: stand-in above.  Each value cites the pinned clone.
    #: engine pybullet: PyBullet.step runs n_substeps stepSimulation calls on a pybullet BulletClient
    #: (pybullet.py:34,38,51-54).
    #: fidelity_level F1: PyBullet rigid-body dynamics with contacts (Capping_Task.py:206-209 reads contact points;
    #: pybullet.py:25-44 creates the BulletClient and sets gravity; Capping_Task.py:43-151 creates the mesh bodies).
    #: No actuator, sensor or noise dynamics are modelled.
    #: determinism statistical/none: reset(seed) seeds task.np_random (core.py:269-274), but Capping.reset draws its
    #: placement offsets from Python's global random (Capping_Task.py:11,172-173) and the constructor calls reset()
    #: without a seed (core.py:232), so the same seed does not repeat a reset; the offsets are uniform in [0, 0.05).
    #: timestep_ms 2.0: self.timestep = 1.0/500 s, passed to setTimeStep (pybullet.py:39-40); one env step runs 50
    #: substeps (pybullet.py:38,51-54), a 100 ms control interval (pybullet.py:46-49).
    #: realtime_factor 0: step has no sleep (pybullet.py:51-54); only render(mode="human") sleeps self.dt
    #: (pybullet.py:117-119), and the served constructor defaults render=False (Capping_PandaTask.py:15-16).
    #: clock lockstep: the served step calls sim.step() (core.py:289-298), so time advances only inside step.
    #: reset full: reset seeds task.np_random, resets the robot joints to neutral and repositions the task objects
    #: (core.py:269-274; panda.py:95-99; Capping_Task.py:169-188).
    #: snapshot_restore false: the upstream defines save_state/restore_state over PyBullet state ids
    #: (core.py:276-287; pybullet.py:60-75), not the get_state/set_state JSON checkpoint the bridge serves, and the
    #: package configures no checkpoint profile.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "none",
                "notes": "reset(seed) seeds task.np_random through gym.utils.seeding.np_random (core.py:269-274), "
                         "but Capping.reset draws its placement offsets from Python's global random module "
                         "(Capping_Task.py:11 and :172-173), and the constructor calls reset() without a seed "
                         "(core.py:232). The same seed therefore does not repeat a reset; the offsets are uniform "
                         "in [0, 0.05) (Capping_Task.py:172-175). No upstream trajectory was run or compared here.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: step applies position-control targets to the Panda joints and "
                "runs 50 PyBullet stepSimulation calls (panda.py:44-62; core.py:139-148; pybullet.py:51-54), and the "
                "reward reads PyBullet contact points between cap and cap holder (Capping_Task.py:206-209). Actuator "
                "and sensor dynamics are not modelled: joints are position-controlled with fixed forces "
                "(panda.py:31-32; pybullet.py:338-343) and there is no sensor or noise model, so F2 is not claimed",
                "timestep_ms 2.0 is the physics timestep 1/500 s (pybullet.py:39-40); one environment step is 50 "
                "substeps and therefore a 100 ms control interval (pybullet.py:38,46-54), and timestep_ms names the "
                "physics step (FID-015)",
                "determinism is statistical, not seeded: reset(seed) seeds task.np_random (core.py:269-274) but "
                "Capping.reset draws its placement offsets from Python's global random (Capping_Task.py:11,172-173), "
                "and the constructor calls reset() without a seed (core.py:232), so the same seed does not repeat a "
                "trajectory; the upstream states no seed control for those offsets",
                "reset is the environment's own episode reset: it repositions the robot joints and the task object "
                "base poses (core.py:269-274; panda.py:95-99; Capping_Task.py:169-188), but it does not call "
                "resetSimulation or rewind the PyBullet clock; the upstream's save_state/restore_state are PyBullet "
                "state ids (core.py:276-287; pybullet.py:60-75), not a state that reset restores",
                "no wall-clock pacing: realtime_factor 0; step contains no sleep (pybullet.py:51-54). The only sleep "
                "is render(mode='human') waiting self.dt (pybullet.py:117-119), and the served constructor defaults "
                "render=False (Capping_PandaTask.py:15-16). The upstream states no wall-clock duration for a step",
                "snapshot and restore are not offered: the upstream defines save_state/restore_state over PyBullet "
                "state ids (core.py:276-287; pybullet.py:60-75), not the get_state/set_state JSON checkpoint the "
                "bridge serves, and the package configures no checkpoint profile",
                "the environment uses the old Gym API: step returns (observation, reward, done, info) with done always "
                "False (core.py:289-298), and the registration wraps Capping-v1 with max_episode_steps=100 "
                "(custom_envs/__init__.py:14-19), so the bridge reports the 100th tick as terminated rather than "
                "truncated",
                "rendering (human or rgb_array at 720 x 480, core.py:303-345) is not exposed by the cap.world.* "
                "classes",
                "no physical device is modelled or compared: the upstream is a PyBullet simulation of a Franka Panda "
                "and a capping task, not a measured laboratory device, so F3 is not claimed",
            ],
        },
    }
