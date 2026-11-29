"""OpenMHS driver for gh.cai23sbp/go2_parkour_deploy: the Unitree GO2 MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's first model, ``core/go2/scene.xml``, which
includes the robot model ``core/go2/go2.xml`` and adds a floor plane (``scene.xml:2``, ``scene.xml:19-21``).  The
bridge derives the contract from the model it loads: ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``
with one ``ctrl`` element per actuator, each checked against the model's ``actuator_ctrlrange`` before it is written
to ``data.ctrl``, and then ``mj_step`` runs ``ticks`` times; ``cap.world.reset.v1`` restores the model defaults with
``mj_resetData`` + ``mj_forward``.  The published world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The upstream entry class ``mujoco_deploy.mujoco_env:MujocoEnv`` was confirmed at ``mujoco_deploy/mujoco_env.py:9``:
it loads the MJCF with ``mujoco.MjModel.from_xml_path`` (``mujoco_env.py:53-54``), resets with ``mj_resetData``
(``mujoco_env.py:71-72``) and advances with ``mj_step`` (``mujoco_env.py:93``).  This package does not import or run
that demo; it serves the same model through the SDK's MuJoCo bridge.  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit; the model file is the system of record
for the control envelope.

MuJoCo is not installed and cannot be installed where the acceptance gate runs (no network, no pip), so
``backends["fake"]`` is this package's stand-in ``mujoco`` module (``fake.py``).  It parses the same MJCF text with its
include expanded and takes the actuator count, the per-actuator control ranges, the joint dimensions and the option
time step from that tree, but its integration is a placeholder, not MuJoCo's physics; the class-level ``fidelity``
describes that F0 stand-in, while ``fidelity_by_backend["sim"]`` gives the real MuJoCo simulator its own F1
contract.  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco`` module and loads the
same file; that path was not run here.

The model files are read from the read-only upstream clone at the pinned commit; they are never copied into this
package and the clone is never imported.  Every Fact cites a line of that clone at
5f04c3b51dcef3629a9500aef16e247d756fcd61.  This package is model-authored and unreviewed: it is checked on the fake
backend only, and nothing here ran the MuJoCo engine or a physical GO2.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to the clone root.
MODEL = "core/go2/scene.xml"
#: The same file through the read-only clone below the repository root (never imported, never copied).
MODEL_PATH = "../../../../robots/cai23sbp/go2_parkour_deploy/" + MODEL


class Go2Parkour(MujocoDriver):
    device_id = "go2_parkour"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree GO2 parkour deployment (MuJoCo simulation)"
    vendor, model = "Unitree", "GO2"
    tags = ["unitree", "go2", "quadruped", "parkour", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The repository is a Unitree GO2 deployment trained with IsaacLab", source="vendor_doc",
             ref="README.md:3"),
        Fact("The repository supports deployment in a MuJoCo simulation and in the real world", source="vendor_doc",
             ref="README.md:5"),
        Fact("Real-world deployment code is still an unchecked TODO item", source="vendor_doc", ref="README.md:43"),
        Fact("The simulation entry point uses the 'lo' network interface to build a MujocoWrapper with "
             "core/go2/scene_parkour.xml", source="upstream_code", ref="core/deployment_player.py:21-22"),
        Fact("MujocoEnv loads the MJCF with mujoco.MjModel.from_xml_path and creates the data with mujoco.MjData",
             source="upstream_code", ref="mujoco_deploy/mujoco_env.py:53-54"),
        Fact("MujocoEnv.reset restores the model with mujoco.mj_resetData", source="upstream_code",
             ref="mujoco_deploy/mujoco_env.py:71-72"),
        Fact("MujocoEnv.step writes the action to data.ctrl and advances the model with mujoco.mj_step",
             source="upstream_code", ref="mujoco_deploy/mujoco_env.py:86-93"),
        Fact("The upstream sets model.opt.timestep from the environment configuration's sim.dt", source="upstream_code",
             ref="mujoco_deploy/mujoco_env.py:67"),
        Fact("The served scene core/go2/scene.xml includes the robot model go2.xml", source="upstream_code",
             ref="core/go2/scene.xml:1-2"),
        Fact("The parkour scene core/go2/scene_parkour.xml includes go2.xml and adds a height-field terrain from "
             "../terrain.png", source="upstream_code", ref="core/go2/scene_parkour.xml:1-16"),
        Fact("The go2 model compiles angles in radians and looks for meshes in the assets directory",
             source="upstream_code", ref="core/go2/go2.xml:2"),
        Fact("The go2 model option sets an elliptic cone and impratio 100 and states no timestep", source="upstream_code",
             ref="core/go2/go2.xml:4"),
        Fact("The go2 robot body starts at pos -7.5 0 0.5 and carries a free joint", source="upstream_code",
             ref="core/go2/go2.xml:64-70"),
        Fact("The go2 default class gives every motor a control range of -23.7 to 23.7", source="upstream_code",
             ref="core/go2/go2.xml:10"),
        Fact("The knee default class narrows the motor control range to -45.43 to 45.43", source="upstream_code",
             ref="core/go2/go2.xml:24"),
        Fact("The model declares twelve motor actuators, one for each hip, thigh and calf joint of the four legs",
             source="upstream_code", ref="core/go2/go2.xml:224-237"),
        Fact("The model declares twelve named hinge joints, three on each leg", source="upstream_code",
             ref="core/go2/go2.xml:84-208"),
        Fact("The model has a home keyframe with a 19-value qpos and a 12-value ctrl", source="upstream_code",
             ref="core/go2/go2.xml:288-289"),
        Fact("The model declares joint position, joint velocity, actuator force, IMU orientation, gyro and "
             "accelerometer sensors", source="upstream_code", ref="core/go2/go2.xml:239-285"),
        Fact("The flat scene adds a ground plane and a directional light", source="upstream_code",
             ref="core/go2/scene.xml:19-21"),
        Fact("The parkour terrain is a 200 by 50 height field of size 8.0 2.0 0.3 0.001", source="upstream_code",
             ref="core/go2/scene_parkour.xml:13-16"),
    ]
    safe_state = ("the simulation is held: after an e-stop the runtime refuses every step and reset until "
                  "mhs.safety.reset clears the latch, and the model data stays readable")
    #: The fidelity contract of the FAKE backend, which is what the gate and the generated reference serve (spec
    #: 05-fidelity section 2).  ``fake.py`` is this package's stand-in for the ``mujoco`` module, not MuJoCo: it
    #: parses the MJCF for the model shape and control ranges and integrates a placeholder joint motion, so its level
    #: is F0 (driver-authoring.md, "Choosing the shape").  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit this engine or these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in for the mujoco module, placeholder joint-velocity integration)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "fake.py draws no random number and the bridge reset restores the stand-in defaults with "
                     "mj_resetData, so the same reset state and ctrl sequence repeat the stand-in's placeholder "
                     "motion exactly. That repeatability is the stand-in's, not a MuJoCo trajectory: the fake takes "
                     "no seed and no seed selects a different one.",
        },
        # fake.py `_TIMESTEP_DEFAULT`: a placeholder copy of MuJoCo's library default (2 ms), used because
        # core/go2/go2.xml:4 states no option timestep. The value is the stand-in's, not a line of the clone.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # The bridge offers snapshots on every backend; on the stand-in they use its basic profile (no
        # mj_getState/mj_setState/mj_stateSize, see fake.py), not MuJoCo's full integration state.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses "
            "core/go2/scene.xml with its go2.xml include and takes the twelve actuator control ranges, the joint "
            "dimensions and the option time step from the tree, then turns each ctrl into a placeholder joint "
            "velocity; it computes no inertia, torque, contact, friction, actuator, sensor or noise dynamics, so no "
            "trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture and resolves no contact: the scene's floor "
            "(core/go2/scene.xml:19-21) and the Go2's collision geoms (core/go2/go2.xml:76-78) are not simulated "
            "physically, and the robot cannot stand or walk in the fake",
            "the model states no option timestep (core/go2/go2.xml:4); the stand-in uses a placeholder library "
            "default of 2 ms (fake.py `_TIMESTEP_DEFAULT`) and the bridge publishes that stand-in value, not a line "
            "of the clone",
            "the stand-in does not apply the model's gear, gain, bias, damping, friction, armature, joint range or "
            "force limits (core/go2/go2.xml:8-10), and it treats a motor actuator as a direct joint-velocity target",
            "snapshot and restore are the bridge's basic checkpoint profile: time, qpos, qvel, ctrl and actuator "
            "activation are restored because the stand-in has no mj_getState, mj_setState or mj_stateSize; MuJoCo's "
            "full integration state, warm-start and derived quantities are not preserved",
            "no wall-clock pacing: realtime_factor 0; ticks advance simulated time by the stand-in's placeholder "
            "2 ms step only",
            "MuJoCo itself was not importable where the gate ran, so the stand-in was not compared with the real "
            "engine",
            "the served model is the card's models[0], core/go2/scene.xml; the upstream sim2sim entry point loads "
            "core/go2/scene_parkour.xml (core/deployment_player.py:21-22) with the height-field terrain, which this "
            "package does not serve",
            "the upstream policy, observation history, joystick command and camera, depth and contact sensors "
            "(mujoco_deploy/mujoco_wrapper.py:43-46, :137-183, core/deployment_player.py:24-34) are not part of "
            "this driver, which exposes only the bridge's time, qpos, qvel and ctrl state",
            "no physical GO2 is modelled and nothing was validated against the hardware",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves
    #: ``native`` None, so ``MujocoBridge`` imports the pinned ``mujoco`` library and steps the same model with
    #: ``mujoco.mj_step`` (``mujoco_deploy/mujoco_env.py:93``).  Every value cites the upstream line that states it;
    #: where the clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: the served model is the MJCF scene core/go2/scene.xml (core/go2/scene.xml:1); the SDK
            # MujocoBridge imports the real mujoco module and loads it, as the upstream does
            # (mujoco_deploy/mujoco_env.py:1, :53), and advances it with mujoco.mj_step (:93).
            "engine": "mujoco",
            # F1: MuJoCo integrates a rigid-body MJCF with contacts. The served scene has a floor
            # (core/go2/scene.xml:19-21) and the go2 model declares collision geoms (core/go2/go2.xml:76-78); the
            # SDK bridge writes data.ctrl and calls mj_step, and the upstream does the same
            # (mujoco_deploy/mujoco_env.py:86-93). The model's sensors and sensor noise are not exposed by the
            # bridge, so no actuator, sensor or noise model beyond the model file is claimed and F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The clone contains no seed call in the simulation path; reset calls mj_resetData
                # (mujoco_deploy/mujoco_env.py:71-74) and step calls mj_step (:86-93). The model declares sensor noise
                # (core/go2/go2.xml:266-277), but the bridge does not expose sensordata; its reset accepts a seed and
                # does not use it, so no seed selects or replays a trajectory.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no seed control and no determinism claim for this simulation: its reset "
                         "calls mj_resetData (mujoco_deploy/mujoco_env.py:71-74) and its step calls mj_step (:86-93) "
                         "without a seed or a Python random draw. The model's sensor noise (core/go2/go2.xml:266-277) "
                         "affects only sensordata, which the bridge does not expose. The served reset accepts a seed "
                         "for the class contract but restores the model defaults with mj_resetData and does not use "
                         "it, so no seed reproduces or selects a trajectory. MuJoCo repeats a run from one state only "
                         "for a fixed build, model and options, which this clone does not state.",
            },
            # The upstream sets model.opt.timestep from env_cfg.sim.dt (mujoco_deploy/mujoco_env.py:67), but that
            # value is loaded from an external params directory (scripts/go2_deploy.py:15-17) that the clone does
            # not contain. core/go2/go2.xml:4 states no timestep, so the served scene compiles MuJoCo's library
            # default 0.002 s; 2.0 ms is that default, not a line of the clone (see gaps).
            "timestep_ms": 2.0,
            # The upstream MujocoEnv.step sleeps until model.opt.timestep has elapsed
            # (mujoco_deploy/mujoco_env.py:90-95), but the SDK MuJoCo bridge this backend serves does not sleep:
            # simulated seconds per wall-clock second are not modelled (0). See gaps.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step; the upstream viewer loop is not served.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward: the full model defaults (qpos, qvel, ctrl, time), not
            # the nominal pose/velocity that MujocoEnv.reset writes (mujoco_deploy/mujoco_env.py:71-74), not the
            # wrapper's 100 zero steps and stand-up sequence (mujoco_deploy/mujoco_wrapper.py:125-135) and not the
            # model's home keyframe (core/go2/go2.xml:288-289).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_getState/mj_setState/mj_stateSize,
            # so the bridge restores mjSTATE_INTEGRATION. The clone states nothing about snapshots.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: MuJoCo integrates the MJCF and its contacts "
                "(mujoco_deploy/mujoco_env.py:93; core/go2/scene.xml:19-21; core/go2/go2.xml:76-78). The upstream "
                "PD effort computation and effort clipping (mujoco_deploy/mujoco_wrapper.py:225-242) are not part of "
                "this driver, which serves raw action.ctrl. The model declares joint, actuator-force and IMU sensors "
                "(core/go2/go2.xml:239-285), including sensor noise (core/go2/go2.xml:266-277), and the upstream adds "
                "camera, depth and contact sensors (mujoco_deploy/mujoco_wrapper.py:48-75); the bridge exposes no "
                "sensordata and this contract claims no actuator, sensor or noise model beyond the model file, so F2 "
                "is not claimed",
                "the clone states no numeric physics timestep: the upstream assigns model.opt.timestep from "
                "env_cfg.sim.dt (mujoco_deploy/mujoco_env.py:67), but that configuration is loaded from a logs path "
                "outside the clone (scripts/go2_deploy.py:15-17) and core/go2/go2.xml:4 states no timestep. The "
                "declared 2.0 ms is MuJoCo's library default used by the served scene, not an upstream value",
                "the upstream frame skip is not stated in the clone: MujocoWrapper.step runs the environment "
                "decimation times per control step (mujoco_deploy/mujoco_wrapper.py:32 and :272), and neither sim.dt "
                "nor decimation has a numeric value in the clone. This driver advances one mj_step per "
                "cap.world.step.v1 tick, so a served tick is one physics step, not the upstream control step that "
                "runs decimation environment steps",
                "no wall-clock pacing in the served backend: the upstream MujocoEnv.step sleeps until "
                "model.opt.timestep has elapsed (mujoco_deploy/mujoco_env.py:90-95), but the SDK MuJoCo bridge does "
                "not sleep, so realtime_factor 0 and clock lockstep describe the served backend",
                "the clone states no seed control or determinism claim: the served reset restores the model "
                "defaults with mj_resetData/mj_forward, not the nominal joint pose and velocity of "
                "MujocoEnv.reset (mujoco_deploy/mujoco_env.py:71-74), the wrapper's 100 zero steps and stand-up "
                "sequence (mujoco_deploy/mujoco_wrapper.py:125-135) or the model's home keyframe "
                "(core/go2/go2.xml:288-289), and takes no seed that changes a trajectory",
                "snapshot/restore is the SDK bridge's MuJoCo integration-state codec, not a model or upstream "
                "feature; it does not certify callbacks, plugins, RNG or hardware fidelity",
                "the served model is the card's models[0], core/go2/scene.xml; the upstream sim2sim entry point "
                "loads core/go2/scene_parkour.xml (core/deployment_player.py:21-22) with the height-field terrain "
                "(core/go2/scene_parkour.xml:13-24), which this package does not serve",
                "the upstream policy, observation history, joystick command, action delay and clipping, and camera, "
                "depth and contact sensors (mujoco_deploy/mujoco_wrapper.py:48-75, :137-183, :244-282; "
                "core/deployment_player.py:24-28) are not part of this driver, which exposes only the bridge's "
                "world state (time_ms, qpos, qvel, ctrl, tick, timestep_ms, seed and native_checkpoint)",
                "no physical GO2 is modelled and nothing was validated against the hardware",
            ],
        },
    }
