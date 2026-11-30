"""OpenMHS driver for gh.ian-chuang/manipulator-mujoco: the Aubo i5 + AG95 Gymnasium environment.

The card lists two Gymnasium entry symbols (``manipulator_mujoco.envs:AuboI5Env`` and
``manipulator_mujoco.envs:UR5eEnv``).  This package serves the first, ``AuboI5Env``, because the card's model
entries are the AG95 assets and this environment is the one that composes the Aubo i5 arm with the AG95 gripper
(``manipulator_mujoco/envs/aubo_i5_env.py:44-51``).  ``UR5eEnv`` is named in ``facts.md`` and was not implemented
(one device per package).

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives
``cap.world.step.v1`` (``{ticks, action}`` with ``action.values`` bounded by the environment's action space),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment's spaces
and methods.  The device is a simulation (``mode = "simulated"``) with no hardware backend.  The risk stays R1,
above the card's R0 floor.  ``AuboI5Env`` has no pause or stop: ``close`` only closes a viewer
(``manipulator_mujoco/envs/aubo_i5_env.py:173-178``) and ``step`` always runs the operational-space controller and
one physics step (``manipulator_mujoco/envs/aubo_i5_env.py:111-121``).  The sim backend runs in the SDK isolated
simulator host (``isolated_process_v1``).  Its e-stop is that host's built-in halt: the host refuses to advance
the simulation, and the read-back is true only after in-flight work settles.  That refusal is not an upstream
function (``MHS/sdk/docs/sim-host.md:26-42,100-106``).  The fake backend is not hosted.  Its e-stop is the
runtime software latch (native null), the stop contract published before the sim host was added.

The upstream environment imports ``mujoco``, ``dm_control``, ``numpy`` and ``gymnasium``
(``requirements.txt:1-4``).  The ``fake`` backend is this package's pure Python stand-in (``fake.py``) for the
upstream class: it mirrors the public ``reset``, ``step``, ``render`` and ``close`` methods and the two spaces,
keeps a tick counter and returns the same all-zero observation that ``_get_obs`` returns.  It integrates no
rigid-body, contact, tendon or actuator dynamics, so its fidelity contract is F0.  The ``sim`` backend is
``.host:make_env``, which the host imports in the child: that factory imports ``manipulator_mujoco`` (the import
runs the two ``register(...)`` calls at ``manipulator_mujoco/__init__.py:4-18``) and returns
``gymnasium.make(env_id)``.  ``fidelity_by_backend["sim"]`` publishes the real MuJoCo contract (F1) instead of the
fake's F0 contract.

The environment loads its MJCF models relative to the installed modules
(``manipulator_mujoco/robots/aubo_i5.py:4-7``, ``manipulator_mujoco/robots/ag95.py:4-7``) with
``dm_control.mjcf.from_path`` (``manipulator_mujoco/robots/arm.py:9``, ``manipulator_mujoco/robots/gripper.py:5``).
``setup.py:1-11`` installs ``find_packages()`` and declares no package data, so a non-editable wheel omits
``manipulator_mujoco/assets``; the README's own install is ``pip install -e .`` (``README.md:37-40``), which keeps
the pinned tree next to that code.  The sim stack is pinned to the releases the clone's API needs:
``mujoco==3.1.6`` (the clone calls
``mjlib.mj_fullM(model, M, data.qM)`` at ``manipulator_mujoco/utils/mujoco_utils.py:17-19``, which needs the
pre-3.10 signature and ``mjData.qM``), ``dm-control==1.0.20`` (the MJCF wrapper whose field table is the MuJoCo
3.1.6 one), ``gymnasium==1.4.0``, ``numpy==1.26.4`` and ``glfw==2.11.0`` (``manipulator_mujoco/envs/aubo_i5_env.py:4``
imports ``mujoco.viewer``).

Every Fact cites a line of the clone at commit f2d7d776a74034387e825dec6a13a91b1e1f493e.  This package is
model-authored and unreviewed: the fake backend is checked in this workspace and the sim backend is the
orchestrator's execution.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "manipulator_mujoco/envs/aubo_i5_env.py"
INIT = "manipulator_mujoco/__init__.py"
ARENA = "manipulator_mujoco/arenas/standard.py"
AUBO = "manipulator_mujoco/assets/robots/aubo_i5/aubo_i5.xml"
AG95 = "manipulator_mujoco/assets/robots/ag95/ag95.xml"
AG95_SCENE = "manipulator_mujoco/assets/robots/ag95/scene.xml"
OSC = "manipulator_mujoco/controllers/operational_space_controller.py"
EFFORT = "manipulator_mujoco/controllers/joint_effort_controller.py"
UTILS = "manipulator_mujoco/utils/mujoco_utils.py"
AUBO_I5_PY = "manipulator_mujoco/robots/aubo_i5.py"
AG95_PY = "manipulator_mujoco/robots/ag95.py"
ARM = "manipulator_mujoco/robots/arm.py"
GRIPPER = "manipulator_mujoco/robots/gripper.py"
README = "README.md"
SETUP = "setup.py"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset(seed, options)`` is the native signature
#: (manipulator_mujoco/envs/aubo_i5_env.py:96).  The sim stop is the SDK host's built-in halt, not an attribute of
#: the environment: AuboI5Env has no pause, and close only closes a viewer
#: (manipulator_mujoco/envs/aubo_i5_env.py:173-178; MHS/sdk/docs/sim-host.md:26-42,100-106).  The fake backend is
#: not hosted and keeps the software latch.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class AuboI5(GymnasiumDriver):
    device_id = "aubo_i5"
    env_id = "manipulator_mujoco/AuboI5Env-v0"
    #: The id is registered only by the module-level register(...) calls in the package __init__
    #: (manipulator_mujoco/__init__.py:2,4-10).  The sim factory imports that module before gymnasium.make.
    env_module = "manipulator_mujoco"
    native = "manipulator_mujoco.envs:AuboI5Env"
    backends = {"fake": ".fake:FakeAuboI5Env", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  They leave room for a MuJoCo and dm_control start and one OSC step.
    #: reset_timeout_s of 120 s bounds completion of the existing physics reset and the arm and mocap placement:
    #: the constructor builds the physics (manipulator_mujoco/envs/aubo_i5_env.py:67) and reset uses that object's
    #: reset context (manipulator_mujoco/envs/aubo_i5_env.py:96-109).  The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    #: No ``action_space_ref``.  The stock family applies one ref to every backend.  The served fake
    #: limit stays main's projection: no source, the fake backend's action space, bounds ±0.1.  The
    #: upstream Box (low=-0.1, high=0.1, shape=(6,), float64) is cited as upstream_code by the Fact
    #: at ENV:27-29 and by the sim gap below.
    risk = "R1"
    display_name = "manipulator-mujoco Aubo i5 + AG95 (Gymnasium)"
    vendor, model = "ian-chuang", "Aubo i5 with AG95 gripper in MuJoCo"
    tags = ["aubo-i5", "ag95", "manipulation", "mujoco", "gymnasium", "simulation", "reinforcement-learning"]
    facts = [
        Fact("AuboI5Env is declared as a gymnasium.Env subclass", source="upstream_code", ref=f"{ENV}:13"),
        Fact("AuboI5Env is registered as manipulator_mujoco/AuboI5Env-v0 with entry point "
             "manipulator_mujoco.envs:AuboI5Env", source="upstream_code", ref=f"{INIT}:4-10"),
        Fact("Importing manipulator_mujoco runs the module-level register(...) calls that create both environment "
             "ids; the module imports gymnasium's register and makes the two registration calls", source="upstream_code",
             ref=f"{INIT}:1-18"),
        Fact("The second environment of the package is registered as manipulator_mujoco/UR5eEnv-v0 with entry "
             "point manipulator_mujoco.envs:UR5eEnv", source="upstream_code", ref=f"{INIT}:12-18"),
        Fact("The README installs the repository in editable mode with pip install -e .", source="vendor_doc",
             ref=f"{README}:37-40"),
        Fact("setup.py installs find_packages() and declares no package_data or include_package_data",
             source="upstream_code", ref=f"{SETUP}:1-11"),
        Fact("AuboI5 builds its model path from the directory of its own module and ../assets/robots/aubo_i5/"
             "aubo_i5.xml", source="upstream_code", ref=f"{AUBO_I5_PY}:4-7"),
        Fact("AG95 builds its model path from the directory of its own module and ../assets/robots/ag95/ag95.xml",
             source="upstream_code", ref=f"{AG95_PY}:4-7"),
        Fact("Arm reads that model with dm_control.mjcf.from_path", source="upstream_code", ref=f"{ARM}:9"),
        Fact("Gripper reads that model with dm_control.mjcf.from_path", source="upstream_code", ref=f"{GRIPPER}:5"),
        Fact("The environment module imports mujoco.viewer at module scope, whose module body imports glfw",
             source="upstream_code", ref=f"{ENV}:4"),
        Fact("The observation space is a Box of shape (6,) with -inf and +inf float64 bounds", source="upstream_code",
             ref=f"{ENV}:22-24"),
        Fact("The action space is a Box of shape (6,) with every element bounded by -0.1 and 0.1 (float64)",
             source="upstream_code", ref=f"{ENV}:27-29"),
        Fact("The environment builds a StandardArena, a mocap Target, an AuboI5 arm, an AG95 gripper attached to the "
             "arm and a box with 0.02 m half-extents attached as a free body, then creates the physics",
             source="upstream_code", ref=f"{ENV}:39-67"),
        Fact("The environment builds its physics from the assembled MJCF model with "
             "dm_control.mjcf.Physics.from_mjcf_model", source="upstream_code", ref=f"{ENV}:67"),
        Fact("AuboI5Env hands the OSC min_effort -150.0, max_effort 150.0, kp 300, ko 300, kv 30, vmax_xyz 1.0 and "
             "vmax_abg 2.0", source="upstream_code", ref=f"{ENV}:70-81"),
        Fact("OperationalSpaceController.run calls get_fullM for the controlled degrees of freedom before the "
             "task-space command", source="upstream_code", ref=f"{OSC}:67-72"),
        Fact("get_fullM allocates the dense joint-space inertia and fills it with "
             "mjlib.mj_fullM(model, M, data.qM)", source="upstream_code", ref=f"{UTILS}:17-19"),
        Fact("The operational-space controller computes the task-space command and adds gravity compensation before "
             "passing the joint effort to the effort controller", source="upstream_code", ref=f"{OSC}:91-103"),
        Fact("The joint effort controller clips every commanded effort to [min_effort, max_effort] and writes it to "
             "the joints' qfrc_applied", source="upstream_code", ref=f"{EFFORT}:28-32"),
        Fact("The arena sets the physics timestep to 0.002 s on the MJCF option", source="upstream_code",
             ref=f"{ARENA}:10"),
        Fact("The environment stores the physics model's opt.timestep as its own step interval", source="upstream_code",
             ref=f"{ENV}:84"),
        Fact("The Aubo i5 model bounds each of its six joints to -3.04 to 3.04 rad", source="upstream_code",
             ref=f"{AUBO}:60-101"),
        Fact("The AG95 model gives its joints and the fingers actuator a joint range and ctrlrange of 0 to 0.943 and "
             "a forcerange of -5 to 5", source="upstream_code", ref=f"{AG95}:6-13"),
        Fact("The AG95 fingers_actuator is a general actuator driven by the split tendon of the two outer knuckle "
             "joints", source="upstream_code", ref=f"{AG95}:132-148"),
        Fact("The ag95/scene.xml file includes ag95.xml and adds a free box with 0.015 m half-extents tied to an "
             "anchor by a spatial tendon limited to 0 to 0.02 m", source="upstream_code",
             ref=f"{AG95_SCENE}:6-40"),
        Fact("reset(seed, options) calls super().reset(seed=seed), sets the six arm joints to the qpos "
             "[0, 0, 1.5707, 0, 1.5707, 0], places the mocap target at [0.5, 0, 0.04] with quaternion [0, 0, 0, 1] "
             "and returns the observation and the info dict from _get_info()", source="upstream_code",
             ref=f"{ENV}:96-109"),
        Fact("_get_obs returns np.zeros(6) and _get_info returns an empty dict", source="upstream_code",
             ref=f"{ENV}:88-94"),
        Fact("step(action) does not read its action argument: it takes the current mocap target pose, runs the OSC "
             "toward it and steps the physics once", source="upstream_code", ref=f"{ENV}:111-121"),
        Fact("step returns the observation, reward 0, terminated False, truncated False and the info dict",
             source="upstream_code", ref=f"{ENV}:127-133"),
        Fact("Neither registered environment id sets max_episode_steps; the two register calls pass only id and "
             "entry_point and both max_episode_steps lines are commented out", source="upstream_code",
             ref=f"{INIT}:4-18"),
        Fact("render returns physics.render() when render_mode is rgb_array, and close closes the viewer if one was "
             "launched", source="upstream_code", ref=f"{ENV}:135-178"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The real MuJoCo
    #: environment the sim backend opens is F1 with rigid-body dynamics; its contract is published separately in
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "gymnasium:manipulator_mujoco/AuboI5Env-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed=...) and cap.world.seed.v1 accept a non-negative seed and the bridge records it; "
                     "the fake is deterministic (the observation is the constant zeros(6) the upstream _get_obs "
                     "returns) and no random draw changes it, so two runs with the same seed and commands repeat",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a pure Python stand-in for the MuJoCo environment: it mirrors the public env API "
            "and the two spaces, keeps a tick counter and returns the observation the upstream _get_obs returns; "
            "it integrates no rigid-body, contact, tendon or actuator dynamics and does not run the OSC",
            "the upstream step ignores its action argument, so the published action space changes no modelled "
            "state in this build; the bridge still enforces every action bound before calling the environment",
            "the observation is the constant zeros(6) of _get_obs, so joint positions, velocities, contacts, "
            "render frames and the mocap pose are not published; the observation space is unbounded (-inf/+inf)",
            "no wall-clock pacing: realtime_factor 0, the 2 ms timestep is the upstream arena setting and the fake "
            "does not integrate simulated time, only the bridge tick count advances",
            "no rendering: the upstream rgb_array path calls physics.render(), the fake renders nothing",
            "the fake was never compared with the upstream environment: the sim backend builds the real environment "
            "with gymnasium.make inside the SDK host and publishes its own contract in fidelity_by_backend['sim']",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state pair",
            "no physical Aubo i5 or AG95 is modelled and nothing was validated against hardware",
            "the fake is not hosted in the isolated simulator process; its e-stop is the runtime software latch "
            "(native null). AuboI5Env has no pause (close only closes a viewer, "
            "manipulator_mujoco/envs/aubo_i5_env.py:173-178)",
        ],
    }
    #: The fidelity contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  F1: rigid-body dynamics with contacts.  The recorded deployment is MuJoCo 3.1.6 and dm_control
    #: 1.0.20 (sim.lock.json:32-33,44,56).  requirements.txt:1-4 names those libraries without versions.
    #: Physics is built at manipulator_mujoco/envs/aubo_i5_env.py:67 and stepped at :121.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 3.1.6",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed, options) forwards the seed to Gymnasium with super().reset(seed=seed) and "
                         "then places the six arm joints and the mocap target at fixed values "
                         "(manipulator_mujoco/envs/aubo_i5_env.py:96-109). step ignores its action, runs "
                         "OperationalSpaceController.run and one physics step, and returns the constant zeros(6) "
                         "observation (manipulator_mujoco/envs/aubo_i5_env.py:111-133). The controller computes the "
                         "task-space command from the Jacobian, the mass matrix and gravity compensation with no "
                         "random draw (manipulator_mujoco/controllers/operational_space_controller.py:54-104). "
                         "That is seed bookkeeping and a fixed reset. A saved measurement agreed at all nine "
                         "points, and the constant observation cannot distinguish the native arm trajectory.",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid-body dynamics with contacts only: the assembled MJCF model is integrated by MuJoCo "
                "(manipulator_mujoco/envs/aubo_i5_env.py:67), but contacts, friction, the AG95 tendon/actuator and "
                "sensor fidelity are not validated against a physical Aubo i5 or AG95 and no actuator or sensor "
                "noise model is declared",
                "step does not read its action argument: it runs the OSC toward the current mocap target and steps "
                "the physics once (manipulator_mujoco/envs/aubo_i5_env.py:111-121), so the published action space "
                "changes no modelled state in this environment. The source-backed citation of the upstream action "
                "Box stays with this sim contract: low=-0.1, high=0.1, shape (6,), float64 "
                "(manipulator_mujoco/envs/aubo_i5_env.py:27-29). The stock family publishes one action_space_ref "
                "for every backend, so the attribute is unset and the served sim limit names the sim backend's "
                "action space with no source",
                "the observation is the constant zeros(6) of _get_obs and _get_info is empty "
                "(manipulator_mujoco/envs/aubo_i5_env.py:88-94), so the unbounded observation space carries no "
                "joint, contact or mocap state; the reward is always 0 and terminated/truncated are always False "
                "(manipulator_mujoco/envs/aubo_i5_env.py:127-133)",
                "deployed releases are MuJoCo 3.1.6 and dm_control 1.0.20 (sim.lock.json:32-33,44,56); "
                "requirements.txt:1-4 names mujoco and dm-control with no versions. Physics is built with "
                "dm_control.mjcf.Physics.from_mjcf_model (manipulator_mujoco/envs/aubo_i5_env.py:67) and stepped "
                "once (manipulator_mujoco/envs/aubo_i5_env.py:121)",
                "no snapshot or restore: the methods at manipulator_mujoco/envs/aubo_i5_env.py:88-178 "
                "(_get_obs, _get_info, reset, step, render, _render_frame and close) include no state getter or "
                "setter. Protocol snapshots require an explicit json_state_v1 checkpoint profile; without one, "
                "snapshot support is false (MHS/sdk/src/mhs/bridge/gymnasium.py:2187-2192,2206-2214)",
                "no wall-clock pacing: realtime_factor 0, one tick is one 2 ms MuJoCo step "
                "(manipulator_mujoco/arenas/standard.py:10, manipulator_mujoco/envs/aubo_i5_env.py:84)",
                "the non-editable wheel built from setup.py:1-11 omits manipulator_mujoco/assets, which the robot "
                "constructors load relative to their own module (manipulator_mujoco/robots/aubo_i5.py:4-7, "
                "manipulator_mujoco/robots/ag95.py:4-7); the environment is loaded from the editable source tree "
                "the README installs (README.md:37-40)",
                "a simulator run on 2026-11-30 served this environment; sim.lock.json is the record of that gate on "
                "the real simulator (checked_at at sim.lock.json:86). The observation served to the bridge is the "
                "constant zeros(6), so that run does not show the arm trajectory",
                "render_mode is None by default (manipulator_mujoco/envs/aubo_i5_env.py:20), so the sim endpoint "
                "creates no viewer and serves no camera or rgb_array rendering",
                "the sim backend runs in the SDK isolated simulator host; the e-stop is that host refusing to "
                "advance the simulation (built-in halt), not an upstream stop. No step or reset reaches the "
                "environment until mhs.safety.reset, and the simulated state stays readable. AuboI5Env has no "
                "pause; close only closes the viewer (manipulator_mujoco/envs/aubo_i5_env.py:173-178)",
            ],
        },
    }
