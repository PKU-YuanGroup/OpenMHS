"""The ``sim`` backend of the Genesis Unitree G1 environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The constructor calls ``gs.init()`` without arguments and suppresses
only a ``RuntimeError`` containing ``Genesis already initialized``
(``src/genesis_humanoid_rl/environments/humanoid_env.py:49-54``); the binding chooses process isolation, one environment
per child process, because Genesis initializes process-wide.  The profile's stop is the SDK host's built-in halt: the
host fences new ``step`` and ``reset`` calls, confirms halt after any in-flight world call has settled, and leaves the
last published observation readable when one exists (``MHS/sdk/docs/sim-host.md:100-124``;
``MHS/sdk/src/mhs/bridge/gymnasium.py:2809-2817``; OpenMHS main at a110d4c8).  That stop is not an upstream function;
``HumanoidWalkingEnv.close`` is a no-op (``src/genesis_humanoid_rl/environments/humanoid_env.py:331-334``).  The fake
gate does not import this module.

The clone has packaging (``pyproject.toml:1-7,38-40``).  The run installs it editable, as recorded in
``sim.lock.json`` under ``environment.install``, so the upstream module's own path calculation
(``src/genesis_humanoid_rl/environments/humanoid_env.py:17-21``) reaches ``robot_grounding`` and the G1 assets in
the checkout (``assets/robots/g1/g1_29dof.urdf`` at ``:98``).  No ``source-path.txt`` is used.  The environment is
the class the package publishes (``humanoid_env.py:24``) with its constructor defaults (``:32-39``) and
``show_viewer`` left False (``:83``).  ``reset`` is called once because both spaces stay unset until the robot is
loaded (``:61-67``, ``:128-139``); ``SB3HumanoidEnv.__init__`` resets once for the same reason
(``src/genesis_humanoid_rl/environments/sb3_wrapper.py:43-48``).  ``HumanoidWalk-v0`` is the unused default
``env_id`` in ``make_humanoid_env``; the factory directly constructs ``SB3HumanoidEnv`` and the pinned Python tree
has no registration for that ID (``sb3_wrapper.py:131-154``).

``reset`` accepts ``seed`` and ``options`` (``humanoid_env.py:71-73``).  Nothing on the returned environment is
wrapped, patched or replaced.
"""


def make_env(**_options):
    """Build the upstream ``HumanoidWalkingEnv`` (imports happen here only)."""
    from genesis_humanoid_rl.environments.humanoid_env import HumanoidWalkingEnv

    env = HumanoidWalkingEnv()
    # The spaces are None until reset loads the G1 (humanoid_env.py:61-67, :128-139).
    env.reset()
    return env
