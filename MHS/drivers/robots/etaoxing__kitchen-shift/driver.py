"""OpenMHS driver for gh.etaoxing/kitchen-shift: the ``Kitchen_v0`` MuJoCo kitchen environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
step contract from the environment's action and observation spaces.  ``cap.world.step.v1`` takes
``{ticks, action}`` with ``action`` the ``Box(-1, 1, shape=(9,))`` of the default ``absvel`` control mode
(``kitchen_v0.py:107-108`` and ``:129``); ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop
path to a machine and no operator-required limit.

The driver names the card's first entry symbol, ``kitchen_shift.kitchen_v0:Kitchen_v0``, and the clone's registered
id ``kitchen-v0`` (``kitchen_shift/__init__.py:6-10``).  The card's second entry symbol, ``Kitchen_v1``, is a
separate environment and is not covered by this package.

The ``fake`` backend is the package's own pure Python stand-in (fake.py).  A backend name that ``backends`` does not
list (``sim``) is served by importing ``env_module`` and calling ``gym.make(env_id)`` (GymnasiumDriver.open_native);
importing ``kitchen_shift`` runs the module-level ``register(...)`` call (``kitchen_shift/__init__.py:1-12``).  The
sim path installs the upstream the way its own README does: editable at /src (``README.md:12-13``, because
``setup.py:6`` packages only the top level), with the dm-control/mujoco/gym pins of the fix's constraints.txt.  The
constructor derives its assets path from ``__file__`` (``kitchen_v0.py:72-74``) and writes a temporary MJCF into
that same package directory (``kitchen_v0.py:139-143``); that directory is writable for the gate as this run's own
export.  This package is model-authored and unreviewed.

Every Fact cites a line of the read-only clone at commit 6d0928000d4843df43791d3efd9e58af72c3acac.  The class-level
``fidelity`` below describes the fake as deployed; ``fidelity_by_backend["sim"]`` describes the upstream MuJoCo
environment (spec 05-fidelity FID-002).
"""

from mhs.driver import Fact, GymnasiumDriver

KITCHEN = "kitchen_shift/kitchen_v0.py"
REGISTRATION = "kitchen_shift/__init__.py"
MODEL = "kitchen_shift/assets/kitchen.xml"


