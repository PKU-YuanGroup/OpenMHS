"""OpenMHS driver for gh.jacopopan/gym-marl-reconnaissance: the ReconArena multi-agent environment (a Gymnasium
family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's action and observation spaces.  The registered default task_assignment world
is one Tello plus one RoboMaster against two adversaries and one neutral agent (recon_arena.py:74-87), so
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` a list of one task index per learning agent
(each 0 to 2 in the default setup, bounded by the environment's ``MultiDiscrete`` action space).  On the fake
backend ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``; on the sim
backend the hosted reset takes no arguments (recon_arena.py:196), so the sim reset schema omits ``options``,
reports ``seed`` as accepted but unused, and publishes no ``cap.world.seed.v1``
(MHS/sdk/src/mhs/driver/families.py:1961-1974, MHS/sdk/src/mhs/bridge/gymnasium.py:2968-2975,3485-3493).  The
device is simulated (R0): there is no hardware backend, no upstream stop and no operator-required limit.

The upstream package registers ``recon-arena-v0`` with legacy ``gym`` when ``gym_marl_reconnaissance`` is imported
(gym_marl_reconnaissance/__init__.py:1-6) and imports ``pybullet`` and ``pybullet_data``
(gym_marl_reconnaissance/envs/recon_arena.py:5-8).  The ``fake`` backend is this package's pure Python
``FakeReconArena`` (fake.py), a kinematic stand-in with no rigid-body dynamics.  The ``sim`` backend is
``.host:make_env`` in the SDK isolated simulator host (``isolated_process_v1``).  The child imports legacy Gym and
the module that registers ``recon-arena-v0``, then calls ``gym.make('recon-arena-v0')`` with the registered
constructor defaults (gym_marl_reconnaissance/__init__.py:1-6, recon_arena.py:74-87); the debug script uses the
same registration with YAML overrides (experiments/script.py:15,19,38-47).  The factory adds no package wrapper,
patch, constructor arguments or directory change, its two imports run inside the child, and ``reset_kwargs: []``
matches the argument-free reset (recon_arena.py:196).  The SDK builds each hosted instance in its own child,
isolating ReconArena's module-global NumPy seed and random draws from the endpoint and other instances
(recon_arena.py:122-125,223-226,619-621,637-640; MHS/sdk/docs/sim-host.md:45-51).  The sim stop is the host's
built-in halt; the environment publishes no pause and ``close`` only disconnects the client it opened
(recon_arena.py:334-342), so that stop is not an upstream function (MHS/sdk/docs/sim-host.md, "The built-in halt").

The class-level ``fidelity`` describes the model as deployed on the checked fake backend (F0, kinematic).
``fidelity_by_backend["sim"]`` publishes the real PyBullet environment's contract instead (F1, rigid-body dynamics
with contacts), so a sim endpoint does not present the fake's level, engine or gaps.  Every constant and rule in
``facts`` cites a line of the clone at the pinned commit 85a4373f3ebee66b12c88a0bdd5e4e96f9606e5a.  Line numbers
under ``MHS/`` refer to OpenMHS main at ``75188b9a``.  This package is model-authored and unreviewed; the sim gate
is the orchestrator's execution, not a run recorded here.
"""

from mhs.driver import Fact, GymnasiumDriver

