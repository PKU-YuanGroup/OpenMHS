"""OpenMHS driver for gh.learnsyslab/gym-pybullet-drones: the CtrlAviary drone-control environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``ctrl-aviary-v0`` is registered with entry point
``gym_pybullet_drones.envs:CtrlAviary`` and no keyword arguments (gym_pybullet_drones/__init__.py:3-6), so
``env_kwargs`` is empty and the environment runs with the class defaults: one CF2X drone, PyBullet and control
frequencies of 240 Hz, no GUI and no recording (CtrlAviary.py:12-26).  The id is registered only when the package
is imported: ``gym_pybullet_drones/__init__.py:1`` imports ``register`` and ``:3-6`` calls it at module level, and
``pyproject.toml`` declares no entry point, so ``env_module = "gym_pybullet_drones"`` makes the bridge import that
module before ``gymnasium.make``.

* ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action`` ``{values: [..]}``: the four commanded propeller
  speeds of the drone, flattened from the ``(NUM_DRONES, 4)`` action ``Box`` whose bounds are 0 to ``MAX_RPM``
  (CtrlAviary.py:74-86).  CtrlAviary's own reward is the dummy value -1, its terminated and truncated flags are
  always False and its info is ``{"answer": 42}`` (CtrlAviary.py:144-200), so the episode never ends by itself.
* ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``; a reset puts every drone
  back at its initial XYZ, identity attitude and zero velocity (BaseAviary.py:451-470, :194-205).
* the observation is the 20-value state vector per drone: position, quaternion, roll-pitch-yaw, linear velocity,
  angular velocity and the clipped motor commands (BaseAviary.py:541-561; the bounds in CtrlAviary.py:90-102).

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The gate cannot import gym_pybullet_drones (it needs pybullet, numpy, Pillow and a PyBullet client), and
package code never imports the clone, so the ``fake`` backend is the package's own pure Python aviary (fake.py).
A backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make("ctrl-aviary-v0")``
(GymnasiumDriver.open_native) after the bridge imports ``env_module``.  The upstream requires Python 3.12
(pyproject.toml:14; the install note at README.md:26 and the CI image at .github/workflows/test.yml:21) and, past
Python 3.10, builds pybullet from source (README.md:29-31).  The container run recorded in sim.lock.json used that
path; it was not run again for this change.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002; the fake never calls PyBullet,
so it is F0).  ``fidelity_by_backend["sim"]`` is the REAL simulator's own contract (F1: PyBullet rigid-body dynamics
with contacts), which does not inherit the fake's engine or gaps.  It makes no determinism claim: the upstream reset
accepts a seed but draws no random numbers, and the MHS bridge hashes an incrementing episode counter into its step
state hash.  Every constant and rule cites a line of the clone at the pinned commit
7ebad1ecabd28a7000add2d05f888aa2e837c2cc.  This package is model-authored and unreviewed: the acceptance gate checks
the fake backend; the sim backend is a separate contract.
"""

from mhs.driver import Fact, GymnasiumDriver

REGISTRATION = "gym_pybullet_drones/__init__.py"
AVIARY = "gym_pybullet_drones/envs/BaseAviary.py"
CTRL = "gym_pybullet_drones/envs/CtrlAviary.py"
CF2X = "gym_pybullet_drones/assets/cf2x.urdf"
ENUMS = "gym_pybullet_drones/utils/enums.py"


