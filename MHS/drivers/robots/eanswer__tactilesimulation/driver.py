"""OpenMHS driver for gh.eanswer/tactilesimulation: the TactilePush-v1 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values}`` bounded
element by element by the environment's three-dimensional ``Box(-1, 1)``; ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend,
no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python TactilePush (fake.py).  The ``sim`` backend is the real
upstream: importing ``envs`` runs the registration of ``TactilePush-v1`` (envs/__init__.py:1-13), and the bridge
then calls ``gym.make("TactilePush-v1", observation_type="tactile_flatten")``, which constructs
``envs.tactile_push_env:TactilePushEnv`` around the DiffRedMax simulation of ``envs/assets/pusher/pusher.xml``
(envs/tactile_push_env.py:22-24,64; envs/redmax_torch_env.py:33).  The upstream is a legacy gym environment: the
registration imports ``gym.envs.registration`` (envs/__init__.py:1), reset returns the bare observation
(envs/tactile_push_env.py:172) and step returns four values (envs/tactile_push_env.py:232); the bridge adapts both.
The dependencies this path imports are the ones environment.yml pins (numpy, scipy, matplotlib and opencv), torch
from its unpinned pytorch line, and its own in-tree DiffRedMax package (README.md:29-33), which needs the OpenGL/X11
development packages in apt.txt.  The class-level ``fidelity`` describes the analytic fake (F0);
``fidelity_by_backend["sim"]`` publishes the real DiffRedMax environment's contract (F1) when that backend is
opened (spec 05-fidelity FID-002).

The card lists four registered environments (StableGrasp-v1, TactilePush-v1, TactileRotation-v1 and Insertion-v3); one
Gymnasium family driver serves one ``env_id``, so this package covers TactilePush-v1 only.  Every constant and rule
cites a line of the clone at commit 0c42783a8b5cc7abe1a9fa3e6aa65e4aeb8eb670.  This package is model-authored and
unreviewed; the fake backend is checked locally, and the orchestrator's ``--backend sim`` run is the evidence for the
sim path.
"""

from mhs.driver import Fact, GymnasiumDriver

PUSH = "envs/tactile_push_env.py"
BASE = "envs/redmax_torch_env.py"
#: Sim profile and step notes.  One control call is frame_skip 5 physics steps of 5 ms
#: (envs/assets/pusher/pusher.xml:2, envs/tactile_push_env.py:66-67,195,
#: envs/redmax_torch_functions.py:121-133), a 25 ms control period.  The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 5 ms (envs/assets/pusher/pusher.xml:2; "
    "externals/DiffHand/core/projects/redmax/python_interface.cpp:43,90); "
    "one control call integrates frame_skip 5 physics steps "
    "(envs/tactile_push_env.py:66-67,195; envs/redmax_torch_functions.py:121-133), "
    "a 25 ms control period. timestep_ms is that control period. The step output counts control ticks; "
    "the physics steps inside a tick are not counted, because the Simulation binding exposes sim.options.h "
    "and no readable physics clock (externals/DiffHand/core/projects/redmax/python_interface.cpp:85-246)."
)


