"""OpenMHS driver for gh.norlovs/ot2-robotics-cv-control: the OT-2 pipetting-robot digital twin (a Gymnasium family driver).

The upstream entry point ``src.ot2.ot2_gym_wrapper:OT2Env`` (ot2_gym_wrapper.py:7) is a Gymnasium environment over
the repository's PyBullet digital twin (sim_class.py:12).  The twin is simulated (R0): there is no hardware backend,
no physical stop path and no operator-required bound.  ``GymnasiumDriver`` is configuration only: the bridge derives
the ``cap.world.step.v1`` action schema from the environment's action space (three velocities in [-1, 1],
ot2_gym_wrapper.py:26-30) and serves ``cap.world.reset.v1`` and ``cap.world.seed.v1``; the observation is six values
(ot2_gym_wrapper.py:31-33).

The fake-backend gate cannot import gymnasium or pybullet (neither is installed there; requirements.txt:1-17 lists
both), so the ``fake`` backend is the package's own pure Python kinematic stand-in (fake.py).  The ``sim`` backend is
the real class: the upstream does not register a Gymnasium id (``src/ot2/__init__.py`` is empty and no module calls
``register``), so the package declares no ``env_id``; instead ``_build_sim_ot2`` imports
``src.ot2.ot2_gym_wrapper`` from the exported clone and returns the class its constructor builds
(ot2_gym_wrapper.py:7 and 19-24).  The clone has no setup.py/pyproject.toml and ``pip install -r requirements.txt``
does not install it as a package, so the factory loads the clone's own ``src`` package file from its path,
then imports the wrapper and its ``src.ot2`` package as the real modules (whose relative simulation import,
ot2_gym_wrapper.py:4, is how the upstream packages it).  That is the upstream's own layout, used from the repository
root by its scripts (README.md:219; src/integration/test_wrapper.py:1); no module is aliased or replaced and
``sys.path`` is not changed.  The upstream environment was not run here.  The class-level ``fidelity`` is the fake
backend's contract (F0: a kinematic stand-in with no PyBullet, no simulated clock and no physics), and
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1: PyBullet stepped at its 1/240 s default).
Each entry says what that backend leaves out (spec 05-fidelity FID-002 and FID-041).

Every Fact cites a line of the clone at the pinned commit (a0a621e5a79c32e70c8c97864d256693d3b3eac0).  This package
is model-authored and unreviewed: it is checked on the fake backend here.
"""

import importlib
import importlib.machinery
import json
import threading
from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

WRAPPER = "src/ot2/ot2_gym_wrapper.py"
SIM = "src/ot2/sim_class.py"
CLONE = "labs/norlovs/ot2-robotics-cv-control"
_IMPORT_LOCK = threading.Lock()


