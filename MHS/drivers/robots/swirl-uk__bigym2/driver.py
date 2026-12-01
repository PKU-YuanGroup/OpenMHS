"""OpenMHS driver for gh.swirl-uk/bigym2: the BiGym 2.0 G1 drawer task as a Gymnasium family driver.

The card names the family ``mujoco`` and the helper ``MujocoDriver``, but the card's confirmed entry symbol is
``bigym.loco.gym_adapter:GymnasiumEnv``, a ``gymnasium.Env`` view of the controller-in-the-loop ``bigym.loco``
environment.  A MuJoCo family driver would bind the raw model (qpos/qvel/ctrl), not this class's
reset/step/action_space/observation_space interface, so this package uses a ``GymnasiumDriver`` and serves the
``cap.world.step.v1``, ``cap.world.reset.v1`` and ``cap.world.seed.v1`` classes derived from the environment's
spaces.  See RESULT.json notes for the deviation from the card.

The package exposes one registered task of the card's entry classes, ``drawer_top_open`` (``DrawerTopOpenG1``). The
upstream adapter does not register an environment with ``gymnasium.make``: ``make_gym(task_name)`` builds
``GymnasiumEnv(make(task_name, ...))``, so ``env_id`` is not set.  The ``sim`` backend is ``.host:make_env``: the SDK
isolated simulator host imports the installed ``bigym.loco`` in its own child process and calls
``make_gym("drawer_top_open")`` with no overrides.  The host is used because the upstream constructor creates the MuJoCo
offscreen renderers and their GL contexts (``bigym/bigym_env.py:352-361``), which are driven on the thread that created
them; the host builds, resets, steps and closes the environment on one lane.  The fake backend stays in the endpoint
process and remains the package's own kinematic stand-in (fake.py).  ``sim.lock.json`` records the ``--backend sim``
gate run on the real upstream environment.

Every fact cites a line of the clone at the pinned commit f1b846216b3f985d8640e5703112980de05c0d22. OpenMHS citations
under ``MHS/`` use line numbers from ``origin/main`` at ``75188b9a``.  The class-level ``fidelity`` describes the fake
backend as deployed: kinematic (F0), with the documented gaps.  The sim backend publishes the real environment's F1
contract in ``fidelity_by_backend["sim"]``; its stop is the isolated host's built-in halt, which is not an upstream
function.  This package is model-authored and unreviewed; the acceptance gate checks the fake backend (evidence
``contract_checked``), and ``sim.lock.json`` records the gate run of the sim backend on the real upstream.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

ADAPTER = "bigym/loco/gym_adapter.py"
ENV = "bigym/loco/env.py"
CONFIG = "bigym/loco/config.py"
TASKS = "bigym/loco/tasks.py"
G1 = "bigym/robots/configs/g1.py"
MODEL = "bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml"
RENDERER = "bigym/bigym_env.py"
OFFICIAL = "docs/official_configuration.md"
FAQ = "docs/faq.md"

#: ``cap.world.step.v1`` execution budget (CORE-100).  A step issued before the first reset includes the official
#: 200-control-step warmup (``bigym/loco/env.py:333-369``, ``bigym/loco/lowerbody.py:204-234,441-443``); the bridge
#: runs that reset inside a step only when the command starts the first episode without a prior reset
#: (``MHS/sdk/src/mhs/bridge/gymnasium.py:3242-3258``).  The class bound is 5,000 ms
#: (``MHS/spec/capabilities.json:421-423``).  ``STEP_MAX_DURATION_MS`` is the binding's execution budget.  It is set
#: from ten times the longest measured end-to-end step, with a floor of ten times the 5,000 ms class bound.  It is not
#: a duration the upstream states and not a safety limit; it changes no physics, observation, reward or action.
#: ``cancellable=False`` matches the class constraint (``MHS/spec/capabilities.json:423``).
STEP_MAX_DURATION_MS = 70_000

#: Sim-host bounds are package choices, not upstream numbers.  ``GymnasiumEnv.reset`` accepts ``seed`` and ``options``
#: (``bigym/loco/gym_adapter.py:135-137``), so both are forwarded.  The environment publishes no pause or stop:
#: ``GymnasiumEnv.close`` closes the wrapped env (``bigym/loco/gym_adapter.py:262-264``), ``BiGym.close`` closes the
#: inner env (``bigym/loco/env.py:658-660``), and ``BiGymEnv.close`` closes its renderers
#: (``bigym/bigym_env.py:778-780``).  The sim stop is therefore the SDK host's built-in halt, not an upstream
#: function (``MHS/sdk/docs/sim-host.md``, "The built-in halt").  The bounds leave room for the MuJoCo model compile,
#: the official 200-step settle and camera frames; they are not measurements.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class BiGym2(GymnasiumDriver):
    """BiGym 2.0 ``drawer_top_open`` (G1 humanoid) behind the gymnasium bridge."""

    device_id = "bigym2-drawer-top-open"
    native = "bigym.loco.gym_adapter:GymnasiumEnv"
    backends = {"fake": ".fake:FakeGymnasiumEnv", "sim": ".host:make_env"}
    #: ``max_duration_ms`` is the binding's execution budget (CORE-100), not the class's 5 s default and not a safety
    #: limit.  The action stays non-cancellable because the class constraint is non-cancellable and the synchronous
    #: bridge cannot interrupt the reset that the first step performs.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    #: The sim backend runs in the SDK isolated simulator host; the fake backend stays in the endpoint process and
    #: keeps its software latch.  The bounds are this package's choices (the sim-host docs say so).
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 600.0, "reset_timeout_s": 600.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    display_name = "BiGym 2.0 DrawerTopOpenG1 (G1 humanoid manipulation)"
    vendor, model = "swirl-uk", "BiGym 2.0 / drawer_top_open"
    tags = ["bigym2", "humanoid", "manipulation", "mujoco", "simulation", "reinforcement-learning", "gymnasium"]
    facts = [
        Fact("GymnasiumEnv is the gymnasium.Env view of a bigym.loco controller-in-the-loop environment; the "
             "adapter owns no physics and reports everything from the wrapped environment",
             source="upstream_code", ref=f"{ADAPTER}:16-19"),
        Fact("make_gym(task_name) builds GymnasiumEnv(make(task_name, config, **overrides)); it does not call "
             "gymnasium.make", source="upstream_code", ref=f"{ADAPTER}:305-322"),
        Fact("bigym.loco.make_gym re-exports that factory and does not register a Gymnasium id",
             source="upstream_code", ref="bigym/loco/__init__.py:65-69"),
        Fact("The package init sets __version__ and does not call gymnasium.register",
             source="upstream_code", ref="bigym/__init__.py:3"),
        Fact("The envs package init is a docstring and does not register a Gymnasium id",
             source="upstream_code", ref="bigym/envs/__init__.py:1"),
        Fact("The getting-started guide builds a gymnasium environment with make_gym(task_name) and no gymnasium id",
             source="vendor_doc", ref="docs/getting_started.md:86-88"),
        Fact("GymnasiumEnv.__init__ takes the wrapped env and a render camera name; it sets render_mode to rgb_array "
             "and builds the Dict observation space and Box action space from the wrapped env's specs",
             source="upstream_code", ref=f"{ADAPTER}:84-112"),
        Fact("GymnasiumEnv.reset accepts keyword-only seed and options and forwards both to the wrapped env's reset",
             source="upstream_code", ref=f"{ADAPTER}:135-150"),
        Fact("BiGym.build_inner_env constructs the task environment and the lower-body controller",
             source="upstream_code", ref=f"{ENV}:662-712"),
        Fact("BiGymEnv's constructor creates one shared BiGymRenderer and one mujoco.Renderer per distinct "
             "resolution (the renderer initialization loop is at bigym/bigym_env.py:352-361)",
             source="upstream_code", ref=f"{RENDERER}:218-225"),
        Fact("BiGymEnv derives the true control substep count from the compiled model timestep",
             source="upstream_code", ref=f"{RENDERER}:174-187"),
        Fact("BiGymEnv.step calls _step_mujoco_simulation before returning; fast=True skips observation assembly but "
             "still steps MuJoCo", source="upstream_code", ref=f"{RENDERER}:683-711"),
        Fact("_step_mujoco_simulation applies the action and advances the remaining physics substeps with "
             "mj_step, then calls mj_forward", source="upstream_code", ref=f"{RENDERER}:721-753"),
        Fact("The controller default reset_warmup_steps is 200", source="upstream_code", ref=f"{CONFIG}:83-85"),
        Fact("BiGym.reset runs lowerbody.run_reset_warmup with the configured warmup steps",
             source="upstream_code", ref=f"{ENV}:353-365"),
        Fact("LowerBody.warmup_step calls inner_env.step(..., fast=True) and then mj_forward",
             source="upstream_code", ref="bigym/loco/lowerbody.py:216-234"),
        Fact("The official configuration table records a 50 Hz control rate, 0.02 s per control step, 20 physics "
             "substeps of 1 ms, and 200 control steps of reset warmup",
             source="vendor_doc", ref="docs/official_configuration.md:39-44"),
        Fact("The official action layout has 20 floats normalized to [-1, 1] and three 84x84 RGB cameras",
             source="vendor_doc", ref="docs/official_configuration.md:63-68"),
        Fact("The FAQ says a run without the 200-step reset warmup does not match the demonstrations and is not "
             "official", source="vendor_doc", ref="docs/faq.md:28-31"),
        Fact("GymnasiumEnv.close closes the wrapped env", source="upstream_code", ref=f"{ADAPTER}:262-264"),
        Fact("BiGym.close closes the inner BiGym environment", source="upstream_code", ref=f"{ENV}:658-660"),
        Fact("BiGymEnv.close closes the environment's renderers", source="upstream_code", ref=f"{RENDERER}:778-780"),
        Fact("The action space is a Box that copies the wrapped environment's low, high and shape",
             source="upstream_code", ref=f"{ADAPTER}:104-112"),
        Fact("step casts the action to float32, reshapes it to the action space and clips it into the action space "
             "before stepping the environment", source="upstream_code", ref=f"{ADAPTER}:160-164"),
        Fact("The observation space is a Dict with an rgb uint8 0..255 field and a state float32 field",
             source="upstream_code", ref=f"{ADAPTER}:91-102"),
        Fact("reset(seed=s) passes the seed to the wrapped environment; a reset without a seed draws one from the "
             "adapter's np_random", source="upstream_code", ref=f"{ADAPTER}:139-150"),
        Fact("A step returns terminated = last and discount == 0, and truncated = last and not terminated",
             source="upstream_code", ref=f"{ADAPTER}:166-170"),
        Fact("The observation returned by reset and step is a dict with rgb and state arrays",
             source="upstream_code", ref=f"{ADAPTER}:270-276"),
        Fact("The render metadata is render_fps = round(1 / control_step_seconds)",
             source="upstream_code", ref=f"{ADAPTER}:117-119"),
        Fact("The step info carries success, fell, event_progress and discount, and a terminal step adds "
             "termination and truncation_reason", source="upstream_code", ref=f"{ADAPTER}:278-293"),
        Fact("The default camera keys are head, right_wrist and left_wrist",
             source="upstream_code", ref=f"{CONFIG}:33"),
        Fact("The default state keys are proprioception, proprioception_grippers and proprioception_floating_base",
             source="upstream_code", ref=f"{CONFIG}:34-38"),
        Fact("The episode budget is in inner environment steps and one outer control step is demo_down_sample_rate "
             "inner steps; the default 10 is 50 Hz", source="upstream_code", ref=f"{CONFIG}:138-141"),
        Fact("The default camera shape is 84x84 and the default frame_stack is 1",
             source="upstream_code", ref=f"{CONFIG}:154-164"),
        Fact("The outer action dimension is the outer base slots plus the selected limb actuators plus the gripper "
             "count", source="upstream_code", ref=f"{ENV}:921-923"),
        Fact("The outer action space is Box(-1, 1) over the computed action dimension",
             source="upstream_code", ref=f"{ENV}:1004-1009"),
        Fact("The low-dim observation length is summed over the configured state keys and frame-stacked",
             source="upstream_code", ref=f"{ENV}:1011-1039"),
        Fact("The rgb observation space is uint8 0..255 with shape (num_cameras, 3 * frame_stack, H, W)",
             source="upstream_code", ref=f"{ENV}:1048-1056"),
        Fact("The task drawer_top_open is registered with DrawerTopOpenG1 and a 13500-step budget",
             source="upstream_code", ref=f"{TASKS}:158"),
        Fact("The default robot is the Unitree G1 with Dex1-1 parallel two-finger grippers",
             source="upstream_code", ref=f"{G1}:237-238"),
        Fact("The G1 MJCF is bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml with model name g1_29dof_with_dex1_1",
             source="upstream_code", ref=f"{MODEL}:1"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: Fidelity of the model as deployed (spec 05-fidelity): the fake backend is a kinematic stand-in, not a
    #: physics re-implementation, so the claim is F0.  The timestep is the upstream outer control step (50 Hz).
    fidelity = {
        "engine": "bigym2:gym_adapter (fake backend: kinematic stand-in for the MuJoCo bigym.loco environment)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) pins the fake's initial state and the fake advances it deterministically; the "
                     "upstream environment draws its episode seed from numpy and simulates with MuJoCo, so one "
                     "seed does not give the same trajectory on the fake and upstream",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic fake: the fake backend advances a placeholder state directly and models no rigid-body "
            "dynamics, contacts, actuators, sensors or noise; the upstream bigym.loco environment is a MuJoCo "
            "rigid-body simulation (bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:1) and was not run here",
            "the fake observation is a 3-channel 4x4 rgb placeholder plus a 12-value state; the upstream default "
            "rgb observation is 3 cameras x 3 channels x 84x84 uint8 and the state length is summed over the "
            "configured state keys (bigym/loco/config.py:33,154-156,164; bigym/loco/env.py:1011-1056)",
            "the fake action vector is 24 placeholder values; the upstream action length is computed from the "
            "robot's selected actuators and the controller (bigym/loco/env.py:921-923,1004-1009)",
            "no rendering: the fake implements no render() and returns no image",
            "no wall-clock pacing: realtime_factor 0 and ticks advance simulated time by timestep_ms only",
            "the fake was not compared with the upstream environment: the upstream package is not installed where "
            "the gate runs and package code never imports the clone",
            "snapshot and restore are not offered: the fake exposes no get_state/set_state",
        ],
    }
    #: Fidelity contract of the real upstream environment the ``sim`` backend opens (MHS-005 section 2.1).  Engine:
    #: MuJoCo 3.8.1 for the recorded build (``uv.lock:1258-1259``, ``pyproject.toml:38-40``, ``sim.lock.json``
    #: ``environment.resolved``), with the Unitree G1 and the frozen GR00T-WBC lower-body policy
    #: (``docs/official_configuration.md:34-35``).  F1: rigid-body dynamics with MuJoCo contacts
    #: (``bigym/bigym_env.py:738-753``, ``bigym/robots/configs/g1.py:437-450``).  Determinism: ``none``.
    #: ``GymnasiumEnv.reset(seed=...)`` forwards the episode seed (``bigym/loco/gym_adapter.py:135-150``), and
    #: ``BiGymEnv._update_seed`` seeds numpy before the drawer and robot-pose draws
    #: (``bigym/bigym_env.py:588-610``, ``bigym/envs/cupboards.py:133-150``); the SDK queues ``cap.world.seed.v1``
    #: for the next reset (``MHS/sdk/src/mhs/bridge/gymnasium.py:3606-3616``).  The controller restores its canonical
    #: state at every reset (``bigym/loco/config.py:86-88``), but the default per-camera renderer documents
    #: frame-to-frame nondeterminism (``bigym/bigym_env.py:493-505``) and the OpenMHS state hash includes the RGB
    #: observation (``MHS/sdk/src/mhs/bridge/gymnasium.py:3176-3185``), so no determinism is claimed.  One
    #: ``cap.world.step.v1`` tick is one 20 ms control call at 50 Hz and integrates twenty 1 ms MuJoCo substeps
    #: (``bigym/loco/env.py:205-231,692-701``, ``bigym/bigym_env.py:174-187,738-753``,
    #: ``bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:5``, ``MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3285``).
    #: ``BiGym.reset`` resets the physics and the controller and
    #: runs the settle sequence (``bigym/loco/env.py:333-369``).  The isolated-host binding exposes no OpenMHS
    #: snapshot or restore; upstream demonstration replay uses its own simulator and controller snapshots
    #: (``MHS/sdk/docs/sim-host.md:93-96``, ``bigym/loco/gym_adapter.py:295-302``, ``bigym/loco/env.py:827-850``,
    #: ``docs/determinism.md:15-18``).  The stop is the SDK isolated host's built-in halt, not an upstream function
    #: (``MHS/sdk/docs/sim-host.md``, "The built-in halt").
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 3.8.1:bigym2-drawer_top_open (Unitree G1 + GR00T-WBC lower body)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "notes": "reset(seed=...) seeds task initialization: GymnasiumEnv.reset forwards the episode seed "
                         "to BiGym.reset (bigym/loco/gym_adapter.py:135-150), and BiGymEnv seeds numpy before the "
                         "drawer and robot-pose draws (bigym/bigym_env.py:588-610, bigym/envs/cupboards.py:133-150). "
                         "cap.world.seed.v1 queues a seed for the next reset that omits an explicit seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3606-3616).  The default per-camera renderer "
                         "documents frame-to-frame nondeterminism (bigym/bigym_env.py:493-505) and the OpenMHS state "
                         "hash includes the RGB observation (MHS/sdk/src/mhs/bridge/gymnasium.py:3176-3185), so "
                         "repeating the seed and commands can still produce different RGB pixels, which can change "
                         "the OpenMHS state hash.  The simulator is lockstep and not wall-clock paced.",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The model uses MuJoCo Dex1 contact parameters and BiGym's configured joint PD gains and armature "
                "with the frozen GR00T-WBC controller. This binding provides no physical-contact or actuator "
                "validation (bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:248,256,323,331, "
                "bigym/robots/configs/g1.py:382-400,437-450, docs/official_configuration.md:34-35)",
                "One OpenMHS tick is one 20 ms control call at 50 Hz and integrates twenty 1 ms MuJoCo substeps "
                "(bigym/loco/env.py:205-231,692-701, bigym/bigym_env.py:174-187,738-753, "
                "bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:5, MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3285)",
                "the official reset runs 200 settle control steps before the agent engages "
                "(bigym/loco/env.py:353-365, bigym/loco/config.py:83-85, docs/official_configuration.md:44); the "
                "FAQ says reset_warmup_steps=0 does not match the demonstrations and is not official "
                "(docs/faq.md:28-31), so the warmup is not shortened",
                "Observations contain three 84x84 MuJoCo-rendered RGB views and direct simulator proprioception. "
                "This binding provides no physical-camera validation (bigym/loco/env.py:666-674, "
                "bigym/bigym_env.py:475-491,564-581)",
                "A step issued before the first reset includes the official 200-control-step warmup. The class bound "
                "is 5,000 ms. STEP_MAX_DURATION_MS is the binding's execution budget. It is set from ten times the "
                "longest measured end-to-end step, with a floor of ten times the 5,000 ms class bound "
                "(MHS/spec/capabilities.json:421-423, MHS/sdk/src/mhs/bridge/gymnasium.py:3242-3258, "
                "bigym/loco/env.py:333-369, bigym/loco/lowerbody.py:204-234,441-443)",
                "No wall-clock pacing. Reset advances the settle sequence, and each subsequent step command advances "
                "the requested control ticks (bigym/loco/env.py:205-231,353-369, bigym/bigym_env.py:738-753)",
                "This binding serves only drawer_top_open. The other 39 registered tasks and the VR and agent extras "
                "are outside its scope (host.py:24-28, bigym/loco/tasks.py:136-177, docs/installation.md:17-20)",
                "This isolated-host binding exposes no OpenMHS snapshot or restore. Upstream demonstration replay "
                "uses its own simulator and controller snapshots (MHS/sdk/docs/sim-host.md:93-96, "
                "bigym/loco/gym_adapter.py:295-302, bigym/loco/env.py:827-850, docs/determinism.md:15-18)",
                "the e-stop is the SDK isolated host's built-in halt (the host refuses to advance the simulation); "
                "it is not an upstream pause or stop function (MHS/sdk/docs/sim-host.md, \"The built-in halt\")",
            ],
        },
    }
