"""OpenMHS driver for gh.carlosferrazza/humanoid-bench: the ``h1-stand-v0`` Gymnasium environment.

HumanoidBench registers one Gymnasium environment per robot and task (``humanoid_bench/__init__.py:5-21``).
This package targets ``h1-stand-v0``: the H1 humanoid without hands standing still.  ``humanoid_bench.env:
HumanoidEnv`` is the card's AST-confirmed entry class; it wraps a MuJoCo model in a Gymnasium environment and
``HumanoidEnv.step`` delegates to ``self.task.step`` (``humanoid_bench/env.py:226-227``).

A GymnasiumDriver is configuration only.  The bridge derives the whole contract from the environment's
spaces: ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` bounded by the ``Box(-1, 1)``
that ``HumanoidEnv`` installs (``humanoid_bench/env.py:162-166``), ``cap.world.reset.v1`` takes ``{seed,
options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python analytic stand-in (fake.py).  The ``sim`` backend is the
real upstream: importing ``humanoid_bench`` runs the module-level registration loop and registers
``h1-stand-v0`` (``humanoid_bench/__init__.py:1-21``), then the bridge calls ``gymnasium.make("h1-stand-v0")``
with ``render_mode=None``, overriding the constructor's ``rgb_array`` default (``humanoid_bench/env.py:114``);
``HumanoidEnv`` loads ``h1_pos_stand.xml`` from the package's ``assets`` directory
(``humanoid_bench/env.py:123-130``).  The
upstream README installs the checkout editable (``README.md:30``), and the tree is installed that way because
``setup.py:31`` uses ``find_packages()`` with no ``package_data`` (``setup.py:23-35``): the normal wheel leaves
out ``humanoid_bench/dmc_deps`` and ``humanoid_bench/envs`` (imported at ``humanoid_bench/env.py:9-16`` and
``:27-56``) and the XML assets.  The driver never imports or patches the clone itself.

The ``fidelity`` attribute describes the analytic fake (F0), and ``fidelity_by_backend["sim"]`` gives the real
MuJoCo environment's contract (F1), so the endpoint on the real simulator does not publish the fake's contract.
This package is model-authored and unreviewed: this session did not install or run the upstream; the
orchestrator's sim run is the evidence for the sim path, and the fake gate's evidence is ``contract_checked``.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "humanoid_bench/__init__.py"
ENV = "humanoid_bench/env.py"
TASKS = "humanoid_bench/tasks.py"
ROBOTS = "humanoid_bench/robots.py"
LOCOMOTION = "humanoid_bench/envs/basic_locomotion_envs.py"
STAND_XML = "humanoid_bench/assets/envs/h1_pos_stand.xml"
#: Sim profile and step notes.  One control call is frame_skip 10 physics steps of 2 ms
#: (humanoid_bench/assets/envs/h1_pos_stand.xml:2, humanoid_bench/tasks.py:10, :60-62,
#: humanoid_bench/env.py:150-153), a 20 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 2 ms (humanoid_bench/assets/envs/h1_pos_stand.xml:2); one control call integrates "
    "frame_skip 10 physics steps (humanoid_bench/tasks.py:10, :60-62; humanoid_bench/env.py:150-153), "
    "a 20 ms control period. timestep_ms is that control period. The step output counts control ticks; "
    "the physics steps inside a tick are not counted."
)


class H1Stand(GymnasiumDriver):
    device_id = "humanoid-bench-h1-stand"
    env_id = "h1-stand-v0"
    env_module = "humanoid_bench"          # importing it runs register(...) at humanoid_bench/__init__.py:5-21
    env_kwargs = {"render_mode": None}     # overrides the constructor's rgb_array default
                                           # (humanoid_bench/env.py:114); no viewer at humanoid_bench/tasks.py:25-26
    native = "humanoid_bench.env:HumanoidEnv"
    backends = {"fake": ".fake:FakeHumanoidStand"}
    display_name = "HumanoidBench H1 stand (h1-stand-v0)"
    vendor, model = "carlosferrazza/humanoid-bench", "h1-stand-v0"
    tags = ["humanoid", "humanoid-bench", "mujoco", "stand", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("h1-stand-v0 is registered by the loop that registers one <robot>-<task>-v0 environment for every "
             "robot and task, with entry point humanoid_bench.env:HumanoidEnv and the task's max_episode_steps",
             source="upstream_code", ref=f"{INIT}:5-21"),
        Fact("Importing humanoid_bench runs the registration loop; before that import the id is not in the registry",
             source="upstream_code", ref=f"{INIT}:1-21"),
        Fact("The environment id h1-stand-v0 is documented in the benchmark's environment list",
             source="vendor_doc", ref="README.md:131"),
        Fact("The README installs the checkout with pip install -e .", source="vendor_doc", ref="README.md:30"),
        Fact("HumanoidEnv's constructor takes render_mode and defaults it to rgb_array",
             source="upstream_code", ref=f"{ENV}:109-114"),
        Fact("Task.__init__ creates the renderer viewer only when render_mode is not None",
             source="upstream_code", ref=f"{TASKS}:25-26"),
        Fact("The H1 robot has dof 26", source="upstream_code", ref=f"{ROBOTS}:1-2"),
        Fact("The Stand observation space is a Box from -inf to +inf with shape (robot.dof * 2 - 1,)",
             source="upstream_code", ref=f"{LOCOMOTION}:40-44"),
        Fact("The observation concatenates qpos and qvel into one flat vector", source="upstream_code",
             ref=f"{TASKS}:32-36"),
        Fact("HumanoidEnv replaces the controller space with a Box from -1 to 1 of the model's actuator shape",
             source="upstream_code", ref=f"{ENV}:162-166"),
        Fact("The model path is built as envs/{robot}_{control}_{task}.xml under the assets directory, so "
             "h1-stand-v0 loads envs/h1_pos_stand.xml", source="upstream_code", ref=f"{ENV}:123-130"),
        Fact("The registration loop uses control pos for every robot except g1 and digit", source="upstream_code",
             ref=f"{INIT}:5-9"),
        Fact("The h1_pos model has 19 position actuators in its actuator block", source="upstream_code",
             ref="humanoid_bench/assets/robots/h1_pos.xml:231-251"),
        Fact("The stand model's MuJoCo timestep is 0.002 s", source="upstream_code", ref=f"{STAND_XML}:2"),
        Fact("Task.frame_skip is 10, so one environment step advances 10 physics frames", source="upstream_code",
             ref=f"{TASKS}:10"),
        Fact("Task.step calls do_simulation with frame_skip", source="upstream_code", ref=f"{TASKS}:60-62"),
        Fact("The default episode limit is 1000 steps", source="upstream_code", ref=f"{TASKS}:12"),
        Fact("The Stand task sets _move_speed = 0 and success_bar = 800", source="upstream_code",
             ref=f"{LOCOMOTION}:100-102"),
        Fact("The stand reward is small_control * stand_reward * dont_move", source="upstream_code",
             ref=f"{LOCOMOTION}:67-76"),
        Fact("The episode terminates when the root height qpos[2] is below 0.2", source="upstream_code",
             ref=f"{LOCOMOTION}:96-97"),
        Fact("Task.step always returns truncated=False; truncation is not performed by the task",
             source="upstream_code", ref=f"{TASKS}:69"),
        Fact("HumanoidEnv.step delegates to self.task.step(action)", source="upstream_code", ref=f"{ENV}:226-227"),
        Fact("A reset restores the keyframe, adds uniform noise of +-randomness to qpos and returns the task's "
             "reset observation", source="upstream_code", ref=f"{ENV}:229-242"),
        Fact("The default reset randomness is 0.01", source="upstream_code", ref=f"{ENV}:64"),
        Fact("seed(seed) calls numpy.random.seed(seed)", source="upstream_code", ref=f"{ENV}:244-245"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop the runtime refuses step and reset until "
                  "mhs.safety.reset clears the latch, and the last world state stays readable")
    #: No ``timing_by_backend`` entry for sim.  One ``HumanoidEnv.step`` is one control call of ``frame_skip``
    #: 10 physics steps of the 2 ms scene timestep (``humanoid_bench/tasks.py:10``, ``:60-62``,
    #: ``humanoid_bench/env.py:150-153``, ``humanoid_bench/assets/envs/h1_pos_stand.xml:2``).  Gymnasium 0.29.1
    #: stores ``model``, ``data`` and ``frame_skip`` and calls ``mj_step`` with ``nstep`` equal to that
    #: frame_skip (``setup.py:8``).  MuJoCo 3.1.6 ``mj_step`` calls ``mj_checkPos`` and ``mj_checkVel``, which
    #: call ``mj_resetData`` on a bad qpos or qvel (``setup.py:12``), and the bridge would account the call from
    #: the net ``data.time`` delta only (``MHS/sdk/src/mhs/bridge/gymnasium.py:3376-3410``), so physics ticks
    #: inside the call are not declared.  ``timestep_ms`` on the sim contract is the 20 ms control period.
    #: The fake backend is not listed here and keeps its 20 ms environment-step contract.
    #: The contract of the analytic fake this package deploys (spec 05-fidelity F0), not of the upstream MuJoCo
    #: environment; ``fidelity_by_backend["sim"]`` below is the real environment's contract.
    fidelity = {
        "engine": "analytic:humanoid-bench h1-stand fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds Python's random.Random from reset(seed) or cap.world.seed.v1, so one seed "
                     "and one action sequence repeat a fake trajectory; upstream seeds numpy's generator from the "
                     "same seed (humanoid_bench/env.py:229-242), but the two random streams are not the same, so a "
                     "seed gives different states on the fake and upstream",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake is a kinematic analytic state update, not a physics simulation: it models no rigid-body "
            "dynamics, contacts, collisions, actuator forces or sensors, and its constants other than the 20 ms "
            "step are placeholders",
            "the fake does not reproduce the MuJoCo keyframe start state or numpy's random stream: reset draws "
            "Python random.Random noise for a repeatable stand-in, so a seed gives different states than upstream",
            "the fake does not model the stand reward, the 0.2 m termination height, the 1000-step episode limit "
            "or the frame_skip=10 integration; it returns terminated=False and truncated=False",
            "no physical device is modelled and the benchmark was never validated against one",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  Importing humanoid_bench registers h1-stand-v0
    #: (humanoid_bench/__init__.py:1-21); gymnasium.make builds humanoid_bench.env:HumanoidEnv with the registration
    #: kwargs and render_mode=None, overriding the constructor's rgb_array default (humanoid_bench/env.py:114), so
    #: Task.__init__ creates no viewer (humanoid_bench/tasks.py:25-26); the scene's includes and meshes are resolved
    #: relative to that source file (humanoid_bench/env.py:123-130,
    #: humanoid_bench/assets/envs/h1_pos_stand.xml:5-7).  The scene sets a 2 ms MuJoCo timestep
    #: (humanoid_bench/assets/envs/h1_pos_stand.xml:2).  One control call integrates frame_skip=10 of those steps,
    #: a 20 ms control period (humanoid_bench/tasks.py:10, :60-62, humanoid_bench/env.py:150-153);
    #: timestep_ms names that control period, and the profile operating_notes and the step notes name both
    #: numbers.  Reset routing passes the seed to env.reset
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2179); the state hash includes the episode count
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2225-2228), so the seeded native reset path publishes no
    #: determinism kind.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:h1-stand-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset routing passes a supplied seed to env.reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2179) and HumanoidEnv.reset_model draws uniform "
                         "qpos noise from self.np_random (humanoid_bench/env.py:229-242). The state hash includes "
                         "the episode count (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2225-2228). The saved "
                         "fresh-endpoint comparison on 2026-11-29 matched state hashes and observations for one "
                         "seeded command sequence; that match is not a broader replay claim, because a later reset "
                         "on the same endpoint increments the episode count, so no determinism kind is claimed",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: MuJoCo rigid-body dynamics with contacts (mujoco 3.1.6, setup.py:12), not F2/F3: the "
                "position actuators are ideal MuJoCo servos with configured gains, force ranges and control "
                "ranges (humanoid_bench/assets/robots/h1_pos.xml:16-34, :231-251), not identified motor/gear "
                "dynamics; the scene sets no contact friction, solref or solimp, so MuJoCo's contact defaults "
                "apply (humanoid_bench/assets/common/floor.xml:1-6, "
                "humanoid_bench/assets/robots/h1_pos.xml:1-251); the "
                "observation returns ideal qpos and qvel with no sensor-noise model "
                "(humanoid_bench/tasks.py:32-36), and the model was never validated against a physical H1",
                "a tick is one control call, nominally ten 2 ms physics steps: HumanoidEnv.step delegates to "
                "Task.step, which runs do_simulation for the environment frame_skip of 10 "
                "(humanoid_bench/env.py:150-153, :226-227; humanoid_bench/tasks.py:10, :60-62), and Gymnasium "
                "0.29.1 MujocoEnv stores model, data and frame_skip and calls mj_step with nstep equal to that "
                "frame_skip of the scene timestep 0.002 s (setup.py:8; humanoid_bench/assets/envs/h1_pos_stand.xml:2; "
                "gymnasium 0.29.1 gymnasium/envs/mujoco/mujoco_env.py:72-77, :398-401), a 20 ms control period. "
                "The physics steps inside a tick are not counted and the step output counts control ticks, because "
                "MuJoCo 3.1.6 mj_step calls mj_checkPos and mj_checkVel, which call mj_resetData when qpos or qvel "
                "is bad (setup.py:12; mujoco 3.1.6 src/engine/engine_forward.c:51-75, :1065-1070), and the bridge "
                "samples only the net data.time delta across that opaque call "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3376-3410). The task supplies reward and termination and "
                "returns truncated=False; the registered 1,000-control-step time limit can truncate the served "
                "episode without resetting it (humanoid_bench/tasks.py:64-69, :12, "
                "humanoid_bench/__init__.py:16-20, humanoid_bench/envs/basic_locomotion_envs.py:46-97)",
                "no seeded determinism claim: the reset noise comes from self.np_random "
                "(humanoid_bench/env.py:237-238). The state hash includes the episode count "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761, :2225-2228). The saved fresh-endpoint test "
                "matched, while later resets on one endpoint increment the episode count, so a second reset "
                "changes the hash even when the native trajectory repeats",
                "reset restores keyframe 0, calls mj_forward and adds uniform qpos noise of +/-0.01 from the seeded "
                "numpy generator (humanoid_bench/env.py:64, :229-242); it is a full reset of the model state, not a "
                "replay of the previous episode",
                "snapshot and restore are not offered: this driver declares no json_state_v1 checkpoint profile "
                "for the sim backend, so the bridge does not bind cap.world.snapshot.v1 or cap.world.restore.v1",
                "rendering is not exercised: the driver passes render_mode=None (driver.py:54), overriding the "
                "constructor default rgb_array (humanoid_bench/env.py:114), so Task.__init__ does not create a "
                "viewer (humanoid_bench/tasks.py:25-26); cap.world.render.v1 is unbound",
                "the task is the registered h1-stand-v0 only (humanoid_bench/__init__.py:5-21, README.md:131), not "
                "the other robot/task worlds",
                "no wall-clock pacing: realtime_factor 0 and only ticks advance simulated time",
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
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
