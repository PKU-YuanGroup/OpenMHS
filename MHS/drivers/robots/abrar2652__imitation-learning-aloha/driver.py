"""OpenMHS driver for gh.abrar2652/imitation-learning-aloha: the Gym Aloha insertion environment.

The served environment is ``gym_aloha/AlohaInsertion-v0``, registered in the clone's ``gym_aloha/__init__.py:3-10``
with ``entry_point="gym_aloha.env:AlohaEnv"``, ``max_episode_steps=300``, and the registration kwargs
``obs_type="pixels"`` and ``task="insertion"``.  Importing ``gym_aloha`` runs that module-level registration, so the
driver names it as ``env_module``.  A GymnasiumDriver is configuration only: ``env_id`` names the environment and the
bridge derives the action and observation schemas from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` a 14-element vector bounded by
``Box(-1, 1, shape=(14,), float32)`` (six arm targets and a normalized gripper per arm, ``constants.py:30-48``);
``cap.world.reset.v1`` takes ``{seed, options}``, ``cap.world.seed.v1`` takes ``{seed}``, and the observation for the
``pixels`` mode is ``{"top": 480 x 640 x 3 uint8}`` (``env.py:56-66``).  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit.

The ``sim`` backend is the real registered environment built by ``make_sim_env`` (``gymnasium.make`` after importing
``gym_aloha``), which is exactly what ``GymnasiumDriver`` would build implicitly.  The task renders three 480 x 640
frames on every observation (``tasks/sim.py:95-97``) and the ``pixels`` mode keeps the top one (``env.py:192``);
those 921600 ``uint8`` values, carried as a JSON number list, are what pushes the 5000 ms ``cap.world.step.v1`` class
bound (``MHS/spec/capabilities.json:422``).  The backend therefore wraps the upstream environment in a pass-through
that carries large arrays losslessly as a base64 envelope with their dtype and shape: every value is preserved and
can be reconstructed exactly, while the JSON representation is compact.  The wrapper changes no physics, action,
reward, termination, observation space or observation value and never patches or subclasses the upstream class.

The gate cannot import gymnasium, dm_control or MuJoCo, so the ``fake`` backend is the package's own pure Python
stand-in (``fake.py``).  The ``fidelity`` attribute describes that fake (F0); ``fidelity_by_backend["sim"]`` carries
the real MuJoCo model's contract (F1) so the sim endpoint does not publish the fake's contract.  The gaps say what is
not modelled and what was not compared.  Every constant and rule cites a line of the clone at the pinned commit
``4180b39b634420e614be283c9336c1a62e307499``.  This package is model-authored and unreviewed: it is checked on the
fake backend here and on the real simulator by the orchestrator's ``--backend sim`` run.
"""

import base64
from collections.abc import Mapping

from mhs.driver import Fact, GymnasiumDriver

INIT = "gym-aloha/gym_aloha/__init__.py"
ENV = "gym-aloha/gym_aloha/env.py"
CONST = "gym-aloha/gym_aloha/constants.py"
UTILS = "gym-aloha/gym_aloha/utils.py"
SIM = "gym-aloha/gym_aloha/tasks/sim.py"

#: Arrays at least this large are carried as a lossless base64 envelope in the sim backend's observation.
_ENVELOPE_MIN_VALUES = 1024


def _lossless(value):
    """Carry large native arrays in a JSON-safe envelope without changing their values.

    ``BimanualViperXTask.get_observation`` returns the 480 x 640 x 3 top image as a NumPy ``uint8`` array
    (``tasks/sim.py:95-97``; ``env.py:192``).  The bridge's default JSON projection makes a list of 921600 numbers,
    and the server hashes and copies that list several times; the class bound of ``cap.world.step.v1`` is 5000 ms
    (``MHS/spec/capabilities.json:422``).  The envelope keeps the dtype, shape and raw bytes, so a reader gets
    exactly the same values back, and the bridge and server handle one string instead of 921600 numbers.
    """
    if isinstance(value, Mapping):
        return {str(key): _lossless(item) for key, item in value.items()}
    size = getattr(value, "size", None)
    dtype = getattr(value, "dtype", None)
    shape = getattr(value, "shape", None)
    tobytes = getattr(value, "tobytes", None)
    kind = getattr(dtype, "kind", None)
    if (isinstance(size, int) and size >= _ENVELOPE_MIN_VALUES and isinstance(kind, str)
            and kind in ("b", "u", "i", "f", "c") and shape is not None and callable(tobytes)):
        return {
            "encoding": "base64",
            "dtype": str(getattr(dtype, "str", dtype)),
            "shape": [int(item) for item in shape],
            "data": base64.b64encode(tobytes()).decode("ascii"),
        }
    return value


