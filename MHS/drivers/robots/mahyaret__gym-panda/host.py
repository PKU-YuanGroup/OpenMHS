"""The ``sim`` backend of the gym-panda environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation.  That stop is not an upstream function; ``PandaEnv`` publishes no pause or stop
and ``close`` only disconnects the PyBullet client (``gym_panda/envs/panda_env.py:121-122``).  The fake backend and
the fake gate never import this module.

The factory imports ``gym_panda`` so its module-level ``register`` call creates ``panda-v0``
(``gym_panda/__init__.py:1-6``), then returns ``gym.make("panda-v0")`` from the same legacy ``gym`` registry, as
``README.md:39-41`` does.  It follows that usage exactly: both imports happen in the child, with no directory change,
constructor kwargs, package-added wrapper or patch.  ``PandaEnv`` uses the implicit PyBullet client for construction,
stepping, reset, rendering and disconnect (``gym_panda/envs/panda_env.py:18-23,25-116,121-122``); the profile's
``reset_kwargs`` is empty because ``reset`` takes no arguments (``gym_panda/envs/panda_env.py:68``).  A requested
seed is discarded by the hosted reset, which calls ``reset()`` without arguments and reports ``seed: 0``; seed
receipt handling belongs to the SDK.
"""


def make_env(**_options):
    """Build the upstream ``panda-v0`` environment (imports happen here only)."""
    import gym
    import gym_panda

    # Importing the package runs register(id='panda-v0', ...) (gym_panda/__init__.py:1-6).
    return gym.make("panda-v0")
