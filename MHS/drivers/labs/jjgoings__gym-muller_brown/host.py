"""The ``sim`` backend of the discrete Muller-Brown environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation.  That stop is not an upstream function: ``MullerBrownDiscreteEnv`` publishes no
pause or stop (``gym_muller_brown/envs/muller_brown_discrete.py:8-120``).  The fake gate does not import this module.

The factory imports ``gym_muller_brown`` so the module-level ``register`` call creates the environment id in the
legacy ``gym`` registry (``gym_muller_brown/__init__.py:1-7``), then returns ``gym.make("MullerBrownDiscrete-v0")``,
which constructs the class with the registered ``m=5`` and ``n=5``.  The upstream ``reset()`` takes neither a seed nor
options (``gym_muller_brown/envs/muller_brown_discrete.py:117-120``).
"""


def make_env(**_options):
    """Build the upstream ``MullerBrownDiscreteEnv`` (imports happen here only)."""
    import gym
    import gym_muller_brown

    # Importing the package runs register(...) (gym_muller_brown/__init__.py:1-7).
    if gym_muller_brown.__name__ != "gym_muller_brown":
        raise RuntimeError("gym_muller_brown did not import as itself")
    return gym.make("MullerBrownDiscrete-v0")
