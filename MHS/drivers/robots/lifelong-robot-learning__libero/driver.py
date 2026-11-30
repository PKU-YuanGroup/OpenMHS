"""OpenMHS driver for gh.lifelong-robot-learning/libero: the LIBERO ``OffScreenRenderEnv`` tabletop world.

The upstream is a robosuite/MuJoCo manipulation benchmark, not a hardware SDK.  The card's entry symbol
``libero.libero.envs.env_wrapper:OffScreenRenderEnv`` is a BDDL-driven *environment object*: the driver is a direct
``Driver`` over that object and serves the two ``cap.world.*`` classes that fit it.  ``cap.world.step.v1`` takes
``{ticks, action: {values: [seven numbers]}}``; one tick is one ``env.step`` (the clone's default ``control_freq`` of
20 means 50 ms of control time).  ``cap.world.reset.v1`` takes an optional ``seed``, calls ``env.seed(seed)`` and then
``env.reset()``.  The world resource publishes the low-dimensional observation the clone uses in
``get_robot_state_vector`` plus the reward, terminal flags, tick, episode and seed.  The device is simulated (R0): there
is no hardware backend and no e-stop path to a machine.  The seven action elements have no live bound in the clone.
The fake declares no action Limit, so without an operator overlay a zero action and an element of 1.1 both complete; with the example overlay explicitly loaded, 1.1 is rejected.  Only the sim backend marks ``action.values`` operator-required.

DEVIATION FROM THE CARD: the card names the ``MujocoDriver`` helper, but this upstream interface is the environment
object, not a bare MJCF file.  A ``MujocoDriver`` would load a model path and its fake would have to expose the
``mujoco`` module surface (``MjModel``, ``MjData``, ``mj_step``, ...), none of which is an attribute of
``OffScreenRenderEnv``; gate G7 checks the fake against the card's entry symbol.  This package therefore uses a direct
``Driver`` over ``OffScreenRenderEnv`` (the card's decision is already ``direct-driver``).

``backends`` names the package's own fake (a pure Python stand-in; see fake.py and the fidelity ``gaps``) and the
real environment behind ``"sim"``.  The sim factory builds the clone's own ``OffScreenRenderEnv`` on the kitchen BDDL
task this package cites (``env_wrapper.py:152-161``) with the constructor's own ``hard_reset=False`` option
(``env_wrapper.py:30``, forwarded at ``:72`` and ``bddl_base_domain.py:152``), so a reset still runs robosuite's
``sim.reset()`` and the clone's ``_reset_internal`` (placement sampling and ``mujoco.mj_step1``,
``bddl_base_domain.py:731-777``) but reuses the compiled model and the OSMesa render context the constructor created
instead of destroying and rebuilding them.  ``setup.py:16`` installs only ``find_packages()``, which returns no package
for this tree (the package
initializer is ``libero/libero/__init__.py:1`` under a top-level directory without ``__init__.py``), so the upstream's
own ``pip install -e .`` (``README.md:59-61``) keeps the tree at ``/src`` and the factory adds that source directory,
the operation the editable ``.pth`` performs.  The real MuJoCo/robosuite environment was not opened where this file was
written and no trajectory was compared with it.  Every Fact cites a line of the clone at the pinned commit
(8f1084e3132a39270c3a13ebe37270a43ece2a01).  This package is model-authored and unreviewed: the fake is checked here
and the orchestrator's ``--backend sim`` run is the check of the real environment.
"""

import os
import site
from collections.abc import Mapping
from copy import copy, deepcopy
from pathlib import Path

from mhs import canonical
from mhs.driver import Driver, DriverFailed, Fact, Field, Limit, action, read

ENV = "libero/libero/envs/env_wrapper.py"
BDDL = "libero/libero/envs/bddl_base_domain.py"
KITCHEN = "libero/libero/envs/problems/libero_kitchen_tabletop_manipulation.py"
BDDL_FILE = ("libero/libero/bddl_files/libero_10/"
             "KITCHEN_SCENE3_turn_on_the_stove_and_put_the_moka_pot_on_it.bddl")
