"""OpenMHS driver for gh.shanpenghui/robomimicdeploy_g1: the Unitree G1 29-DOF MJCF scene (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's ``models[0]`` scene
(``g1_description/scene.xml``), which includes ``g1_29dof_rev_1_0.xml``, and the bridge derives the contract from the
model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; ``ctrl`` is written to ``data.ctrl`` and
``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` plus
``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``,
``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no e-stop path to a machine.  The model's motors
declare no ``ctrlrange`` (``g1_29dof_rev_1_0.xml:247-277``): the model states no per-actuator control
interval, so the bridge publishes ``action.ctrl`` as ``operator_required``: the endpoint refuses a step that sets
it (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it;
``site-limits.example.json`` is operator example data, not a bound of the model.  The driver declares no control limit of its own: the upstream application's ``tau_limit``
clip (``deploy_mujoco/config/mujoco.yaml:5-9``, ``deploy_mujoco/deploy_mujoco.py:86-87``) is a bound of that
joystick/policy loop, not of the MJCF model, and it is not presented here as a device bound.

The gate cannot install MuJoCo where it runs (there is no network and no pip), so ``backends["fake"]`` is this
package's stand-in ``mujoco`` module (fake.py).  It reads the scene and its include for the joint count, the actuator
count and the 0.002 s timestep, but its integration is a placeholder, not MuJoCo's physics; the class-level
``fidelity`` is that fake backend's F0 contract and its ``gaps`` say so.  A backend name that ``backends`` does not
list (``sim``) imports the real ``mujoco`` module and loads the same scene; its F1 contract is
``fidelity_by_backend["sim"]``.  ``sim.lock.json`` records the orchestrator's run of that backend; this worktree's
gate checks the fake backend only.  This package is model-authored and unreviewed.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

SCENE = "g1_description/scene.xml"
MODEL = "g1_description/g1_29dof_rev_1_0.xml"
README = "README.md"
SIM = "deploy_mujoco/deploy_mujoco.py"
CONFIG = "deploy_mujoco/config/mujoco.yaml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/shanpenghui/robomimicdeploy_g1/" + SCENE


class G1(MujocoDriver):
    device_id = "g1-29dof"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Unitree G1 29-DOF (MuJoCo simulation)"
    vendor, model = "Unitree Robotics", "G1 29-DOF (g1_29dof_rev_1_0)"
    tags = ["g1", "humanoid", "mujoco", "robot", "simulation", "unitree"]
    facts = [
        Fact("The default MuJoCo configuration runs the scene g1_description/scene.xml", source="upstream_code",
             ref=f"{CONFIG}:1"),
        Fact("The scene includes the robot model g1_29dof_rev_1_0.xml", source="upstream_code", ref=f"{SCENE}:1-2"),
        Fact("The robot model uses radians and resolves its meshes from meshes/", source="upstream_code",
             ref=f"{MODEL}:2"),
        Fact("The robot model sets the integration step to 0.002 s and the implicit integrator", source="upstream_code",
             ref=f"{MODEL}:10-11"),
        Fact("The robot model declares a free floating-base joint named floating_base_joint", source="upstream_code",
             ref=f"{MODEL}:54"),
        Fact("The floating base starts at the pelvis body pose (0 0 0.793)", source="upstream_code",
             ref=f"{MODEL}:52"),
        Fact("The actuator block has 29 motor elements, one for each actuated joint, and none states a ctrlrange",
             source="upstream_code", ref=f"{MODEL}:247-277"),
        Fact("The left hip pitch joint has range -2.5307 to 2.8798 rad and actuatorfrcrange -88 to 88",
             source="upstream_code", ref=f"{MODEL}:61"),
        Fact("The left ankle roll joint has range -0.2618 to 0.2618 rad and actuatorfrcrange -50 to 50",
             source="upstream_code", ref=f"{MODEL}:86"),
        Fact("The left wrist pitch joint has range -1.61443 to 1.61443 rad and actuatorfrcrange -5 to 5",
             source="upstream_code", ref=f"{MODEL}:182"),
        Fact("The simulation loop loads the scene with mujoco.MjModel.from_xml_path and creates the MjData",
             source="upstream_code", ref=f"{SIM}:33-34"),
        Fact("The simulation loop overrides the model timestep with cfg.simulation_dt", source="upstream_code",
             ref=f"{SIM}:35"),
        Fact("The configuration sets simulation_dt to 0.003 s and control_decimation to 7", source="upstream_code",
             ref=f"{CONFIG}:3-4"),
        Fact("The configuration's tau_limit array lists the per-actuator torque magnitudes: 88, 139 and 50 for the "
             "leg motors, 88, 50 and 50 for the waist, 25 for the shoulder and elbow motors and 5 for the wrist "
             "motors", source="upstream_code", ref=f"{CONFIG}:5-9"),
        Fact("The simulation loop clips the computed torque with np.clip(tau, -tau_limit, tau_limit) before writing "
             "it to d.ctrl", source="upstream_code", ref=f"{SIM}:86-87"),
        Fact("The simulation loop calls mujoco.mj_step once per iteration", source="upstream_code", ref=f"{SIM}:88"),
        Fact("The upstream simulation imports the mujoco library and the passive viewer", source="upstream_code",
             ref=f"{SIM}:8-9"),
        Fact("The model is a MuJoCo MJCF rigid-body scene: a worldbody with a free-floating pelvis body and "
             "collision geoms", source="upstream_code", ref=f"{MODEL}:51-57"),
        Fact("The upstream simulation loop paces itself to the model timestep with time.sleep after each step",
             source="upstream_code", ref=f"{SIM}:109-111"),
        Fact("The simulation loop treats qpos[7:] as the 29 joint positions and qvel[6:] as the 29 joint velocities, "
             "so the first seven qpos and six qvel values are the floating base", source="upstream_code",
             ref=f"{SIM}:85"),
        Fact("The simulation loop runs the FSM when sim_counter is a multiple of control_decimation",
             source="upstream_code", ref=f"{SIM}:89-90"),
        Fact("The README documents running the MuJoCo simulation with python deploy_mujoco/deploy_mujoco.py",
             source="vendor_doc", ref=f"{README}:62"),
        Fact("The README documents the LieDown start model with the override "
             "xml_path=g1_description/g1_29dof_LieDown.xml", source="vendor_doc", ref=f"{README}:94"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (the gate serves this backend).  ``fake.py`` is a pure-Python stand-in for the
    #: ``mujoco`` module: it parses the MJCF (``g1_29dof_rev_1_0.xml:10``) but its integrator is a placeholder, so
    #: the level is F0, not MuJoCo's F1 (MHS/sdk/docs/driver-authoring.md, the ``fidelity_by_backend`` paragraph).
    #: The real simulator's contract is ``fidelity_by_backend["sim"]`` and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (placeholder torque integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake is pure Python and introduces no randomness; cap.world.reset.v1 restores its parsed "
                     "model defaults and takes no seed parameter, so no seed selects a different state.  This is the "
                     "fake's own contract: it was not compared with MuJoCo, and the real simulator's contract is "
                     "fidelity_by_backend['sim']",
        },
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake never calls mujoco.mj_step (the real step is "
            "deploy_mujoco/deploy_mujoco.py:88); it adds a placeholder torque response and resolves no rigid body, "
            "contact, constraint, gravity, inertia, mesh, texture or sensor",
            "timestep_ms 2.0 copies the model's <option timestep=\"0.002\"/> (g1_description/g1_29dof_rev_1_0.xml:10); "
            "the fake parses that value and does not use the upstream loop's simulation_dt 0.003 s override "
            "(deploy_mujoco/deploy_mujoco.py:35, deploy_mujoco/config/mujoco.yaml:3) or its control_decimation 7 "
            "(deploy_mujoco/deploy_mujoco.py:89-90, deploy_mujoco/config/mujoco.yaml:4)",
            "no wall-clock pacing (realtime_factor 0): the fake advances time only inside a step and does not sleep, "
            "while the upstream loop sleeps to m.opt.timestep (deploy_mujoco/deploy_mujoco.py:109-111)",
            "the fake's free-base reset starts at the pelvis body pose (0 0 0.793) and identity quaternion "
            "(g1_description/g1_29dof_rev_1_0.xml:52); it does not run MuJoCo's qpos0 or forward kinematics, and its "
            "step does not clamp joints to their model ranges",
            "the model's motors declare no ctrlrange (g1_description/g1_29dof_rev_1_0.xml:247-277), so the bridge "
            "publishes action.ctrl operator_required: a step that sets it is refused until the site's "
            "site-limits.json bounds it, and site-limits.example.json is operator example data, not a model bound; "
            "the upstream loop's tau_limit clip (deploy_mujoco/config/mujoco.yaml:5-9, "
            "deploy_mujoco/deploy_mujoco.py:86-87) is an application bound, not this model's",
            "the fake was not compared with MuJoCo or with a physical G1; no physical device is modelled and F3 is "
            "not claimed",
        ],
    }
    #: The sim backend's own contract.  Because ``backends`` lists no ``sim`` entry, ``MujocoDriver.make_bridge``
    #: imports the real ``mujoco`` module and loads the same scene; ``sim.lock.json`` records the orchestrator's run.
    #: Every value below is what this driver really serves on that backend; where the served value comes from the
    #: SDK bridge rather than the pin, the comment and the matching gap say so.
    #: engine: the served ``MujocoBridge`` imports the installed ``mujoco`` library and loads the scene with
    #: ``MjModel.from_xml_path`` (MHS/sdk/src/mhs/bridge/mujoco.py:137-172), then steps it with ``mujoco.mj_step``
    #: (:564-568).  The upstream also loads the same scene with those calls
    #: (deploy_mujoco/deploy_mujoco.py:9, :33-34, :88), and ``g1_description/scene.xml:2`` includes the model named
    #: ``g1_29dof_rev_1_0`` (g1_description/g1_29dof_rev_1_0.xml:1).
    #: fidelity_level F1: the served MJCF is a rigid-body tree with a free base (g1_description/g1_29dof_rev_1_0.xml:
    #: 51-57) and active collision geoms (the pelvis at :57, the foot contact spheres at :88-91) over the scene's
    #: floor (g1_description/scene.xml:18-21), advanced by that step; contact and actuator fidelity beyond the model
    #: are gaps, not claims (MHS/spec/05-fidelity.md section 2.3).
    #: determinism none: the pinned source has no seed call and no determinism or replay claim.  The served bridge
    #: publishes determinism "none" for step and reset (MHS/sdk/src/mhs/bridge/mujoco.py:444-461); its reset
    #: (``mj_resetData`` + ``mj_forward``, :526-529) accepts a seed for the class contract and does not use it.  No
    #: same-seed or state-hash comparison of the real engine is supplied, so exact or seeded is not claimed.
    #: timestep_ms 2.0: the model sets ``<option timestep="0.002"/>`` (g1_description/g1_29dof_rev_1_0.xml:10), and
    #: the bridge reads ``model.opt.timestep`` from the loaded scene (MHS/sdk/src/mhs/bridge/mujoco.py:180-181);
    #: this driver loads the scene directly, so the upstream loop's simulation_dt 0.003 s override
    #: (deploy_mujoco/deploy_mujoco.py:35, deploy_mujoco/config/mujoco.yaml:3) is not part of this backend (see gaps).
    #: realtime_factor 0 and clock lockstep: the bridge steps only on a command and never sleeps
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the upstream loop sleeps to ``m.opt.timestep``
    #: (deploy_mujoco/deploy_mujoco.py:109-111) and is not run here.
    #: reset full and snapshot_restore true are what the MuJoCo bridge serves: the full model defaults with
    #: ``mj_resetData`` + ``mj_forward`` and tick zero (MHS/sdk/src/mhs/bridge/mujoco.py:526-529), and the
    #: ``mj_getState``/``mj_setState`` checkpoint (:608-618, :785-812), which sim.lock.json's mujoco 3.17.0 provides.
    #: The upstream states no reset or snapshot command; see gaps.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:g1_29dof_rev_1_0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned source has no seed call and states no determinism or replay claim: the upstream "
                         "loop builds MjModel and MjData (deploy_mujoco/deploy_mujoco.py:33-34) and calls "
                         "mujoco.mj_step (:88) with no seed.  The served reset restores the model defaults "
                         "(mj_resetData plus mj_forward) and accepts a seed for the class contract but does not use it "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529; MHS/sdk/src/mhs/driver/families.py:2100-2104), so "
                         "no seed selects or replays a trajectory, and no same-seed or state-hash comparison of the "
                         "real engine is supplied.  The bridge itself publishes determinism 'none' "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:444-461)",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics and contacts only: MuJoCo integrates the MJCF's rigid bodies, the free base "
                "and pelvis collision geom (g1_description/g1_29dof_rev_1_0.xml:51-57), the foot contact spheres "
                "(:88-91) and the scene floor (g1_description/scene.xml:18-21) with mujoco.mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-568); the served controls are the model's 29 direct motor "
                "torques (g1_description/g1_29dof_rev_1_0.xml:247-277), and the bridge publishes only the integration "
                "state (time, qpos, qvel, ctrl, tick; MHS/sdk/src/mhs/bridge/mujoco.py:475-508), not the model's "
                "gyro/accelerometer readings and their noise (g1_description/g1_29dof_rev_1_0.xml:279-284); no "
                "contact, actuator, sensor or noise model beyond the MJCF is claimed, so F2 is not claimed",
                "no physical G1 is modelled or compared: F3 is not claimed, and the MJCF's contact, friction, "
                "actuator and sensor parameters were not validated against a robot; the pinned source states no "
                "comparison, metric or validation record",
                "no control decimation or control period is served: the upstream deploy_mujoco application overrides "
                "the model timestep with simulation_dt 0.003 s (deploy_mujoco/deploy_mujoco.py:35; "
                "deploy_mujoco/config/mujoco.yaml:3) and runs its FSM every control_decimation 7 steps "
                "(deploy_mujoco/deploy_mujoco.py:89-90; deploy_mujoco/config/mujoco.yaml:4), a 21 ms control period; "
                "this driver loads the scene directly and each cap.world.step.v1 tick is one 0.002 s physics step "
                "(g1_description/g1_29dof_rev_1_0.xml:10), so that control period is not modelled",
                "no wall-clock pacing (realtime_factor 0): this backend is lockstep and advances time only inside "
                "cap.world.step.v1 through mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:546-570); the upstream loop "
                "instead sleeps to m.opt.timestep after each step (deploy_mujoco/deploy_mujoco.py:109-111).  The "
                "upstream states no measured simulation speed or step duration",
                "no seed control or determinism claim is stated: the pinned source has no seed or seeding code "
                "(searched deploy_mujoco/deploy_mujoco.py:1-118, deploy_mujoco/config/mujoco.yaml:1-9, "
                "g1_description/g1_29dof_rev_1_0.xml:1-312 and g1_description/scene.xml:1-21); the served reset "
                "accepts a seed for the class contract but mj_resetData/mj_forward does not use it "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:520-529), and the bridge itself publishes determinism 'none' "
                "(:444-461); no same-seed or state-hash comparison of the real engine is supplied, so exact or "
                "seeded determinism is not claimed",
                "the pinned source states no reset command or reset semantics: reset is the SDK bridge's "
                "mj_resetData + mj_forward with the tick count set to zero (MHS/sdk/src/mhs/bridge/mujoco.py:520-529), "
                "not an upstream behaviour; the reset input seed is accepted for the class contract and not used "
                "(MHS/sdk/src/mhs/driver/families.py:2100-2104)",
                "snapshot/restore is the SDK bridge's MuJoCo state codec, not an upstream feature: the pinned source "
                "states no snapshot or restore command; the bridge stores the declared world state and, with the "
                "integration-state API that sim.lock.json's mujoco 3.17.0 provides, restores mjSTATE_INTEGRATION with "
                "mj_getState/mj_setState (MHS/sdk/src/mhs/bridge/mujoco.py:608-618, :785-812), while its fallback "
                "basic profile restores only time/qpos/qvel/act/ctrl and is not exact physics (:18-24)",
                "the model's 29 motors declare no ctrlrange (g1_description/g1_29dof_rev_1_0.xml:247-277), so the "
                "bridge publishes action.ctrl operator_required (MHS/sdk/src/mhs/bridge/mujoco.py:234-268): a step "
                "that sets it is refused until the site's site-limits.json bounds it, and site-limits.example.json is "
                "operator example data, not a model bound; the joints' actuatorfrcrange values are joint force ranges, "
                "not the control range the bridge publishes; the upstream loop's tau_limit clip "
                "(deploy_mujoco/config/mujoco.yaml:5-9, deploy_mujoco/deploy_mujoco.py:86-87) is an application bound, "
                "not this model's",
                "no policy, joystick, viewer, rendering or FSM is served: the real simulator here is the bare MuJoCo "
                "model loaded from the MJCF, not the upstream deploy_mujoco joystick/policy application "
                "(deploy_mujoco/deploy_mujoco.py:1-118); the bridge publishes the integration world state only "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:475-508)",
            ],
        },
    }
