"""The ``sim`` backend of BiGym 2.0 ``drawer_top_open``, built inside the isolated simulator host.

The endpoint never imports this module. ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment. The profile's stop is the SDK host's built-in halt: the host refuses
further world calls and does not call the environment; it is not an upstream function
(``MHS/sdk/docs/sim-host.md``, "The built-in halt"). The fake backend and the fake gate never import this module.

The factory returns exactly what the upstream public constructor returns: ``bigym.loco.make_gym("drawer_top_open")``
(``bigym/loco/__init__.py:65-69``), which is ``GymnasiumEnv(make("drawer_top_open"))``
(``bigym/loco/gym_adapter.py:305-322``). ``drawer_top_open`` is the registered task ``DrawerTopOpenG1``; it has a
budget of 13,500 upstream environment steps, equivalent to 1,350 control calls at the default downsample rate of ten
(``bigym/loco/tasks.py:158``, ``bigym/loco/env.py:87-97``, ``docs/official_configuration.md:95-98``). It is built
with no overrides, so ``make`` uses the task's official ``EnvConfig`` (``bigym/loco/env.py:1236-1276``). Nothing is
wrapped, patched or subclassed.

The child is used because the upstream constructor creates the MuJoCo offscreen renderers and their GL contexts
(``bigym/bigym_env.py:352-361``); the built-in halt profile constructs and drives the environment on one lane, so each
renderer is used from the thread that created it. Upstream ``reset`` accepts ``seed`` and ``options`` keyword-only
(``bigym/loco/gym_adapter.py:135-150``); the profile forwards both.
"""


def make_env(**_options):
    """Build the installed upstream ``drawer_top_open`` environment (imports happen here only)."""
    from bigym.loco import make_gym

    return make_gym("drawer_top_open")
