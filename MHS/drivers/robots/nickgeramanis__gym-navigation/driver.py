"""OpenMHS driver for gh.nickgeramanis/gym-navigation: the NavigationTrack-v0 environment (Gymnasium family).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action = {index}`` bounded by the
environment's ``Discrete(3)``, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.
The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.

The upstream package imports gymnasium, numpy and pygame (requirements.txt:1-3) and package code never imports the
clone, so the ``fake`` backend is the package's own pure Python NavigationTrack (fake.py).  A backend name that
``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native) after the
bridge imports ``env_module``.  Importing ``gym_navigation`` runs the module-level ``register`` call
(gym_navigation/__init__.py:4-6).  setup.py lists packages and install_requires and declares no entry point
(setup.py:3-14), so the id stays unregistered until that import.  The upstream examples pass
``gym_navigation:NavigationTrack-v0`` to ``gym.make`` (README.md:82-84, tests/test_navigation_track.py:107).  The
real upstream was not run here.

The sibling environment registered as NavigationGoal-v0 (gym_navigation/__init__.py:7-9) extends NavigationTrack
with a goal and is not served by this package.  The fidelity contract is split by backend (spec 05-fidelity FID-002):
the class-level ``fidelity`` describes the fake backend, and ``fidelity_by_backend["sim"]`` is the real upstream
simulator's complete contract.  Every constant and rule cites a line of the clone at the pinned commit
(98be757c6aa2b2834cecbb7dde3c2c05e5f1b57b).  This package is model-authored and unreviewed: it is checked on the
fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

TRACK = "gym_navigation/envs/navigation_track.py"
NAVIGATION = "gym_navigation/envs/navigation.py"
ACTION = "gym_navigation/enums/action.py"
TRACKS = "gym_navigation/enums/track.py"
POSE = "gym_navigation/geometry/pose.py"


class NavigationTrack(GymnasiumDriver):
    device_id = "navigation-track"
    env_id = "NavigationTrack-v0"
    env_module = "gym_navigation"  # importing it runs register(...) at gym_navigation/__init__.py:4-6
    native = "gym_navigation.envs.navigation_track:NavigationTrack"
    backends = {"fake": ".fake:FakeNavigationTrack"}
    display_name = "gym-navigation NavigationTrack-v0 (2-D navigation simulation)"
    vendor, model = "Nick Geramanis", "gym-navigation"
    tags = ["navigation", "2d", "ray-casting", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("NavigationTrack-v0 is registered with entry point "
             "gym_navigation.envs.navigation_track:NavigationTrack", source="upstream_code",
             ref="gym_navigation/__init__.py:4-6"),
        Fact("Importing gym_navigation runs the module-level register call that registers NavigationTrack-v0",
             source="upstream_code", ref="gym_navigation/__init__.py:4-6"),
        Fact("The action space is Discrete(3): one integer per Action enum member", source="upstream_code",
             ref=f"{TRACK}:46"),
        Fact("The three actions are FORWARD (0, linear shift 0.2 m, angular 0), ROTATE_RIGHT (1, 0.04 m, 0.2 rad) "
             "and ROTATE_LEFT (2, 0.04 m, -0.2 rad)", source="upstream_code", ref=f"{ACTION}:21-23"),
        Fact("The observation is five range measurements at -pi/2, -pi/4, 0, pi/4 and pi/2 from the heading",
             source="upstream_code", ref=f"{TRACK}:30-34"),
        Fact("The scan range constants are 30.0 maximum and 0.2 minimum", source="upstream_code",
             ref=f"{TRACK}:31-32"),
        Fact("The observation space is a Box of N_OBSERVATIONS = N_MEASUREMENTS (5) elements whose high and low "
             "are the scan range constants", source="upstream_code", ref=f"{TRACK}:48-51"),
        Fact("The shift and sensor noise standard deviations are 0.02", source="upstream_code", ref=f"{TRACK}:21-22"),
        Fact("Each action draws Gaussian noise N(0, 0.02) for the angular and the linear shift, moves the pose and "
             "then rotates it", source="upstream_code", ref=f"{TRACK}:53-60"),
        Fact("Positions and ranges are in metres: the renderer maps 1 m to 20 pixels", source="upstream_code",
             ref=f"{NAVIGATION}:25-26"),
        Fact("The yaw is measured from the y axis in [-pi, pi], positive clockwise", source="upstream_code",
             ref=f"{POSE}:74-81"),
        Fact("The collision threshold is 0.4 m", source="upstream_code", ref=f"{TRACK}:24"),
        Fact("The episode terminates when any scan range is below the collision threshold", source="upstream_code",
             ref=f"{TRACK}:102-106"),
        Fact("The collision reward is -200.0, the forward reward +5.0 and the rotation reward -0.5",
             source="upstream_code", ref=f"{TRACK}:26-28"),
        Fact("The reward is the collision reward on a collision, the forward reward for FORWARD and the rotation "
             "reward otherwise", source="upstream_code", ref=f"{TRACK}:108-116"),
        Fact("A reset restores the world from the track walls and returns the observation and an info dict",
             source="upstream_code", ref=f"{NAVIGATION}:89-102"),
        Fact("A reset draws one spawn area, x and y uniformly inside it and the yaw uniformly in [-pi, pi]",
             source="upstream_code", ref=f"{TRACK}:125-131"),
        Fact("step always returns truncated False", source="upstream_code", ref=f"{NAVIGATION}:60"),
        Fact("NavigationTrack reports an empty info dict", source="upstream_code", ref=f"{TRACK}:122-123"),
        Fact("The track model is TRACK1, twelve wall segments and six spawn areas", source="upstream_code",
             ref=f"{TRACKS}:26-49"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fake backend's own contract (spec 05-fidelity FID-002).  fake.py is a pure Python restatement of track
    #: 1 and never calls gymnasium, numpy or pygame (fake.py:1-20, :203-222); its motion is the upstream analytic
    #: pose shift (navigation_track.py:53-60), so the level is F0.  The real simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeNavigationTrack (pure Python kinematic restatement of NavigationTrack-v0; no "
                  "gymnasium, numpy or pygame)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py:226-227 reseeds Python's random.Random; upstream navigation.py:93 reseeds self.np_random.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random (fake.py:226-227), and its spawn "
                     "(fake.py:256-262), action noise (fake.py:240-243) and sensor noise (fake.py:283-284) draw "
                     "from it. Upstream reset(seed) calls gymnasium's Env.reset (navigation.py:93), which seeds "
                     "self.np_random, and the upstream spawn and noise draw from it (navigation_track.py:55-58, "
                     ":75-77, :126-130), so one seed does not replay both. cap.world.seed.v1 stores the seed for "
                     "the next reset, so seed_control is parameter. timestep_ms is 0: the fake declares no step "
                     "interval.",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake moves the pose by the action's fixed distance and angle plus Gaussian "
            "noise (navigation_track.py:53-60) and simulates no forces, contacts, friction or actuator dynamics",
            "the fake is a pure Python restatement of track 1 (fake.py:1-20, :46-69): it uses random.Random, "
            "accepts only track_id 1 and never imports gymnasium, numpy or pygame; it was not compared with the "
            "upstream environment, so the same seed gives different trajectories on the two",
            "no wall-clock pacing and no declared step interval: timestep_ms 0, ticks count transitions and "
            "simulated time is not defined",
            "five ideal ray-cast ranges with additive Gaussian sensor noise: no beam width, occlusion or "
            "reflectance model, and the scan is not clamped to its declared observation bounds",
            "no rendering: the fake refuses any render_mode other than None (fake.py:206-208)",
            "no physical device is modelled and the fake was never validated against one: F3 is not claimed",
            "snapshot and restore are not offered: the fake exposes reset, step and close only (fake.py:224-253)",
        ],
    }
    #: The sim backend's own complete contract.  ``gymnasium.make("NavigationTrack-v0")`` imports
    #: ``gym_navigation`` (the register call at gym_navigation/__init__.py:4-6) and builds the real
    #: ``NavigationTrack`` class (navigation_track.py:19).
    #: * engine: the step is the class's own Python/NumPy analytic kinematics, not a physics engine:
    #:   ``_do_perform_action`` draws numpy normals (navigation_track.py:55-58) and shifts/rotates the pose
    #:   (navigation_track.py:59, geometry/pose.py:41-48); ``_update_scan`` is Python geometry with numpy noise
    #:   (navigation_track.py:62-77).  There is no physics engine in the clone; numpy is the numerical library.
    #: * fidelity_level F0: positions and transitions are modelled directly and no dynamics is integrated
    #:   (navigation_track.py:53-77; MHS/spec/05-fidelity.md section 2.3).
    #: * determinism none/parameter: every draw in ``reset``/``step`` uses ``self.np_random``, which gymnasium's
    #:   Env.reset seeds from the reset seed (navigation.py:89-93): the spawn (navigation_track.py:126-130), action
    #:   noise (:55-58) and sensor noise (:75-77) all draw from it.  The native trajectory repeats for one seed and
    #:   action sequence, but the bridge's state hash also counts the episode (mhs/bridge/gymnasium.py:1388-1397)
    #:   and a reset increments it (:1862), so successive resets of one endpoint do not compare; no whole-path
    #:   hash equality is claimed.  ``cap.world.seed.v1`` stores the seed for the next reset.
    #: * timestep_ms 0: the upstream states no step interval.  ``step`` performs one transition
    #:   (navigation.py:53-67); ``render_fps`` 30 is a rendering constant only (navigation.py:36, :123).
    #: * realtime_factor 0: ``step`` does not sleep; only the human renderer calls Clock.tick (navigation.py:64-65,
    #:   :123), and the served render_mode is None (navigation_track.py:39-42).
    #: * clock lockstep: only cap.world.step.v1 advances the state (navigation.py:53-67).
    #: * reset full: reset rebuilds the world and the pose (navigation.py:93-97, navigation_track.py:118-131).
    #: * snapshot_restore false: the class exposes step, reset and close (navigation.py:53, :89, :129) and no
    #:   get_state/set_state pair.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:gym_navigation.envs.navigation_track.NavigationTrack (Python/NumPy analytic "
                      "kinematics; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "every draw in the served reset and step uses self.np_random, which gymnasium's "
                         "Env.reset seeds from the reset seed (navigation.py:89-93); the spawn "
                         "(navigation_track.py:126-130), action noise (navigation_track.py:55-58) and sensor "
                         "noise (navigation_track.py:75-77) all draw from that generator, so the native "
                         "trajectory repeats for one seed and action sequence. No whole-path state-hash "
                         "equality is claimed: the MHS Gymnasium bridge's state hash also counts the episode "
                         "(mhs/bridge/gymnasium.py:1388-1397), and a reset increments it "
                         "(mhs/bridge/gymnasium.py:1862), so successive resets of one endpoint with the same "
                         "seed do not produce identical hashes. cap.world.seed.v1 stores the seed for the next "
                         "reset, so seed_control is parameter. The fake backend uses Python's random.Random and "
                         "is a different contract.",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: the upstream is a kinematic/analytic model. A step moves the pose by the "
                "action's fixed distance and angle plus Gaussian noise (navigation_track.py:53-60); it models no "
                "forces, contacts, friction or actuator dynamics",
                "the upstream states no step interval: step performs one transition (navigation.py:53-67) and "
                "timestep_ms is 0, so simulated time is not defined",
                "the upstream states no realtime factor and no wall-clock pacing: realtime_factor 0 because "
                "step does not sleep; Clock.tick(render_fps) runs only in the human renderer "
                "(navigation.py:64-65, :123) and the served render_mode is None (navigation_track.py:39-42)",
                "no determinism claim at the MHS state-hash level: every draw in reset and step uses the "
                "generator seeded by reset(seed) (navigation_track.py:55-58, :75-77, :126-130), but the bridge's "
                "state hash counts the episode (mhs/bridge/gymnasium.py:1388-1397) and a reset increments it "
                "(:1862), so successive resets of one endpoint with the same seed do not produce identical "
                "hashes; no whole-path replay equality is claimed",
                "five ideal point-ray scans with additive Gaussian sensor noise: no beam width or reflectance "
                "model, no occluders other than the track walls, and the scan is not clamped to the declared "
                "observation bounds (navigation_track.py:62-77 versus :48-51)",
                "only track 1 is served: track_id defaults to 1 (navigation_track.py:39-42) and no env_kwargs "
                "change it; TRACK2 and the sibling NavigationGoal-v0 are not served (gym_navigation/__init__.py:7-9)",
                "no rendering is opened: the served render_mode is None (navigation_track.py:39-42), and the "
                "pygame window exists only for render_mode='human' (navigation.py:43-51)",
                "no physical device is modelled and the model was never validated against one: F3 is not claimed "
                "and no validation record exists",
                "snapshot and restore are not offered: the upstream class defines step, reset and close "
                "(navigation.py:53, :89, :129) and no get_state or set_state",
            ],
        },
    }
