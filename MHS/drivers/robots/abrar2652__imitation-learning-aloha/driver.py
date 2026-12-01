"""OpenMHS driver for gh.abrar2652/imitation-learning-aloha: the Gym Aloha insertion environment.

The served environment is ``gym_aloha/AlohaInsertion-v0``, registered in the clone's ``gym_aloha/__init__.py:3-10``
with ``entry_point="gym_aloha.env:AlohaEnv"``, ``max_episode_steps=300``, and the registration kwargs
``obs_type="pixels"`` and ``task="insertion"``.  A GymnasiumDriver is configuration only: ``env_id`` names the
environment and the bridge derives the action and observation schemas from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` a 14-element vector bounded by
``Box(-1, 1, shape=(14,), float32)`` (six arm targets and a normalized gripper per arm, ``constants.py:30-48``);
``cap.world.reset.v1`` takes ``{seed, options}``, ``cap.world.seed.v1`` takes ``{seed}``, and the observation for the
``pixels`` mode is ``{"top": 480 x 640 x 3 uint8}`` (``env.py:56-66``).  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import gymnasium, dm_control or MuJoCo, so the ``fake`` backend is the package's own pure Python
stand-in (``fake.py``).  The ``sim`` backend is the registered environment: ``GymnasiumDriver`` imports ``env_module``
(``gym_aloha``, whose module body runs the three registrations at ``gym-aloha/gym_aloha/__init__.py:1-29``; the
insertion registration is at ``:3-10``) and then calls
``gymnasium.make("gym_aloha/AlohaInsertion-v0", obs_type="pixels", task="insertion")``, the same construction as the
registration (``gym-aloha/README.md:88-92``).  It is the package-specific default path through the
``GymnasiumDriver`` family (``MHS/sdk/src/mhs/driver/families.py:2139-2157,2168-2174``) and the bridge import and
``gymnasium.make`` (``MHS/sdk/src/mhs/bridge/gymnasium.py:2135-2152``); the package adds no ``host.py``, child
profile, custom wrapper, working-directory change or driver method.  Every observation call renders the three
480 x 640 images of the upstream task (``gym-aloha/gym_aloha/tasks/sim.py:95-97``) and the ``pixels`` mode carries
the top one (``gym-aloha/gym_aloha/env.py:188-197``); the bridge recognises the 480 x 640 x 3 uint8 Box as a frame
and serves its descriptor (``MHS/sdk/src/mhs/bridge/gymnasium.py:78-90``).  If a step starts the first episode, the
bridge first resets the environment (``MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258``); the native reset and step
both obtain rendered observations (``gym-aloha/gym_aloha/env.py:227-244``).  ``cap.world.step.v1`` declares a
50,000 ms execution budget (see ``STEP_MAX_DURATION_MS``); the budget changes no physics, observation, reward or
action.

The class-level ``fidelity`` describes the fake backend actually deployed (spec 05-fidelity FID-002): a kinematic F0
stand-in that integrates none of the upstream MuJoCo physics.  ``fidelity_by_backend["sim"]`` publishes the real MuJoCo
contract (F1: a dm_control rigid-body model at the 20 ms control timestep, ``constants.py:5-6``) instead of the fake's
F0 contract.  The recorded run uses Linux arm64 and Python 3.10 (``sim.lock.json`` ``environment.platform`` and
``.python``); the upstream declares Python ``^3.10`` (``gym-aloha/pyproject.toml:24-29``) and its lock lists CPython
3.10 linux/arm64 wheels (``gym-aloha/poetry.lock:324,773,826``).  The platform is a run choice.  The run record has no
Xvfb setting (``sim.lock.json``; ``MHS/schema/sim-lock.schema.json:25``).  The insertion environment renders RGB arrays
(``gym-aloha/gym_aloha/env.py:24-34,134-152``), with three 480 x 640 renders
(``gym-aloha/gym_aloha/tasks/sim.py:95-97``) of which the ``pixels`` mode publishes only the top frame
(``gym-aloha/gym_aloha/env.py:188-192``).  The run installs the pinned clone's ``./gym-aloha`` project
(``sim.lock.json`` ``environment.install``; ``gym-aloha/pyproject.toml:1-3,21,24-29,75-77``).  Every constant and rule
cites a line of the clone at the pinned commit ``4180b39b634420e614be283c9336c1a62e307499``.  Line numbers under
``MHS/`` refer to OpenMHS main at ``75188b9a``.  This package is model-authored and unreviewed: the acceptance gate
checks the fake backend, and sim.lock.json records the gate run of the sim backend on the real upstream.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

INIT = "gym-aloha/gym_aloha/__init__.py"
ENV = "gym-aloha/gym_aloha/env.py"
CONST = "gym-aloha/gym_aloha/constants.py"
UTILS = "gym-aloha/gym_aloha/utils.py"
SIM = "gym-aloha/gym_aloha/tasks/sim.py"

#: ``cap.world.step.v1`` is non-cancellable and declares a 50,000 ms binding execution budget under CORE-100
#: (``MHS/spec/core.md:231-235``).  The simulator acceptance record is ``sim.lock.json`` (``gate.digest``).  It is
#: the binding's execution budget, not a duration the upstream states and not a safety limit: it changes no
#: physics, observation, reward or action.
STEP_MAX_DURATION_MS = 50_000


class Aloha(GymnasiumDriver):
    device_id = "aloha-insertion"
    env_id = "gym_aloha/AlohaInsertion-v0"
    #: Importing the module runs the module-level register(...) calls for the three ids
    #: (gym-aloha/gym_aloha/__init__.py:1-29); the insertion registration is at :3-10 and the bridge imports the
    #: module before gymnasium.make on the sim path.  No separate backend entry or host is added.
    env_module = "gym_aloha"
    env_kwargs = {"obs_type": "pixels", "task": "insertion"}
    native = "gym_aloha.env:AlohaEnv"
    backends = {"fake": ".fake:FakeAlohaEnv"}
    #: Declaring the step action publishes ``long_running`` and ``max_duration_ms`` while the simulator family keeps
    #: the bridge-derived step input, including its required ``action``.  ``max_duration_ms`` is the binding's
    #: execution budget (CORE-100), not the class's 5 s default and not a safety limit; the action stays
    #: non-cancellable because the class constraint is non-cancellable and the bridge cannot interrupt the step.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    action_space_ref = f"{ENV}:127-132"
    display_name = "Gym Aloha bimanual insertion (AlohaInsertion-v0)"
    vendor, model = "abrar2652", "gym_aloha/AlohaInsertion-v0"
    tags = ["aloha", "bimanual", "insertion", "manipulation", "imitation-learning", "simulation", "gymnasium"]
    risk = "R0"
    facts = [
        Fact("gym_aloha/AlohaInsertion-v0 is registered with entry_point gym_aloha.env:AlohaEnv, "
             "max_episode_steps 300 and kwargs obs_type pixels and task insertion", source="upstream_code",
             ref=f"{INIT}:3-10"),
        Fact("Importing gym_aloha runs the module-level register(...) calls that create the three environment ids; "
             "the insertion registration names the entry point gym_aloha.env:AlohaEnv", source="upstream_code",
             ref=f"{INIT}:1-29"),
        Fact("The registered environment is nondeterministic: the registration says so because even seeded "
             "rendered observations are slightly different", source="upstream_code", ref=f"{INIT}:7-9"),
        Fact("For a task other than pick_and_place the action space is Box(low=-1, high=1, shape=(len(ACTIONS),), "
             "dtype=float32)", source="upstream_code", ref=f"{ENV}:126-132"),
        Fact("ACTIONS has 14 entries: six arm targets and a normalized gripper position per arm, with the gripper "
             "0 close and 1 open", source="upstream_code", ref=f"{CONST}:30-48"),
        Fact("pick_and_place uses the seven SINGLE_ARM_ACTIONS instead of the bimanual ACTIONS", source="upstream_code",
             ref=f"{ENV}:119-125"),
        Fact("With obs_type pixels the observation space is a Dict with one top Box of shape "
             "(observation_height, observation_width, 3), values 0 to 255 and dtype uint8", source="upstream_code",
             ref=f"{ENV}:56-66"),
        Fact("The default observation_width is 640 and observation_height is 480", source="upstream_code",
             ref=f"{ENV}:31-34"),
        Fact("The pixels observation keeps only the top camera frame from the raw observation",
             source="upstream_code", ref=f"{ENV}:188-197"),
        Fact("The task's get_observation renders top, angle and front_close at hardcoded height 480 and width 640 "
             "on every observation call", source="upstream_code", ref=f"{SIM}:95-97"),
        Fact("The simulation control timestep is DT = 0.02 seconds (50 Hz)", source="upstream_code",
             ref=f"{CONST}:5-6"),
        Fact("The insertion task loads gym_aloha/assets/bimanual_viperx_insertion.xml and the InsertionTask",
             source="upstream_code", ref=f"{ENV}:162-165"),
        Fact("reset takes the keyword arguments seed and options", source="upstream_code", ref=f"{ENV}:209"),
        Fact("A reset with a seed seeds the task RNG and samples the insertion peg and socket poses from that seed",
             source="upstream_code", ref=f"{ENV}:209-219"),
        Fact("The insertion reset samples the peg x uniformly from 0.1 to 0.2 and the socket x from -0.2 to -0.1, "
             "both y from 0.4 to 0.6 at z 0.05", source="upstream_code", ref=f"{UTILS}:18-43"),
        Fact("The insertion reward is 0, 1, 2 or 3 on the way and 4 when the pin is touched; the pin-touch check is "
             "the successful insertion", source="upstream_code", ref=f"{SIM}:203-222"),
        Fact("step returns the observation, reward, terminated, truncated and info; terminated is reward == 4, "
             "info is_success is the same test, and AlohaEnv itself always returns truncated False",
             source="upstream_code", ref=f"{ENV}:234-247"),
        Fact("The registered max_episode_steps is 300", source="upstream_code", ref=f"{INIT}:6"),
        Fact("render returns the top camera image from the MuJoCo physics", source="upstream_code",
             ref=f"{ENV}:134-152"),
        Fact("close does nothing in AlohaEnv", source="upstream_code", ref=f"{ENV}:249-250"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The seed command queues the seed for the next reset that omits an explicit seed; reset(seed=…) seeds the
    #: fake's random.Random directly.
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The real MuJoCo
    #: environment the sim backend opens is F1; its contract is published separately in
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "gym_aloha:AlohaInsertion-v0 (package fake: kinematic, no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed=...) seeds the fake's frame generator and cap.world.seed.v1 queues the seed for the "
                     "next reset that omits an explicit seed, so the same "
                     "seed and actions repeat its placeholder frame and score; it integrates no dynamics and makes "
                     "no bit-exact replay claim about the upstream MuJoCo renderer, whose registration marks the "
                     "environment nondeterministic (gym_aloha/__init__.py:7-9).",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the upstream is a MuJoCo/dm_control rigid-body model of two ViperX arms, a peg, a socket and a table; "
            "this package's fake is kinematic and models none of the contacts, friction, actuator dynamics or "
            "gravity, so it is an F0 stand-in for the F1 upstream model",
            "the fake's 20 ms timestep is the upstream control interval (constants.py:5-6) it stands in for; one "
            "tick is one placeholder transition and the fake integrates no simulated time",
            "the fake's top camera matches the 480 x 640 x 3 uint8 frame (env.py:56-66) and is served as a "
            "descriptor; the pixel bytes are a deterministic placeholder, not a MuJoCo render",
            "no wall-clock pacing: realtime_factor 0, ticks advance the fake's step counter only",
            "the fake's reset draws from Python's random.Random while upstream uses numpy RandomState and MuJoCo "
            "physics, so one seed does not give the same trajectory on the two",
            "the fake's success rule is a placeholder action threshold, not the upstream contact test between the "
            "red peg, the pin and the grippers (tasks/sim.py:177-222)",
            "snapshot and restore are not offered: AlohaEnv defines set_state but no get_state (env.py:252), so the "
            "bridge cannot offer the pair",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The fidelity contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  F1: a dm_control rigid-body model with contacts; the engine is the dm_control MuJoCo construction
    #: (gym-aloha/gym_aloha/env.py:3-4,162-165,183-185).  The upstream lock pins MuJoCo 2.3.7 and dm-control 1.0.14
    #: (gym-aloha/poetry.lock:267-268,764-765); the run constrains mujoco==2.3.7, dm-control==1.0.14, numpy<2,
    #: gymnasium==0.29.1 and dm-tree==0.1.8 (``sim.lock.json`` ``environment.constraints``), and
    #: ``environment.resolved`` records the deployed releases (mujoco 2.3.7, dm-control 1.0.14, numpy 1.26.4,
    #: gymnasium 0.29.1, dm-tree 0.1.8).  The clock is lockstep: reset and step advance the environment on command
    #: (gym-aloha/gym_aloha/env.py:227,234-237) and the bridge issues one native step per served tick
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282).  A full reset samples the insertion pose and resets the
    #: control environment (gym-aloha/gym_aloha/env.py:209-232); the insertion task restores arm positions, controls
    #: and both object poses (gym-aloha/gym_aloha/tasks/sim.py:160-170).  The default path accepts the upstream seed
    #: and options keywords and has no host ``reset_kwargs`` profile to check.  It is selected when the sim backend
    #: is opened and is not the fake's contract.
    fidelity_by_backend = {
        "sim": {
            "engine": "gym_aloha:AlohaInsertion-v0 (MuJoCo 2.3.7 via dm-control 1.0.14)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed=…) seeds the task RNG and insertion pose sampler. cap.world.seed.v1 queues "
                         "the seed for the next reset that omits an explicit seed "
                         "(gym-aloha/gym_aloha/env.py:209-219; gym-aloha/gym_aloha/utils.py:18-38; "
                         "MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3581-3596).",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the upstream renders top, angle and front_close at hardcoded height 480 and width 640 on every "
                "observation call (tasks/sim.py:95-97); the pixels mode carries only the top frame "
                "(env.py:188-197)",
                "Contacts use primitive peg and socket collision geometry with configured friction. Joint drives "
                "use position actuators with fixed gains and control ranges "
                "(gym-aloha/gym_aloha/assets/bimanual_viperx_insertion.xml:8-22,27-46; "
                "gym-aloha/gym_aloha/tasks/sim.py:177-209).",
                "One MHS tick issues one 20 ms dm_control call. The insertion MJCF inherits the MuJoCo integration "
                "interval and dm_control derives the substep count "
                "(gym-aloha/gym_aloha/env.py:183-185,234-237; gym-aloha/gym_aloha/assets/scene.xml:2). The pinned "
                "clone does not establish either value.",
                "No wall-clock pacing. Each call advances one control interval "
                "(gym-aloha/gym_aloha/env.py:183-185,234-247).",
                "`cap.world.step.v1` declares a non-cancellable 50,000 ms binding execution budget under CORE-100 "
                "(STEP_MAX_DURATION_MS); the budget changes no physics, observation, reward or action and is not a "
                "safety limit.",
                "The endpoint opens the registered environment in-process. OpenMHS latches the e-stop and fences "
                "new world calls. `AlohaEnv.close()` is a no-op "
                "(gym-aloha/gym_aloha/env.py:249-250; MHS/sdk/src/mhs/driver/families.py:2139-2157; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3250-3258,3272-3282,3852-3866).",
                "This backend exposes frame descriptors and has no MHS checkpoint profile. Upstream includes "
                "standalone file helpers and an environment setter "
                "(gym-aloha/gym_aloha/env.py:24-288,252; gym-aloha/state_io.py:12-14,31-47,52-68; "
                "MHS/sdk/src/mhs/driver/families.py:2104-2116,2186-2192).",
                "This package supplies no physical-device validation record for the insertion model (this "
                "fidelity declaration has no `validation` record; MHS/spec/05-fidelity.md:115-121).",
                "Upstream reports variation in rendered observations even after seeding "
                "(gym-aloha/gym_aloha/__init__.py:7-9).",
            ],
        },
    }
