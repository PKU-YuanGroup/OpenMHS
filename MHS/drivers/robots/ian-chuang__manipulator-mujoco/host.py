"""The ``sim`` backend of the Aubo i5 environment, built inside the isolated simulator host.

The endpoint never imports this module. ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment. The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation. That stop is not an upstream function. ``AuboI5Env`` publishes no pause or stop;
``close`` only closes a viewer (``manipulator_mujoco/envs/aubo_i5_env.py:173-178``) and ``step`` always runs the
operational-space controller and one physics step (``manipulator_mujoco/envs/aubo_i5_env.py:111-121``). The fake
gate does not import this module.

The factory imports ``manipulator_mujoco`` so the module-level ``register`` calls create the environment id
(``manipulator_mujoco/__init__.py:4-10``), then returns ``gymnasium.make("manipulator_mujoco/AuboI5Env-v0")``.
Upstream ``reset`` accepts ``seed`` and ``options`` (``manipulator_mujoco/envs/aubo_i5_env.py:96``).
"""


def make_env(**_options):
    """Build the upstream ``AuboI5Env`` (imports happen here only)."""
    import gymnasium as gym
    import manipulator_mujoco

    # Importing the package runs register(...) (manipulator_mujoco/__init__.py:4-10).
    if manipulator_mujoco.__name__ != "manipulator_mujoco":
        raise RuntimeError("manipulator_mujoco did not import as itself")
    return gym.make("manipulator_mujoco/AuboI5Env-v0")
