"""OpenMHS driver for gh.huggingface/lerobot-libero: the LIBERO coffee-table manipulation environment.

DEVIATION FROM THE CARD: the card proposes the ``MujocoDriver`` family helper and lists five BDDL/robosuite problem
classes as entry symbols; its first is ``Libero_Coffee_Table_Manipulation``.  The card has no ``models`` entry and
none of the entry classes is a raw MJCF model: each parses a BDDL task file and builds a robosuite/MuJoCo scene in
its constructor (``bddl_base_domain.py:42-160``, ``:297``), so a ``MujocoDriver`` cannot carry it.  This package is a
direct ``Driver``.  The class device id is the sim endpoint ``mhs://localhost/libero-living-room-tabletop``.
The acceptance gate keys its test overlay by that class id.  The simulator model is the living-room BDDL task
``Libero_Living_Room_Tabletop_Manipulation`` (``libero_10`` task 0,
``LIVING_ROOM_SCENE2_put_both_the_alphabet_soup_and_the_tomato_sauce_in_the_basket``,
``libero_suite_task_map.py:38-39``), not ``FakeLiberoCoffeeTableManipulation``.  ``ControlEnv`` requires a BDDL
problem file (``env_wrapper.py:49-59``).  The pinned tree ships no coffee-table task (the class is reachable
through ``bddl_generation_utils.py:411``, and ``bddl_base_domain.py:191-195`` requires the parsed name to equal
the class name), so the factory builds that living-room task (``README.md:106-126``;
``libero_suite_task_map.py:38-39``).

``cap.world.reset.v1`` calls ``seed(seed)`` then ``reset()`` (the README's order, ``README.md:124-126``) and returns
the observation dictionary and the seed.  ``cap.world.step.v1`` calls ``step(action)`` once per tick with the
``values`` vector of the action object.  The upstream step returns ``(obs, reward, done, info)`` and replaces
``done`` with its success predicate (``bddl_base_domain.py:800-809``).  The driver forwards exactly those values.
The fake schema accepts any nonempty numeric vector.  The sim model requires seven values and
``Limit.operator_required``: the clone does not state an OSC_POSE ``env.step`` envelope (``env_wrapper.py:17``;
``bddl_base_domain.py:800-809``; ``scripts/get_dataset_info.py:151-154`` checks recorded data).
``site-limits.example.json`` addresses ``mhs://localhost/libero-living-room-tabletop``, the sim endpoint,
and keeps that sim limit.  The fake instance publishes ``libero-coffee-table``, main's original URI.  The runtime
looks an overlay up by device id, so the example binds the sim and does not bind the fake.  The acceptance gate
builds its test overlay for the class id, which is that sim endpoint, and the sim binding keeps that id.

The device is simulated (R0): there is no hardware backend and no physical stop path.  The ``fake`` backend
(``fake.py``) is a physics-free F0 stand-in with placeholder arrays.  The ``sim`` backend builds ``OffScreenRenderEnv``
on that living-room task (``env_wrapper.py:152-161``) with ``hard_reset=False`` (``env_wrapper.py:30``, ``:72``;
``bddl_base_domain.py:152``).  Every Fact cites a line of the clone at commit 14fd6f022ff6647defc24e73563b95aa36670f43.
This package is model-authored and unreviewed.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from mhs.driver import Driver, DriverFailed, Fact, Field, action, read

ENTRY = "libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py"
BASE = "libero/libero/envs/bddl_base_domain.py"
WRAPPER = "libero/libero/envs/env_wrapper.py"
TASK = ("libero/libero/bddl_files/libero_10/"
        "LIVING_ROOM_SCENE2_put_both_the_alphabet_soup_and_the_tomato_sauce_in_the_basket.bddl")
TASK_MAP = "libero/libero/benchmark/libero_suite_task_map.py"
CONFIG = "libero/configs/config.yaml"
#: The clone's `local_path` in task.json, from the tree root (the driver package is MHS/drivers/robots/<pkg>).
CLONE = ("robots", "huggingface", "lerobot-libero")
ACTION_LENGTH = 7


def _clone_root() -> Path | None:
    """The pinned checkout from the task card's ``local_path``, found above the driver package."""

    for parent in Path(__file__).resolve().parents:
        candidate = parent.joinpath(*CLONE)
        if candidate.is_dir():
            return candidate
    return None


