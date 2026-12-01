"""The ``sim`` backend of DroneNavigation-v0, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host refuses
to advance the simulation.  That stop is not an upstream function; the upstream has no pause, and ``close`` only
calls ``p.disconnect(self.client)`` (``drone_envs/envs/drone_env_v0.py:121-122``).  The fake backend and the fake gate
never import this module.

The factory imports ``drone_envs`` so the module body runs the legacy-gym ``register`` calls
(``drone_envs/__init__.py:1-10``), then returns ``gym.make("DroneNavigation-v0")``.  That is the same construction
the upstream's own script uses (``run.py:91``), and it builds the class the registration names
(``drone_envs/__init__.py:2-5``).  The constructor takes no arguments (``drone_envs/envs/drone_env_v0.py:17``) and
the registration passes no keyword arguments, so there are none to add.  Its ``reset()`` takes neither ``seed`` nor
``options`` (``drone_envs/envs/drone_env_v0.py:82``), which is why ``driver.py`` declares an empty
``reset_kwargs``.  The constructor opens one GUI PyBullet client (``drone_envs/envs/drone_env_v0.py:51`` with
``drone_envs/config.py:4``), and the step path names no ``physicsClientId`` (``drone_envs/envs/drone_env_v0.py:67``;
``drone_envs/resources/drone.py:29-35``); the host gives every driver its own process.
"""


def make_env(**_options):
    """Build the upstream ``DroneNavigation-v0`` environment (imports happen here only)."""
    import gym
    import drone_envs  # noqa: F401 - importing it runs the register(...) calls (drone_envs/__init__.py:1-10)

    return gym.make("DroneNavigation-v0")