class _LosslessObservationEnv:
    """The upstream environment, whose observations are carried losslessly in the bridge's JSON form.

    This is a pass-through: ``reset`` and ``step`` delegate to the registered environment and return its reward,
    terminal flags and info unchanged; only large observation arrays are encoded (``_lossless``).  The action and
    observation spaces are the upstream objects, so the bridge derives the same contract.  ``__getattr__`` forwards
    every other attribute (``unwrapped``, ``spec``, ``metadata``) to the upstream environment.
    """

    def __init__(self, env):
        self._env = env
        self.action_space = env.action_space
        self.observation_space = env.observation_space

    def reset(self, **kwargs):
        observation, info = self._env.reset(**kwargs)
        return _lossless(observation), info

    def step(self, action):
        observation, reward, terminated, truncated, info = self._env.step(action)
        return _lossless(observation), reward, terminated, truncated, info

    def render(self):
        return self._env.render()

    def close(self):
        self._env.close()

    def __getattr__(self, name):
        return getattr(self._env, name)


def make_sim_env():
    """Build the real registered environment (``gym_aloha/__init__.py:3-10``) with its large arrays carried losslessly."""
    import gym_aloha  # noqa: F401 - the module body runs the register(...) calls at __init__.py:3-11
    import gymnasium

    return _LosslessObservationEnv(gymnasium.make(Aloha.env_id, **dict(Aloha.env_kwargs)))


