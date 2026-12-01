"""The ``sim`` backend of RoboDesk, built inside the isolated simulator host.

The endpoint never imports this module. ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment. The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation. That stop is not an upstream function; RoboDesk publishes no simulator pause.
The fake backend and the fake gate never import this module.

The factory calls the installed ``robodesk.robodesk:RoboDesk`` with the constructor defaults
(robodesk/robodesk.py:19-20). The package does not register a gym id (robodesk/__init__.py:1). Upstream ``reset``
takes no arguments (robodesk/robodesk.py:207), so the profile's ``reset_kwargs`` is empty.

``close`` also frees the two dm_control physics the environment holds, ``physics`` and ``physics_copy``
(robodesk/robodesk.py:24-25); RoboDesk defines no ``close`` of its own. The host drops the environment on the lane
that built it and collects there. Without this step that collection reached dm_control's finalizer of the MuJoCo
render context, which waited for its render thread to free the context, and that thread had already ended: the
child process then waited until the host's close bound (60 s) and was terminated. ``Physics.free`` releases the
render context while the render thread still runs, so the collection that follows has nothing left to wait for.
"""

_PHYSICS = ("physics", "physics_copy")


def make_env(**_options):
    """Build the upstream ``RoboDesk`` environment (imports happen here only)."""
    from robodesk.robodesk import RoboDesk as RoboDeskEnv

    return closing(RoboDeskEnv)()


def closing(upstream):
    """``upstream`` unchanged except that ``close`` runs the upstream ``close`` and then frees the physics."""

    class RoboDesk(upstream):
        def close(self):
            try:
                super().close()
            finally:
                free_physics(self)

    return RoboDesk


def free_physics(env) -> None:
    """Free each dm_control physics of ``env`` once; a physics that is already gone is skipped."""
    for name in _PHYSICS:
        physics = vars(env).pop(name, None)
        if physics is not None:
            physics.free()
