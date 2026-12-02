"""OpenMHS driver for gh.zibindong/metaworld2gym: the Meta-World gym wrapper (simulated, R0).

DEVIATION FROM THE CARD: the card proposes the ``MujocoDriver`` family helper because the repository vendors the
Meta-World MuJoCo assets, but the card's first confirmed entry symbol is a Gymnasium-style wrapper around a Meta-World
task (``metaworld2gym/metaworld_env.py:93``), not one raw MJCF file.  ``MetaWorldEnv.reset()`` returns a dictionary of
observations and ``MetaWorldEnv.step(action)`` returns ``(observation, reward, done, info)`` with a four-element
normalised action (``metaworld2gym/metaworld_env.py:295-308``); a ``MujocoDriver`` serves one MJCF model through
``model_path``/``mj_step`` and cannot express that task-level interface.  The package is therefore a ``GymnasiumDriver``
(which accepts both gymnasium and the legacy ``gym`` API, ``mhs/bridge/gymnasium.py``) over
``metaworld2gym.metaworld_env:MetaWorldEnv`` and binds the card's ``cap.world.step.v1`` and ``cap.world.reset.v1``.
The wrapper is task-parameterised; this package names the assembly task (``assembly-v2-goal-observable``), whose v1
class is one of the card's entry symbols and whose scene is the card's first model.

The wrapper builds ``metaworld.envs.ALL_V2_ENVIRONMENTS_GOAL_OBSERVABLE[task_name]()``
(``metaworld2gym/metaworld_env.py:135-138``) and its default observation dictionary is
``image``, ``depth``, ``agent_pos``, ``point_cloud`` and ``full_state`` (``metaworld2gym/metaworld_env.py:121-127``).
The bridge derives ``cap.world.step.v1``'s action object from the wrapped environment's four-element ``Box``
(``-1 .. +1``, ``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:128-131``), so out-of-range action elements are
refused by the runtime before the fake is called.

The ``fake`` backend is this package's pure-Python stand-in (``fake.py``): it keeps the wrapper's five-key
observation dictionary, its four-element action Box and its 200-step horizon, and integrates no physics, so its
fidelity contract is F0.  The ``sim`` backend is the real upstream environment, built by ``.host:make_env`` in the
SDK's isolated simulator host (``isolated_process_v1``): the wrapper has no ``gym.register`` call, and
``metaworld2gym/__init__.py:1-10`` exports ``MetaWorldEnv`` and ``make``; ``make`` constructs ``MetaWorldEnv``
directly (``metaworld2gym/metaworld_env.py:318-332``), so the factory calls that published constructor.  The constructor
creates local descriptors for a uint8 image and two float32 vectors but never assigns them to
``self.observation_space`` (``metaworld2gym/metaworld_env.py:145-208``), so the host profile derives the space from
one native ``reset()`` (``"observation_space": "from_reset"``).  The goal-observable constructor performs an
unseeded reset (``metaworld/envs/mujoco/env_dict.py:615-627``), and the host's extra startup reset calls the model
sampler three more times before the bridge's first reset; that extra reset advances the wrapper's random stream.
The served space is the derived Dict over the arrays the reset returns, in insertion order ``image``,
``agent_pos``, ``full_state``: ``image`` is a uint8 array of shape ``(3, 224, 224)`` with bounds 0..255,
``agent_pos`` an unbounded float64 array of shape ``(9,)``, and ``full_state`` an unbounded float64 array of shape
``(39,)`` (``metaworld2gym/metaworld_env.py:214-230,276-308``;
``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:26-27,198-200,308-374``;
``MHS/sdk/docs/sim-host.md:72-91``).  The installed binding shows the RGB dtype at
``mjrendercontext.pyx:177-189`` and the double-backed positions at ``generated/wrappers.pxi:2869-2883,4792-4795``
and ``pxd/mjmodel.pxd:81``.  The CPU deployment selects ``image``, ``agent_pos`` and ``full_state``
(``metaworld2gym/metaworld_env.py:118-132``) to avoid the shared depth/point-cloud path, whose FPS branch moves
tensors to CUDA device 0 (``metaworld2gym/metaworld_env.py:60-83,128-131,153-177,222-254,276-293``);
``sim.lock.json`` ``environment.run_env`` sets ``MUJOCO_PY_FORCE_CPU=1``.  The RGB call uses offscreen OSMesa,
which ignores that ID (installed ``mujoco-py`` 2.1.2.14 ``mjsim.pyx:131-166`` and ``gl/osmesashim.c:18-29``); the
bridge applies its usual frame rules to the derived space.  The fake contract stays the class-level ``fidelity``
(F0); the sim contract is ``fidelity_by_backend["sim"]`` (F1 MuJoCo).  The device is simulated (R0): there is no
hardware backend and no operator-required limit.  This package is model-authored and unreviewed: the fake gate is
checked in this workspace and the sim gate is the orchestrator's execution.

Line references under `MHS/` are to OpenMHS main at `01ca1cb7`.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "metaworld2gym/metaworld_env.py"
BASE = "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py"
SCENE = "metaworld/envs/assets_v2/scene/basic_scene.xml"
MUJOCO_ENV = "metaworld/envs/mujoco/mujoco_env.py"

#: The isolated simulator host profile.  The wrapper has no ``gym.register`` call, and
#: ``metaworld2gym/__init__.py:1-10`` exports ``MetaWorldEnv`` and ``make``; ``make`` constructs ``MetaWorldEnv``
#: directly (``metaworld2gym/metaworld_env.py:318-332``), so ``backends["sim"]`` is the package's own factory.  The
#: upstream ``reset()`` takes no arguments (``metaworld2gym/metaworld_env.py:302-308``),
#: so no reset keyword is forwarded.  The wrapper never assigns ``self.observation_space``
#: (``metaworld2gym/metaworld_env.py:145-208``), so the child derives it from one native reset; that extra reset
#: advances the random stream before the bridge's first reset.  The stop is the SDK host's built-in halt, not an
#: upstream function (``metaworld2gym/metaworld_env.py:314-315`` is only the wrapped environment's close).  The
#: timeouts in ``process_by_backend`` are package choices, not upstream numbers: they leave room for the one-time
#: mujoco-py ``cymj`` build, the MuJoCo scene construction, the startup reset with a 224 x 224 software render, and
#: the emulated linux/amd64 host.
#:
#: ``sim.lock.json`` records the deployment choices: ``environment.platform`` is linux/amd64 (the top-level ``notes`` record
#: emulation on an arm64 host), ``environment.python`` is 3.10, and ``environment.assets`` is the public MuJoCo 2.1.0
#: Linux x86-64 archive.  The binding links ``mujoco210``
#: (``metaworld/envs/mujoco/mujoco_env.py:41-47``; installed ``mujoco-py`` 2.1.2.14 ``builder.py:208-217``);
#: ``setup.py:3-17`` declares no Python or architecture pin.  The run uses headless OSMesa without Xvfb
#: (``environment.display`` is absent): ``environment.run_env`` sets ``MUJOCO_PY_MUJOCO_PATH`` to the extracted
#: asset directory, ``LD_LIBRARY_PATH`` to its ``bin`` directory and ``MUJOCO_PY_FORCE_CPU=1``.  The last selects
#: the CPU extension; it is redundant when NVIDIA library discovery already returns no candidate (installed
#: ``mujoco-py`` 2.1.2.14 ``utils.py:61-80``, ``builder.py:26-46,70-79,267-281`` and ``gl/osmesashim.c:18-29``;
#: ``metaworld2gym/metaworld_env.py:222-230``).  ``environment.system_packages`` supplies the GL/OSMesa build and
#: runtime libraries, GLFW and ``patchelf``; ``environment.writable_env`` is true because ``mujoco-py`` builds or
#: rebuilds ``cymj`` on import if a usable extension is unavailable (``metaworld/envs/mujoco/mujoco_env.py:4-14``;
#: installed ``mujoco-py`` 2.1.2.14 ``builder.py:92-111,225-256``).  Ninja accelerates the vendored C++ extension,
#: and Torch falls back to distutils when it is absent (``pytorch3d_simplified/setup.py:114-124,133-140``; installed
#: Torch 2.1.2 ``utils/cpp_extension.py:467-470,496-503``).  The remaining X/GL and Open3D support libraries are
#: recorded image choices where the cited source does not establish an individual requirement.  The loop installed
#: the clone with ``uv pip install -e .``.  It reports ``editable=true``, ``source_path=false`` and
#: ``source_on_path=true`` (``sim.lock.json`` ``environment.install`` and ``environment.source_on_path``;
#: ``README.md:9-20`` documents the upstream install route).  The clone packages through ``setup.py`` and
#: ``MANIFEST.in`` grafts the Meta-World assets into the sdist (``setup.py:1-18``; ``MANIFEST.in:1-2``;
#: ``metaworld/envs/asset_path_utils.py:1-12``).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "observation_space": "from_reset",
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class MetaWorld2GymAssembly(GymnasiumDriver):
    """The Meta-World assembly task through the metaworld2gym wrapper (package fake and real MuJoCo sim)."""

    device_id = "metaworld2gym-assembly"
    device_kind = "world.sim"
    resource_id = "world"
    mode, risk = "simulated", "R0"
    native = "metaworld2gym.metaworld_env:MetaWorldEnv"
    backends = {"fake": ".fake:FakeMetaWorldEnv", "sim": ".host:make_env"}
    #: The sim backend builds and drives the real wrapper in the SDK isolated simulator host, on the lane that
    #: later resets, steps and closes it.  The bounds are package choices (not SDK limits, not upstream numbers);
    #: the startup bound also covers the one-time mujoco-py cymj build and the startup reset with its software
    #: render, and the reset and step bounds cover the two wrapped ``reset()`` calls and one direct ``reset_model()``
    #: call in each wrapper reset, plus one rendered 224 x 224 step.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 900.0, "step_timeout_s": 300.0, "reset_timeout_s": 600.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 120.0},
    }
    action_space_ref = f"{BASE}:128-131"
    display_name = "Meta-World assembly through the metaworld2gym wrapper (simulated)"
    vendor, model = "Zibin Dong", "metaworld2gym MetaWorldEnv / assembly-v2-goal-observable"
    tags = ["metaworld", "metaworld2gym", "assembly", "mujoco", "manipulation", "simulation", "gym"]
    facts = [
        Fact("The repository contains a gym wrapper and an automatic demonstration-collection script for Meta-World",
             source="vendor_doc", ref="README.md:3"),
        Fact("The README creates an environment with metaworld2gym.make(\"door-open\"), calls reset() and step(), and "
             "unpacks the step result as next_obs, reward, done, info", source="vendor_doc",
             ref="README.md:30-33"),
        Fact("The default observation dictionary is image (3, 224, 224), depth (224, 224), point_cloud (1024, 6), "
             "agent_pos (9,) and full_state (39,)", source="vendor_doc", ref="README.md:39-43"),
        Fact("MetaWorldEnv defaults observation_meta to image, depth, agent_pos, point_cloud and full_state",
             source="upstream_code", ref=f"{ENV}:121-127"),
        Fact("MetaWorldEnv appends -v2-goal-observable to a task name and builds that class from "
             "metaworld.envs.ALL_V2_ENVIRONMENTS_GOAL_OBSERVABLE", source="upstream_code", ref=f"{ENV}:135-138"),
        Fact("MetaWorldEnv sets the episode length to 200 steps and takes its action_space from the wrapped "
             "Meta-World environment", source="upstream_code", ref=f"{ENV}:207-208"),
        Fact("MetaWorldEnv.step returns (observation dictionary, reward, done, info) and forces done at the 200-step "
             "episode length", source="upstream_code", ref=f"{ENV}:295-300"),
        Fact("MetaWorldEnv.reset resets the wrapped environment and returns the observation dictionary",
             source="upstream_code", ref=f"{ENV}:302-308"),
        Fact("The wrapped Meta-World environment's action space is a four-element Box from -1 to +1",
             source="upstream_code", ref=f"{BASE}:128-131"),
        Fact("SawyerXYZEnv.step applies the first three action elements through set_xyz_action and the last element "
             "through do_simulation", source="upstream_code", ref=f"{BASE}:406-408"),
        Fact("SawyerXYZEnv defaults frame_skip to 5 and action_scale to 1/100", source="upstream_code",
             ref=f"{BASE}:93-98"),
        Fact("The MJCF basic scene sets the physics timestep to 0.0025 s", source="upstream_code", ref=f"{SCENE}:2"),
        Fact("The base environment's dt is model.opt.timestep multiplied by frame_skip", source="upstream_code",
             ref=f"{MUJOCO_ENV}:104-106"),
        #: Deployment pins from ``sim.lock.json``: ``environment.constraints`` selects gym==0.23.1,
        #: mujoco-py==2.1.2.14, numpy==1.26.4, Cython==0.29.37, torch==2.1.2, zarr==2.18.3, numba==0.61.2
        #: and open3d==0.18.0; ``environment.resolved`` records those releases and termcolor==3.3.0.
        #: The loop installed the clone with ``uv pip install -e .``.  It reports ``editable=true``,
        #: ``source_path=false`` and ``source_on_path=true`` (``environment.install`` and
        #: ``environment.source_on_path``).  The run installed the local ``pytorch3d`` 0.7.6 build from
        #: ``./pytorch3d_simplified``; ``environment.resolved`` does not list it.
        Fact("The package requires gym>=0.15.4", source="upstream_code", ref="setup.py:10"),
        Fact("The package requires mujoco-py<2.2,>=2.0", source="upstream_code", ref="setup.py:11"),
        Fact("The package requires numpy>=1.18", source="upstream_code", ref="setup.py:12"),
        Fact("The package requires torch without a version constraint", source="upstream_code", ref="setup.py:13"),
        Fact("The package requires termcolor without a version constraint", source="upstream_code", ref="setup.py:14"),
        Fact("The package requires zarr without a version constraint", source="upstream_code", ref="setup.py:15"),
        Fact("The package requires numba without a version constraint", source="upstream_code", ref="setup.py:16"),
        Fact("setup.py declares neither pytorch3d nor open3d", source="upstream_code", ref="setup.py:9-17"),
        Fact("setup.py declares no Python version or CPU architecture requirement", source="upstream_code",
             ref="setup.py:3-17"),
        Fact("metaworld2gym/__init__.py exports MetaWorldEnv and make; a clone-wide search found no gym.register "
             "call or import from gym.envs.registration", source="upstream_code",
             ref="metaworld2gym/__init__.py:1-10"),
        Fact("Importing metaworld2gym loads the demonstration-collection and dataset modules",
             source="upstream_code", ref="metaworld2gym/__init__.py:1-3"),
        Fact("make() constructs MetaWorldEnv directly from its arguments", source="upstream_code",
             ref=f"{ENV}:318-332"),
        Fact("MetaWorldEnv takes task_name, observation_meta, render_device, use_point_crop, num_points and image_size",
             source="upstream_code", ref=f"{ENV}:118-132"),
        Fact("The constructor creates a local uint8 image descriptor of shape (3, image_size, image_size) with "
             "bounds 0 and 255, without assigning it to self.observation_space", source="upstream_code",
             ref=f"{ENV}:153-161"),
        Fact("The constructor creates a local float32 agent_pos vector descriptor of shape (9,), without assigning "
             "it to self.observation_space", source="upstream_code", ref=f"{ENV}:172-173"),
        Fact("The constructor creates a local float32 full_state vector descriptor of shape (39,), without "
             "assigning it to self.observation_space", source="upstream_code", ref=f"{ENV}:204-205"),
        Fact("The constructor assigns self.action_space and keeps the observation-space descriptors in a local "
             "dictionary; it never assigns self.observation_space", source="upstream_code", ref=f"{ENV}:145-208"),
        Fact("The goal-observable constructor calls reset() with no seed", source="upstream_code",
             ref="metaworld/envs/mujoco/env_dict.py:615-627"),
        Fact("render_device defaults to cuda:0 and is parsed into an integer device_id", source="upstream_code",
             ref=f"{ENV}:128-155"),
        Fact("After the early returns for num_points of all or no more than the input size, the point-cloud "
             "sampler's FPS branch moves its tensors with torch.from_numpy(...).to(device_id)",
             source="upstream_code", ref=f"{ENV}:60-83"),
        Fact("The wrapper calls the point-cloud sampler for depth or point_cloud observations",
             source="upstream_code", ref=f"{ENV}:283-288"),
        Fact("The wrapper imports pytorch3d.ops, torch and PointCloudGenerator at module scope", source="upstream_code",
             ref=f"{ENV}:5-11"),
        Fact("point_cloud_generator imports open3d", source="upstream_code",
             ref="metaworld2gym/point_cloud_generator.py:5"),
        Fact("PointCloudGenerator constructs Open3D point clouds from depth images in generateCroppedPointCloud",
             source="upstream_code", ref="metaworld2gym/point_cloud_generator.py:92-108"),
        Fact("get_dataset imports numba and applies @numba.jit to its sampling helper", source="upstream_code",
             ref="metaworld2gym/get_dataset.py:3-13"),
        Fact("gen_demonstration_expert imports zarr", source="upstream_code",
             ref="metaworld2gym/gen_demonstration_expert.py:6"),
        Fact("gen_demonstration_expert writes demonstration data with zarr groups and datasets",
             source="upstream_code", ref="metaworld2gym/gen_demonstration_expert.py:79-95"),
        Fact("gen_demonstration_expert imports cprint from termcolor for demonstration output",
             source="upstream_code", ref="metaworld2gym/gen_demonstration_expert.py:7"),
        Fact("gen_demonstration_expert prints demonstration progress with cprint",
             source="upstream_code", ref="metaworld2gym/gen_demonstration_expert.py:126"),
        Fact("The vendored pytorch3d tree declares version 0.7.6", source="upstream_code",
             ref="pytorch3d_simplified/pytorch3d/__init__.py:9"),
        Fact("pytorch3d.ops imports sample_farthest_points", source="upstream_code",
             ref="pytorch3d_simplified/pytorch3d/ops/__init__.py:8"),
        Fact("sample_farthest_points imports the compiled _C extension", source="upstream_code",
             ref="pytorch3d_simplified/pytorch3d/ops/sample_farthest_points.py:13"),
        Fact("The README describes the vendored simplified pytorch3d build as an alternative to full PyTorch3D for "
             "fast FPS", source="vendor_doc", ref="README.md:15-20"),
        Fact("The README installs the repository and the vendored pytorch3d_simplified in editable mode",
             source="vendor_doc", ref="README.md:9-20"),
        Fact("The setup script uses find_packages() and declares no package_data", source="upstream_code",
             ref="setup.py:8"),
        Fact("MANIFEST.in only grafts the Meta-World asset directories into the sdist", source="upstream_code",
             ref="MANIFEST.in:1-2"),
        Fact("The asset paths are built from the installed package directory", source="upstream_code",
             ref="metaworld/envs/asset_path_utils.py:1-12"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation stays readable")
    #: The class-level fidelity contract is the fake backend's (spec 05-fidelity FID-002, the default reference).  The
    #: fake is the package's kinematic F0 stand-in; the MuJoCo scene is cited for provenance only.  The bridge
    #: derives engine, determinism, timestep and clock for the fake; they are written out here so the whole fake
    #: contract reads in one place.  The real environment's contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "metaworld2gym:MetaWorldEnv/assembly-v2-goal-observable",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "none",
            "notes": "MetaWorldEnv.reset takes no seed argument and calls the wrapped environment's reset "
                     "(metaworld2gym/metaworld_env.py:302-308); the wrapped v2 environment samples its reset vector "
                     "from numpy's generator, so the seed of cap.world.reset/cap.world.seed is recorded by the bridge "
                     "but cannot reseed the upstream environment.  The fake uses a fixed placeholder start state and "
                     "repeats exactly, but it does not share a random stream with upstream.",
        },
        "timestep_ms": 2.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the package serves an F0 kinematic stand-in, not the MuJoCo scene: contacts, rigid-body dynamics, the "
            "gripper, object motion and the reward of the assembly task are not modelled; the fake was never compared "
            "with a trajectory of the real environment",
            "the fake keeps the wrapper's default observation keys but returns smaller placeholder arrays: image "
            "3x8x8, depth 8x8 and point_cloud 16x6, where the configured device renders 3x224x224, 224x224 and "
            "1024x6 (README.md:39-43); agent_pos stays 9 and full_state stays 39",
            "there is no rendering, camera, depth sensor or point-cloud generator in the fake; the image, depth and "
            "point-cloud values are test data",
            "the seed of cap.world.reset/cap.world.seed does not reach the wrapped environment: MetaWorldEnv.reset "
            "takes no seed (metaworld2gym/metaworld_env.py:302-308), so determinism.seed_control is 'none'",
            "the wrapper's step returns a four-tuple and forces done at 200 steps (metaworld2gym/metaworld_env.py:"
            "207, :299); the bridge reports that done flag as terminated, not truncated",
            "timestep_ms is the MJCF physics step of 2.5 ms (metaworld/envs/assets_v2/scene/basic_scene.xml:2); one "
            "cap.world.step.v1 tick is one wrapper step and advances frame_skip=5 physics frames, a 12.5 ms control "
            "period (metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:93-98)",
            "no wall-clock pacing: realtime_factor 0, only commands advance simulated time",
            "snapshot_restore is false: the wrapper exposes no get_state/set_state pair (the wrapped environment has "
            "get_env_state/set_env_state, which the Gymnasium bridge does not snapshot)",
            "no physical device is modelled and nothing was validated against hardware",
        ],
    }
    #: The sim backend serves the real MuJoCo environment (the wrapper over the assembly-v2 goal-observable class),
    #: not the fake; its contract is selected by ``fidelity_by_backend``.  The class-level contract above stays the
    #: fake's.  The sim backend runs in the SDK isolated simulator host and its e-stop is the host's built-in halt.
    #: The clone vendors Meta-World v2 and declares the separate ``mujoco-py>=2.0,<2.2`` dependency
    #: (``setup.py:11``; ``metaworld/envs/mujoco/mujoco_env.py:11-14,41-47``).  This deployment selects 2.1.2.14
    #: with the MuJoCo 2.1.0 asset (installed ``mujoco_py/version.py:1-13``; ``sim.lock.json``
    #: ``environment.constraints``, ``environment.resolved`` and ``environment.assets``).  The assembly class
    #: selects the scene at ``metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:42-44`` and loads it
    #: at ``metaworld/envs/mujoco/mujoco_env.py:41-47``; the binding links ``mujoco210``
    #: (``mujoco_py/builder.py:208-217``).  F1 is supported by the assembly
    #: scene's free body, collision geometry, friction, gripper position actuators and mocap weld
    #: (``metaworld/envs/assets_v2/sawyer_xyz/sawyer_assembly_peg.xml:9-27``;
    #: ``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:242-266``; ``MHS/spec/05-fidelity.md:110-117``).
    #: ``timestep_ms`` names one wrapper control call: five 2.5 ms physics steps, nominally 12.5 ms.  The assembly
    #: MJCF includes the 2.5 ms basic scene, and the assembly class inherits ``frame_skip=5``
    #: (``metaworld/envs/assets_v2/sawyer_xyz/sawyer_assembly_peg.xml:3``;
    #: ``metaworld/envs/assets_v2/scene/basic_scene.xml:2``;
    #: ``metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:20-24``;
    #: ``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:90-101,405-409``;
    #: ``metaworld/envs/mujoco/mujoco_env.py:104-123``).  ``realtime_factor`` 0 is the synchronous loop that runs
    #: only when called (``metaworld/envs/mujoco/mujoco_env.py:108-123``;
    #: ``metaworld2gym/metaworld_env.py:295-300``).  ``lockstep`` is the command-driven step and reset path
    #: (``metaworld2gym/metaworld_env.py:295-308``; ``metaworld/envs/mujoco/mujoco_env.py:87-94,108-123``).
    #: ``reset`` is full: the wrapper clears its episode counter, resets native simulation data, settles the hand,
    #: and rebuilds the task's start state with a new goal (``metaworld2gym/metaworld_env.py:302-308``;
    #: ``metaworld/envs/mujoco/mujoco_env.py:87-94``;
    #: ``metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:458-467``;
    #: ``metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:86-102``).  The isolated profile excludes
    #: JSON checkpoints, so ``snapshot_restore`` is false
    #: (``MHS/sdk/src/mhs/bridge/gymnasium.py:1647-1653``).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:MuJoCo 2.1.0 through mujoco-py 2.1.2.14",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The bridge accepts the reset seed field for schema compatibility and discards the value; "
                         "the host profile forwards neither seed nor options, so the sim exposes no separate seed "
                         "capability (MHS/sdk/src/mhs/bridge/gymnasium.py:3111-3118,3381-3384,3658-3670). "
                         "MetaWorldEnv.reset takes no seed and calls the wrapped reset twice and reset_model once "
                         "(metaworld2gym/metaworld_env.py:302-308; metaworld/envs/mujoco/mujoco_env.py:87-94). "
                         "The goal-observable constructor performs an unseeded reset "
                         "(metaworld/envs/mujoco/env_dict.py:615-627), and the extra startup reset invokes the model "
                         "sampler three more times before the first bridge reset.  The sampler uses global "
                         "np.random.uniform and can retry (metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:469-485; "
                         "metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:86-102).  The served step path "
                         "has no additional random draw identified in source "
                         "(metaworld2gym/metaworld_env.py:276-308; "
                         "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:101-115,406-441; "
                         "metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:146-186).",
            },
            "timestep_ms": 12.5,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "MuJoCo models the assembly's rigid bodies and frictional contacts, drives the arm through a mocap "
                "weld, and uses position actuators for the gripper. Observations expose rendered RGB and simulation "
                "state. This binding declares no actuator or sensor noise model or physical validation "
                "(metaworld/envs/assets_v2/sawyer_xyz/sawyer_assembly_peg.xml:9-27; "
                "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:171-182,242-266; "
                "metaworld2gym/metaworld_env.py:214-230,276-293)",
                "The CPU deployment selects image, agent_pos and full_state to avoid the shared depth/point-cloud "
                "path, whose FPS branch moves tensors to CUDA device 0. The RGB call uses offscreen OSMesa, which "
                "ignores that ID (metaworld2gym/metaworld_env.py:60-83,128-131,153-177,222-254,276-293; installed "
                "mujoco-py 2.1.2.14 mjsim.pyx:131-166 and gl/osmesashim.c:18-29; sim.lock.json under "
                "environment.run_env)",
                "the wrapper never assigns self.observation_space (metaworld2gym/metaworld_env.py:145-208), so the "
                "sim host derives the space from one native reset() at startup.  The derived Dict is in the order "
                "image, agent_pos, full_state; its boxes are image a uint8 (3, 224, 224) box with bounds 0-255, "
                "agent_pos an unbounded float64 (9,) box, and full_state an unbounded float64 (39,) box.  The "
                "arrays and insertion order are at metaworld2gym/metaworld_env.py:214-230,276-308 and "
                "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:26-27,198-200,308-374; the installed binding "
                "shows the RGB dtype at mjrendercontext.pyx:177-189 and double-backed positions at "
                "generated/wrappers.pxi:2869-2883,4792-4795 and pxd/mjmodel.pxd:81; the startup, order and bounds "
                "rules are at MHS/sdk/docs/sim-host.md:72-91.  That extra reset advances numpy's generator before "
                "the bridge's first reset and is not an episode of the served contract",
                "no seed control: reset() takes no seed (metaworld2gym/metaworld_env.py:302-308), the host forwards "
                "neither seed nor options, and the wrapped v2 environment samples its reset vector from numpy's "
                "generator (metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:469-485)",
                "A normal wrapper step advances five 2.5 ms physics steps, for a nominal 12.5 ms control period. If "
                "MuJoCo flags instability, a step can return the last stable state without completing that advance "
                "(metaworld/envs/assets_v2/scene/basic_scene.xml:2; metaworld/envs/mujoco/mujoco_env.py:104-123; "
                "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:405-441; installed mujoco-py 2.1.2.14 "
                "mjsim.pyx:68-71,115-129).  One native mj_step per MjSim.step() at the default setting is "
                "confirmed by installed mujoco-py 2.1.2.14 mjsim.pyx:68-71,115-129.",
                "The host performs the startup reset, after which world reset and step calls drive the simulation "
                "without wall-clock pacing (MHS/sdk/docs/sim-host.md:72-83; "
                "metaworld/envs/mujoco/mujoco_env.py:87-94,108-123; "
                "metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:462-467; realtime_factor 0).",
                "snapshot_restore is false: the wrapped class has get_env_state/set_env_state for simulation and "
                "mocap state (metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:41-53; "
                "metaworld2gym/metaworld_env.py:295-332), while this hosted backend exposes no protocol checkpoint "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1647-1653,2305-2311)",
                "the e-stop is the SDK isolated host's built-in halt: the host refuses new reset and step calls and "
                "confirms halt once the flag is set and no call is active (MHS/sdk/docs/sim-host.md:160-170; "
                "MHS/sdk/src/mhs/bridge/sim_host_child.py:759-776); it is not an upstream function "
                "(metaworld2gym/metaworld_env.py:314-315 is only the wrapped environment's close)",
                "cap.world.render.v1 publishes the retained image frame as a PNG from the bridge and does not call "
                "MetaWorldEnv.render (metaworld2gym/metaworld_env.py:310-312 defines the native method; "
                "MHS/sdk/docs/sim-host.md:154-158; MHS/sdk/src/mhs/bridge/gymnasium.py:3220-3249,3269-3276)",
            ],
        },
    }
