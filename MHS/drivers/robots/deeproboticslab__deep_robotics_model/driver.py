"""OpenMHS driver for gh.deeproboticslab/deep_robotics_model: the Lite3 quadruped MJCF as a MuJoCo world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary model, ``models[0]``
``Lite3/mjcf/Lite3.xml``, and the bridge derives the whole contract from the model it loads.  The step action is
``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (12 torque motors, three per leg); the
bridge writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves ``cap.world.reset.v1`` with ``mj_resetData``
and ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``,
``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): the upstream is a collection of robot description files, not a hardware SDK or a
control loop, and this package exposes only the Lite3 MJCF.  There is no hardware backend, no physical stop path and
no operator-required limit; the model file is the system of record for the control envelope.

MuJoCo is not installed where the acceptance gate runs (no network, no pip), so ``backends["fake"]`` is this
package's stand-in ``mujoco`` module (fake.py).  It parses the same MJCF for the integration step, the coordinate
counts and the per-actuator control ranges, but its integration is a placeholder, not MuJoCo's physics.  A backend
name that ``backends`` does not list (``sim``) imports the real ``mujoco`` library and loads the same file; that is
the real simulator this package models.

The two backends publish two contracts, because they are different implementations.  The class-level ``fidelity``
below is the FAKE backend's contract: F0, an analytic stand-in that never calls MuJoCo.  ``fidelity_by_backend["sim"]``
is the REAL simulator's contract: MuJoCo rigid-body dynamics (F1) on the same MJCF.  The fake's ``gaps`` say what the
stand-in leaves out and the sim's ``gaps`` say what the engine does not model and that no physical Lite3 was compared.
``reference.json`` is generated on the fake backend, so it publishes the class-level fake contract.

The model file is read from the read-only clone at the pinned commit (it is never copied into this package and never
imported).  Every Fact cites a line of the clone at commit 75824b516ecc8fa3f8f7ce5d6577e1e86d6b614f.  This package
is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "Lite3/mjcf/Lite3.xml"
MODEL_PATH = "../../../../robots/deeproboticslab/deep_robotics_model/" + MODEL
README = "README.md"


class Lite3(MujocoDriver):
    device_id = "lite3"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "Deep Robotics Lite3 (MuJoCo)"
    vendor, model = "Deep Robotics", "Lite3"
    tags = ["mujoco", "lite3", "deep-robotics", "quadruped", "robot", "simulation"]
    facts = [
        Fact("The repository holds 3D models for eight Deep Robotics robots (Lite3, M20, M20S, X30, M20_Piper, "
             "DR02 Pro, DR02 Standard and S10) in MJCF, URDF and, where available, USD formats",
             source="vendor_doc", ref=f"{README}:3"),
        Fact("The bundled models are low-resolution; high-resolution models are distributed separately",
             source="vendor_doc", ref=f"{README}:5"),
        Fact("The Lite3 model is an MJCF document whose root element is <mujoco model=\"Lite3\">",
             source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The model's compiler settings declare radian angles and autolimits",
             source="upstream_code", ref=f"{MODEL}:18-19"),
        Fact("The torso is a body at 0 0 1 m with childclass robot and a freejoint named floating_base",
             source="upstream_code", ref=f"{MODEL}:48-49"),
        Fact("The torso inertial has mass 5.6056 kg", source="upstream_code", ref=f"{MODEL}:51"),
        Fact("The front-left leg's HipX, HipY and Knee hinges have ranges -0.523 to 0.523, -2.67 to 0.314 and "
             "0.524 to 2.792 rad", source="upstream_code", ref=f"{MODEL}:55-65"),
        Fact("The other three legs declare the same three joint ranges, so the model has four legs with three "
             "hinge joints each", source="upstream_code", ref=f"{MODEL}:78-146"),
        Fact("The actuator section declares 12 motor actuators, three per leg, named <leg>_<joint>_ctrl",
             source="upstream_code", ref=f"{MODEL}:153-166"),
        Fact("Every Lite3 actuator has gear 1 and ctrlrange -30 to 30", source="upstream_code",
             ref=f"{MODEL}:154-165"),
        Fact("The model references STL meshes for the torso, hip, thigh and shank from its meshes directory",
             source="upstream_code", ref=f"{MODEL}:27-39"),
        Fact("The model excludes contacts between the torso and each hip and between each leg's adjacent bodies",
             source="upstream_code", ref=f"{MODEL}:168-185"),
        Fact("The model declares two track cameras, front_camera and side_camera", source="upstream_code",
             ref=f"{MODEL}:148-149"),
        Fact("The sensor section declares framepos, framequat, framelinvel, frameangvel, velocimeter, "
             "accelerometer and gyro sensors", source="upstream_code", ref=f"{MODEL}:187-195"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The FAKE backend's contract (the gate and ``reference.json`` serve this backend).  F0: ``fake.py`` is an
    #: analytic stand-in ``mujoco`` module, not MuJoCo, and its step is a placeholder acceleration, so it integrates
    #: none of the model's dynamics (MHS/spec/05-fidelity.md section 2.3).  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]``.
    fidelity = {
        "engine": "analytic:fake mujoco stand-in (no MuJoCo; placeholder joint acceleration)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            # fake.py: zeroes the state on reset, has no random element and takes no seed.  This is the stand-in's
            # determinism, not MuJoCo's.
            "notes": "The stand-in is a deterministic placeholder: the same ctrl sequence and tick count repeat "
                     "its state, reset zeroes qpos/qvel/ctrl and takes no seed, and no seed selects a different "
                     "state.  This says nothing about MuJoCo's determinism; the real simulator's contract is "
                     "fidelity_by_backend['sim'].",
        },
        # Placeholder: Lite3.xml states no <option timestep> (Lite3.xml:18-19 are its only compiler elements); the
        # real mujoco library's default is 0.002 s and the stand-in copies that number.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: fake.py never calls MuJoCo (the real step is mujoco.mj_step in the SDK's "
            "MHS/sdk/src/mhs/bridge/mujoco.py); it parses Lite3/mjcf/Lite3.xml for the 19 qpos and 18 dof "
            "coordinates and the 12 motor ctrlranges, then treats each control as a direct joint acceleration; "
            "it computes no inertias, contacts, friction, joint limits, gear or actuator dynamics, so no trajectory "
            "here is a MuJoCo result",
            "the MJCF states no <option timestep> (Lite3.xml:18-19 carry only compiler settings), so timestep_ms "
            "2.0 is a placeholder copied from MuJoCo's library default, not a value the model states",
            "the stand-in loads no STL mesh or texture: the torso, hip, thigh and shank meshes under "
            "Lite3/mjcf/meshes are not loaded and the contact exclusions of Lite3.xml:168-185 are not resolved",
            "the stand-in's reset zeroes qpos and starts from no model pose, not from the floating-base pose at "
            "Lite3.xml:48-49; the model declares no keyframe",
            "no wall-clock pacing: realtime_factor 0, ticks advance the stand-in's time by its placeholder step only",
            "no rendering, cameras or sensor publication: the front_camera and side_camera of Lite3.xml:148-149 "
            "and the seven sensors of Lite3.xml:187-195 are not exposed, only the bridge's time, qpos, qvel and "
            "ctrl state is served",
            "one package serves one device: the driver and fake use models[0], Lite3/mjcf/Lite3.xml; the clone's "
            "M20, M20S, M20_Piper, S10, X30 and two DR02 models are not served",
            "the bundled model is a low-resolution simulation asset: no physical Lite3 is modelled or controlled "
            "and nothing here was validated against the hardware",
            "the fake was not compared with the real MuJoCo simulator; this F0 contract is not the simulator's",
        ],
    }
    #: The REAL simulator's contract for the implicit ``sim`` backend: it imports the real ``mujoco`` library and
    #: loads the same ``Lite3/mjcf/Lite3.xml`` with MjModel.from_xml_path; the step is mujoco.mj_step and the reset
    #: is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:164-172, :526-527, :568).  Model evidence at
    #: the pinned commit: ``<mujoco model="Lite3">`` (Lite3.xml:1), compiler settings (:18-19), four legs with
    #: inertials and collision geoms (:45 and :48-146), 12 motor actuators with gear 1 and ctrlrange -30..30
    #: (:153-166), contact exclusions (:168-185), cameras (:148-149) and sensors (:187-195).
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the library that parses and steps the MJCF (<mujoco model="Lite3">, Lite3.xml:1); the
            # implicit sim backend leaves ``native`` None, so MujocoBridge imports mujoco
            # (MHS/sdk/src/mhs/driver/families.py:2152-2157) and calls mj_step on the loaded model (mujoco.py:568).
            "engine": "mujoco",
            # F1: rigid bodies and inertials with collision geoms (Lite3.xml:45 and :48-146), contact exclusions
            # (:168-185); direct motor torque (:153-166) is the only actuator model, the model declares seven
            # sensors (:187-195) that the bridge does not publish and no noise model, so F2 is not claimed
            # (MHS/spec/05-fidelity.md section 2.3).
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no determinism claim or seed control (Lite3.xml:1-196).  The SDK bridge itself
                # advertises determinism "none" (mujoco.py:444-460), and its reset restores the model defaults and
                # ignores the accepted seed (mujoco.py:526-529; families.py:2100-2104).  No same-seed replay
                # comparison is provided, so exact is not claimed.
                "kind": "none",
                "seed_control": "none",
                "notes": "The pinned source (Lite3.xml:1-196) states no determinism claim or seed control.  The "
                         "SDK MuJoCo bridge advertises determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-460) "
                         "and its reset restores the model defaults with mj_resetData/mj_forward and does not use "
                         "the accepted seed (mujoco.py:526-529; MHS/sdk/src/mhs/driver/families.py:2100-2104); no "
                         "same-seed replay comparison is provided, so no bit-identical trajectory is claimed.",
            },
            # The model states no <option timestep> (Lite3.xml:1-196 contains no <option>).  The bridge reads
            # model.opt.timestep from the loaded model (MHS/sdk/src/mhs/bridge/mujoco.py:178-181); sim.lock.json
            # resolves mujoco==3.17.0, whose library default is 0.002 s.  The clone does not state the number.
            "timestep_ms": 2.0,
            # The clone has no step loop or pacing; the SDK bridge calls mj_step as the caller requests ticks and
            # does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), so no wall-clock rate is modelled.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step (mujoco.py:546-570); the model declares
            # no clock.
            "clock": "lockstep",
            # The bridge's reset is mj_resetData + mj_forward (mujoco.py:526-527): the full model defaults
            # (time, qpos, qvel, ctrl, act), not a keyframe (Lite3.xml:1-196 declares none).
            "reset": "full",
            # The pinned mujoco (sim.lock.json resolves mujoco==3.17.0) provides mj_stateSize/mj_getState/mj_setState,
            # so the bridge's snapshot_exact path stores and restores mjSTATE_INTEGRATION (mujoco.py:608-618,
            # :785-812).  This is a bridge feature, not a model feature.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: MuJoCo integrates the bodies and inertials of Lite3.xml:48-146 "
                "and their collision geoms against the floor (:45), with the contact exclusions of :168-185; the "
                "collision geoms set contype 0 and conaffinity 1 (:12), so the robot's links do not collide with each "
                "other, and the only actuator model is a direct motor torque with gear 1 and ctrlrange -30 to 30 "
                "(:153-166); the model declares seven sensors (:187-195) that the bridge does not publish and no "
                "noise model, so F2 is not claimed",
                "the pinned source does not state a timestep: Lite3.xml:1-196 contains no <option> element (the only "
                "compiler elements are :18-19).  The served bridge reads model.opt.timestep from the loaded model "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:178-181), and sim.lock.json resolves mujoco==3.17.0, whose library "
                "default is 0.002 s; timestep_ms 2.0 is that engine default read at run time, not an upstream value",
                "no wall-clock pacing: the bridge steps synchronously when cap.world.step.v1 asks for ticks and "
                "does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-570), so realtime_factor is 0; the pinned "
                "source states no frame-skip or realtime constant (searched Lite3.xml:1-196) and the model declares "
                "no clock",
                "clock is lockstep and reset is full for the served bridge, not for the model: the model declares no "
                "clock and no keyframe (searched Lite3.xml:1-196), and reset calls mj_resetData + mj_forward to the "
                "model defaults (MHS/sdk/src/mhs/bridge/mujoco.py:526-527)",
                "the pinned source does not state a determinism claim or seed control (searched Lite3.xml:1-196): the "
                "SDK bridge advertises determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-460), its reset "
                "restores the model defaults with mj_resetData/mj_forward and does not use the accepted seed "
                "(mujoco.py:526-529; MHS/sdk/src/mhs/driver/families.py:2100-2104), and no same-seed replay "
                "comparison is provided",
                "snapshot_restore is the SDK bridge's mj_stateSize/mj_getState/mj_setState integration checkpoint "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:608-618 and :785-812), not a model feature: external callbacks, "
                "plugins, RNG and hardware fidelity are not covered",
                "no rendering, cameras or sensor publication: the two track cameras of Lite3.xml:148-149 and the "
                "seven sensors of Lite3.xml:187-195 are declared in the model, but the bridge publishes only the "
                "integration world state (time, qpos, qvel, ctrl, tick, timestep_ms, seed and native_checkpoint; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:488-508), not images or sensor readings",
                "one package serves one model: the clone's M20, M20S, M20_Piper, S10, X30 and two DR02 models are "
                "not served",
                "no physical Lite3 was modelled, controlled or compared: the bundled model is a low-resolution "
                "simulation asset (README.md:5), no hardware run exists and no validation record is claimed, so F3 "
                "is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator; its contract "
                "is the class-level fidelity",
            ],
        },
    }
