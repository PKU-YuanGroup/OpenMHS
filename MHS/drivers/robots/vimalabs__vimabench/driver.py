"""OpenMHS driver for gh.vimalabs/vimabench: VIMA-Bench, a PyBullet tabletop manipulation simulator.

Line numbers under `MHS/` refer to OpenMHS main at `9de2ec9e`.

VIMA-Bench is a legacy ``gym.Env`` (``vima_bench/env/base.py:25``) built by its own factory ``vima_bench.make``
(``vima_bench/__init__.py:14-53``); the clone registers no Gymnasium id.  This package serves it through the
Gymnasium family, whose ``cap.world.*`` bindings are derived from the environment's Dict observation and action
spaces.  The served task is the README's ``visual_manipulation`` (``README.md:33-37``,
``vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:27``), built with the task's configurable
``name`` prompt expressions (``simple_manipulation.py:35-36,66-76``) instead of the default ``image`` expressions.
That declared text-prompt configuration leaves the scene, objects, observations, action space, reward and
success/failure logic unchanged; it only changes how the prompt names the two placeholder objects.  The image branch
opens a temporary ``DIRECT`` client and requests ``ER_BULLET_HARDWARE_OPENGL``.  The name branch formats the object
name and adds its color when configured
(``vima_bench/tasks/components/placeholders/placeholder_obj.py:115-124,148-193``).

The real environment is built in the SDK's isolated simulator host (``isolated_process_v1``):
``backends["sim"]`` is ``.host:make_env``, which imports ``vima_bench`` and returns ``vima_bench.make(...)`` in the
child.  The host is required because several step-path PyBullet calls name no ``physicsClientId``, so they use the
process's default client: the suction constraint in ``Suction.__init__``
(``vima_bench/tasks/components/end_effectors.py:193-203``), ``Suction.detect_contact``
(``:325-347``) and ``activate`` (``:257-288``).  One environment per process is the construction the upstream
assumes.  The host's stop is its built-in halt: the host refuses to advance the simulation.  The SDK host supplies
the halt; that refusal is not an upstream function.  The native ``close()`` disconnects the PyBullet client
(``MHS/sdk/docs/sim-host.md:124-131``; ``vima_bench/env/base.py:221-222``).  The fake backend stays in the endpoint
process and keeps its software latch.

The upstream ``reset`` takes only ``workspace_only`` (``vima_bench/env/base.py:248``), so the hosted profile declares
``reset_kwargs`` empty: the bridge resets with no arguments and serves no ``cap.world.seed.v1`` binding, and the
fidelity contract makes no seed claim.  ``VIMAEnvBase.__init__`` seeds itself from the ``seed`` argument
(``base.py:147``) and ``make`` passes none (``vima_bench/__init__.py:42-49``).  The README reset is an explicit call
(``README.md:37``); when no reset was requested, the bridge performs its own reset before the first step.

``VIMAEnvBase.step`` ends the episode (its ``done`` value is true) when the pick-and-place primitive times out
(``base.py:420-424``) or the task reports success or failure (``base.py:452-455``), and the upstream leaves the next
reset to the caller.  With ``autoreset = True``, the bridge resets before the next native step after termination or
truncation, including between ticks of one command (``MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3452``); that is the
bridge's documented step configuration (``MHS/sdk/docs/bridges.md`` "Gymnasium and MuJoCo"), the environment itself
still ends the episode, and its ``done`` value, physics, observations, reward and action are unchanged.

``cap.world.step.v1`` declares ``STEP_MAX_DURATION_MS``, an execution budget of 105,590 ms: ten times the longest world
step, 10,559 ms, that the end-to-end check of 2026-12-01 measured through the public launcher (the baseline
one-tick command had exceeded the former 5,000 ms bound).  One control tick runs one pick-and-place primitive whose ``movej`` calls
each have a 5 s wall-clock timeout (``vima_bench/env/base.py:391-435,692-727``) and then renders the camera
observations (``base.py:660-673``).  The budget is the binding's execution budget, not a duration the upstream states
and not a safety limit; it changes no physics, observation, reward or action.  The binding stays non-cancellable
because the class constraint is non-cancellable.

The class-level ``fidelity`` describes the package fake: ``fake.py`` is a pure Python kinematic stand-in, so it is
F0.  ``fidelity_by_backend["sim"]`` describes the real PyBullet environment (F1).  This package is model-authored
and unreviewed; the fake backend is checked in this workspace and the sim backend is the orchestrator's execution.
"""

from __future__ import annotations

from mhs.driver import Action, Fact, GymnasiumDriver

