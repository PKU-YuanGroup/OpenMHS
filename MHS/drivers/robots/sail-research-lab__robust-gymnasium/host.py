"""The ``sim`` backend of robust-gymnasium CartPole-v1, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation.  That stop is not an upstream function.  The fake gate does not import this
module.

The factory imports the dotted class path ``robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv``.  That
import triggers the package's eager import path, whose module-level ``register`` calls create ``CartPole-v1`` with
that entry point (``robust_gymnasium/envs/__init__.py:27-33``, through ``robust_gymnasium/__init__.py:12-26``), and
it selects the pinned fork's class.  The package-level ``classic_control.CartPoleEnv`` is not used: it re-exports the
external Gymnasium class (``robust_gymnasium/envs/classic_control/__init__.py:1-2``).  The import runs only in the
host child: the SDK's isolated child calls ``.host:make_env``, which imports and constructs the pinned ``CartPoleEnv``
(``MHS/sdk/docs/sim-host.md:45-51`` at OpenMHS 6accc1ab); that child also contains the package's import-time argument
parsing (``robust_gymnasium/envs/robust_maze/ant_maze.py:14-16``).  The factory changes no working directory and
supplies no constructor arguments.  It does not call ``robust_gymnasium.make``: the class inherits ``gymnasium.Env``
(``robust_gymnasium/envs/classic_control/cartpole.py:19``) while ``make`` requires the package's own
``robust_gymnasium.Env`` and raises ``TypeError`` otherwise
(``robust_gymnasium/envs/registration.py:769-781``).  The package's ``Wrapper`` asserts the same
(``robust_gymnasium/core.py:309``), so the ``TimeLimit`` wrapper the registration names
(``robust_gymnasium/envs/__init__.py:31``) cannot be applied to it either.  The returned environment is the bare
constructor's object, whose ``step`` always reports ``truncated=False``
(``robust_gymnasium/envs/classic_control/cartpole.py:231-232``); that gap is published in the driver's
``fidelity_by_backend["sim"]``.  The upstream ``reset`` accepts ``seed`` and ``options``
(``robust_gymnasium/envs/classic_control/cartpole.py:234-239``), which match the profile's ``reset_kwargs``.
"""


def make_env(**_options):
    """Build the upstream ``CartPoleEnv`` (the dotted import happens here only)."""
    from robust_gymnasium.envs.classic_control.cartpole import CartPoleEnv

    return CartPoleEnv()
