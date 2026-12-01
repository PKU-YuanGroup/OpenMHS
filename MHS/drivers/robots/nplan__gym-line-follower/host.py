"""The ``sim`` backend of gym-line-follower, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the SDK's
``builtin:halt`` fences new steps and resets.  An in-flight world call can finish before read-back confirms the stop.
``mhs.safety.reset`` releases a confirmed halt (OpenMHS main at 75188b9a, ``MHS/sdk/docs/sim-host.md:102-108,123-128``).
That stop is not an upstream function; ``LineFollowerEnv`` publishes no pause or stop, and ``close`` only closes a
matplotlib plot (``gym_line_follower/envs/line_follower_env.py:317-321``). The fake backend and the fake gate never
import this module.

The factory imports ``gym_line_follower`` so its module-level legacy-gym ``register`` calls create the ids
(``gym_line_follower/__init__.py:1-12``), then returns ``gym.make("LineFollower-v0", gui=False)`` from the same legacy
``gym`` registry.  The factory selects the pinned registration with no package-added wrapper, patch, or
working-directory change.  The factory passes ``gui=False``, so ``BulletClient`` falls back to ``p.DIRECT`` if the
shared-memory connection fails (``line_follower_env.py:104``; ``gym_line_follower/bullet_client.py:9-14``).  The
recorded deployment runs without a display (``sim.lock.json``, no ``environment.display``).  The upstream default is
``gui=True`` (``line_follower_env.py:31``).  ``reset()`` takes no arguments (``line_follower_env.py:127``), so the
profile's ``reset_kwargs`` is empty.
"""


def make_env(**_options):
    """Build the upstream ``LineFollower-v0`` environment (imports happen here only)."""
    import gym
    import gym_line_follower  # noqa: F401 - importing it runs register(...) (gym_line_follower/__init__.py:1-12)

    return gym.make("LineFollower-v0", gui=False)