README = "README.md"
REQUIREMENTS = "requirements.txt"
#: The low-dimensional observation members of the robosuite observation dict (bddl_base_domain.py:828).
OBS_KEYS = ("robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos")
ACTION_LENGTH = 7
#: No live OSC_POSE bound is stated: env_wrapper.py:17 names the controller, :47 loads it and :87-88 forwards the
#: action.  scripts/get_dataset_info.py:151-153 only raises on recorded dataset extrema.
ACTION_LIMIT = Limit.operator_required(
    "the pinned clone states no live OSC_POSE bound: env_wrapper.py:17 names the controller, :47 loads it and "
    ":87-88 forwards the action; scripts/get_dataset_info.py:151-153 only checks recorded dataset extrema")
#: The tree root of the gate's editable install: the run mounts the pinned export at /src (editable.txt).
SOURCE_ROOT = Path("/src")
#: The pinned checkout as it sits in the OpenMHS tree (only used when no /src mount is present).
CLONE = Path("robots/lifelong-robot-learning/libero")
#: The BDDL task of the driver's Facts (libero/libero/bddl_files/libero_10/...).
BDDL_SUITE = "libero_10"
BDDL_NAME = "KITCHEN_SCENE3_turn_on_the_stove_and_put_the_moka_pot_on_it.bddl"


def _sim_source_root() -> Path:
    """The pinned LIBERO tree the sim factory imports: the gate's /src mount, else the checkout beside this package."""
    candidates = [SOURCE_ROOT]
    here = Path(__file__).resolve()
    candidates.extend(parent / CLONE for parent in here.parents)
    for candidate in candidates:
        try:
            if (candidate / "libero" / "libero" / "__init__.py").is_file():
                return candidate
        except OSError:
            continue
    raise DriverFailed("MHS.DEVICE.NOT_READY",
                       f"the pinned LIBERO tree is not under {SOURCE_ROOT} or {CLONE.as_posix()}")


def _make_sim_env(**_options):
    """Build the real ``OffScreenRenderEnv`` on the kitchen BDDL task (``env_wrapper.py:152-161``).

    ``site.addsitedir`` adds the pinned tree the gate mounts at /src; that is the import-path entry the upstream's
    own editable install (``README.md:59-61``) normally writes.  The constructor's ``hard_reset=False`` option
    (``env_wrapper.py:30``) keeps the model and OSMesa context the constructor creates, which the reset reuses;
    reset still runs ``sim.reset()`` and ``_reset_internal`` (``bddl_base_domain.py:731-777``).  The config variable
    is set only when absent, to the clone's own ``libero/configs/config.yaml`` (``libero/libero/__init__.py:5-8``),
    so the import's existence check passes and the missing-file prompt at ``:65-94`` is never reached.  No file is
    written, no module attribute is assigned and the environment is constructed by its own class.
    """
    root = _sim_source_root()
    site.addsitedir(str(root))
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(root / "libero" / "configs"))
    os.environ.setdefault("MPLBACKEND", "Agg")  # env_wrapper.py:4 imports matplotlib.cm

    from libero.libero.envs import env_wrapper

    loaded = Path(env_wrapper.__file__).resolve()
    expected = (root / "libero" / "libero" / "envs" / "env_wrapper.py").resolve()
    if loaded != expected:
        raise DriverFailed("MHS.DEVICE.NOT_READY",
                           f"the sim backend imported {loaded}, not the pinned {expected}")
    bddl_file = loaded.parent.parent / "bddl_files" / BDDL_SUITE / BDDL_NAME
    if not bddl_file.is_file():
        raise DriverFailed("MHS.DEVICE.NOT_READY", f"the BDDL task file {bddl_file} is missing")
    return env_wrapper.OffScreenRenderEnv(bddl_file_name=str(bddl_file), hard_reset=False)


