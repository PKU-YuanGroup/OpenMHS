"""OpenMHS driver for gh.nplan/gym-line-follower: the LineFollower-v0 environment (a Gymnasium family driver).

The upstream package is a PyBullet line-following simulator registered as ``LineFollower-v0``
(``gym_line_follower/__init__.py:4-6``) and built from ``gym_line_follower.envs:LineFollowerEnv``
(``gym_line_follower/envs/line_follower_env.py:26``).  A GymnasiumDriver is configuration only: ``env_id``
names the environment and the bridge derives the ``cap.world.*`` contract from its spaces.  ``cap.world.step.v1``
takes ``{ticks, action}`` with the action ``{values: [left, right]}`` bounded by the two-element action space
(``line_follower_env.py:80``), ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required bound.

The upstream declares gym, pybullet, opencv-python, shapely and numpy (``setup.py:5-6``);
``gym_line_follower/__init__.py:1`` imports legacy ``gym``, ``gym_line_follower/envs/line_follower_env.py:6-10``
imports Gym, NumPy and PyBullet, and ``gym_line_follower/track.py:7-9,240,332-333`` uses SciPy, Shapely and ``cv2``.
The recorded deployment uses ``opencv-python-headless`` to provide ``cv2`` and installs SciPy because ``track.py:7``
imports it and ``setup.py`` omits it (``sim.lock.json``, ``environment.resolved``).  The ``fake`` backend is the
package's own pure Python kinematic line follower (``fake.py``); it integrates none of the upstream dynamics, so its
contract is F0.  The
``sim`` backend is ``.host:make_env``: the SDK isolated simulator host imports the pinned tree, imports
``gym_line_follower`` so its module-level legacy-gym ``register(...)`` calls create the id
(``gym_line_follower/__init__.py:1-12``), and returns ``gym.make("LineFollower-v0", gui=False)``.  The factory passes
``gui=False``, so ``BulletClient`` falls back to ``p.DIRECT`` if the shared-memory connection fails
(``line_follower_env.py:104``; ``gym_line_follower/bullet_client.py:9-14``).  The recorded deployment runs without a
display (``sim.lock.json``, no ``environment.display``); the upstream default is ``gui=True``
(``line_follower_env.py:31``).
The constructor keeps a per-instance ``BulletClient`` but also calls the module-level
``p.resetDebugVisualizerCamera`` and ``p.configureDebugVisualizer`` without a client id
(``line_follower_env.py:104-107``); the isolated host gives every driver its own process.  ``reset()`` takes no
arguments (``line_follower_env.py:127``), so the host profile declares no reset keyword.

``LineFollowerEnv.reset`` writes ``track_plane.generated.obj``/``.mtl`` and ``track_texture.generated.png`` into the
package directory and loads the URDF from there (``line_follower_env.py:58,149-150``;
``gym_line_follower/track_plane_builder.py:52-73``; ``gym_line_follower/track.py:332-333``).  Upstream documents an
editable install (``README.md:37-42``).  The recorded deployment requests editable mode and imports the pinned source
from ``/src`` through the editable fallback.  See the install record in ``sim.lock.json`` (``environment.install``;
``environment.source_on_path`` is true).  The tested deployment settings are Linux/arm64, Python 3.10 and no display,
with recorded pins for Gym 0.17.2, NumPy 1.23.5, SciPy 1.15.3, PyBullet 3.2.7, ``opencv-python-headless`` 4.8.1.78
and Shapely 1.8.5.post1 (``sim.lock.json``, ``environment.platform``, ``environment.python``,
``environment.constraints`` and ``environment.resolved``; no ``environment.display``).

The class-level ``fidelity`` attribute is the complete fidelity contract of the fake (spec 05-fidelity FID-002);
the fake is kinematic, so the level is F0.  ``fidelity_by_backend["sim"]`` publishes the real PyBullet F1 contract
instead: rigid-body dynamics and contacts, no determinism because reset redraws the track and start yaw, a 40 ms
control step made of ten 4 ms physics steps, a partial reset that reloads the physics scene and robot while retaining
the upstream observation cache across episodes, and no snapshot.  The sim e-stop is the SDK host's built-in halt:
the SDK's ``builtin:halt`` fences new steps and resets.  An in-flight world call can finish before read-back confirms
the stop.  ``mhs.safety.reset`` releases a confirmed halt (``MHS/sdk/docs/sim-host.md:102-108,123-128``).  That stop
is not an upstream function (``line_follower_env.py:317-321`` shows Matplotlib cleanup).  Every fact cites a line of
the clone at the pinned commit (11b3dd8fe791c02bc36cbbf91c686825776b3025).  Line references under ``MHS/`` refer to
OpenMHS main at ``75188b9a``.  This package is model-authored and unreviewed.  The package tests select ``fake``;
selecting ``sim`` builds upstream ``LineFollower-v0`` in the SDK's isolated host.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym_line_follower/envs/line_follower_env.py"
README = "README.md"
SETUP = "setup.py"
BOT = "gym_line_follower/line_follower_bot.py"
BULLET = "gym_line_follower/bullet_client.py"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset()`` takes no arguments
#: (gym_line_follower/envs/line_follower_env.py:127), so ``reset_kwargs`` is empty.  The sim stop is the SDK host's
#: built-in halt, not an attribute of the environment: LineFollowerEnv publishes no pause and its close() only closes
#: a matplotlib plot (line_follower_env.py:317-321).  The bound leaves room for the reset's 4500 x 3750 track render,
#: three generated files and two URDF loads (line_follower_env.py:149-152); it is not a measurement.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class LineFollower(GymnasiumDriver):
    device_id = "gym-line-follower"
    env_id = "LineFollower-v0"
    #: The id is registered only by the module-level register(...) calls in the package __init__
    #: (gym_line_follower/__init__.py:1-12).  The sim factory imports that module before gym.make.
    env_module = "gym_line_follower"
    #: The factory passes gui=False, so BulletClient falls back to p.DIRECT if the shared-memory connection fails
    #: (line_follower_env.py:104; gym_line_follower/bullet_client.py:9-14).  The recorded deployment runs without a
    #: display (sim.lock.json, no environment.display); the upstream default is gui=True (line_follower_env.py:31).
    env_kwargs = {"gui": False}
    native = "gym_line_follower.envs:LineFollowerEnv"
    backends = {"fake": ".fake:FakeLineFollowerEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  Reset renders the 3 m x 2.5 m track texture at 1500 ppm, writes the
    #: generated .obj/.mtl/texture and loads the track and bot URDFs (line_follower_env.py:142-152); one step runs
    #: sub_steps=10 physics steps (line_follower_env.py:31-32,179-184).  The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 120.0, "reset_timeout_s": 600.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 120.0},
    }
    display_name = "Gym line follower (PyBullet line-following simulator)"
    vendor, model = "Nejc Planinsek", "LineFollower-v0"
    tags = ["line-follower", "differential-drive", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The package registers LineFollower-v0 (entry point gym_line_follower.envs:LineFollowerEnv) and "
             "LineFollowerCamera-v0 (entry point gym_line_follower.envs:LineFollowerCameraEnv)",
             source="upstream_code", ref="gym_line_follower/__init__.py:3-12"),
        Fact("The action space is a Box of two motor-power values with low -1.0 and high 1.0",
             source="upstream_code", ref=f"{ENV}:80"),
        Fact("The constructor defaults are gui=True, nb_cam_pts=8, sub_steps=10, sim_time_step=1/250 s, "
             "max_track_err=0.3, power_limit=0.4 and max_time=60 s",
             source="upstream_code", ref=f"{ENV}:31-33"),
        Fact("The constructor passes p.GUI when gui is true and p.DIRECT when gui is false",
             source="upstream_code", ref=f"{ENV}:104"),
        Fact("reset() takes no arguments, so the native reset accepts neither seed nor options",
             source="upstream_code", ref=f"{ENV}:127"),
        Fact("The default observation type is points_latch", source="upstream_code", ref=f"{ENV}:31-32"),
        Fact("reset's package directory is dirname(dirname(__file__))", source="upstream_code", ref=f"{ENV}:58"),
        Fact("reset calls build_track_plane(..., path=self.local_dir) and then loads track_plane.urdf from that "
             "directory", source="upstream_code", ref=f"{ENV}:149-150"),
        Fact("build_track_plane writes track_plane.generated.obj and track_plane.generated.mtl into its path and "
             "calls Track.render to write track_texture.generated.png",
             source="upstream_code", ref="gym_line_follower/track_plane_builder.py:52-73"),
        Fact("The track renderer writes to the supplied save path with cv2.imwrite", source="upstream_code",
             ref="gym_line_follower/track.py:332-333"),
        Fact("LineFollowerBot loads follower_bot.urdf from the package directory",
             source="upstream_code", ref=f"{BOT}:77"),
        Fact("follower_bot.urdf's chassis visual geometry is the chassis.dae mesh",
             source="upstream_code", ref="gym_line_follower/follower_bot.urdf:33"),
        Fact("The README installs the tree editable with pip3 install -e and says it is installed in place",
             source="vendor_doc", ref=f"{README}:37-42"),
        Fact("The README's custom-environment example passes gui=False", source="vendor_doc", ref=f"{README}:108"),
        Fact("setup() names no packages, package_dir or package_data on a flat layout with media/ and "
             "gym_line_follower/", source="upstream_code", ref=f"{SETUP}:3-10"),
        Fact("Importing gym_line_follower runs the legacy gym.envs.registration.register calls for both ids",
             source="upstream_code", ref="gym_line_follower/__init__.py:1-12"),
        Fact("BulletClient first tries a process-global pybullet.connect(SHARED_MEMORY) without a client id and falls "
             "back to the requested connection mode", source="upstream_code", ref=f"{BULLET}:9-14"),
        Fact("The constructor calls the module-level pybullet.resetDebugVisualizerCamera and "
             "pybullet.configureDebugVisualizer after creating the per-instance client, so it also uses implicit "
             "client selection", source="upstream_code", ref=f"{ENV}:104-107"),
        Fact("With randomize true, reset draws the track with Track.generate(..., seed=None) and the start-yaw offset "
             "with np.random.uniform",
             source="upstream_code", ref=f"{ENV}:142-147"),
        Fact("Track.generate seeds the global Python and NumPy generators",
             source="upstream_code", ref="gym_line_follower/track.py:184-213"),
        Fact("One environment step returns the legacy four-value (observation, reward, done, info) tuple",
             source="upstream_code", ref=f"{ENV}:239"),
        Fact("The points_latch observation space is 2*nb_cam_pts values, with x in [0.0, 0.3] and y in "
             "[-0.2, 0.2] for each point", source="upstream_code", ref=f"{ENV}:89-92"),
        Fact("A step scales every action by self.speed_limit before applying it",
             source="upstream_code", ref=f"{ENV}:171-172"),
        Fact("self.speed_limit is the power_limit constructor argument", source="upstream_code", ref=f"{ENV}:71"),
        Fact("One environment step runs sub_steps simulation steps and then reads the follower bot position",
             source="upstream_code", ref=f"{ENV}:179-184"),
        Fact("With the constructor defaults sub_steps=10 and sim_time_step=1/250 s, one environment step "
             "advances 0.04 s of simulated time", source="upstream_code", ref=f"{ENV}:31-32"),
        Fact("A reset generates a track and, when randomize is true, adds a start-yaw offset drawn uniformly "
             "from (-0.2, 0.2) rad", source="upstream_code", ref=f"{ENV}:142-147"),
        Fact("The reward is -0.2 per step plus 1000/nb_checkpoints * (1 - track_err/max_track_err)^2 for every "
             "checkpoint reached", source="upstream_code", ref=f"{ENV}:211-218"),
        Fact("The episode ends when the track is done, the progress deviates by more than 0.5, the track error "
             "exceeds max_track_err, or the step counter exceeds max_steps; a failed episode gets reward -100",
             source="upstream_code", ref=f"{ENV}:220-234"),
        Fact("seed() uses gym.utils.seeding.np_random and returns the seed as a one-element list",
             source="upstream_code", ref=f"{ENV}:323-325"),
        Fact("LineFollowerCameraEnv subclasses LineFollowerEnv and forces obsv_type='camera'",
             source="upstream_code", ref=f"{ENV}:342-345"),
        Fact("The camera observation space is a 240 x 320 x 3 uint8 image", source="upstream_code",
             ref=f"{ENV}:101-102"),
        Fact("The observation is 8 line points as x, y pairs in the robot's coordinate frame, with x in "
             "(0, 0.3) and y in (-0.2, 0.2)", source="vendor_doc", ref=f"{README}:74-77"),
        Fact("The follower starts at the beginning of a closed-loop track and the episode ends when the loop "
             "is complete or the follower leaves the line", source="vendor_doc", ref=f"{README}:63-67"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    fidelity_level = "F0"
    #: The fidelity contract of the fake backend the class deploys (spec 05-fidelity section 2).  The bridge derives
    #: the engine, determinism kind and clock; they are written out so the whole contract reads in one place.  The
    #: real backend's contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:line-follower-kinematics",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's initial lateral and yaw offsets and the "
                     "dynamics are deterministic, so one implementation repeats a trajectory for the same seed "
                     "and actions; upstream draws the track and the start pose from numpy/gym's generator, so a "
                     "seed gives different trajectories on the two implementations",
        },
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic/analytic unicycle on a fixed circular track: no rigid-body dynamics, contacts, wheel "
            "slip, motor torque, sensor or noise model; the upstream environment is a PyBullet simulation of "
            "a differential-drive URDF",
            "the fake track is a fixed circle, not the randomised Bezier loop the upstream reset generates "
            "(line_follower_env.py:142-143)",
            "the fake observations are an analytic lookahead along the circle, not the upstream camera-window "
            "intersection of line points (line_follower_bot.py:155-190)",
            "the fake uses Python's random.Random, upstream uses numpy and gym.utils.seeding "
            "(line_follower_env.py:323-325), so a seed does not give the same trajectory on both",
            "the fake does not render, does not produce the 240 x 320 x 3 camera observation of "
            "LineFollowerCamera-v0, and offers no snapshot or restore",
            "the package's fake tests exercise the kinematic backend and provide no comparison with the upstream "
            "simulator; selecting sim builds upstream LineFollower-v0 in the SDK's isolated host, and the recorded "
            "deployment uses opencv-python-headless for cv2 and installs SciPy for track.py (sim.lock.json; "
            "track.py:7,240,332-333; setup.py:5-6)",
            "no physical device is modelled, and the package supplies no physical validation record",
        ],
    }
    #: The real PyBullet contract of the registered LineFollower-v0 environment, published on --backend sim so the
    #: endpoint does not serve the fake's F0 contract.  Every number is the upstream's: ten 4 ms physics steps per
    #: environment step (line_follower_env.py:31-32,179-184); no seed reaches the reset (line_follower_env.py:127).
    #: ``reset`` is partial: it calls resetSimulation() and reloads the track and bot
    #: (line_follower_env.py:131-152) but leaves self.observation intact, and the points_latch step reuses it
    #: (line_follower_env.py:127-169,189-193).  The engine's 3.2.7 is the tested dependency version
    #: (``sim.lock.json``, ``environment.resolved``); upstream leaves PyBullet unversioned (``setup.py:5-6``).
    #: ``snapshot_restore`` is false because the class has no state getter or setter
    #: (line_follower_env.py:127-325).
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet 3.2.7:LineFollower-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "LineFollowerEnv.reset() takes no arguments (gym_line_follower/envs/line_follower_env.py:127) "
                         "and never reads self.np_random. With the default randomize=True (line_follower_env.py:32) "
                         "it redraws the Bezier track with Track.generate(..., seed=None) "
                         "(line_follower_env.py:142-143) and a start-yaw offset from np.random.uniform "
                         "(line_follower_env.py:147); the upstream track generation and start yaw use the global "
                         "Python and NumPy generators (gym_line_follower/track.py:184-192,209-213), and seed() only "
                         "replaces self.np_random (line_follower_env.py:323-325). Repeating a requested seed gives no "
                         "reproducibility guarantee. The SDK bridge discards a valid requested seed and returns 0 in "
                         "the reset receipt (MHS/sdk/src/mhs/bridge/gymnasium.py:3481-3503).",
            },
            "timestep_ms": 40.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: each step runs sub_steps=10 PyBullet steps "
                "(gym_line_follower/envs/line_follower_env.py:179-184), and reset loads the track and bot URDFs "
                "(line_follower_env.py:150-152). The chassis has collision geometry "
                "(gym_line_follower/follower_bot.urdf:38-42), and the wheels and caster declare contact parameters "
                "(follower_bot.urdf:61-66,85-90,109-114); the track has lateral friction and box collision geometry "
                "(gym_line_follower/track_plane.urdf:4-6,21-26). The package supplies no physical validation record "
                "for the contact, actuator (the DC-motor torque model, gym_line_follower/dc_motor.py:15-22; "
                "gym_line_follower/line_follower_bot.py:221-233) or sensor models, and the environment declares no "
                "actuator or sensor noise model",
                "reset reloads the physics scene and robot but is partial: it leaves self.observation intact across "
                "episodes, and the points_latch step reuses the previous observation or its initially empty value "
                "(line_follower_env.py:127-169,189-193). With randomize=True it redraws the track and samples the "
                "start yaw from np.random.uniform (line_follower_env.py:142-147); the track generation and start yaw "
                "use the global Python and NumPy generators (gym_line_follower/track.py:184-192,209-213), and seed() "
                "does not control those draws (line_follower_env.py:323-325), so the determinism kind is none. "
                "Repeating a requested seed gives no reproducibility guarantee; the SDK bridge discards a valid "
                "requested seed and returns 0 in the reset receipt (MHS/sdk/src/mhs/bridge/gymnasium.py:3481-3503).",
                "No wall-clock pacing. A completed world tick calls upstream step() once, which explicitly advances "
                "ten 4 ms physics steps for a 40 ms control period (line_follower_env.py:31-32,131-133,171-184; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282). The environment still renders the track texture "
                "during reset (line_follower_env.py:149) and has a sleep loop in optional render('gui') "
                "(line_follower_env.py:308-311).",
                "The deployment recorded in sim.lock.json makes /src writable because reset generates the track OBJ, "
                "MTL, and PNG alongside the package (line_follower_env.py:58,149; "
                "gym_line_follower/track_plane_builder.py:52-73; gym_line_follower/track.py:332-333; sim.lock.json, "
                "environment.writable_env); reset then loads track_plane.urdf and follower_bot.urdf from there "
                "(line_follower_env.py:150; gym_line_follower/line_follower_bot.py:77). No upstream model, config or "
                "texture is edited",
                "The sim backend runs in the SDK isolated simulator host; its e-stop is builtin:halt "
                "(MHS/sdk/docs/sim-host.md:102-108,123-128). The SDK's builtin:halt fences new steps and resets. An "
                "in-flight world call can finish before read-back confirms the stop. mhs.safety.reset releases a "
                "confirmed halt. That stop is not an upstream function: LineFollowerEnv publishes no pause or stop, "
                "and close() only closes a matplotlib plot (line_follower_env.py:317-321)",
                "no snapshot or restore: LineFollowerEnv has no state getter or setter (line_follower_env.py:127-325), "
                "and the profile declares no JSON checkpoint, so snapshot_restore is false",
                "the served environment is LineFollower-v0: its points_latch observation space is a declared 16-float "
                "Box (line_follower_env.py:89-92), and reset returns the bot's observation "
                "(line_follower_env.py:162-169). The bot extracts line points from the geometric camera window and can "
                "return an empty list (gym_line_follower/line_follower_bot.py:145-153,177-188); the environment then "
                "reuses its latch, either the previous observation or its initially empty value "
                "(line_follower_env.py:110-111,189-193). The camera observation of LineFollowerCamera-v0 and the "
                "render(mode='rgb_array'/'human') path (line_follower_env.py:241-249,342-345) are not served by this "
                "device; the isolated host publishes no frame descriptors and binds no cap.world.render.v1 "
                "(MHS/sdk/docs/sim-host.md:95-98)",
            ],
        },
    }