class KitchenShiftV0(GymnasiumDriver):
    device_id = "kitchen-v0"
    env_id = "kitchen-v0"
    #: Importing kitchen_shift runs the register(...) call that registers kitchen-v0 (kitchen_shift/__init__.py:1-12).
    env_module = "kitchen_shift"
    native = "kitchen_shift.kitchen_v0:Kitchen_v0"
    backends = {"fake": ".fake:FakeKitchenV0"}
    action_space_ref = f"{KITCHEN}:129"
    display_name = "KitchenShift kitchen-v0 (MuJoCo Franka kitchen)"
    vendor, model = "Eliot Xing et al.", "Kitchen_v0"
    tags = ["kitchen", "manipulation", "mujoco", "franka", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("Kitchen_v0 is a gym.Env subclass described as a kitchen manipulation environment in MuJoCo",
             source="upstream_code", ref=f"{KITCHEN}:37-38"),
        Fact("The environment imports dm_control, mujoco, gym and numpy", source="upstream_code",
             ref=f"{KITCHEN}:15-24"),
        Fact("The robot has 9 degrees of freedom and the object state has 21", source="upstream_code",
             ref=f"{KITCHEN}:63-64"),
        Fact("The default control mode is 'absvel'", source="upstream_code", ref=f"{KITCHEN}:42"),
        Fact("In the absvel control mode the action dimension is 9", source="upstream_code",
             ref=f"{KITCHEN}:107-108"),
        Fact("The action space is gym.spaces.Box(-1.0, 1.0, shape=(action_dim,))", source="upstream_code",
             ref=f"{KITCHEN}:129"),
        Fact("act_mid is zeros(action_dim) and act_amp is 2.0 * ones(action_dim)", source="upstream_code",
             ref=f"{KITCHEN}:130-131"),
        Fact("The action is clipped to [-1, 1] and then mapped to act_mid + a * act_amp", source="upstream_code",
             ref=f"{KITCHEN}:222-225"),
        Fact("The observation dict has the keys robot_qp, robot_qv, obj_qp and obj_qv", source="upstream_code",
             ref=f"{KITCHEN}:178-183"),
        Fact("The observation arrays are cast to float32", source="upstream_code", ref=f"{KITCHEN}:189-191"),
        Fact("The observation space is a Dict of Box spaces bounded by -inf and inf, shaped by the observation "
             "dict", source="upstream_code", ref=f"{KITCHEN}:133-137"),
        Fact("step returns the observation dict, reward 0.0, done False and an empty info dict", source="upstream_code",
             ref=f"{KITCHEN}:215-220"),
        Fact("reset restores the simulator and returns the observation; objects_done_set selects elements whose "
             "goal pose is restored", source="upstream_code", ref=f"{KITCHEN}:293-305"),
        Fact("seed(seed) creates the environment's numpy random generator and returns [seed]", source="upstream_code",
             ref=f"{KITCHEN}:361-363"),
        Fact("The MuJoCo model timestep is 0.002 s", source="upstream_code", ref=f"{MODEL}:16"),
        Fact("The default frame_skip is 40", source="upstream_code", ref=f"{KITCHEN}:44"),
        Fact("kitchen-v0 is registered as a gym environment with max_episode_steps=280", source="upstream_code",
             ref=f"{REGISTRATION}:6-10"),
        Fact("Importing kitchen_shift runs the register(...) call for kitchen-v0 before it imports worldgen",
             source="upstream_code", ref=f"{REGISTRATION}:1-26"),
        Fact("The constructor derives its assets directory from __file__ and takes no model path argument",
             source="upstream_code", ref=f"{KITCHEN}:40-49"),
        Fact("The constructor reads assets/kitchen.xml next to kitchen_v0.py", source="upstream_code",
             ref=f"{KITCHEN}:72-74"),
        Fact("load_sim writes a temporary MJCF into that assets directory and loads it with dm_control",
             source="upstream_code", ref=f"{KITCHEN}:139-143"),
        Fact("reset restores the simulator, then reset_model restores init_qpos/init_qvel and integrates 10 physics "
             "steps", source="upstream_code", ref=f"{KITCHEN}:293-318"),
        Fact("The constructor creates a DMRenderer for the default camera 6", source="upstream_code",
             ref=f"{KITCHEN}:147-151"),
        Fact("The upstream requirements name dm-control, gym, lxml, matplotlib, numpy, opencv-python and tqdm",
             source="upstream_code", ref="requirements.txt:1-7"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake as deployed.  The bridge derives the engine, determinism and clock, and
    #: the gaps say what the fake does not model.
    fidelity = {
        "engine": "mujoco:kitchen-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 selects the Python random generator that draws the fake's "
                     "placeholder initial jitter, so one seed and one action sequence repeat on the fake; upstream "
                     "seeds numpy's generator (kitchen_v0.py:361-363), which feeds the observation noise rather "
                     "than the reset pose, and this fake was not compared with it",
        },
        "timestep_ms": 80.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is not MuJoCo: it has no contacts, actuator dynamics, robot controller or observation "
            "noise, and its transition is a placeholder first-order motion of 9 robot positions plus a 9-vector of "
            "robot velocities; the 21 object positions and velocities stay at their placeholder values",
            "the observation arrays have the upstream dimensions (robot_qp 9, robot_qv 9, obj_qp 21, obj_qv 21, "
            "kitchen_v0.py:63-64) but placeholder values; they were not compared with an upstream rollout",
            "the 280-step TimeLimit of the registration (__init__.py:9) is modelled as truncation, although the "
            "bare Kitchen_v0.step never ends an episode (kitchen_v0.py:215-220)",
            "no rendering, no worldgen wrapper and no object goal poses of reset(objects_done_set) are modelled",
            "seed changes only the fake's placeholder initial jitter; the upstream seed feeds the observation-noise "
            "generator and its reset pose is deterministic",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and nothing was validated against hardware or against the upstream "
            "simulator",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  Importing kitchen_shift registers kitchen-v0
    #: (kitchen_shift/__init__.py:1-12) and gym.make builds Kitchen_v0() with its default absvel control,
    #: frame_skip 40 and camera 6 (kitchen_v0.py:40-49); the class reads assets/kitchen.xml beside itself
    #: (kitchen_v0.py:72-74) and loads it through dm_control.mujoco.Physics (kitchen_v0.py:139-145).  Only the sim
    #: backend selects this contract; ``fidelity`` above stays the fake's F0 contract.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:kitchen-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "seed(seed) reseeds gym's numpy generator (kitchen_v0.py:361-363) and reset restores the "
                         "model plus init_qpos/init_qvel deterministically (kitchen_v0.py:293-318), so one seed and "
                         "one action sequence repeat the MuJoCo trajectory and the observation-noise stream drawn "
                         "from that generator (adept_envs/franka_robot.py:87-109)",
            },
            "timestep_ms": 80.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1: MuJoCo rigid-body dynamics with contacts, not F2/F3: the actuator gains and contact "
                "parameters are the model's defaults (assets/franka/actuator0.xml:19-29, assets/kitchen.xml:16-18) "
                "and the model was never validated against a physical Franka",
                "one tick is Kitchen_v0.step: clip the action to [-1, 1], map it with act_mid=0 and act_amp=2 "
                "(kitchen_v0.py:129-131, :222-231) and integrate frame_skip=40 physics steps of 0.002 s "
                "(kitchen_v0.py:44, assets/kitchen.xml:16), i.e. 80 ms",
                "step always returns reward 0.0 and done False (kitchen_v0.py:215-220); the registration's "
                "280-step TimeLimit is the only episode end (kitchen_shift/__init__.py:9), and gym 0.25.2's "
                "legacy step API reports that limit as done, which the bridge records as terminated",
                "reset calls sim.reset(), restores init_qpos/init_qvel, forwards and integrates 10 physics steps "
                "(kitchen_v0.py:293-318); it is a full reset of the model state, not a replay of the previous "
                "episode",
                "snapshot and restore are not offered: Kitchen_v0 exposes no get_state/set_state and the bridge "
                "declares snapshot_restore=False",
                "rendering is not exercised: the constructor stores a DMRenderer (kitchen_v0.py:147-151) but "
                "creates no window until render(mode='human') (kitchen_v0.py:356-357), and cap.world.render.v1 is "
                "unbound",
                "the task is the registered kitchen-v0 only (kitchen_shift/__init__.py:6-10), not Kitchen_v1 or "
                "the worldgen wrapper",
                "no wall-clock pacing: realtime_factor 0 and only ticks advance simulated time",
            ],
        },
    }
