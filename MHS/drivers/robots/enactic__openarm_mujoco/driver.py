"""OpenMHS driver for gh.enactic/openarm_mujoco: the OpenArm v1 bimanual MJCF scene as a simulated MuJoCo world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary scene, ``v1/scene.xml``, which
includes the two-arm model ``v1/openarm_bimanual.xml``.  The bridge loads the scene with the MuJoCo engine, derives
``cap.world.step.v1``'s ``action.ctrl`` from the model's ``actuator_ctrlrange`` (16 position actuators: seven arm
joints and one finger per arm), writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves
``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state
(``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical OpenArm is driven.  The scene and its
includes are read from the read-only clone at the pinned commit and are not copied into this package.  MuJoCo is not
installed where the acceptance gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py), which reads the model shape from the same scene but integrates a placeholder motion instead of the
engine's physics.  The class-level ``fidelity`` is therefore the fake backend's F0 contract; the real simulator's
contract is ``fidelity_by_backend["sim"]`` (F1, the real MuJoCo engine the SDK bridge loads for the sim backend).

Every Fact cites a line of the clone at commit 0e050bb5d3472b75c6bfa00b310a77c7c2c5be79.  This package is
model-authored and unreviewed: the acceptance gate checks the fake backend only; a separate run of the sim backend is
recorded in sim.lock.json, and nothing in this package edit was run against a physical arm.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

SCENE = "v1/scene.xml"
ROBOT = "v1/openarm_bimanual.xml"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/enactic/openarm_mujoco/" + SCENE


class OpenArm(MujocoDriver):
    device_id = "openarm-bimanual"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "OpenArm v1 bimanual scene (MuJoCo)"
    vendor, model = "Enactic, Inc.", "OpenArm v1 bimanual MJCF"
    tags = ["mujoco", "openarm", "bimanual", "robot arm", "manipulation", "simulation"]
    facts = [
        Fact("The repository holds MJCF description files for OpenArm v2, Cell, v1 and v0.3 simulation in MuJoCo",
             source="vendor_doc", ref="README.md:1-4"),
        Fact("The README's v1 bimanual launch command opens v1/scene.xml with the home keyframe", source="vendor_doc",
             ref="README.md:64"),
        Fact("The v1 scene is the MJCF model 'openarm_bimanual scene' and includes openarm_bimanual.xml from the same "
             "directory", source="upstream_code", ref=f"{SCENE}:17-18"),
        Fact("The included bimanual model sets the integration step to 0.001 s and the implicitfast integrator",
             source="upstream_code", ref=f"{ROBOT}:19"),
        Fact("The actuator section declares 16 position actuators: eight per arm (seven arm joints and one finger)",
             source="upstream_code", ref=f"{ROBOT}:547-563"),
        Fact("The left arm control ranges are joint1 -3.490659 to 1.396263 rad, joint2 -3.3161253267948965 to "
             "0.17453267320510335, joint3 -1.570796 to 1.570796, joint4 0 to 2.443461, joint5 -1.570796 to "
             "1.570796, joint6 -0.785398 to 0.785398 and joint7 -1.570796 to 1.570796", source="upstream_code",
             ref=f"{ROBOT}:548-554"),
        Fact("The right arm control ranges are joint1 -1.396263 to 3.490659 rad, joint2 -0.17453267320510335 to "
             "3.3161253267948965, joint3 -1.570796 to 1.570796, joint4 0 to 2.443461, joint5 -1.570796 to "
             "1.570796, joint6 -0.785398 to 0.785398 and joint7 -1.570796 to 1.570796", source="upstream_code",
             ref=f"{ROBOT}:556-562"),
        Fact("The motor_finger default class gives the finger position actuators the control range -0.005 to 0.044 m",
             source="upstream_code", ref=f"{ROBOT}:41-45"),
        Fact("The left arm's first joint is the hinge openarm_left_joint1 with the range -3.490659 to 1.396263 rad",
             source="upstream_code", ref=f"{ROBOT}:170-171"),
        Fact("The right arm's first joint is the hinge openarm_right_joint1 with the range -1.396263 to 3.490659 rad",
             source="upstream_code", ref=f"{ROBOT}:349-350"),
        Fact("The left hand has two slide finger joints, openarm_left_finger_joint1 and openarm_left_finger_joint2, "
             "with the range 0 to 0.044 m", source="upstream_code", ref=f"{ROBOT}:297-315"),
        Fact("The right hand has the matching pair of slide finger joints, openarm_right_finger_joint1 and "
             "openarm_right_finger_joint2, also with the range 0 to 0.044 m", source="upstream_code",
             ref=f"{ROBOT}:476-495"),
        Fact("The two fingers of each hand are coupled by an equality constraint", source="upstream_code",
             ref=f"{ROBOT}:540-543"),
        Fact("The model provides a home keyframe with 18 qpos values (nine per arm) and 16 ctrl values (eight per "
             "arm)", source="upstream_code", ref=f"{ROBOT}:566-572"),
        Fact("The package requires Python 3.10 or newer and depends on mujoco 3.6.0 or newer and numpy",
             source="upstream_code", ref="pyproject.toml:27-30"),
        Fact("The upstream launcher loads a model with mujoco.MjModel.from_xml_path and creates its data with "
             "mujoco.MjData", source="upstream_code", ref="src/openarm_mujoco/v2/launch.py:72-73"),
        Fact("The launcher hands the model to mujoco.viewer.launch unless --static is given; static mode calls "
             "mj_forward without stepping", source="upstream_code", ref="src/openarm_mujoco/v2/launch.py:114-128"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: The fake backend's contract (spec 05-fidelity FID-002, FID-005).  ``fake.py`` is a stand-in ``mujoco``
    #: module: it parses the same MJCF for the step, the coordinate counts and the actuator ctrlranges, then moves
    #: each actuated joint toward its control target in one placeholder first-order step.  It never loads the
    #: engine, so the level is F0.  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:fake_mujoco (placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The stand-in has no random element: the same zero reset state and ctrl sequence produce the "
                     "same trajectory.  The bridge records a seed, but the fake and the served model use none; the "
                     "upstream launcher has no seeding code (src/openarm_mujoco/v2/launch.py:30-132).",
        },
        # The stand-in parses the model's timestep (v1/openarm_bimanual.xml:19), so the served scene is 1 ms.
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake never calls MuJoCo; it moves each actuated joint toward its control "
            "target in one placeholder step and computes no inertias, contacts, tendons, finger equalities or "
            "actuator dynamics, so no trajectory here is a MuJoCo result",
            "the stand-in implements mj_stateSize/mj_getState/mj_setState for the bridge's integration-state "
            "snapshot; the upstream launcher states no snapshot or restore API "
            "(src/openarm_mujoco/v2/launch.py:30-132)",
            "the meshes and textures under v1/meshes are not loaded by the stand-in, and no rendering, camera or "
            "sensor stream is produced; the model's five frame/velocity sensors "
            "(v1/openarm_bimanual.xml:606-612) are not exposed",
            "the bridge's reset calls mj_resetData and starts from the model defaults (zero qpos in the "
            "stand-in), not from the home keyframe of v1/openarm_bimanual.xml:566-572; a client that wants that "
            "pose must send the keyframe ctrl and step",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the parsed 1 ms step only; "
            "the upstream launcher's non-static viewer owns real-time pacing "
            "(src/openarm_mujoco/v2/launch.py:114-116), which this package does not use",
            "the model is a simulation asset for OpenArm: no physical arm is modelled or controlled, nothing here "
            "was compared with the upstream MuJoCo engine, and no hardware run is claimed",
        ],
    }
    #: The sim backend's own contract (the real simulator).  Each value is the upstream line or the SDK bridge line
    #: that states it at the pinned commit, or is named in ``gaps`` as not stated there.  The sim backend is not the
    #: upstream launcher: ``MujocoDriver`` builds ``MujocoBridge`` with the real ``mujoco`` module, which loads
    #: v1/scene.xml with MjModel.from_xml_path and calls mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:164 and :568).
    #: ``engine``: the launcher imports mujoco and mujoco.viewer
    #: (src/openarm_mujoco/v2/launch.py:21-22), loads the scene with MjModel.from_xml_path (:72), creates MjData
    #: (:73) and hands both to mujoco.viewer.launch (:114-116); the scene includes v1/openarm_bimanual.xml
    #: (v1/scene.xml:17-18), and the SDK bridge loads the same scene (bridge :164) and steps it with mj_step (:568).
    #: ``fidelity_level`` F1: the MJCF declares collision geoms with contact parameters (v1/openarm_bimanual.xml:46-48
    #: and the floor at v1/scene.xml:38), equality constraints (:539-543) and position actuators (:547-563); the
    #: bridge exposes no sensor or noise model, so F2 is not claimed.  The contact and actuator parameters are the
    #: model file's, not validated against a physical arm (the first gap).
    #: ``determinism`` none / none: the launcher sets no seed and the clone has no seeding code (:30-132); the model
    #: has no random element (v1/openarm_bimanual.xml:18-19); the bridge declares determinism "none"
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:439-458); the upstream states no determinism guarantee and the package ran
    #: no same-state repeated-hash comparison, so exact or seeded repeatability is not claimed.
    #: ``timestep_ms`` 1.0 is <option timestep="0.001"> (v1/openarm_bimanual.xml:19), which the bridge reads as
    #: model.opt.timestep and steps once per tick (MHS/sdk/src/mhs/bridge/mujoco.py:178-181 and :564-569).  The
    #: upstream states no frame-skip or control-decimation constant.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: the bridge calls mj_step in a loop with no sleep and advances
    #: time only inside cap.world.step.v1 (MHS/sdk/src/mhs/bridge/mujoco.py:546-569); the launcher's viewer-owned
    #: pacing (:114-116) is not used.
    #: ``reset`` full: the bridge's reset restores the model defaults with mj_resetData + mj_forward
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:524-529); the launcher instead starts from the home keyframe
    #: (mj_resetDataKeyframe, :83-90), which the bridge's reset does not apply.
    #: ``snapshot_restore`` true: the SDK bridge serves MuJoCo's integration-state snapshot with mj_getState and
    #: mj_setState (MHS/sdk/src/mhs/bridge/mujoco.py:488-502 and :785-796); the launcher states no snapshot or
    #: restore API (:30-132).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The pinned clone states no determinism guarantee and contains no seeding code "
                         "(src/openarm_mujoco/v2/launch.py:30-132); the MJCF has no random element "
                         "(v1/openarm_bimanual.xml:18-19); the served bridge declares determinism none "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:439-458) and the package ran no same-state "
                         "repeated-hash comparison. The reset seed is accepted for the class contract but "
                         "mj_resetData + mj_forward does not use it, so seed control is none; exact or seeded "
                         "repeatability is not established.",
            },
            # <option timestep="0.001"> in v1/openarm_bimanual.xml:19, read by the bridge as model.opt.timestep and
            # stepped once per tick (MHS/sdk/src/mhs/bridge/mujoco.py:178-181, :564-569).  No frame-skip constant
            # is stated upstream.
            "timestep_ms": 1.0,
            # The bridge's mj_step loop has no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:546-569); the launcher's
            # viewer pacing (:114-116) is not used.
            "realtime_factor": 0,
            # Time advances only inside cap.world.step.v1 (MHS/sdk/src/mhs/bridge/mujoco.py:546-569), not on the
            # launcher's viewer clock.
            "clock": "lockstep",
            # The bridge's reset calls mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:524-529); the
            # launcher's home-keyframe reset is a gap below.
            "reset": "full",
            # The bridge serves MuJoCo integration-state snapshots with mj_getState/mj_setState
            # (MHS/sdk/src/mhs/bridge/mujoco.py:488-502, :785-796); the upstream states no snapshot API.
            "snapshot_restore": True,
            "gaps": [
                "contact and actuator fidelity are the model file's, not measured or validated against a physical "
                "OpenArm: the collision geoms state condim, solref and friction (v1/openarm_bimanual.xml:46-48; "
                "the floor is v1/scene.xml:38), the contact section excludes adjacent-link and hand/finger "
                "self-collisions (:575-604), and the 16 position actuators state their gains, force ranges and "
                "ctrlranges (:547-563), while the bridge exposes no sensor or noise model, so F2 is not claimed",
                "the pinned source states no direct mj_step call or physics control period: the non-static launcher "
                "delegates stepping and real-time pacing to mujoco.viewer.launch "
                "(src/openarm_mujoco/v2/launch.py:114-116) and static mode only calls mj_forward "
                "(src/openarm_mujoco/v2/launch.py:119-131); this driver's sim backend steps through the SDK's "
                "MuJoCo bridge (MHS/sdk/src/mhs/bridge/mujoco.py:568), not the viewer",
                "timestep_ms 1.0 is the model option (v1/openarm_bimanual.xml:19); the upstream states no "
                "frame-skip or control-decimation constant, and the bridge advances one MuJoCo step per tick "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569)",
                "no wall-clock pacing (realtime_factor 0): simulated time advances only inside "
                "cap.world.step.v1 (MHS/sdk/src/mhs/bridge/mujoco.py:546-569), and the upstream launcher's "
                "viewer-owned pacing (src/openarm_mujoco/v2/launch.py:114-116) is not used",
                "reset is full for the model defaults (mj_resetData + mj_forward, "
                "MHS/sdk/src/mhs/bridge/mujoco.py:524-529): the upstream launcher starts from the home keyframe "
                "with mj_resetDataKeyframe and syncs ctrl (src/openarm_mujoco/v2/launch.py:75-90); this driver's "
                "reset does not apply the keyframe",
                "snapshot and restore are the SDK bridge's integration-state feature (mujoco.mj_getState and "
                "mj_setState, MHS/sdk/src/mhs/bridge/mujoco.py:488-502 and :785-796); the upstream launcher "
                "states no snapshot or restore API (src/openarm_mujoco/v2/launch.py:30-132)",
                "no rendering, cameras or sensor publication: the model declares five frame/velocity sensors on "
                "world_site (v1/openarm_bimanual.xml:606-612), but the served world state is time_ms, qpos, qvel, "
                "ctrl, tick, timestep_ms, seed and the native checkpoint "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:488-506), not the model's sensor readings",
                "the clone states no determinism guarantee and contains no seeding code "
                "(src/openarm_mujoco/v2/launch.py:30-132, v1/openarm_bimanual.xml:18-19), the bridge declares "
                "determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:439-458), and no same-state repeated-hash "
                "comparison was run; exact or seeded repeatability is therefore not claimed",
                "no physical OpenArm was compared with this model: F3 is not claimed and no hardware run was made",
            ],
        },
    }