class CtrlAviary(GymnasiumDriver):
    device_id = "ctrl-aviary"
    env_id = "ctrl-aviary-v0"
    env_module = "gym_pybullet_drones"    # importing it runs register(...) at gym_pybullet_drones/__init__.py:1-6
    native = "gym_pybullet_drones.envs:CtrlAviary"
    backends = {"fake": ".fake:FakeCtrlAviary"}
    display_name = "gym-pybullet-drones CtrlAviary (ctrl-aviary-v0)"
    vendor, model = "LearnSysLab", "gym-pybullet-drones (PyBullet drone simulation)"
    tags = ["quadrotor", "drone", "ctrl-aviary", "pybullet", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing gym_pybullet_drones runs the module-level register call: line 1 imports register from "
             "gymnasium.envs.registration and lines 3-6 call register(id='ctrl-aviary-v0', "
             "entry_point='gym_pybullet_drones.envs:CtrlAviary'), so the id exists only after that import",
             source="upstream_code", ref=f"{REGISTRATION}:1-6"),
        Fact("ctrl-aviary-v0 is registered with entry point gym_pybullet_drones.envs:CtrlAviary and no keyword "
             "arguments", source="upstream_code", ref=f"{REGISTRATION}:3-6"),
        Fact("CtrlAviary defaults to drone model CF2X, one drone, physics PYB (PyBullet), pyb_freq 240 Hz, "
             "ctrl_freq 240 Hz, no GUI and no recording (CtrlAviary.py:12-26)", source="upstream_code",
             ref=f"{CTRL}:12-26"),
        Fact("The gravity constant is 9.8 m/s^2", source="upstream_code", ref=f"{AVIARY}:74"),
        Fact("The CF2X drone's parameters come from its URDF: arm 0.0397 m, kf 3.16e-10, km 7.94e-12, "
             "thrust2weight 2.25, maximum speed 30 km/h, motor mass 0.027 kg", source="upstream_code",
             ref=f"{CF2X}:5-11"),
        Fact("The thrust-to-weight constants give hover RPM sqrt(G*M/(4*KF)) and maximum RPM "
             "sqrt(thrust2weight*G*M/(4*KF))", source="upstream_code", ref=f"{AVIARY}:116-119"),
        Fact("The action space is a Box of shape (NUM_DRONES, 4): the commanded propeller speeds of each drone, "
             "bounded by 0 and MAX_RPM", source="upstream_code", ref=f"{CTRL}:74-86"),
        Fact("The action is clipped to [0, MAX_RPM] before it is applied, so an out-of-range command is clamped by "
             "the environment itself", source="upstream_code", ref=f"{CTRL}:121-140"),
        Fact("The observation space is a Box of shape (NUM_DRONES, 20): position, quaternion, roll-pitch-yaw, "
             "linear velocity, angular velocity and the clipped motor commands; z has a lower bound of 0, the "
             "quaternion components are bounded by +-1, the angles by +-pi and the motor commands by 0 and MAX_RPM",
             source="upstream_code", ref=f"{CTRL}:90-102"),
        Fact("The observation of a drone is the horizontal stack of its position, quaternion, rpy, velocity, "
             "angular velocity and last clipped action", source="upstream_code", ref=f"{AVIARY}:541-561"),
        Fact("CtrlAviary's reward is the dummy value -1, its terminated flag is False, its truncated flag is False "
             "and its info is {'answer': 42}", source="upstream_code", ref=f"{CTRL}:142-200"),
        Fact("ctrl-aviary-v0 is registered without max_episode_steps, so make() adds no TimeLimit and the "
             "environment never truncates", source="upstream_code", ref=f"{REGISTRATION}:3-6"),
        Fact("A reset re-creates the PyBullet simulation and zeroes the kinematic state: the drones start at their "
             "initial XYZ positions with identity attitude and no velocity", source="upstream_code",
             ref=f"{AVIARY}:220-258"),
        Fact("Without initial_xyzs every drone starts on the x axis at multiples of 4*arm at the default initial "
             "height z = COLLISION_H/2 - COLLISION_Z_OFFSET + 0.1, so the single drone of ctrl-aviary-v0 starts at "
             "x=0, y=0, not at the 3-D origin", source="upstream_code", ref=f"{AVIARY}:194-205"),
        Fact("The simulation timestep is 1/pyb_freq = 1/240 s and pyb_freq must be a multiple of ctrl_freq",
             source="upstream_code", ref=f"{AVIARY}:77-83"),
        Fact("The drone models are the enumerations CF2X, CF2P and RACE and the physics backends are PYB, DYN, "
             "PYB_GND, PYB_DRAG, PYB_DW and PYB_GND_DRAG_DW", source="upstream_code", ref=f"{ENUMS}:3-21"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: fake.py is a pure Python stand-in: it integrates only a vertical force balance and never calls PyBullet, so its
    #: level is F0 (absence of dynamics is a gap) and its engine is not the upstream engine.  The REAL simulator's
    #: complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeCtrlAviary (pure Python vertical force-balance stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset accepts the seed the bridge records (fake.py:81-84) but always starts from "
                     "the same fixed state, and its step uses no random generator (fake.py:86-100), so one seed and "
                     "one command sequence repeat exactly. This is the fake's contract only; it was not compared "
                     "with the upstream PyBullet environment",
        },
        # The fake's one vertical update per tick uses DT = 1/PYB_FREQ = 1/240 s (fake.py:27-29), the same value as
        # the upstream physics timestep (BaseAviary.py:77-83).  It is not a PyBullet integration.
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates only the vertical force balance (thrust from the mean motor "
            "speed against gravity) and leaves x, y, attitude and angular velocity at their reset values; it never "
            "calls PyBullet and has no rigid-body, contact or collision model (fake.py:86-100 and :115-124)",
            "the four rotor forces, ground effect, drag, downwash, obstacles and the URDF collision shapes are not "
            "modelled",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the fake's 1/240 s step only",
            "no rendering, no video recording, no GUI debug sliders and no image capture (the fake has no render "
            "path)",
            "the fake re-implements the spaces, dummy reward and flags and reset state in pure Python and was not "
            "compared with the upstream PyBullet environment (gym_pybullet_drones was not importable where the gate "
            "ran)",
            "snapshot and restore are not offered: the fake exposes reset, step and close only",
            "no physical device is modelled and the fake was not compared with a physical drone",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The sim backend is the family default:
    #: ``gymnasium.make("ctrl-aviary-v0")`` after ``env_module`` registers it (gym_pybullet_drones/__init__.py:1-6).
    #: Every value below cites the pinned upstream line that states it; where the clone states nothing, the gaps say
    #: so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: PyBullet (imported as p at BaseAviary.py:12) is the library the environment steps.  The
            # default Physics.PYB is "Base PyBullet physics update" (enums.py:16; CtrlAviary.py:18), and every
            # non-DYN step calls p.stepSimulation (BaseAviary.py:368-370).
            "engine": "pybullet:gym_pybullet_drones.envs.CtrlAviary (p.stepSimulation, Physics.PYB)",
            # F1: PyBullet loads the ground plane and the CF2X URDF as rigid bodies under gravity and advances them
            # with contacts (BaseAviary.py:478-491 and :368-370).  No actuator, sensor or noise dynamics are
            # modelled (the RPM is turned directly into link forces, BaseAviary.py:693-711), so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The upstream accepts a seed and draws no random numbers (BaseAviary.py:220-243 and :194-205), but
                # that is not an MHS hash-equality claim: the bridge hashes an incrementing episode counter into its
                # step state hash (mhs/bridge/gymnasium.py:1391-1397 and :1862), so successive resets of one endpoint
                # do not repeat it.  No upstream determinism guarantee is stated, so the kind is none.
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset accepts seed and calls gymnasium.Env.reset(seed=seed) (BaseAviary.py:220-243), and "
                         "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. The "
                         "served CtrlAviary draws no random numbers: reset re-creates the PyBullet simulation at "
                         "the fixed INIT_XYZS and INIT_RPYS (BaseAviary.py:194-205 and :245-255), and the step is a "
                         "fixed-timestep PyBullet update (BaseAviary.py:368-370 and :480-481), so the seed does not "
                         "select a trajectory. The MHS bridge's step state hash also includes an incrementing episode "
                         "counter (mhs/bridge/gymnasium.py:1391-1397 and :1862), so successive resets of one endpoint "
                         "do not return the same state-hash sequence. No determinism or replay equality is claimed; "
                         "the upstream states no determinism guarantee and no trajectory was compared here",
            },
            # Physics timestep: pyb_freq defaults to 240 Hz (CtrlAviary.py:19), PYB_TIMESTEP = 1/PYB_FREQ
            # (BaseAviary.py:83), and PyBullet is given that value with p.setTimeStep (BaseAviary.py:481).  At the
            # defaults pyb_freq == ctrl_freq, so PYB_STEPS_PER_CTRL is 1 (BaseAviary.py:81) and one served step is
            # one physics step.
            "timestep_ms": 1000.0 / 240.0,
            # Real-time simulation is off (BaseAviary.py:480), gui=False connects with p.DIRECT (CtrlAviary.py:21;
            # BaseAviary.py:168-170), and step has no sleep, so the simulator is not wall-clock paced.
            "realtime_factor": 0,
            # Only BaseAviary.step calls p.stepSimulation (BaseAviary.py:368-370); there is no background clock.
            "clock": "lockstep",
            # reset calls p.resetSimulation and re-runs housekeeping (BaseAviary.py:243-255).
            "reset": "full",
            # The served methods are reset (BaseAviary.py:220-258), step (:259-383) and close (:416-421); the
            # environment exposes no get_state/set_state JSON checkpoint.
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: PyBullet loads the ground plane and the CF2X URDF as rigid "
                "bodies under gravity (BaseAviary.py:478-491) and advances them with p.stepSimulation "
                "(BaseAviary.py:368-370). Actuator, sensor and noise dynamics are not modelled: each commanded RPM "
                "is squared into a link force and the four torques into a yaw torque with no motor spin-up, ESC, "
                "battery or RPM feedback (BaseAviary.py:693-711), so F2 is not claimed",
                "the served defaults use Physics.PYB only; the upstream ground-effect, drag, downwash and explicit "
                "DYN models are not served (CtrlAviary.py:18; BaseAviary.py:343-370), and obstacles=False adds no "
                "obstacle bodies (CtrlAviary.py:23; BaseAviary.py:504-505)",
                "the observation is the exact PyBullet state with no sensor noise, bias or delay "
                "(CtrlAviary.py:106-117; BaseAviary.py:541-561); vision_attributes is False by default, so the "
                "rgb/dep/seg camera arrays are not allocated and rendering is not part of the served observations "
                "(CtrlAviary.py:12-26; BaseAviary.py:38 and :133-140)",
                "timestep_ms declares the physics timestep, not a control period: pyb_freq and ctrl_freq both "
                "default to 240 Hz (CtrlAviary.py:19-20), so one served step is one physics step here "
                "(BaseAviary.py:77-83 and :481)",
                "no wall-clock pacing: realtime_factor 0; p.setRealTimeSimulation(0) (BaseAviary.py:480), gui=False "
                "connects with p.DIRECT (CtrlAviary.py:21; BaseAviary.py:168-170), and step has no sleep",
                "snapshot and restore are not offered: the served methods are reset (BaseAviary.py:220-258), step "
                "(:259-383) and close (:416-421), and the environment exposes no get_state/set_state JSON checkpoint",
                "the pinned source states no wall-clock duration for a step or reset: step calls p.stepSimulation in "
                "a loop with no sleep or timer (BaseAviary.py:343-370) and reset re-creates the simulation without "
                "timing (:220-258), so no timing model or latency claim is made",
                "no determinism claim: reset accepts a seed and calls gymnasium.Env.reset(seed=seed) "
                "(BaseAviary.py:220-243), but CtrlAviary draws no random numbers and starts from the fixed INIT_XYZS "
                "and INIT_RPYS (BaseAviary.py:194-205 and :245-255), so the seed does not select a trajectory; the "
                "MHS bridge also hashes an incrementing episode counter into its step state hash "
                "(mhs/bridge/gymnasium.py:1391-1397 and :1862), so successive resets of one endpoint do not return "
                "the same state-hash sequence",
                "no physical drone was compared with this simulator and no contact, actuator or aerodynamic "
                "parameter was validated against one, so F3 is not claimed",
            ],
        },
    }
