"""OpenMHS driver for gh.vcl-hnu/surgvla: the SurRoL ECMReach-v0 environment (a Gymnasium family driver).

The upstream repository is SurgVLA-Bench, built on the SurRoL laparoscopic surgical simulator.  This package serves
one of its registered Gym environments, ``ECMReach-v0`` (surrol/gym/__init__.py:43-47), whose entry class is
``surrol.tasks.ecm_reach:ECMReach``.  It is a simulated R0 device: the environment is a PyBullet scene, no hardware
backend is declared, and its action space (a 3-D velocity box from -1 to 1) is the only bound.

The card's family-config decision is right for this environment: all three served capabilities come from the
Gymnasium bridge (``cap.world.step.v1``, ``cap.world.reset.v1``, ``cap.world.seed.v1``).  The bridge derives the
action contract from the environment's ``gym.spaces.Box``, so the driver declares no limit of its own.

``backends`` names the package's pure-Python fake (fake.py).  A backend name that it does not list (``sim``) is served
by importing ``env_module`` and calling legacy ``gym.make("ECMReach-v0")`` through the family driver.  Importing
``surrol.gym`` is what registers the id (surrol/gym/__init__.py:1,43-47); a normal ``pip install .`` of this tree
installs only the ``surrol`` package (setup.py:11-13) and omits the ``surrol.gym``/``surrol.tasks``/``surrol.robots``
subpackages and ``surrol/assets``, so the sim install is editable as README.md:35 documents (work/sim-fix
editable.txt).  The real environment connects PyBullet in DIRECT mode when ``render_mode`` is not ``human``
(surrol/gym/surrol_env.py:38-42), so it is headless.

The fake and the real environment have different contracts: the class-level ``fidelity`` describes the kinematic fake
(F0), and ``fidelity_by_backend["sim"]`` publishes the PyBullet environment's contract (F1).  This package is
model-authored and unreviewed: the fake backend is checked here, and the sim backend's evidence is the orchestrator's
``--backend sim`` run, never an MHS-Device level and never a claim that a human checked it.

Every fact cites a line of the clone at the pinned commit 9446d6544757830c8ad184a5faadcde5cd2e4905.
"""

from mhs.driver import Fact, GymnasiumDriver

SURROL_ENV = "surrol/gym/surrol_env.py"
ECM_ENV = "surrol/tasks/ecm_env.py"
ECM_REACH = "surrol/tasks/ecm_reach.py"
ECM_ROBOT = "surrol/robots/ecm.py"
GYM_INIT = "surrol/gym/__init__.py"
#: Sim profile and step notes.  One control call is 24 physics steps of 1000/240 ms
#: (surrol/tasks/ecm_env.py:47-48, surrol/gym/surrol_env.py:102, surrol/utils/pybullet_utils.py:18-20),
#: a 100 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 1000/240 ms (Bullet m_physicsDeltaTime(1./240.) at "
    "PhysicsServerCommandProcessor.cpp:1749 of d3afe76132fc76b0f9b2359cbaef47a3766e7fbb; "
    "surrol/utils/pybullet_utils.py:18-20). One control call integrates 24 physics steps "
    "(surrol/tasks/ecm_env.py:47-48; surrol/gym/surrol_env.py:102), a 100 ms control period. "
    "timestep_ms is that control period. The step output counts control ticks; "
    "the physics steps inside a tick are not counted."
)