class Aloha(GymnasiumDriver):
    device_id = "aloha-insertion"
    env_id = "gym_aloha/AlohaInsertion-v0"
    #: Importing gym_aloha runs the module-level register(...) calls (gym_aloha/__init__.py:1-11).
    env_module = "gym_aloha"
    env_kwargs = {"obs_type": "pixels", "task": "insertion"}
    native = "gym_aloha.env:AlohaEnv"
    backends = {"fake": ".fake:FakeAlohaEnv", "sim": make_sim_env}
    action_space_ref = f"{ENV}:127-132"
    display_name = "Gym Aloha bimanual insertion (AlohaInsertion-v0)"
    vendor, model = "abrar2652", "gym_aloha/AlohaInsertion-v0"
    tags = ["aloha", "bimanual", "insertion", "manipulation", "imitation-learning", "simulation", "gymnasium"]
    risk = "R0"
    facts = [
        Fact("Importing gym_aloha runs the module-level register(...) call that puts "
             "gym_aloha/AlohaInsertion-v0 in the registry", source="upstream_code", ref=f"{INIT}:1-11"),
        Fact("gym_aloha/AlohaInsertion-v0 is registered with entry_point gym_aloha.env:AlohaEnv, "
             "max_episode_steps 300 and kwargs obs_type pixels and task insertion", source="upstream_code",
             ref=f"{INIT}:3-10"),
        Fact("The registered environment is nondeterministic: the registration says so because even seeded "
             "rendered observations are slightly different", source="upstream_code", ref=f"{INIT}:7-9"),
        Fact("For a task other than pick_and_place the action space is Box(low=-1, high=1, shape=(len(ACTIONS),), "
             "dtype=float32)", source="upstream_code", ref=f"{ENV}:126-132"),
        Fact("ACTIONS has 14 entries: six arm targets and a normalized gripper position per arm, with the gripper "
             "0 close and 1 open", source="upstream_code", ref=f"{CONST}:30-48"),
        Fact("pick_and_place uses the seven SINGLE_ARM_ACTIONS instead of the bimanual ACTIONS", source="upstream_code",
             ref=f"{ENV}:119-125"),
        Fact("With obs_type pixels the observation space is a Dict with one top Box of shape "
             "(observation_height, observation_width, 3), values 0 to 255 and dtype uint8", source="upstream_code",
             ref=f"{ENV}:56-66"),
        Fact("The default observation_width is 640 and observation_height is 480", source="upstream_code",
             ref=f"{ENV}:31-34"),
        Fact("The pixels observation keeps only the top camera frame from the raw observation",
             source="upstream_code", ref=f"{ENV}:188-197"),
        Fact("BimanualViperXTask.get_observation renders three 480 x 640 camera frames (top, angle and front_close) "
             "on every call, whatever the constructor's observation_width/observation_height", source="upstream_code",
             ref=f"{SIM}:89-99"),
        Fact("render() always calls _render(visualize=True), and _render uses visualization_width/height in that "
             "branch, so observation_width/observation_height never size a task render", source="upstream_code",
             ref=f"{ENV}:134-143"),
        Fact("obs_type state raises NotImplementedError, so no state-only observation type exists", source="upstream_code",
             ref=f"{ENV}:49-50"),
        Fact("The simulation control timestep is DT = 0.02 seconds (50 Hz)", source="upstream_code",
             ref=f"{CONST}:5-6"),
        Fact("The insertion task loads gym_aloha/assets/bimanual_viperx_insertion.xml and the InsertionTask",
             source="upstream_code", ref=f"{ENV}:162-165"),
        Fact("A reset with a seed seeds the task RNG and samples the insertion peg and socket poses from that seed",
             source="upstream_code", ref=f"{ENV}:209-219"),
        Fact("The insertion reset samples the peg x uniformly from 0.1 to 0.2 and the socket x from -0.2 to -0.1, "
             "both y from 0.4 to 0.6 at z 0.05", source="upstream_code", ref=f"{UTILS}:18-43"),
        Fact("The insertion reward is 0, 1, 2 or 3 on the way and 4 when the pin is touched; the pin-touch check is "
             "the successful insertion", source="upstream_code", ref=f"{SIM}:203-222"),
        Fact("step returns the observation, reward, terminated, truncated and info; terminated is reward == 4, "
             "info is_success is the same test, and AlohaEnv itself always returns truncated False",
             source="upstream_code", ref=f"{ENV}:234-247"),
        Fact("The registered max_episode_steps is 300", source="upstream_code", ref=f"{INIT}:6"),
        Fact("render returns the top camera image from the MuJoCo physics", source="upstream_code",
             ref=f"{ENV}:134-152"),
        Fact("close does nothing in AlohaEnv", source="upstream_code", ref=f"{ENV}:249-250"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend (spec 05-fidelity section 2): a kinematic stand-in, not the
    #: upstream MuJoCo model.  ``fidelity_by_backend["sim"]`` carries the real simulator's contract.
    fidelity = {
        "engine": "gym_aloha:AlohaInsertion-v0 pure-Python kinematic fake (no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake seeds Python's random.Random from reset(seed) and repeats a trajectory for a seed; "
                     "it is not the upstream MuJoCo model, whose rendered observations are nondeterministic "
                     "(gym_aloha/__init__.py:7-9)",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is kinematic: it models no contacts, friction, actuator dynamics, gravity or sensors, so it "
            "is an F0 stand-in for the upstream MuJoCo rigid-body model",
            "the fake returns a 4 x 4 x 3 uint8 stand-in for the environment's 480 x 640 x 3 top camera RGB frame "
            "(env.py:56-66) to keep fake receipts small; it does not render MuJoCo",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "the fake's reset draws from Python's random.Random while upstream uses numpy RandomState and MuJoCo "
            "physics, so one seed does not give the same trajectory on the two",
            "the fake's success rule is a placeholder action threshold, not the upstream contact test between the "
            "red peg, the pin and the grippers (tasks/sim.py:177-222)",
            "snapshot and restore are not offered: AlohaEnv defines set_state but no get_state (env.py:252), so the "
            "bridge cannot offer the pair",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002).  The sim backend is the registered environment
    #: built by ``make_sim_env``; only the large observation arrays are carried losslessly in the JSON form.
    fidelity_by_backend = {
        "sim": {
            "engine": "gym_aloha:AlohaInsertion-v0 (dm_control MuJoCo)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "reset(seed) seeds the task RNG and the insertion pose sampler (env.py:209-219), but the "
                         "upstream registration sets nondeterministic=True because seeded rendered observations "
                         "are slightly different (gym_aloha/__init__.py:7-9), so replay is statistical, not "
                         "bit-exact",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the upstream is a MuJoCo/dm_control rigid-body model of two ViperX arms, a peg, a socket and a "
                "table; every physics, contact and rendering value is the upstream one",
                "BimanualViperXTask.get_observation renders three 480 x 640 x 3 frames per call "
                "(tasks/sim.py:95-97) and the pixels mode returns the top one (env.py:192); the two unused frames "
                "are rendered and discarded exactly as upstream does",
                "large uint8 arrays are carried losslessly as a base64 envelope with dtype and shape; the decoder "
                "reconstructs the same values, and nothing is resized, cropped, dropped or otherwise changed",
                "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
                "snapshot and restore are not offered: AlohaEnv defines set_state but no get_state (env.py:252), so "
                "the bridge cannot offer the pair",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