def _libero_config_dir() -> Path | None:
    """The clone directory holding the upstream's own ``config.yaml``.

    Importing ``libero.libero`` reads ``$LIBERO_CONFIG_PATH/config.yaml`` or ``~/.libero/config.yaml`` and, when the
    file is missing, calls ``input()`` and writes it (``libero/libero/__init__.py:5-8`` and ``:62-71``).  The gate has
    no stdin and the sim backend may not write a config file; the pinned clone already ships
    ``libero/configs/config.yaml`` (``libero/configs/config.yaml:1``), so the upstream's own variable is pointed at
    that directory.  ``get_libero_path`` is not on the environment path (only ``benchmark/__init__.py`` and
    ``envs/textures.py`` call it, and neither is imported to build the task), so the file is only the import-time
    existence sentinel.
    """

    clone = _clone_root()
    if clone is None:
        return None
    configs = clone / "libero" / "configs"
    return configs if (configs / "config.yaml").is_file() else None


def _task_file() -> Path:
    """The installed ``libero_10`` task 0 BDDL file (installed first, then the same file in the pinned clone)."""

    import importlib.util

    relative = Path(TASK)
    try:
        spec = importlib.util.find_spec("libero.libero")
    except (ImportError, ModuleNotFoundError):
        spec = None
    locations = list(getattr(spec, "submodule_search_locations", None) or ()) if spec is not None else []
    candidates = [Path(location) / "bddl_files" / relative.parent.name / relative.name
                  for location in locations]
    clone = _clone_root()
    if clone is not None:
        candidates.append(clone / "libero" / "libero" / "bddl_files" / relative.parent.name / relative.name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise DriverFailed("MHS.DEVICE.NOT_READY",
                       f"no installed BDDL task file for {TASK} (looked in {[str(path) for path in candidates]})")


def _sim_failure(exc: BaseException, stage: str) -> RuntimeError:
    """A diagnostic error for a sim open/setup failure: the gate shows only 800 characters of the message.

    The exception type and the innermost frames of the upstream traceback are kept in the message so the next gate
    report names the upstream line, while the original exception stays as ``__cause__``.  Nothing is retried and no
    value, call or ordering changes; this only re-raises a failure that already happened.
    """

    import traceback

    tail = traceback.format_exc()[-660:]
    return RuntimeError(f"LIBERO sim {stage} raised {type(exc).__name__}: {exc}; upstream frames: {tail}")


def _make_sim_env(**options: Any) -> Any:
    """Build the package's documented environment for the ``sim`` backend.

    The upstream entry point is the clone's own ``OffScreenRenderEnv`` (``env_wrapper.py:152-161``; the README builds
    it at ``README.md:119-124``) on the installed ``libero_10`` task 0 (``libero_suite_task_map.py:38-39``), whose BDDL
    problem is the living-room class this package names
    (``LIVING_ROOM_SCENE2_put_both_the_alphabet_soup_and_the_tomato_sauce_in_the_basket.bddl:1-3``).  The wrapper's
    constructor defaults are the environment's own settings: robots ``["Panda"]``, ``OSC_POSE`` loaded with
    robosuite's ``load_controller_config``, no initialization noise, 128x128 ``agentview`` and
    ``robot0_eye_in_hand`` cameras and the offscreen renderer it forces (``env_wrapper.py:16-41``, ``:47``,
    ``:152-161``).  ``hard_reset=False`` is the constructor's own option (``env_wrapper.py:30``, forwarded at ``:72``
    and ``bddl_base_domain.py:152``): the reset still runs robosuite's ``sim.reset()`` and the clone's
    ``_reset_internal`` (placement sampling and ``mujoco.mj_step1``, ``bddl_base_domain.py:731-777``), but it does not
    destroy and rebuild the compiled model and the OSMesa render context on the server worker thread that serves the
    reset.  The environment's assets are loaded relative to the installed module (``bddl_base_domain.py:122``) and the
    task path is the installed distribution's file.
    """

    configs = _libero_config_dir()
    if configs is not None:
        os.environ.setdefault("LIBERO_CONFIG_PATH", str(configs))
    # env_wrapper.py:4 imports matplotlib.cm; the Agg backend keeps that import headless.
    os.environ.setdefault("MPLBACKEND", "Agg")

    kwargs: dict[str, Any] = {
        "bddl_file_name": str(_task_file()),
        "camera_heights": 128,
        "camera_widths": 128,
        "hard_reset": False,
    }
    kwargs.update(options)
    try:
        from libero.libero.envs.env_wrapper import OffScreenRenderEnv

        return OffScreenRenderEnv(**kwargs)
    except Exception as exc:  # noqa: BLE001 - re-raised as the diagnostic above
        raise _sim_failure(exc, "factory") from exc


def _jsonable(value: Any) -> Any:
    """Turn numpy-like arrays, tuples and mappings into JSON values, recursively."""

    if hasattr(value, "tolist"):
        return _jsonable(value.tolist())
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (bool, int, float, str)) or value is None:
        return value
    return str(value)


