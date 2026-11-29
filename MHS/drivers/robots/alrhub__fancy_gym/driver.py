"""OpenMHS driver for gh.alrhub/fancy_gym: the fancy/SimpleReacher-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{"values": [t0,
t1]}`` bounded per link by ``+-max_torque`` (1000), ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The gate cannot import fancy_gym for the fake backend (the clone imports matplotlib, numpy and gymnasium at module
import, ``simple_reacher.py:3-5``), so the ``fake`` backend is the package's own pure Python reacher.  A backend name
that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native); the
bridge first imports ``env_module = "fancy_gym.envs"``, whose module body runs the registration at
``fancy_gym/envs/__init__.py:38-46``, and then makes the environment in the gymnasium registry.  The dependency
constraints keep that install on gymnasium 0.29.1 and numpy 1.x (the dependency ranges upstream declares at
``setup.py:61-66`` date from the 2024-04-17 commit) instead of the unconstrained 1.4.0/numpy 2 resolve.

The class-level ``fidelity`` attribute is the fake backend's own contract (spec 05-fidelity FID-002): a pure Python
stand-in that never calls the upstream step, so its level is F0.  The real simulator's complete contract is
``fidelity_by_backend["sim"]``: the upstream steps its own NumPy torque integration, an analytic model with no
physics engine, so its level is also F0, but its engine, determinism notes and gaps are its own and do not inherit
the fake's.  Every constant and rule cites a line of the clone at the pinned commit
(da1bced0181ced8267247779c001509a2fc94635) or, for bridge-owned behavior, the SDK.  This package is model-authored
and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

SIMPLE = "fancy_gym/envs/classic_control/simple_reacher/simple_reacher.py"
BASE = "fancy_gym/envs/classic_control/base_reacher/base_reacher.py"
TORQUE = "fancy_gym/envs/classic_control/base_reacher/base_reacher_torque.py"
REGISTRY = "fancy_gym/envs/__init__.py"


class SimpleReacher(GymnasiumDriver):
    device_id = "simple-reacher"
    env_id = "fancy/SimpleReacher-v0"
    env_module = "fancy_gym.envs"                 # importing it runs register(...) at fancy_gym/envs/__init__.py:38
    native = "fancy_gym.envs.classic_control.simple_reacher.simple_reacher:SimpleReacherEnv"
    backends = {"fake": ".fake:FakeSimpleReacherEnv"}
    action_space_ref = 'fancy_gym/envs/classic_control/base_reacher/base_reacher_torque.py:16-18'
    display_name = "fancy_gym SimpleReacher-v0 (classic control)"
    vendor, model = "alrhub", "fancy/SimpleReacher-v0"
    tags = ["reacher", "classic-control", "torque-control", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("fancy/SimpleReacher-v0 is registered with entry point SimpleReacherEnv and n_links=2",
             source="upstream_code", ref=f"{REGISTRY}:38-45"),
        Fact("Importing fancy_gym.envs runs the module-level register call at fancy_gym/envs/__init__.py:38-46, "
             "which registers fancy/SimpleReacher-v0", source="upstream_code", ref=f"{REGISTRY}:38-46"),
        Fact("fancy/SimpleReacher-v0 is registered with max_episode_steps=200", source="upstream_code",
             ref=f"{REGISTRY}:42"),
        Fact("The action space is a Box with one torque per link, low=-1000 and high=+1000 (max_torque 1000)",
             source="upstream_code", ref=f"{TORQUE}:16-18"),
        Fact("The simulation timestep is 0.01 s", source="upstream_code", ref=f"{BASE}:21"),
        Fact("A step adds dt times the torque to the angular velocity and then dt times the angular velocity to the "
             "joint angle", source="upstream_code", ref=f"{TORQUE}:25-26"),
        Fact("The torque step returns terminated False and truncated False: the environment class has no terminal "
             "state", source="upstream_code", ref=f"{TORQUE}:34-35"),
        Fact("Every link has length 1.0", source="upstream_code", ref=f"{BASE}:19"),
        Fact("The distance reward starts at step 199 (steps_before_reward=199)", source="upstream_code",
             ref=f"{SIMPLE}:31"),
        Fact("The reward is the distance term minus the sum of the squared torques; the distance term is zero before "
             "steps_before_reward", source="upstream_code", ref=f"{SIMPLE}:63-69"),
        Fact("The observation concatenates cos(angle), sin(angle), angular velocity, end-effector minus goal and "
             "the step count", source="upstream_code", ref=f"{SIMPLE}:75-83"),
        Fact("The observation space bounds the cos and sin components by +-pi and the velocity, target-distance and "
             "step components by infinity", source="upstream_code", ref=f"{SIMPLE}:33-40"),
        Fact("A reset with random_start samples the first joint angle uniformly between pi/4 and 3*pi/4 and sets "
             "the other joints to zero", source="upstream_code", ref=f"{BASE}:77-86"),
        Fact("SimpleReacherEnv.reset generates a goal, resets, generates the goal again and resets again so a seeded "
             "reset is deterministic", source="upstream_code", ref=f"{SIMPLE}:46-54"),
        Fact("The goal is drawn uniformly from a square of side 2*total_length until its norm is below "
             "total_length", source="upstream_code", ref=f"{SIMPLE}:89-92"),
        Fact("The joint limits are -pi and +pi", source="upstream_code", ref=f"{BASE}:38-39"),
        Fact("A joint angle outside the joint limits is reported as a self collision", source="upstream_code",
             ref=f"{BASE}:105-112"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's own contract (FID-002).  fake.py re-implements the torque integration in pure Python and
    #: never calls the upstream step (base_reacher_torque.py:20-37), so the level is F0.  The real simulator's
    #: complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeSimpleReacherEnv (pure Python stand-in; upstream BaseReacherTorqueEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's Python random.Random (fake.py:130), which draws the first joint "
                     "angle (fake.py:136) and the goal (fake.py:197); cap.world.seed.v1 stores the seed for the next "
                     "reset, so seed_control is parameter. Upstream reset(seed) seeds numpy's generator through "
                     "gymnasium.Env.reset (base_reacher.py:76 and :82), so one seed gives different trajectories on "
                     "the two implementations",
        },
        # The fake copies base_reacher.py:21 (dt = 0.01 s); a tick is one integration step (fake.py:110-114).
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure Python kinematic stand-in that adds dt times the torque to the "
            "angular velocity and dt times that velocity to the joint angle (fake.py:110-114); it models no link "
            "inertias, gravity, friction, contact forces or actuator dynamics, and a collision only sets a flag and "
            "does not change the motion",
            "the fake's self-collision check only tests the joint limits, not the segment intersections of "
            "base_reacher.py:114-118",
            "the fake uses Python's random.Random and Python lists/floats; upstream uses numpy's generator and "
            "float32 arrays, and the fake was not compared with the upstream environment (fancy_gym was not "
            "importable where the gate ran), so trajectories can differ from upstream's",
            "no rendering, no gymnasium PassiveEnvChecker and no fancy_gym movement-primitive wrapper",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (dt 0.01 s, "
            "base_reacher.py:21) only",
            "no physical device is modelled and the fake was never validated against one: F3 is not claimed",
            "snapshot and restore are not offered: the fake, like the upstream environment, exposes no "
            "get_state/set_state",
            "the 200-step episode limit comes from the registration and the gymnasium TimeLimit wrapper "
            "(fancy_gym/envs/__init__.py:42), not from SimpleReacherEnv itself (base_reacher_torque.py:34-35)",
        ],
    }
    #: The sim backend's complete contract, selected by ``fidelity_by_backend["sim"]``.  It does not inherit the fake
    #: engine, level, determinism notes or gaps; every value below cites the pinned source (or the SDK for a
    #: bridge-owned behavior).
    #: engine: upstream has no physics library; ``BaseReacherTorqueEnv.step`` is plain NumPy torque integration
    #: (base_reacher_torque.py:20-37) and ``BaseReacherEnv._update_joints`` is NumPy kinematics
    #: (base_reacher.py:95-103).  F0: the state is updated directly (base_reacher_torque.py:25-26) with no
    #: rigid-body dynamics or contacts (MHS/spec/05-fidelity.md section 2.3).
    #: determinism none: ``BaseReacherEnv.reset`` calls ``gymnasium.Env.reset(seed=seed)`` (base_reacher.py:76),
    #: which seeds ``self.np_random``; the random start is drawn from it (base_reacher.py:82), SimpleReacherEnv draws
    #: the goal from it (simple_reacher.py:91-92), and ``SimpleReacherEnv.reset`` resets twice
    #: (simple_reacher.py:51-54), so the native start and goal repeat for one seed; step has no randomness
    #: (base_reacher_torque.py:20-37).  No MHS hash-equality claim is made: the Gymnasium bridge's state hash
    #: includes its incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so a
    #: second reset on one endpoint changes the hash even with the same native state.
    #: timestep_ms 10.0: ``_dt = 0.01`` s (base_reacher.py:21), one integration interval per environment step
    #: (base_reacher_torque.py:25-26).
    #: realtime_factor 0 and clock lockstep: the step advances the state and returns without sleeping
    #: (base_reacher_torque.py:20-37), and only a step advances the state.
    #: reset full: reset reassigns the joint angles, velocity, joints and step count (base_reacher.py:81-93).
    #: snapshot_restore false: the environment defines reset (base_reacher.py:73), step (base_reacher_torque.py:20)
    #: and close (base_reacher.py:133) and no get_state/set_state; no checkpoint backend is configured, so the
    #: Gymnasium bridge has no protocol snapshot (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015).
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:fancy_gym.envs.classic_control.base_reacher.base_reacher_torque:"
                      "BaseReacherTorqueEnv.step (Python/NumPy torque integration; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "BaseReacherEnv.reset calls gymnasium.Env.reset(seed=seed) (base_reacher.py:76), which "
                         "seeds self.np_random; the random start is drawn from that generator (base_reacher.py:82) "
                         "and SimpleReacherEnv draws the goal from it (simple_reacher.py:91-92), resetting twice so "
                         "a seeded native reset repeats the start and goal (simple_reacher.py:51-54). step has no "
                         "randomness (base_reacher_torque.py:20-37). No MHS hash-equality claim is made: the "
                         "Gymnasium bridge's state hash includes its incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so a second reset on one "
                         "endpoint changes the hash even with the same native state. cap.world.seed.v1 passes the "
                         "seed to the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436 and :1796-1797), but "
                         "that does not make the MHS state hash repeat; no upstream trajectory was run or compared "
                         "here",
            },
            "timestep_ms": 10.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of rigid-body dynamics and contacts: the step adds dt times the torque to the angular "
                "velocity and dt times that velocity to the joint angle (base_reacher_torque.py:25-26); the links "
                "are kinematic segments of length 1.0 (base_reacher.py:19) with no link inertias, gravity, friction, "
                "contact forces or actuator dynamics, so F1 is not claimed",
                "the self-collision check tests the joint limits and the segment intersections of "
                "base_reacher.py:111-119, but it only sets _is_collided (base_reacher_torque.py:29): no contact "
                "response changes the motion",
                "no wall-clock pacing: realtime_factor 0; the step advances the state by dt once and returns without "
                "sleeping (base_reacher_torque.py:20-37 and base_reacher.py:21)",
                "no physical device is modelled and no physical device was compared: F3 is not claimed",
                "snapshot and restore are not offered: the environment defines reset (base_reacher.py:73), step "
                "(base_reacher_torque.py:20) and close (base_reacher.py:133) and no get_state/set_state, and no "
                "checkpoint backend is configured (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015)",
                "episode truncation at 200 comes from the registration's max_episode_steps and gymnasium's TimeLimit "
                "wrapper (fancy_gym/envs/__init__.py:42), not from BaseReacherTorqueEnv.step, which returns "
                "truncated False (base_reacher_torque.py:34-35)",
                "the MHS state hash does not repeat across resets on one endpoint: the Gymnasium bridge includes its "
                "incrementing episode counter in the hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), "
                "so the same native state after a second reset has a different hash; no replay hash-equality claim is "
                "made",
            ],
        },
    }
