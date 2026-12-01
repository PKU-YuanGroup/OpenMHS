"""OpenMHS driver for gh.mahyaret/gym-panda: the PandaEnv grasping environment (a Gymnasium family driver).

The upstream registers ``panda-v0`` (``gym_panda/__init__.py:3-6``): a Franka Emika Panda in PyBullet with a
four-number action Box (hand displacement and finger target, ``panda_env.py:22``) and a five-number observation
(hand position plus two finger joints, ``panda_env.py:45-47`` and ``:65-66``).  A GymnasiumDriver is configuration
only: ``env_id`` names the environment and the bridge derives ``cap.world.step.v1`` (``action.values`` bounded by the
action space), ``cap.world.reset.v1`` and ``cap.world.seed.v1`` from it.  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import gym, pybullet or numpy, so the ``fake`` backend is this package's pure Python kinematic
stand-in (``fake.py``); its fidelity contract is F0.  The ``sim`` backend is ``.host:make_env``: the SDK isolated
simulator host imports ``gym_panda`` (which runs the legacy registry calls at ``gym_panda/__init__.py:1-6``) and
calls ``gym.make("panda-v0")`` in a child process, as ``README.md:39-41`` does.  ``PandaEnv`` uses the implicit
PyBullet client for construction, stepping, reset, rendering and disconnect
(``panda_env.py:18-23,25-116,121-122``); the SDK gives each sim driver its own child process and fences further
world calls with its built-in halt.  The factory follows that upstream usage exactly, with both imports inside the
child and no directory change, constructor kwargs, package-added wrapper or patch.  The host's built-in halt is the
sim e-stop (it refuses to advance the simulation); the fake keeps the runtime software latch.  The upstream
``reset()`` takes no arguments and draws the object start from the global random module (``panda_env.py:68,87``);
only the fake honours a seed, and the hosted reset discards a requested seed (see the fidelity gaps).

The ``fidelity`` attribute is the contract of the checked fake backend (spec 05-fidelity FID-002): a kinematic
stand-in at F0.  The real PyBullet Panda simulation the sim backend opens is published separately in
``fidelity_by_backend["sim"]`` at F1 (engine pybullet, one ``stepSimulation`` per step at 240 Hz, ``panda_env.py:43``
and ``README.md:65``).  Every constant and rule cites a line of the clone at the pinned commit
92c769fcd4d910b5913f99f96aa7cb1231a9d069.  This package is model-authored and unreviewed: the acceptance gate
checks the fake backend, and sim.lock.json records the gate run of the sim backend on the real upstream.

Line numbers under ``MHS/`` are those of OpenMHS main at 2b057e79.
"""

from mhs.driver import Fact, GymnasiumDriver

PANDA = "gym_panda/envs/panda_env.py"

