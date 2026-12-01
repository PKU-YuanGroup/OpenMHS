"""OpenMHS driver for gh.leesweqq/drl_peg-in-hole_ur5: the PyBullet UR5 peg-in-hole task as a Gymnasium family driver.

``PegInHoleGymEnv`` is a plain ``gymnasium.Env`` (rlenv.py:13): ``reset(seed=None, options=None)`` returns
``(observation, {})`` (rlenv.py:97-117), ``step(action)`` returns ``(observation, reward, done, truncated, info)``
(rlenv.py:142-177), and ``close()`` disconnects the PyBullet client (rlenv.py:267-268).  A ``GymnasiumDriver`` is
configuration only: the bridge derives the whole contract from the environment's spaces.  ``cap.world.step.v1`` takes
``{ticks, action}`` with the action ``{"values": [dx, dy, dz]}`` bounded by ``Box(-0.005, 0.005, (3,))``
(rlenv.py:43); ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The ``fake`` backend is this package's own pure Python kinematic stand-in; it is not the PyBullet environment
and was not compared with one (see fake.py and the fidelity ``gaps``).  The ``sim`` backend is ``.host:make_env``:
the SDK isolated simulator host imports ``rlenv`` in a child process and builds the upstream ``PegInHoleGymEnv``
(rlenv.py:13-14, main_rl.py:6,20), because the constructor opens a process-global PyBullet GUI client (rlenv.py:16)
and PyBullet refuses a second local GUI client in one process (examples/pybullet/pybullet.c:486-495 in the
bullet3 clone of the OpenMHS corpus, master at d3afe76132fc); the isolated simulator host gives it a child process
of its own (MHS/sdk/docs/sim-host.md:45-52).  That host's built-in halt is the sim e-stop (it refuses to advance the
simulation); the fake keeps the runtime software latch.  This package is model-authored and unreviewed:
the acceptance gate checks the fake backend, and sim.lock.json records the gate run of the sim backend on the real
upstream.

Line numbers under ``MHS/`` are those of OpenMHS main at 2b057e79.
"""

from mhs.driver import Fact, GymnasiumDriver

RLENV = "rlenv.py"

