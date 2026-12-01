"""OpenMHS driver for gh.mcarfagno/gym-panda-reach: the panda-reach-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment's spaces.  ``panda-reach-v0`` is a legacy Gym environment: its action space is a
``Box`` of four values in [-1, 1], so ``cap.world.step.v1`` takes ``{ticks, action: {values: [...]}}`` with one
limit per element; ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend uses its local stand-in.  The ``sim`` backend is ``.host:make_env``, built in the SDK isolated
simulator host: the factory imports the pinned clone in the SDK child.  The factory follows the upstream recipe with no
package-added wrapper, patch, working-directory change, or constructor options.  ``gym_panda_reach/__init__.py:1-6``
registers the intended ``PandaEnv``, and ``panda_env.py:136`` supports the empty ``reset_kwargs``.  The upstream
constructor opens a PyBullet GUI and takes no arguments (panda_env.py:23,26-29).  A display is needed for this
constructor; the recorded run supplies Xvfb and Mesa software rendering (``sim.lock.json``).  Each hosted instance has
its own child process because ``PandaEnv`` discards the connection ID and uses implicit client selection
(panda_env.py:26-29,47-85,136-218,249-279; MHS/sdk/docs/sim-host.md:45-52,100-107).  The sim e-stop is the host's
built-in halt, not an upstream function.  ``fidelity_by_backend["sim"]`` publishes the real PyBullet F1 contract instead
of the fake's F0. Line numbers under ``MHS/`` are those of OpenMHS main at 2b057e79.

Every fact cites a line of the clone at commit 928d1e6b779b52d25bbef2a9f717bcf64991f6fb.  This package is
model-authored and unreviewed: the acceptance gate checks the fake backend, and sim.lock.json records the gate run of
the sim backend on the real upstream.
"""

from mhs.driver import Fact, GymnasiumDriver

