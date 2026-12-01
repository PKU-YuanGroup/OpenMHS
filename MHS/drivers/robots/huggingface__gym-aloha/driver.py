"""OpenMHS driver for gh.huggingface/gym-aloha: the ALOHA bimanual manipulation environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the whole
contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{values: [...]}`` bounded element by element by the 14-element ``Box(low=-1, high=1)`` of ``AlohaEnv``,
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0):
there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The configuration is the insertion environment: ``task="insertion"`` is the ``task`` of the kwargs that
``gym_aloha/__init__.py:10`` registers and ``obs_type="pixels_agent_pos"`` is the observation the README documents at
``README.md:95`` (the registered default is ``pixels``, ``gym_aloha/__init__.py:10``).  The second registered
environment, ``gym_aloha/AlohaTransferCube-v0`` (``gym_aloha/__init__.py:13-21``), runs the same class with the
``transfer_cube`` task; this package serves one environment, so switching means changing ``env_id`` and ``env_kwargs``.

The ``fake`` backend is the package's own pure Python environment (fake.py), because the fake run must not open MuJoCo
or a GL context.  The ``sim`` backend is the implicit ``gymnasium.make(env_id, **env_kwargs)`` path of
``GymnasiumDriver.open_native``: ``env_module = "gym_aloha"`` makes the bridge import the registering module before the
make (``gym_aloha/__init__.py:1-21``), and the installed upstream package supplies MuJoCo and dm_control. The checked
deployment uses MuJoCo 3.8.1 through dm-control 1.0.41, as recorded in ``sim.lock.json`` under ``environment.resolved``
(the pinned ``pyproject.toml:26,28`` gives the dependency ranges).  The real step returns a hardcoded 480 x 640 top
frame (``gym_aloha/tasks/sim.py:86-96``, ``gym_aloha/env.py:138-148``); the binding declares a 50,000 ms execution
budget (``STEP_MAX_DURATION_MS``) above the catalogue's 5,000 ms class bound. ``AlohaEnv.close()`` is a no-op
(``gym_aloha/env.py:189-190``); while the software e-stop latch is engaged, the binding refuses step, reset and seed
calls and the state remains readable (``MHS/sdk/src/mhs/bridge/gymnasium.py:2199-2204,3271-3282,3852-3869``).

The class-level ``fidelity`` attribute is the complete fidelity contract of the fake backend as deployed (spec
05-fidelity FID-002): the fake integrates no dynamics, so it is F0.  ``fidelity_by_backend["sim"]`` publishes the real
MuJoCo environment's F1 contract instead.  Upstream values cite the pinned clone at commit
bd3325740ea8d1c97411c41ea1e0f4ce0a7de8da; SDK behavior cites OpenMHS main, and deployment inputs cite ``sim.lock.json``.
Line numbers under `MHS/` refer to OpenMHS main at `75188b9a`.  The checked environment is ``linux/arm64`` with Python
3.10, ``pip install .`` and an empty constraints list (``sim.lock.json``, ``environment``).  Upstream declares its
dependencies at ``pyproject.toml:24-29`` and uses Poetry packaging at ``pyproject.toml:1-3,21,75-77``. Upstream CI runs
Linux with EGL (``.github/workflows/test.yml:24-34``); it supplies no requirement for ARM64. This package is
model-authored and unreviewed: the acceptance gate checks the fake backend, and sim.lock.json records the gate run of
the sim backend on the real upstream.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

#: ``cap.world.step.v1`` has a 5,000 ms class bound (MHS/spec/capabilities.json:421-423).  The real environment's
#: ``get_observation`` renders three hardcoded 480 x 640 frames on every observation (gym_aloha/tasks/sim.py:86-96)
#: and ``pixels_agent_pos`` keeps the top one (gym_aloha/env.py:138-148).  The binding declares a 50,000 ms
#: execution budget (CORE-100, MHS/spec/core.md:231-235).  It is not a duration the upstream states and not a safety
#: limit; it changes no physics, observation, reward or action.
STEP_MAX_DURATION_MS = 50_000


class Aloha(GymnasiumDriver):
    device_id = "aloha"
    env_id = "gym_aloha/AlohaInsertion-v0"
    #: Importing gym_aloha runs the module-level register(...) calls that create the two ids
    #: (gym_aloha/__init__.py:1-21), exactly as the quickstart imports the package before gym.make (README.md:28-30).
    env_module = "gym_aloha"
    env_kwargs = {"task": "insertion", "obs_type": "pixels_agent_pos"}
    native = "gym_aloha.env:AlohaEnv"
    backends = {"fake": ".fake:FakeAlohaEnv"}
    #: The step is declared long-running; see STEP_MAX_DURATION_MS for the package budget.
    #: ``cancellable=False`` is the class constraint (MHS/spec/capabilities.json:421-423) and the
    #: synchronous bridge cannot interrupt a native step.  The fake backend declares the same budget.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    action_space_ref = "gym_aloha/env.py:86"
    display_name = "gym-aloha ALOHA bimanual simulation (AlohaInsertion-v0)"
    vendor, model = "Hugging Face", "gym-aloha 0.1.4"
    tags = ["aloha", "bimanual", "manipulation", "reinforcement-learning", "simulation", "mujoco", "gymnasium"]
    facts = [
        Fact("Importing gym_aloha runs the module-level register(...) calls that create the two environment ids: "
             "the module imports gymnasium's register at line 1 and calls register at lines 3 and 13",
             source="upstream_code", ref="gym_aloha/__init__.py:1-21"),
        Fact("reset accepts the keyword arguments seed and options", source="upstream_code", ref="gym_aloha/env.py:150"),
        Fact("The action space is a Box with low -1 and high 1 shaped by the ACTIONS list", source="upstream_code",
             ref="gym_aloha/env.py:86"),
        Fact("ACTIONS lists six absolute arm joints and then the normalized gripper position (0 close, 1 open), for "
             "the left arm and then for the right arm", source="upstream_code", ref="gym_aloha/constants.py:29-47"),
        Fact("The control timestep DT is 0.02 and FPS is 50; the comment on the DT line derives 50 hz from it",
             source="upstream_code", ref="gym_aloha/constants.py:4-5"),
        Fact("The simulation's control timestep is that DT, passed to the dm_control Environment as control_timestep",
             source="upstream_code", ref="gym_aloha/env.py:133-135"),
        Fact("The observation of obs_type pixels_agent_pos is a Dict of a nested pixels Dict whose top member is a "
             "uint8 Box of 0 to 255 shaped observation_height x observation_width x 3, and an agent_pos Box between "
             "-1000.0 and 1000.0", source="upstream_code", ref="gym_aloha/env.py:64-84"),
        Fact("observation_width defaults to 640 and observation_height to 480", source="upstream_code",
             ref="gym_aloha/env.py:30-31"),
        Fact("The observation image is rendered 480 high and 640 wide from the top camera", source="upstream_code",
             ref="gym_aloha/tasks/sim.py:92"),
        Fact("get_observation renders three 480 x 640 frames (top, angle and vis) on every observation call, "
             "regardless of the AlohaEnv observation_width and observation_height", source="upstream_code",
             ref="gym_aloha/tasks/sim.py:86-96"),
        Fact("pixels_agent_pos copies only the top frame into the observation and carries the joint positions as "
             "agent_pos", source="upstream_code", ref="gym_aloha/env.py:138-148"),
        Fact("The gripper observation is the finger position normalized by normalize_puppet_gripper_position, so 0 "
             "is closed and 1 is open", source="upstream_code", ref="gym_aloha/constants.py:94-97"),
        Fact("The start qpos is waist 0, shoulder -0.96, elbow 1.16, forearm roll 0, wrist angle -0.3, wrist rotate "
             "0 and fingers 0.02239 and -0.02239 for each arm", source="upstream_code",
             ref="gym_aloha/constants.py:50-67"),
        Fact("reset(seed) seeds the task's random generator and replaces its numpy RandomState with RandomState(seed)",
             source="upstream_code", ref="gym_aloha/env.py:153-156"),
        Fact("The object poses are drawn uniformly: the peg x from 0.1 to 0.2, the socket x from -0.2 to -0.1, both "
             "y from 0.4 to 0.6 and both z from 0.05 to 0.05", source="upstream_code", ref="gym_aloha/utils.py:20-38"),
        Fact("step returns terminated = is_success = (reward == 4), truncated False and an info carrying is_success",
             source="upstream_code", ref="gym_aloha/env.py:180-187"),
        Fact("The InsertionTask reward is 1 when both grippers touch peg and socket, 2 when neither object touches "
             "the table, 3 when the peg touches a socket and 4 when the red peg touches the pin", source="upstream_code",
             ref="gym_aloha/tasks/sim.py:208-219"),
        Fact("The TransferCubeTask reward rises from 1 to 4 with the right gripper, the lift, the left gripper and a "
             "transfer that leaves the table", source="upstream_code", ref="gym_aloha/tasks/sim.py:140-149"),
        Fact("AlohaInsertion-v0 registers AlohaEnv with max_episode_steps 300, obs_type pixels and task insertion, and "
             "AlohaTransferCube-v0 registers the same class with task transfer_cube", source="upstream_code",
             ref="gym_aloha/__init__.py:3-21"),
        Fact("Both registered environments set nondeterministic True because even after seeding the rendered "
             "observations are slightly different", source="upstream_code", ref="gym_aloha/__init__.py:7-9"),
        Fact("The state observation type is not implemented: obs_type state raises NotImplementedError",
             source="upstream_code", ref="gym_aloha/env.py:46-47"),
        Fact("close does nothing", source="upstream_code", ref="gym_aloha/env.py:189-190"),
    ]
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the stop is the runtime's software latch (the upstream "
                  "close does nothing, gym_aloha/env.py:189-190, so there is no native stop); the environment state "
                  "is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The fake integrates no
    #: dynamics, so it is F0 (an analytic kinematic stand-in).  The real MuJoCo environment the sim backend opens is
    #: F1; its complete contract is published separately in ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:gym_aloha fake stand-in",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's object poses come from Python's random.Random seeded by reset(seed) or "
                     "cap.world.seed.v1, and its commanded joint targets become the state without integration, so "
                     "one seed repeats a trajectory; the upstream registers nondeterministic True because the "
                     "rendered observations still differ slightly (gym_aloha/__init__.py:7-9), and the fake draws "
                     "its poses with Python's random.Random instead of numpy's RandomState (gym_aloha/utils.py:9 "
                     "and :24), so a seed gives different poses on the two",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no MuJoCo rigid-body physics of the two ViperX arms in the scenes of gym_aloha/assets: the fake has "
            "no contacts, friction, actuators, sensors or noise model, and no camera physics",
            "the fake backend does not integrate any dynamics: the commanded joint targets and the unnormalized "
            "gripper positions become the state, so the contact-based reward (gym_aloha/tasks/sim.py:174-219) is "
            "always 0 and a success (reward 4) can never be observed there",
            "the fake's image matches the 480 x 640 x 3 uint8 render shape (gym_aloha/tasks/sim.py:92) and is "
            "served as a descriptor; one pixel carries a colour derived from the seeded peg pose, and it is not a "
            "picture of the scene",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (DT 0.02 s, "
            "gym_aloha/constants.py:4) only",
            "snapshot and restore are not offered: the fake and AlohaEnv expose no get_state or set_state",
            "the fake backend was not compared with the upstream environment; its object poses come from Python's "
            "random.Random instead of numpy's RandomState, and its action is a list where AlohaEnv asserts a "
            "one-dimensional numpy array (gym_aloha/env.py:174)",
        ],
    }
    #: The real environment's contract.  Upstream behavior cites the pinned clone; SDK behavior cites OpenMHS main at
    #: 75188b9a, and deployment inputs cite ``sim.lock.json``.  The checked deployment uses MuJoCo 3.8.1 through
    #: dm-control 1.0.41 (``sim.lock.json``, ``environment.resolved``).  MuJoCo is built through dm_control and the
    #: insertion scene (gym_aloha/env.py:3-4,116-119,133-136).  The control timestep is DT
    #: (gym_aloha/constants.py:4-5, passed at gym_aloha/env.py:133-135); one MHS tick is one control call
    #: (gym_aloha/env.py:173-177; MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3282).  Reset passes its seed directly to
    #: the insertion pose sampler, which uses a local NumPy RandomState(seed) for both draws
    #: (gym_aloha/env.py:161-166; gym_aloha/utils.py:18-43); cap.world.seed.v1 queues a seed for the next reset
    #: without an explicit seed (MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3581-3596).  The full reset samples the
    #: poses, invokes reset and initializes arm positions, controls and object positions (gym_aloha/env.py:158-171;
    #: gym_aloha/tasks/sim.py:157-167); the signature accepts seed and options, and the body uses seed and leaves
    #: options unused (gym_aloha/env.py:150-156).  Control calls are synchronous and not wall-clock paced
    #: (gym_aloha/env.py:108-110,133-135,173-187; MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3282), so the clock is
    #: lockstep.  Observation dimensions size the declared Box and public render() uses the visualization dimensions
    #: (gym_aloha/env.py:64-84,88-106); the task observation renders are fixed at 480 x 640
    #: (gym_aloha/tasks/sim.py:86-96).  The F1 value is supported by the MuJoCo construction
    #: (gym_aloha/env.py:116-119) and the task's computed contacts (gym_aloha/tasks/sim.py:174-219).  No checkpoint
    #: profile is configured (MHS/sdk/src/mhs/bridge/gymnasium.py:2185-2192,2206-2214), and AlohaEnv exposes no public
    #: checkpoint API (gym_aloha/env.py:21-190).  ``AlohaEnv.close()`` is a no-op and the in-process binding refuses
    #: step, reset and seed calls while the software e-stop latch is engaged (gym_aloha/env.py:189-190;
    #: MHS/sdk/src/mhs/bridge/gymnasium.py:2199-2204,3271-3282,3852-3869).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:gym_aloha/AlohaInsertion-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) passes its seed directly to the insertion pose sampler, which uses a local "
                         "NumPy RandomState(seed) for both draws (gym_aloha/env.py:161-166, "
                         "gym_aloha/utils.py:18-43); cap.world.seed.v1 queues a seed for the next reset without an "
                         "explicit seed (MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3581-3596); the rendered "
                         "observations still differ slightly after seeding (gym_aloha/__init__.py:7-9), so no "
                         "determinism kind is claimed",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The model uses MuJoCo position servos and idealized joint-position and RGB observations. The "
                "served observation path adds no sensor noise model "
                "(gym_aloha/assets/bimanual_viperx_insertion.xml:27-46; gym_aloha/assets/scene.xml:28-32; "
                "gym_aloha/tasks/sim.py:60-69,86-96; gym_aloha/env.py:143-148).",
                "The scene inherits global solver options and sets explicit contact parameters on the peg and "
                "socket geometries (gym_aloha/assets/scene.xml:2; "
                "gym_aloha/assets/bimanual_viperx_insertion.xml:9-22).",
                "Observation dimensions size the declared Box. Public `render()` uses the visualization "
                "dimensions. Task observation renders are fixed at 480 x 640 (gym_aloha/env.py:64-84,88-106; "
                "gym_aloha/tasks/sim.py:86-96).",
                "the rendered observations are slightly different even after seeding, as the registration states "
                "(gym_aloha/__init__.py:7-9)",
                "One MHS tick is one 20 ms control call. The scene inherits the MuJoCo integration timestep, and "
                "dm-control selects the substep count. The pinned clone supplies neither effective value "
                "(gym_aloha/env.py:133-135,173-177; gym_aloha/assets/scene.xml:2).",
                "Control calls run without wall-clock pacing (gym_aloha/env.py:108-110,133-135,173-187; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3282).",
                "This binding configures no checkpoint profile, so MHS snapshot and restore are unavailable "
                "(gym_aloha/env.py:21-190; MHS/sdk/src/mhs/bridge/gymnasium.py:2185-2192,2206-2214).",
                "`AlohaEnv.close()` is a no-op. While the software e-stop latch is engaged, the binding refuses step, "
                "reset and seed calls; the state remains readable (gym_aloha/env.py:189-190; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:2199-2204,3271-3282,3852-3869).",
                "the step binding declares a 50,000 ms execution budget (STEP_MAX_DURATION_MS) above the "
                "catalogue's 5,000 ms class bound (MHS/spec/capabilities.json:421-423); the budget changes no "
                "physics, observation, reward or action",
            ],
        },
    }
