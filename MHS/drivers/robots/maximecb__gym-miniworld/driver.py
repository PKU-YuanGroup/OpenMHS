"""OpenMHS driver for gh.maximecb/gym-miniworld: the MiniWorld-Maze-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{index}`` bounded by the environment's ``Discrete(3)`` (turn left 0, turn right 1, move forward 2),
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated
(R0): there is no hardware backend, no operator-required limit and no path to a machine.

The real environment needs numpy, pyglet and an OpenGL context (``miniworld/miniworld.py:507-518``), and package
code never imports the clone, so the ``fake`` backend is the package's own pure Python kinematic stand-in (fake.py)
and its class-level ``fidelity`` is an F0 stand-in contract.  The real simulator is the ``sim`` backend: a backend
name that ``backends`` does not list (``sim``) is served by ``gymnasium.make("MiniWorld-Maze-v0")`` after the bridge
imports ``env_module`` (GymnasiumDriver.open_native).  Importing ``miniworld.envs`` runs ``gym.register`` for that
id (``miniworld/envs/__init__.py:59-62``).  The constructor creates a hidden pyglet window
(``miniworld/miniworld.py:507-508``).  Upstream documents ``PYOPENGL_PLATFORM=egl`` for offscreen rendering
(``README.md:101-108``); that setting selects pyglet's headless mode (``miniworld/opengl.py:85-86``).  Xvfb is
documented as a fallback (``README.md:110-114``).  That sim path was not run here and is not claimed (see the
fidelity gaps and RESULT.json).

The fidelity contract is split by backend (MHS-005 FID-002): the class-level ``fidelity`` describes the fake
backend, and ``fidelity_by_backend["sim"]`` is the upstream simulator's own complete contract.  Everything the
driver claims cites the clone at the pinned commit c660156dd73994e55ad81a4e2925582399446aba.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVS = "miniworld/envs/__init__.py"
MAZE = "miniworld/envs/maze.py"
ENV = "miniworld/miniworld.py"
ENTITY = "miniworld/entity.py"
PARAMS = "miniworld/params.py"
README = "README.md"
SETUP = "setup.py"


class MiniWorldMaze(GymnasiumDriver):
    device_id = "miniworld-maze"
    env_id = "MiniWorld-Maze-v0"
    #: Importing this module runs gym.register(id="MiniWorld-Maze-v0", ...) at miniworld/envs/__init__.py:59-62.
    #: miniworld/__init__.py:1 reaches the same module.  setup.py declares no entry point, so nothing else registers it.
    env_module = "miniworld.envs"
    #: The Maze action-space table states 0 turn left, 1 turn right and 2 move forward
    #: (miniworld/envs/maze.py:18-24); the code restricts the space to Discrete(move_forward + 1) at :71, and
    #: MiniWorldEnv.Actions numbers those actions at miniworld/miniworld.py:452-457.  The fake copies that
    #: Discrete(3), so the derived action.index bound is upstream_code with this ref.
    action_space_ref = "miniworld/envs/maze.py:18-24"
    native = "miniworld.envs.maze:Maze"
    backends = {"fake": ".fake:FakeMazeEnv"}
    display_name = "MiniWorld Maze (gymnasium simulation)"
    vendor, model = "Farama Foundation", "MiniWorld-Maze-v0"
    tags = ["miniworld", "maze", "navigation", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing miniworld.envs runs gym.register, which registers MiniWorld-Maze-v0 to "
             "miniworld.envs.maze:Maze", source="upstream_code", ref=f"{ENVS}:59-62"),
        Fact("Maze restricts the action space to Discrete(move_forward + 1), the three movement actions",
             source="upstream_code", ref=f"{MAZE}:70-71"),
        Fact("MiniWorldEnv numbers turn_left 0, turn_right 1 and move_forward 2 in its Actions enumeration",
             source="upstream_code", ref=f"{ENV}:452-457"),
        Fact("The default observation is a 60 by 80 RGB image with 3 channels", source="upstream_code",
             ref=f"{ENV}:473-491"),
        Fact("The observation space is Box(low=0, high=255, shape=(obs_height, obs_width, 3), dtype=uint8)",
             source="upstream_code", ref=f"{ENV}:488-491"),
        Fact("Every step renders a fresh observation from the agent camera", source="upstream_code",
             ref=f"{ENV}:716-717"),
        Fact("The base step truncates when step_count reaches max_episode_steps and reports reward 0 on that step",
             source="upstream_code", ref=f"{ENV}:719-724"),
        Fact("Maze defaults max_episode_steps to num_rows * num_cols * 24 and its default grid is 8 by 8",
             source="upstream_code", ref=f"{MAZE}:48-58"),
        Fact("The sparse reward is 1.0 - 0.2 * (step_count / max_episode_steps)", source="upstream_code",
             ref=f"{ENV}:1012-1017"),
        Fact("Maze adds the sparse reward and sets termination when the agent is near the red box",
             source="upstream_code", ref=f"{MAZE}:155-162"),
        Fact("The default movement parameters are forward_step 0.15, forward_drift 0 and turn_step 15, with "
             "randomization ranges 0.12-0.17, -0.05-0.05 and 10-20", source="upstream_code",
             ref=f"{PARAMS}:123-125"),
        Fact("Domain randomization is disabled by default (domain_rand=False)", source="upstream_code",
             ref=f"{ENV}:478"),
        Fact("reset takes the gymnasium seed parameter and options, seeds the random generator and rebuilds the "
             "agent, the entities and the rooms", source="upstream_code", ref=f"{ENV}:544-563"),
        Fact("Maze places the red Box and then the agent in the generated world", source="upstream_code",
             ref=f"{MAZE}:148-153"),
        Fact("Motion is kinematic: move_agent and turn_agent change the agent position and direction directly and "
             "a move is rejected when intersect() reports a collision", source="upstream_code",
             ref=f"{ENV}:620-668"),
        Fact("The default Box size is 0.8 and its bounding radius is sqrt(sx * sx + sz * sz) / 2",
             source="upstream_code", ref=f"{ENTITY}:391-402"),
        Fact("The agent has a bounding radius of 0.4", source="upstream_code", ref=f"{ENTITY}:469-470"),
        Fact("near() compares the distance with both radii plus 1.1 * max_forward_step", source="upstream_code",
             ref=f"{ENV}:965-975"),
        Fact("The constructor opens a 1 by 1 hidden pyglet window and allocates frame buffers, so the real "
             "environment needs an OpenGL context", source="upstream_code", ref=f"{ENV}:507-518"),
        Fact("The README documents PYOPENGL_PLATFORM=egl for offscreen rendering", source="vendor_doc",
             ref=f"{README}:101-108"),
        Fact("miniworld.opengl sets pyglet.options['headless'] to True when PYOPENGL_PLATFORM is egl",
             source="upstream_code", ref="miniworld/opengl.py:85-86"),
        Fact("MiniWorld is a minimalistic 3D interior environment simulator for reinforcement learning and "
             "robotics research", source="vendor_doc", ref=f"{README}:19-21"),
        Fact("The upstream lists its physics as very basic, not sufficient for robot arms or manipulation",
             source="vendor_doc", ref=f"{README}:43-45"),
        Fact("The package requirements are Python >=3.8, numpy>=1.22.0, pyglet>=1.5.27,<2.0 and gymnasium>=0.29.1",
             source="upstream_code", ref=f"{SETUP}:48-62"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's own contract (FID-002).  fake.py re-implements the transitions in plain Python and never
    #: calls the upstream MiniWorldEnv.step, so this is an F0 analytic stand-in.  The real simulator's complete
    #: contract is ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        # Not the upstream environment: upstream steps itself in MiniWorldEnv.step (miniworld/miniworld.py:670-730).
        "engine": "analytic:FakeMazeEnv (pure Python kinematic stand-in; upstream MiniWorldEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random in reset (fake.py).  Upstream reset(seed) calls
            # gymnasium.Env.reset(seed=seed) (miniworld/miniworld.py:551) and draws the world from self.np_random
            # (miniworld/envs/maze.py:112-120; miniworld/miniworld.py:878-901).
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds Python's random.Random from reset(seed); upstream reset(seed) seeds numpy's "
                     "generator through gymnasium.Env.reset (miniworld/miniworld.py:551) and draws the maze, the "
                     "red box and the agent from it (miniworld/envs/maze.py:112-120; miniworld/miniworld.py:878-901), "
                     "so one seed does not reproduce an upstream trajectory. cap.world.seed.v1 stores the seed for "
                     "the next reset, so seed_control is parameter",
        },
        # A tick is one transition.  Upstream states no simulated timestep: step applies one action and renders
        # (miniworld/miniworld.py:670-730); the only timing constant is metadata render_fps 30
        # (miniworld/miniworld.py:443-448), a rendering/video frame rate.
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake re-implements the transition in plain Python and never calls the "
            "upstream MiniWorldEnv.step (miniworld/miniworld.py:670-730); no rigid-body dynamics, contacts, "
            "gravity, actuators, sensors or noise are modelled, and move/turn are direct position and angle "
            "updates (fake.py)",
            "the fake does not generate the 8x8 room maze, walls or portals and has no collision detection; the "
            "agent moves on an open plane and the red box is placed 1.5 m ahead of it (placeholders, not device "
            "facts)",
            "the fake returns a 3x4x3 coarse RGB stand-in (36 values) instead of the real 60x80x3 rendered camera "
            "image (miniworld/miniworld.py:473-474 and :488-491); there is no 3D rendering, texture, lighting or "
            "occlusion because pyglet/OpenGL is not used",
            "the fake draws the initial pose from Python's random.Random, while upstream reset(seed) seeds "
            "gymnasium's numpy generator (miniworld/miniworld.py:551) used by the world generation and placement "
            "(miniworld/envs/maze.py:112-120; miniworld/miniworld.py:878-901), so one seed does not reproduce "
            "an upstream trajectory",
            "no simulated timestep is stated: a tick is one transition and timestep_ms is 0; no wall-clock pacing "
            "(realtime_factor 0), and the only timing constant upstream is metadata render_fps 30 for "
            "rendering/video (miniworld/miniworld.py:443-448)",
            "snapshot and restore are not offered: the clone defines reset, step, render_obs and close and no "
            "get_state or set_state",
            "a physical device is not modelled and the fake was not compared with the upstream simulator or any "
            "device; F3 is not claimed",
        ],
    }
    #: The sim backend's complete contract: ``gymnasium.make("MiniWorld-Maze-v0")`` after ``env_module`` imports
    #: miniworld.envs, so the real Maze runs.  Each model value cites the upstream line that states it at the pinned
    #: commit; bridge-owned seed, state-hash and snapshot behavior cites the SDK.
    #: engine: MiniWorld is written in Python (README.md:22-23) and its only install requirements are numpy, pyglet
    #: and gymnasium (setup.py:59-63); no physics engine is stepped.  MiniWorldEnv.step applies one discrete action
    #: and move_agent/turn_agent set the position and direction directly (miniworld/miniworld.py:620-668 and
    #: :670-730); pyglet/OpenGL renders the observation (miniworld/miniworld.py:507-508, :716-717 and :1177-1221).
    #: fidelity_level F0: positions and state transitions are set directly, with no rigid-body dynamics or contacts
    #: (miniworld/miniworld.py:620-668; README.md:43-45), so the level table claims F0 (MHS/spec/05-fidelity.md
    #: section 2.3).
    #: determinism none: reset calls gymnasium.Env.reset(seed=seed) (miniworld/miniworld.py:551), which seeds
    #: self.np_random; Maze draws the openings from it (miniworld/envs/maze.py:112-120) and place_entity draws the
    #: red box and the agent position and direction from it (miniworld/miniworld.py:878-901).  domain_rand is False
    #: by default (miniworld/miniworld.py:478), so step samples the fixed default parameters through
    #: params.sample(None, ...) (miniworld/miniworld.py:677-680; miniworld/params.py:85-95 and :123-125) and has no
    #: randomness, so the native state repeats for one seed and one action sequence.  cap.world.seed.v1 stores the
    #: seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436,1796-1802), so seed_control is
    #: parameter.  No whole-path determinism is claimed: the bridge state_hash counts the episode and tick
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and reset increments the episode (:1862), so successive
    #: resets of one endpoint do not produce identical state_hash sequences; pixel-identical rendering across
    #: graphics drivers is not claimed either (miniworld/miniworld.py:716-717 and :1177-1221).
    #: timestep_ms 0: upstream states no simulated timestep; one step is one discrete action with no integrator or
    #: dt (miniworld/miniworld.py:670-730) and the only timing constant is metadata render_fps 30
    #: (miniworld/miniworld.py:443-448), a rendering/video frame rate.
    #: realtime_factor 0 and clock lockstep: step never sleeps and state advances only inside reset and step
    #: (miniworld/miniworld.py:544-604 and :670-730); there is no free-running clock.
    #: reset full: reset recreates the agent, entities and rooms and regenerates the world and static data
    #: (miniworld/miniworld.py:551-604).
    #: snapshot_restore false: the clone defines reset (miniworld/miniworld.py:544), step (:670), render_obs (:1177)
    #: and close (:1335-1338), and no get_state/set_state; the bridge serves snapshots only with an explicit
    #: json_state_v1 profile (MHS/sdk/src/mhs/bridge/gymnasium.py:991-998,1013-1015), which this driver does not declare.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:miniworld.MiniWorldEnv (Python/NumPy kinematic entity updates; pyglet/OpenGL "
                      "rendering; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset calls gymnasium.Env.reset(seed=seed) (miniworld/miniworld.py:551), which seeds "
                         "self.np_random; Maze draws the maze openings from that generator "
                         "(miniworld/envs/maze.py:112-120) and place_entity draws the red box and the agent "
                         "position and direction from it (miniworld/miniworld.py:878-901). domain_rand is False by "
                         "default (miniworld/miniworld.py:478), so step samples the fixed default parameters "
                         "through params.sample(None, ...) (miniworld/miniworld.py:677-680; miniworld/params.py:85-95 "
                         "and :123-125) and has no randomness; the native state therefore repeats for one seed and "
                         "one action sequence. cap.world.seed.v1 stores the seed for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436,1796-1802), so seed_control is parameter. "
                         "No whole-path determinism is claimed: the Gymnasium bridge state_hash counts the episode "
                         "and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and reset increments the episode "
                         "(:1862), so successive resets of one endpoint do not produce identical state_hash "
                         "sequences; pixel-identical rendering across graphics drivers is not claimed either "
                         "(miniworld/miniworld.py:716-717 and :1177-1221)",
            },
            # One step is one discrete action with no integrator or dt (miniworld/miniworld.py:670-730).  Upstream
            # states no simulated timestep; render_fps 30 is metadata for rendering/video (miniworld/miniworld.py:443-448).
            "timestep_ms": 0,
            # step does not sleep and nothing advances state outside reset/step (miniworld/miniworld.py:544-604, :670-730).
            "realtime_factor": 0,
            "clock": "lockstep",
            # reset recreates the agent, entities and rooms and regenerates the world (miniworld/miniworld.py:551-604).
            "reset": "full",
            # The clone defines reset (:544), step (:670), render_obs (:1177) and close (:1335-1338), no
            # get_state/set_state; the bridge serves snapshots only with an explicit json_state_v1 profile
            # (MHS/sdk/src/mhs/bridge/gymnasium.py:991-998,1013-1015), which this driver does not declare.
            "snapshot_restore": False,
            "gaps": [
                "no rigid-body dynamics: MiniWorldEnv.step applies one discrete action and move_agent/turn_agent "
                "set the agent position and direction directly, rejecting a move only on a bounding-circle and "
                "wall-segment intersection (miniworld/miniworld.py:620-668 and :670-730; :937-963); there is no "
                "force, contact solver, gravity, actuator or sensor-noise model, so F1 and F2 are not claimed and "
                "the upstream itself calls its physics very basic (README.md:43-45)",
                "no physics engine is stepped: the simulator is 100% Python (README.md:22-23) and its install "
                "requirements are only numpy, pyglet and gymnasium (setup.py:59-63); the engine is MiniWorld's own "
                "kinematic update (miniworld/miniworld.py:620-668)",
                "no simulated timestep is stated: a tick is one action (miniworld/miniworld.py:670-730) and "
                "timestep_ms is 0; the only timing constant is metadata render_fps 30, a rendering/video frame "
                "rate, not simulated time (miniworld/miniworld.py:443-448)",
                "no wall-clock pacing (realtime_factor 0): step does not sleep and state advances only inside reset "
                "and step (miniworld/miniworld.py:544-604 and :670-730)",
                "no whole-path determinism claim: the reset seed seeds the native world, but the Gymnasium bridge "
                "state_hash counts the episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,1862), so "
                "successive resets of one endpoint do not produce identical state_hash sequences, and pixel-identical "
                "rendering across graphics drivers is not claimed (miniworld/miniworld.py:716-717 and :1177-1221); "
                "no same-seed replay comparison was recorded",
                "rendering is basic 3D OpenGL and nowhere near photorealistic (README.md:43-45; "
                "miniworld/miniworld.py:1177-1221); it models no camera noise, lens distortion or exposure, and "
                "bit-identical pixels across graphics drivers are not claimed. The served step observation is the "
                "60x80x3 RGB image (miniworld/miniworld.py:473-491); a depth map is produced only by the separate "
                "render_depth method (miniworld/miniworld.py:1223-1236), which this driver does not serve",
                "snapshot_restore is false: the Gymnasium bridge serves snapshots only with an explicit "
                "json_state_v1 checkpoint profile (MHS/sdk/src/mhs/bridge/gymnasium.py:991-998,1013-1015), which "
                "this driver does not declare, and MiniWorldEnv defines reset (miniworld/miniworld.py:544-604), "
                "step (:670-730), render_obs (:1177) and close (:1335-1338) and no get_state/set_state",
                "no physical device is modelled or was compared: F3 is not claimed",
            ],
        },
    }
