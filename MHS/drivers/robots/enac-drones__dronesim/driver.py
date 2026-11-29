"""OpenMHS driver for gh.enac-drones/dronesim: the CtrlAviary drone simulation (Gymnasium family).

A GymnasiumDriver is configuration only: the upstream class is ``CtrlAviary`` and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where the action is a Dict of one Box per
drone (the Box bounds are the drone's PWM limits read from its URDF), ``cap.world.reset.v1`` takes ``{seed, options}``
and ``cap.world.seed.v1`` ``{seed}``.  On the sim backend the bridge aliases the upstream numeric action key ``"0"``
to ``mhs_key_0``, so its live action path is ``action.mhs_key_0.values``; the numeric-keyed Dict itself is unchanged.

The upstream package is pyBullet plus legacy ``gym`` (setup.py:5-15) and it has no registered Gymnasium id, so the
bridge cannot build it from ``env_id``.  The ``fake`` backend is the package's own deterministic kinematic stand-in
for ``CtrlAviary`` (``.fake:FakeCtrlAviary``); the ``sim`` backend is ``_build_sim_env``, which constructs the real
``dronesim.envs.CtrlAviary:CtrlAviary`` class with its own constructor defaults (``drone_model=['tello']``,
``num_drones=1``, ``gui=False``; CtrlAviary.py:12-27) and one explicit constructor argument.  ``CtrlAviary()`` with the
upstream default ``initial_xyzs=None`` raises ``AttributeError: 'CtrlAviary' object has no attribute 'L'``: the
default-pose branch reads ``self.L``, ``self.COLLISION_H`` and ``self.COLLISION_Z_OFFSET`` (BaseAviary.py:360-367), but
the constructor stores the parsed values in ``self.drones`` and no longer assigns those attributes
(BaseAviary.py:198-219).  The sim factory therefore passes the pose that branch defines for the default one-tello
world, ``(0, 0, .041/2 - 0 + .1) = (0, 0, 0.1205)`` (tello.urdf:69-72), as a NumPy array (BaseAviary.py:373-374,687),
which is also how the upstream examples call the constructor (examples/fly_hexa_6DOF.py:149,179).  That opens a
PyBullet DIRECT connection (BaseAviary.py:333-334) and loads the clone's own tello URDF from its assets directory
(BaseAviary.py:684-686), so no display is needed.  ``README.md:8`` installs the checkout with ``pip3 install -e .``;
the editable install keeps the pinned tree at ``/src`` importable, which the subpackages and assets of this commit
need because ``setup.py:5`` lists only the top-level ``dronesim`` package and the clone has no ``__init__.py`` files.
The fake was not compared with the upstream environment where this package was authored.

The device is a simulated world (mode ``simulated``, catalogue class ``cap.world.*`` at R0): there is no hardware
backend, no native stop path to a machine and no operator-required limit.  This package is model-authored and
unreviewed; its default contract is checked on the fake backend, and the sim backend derives its contract from the
real PyBullet environment.

The ``fidelity`` attribute is the contract of the fake backend (spec 05-fidelity FID-002): F0, because the fake is an
analytic kinematic stand-in, not the upstream F1 PyBullet model.  ``fidelity_by_backend["sim"]`` carries the real
simulator's contract, so the sim endpoint does not publish the fake's contract.  Every Fact cites a line of the clone
at the pinned commit (158e40f4631e64d731f16f81641f629fa7b2a986).
"""

from mhs.driver import Fact, GymnasiumDriver

BASE = "dronesim/envs/BaseAviary.py"
CTRL = "dronesim/envs/CtrlAviary.py"
TELLO = "dronesim/assets/tello.urdf"

