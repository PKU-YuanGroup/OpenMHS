"""The ``sim`` backend of VIMA-Bench, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host refuses
to advance the simulation.  That stop is not an upstream function; ``VIMAEnvBase`` publishes no pause and ``close``
only disconnects the PyBullet client it opened (``vima_bench/env/base.py:221-222``).  The fake backend and the fake
gate never import this module.

The factory calls the clone's own public factory ``vima_bench.make`` (``vima_bench/__init__.py:14-53``) with the
README's task ``visual_manipulation`` (``README.md:33-37``,
``vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:27``).  ``display_debug_window=False``
keeps ``connect_pybullet_hook`` on ``p.DIRECT`` (``vima_bench/env/base.py:156-157``).  The selected ``name`` prompt
expressions (``simple_manipulation.py:35-36,66-76``) avoid the default ``image`` branch: the image branch opens a
temporary ``DIRECT`` client and requests ``ER_BULLET_HARDWARE_OPENGL``; the name branch formats the object name and
adds its color when configured (``vima_bench/tasks/components/placeholders/placeholder_obj.py:115-124,148-193``).
The scene, objects, observations, action space and task logic do not change.  The upstream environment is returned directly, with no wrapper and no
reset: ``VIMAEnvBase.reset(workspace_only=False)`` takes only that keyword (``vima_bench/env/base.py:248``), so
``driver.py`` declares an empty ``reset_kwargs``; when no reset was requested, the bridge resets before the first
step.  The step path calls
PyBullet without ``physicsClientId`` (``vima_bench/tasks/components/end_effectors.py:193-203,257-288``), so the
host's one environment per process is what those calls need.
"""


def make_env(**_options):
    """Build the upstream VIMA-Bench environment (imports happen here only)."""
    import vima_bench

    return vima_bench.make(
        "visual_manipulation",
        display_debug_window=False,
        task_kwargs={"dragged_obj_express_types": "name", "base_obj_express_types": "name"},
    )
