"""OpenMHS driver for gh.kscalelabs/kbot: the K-Bot V2 feet MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's first model,
``ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf``, and the bridge derives the contract from the model it
loads.  The scene includes ``robot.mjcf``, which carries the floating base, the arm and leg joints and the 20 motor
actuators.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; each ``ctrl`` element is checked against
the model's ``actuator_ctrlrange`` before it is written to ``data.ctrl``, then ``mj_step`` runs ``ticks`` times.
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): the upstream is a MuJoCo training stack for a humanoid robot, not a hardware
interface, and this package exposes only the MJCF model.  There is no hardware backend, no e-stop path to a machine
and no operator-required limit; the model file is the system of record for the control envelope.

MuJoCo is not installed and cannot be installed where the acceptance gate runs (no network, no pip), so
``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py).  It parses the same MJCF text with its
includes expanded and takes the actuator count, the per-actuator control ranges and the joint dimensions from that
tree, but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that stand-in's
own F0 contract and its ``gaps`` list every difference.  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same file; its own complete contract is
``fidelity_by_backend["sim"]`` (F1, the pinned ``mujoco==3.17.0`` of ``sim.lock.json`` stepping the scene with
``mujoco.mj_step``); each value cites the line that establishes it (the clone or its pinned submodule for model
facts, the SDK MuJoCo bridge for bridge-owned behaviour, and ``sim.lock.json`` for the engine version).
``sim.lock.json`` records a sim-backend run on linux/arm64 and resolves ``mujoco==3.17.0``.

The model files are read from the read-only upstream clone at the pinned commit (they are never copied into this
package and never imported).  The card's model files are inside the ``ksim-kbot`` git submodule, which the pinned
superproject commit records as a gitlink; G4 reads that submodule at the gitlink commit, so the fidelity comments
cite its model lines.  The facts list still cites the superproject files only.  This package is model-authored and
unreviewed: it is checked on the fake backend only, and nothing here ran the MuJoCo engine or a physical K-Bot.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/kscalelabs/kbot/" + MODEL


class Kbot(MujocoDriver):
    device_id = "kbot-v2"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "K-Bot V2 feet (MuJoCo simulation)"
    vendor, model = "K-Scale Labs", "K-Bot V2 (kbot-v2-feet)"
    tags = ["humanoid", "k-scale", "kbot", "mujoco", "robot", "simulation"]
    facts = [
        Fact("K-Bot is an open-source humanoid robot from K-Scale Labs", source="vendor_doc", ref="README.md:3"),
        Fact("The project is in public alpha and the README warns that breaking changes are expected",
             source="vendor_doc", ref="README.md:15"),
        Fact("The repository tracks ksim-kbot as a git submodule at path ksim-kbot with URL "
             "git@github.com:kscalelabs/ksim-kbot.git", source="upstream_code", ref=".gitmodules:5-8"),
        Fact("The mechanical design notes say the hands can be swapped through a lens mount interface and use the "
             "same 48 volt power and CAN bus lines as the arm actuators", source="vendor_doc",
             ref="mechanical/README.md:11"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it
    #: parses the served scene and its robot.mjcf include for the actuator count, the control ranges and the joint
    #: dimensions, then moves each actuated hinge by a placeholder velocity and integrates no rigid-body dynamics.
    #: The real simulator's own complete contract is ``fidelity_by_backend["sim"]`` below; it inherits neither this
    #: engine nor these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder joint integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in repeats the same placeholder update for the same reset and ctrl sequence: "
                     "fake.py draws no random numbers, mj_resetData zeroes qpos, qvel, ctrl and time, and mj_step "
                     "sets each actuated hinge's velocity from ctrl with fixed arithmetic. The bridge's reset seed "
                     "is not used; that repeatability is the placeholder's, not MuJoCo's mj_step.",
        },
        # fake.py `_TIMESTEP_S`: a placeholder copy of MuJoCo's library default (2 ms), used because the served
        # scene and its robot.mjcf include set no <option timestep> (ksim-kbot/ksim_kbot/kscale-assets/
        # kbot-v2-feet/scene.mjcf:1-23 and .../robot.mjcf:1-226; neither has an <option> element).
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. Its mj_step "
            "sets each actuated hinge's velocity to ctrl * 0.05 (a placeholder coefficient) and integrates qpos at "
            "the model step; it models no inertia, gravity, force, torque, contact, equality, tendon, friction or "
            "actuator dynamics, so no trajectory here is a MuJoCo result",
            "the stand-in parses the served scene.mjcf and its robot.mjcf include for the actuator count, the "
            "per-actuator ctrlrange, the joint dimensions and the default classes only; it loads no mesh, texture or "
            "heightfield, resolves no contact or friction, and does not apply the model's motor armature, "
            "frictionloss, actuatorfrcrange or the 7 sensor definitions and their noise "
            "(ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/robot.mjcf:5-24, :189-225; "
            "ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf:17, :21)",
            "timestep_ms 2.0 is the stand-in's placeholder copy of MuJoCo's library default (fake.py "
            "_TIMESTEP_S); the served scene and its robot.mjcf include set no <option timestep> "
            "(ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf:1-23; "
            "ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/robot.mjcf:1-226), so no upstream line states the "
            "value, and the fake does not reproduce the upstream 20 ms control period "
            "(ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/metadata.json:104; "
            "ksim-kbot/ksim_kbot/standing/standing.py:639-640)",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge's snapshot uses its basic "
            "checkpoint profile (time, qpos, qvel, ctrl and actuator activation), not MuJoCo's full integration "
            "state",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the placeholder 2 ms step only",
            "the upstream training environment (KSim/MJX) is not exposed: its random resets "
            "(ksim-kbot/ksim_kbot/standing/standing.py:333-375; ksim-kbot/ksim_kbot/common.py:106-117) and "
            "rng-seeded action sampling (ksim-kbot/ksim_kbot/standing/standing.py:589) remain upstream, and the "
            "fake serves only the raw cap.world.step.v1/cap.world.reset.v1 contract",
            "MuJoCo itself was not importable where the fake gate runs, so the stand-in was not compared with the "
            "real engine or with the sim-backend run recorded in sim.lock.json",
            "no physical K-Bot is modelled and nothing was validated against the K-Scale hardware: F3 is not "
            "claimed",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``backends`` does not name ``sim``, so the SDK MuJoCo bridge imports the pinned real ``mujoco``
    #: library and loads the same scene with ``mujoco.mj_step``.  Each value cites the line that establishes it (the
    #: clone or its pinned submodule for model facts, the SDK MuJoCo bridge for bridge-owned behaviour, and
    #: ``sim.lock.json`` for the engine version); where the clone states nothing, the gaps say so rather than
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The upstream imports mujoco (ksim-kbot/ksim_kbot/standing/standing.py:14) and loads a scene.mjcf from
            # its configured asset directory with mujoco.MjModel.from_xml_path
            # (ksim-kbot/ksim_kbot/standing/standing.py:252-254; the default path at :186-188 is the sibling
            # kbot-v2-lw-feet scene).  KSim owns the training step and imports MJX
            # (mujoco.mjx at ksim-kbot/ksim_kbot/standing/standing.py:18); this package's sim backend loads the
            # served scene with MjModel.from_xml_path and runs the C mujoco library's mj_step through the SDK
            # bridge instead (MHS/sdk/src/mhs/bridge/mujoco.py:164, :568), which the gaps state.
            "engine": "mujoco",
            # F1: the MJCF is a rigid-body model with 20 motor actuators
            # (ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/robot.mjcf:189-210), collision boxes meeting the
            # scene heightfield floor (robot.mjcf:145, :171, :212-215; scene.mjcf:17, :21) and an implicit free
            # joint (robot.mjcf:70).  The model declares 7 sensors, three with a noise attribute
            # (robot.mjcf:217-225), but the bridge's observation is time/qpos/qvel and it serves no sensor or
            # noise output, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no determinism claim for the raw scene.  The training task constructs KSim
                # reset components (ksim-kbot/ksim_kbot/standing/standing.py:333-338; the fixed
                # ResetDefaultJointPosition is common.py:104-117) and samples actions with seed=rng
                # (standing.py:589), but that environment is not served; the served reset is mj_resetData +
                # mj_forward and does not use the seed.  The SDK MuJoCo bridge publishes determinism none for its
                # step and reset because a state API does not establish callback, plugin or RNG determinism
                # (MHS/sdk/src/mhs/bridge/mujoco.py:444-460).
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim for the raw scene this package serves. The "
                         "training task constructs KSim reset components (ksim.RandomBaseVelocityXYReset, "
                         "ksim.RandomJointPositionReset and ksim.RandomJointVelocityReset at "
                         "ksim-kbot/ksim_kbot/standing/standing.py:333-338, next to the fixed "
                         "ResetDefaultJointPosition at ksim-kbot/ksim_kbot/common.py:104-117) and samples actions "
                         "with seed=rng (ksim-kbot/ksim_kbot/standing/standing.py:589), but that environment is not "
                         "served: cap.world.reset.v1 accepts a seed for the class contract and restores the model "
                         "defaults with mj_resetData (MHS/sdk/src/mhs/bridge/mujoco.py:526-529), so the seed is not "
                         "used and no seed replays an upstream training trajectory. The SDK MuJoCo bridge publishes "
                         "determinism none for its step and reset (MHS/sdk/src/mhs/bridge/mujoco.py:444-460) "
                         "because a state API does not establish callback, plugin or RNG determinism.",
            },
            # The served scene and its robot.mjcf include set no <option timestep>
            # (ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf:1-23; .../robot.mjcf:1-226), so the
            # pinned source states no timestep for this model.  The SDK bridge reads model.opt.timestep from the
            # loaded model (MHS/sdk/src/mhs/bridge/mujoco.py:178-181); sim.lock.json resolves mujoco==3.17.0,
            # whose library default is 0.002 s, and the gap says the pinned source does not state the number.  The
            # upstream training config states dt=0.002 (ksim-kbot/ksim_kbot/standing/standing.py:639) and assigns
            # it (:256) for the sibling lw-feet default, but that assignment is not applied to the served scene.
            "timestep_ms": 2.0,
            # The clone states no wall-clock pacing or step loop for the raw scene; the SDK bridge calls mj_step
            # as the caller requests ticks and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), so
            # realtime_factor 0 and clock lockstep are the served deployment (MHS-005 section 2.1 names lockstep
            # for the MuJoCo family).
            "realtime_factor": 0,
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the full
            # model defaults, not a keyframe (the model declares none; robot.mjcf:1-226).  The upstream training
            # reset components (ksim-kbot/ksim_kbot/standing/standing.py:333-375) are not reproduced (gap).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState/
            # mj_stateSize, so the bridge's snapshot_exact path restores mjSTATE_INTEGRATION
            # (MHS/sdk/src/mhs/bridge/mujoco.py:608-618, :785-812).  The model states nothing about snapshots
            # (robot.mjcf:1-226; scene.mjcf:1-23).
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts is MuJoCo's: the model has 20 motor actuators "
                "(ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/robot.mjcf:189-210), collision boxes on both feet "
                "meeting the scene's heightfield floor (robot.mjcf:145, :171, :212-215; scene.mjcf:17, :21) and 7 "
                "sensors, three with a noise attribute (robot.mjcf:217-225). The bridge's observation is "
                "time/qpos/qvel and it serves no sensor or noise output, so sensor and noise fidelity are not "
                "claimed and F2 is not claimed",
                "engine is the C mujoco library: the upstream loads a scene.mjcf with "
                "mujoco.MjModel.from_xml_path (ksim-kbot/ksim_kbot/standing/standing.py:252-254) and imports MJX "
                "for its KSim training step (mujoco.mjx at ksim-kbot/ksim_kbot/standing/standing.py:18), and it "
                "overrides the model options (timestep, iterations 6, ls_iterations 6, disableflags EULERDAMP, "
                "solver CG; ksim-kbot/ksim_kbot/standing/standing.py:256-260). This package's sim backend uses the "
                "raw model's MuJoCo defaults and C mujoco.mj_step through the SDK bridge "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:164, :568), so no trajectory here is an MJX or KSim training "
                "trajectory",
                "the pinned source does not state a timestep for the served scene: its scene.mjcf and robot.mjcf "
                "include set no <option timestep> (ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf:1-23; "
                ".../robot.mjcf:1-226). The served bridge reads model.opt.timestep from the loaded model "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:178-181), and sim.lock.json resolves mujoco==3.17.0, whose "
                "library default is 0.002 s; timestep_ms 2.0 is that engine default read at run time, not an "
                "upstream value. The upstream training config states dt=0.002 s "
                "(ksim-kbot/ksim_kbot/standing/standing.py:639) for its default robot_urdf_path, the sibling "
                "kbot-v2-lw-feet scene (:186-188), and assigns it to mj_model.opt.timestep "
                "(ksim-kbot/ksim_kbot/standing/standing.py:256), but that assignment is not applied to the served "
                "scene",
                "upstream control is 50 Hz: the asset metadata states control_frequency 50 "
                "(ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/metadata.json:104) and the training config uses "
                "ctrl_dt=0.02 s (ksim-kbot/ksim_kbot/standing/standing.py:640) against dt=0.002 s (:639), a 10:1 "
                "frame skip. This driver's step applies the input ctrl at every mj_step tick and implements no "
                "control decimation (MHS/sdk/src/mhs/bridge/mujoco.py:561-569), so its control period is 2 ms, not "
                "the upstream 20 ms",
                "determinism is not claimed: the clone states none for the raw scene, and the training task "
                "constructs KSim reset components (ksim.RandomBaseVelocityXYReset, ksim.RandomJointPositionReset "
                "and ksim.RandomJointVelocityReset at ksim-kbot/ksim_kbot/standing/standing.py:333-338, next to the "
                "fixed ResetDefaultJointPosition at ksim-kbot/ksim_kbot/common.py:104-117) while sampling actions "
                "with seed=rng (ksim-kbot/ksim_kbot/standing/standing.py:589). That environment is not served: the "
                "served reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-529) and the reset "
                "seed input is accepted for the class contract but not used "
                "(MHS/sdk/src/mhs/driver/families.py:2100-2104), so no seed replays an upstream training "
                "trajectory. The SDK bridge publishes determinism none for its step and reset "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:444-460) because a state API does not establish callback, "
                "plugin or RNG determinism",
                "reset is full for the served model (mj_resetData + mj_forward; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:526-527): the clone has no raw-scene reset step and the model "
                "declares no keyframe (robot.mjcf:1-226). It does not reproduce the upstream training reset "
                "components (ksim-kbot/ksim_kbot/standing/standing.py:333-375) or the deployment reset that posts a "
                "pose to KOS (ksim-kbot/ksim_kbot/deploy/sim.py:137-145)",
                "snapshot_restore is the SDK MuJoCo bridge's integration-state codec (mjSTATE_INTEGRATION via "
                "mj_getState/mj_setState; MHS/sdk/src/mhs/bridge/mujoco.py:608-618, :785-812; sim.lock.json "
                "resolves mujoco==3.17.0). The model and the clone state nothing about snapshots, and the codec "
                "does not certify external callbacks, plugins, RNG or hardware fidelity",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep are the served deployment; the clone "
                "states no realtime factor or step loop for the raw scene, and the SDK bridge calls mj_step as the "
                "caller requests ticks and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570)",
                "contact, friction, inertia, armature and actuator parameters are those of the model file: the "
                "collision classes and their condim/friction (ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/"
                "robot.mjcf:5-24), the foot collision boxes (:145, :171), body inertials (:73, :143, :169), joint "
                "armature/frictionloss/actuatorfrcrange and the 20 motor ctrlranges (:5-24, :189-210), the two "
                "foot-floor contact pairs (:212-215) and the heightfield floor (scene.mjcf:17, :21); they were not "
                "compared with a physical K-Bot, so F3 is not claimed",
                "the engine version recorded in sim.lock.json is the resolved mujoco==3.17.0, outside the clone; "
                "the clone's requirements.txt states only ksim (ksim-kbot/ksim_kbot/requirements.txt:3), and the "
                "upstream imports mujoco (ksim-kbot/ksim_kbot/standing/standing.py:14) without a pinned version. "
                "KSim's own dependency set is not in the pinned clone",
                "the fake backend is the separate F0 stand-in (fake.py) and was not compared with this simulator",
            ],
        },
    }
