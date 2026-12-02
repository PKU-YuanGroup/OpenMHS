"""The ``sim`` backend of metaworld2gym, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread that
later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host fences
new step and reset calls and confirms halt once the flag is set and no world call is active
(``MHS/sdk/docs/sim-host.md:160-170``; ``MHS/sdk/src/mhs/bridge/sim_host_child.py:759-776``).  That stop is not an
upstream function; ``MetaWorldEnv.close`` only closes the wrapped environment
(``metaworld2gym/metaworld_env.py:314-315``).  The fake gate never imports this module.

The wrapper has no ``gym.register`` call, and ``metaworld2gym/__init__.py:1-10`` exports ``MetaWorldEnv`` and
``make``; ``make`` constructs ``MetaWorldEnv`` directly (``metaworld2gym/metaworld_env.py:318-332``).  The factory
imports ``metaworld2gym`` inside this function, makes no working-directory change and returns that upstream environment
directly.  The key ``assembly-v2-goal-observable`` resolves to the goal-observable subclass of
``SawyerNutAssemblyEnvV2`` (``metaworld/envs/mujoco/env_dict.py:161-162,610-643``), with ``image``, ``agent_pos`` and
``full_state`` selected and the remaining ``MetaWorldEnv`` constructor defaults retained
(``metaworld2gym/metaworld_env.py:118-139,318-332``).  ``reset_kwargs=[]`` matches the parameterless
``MetaWorldEnv.reset`` (``metaworld2gym/metaworld_env.py:302-308``).

The CPU deployment selects ``image``, ``agent_pos`` and ``full_state`` to avoid the shared depth/point-cloud path,
whose FPS branch moves tensors to CUDA device 0
(``metaworld2gym/metaworld_env.py:60-83,128-131,153-177,222-254,276-293``; ``sim.lock.json``
``environment.run_env``).  The RGB call uses offscreen OSMesa, which ignores that ID (installed ``mujoco-py``
2.1.2.14 ``mjsim.pyx:131-166`` and ``gl/osmesashim.c:18-29``).  The constructor creates local descriptors for a
uint8 image and two float32 vectors (``metaworld2gym/metaworld_env.py:153-161,172-173,204-205``) without exposing
them as ``observation_space``.  The served image is the wrapper's channel-first uint8 ``(3, image_size, image_size)``
array; no value, shape, dtype or bound is changed here.

The constructor assigns ``self.action_space`` and keeps the observation-space descriptors in a local dictionary
(``metaworld2gym/metaworld_env.py:145-208``); it never assigns ``self.observation_space``.  The host profile
therefore declares ``"observation_space": "from_reset"`` and the child derives the space from one native ``reset()``:
a Dict in the order ``image``, ``agent_pos``, ``full_state``, with ``image`` a
uint8 0..255 ``(3, 224, 224)`` box and the two vectors unbounded float64 ``(9,)`` and ``(39,)`` boxes
(``metaworld2gym/metaworld_env.py:214-230,276-308``;
``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:26-27,198-200,308-374``; ``MHS/sdk/docs/sim-host.md:72-91``).
That extra reset advances the wrapper's random stream before the bridge's first reset.  ``reset()`` takes no
arguments (``metaworld2gym/metaworld_env.py:302-308``).

The child is used because mujoco-py's offscreen renderer is process-global: the OSMesa context and its 1024 x 1024
buffer are module-level C state (``mujoco_py/gl/osmesashim.c:4-37``) and ``MjSim.render`` holds a module-level lock
(``mujoco_py/mjsim.pyx:6,155-166``).  The host constructs, resets, steps and closes on one lane, the same thread
that created the renderer.
"""


def make_env(**_options):
    """Build the upstream ``MetaWorldEnv`` for the assembly task (imports happen here only)."""
    import metaworld2gym

    return metaworld2gym.make(
        "assembly-v2-goal-observable",
        observation_meta=("image", "agent_pos", "full_state"),
    )