#: The sim-host profile: the upstream is built and driven in a child process the endpoint starts and owns.  The
#: upstream reset() takes no arguments (``panda_env.py:68``), so no reset keyword is declared.  The stop is the
#: SDK host's built-in halt, not an attribute of the environment: PandaEnv has no pause or stop and close only
#: disconnects the client (``panda_env.py:121-122``; MHS/sdk/docs/sim-host.md:26-42,100-106).  The fake backend is
#: not hosted and keeps the software latch.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class Panda(GymnasiumDriver):
    device_id = "gym-panda"
    env_id = "panda-v0"
    #: The id is registered only by importing gym_panda (``gym_panda/__init__.py:1-6``).  The sim factory imports
    #: that module in the host child before gym.make; this attribute is the bridge's registration path when no
    #: backend factory builds the environment.
    env_module = "gym_panda"
    native = "gym_panda.envs:PandaEnv"
    backends = {"fake": ".fake:FakePandaEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices, not upstream numbers: room for a PyBullet GUI start under the virtual
    #: display, the URDF/mesh loads of reset (``panda_env.py:70-93``) and one ``stepSimulation`` (``panda_env.py:43``).
    #: The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 120.0, "reset_timeout_s": 300.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{PANDA}:22"
    display_name = "gym-panda PandaEnv (PyBullet grasping)"
    vendor, model = "mahyaret", "gym-panda 0.0.6"
    tags = ["franka-panda", "pybullet", "grasping", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("PandaEnv is registered as panda-v0 with entry point gym_panda.envs:PandaEnv", source="upstream_code",
             ref="gym_panda/__init__.py:3-6"),
        Fact("Importing gym_panda runs the register call that creates panda-v0", source="upstream_code",
             ref="gym_panda/__init__.py:1-6"),
        Fact("The action space is a four-element Box with every element between -1 and 1", source="upstream_code",
             ref=f"{PANDA}:22"),
        Fact("The observation space is declared as a five-element Box with every element between -1 and 1",
             source="upstream_code", ref=f"{PANDA}:23"),
        Fact("A step moves the hand target by action[0], action[1] and action[2] times 0.005", source="upstream_code",
             ref=f"{PANDA}:28-31"),
        Fact("The fourth action element is the position target of finger joints 9 and 10", source="upstream_code",
             ref=f"{PANDA}:32-41"),
        Fact("The hand state is link 11 and the finger state is joints 9 and 10", source="upstream_code",
             ref=f"{PANDA}:34-47"),
        Fact("The observation is the hand position followed by the two finger positions as a float32 array",
             source="upstream_code", ref=f"{PANDA}:65-66"),
        Fact("The episode ends with reward 1 when the object is above z = 0.45, otherwise the reward is 0 and done "
             "is false", source="upstream_code", ref=f"{PANDA}:51-56"),
        Fact("MAX_EPISODE_LEN is 20*100", source="upstream_code", ref=f"{PANDA}:13"),
        Fact("A step after MAX_EPISODE_LEN ends the episode with reward 0", source="upstream_code",
             ref=f"{PANDA}:58-62"),
        Fact("A reset draws the object start uniformly in x 0.5 to 0.8 and y -0.2 to 0.2 at z = 0.05",
             source="upstream_code", ref=f"{PANDA}:87-88"),
        Fact("A reset sets gravity to -10 and loads the plane, Panda, table and tray in PyBullet", source="upstream_code",
             ref=f"{PANDA}:73-85"),
        Fact("A reset puts the seven arm joints at fixed rest poses and both fingers at 0.08", source="upstream_code",
             ref=f"{PANDA}:77-82"),
        Fact("A step calls PyBullet's stepSimulation once", source="upstream_code", ref=f"{PANDA}:43"),
        Fact("The constructor takes no arguments and opens a PyBullet GUI client", source="upstream_code",
             ref=f"{PANDA}:18-21"),
        Fact("reset() takes no arguments", source="upstream_code", ref=f"{PANDA}:68"),
        Fact("render() returns an image with 960 columns and 720 rows", source="upstream_code",
             ref=f"{PANDA}:106-115"),
        Fact("close() disconnects the PyBullet client", source="upstream_code", ref=f"{PANDA}:121-122"),
        Fact("The README's PD example states that PyBullet's default timestep is 240 Hz", source="vendor_doc",
             ref="README.md:65"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The upstream reset() takes no options (panda_env.py:68); only the seed the fake honours is served.
    _RESET_INPUTS = {
        "seed": {"type": "integer", "minimum": 0,
                 "description": "Seed of the object-start draw; the upstream reset() takes no seed and uses the "
                                "global random module (panda_env.py:87), so only the fake repeats for a seed"},
    }
    #: The fidelity contract of the checked fake backend (spec 05-fidelity section 2).  The fake is a kinematic
    #: stand-in that integrates no PyBullet dynamics, so its honest level is F0; the real environment the sim
    #: backend opens publishes its own contract in ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "fake:gym-panda-kinematic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake repeats a trajectory for the same seed because it draws the object start from "
                     "random.Random(seed); the upstream PandaEnv.reset() takes no seed and uses the global random "
                     "module (panda_env.py:87), so the sim backend does not apply the seed",
        },
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a kinematic stand-in: it integrates the hand target by action * 0.005, sets the "
            "finger joints directly and applies a placeholder grasp rule; it runs no PyBullet, URDF, inverse "
            "kinematics, contacts, joint limits or gravity, so it is F0 rather than the F1 PyBullet simulation the "
            "sim backend opens",
            "the fake's hand start pose and grasp radius are placeholders; PyBullet computes the hand pose from the "
            "URDF and the rest joint poses (panda_env.py:77-80)",
            "the upstream reset() accepts no seed or options and draws the object start from the global random "
            "module (panda_env.py:87); the fake accepts a seed and repeats a seeded trajectory",
            "the upstream render() returns a 720x960 RGB image (panda_env.py:106-115); the fake has no renderer and "
            "cap.world.render.v1 stays unbound",
            "snapshot and restore are not offered: PandaEnv exposes only a private _get_state (panda_env.py:118-119) "
            "and no set_state",
            "no physical device is modelled and nothing was validated against hardware",
        ],
    }
    #: The fidelity contract of the real PyBullet environment the sim backend builds in the SDK isolated host (spec
    #: 05-fidelity section 2.1, FID-002).  F1: rigid-body dynamics with contacts.  The engine is PyBullet 3.2.7, the
    #: recorded run's version (sim.lock.json; setup.py:14 leaves pybullet unversioned); ``step`` calls
    #: ``stepSimulation`` once (panda_env.py:43) at the documented 240 Hz default (README.md:65), and ``reset`` reloads
    #: gravity and every URDF (panda_env.py:70-93).  The clock is ``lockstep``: one native step calls ``stepSimulation``
    #: once, with no environment-level frame skip (panda_env.py:25-66; MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3282),
    #: so the documented default gives a control and physics interval of 1000/240 ≈ 4.167 ms.  The stop is the host's
    #: built-in halt, not an upstream function (panda_env.py:121-122; MHS/sdk/docs/sim-host.md:26-42,100-106).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7 (run pin; gym-panda panda-v0)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "PandaEnv.reset() takes no arguments (panda_env.py:68) and draws the object start from the "
                         "global random module (panda_env.py:87). The hosted reset discards the requested seed, calls "
                         "reset() without arguments, and reports seed: 0. Repeating a requested seed gives no replay "
                         "guarantee. The SDK also omits cap.world.seed.v1 on sim "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:2968-2975,3488-3503,3606-3632; panda_env.py:68-93).",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "PyBullet integrates the loaded URDF scene with its default contact handling. The arm uses inverse "
                "kinematics and position control. Observations expose simulated link and joint positions without an "
                "explicit sensor or noise model. Contact and friction fidelity lack physical validation "
                "(panda_env.py:34-47,43,65-66,70-93).",
                "No wall-clock pacing. Each native step calls stepSimulation() once (panda_env.py:25-66).",
                "The constructor opens a PyBullet GUI and exposes no headless option. This Linux run supplies its X "
                "display through Xvfb (the record's display, sim.lock.json). render() asks for "
                "p.ER_BULLET_HARDWARE_OPENGL (panda_env.py:18-21,106-116).",
                "The hosted reset discards the requested seed, calls reset() without arguments, and reports seed: 0. "
                "Repeating a requested seed gives no replay guarantee (panda_env.py:68,87).",
                "snapshot and restore are not offered: PandaEnv exposes only a private _get_state "
                "(panda_env.py:118-119) and no set_state",
                "PandaEnv uses the implicit PyBullet client for construction, stepping, reset, rendering and "
                "disconnect. The SDK gives each sim driver its own child process and fences further world calls with "
                "its built-in halt (panda_env.py:18-23,25-116,121-122; MHS/sdk/docs/sim-host.md:47-51,100-106). The "
                "e-stop is the host's built-in halt, which refuses to advance the simulation, not an upstream "
                "function, and close() disconnects the client in that child (panda_env.py:121-122).",
                "the hosted backend publishes observations but no frame descriptors; render() returns the 720x960 "
                "RGB array but cap.world.render.v1 is not bound (panda_env.py:106-116; "
                "MHS/sdk/docs/sim-host.md:95-98)",
                "The simulator represents a Franka Emika Panda using the supplied URDF. This contract has no "
                "physical-device validation (README.md:8; panda_env.py:78).",
            ],
        },
    }