def _state_hash(observation: Any, tick: int, reward: float, terminated: bool) -> str:
    body = json.dumps({"observation": observation, "tick": tick, "reward": reward, "terminated": terminated},
                      sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return "sha256:" + hashlib.sha256(body).hexdigest()


class LiberoCoffeeTable(Driver):
    """The LIBERO coffee-table environment served through the world reset/step capabilities.

    The class device id is the sim endpoint ``libero-living-room-tabletop``.  A sim instance describes the living-room
    BDDL task ``_make_sim_env`` constructs, and it adds that task's action length and operator-required bound on
    that id.  The fake instance publishes ``libero-coffee-table``, main's original URI, so the example overlay does
    not bind it.
    """

    device_id = "libero-living-room-tabletop"
    device_kind = "world.sim"
    resource_id = "world"
    mode, risk = "simulated", "R0"
    native = ("libero.libero.envs.problems.libero_coffee_table_manipulation:"
              "Libero_Coffee_Table_Manipulation")
    backends = {"fake": ".fake:FakeLiberoCoffeeTableManipulation", "sim": _make_sim_env}
    display_name = "LIBERO coffee-table manipulation environment"
    vendor, model = "Hugging Face", "LIBERO Coffee Table Manipulation"
    tags = ["libero", "robosuite", "mujoco", "manipulation", "simulation", "benchmark"]
    seed = 0
    facts = [
        Fact("LIBERO is designed for studying knowledge transfer in multitask and lifelong robot learning",
             source="vendor_doc", ref="README.md:26"),
        Fact("LIBERO provides 130 tasks grouped into four task suites: LIBERO-Spatial, LIBERO-Object, LIBERO-Goal "
             "and LIBERO-100", source="vendor_doc", ref="README.md:32"),
        Fact("The README creates OffScreenRenderEnv with a 128x128 camera, calls env.seed(0) and then env.reset()",
             source="vendor_doc", ref="README.md:119-126"),
        Fact("The README steps the environment with a seven-element zero action and unpacks obs, reward, done, info",
             source="vendor_doc", ref="README.md:131-133"),
        Fact("The README says only a sparse reward is supported: +1 when the task is finished", source="vendor_doc",
             ref="README.md:136"),
        Fact("The package is published as libero and requires Python >=3.8", source="upstream_code",
             ref="pyproject.toml:5-14"),
        Fact("The runtime pins robomimic==0.2.0, robosuite==1.4.0 and bddl==1.0.1", source="upstream_code",
             ref="pyproject.toml:22-24"),
        Fact("Libero_Living_Room_Tabletop_Manipulation is registered with @register_problem and subclasses "
             "BDDLBaseDomain", source="upstream_code", ref=f"{ENTRY}:11-12"),
        Fact("The living-room constructor rewrites robots to OnTheGround{name}, sets the living_room_table offsets "
             "and the living-room arena and scene XML", source="upstream_code", ref=f"{ENTRY}:13-42"),
        Fact("BDDLBaseDomain subclasses robosuite's SingleArmEnv", source="upstream_code", ref=f"{BASE}:37"),
        Fact("The constructor requires bddl_file_name and robots and parses the BDDL problem from that file",
             source="upstream_code", ref=f"{BASE}:42-45"),
        Fact("The constructor parses the BDDL problem file into parsed_problem", source="upstream_code",
             ref=f"{BASE}:124-125"),
        Fact("_assert_problem_name requires the parsed problem name to equal the class name in lower case",
             source="upstream_code", ref=f"{BASE}:191-195"),
        Fact("seed calls np.random.seed(seed)", source="upstream_code", ref=f"{BASE}:162-163"),
        Fact("reward is 0.0, or 1.0 when _check_success returns true", source="upstream_code",
             ref=f"{BASE}:179-189"),
        Fact("step calls the robosuite step and then replaces done with _check_success", source="upstream_code",
             ref=f"{BASE}:800-809"),
        Fact("The living-room success check ANDs every predicate of the parsed goal_state", source="upstream_code",
             ref=f"{ENTRY}:136-163"),
        Fact("The base constructor defaults to camera observations (use_camera_obs=True)", source="upstream_code",
             ref=f"{BASE}:51"),
        Fact("The base constructor default camera is agentview at 256x256 pixels", source="upstream_code",
             ref=f"{BASE}:67-69"),
        Fact("control_freq defaults to 20 control steps per second", source="upstream_code", ref=f"{BASE}:63"),
        Fact("hard_reset defaults to True in the base constructor", source="upstream_code", ref=f"{BASE}:66"),
        Fact("The base constructor forwards hard_reset to robosuite", source="upstream_code", ref=f"{BASE}:152"),
        Fact("_reset_internal samples the object placements and calls mujoco.mj_step1", source="upstream_code",
             ref=f"{BASE}:731-777"),
        Fact("get_robot_state_vector concatenates robot0_gripper_qpos, robot0_eef_pos and robot0_eef_quat",
             source="upstream_code", ref=f"{BASE}:826-829"),
        Fact("language_instruction returns the parsed problem's language string", source="upstream_code",
             ref=f"{BASE}:840-842"),
        Fact("The wrapper defaults to robots=[Panda] and the OSC_POSE controller", source="upstream_code",
             ref=f"{WRAPPER}:16-17"),
        Fact("The wrapper requires the BDDL file to exist and loads the controller config before building the task",
             source="upstream_code", ref=f"{WRAPPER}:43-47"),
        Fact("ControlEnv reads the BDDL problem information and builds TASK_MAPPING[problem_name] with the wrapper "
             "arguments", source="upstream_code", ref=f"{WRAPPER}:49-59"),
        Fact("OffScreenRenderEnv forces has_renderer False and has_offscreen_renderer True",
             source="upstream_code", ref=f"{WRAPPER}:152-161"),
        Fact("The wrapper defaults hard_reset to True", source="upstream_code", ref=f"{WRAPPER}:30"),
        Fact("The wrapper forwards hard_reset to the problem class", source="upstream_code", ref=f"{WRAPPER}:72"),
        Fact("The wrapper imports matplotlib.cm", source="upstream_code", ref=f"{WRAPPER}:4"),
        Fact("Importing libero.libero reads LIBERO_CONFIG_PATH or ~/.libero", source="upstream_code",
             ref="libero/libero/__init__.py:5-8"),
        Fact("Importing libero.libero prompts for and writes a config file when it is missing",
             source="upstream_code", ref="libero/libero/__init__.py:62-94"),
        Fact("The clone ships its own config.yaml under libero/configs", source="upstream_code", ref=f"{CONFIG}:1"),
        Fact("The default libero_10 task 0 is a living-room tabletop task", source="upstream_code",
             ref=f"{TASK_MAP}:38-39"),
        Fact("The task BDDL file names LIBERO_Living_Room_Tabletop_Manipulation and its language instruction",
             source="upstream_code", ref=f"{TASK}:1-3"),
        Fact("The setup script packages bddl_files, assets and init_files as package data", source="upstream_code",
             ref="setup.py:18-25"),
        Fact("pyproject declares numpy, opencv-python and mujoco>=3.0.0,<3.9.0", source="upstream_code",
             ref="pyproject.toml:27-39"),
        Fact("OnTheGroundPanda places its base for the living_room_table workspace", source="upstream_code",
             ref="libero/libero/envs/robots/on_the_ground_panda.py:47-52"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch, and the last observation stays readable")
    #: The fidelity contract of the fake as deployed.  The fake is a physics-free placeholder; the real MuJoCo
    #: contract is selected only by the sim backend (``fidelity_by_backend`` below).
    fidelity = {
        "engine": "libero:coffee_table_manipulation",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the upstream seed calls np.random.seed(seed) (bddl_base_domain.py:162-163) and the placement "
                     "samplers draw from numpy's generator; the fake reseeds Python's random.Random, so a seed "
                     "repeats the fake's state hashes but the fake and upstream do not share a random stream or a "
                     "physics model",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a physics-free stand-in: it keeps three end-effector coordinates and a tick count, "
            "moves them by a placeholder gain, and integrates no rigid-body dynamics, contacts, actuators, "
            "sensors, cameras or noise; the upstream environment builds a robosuite/MuJoCo world",
            "the observation is a placeholder dictionary with the three robot keys the clone's "
            "get_robot_state_vector names (bddl_base_domain.py:826-829); the real observation also carries object "
            "observations and the agentview/robot0_eye_in_hand camera images that the wrapper enables by default "
            "(bddl_base_domain.py:51 and :67-69), and its array lengths depend on the BDDL task and the camera "
            "configuration",
            "there is no fixed timestep in the clone: control_freq is a constructor option with default 20 "
            "(bddl_base_domain.py:63) and the physics step comes from the robosuite model, so the fake's timestep_ms "
            "is 0 and ticks count control steps, not physics steps",
            "the action vector's shape is a constructor option (the wrapper's default controller is OSC_POSE, "
            "env_wrapper.py:17); the fake accepts any non-empty numeric vector and the README example uses seven "
            "zeros (README.md:131)",
            "the BDDL file selects the objects, placements and goal predicates; the fake parses no BDDL file and "
            "never reports success (done is always false and reward is always 0.0)",
            "snapshot and restore are not offered by this package",
            "the fake implements a placeholder end-effector update and no MuJoCo step, contact, actuator or camera; "
            "its outputs were not compared with the simulator's observations or trajectories",
            "no physical device is modelled and nothing was validated against hardware",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  Only the sim backend selects it: the factory
    #: builds the clone's OffScreenRenderEnv (env_wrapper.py:152-161) on the README's libero_10 task 0
    #: (libero_suite_task_map.py:38-39), whose TASK_MAPPING entry is Libero_Living_Room_Tabletop_Manipulation
    #: (libero_living_room_tabletop_manipulation.py:11-12, env_wrapper.py:49-59); it is a MuJoCo/robosuite world
    #: (bddl_base_domain.py:37) with the wrapper's OSC_POSE controller (env_wrapper.py:17), 20 control steps per
    #: second (bddl_base_domain.py:63) and the wrapper's 128x128 offscreen cameras (env_wrapper.py:31-36, :152-161).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco==3.1.6 (sim.lock.json:99), robosuite==1.4.0 (sim.lock.json:145); "
                      "pyproject.toml:23 pins robosuite==1.4.0 and pyproject.toml:39 allows mujoco>=3.0.0,<3.9.0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset forwards the seed through env_wrapper.py:133-134 to np.random.seed "
                         "(bddl_base_domain.py:162-163). bddl_base_domain.py:731-777 runs the reset samplers from "
                         "that NumPy state and does not control every dependency RNG. The saved fresh-endpoint run "
                         "diverged at the reset (point 0) on both the observation and the state hash",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: MuJoCo integrates rigid-body dynamics with contacts through robosuite's SingleArmEnv "
                "(bddl_base_domain.py:13 imports mujoco, :37 subclasses SingleArmEnv). Actuator, contact and sensor "
                "settings are the upstream living-room task and model settings. The task selects "
                "scenes/libero_living_room_tabletop_base_style.xml "
                "(libero_living_room_tabletop_manipulation.py:28-31). That scene sets contact parameters "
                "solimp, solref and friction on its geoms, and density as a mass and inertia input "
                "(libero_living_room_tabletop_base_style.xml:43; MuJoCo 3.1.6 geom density is the material "
                "density used to compute geom mass and inertia, "
                "https://mujoco.readthedocs.io/en/3.1.6/XMLreference.html#body-geom-density). The pinned scene "
                "file shows no actuator or sensor elements. The loop at bddl_base_domain.py:478-490 registers "
                "the Python observables. Those settings were not validated against a physical arm",
                "reset forwards the seed through env_wrapper.py:133-134 to np.random.seed "
                "(bddl_base_domain.py:162-163), and bddl_base_domain.py:731-777 runs the reset samplers. Those lines "
                "do not control every dependency RNG. The saved fresh-endpoint run diverged at the reset (point 0) "
                "on both the observation and the state hash, so determinism is none",
                "the wrapper enables camera observations and the offscreen renderer and names the agentview and "
                "robot0_eye_in_hand cameras at 128x128 (bddl_base_domain.py:51, :58; env_wrapper.py:31-36, "
                ":152-161). Object observations default on (bddl_base_domain.py:52). The factory leaves "
                "initialization_noise=None (env_wrapper.py:19, forwarded at :61). The launcher default is OSMesa "
                "(MHS/sdk/src/mhs/simenv.py:129-135 sets MUJOCO_GL and PYOPENGL_PLATFORM to osmesa). Camera, "
                "contact, actuator and sensor calibration and noise fidelity were unvalidated",
                "the reset samples the object placements and calls mujoco.mj_step1 (bddl_base_domain.py:731-777). "
                "The sim factory passes hard_reset=False (env_wrapper.py:30, :72; bddl_base_domain.py:66, :152): a "
                "reset still runs robosuite's sim.reset() and _reset_internal and reuses the compiled model",
                "one protocol tick is one 20 Hz control call (env_wrapper.py:27, forwarded at :69; "
                "bddl_base_domain.py:63), nominally 50 ms. Locked robosuite 1.4.0 sets model_timestep to "
                "SIMULATION_TIMESTEP 0.002 s (robosuite/macros.py:11, "
                "https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/macros.py#L9-L11) and "
                "control_timestep to 1/control_freq (robosuite/environments/base.py:178-184), then each call loops "
                "int(control_timestep/model_timestep) physics steps (base.py:388), nominally 25 steps of 2 ms. The "
                "adapter does not count those steps, and the step output tick counts returned control calls, "
                "because the driver calls env.step once per tick and does not read the inner loop. A multi-tick "
                "request ends early when the returned done is task success and the driver stops the remaining "
                "ticks, and the call after the hidden horizon raises before another step",
                "the wrapper defaults horizon to 1000 and ignore_done to False (env_wrapper.py:28-29) and forwards "
                "both (env_wrapper.py:70-71). robosuite's step refuses a call when self.done is set "
                "(robosuite/environments/base.py:375-376, ValueError 'executing action in terminated episode') and "
                "_post_action sets self.done when timestep >= horizon and ignore_done is false (base.py:428-429; "
                "https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L375-L429). "
                "BDDLBaseDomain.step replaces the returned done with _check_success (bddl_base_domain.py:800-809), "
                "so the horizon is hidden from the receipt. This driver always publishes truncated false",
                "the sim task is the README's default libero_10 task 0 (libero_suite_task_map.py:38-39). "
                "env_wrapper.py:49-59 requires a BDDL problem, and the pinned tree has no coffee-table task to "
                "construct (bddl_generation_utils.py:411; bddl_base_domain.py:191-195)",
                "no wall-clock pacing (realtime_factor 0)",
            ],
        },
    }

    def fidelity_for(self, backend: str | None = None) -> dict[str, Any]:
        """The contract of the backend actually selected: the fake above, the real simulator's F1 for ``sim``."""

        selected = self.backend if backend is None else backend
        contract = deepcopy(dict(type(self).fidelity or {}))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, Mapping):
            contract.update(deepcopy(dict(override)))
        return contract

    def _driver_model(self):
        """Per-backend identity.  The class device id is the sim endpoint the gate overlay addresses.

        The acceptance gate keys its test overlay by the class device id
        (``mhs://localhost/libero-living-room-tabletop``): the overlay device is that hardware id, and the runtime
        then selects the entry with an exact device-id lookup.  The sim instance keeps the class id, so the
        seven-value schema and ``operator_required`` stay filled.  Serving the bound on a different id than the
        class used to leave every in-range step ``MHS.SAFETY.LIMITS_UNSET``.  The fake instance publishes
        ``libero-coffee-table``, main's original URI, so ``site-limits.example.json`` does not bind it.  The
        display name still names the task the factory builds.
        """

        model = super()._driver_model()
        if self.backend == "fake":
            model = deepcopy(model)
            model.device_id = "libero-coffee-table"
            return model
        if self.backend != "sim":
            return model
        model = deepcopy(model)
        model.display_name = "LIBERO living-room tabletop manipulation environment"
        model.model = "LIBERO Living Room Tabletop Manipulation"
        model.native_symbol = (
            "libero.libero.envs.problems.libero_living_room_tabletop_manipulation:"
            "Libero_Living_Room_Tabletop_Manipulation")
        step = model.binding("cap.world.step.v1")
        if step is None or not isinstance(step.input_schema, dict):
            return model
        properties = step.input_schema.get("properties")
        action_schema = properties.get("action") if isinstance(properties, dict) else None
        inner = action_schema.get("properties") if isinstance(action_schema, dict) else None
        values = inner.get("values") if isinstance(inner, dict) else None
        if isinstance(values, dict):
            values["minItems"] = ACTION_LENGTH
            values["maxItems"] = ACTION_LENGTH
        step.limits["action.values"] = "operator_required"
        step.operator_reasons["action.values"] = (
            "the pinned clone does not state the OSC_POSE env.step envelope: "
            "env_wrapper.py:17 names the controller and bddl_base_domain.py:800-809 "
            "forwards the action without clipping it; "
            "scripts/get_dataset_info.py:151-154 checks recorded dataset actions, "
            "not env.step")
        return model

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._tick = 0
        self._episode = 0
        self._seed = int(type(self).seed)
        self._observation_value: dict[str, Any] = {}
        self._reward = 0.0
        self._terminated = False

    def setup(self) -> None:
        """Start a fresh episode so the first read has a defined observation."""

        try:
            self.native.seed(self._seed)
            self._store_observation(self.native.reset())
        except Exception as exc:  # noqa: BLE001 - re-raised only on the sim backend, as the diagnostic above
            if self.backend != "sim":
                raise
            raise _sim_failure(exc, "setup") from exc
        self._tick = 0
        self._reward = 0.0
        self._terminated = False

    def teardown(self) -> None:
        close = getattr(self.native, "close", None)
        if callable(close):
            close()

    def _store_observation(self, observation: Any) -> None:
        value = _jsonable(observation)
        self._observation_value = value if isinstance(value, dict) else {"value": value}

    @read("observation", type="object",
          description="Last observation returned by the upstream environment's reset or step")
    def observation(self) -> dict[str, Any]:
        return self._observation_value

    @read("tick", type="integer", unit="1", description="Control steps applied since the last reset")
    def tick(self) -> int:
        return self._tick

    @read("seed", type="integer", unit="1", description="Seed supplied to the last reset")
    def seed_value(self) -> int:
        return self._seed

    @read("reward", type="number", unit="1", description="Reward of the last step (summed over its ticks)")
    def reward(self) -> float:
        return self._reward

    @read("terminated", type="boolean", description="Whether the last step reported the task as done")
    def terminated(self) -> bool:
        return self._terminated

    @action(cap="cap.world.reset.v1",
            description="Seed the environment and reset it to a fresh task start state",
            input={
                "seed": Field("integer", unit="1",
                              description="Seed passed to the environment's seed(); omit it to use the driver seed"),
                "options": Field("object",
                                 description="Accepted for the class contract; the upstream reset takes no options"),
            })
    def reset_world(self, seed: int | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
        del options
        applied = self._seed if seed is None else int(seed)
        self.native.seed(applied)
        self._store_observation(self.native.reset())
        self._seed = applied
        self._tick = 0
        self._episode += 1
        self._reward = 0.0
        self._terminated = False
        return {"observation": self._observation_value, "seed": applied}

    @action(cap="cap.world.step.v1",
            description="Apply one action vector per tick to the environment's step()",
            input={
                "ticks": Field("integer", unit="1",
                               description="Control steps to advance; the action is applied at every tick"),
                "action": Field("object", description="The action vector passed to the environment's step()",
                                properties={
                                    "values": Field(
                                        "array", items=Field("number", unit="1"),
                                        description="Numeric action vector of the configured controller"),
                                }),
            })
    def step(self, ticks: int, action: Mapping[str, Any]) -> dict[str, Any]:
        values = self._action_values(action)
        total = 0.0
        terminated = False
        observation: Any = self._observation_value
        for _ in range(int(ticks)):
            observation, step_reward, done, _info = self.native.step(values)
            total += float(step_reward)
            self._tick += 1
            terminated = bool(done)
            if terminated:
                break
        self._store_observation(observation)
        self._reward = total
        self._terminated = terminated
        return {
            "observation": self._observation_value,
            "tick": self._tick,
            "state_hash": _state_hash(self._observation_value, self._tick, self._reward, self._terminated),
            "reward": self._reward,
            "terminated": self._terminated,
            "truncated": False,
        }

    @staticmethod
    def _action_values(action: Mapping[str, Any]) -> list[float]:
        values = action.get("values") if isinstance(action, Mapping) else None
        if not isinstance(values, (list, tuple)) or not values:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               "action.values must be a non-empty numeric array")
        try:
            return [float(value) for value in values]
        except (TypeError, ValueError) as exc:
            raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                               "action.values must be a non-empty numeric array") from exc
