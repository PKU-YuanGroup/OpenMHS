"""OpenMHS driver for gh.chanjin926/prompt2pose: the ManiSkill ArrayCan-v1 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}``, ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The environment is simulated (R0): it has no hardware
backend, no e-stop path to a machine and no operator-required limit.

The upstream repository is an overlay: README.md:40-49 says to copy its files into ManiSkill, and README.md:7-9
names SAPIEN 3.x, ManiSkill 3.x and mplib 0.2.x.  The ``fake`` backend is this package's task-level Python model of
``ArrayCanEnv`` (fake.py).  It models the five cans, the placement region, the success predicate and the reaching
reward.  It leaves out the Panda arm, contacts and physics.  The upstream environment inherits ``reset``, ``step``,
``action_space`` and ``observation_space`` from ManiSkill's ``BaseEnv``, which is external to the clone; the fake
does not invent those spaces, so the step action is an open object and the driver's fidelity ``gaps`` and
RESULT.json record that the full action and observation arrays are not covered.

The ``sim`` backend is ``make_sim_env``.  It executes the pinned ``envs/array_can.py`` (the decorator at
envs/array_can.py:21 registers ``ArrayCan-v1``) and returns ``gymnasium.make("ArrayCan-v1")`` wrapped by ManiSkill's
``CPUGymWrapper``, which turns that one environment's batched tensors into numpy values of the same numbers.  The
environment is the registered task with its default robot ``panda_wristcam`` (envs/array_can.py:27): ``obs_mode`` is
``state`` (the branch at envs/array_can.py:142), the CPU physics backend is ``physx_cpu``, and rendering is
``none`` so no viewer or sensor frame is produced.  SAPIEN still parses the default robot's URDF visual materials
when the render backend is ``none``; the run therefore asks for Mesa's software Vulkan driver (lavapipe) through
work/sim-fix/.../graphics.txt instead of switching to another supported robot.

``envs/array_can.py:64`` loads ``../../../assets/models/coke/coke.obj`` relative to its own file.  When the pinned
tree is on ``/src`` (``source-path.txt``), that walk is exactly ``/assets/models/coke``, so ``assets.json`` mounts
the upstream's own unchanged ``coke.obj``, ``coke.mtl`` and ``coca_cola.jpg`` there; no model content is edited.

The bridge's first reset uses the driver's ``seed``.  With its default 0 the upstream placement already satisfies
the task's ``is_equally_spaced`` predicate (envs/array_can.py:111-114), so the first ``step`` returns
``terminated=True`` (envs/array_can.py:128-131) and the conformance probe cannot advance.  ``seed = 3`` selects an
initial episode whose placement is not successful; no task code, physics, reward, observation or predicate changes.

The ``fidelity`` attribute is the contract of the model as deployed on the fake backend (spec 05-fidelity FID-002):
a kinematic task model with no dynamics (F0), a zero simulated timestep because the clone does not state
ManiSkill's control period, and explicit gaps.  ``fidelity_by_backend["sim"]`` is the real SAPIEN/PhysX CPU
simulator's contract (F1).  Every fact cites a line of the clone at the pinned commit
(615098ccc37f2af4e7e1a1ed2d705c5fef279c23).  This package is model-authored and unreviewed.
"""

import importlib.util
import os
from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

ENV = "envs/array_can.py"
_CLONE = Path("robots/chanjin926/prompt2pose")
#: Not a package name of the clone or of ManiSkill.  ``envs/__init__.py:1-22`` imports sibling tasks the archive
#: does not contain, so the registered file is executed by path under this name and is not inserted into sys.modules.
_MODULE_NAME = "prompt2pose_array_can"


