"""OpenMHS driver for gh.nely-epfl/flygym: the fruitfly MJCF model (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_xml`` is the card's first model,
``src/flygym/assets/model/flybody/fruitfly.xml``, with ``meshdir`` resolved: the free-floating adult fruit fly of
FlyGym/NeuroMechFly v2, with a free joint on the thorax, 102 hinge joints and 78 actuators (70 joint- or
tendon-driven general actuators and 8 adhesion actuators).  The stock bridge loads that string with the MuJoCo
engine, derives ``cap.world.step.v1``'s ``action.ctrl`` from each actuator's ``ctrlrange``, writes ``data.ctrl``,
runs one ``mj_step`` per tick, and serves ``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world
document is the integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``) and the
checkpoint metadata (``seed``, ``native_checkpoint``).  Camera images and sensor readings are unserved.

The model's compiler sets ``meshdir="assets"`` (``fruitfly.xml:2``) and the asset block names 85 OBJ meshes
(``fruitfly.xml:210-294``).  Those OBJs are not in commit 38c8ec61034cd59bc5ba0de20688d4a3c0000d60: ``.gitignore:9-11``
records that ``src/flygym/assets/model/flybody/meshes/`` is stored on S3 and lazy-loaded for the composed model.
The static ``fruitfly.xml`` keeps the original FlyBody mesh set.  FlyGym's parser reads that set from the
``assets/`` directory beside the XML (``src/flygym/flybody/parse_flybody.py:836``), and FlyGym names the source
repository at ``src/flygym/compose/fly/flybody.py:60``.  MuJoCo joins ``meshdir`` onto each mesh ``file`` and, when
``meshdir`` is absolute, opens that path.  ``model_xml`` is the pinned clone's XML with that one attribute set to
the unpacked archive's ``flybody/fruitfly/assets`` directory (``sim.lock.json`` records the one archive; the default
asset mount is ``/assets``).  The ``FlyBody`` constructor's ``mesh_basedir`` (``flybody.py:89``) and
``FLYGYM_ASSET_CACHE_DIR`` (``utils/assets_lazy_loading.py:55-63``) belong to the composed model and its S3 cache,
not to this static MJCF, so this package does not use them.  The clone's XML file is not modified and no model or
mesh file is copied into the package.

The device is simulated (R0): there is no hardware backend and no physical fly is driven.  The fake backend is this
package's stand-in ``mujoco`` module (fake.py); it reads the clone's model shape but integrates a placeholder motion
instead of the engine's physics.  The class-level ``fidelity`` describes that fake (F0); the required
``fidelity_by_backend["sim"]`` describes the real MuJoCo model (F1), so the sim endpoint does not publish the fake's
contract.

The card's entry symbol ``flygym_demo.muscle_imitation.env:ImitationEnv`` was confirmed at
``src/flygym_demo/muscle_imitation/env.py:83``: it is a Gymnasium environment that needs a pre-built
``flygym.Simulation``, gymnasium, numpy and the upstream package to construct.  The card's ``models`` list and the
``MujocoDriver`` helper describe the MJCF model itself, so this package serves ``models[0]`` as PLAYBOOK.md section 8
directs for MuJoCo cards.  Every Fact cites a line of the clone at commit 38c8ec61034cd59bc5ba0de20688d4a3c0000d60.
This package is model-authored and unreviewed: it is checked on the fake backend here and on the real simulator by
the orchestrator's ``--backend sim`` run.
"""

from pathlib import Path

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "src/flygym/assets/model/flybody/fruitfly.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/nely-epfl/flygym/" + MODEL
#: Commit of the FlyBody repository named at ``src/flygym/compose/fly/flybody.py:60``.  The GitHub archive unpacks to
#: ``flybody-<commit>/`` and the 85 OBJ files sit in ``flybody/fruitfly/assets/``, the directory
#: ``parse_flybody.py:836`` reads.  ``sim.lock.json`` records that one archive at ``flybody_repo``; the default asset
#: mount is ``/assets``.
FLYBODY_COMMIT = "d015e9bfe441bd90ae431bac24c55cb74bdbce26"
SIM_MESH_DIR = "/assets/flybody_repo/flybody-" + FLYBODY_COMMIT + "/flybody/fruitfly/assets"
_CLONE_XML = (Path(__file__).resolve().parent / MODEL_PATH).resolve()


def _sim_model_xml(xml_path: Path) -> str:
    """The pinned fruitfly.xml with ``meshdir`` set to the unpacked FlyBody assets directory.

    ``fruitfly.xml:2`` sets ``meshdir="assets"``.  A path load resolves that relative to the XML file, and the
    clone has no ``assets/`` beside it.  The string given to ``MjModel.from_xml_string`` is that document with
    this one attribute made absolute, so MuJoCo opens the OBJ files in ``SIM_MESH_DIR``.  Joints, actuators and
    the option block stay the file's own.
    """
    text = xml_path.read_text(encoding="utf-8")
    needle = 'meshdir="assets"'
    if text.count(needle) != 1:
        raise ValueError(f"{xml_path} does not set meshdir=\"assets\" exactly once")
    return text.replace(needle, f'meshdir="{SIM_MESH_DIR}"', 1)