#: The constructor argument the sim factory supplies.  It is the pose the upstream default branch defines for one
#: tello: x = y = 0 for drone 0 (dronesim/envs/BaseAviary.py:360-367) and
#: z = COLLISION_H/2 - COLLISION_Z_OFFSET + 0.1, with the tello collision cylinder's .041 m length and zero origin
#: (dronesim/assets/tello.urdf:69-72), i.e. .041/2 + .1 = 0.1205.  The branch itself cannot run because
#: BaseAviary no longer assigns self.L/self.COLLISION_H (dronesim/envs/BaseAviary.py:198-219), so the factory passes
#: the same pose as the (NUM_DRONES, 3) array the upstream examples use (examples/fly_hexa_6DOF.py:149,179) and
#: BaseAviary stores and indexes it as an array (dronesim/envs/BaseAviary.py:373-374,687).
_SIM_ENV_KWARGS = {"initial_xyzs": [[0.0, 0.0, 0.1205]]}


def _build_sim_env(**_options):
    """Build the real upstream ``CtrlAviary`` for the ``sim`` backend.

    ``CtrlAviary``'s own defaults are ``drone_model=['tello']``, ``num_drones=1`` and ``gui=False``
    (dronesim/envs/CtrlAviary.py:12-27), so the constructor connects to PyBullet with ``p.DIRECT``
    (dronesim/envs/BaseAviary.py:333-334) and loads the tello URDF from the clone's assets directory
    (dronesim/envs/BaseAviary.py:684-686).  ``initial_xyzs`` is the one explicit argument: the default ``None``
    branch reads ``self.L`` and the collision attributes that ``BaseAviary.__init__`` no longer assigns
    (dronesim/envs/BaseAviary.py:198-219, :360-367), while the upstream examples pass an array
    (examples/fly_hexa_6DOF.py:149,179); the value is that branch's one-tello pose
    (dronesim/envs/BaseAviary.py:360-367; dronesim/assets/tello.urdf:69-72).  The returned object is the upstream
    instance; nothing on it is wrapped or replaced.
    """
    import numpy as np

    from dronesim.envs.CtrlAviary import CtrlAviary

    return CtrlAviary(initial_xyzs=np.array(_SIM_ENV_KWARGS["initial_xyzs"], dtype=np.float64))


