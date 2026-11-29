"""OpenMHS driver for gh.brave-eai/dexjoco: the DexJoCo bimanual-assembly MuJoCo scene.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary MJCF scene
(``models[0]``, ``arena_arm_hand_bimanual_assembly.xml``) and the bridge derives the whole contract from the model
it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked against
the model's ``actuator_ctrlrange`` before it is written to ``data.ctrl`` and ``mj_step`` runs ``ticks`` times.
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no operator-required limit.  The scene is the
bimanual Panda + Allegro arena the assembly task is built on: the assembly environment loads exactly this file
(``panda_bimanual_assembly_env.py:17`` and ``:52-53``) through ``MujocoGymEnv``, which loads it with
``mujoco.MjModel.from_xml_path`` and creates ``mujoco.MjData`` (``mujoco_gym_env.py:30-33``).  This package serves
that MJCF scene, not the task wrapper's sampled reset, pose-plus-hand action mapping, success predicate or camera
observations (the fidelity ``gaps`` say so).

The model file is read from the read-only clone at the pinned commit (it is never copied into this package and never
imported).  Every Fact cites a line of the clone at commit ``8d23b0fab23b17a58c4b55f3942e17013aaf8267``.  MuJoCo is
not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py): it
reads the same MJCF text for the actuator control ranges and the qpos/qvel dimensions, but its integration is a
placeholder, not MuJoCo's physics.  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file; that is the real upstream simulator recorded in ``sim.lock.json``.  The
class-level ``fidelity`` is the fake backend's contract (F0, a stand-in, not MuJoCo), and
``fidelity_by_backend["sim"]`` is the real simulator's own contract (F1, ``mujoco.mj_step``), so an agent can tell
the two apart.  This package is model-authored and unreviewed: the gate checks the fake backend.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "dexjoco/dexjoco/sim/envs/xmls/arena_arm_hand_bimanual_assembly.xml"
BIMANUAL = "dexjoco/dexjoco/sim/envs/xmls/panda_allegro_bimanual.xml"
RIGHT = "dexjoco/dexjoco/sim/envs/xmls/panda_allegro_right.xml"
LEFT = "dexjoco/dexjoco/sim/envs/xmls/panda_allegro_left.xml"
PEG = "dexjoco/dexjoco/sim/envs/xmls/industreal_round_peg_8mm.xml"
TRAY = "dexjoco/dexjoco/sim/envs/xmls/industreal_tray_insert_round_peg_8mm.xml"
ENV = "dexjoco/dexjoco/sim/envs/panda_bimanual_assembly_env.py"
BASE_ENV = "dexjoco/dexjoco/sim/mujoco_gym_env.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/brave-eai/dexjoco/" + MODEL


class DexJoCoAssembly(MujocoDriver):
    device_id = "dexjoco-bimanual-assembly"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "DexJoCo bimanual assembly (MuJoCo scene)"
    vendor, model = "Brave EAI", "Arena_Allegro_Bimanual_Assembly"
    tags = ["dexjoco", "bimanual", "dexterous-manipulation", "panda", "allegro", "mujoco", "simulation"]
    facts = [
        Fact("DexJoCo is a MuJoCo-based simulation benchmark and toolkit for task-oriented dexterous manipulation "
             "with 11 functionally grounded tasks", source="vendor_doc", ref="README.md:16-17"),
        Fact("The card's main model is the MJCF scene arena_arm_hand_bimanual_assembly.xml, whose root element is "
             "'<mujoco model=\"Arena_Allegro_Bimanual_Assembly\">'", source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The assembly scene includes panda_allegro_bimanual.xml, industri_round_peg_8mm.xml and "
             "industreal_tray_insert_round_peg_8mm.xml", source="upstream_code", ref=f"{MODEL}:3-5"),
        Fact("panda_allegro_bimanual.xml includes panda_allegro_right.xml and panda_allegro_left.xml",
             source="upstream_code", ref=f"{BIMANUAL}:3-4"),
        Fact("The assembly scene sets the physics timestep to 0.002 s", source="upstream_code", ref=f"{MODEL}:7"),
        Fact("The assembly environment defines _XML_PATH as xmls/arena_arm_hand_bimanual_assembly.xml",
             source="upstream_code", ref=f"{ENV}:17"),
        Fact("The assembly environment passes _XML_PATH as xml_path to MujocoGymEnv", source="upstream_code",
             ref=f"{ENV}:52-53"),
        Fact("MujocoGymEnv loads the MJCF with mujoco.MjModel.from_xml_path and creates the data with mujoco.MjData",
             source="upstream_code", ref=f"{BASE_ENV}:30-33"),
        Fact("MujocoGymEnv sets the model time step from its physics_dt argument", source="upstream_code",
             ref=f"{BASE_ENV}:34"),
        Fact("The right arm has seven motor actuators: joints 1 to 4 have ctrlrange -87 to 87 and joints 5 to 7 "
             "have ctrlrange -12 to 12", source="upstream_code", ref=f"{RIGHT}:480-486"),
        Fact("The right hand has sixteen position actuators, four per finger, whose control ranges come from their "
             "default classes", source="upstream_code", ref=f"{RIGHT}:488-503"),
        Fact("The right hand control ranges are base -0.47 to 0.47, proximal -0.196 to 1.61, medial -0.174 to "
             "1.709, distal -0.227 to 1.618, thumb base 0.263 to 1.396, thumb proximal -0.105 to 1.163, thumb "
             "medial -0.189 to 1.644 and thumb distal -0.162 to 1.719", source="upstream_code",
             ref=f"{RIGHT}:117-148"),
        Fact("The left model declares the same seven motor actuators and sixteen position actuators",
             source="upstream_code", ref=f"{LEFT}:530-557"),
        Fact("The left hand control ranges are base -0.47 to 0.47, proximal -0.196 to 1.61, medial -0.174 to "
             "1.709, distal -0.227 to 1.618, thumb base 0.263 to 1.396, thumb proximal -0.105 to 1.163, thumb "
             "medial -0.189 to 1.644 and thumb distal -0.162 to 1.719", source="upstream_code",
             ref=f"{LEFT}:120-151"),
        Fact("The peg is a free body: its body element contains a freejoint", source="upstream_code",
             ref=f"{PEG}:13-16"),
        Fact("The tray insert is a free body: its body element contains a freejoint", source="upstream_code",
             ref=f"{TRAY}:13-14"),
        Fact("The scene has two mocap target bodies, target_right and target_left", source="upstream_code",
             ref=f"{MODEL}:126-131"),
        Fact("The assembly environment's reset samples the peg and socket positions, rotates their yaw and sets the "
             "Panda and Allegro home poses instead of the model defaults", source="upstream_code",
             ref=f"{ENV}:359-391"),
        Fact("The assembly environment's step takes a right and a left 23-value vector, a 7-value pose plus 16 hand "
             "commands per arm", source="upstream_code", ref=f"{ENV}:432-455"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2, FID-002).  The class-level object is what the default
    #: reference publishes, and this package's default backend is ``fake``; the real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below.  The stand-in has no rigid-body dynamics, so its level is F0.
    fidelity = {
        # Not MuJoCo.  The real step is mujoco.mj_step (panda_bimanual_assembly_env.py:523).
        "engine": "analytic:FakeMujoco (placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py moves each joint by a fixed fraction and draws no random number; it has no seed.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake has no RNG and no seed: mj_resetData restores fixed zeros (and the free-joint "
                     "quaternion w) and mj_step is a fixed first-order update, so a reset repeats the fake. This is "
                     "the fake's determinism, not MuJoCo's.",
        },
        # 2.0 ms is the scene's <option timestep=".002"> (arena_arm_hand_bimanual_assembly.xml:7), which fake.py
        # reads; its integration is still a placeholder.
        "timestep_ms": 2.0,
        # fake.py's mj_step does not sleep.  The upstream task wrapper is the only paced layer
        # (panda_bimanual_assembly_env.py:47 and :541), and it is not served.
        "realtime_factor": 0,
        # Time advances only inside the fake mj_step, as mjData.time does in the upstream step
        # (panda_bimanual_assembly_env.py:523).
        "clock": "lockstep",
        # fake.py's mj_resetData restores the model defaults; upstream reset starts with mj_resetData
        # (panda_bimanual_assembly_env.py:361).
        "reset": "full",
        # The bridge's state snapshot works on the fake's qpos/qvel/ctrl/time; fake.py has no
        # mj_getState/mj_setState (see gaps).
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake is not MuJoCo and never calls mujoco.mj_step (the real step is "
            "panda_bimanual_assembly_env.py:523); it integrates a placeholder first-order motion of each actuated "
            "joint toward its control target and models no contact, equality, tendon, actuator, mesh, texture, "
            "camera or sensor",
            "timestep_ms 2.0 copies the scene's <option timestep=\".002\"> "
            "(arena_arm_hand_bimanual_assembly.xml:7); the fake reads it, but its integration is a placeholder",
            "no wall-clock pacing (realtime_factor 0); clock is lockstep because fake time advances only inside the "
            "fake step. The upstream task wrapper sleeps to hz=30 (panda_bimanual_assembly_env.py:47 and :541) and "
            "that wrapper is not served",
            "the fake loads no camera, sensor, mesh or texture; the upstream task environment's camera observations "
            "and sampled reset are not served",
            "the fake module does not implement mj_getState/mj_setState, so the bridge uses its time/qpos/qvel/ctrl "
            "snapshot rather than MuJoCo's full integration-state snapshot",
            "no physical Panda or Allegro hardware is modelled; the fake was not compared with a measured device",
            "the fake was not compared with the real MuJoCo engine where the gate ran (MuJoCo is not importable "
            "there)",
        ],
    }
    #: The real simulator's contract (fidelity_by_backend, MHS-005 section 2).  The ``sim`` backend is the
    #: MujocoDriver family's real ``mujoco`` import: ``MujocoBridge`` loads the same MJCF file with
    #: ``mujoco.MjModel.from_xml_path`` (MHS/sdk/src/mhs/bridge/mujoco.py:164), creates ``mujoco.MjData`` (:170)
    #: and steps it with ``mujoco.mj_step`` (:568).  The upstream task environment is not served.
    fidelity_by_backend = {
        "sim": {
            # The sim backend is the family's real mujoco import: MujocoBridge imports it
            # (MHS/sdk/src/mhs/bridge/mujoco.py:142), loads the XML with MjModel.from_xml_path (:164), creates
            # MjData (:170) and advances it with mj_step (:568).  The upstream wrapper uses the same library on
            # the same file (mujoco_gym_env.py:30-33; panda_bimanual_assembly_env.py:523).
            "engine": "mujoco",
            # MHS-005 section 2.3: the served scene is rigid-body dynamics with contacts, stepped by mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568).  It includes the arms' position actuators
            # (panda_allegro_right.xml:488-503, panda_allegro_left.xml:542-557) and framepos sensors
            # (arena_arm_hand_bimanual_assembly.xml:134-136) but no actuator or sensor noise model, so F2 is not
            # claimed; no physical device was compared, so F3 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # No determinism claim.  The upstream classes seed RNGs at construction: MujocoGymEnv creates
                # RandomState(seed) (mujoco_gym_env.py:24 and :38), and the task environment calls random.seed(seed)
                # and np.random.seed(seed) (panda_bimanual_assembly_env.py:62-63).  Those generators drive the task
                # reset's sampled peg, socket and table state (panda_bimanual_assembly_env.py:359-391), not the raw
                # scene this package serves.  The served bridge reset calls mj_resetData + mj_forward
                # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), accepts a seed but uses none (:529, and
                # MHS/sdk/src/mhs/driver/families.py:2100-2103), and draws no random number; the step loop draws
                # none either (:564-569).  That is not
                # a repeat-run state-hash comparison, so the contract makes no determinism claim.
                "kind": "none",
                "seed_control": "none",
                "notes": "no determinism claim: the served bridge reset and step draw no random number, but the "
                         "pinned source gives the reset seed no effect and no repeat-run state-hash comparison "
                         "exists. The "
                         "upstream RNGs are seeded only at construction (mujoco_gym_env.py:24 and :38; "
                         "panda_bimanual_assembly_env.py:62-63) and drive the task reset's sampled peg, socket and "
                         "table state (panda_bimanual_assembly_env.py:359-391). The package serves the raw scene: "
                         "reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), and "
                         "cap.world.reset.v1 accepts a seed but MuJoCo reset has no seed control. The task reset is "
                         "not reproduced.",
            },
            # The served model states timestep 0.002 s (arena_arm_hand_bimanual_assembly.xml:7); the bridge reads
            # model.opt.timestep without overriding it (MHS/sdk/src/mhs/bridge/mujoco.py:180-181).  The upstream
            # task wrapper would assign its physics_dt default 0.002 to the same option (mujoco_gym_env.py:26 and
            # :34; panda_bimanual_assembly_env.py:37 and :56), but that wrapper is not served.
            "timestep_ms": 2.0,
            # The bridge's step loop runs one mj_step per tick and sleeps nowhere
            # (MHS/sdk/src/mhs/bridge/mujoco.py:564-569), so the served simulator is not paced.  The upstream task
            # wrapper takes _n_substeps = int(control_dt // physics_dt) = 10 steps per control
            # step (mujoco_gym_env.py:25-26 and :36; the loop and mj_step are panda_bimanual_assembly_env.py:491
            # and :523) and then sleeps to hz=30 (panda_bimanual_assembly_env.py:47 and :541), but that wrapper is
            # not served.
            "realtime_factor": 0,
            # mjData.time advances only inside mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568) and is published from
            # data.time (:491); the bridge's step loop (:564-569) is the only clock and there is no background loop.
            "clock": "lockstep",
            # The bridge calls mj_resetData + mj_forward and clears the tick
            # (MHS/sdk/src/mhs/bridge/mujoco.py:526-529); upstream reset starts with mj_resetData
            # (panda_bimanual_assembly_env.py:361) and calls mj_forward (:392 and :421).
            "reset": "full",
            # The MuJoCo bridge captures with mj_getState and restores with mj_setState
            # (MHS/sdk/src/mhs/bridge/mujoco.py:502-503 and :785-812).  The upstream task environment states no
            # snapshot/restore method (searched panda_bimanual_assembly_env.py:29-677 and mujoco_gym_env.py:18-80);
            # this value is the driver's served mechanism, not an upstream feature (see gaps).
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts is stepped by mujoco.mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:568); the scene includes the arms' position actuators "
                "(panda_allegro_right.xml:488-503, panda_allegro_left.xml:542-557) and framepos sensors "
                "(arena_arm_hand_bimanual_assembly.xml:134-136), but no actuator, sensor or noise model beyond "
                "those ideal MJCF elements, so F2 is not claimed; the scene also excludes palm-finger contacts "
                "(panda_allegro_right.xml:471-477, panda_allegro_left.xml:519-523)",
                "the driver serves the MJCF scene directly; the upstream task environment's sampled reset "
                "(panda_bimanual_assembly_env.py:359-391), its per-arm 7-value pose plus 16 hand commands "
                "(:432-455), the opspace conversion to actuator controls (:490-521), its success predicate "
                "(:550-578) and its camera observations (:215-233, :630-632) are not served",
                "a reset restores the model defaults with mj_resetData + mj_forward "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529) and ignores the reset seed; it does not reproduce the "
                "task environment's sampled start state or domain randomization "
                "(panda_bimanual_assembly_env.py:361, :363-412, :421)",
                "the upstream task step takes 10 physics substeps of 0.002 s per 0.02 s control step "
                "(mujoco_gym_env.py:25-26 and :36; panda_bimanual_assembly_env.py:491 and :523) and sleeps to "
                "hz=30 (panda_bimanual_assembly_env.py:47 and :541); the served sim backend issues one mj_step per "
                "tick (MHS/sdk/src/mhs/bridge/mujoco.py:564-569) and does not pace to the wall clock, so "
                "realtime_factor is 0 and clock is lockstep",
                "determinism is not established: the served bridge reset and step draw no random number "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:526-527 and :564-569), but the pinned source gives the reset "
                "seed no effect and no repeat-run state-hash comparison exists (sim.lock.json records "
                "evidence_state contract_checked), so the contract publishes none rather than exact",
                "the upstream states no snapshot/restore method (searched "
                "panda_bimanual_assembly_env.py:29-677 and mujoco_gym_env.py:18-80); snapshot_restore true is the "
                "MuJoCo bridge's mj_getState/mj_setState codec "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:502-503 and :785-812), not an upstream task-layer feature",
                "the upstream environment file pins mujoco=3.4.0 (environment-dexjoco.yaml:11); sim.lock.json "
                "records mujoco==3.17.0 for the recorded container run, so the served engine version is not the "
                "one the upstream environment file declares",
                "the pinned clone states no validation against a physical Panda or Allegro (README.md:16-17 "
                "describes a simulation benchmark; environment-dexjoco.yaml:11 pins the simulator only), no "
                "physical device was compared, so F3 is not claimed",
                "no trajectory of this package was compared with a measured robot; sim.lock.json records "
                "contract_checked, not a measured-device comparison",
            ],
        },
    }