#: The sim-host profile: the upstream is built and driven in a child process the endpoint starts and owns.  The
#: reset signature is ``reset(self, seed=None, options=None)`` (rlenv.py:97), so those two keywords are declared.
#: The stop is the SDK host's built-in halt, not an attribute of the environment: ``PegInHoleGymEnv`` has no pause
#: or stop and ``close`` only disconnects the PyBullet client (rlenv.py:264-268; MHS/sdk/docs/sim-host.md:26-42,
#: 100-106).  The timeouts are package choices, sized for a GUI start, mesh loading and a 100x100 OpenGL render
#: per step (rlenv.py:16, 61, 115, 229-235); they are not upstream numbers.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class PegInHole(GymnasiumDriver):
    device_id = "peg-in-hole"
    native = "rlenv:PegInHoleGymEnv"
    backends = {"fake": ".fake:FakePegInHoleEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices: the GUI start loads the URDFs and renders one camera image
    #: (rlenv.py:45, 61, 115, 229-235), one step runs IK, ten physics steps and one render (rlenv.py:147-156), and
    #: reset runs 100 physics steps and one render (rlenv.py:100-104, 117).  The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 120.0, "reset_timeout_s": 300.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{RLENV}:43"
    display_name = "PyBullet UR5 peg-in-hole Gymnasium environment"
    vendor, model = "leesweqq", "drl_peg-in-hole_ur5"
    tags = ["peg-in-hole", "ur5", "pybullet", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The environment is PegInHoleGymEnv(gym.Env) and its constructor connects a PyBullet GUI client",
             source="upstream_code", ref=f"{RLENV}:13-16"),
        Fact("The observation space is a Dict with one Box field cam_image of shape (100, 100, 1), values 0 to 255, "
             "dtype uint8", source="upstream_code", ref=f"{RLENV}:32-40"),
        Fact("The camera image is 100 by 100 pixels", source="upstream_code", ref=f"{RLENV}:22-23"),
        Fact("The action space is a Box of three elements, each from -0.005 to 0.005",
             source="upstream_code", ref=f"{RLENV}:42-43"),
        Fact("reset has the signature reset(self, seed=None, options=None) and draws the hole position with "
             "random.uniform from the module-level random generator", source="upstream_code",
             ref=f"{RLENV}:97-113"),
        Fact("reset draws the hole position x from uniform(0.5, 0.6), y from uniform(0, 0.1) at z = 0.65",
             source="upstream_code", ref=f"{RLENV}:110-114"),
        Fact("The rest poses are [0, -1.57, 1.57, -1.5, -1.57, 0.0] and reset applies them, then steps the "
             "simulation 100 times", source="upstream_code", ref=f"{RLENV}:90-104"),
        Fact("step increments the step counter, clips the action to the action-space bounds and moves the end "
             "effector by the action offset", source="upstream_code", ref=f"{RLENV}:142-153"),
        Fact("step advances the PyBullet simulation 10 times after the motion command",
             source="upstream_code", ref=f"{RLENV}:154"),
        Fact("The maximum episode length is max_steps = 500", source="upstream_code", ref=f"{RLENV}:25"),
        Fact("An episode is truncated when the step counter reaches max_steps",
             source="upstream_code", ref=f"{RLENV}:175"),
        Fact("The reward is 10 * (-dist_xy - 0.5 * dist_z) plus 100 on insertion",
             source="upstream_code", ref=f"{RLENV}:240-249"),
        Fact("Insertion succeeds when the end effector is within 0.01 of the hole in the XY plane and within 0.1 "
             "in Z", source="upstream_code", ref=f"{RLENV}:257-262"),
        Fact("Collision is suppressed when the end effector is within 0.02 in XY and 0.15 in Z of the hole; "
             "otherwise contact with the table or the hole ends the episode",
             source="upstream_code", ref=f"{RLENV}:179-191"),
        Fact("step returns the five-tuple (observation, reward, done, truncated, info) and info reports "
             "insertion_success", source="upstream_code", ref=f"{RLENV}:142-177"),
        Fact("The camera projection uses a 60 degree field of view, near 0.01 and far 3.0",
             source="upstream_code", ref=f"{RLENV}:222-227"),
        Fact("close disconnects the PyBullet client", source="upstream_code", ref=f"{RLENV}:267-268"),
        Fact("The upstream training and test entry points construct PegInHoleGymEnv() directly",
             source="upstream_code", ref="main_rl.py:6-55"),
        Fact("The constructor loads the robot URDF from ./urdf/ur5_robotiq_85.urdf, relative to the process "
             "working directory", source="upstream_code", ref=f"{RLENV}:61"),
        Fact("reset loads the hole URDF from ./urdf/box.urdf, relative to the process working directory",
             source="upstream_code", ref=f"{RLENV}:115"),
        Fact("The usage section runs python main_rl.py", source="vendor_doc", ref="README.md:109"),
        Fact("The project is a DRL environment built with PyBullet and Gymnasium that simulates a UR5 peg-in-hole "
             "insertion task", source="vendor_doc", ref="README.md:5"),
        Fact("The camera captures 100x100 grayscale images as the visual observation",
             source="vendor_doc", ref="README.md:7"),
        Fact("The README's main installation line installs pybullet, gymnasium, stable-baselines3, matplotlib and "
             "pandas", source="vendor_doc", ref="README.md:81"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend (the default reference view; spec 05-fidelity section 2).  The
    #: bridge derives the engine, the determinism kind and the lockstep clock; they are written out so the whole
    #: contract reads in one place.  The deployed model on the fake backend is the package's kinematic stand-in, so
    #: the level is F0; the real PyBullet environment the sim backend opens publishes its own F1 contract below.
    fidelity = {
        "engine": "analytic:rlenv.PegInHoleGymEnv (package fake backend)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the package fake seeds its own target draw from reset(seed), so a fresh world repeats for one "
                     "seed and action sequence; upstream reset accepts seed but draws the hole from the module-level "
                     "random generator (rlenv.py:97-113) and its PyBullet client is not seeded, so seeded replay is a "
                     "property of the fake only",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic stand-in only: the fake moves the end effector by the action offset and models no rigid-body "
            "dynamics, inverse kinematics, joint limits, gravity or contacts, so fidelity_level is F0 even though "
            "upstream runs PyBullet (rlenv.py:16-20, 119-132)",
            "contacts with the table and the hole are not modelled: the upstream collision test that terminates an "
            "episode (rlenv.py:179-191) is not reproduced, so episodes end only on insertion or the 500-step "
            "truncation (rlenv.py:175)",
            "the grayscale camera image is a synthetic field with the hole and the end effector projected to pixels; "
            "it is not rendered from a camera link and does not match upstream's 100x100x1 OpenGL image "
            "(rlenv.py:193-238)",
            "the fake seeds its own target draw and repeats a trajectory for a seed; upstream ignores the seed and "
            "draws from the module-level random generator, and its PyBullet client is not seeded "
            "(rlenv.py:97-117)",
            "timestep_ms is 0: the fake applies one action per step without modelling simulated time; upstream calls "
            "p.stepSimulation() ten times per step (rlenv.py:92-95, 154) and the clone does not state PyBullet's "
            "timestep",
            "no actuator, sensor or noise model: the reward follows the distance formula (rlenv.py:240-251) but the "
            "motion that produces the distance is idealized",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "the fake was not compared with the real PyBullet environment: the sim backend builds that environment "
            "in the SDK isolated simulator host and publishes its contract in fidelity_by_backend['sim']",
        ],
    }
    #: The fidelity contract of the real PyBullet environment the sim backend opens, overriding the fake's F0
    #: contract for that backend (MHS/sdk/docs/driver-authoring.md, the fidelity_by_backend paragraph).  The scene
    #: loads the plane, table and robot and reset replaces the hole in it (rlenv.py:54-62,97-117); the physics loop
    #: calls p.stepSimulation explicitly (rlenv.py:92-95,153-160), so PyBullet integrates rigid-body dynamics, and
    #: the environment queries table and hole contacts (rlenv.py:179-191), so the level is F1.  The recorded
    #: run uses PyBullet 3.2.7 (sim.lock.json); the engine and class are pybullet
    #: and PegInHoleGymEnv (rlenv.py:1,13-16).  Only reset and step advance the world, so the clock is lockstep
    #: (rlenv.py:92-104,142-156).  Hole contact is qualified in the gaps below.  The class-level ``fidelity`` above
    #: stays the fake's contract; this one is what the sim endpoint publishes.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7:PegInHoleGymEnv",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The reset seed does not control the hole draw. Replay from the same seed and action "
                         "sequence is unverified (rlenv.py:97-117).",
            },
            "timestep_ms": 41.6667,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "The pinned task leaves the physics interval at the engine default and runs ten physics steps per "
                "control call (rlenv.py:92-95,154). In the bullet3 clone of the OpenMHS corpus "
                "(robots/bulletphysics/bullet3, master at d3afe76132fc), "
                "examples/SharedMemory/PhysicsServerCommandProcessor.cpp:1749 initializes the interval to 1/240 s. "
                "Using that interval gives an estimated 4.1667 ms per physics step and 41.6667 ms per control call. "
                "The interval in the pinned PyBullet 3.2.7 wheel remains unverified.",
                "Reset clears the episode counter, drives the existing arm toward rest, and replaces the hole in "
                "the existing physics world (rlenv.py:97-117); the plane, table and robot loaded by the constructor "
                "stay in place (rlenv.py:28-30,54-62).",
                "The arm uses PyBullet position control with force=500 (rlenv.py:101-102,131-132) and URDF joint "
                "dynamics (urdf/ur5_robotiq_85.urdf:39-40). The environment queries table and hole contacts and "
                "suppresses contact-based termination near the target (rlenv.py:179-191). The observation is a "
                "rendered 100x100 grayscale camera image (rlenv.py:22-23,193-238) with no added sensor noise.",
                "no determinism claim: reset accepts a seed but draws the hole from the module-level random.uniform "
                "(rlenv.py:97-117), so replay from the same seed and action sequence is unverified",
                "No wall-clock pacing in the reset or step loop: p.stepSimulation() is called without sleeping "
                "(rlenv.py:92-104,153-156); the sleep_time parameter at line 92 is unused.",
                "The hole URDF uses /urdf/hole.STL for visual and collision geometry (urdf/box.urdf:9,19). The "
                "pinned tree contains urdf/hole.STL. Mesh resolution and hole contact in the deployed engine are "
                "unverified (rlenv.py:188-191).",
                "The recorded run uses Xvfb for the upstream PyBullet GUI (sim.lock.json). The "
                "constructor opens the GUI and configures the debug visualizer (rlenv.py:14-18,47-52), and the "
                "camera requests ER_BULLET_HARDWARE_OPENGL (rlenv.py:229-235).",
                "The constructor loads ./urdf/ur5_robotiq_85.urdf, and each reset loads ./urdf/box.urdf, relative to "
                "the process working directory (rlenv.py:28-29,45,61,115). The sim factory sets the host child's "
                "working directory to the directory containing the imported rlenv module (host.py). The README's "
                "example command is python main_rl.py (README.md:109).",
                "snapshot and restore are not offered: the class at rlenv.py:13-268 defines no state save or "
                "restore method, and the isolated simulator host profile does not combine with JSON checkpoints "
                "(MHS/sdk/docs/sim-host.md:93-98).",
                "the sim backend runs in the SDK isolated simulator host; the e-stop is that host's built-in halt "
                "(it refuses to advance the simulation) and is not an upstream function (rlenv.py:264-268 has no "
                "stop, and close only disconnects the client)",
            ],
        },
    }