#: The pinned XML with only ``meshdir`` resolved.  The stock bridge loads this string (``model_path`` stays unset,
#: so ``from_xml_path`` is not used).  Joints, actuators and the option block are the file's own.
MODEL_XML = _sim_model_xml(_CLONE_XML)


class Fruitfly(MujocoDriver):
    device_id = "fruitfly"
    model_xml = MODEL_XML
    backends = {"fake": fake_mujoco}
    display_name = "FlyGym fruitfly (MuJoCo model)"
    vendor, model = "NeLy-EPFL", "Drosophila melanogaster (NeuroMechFly v2)"
    tags = ["fruitfly", "neuromechfly", "drosophila", "mujoco", "simulation", "fly", "biomechanics"]
    facts = [
        Fact("FlyGym is the Python library for NeuroMechFly v2, a digital twin of the adult fruit fly Drosophila "
             "melanogaster", source="vendor_doc", ref="README.md:25"),
        Fact("The biomechanical model is based on a micro-CT scan of a real adult female fly", source="vendor_doc",
             ref="README.md:28"),
        Fact("The card's first model is the MJCF document whose root element is '<mujoco model=\"fruitfly\">'",
             source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The model compiles angles in radians and derives limits automatically (autolimits true)",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The compiler sets meshdir=\"assets\", so every mesh file resolves relative to the XML's own directory",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The model integrates at 0.0001 s per step (0.1 ms) with gravity 0 0 -981", source="upstream_code",
             ref=f"{MODEL}:4"),
        Fact("The option block sets only the timestep, gravity, density, viscosity, cone and noslip options: the "
             "model draws from no random source", source="upstream_code", ref=f"{MODEL}:4-5"),
        Fact("The asset block names 85 OBJ meshes, from head_body.obj through coxa_T3_right_body.obj",
             source="upstream_code", ref=f"{MODEL}:210-294"),
        Fact("The pinned tree does not contain the mesh directory; .gitignore lists "
             "src/flygym/assets/model/flybody/meshes/ among the large assets stored on S3 and lazy-loaded",
             source="upstream_code", ref=".gitignore:9-11"),
        Fact("FlyGym's parser takes the original FlyBody meshes from the assets/ directory beside fruitfly.xml",
             source="upstream_code", ref="src/flygym/flybody/parse_flybody.py:836"),
        Fact("FlyGym names the source of the original FlyBody model as https://github.com/TuragaLab/flybody",
             source="upstream_code", ref="src/flygym/compose/fly/flybody.py:60"),
        Fact("The FlyBody fullsize meshes are lazily downloaded and cached for the composed model",
             source="upstream_code", ref="src/flygym/compose/fly/flybody.py:283-286"),
        Fact("The project metadata names the upstream repository https://github.com/NeLy-EPFL/flygym",
             source="upstream_code", ref="pyproject.toml:94"),
        Fact("The thorax is a free-floating body: the model declares the freejoint named free on the thorax body",
             source="upstream_code", ref=f"{MODEL}:299-300"),
        Fact("The wing default class gives its actuators a control range of -1 to 1", source="upstream_code",
             ref=f"{MODEL}:57-59"),
        Fact("The six wing actuators are wing_yaw_left, wing_roll_left, wing_pitch_left, wing_yaw_right, "
             "wing_roll_right and wing_pitch_right", source="upstream_code", ref=f"{MODEL}:957-962"),
        Fact("The adhesion default classes give the labrum and claw adhesion actuators a control range of 0 to 1",
             source="upstream_code", ref=f"{MODEL}:28-34"),
        Fact("The eight adhesion actuators are adhere_labrum_left, adhere_labrum_right and the claw actuators "
             "adhere_claw_T1, T2 and T3 for the left and right sides", source="upstream_code",
             ref=f"{MODEL}:1013-1021"),
        Fact("The leg default classes declare control ranges such as twist_coxa_T1 -0.8 to 0.8, abduct_coxa_T1 -1 to "
             "0.7, extend_coxa_T1 -0.2 to 1.7, twist_femur -1 to 1, extend_femur -0.15 to 2, extend_tibia -1.35 to "
             "1.3 and extend_tarsus -0.36 to 0.36", source="upstream_code", ref=f"{MODEL}:98-193"),
        Fact("The actuator section declares 78 actuators: 70 general actuators driving head, antenna, wing, abdomen, "
             "leg, tarsus and tendon targets, and 8 adhesion actuators attached to the labrum and the six claws",
             source="upstream_code", ref=f"{MODEL}:943-1021"),
        Fact("The model declares 15 sensors: an accelerometer, a gyro and a velocimeter on the thorax, six force "
             "sensors on the tarsi and six touch sensors on the claws", source="upstream_code",
             ref=f"{MODEL}:1023-1038"),
    ]
    def _model_name(self) -> str:
        """The pinned MJCF as the clone names it, for the derived ``actuator_ctrlrange`` citation.

        The stock method reads ``model_path``. This package leaves that unset so the stock bridge loads
        ``model_xml`` (the string whose ``meshdir`` is absolute). Without this name the citation would be
        ``model:actuator_ctrlrange``.
        """
        return MODEL

    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch, and the integration state stays readable")
    #: The fidelity contract of the fake backend (spec 05-fidelity FID-002): a stand-in mujoco module that does not
    #: integrate the upstream's physics, so F0.  The sim backend's real MuJoCo contract is selected by
    #: ``fidelity_by_backend`` below.
    fidelity = {
        "engine": "analytic:stand-in mujoco module (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake has no random element and repeats from the reset state; it is not MuJoCo, so its "
                     "placeholder motion is not the engine's physics",
        },
        "timestep_ms": 0.1,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "the fake backend is a stand-in for the mujoco library, not MuJoCo: it parses the clone's fruitfly.xml "
            "for the 102 hinge joints, the free joint, the 78 actuator ctrlranges and the 0.1 ms step, then moves "
            "each joint-driven actuator toward its control value; it computes no inertia, contact, adhesion, "
            "tendon or actuator dynamics, so no trajectory here is a MuJoCo result",
            "the stand-in loads no mesh or texture and resolves no contact, adhesion, exclusion, tendon or equality "
            "constraint: the 8 adhesion actuators, the 26 contact exclusions and the 85 mesh references of the "
            "model are not applied",
            "the model's 15 sensors (accelerometer, gyro, velocimeter, six force and six touch sites) and its nine "
            "cameras are not exposed; only the bridge's time, qpos, qvel and ctrl state is published",
            "MuJoCo itself was not importable where the fake gate ran, so no trajectory of this package was compared "
            "with the real engine",
            "the card's entry symbol flygym_demo.muscle_imitation.env:ImitationEnv is a Gymnasium wrapper that "
            "needs flygym, gymnasium, numpy and a built Simulation; this package serves the card's models[0] MJCF "
            "through the card's MujocoDriver and does not run that environment",
            "no physical fly is modelled and nothing was validated against the animal",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002).  ``model_xml`` is the pinned clone's fruitfly.xml
    #: with meshdir pointed at the unpacked FlyBody assets directory, because the clone has no meshes beside the
    #: XML.  The engine is that model on the recorded MuJoCo 3.9.0 (fruitfly.xml:1, pyproject.toml:24,
    #: sim.lock.json:32,57).  Reset and one tick are the SDK bridge's mj_resetData + mj_forward and one mj_step
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:522-529, :546-569); snapshot is mj_getState/mj_setState (:500-502).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 3.9.0:fruitfly",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "The standalone MJCF executes without a seed: its actuators and sensors "
                         "(fruitfly.xml:943-1039) declare no random source, reset is mj_resetData then mj_forward, "
                         "and each tick is one mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:522-529,546-569). Reset "
                         "returns the configured seed and does not initialize the compiled model. A saved "
                         "repeat agreed at all nine points.",
            },
            "timestep_ms": 0.1,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "the upstream is the free-floating fruitfly MJCF (fruitfly.xml:1-1038) with 102 hinge joints, 78 "
                "actuators, contact exclusions, tendons, adhesion and 15 sensors; MuJoCo is the real rigid-body "
                "engine and every physics value is the model's, but contact and actuator fidelity were not "
                "validated against the animal",
                "the 85 OBJ meshes are the original FlyBody assets named at fruitfly.xml:210-294, from the repository "
                "FlyGym names at src/flygym/compose/fly/flybody.py:60, unpacked at flybody/fruitfly/assets; "
                "model_xml is the pinned clone's fruitfly.xml with compiler meshdir set to that absolute "
                "directory so MuJoCo opens those files (fruitfly.xml:2, sim.lock.json:86-94). The XML file on "
                "disk is unchanged and nothing is copied into this package",
                "camera images and the model's 15 sensor readings are unserved (fruitfly.xml:302-332,1023-1039). "
                "The world document is the integration state (time_ms, qpos, qvel, ctrl, tick, timestep_ms) and "
                "the checkpoint metadata (seed, native_checkpoint) "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:488-507)",
                "the card's entry symbol flygym_demo.muscle_imitation.env:ImitationEnv is not run: this package "
                "serves the card's models[0] MJCF, not that Gymnasium wrapper",
                "The endpoint serves the standalone anatomical MJCF. No live animal was involved and this "
                "deployment did not compare trajectories with an animal.",
            ],
        },
    }
