"""The ``sim`` backend of the Yertle environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment (``MHS/sdk/docs/sim-host.md:45-51,130-135``).  The profile's
stop is the SDK host's built-in halt: the SDK's ``builtin:halt`` fences new step and reset calls and confirms after
any in-flight call finishes (``MHS/sdk/docs/sim-host.md:100-107,141-145``); the native class exposes ``close()``
for disconnect (``learning/yertle_env.py:126-400``).  The fake backend and the fake gate never import this module.

``YertleEnv`` is not registered with ``gymnasium.make``; the only registrations in the clone name Isaac Lab entry
points (``isaac_lab/__init__.py:10-57``).  The factory imports ``YertleEnv`` from ``learning``
(``learning/__init__.py:7-9``) and returns ``YertleEnv()`` with the constructor defaults ``config=None`` and
``render_mode=None`` (``learning/yertle_env.py:131-134``).  It makes no path mutation, working-directory change,
wrapper or patch.  Its execution is confined to the host child (``MHS/sdk/docs/sim-host.md:45-51,130-135``), and
the profile's ``reset_kwargs=["seed","options"]`` matches ``learning/yertle_env.py:247``.

The recorded install uses the pinned checkout on ``PYTHONPATH`` after the editable build fails
(``sim.lock.json:28-34,54``).  The checkout layout preserves ``simulation/yertle.urdf`` beside ``learning/``
(``learning/yertle_env.py:47-49``); the upstream README runs from the checkout (``README.md:122-125``), and the
clone is packaged (``pyproject.toml:1-28``).  Importing ``learning`` from the pinned checkout is the ordinary
import of the pinned file; no import path entry, alias, copy or stand-in is made here.

The child is used because PyBullet's client is process-global: ``_connect`` calls ``p.connect(p.DIRECT)``
(``learning/yertle_env.py:166-171``).  World setup, reset and stepping omit ``physicsClientId``
(``learning/yertle_env.py:174-178, :278-292``).  The isolated host gives this environment its own process.
``close()`` uses the stored client ID (``learning/yertle_env.py:397-400``).  The host's built-in halt is the native
stop.  Upstream ``reset`` takes the keyword-only ``seed`` and ``options`` (``learning/yertle_env.py:247``), so the
profile forwards both.
"""


def make_env(**_options):
    """Build the upstream ``YertleEnv`` with its default constructor (``learning/yertle_env.py:131``)."""
    from learning import YertleEnv

    return YertleEnv()
