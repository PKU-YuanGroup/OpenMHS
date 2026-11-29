"""OpenMHS driver for gh.robotcasters/b1env: the Unitree B1 simulation environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: the bridge derives the contract from the environment's action and
observation spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with a 12-element ``action.values`` bounded by
the URDF effort limits, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The upstream ``B1Sim`` is a ``gymnasium.Env`` subclass but not a standard Gymnasium environment: ``reset`` and
``step`` return only the info dict ``{"q", "dq"}`` (B1Env/b1_env.py:118-121 and :132-138).  ``B1Env/b1_env.py:19``
defines that class and the module never calls ``register``, so ``env_id`` stays None and ``gymnasium.make`` cannot
build it.  ``backends["fake"]`` is the package's pure Python stand-in.  ``backends["sim"]`` is ``_build_sim_b1``,
which constructs ``B1Sim()`` with the constructor defaults (B1Env/b1_env.py:20-21).  ``render_mode`` None opens a
PyBullet DIRECT client (B1Env/b1_env.py:35-36).  ``_GymStep`` forwards that object.  Its ``reset`` and ``step``
place the returned ``q`` and ``dq`` into the observation Box the constructor builds, joint positions followed by
joint velocities (B1Env/b1_env.py:89-95), and pass the info dict through unchanged.  Those methods return no reward
and no termination flags (B1Env/b1_env.py:123-138); the wrapper passes reward None, which the bridge reads as 0,
and terminated and truncated false.

The fake backend does not import the clone.  ``B1Sim`` imports numpy, pybullet and gymnasium and builds a pinocchio
``RobotWrapper`` (B1Env/b1_env.py:3-16 and :54-55).  setup.cfg does not list pinocchio (setup.cfg:18-22); the README
installs it with conda before the package (README.md:12-16).  ``b1_env.py`` does not import bullet_utils; the README
installs that package for the other examples (README.md:18-24).  The upstream PyBullet environment was not run in
this workspace and the fake was never compared with it.

The class-level ``fidelity`` is the fake backend's contract (spec 05-fidelity FID-002): the tested backend is the
per-joint kinematic stand-in, so it is F0.  ``fidelity_by_backend["sim"]`` is the real simulator's own contract:
``B1Sim`` steps PyBullet (``p.stepSimulation``, B1Env/b1_env.py:133), which is F1.  The bridge's derived contract calls
the environment "seeded" because the class contract carries a reset seed input; the upstream reset accepts seed and
options but draws nothing from them (B1Env/b1_env.py:97-121), so both contracts declare determinism none.  Every fact
cites a line of the clone at the pinned commit cdf57676193c1bbe15960157aac059a291c0e89c.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

B1_ENV = "B1Env/b1_env.py"
B1_URDF = "B1Env/robots/b1_raw.urdf"


def _observation(info):
    """``q`` followed by ``dq``, the observation Box ``B1Sim`` builds (B1Env/b1_env.py:89-95).

    ``reset`` and ``step`` return those arrays only inside ``{"q", "dq"}`` (B1Env/b1_env.py:118-121, :132-138
    and :150-156).  ``float`` keeps each value and drops the numpy scalar type.
    """
    return [float(value) for value in list(info["q"]) + list(info["dq"])]


class _GymStep:
    """``B1Sim`` with ``reset`` and ``step`` in the tuple shape the Gymnasium bridge unpacks.

    The wrapped object is the upstream instance.  ``step`` passes the action through and returns the info dict
    ``B1Sim.step`` returned (B1Env/b1_env.py:132-138).  That method names no reward, terminated, or truncated;
    reward None is what the bridge reads as 0, and the two flags stay false.  Every other attribute, including
    the spaces and ``close``, is the upstream object's.
    """

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def reset(self, *, seed=None, options=None):
        info = self._env.reset(seed=seed, options=options)
        return _observation(info), info

    def step(self, action):
        info = self._env.step(action)
        return _observation(info), None, False, False, info


def _build_sim_b1(**_options):
    """Build ``B1Sim()`` for the ``sim`` backend.

    The class is ``B1Env.b1_env:B1Sim`` (B1Env/b1_env.py:19).  The constructor defaults are ``render_mode`` None,
    ``record_path`` None and ``useFixedBase`` False (B1Env/b1_env.py:20-21); None selects the DIRECT client
    (B1Env/b1_env.py:35-36).  The import is inside this function, so the fake backend does not import pybullet
    or pinocchio.
    """
    from B1Env.b1_env import B1Sim

    return _GymStep(B1Sim())


class UnitreeB1(GymnasiumDriver):
    device_id = "unitree-b1"
    env_id = None
    native = "B1Env.b1_env:B1Sim"
    backends = {"fake": ".fake:FakeB1Sim", "sim": _build_sim_b1}
    display_name = "Unitree B1 Simulation Environment (B1Sim)"
    vendor, model = "RobotCasters", "Unitree B1"
    tags = ["unitree", "b1", "quadruped", "pybullet", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The project titles itself the Unitree B1 Simulation Environment, a simulation environment for the "
             "Unitree B1 robot", source="vendor_doc", ref="README.md:1-2"),
        Fact("B1Sim subclasses gymnasium.Env and imports Env and spaces from gymnasium", source="upstream_code",
             ref=f"{B1_ENV}:6-19"),
        Fact("B1Sim's constructor defaults are render_mode None, record_path None and useFixedBase False",
             source="upstream_code", ref=f"{B1_ENV}:19-21"),
        Fact("The constructor opens an in-process PyBullet client: GUI when render_mode is 'human' and DIRECT "
             "otherwise", source="upstream_code", ref=f"{B1_ENV}:31-36"),
        Fact("PyBullet gravity is (0, 0, -9.81) and the PyBullet time step is 1/240 s", source="upstream_code",
             ref=f"{B1_ENV}:38-39"),
        Fact("The bundled b1_raw.urdf is loaded at base position [0.0, 0.0, 1.0], with useFixedBase passed through",
             source="upstream_code", ref=f"{B1_ENV}:46-52"),
        Fact("A pinocchio RobotWrapper is built from the same URDF", source="upstream_code",
             ref=f"{B1_ENV}:54-55"),
        Fact("The spaces are built from every non-fixed joint: observation q bounds from jointLowerLimit and "
             "jointUpperLimit, the velocity bound from jointMaxVelocity, and the action bounds from "
             "+-jointMaxForce", source="upstream_code", ref=f"{B1_ENV}:69-79"),
        Fact("The observation Box is the joint positions followed by the joint velocities and the action Box is the "
             "joint torques, all as float32 arrays", source="upstream_code", ref=f"{B1_ENV}:89-95"),
        Fact("reset sets 12 target joint angles to 0.0 and resets each active joint to angle 0.0 with velocity 0.0",
             source="upstream_code", ref=f"{B1_ENV}:113-116"),
        Fact("reset returns only the q/dq info dict, not a gymnasium (observation, info) pair", source="upstream_code",
             ref=f"{B1_ENV}:118-121"),
        Fact("step applies the torque command, advances PyBullet by one step and returns only the q/dq info dict, "
             "not a gymnasium five-tuple", source="upstream_code", ref=f"{B1_ENV}:132-138"),
        Fact("get_info returns {'q': q, 'dq': dq}", source="upstream_code", ref=f"{B1_ENV}:150-156"),
        Fact("get_state reads 12 joint positions and velocities with p.getJointState over the active joint ids",
             source="upstream_code", ref=f"{B1_ENV}:162-176"),
        Fact("send_joint_command applies the commanded torques with p.TORQUE_CONTROL and zero position and velocity "
             "gains", source="upstream_code", ref=f"{B1_ENV}:203-219"),
        Fact("The hip joint limit is effort 91.0035, lower -0.75, upper 0.75 and velocity 19.69; the same limit is "
             "declared for the other three hips", source="upstream_code", ref=f"{B1_URDF}:62"),
        Fact("The thigh joint limit is effort 93.33, lower -1.0, upper 3.5 and velocity 23.32; the same limit is "
             "declared for the other three thighs", source="upstream_code", ref=f"{B1_URDF}:119"),
        Fact("The knee joint limit is effort 140, lower -2.6, upper -0.6 and velocity 15.55; the same limit is "
             "declared for the other three knees", source="upstream_code", ref=f"{B1_URDF}:176"),
        Fact("setup.cfg declares numpy>=1.22.3, scipy==1.8.0, pybullet==3.2.5 and gymnasium==0.26.3 as "
             "install_requires; pinocchio and bullet_utils are installed separately per the README",
             source="upstream_code", ref="setup.cfg:18-22"),
        Fact("The README requires pinocchio and bullet_utils to be installed before the package itself",
             source="vendor_doc", ref="README.md:12-24"),
    ]
    safe_state = ("the simulation stops advancing: the runtime latches the e-stop, no further step or reset is "
                  "accepted until mhs.safety.reset clears the latch, and the last joint state stays readable")
    #: The fake backend's contract (spec 05-fidelity FID-002).  The tested stand-in integrates each joint on its
    #: own with one scalar inertia (fake.py:31 and :82-90), so it is F0: no contacts, floating-base dynamics,
    #: inertia coupling, gravity, friction, actuator or sensor model.  ``engine`` names that stand-in, not PyBullet.
    #: determinism none: the fake reset accepts seed and options and ignores them, like the upstream reset
    #: (B1Env/b1_env.py:97-121); it zeroes its own 12 joints and velocities, so resets repeat, but this contract
    #: claims no seed-controlled or bit-identical replay.  timestep_ms 1000/240 copies the upstream PyBullet step
    #: (B1Env/b1_env.py:39).  realtime_factor 0 and clock lockstep: the fake advances only when
    #: cap.world.step.v1 calls step.  reset full: the stand-in zeroes all of its own state (fake.py:61-72); the
    #: upstream reset is partial (B1Env/b1_env.py:113-116) and is described by the sim contract below.
    #: snapshot_restore false: neither backend serves snapshot or restore.
    fidelity = {
        "engine": "analytic:B1Sim-fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "the fake reset accepts seed and options and ignores them, like the upstream reset "
                     "(B1Env/b1_env.py:97-121). It zeroes its own 12 joint positions and velocities, so a reset "
                     "repeats, but this contract makes no seed-controlled or bit-identical replay claim",
        },
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a per-joint kinematic stand-in with one placeholder inertia "
            "(fake.py:31 and :82-90); it has no contacts, floating-base dynamics, inertia coupling, gravity, "
            "friction, actuator or sensor model, or mesh and plane scene, and it was never compared with the "
            "upstream PyBullet simulator, which was not run",
            "the fake's reset zeroes its own 12 joint positions and velocities (fake.py:61-72), which is full for "
            "the stand-in. The upstream reset zeroes only the 12 actuated joints (B1Env/b1_env.py:113-116) and "
            "restores neither the floating base nor the PyBullet world, so the sim contract's reset is partial",
            "the upstream reset and step return only {'q', 'dq'} (B1Env/b1_env.py:118-121 and :132-138); the fake "
            "converts q and dq into the 24-element observation and returns reward 0 with terminated and truncated "
            "false so the Gymnasium bridge can serve the environment",
            "the upstream reset sets every active joint to 0.0 (B1Env/b1_env.py:113-116) while the four knees have "
            "the URDF upper limit -0.6 (B1Env/robots/b1_raw.urdf:176), so the reset observation lies outside the "
            "observation Box for those joints; the fake carries the same zero state and the bridge does not reject "
            "it",
            "the package is checked on the fake backend only: the upstream needs pybullet, gymnasium, numpy, "
            "pinocchio and bullet_utils (setup.cfg:18-22, README.md:12-24) and no upstream run was made",
            "no wall-clock pacing (realtime_factor 0); only cap.world.step.v1 advances simulated time, one "
            "1000/240 ms step per tick",
            "rendering (render_mode 'human', B1Env/b1_env.py:31-34) is not exposed by the cap.world.* classes",
            "snapshot and restore are not offered: B1Sim exposes get_state but no set_state",
            "no physical Unitree B1 is modelled by the stand-in and no physical device was compared",
        ],
    }
    #: The sim backend's own contract: ``_build_sim_b1`` constructs the upstream ``B1Sim`` (B1Env/b1_env.py:19)
    #: with its constructor defaults (:20-21), so the served engine is PyBullet (``import pybullet as p`` at
    #: B1Env/b1_env.py:4; the default ``render_mode`` None opens ``p.DIRECT`` at :35-36) and ``step`` calls
    #: ``p.stepSimulation()`` (:133).
    #: engine ``pybullet``: B1Env/b1_env.py:4 imports it and :35-36 opens the default DIRECT client; the constructor
    #: sets gravity (0, 0, -9.81) and the time step 1/240 s (:38-39), loads plane.urdf (:42-43) and b1_raw.urdf
    #: (:46-52), and step advances it (:132-133).
    #: fidelity_level F1: rigid-body dynamics with contacts (``p.stepSimulation``, :133; the served b1_raw.urdf
    #: declares collision shapes, e.g. B1Env/robots/b1_raw.urdf:43-48), but no actuator model beyond direct torque
    #: with zero position and velocity gains (:203-219), no sensor or noise model (the observation is
    #: ``p.getJointState`` at :162-176 plus a pinocchio kinematics update at :178-201), and no contact surface
    #: parameters in the served URDF or code (a gap below), so F2 is not claimed; no physical device was compared,
    #: so F3 is not claimed.
    #: determinism none: ``reset`` accepts seed and options and draws nothing from them, and seeds no generator
    #: (:97-121); no numpy, Python or PyBullet RNG is seeded.  The source states no determinism guarantee and sets
    #: no PyBullet deterministic-overlap, single-thread or solver option (the only ``changeDynamics`` call is in the
    #: unserved B1Env/b1wrapper.py:52-59); reset restores only the 12 actuated joints (:113-116), not the floating
    #: base, the PyBullet world or its clock, and the Gymnasium bridge includes the incrementing episode and tick
    #: counters in its state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862), so no reset-based
    #: replay is claimed.
    #: timestep_ms 1000/240: ``p.setTimeStep(1 / 240)`` (:39); ``step`` calls one ``p.stepSimulation()`` (:132-138)
    #: and the source has no frame-skip or decimation constant.  realtime_factor 0 and clock lockstep: ``step``
    #: calls ``p.stepSimulation`` and returns with no sleep or wall-clock sync (:132-138), and the clone calls no
    #: ``p.setRealTimeSimulation``; simulated time advances only inside ``cap.world.step.v1``.
    #: reset partial: only the 12 actuated joints are zeroed (:113-116); the floating base, plane, contact caches
    #: and PyBullet clock remain (no ``resetSimulation`` call).  snapshot_restore false: ``get_state`` (:162-176)
    #: exists but there is no ``set_state``, snapshot or restore method, and the driver configures no JSON
    #: checkpoint profile (MHS/sdk/src/mhs/bridge/gymnasium.py:992-997 and :1013-1015).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream reset accepts seed and options but draws nothing from them and seeds no "
                         "generator (B1Env/b1_env.py:97-121); no numpy, Python or PyBullet generator is seeded. "
                         "The source states no determinism guarantee and sets no PyBullet deterministic-overlap, "
                         "single-thread or solver option (the only changeDynamics call is in the unserved "
                         "B1Env/b1wrapper.py:52-59), so contact ordering and solver determinism are not "
                         "established. Reset leaves the floating base and the PyBullet world in place, and the "
                         "Gymnasium bridge includes the incrementing episode and tick counters in its state hash "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862), so it does not restore a known "
                         "initial state or a repeatable hash sequence",
            },
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts only, not F2: step calls p.stepSimulation "
                "(B1Env/b1_env.py:133) with gravity (0, 0, -9.81) (:38) on plane.urdf (:42-43) and b1_raw.urdf "
                "(:46-52); the served URDF declares collision shapes (B1Env/robots/b1_raw.urdf:43-48) and sets the "
                "actuated joints' damping and friction to zero (e.g. :61; the same line repeats for the other "
                "eleven). There is no actuator model beyond direct "
                "torque with zero position and velocity gains (:203-219) and no sensor or noise model: the "
                "observation is p.getJointState (:162-176) plus the pinocchio kinematics update (:178-201), so F2 "
                "is not claimed",
                "the pinned source does not state the contact surface parameters for the served B1Sim path: the "
                "served b1_raw.urdf declares "
                "collision shapes (B1Env/robots/b1_raw.urdf:43-48) but no friction, restitution or contact-stiffness "
                "values, B1Sim calls no p.changeDynamics or p.setPhysicsEngineParameter (searched "
                "B1Env/b1_env.py:1-219 and B1Env/robots/b1_raw.urdf:1-842), and plane.urdf comes from pybullet_data "
                "(B1Env/b1_env.py:42-43); the changeDynamics call at B1Env/b1wrapper.py:52-59 and the "
                "lateral_friction/restitution values in B1Env/robots/b1_box_collide.urdf:279-280 and "
                "B1Env/robots/b1_mesh_collide.urdf:279-280 are on paths the served B1Sim does not use, so contact "
                "friction, restitution, contact stiffness and solver parameters are PyBullet defaults, not stated "
                "by the pinned source",
                "no physical Unitree B1 was compared or measured; the source states no validation record, so F3 is "
                "not claimed",
                "reset is partial: it zeroes only the 12 actuated joints and sets their velocity to 0 "
                "(B1Env/b1_env.py:113-116); it restores neither the floating base nor the PyBullet world, never "
                "calls p.resetSimulation, and ignores seed and options (:97-121), so the simulation clock, contact "
                "caches and base state persist and a reset does not return to a known initial state",
                "no determinism claim: the source states no determinism guarantee and seeds no random generator "
                "(B1Env/b1_env.py:97-121); it sets no PyBullet deterministic-overlap, single-thread or solver option "
                "(no p.setPhysicsEngineParameter call in B1Env/b1_env.py; the changeDynamics call at "
                "B1Env/b1wrapper.py:52-59 is not on the served B1Sim path), and reset leaves the floating base and "
                "the PyBullet world in place (:113-116), so reset does not return to a known initial state. The "
                "Gymnasium bridge also includes the incrementing episode and tick counters in its state hash "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862), so identical state hashes from the same "
                "actions are not established; determinism.kind none is the absence of a claim, not a claim that runs "
                "vary",
                "reset and step return only {'q', 'dq'} (B1Env/b1_env.py:118-121 and :132-138). The driver supplies "
                "reward 0 and terminated/truncated false for the Gymnasium five-tuple; the upstream models neither a "
                "reward nor episode termination",
                "the 0.0 reset angle is inside the observation Box only for the hip and thigh joints: the four knees "
                "have the URDF upper limit -0.6 (B1Env/robots/b1_raw.urdf:176), so those reset positions lie outside "
                "the observation Box; the bridge carries the observation as returned and does not reject it",
                "no wall-clock pacing: realtime_factor 0; B1Sim calls no p.setRealTimeSimulation, and step calls "
                "p.stepSimulation and returns without sleeping or wall-clock sync (B1Env/b1_env.py:132-138); "
                "simulated time advances only inside cap.world.step.v1, one 1/240 s PyBullet step per tick (:39 and "
                ":133), with no frame-skip constant",
                "snapshot and restore are not offered: B1Sim defines get_state (B1Env/b1_env.py:162-176) but no "
                "set_state or snapshot/restore method, and the driver configures no JSON checkpoint profile, so the "
                "Gymnasium bridge has no protocol snapshot support (MHS/sdk/src/mhs/bridge/gymnasium.py:992-997 and "
                ":1013-1015)",
                "rendering (render_mode 'human', B1Env/b1_env.py:31-34) is not exposed by the cap.world.* classes; "
                "the served constructor default is render_mode None, which opens the DIRECT client (:20-21 and "
                ":35-36)",
                "the source states no wall-clock duration for a step or reset; 1/240 s is the simulated physics step "
                "(B1Env/b1_env.py:39), not a measured runtime",
            ],
        },
    }
