"""The ``sim`` backend of RoboDesk, built inside the isolated simulator host.

The endpoint never imports this module. ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment. The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation. That stop is not an upstream function; RoboDesk publishes no simulator pause.
The fake backend and the fake gate never import this module.

The factory calls the installed ``robodesk.robodesk:RoboDesk`` with the constructor defaults
(robodesk/robodesk.py:19-20). The package does not register a gym id (robodesk/__init__.py:1). Upstream ``reset``
takes no arguments (robodesk/robodesk.py:207), so the profile's ``reset_kwargs`` is empty.
"""


def make_env(**_options):
    """Build the upstream ``RoboDesk`` environment (imports happen here only)."""
    from robodesk.robodesk import RoboDesk as RoboDeskEnv

    return RoboDeskEnv()
