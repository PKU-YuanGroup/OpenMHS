"""The ``sim`` backend of the IKEA furniture-assembly environment, built inside the isolated simulator host.

The endpoint never imports this module.  ``process_by_backend["sim"]`` in ``driver.py`` starts a child process
(``mhs.bridge.sim_host``) that imports this module and calls :func:`make_env` on its world lane, the same thread
that later resets, steps and closes the environment.  The profile's stop is the SDK host's built-in halt: the host
refuses to advance the simulation.  That stop is not an upstream function; ``FurnitureGym`` publishes no pause or
stop and ``close`` only disconnects Unity and destroys a viewer (``furniture/env/furniture.py:686-692``).

The package isolates upstream command-line parsing and the default PyBullet client in the SDK child.  The child is
launched with its script as its only argument, so ``FurnitureGym`` uses parser defaults before the registration and
factory keyword overrides.  ``FurnitureGym.__init__`` parses the process command line
(``furniture/env/furniture_gym.py:23-27``), and the Sawyer inverse-kinematics controller opens the process-global
PyBullet ``DIRECT`` client with no client id and requests real-time simulation
(``furniture/env/controllers/sawyer_ik_controller.py:104-125``; ``MHS/sdk/src/mhs/bridge/sim_host.py:726``).

The factory imports ``furniture.env``, whose module body runs the legacy-Gym ``register(...)`` call for
``IKEASawyer-v0`` (``furniture/env/__init__.py:4-15,33-43``), then returns
``gym.make("IKEASawyer-v0", unity=False, record_vid=False)`` from that same legacy ``gym``.  ``unity=False`` skips
the Unity interface (``furniture/config/furniture.py:20-23``; ``furniture/env/furniture.py:174-182``);
``record_vid=False`` skips the ``VideoRecorder`` whose constructor would create ``./videos``
(``furniture/config/furniture.py:147-148``; ``furniture/env/furniture.py:143-155``;
``furniture/util/video_recorder.py:19-32``); neither changes physics, observations, rewards or actions.  The
registration's ``furniture_name`` ``swivel_chair_0700`` and ``background`` ``Industrial`` remain unchanged.
``FurnitureGym.reset`` takes no seed or options (``furniture/env/furniture_gym.py:52-57``), which is why the
process profile declares ``reset_kwargs=[]``.
"""


def make_env(**_options):
    """Build the registered upstream ``IKEASawyer-v0`` (imports happen here only)."""
    import gym
    import furniture.env  # noqa: F401 - the import runs register(...) for IKEASawyer-v0

    # The registration supplies id, name, furniture_name, background and port; unity=False and record_vid=False
    # are the upstream constructor's own headless and recording switches (furniture/config/furniture.py:20-23,
    # :147-148).
    return gym.make("IKEASawyer-v0", unity=False, record_vid=False)