PANDA = "gym_panda_reach/envs/panda_env.py"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset`` takes no arguments (panda_env.py:136), so
#: ``reset_kwargs`` is empty.  The sim stop is the SDK host's built-in halt, not an attribute of the environment:
#: PandaEnv publishes no pause or stop, and close only disconnects the PyBullet client (panda_env.py:278-279).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class PandaReach(GymnasiumDriver):
    device_id = "panda-reach"
    env_id = "panda-reach-v0"
    #: The id is registered only by the module-level register(...) call in the package __init__
    #: (gym_panda_reach/__init__.py:3-6).  The sim factory imports that module before gym.make.
    env_module = "gym_panda_reach"
    native = "gym_panda_reach.envs:PandaEnv"
    backends = {"fake": ".fake:FakePandaEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  They leave room for a PyBullet GUI start and the reset's URDF loads;
    #: reset reloads the simulation and every URDF (panda_env.py:136-211), and one step runs inverse kinematics and
    #: one p.stepSimulation (panda_env.py:57-75).  The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{PANDA}:36"
    display_name = "gym-panda-reach panda-reach-v0 (PyBullet)"
    vendor, model = "Marcello Carfagno", "gym-panda-reach"
    tags = ["panda", "robot-arm", "reach", "reinforcement-learning", "simulation", "gymnasium", "pybullet"]
    facts = [
        Fact("panda-reach-v0 is registered with the entry point gym_panda_reach.envs:PandaEnv",
             source="upstream_code", ref="gym_panda_reach/__init__.py:3-6"),
        Fact("The README creates the environment by importing gym_panda_reach and calling gym.make('panda-reach-v0')",
             source="vendor_doc", ref="README.md:25-27"),
        Fact("gym_panda_reach.envs re-exports PandaEnv from panda_env", source="upstream_code",
             ref="gym_panda_reach/envs/__init__.py:1"),
        Fact("PandaEnv is a gym.Env", source="upstream_code", ref=f"{PANDA}:20"),
        Fact("PandaEnv.__init__ takes no arguments besides self, so no constructor keyword can select a headless "
             "connection", source="upstream_code", ref=f"{PANDA}:23"),
        Fact("The constructor connects to PyBullet in GUI mode, so creating the environment needs pybullet and a "
             "display", source="upstream_code", ref=f"{PANDA}:26-29"),
        Fact("The constructor discards the connection ID and no later PyBullet call in the class passes "
             "physicsClientId, so the class uses implicit client selection", source="upstream_code",
             ref=f"{PANDA}:26-279"),
        Fact("The action space is Box([-1, -1, -1, -1], [1, 1, 1, 1]): four continuous values from -1 to 1",
             source="upstream_code", ref=f"{PANDA}:36"),
        Fact("The observation space is declared as Box([-1] * 24, [1] * 24)", source="upstream_code",
             ref=f"{PANDA}:37"),
        Fact("Each step moves the end effector by action[0], action[1] and action[2] times dv = 0.05 in x, y and z "
             "and takes action[3] as the finger command", source="upstream_code", ref=f"{PANDA}:51-55"),
        Fact("The end effector is link 11 and its target pose is solved with calculateInverseKinematics for the "
             "incremented position with a fixed orientation", source="upstream_code", ref=f"{PANDA}:57-66"),
        Fact("Joints 0 to 6 are position-controlled at the inverse-kinematics solution and joints 9 and 10 at "
             "action[3]", source="upstream_code", ref=f"{PANDA}:68-73"),
        Fact("One step advances the simulation once with p.stepSimulation()", source="upstream_code",
             ref=f"{PANDA}:75"),
        Fact("The reach threshold is distance 0.05 between the end effector and the object; the episode is done "
             "when the distance is below it", source="upstream_code", ref=f"{PANDA}:88-95"),
        Fact("The dense reward is minus the distance; the sparse reward is -1 when the distance is above 0.05 and "
             "0 otherwise", source="upstream_code", ref=f"{PANDA}:39-45"),
        Fact("MAX_EPISODE_LEN is 20 * 100 = 2000 steps", source="upstream_code", ref=f"{PANDA}:13"),
        Fact("The episode is also done when step_counter is greater than MAX_EPISODE_LEN, so a run stops on the "
             "2001st step", source="upstream_code", ref=f"{PANDA}:97-101"),
        Fact("The observation has 24 values: grip position, object position, their difference, mean finger "
             "position, object orientation, object linear and angular velocity, commanded xyz velocity and finger "
             "velocity", source="upstream_code", ref=f"{PANDA}:120-132"),
        Fact("reset loads the Panda at base z 0.65 with the rest pose [0, -0.215, 0, -2.57, 0, 2.356, pi/4, 0, 0, "
             "0]", source="upstream_code", ref=f"{PANDA}:153-159"),
        Fact("The object starts uniformly at x in [0.5, 0.8], y in [-0.2, 0.2] and z in [0.65, 0.85]",
             source="upstream_code", ref=f"{PANDA}:201-205"),
        Fact("The goal object is loaded with useFixedBase=True, so it does not move during an episode",
             source="upstream_code", ref=f"{PANDA}:207-211"),
        Fact("The step result is the legacy 4-tuple (observation, reward, done, info)", source="upstream_code",
             ref=f"{PANDA}:134"),
        Fact("reset takes no seed or options argument", source="upstream_code", ref=f"{PANDA}:136"),
        Fact("reset returns the observation alone, not an (observation, info) pair", source="upstream_code",
             ref=f"{PANDA}:247"),
        Fact("The object position is reported in info as object_position", source="upstream_code",
             ref=f"{PANDA}:103"),
        Fact("render returns a 720 by 960 RGB array from getCameraImage", source="upstream_code",
             ref=f"{PANDA}:249-273"),
        Fact("close disconnects the PyBullet client", source="upstream_code", ref=f"{PANDA}:278-279"),
        Fact("The README installs the package with pip install .", source="vendor_doc", ref="README.md:14-18"),
        Fact("The unmodified build raises NameError while evaluating packages, before setup() runs, so it produces "
             "no wheel", source="upstream_code", ref="setup.py:1-11"),
        Fact("setup.py declares *.urdf files as package data", source="upstream_code", ref="setup.py:12-15"),
        Fact("reset loads floor.urdf, base.urdf and flat_table.urdf from the package's own envs directory",
             source="upstream_code", ref=f"{PANDA}:146-175"),
        Fact("reset loads goal.urdf from the package's own envs directory", source="upstream_code",
             ref=f"{PANDA}:207-211"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the model as deployed on the fake backend (spec 05-fidelity section 2): the fake
    #: is kinematic (F0), while the upstream PyBullet environment is the model it stands in for.
    fidelity = {
        "engine": "analytic:gym-panda-reach-fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws the object start from Python's random.Random(seed); the upstream reset takes "
                     "no seed and draws from the module-level random generator (panda_env.py:136,202-204), so the "
                     "seed is applied by this package's fake only, not by the PyBullet environment",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic fake: the end effector moves exactly by action * 0.05 and the object is fixed; PyBullet "
            "rigid-body dynamics, contacts, inverse kinematics and joint limits are not modelled",
            "one step() call is one control event and no simulated time is modelled, so timestep_ms is 0 and there "
            "is no wall-clock pacing",
            "the upstream environment opens a PyBullet GUI in its constructor (panda_env.py:26-29) and needs "
            "pybullet, gym and a display; the sim backend runs it in the SDK isolated host under the virtual X "
            "display, and this fake was never compared with it",
            "the upstream reset takes no seed and places the object with the module-level random generator; the "
            "seeded reset is the fake's extension",
            "the fake does not render: it has no render() and returns no image, while the upstream render() returns "
            "a 720x960 RGB array (panda_env.py:249-273)",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The fidelity contract of the real PyBullet environment the sim backend builds in the SDK isolated host
    #: (spec 05-fidelity section 2.1, FID-002).  F1: rigid-body dynamics with contacts.  The engine is PyBullet
    #: 3.2.7, the recorded run's version (sim.lock.json); setup.py:18 leaves
    #: pybullet unpinned, and the clone provides no evidence that this exact release is required.  Each control call
    #: invokes stepSimulation() once (panda_env.py:47-75); the environment leaves the numerical timestep and internal
    #: substeps to the engine defaults.  reset reloads the simulation and every URDF (panda_env.py:136-211).  The
    #: stop is the host's built-in halt, not an upstream function (panda_env.py:278-279;
    #: MHS/sdk/docs/sim-host.md:26-42,100-106).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7 (deployment pin; gym-panda-reach panda-reach-v0)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "PandaEnv.reset() takes no seed or options (panda_env.py:136) and draws the object start "
                         "from the global random module (panda_env.py:201-205). The profile declares no reset "
                         "keyword, so a requested seed is not passed to the native reset and the output seed is 0 "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3488-3503,3606-3632). Repeating a requested seed does "
                         "not guarantee a repeatable scene.",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "PyBullet rigid-body dynamics with contacts: reset loads the collision bodies "
                "(panda_env.py:146-175), with the contact, friction and collision definitions in floor.urdf:4-9,24-29, "
                "base.urdf:4-9,24-29 and flat_table.urdf:4-9,24-29; gravity is -10 (panda_env.py:143). The goal is a "
                "fixed visual marker: panda_env.py:207-211 loads the fixed target, goal.urdf:2-16 defines visual "
                "geometry only, and panda_env.py:88-95 determines success by distance. Contacts and friction are not "
                "validated against a physical Panda.",
                "PyBullet position-controls the arm and fingers (panda_env.py:57-73). Observations use simulator "
                "state and command-derived values (:77-85,105-132). The environment specifies no separate sensor or "
                "observation-noise model. The reset-time goal randomization at :201-205 is scene initialization.",
                "Each control call invokes stepSimulation() once (panda_env.py:47-75), and the class sets no "
                "physics interval or substep count. In the bullet3 clone of the OpenMHS corpus "
                "(robots/bulletphysics/bullet3, master at d3afe76132fc), "
                "examples/SharedMemory/PhysicsServerCommandProcessor.cpp:1749 initializes the interval to 1/240 s, "
                "which gives the estimated 4.1667 ms per control call. The interval in the pinned PyBullet 3.2.7 "
                "wheel remains unverified.",
                "no wall-clock pacing: simulated time advances only when a step command arrives (realtime_factor 0, "
                "clock lockstep); step advances physics at panda_env.py:47-75 and reset rebuilds the scene at :136-247 "
                "without an explicit physics step, and the class has no wall-clock pacing loop or real-time mode call",
                "the upstream constructor opens a PyBullet GUI and takes no arguments (panda_env.py:23,26-29). A "
                "display is needed for this constructor; the recorded run supplies Xvfb and Mesa software rendering "
                "(sim.lock.json).",
                "reset() accepts no seed or options (panda_env.py:136) and draws the object start from the global "
                "random module (panda_env.py:201-205); the profile's reset_kwargs is empty, so a requested seed is "
                "not passed to the native reset and the output seed is 0 "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3488-3503,3606-3632). Repeating a requested seed does not "
                "guarantee a repeatable scene.",
                "snapshot and restore are not offered: PandaEnv exposes only a private _get_state "
                "(panda_env.py:275-276) and no set_state",
                "the environment is built and driven in the SDK isolated simulator host. Each hosted instance has its "
                "own child process because PandaEnv discards the connection ID and uses implicit client selection "
                "(panda_env.py:26-29,47-85,136-218,249-279; MHS/sdk/docs/sim-host.md:45-52,100-107). The e-stop is the "
                "host's built-in halt, which refuses to advance the simulation, not an upstream function, and close() "
                "disconnects the client in that child (panda_env.py:278-279)",
                "the hosted backend publishes observations but no frame descriptors; render() returns a 720x960 "
                "RGB image (panda_env.py:249-273) but cap.world.render.v1 is not bound",
                "The backend simulates a Panda from a URDF (panda_env.py:155-159; README.md:1-5). The package "
                "supplies no validation against physical hardware.",
            ],
        },
    }
