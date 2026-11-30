"""OpenMHS driver for gh.nely-epfl/flygym: the fruitfly MJCF model (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's first model,
``src/flygym/assets/model/flybody/fruitfly.xml``: the free-floating adult fruit fly of FlyGym/NeuroMechFly v2, with a
free joint on the thorax, 102 hinge joints and 78 actuators (70 joint- or tendon-driven general actuators and 8
adhesion actuators).  The bridge loads the model with the MuJoCo engine, derives ``cap.world.step.v1``'s
``action.ctrl`` from each actuator's ``ctrlrange``, writes ``data.ctrl``, runs ``mj_step`` for ``ticks``, and serves
``cap.world.reset.v1`` with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state
(``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The model's compiler sets ``meshdir="assets"`` (``fruitfly.xml:2``) and the asset block names 85 OBJ meshes
(``fruitfly.xml:210-294``).  Those OBJs are not in commit 38c8ec61034cd59bc5ba0de20688d4a3c0000d60: ``.gitignore:9-11``
records that ``src/flygym/assets/model/flybody/meshes/`` is stored on S3 and lazy-loaded for the composed model.
The static ``fruitfly.xml`` keeps the original FlyBody mesh set, whose files sit in the ``assets/`` directory beside
it (``src/flygym/flybody/parse_flybody.py:836``); FlyGym names their source repository at
``src/flygym/compose/fly/flybody.py:60``.  The sim backend therefore loads the pinned XML unchanged from the
read-only ``/assets`` mount (``work/sim-fix/robots__nely-epfl__flygym/assets.json`` fetches the upstream's own XML
at the card's commit, named by ``pyproject.toml:94``, and the original FlyBody mesh repository named by
``src/flygym/compose/fly/flybody.py:60``; ``asset-mount.txt`` mounts the tree at ``/assets``).  The loaded XML is
the same pinned blob (sha256 66e495951d1713559066e18eae55e9ed0e368350dd9006bea0be2b615bfb1a2c) and the OBJ files are
the upstream's own unchanged files; no MJCF, YAML or mesh content is edited, and the clone itself stays read-only.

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

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "src/flygym/assets/model/flybody/fruitfly.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/nely-epfl/flygym/" + MODEL
#: The pinned XML on the read-only asset mount.  assets.json fetches the upstream's own file from the repository at
#: pyproject.toml:94 and extracts the original FlyBody meshes beside it at ``assets/`` (the directory that
#: parse_flybody.py:836 reads and that fruitfly.xml:2 selects); the card's clone stays read-only and no model content
#: changes, only the path the bridge receives.
SIM_MODEL_PATH = ("/assets/flybody_repo/flybody-d015e9bfe441bd90ae431bac24c55cb74bdbce26/"
                  "flybody/fruitfly/fruitfly.xml")


class Fruitfly(MujocoDriver):
    device_id = "fruitfly"
    model_path = MODEL_PATH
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
    #: The real simulator's contract (spec 05-fidelity FID-002).  The sim backend loads the pinned model from the
    #: read-only /assets mount because the clone has no meshes beside the XML; the engine, timestep and determinism
    #: are the model's own (fruitfly.xml:1-1038, :4-5), and reset/snapshot are the SDK bridge's mj_resetData +
    #: mj_forward and mj_getState/mj_setState paths (MHS/sdk/src/mhs/bridge/mujoco.py:171-172, :500-502).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:fruitfly",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "the served model has no random element (fruitfly.xml:4-5) and MuJoCo integrates it "
                         "deterministically from the reset state; reset restores the model defaults with "
                         "mj_resetData and does not use the bridge seed",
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
                "the 85 OBJ meshes are the original FlyBody assets named at fruitfly.xml:210-294, fetched unchanged "
                "from the repository that FlyGym names at src/flygym/compose/fly/flybody.py:60; the XML is the "
                "pinned clone's own file fetched unchanged from the repository at pyproject.toml:94, mounted "
                "read-only at /assets",
                "the bridge exposes only time, qpos, qvel and ctrl; the model's 15 sensors and its cameras are not "
                "served",
                "the card's entry symbol flygym_demo.muscle_imitation.env:ImitationEnv is not run: this package "
                "serves the card's models[0] MJCF, not that Gymnasium wrapper",
                "no physical fly is modelled and no trajectory was compared with the animal",
            ],
        },
    }

    def make_bridge(self, native):
        """Load the pinned XML from the read-only /assets mount on sim; the fake keeps the clone's model path.

        The clone is read-only and contains no mesh directory beside the XML, so a path load of the clone's
        ``fruitfly.xml`` cannot resolve its ``meshdir="assets"`` files (fruitfly.xml:2, :210-294).  The /assets tree
        holds the same upstream XML blob and the original FlyBody ``assets/`` directory beside it; only the path
        passed to the bridge changes, and no model content is edited or copied.
        """
        if self.backend != "sim":
            return super().make_bridge(native)

        from mhs.bridge.mujoco import MujocoBridge

        return MujocoBridge(model_path=SIM_MODEL_PATH, model_xml=type(self).model_xml, model_name=MODEL,
                            device_id=self.device_id, seed=type(self).seed, mujoco=native,
                            max_ticks=type(self).max_ticks)
