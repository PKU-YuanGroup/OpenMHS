"""The ``sim`` backend of ReconArena, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host refuses
to advance the simulation.  That stop is not an upstream function; the environment publishes no pause and ``close``
only disconnects the client it opened (``gym_marl_reconnaissance/envs/recon_arena.py:334-342``).  The fake backend
and the fake gate never import this module.

The child imports legacy Gym and the module that registers ``recon-arena-v0``, then calls
``gym.make('recon-arena-v0')`` with the registered constructor defaults
(``gym_marl_reconnaissance/__init__.py:1-6``, ``recon_arena.py:74-87``).  The debug script uses the same
registration with YAML overrides (``experiments/script.py:15,19,38-47``).  The factory adds no package wrapper,
patch, constructor arguments or directory change, and its two imports run inside the child.  ``reset()`` takes
neither ``seed`` nor ``options`` (``recon_arena.py:196``), which is why ``driver.py`` declares an empty
``reset_kwargs``.  The constructor opens one PyBullet client, and the host gives every driver its own process.
"""


def make_env(**_options):
    """Build the upstream ``recon-arena-v0`` environment (imports happen here only)."""
    import gym
    import gym_marl_reconnaissance  # noqa: F401 - importing it runs register(...) (__init__.py:1-5)

    return gym.make("recon-arena-v0")
