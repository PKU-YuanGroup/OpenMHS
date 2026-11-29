"""OpenMHS driver for gh.rr-learning/causalworld: the CausalWorld TriFinger manipulation environment.

A GymnasiumDriver is configuration only: the bridge derives ``cap.world.step.v1`` (``{ticks, action}``),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment's spaces.
``CausalWorld`` is an old-style ``gym.Env``: ``reset()`` takes no seed and returns the observation, ``step(action)``
returns the four-value ``(observation, reward, done, info)`` and ``seed(seed)`` reseeds the generator.  The Gymnasium
bridge has explicit fallbacks for both shapes (``mhs/bridge/gymnasium.py``), so the family shape expresses the real
interface.  The device is simulated (R0): there is no hardware backend and no stop path to a machine.

CausalWorld registers no ``gym.make`` id.  The documented construction is ``CausalWorld(task=generate_task(...))``
(README.md:215).  With ``max_episode_length`` left at its None default (causal_world/envs/causalworld.py:33),
omitting ``task`` still evaluates ``task.get_default_max_episode_length`` (causalworld.py:167-169), so this
factory passes a task object.  ``env_id`` stays unset.  The package
already builds the fake through a factory, and the upstream class is ``causal_world.envs.causalworld:CausalWorld``,
so the ``sim`` backend is ``make_sim_env``.  It calls ``generate_task(task_generator_id="reaching")``
(causal_world/task_generators/task.py:15, :29-30), the task the constructor's ``task is None`` branch would store
(causalworld.py:161-162), and ``CausalWorld(task=task, enable_visualization=False)``.  Visualization off is the
constructor default (causalworld.py:27) and the reaching test's choice
(tests/causal_world/task_generators/test_reaching.py:11-12); that branch connects with ``pybullet.DIRECT``
(causalworld.py:962-967) and needs no display.  Action mode, observation mode and both normalization flags stay at
the constructor defaults (causalworld.py:29-32), the normalized structured joint-position reaching task the fake
stands in for.  The factory does not wrap the environment or replace any of its values.

The class-level ``fidelity`` block describes the checked fake backend (spec 05-fidelity FID-002): the fake is an
analytic kinematic stand-in, level F0, seeded, 40 ms control step, lockstep clock, full reset, no snapshot.  The
upstream PyBullet model, its contacts and its 4 ms physics substeps are not modelled and are named in the fake's
gaps.  ``fidelity_by_backend["sim"]`` is the real simulator's own contract: engine PyBullet, level F1, no determinism
claim (the seed controls numpy, but the bridge's state hash counts the episode), a 4 ms PyBullet physics timestep
advanced 10 times per 40 ms control tick, lockstep clock, full reset, no protocol snapshot.  This package is
model-authored and unreviewed.  The fake is the checked stand-in; the sim backend is the upstream environment and
was not run in this workspace.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "causal_world/envs/causalworld.py"
ACTION = "causal_world/envs/robot/action.py"
OBSERVATIONS = "causal_world/envs/robot/observations.py"
REACHING = "causal_world/task_generators/reaching.py"
BASE = "causal_world/task_generators/base_task.py"
SILHOUETTE = "causal_world/envs/scene/silhouette.py"
SPACES = "causal_world/utils/env_utils.py"
TASK = "causal_world/task_generators/task.py"
REACHING_TEST = "tests/causal_world/task_generators/test_reaching.py"


def make_sim_env(**_options):
    """Build the real reaching ``CausalWorld`` (``causal_world/envs/causalworld.py:18``).

    The class registers no gym id.  With ``max_episode_length`` left at its None default (``causalworld.py:33``),
    omitting ``task`` still evaluates ``task.get_default_max_episode_length`` (``causalworld.py:167-169``), so the
    factory passes the reaching task ``generate_task`` returns by default
    (``task.py:15``, ``:29-30``), the task the constructor's ``task is None`` branch would store
    (``causalworld.py:161-162``).  ``enable_visualization`` is false, the constructor default (``causalworld.py:27``)
    and the reaching test's choice (``test_reaching.py:11-12``), which connects with ``pybullet.DIRECT``
    (``causalworld.py:962-967``).  Action mode, observation mode and both normalization flags stay at the constructor
    defaults (``causalworld.py:29-32``).  Nothing on the returned object is wrapped or replaced.
    """
    from causal_world.envs.causalworld import CausalWorld as UpstreamCausalWorld
    from causal_world.task_generators.task import generate_task

    return UpstreamCausalWorld(task=generate_task(task_generator_id="reaching"), enable_visualization=False)


class CausalWorld(GymnasiumDriver):
    device_id = "causalworld"
    #: CausalWorld registers no gym.make id.  sim builds the class; see make_sim_env.
    env_id = None
    native = "causal_world.envs.causalworld:CausalWorld"
    #: ``sim`` is a callable, so the lock's string backends stay ``fake`` only (G2 compares an all-string mapping).
    backends = {"fake": ".fake:FakeCausalWorld", "sim": make_sim_env}
    display_name = "rr-learning CausalWorld TriFinger benchmark (PyBullet)"
    vendor, model = "rr-learning", "CausalWorld"
    tags = ["causalworld", "trifinger", "robotic-manipulation", "pybullet", "reinforcement-learning", "simulation",
            "gym"]
    facts = [
        Fact("CausalWorld subclasses gym.Env, the legacy OpenAI Gym environment API", source="upstream_code",
             ref=f"{ENV}:18"),
        Fact("With visualization disabled the structured observation mode uses an in-process PyBullet client "
             "connected with pybullet.DIRECT", source="upstream_code", ref=f"{ENV}:962-967"),
        Fact("The documented use constructs the environment as CausalWorld(task=task, enable_visualization=True)",
             source="vendor_doc", ref="README.md:215"),
        Fact("The constructor defaults to structured observations, joint_positions actions and normalized actions "
             "and observations", source="upstream_code", ref=f"{ENV}:29-32"),
        Fact("One environment step multiplies a 1/250 s simulation step by skip_frame", source="upstream_code",
             ref=f"{ENV}:93-96"),
        Fact("skip_frame defaults to 10", source="upstream_code", ref=f"{ENV}:26"),
        Fact("The reaching task's default episode length is 5 seconds", source="upstream_code",
             ref=f"{BASE}:1198-1202"),
        Fact("The constructor converts the task's default episode length to int(length / dt)", source="upstream_code",
             ref=f"{ENV}:167-170"),
        Fact("The joint-position action bounds are [-1.57, -1.2, -3.0] repeated for three fingers to "
             "[1.0, 1.57, 3.0] repeated", source="upstream_code", ref=f"{ACTION}:21-24"),
        Fact("When actions are normalized the action space is Box(low=-1, high=1), one element per joint-position "
             "bound", source="upstream_code", ref=f"{ACTION}:61-64"),
        Fact("The reaching task's robot observation keys are time_left_for_task, joint_positions, joint_velocities "
             "and end_effector_positions", source="upstream_code", ref=f"{REACHING}:47-51"),
        Fact("The reaching task's stage observation keys are the three goal cartesian positions",
             source="upstream_code", ref=f"{REACHING}:85-89"),
        Fact("A goal silhouette's cartesian position is bounded from [-0.5, -0.5, 0] to [0.5, 0.5, 0.5]",
             source="upstream_code", ref=f"{SILHOUETTE}:41-56"),
        Fact("The structured observation space concatenates the robot and stage spaces into one Box",
             source="upstream_code", ref=f"{SPACES}:31-40"),
        Fact("Normalized observations use the bounds -1 and 1", source="upstream_code",
             ref=f"{OBSERVATIONS}:73-74"),
        Fact("A step returns observation, reward, done and info, and scales the reward by dt", source="upstream_code",
             ref=f"{ENV}:274-290"),
        Fact("reset takes no seed and returns the task's structured observation", source="upstream_code",
             ref=f"{ENV}:346-372"),
        Fact("seed reseeds gym's np_random and numpy and returns the seed in a list", source="upstream_code",
             ref=f"{ENV}:333-344"),
        Fact("An episode is done when the episode length is greater than the maximum episode length",
             source="upstream_code", ref=f"{ENV}:422-430"),
        Fact("The info dictionary carries desired_goal, achieved_goal, success and fractional_success",
             source="upstream_code", ref=f"{BASE}:312-340"),
        Fact("The environment exposes get_state and set_state for pybullet_state and control_index",
             source="upstream_code", ref=f"{ENV}:492-521"),
        Fact("close saves an attached data recorder and closes the robot", source="upstream_code",
             ref=f"{ENV}:401-410"),
        Fact("The reaching task's default goals are [0, 0, 0.10], [0, 0, 0.13] and [0, 0, 0.16]",
             source="upstream_code", ref=f"{REACHING}:10-12"),
        Fact("When task and max_episode_length are both None, the constructor calls "
             "task.get_default_max_episode_length on None", source="upstream_code", ref=f"{ENV}:161-169"),
        Fact("generate_task defaults to the reaching generator", source="upstream_code", ref=f"{TASK}:15-30"),
        Fact("The reaching test builds CausalWorld with that task and enable_visualization=False",
             source="upstream_code", ref=f"{REACHING_TEST}:10-12"),
    ]
    safe_state = ("the simulation stops advancing: the runtime latch refuses step and reset after an e-stop until "
                  "mhs.safety.reset clears it, and the fake keeps its state readable")
    #: The fidelity contract of the model as deployed on the checked fake backend.  The fake is analytic, so the
    #: level is F0; the upstream PyBullet model and what it would add are named in the gaps.
    fidelity = {
        "engine": "analytic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws the start joints from Python's random.Random seeded by the bridge and has no "
                     "other randomness; upstream seeds numpy (causalworld.py:342-343) and was not run, so one seed "
                     "does not reproduce upstream's trajectory",
        },
        # One environment step is 1/250 s * skip_frame; skip_frame defaults to 10, so the control step is 40 ms.
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the checked fake is a kinematic stand-in: joint positions are set directly, with no PyBullet "
            "rigid-body dynamics, contacts, friction, PD controller, actuator, sensor or noise model; the upstream "
            "is a PyBullet TriFinger simulation (causalworld.py:962-967) and was never compared with the fake",
            "the fake models only the default reaching task with structured observations; the other task "
            "generators, pixel camera observations, interventions and the real TriFinger are not modelled",
            "the fake draws the initial joint offsets from Python's random.Random while upstream seeds numpy "
            "(causalworld.py:342-343), so one seed does not give the same trajectory on the two",
            "no wall-clock pacing: realtime_factor 0 and only cap.world.step.v1 advances simulated time; one 40 ms "
            "control step stands for 10 PyBullet substeps of 4 ms (causalworld.py:93-96)",
            "snapshot and restore are not offered by this package even though the upstream class has get_state and "
            "set_state (causalworld.py:492-521); the fake does not implement them, so determinism is declared "
            "seeded rather than exact",
        ],
    }
    #: The sim backend's own complete contract (FID-002/FID-005), selected by ``fidelity_by_backend["sim"]``.
    #: Every value below is stated by the pinned source:
    #: * engine: PyBullet.  ``causalworld.py:3`` imports ``pybullet``; with visualization off the client connects
    #:   with ``pybullet.DIRECT`` (``causalworld.py:962-967``), and ``TriFingerRobot.step_simulation`` calls
    #:   ``pybullet.stepSimulation`` (``trifinger.py:310-321``).
    #: * fidelity_level F1: ``CausalWorld._create_world`` sets gravity, the fixed timestep and loads the plane and
    #:   the TriFinger URDF (``causalworld.py:760-775``); ``apply_action`` sends clipped PD torques and steps
    #:   PyBullet (``trifinger.py:163-179``, ``:325-346``, ``:416-439``).  That is rigid-body dynamics with
    #:   contacts, not validated actuator, sensor and noise dynamics, so F2 and F3 are not claimed.
    #: * determinism none: the constructor calls ``self.seed(seed)`` with the default seed 0
    #:   (``causalworld.py:24-35``, ``:92``); ``seed`` reseeds gym's ``np_random`` and numpy's global generator and
    #:   returns the seed in a list (``causalworld.py:333-344``).  ``reset`` takes no seed (``causalworld.py:346-372``),
    #:   so ``cap.world.seed.v1`` stores the seed for the next reset and the bridge calls ``env.seed(seed)`` before
    #:   that reset; ``seed_control`` is therefore parameter.  The served structured PyBullet client sets
    #:   ``deterministicOverlappingPairs=1`` (``causalworld.py:984-988``), but the Gymnasium bridge's state hash
    #:   counts the episode and tick (``MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397``, ``:1862``), so successive
    #:   seeded resets of one endpoint do not produce identical state hashes.  No replay equality is claimed and no
    #:   upstream trajectory was run or compared here.
    #: * timestep_ms 4.0 is PyBullet's physics integration step: ``_simulation_time = 1/250`` s (``causalworld.py:93``)
    #:   is passed to ``pybullet.setTimeStep`` (``causalworld.py:765-766``).  One environment step runs the default
    #:   ``skip_frame`` 10 substeps (``causalworld.py:26``; ``trifinger.py:341-346``), a 40 ms control period computed
    #:   at ``causalworld.py:96``; the package has no ``operating_notes`` field, so the control period is disclosed
    #:   in the gaps.  The 40 ms ``dt`` is not the engine timestep.
    #: * realtime_factor 0 and clock lockstep: step and reset advance the simulation synchronously and the source
    #:   states no wall-clock pacing or sleep (``causalworld.py:274-290``; ``trifinger.py:341-346``).
    #: * reset full: ``reset`` resets the episode counter and restores the task's starting state
    #:   (``causalworld.py:346-372``; ``base_task.py:857-859``).
    #: * snapshot_restore false: the upstream class has ``get_state``/``set_state``
    #:   (``causalworld.py:492-521``), but this driver declares no ``checkpoint_by_backend``, so the bridge serves
    #:   no protocol snapshot or restore.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the constructor calls self.seed(seed) with the default seed 0 (causalworld.py:24-35, "
                         ":92); seed reseeds gym's np_random and numpy's global generator and returns the seed in a "
                         "list (causalworld.py:333-344). reset takes no seed (causalworld.py:346-372), so "
                         "cap.world.seed.v1 stores the seed for the next reset and the bridge calls env.seed(seed) "
                         "before that reset; seed_control is parameter. The served structured PyBullet client sets "
                         "deterministicOverlappingPairs=1 (causalworld.py:984-988), but the Gymnasium bridge's state "
                         "hash counts the episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), "
                         "so successive seeded resets of one endpoint do not produce identical state hashes and no "
                         "replay equality is claimed. Exact replay and cross-build equality were not tested here",
            },
            "timestep_ms": 4.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body PyBullet dynamics with contacts: _create_world sets gravity, the 1/250 s fixed "
                "timestep and loads the plane and the TriFinger URDF (causalworld.py:760-775), and each control "
                "step runs 10 PD torque commands and pybullet.stepSimulation calls (trifinger.py:341-346). "
                "Contacts, friction, the ideal PD torque controller (trifinger.py:163-179) and the hard torque "
                "clip (trifinger.py:416-439) are not validated against a physical TriFinger, and no motor, sensor "
                "or noise dynamics are modelled, so F2 and F3 are not claimed",
                "timestep_ms 4.0 is PyBullet's physics integration step: _simulation_time is 1/250 s "
                "(causalworld.py:93) and pybullet.setTimeStep receives it (causalworld.py:765-766). One "
                "cap.world.step.v1 tick is one environment step that runs the default skip_frame 10 "
                "pybullet.stepSimulation substeps (causalworld.py:26; trifinger.py:341-346), a 40 ms control period "
                "computed at causalworld.py:96; the package has no operating_notes field, so the control period is "
                "disclosed here and the 40 ms dt is not the timestep",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; step and reset advance the simulation "
                "only when called and the source states no pacing or sleep (causalworld.py:274-290; "
                "trifinger.py:341-346)",
                "snapshot and restore are not offered on this backend: the upstream class has get_state/set_state "
                "(causalworld.py:492-521), but this driver declares no checkpoint_by_backend, so the bridge serves "
                "no protocol snapshot or restore",
                "no determinism claim: the constructor seeds numpy and gym's np_random (causalworld.py:333-344) and "
                "the served structured PyBullet client sets deterministicOverlappingPairs=1 (causalworld.py:984-988), "
                "but the Gymnasium bridge's state hash includes an incrementing episode counter and tick "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so successive seeded resets of one endpoint "
                "do not produce identical state hashes. Exact replay, cross-build equality and determinism of the "
                "PyBullet solver were not tested in this workspace",
                "no physical TriFinger was compared with this simulator: F3 is not claimed",
                "this contract is the sim backend only; the fake backend is the separate F0 analytic stand-in and "
                "was not compared with this simulator",
            ],
        },
    }