BASE = "vima_bench/env/base.py"
TASK = "vima_bench/tasks/task_suite/base.py"
INIT = "vima_bench/__init__.py"
SIMPLE = "vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py"
PLACEHOLDER = "vima_bench/tasks/components/placeholders/placeholder_obj.py"
EFFECTOR = "vima_bench/tasks/components/end_effectors.py"
PRIMITIVES = "vima_bench/tasks/components/action_primitives.py"
PYBULLET_UTILS = "vima_bench/tasks/utils/pybullet_utils.py"
MISC = "vima_bench/tasks/utils/misc_utils.py"
PROMPT_RENDERER = "vima_bench/env/wrappers/prompt_renderer.py"
TASKS_INIT = "vima_bench/tasks/__init__.py"
TEXTURES = "vima_bench/tasks/components/encyclopedia/textures.py"
README = "README.md"
SETUP = "setup.py"

#: ``cap.world.step.v1`` execution budget (CORE-100): ten times the 10,559 ms longest world step of the end-to-end
#: check of 2026-12-01; the baseline one-tick command had exceeded the former 5,000 ms bound
#: (``MHS/spec/capabilities.json:421-423``).  It is not a duration the upstream
#: states and not a safety limit; it changes no physics, observation, reward or action.  One tick executes one
#: pick-and-place primitive whose ``movej`` calls each have a 5 s wall-clock timeout
#: (``vima_bench/env/base.py:391-435,692-727``) and then renders (``:660-673``).
STEP_MAX_DURATION_MS = 105_590