class CtrlAviary(GymnasiumDriver):
    device_id = "ctrl-aviary"
    # The upstream registers no gym id (the examples construct CtrlAviary directly), so a gym.make(env_id) path
    # would be an invented id.  env_id stays unset; the sim backend builds the real class directly.
    env_id = None
    #: The upstream constructor argument the sim factory supplies (see ``_SIM_ENV_KWARGS``): the default one-tello
    #: pose as a (1, 3) array, because the constructor's ``initial_xyzs=None`` branch reads attributes it no longer
    #: defines (dronesim/envs/BaseAviary.py:198-219, :360-367) and the examples pass ``initial_xyzs`` explicitly
    #: (examples/fly_hexa_6DOF.py:149,179).
    env_kwargs = dict(_SIM_ENV_KWARGS)
    native = "dronesim.envs.CtrlAviary:CtrlAviary"
    # ``fake`` is this package's stand-in; ``sim`` constructs the upstream environment class (CtrlAviary.py:7)
    # through ``_build_sim_env``.  The sim entry is a callable, so the lock's string entries (``fake`` only,
    # unchanged) stay the declared package backends.
    backends = {"fake": ".fake:FakeCtrlAviary", "sim": _build_sim_env}
    display_name = "dronesim CtrlAviary (PyBullet multi-drone simulation)"
    vendor, model = "enac-drones", "dronesim CtrlAviary"
    tags = ["dronesim", "pybullet", "gym", "quadrotor", "multi-drone", "simulation", "world-sim"]
    facts = [
        Fact("dronesim is a pyBullet and gym-pybullet-drones based heterogeneous multi vehicle control and "
             "simulation framework", source="vendor_doc", ref="README.md:3"),
        Fact("BaseAviary subclasses gym.Env", source="upstream_code", ref=f"{BASE}:122"),
        Fact("CtrlAviary subclasses BaseAviary", source="upstream_code", ref=f"{CTRL}:7"),
        Fact("CtrlAviary's constructor defaults to one tello drone and gui=False", source="upstream_code",
             ref=f"{CTRL}:12-27"),
        Fact("With gui False, BaseAviary connects to PyBullet with p.DIRECT, so the sim backend needs no display",
             source="upstream_code", ref=f"{BASE}:333-334"),
        Fact("BaseAviary imports pybullet and pybullet_data", source="upstream_code", ref=f"{BASE}:14-15"),
        Fact("BaseAviary loads the plane from pybullet_data and each drone URDF from its own ../assets directory",
             source="upstream_code", ref=f"{BASE}:676-693"),
        Fact("The URDF parser reads each drone file from ../assets next to BaseAviary.py",
             source="upstream_code", ref=f"{BASE}:2048-2050"),
        Fact("BaseAviary imports dronesim.database.propeller_database and the dronesim.utils.utils helpers",
             source="upstream_code", ref=f"{BASE}:18-22"),
        Fact("README.md installs the checkout with pip3 install -e .", source="vendor_doc", ref="README.md:8"),
        Fact("The quad-copter physics adds unseeded np.random.normal force and torque noise on every step",
             source="upstream_code", ref=f"{BASE}:1518-1525"),
        Fact("CtrlAviary's action space is a Dict with one Box per drone, its low from that drone's MIN_PWM and its "
             "high from MAX_PWM", source="upstream_code", ref=f"{CTRL}:111-116"),
        Fact("The default tello drone has four actuators (actuator_nr=4)", source="upstream_code",
             ref=f"{TELLO}:30"),
        Fact("The tello URDF's PWM limit is 0 to 1 per actuator", source="upstream_code", ref=f"{TELLO}:47"),
        Fact("CtrlAviary declares a per-drone observation Dict {state: Box(16), neighbors: MultiBinary(NUM_DRONES)}",
             source="upstream_code", ref=f"{CTRL}:156-208"),
        Fact("The observation state vector stacks position (3), quaternion (4), roll-pitch-yaw (3), velocity (3), "
             "angular velocity (3) and the last motor command (4 for tello); its docstring declares it (20,)",
             source="upstream_code", ref=f"{BASE}:764-783"),
        Fact("BaseAviary.reset() takes no seed or options argument", source="upstream_code", ref=f"{BASE}:406"),
        Fact("BaseAviary.step returns the four-value tuple obs, reward, done, info", source="upstream_code",
             ref=f"{BASE}:555"),
        Fact("BaseAviary.step advances the PyBullet simulation with p.stepSimulation for each aggregate physics step",
             source="upstream_code", ref=f"{BASE}:543"),
        Fact("CtrlAviary's default physics frequency is 240 Hz", source="upstream_code", ref=f"{CTRL}:21"),
        Fact("BaseAviary sets TIMESTEP = 1.0 / SIM_FREQ", source="upstream_code", ref=f"{BASE}:185-186"),
        Fact("BaseAviary uses gravity 9.8 m/s^2", source="upstream_code", ref=f"{BASE}:182"),
        Fact("CtrlAviary returns reward -1 on every step", source="upstream_code", ref=f"{CTRL}:278"),
        Fact("CtrlAviary returns done False on every step: it declares no terminal state", source="upstream_code",
             ref=f"{CTRL}:293"),
        Fact("CtrlAviary returns info {'answer': 42} on every step", source="upstream_code", ref=f"{CTRL}:308-310"),
        Fact("BaseAviary.__init__ parses each URDF into a Drone and keeps the results in self.drones; the commented "
             "block that assigned self.L, self.COLLISION_H and self.COLLISION_Z_OFFSET is not executed",
             source="upstream_code", ref=f"{BASE}:198-219"),
        Fact("When initial_xyzs is None, BaseAviary.__init__ reads self.L, self.COLLISION_H and "
             "self.COLLISION_Z_OFFSET to set the default pose, so the default CtrlAviary() constructor raises "
             "AttributeError before _housekeeping loads the drones", source="upstream_code", ref=f"{BASE}:360-367"),
        Fact("The tello collision cylinder has length .041 m and origin z 0, so the default-pose formula gives "
             "z = .041/2 - 0 + .1 = 0.1205 and x = y = 0 for drone 0", source="upstream_code", ref=f"{TELLO}:69-72"),
        Fact("BaseAviary stores an explicit initial_xyzs unchanged", source="upstream_code", ref=f"{BASE}:373-374"),
        Fact("BaseAviary loads drone i at INIT_XYZS[i, :], so the explicit initial pose must be an array that "
             "supports row indexing", source="upstream_code", ref=f"{BASE}:687"),
        Fact("The upstream example defines INIT_XYZS as a NumPy (1, 3) array", source="upstream_code",
             ref="examples/fly_hexa_6DOF.py:149"),
        Fact("The upstream example passes initial_xyzs=INIT_XYZS to CtrlAviary", source="upstream_code",
             ref="examples/fly_hexa_6DOF.py:179"),
        Fact("The adjacency matrix starts as the identity and marks a pair of drones as neighbours when their "
             "distance is below NEIGHBOURHOOD_RADIUS", source="upstream_code", ref=f"{BASE}:901-921"),
        Fact("setup.py installs only the top-level dronesim package and requires numpy, scipy, Pillow, matplotlib, "
             "cycler, gym and pybullet", source="upstream_code", ref="setup.py:5-15"),
    ]
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fidelity contract of the fake backend (spec 05-fidelity section 2).  The bridge derives the engine and
    #: lockstep clock; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "dronesim:pybullet-CtrlAviary (package fake: analytic kinematics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "BaseAviary.reset() takes no seed (dronesim/envs/BaseAviary.py:406), so the bridge's legacy "
                     "reset fallback calls it without one.  The fake uses no RNG, so a seed repeats the fake "
                     "trajectory; the seed is recorded but not consumed.  The real simulator's contract is "
                     "fidelity_by_backend['sim'].",
        },
        "timestep_ms": 1000.0 / 240.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a kinematic stand-in, not the upstream F1 PyBullet model: no contacts, mass and "
            "inertia dynamics, aerodynamics, ground effect, downwash, drag, actuator, sensor or noise model; the "
            "PWM command moves the published state by fixed per-tick increments",
            "the fake models one four-motor tello drone (CtrlAviary's default drone_model ['tello'], num_drones 1); "
            "multi-drone adjacency, other drone models and initial_xyzs, initial_vels and initial_rpys are not "
            "modelled",
            "the fake publishes the single tello's four PWM commands as one Box(4) instead of upstream's Dict keyed "
            "by the numeric drone index ('0'); the bridge aliases that key to mhs_key_0 on the sim backend, and for "
            "one drone the four commands are the same; the fake's step also accepts the upstream Dict form",
            "CtrlAviary declares a 16-element state Box but _getDroneStateVector returns 16 values plus the last "
            "motor command (20 for tello); the fake publishes a 20-element Box and returns the 20-value state",
            "the upstream reset() takes no seed or options and the fake uses no RNG; cap.world.seed.v1 is served by "
            "the family but does not change the fake trajectory, and the sim backend's unseeded np.random.normal "
            "noise (BaseAviary.py:1518-1525) means a seed does not repeat a real trajectory either",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "the fake was never compared with the upstream environment where this package was authored, and the "
            "model was never validated against a physical drone",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002), selected for the ``sim`` backend so the endpoint
    #: does not publish the fake's F0 contract.  The sim factory builds the upstream ``CtrlAviary`` (CtrlAviary.py:7)
    #: with ``Physics.PYB`` (CtrlAviary.py:20), whose default freq is 240 Hz (CtrlAviary.py:21), so
    #: ``BaseAviary.__init__`` sets TIMESTEP = 1/240 s (BaseAviary.py:185-186) and ``_housekeeping`` passes it to
    #: ``p.setTimeStep`` (BaseAviary.py:675); the step calls p.stepSimulation (BaseAviary.py:543).  The physics adds
    #: unseeded np.random.normal force and torque noise (BaseAviary.py:1518-1525), and reset() takes no seed
    #: (BaseAviary.py:406), so the trajectory is statistical, not reproducible.  The served world is not wall-clock
    #: paced (p.setRealTimeSimulation(0), BaseAviary.py:674), the Gymnasium family declares the lockstep clock
    #: (MHS/sdk/src/mhs/driver/families.py:2078), reset() rebuilds the simulation (BaseAviary.py:416-424), and the
    #: endpoint configures no checkpoint profile and therefore exposes no MHS snapshot/restore
    #: (driver.py:73-223; MHS/sdk/src/mhs/bridge/gymnasium.py:1214-1220,1234-1237).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:Physics.PYB (dronesim CtrlAviary)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "none",
                "notes": "The default quad-copter physics adds np.random.normal force noise (sigma 0.01) and "
                         "torque noise (sigma 0.001) per actuator on every step "
                         "(dronesim/envs/BaseAviary.py:1518-1525), drawn from the global NumPy RNG; "
                         "BaseAviary.reset() takes no seed (dronesim/envs/BaseAviary.py:406).  The bridge records a "
                         "seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1799,2160-2161), but neither "
                         "reset nor the noise uses it, so a trajectory is not reproducible.",
            },
            #: p.setTimeStep(1/240 s): CtrlAviary.py:21, BaseAviary.py:185-186 and :675.
            "timestep_ms": 1000.0 / 240.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the upstream PyBullet rigid-body model of the default one-tello world runs Physics.PYB "
                "(dronesim/envs/CtrlAviary.py:20) with p.stepSimulation (dronesim/envs/BaseAviary.py:543); the "
                "quad-copter forces and torques carry unseeded np.random.normal noise (BaseAviary.py:1518-1525), "
                "so a trajectory repeats only statistically",
                "actuator fidelity: the propeller forces are applied as external forces to the URDF links "
                "(dronesim/envs/BaseAviary.py:1528-1536); the served default sets wind = 0 "
                "(BaseAviary.py:1544), so the wind-drag block (BaseAviary.py:1546-1566) is not applied, and the "
                "Physics.PYB branch calls only _physics (BaseAviary.py:522-524), not _groundEffect or _downwash, "
                "so no additional aerodynamic, ground-effect, drag or downwash force is applied beyond the "
                "propeller thrust",
                "reset() takes no seed (dronesim/envs/BaseAviary.py:406); the bridge records a seed for the next "
                "reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1799,2160-2161), but the noise uses the global "
                "np.random stream (BaseAviary.py:1518-1525), so the seed does not control the trajectory",
                "no wall-clock pacing: realtime_factor 0, p.setRealTimeSimulation(0) (BaseAviary.py:674) and "
                "ticks advance simulated time by timestep_ms only (p.setTimeStep at BaseAviary.py:675, "
                "p.stepSimulation at :543)",
                "The endpoint configures no checkpoint profile and therefore exposes no MHS snapshot/restore "
                "(driver.py:73-223 declares no checkpoint_by_backend and sets snapshot_restore false; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:1214-1220,1234-1237)",
                "CtrlAviary's state Box declares 16 values (dronesim/envs/CtrlAviary.py:156-208) while "
                "_getDroneStateVector returns 16 values plus the last motor command, 20 for tello "
                "(dronesim/envs/CtrlAviary.py:225-230; dronesim/envs/BaseAviary.py:659-662,775-790); the bridge "
                "publishes the 20 values it receives and does not truncate them "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1525-1533)",
                "only the default one-tello world is built (dronesim/envs/CtrlAviary.py:12-27; the sim factory "
                "passes one fixed initial_xyzs pose); multi-drone worlds, other drone models and "
                "initial_xyzs/vels/rpys are not configurable from MHS",
                "the model was never validated against a physical drone",
            ],
        },
    }