RECON = "gym_marl_reconnaissance/envs/recon_arena.py"
REGISTRATION = "gym_marl_reconnaissance/__init__.py"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset()`` takes neither ``seed`` nor ``options``
#: (recon_arena.py:196), so ``reset_kwargs`` is empty.  The environment publishes no pause and ``close`` only
#: disconnects the client it opened (recon_arena.py:334-342), so the sim stop is the SDK host's built-in halt
#: (MHS/sdk/docs/sim-host.md, "The built-in halt"); that refusal is not an upstream function.  The start bound
#: covers the gym/pybullet import and the DIRECT client (recon_arena.py:162-172); the reset bound covers reloading
#: the plane and the URDFs (:210-221); the step bound covers 12 physics substeps of 1/60 s (:130-134,282-301).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class ReconArena(GymnasiumDriver):
    device_id = "recon-arena"
    env_id = "recon-arena-v0"
    #: Importing this module runs the legacy-gym register(...) call (gym_marl_reconnaissance/__init__.py:1-5).
    env_module = "gym_marl_reconnaissance"
    native = "gym_marl_reconnaissance.envs.recon_arena:ReconArena"
    backends = {"fake": ".fake:FakeReconArena", "sim": ".host:make_env"}
    #: The sim bounds are this package's choices.  The fake backend is not hosted and keeps its software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    display_name = "gym-marl-reconnaissance ReconArena (recon-arena-v0)"
    vendor, model = "JacopoPan", "recon-arena-v0"
    tags = ["multi-agent", "reconnaissance", "tello", "robomaster", "pybullet", "reinforcement-learning",
            "simulation", "gymnasium"]
    facts = [
        Fact("The environment is registered with gym as recon-arena-v0, entry point "
             "gym_marl_reconnaissance.envs.recon_arena:ReconArena", source="upstream_code",
             ref=f"{REGISTRATION}:3-5"),
        Fact("The constructor defaults are seed -1, ctrl_freq 5 Hz, pyb_freq 60 Hz, episode_length_sec 30 s, "
             "action_type task_assignment, obs_type global, reward_choice reward_a, adv_type avoidant, "
             "visibility_threshold 8 and a setup of edge 10 m, 0 obstacles, 1 Tello, 1 RoboMaster, 2 adversaries "
             "and 1 neutral agent", source="upstream_code", ref=f"{RECON}:74-87"),
        Fact("A seed of -1 leaves numpy's global generator unseeded; any other seed calls np.random.seed(seed)",
             source="upstream_code", ref=f"{RECON}:122-125"),
        Fact("The constructor derives _PYB_UPDATES_PER_STEP = pyb_freq/ctrl_freq and _PYB_TIMESTEP = 1/pyb_freq "
             "after rejecting a pyb_freq that is not divisible by ctrl_freq or is smaller", source="upstream_code",
             ref=f"{RECON}:130-134"),
        Fact("step raises RuntimeError until reset has been called at least once", source="upstream_code",
             ref=f"{RECON}:274-275"),
        Fact("The simulation gravity is 9.8 m/s2 and the Tello mass is 0.08 kg", source="upstream_code",
             ref=f"{RECON}:136-139"),
        Fact("reset resets the PyBullet simulation, sets gravity, loads the plane and creates the obstacle, Tello, "
             "RoboMaster, adversary and neutral teams", source="upstream_code",
             ref=f"{RECON}:210-221"),
        Fact("The action space is MultiDiscrete with one entry per learning agent (Tello plus RoboMaster): the "
             "number of adversaries plus neutrals for task_assignment (3 with the default setup) and 5 for "
             "tracking (stay, forward, backward, left, right)", source="upstream_code", ref=f"{RECON}:353-359"),
        Fact("The global observation space is a Box of 5 values per Tello, RoboMaster, adversary, neutral and "
             "obstacle, with bounds -inf to +inf and dtype float32", source="upstream_code", ref=f"{RECON}:372-376"),
        Fact("The global observation concatenates, for each Tello and RoboMaster, its body id, class and position, "
             "then the same for visible adversaries and neutrals (zeros when not visible), then the obstacles",
             source="upstream_code", ref=f"{RECON}:398-418"),
        Fact("A Tello has class 1 and a RoboMaster class 2 in the state", source="upstream_code",
             ref=f"{RECON}:671-688"),
        Fact("An adversary has class 3 in the state", source="upstream_code", ref=f"{RECON}:692-696"),
        Fact("A neutral agent has class 4 in the state", source="upstream_code", ref=f"{RECON}:749-753"),
        Fact("An obstacle has class 5 in the state", source="upstream_code", ref=f"{RECON}:807-814"),
        Fact("task_assignment forces the number of obstacles to 0 and the visibility threshold to np.inf",
             source="upstream_code", ref=f"{RECON}:152-155"),
        Fact("Without obstacles, an adversary or neutral is visible when it is within visibility_threshold of a "
             "Tello or RoboMaster; with obstacles the line-of-sight ray must strike it as well", source="upstream_code",
             ref=f"{RECON}:699-782"),
        Fact("A task_assignment action computes target_id = val + 1 + obstacles + tt + s1 and sets a velocity of "
             "2 m/s toward the target, multiplied by 1.5 for a RoboMaster", source="upstream_code",
             ref=f"{RECON}:518-542"),
        Fact("A tracking action is 0 stay, 1 forward, 2 backward, 3 left, 4 right, and the move vector is scaled "
             "by 1.2", source="upstream_code", ref=f"{RECON}:549-565"),
        Fact("An avoidant adversary flees a Tello or RoboMaster closer than 3 m at 2.25 times its own speed; "
             "otherwise it patrols along [1, -1] and flips its direction with probability 0.05",
             source="upstream_code", ref=f"{RECON}:609-621"),
        Fact("Adversary and neutral patrol speeds are drawn uniformly from 0.5 to 1.5", source="upstream_code",
             ref=f"{RECON}:223-226"),
        Fact("reward_a is +1 for every adversary within 1.5 of any Tello or RoboMaster", source="upstream_code",
             ref=f"{RECON}:450-456"),
        Fact("reward_b sums 1/(the distance to the closest Tello or RoboMaster + 0.01) over the adversaries",
             source="upstream_code", ref=f"{RECON}:467-472"),
        Fact("reward_c sums 1/(d^2+0.01) over the adversaries and 0.25/(d^2+0.01) for every Tello and RoboMaster "
             "over the closest adversary", source="upstream_code", ref=f"{RECON}:485-502"),
        Fact("The episode ends when (ctrl_step_counter + 1) / ctrl_freq >= episode_length_sec",
             source="upstream_code", ref=f"{RECON}:657-661"),
        Fact("step returns the observation, reward, done and an empty info dict, the legacy gym four-tuple",
             source="upstream_code", ref=f"{RECON}:305-313"),
        Fact("A Tello starts at z=1.5 and a RoboMaster at z=0.5, each with x and y uniform in [0, edge/3]",
             source="upstream_code", ref=f"{RECON}:847-876"),
        Fact("An adversary or neutral starts at z=0.5 with x and y uniform in [2*edge/3, edge]", source="upstream_code",
             ref=f"{RECON}:893-922"),
        Fact("The render frame is 640 by 480", source="upstream_code", ref=f"{RECON}:159-160"),
        Fact("close disconnects from PyBullet", source="upstream_code", ref=f"{RECON}:334-342"),
        Fact("Importing gym_marl_reconnaissance runs the module-level register(...) call that creates "
             "recon-arena-v0", source="upstream_code", ref=f"{REGISTRATION}:1-5"),
        Fact("The README installs the repository in editable mode with pip install -e .", source="vendor_doc",
             ref="README.md:18-23"),
        Fact("setup.py calls setup() with a name, version and install_requires only; it names no packages, "
             "py_modules or package_data", source="upstream_code", ref="setup.py:13-23"),
        Fact("gui defaults to False", source="upstream_code", ref=f"{RECON}:78"),
        Fact("The constructor connects with p.connect(p.DIRECT) when gui is False and with p.connect(p.GUI) when "
             "it is True", source="upstream_code", ref=f"{RECON}:162-172"),
        Fact("reset() takes no seed or options argument", source="upstream_code", ref=f"{RECON}:196"),
        Fact("reset disables real-time simulation and fixes the timestep and gravity", source="upstream_code",
             ref=f"{RECON}:210-214"),
        Fact("The upstream debug script imports gym_marl_reconnaissance", source="upstream_code",
             ref="experiments/script.py:19"),
        Fact("The upstream debug script creates the environment with gym.make('recon-arena-v0', **YAML_DICT)",
             source="upstream_code", ref="experiments/script.py:45"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: Fidelity of the model as deployed on the checked backend (spec 05-fidelity).  The fake advances positions
    #: kinematically, so the claim is F0; the real PyBullet environment's contract is published separately in
    #: ``fidelity_by_backend["sim"]`` below (F1), and the sim gate is the orchestrator's execution.
    fidelity = {
        "engine": "gym_marl_reconnaissance:recon-arena-v0 (fake backend: kinematic stand-in for the PyBullet "
                  "simulation)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) re-seeds the fake's generator and cap.world.seed.v1 seeds the next reset, after "
                     "which the fake is deterministic; upstream seeds numpy's global generator in the constructor "
                     "(recon_arena.py:122-125), so one seed gives different trajectories on the fake and upstream",
        },
        "timestep_ms": 200.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic fake: positions are advanced directly at the speeds the upstream code sets, so there is no "
            "PyBullet rigid-body dynamics, no contacts, friction, gravity or Tello lift force and no URDF collision "
            "model",
            "the fake reproduces the constructor's default task_assignment setup only (edge 10 m, 0 obstacles, "
            "1 Tello, 1 RoboMaster, 2 adversaries, 1 neutral); a different setup, action_type, obs_type, "
            "reward_choice or adv_type changes the upstream spaces and is not implemented by the fake",
            "no ray-cast line of sight: the fake's visibility is the distance threshold only, and task_assignment "
            "sets that threshold to np.inf anyway",
            "no rendering, GUI or recording: the fake implements no render() and produces no frame",
            "the fake draws from Python's random.Random while upstream draws from numpy's global generator, so one "
            "seed does not give the same trajectory on the two; it returns plain Python lists of floats where "
            "upstream returns a float32 numpy array, and its state entries carry an identity quaternion and zero "
            "velocities",
            "the PyBullet physics substeps (pyb_freq/ctrl_freq = 12 updates of 1/60 s per control step) are not "
            "simulated: one bridge tick advances one control period of timestep_ms",
            "the fake was not compared with a run of the upstream PyBullet environment; the sim backend is that "
            "run, and agreement between the two is not claimed",
            "snapshot and restore are not offered: the fake and ReconArena expose no get_state/set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The contract of the real PyBullet environment the sim backend opens.  The fake stays F0; this entry is F1
    #: because PyBullet integrates rigid-body dynamics and contacts.  sim.lock.json environment.resolved records
    #: pybullet 3.2.7 for the reviewed run.  One bridge tick invokes one native control call
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282), so timestep_ms names the 200 ms control period and each
    #: control step runs 12 physics substeps of 16⅔ ms (recon_arena.py:76-77,130-134,282-301).  The served reset
    #: cannot seed the draws: the registered constructor defaults to seed -1, which calls np.random.seed() with no
    #: explicit seed (recon_arena.py:75,122-125), and reset() takes no arguments (:196), so the host profile's
    #: reset_kwargs is empty.  reset() calls p.resetSimulation, sets gravity and the timestep and disables real-time
    #: simulation, then reloads the plane and the URDFs (:210-221), so the reset is full.  The isolated host profile
    #: excludes JSON checkpoints (MHS/sdk/docs/sim-host.md:93-98), so snapshot_restore is false.  The sim stop is the
    #: SDK host's built-in halt: it fences new steps and resets and confirms the stop once any in-flight world call
    #: has finished (MHS/sdk/docs/sim-host.md:100-110,126-128); close() disconnects the PyBullet client and clears
    #: its ID (:334-342).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:recon-arena-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The registered constructor defaults to seed=-1 and calls np.random.seed() without an "
                         "explicit seed. The hosted reset takes no arguments. Reset draws positions and patrol "
                         "speeds, and step can draw patrol-direction changes "
                         "(recon_arena.py:75,122-125,196,223-226,619-621,637-640,847-922).",
            },
            "timestep_ms": 200.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "PyBullet loads a plane and five agent bodies (one Tello, one RoboMaster, two adversaries and one "
                "neutral) with URDF collision shapes under 9.8 m/s² gravity. The served task-assignment world has "
                "zero obstacles. Control sets base velocities directly, and each physics step applies a constant "
                "Tello lift force of g × 0.08 kg. Observations use simulator state and visibility rules without "
                "hardware sensor or observation-noise dynamics "
                "(recon_arena.py:137-138,152-154,210-221,297-301,398-418,518-542,671-724,749-782; "
                "gym_marl_reconnaissance/urdf_and_meshes/tello.urdf:31-36, robomaster.urdf:36-41, "
                "adversary.urdf:36-41, neutral.urdf:36-41).",
                "The hosted reset offers no seed control for spawn positions or patrol speeds. Repeatable episodes "
                "are unspecified (recon_arena.py:75,122-123,196,223-226,847-922).",
                "No wall-clock pacing. Each completed bridge tick advances one 200 ms control period through 12 "
                "physics steps of 16⅔ ms each (recon_arena.py:76-77,130-134,210-213,282-301).",
                "No rendering or GUI on this backend: gui defaults to False (recon_arena.py:78) and the constructor "
                "connects with p.DIRECT (recon_arena.py:162-172); render() (recon_arena.py:315-332) is never called, "
                "and an environment served by the isolated simulator host publishes no cap.world.render.v1 "
                "(MHS/sdk/docs/sim-host.md).",
                "The SDK host's built-in halt fences new steps and resets. It confirms the stop once any in-flight "
                "world call has finished. In the served configuration, upstream close() disconnects the PyBullet "
                "client and clears its ID (recon_arena.py:78-79,334-342; "
                "MHS/sdk/docs/sim-host.md:100-110,126-128).",
                "Snapshot and restore are unavailable through this isolated host. The profile excludes JSON "
                "checkpoints (MHS/sdk/docs/sim-host.md:93-98).",
                "The bridge implicitly resets on the first step when the world has not been reset "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258); that first step then includes the full reset and "
                "URDF load (recon_arena.py:210-221).  The host's per-call bounds are package choices.",
                "This package supplies no physical-device validation record for Tello or RoboMaster.",
            ],
        },
    }
