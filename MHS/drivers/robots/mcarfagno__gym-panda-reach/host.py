"""The ``sim`` backend of panda-reach-v0, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host refuses
to advance the simulation.  That stop is not an upstream function; ``PandaEnv`` publishes no pause or stop, and
``close`` only disconnects the PyBullet client (``gym_panda_reach/envs/panda_env.py:278-279``).  The fake backend and
the fake gate never import this module.

The factory imports ``gym_panda_reach`` so its module-level ``register`` call creates ``panda-reach-v0``
(``gym_panda_reach/__init__.py:1-6``), then returns ``gym.make("panda-reach-v0")`` from the same legacy ``gym``
registry, as ``README.md:25-27`` does.  It follows the upstream recipe with no package-added wrapper, patch,
working-directory change, or constructor options.  ``PandaEnv.__init__`` takes no arguments and opens a PyBullet GUI
client (``gym_panda_reach/envs/panda_env.py:23-29``), so the profile's ``reset_kwargs`` is empty because ``reset``
takes none (``gym_panda_reach/envs/panda_env.py:136``).  Each hosted instance has its own child process because
``PandaEnv`` discards the connection ID and uses implicit client selection
(``gym_panda_reach/envs/panda_env.py:26-29,47-85,136-218,249-279``; ``MHS/sdk/docs/sim-host.md:45-52,100-107``
at OpenMHS main 2b057e79).
"""


def make_env(**_options):
    """Build the upstream ``panda-reach-v0`` environment (imports happen here only)."""
    import gym
    import gym_panda_reach  # noqa: F401 - importing it runs the register(...) call (gym_panda_reach/__init__.py:3-6)

    return gym.make("panda-reach-v0")
