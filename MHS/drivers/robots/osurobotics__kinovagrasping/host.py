"""The registered ``kinovagripper-v0`` environment, built in the SDK isolated simulator host.

``gym-kinova-gripper/gym_kinova_gripper/__init__.py:1-7`` registers the legacy-gym id ``kinovagripper-v0`` with
entry point ``gym_kinova_gripper.envs:KinovaGripper_Env`` and ``max_episode_steps`` 100.  The gate puts the pinned
``gym-kinova-gripper`` directory on ``PYTHONPATH`` (``source-path.txt``; the record's
``environment.source_on_path`` names that relative directory), so both ``gym_kinova_gripper`` and
``classifier_network`` import from the pinned project.  The nested ``setup.py:3-6`` declares only ``gym`` and no
packages, so a normal install would expose neither; the gate does not install it.  ``make_env`` imports ``gym`` and
the registering ``gym_kinova_gripper`` package and returns exactly ``gym.make("kinovagripper-v0")`` from the same
legacy ``gym`` the upstream registers in, so the registration's constructor defaults
(``arm_or_end_effector="hand"`` and ``frame_skip=15``,
``gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:51``) and its ``TimeLimit`` apply.  The upstream
caller also constructs the id with no arguments (``teleop.py:16``).  ``kinova_gripper_env.py:36`` imports the
sibling ``classifier_network`` when Gym loads the registered class; the factory does not import it again and
performs no ``__file__`` checks.

The factory does not change ``sys.path``.  It changes the child's working directory to the pinned project because
the constructor opens ``./shape_orientations/<file>`` (``kinova_gripper_env.py:263``) and reset uses relative CSV
and coordinate paths (``:1157-1168``, ``:1245-1247``); the upstream's own setup enters that directory to run its
scripts (``setup.md:78``).  The host child is this driver's own process, so the change is path resolution for the
pinned project and touches nothing else.
"""

from pathlib import Path


def make_env(**_options):
    """Return the upstream registration's environment, built in this process."""
    import os
    import gym
    import gym_kinova_gripper

    project = Path(gym_kinova_gripper.__file__).resolve().parent.parent
    os.chdir(project)
    return gym.make("kinovagripper-v0")
