"""The ``sim`` backend of the dexterous-gym EggHandOver environment, built inside the isolated simulator host.

The endpoint never imports this module. ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment. The profile's stop is the SDK host's built-in halt: the host
fences new step and reset calls and confirms the halt once the fence is set and the current world call has finished;
a safety reset clears the fence without rewinding the simulation (``MHS/sdk/docs/sim-host.md:124-151``). That stop is
not an upstream function; the environment's ``close`` only drops a
viewer (``dexterous_gym/core/two_hand_robot_env.py:104-108``) and its ``reset`` takes no seed (``:90``). The fake gate
does not import this module.

The factory imports ``dexterous_gym``, whose module body runs the registration that creates ``EggHandOver-v0``
(``dexterous_gym/__init__.py:1,6-11``), then returns ``gym.make("EggHandOver-v0")`` from the legacy ``gym`` the
upstream registers in (``README.md:18-24``). The registration supplies ``reward_type='dense'`` and
``max_episode_steps=75`` (``dexterous_gym/__init__.py:6-11``), and Gym 0.17.2's ``make`` wraps the environment in
``TimeLimit(75)`` (``gym 0.17.2 gym/envs/registration.py:90-100``). The environment loads its MJCF from its
own installed package directory (``dexterous_gym/envs/egg_hand_over.py:6-7``) and builds ``mujoco_py.MjSim``
(``dexterous_gym/core/two_hand_robot_env.py:29-30``). Its native ``reset`` accepts neither ``seed`` nor ``options``
(``dexterous_gym/core/two_hand_robot_env.py:90``).
"""


def make_env(**_options):
    """Build the upstream ``EggHandOver-v0`` exactly as its registration does (imports happen here only)."""
    import gym
    import dexterous_gym

    # Importing the package runs register(...) (dexterous_gym/__init__.py:1,6-11).  The registration supplies the
    # environment kwargs and the TimeLimit; passing the driver's options here would change what it builds.
    return gym.make("EggHandOver-v0")
