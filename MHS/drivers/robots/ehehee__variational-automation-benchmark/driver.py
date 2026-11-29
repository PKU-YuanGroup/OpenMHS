"""OpenMHS driver for gh.ehehee/variational-automation-benchmark: the single-arm VAB environment.

The upstream is a robosuite/MuJoCo manipulation benchmark whose task is a YAML file.  The card's ``helper`` is
``MujocoDriver``, but the clone ships no MJCF model (``models`` is empty) and the device class is a robosuite
environment, not a bare MuJoCo model: ``VABEnv`` subclasses ``SingleArmEnv`` and builds its scene at run time
(``libero/libero/vab/env.py:50`` and ``:116-156``).  This package is therefore a direct ``Driver`` over ``VABEnv``,
which is the card's ``decision`` (``direct-driver``); the ``MujocoDriver`` helper is not used (RESULT.json).

The two bound capabilities are ``cap.world.step.v1`` and ``cap.world.reset.v1``.  A step applies the control vector
in ``action.values`` once per tick and calls ``VABEnv.step``; a reset calls ``VABEnv.reset(init_index=seed)`` and
returns the selected initial-state index as the required ``seed`` output.  The README calls the 50 initial states of
a single-arm task "seeds" and calls ``reset(init_index=i)`` (``README.md:42-43``), so the reset input maps the
catalogue's integer ``seed`` to the environment's own initial-state selector.  ``cap.world.seed.v1`` is deliberately
not bound: VABEnv exposes no random-number-generator seed, and the integer would have to pretend to be one.

The step action is the seven-value single-arm OSC_POSE control: six normalized end-effector pose deltas followed by
the gripper command.  ``VABEnv.action_dim`` is ``robots[0].action_dim`` (``env.py:282-283``), the README sizes every
action with ``env.action_dim`` (``README.md:46``), and the task YAML selects one panda with OSC_POSE (``TASK_YAML:4``).
The clone loads the controller configuration through ``suite.load_controller_config`` (``env.py:74-75``); robosuite
1.4.0, the clone's pinned dependency (``requirements.txt:1``), gives the OSC_POSE controller ``input_min=-1`` and
``input_max=1`` and clips each input value to that range.  That is why the array is a fixed seven values bounded by
-1 and 1, not an arbitrary-length vector.  A one-element action would reach robosuite's
``_pre_action`` length assertion and surface as a shim failure, so the runtime now refuses it before the environment
is called.  The bound cites the clone line that selects the controller, and the pinned dependency line that fixes
its version; a reviewer confirms the two numbers in robosuite 1.4.0's OSC_POSE configuration, which the clone does
not vendor.

The step's execution bound is 30000 ms, not the catalogue class's 5000 ms.  On the real simulator the first
``VABEnv.step`` of a fresh endpoint runs the task's OSC_POSE controller for the first time.  robosuite 1.4.0,
the clone's pinned dependency (``requirements.txt:1``), decorates its controller and transform helpers with
``numba.jit(nopython=True, cache=True)`` (``robosuite/utils/numba.py:9-11``, enabled at
``robosuite/macros.py:20``; ``robosuite/utils/control_utils.py:7,43,85`` and
``robosuite/utils/transform_utils.py:316,461``), so that first step compiles the remaining kernels; later steps
reuse them.  The orchestrator measured the first step at 5.2 s and later steps at 1.4-1.7 s (2026-11-28,
linux/arm64, loaded machine; reset 1.4-1.6 s), so the class's 5000 ms bound ended the first step as ``unknown``
with ``MHS.OUTCOME.TIMEOUT`` before it finished.  The action therefore declares ``max_duration_ms=30000``, the
same execution budget the reset class declares.  It stays non-long-running, as in
``robots/google-research__ravens``: a slow step then returns its final receipt instead of a non-terminal
``running`` receipt that the conformance client does not poll.  That measurement is the orchestrator's, not an
upstream duration guarantee.

The device is simulated (R0): there is no hardware backend and no e-stop path to a machine.  The fake backend
(``fake.py``) is the package's own pure Python stand-in; robosuite, MuJoCo and numpy were not installed where the
gate ran, so it was never compared with the upstream environment.  The observation carries the two cameras as
compact placeholder frames; the real task YAMLs request 128 x 128 x 3 (``README.md:93-94``), which is named in the
fidelity gaps.

The ``sim`` backend builds the README quick-start task with the real ``VABEnv``.  The upstream documents an editable
install (``README.md:31-32``); it is required here because ``setup.py:13-18`` installs only the ``find_packages()``
Python modules and declares no ``package_data``, so a normal wheel omits ``libero/libero/assets`` while ``VABEnv``
resolves the arena scene and every object XML under that directory (``env.py:36-38``, ``:66-67``, ``:149-151``).
The gate installs the pinned tree editable and mounts it read-only at ``/src``; the factory only imports the real
package, loads the YAML with the upstream ``load_task`` (``loader.py:11-24``) and calls the upstream
``task.make_env()`` (``schema.py:87-94``).  It passes the constructor's own ``hard_reset=False`` (``env.py:59``,
which the reset path explicitly supports at ``:207-210``) so a reset on a gate worker reuses the compiled model and
its OSMesa context instead of destroying and rebuilding them on another thread.  This package is model-authored and
unreviewed; the fake backend is checked here and the orchestrator's container is the check for the sim backend.
"""