def _upstream_clone() -> Path:
    """The exported read-only clone: ``task.json``'s ``local_path`` under the project root, or the tree beside us.

    ``package.__file__`` is ``<root>/MHS/drivers/<track>/<package>/driver.py``; the clone is
    ``<root>/<task.json local_path>`` (``labs/norlovs/ot2-robotics-cv-control``).  This resolver does not import
    the clone; the sim factory does.
    """
    package = Path(__file__).resolve().parent
    candidates: list[Path] = []
    try:
        card = json.loads((package / "task.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        card = {}
    if not isinstance(card, dict):
        card = {}
    local = card.get("local_path")
    if isinstance(local, str) and local:
        path = Path(local)
        if path.is_absolute():
            candidates.append(path)
        else:
            for base in (package, *package.parents):
                if (base / "MHS" / "sdk").is_dir():
                    candidates.append(base / path)
                    break
    candidates.append(package.parents[3] / CLONE)
    for clone in candidates:
        clone = clone.resolve()
        if (clone / "src" / "ot2" / "ot2_gym_wrapper.py").is_file():
            return clone
    raise RuntimeError(f"the pinned upstream clone is not at {candidates[0]}: "
                       f"{candidates[0] / 'src' / 'ot2' / 'ot2_gym_wrapper.py'} is missing")


def _clone_src(clone: Path) -> None:
    """Make the clone's real top-level ``src`` package importable, from its own file (README.md:219).

    ``pip install -r requirements.txt`` (requirements.txt:1-17) installs the dependencies but not the clone, and the
    clone is used from its repository root by its own scripts (README.md:219; src/integration/test_wrapper.py:1).
    Loading the package's empty ``__init__.py`` from its path gives the normal import system the real package
    directory, so ``src.ot2`` and the wrapper's relative ``from .sim_class import Simulation``
    (ot2_gym_wrapper.py:4) resolve inside the clone.  The loader registers that real package under its real name
    ``src`` (not an alias or stand-in), no attribute of an imported object is assigned, and ``sys.path`` is not
    changed.  An already imported package is reused and its real file checked.
    """
    init = (clone / "src" / "__init__.py").resolve()
    try:
        package = importlib.import_module("src")
    except ModuleNotFoundError:
        package = importlib.machinery.SourceFileLoader("src", str(init)).load_module()
    loaded = getattr(package, "__file__", None)
    if loaded is None or Path(loaded).resolve() != init:
        raise RuntimeError(f"imported src from {loaded}, not the pinned clone's {init}")


def _build_sim_ot2(**_options):
    """Build the clone's real ``OT2Env`` for the ``sim`` backend (ot2_gym_wrapper.py:7, 19-24).

    The upstream registers no id, so this is not ``gymnasium.make``: the class is imported from the clone the gate
    exports (its ``src`` top-level package is not installed by ``pip install -r requirements.txt``) and constructed
    with its own defaults, render=False and max_steps=1000.  The wrapper is the real module at its real path; the
    imported modules stay importable exactly as a normal import of the clone's own ``src`` package leaves them.  The
    env is never monkeypatched.
    """
    clone = _upstream_clone()
    wrapper = (clone / "src" / "ot2" / "ot2_gym_wrapper.py").resolve()
    with _IMPORT_LOCK:
        try:   # a normal import when the clone's source tree is somehow already importable
            module = importlib.import_module("src.ot2.ot2_gym_wrapper")
        except ModuleNotFoundError as exc:
            if exc.name not in ("src", "src.ot2", "src.ot2.ot2_gym_wrapper"):
                raise
            _clone_src(clone)   # the clone is not installed: load its real package from its own file
            importlib.invalidate_caches()
            module = importlib.import_module("src.ot2.ot2_gym_wrapper")
    if Path(module.__file__).resolve() != wrapper:
        raise RuntimeError(f"imported {module.__file__}, not the pinned clone's {wrapper}")
    return module.OT2Env()


class OT2DigitalTwin(GymnasiumDriver):
    device_id = "ot2-twin"
    native = "src.ot2.ot2_gym_wrapper:OT2Env"
    backends = {"fake": ".fake:FakeOT2Env", "sim": _build_sim_ot2}
    action_space_ref = f"{WRAPPER}:26-30"
    display_name = "OT-2 pipetting-robot digital twin (OT2Env)"
    vendor, model = "norlovs", "OT-2 Robotics CV Control"
    tags = ["ot-2", "opentrons", "digital-twin", "pipetting", "pybullet", "reinforcement-learning", "simulation",
            "gymnasium"]
    facts = [
        Fact("OT2Env is the real environment class the sim backend builds (a Gymnasium environment wrapper for the "
             "OT-2 pipetting robot digital twin)", source="upstream_code", ref=f"{WRAPPER}:7-9"),
        Fact("OT2Env.__init__ takes render and max_steps (defaults False and 1000) and builds the one-agent Simulation "
             "the sim backend constructs", source="upstream_code", ref=f"{WRAPPER}:19-24"),
        Fact("The clone is run from its repository root as a top-level src package "
             "(python -m src.integration.test_wrapper)", source="vendor_doc", ref="README.md:219"),
        Fact("The clone's own smoke test imports the environment as src.ot2.ot2_gym_wrapper", source="upstream_code",
             ref="src/integration/test_wrapper.py:1"),
        Fact("The wrapper imports its sibling simulation relatively (from .sim_class import Simulation)",
             source="upstream_code", ref=f"{WRAPPER}:4"),
        Fact("The observation is [pipette_x, pipette_y, pipette_z, goal_x, goal_y, goal_z]", source="upstream_code",
             ref=f"{WRAPPER}:10"),
        Fact("The action is [vx, vy, vz] continuous velocities in [-1, 1]", source="upstream_code",
             ref=f"{WRAPPER}:11"),
        Fact("The reward is the negative Euclidean distance to the goal with a +10 bonus on success",
             source="upstream_code", ref=f"{WRAPPER}:12"),
        Fact("The action space is Box(low=[-1, -1, -1], high=[1, 1, 1])", source="upstream_code",
             ref=f"{WRAPPER}:26-30"),
        Fact("The observation space is Box(shape=(6,)) with unbounded low and high", source="upstream_code",
             ref=f"{WRAPPER}:31-33"),
        Fact("The goal sampling bounds are x [-0.1875, 0.2535], y [-0.1705, 0.2195], z [0.1196, 0.2895]",
             source="upstream_code", ref=f"{WRAPPER}:16-17"),
        Fact("A reset seeds numpy when a seed is given, resets the simulation and draws the goal uniformly between "
             "_LOW and _HIGH", source="upstream_code", ref=f"{WRAPPER}:38-49"),
        Fact("A step runs the simulation with the action plus a drop flag of 0 and re-reads the pipette position",
             source="upstream_code", ref=f"{WRAPPER}:55-59"),
        Fact("A distance below 0.01 terminates the episode and adds 10 to the reward", source="upstream_code",
             ref=f"{WRAPPER}:63-71"),
        Fact("The episode truncates when the step counter reaches max_steps", source="upstream_code",
             ref=f"{WRAPPER}:73-74"),
        Fact("The info dictionary reports current_position, target_position and distance_to_goal",
             source="upstream_code", ref=f"{WRAPPER}:76-80"),
        Fact("The OT-2 digital twin runs in PyBullet", source="vendor_doc", ref="README.md:165"),
        Fact("The twin connects PyBullet in GUI mode when render is true and in DIRECT mode otherwise",
             source="upstream_code", ref=f"{SIM}:16-21"),
        Fact("The twin loads the simulated robot from ot_2_simulation_v6.urdf", source="upstream_code",
             ref=f"{SIM}:109-111"),
        Fact("The pipette position is the robot base position minus the joint positions plus the pipette offset",
             source="upstream_code", ref=f"{SIM}:173-186"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The class-level contract is the FAKE backend's (fake.py: a pure-Python kinematic stand-in).  The real
    #: simulator's complete contract is ``fidelity_by_backend["sim"]`` below.  The bridge derives the lockstep clock;
    #: the whole fake contract is written out so it reads in one place.
    fidelity = {
        "engine": "analytic:FakeOT2Env (pure-Python kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random; upstream reset(seed) calls "
                     "np.random.seed(seed) and draws the goal with np.random.uniform (ot2_gym_wrapper.py:38-49). "
                     "One seed therefore does not repeat on both backends, and no fake trajectory was compared "
                     "with the upstream environment. cap.world.seed.v1 stores the seed for the next reset, so "
                     "seed_control is parameter.",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake adds the action times a placeholder displacement to its pipette "
            "position (fake.py); it has no PyBullet, rigid-body integration, gravity, contacts, friction, joint "
            "motors, droplets or simulated clock",
            "no simulated time base: timestep_ms is 0.0 and a step is one discrete transition, not a physical "
            "duration; upstream steps PyBullet once per served step (sim_class.py:226-232)",
            "the PyBullet GUI/DIRECT renderer is not modelled: render() is a no-op",
            "the fake was never compared with the upstream environment (gymnasium and pybullet are not installed "
            "where the gate ran); the goal draw uses random.Random, upstream numpy's global generator "
            "(ot2_gym_wrapper.py:38-49)",
            "observations are Python lists of floats; upstream returns float32 numpy arrays "
            "(ot2_gym_wrapper.py:52,61) and rounds the pipette position to four decimals (sim_class.py:376-377)",
            "reset accepts only seed, like the upstream signature (ot2_gym_wrapper.py:38); cap.world.reset.v1 "
            "options are not supported and the bridge falls back to a seedless reset when options are supplied",
            "no droplet, specimen or plate physics is modelled; upstream step always passes drop flag 0 "
            "(ot2_gym_wrapper.py:56), so the served environment does not drop either",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The sim backend's own contract: the REAL upstream simulator, not the stand-in above.  Each value is read
    #: from the pinned source at a0a621e5a79c32e70c8c97864d256693d3b3eac0.
    #: engine pybullet: ``import pybullet as p`` (sim_class.py:1) and one ``p.stepSimulation()`` per served step
    #: (sim_class.py:232; OT2Env.step calls ``self.sim.run([...])`` with the default num_steps=1 at
    #: ot2_gym_wrapper.py:56 and sim_class.py:226).
    #: fidelity_level F1: PyBullet rigid-body dynamics with gravity (sim_class.py:25), URDF bodies
    #: (sim_class.py:109-111), contacts (sim_class.py:261-263, :389-438) and joint motor control
    #: (sim_class.py:284-289).  No actuator, sensor or noise model, so F2 is not claimed.
    #: determinism seeded/parameter: reset(seed) calls np.random.seed(seed) before drawing the goal with
    #: np.random.uniform (ot2_gym_wrapper.py:38-49); PyBullet is stepped at a fixed timestep with no random
    #: forces.  The texture chosen in Simulation.__init__ uses Python's unseeded random (sim_class.py:47) and is
    #: visual only; cap.world.seed.v1 stores the seed for the next reset.
    #: timestep_ms 4.1667: PyBullet's default fixed timestep is 1/240 s (the clone never calls setTimeStep) and
    #: the source's own timing statement is "~0.25 sec at 240Hz" (sim_class.py:342); each served step runs one
    #: p.stepSimulation (sim_class.py:232) with no frame skip.
    #: realtime_factor 0: no wall-clock pacing in the served render=False deployment; the only sleep is the
    #: render=True slowdown of 1/900 s per step (sim_class.py:279-280), and OT2Env defaults render=False
    #: (ot2_gym_wrapper.py:19-24).
    #: clock lockstep: only p.stepSimulation advances the state (sim_class.py:226-232); the clone never calls
    #: p.setRealTimeSimulation.
    #: reset full: reset removes the robots, specimens and spheres and rebuilds the scene
    #: (sim_class.py:190-223), called from ot2_gym_wrapper.py:42.
    #: snapshot_restore false: the served class defines reset, step, render and close
    #: (ot2_gym_wrapper.py:38,55,83,86) and sim_class.py defines close (:487); no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset(seed) calls np.random.seed(seed) and draws the goal with np.random.uniform "
                         "(ot2_gym_wrapper.py:38-49); PyBullet is stepped at a fixed timestep with no random "
                         "forces (sim_class.py:226-232), so the seed controls the goal draw. The texture chosen in "
                         "Simulation.__init__ uses Python's unseeded random (sim_class.py:47) and is visual only. "
                         "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. No "
                         "upstream trajectory was run or compared here; this is the upstream's seeding code.",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics only, not F2: the joints are driven by PyBullet velocity motors with "
                "fixed forces 500/500/800 (sim_class.py:284-289); there is no actuator, sensor or noise model",
                "contact and geometry fidelity is simplified: the robot is fixed to the world by a constraint "
                "(sim_class.py:113-121), the specimen is fixed by a constraint (sim_class.py:149-157), "
                "robot-specimen collision is disabled (sim_class.py:134), droplets are spheres whose collision "
                "with the robot is disabled for 60 steps (sim_class.py:313-342), and contact is resolved by "
                "getContactPoints bookkeeping (sim_class.py:389-438)",
                "the served step always passes drop flag 0 (ot2_gym_wrapper.py:56), so the droplet spawn, fall "
                "and contact path (sim_class.py:294-345) is not exercised by this environment",
                "the clone never calls p.setTimeStep: timestep_ms 4.1667 is PyBullet's default 1/240 s, and the "
                "source's only timing statement is the 240 Hz comment at sim_class.py:342. One served step runs "
                "one p.stepSimulation (sim_class.py:232) with no frame skip",
                "no wall-clock pacing: realtime_factor 0 for the served render=False deployment; the only sleep "
                "is render=True's 1/900 s per step (sim_class.py:279-280) and OT2Env defaults render=False "
                "(ot2_gym_wrapper.py:19-24). The source states no wall-clock duration for a step",
                "the reset seed controls only the goal draw; Python's random also chooses the texture in "
                "Simulation.__init__ (sim_class.py:47) and is not seeded by reset (ot2_gym_wrapper.py:38-49). "
                "The texture is visual, but no upstream trajectory was run to compare state hashes",
                "reset rebuilds robots, specimens and spheres (sim_class.py:190-223) but does not call "
                "p.resetSimulation and does not rewind PyBullet's simulation clock",
                "snapshot and restore are not offered: OT2Env defines reset, step, render and close "
                "(ot2_gym_wrapper.py:38,55,83,86) and no get_state/set_state",
                "no physical device was compared: the model is the repository's own digital twin, not a "
                "validated copy of an OT-2, so F3 is not claimed",
            ],
        },
    }
