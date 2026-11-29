"""OpenMHS driver for gh.tonyzhaozh/act: the ACT bimanual ViperX insertion scene (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the MJCF scene and the bridge derives the contract from the
model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [16 numbers]}}``; the runtime checks each ``ctrl``
value against the model's ``actuator_ctrlrange`` before writing ``data.ctrl``.  ``cap.world.reset.v1`` restores the
model defaults (``mj_resetData`` + ``mj_forward``).  The world state is ``{time_ms, qpos, qvel, ctrl, tick,
timestep_ms, seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The card lists four scene models.  This package serves ``assets/bimanual_viperx_insertion.xml`` (the joint-space
insertion scene) because the bridge drives ``data.ctrl``: that model has a position actuator for the six joints and two
finger slides of each arm.  The end-effector scenes have only the four finger actuators and move the arms through
mocap bodies (``ee_sim_env.py:63-74``), which the bridge does not expose.

The gate cannot import MuJoCo where it runs, so the ``fake`` backend is the package's own stand-in ``mujoco`` module
(fake.py).  It reads the include-expanded MJCF for the actuator control ranges and the joint dimensions, but its
integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's own F0 contract; a
backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the same file, and
``fidelity_by_backend["sim"]`` is that simulator's own F1 contract.  ``sim.lock.json`` records a run of that path; the
fake gate never imports MuJoCo.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package and
never imported).  Every Fact cites a line of the clone at commit 742c753c0d4a5d87076c8f69e5628c79a8cc5488.  This package
is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "assets/bimanual_viperx_insertion.xml"
SCENE = "assets/scene.xml"
SIM_ENV = "sim_env.py"
CONSTANTS = "constants.py"
EE_ENV = "ee_sim_env.py"
EE_MODEL = "assets/bimanual_viperx_ee_insertion.xml"
#: The card's scene models[2], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/tonyzhaozh/act/" + MODEL


class ActBimanualViperX(MujocoDriver):
    device_id = "act"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "ACT bimanual ViperX insertion scene (MuJoCo model)"
    vendor, model = "Tony Z. Zhao", "ACT bimanual ViperX insertion"
    tags = ["act", "aloha", "bimanual", "insertion", "manipulation", "mujoco", "simulation", "viperx"]
    facts = [
        Fact("The insertion scene is the MJCF file bimanual_viperx_insertion.xml; its root element is <mujoco> and "
             "it includes scene.xml and vx300s_dependencies.xml", source="upstream_code", ref=f"{MODEL}:1-3"),
        Fact("The scene includes the left and right ViperX arm bodies from vx300s_left.xml and vx300s_right.xml",
             source="upstream_code", ref=f"{MODEL}:5-6"),
        Fact("The scene adds a free peg body and a free socket body, each with a free joint", source="upstream_code",
             ref=f"{MODEL}:8-23"),
        Fact("The actuator section lists a position actuator for the six joints and two finger slides of each arm; "
             "the control ranges are waist +-3.14158, shoulder -1.85005 to 1.25664, elbow -1.76278 to 1.6057, "
             "forearm_roll +-3.14158, wrist_angle -1.8675 to 2.23402, wrist_rotate +-3.14158, left_finger 0.021 to "
             "0.057 and right_finger -0.057 to -0.021", source="upstream_code", ref=f"{MODEL}:27-44"),
        Fact("The keyframe stores 30 qpos values: the 16 arm and finger values, seven for the peg and seven for the "
             "socket", source="upstream_code", ref=f"{MODEL}:48-49"),
        Fact("The upstream joint-space insertion environment loads bimanual_viperx_insertion.xml", source="upstream_code",
             ref=f"{SIM_ENV}:44-46"),
        Fact("The upstream control timestep is DT = 0.02 s", source="upstream_code", ref=f"{CONSTANTS}:36"),
        Fact("The insertion environment is built with control_timestep=DT and time_limit=20", source="upstream_code",
             ref=f"{SIM_ENV}:48"),
        Fact("The upstream joint-space action is 14 values: six left arm joints, one left gripper, six right arm "
             "joints and one right gripper", source="upstream_code", ref=f"{SIM_ENV}:23-26"),
        Fact("The task expands each normalized gripper action into two finger control values before stepping the "
             "model", source="upstream_code", ref=f"{SIM_ENV}:67-70"),
        Fact("The insertion task initialises qpos[:16] to START_ARM_POSE and copies START_ARM_POSE into data.ctrl",
             source="upstream_code", ref=f"{SIM_ENV}:180-181"),
        Fact("START_ARM_POSE has 16 values, eight per arm", source="upstream_code", ref=f"{CONSTANTS}:38"),
        Fact("The only <option> in the scene is commented out, so the model sets no active integration timestep",
             source="upstream_code", ref=f"{SCENE}:2"),
        Fact("The end-effector insertion scene has only the four finger actuators", source="upstream_code",
             ref=f"{EE_MODEL}:45-50"),
        Fact("The end-effector task drives the arms through mocap positions and quaternions and writes only four "
             "gripper values to data.ctrl", source="upstream_code", ref=f"{EE_ENV}:63-74"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its integration is a placeholder first-order
    #: motion, so it has no rigid-body dynamics.  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same first-order update for the same reset and ctrl sequence: fake.py "
                     "draws no random numbers, its mj_resetData zeroes qpos, qvel and ctrl, and the bridge's reset "
                     "does not use the cap.world.reset.v1 seed, so a run repeats exactly. That repeatability is the "
                     "placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms); the model sets no
        # <option timestep> (assets/scene.xml:2 is commented out), so no upstream line states it.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "moves each actuated joint a placeholder fraction of the distance toward its control target and models "
            "no inertia, gravity, force, contact, friction or actuator dynamics, so its trajectories and contacts "
            "are not MuJoCo's",
            "the stand-in loads no STL mesh and resolves no contact, equality or tendon constraint; the free peg "
            "and socket bodies (assets/bimanual_viperx_insertion.xml:8-23) are not integrated as rigid bodies",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the model sets no timestep (assets/scene.xml:2 is commented out), so no upstream line "
            "states it",
            "the stand-in snapshot uses the bridge's basic checkpoint profile: it restores time, qpos, qvel, ctrl "
            "and actuator activation, not MuJoCo's full integration state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "the upstream task layer is not served: the bridge exposes the raw 16-value actuator ctrl and the "
            "model's qpos/qvel, while the upstream joint-space task takes a 14-value action and expands each "
            "gripper to two finger positions (sim_env.py:58-71), initialises START_ARM_POSE and BOX_POSE "
            "(sim_env.py:180-183), and adds the reward, camera images and 20 s time limit (sim_env.py:48)",
            "no physical ViperX or ALOHA robot is modelled, nothing was validated against hardware (F3 is not "
            "claimed), and the fake was not compared with MuJoCo",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library (sim.lock.json resolves mujoco==3.17.0) and steps the same
    #: model with ``mujoco.mj_step``.  Every value cites the upstream line that states it; where the clone states
    #: nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo: the clone imports dm_control.mujoco (sim_env.py:5), loads this MJCF through
            # mujoco.Physics.from_xml_path (sim_env.py:45-46), and names the stack "Mujoco + DM_Control"
            # (README.md:20); the environment pins mujoco=2.3.3 (conda_env.yaml:16) and the README installs
            # mujoco==2.3.7 (README.md:38).  The served backend is the SDK MuJoCo bridge, whose step is
            # mujoco.mj_step on the same file.
            "engine": "mujoco:bimanual_viperx_insertion (mujoco.mj_step on assets/bimanual_viperx_insertion.xml)",
            # F1: the MJCF is rigid-body dynamics with contacts: the peg and socket are free bodies with
            # colliding box geoms and friction (assets/bimanual_viperx_insertion.xml:8-23), the arms are the
            # included ViperX meshes with collision geoms, driven by 16 position actuators
            # (assets/bimanual_viperx_insertion.xml:27-44).  Not F2: the model declares no sensor, actuator-noise
            # or measurement model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone's simulation entry point constructs the task with random=False (sim_env.py:41 and
                # :47) and takes the object pose from BOX_POSE, which is set from outside (sim_env.py:18;
                # record_sim_episodes.py:94).  The clone's set_seed seeds torch and numpy for policy training
                # (utils.py:187-189, called from imitate_episodes.py:329), not this environment; the bridge's
                # cap.world.reset.v1 restores the model defaults and does not use its seed.  So the clone states
                # no seed control and no determinism guarantee for this model.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone's simulation entry point constructs the task with random=False "
                         "(sim_env.py:41 and :47) and takes the object pose from BOX_POSE, which is set from "
                         "outside (sim_env.py:18; record_sim_episodes.py:94). The clone's set_seed seeds torch "
                         "and numpy for policy training (utils.py:187-189, called from imitate_episodes.py:329), "
                         "not this environment; cap.world.reset.v1 restores the model defaults with mj_resetData "
                         "and does not use the seed, so no seed selects or replays a trajectory. The clone states "
                         "no determinism guarantee for the model itself",
            },
            # The model sets no active <option timestep> (assets/scene.xml:2 is commented out), so MuJoCo compiles
            # its library default 0.002 s.  The clone's control period is DT = 0.02 s (constants.py:36), passed as
            # control_timestep with n_sub_steps=None (sim_env.py:48-49), i.e. dm_control substeps inside each
            # control step; the served bridge takes one mj_step per tick at the model timestep, so 2 ms is the
            # physics timestep it actually serves.  The clone states no frame-skip constant and no timestep, so
            # see the gaps.
            "timestep_ms": 2.0,
            # The served bridge calls mj_step as fast as the caller steps and does not sleep; the clone's only
            # pause is the optional plotting pause (record_sim_episodes.py:64-65 and :109), and its environment
            # does not pace wall-clock time (sim_env.py:48-49).
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the clone's environment also
            # advances physics only in env.step (sim_env.py:48-49; record_sim_episodes.py:60-61 and :103-105).
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward, the full model defaults (qpos, qvel, ctrl, time); it
            # is not the upstream task reset, which writes START_ARM_POSE and BOX_POSE (sim_env.py:180-183).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState, so the
            # bridge restores mjSTATE_INTEGRATION.  The model file states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and collision geoms "
                "(assets/bimanual_viperx_insertion.xml:8-23) and the position servos "
                "(assets/bimanual_viperx_insertion.xml:27-44) are the MJCF's; no actuator, sensor or noise model "
                "beyond them is declared, so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(assets/bimanual_viperx_insertion.xml:8-44 and the included vx300s arm files) and were not "
                "compared with a physical ViperX or ALOHA; no physical device was measured, so F3 is not claimed",
                "the clone states no timestep: the only <option> in the scene is commented out "
                "(assets/scene.xml:2), so the declared 2 ms is MuJoCo's library default and not an upstream value. "
                "The clone's control period is DT = 0.02 s (constants.py:36) with n_sub_steps=None "
                "(sim_env.py:48-49), i.e. dm_control substeps inside each control step; the served bridge takes one "
                "mj_step per tick at the model timestep, and the clone states no frame-skip constant",
                "the clone states no seed control for this environment: the task is constructed with random=False "
                "(sim_env.py:41 and :47) and BOX_POSE is set from outside (sim_env.py:18; "
                "record_sim_episodes.py:94); set_seed (utils.py:187-189) is for policy training "
                "(imitate_episodes.py:329), not the simulator. cap.world.reset.v1 does not use the seed, so no "
                "seed selects or replays a trajectory",
                "reset is full for the model defaults (mj_resetData + mj_forward), not the upstream task reset: "
                "initialize_episode writes START_ARM_POSE into qpos[:16] and ctrl and reads BOX_POSE into the free "
                "bodies (sim_env.py:180-183), and the reward, camera images and 20 s time limit (sim_env.py:48) "
                "are not served",
                "no wall-clock pacing: realtime_factor 0 and the served bridge steps as fast as it is called; the "
                "clone's only pause is the optional plotting pause (record_sim_episodes.py:64-65 and :109)",
                "snapshot and restore are the SDK bridge's integration-state codec (mj_getState/mj_setState), not "
                "a model feature; the clone states no snapshot or restore API",
                "the upstream task layer is not served: cap.world.step.v1 takes the raw 16-value actuator ctrl, "
                "while the upstream joint-space task takes a 14-value action and expands each gripper to two "
                "finger positions (sim_env.py:58-71). The end-effector scenes in the card are not served either: "
                "their arms move through mocap bodies and their actuator section has only the four finger "
                "actuators (ee_sim_env.py:63-74; assets/bimanual_viperx_ee_insertion.xml:45-50)",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl, not the scene's cameras or "
                "a rendered image",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