#: Sim-host bounds are package choices, not upstream numbers.  ``reset(workspace_only=False)`` is the native
#: signature (``vima_bench/env/base.py:248``), so ``reset_kwargs`` is empty.  The stop is the SDK host's built-in
#: halt, not an attribute of the environment: ``VIMAEnvBase`` publishes no pause and ``close`` only disconnects its
#: PyBullet client (``vima_bench/env/base.py:221-222``).  The bounds leave room for the import of torch and the
#: other module-scope libraries, a PyBullet DIRECT connection and the first scene load; they are not measurements.
#: ``step_timeout_s`` is above ``STEP_MAX_DURATION_MS`` so the host does not abandon a step the endpoint still owns.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class VIMAEnv(GymnasiumDriver):
    device_id = "vima-bench"
    native = "vima_bench.env.base:VIMAEnvBase"
    backends = {"fake": ".fake:FakeVIMAEnv", "sim": ".host:make_env"}
    #: The action space is a Dict of four Boxes defined at ``vima_bench/env/base.py:180-196``; the bridge derives the
    #: step limits from it and records this source for them.
    action_space_ref = f"{BASE}:180-196"
    #: ``VIMAEnvBase.step`` ends the episode on a primitive timeout (``vima_bench/env/base.py:420-424``) or on the
    #: task's success/failure (``base.py:452-455``) and leaves the reset to the caller.  With ``autoreset = True``,
    #: the bridge resets before the next native step after termination or truncation, including between ticks of one
    #: command (``MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3452``); the native ``done`` value, physics, observation,
    #: reward and action are unchanged.  The class-level declaration applies to both backends; on the fake it only
    #: adds that reset between episodes.
    autoreset = True
    #: Declaring the step action publishes ``long_running`` and ``max_duration_ms`` while the simulator family keeps
    #: the bridge-derived step input, including its required ``action``.  The action stays non-cancellable because the
    #: class constraint is non-cancellable and the synchronous bridge cannot interrupt a native step.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    #: The sim profile uses the SDK's built-in halt.  The fake backend stays in the endpoint process and keeps its
    #: software latch.  The per-call bounds are this package's choices; ``step_timeout_s`` covers the declared step
    #: budget and ``reset_timeout_s`` the native reset that loads and renders the scene.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 120.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 120.0},
    }
    display_name = "VIMA-Bench visual_manipulation, text-prompt variant (PyBullet)"
    vendor, model = "vimalabs", "VIMA-Bench"
    tags = ["vima", "robot-manipulation", "pybullet", "tabletop", "multimodal-prompt", "reinforcement-learning",
            "simulation", "gym"]
    facts = [
        Fact("With record_gui=False and render_prompt=False, vima_bench.make returns VIMAEnvBase directly",
             source="upstream_code", ref=f"{INIT}:23-53"),
        Fact("vima_bench.make requires a task_name and forwards task_name and task_kwargs to VIMAEnvBase",
             source="upstream_code", ref=f"{INIT}:14-50"),
        Fact("VIMAEnvBase is a gym.Env subclass", source="upstream_code", ref=f"{BASE}:25"),
        Fact("The README calls the interface Gym-style and shows make(task_name=...), env.reset()",
             source="vendor_doc", ref=f"{README}:30-40"),
        Fact("The README installs the checkout with pip install -e .", source="vendor_doc", ref=f"{README}:24-27"),
        Fact("The README builds make(task_name=\"visual_manipulation\") and then calls env.reset()",
             source="vendor_doc", ref=f"{README}:33-37"),
        Fact("SimpleManipulation.task_name is visual_manipulation", source="upstream_code", ref=f"{SIMPLE}:27"),
        Fact("SimpleManipulation accepts dragged_obj_express_types and base_obj_express_types of image or name and "
             "passes them into each placeholder expression", source="upstream_code", ref=f"{SIMPLE}:35-76"),
        Fact("PlaceholderObj.get_expression for the image expression opens a temporary DIRECT client and requests "
             "ER_BULLET_HARDWARE_OPENGL; the name branch formats the object name and adds its color when configured",
             source="upstream_code", ref=f"{PLACEHOLDER}:115-193"),
        Fact("VIMAEnvBase computes assets_root from its own package directory and asserts that it exists",
             source="upstream_code", ref=f"{BASE}:42-45"),
        Fact("connect_pybullet_hook uses p.DIRECT unless display_debug_window is true", source="upstream_code",
             ref=f"{BASE}:156-157"),
        Fact("VIMAEnvBase loads the fileIOPlugin from the PyBullet client it opened", source="upstream_code",
             ref=f"{BASE}:116-125"),
        Fact("VIMAEnvBase seeds itself with np.random.default_rng(seed) from its constructor argument",
             source="upstream_code", ref=f"{BASE}:147"),
        Fact("vima_bench.make passes seed=None to VIMAEnvBase by default", source="upstream_code",
             ref=f"{INIT}:42-49"),
        Fact("VIMA-Bench is a PyBullet simulation of a UR5 workspace: reset loads the plane, workspace and UR5 URDFs "
             "and sets gravity to -9.8 m/s^2", source="upstream_code", ref=f"{BASE}:248-287"),
        Fact("The constructor defaults are hz=240 and max_sim_steps_to_static=1000", source="upstream_code",
             ref=f"{BASE}:36-37"),
        Fact("VIMAEnvBase sets p.setTimeStep(1.0 / hz), the physics integration step", source="upstream_code",
             ref=f"{BASE}:131"),
        Fact("reset(workspace_only=False) takes only the workspace_only keyword", source="upstream_code",
             ref=f"{BASE}:248"),
        Fact("A tick requests one pick-and-place primitive. On a non-timeout return, the settle loop makes zero to "
             "1,002 additional physics calls at the default threshold of 1,000. The control period varies. The "
             "physics step is 1/240 s, about 4.167 ms", source="upstream_code",
             ref=f"{BASE}:36-727"),
        Fact("The action space is a Dict of four Boxes: pose0_position and pose1_position are [0.25, -0.5] to "
             "[0.75, 0.50], and pose0_rotation and pose1_rotation are -1.0 to 1.0 with four elements",
             source="upstream_code", ref=f"{BASE}:180-196"),
        Fact("step reads the four action keys pose0_position, pose0_rotation, pose1_position and pose1_rotation",
             source="upstream_code", ref=f"{BASE}:402-408"),
        Fact("step returns the legacy four-tuple (obs, reward, done, info)", source="upstream_code",
             ref=f"{BASE}:455"),
        Fact("The reward is always 0 in VIMA-Bench", source="upstream_code", ref=f"{BASE}:437-438"),
        Fact("done is the task's success or failure flag", source="upstream_code", ref=f"{BASE}:452-455"),
        Fact("A primitive timeout returns done=True before the settle loop and normal goal-update path. The returned "
             "info still checks task success", source="upstream_code", ref=f"{BASE}:420-682"),
        Fact("The info dict carries the prompt, success and failure", source="upstream_code",
             ref=f"{BASE}:675-682"),
        Fact("The default observation modalities are rgb and segm, each a Dict over the camera views, plus an "
             "ee Discrete(2) indicator", source="upstream_code", ref=f"{BASE}:60-111"),
        Fact("A task's default observation image size is (128, 256) and its default views are front and top",
             source="upstream_code", ref=f"{TASK}:56-114"),
        Fact("The observations are rendered per view; ee is 0 for the Suction end effector and 1 for Spatula",
             source="upstream_code", ref=f"{BASE}:660-673"),
        Fact("render_camera calls p.getCameraImage with renderer p.ER_BULLET_HARDWARE_OPENGL",
             source="upstream_code", ref=f"{BASE}:622-630"),
        Fact("reset reloads the scene, resets the task, generates the prompt and returns the first observation",
             source="upstream_code", ref=f"{BASE}:248-389"),
        Fact("reset ends by calling step() with no action and returns its observation", source="upstream_code",
             ref=f"{BASE}:387-389"),
        Fact("reset generates the prompt with Task.generate_prompt, which returns the prompt string and an assets "
             "dict", source="upstream_code", ref=f"{BASE}:330"),
        Fact("The text expressions fill the prompt but leave the prompt-assets map empty", source="upstream_code",
             ref=f"{TASK}:454-474"),
        Fact("seed creates a numpy default_rng, stores the seed and seeds the task generator", source="upstream_code",
             ref=f"{BASE}:224-229"),
        Fact("Task.set_seed creates the task's numpy default_rng and stores the seed", source="upstream_code",
             ref=f"{TASK}:141-143"),
        Fact("reset can draw temporary URDF file names for templated URDFs from Python's global random through "
             "fill_template, which VIMAEnvBase.seed does not set", source="upstream_code",
             ref=f"{PYBULLET_UTILS}:27-132"),
        Fact("The Suction constructor creates a fixed constraint and then changes it without a physicsClientId, so "
             "those calls use the process's default PyBullet client", source="upstream_code",
             ref=f"{EFFECTOR}:193-203"),
        Fact("Suction.activate reads contacts and creates the object constraint without a physicsClientId",
             source="upstream_code", ref=f"{EFFECTOR}:257-288"),
        Fact("movej stops after a 5 second wall-clock timeout, and movep calls it after solving IK",
             source="upstream_code", ref=f"{BASE}:692-727"),
        Fact("The pick-and-place primitive calls movep several times: a pre-pick move, a descent loop until "
             "contact, a post-pick move, a place descent loop and a post-place move",
             source="upstream_code", ref=f"{PRIMITIVES}:183-241"),
        Fact("close disconnects the PyBullet client", source="upstream_code", ref=f"{BASE}:221-222"),
        Fact("The package imports cv2, kornia, matplotlib.pyplot, torch and transforms3d at module scope",
             source="upstream_code", ref=f"{MISC}:2-9"),
        Fact("PromptRenderer imports einops.rearrange at module scope", source="upstream_code",
             ref=f"{PROMPT_RENDERER}:8"),
        Fact("The package imports PromptRenderer at package import", source="upstream_code", ref=f"{INIT}:6"),
        Fact("tasks/__init__.py imports importlib_resources and OmegaConf and loads the partition yaml through "
             "importlib_resources.files used as a context manager", source="upstream_code",
             ref=f"{TASKS_INIT}:3-75"),
        Fact("_texture_fpath uses importlib_resources.files as a context manager", source="upstream_code",
             ref=f"{TEXTURES}:15"),
        Fact("setup.py imports pkg_resources and parses requirements.txt", source="upstream_code",
             ref=f"{SETUP}:3-22"),
        Fact("find_packages is called with the include strings vima_bench.* and vimasim.*, and include_package_data "
             "is set with no package_data map", source="upstream_code", ref=f"{SETUP}:41-45"),
        Fact("The install requirements are pybullet and gym==0.21.0", source="vendor_doc",
             ref="requirements.txt:1-2"),
    ]
    safe_state = ("On the sim backend the SDK simulation host refuses to advance the simulation; that refusal is "
                  "not an upstream function. No step or reset reaches the environment until mhs.safety.reset, and "
                  "the simulated state stays readable. The fake backend is not hosted, so its e-stop is the runtime "
                  "software latch.")
    #: The fidelity contract of the default (fake) backend.  ``fake.py`` is a pure Python kinematic stand-in for the
    #: environment interface; it integrates no PyBullet dynamics, so it is F0.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:vima_bench/fake.py:FakeVIMAEnv",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds a Python random.Random in seed(seed) and repeats its placeholder trajectory; "
                     "it is not the upstream PyBullet model",
        },
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake is a pure Python kinematic stand-in; it models no rigid-body dynamics, contacts, UR5 "
            "joints, suction, task success/failure or PyBullet physics",
            "the fake observation arrays are 3 x 2 x 2 rgb and 2 x 2 segm placeholders for the front and top views; "
            "the real arrays are 3 x 128 x 256 and 128 x 256 by the task defaults "
            "(vima_bench/tasks/task_suite/base.py:56-57,67)",
            "timestep_ms is the upstream PyBullet physics step 1/hz with the hz=240 default "
            "(vima_bench/env/base.py:36,131); the fake does not integrate a physics timestep, so one fake tick "
            "updates placeholder state and observations without integrating physics",
            "the fake draws with Python's random.Random while the upstream reset and task code also use numpy "
            "generators (vima_bench/env/base.py:224-229, vima_bench/tasks/task_suite/base.py:141-143,560-599); the "
            "fake was never compared with the upstream PyBullet environment",
            "no wall-clock pacing (realtime_factor 0); the fake does not model the physics settle loop",
            "the fake offers no MHS checkpoint or restore and no separate render capability",
            "autoreset is enabled as a bridge configuration: after terminated or truncated the next step calls the "
            "fake's reset() and starts a new episode; the fake's own done value and rule are unchanged, and this "
            "does not change its physics, observation, reward or action",
            "prompt_assets (the images the prompt refers to) is not exposed; the prompt string is readable through "
            "the world state after a step",
        ],
    }
    #: The sim backend serves the real PyBullet environment through ``.host:make_env``; its contract is selected by
    #: ``fidelity_by_backend``.  The class-level contract above stays the default fake's.  The deployed engine is
    #: PyBullet 3.2.5 (``sim.lock.json:70``).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.5:vima_bench/VIMAEnvBase",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The hosted reset has no seed parameter. The factory uses seed=None, and this binding makes "
                         "no replay-equality claim (vima_bench/__init__.py:14-23,42-49; "
                         "vima_bench/env/base.py:224-229,248).",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The deployed model uses joint position targets and fixed-constraint suction "
                "(vima_bench/tasks/components/end_effectors.py:257-288). The front and top "
                "cameras publish rendered RGB and segmentation, with camera noise disabled "
                "(vima_bench/env/base.py:61-67,632-673,710-717; "
                "vima_bench/tasks/components/cameras.py:33-35,56-74)",
                "A tick requests one pick-and-place primitive. On a non-timeout return, the settle loop makes zero "
                "to 1,002 additional physics calls at the default threshold of 1,000. The control period varies. "
                "The physics step is 1/240 s, about 4.167 ms "
                "(vima_bench/env/base.py:36-37,131,401-435,581-583,692-727)",
                "the binding's execution budget is 105,590 ms (STEP_MAX_DURATION_MS in this driver), ten times the "
                "10,559 ms longest world step of the end-to-end check of 2026-12-01; the baseline one-tick command "
                "had exceeded the former 5,000 ms bound. It is the binding's execution budget, not a duration "
                "the upstream states and not a safety limit, and it changes no physics, observation, reward or "
                "action",
                "With autoreset=True, the bridge resets before the next native step after termination or "
                "truncation, including between ticks of one command "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3452); VIMAEnvBase sets done on a primitive timeout or "
                "on task success/failure and leaves the reset to the caller "
                "(vima_bench/env/base.py:248-389,420-424,452-455); the native done value, physics, observation, "
                "reward and action are unchanged",
                "no seed control: the hosted reset takes no seed (vima_bench/env/base.py:248) and the factory "
                "constructs the environment with its default seed None (vima_bench/__init__.py:21,42-49); reset can draw temporary URDF file names for templated URDFs "
                "from Python's global random (vima_bench/tasks/task_suite/base.py:162-190; "
                "vima_bench/tasks/utils/pybullet_utils.py:27-37,117-132), so replay equality is not claimed",
                "the served task uses the declared text-prompt variant: the name expressions replace the image "
                "placeholders and leave prompt_assets empty "
                "(vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:35-36,66-76; "
                "vima_bench/tasks/task_suite/base.py:454-474); the scene, objects, observations, action space and "
                "task logic are unchanged",
                "render_camera requests ER_BULLET_HARDWARE_OPENGL on the DIRECT client (vima_bench/env/base.py:"
                "156-157,622-630); the actual renderer used by the acceptance run is not identified, and the "
                "observations are published as observation data (the bridge publishes recognised uint8 frames as "
                "descriptors; MHS/sdk/docs/sim-host.md:120-122)",
                "If no explicit reset precedes the first step, the bridge resets first and that command includes "
                "the scene-load and reset-render cost "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3428,3804-3821; vima_bench/env/base.py:387-389)",
                "The isolated-process profile exposes no MHS checkpoint or restore. Its built-in halt refuses new "
                "step and reset calls (close stays accepted) and confirms once any in-flight call returns "
                "(MHS/sdk/docs/sim-host.md:118-119,124-131)",
                "No wall-clock pacing. Physics advances during commanded steps and may also advance during reset "
                "(vima_bench/env/base.py:387-389,425-435,581-583)",
            ],
        },
    }
