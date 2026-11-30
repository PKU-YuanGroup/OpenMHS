"""OpenMHS driver for gh.benelot/pybullet-gym: the InvertedPendulumPyBulletEnv-v0 environment.

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives the
``cap.world.*`` contract from the environment's spaces.  The card's first entry symbol,
``InvertedPendulumBulletEnv``, declares a one-element ``Box(-1, 1)`` action space and a five-element Box observation
space, so ``cap.world.step.v1`` takes ``{ticks, action: {values: [float]}}`` with ``values`` bounded per element by the
action space, and ``cap.world.reset.v1`` takes ``{seed, options}``.

The upstream is written against the legacy OpenAI Gym API: ``pybulletgym/envs/__init__.py:1`` imports
``gym.envs.registration.register`` and ``:5-10`` register ``InvertedPendulumPyBulletEnv-v0`` when the module is
imported; ``BaseBulletEnv`` subclasses ``gym.Env`` (``env_bases.py:9``), ``_seed`` returns the legacy
``(np_random, seed)`` pair (``env_bases.py:41-44``), and ``InvertedPendulumBulletEnv.step`` returns the four-value
``(state, reward, done, {})`` tuple (``inverted_pendulum_env.py:39``).  The class therefore sets
``env_module = "pybulletgym.envs"``: importing that module runs the registration, and the bridge makes the id in the
legacy gym registry that holds it.  The fake backend is this package's pure Python InvertedPendulum stand-in
(``fake.py``).

The install is the README's editable one (``README.md:87``, which also warns at ``:90`` that a non-editable install
copies no assets).  ``setup.py:12-21`` collects the MJCF/URDF files under ``pybulletgym/envs/assets``, but ``:36``
keys those paths to the ``pybulletgym`` package, so the build looks under ``pybulletgym/mjcf`` and
``pybulletgym/robots`` instead of ``pybulletgym/envs/assets``; ``MJCFBasedRobot.reset`` opens the model under
``pybulletgym/envs/assets/mjcf`` (``robot_bases.py:110-111``).  The editable install keeps the source tree in place,
so those model files remain where the loader looks for them.

The device is simulated (R0): there is no hardware backend, no path to a machine and no operator-required bound.  The
class-level ``fidelity`` describes the fake (F0, an analytic stand-in); ``fidelity_by_backend["sim"]`` describes the
real PyBullet environment at level F1.  Bullet integrates the commanded slider torque, and the model resolves no
contacts.  The sim backend was not run where this package was authored; a ``--backend sim``
check is the evidence for it.  This package is model-authored and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

PENDULUM_ENV = "pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py"
PENDULUM_ROBOT = "pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py"
ROBOT_BASE = "pybulletgym/envs/roboschool/robots/robot_bases.py"
REGISTRY = "pybulletgym/envs/__init__.py"
PACKAGE_INIT = "pybulletgym/__init__.py"
ENV_BASE = "pybulletgym/envs/roboschool/envs/env_bases.py"
SCENE_BASE = "pybulletgym/envs/roboschool/scenes/scene_bases.py"
PENDULUM_MODEL = "pybulletgym/envs/assets/mjcf/inverted_pendulum.xml"
SETUP = "setup.py"
README = "README.md"


class InvertedPendulum(GymnasiumDriver):
    device_id = "inverted-pendulum"
    env_id = "InvertedPendulumPyBulletEnv-v0"
    env_module = "pybulletgym.envs"           # importing it runs register(...) at pybulletgym/envs/__init__.py:5-10
    native = ("pybulletgym.envs.roboschool.envs.pendulum.inverted_pendulum_env:"
              "InvertedPendulumBulletEnv")
    backends = {"fake": ".fake:FakeInvertedPendulumEnv"}
    action_space_ref = 'pybulletgym/envs/roboschool/robots/robot_bases.py:24-25'
    display_name = "PyBullet Gymperium inverted pendulum (InvertedPendulumPyBulletEnv-v0)"
    vendor, model = "Benjamin Ellenberger (benelot)", "InvertedPendulumPyBulletEnv-v0"
    tags = ["inverted-pendulum", "roboschool", "reinforcement-learning", "simulation", "pybullet"]
    facts = [
        Fact("Importing pybulletgym.envs executes the module-level register(...) call that registers "
             "InvertedPendulumPyBulletEnv-v0, and pybulletgym/__init__.py imports pybulletgym.envs to trigger "
             "environment loading", source="upstream_code", ref=f"{REGISTRY}:1-10"),
        Fact("pybulletgym/__init__.py imports pybulletgym.envs to trigger environment loading",
             source="upstream_code", ref=f"{PACKAGE_INIT}:1"),
        Fact("InvertedPendulumPyBulletEnv-v0 is registered with entry point "
             "pybulletgym.envs.roboschool.envs.pendulum.inverted_pendulum_env:InvertedPendulumBulletEnv",
             source="upstream_code", ref=f"{REGISTRY}:5-10"),
        Fact("The InvertedPendulumPyBulletEnv-v0 registration sets max_episode_steps to 1000",
             source="upstream_code", ref=f"{REGISTRY}:8"),
        Fact("The inverted pendulum robot declares action_dim=1 and obs_dim=5",
             source="upstream_code", ref=f"{PENDULUM_ROBOT}:9"),
        Fact("The action space is a one-element Box with both bounds from np.ones([action_dim]), that is -1 and 1",
             source="upstream_code", ref=f"{ROBOT_BASE}:24-25"),
        Fact("The observation space is a Box of obs_dim elements with bounds from -np.inf to np.inf",
             source="upstream_code", ref=f"{ROBOT_BASE}:26-27"),
        Fact("The observation vector is [cart position, cart velocity, cos(theta), sin(theta), theta angular "
             "velocity]", source="upstream_code", ref=f"{PENDULUM_ROBOT}:48-51"),
        Fact("apply_action sets the slider motor torque to 100 times the action clipped to -1 to 1",
             source="upstream_code", ref=f"{PENDULUM_ROBOT}:25"),
        Fact("The reset draws the pole angle uniformly from -0.1 to 0.1 (the swing-up reset adds 3.1415) and sets the "
             "motor torque to 0", source="upstream_code", ref=f"{PENDULUM_ROBOT}:16-18"),
        Fact("The non-swing-up episode terminates when abs(theta) is greater than 0.2 and each step pays reward 1.0",
             source="upstream_code", ref=f"{PENDULUM_ENV}:34-39"),
        Fact("The environment creates a scene with gravity 9.8, timestep 0.0165 s and frame_skip 1",
             source="upstream_code", ref=f"{PENDULUM_ENV}:13-14"),
        Fact("The scene stores timestep and frame_skip and computes dt as timestep times frame_skip",
             source="upstream_code", ref=f"{SCENE_BASE}:14-17"),
        Fact("The MJCF model gives the cart a slide joint named slider on the x axis with range -1 to 1 and the pole "
             "an unlimited hinge", source="upstream_code", ref=f"{PENDULUM_MODEL}:15-18"),
        Fact("BaseBulletEnv subclasses gym.Env", source="upstream_code", ref=f"{ENV_BASE}:9"),
        Fact("BaseBulletEnv.__init__ takes render=False by default; the non-render reset branch creates "
             "bullet_client.BulletClient() with no connection mode, and the GUI connection is used only when "
             "isRender is true", source="upstream_code", ref=f"{ENV_BASE}:21-53"),
        Fact("The README installs the package with pip install -e . and warns that a non-editable install copies no "
             "assets", source="vendor_doc", ref=f"{README}:87-90"),
        Fact("setup.py walks pybulletgym/envs/assets and collects the asset files with the listed extensions "
             "relative to that directory", source="upstream_code", ref=f"{SETUP}:12-21"),
        Fact("setup.py passes those paths as package_data for the pybulletgym package, so they are looked up under "
             "the same relative path inside the pybulletgym package rather than under pybulletgym/envs/assets", source="upstream_code", ref=f"{SETUP}:36"),
        Fact("MJCFBasedRobot.reset opens the model under the package directory's ../.. assets/mjcf",
             source="upstream_code", ref=f"{ROBOT_BASE}:110-111"),
        Fact("The documented gym environment methods are reset(self), which returns the observation, and "
             "step(self, action), which returns observation, reward, done and info",
             source="vendor_doc", ref="README.md:67-68"),
        Fact("The environments are reimplemented with the pybullet wrapper of Bullet Physics",
             source="vendor_doc", ref="README.md:6"),
    ]
    safe_state = ("the simulated world stops advancing: after an e-stop every step and reset is refused and the last "
                  "observation stays readable until the runtime's safety reset clears the latch")
    #: The fidelity contract of the default (fake) backend (spec 05-fidelity FID-002): the fake is F0, an analytic
    #: cart-pole stand-in with no Bullet engine, contacts or upstream dynamics.  The sim backend overrides it below.
    fidelity = {
        "engine": "analytic:cart-pole (fake.py)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake seeds Python's random.Random with the reset seed and draws the initial pole angle from "
                     "it; upstream seeds gym.utils.seeding.np_random and shares that generator with the robot "
                     "(env_bases.py:41-44, interted_pendulum.py:16-18), so one seed repeats on the fake but gives "
                     "different numbers than upstream's trajectory",
        },
        "timestep_ms": 16.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no upstream dynamics: the fake integrates its own simplified cart-pole equations with placeholder "
            "masses and an Euler step, not Bullet's rigid-body joints, solver, contacts or integrator, so "
            "trajectories differ",
            "the fake draws the initial pole angle with Python's random.Random; upstream draws it from numpy's "
            "generator through gym.utils.seeding",
            "the fake applies the registered 1000-step limit itself and returns a five-tuple; upstream step() returns "
            "a four-tuple and gym.make adds the TimeLimit wrapper",
            "no rendering, camera adjustment or HUD is modelled",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The real simulator: the bridge imports ``env_module`` and makes the registered legacy-gym environment.  The
    #: legacy reset falls back to ``env.seed(seed)`` before ``env.reset()`` (MHS/sdk/src/mhs/bridge/gymnasium.py:
    #: 2156-2179), which reaches BaseBulletEnv.seed / _seed
    #: (pybulletgym/envs/roboschool/envs/env_bases.py:41-44,121); the scene sets the engine fixed timestep to
    #: 0.0165 s with one substep and steps it with stepSimulation
    #: (pybulletgym/envs/roboschool/scenes/scene_bases.py:73,76).  One tick is one control call of that single
    #: 16.5 ms step (physics timestep and control period are the same).  There is no ``timing_by_backend`` entry:
    #: the pinned source stores the intervals and does not expose a simulation clock, so the steps are not counted
    #: and the stock family publishes no operating notes for this untimed backend.  ``timestep_ms`` is 16.5.
    #: The level is F1: that call integrates the slider torque, and the MJCF resolves no contacts
    #: (pybulletgym/envs/assets/mjcf/inverted_pendulum.xml:3-19).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet-gym:InvertedPendulumPyBulletEnv-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the seed path reaches the reset draw: the bridge's legacy reset falls back to "
                         "env.seed(seed) before env.reset() when reset rejects the seed keyword "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2179), BaseBulletEnv._seed builds "
                         "gym.utils.seeding.np_random(seed), shares that generator with the robot, and is "
                         "published as seed (pybulletgym/envs/roboschool/envs/env_bases.py:41-44,121), and "
                         "InvertedPendulum.robot_specific_reset draws the pole angle from it "
                         "(pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:16-18).  The state "
                         "hash includes the episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761) and "
                         "each reset increments it (MHS/sdk/src/mhs/bridge/gymnasium.py:2225-2228), so a second "
                         "reset on one endpoint changes the hash even when the native trajectory repeats; no "
                         "determinism kind is claimed",
            },
            "timestep_ms": 16.5,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid-body PyBullet dynamics only: apply_action commands the slider with TORQUE_CONTROL directly "
                "(pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:20-25; "
                "pybulletgym/envs/roboschool/robots/robot_bases.py:363-367), with no actuator dynamics, friction "
                "identification or sensor noise; the MJCF's only actuator declaration is a motor that inherits a "
                "ctrlrange of -3..3 (pybulletgym/envs/assets/mjcf/inverted_pendulum.xml:7,24-25) and PyBullet is "
                "not given an actuator model. The default geom sets contype=0, the ground geom is commented out, "
                "and the active rail, cart and pole geoms set no contype of their own "
                "(pybulletgym/envs/assets/mjcf/inverted_pendulum.xml:5,12-19). PyBullet 3.2.7 "
                "examples/Importers/ImportMJCFDemo/BulletMJCFImporter.cpp:353-365,920-938,1624-1637 copies that "
                "zero contype into each geom's collision group, and "
                "examples/SharedMemory/PhysicsServerCommandProcessor.cpp:839-851,2721 applies the group/mask "
                "predicate, so those geoms have zero group bits, there is no ground geom, and the model has no "
                "collision contact response",
                "No contacts are resolved: the default geom sets contype=\"0\", the ground geom is commented out, and "
                "the rail, cart and pole geoms set no contype (pybulletgym/envs/assets/mjcf/inverted_pendulum.xml:3-19); "
                "PyBullet 3.2.7 copies that zero contype into each geom's collision group "
                "(examples/Importers/ImportMJCFDemo/BulletMJCFImporter.cpp:353-365,920-938,1624-1637) and the server "
                "applies the group/mask predicate (examples/SharedMemory/PhysicsServerCommandProcessor.cpp:839-851,2721).",
                "One tick is one control call that integrates one physics step of 16.5 ms: the scene is created with "
                "timestep 0.0165 s and frame_skip 1 "
                "(pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:13-14), dt is timestep times "
                "frame_skip (pybulletgym/envs/roboschool/scenes/scene_bases.py:14-17), setPhysicsEngineParameter "
                "sets fixedTimeStep to timestep times frame_skip and numSubSteps to frame_skip, and step calls "
                "stepSimulation once (pybulletgym/envs/roboschool/scenes/scene_bases.py:73-76; "
                "pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:26-29), so the physics timestep "
                "and the control period are both 16.5 ms and timestep_ms is that single-step interval. Those steps "
                "are not counted: the pinned source stores the intervals and sets the engine parameter, and it does "
                "not expose a simulation clock (BaseBulletEnv._reset sets frame to 0 and this step never increments "
                "it, pybulletgym/envs/roboschool/envs/env_bases.py:65; "
                "pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:26-39), so timing_by_backend is "
                "not declared and the stock family publishes no operating notes and no step-binding timing notes "
                "for this untimed backend. The bridge does not render or expose a camera or HUD output "
                "(pybulletgym/envs/roboschool/envs/env_bases.py:21,50-53,109-110)",
                "no snapshot/restore through the bridge: the environment keeps an internal saveState/restoreState "
                "id (pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:16-24) but the driver "
                "declares no checkpoint profile",
                "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