def _clone_root() -> Path:
    """The pinned tree that holds ``envs/array_can.py`` and ``models/coke/coke.obj``."""
    roots: list[Path] = [Path("/src"), Path.cwd()]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            roots.append(Path(entry))
    here = Path(__file__).resolve()
    roots.extend(parent / _CLONE for parent in here.parents)
    seen: set[str] = set()
    for root in roots:
        key = os.path.normcase(str(root))
        if key in seen:
            continue
        seen.add(key)
        script = root / "envs" / "array_can.py"
        mesh = root / "models" / "coke" / "coke.obj"
        try:
            if script.is_file() and mesh.is_file():
                return root
        except OSError:
            continue
    raise FileNotFoundError(
        "envs/array_can.py and models/coke/coke.obj are not under /src, PYTHONPATH, or "
        f"{_CLONE.as_posix()}")


def _load_array_can():
    """Execute the pinned ``envs/array_can.py``.  Its decorator registers ``ArrayCan-v1`` (envs/array_can.py:21)."""
    root = _clone_root()
    script = root / "envs" / "array_can.py"
    spec = importlib.util.spec_from_file_location(_MODULE_NAME, script)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the pinned {script}")
    module = importlib.util.module_from_spec(spec)
    # The module object is the pinned file.  It is not inserted into the import table and it is not an alias of
    # ``envs`` or ``mani_skill``.  ``envs/array_can.py`` does not import itself, so execution does not need an entry.
    spec.loader.exec_module(module)
    loaded = getattr(module, "__file__", None)
    if loaded is None or Path(loaded).resolve() != script.resolve():
        raise ImportError(f"loaded {loaded}, not the pinned {script}")
    return module


def make_sim_env(**options):
    """Build the real ``ArrayCan-v1`` the registration at ``envs/array_can.py:21`` creates.

    ``ArrayCanEnv`` keeps its constructor default ``robot_uids="panda_wristcam"`` (envs/array_can.py:27); the robot
    is one of the task's supported robots (envs/array_can.py:23) and the default the registration builds.
    ``obs_mode="state"`` is the branch at envs/array_can.py:142, ``render_backend="none"`` disables the scene
    RenderSystem, and ``render_mode=None`` leaves the ``--vis`` viewer (README.md:108) unopened.  The default
    robot's URDF visual materials are still parsed and need a Vulkan device, which the run supplies as Mesa
    lavapipe (``graphics.txt``).  ``CPUGymWrapper`` then converts the one-environment batched step result to numpy
    of the same values; its defaults ``record_metrics=False`` and ``ignore_terminations=False`` add no metrics and
    leave terminations unchanged.
    """
    _load_array_can()
    import gymnasium as gym
    from mani_skill.utils.wrappers.gymnasium import CPUGymWrapper

    kwargs = {
        "num_envs": 1,
        "obs_mode": "state",
        "sim_backend": "physx_cpu",
        "render_backend": "none",
        "render_mode": None,
        "disable_env_checker": True,
    }
    kwargs.update(options)
    return CPUGymWrapper(gym.make("ArrayCan-v1", **kwargs))


#: Sim profile and step notes.  One ``env.step`` integrates five PhysX steps of 10 ms
#: (mani_skill/utils/structs/types.py:84-87, mani_skill/envs/sapien_env.py:279-283, :1123-1128, :1227),
#: a 50 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 10 ms (mani_skill/utils/structs/types.py:84-87, mani_skill/envs/sapien_env.py:474-477, "
    ":1227); one env.step integrates five PhysX steps (mani_skill/envs/sapien_env.py:279-283, :1123-1128), "
    "a 50 ms control period. timestep_ms is that control period. The step output counts control ticks; the "
    "physics steps inside a tick are not counted, because elapsed_steps increments once per env.step "
    "(mani_skill/envs/sapien_env.py:489-491, :1049) and SAPIEN 3.0.3 PhysxCpuSystem and PhysxSystem expose "
    "the timestep with no independently readable substep clock (sapien/pysapien/physx.pyi:576-591, :1170-1200)."
)


