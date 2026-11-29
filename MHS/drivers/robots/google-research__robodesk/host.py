"""The sim backend's environment factory.  The simulator host imports this module; the endpoint does not.

RoboDesk builds a dm_control render context inside every ``step`` and ``reset`` (robodesk/robodesk.py:114-133,
:242, :380-381).  That context's finalizer belongs to the thread that created it, so the environment runs in the
host process, which collects only on the thread that calls ``step``, ``reset`` and ``close``.  ``step`` and
``reset`` have no pause and no stop (robodesk/robodesk.py:168-197, :207-229).
"""


def make_env(**_options):
    """Construct ``RoboDesk`` with the upstream constructor defaults (robodesk/robodesk.py:19-20)."""
    from robodesk.robodesk import RoboDesk

    return RoboDesk()