import copy
from collections.abc import Mapping
from pathlib import Path

from mhs import canonical
from mhs.driver import Driver, DriverFailed, Fact, Field, Limit, action, read

ENV = "libero/libero/vab/env.py"
BIMANUAL = "libero/libero/vab/bimanual_env.py"
SCHEMA = "libero/libero/vab/schema.py"
LOADER = "libero/libero/vab/loader.py"
HOPE_OBJECTS = "libero/libero/envs/objects/hope_objects.py"
SCANNED_OBJECTS = "libero/libero/envs/objects/google_scanned_objects.py"
README = "README.md"
SETUP = "setup.py"
TASK_YAML = "tasks/libero_object_target_pos_var20x20/pick_up_the_cream_cheese_and_place_it_in_the_basket.yaml"
#: The single-arm OSC_POSE control width: six pose deltas plus the gripper command (env.py:282-283, README.md:46).
ACTION_DIM = 7
#: Execution budget of ``cap.world.step.v1``.  The first step compiles robosuite 1.4.0's numba-jitted OSC and
#: transform helpers (``requirements.txt:1``); the catalogue class's 5000 ms bound cut the orchestrator's
#: measured 5.2 s first step (2026-11-28, linux/arm64, loaded machine).  This takes the reset class's 30000 ms
#: budget instead.  The step is not marked ``long_running``: a slow step must return its final receipt, not the
#: non-terminal ``running`` receipt that the conformance client does not poll.  It is a declared execution bound,
#: not an upstream duration guarantee.
STEP_MAX_DURATION_MS = 30000


def _plain(value):
    """Return ``value`` as a JSON value (numpy arrays to lists), preserving every element in order."""

    if hasattr(value, "tolist"):
        return _plain(value.tolist())
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, (bool, int, float, str)) or value is None:
        return value
    return str(value)


def _pinned_source_root() -> Path:
    """The checkout that holds the imported ``libero`` package and its ``tasks/`` YAML files.

    The gate installs the pinned archive editable, so ``libero.__file__`` is ``<checkout>/libero/libero/__init__.py``
    and the README's relative task path (``README.md:39``) resolves beside it.  ``/src`` is the same pinned export
    mounted by the gate; it is only a fallback for an install that lost the editable link.
    """

    import libero

    here = Path(libero.__file__).resolve()
    roots = [here.parents[2], Path("/src")]
    for root in roots:
        if (root / TASK_YAML).is_file():
            return root
    raise FileNotFoundError(f"{TASK_YAML} is not under the imported libero checkout or /src")