class TactilePush(GymnasiumDriver):
    device_id = "tactile_push"
    env_id = "TactilePush-v1"
    #: Importing envs executes the legacy gym.register calls at envs/__init__.py:1-13, which is what puts
    #: TactilePush-v1 in the legacy gym registry the bridge then makes the environment from.
    env_module = "envs"
    native = "envs.tactile_push_env:TactilePushEnv"
    backends = {"fake": ".fake:FakeTactilePushEnv"}
    action_space_ref = f"{PUSH}:69-70"
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    seed = 0
    #: The family bridge carries one observation value; this constructor option makes it the flat vector of
    #: envs/tactile_push_env.py:34-36 and :114-119 instead of the default tuple of tactile_map.
    env_kwargs = {"observation_type": "tactile_flatten"}
    display_name = "Tactile Simulation TactilePush-v1 (tactile pushing)"
    vendor, model = "eanswer", "TactilePush-v1"
    tags = ["tactile", "pushing", "reinforcement-learning", "simulation", "gymnasium", "differential-simulation"]
    facts = [
        Fact("TactilePush-v1 is registered with entry point envs.tactile_push_env:TactilePushEnv and "
             "max_episode_steps=100", source="upstream_code", ref="envs/__init__.py:9-13"),
        Fact("Importing envs executes the gym.register calls, so TactilePush-v1 exists only after that import",
             source="upstream_code", ref="envs/__init__.py:1-13"),
        Fact("The constructor resolves the model path to envs/assets/pusher/pusher.xml", source="upstream_code",
             ref=f"{PUSH}:22-23"),
        Fact("RedMaxTorchEnv builds redmax.Simulation from the model path", source="upstream_code",
             ref=f"{BASE}:33"),
        Fact("The pusher model declares ground and general-primitive contacts and a 13x10 rect_array tactile "
             "sensor", source="upstream_code", ref="envs/assets/pusher/pusher.xml:49-62"),
        Fact("The model actuates the planar base (2 DOF), the base rotation (1 DOF) and the translational object "
             "joint (3 DOF), so its control vector has six entries", source="upstream_code",
             ref="envs/assets/pusher/pusher.xml:15-58"),
        Fact("step writes its three action values to the first three entries of the six-element control vector and "
             "the sampled external force to the next two", source="upstream_code", ref=f"{PUSH}:174-195"),
        Fact("reset sets the initial state from sim.get_q_init, randomizes the goal and its virtual object, calls "
             "sim.reset, recomputes the tactile field and returns the bare observation", source="upstream_code",
             ref=f"{PUSH}:133-172"),
        Fact("step returns four values: the observation, the reward, False and the info object", source="upstream_code",
             ref=f"{PUSH}:216-232"),
        Fact("The base class provides no checkpoint methods: reset_from_checkpoint and get_simulation_state raise "
             "NotImplementedError", source="upstream_code", ref=f"{BASE}:77-87"),
        Fact("render() replays through the DiffRedMax viewer; construction and step do not call it",
             source="upstream_code", ref=f"{BASE}:52-70"),
        Fact("The README installs the in-tree DiffRedMax package with python setup.py install", source="vendor_doc",
             ref="README.md:29-33"),
        Fact("The constructor takes observation_type and defaults it to tactile_map", source="upstream_code",
             ref=f"{PUSH}:21"),
        Fact("In tactile_flatten mode the tactile observation is a 390-number vector and the state observation has "
             "3 numbers", source="upstream_code", ref=f"{PUSH}:34-36"),
        Fact("In tactile_flatten mode the observation is the state numbers followed by the tactile vector",
             source="upstream_code", ref=f"{PUSH}:114-119"),
        Fact("The state part of the observation is the goal position in the gripper frame (2 numbers) and the goal "
             "rotation relative to the gripper (1 number)", source="upstream_code", ref=f"{PUSH}:83-106"),
        Fact("The action space is a Box with low -1 and high 1 for each of 3 control inputs", source="upstream_code",
             ref=f"{PUSH}:69-70"),
        Fact("step applies tanh to the action and uses its first three components as the robot controls",
             source="upstream_code", ref=f"{PUSH}:174-182"),
        Fact("frame_skip is 5 and dt is sim.options.h multiplied by frame_skip", source="upstream_code",
             ref=f"{PUSH}:66-67"),
        Fact("The model integration timestep is 5e-3 s (5 ms)", source="upstream_code",
             ref="envs/assets/pusher/pusher.xml:2"),
        Fact("A reset sets state_q[1] to -0.001 and draws state_q[4] uniformly from -0.02 to 0.02",
             source="upstream_code", ref=f"{PUSH}:134-136"),
        Fact("A reset draws the goal x from 0.15 to 0.25, the goal y from -0.2 to 0.2, and the goal rotation "
             "uniformly from goal_y*pi - pi/16 to goal_y*pi + pi/16", source="upstream_code", ref=f"{PUSH}:143-146"),
        Fact("The external-force block is guarded by self.current_step % 10 == 0, but reset only sets current_step "
             "to 0 and step never increments it, so the block runs on every step", source="upstream_code",
             ref=f"{PUSH}:167-193"),
        Fact("The reward is reward_pos + reward_rot + reward_touch + reward_action, built from the object-to-goal "
             "position and rotation errors, the contact variable difference and the squared action",
             source="upstream_code", ref=f"{PUSH}:202-211"),
        Fact("step returns the observation, the reward, False and an info object with the reward components and the "
             "final position and rotation errors", source="upstream_code", ref=f"{PUSH}:216-232"),
        Fact("The base class seeds with gym.utils.seeding.np_random and returns the seed as a list",
             source="upstream_code", ref=f"{BASE}:48-50"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last state stays readable")
    fidelity_level = "F0"
    #: Fidelity contract of the deployed model (spec 05-fidelity section 2).  The upstream environment is a
    #: DiffRedMax rigid-body contact simulation (F1), but the delivered fake is an analytic kinematic stand-in with
    #: no dynamics, so the package declares F0 and discloses the difference in the gaps.
    fidelity = {
        "engine": "analytic:tactilesimulation/TactilePush-v1",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the random stream and the dynamics are deterministic, "
                     "so one implementation repeats a trajectory for the same seed and actions; this package's fake "
                     "draws with Python's random.Random and upstream with gym.utils.seeding.np_random, so a seed "
                     "gives different trajectories on the two",
        },
        "timestep_ms": 25.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the deployed backend is a pure Python kinematic stand-in: it runs no force integration, rigid-body "
            "dynamics or contact model; the object and gripper move by placeholder gains of the tanh action and the "
            "sampled external force",
            "the upstream environment is a DiffRedMax rigid-body contact simulation of a pusher and an object on a "
            "plane (F1); this package declares F0 because the delivered fake is kinematic and was never compared "
            "with the upstream environment",
            "the driver selects observation_type tactile_flatten (envs/tactile_push_env.py:34-36 and :114-119) "
            "instead of the default tactile_map tuple, because the Gymnasium bridge carries one observation value; "
            "the flat observation is 3 state numbers followed by 390 tactile numbers",
            "the tactile observation is returned in its full 390-number shape but its values are placeholders and "
            "reward_touch is zero, not the upstream dense normal and shear force field",
            "the state observation carries the goal pose in the gripper frame only, as upstream does for the "
            "non-privilege observation types; the object pose is not part of it",
            "the fake uses Python's random.Random while upstream seeds numpy's generator through gym.utils.seeding, "
            "so one seed gives different draws and trajectories on the two",
            "one environment step applies frame_skip 5 at the 5 ms model timestep, i.e. 25 ms of simulated time; no "
            "wall-clock pacing is modelled and realtime_factor is 0",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002), selected when the bridge opens the sim backend.
    #: Importing envs registers TactilePush-v1 (envs/__init__.py:1-13); gym.make builds TactilePushEnv around the
    #: DiffRedMax simulation of envs/assets/pusher/pusher.xml (envs/tactile_push_env.py:22-24,64;
    #: envs/redmax_torch_env.py:33).  The class-level ``fidelity`` above still describes the analytic fake (F0).
    #: ``timestep_ms`` is the 25 ms control period of five 5 ms physics steps.  The profile operating_notes and
    #: the step notes name both numbers.  Physics-tick accounting stays off: the pinned binding exposes
    #: ``sim.options.h`` and no readable physics clock.
    fidelity_by_backend = {
        "sim": {
            "engine": "redmax:DiffRedMax redmax_py (pusher.xml)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "RedMaxTorchEnv.seed replaces self.np_random with gym.utils.seeding.np_random(seed) "
                         "(envs/redmax_torch_env.py:48-50); the bridge stores cap.world.seed.v1 for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1789-1800) and this legacy reset reaches env.seed "
                         "through the fallback (MHS/sdk/src/mhs/bridge/gymnasium.py:2172-2175); reset draws the "
                         "object y and the goal from self.np_random (envs/tactile_push_env.py:136,144-146) and "
                         "step draws the external force from it on every step because current_step is set to 0 at "
                         "reset and never incremented (envs/tactile_push_env.py:167,185-190). env.seed therefore "
                         "controls the sampled reset and force draws. A fresh-endpoint comparison matched for "
                         "the measured seed 20261129 and eight steps (measured 2026-11-29). The kind stays none: "
                         "the MHS Gymnasium bridge includes an incrementing episode counter in each state hash "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760,2226), and that effect applies to "
                         "successive resets of the same endpoint. The endpoint declares no replay guarantee",
            },
            "timestep_ms": 25.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: DiffRedMax integrates rigid-body dynamics (externals/DiffHand/core/projects/redmax/"
                "Simulation.cpp:255-269,1057-1078) and the pusher model declares ground/general-primitive "
                "contacts and a 13x10 rect_array tactile sensor (envs/assets/pusher/pusher.xml:49-62). The "
                "pusher uses fixed XML contact and ideal force-actuator parameters and a 13x10 tactile array "
                "(envs/assets/pusher/pusher.xml:8-12,49-62). The tactile array has no separately configured "
                "measurement-noise model. Step injects a seeded external-force disturbance "
                "(envs/tactile_push_env.py:184-195), so the model is not F2/F3",
                "A tick is one control call that integrates frame_skip 5 physics steps of 5 ms, a 25 ms "
                "control period, and timestep_ms names that control period: the XML sets timestep 5e-3 "
                "(envs/assets/pusher/pusher.xml:2), the constructor reads it into _options->_h "
                "(externals/DiffHand/core/projects/redmax/Simulation_Constructor.cpp:107-108), the binding "
                "exposes it as sim.options.h (externals/DiffHand/core/projects/redmax/python_interface.cpp:43,90; "
                "envs/tactile_push_env.py:67), forward passes _options->_h to integration_BDF1 once per step "
                "(externals/DiffHand/core/projects/redmax/Simulation.cpp:1066-1078), and step calls "
                "StepSimFunction with frame_skip 5 (envs/tactile_push_env.py:66-67,195; "
                "envs/redmax_torch_functions.py:121-133). The physics steps inside a tick are not counted and "
                "the step output counts control ticks, because the bridge runs one env.step per requested tick "
                "and increments tick once per call (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282,3467-3468), "
                "and the pinned Simulation binding exposes sim.options.h but no readable physics clock "
                "(externals/DiffHand/core/projects/redmax/python_interface.cpp:85-246); Simulation.h keeps "
                "state histories and a wall-clock TimeReport "
                "(externals/DiffHand/core/projects/redmax/Simulation.h:18,168-185), and neither is a physics clock",
                "reset is a full state reset: it rebuilds the initial state from sim.get_q_init, sets q[1] and q[4], "
                "randomizes the goal and updates the goal virtual object, then calls sim.reset and recomputes the "
                "tactile field (envs/tactile_push_env.py:133-172); sim.reset restores the initial q and qdot and "
                "clears the histories (externals/DiffHand/core/projects/redmax/Simulation.cpp:999-1033). It "
                "returns the bare observation (envs/tactile_push_env.py:172), which the bridge consumes through "
                "its legacy reset path",
                "step is the legacy four-value return (observation, reward, False, info) "
                "(envs/tactile_push_env.py:216-232). The registration sets max_episode_steps=100 "
                "(envs/__init__.py:9-13), and gym 0.23.1 make wraps that limit in TimeLimit "
                "(gym/envs/registration.py:151-154). TimeLimit.step sets info['TimeLimit.truncated'] to the "
                "negation of the inner done and then sets done=True "
                "(gym/wrappers/time_limit.py:15-21); the native done is False, so that flag is True. The "
                "bridge's four-tuple mapping sets terminated to that done flag and truncated to false "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028), so the TimeLimit stop is reported as "
                "terminated rather than truncated",
                "the bridge asks for observation_type tactile_flatten (envs/tactile_push_env.py:21,31-40,114-125) "
                "so it carries one 393-number vector; the upstream default tactile_map is a (tactile, state) tuple",
                "the upstream force guard reads self.current_step % 10 (envs/tactile_push_env.py:185), but reset "
                "only sets current_step to 0 (envs/tactile_push_env.py:167) and step never increments it, so the "
                "external force is redrawn on every step; the fake increments its own counter and draws every "
                "tenth step, so the two force sequences and trajectories differ under the same seed",
                "A fresh-endpoint comparison matched for the measured seed 20261129 and eight steps "
                "(measured 2026-11-29). Repeated resets on a single endpoint change its episode counter, which "
                "is included in the hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760,2226). The endpoint "
                "declares no replay guarantee",
                "snapshot and restore are not offered: this driver declares no checkpoint_by_backend profile for "
                "the sim backend, and the base class's reset_from_checkpoint and get_simulation_state raise "
                "NotImplementedError (envs/redmax_torch_env.py:77-87), so the bridge declares "
                "snapshot_restore=False",
                "rendering is not exercised: RedMaxTorchEnv.render() opens the DiffRedMax OpenGL viewer "
                "(envs/redmax_torch_env.py:52-70), which construction and step never call, and cap.world.render.v1 "
                "is unbound",
                "no wall-clock pacing: realtime_factor 0 and only ticks advance simulated time; the step path "
                "calls sim.forward(num_steps) with no sleep or timer "
                "(envs/redmax_torch_functions.py:121-133)",
                "The pusher uses WSG-50 and GelSlim geometry (envs/assets/pusher/pusher.xml:1,26-30,60-62). "
                "This endpoint supplies no validation record for the deployed pusher configuration against a "
                "physical device",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        super()._fill_model(model, instance, problems)
        # The fake backend keeps the contract it already publishes.  These notes exist only on the sim model.
        # The family writes operating_notes and the step binding's timing notes only from a physics_ticks_v1
        # descriptor.  This backend does not declare one: the Simulation binding exposes no readable physics clock.
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step.title = _SIM_STEP_NOTE
        step.semantics = {"notes": _SIM_STEP_NOTE}
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
