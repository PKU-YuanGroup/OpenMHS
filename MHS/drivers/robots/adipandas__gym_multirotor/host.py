"""The ``sim`` backend of QuadrotorPlusHoverEnv-v0, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on the world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host refuses
to advance the simulation.  That stop is not an upstream function; the clone's class defines no pause and gym's
``MujocoEnv.close`` only drops a viewer (``gym 0.23.1 gym/envs/mujoco/mujoco_env.py:181-185``).

The factory imports the package and the class inside the child
(``MHS/sdk/src/mhs/bridge/sim_host_child.py:498-526``); it adds no package wrapper or patch and changes no working
directory.  Gym 0.23.1's ``EnvSpec.make`` constructs the entry class and then applies ``OrderEnforcing`` when
``order_enforce`` is true, its default, and the registration sets no ``max_episode_steps``
(``gym 0.23.1 gym/envs/registration.py:126-155``; ``gym_multirotor/__init__.py:8-12``).  To keep the literal
no-wrapper factory, this module returns ``QuadrotorPlusHoverEnv(frame_skip=5, env_bounding_box=1.2,
randomize_reset=True)`` directly (``gym_multirotor/__init__.py:8-12``; ``quadrotor_plus_hover.py:6,17-18``).  The
model is ``assets/quadrotor_plus.xml``, resolved relative to ``base_env.py`` and loaded through gym's
mujoco_py-backed ``MujocoEnv`` (``gym_multirotor/envs/mujoco/base_env.py:113,241``; the step reads and forwards
``self.sim`` at ``gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:63-64,95-96,110,114``).  Gym 0.23.1's
``MujocoEnv.reset(*, seed=None, return_info=False, options=None)`` is the native reset
(``gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120``), which is why the profile's ``reset_kwargs`` lists ``seed``
and ``options`` (the SDK's permitted reset keywords, ``MHS/sdk/src/mhs/bridge/sim_host.py:242-246``).
"""


def make_env(**_options):
    """Build the registered ``QuadrotorPlusHoverEnv-v0`` directly (imports happen here)."""
    import gym  # noqa: F401 - the package __init__ imports gym.envs.registration
    import gym_multirotor  # noqa: F401 - the import runs register(...) for QuadrotorPlusHoverEnv-v0
    from gym_multirotor.envs.mujoco.quadrotor_plus_hover import QuadrotorPlusHoverEnv

    return QuadrotorPlusHoverEnv(frame_skip=5, env_bounding_box=1.2, randomize_reset=True)