def make_sim_env(**options):
    """Build the real ``VABEnv`` for the README quick-start task (``README.md:39-40``).

    ``load_task`` parses the YAML into the upstream ``Task`` and ``Task.make_env`` dispatches to ``VABEnv``
    (``loader.py:11-24``, ``schema.py:87-94``).  No constructor value is overridden except ``hard_reset``, the
    environment's own option (``env.py:59``): it stays ``False`` so ``reset`` follows the upstream
    ``hard_reset=False`` path (``env.py:207-210``) and does not recreate the OSMesa context on the gate's worker
    thread.  The action shape, robot, controller, cameras, physics and initial states are the constructor's own.
    """

    from libero.vab import load_task

    task = load_task(_pinned_source_root() / TASK_YAML)
    options.setdefault("hard_reset", False)
    return task.make_env(**options)


class VABEnvDriver(Driver):
    device_id = "vab"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    native = "libero.vab.env:VABEnv"
    #: ``sim`` is the real upstream class built by ``make_sim_env``; the callable keeps the lock's all-string
    #: ``backends`` comparison (which only sees the fake entry) valid without editing driver.lock.json.
    backends = {"fake": ".fake:FakeVABEnv", "sim": make_sim_env}
    display_name = "Variational Automation Benchmark single-arm environment"
    vendor, model = "ehehee", "Variational Automation Benchmark"
    tags = ["simulation", "robosuite", "mujoco", "manipulation", "robot", "benchmark", "reinforcement-learning"]
    facts = [
        Fact("VAB is a self-contained-YAML manipulation benchmark: one file per task supplies arena, robot, objects, "
             "initial states, success predicate and language", source="vendor_doc", ref=f"{README}:3-5"),
        Fact("The documented quick start loads a task YAML with load_task, builds the environment with task.make_env(), "
             "calls reset(init_index=i), then step(action) and unpacks a four-tuple", source="vendor_doc",
             ref=f"{README}:39-46"),
        Fact("The README calls the 50 initial states of a single-arm task seeds and loops over task.n_inits",
             source="vendor_doc", ref=f"{README}:42-43"),
        Fact("The README states the observation contract: images are uint8[H,W,3] per camera, proprio is joint_pos[7], "
             "joint_vel[7], eef_pos[3], eef_quat[4] (xyzw) and gripper_qpos[2]", source="vendor_doc",
             ref=f"{README}:54-63"),
        Fact("Success is returned only as info['success']; a multi-target predicate also surfaces completion_rate in "
             "0..1 and delivery_progress()", source="vendor_doc", ref=f"{README}:69-73"),
        Fact("The README example sets cameras agentview and robot0_eye_in_hand at camera_height 128 and camera_width "
             "128", source="vendor_doc", ref=f"{README}:92-94"),
        Fact("The README lists 62 tasks across 8 suites under tasks/", source="vendor_doc", ref=f"{README}:9"),
        Fact("load_task resolves the YAML path, parses it with yaml.safe_load and validates it into a Task",
             source="upstream_code", ref=f"{LOADER}:11-24"),
        Fact("Task.make_env dispatches to VABBimanualEnv when the YAML lists two robots and to VABEnv otherwise",
             source="upstream_code", ref=f"{SCHEMA}:87-94"),
        Fact("VABEnv subclasses robosuite's SingleArmEnv", source="upstream_code", ref=f"{ENV}:50"),
        Fact("VABEnv selects renderer='mujoco' and passes the task's control frequency, horizon and camera names to "
             "robosuite", source="upstream_code", ref=f"{ENV}:103-112"),
        Fact("reset(init_index) defaults to task.default_init_index, applies that initial state and returns the "
             "filtered observation", source="upstream_code", ref=f"{ENV}:200-212"),
        Fact("reset raises IndexError when init_index is not below len(task.inits)", source="upstream_code",
             ref=f"{ENV}:189-193"),
        Fact("step unwraps robosuite's (obs, reward, done, info), adds success, language and completion_rate to info, "
             "and returns the filtered observation", source="upstream_code", ref=f"{ENV}:214-228"),
        Fact("The filtered observation has exactly the images and proprio keys; images are keyed by the task camera "
             "names and proprio holds joint_pos, joint_vel, eef_pos, eef_quat and gripper_qpos", source="upstream_code",
             ref=f"{ENV}:255-275"),
        Fact("language_instruction returns task.language and action_dim returns robots[0].action_dim",
             source="upstream_code", ref=f"{ENV}:277-283"),
        Fact("delivery_progress returns a (delivered, total) pair or None, and reward is 1.0 on success and 0.0 "
             "otherwise", source="upstream_code", ref=f"{ENV}:239-253"),
        Fact("The bimanual class is VABBimanualEnv, a TwoArmEnv subclass", source="upstream_code",
             ref=f"{BIMANUAL}:38"),
        Fact("VABBimanualEnv.action_dim is the sum of both robots' action dimensions", source="upstream_code",
             ref=f"{BIMANUAL}:215-217"),
        Fact("The task YAML example names robot panda with controller OSC_POSE and the two cameras at 128 x 128",
             source="upstream_code", ref=f"{TASK_YAML}:4-7"),
        Fact("The smoke test asserts the observation keys are exactly images and proprio, asserts the agentview shape "
             "from the task's camera height and width, and asserts success and language in info", source="upstream_code",
             ref="tests/test_smoke.py:32-44"),
        Fact("requirements.txt pins robosuite 1.4.0 with numpy, opencv-python, matplotlib, pyyaml and pydantic",
             source="vendor_doc", ref="requirements.txt:1-6"),
        Fact("requirements.txt pins robosuite 1.4.0; robosuite 1.4.0 wraps its transform and control helpers "
             "(utils/control_utils.py:7,43,85 and utils/transform_utils.py:316,461) with "
             "numba.jit(nopython=True, cache=True) through utils/numba.py:9-11, enabled by macros.py:20, so the "
             "first call into them compiles the kernels", source="vendor_doc", ref="requirements.txt:1"),
        Fact("VABEnv.step is the first policy-step call into the task's OSC_POSE controller (env.py:214-228); the "
             "controller's set_goal and run_controller then first call the numba-jitted helpers, so the first step "
             "pays a one-time compile and later steps reuse it. The orchestrator measured 5.2 s for the first step, "
             "1.4-1.7 s for later steps and 1.4-1.6 s for reset on 2026-11-28 (linux/arm64, loaded machine); those "
             "numbers are the orchestrator's measurement, not an upstream duration guarantee", source="upstream_code",
             ref=f"{ENV}:214-228"),
        Fact("setup.py declares python_requires >=3.8 and name libero", source="upstream_code", ref="setup.py:12-18"),
        Fact("The README installs the checkout with pip install -r requirements.txt and pip install -e .",
             source="vendor_doc", ref=f"{README}:31-32"),
        Fact("The README quick start loads the cream-cheese/basket task YAML with load_task and builds it with "
             "task.make_env()", source="vendor_doc", ref=f"{README}:39-40"),
        Fact("setup.py installs find_packages(where='libero') with package_dir and include_package_data=True but "
             "declares no package_data, and the commit has no MANIFEST.in, so a normal wheel carries the Python "
             "modules and not libero/libero/assets", source="upstream_code", ref=f"{SETUP}:11-18"),
        Fact("VABEnv resolves the arena scene XML under libero/libero/assets next to its own module (defined at "
             ":36-38, joined at :66-67)", source="upstream_code", ref=f"{ENV}:36-38"),
        Fact("VABEnv builds every task object from the registry with cls(name=spec.id)",
             source="upstream_code", ref=f"{ENV}:149-151"),
        Fact("HopeBaseObject opens its XML and meshes under assets/ relative to its own module file (:9, :16-20), "
             "and GoogleScannedObject does the same (google_scanned_objects.py:10, :20-24)", source="upstream_code",
             ref=f"{HOPE_OBJECTS}:9"),
        Fact("The VABEnv constructor exposes hard_reset with default True (:59) and forwards it to robosuite "
             "(:89-114)", source="upstream_code", ref=f"{ENV}:51-62"),
        Fact("VABEnv.reset keeps hard_reset=False callers correct: it pops the stateful predicate scratch instead "
             "of relying on the rebuild", source="upstream_code", ref=f"{ENV}:200-212"),
        Fact("The constructor sets initialization_noise=None, control_freq=20, use_camera_obs=True, "
             "has_offscreen_renderer=True and renderer='mujoco' (:54-56, :95-112)", source="upstream_code",
             ref=f"{ENV}:54-56"),
        Fact("The task YAML selects panda with OSC_POSE, and the README sizes every action with env.action_dim "
             "(README.md:46)", source="upstream_code", ref=f"{TASK_YAML}:4-7"),
        Fact("VABEnv loads the task's controller configuration with suite.load_controller_config(default_controller="
             "controller or task.robot.controller); the YAML selects OSC_POSE, whose robosuite 1.4.0 configuration "
             "(requirements.txt:1) normalizes each pose input to -1..1 and whose single-arm robot appends the "
             "gripper command", source="upstream_code", ref=f"{ENV}:74-75"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the observation, reward and tick stay readable")
    #: The fake's contract (spec 05-fidelity FID-002), not the sim backend's.  ``fake.py`` is a pure-Python
    #: placeholder that keeps a joint vector and moves it; it integrates no dynamics, so the honest level is F0.
    #: ``fidelity_by_backend["sim"]`` below is the real robosuite/MuJoCo environment's contract.
    fidelity = {
        "engine": "analytic:libero.vab.env/VABEnv fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "reset_required",
            "notes": "the reset input is the fake's initial-state index (the README calls the initial states seeds), "
                     "and the fake applies a deterministic placeholder offset, so one init index and one action "
                     "sequence repeat a fake trajectory; the fake exposes no random-number seed, so "
                     "cap.world.seed.v1 is not bound and no claim is made about the upstream physics",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake backend is not robosuite/MuJoCo: it keeps a placeholder joint vector, applies a "
            "first-order motion of it and resolves no contact, controller, actuator or free-joint dynamics; it "
            "never evaluates the YAML success predicate and always reports success False",
            "the fake returns 2 x 2 x 3 pixel frames per camera, while the real task YAMLs set camera_height 128 and "
            "camera_width 128 (README.md:93-94); the fake's proprio arrays use the documented lengths but Python "
            "floats instead of float32 numpy arrays",
            "the fake was never compared with the upstream environment: robosuite 1.4.0, MuJoCo, numpy and pyyaml "
            "were not installed where the gate ran",
            "the fake serves one single-arm stand-in with no task YAML loaded; the real environment is built by the "
            "sim backend from the README quick-start YAML, and VABBimanualEnv is not bound",
            "the fake's control step is a placeholder 50 ms; there is no wall-clock pacing (realtime_factor 0)",
            "rendering is not served as a capability: the fake produces placeholder images, and cap.world.* binds no "
            "render class and no artifact store",
            "snapshot and restore are not offered: the fake exposes no get_state/set_state",
            "no physical robot is modelled and nothing was validated against hardware",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  ``VABEnv`` is a robosuite ``SingleArmEnv``
    #: (env.py:15-17, :50) over MuJoCo; its constructor uses control_freq 20 (:56, :103), camera observations and
    #: offscreen rendering (:96-110), initialization_noise=None (:95), and reset applies the YAML initial state
    #: (:200-212).  The sim factory builds the README quick-start task (:39-40) with the constructor's own
    #: ``hard_reset=False`` (:59, :207-210).  The fake's F0 above is replaced by this F1 for the sim endpoint.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:libero.vab.env/VABEnv",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "reset_required",
                "notes": "the reset input is the initial-state index (README.md:42-43); VABEnv applies the matching "
                         "YAML pose to every object (env.py:189-198, :200-212) and the constructor sets "
                         "initialization_noise=None (env.py:95), so one init index and one action sequence repeat a "
                         "trajectory under MuJoCo's deterministic integration; the environment exposes no "
                         "random-number seed, so cap.world.seed.v1 is not bound",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: MuJoCo rigid-body dynamics with contacts through robosuite's SingleArmEnv (env.py:15-17, :50); "
                "actuator, contact and sensor parameters are robosuite's defaults, not F2/F3, and were never "
                "validated against a physical robot",
                "one tick is one VABEnv.step control step at control_freq 20 (env.py:56, :103), i.e. 50 ms; the "
                "physics substeps inside it use robosuite's simulation timestep, and there is no wall-clock pacing",
                "reset selects one of the YAML's fixed initial states and reapplies it (env.py:200-212); the sim "
                "factory passes the constructor's hard_reset=False (env.py:59, :207-210), so the compiled model and "
                "its OSMesa context are reused while the sim, robot, controllers and object poses are reset",
                "only the README quick-start task is served (README.md:39-40); the other 61 tasks and the "
                "VABBimanualEnv class are not bound by this package",
                "camera images are 128 x 128 x 3 as the task YAML sets (README.md:92-94) and are rendered offscreen "
                "with OSMesa; cap.world.* binds no render capability and there is no artifact store",
                "snapshot and restore are not offered: VABEnv exposes no get_state/set_state",
                "the sim backend was not compared with a recorded upstream trajectory; no bit-identical replay of a "
                "published run is claimed",
                "no physical robot is modelled and nothing was validated against hardware",
            ],
        },
    }

    def fidelity_for(self, backend: str | None = None) -> dict:
        """The contract of the selected backend: the fake's F0 above, the real simulator's F1 for ``sim``."""

        selected = self.backend if backend is None else backend
        contract = copy.deepcopy(dict(type(self).fidelity or {}))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, Mapping):
            contract.update(copy.deepcopy(dict(override)))
        return contract

    # -------------------------------------------------------------- lifecycle
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._observation = {"images": {}, "proprio": {}}
        self._language = ""
        self._tick = 0
        self._episode = 0
        self._init_index = 0
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        if self.backend == "sim":
            # Build on the loading thread that later closes the endpoint: the OSMesa context is created here, and
            # the constructor's hard_reset=False keeps every worker-thread reset on that same context.
            self.open()

    def setup(self) -> None:
        """Start a defined sim episode; the fake keeps its published lazy-start behaviour."""

        if self.backend != "sim":
            return
        self._store_observation(self.native.reset())
        self._language = str(self.native.language_instruction)
        self._tick = 0
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False

    def teardown(self) -> None:
        """Release the environment this driver opened; nothing is disconnected on an e-stop worker."""

        close = getattr(self.native, "close", None)
        if callable(close):
            close()

    # ------------------------------------------------------------------ state
    def _store_observation(self, observation) -> None:
        value = _plain(observation)
        self._observation = value if isinstance(value, dict) else {"value": value}

    def _observation_value(self) -> dict:
        return getattr(self, "_observation", {"images": {}, "proprio": {}})

    def _language_value(self) -> str:
        return str(getattr(self, "_language", ""))

    def _tick_value(self) -> int:
        return int(getattr(self, "_tick", 0))

    def _episode_value(self) -> int:
        return int(getattr(self, "_episode", 0))

    def _init_index_value(self) -> int:
        return int(getattr(self, "_init_index", 0))

    def _reward_value(self) -> float:
        return float(getattr(self, "_reward", 0.0))

    def _success_value(self) -> bool:
        return bool(getattr(self, "_success", False))

    def _completion_value(self) -> float:
        return float(getattr(self, "_completion_rate", 0.0))

    @read("observation", type="object",
          description="Latest filtered observation: camera frames under images and robot proprioception under proprio",
          properties={
              "images": Field("object", description="Camera name to a uint8 H x W x 3 frame (the fake returns a "
                                                    "compact placeholder frame)"),
              "proprio": Field("object", description="Robot proprioception: joint_pos, joint_vel, eef_pos, eef_quat "
                                                     "and gripper_qpos"),
          })
    def observation(self) -> dict:
        return self._observation_value()

    @read("reward", unit="1", description="Reward of the last step, as VABEnv.step returned it")
    def reward(self) -> float:
        return self._reward_value()

    @read("success", type="boolean", description="Success verdict of the last step, as info['success'] carried it")
    def success(self) -> bool:
        return self._success_value()

    @read("completion_rate", unit="1", description="Partial-credit completion rate of the last step, as info carried it")
    def completion_rate(self) -> float:
        return self._completion_value()

    @read("language", type="string", description="Language instruction of the configured task")
    def language(self) -> str:
        return self._language_value()

    @read("tick", type="integer", unit="1", description="Control steps applied since the last reset")
    def tick(self) -> int:
        return self._tick_value()

    @read("episode", type="integer", unit="1", description="Resets performed since the backend opened")
    def episode(self) -> int:
        return self._episode_value()

    @read("init_index", type="integer", unit="1", description="Initial-state index selected by the last reset")
    def init_index(self) -> int:
        return self._init_index_value()

    @read("action_dim", type="integer", unit="1", description="Control width of the configured robot")
    def action_dim(self) -> int:
        return int(self.native.action_dim)

    # ---------------------------------------------------------------- actions
    @action(cap="cap.world.step.v1",
            description="Apply the control vector once per tick through VABEnv.step and return the last transition",
            max_duration_ms=STEP_MAX_DURATION_MS,
            input={
                "ticks": Field("integer", unit="1",
                               description="Control steps to advance; the values are applied at every step"),
                "action": Field("object", description="The control vector, shaped like VABEnv.step's action",
                                properties={
                                    "values": Field(
                                        "array", items=Field("number", unit="1"), length=ACTION_DIM,
                                        description="Seven normalized values: OSC_POSE delta x, y, z, roll, pitch "
                                                    "and yaw, then the gripper command (env.py:282-283)",
                                        limit=Limit(min=-1.0, max=1.0, unit="1", source="upstream_code",
                                                    ref=f"{ENV}:74-75",
                                                    reason="the clone loads the task's OSC_POSE controller through "
                                                           "suite.load_controller_config (env.py:74-75); robosuite "
                                                           "1.4.0, pinned at requirements.txt:1, sets the OSC_POSE "
                                                           "input range to -1..1 and clips each value to it; the "
                                                           "single-arm robot appends the gripper command")),
                                }),
            })
    def step(self, ticks: int, action: dict) -> dict:
        values = action.get("values") if isinstance(action, dict) else None
        if not isinstance(values, (list, tuple)) or len(values) != ACTION_DIM:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be an array of {ACTION_DIM} numbers")
        try:
            vector = [float(item) for item in values]
        except (TypeError, ValueError) as exc:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               f"action.values must be a list of numbers: {exc}") from exc
        observation = self._observation_value()
        reward = self._reward_value()
        done = bool(getattr(self, "_done", False))
        for _ in range(int(ticks)):
            self.check_cancelled()
            observation, reward, done, info = self.native.step(vector)
            info = dict(info) if info else {}
            self._tick = self._tick_value() + 1
            self._store_observation(observation)
            self._reward = float(reward)
            self._done = bool(done)
            self._success = bool(info.get("success", False))
            self._language = str(info.get("language", self.native.language_instruction))
            self._completion_rate = float(info.get("completion_rate", 0.0))
        observation = self._observation_value()
        state_hash = canonical.digest({"observation": observation, "tick": self._tick_value(),
                                       "success": self._success_value()})
        return {
            "observation": observation,
            "reward": float(reward),
            "terminated": bool(done),
            "truncated": False,
            "tick": self._tick_value(),
            "state_hash": state_hash,
        }

    @action(cap="cap.world.reset.v1",
            description="Reset VABEnv to the task's initial state selected by the seed (the init index)",
            input={
                "seed": Field("integer", unit="1",
                              description="Index of the initial state, as reset(init_index=seed) reads it"),
            })
    def reset_world(self, seed: int) -> dict:
        index = int(seed)
        try:
            observation = self.native.reset(init_index=index)
        except IndexError as exc:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET", str(exc), native_code="IndexError") from exc
        self._store_observation(observation)
        self._tick = 0
        self._episode = self._episode_value() + 1
        self._init_index = index
        self._reward = 0.0
        self._success = False
        self._completion_rate = 0.0
        self._done = False
        self._language = str(self.native.language_instruction)
        return {"observation": self._observation_value(), "seed": index}
