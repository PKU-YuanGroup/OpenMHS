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
    #: MujocoBridge imports the pinned ``mujoco`` library (sim.lock.json:38 resolves mujoco==3.17.0) and steps the
    #: same model with ``mujoco.mj_step`` (MHS/sdk/src/mhs/bridge/mujoco.py:568).  Every value cites the upstream
    #: line that states it, or the SDK bridge line for bridge-owned behaviour; where the clone states nothing, the
    #: gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The model is MJCF for MuJoCo: assets/bimanual_viperx_insertion.xml:1 is <mujoco>.  The clone's
            # joint-space environment loads it through dm_control (sim_env.py:5, :45-46) and README.md:20 calls
            # that stack "Mujoco + DM_Control", with mujoco 2.3.3 (conda_env.yaml:16) or 2.3.7 (README.md:38)
            # installed upstream.  That task environment is not this backend: the served bridge imports the
            # pinned mujoco (sim.lock.json:38 resolves mujoco==3.17.0) and calls mujoco.mj_step on the same file
            # (MHS/sdk/src/mhs/bridge/mujoco.py:164-172 and :568).
            "engine": "mujoco:bimanual_viperx_insertion (mujoco.mj_step on assets/bimanual_viperx_insertion.xml)",
            # F1: the MJCF is rigid-body dynamics with contacts: the peg and socket are free bodies with
            # colliding box geoms and friction (assets/bimanual_viperx_insertion.xml:8-23), the table is a
            # collision mesh (assets/scene.xml:21-23), and the included ViperX arms have collision meshes
            # (assets/vx300s_left.xml:8-50 and assets/vx300s_right.xml:8-50), driven by 16 position servos with
            # kp gains and ctrlranges (assets/bimanual_viperx_insertion.xml:27-44).  Not F2: the model declares
            # no <sensor>, actuator-noise or measurement model.
            "fidelity_level": "F1",
            "determinism": {
                # The clone's insertion task is constructed with random=False (sim_env.py:41 and :47) and its
                # initialize_episode does not randomize the env configuration: it writes START_ARM_POSE and reads
                # BOX_POSE (sim_env.py:175-183), which is set from outside (sim_env.py:18;
                # record_sim_episodes.py:94).  The clone's set_seed seeds torch and NumPy for policy training
                # (utils.py:187-189, called from imitate_episodes.py:329), not this model.  This package serves
                # the bare MJCF, not that task: the bridge's reset is mj_resetData + mj_forward and does not use
                # the seed (MHS/sdk/src/mhs/bridge/mujoco.py:526-529), and the bridge reports determinism none
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-460).  No seed selects or replays a trajectory, and no
                # same-state repeated-hash comparison was run.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone's insertion task is constructed with random=False (sim_env.py:41 and :47) "
                         "and does not randomize the env configuration; it writes START_ARM_POSE and reads "
                         "BOX_POSE (sim_env.py:175-183), which is set from outside (sim_env.py:18; "
                         "record_sim_episodes.py:94). The clone's set_seed seeds torch and NumPy for policy "
                         "training (utils.py:187-189; imitate_episodes.py:329), not this model. This package "
                         "serves the bare MJCF, not that task: cap.world.reset.v1 restores the model defaults "
                         "with mj_resetData/mj_forward and does not use the seed "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529), so no seed selects or replays a trajectory. "
                         "No same-state repeated-hash comparison was run and the clone states no determinism "
                         "guarantee for the model itself",
            },
            # The pinned source states no physics timestep: the served MJCF has no <option timestep>
            # (assets/bimanual_viperx_insertion.xml:1-53), the only <option> in the included scene is commented
            # out and would have set 0.0025 (assets/scene.xml:2), and the included dependency and arm files set
            # none (assets/vx300s_dependencies.xml:1-17; assets/vx300s_left.xml; assets/vx300s_right.xml).  The
            # clone's DT = 0.02 s (constants.py:36) with n_sub_steps=None (sim_env.py:48-49) is the control
            # period, not the integrator step.  timestep_ms is 0 because no upstream line states the step; the
            # bridge reports the effective model.opt.timestep at runtime
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181 and :496), compiled from the pinned MuJoCo library's own
            # default (sim.lock.json:38 resolves mujoco==3.17.0).
            "timestep_ms": 0.0,
            # The served bridge calls mj_step in a loop with no sleep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the clone's environment is stepped on demand
            # (record_sim_episodes.py:59-65 and :103-109) and its plotting pauses (record_sim_episodes.py:64-65
            # and :109; sim_env.py:273) belong to interactive rendering, not this backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the clone's environment also advances physics only in
            # env.step (record_sim_episodes.py:59-65 and :103-109), and the model declares no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward
            # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), the full model defaults (qpos, qvel, ctrl, time); it is
            # not the upstream task reset, which writes START_ARM_POSE and BOX_POSE (sim_env.py:175-183).
            "reset": "full",
            # The pinned mujoco (sim.lock.json:38 resolves mujoco==3.17.0) provides mj_getState/mj_setState, so
            # the bridge restores mjSTATE_INTEGRATION
            # (MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and :785-812).  The model file states nothing about
            # snapshots, and the checkpoint does not certify callbacks, plugins or RNG
            # (MHS/sdk/src/mhs/bridge/mujoco.py:18-22).
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: contacts and collision geoms are the MJCF's (the peg and socket "
                "free bodies at assets/bimanual_viperx_insertion.xml:8-23, the table mesh at "
                "assets/scene.xml:21-23 and the included ViperX arm meshes at assets/vx300s_left.xml:8-50 and "
                "assets/vx300s_right.xml:8-50), and "
                "its actuator model is the 16 position servos with kp gains and ctrlranges "
                "(assets/bimanual_viperx_insertion.xml:27-44); the model declares no <sensor>, actuator-noise or "
                "measurement model, so F2 is not claimed",
                "contact, friction, inertia and actuator parameters are those of the model file "
                "(assets/bimanual_viperx_insertion.xml:8-44; the included vx300s arm files' inertias, frictionloss "
                "and collision geoms) and were not compared with a physical ViperX or ALOHA; no physical device "
                "was measured, so F3 is not claimed",
                "the pinned source does not state the physics timestep: the served MJCF has no <option timestep> "
                "(assets/bimanual_viperx_insertion.xml:1-53), the only <option> in the included scene is commented "
                "out and would have set 0.0025 (assets/scene.xml:2), and assets/vx300s_dependencies.xml:1-17, "
                "assets/vx300s_left.xml and assets/vx300s_right.xml set none.  The clone's DT = 0.02 s "
                "(constants.py:36) with n_sub_steps=None (sim_env.py:48-49) is the control period, not the "
                "integrator step, and is not served.  timestep_ms is 0 because no upstream line states the step; "
                "the bridge reports the effective model.opt.timestep at runtime "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:179-181 and :496)",
                "the clone states no seed control for the served model: the insertion task is constructed with "
                "random=False (sim_env.py:41 and :47), its initialize_episode does not randomize the env "
                "configuration and reads BOX_POSE set from outside (sim_env.py:175-183; sim_env.py:18; "
                "record_sim_episodes.py:94), and set_seed (utils.py:187-189) is called for policy training "
                "(imitate_episodes.py:329), not the simulator.  The bridge's reset accepts a seed for the class "
                "contract but restores the model defaults with mj_resetData/mj_forward and does not use it "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:524-529); no seed selects or replays a trajectory, and no "
                "same-state repeated-hash comparison was run",
                "reset is full for the model defaults (mj_resetData + mj_forward, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:526-527), not the upstream task reset: initialize_episode writes "
                "START_ARM_POSE into qpos[:16] and ctrl and reads BOX_POSE into the free bodies "
                "(sim_env.py:175-183), the reward is computed from contact pairs (sim_env.py:192-229), camera "
                "images are rendered (sim_env.py:104-112) and the 20 s time limit is set (sim_env.py:48); none of "
                "those are served",
                "no wall-clock pacing: realtime_factor 0 and the served bridge steps as fast as it is called "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the clone's plt.pause calls belong to interactive "
                "plotting and recording loops (record_sim_episodes.py:64-65 and :109; sim_env.py:273), not the "
                "served environment",
                "snapshot and restore are the SDK bridge's integration-state codec (mj_getState/mj_setState, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:608-617 and :785-812), not a model feature; the clone states no "
                "snapshot or restore API, and the checkpoint does not certify callbacks, plugins or RNG "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:18-22)",
                "the upstream task layer is not served: cap.world.step.v1 takes the raw 16-value actuator ctrl, "
                "while the upstream joint-space task takes a 14-value action and expands each gripper to two "
                "finger positions (sim_env.py:23-26 and :58-71). The end-effector scenes in the card are not "
                "served either: their arms move through mocap bodies and their actuator section has only the four "
                "finger actuators (ee_sim_env.py:63-74; assets/bimanual_viperx_ee_insertion.xml:45-50)",
                "no rendering is served: the bridge exposes time, qpos, qvel and ctrl "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:475-498), not the scene's cameras "
                "(assets/scene.xml:28-32) or a rendered image",
            ],
        },
    }
