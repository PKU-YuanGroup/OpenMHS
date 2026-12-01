"""The ``sim`` backend of the PyBullet UR5 peg-in-hole environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation, and that refusal is not an upstream function.  ``PegInHoleGymEnv`` publishes no
stop or pause: ``render`` returns ``None`` and ``close`` only disconnects the PyBullet client (``rlenv.py:264-268``).

``PegInHoleGymEnv`` is a plain ``gymnasium.Env`` with a no-argument constructor (``rlenv.py:13-14``); the upstream
training and test entry points construct it directly (``main_rl.py:6,20,55``), so the factory builds the class the
same way.  The constructor opens a PyBullet GUI client (``rlenv.py:16``) and calls ``self.reset()``
(``rlenv.py:45``); both the constructor and every later reset load URDFs through paths relative to the process
working directory: ``./urdf/ur5_robotiq_85.urdf`` (``rlenv.py:61``) and ``./urdf/box.urdf`` (``rlenv.py:115``).
The factory therefore changes the host child's working directory to the directory of the imported ``rlenv`` module
and leaves it there for the process lifetime, because the constructor and every later reset load those paths
relative to it (``rlenv.py:28-29,45,61,115``); the README's example command is ``python main_rl.py``
(``README.md:109``).  This child process is the driver's alone, so the directory change touches nothing else.
Nothing on the returned object is wrapped, replaced or subclassed.
"""


def make_env(**_options):
    """Build the upstream ``rlenv.PegInHoleGymEnv`` (imports happen here only)."""
    import os

    import rlenv

    # The constructor and reset load ./urdf/... relative to the process working directory (rlenv.py:61,115);
    # this is the child process's own directory, so it stays set for every later reset.
    os.chdir(os.path.dirname(os.path.abspath(rlenv.__file__)))
    return rlenv.PegInHoleGymEnv()