def _action_values(action_value):
    """The seven OSC_POSE values from the action object the capability schema describes."""
    values = action_value.get("values") if isinstance(action_value, Mapping) else action_value
    if not isinstance(values, (list, tuple)) or len(values) != ACTION_LENGTH:
        raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID",
                           f"action.values must be an array of {ACTION_LENGTH} numbers")
    try:
        return [float(value) for value in values]
    except (TypeError, ValueError) as exc:
        raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "action.values must contain only numbers",
                           ) from exc


class LiberoOffScreen(Driver):
    device_id = "libero"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    native = "libero.libero.envs.env_wrapper:OffScreenRenderEnv"
    #: ``sim`` is a callable, so the locked string backends stay the package-relative fake entry (gate G2 compares
    #: only an all-string mapping, and driver.lock.json is not this round's to change).
    backends = {"fake": ".fake:FakeOffScreenRenderEnv", "sim": _make_sim_env}
    display_name = "LIBERO OffScreenRenderEnv tabletop manipulation"
    vendor, model = "Lifelong Robot Learning", "LIBERO"
    tags = ["libero", "robosuite", "mujoco", "simulation", "manipulation", "reinforcement-learning"]
    facts = [
        Fact("ControlEnv reads the BDDL problem information and builds the robosuite task class "
             "TASK_MAPPING[problem_name] from the BDDL file", source="upstream_code", ref=f"{ENV}:49-56"),
        Fact("OffScreenRenderEnv forces has_renderer False and has_offscreen_renderer True before it builds the "
             "ControlEnv", source="upstream_code", ref=f"{ENV}:152-159"),
        Fact("ControlEnv.step passes the action straight to the robosuite environment", source="upstream_code",
             ref=f"{ENV}:87-88"),
        Fact("ControlEnv.reset calls env.reset() until it returns and retries when the environment raises "
             "RandomizationError", source="upstream_code", ref=f"{ENV}:90-101"),
        Fact("ControlEnv.seed delegates to env.seed(seed)", source="upstream_code", ref=f"{ENV}:133-134"),
        Fact("BDDLBaseDomain.seed calls np.random.seed(seed)", source="upstream_code", ref=f"{BDDL}:162-163"),
        Fact("ControlEnv.set_init_state loads the supplied state and regenerates the observations through "
             "regenerate_obs_from_state", source="upstream_code", ref=f"{ENV}:136-145"),
        Fact("ControlEnv.get_sim_state returns the flattened MuJoCo simulation state", source="upstream_code",
             ref=f"{ENV}:118-120"),
        Fact("ControlEnv.close closes the robosuite environment", source="upstream_code", ref=f"{ENV}:147-149"),
        Fact("ControlEnv defaults to the OSC_POSE controller", source="upstream_code", ref=f"{ENV}:17"),
        Fact("The dataset helper raises when any demonstration action element is outside [-1, 1]",
             source="upstream_code", ref="scripts/get_dataset_info.py:151-153"),
        Fact("ControlEnv defaults control_freq to 20 control steps per second, so one control step lasts 50 ms",
             source="upstream_code", ref=f"{ENV}:27"),
        Fact("ControlEnv defaults horizon to 1000", source="upstream_code", ref=f"{ENV}:28"),
        Fact("The default camera names are agentview and robot0_eye_in_hand with camera heights and widths 128",
             source="upstream_code", ref=f"{ENV}:31-36"),
        Fact("BDDLBaseDomain is the robosuite SingleArmEnv task base class", source="upstream_code",
             ref=f"{BDDL}:37"),
        Fact("The task base imports the mujoco Python bindings", source="upstream_code", ref=f"{BDDL}:13"),
        Fact("BDDLBaseDomain.step calls super().step(action) and then reports done as _check_success()",
             source="upstream_code", ref=f"{BDDL}:800-809"),
        Fact("BDDLBaseDomain.reward returns 1.0 when _check_success() and 0.0 otherwise, scaled by reward_scale",
             source="upstream_code", ref=f"{BDDL}:179-189"),
        Fact("BDDLBaseDomain._assert_problem_name requires the parsed problem name to equal the class name in "
             "lower case", source="upstream_code", ref=f"{BDDL}:191-195"),
        Fact("The robosuite observation vector of LIBERO concatenates robot0_gripper_qpos, robot0_eef_pos and "
             "robot0_eef_quat", source="upstream_code", ref=f"{BDDL}:828"),
        Fact("The README example constructs OffScreenRenderEnv from a BDDL file, seeds and resets it, sets an initial "
             "state, and steps a seven-element action that returns (obs, reward, done, info)",
             source="upstream_code", ref=f"{README}:116-130"),
        Fact("The Libero_Kitchen_Tabletop_Manipulation problem class is registered with register_problem and extends "
             "BDDLBaseDomain", source="upstream_code", ref=f"{KITCHEN}:11-12"),
        Fact("The kitchen BDDL file defines the problem LIBERO_Kitchen_Tabletop_Manipulation and its language "
             "instruction", source="upstream_code", ref=f"{BDDL_FILE}:1-3"),
        Fact("The clone pins robosuite 1.4.0 and bddl 1.0.1 as its simulation and BDDL dependencies",
             source="upstream_code", ref=f"{REQUIREMENTS}:10-11"),
        Fact("setup.py installs only the find_packages() packages and declares install_requires=[]",
             source="upstream_code", ref="setup.py:16-17"),
        Fact("The README installs the checkout with pip install -e .", source="vendor_doc", ref="README.md:59-61"),
        Fact("Importing libero.libero reads LIBERO_CONFIG_PATH or ~/.libero", source="upstream_code",
             ref="libero/libero/__init__.py:5-8"),
        Fact("Importing libero.libero prompts for and writes a config file when config.yaml is missing",
             source="upstream_code", ref="libero/libero/__init__.py:62-94"),
        Fact("The clone ships its own config.yaml under libero/configs", source="upstream_code",
             ref="libero/configs/config.yaml:1"),
        Fact("ControlEnv defaults hard_reset to True", source="upstream_code", ref=f"{ENV}:30"),
        Fact("ControlEnv forwards hard_reset to the robosuite task constructor", source="upstream_code",
             ref=f"{ENV}:72"),
        Fact("BDDLBaseDomain defaults hard_reset to True", source="upstream_code", ref=f"{BDDL}:66"),
        Fact("BDDLBaseDomain forwards hard_reset to SingleArmEnv", source="upstream_code", ref=f"{BDDL}:152"),
        Fact("BDDLBaseDomain._reset_internal samples the object placements and calls mujoco.mj_step1",
             source="upstream_code", ref=f"{BDDL}:731-777"),
        Fact("DIR_PATH is the directory of the imported module", source="upstream_code", ref=f"{BDDL}:24"),
        Fact("BDDLBaseDomain resolves its custom asset directory as DIR_PATH/../assets",
             source="upstream_code", ref=f"{BDDL}:122"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the package's fake as deployed (spec 05-fidelity section 2).  The fake is a
    #: physics-free pure Python stand-in, so its honest level is F0; the real MuJoCo/robosuite contract is selected
    #: only by the ``sim`` backend through ``fidelity_by_backend`` below.
    fidelity = {
        "engine": "custom:libero offscreen pure-Python fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "cap.world.reset.v1 calls env.seed(seed) and then env.reset(); upstream sets numpy's global "
                     "seed and draws the object placements from it, while this package's fake uses Python's "
                     "random.Random, so the same seed does not produce the same trajectory on the two",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a stand-in for the robosuite/MuJoCo environment: it integrates a placeholder "
            "first-order end-effector and gripper motion and models no contact, friction, mass, actuator, object "
            "placement or MuJoCo state",
            "the task predicate, the sparse task reward of bddl_base_domain.py:165-189 and the done flag from "
            "_check_success() are not modelled: the fake always returns reward 0.0 and done false",
            "the clone's default observation also carries the agentview and robot0_eye_in_hand camera images "
            "(128 x 128 x 3 each); the fake and this driver return only the low-dimensional robot0_eef_pos, "
            "robot0_eef_quat and robot0_gripper_qpos members, and the full camera arrays are NOT COVERED",
            "the real MuJoCo qpos/qvel layout is not modelled: the fake's get_sim_state returns nine placeholder "
            "numbers, not the flattened state of the task model",
            "the fake's step is one control step of 50 ms (the clone's default control_freq 20); the physics "
            "substeps MuJoCo performs inside that step are not modelled",
            "no wall-clock pacing and no rendering: realtime_factor 0, clock lockstep, and no "
            "cap.world.render.v1 binding",
            "snapshot and restore are not offered by this driver even though the clone exposes get_sim_state, "
            "set_state and set_init_state; no snapshot capability is bound",
            "no physical device is modelled and nothing was validated against hardware; no upstream simulator "
            "trajectory was compared with the fake",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  Only the ``sim`` backend selects it: the factory
    #: builds the clone's OffScreenRenderEnv (env_wrapper.py:152-161) on the kitchen BDDL task (BDDL_FILE:1-3), whose
    #: TASK_MAPPING entry is Libero_Kitchen_Tabletop_Manipulation (KITCHEN:11-12; env_wrapper.py:49-56).  It is a
    #: MuJoCo 3.1.6 world through robosuite 1.4.0 (sim.lock.json:65,82; bddl_base_domain.py:13,37) with the
    #: wrapper's OSC_POSE controller (env_wrapper.py:17), 20 control steps per second (env_wrapper.py:27, forwarded
    #: at :69) and 128x128 offscreen cameras (env_wrapper.py:31-36,152-161).  Determinism stays none: the saved
    #: compact observations and hashes agreed, and only the cited samplers' RNG routing was established.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 3.1.6 (robosuite 1.4.0)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "no determinism claim until the end-to-end seed path is sourced. The saved run's nine "
                         "compact observations and hashes agreed. Only the cited samplers' RNG routing was "
                         "established: BDDLBaseDomain.seed calls np.random.seed (bddl_base_domain.py:162-163), "
                         "_reset_internal samples placements from that generator (bddl_base_domain.py:731-777), "
                         "the region sampler draws with np.random.uniform and np.random.randint "
                         "(regions/base_region_sampler.py:80-107,179-182), and the open/close and turn on/off "
                         "samplers draw with np.random.uniform (regions/object_property_sampler.py:99,117). "
                         "Those lines do not cover robosuite's reset samplers or the observables updated inside "
                         "env.step",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: MuJoCo rigid-body dynamics with contacts through robosuite's SingleArmEnv "
                "(bddl_base_domain.py:37); actuator, contact and sensor parameters are those of the configured LIBERO kitchen task (KitchenTableArena table_friction (1, 0.005, 0.0001) at kitchen_arena.py:31, written onto the table collision geom at :86; built at bddl_base_domain.py:321-326), not "
                "identified or validated against a physical Panda arm",
                "the constructor enables camera observations and the offscreen renderer with agentview and "
                "robot0_eye_in_hand 128x128 cameras (env_wrapper.py:20,31-36,152-161); the driver publishes only the "
                "low-dimensional robot0_eef_pos, robot0_eef_quat and robot0_gripper_qpos members "
                "(bddl_base_domain.py:828), so the camera frames and object-state observables are not served",
                "the reset samples object placements from numpy's global generator and calls mujoco.mj_step1 "
                "(bddl_base_domain.py:731-777); it is a full reset of the task state, and the rendering is Mesa "
                "OSMesa software rendering, not a GPU renderer",
                "the sim factory passes the constructor's own hard_reset=False (env_wrapper.py:30,72; "
                "bddl_base_domain.py:66,152) so reset reuses the compiled model and OSMesa context the constructor "
                "created instead of destroying and rebuilding them",
                "no wall-clock pacing (realtime_factor 0, lockstep). A tick is one 20 Hz native env.step, and "
                "timestep_ms is that 50 ms control period: env_wrapper.py:27 defaults control_freq to 20 and :69 "
                "forwards it. The locked robosuite 1.4.0 (sim.lock.json:82) sets model_timestep from "
                "SIMULATION_TIMESTEP 0.002 s "
                "(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/macros.py#L9-L11) and one "
                "env.step runs int(control_timestep / model_timestep) sim.step calls "
                "(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L386-L393), "
                "nominally 25 steps of 2 ms. MuJoCo is 3.1.6 (sim.lock.json:65). Those inner steps are not counted "
                "and the step output's tick counts calls, because the driver only sees env.step's return and adds "
                "one tick per call. A call ends before any physics when robosuite's self.done is already set "
                "(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L375-L376); "
                "_post_action sets that flag from the horizon "
                "(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L428-L429; "
                "default horizon 1000 at env_wrapper.py:28). A multi-tick request stops after the call whose done "
                "is task success (bddl_base_domain.py:800-809; the driver breaks at that call and always returns "
                "truncated false). timing_by_backend is not declared",
                "the sim backend was not compared with a recorded upstream trajectory; contact, actuator, sensor "
                "and camera noise are not validated",
            ],
        },
    }

    def fidelity_for(self, backend=None):
        """The contract of the backend actually selected: the fake above, the real simulator's F1 for ``sim``."""
        selected = self.backend if backend is None else backend
        contract = deepcopy(dict(type(self).fidelity or {}))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, Mapping):
            contract.update(deepcopy(dict(override)))
        return contract

    # -- startup -------------------------------------------------------------
    def setup(self):
        """Open the environment at its deterministic start state and keep the first observation."""
        #: placeholder: the seed the driver uses before the first explicit reset
        self._seed = 0
        self._episode = 0
        self._tick = 0
        self._last_observation = None
        self._last_reward = 0.0
        self._terminated = False
        self._truncated = False
        self.native.seed(self._seed)
        self._last_observation = self._compact(self.native.reset())

    def teardown(self):
        """Close the environment this driver opened (``env_wrapper.py:147-149``); no other driver's client is touched."""
        close = getattr(self.native, "close", None)
        if callable(close):
            close()

    def _compact(self, observation):
        """Keep the low-dimensional members of the robosuite observation dict and make them JSON numbers."""
        if not isinstance(observation, Mapping):
            raise DriverFailed("MHS.DEVICE.FAULTED", "the environment returned no observation mapping")
        compact = {}
        for key in OBS_KEYS:
            value = observation.get(key)
            if value is None:
                continue
            try:
                compact[key] = [float(item) for item in value]
            except (TypeError, ValueError) as exc:
                raise DriverFailed("MHS.DEVICE.FAULTED",
                                   f"the environment observation member {key!r} is not numeric") from exc
        if not compact:
            raise DriverFailed("MHS.DEVICE.FAULTED",
                               f"the environment observation has none of the members {list(OBS_KEYS)}")
        return compact

    def _state_hash(self):
        """A digest of the state this driver publishes (the receipt's state hash is the server's own)."""
        return canonical.digest({
            "observation": self._last_observation,
            "tick": self._tick,
            "episode": self._episode,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
        })

    # -- resource state ------------------------------------------------------
    @read("observation", type="object",
          description="Last low-dimensional observation: robot0_eef_pos (3), robot0_eef_quat (4) and "
                      "robot0_gripper_qpos (2); camera images are not returned")
    def observation(self):
        return self._last_observation

    @read("reward", unit="1", description="Reward of the last step")
    def reward(self):
        return self._last_reward

    @read("terminated", type="boolean", description="Whether the task reported done on the last step")
    def terminated(self):
        return bool(self._terminated)

    @read("truncated", type="boolean", description="Whether the last step ended the episode without a task success")
    def truncated(self):
        return bool(self._truncated)

    @read("tick", type="integer", unit="1", description="Control steps since the last reset")
    def tick(self):
        return int(self._tick)

    @read("episode", type="integer", unit="1", description="Reset actions since the driver started")
    def episode(self):
        return int(self._episode)

    @read("seed", type="integer", unit="1", description="Seed used by the last reset")
    def seed(self):
        return int(self._seed)

    # -- capabilities --------------------------------------------------------
    @action(cap="cap.world.reset.v1", action_name="reset",
            description="Reset the environment to its task start state after applying the seed",
            input={"seed": Field("integer", unit="1",
                                 description="Seed passed to env.seed before env.reset; the last seed is reused when "
                                             "omitted")})
    def reset_world(self, seed=None):
        chosen = self._seed if seed is None else int(seed)
        self.check_cancelled()
        self.native.seed(chosen)
        observation = self.native.reset()
        self._seed = chosen
        self._episode += 1
        self._tick = 0
        self._last_reward = 0.0
        self._terminated = False
        self._truncated = False
        self._last_observation = self._compact(observation)
        return {"observation": self._last_observation, "seed": chosen}

    @action(cap="cap.world.step.v1", action_name="step",
            description="Advance the environment by a bounded number of control steps with one seven-element "
                        "OSC_POSE action",
            input={
                "ticks": Field("integer", unit="1",
                               description="Control steps to advance; the action is applied at every step"),
                "action": Field("object", description="The OSC_POSE action applied at every step",
                                properties={"values": Field(
                                    "array", items=Field("number", unit="1"), length=ACTION_LENGTH,
                                    description="Seven OSC_POSE numbers: end-effector delta x, y, z, rotation "
                                                "x, y, z and the gripper command")}),
            })
    def step_world(self, action, ticks=1):
        values = _action_values(action)
        if self._terminated or self._truncated:
            raise DriverFailed("MHS.DEVICE.PRECONDITION_UNMET",
                               "the episode has ended; reset the environment before stepping")
        total_reward = 0.0
        for _ in range(int(ticks)):
            self.check_cancelled()
            observation, reward, done, _info = self.native.step(values)
            self._tick += 1
            self._last_observation = self._compact(observation)
            self._last_reward = float(reward)
            self._terminated = bool(done)
            self._truncated = False
            total_reward += self._last_reward
            if self._terminated:
                break
        return {
            "observation": self._last_observation,
            "reward": total_reward,
            "terminated": bool(self._terminated),
            "truncated": bool(self._truncated),
            "tick": int(self._tick),
            "state_hash": self._state_hash(),
        }

    def _driver_model(self):
        """The class model, with ``action.values`` operator-required only on the sim backend.

        The shared field declares no bound, so without an operator overlay the fake completes a zero action and
        an action element of 1.1.  With the example overlay explicitly loaded, 1.1 is rejected, as it was when
        that overlay was loaded on the previous revision.  The sim backend still has no live OSC_POSE bound in
        the clone, so its served model marks that path operator-required.  The cached class model is not mutated.
        """
        model = type(self).driver_model()
        if self.backend != "sim":
            return model
        copied = copy(model)
        bindings = []
        for binding in model.bindings:
            if binding.capability_id != "cap.world.step.v1":
                bindings.append(binding)
                continue
            step = copy(binding)
            step.limits = dict(binding.limits)
            step.limits["action.values"] = "operator_required"
            step.operator_reasons = dict(binding.operator_reasons)
            step.operator_reasons["action.values"] = ACTION_LIMIT.reason
            bindings.append(step)
        copied.bindings = bindings
        return copied
