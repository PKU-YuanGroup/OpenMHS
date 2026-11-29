"""OpenMHS driver for gh.jyf588/simgan: the SimGAN HopperURDFEnv-v3 environment (a Gymnasium family driver).

The card names four entry symbols of the clone; this package serves one of them, ``HopperURDFEnvV3``
(``my_pybullet_envs/hopper_env_v3.py:32``), through ``GymnasiumDriver``.  The environment is an old-style ``gym.Env``:
``reset()`` takes no seed, ``step(a)`` returns a four-tuple and ``seed(seed)`` is a separate method.  The Gymnasium
bridge handles exactly that legacy API (it calls ``seed()`` and retries ``reset()`` when ``reset(seed=...)`` is
refused), so the card's family-config decision stands; there is no deviation from the card.

The contract is derived from the environment's spaces: the action is a ``Box`` of three elements bounded by -1 and
+1 (``hopper_env_v3.py:100-103``) and the observation is an eleven-element ``Box`` with infinite bounds
(``hopper_env_v3.py:104-106``).  ``cap.world.step.v1`` takes ``{ticks, action: {values: [3 numbers]}}``,
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated
(R0): there is no hardware backend and no operator-required limit.

The ``fake`` backend is the package's own kinematic stand-in (``fake.py``).  Package code never imports the clone, so
the fake gate does not need pybullet or gym.  A backend name that ``backends`` does not list (``sim``) is served by
``gym.make(env_id, **env_kwargs)`` (``GymnasiumDriver.open_native``) after the bridge imports ``env_module``.
Importing ``my_pybullet_envs`` runs the legacy ``register`` call for ``HopperURDFEnv-v3``
(``my_pybullet_envs/__init__.py:15-38``).  ``render=False`` is the constructor's headless client
(``hopper_env_v3.py:77-80``); this workspace does not run that path, and ``sim.lock.json`` records the
orchestrator's run.

The ``fidelity`` attribute is the FAKE backend's contract (spec 05-fidelity FID-002): the fake is a kinematic
reimplementation, so it is F0.  ``fidelity_by_backend["sim"]`` is the REAL simulator's own contract: the upstream
PyBullet rigid-body model with contacts, at F1, with the upstream's seeded noise.  Every upstream value there cites
a line of the clone at the pinned commit (23283d7b5629f1653567b2437bb28aac1cc17169); bridge-owned behavior cites the
SDK.  The fake backend remains the only backend checked in this workspace; the orchestrator records the sim run in
``sim.lock.json``.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "my_pybullet_envs/hopper_env_v3.py"
ROBOT = "my_pybullet_envs/hopper.py"


class Hopper(GymnasiumDriver):
    device_id = "simgan-hopper"
    env_id = "HopperURDFEnv-v3"
    #: Importing the package body runs register(...) for HopperURDFEnv-v3 (my_pybullet_envs/__init__.py:15-38).
    #: The bridge imports it before gym.make only when it builds the environment itself; the fake entry is built directly.
    env_module = "my_pybullet_envs"
    #: The constructor default render=True opens a PyBullet GUI (hopper_env_v3.py:77-78).  render=False uses
    #: BulletClient() with no connection mode (hopper_env_v3.py:79-80), which is the upstream headless client.
    env_kwargs = {"render": False}
    native = "my_pybullet_envs:HopperURDFEnvV3"
    backends = {"fake": ".fake:FakeHopperURDFEnvV3"}
    display_name = "SimGAN HopperURDFEnv-v3 (PyBullet hopper)"
    vendor, model = "jyf588", "HopperURDFEnv-v3"
    tags = ["simgan", "hopper", "pybullet", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("HopperURDFEnvV3 subclasses gym.Env", source="upstream_code", ref=f"{ENV}:32"),
        Fact("HopperURDFEnv-v3 is registered with entry point my_pybullet_envs:HopperURDFEnvV3 and "
             "max_episode_steps=500", source="upstream_code", ref="my_pybullet_envs/__init__.py:34-38"),
        Fact("Importing my_pybullet_envs imports gym and calls register for HopperURDFEnv-v3 at module scope",
             source="upstream_code", ref="my_pybullet_envs/__init__.py:15-38"),
        Fact("utils.py imports torch at module scope", source="upstream_code", ref="my_pybullet_envs/utils.py:15"),
        Fact("hopper.py imports utils at module scope", source="upstream_code", ref="my_pybullet_envs/hopper.py:24"),
        Fact("The README installs requirements.txt inside the project directory and installs pytorch separately",
             source="vendor_doc", ref="README.md:27-33"),
        Fact("The physics timestep is 1/500 s per Bullet substep", source="upstream_code", ref=f"{ENV}:60"),
        Fact("An environment step advances the simulation for range(control_skip) physics substeps and increments "
             "the timer at each substep", source="upstream_code", ref=f"{ENV}:243-250"),
        Fact("control_skip has constructor default 10", source="upstream_code", ref=f"{ENV}:40"),
        Fact("The action space is Box(low=-1, high=+1) with one element per controlled joint",
             source="upstream_code", ref=f"{ENV}:100-103"),
        Fact("The robot has three controlled joints, ctrl_dofs [3, 4, 5]", source="upstream_code",
             ref=f"{ROBOT}:53"),
        Fact("The action is compressed with tanh before it is used as the joint command",
             source="upstream_code", ref=f"{ENV}:221"),
        Fact("apply_action scales the action by max_forces and writes it as the torque of the controlled joints",
             source="upstream_code", ref=f"{ROBOT}:124-132"),
        Fact("max_forces starts as nominal_max_forces, [200.0] * 3", source="upstream_code",
             ref=f"{ROBOT}:48-49"),
        Fact("The observation is the five joint positions a_q[1:] followed by the six joint velocities a_dq",
             source="upstream_code", ref=f"{ROBOT}:167-175"),
        Fact("obs_scaling is [1.0] * 5 + [1.0] * 2 + [0.1] * 4: the last four velocities are scaled by 0.1",
             source="upstream_code", ref=f"{ROBOT}:51"),
        Fact("The observation space is Box(-inf, +inf) with one bound per observation value",
             source="upstream_code", ref=f"{ENV}:104-106"),
        Fact("The episode is not done only while every controlled joint speed is below 50 and the height is "
             "between 0.6 and 1.8", source="upstream_code", ref=f"{ENV}:281"),
        Fact("step returns (observation, reward, not not_done, {'sas_window': ...})", source="upstream_code",
             ref=f"{ENV}:283"),
        Fact("The reward is a 3.0 alive bonus, plus the average forward speed, minus 0.5 times the squared action "
             "sum, minus 3.0 per joint at its limit and minus an acceleration penalty capped at 5.0",
             source="upstream_code", ref=f"{ENV}:255-272"),
        Fact("The acceleration penalty weight acc_pen_weight defaults to 0.05", source="upstream_code",
             ref=f"{ENV}:53"),
        Fact("reset restarts the simulation, applies the timestep _ts and sets gravity (0, 0, -10)",
             source="upstream_code", ref=f"{ENV}:108-121"),
        Fact("The robot starts at base_init_pos [0, 0, 1.3] with zero orientation", source="upstream_code",
             ref=f"{ROBOT}:45-46"),
        Fact("With init_noise the reset perturbs the initial joint positions by 0.02 and velocities by 0.1",
             source="upstream_code", ref=f"{ROBOT}:91-96"),
        Fact("reset() takes no seed argument", source="upstream_code", ref=f"{ENV}:108"),
        Fact("seed(seed) replaces np_random with gym.utils.seeding.np_random(seed)", source="upstream_code",
             ref=f"{ENV}:312-315"),
        Fact("render defaults to True and opens a PyBullet GUI connection; render=False uses a headless client",
             source="upstream_code", ref=f"{ENV}:77-80"),
        Fact("The constructor selects the soft-floor, deformable-floor, low-power, EMF-power, heavy-head and "
             "randomization variants with boolean options", source="upstream_code", ref=f"{ENV}:44-51"),
        Fact("The model loads assets/hopper_my.urdf, or assets/hopper_my_heavyhead.urdf when heavy_head is set",
             source="upstream_code", ref=f"{ROBOT}:79-83"),
        Fact("The README creates a Python 3.6 conda environment and installs requirements.txt",
             source="vendor_doc", ref="README.md:21-29"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the fake state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2).  The package's kinematic fake is F0; the real
    #: simulator's own contract is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        "engine": "custom:simgan-hopper-kinematic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "cap.world.seed.v1 or a reset seed fixes the reset perturbation of the fake and the update is "
                     "deterministic, so one fake repeats a trajectory for the same seed and actions; the upstream "
                     "uses numpy's generator and adds observation and action noise by default, so the two do not "
                     "share trajectories",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a kinematic stand-in: no rigid-body, contact, actuator, sensor or noise model and "
            "no PyBullet, so it is F0 and cannot reproduce the upstream contact dynamics",
            "the upstream advances physics at 1/500 s and applies the action for a constructor-default "
            "control_skip=10 substeps (a 20 ms control period by default); the fake advances one 20 ms transition "
            "from a made-up kinematic update",
            "the fake draws the reset perturbation from Python's random.Random while upstream uses numpy's "
            "generator, and the upstream adds observation and action noise by default, so a seed gives different "
            "trajectories on the two",
            "the upstream termination and reward terms are computed here against the fake's kinematic state; the "
            "fake does not reproduce the upstream joint torques, forward speed or joint-limit penalties",
            "no rendering and no wall-clock pacing: realtime_factor 0, ticks advance simulated time by "
            "timestep_ms only; the upstream constructor opens a PyBullet GUI unless render=False",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state",
            "the upstream environment class never truncates; the registration max_episode_steps=500 is applied by "
            "gym.make, not by this fake and not by the bridge, so the fake has no truncation flag",
        ],
    }
    #: The REAL simulator's complete contract (spec 05-fidelity section 2.3, F1).  ``sim`` is the family default:
    #: ``gymnasium.make("HopperURDFEnv-v3", render=False)`` after ``my_pybullet_envs`` registers it
    #: (my_pybullet_envs/__init__.py:34-38), so the simulation is the upstream PyBullet environment itself.  Every
    #: upstream value below cites the pinned line that states it; bridge-owned behavior cites the SDK; a value the
    #: clone does not state is named in the gaps instead of invented.
    fidelity_by_backend = {
        "sim": {
            # Engine: the constructor owns a pybullet_utils.bullet_client.BulletClient (hopper_env_v3.py:78-80) and
            # a step advances it with self._p.stepSimulation() (hopper_env_v3.py:247).
            "engine": "pybullet:BulletClient (p.stepSimulation)",
            # F1: PyBullet integrates the URDF-loaded hopper (hopper.py:83-87) with gravity (hopper_env_v3.py:115)
            # and plane contact parameters (hopper_env_v3.py:165-177) over control_skip substeps (:243-250).  The
            # direct torque source with a 200 N m force cap (hopper.py:48-49, :124-132) and the uniform action and
            # observation noise (hopper_env_v3.py:233-234, :301-302; utils.py:102-106) are modelled, but the actuator
            # has no dynamics beyond the force cap and the observation is a joint-state read plus noise, so F2 is not
            # claimed.
            "fidelity_level": "F1",
            "determinism": {
                # seed(seed) replaces np_random with gym.utils.seeding.np_random(seed) and gives the robot the same
                # generator (hopper_env_v3.py:312-315); reset() takes no seed (:108), so on a seeded reset the bridge
                # falls back to the legacy env.seed(seed) and then calls env.reset()
                # (MHS/sdk/src/mhs/bridge/gymnasium.py:1805-1811), and cap.world.seed.v1 stores the seed for the
                # next reset.  The reset perturbation (hopper.py:91-96), action noise (:233-234) and observation
                # noise (:301-302) all draw from that generator (utils.py:102-106).  The MHS state hash includes
                # the bridge's episode counter (gymnasium.py:1388-1397, :1862), so a second reset on one endpoint
                # changes the hash even when the native trajectory repeats; a fresh endpoint with the same seed and
                # actions is the replayable case.
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "seed(seed) replaces np_random with gym.utils.seeding.np_random(seed) "
                         "(hopper_env_v3.py:312-315) and gives the robot the same generator; reset() takes no seed "
                         "(hopper_env_v3.py:108), so on a seeded reset the bridge falls back to the legacy "
                         "env.seed(seed) and then calls env.reset(); cap.world.seed.v1 stores the seed for the next "
                         "reset. The reset perturbation (hopper.py:91-96), action noise (hopper_env_v3.py:233-234) "
                         "and observation noise (hopper_env_v3.py:301-302) all draw from that generator "
                         "(utils.py:102-106). The clone states no bit-identical replay guarantee, and a reset "
                         "without reseeding continues the stream. The MHS state hash also includes the bridge's "
                         "episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so a second reset "
                         "on one endpoint changes the hash even when the native trajectory repeats; a fresh "
                         "endpoint with the same seed and actions is the replayable case.",
            },
            # The physics integration step is _ts = 1/500 s (hopper_env_v3.py:60), applied by
            # self._p.setTimeStep(self._ts) at :114; the served constructor leaves control_skip at its default 10
            # (:40), so one environment step (one bridge tick) runs ten 2 ms engine steps, a 20 ms control period.
            # FID-015 requires the physics step, not the control period, in timestep_ms.
            "timestep_ms": 2.0,
            # The served constructor is render=False (env_kwargs above; hopper_env_v3.py:77-80).  step sleeps only
            # inside the render branch (hopper_env_v3.py:248-249), so the served simulator is not paced; the clone
            # states no realtime factor and no wall-clock duration for a step or reset.
            "realtime_factor": 0,
            # Only reset and step advance the clock: reset sets timer 0 (hopper_env_v3.py:116) and step increments
            # it per physics substep (hopper_env_v3.py:243-250); there is no background clock.
            "clock": "lockstep",
            # reset calls resetSimulation, sets the timestep and gravity, rebuilds the robot and floor and takes one
            # settling step (hopper_env_v3.py:108-121, :165-177, :184); it does not reset the RNG stream.
            "reset": "full",
            # The served environment methods are reset (hopper_env_v3.py:108), step (:218) and seed (:312); the
            # class defines no get_state/set_state pair.
            "snapshot_restore": False,
            "gaps": [
                "no actuator or sensor dynamics: PyBullet integrates the URDF hopper (hopper.py:83-87) with "
                "gravity (hopper_env_v3.py:115) and plane contact parameters (:165-177) over control_skip substeps "
                "(:243-250), but the torque source is only a direct force cap (hopper.py:48-49, :124-132) and the "
                "observation is a joint-state read plus uniform noise (hopper_env_v3.py:233-234, :301-302; "
                "utils.py:102-106); F2 is not claimed",
                "timestep_ms 2.0 is the physics substep: _ts = 1/500 s (hopper_env_v3.py:60) is applied with "
                "setTimeStep (:114), and one environment step repeats it control_skip=10 times (:40, :243-250), so "
                "one bridge tick is a 20 ms control period made of ten 2 ms engine steps",
                "no wall-clock pacing: the served render=False constructor (hopper_env_v3.py:77-80) never enters "
                "the render sleep (hopper_env_v3.py:248-249); realtime_factor is 0, and the clone states no "
                "wall-clock duration for a step or reset",
                "reset is full but does not reseed the generator: reset() takes no seed (hopper_env_v3.py:108) and "
                "the reset perturbation draws from the current np_random (hopper.py:91-96), so a reset without a "
                "seed continues the stream and one seed repeats only when it is supplied again",
                "snapshot and restore are not offered: the served methods are reset, step and seed "
                "(hopper_env_v3.py:108, :218, :312), and the class defines no get_state/set_state",
                "the served sim is wrapped by gym.make's TimeLimit because the registration sets "
                "max_episode_steps=500 (my_pybullet_envs/__init__.py:34-38): the episode ends after 500 environment "
                "steps, and because HopperURDFEnvV3.step returns a four-tuple (hopper_env_v3.py:283) the bridge's "
                "legacy path reports that wrapper done as terminated, never truncated "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1663-1664); the class itself applies no limit",
                "the served observation is eleven scalar joint-state values (hopper.py:167-175), with the average "
                "forward speed replacing one velocity (hopper_env_v3.py:297-299); this class has no camera, lidar, "
                "contact sensor or other modality, and rendering is not part of the served path",
                "no physical hopper was compared with this simulator, so F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