class ArrayCan(GymnasiumDriver):
    device_id = "array-can"
    env_id = "ArrayCan-v1"
    native = "envs.array_can:ArrayCanEnv"
    #: ``sim`` is a callable, so the locked string backends stay ``{"fake": ".fake:FakeArrayCanEnv"}``.
    backends = {"fake": ".fake:FakeArrayCanEnv", "sim": make_sim_env}
    display_name = "ManiSkill ArrayCan-v1 (can arraying)"
    vendor, model = "chanjin926", "ArrayCan-v1"
    tags = ["arraycan", "maniskill", "sapien", "tabletop", "reinforcement-learning", "simulation", "gymnasium"]
    #: The bridge's first reset uses this seed.  With its default 0 the five cans land in a placement that already
    #: satisfies the task's is_equally_spaced predicate (envs/array_can.py:111-114), so the first step returns
    #: terminated=True (envs/array_can.py:128-131) and the conformance probe cannot advance.  Seed 3 is a placement
    #: that is not successful; no task code, physics, reward, observation or predicate changes.
    seed = 3
    facts = [
        Fact("ArrayCan-v1 is registered with max_episode_steps=50", source="upstream_code", ref=f"{ENV}:21"),
        Fact("The default robot is panda_wristcam, the initial joint-position noise is 0.02, and the task holds 5 "
             "cans", source="upstream_code", ref=f"{ENV}:27-30"),
        Fact("The supported robots are panda_wristcam, panda and fetch", source="upstream_code", ref=f"{ENV}:23"),
        Fact("The can model is loaded from ../../../assets/models/coke/coke.obj relative to envs/array_can.py",
             source="upstream_code", ref=f"{ENV}:64"),
        Fact("The can model is scaled by 0.03 with radius 1 m and height 3.5 m", source="upstream_code",
             ref=f"{ENV}:52-54"),
        Fact("Each can has mass 0.5", source="upstream_code", ref=f"{ENV}:59"),
        Fact("The can xy positions start from torch.rand((b, 2)) * 0.26 - 0.13 and are sampled in the region "
             "[-0.15, -0.15] to [0.15, 0.15]", source="upstream_code", ref=f"{ENV}:85-86"),
        Fact("Equal spacing passes when at least one of the two smallest pairwise distance gaps is at most 0.01",
             source="upstream_code", ref=f"{ENV}:111-114"),
        Fact("The linear arrangement is tested only for 3 cans, with an area tolerance of 0.001",
             source="upstream_code", ref=f"{ENV}:116-124"),
        Fact("Success requires equal spacing, a linear arrangement and no grasped can", source="upstream_code",
             ref=f"{ENV}:128-131"),
        Fact("The dense reaching reward is 2 * (1 - tanh(5 * min_dist)) from the TCP to the nearest can",
             source="upstream_code", ref=f"{ENV}:153-161"),
        Fact("When obs_mode contains state the observation adds the TCP pose, each can pose, the TCP-to-can and "
             "the can-to-can position vectors", source="upstream_code", ref=f"{ENV}:140-150"),
        Fact("The base camera is 512x512 with a pi/2 field of view, near plane 0.01 and far plane 100",
             source="upstream_code", ref=f"{ENV}:36"),
        Fact("The robot base is placed at [-0.615, 0, 0]", source="upstream_code", ref=f"{ENV}:44"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The contract of the model as deployed on the fake backend (spec 05-fidelity section 2).  The fake is
    #: kinematic, so F0; the timestep is 0 because the clone does not state ManiSkill's control period, and the
    #: gaps say what is absent.
    fidelity = {
        "engine": "ManiSkill:SAPIEN/ArrayCan-v1",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's initial can positions; the fake is "
                     "deterministic for one seed, but it draws with Python's random.Random while ManiSkill draws "
                     "with torch's RNG, so a seed gives different coordinates on the two",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no rigid-body dynamics, contacts, actuator or sensor model: the fake only tracks can xy positions "
            "and the task score; the SAPIEN scene, the Panda arm and gripper, collisions and the mplib planner "
            "are not modelled",
            "the action space and observation arrays are inherited from ManiSkill's BaseEnv and the Panda agent, "
            "which are external to the clone; the fake exposes neither space, so the step action is accepted as "
            "an open object with no shape or bounds (NOT COVERED: the full action and observation arrays and the "
            "camera images)",
            "the can placement uses uniform sampling with rejection in the declared region; upstream uses "
            "ManiSkill's UniformPlacementSampler and torch's RNG, so one seed gives different coordinates",
            "timestep_ms is 0 because the clone does not state ManiSkill's control timestep; ticks count fake "
            "transitions, not simulated seconds",
            "no rendering and no snapshots; the fake was never compared with the upstream environment",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002), selected for ``--backend sim``; the class-level
    #: ``fidelity`` above stays the fake's F0 contract.  The sim factory builds the registered task with its default
    #: ``panda_wristcam`` robot, CPU PhysX physics and no rendering.  ``timestep_ms`` names the 50 ms control period
    #: of five 10 ms PhysX steps.  The profile operating notes and the step notes name both numbers.  Physics-tick
    #: accounting stays off: ``elapsed_steps`` counts control calls and the PhysX system exposes no substep clock.
    fidelity_by_backend = {
        "sim": {
            "engine": "sapien:PhysX CPU (physx_cpu) in ManiSkill 3.0.1, ArrayCan-v1",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "cap.world.reset.v1(seed) calls ManiSkill's BaseEnv.reset(seed), which sets the main and "
                         "episode RNG and seeds torch before _initialize_episode (ManiSkill 3.0.1 "
                         "mani_skill/envs/sapien_env.py:911-922, :950-953); envs/array_can.py:85-100 draws the "
                         "can xy positions and orientations from that seeded torch RNG. cap.world.seed.v1 stores "
                         "the seed and the next reset applies it (MHS/sdk/src/mhs/bridge/gymnasium.py:1791-1800, "
                         ":2156-2179). No determinism kind is claimed: the bridge hash includes the episode count "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2225-2228), and the source does not "
                         "establish bit-identical PhysX CPU replay across thread schedules.",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the observation is state only: obs_mode='state' adds the TCP and can poses but no camera images, "
                "depth or point cloud (envs/array_can.py:140-150); render_backend='none' disables the scene "
                "RenderSystem, and cap.world.render.v1 is not bound",
                "A tick is one env.step control call that integrates five PhysX steps of 10 ms, a 50 ms control "
                "period, and timestep_ms names that control period (mani_skill/utils/structs/types.py:84-87; "
                "mani_skill/envs/sapien_env.py:279-283, :474-477, :1123-1128, :1227). The steps inside a tick are "
                "not counted and the step output counts control ticks, because elapsed_steps increments once per "
                "env.step (mani_skill/envs/sapien_env.py:489-491, :1049) and SAPIEN 3.0.3 PhysxCpuSystem and "
                "PhysxSystem expose the timestep with no independently readable substep clock "
                "(sapien/pysapien/physx.pyi:576-591, :1170-1200).",
                "The reset seed controls the task's placement draws (envs/array_can.py:85-100; ManiSkill 3.0.1 "
                "mani_skill/envs/sapien_env.py:950-953). The fresh-endpoint trajectory matched. The bridge hash "
                "includes episode count (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2225-2228), and "
                "cross-schedule PhysX replay remains unverified.",
                "F1, not F3: contact and actuator fidelity are not validated: each can uses a convex collision "
                "mesh (envs/array_can.py:69) with mass and inertia set by the task (envs/array_can.py:59-70), the "
                "task sets no friction, restitution or contact-solver parameters, and the Panda is ManiSkill's "
                "default panda_wristcam agent (envs/array_can.py:27) with its default controller; none of these "
                "was compared with a physical Panda or can, so the model was not validated against a physical "
                "robot or a physical can-arraying task",
                "no protocol snapshot or restore: snapshot_restore is false because this driver declares no "
                "checkpoint_by_backend profile for the sim backend",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; only commands advance simulated time",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        super()._fill_model(model, instance, problems)
        # The fake backend keeps the contract it already publishes.  These notes exist only on the sim model.
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step.title = _SIM_STEP_NOTE
        step.semantics = {"notes": _SIM_STEP_NOTE}
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