class SurgVLAECMReach(GymnasiumDriver):
    device_id = "surgvla-ecm-reach"
    env_id = "ECMReach-v0"
    #: Importing this module executes the legacy gym register(...) calls at surrol/gym/__init__.py:1,43-47; the id
    #: is absent from the registry before that import, which is the NameNotFound the last sim run reported.
    env_module = "surrol.gym"
    native = "surrol.tasks.ecm_reach:ECMReach"
    backends = {"fake": ".fake:FakeECMReachEnv"}
    action_space_ref = f"{SURROL_ENV}:77"
    display_name = "SurRoL ECMReach-v0 (laparoscopic ECM reach)"
    vendor, model = "vcl-hnu", "SurgVLA-Bench / ECMReach-v0"
    tags = ["surgical-robotics", "laparoscopy", "ecm", "reach", "reinforcement-learning", "simulation", "gymnasium",
            "pybullet", "surrol", "surgvla"]
    facts = [
        Fact("ECMReach-v0 is registered with entry point surrol.tasks.ecm_reach:ECMReach and "
             "max_episode_steps=50", source="upstream_code", ref=f"{GYM_INIT}:43-47"),
        Fact("Importing surrol.gym executes the module-level register(...) calls: line 1 imports register from "
             "gym.envs.registration and the rest of the module body registers every SurRoL id, including "
             "ECMReach-v0 at lines 43-47", source="upstream_code", ref=f"{GYM_INIT}:1"),
        Fact("The constructor connects a PyBullet DIRECT client unless render_mode is 'human', so the default "
             "construction opens no window", source="upstream_code", ref=f"{SURROL_ENV}:31-42"),
        Fact("On the DIRECT path the constructor loads the eglRenderer plugin through pkgutil and p.loadPlugin",
             source="upstream_code", ref=f"{SURROL_ENV}:45-48"),
        Fact("Ecm.URDF_PATH is ASSET_DIR_PATH/ecm/ecm.urdf and ASSET_DIR_PATH is the assets directory beside "
             "surrol/const.py", source="upstream_code", ref=f"{ECM_ROBOT}:59"),
        Fact("ASSET_DIR_PATH is os.path.join(os.path.dirname(surrol/const.py), 'assets')",
             source="upstream_code", ref="surrol/const.py:3-4"),
        Fact("ECMReach._env_setup loads sphere/sphere.urdf from ASSET_DIR_PATH",
             source="upstream_code", ref=f"{ECM_REACH}:25-26"),
        Fact("setup.py passes packages=['surrol'] and declares no package_data or include_package_data, so a "
             "normal wheel installs only surrol/const.py and omits the registered subpackages and assets",
             source="upstream_code", ref="setup.py:11-24"),
        Fact("The README installs the checkout with pip install -e .", source="vendor_doc", ref="README.md:35"),
        Fact("The ECM action size is 3", source="upstream_code", ref=f"{ECM_ENV}:25"),
        Fact("The action space is a Box from -1.0 to 1.0 with one bound per action element",
             source="upstream_code", ref=f"{SURROL_ENV}:77"),
        Fact("ECMReach selects the dmove action mode", source="upstream_code", ref=f"{ECM_REACH}:11"),
        Fact("In dmove mode the action is scaled by 0.01 and added to the RCM position, then sent through the ECM "
             "inverse kinematics", source="upstream_code", ref=f"{ECM_ENV}:138-145"),
        Fact("The ECMReach workspace limits are ((0.45, 0.55), (-0.05, 0.05), (0.60, 0.70))",
             source="upstream_code", ref=f"{ECM_REACH}:12"),
        Fact("A reset draws the goal uniformly from the workspace limits", source="upstream_code",
             ref=f"{ECM_REACH}:29-34"),
        Fact("The ECM starts at (0.45, 0.05, 0.70): the workspace lower x, upper y and upper z",
             source="upstream_code", ref=f"{ECM_REACH}:12-22"),
        Fact("The success threshold is 0.005 m: DISTANCE_THRESHOLD is 0.005 and SCALING is 1.0",
             source="upstream_code", ref=f"{ECM_ENV}:27-31"),
        Fact("The sparse reward is 0 on success and -1 otherwise: compute_reward is _is_success - 1",
             source="upstream_code", ref=f"{ECM_ENV}:73-77"),
        Fact("The observation is a Dict with the keys observation, achieved_goal and desired_goal",
             source="upstream_code", ref=f"{ECM_ENV}:118-122"),
        Fact("ECMReach sets has_object to False, so object_pos is empty and the observation vector is the 6-value "
             "robot state", source="upstream_code", ref=f"{ECM_ENV}:42-116"),
        Fact("The step returns (observation, reward, done, info) and done is always False",
             source="upstream_code", ref=f"{SURROL_ENV}:109-119"),
        Fact("A reset rebuilds the scene, resamples the goal and returns the observation",
             source="upstream_code", ref=f"{SURROL_ENV}:121-141"),
        Fact("EcmEnv sets the step duration to 0.1 s", source="upstream_code", ref=f"{ECM_ENV}:48"),
        Fact("SurRoLEnv.step advances the simulation by step(self._duration)", source="upstream_code",
             ref=f"{SURROL_ENV}:102"),
        Fact("The simulation loop calls p.stepSimulation() int(duration * 240) times, i.e. 240 physics steps per "
             "simulated second", source="upstream_code", ref="surrol/utils/pybullet_utils.py:18-20"),
        Fact("The environment's seed() stores numpy's generator and returns [seed]", source="upstream_code",
             ref=f"{SURROL_ENV}:160-162"),
        Fact("The goal draw uses numpy's global random generator (np.random.rand)",
             source="upstream_code", ref=f"{ECM_REACH}:32"),
        Fact("The ECM has 4 degrees of freedom and its end-effector link index is 4", source="upstream_code",
             ref=f"{ECM_ROBOT}:60-62"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch; the last observation and tick stay readable")
    #: Fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The upstream environment is a
    #: PyBullet rigid-body scene (F1, published separately in ``fidelity_by_backend["sim"]``); the package's delivered
    #: fake is an analytic kinematic stand-in with no dynamics, so it declares F0 and discloses the difference here.
    fidelity = {
        "engine": "analytic:kinematic (fake.py)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's random.Random and the kinematic step is deterministic, so one "
                     "seed and one action sequence repeat a trajectory; upstream's seed() stores a numpy Generator "
                     "that _sample_goal does not use (it draws from the global numpy RNG), so the fake's seeded goal "
                     "stream is a stand-in, not upstream's",
        },
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the deployed backend is a pure Python kinematic stand-in: it runs no rigid-body dynamics, contacts or "
            "inverse kinematics; it moves the end effector by action * 0.01 m and holds the orientation at zero, so "
            "its trajectories are not the upstream ones (the upstream model is PyBullet rigid-body dynamics with "
            "contacts and ECM inverse kinematics, surrol/gym/surrol_env.py:93-119 and surrol/tasks/ecm_env.py:125-145)",
            "the seed path is a stand-in: upstream seed() stores numpy's generator but _sample_goal uses the global "
            "numpy RNG (surrol/tasks/ecm_reach.py:32), so the fake seeds its own random.Random instead",
            "one fake step is one kinematic transition and does not model the 24 physics substeps: the published "
            "timestep_ms stays the 1000/240 ms physics interval, the upstream control period is 100 ms "
            "(surrol/tasks/ecm_env.py:48) and one env.step calls p.stepSimulation() 24 times "
            "(surrol/gym/surrol_env.py:102, surrol/utils/pybullet_utils.py:18-20); no wall-clock pacing is "
            "modelled and realtime_factor is 0",
            "the fake loads no URDF assets and offers no rendering; it returns a zero orientation placeholder where "
            "the upstream reports the PyBullet ECM pose",
            "snapshot and restore are not offered: the fake and the upstream environment expose no get_state/set_state",
            "the sim backend is the real PyBullet environment, declared by ``fidelity_by_backend['sim']``; it was not "
            "executed in this authoring session, so the orchestrator's ``--backend sim`` run is its evidence",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002), selected when the bridge opens the sim backend.
    #: Importing surrol.gym registers ECMReach-v0 (surrol/gym/__init__.py:1,43-47); gym.make then constructs
    #: surrol.tasks.ecm_reach:ECMReach over PyBullet.  README.md:35 installs the tree editable so the subpackages
    #: setup.py:11-13 omits and the assets under surrol/assets (surrol/const.py:3-4, surrol/robots/ecm.py:59) are
    #: importable.  The class-level ``fidelity`` above still describes the kinematic fake (F0).
    #: physics_ticks_v1 is not declared on sim.  A normal step is 24 physics steps of Bullet's 1/240 s
    #: ``m_physicsDeltaTime`` and reset integrates 60 warm-up steps, but the constructed environment stores
    #: ``_duration`` and ``cid`` and has no physics-timestep attribute and no physics-clock attribute the bridge
    #: can read.  ``timestep_ms`` is the 100 ms control period (24 times 1000/240 ms) so that ticks times
    #: timestep_ms is simulated time.  The profile operating_notes and the step notes name both numbers.  The
    #: fake backend is not listed here and keeps its 1000/240 ms timestep.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "no determinism claim. The reset goal is a uniform draw: ECMReach._sample_goal draws the desired "
                         "goal with np.random.rand across the workspace (surrol/tasks/ecm_reach.py:29-34). "
                         "SurRoLEnv.seed stores a different generator (surrol/gym/surrol_env.py:160-162) that "
                         "_sample_goal never reads, and the bridge's legacy reset calls env.seed(seed) before "
                         "env.reset() (MHS/sdk/src/mhs/bridge/gymnasium.py:3594-3600), so reusing a reset seed does "
                         "not fix the goal draw. The supplied run is a two-endpoint comparison (equal_observed "
                         "false, claim_refuted false). FID-019's five-run distribution test (N >= 5, min/max/mean) "
                         "is missing.",
            },
            "timestep_ms": 100.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1: PyBullet rigid-body dynamics with ECM link collision geometry "
                "(surrol/assets/ecm/ecm.urdf:91-96,121-126,151-156) and a ground plane "
                "(surrol/gym/surrol_env.py:66 and :131; the robot is loaded fixed-base with "
                "flags=URDF_MAINTAIN_LINK_ORDER and no self-collision flag, surrol/robots/arm.py:56-60). "
                "Goal contact, tissue contact and hardware calibration are outside the model: the goal sphere "
                "is visual-only (surrol/assets/sphere/sphere.urdf:7-20), and the pinned source declares no tissue "
                "model and no validation against a physical ECM. The joints are driven by PyBullet's "
                "position-control motor with default gains (surrol/robots/arm.py:136-152) through ECM inverse "
                "kinematics (surrol/tasks/ecm_env.py:138-145, surrol/robots/arm.py:251-269); no sensor or noise "
                "model is declared",
                "no determinism claim: the reset goal is a uniform draw, and SurRoLEnv.seed stores "
                "gym.utils.seeding.np_random (surrol/gym/surrol_env.py:160-162), but ECMReach._sample_goal draws "
                "from numpy's global generator (surrol/tasks/ecm_reach.py:29-34), so reusing a reset seed does not "
                "fix the goal draw. The supplied run is a two-endpoint comparison. FID-019's five-run distribution "
                "test is missing",
                "no wall-clock pacing (realtime_factor 0, lockstep). A tick is one control call that integrates 24 "
                "physics steps of 1000/240 ms, a 100 ms control period, and timestep_ms names that control period "
                "(EcmEnv sets _duration to 0.1 at surrol/tasks/ecm_env.py:47-48; SurRoLEnv.step calls "
                "step(self._duration) at surrol/gym/surrol_env.py:102; step() runs int(duration * 240) "
                "p.stepSimulation() calls at surrol/utils/pybullet_utils.py:18-20; the engine timestep is Bullet's "
                "m_physicsDeltaTime(1./240.) at "
                "https://github.com/bulletphysics/bullet3/blob/d3afe76132fc76b0f9b2359cbaef47a3766e7fbb/examples/SharedMemory/PhysicsServerCommandProcessor.cpp#L1749, "
                "the PyBullet 3.2.7 tree, recorded at sim.lock.json:35,62; the served constructor and reset do not "
                "call setTimeStep). The physics steps inside a tick are not counted and the step output counts "
                "control ticks (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282, :3467-3468), because the constructed "
                "environment gives the bridge a control duration and a client id and no readable physics clock "
                "(self.cid at surrol/gym/surrol_env.py:39-42, self._duration at surrol/gym/surrol_env.py:91 and "
                "surrol/tasks/ecm_env.py:48), and construction and reset each integrate 60 warm-up steps with "
                "step(0.25), with p.resetSimulation on reset (surrol/gym/surrol_env.py:72-75, :121-135)",
                "reset is partial: native physics is rebuilt (p.resetSimulation, the plane and _env_setup, "
                "surrol/gym/surrol_env.py:121-141) while the goal-ID list persists and grows. obj_ids is created "
                "only in the constructor (surrol/gym/surrol_env.py:67); ECMReach._env_setup appends a goal id on "
                "every setup and _sample_goal_callback then uses index 0 (surrol/tasks/ecm_reach.py:24-39). Reset "
                "returns the bare observation (surrol/gym/surrol_env.py:141). step returns the legacy four-value "
                "(observation, reward, done, info) (surrol/gym/surrol_env.py:109-119), and gym.make's TimeLimit at "
                "max_episode_steps=50 (surrol/gym/__init__.py:43-47) reports the episode limit as done, which the "
                "bridge maps to terminated rather than truncated (MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028)",
                "snapshot and restore are not offered: the driver declares no checkpoint profile, and the served "
                "classes define no get_state/set_state pair (searched surrol/gym/surrol_env.py:23-240, "
                "surrol/tasks/ecm_env.py:1-172, surrol/tasks/ecm_reach.py:1-60, surrol/robots/ecm.py:1-207 and "
                "surrol/robots/arm.py:1-329)",
                "rendering is not part of the served contract: the constructor loads the EGL plugin on the DIRECT "
                "path (surrol/gym/surrol_env.py:45-48), but SurRoLEnv.render (surrol/gym/surrol_env.py:148-158) is "
                "never called (the bridge passes render_mode only when configured and declares no render/image "
                "capability, MHS/sdk/src/mhs/bridge/gymnasium.py:1178-1181) and no visual or camera fidelity is "
                "claimed",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        """Name both periods on the sim profile and the step capability.

        The family writes operating_notes and the step binding's timing notes only from a physics_ticks_v1
        descriptor. This backend does not declare one: the constructed environment stores ``_duration`` and
        ``cid`` and has no readable physics clock, and reset integrates 60 warm-up steps. The notes name the
        1000/240 ms physics timestep and the 100 ms control period. They are not written for the fake.
        """
        super()._fill_model(model, instance, problems)
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        step.title = _SIM_STEP_NOTE
        step.semantics = {"notes": _SIM_STEP_NOTE}
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
