"""The ``sim`` backend of Stable Retro, built inside the isolated simulator host.

The endpoint never imports this module.  The SDK's ``ProcessHost`` launches ``sim_host_child.py``, which imports this
package's factory and constructs the environment on the world lane (``MHS/sdk/src/mhs/bridge/sim_host.py:83,
623-625``; ``MHS/sdk/docs/sim-host.md:45-52``), the same thread that later resets, steps and closes the environment.
That child is what makes the upstream usable here: the emulator is a process-global singleton, and
``PyRetroEmulator``'s constructor refuses a second live emulator (``src/retro.cpp:37-39`` reads the single static
``Emulator::isLoaded()``).  ``RetroEnv.__init__`` creates that one emulator (``stable_retro/retro_env.py:124``) and
``close`` deletes it (``stable_retro/retro_env.py:304-309``), so each driver owns one environment in one process and
the gate's several drivers never share it.

The factory calls the package's own documented factory, ``stable_retro.make(game)``
(``stable_retro/__init__.py:56-72``), with the non-commercial Airstriker Genesis ROM the README says is included for
testing (``README.md:129-130``); ``make`` returns ``RetroEnv`` unchanged.  The factory selects ``Integrations.STABLE``
explicitly to use the bundled stable integration.  In a fresh default configuration, ``DEFAULT`` resolves to the same
integration (``stable_retro/data/__init__.py:41-73,94-127``; ``stable_retro/retro_env.py:34,39-44``).  The factory
itself imports the installed upstream inside the child and returns the original ``RetroEnv``.  It adds no wrapper,
patch, or working-directory change (``stable_retro/__init__.py:4-10,56-72``).

``render_mode="rgb_array"`` is the constructor's own headless render mode (``retro_env.py:23``, ``:36``); it prevents
the human viewer path (``retro_env.py:254-255,282-301``).  Upstream ``reset`` accepts ``seed`` and ``options``
(``retro_env.py:259``), so the profile's ``reset_kwargs`` lists both.

The profile's stop is the SDK host's built-in halt: the host refuses to advance the simulation.  That stop is not an
upstream function; ``RetroEnv`` publishes no pause or stop, only ``close`` (``retro_env.py:304-309``).  The fake
backend and the fake gate never import this module.
"""


def make_env(**_options):
    """Build the upstream ``RetroEnv`` for the included test ROM (imports happen here only)."""
    import stable_retro

    return stable_retro.make(
        "Airstriker-Genesis-v0",
        inttype=stable_retro.data.Integrations.STABLE,
        render_mode="rgb_array",
    )
