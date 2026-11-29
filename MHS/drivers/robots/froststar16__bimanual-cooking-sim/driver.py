"""OpenMHS driver for gh.froststar16/bimanual-cooking-sim: the bimanual kitchen scene as a simulated MuJoCo world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's primary scene, ``models/kitchen_scene.xml``
(the stir stage: two seven-joint arms, a pot and a spoon), and the bridge derives the whole contract from that model.
``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [14 numbers]}}``; the bridge checks each control value against the
matching actuator's ``actuator_ctrlrange`` (the ``arm_actuator`` default class gives every motor -80 to 80), writes
``data.ctrl`` and runs ``mj_step`` for ``ticks`` steps.  ``cap.world.reset.v1`` calls ``mj_resetData`` + ``mj_forward``
and returns the model-default state.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend and no physical arm is driven.  The scene is read in place
from the read-only clone at the pinned commit and is never copied into this package.  The seven other scenes of the
clone (``pan_flip``, ``pan_pour``, ``bottle``, ``cook`` and the three ``omelette_*`` acts) are not exposed by this
package; the card's ``models[0]`` is the scene served here.  MuJoCo is not installed where the acceptance gate runs,
so ``backends["fake"]`` is this package's stand-in ``mujoco`` module (``fake.py``), which reads the model shape from
the same scene but integrates a placeholder motion instead of the engine's physics.  The class-level ``fidelity`` is
the fake backend's contract (F0); ``fidelity_by_backend["sim"]`` is the real MuJoCo simulator's contract (F1), and
their ``gaps`` state every difference.

Every Fact cites a line of the clone at commit 6ca8f1c83378d1e3fe39a4cc9083eefe6540c5ec.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and nothing here ran the MuJoCo engine or a
physical device.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

SCENE = "models/kitchen_scene.xml"
#: The card's models[0] relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/froststar16/bimanual-cooking-sim/" + SCENE


class BimanualKitchen(MujocoDriver):
    device_id = "bimanual-kitchen"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "Bimanual cooking kitchen (MuJoCo scene)"
    vendor, model = "Froststar16", "Bimanual kitchen MJCF scene"
    tags = ["mujoco", "bimanual", "robot arm", "cooking", "manipulation", "simulation"]
    facts = [
        Fact("The repository is a two-armed robot cooking simulation built in MuJoCo", source="vendor_doc",
             ref="README.md:5-8"),
        Fact("Two 7-DOF arms are driven by the same operational-space impedance controller", source="vendor_doc",
             ref="README.md:10-14"),
        Fact("The README lists kitchen_scene.xml as the stir stage with two arms, a pot and a spoon", source="vendor_doc",
             ref="README.md:178"),
        Fact("The kitchen scene is the MJCF model 'bimanual_kitchen'", source="upstream_code", ref=f"{SCENE}:1"),
        Fact("The scene is self-contained: it is built from primitives, needs no external meshes and carries the two "
             "7-DOF arms and a rigidly attached spoon", source="upstream_code", ref=f"{SCENE}:2-6"),
        Fact("The scene compiles with the radian angle unit and automatic limits", source="upstream_code",
             ref=f"{SCENE}:8"),
        Fact("The scene sets the integration step to 0.002 s with the implicitfast integrator and gravity -9.81 m/s^2",
             source="upstream_code", ref=f"{SCENE}:9"),
        Fact("The arm default class gives every arm joint hinge damping 2.0, armature 0.1 and frictionloss 0.2",
             source="upstream_code", ref=f"{SCENE}:20"),
        Fact("The nested arm_actuator default class sets each motor's control range to -80 to 80 with gear 1",
             source="upstream_code", ref=f"{SCENE}:23-24"),
        Fact("The right arm has seven hinge joints r_j1 to r_j7 with the ranges -2.9 to 2.9, -1.8 to 1.8, -2.5 to 2.5, "
             "-2.9 to 2.9, -2.0 to 2.0, -2.9 to 2.9 and -2.0 to 2.0 rad", source="upstream_code",
             ref=f"{SCENE}:67-85"),
        Fact("The left arm has seven hinge joints l_j1 to l_j7 with the same ranges as the right arm's", source="upstream_code",
             ref=f"{SCENE}:114-132"),
        Fact("The actuator section declares 14 motors, r_m1 to r_m7 and l_m1 to l_m7, one for each arm joint",
             source="upstream_code", ref=f"{SCENE}:145-159"),
        Fact("The stir task loads models/kitchen_scene.xml with mujoco.MjModel.from_xml_path and creates an MjData",
             source="upstream_code", ref="sim/runner.py:117-118"),
        Fact("The runner advances the model with mujoco.mj_step", source="upstream_code", ref="sim/runner.py:414"),
        Fact("The required Python packages are mujoco 3.0 or newer, numpy, imageio and pillow", source="upstream_code",
             ref="requirements.txt:1-4"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the world state stays readable")
    #: The fake backend's contract (MHS-005 section 2, FID-002).  The default reference is generated on this
    #: package's `fake` backend, and `fake.py` is a stand-in `mujoco` module, not MuJoCo.  The real simulator's
    #: contract is `fidelity_by_backend["sim"]` below; the gate sees a different contract for the two backends.
    fidelity = {
        # Not MuJoCo.  The real simulator's step is mujoco.mj_step (sim/runner.py:414); fake.py replaces the engine.
        "engine": "analytic:fake_mujoco (placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number: mj_resetData zeroes the arrays and mj_step is a fixed first-order
            # update, so a reset and the same ctrl sequence repeat the placeholder.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake has no RNG and no seed: its mj_resetData restores zeroed qpos, qvel and ctrl and "
                     "its mj_step applies the same first-order update for the same ctrl sequence, so a reset "
                     "repeats the stand-in. That repeatability is the placeholder, not MuJoCo's mj_step "
                     "(sim/runner.py:414).",
        },
        # 2.0 ms is the scene's <option timestep="0.002"> (models/kitchen_scene.xml:9), which fake.py reads; its
        # integration is still a placeholder.
        "timestep_ms": 2.0,
        # fake.py's mj_step does not sleep; the upstream runner's loop also calls mj_step without sleeping
        # (sim/runner.py:414-419).
        "realtime_factor": 0,
        # Time advances only inside the fake mj_step, as mjData.time advances only inside mujoco.mj_step.
        "clock": "lockstep",
        # fake.py's mj_resetData restores zeroed data; the served scene states no keyframe.
        "reset": "full",
        # fake.py implements the mj_stateSize/mj_getState/mj_setState functions the bridge's snapshot uses.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo, and never "
            "calls mujoco.mj_step (the real step is sim/runner.py:414); it parses models/kitchen_scene.xml for "
            "the 2 ms step, the 14 qpos and 14 dof hinge coordinates and the 14 motor ctrlranges, then moves each "
            "actuated joint toward its control value",
            "the fake computes no inertias, contacts, friction loss, armature, gravity, equality constraints or "
            "actuator dynamics, so no trajectory here is a MuJoCo result",
            "timestep_ms 2.0 copies the scene's <option timestep=\"0.002\"> (models/kitchen_scene.xml:9); the fake "
            "reads it, but its integration is a placeholder",
            "no wall-clock pacing (realtime_factor 0): fake mj_step does not sleep, and the upstream runner's loop "
            "advances mj_step as fast as possible (sim/runner.py:414-419)",
            "the fake loads no mesh, texture, camera or sensor; the scene has no sensor stream and the bridge "
            "exposes only time, qpos, qvel and ctrl",
            "the fake has no keyframe: reset zeroes qpos, qvel and ctrl; the served scene also states no keyframe",
            "snapshot and restore use the fake's own time/qpos/qvel/ctrl integration state; the CL3 gate does not "
            "exercise them",
            "only models/kitchen_scene.xml is served: the clone's pan_flip, pan_pour, bottle, cook and omelette_* "
            "scenes (and their free joints and generated props) are not exposed by this package",
            "no physical robot or kitchen is modelled; the fake was not compared with the real MuJoCo engine or a "
            "measured device",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2, FID-002).  The `sim` backend is the MujocoDriver
    #: family's real `mujoco` import: it loads models/kitchen_scene.xml with mujoco.MjModel.from_xml_path
    #: (sim/runner.py:117), creates mujoco.MjData (:118) and steps it with mujoco.mj_step (:414).
    fidelity_by_backend = {
        "sim": {
            # The upstream steps the MuJoCo library: MjModel.from_xml_path (sim/runner.py:117), MjData (:118) and
            # mujoco.mj_step (:414).
            "engine": "mujoco",
            # MHS-005 section 2.3: rigid-body dynamics with contacts is F1.  The step is mujoco.mj_step
            # (sim/runner.py:414); the scene declares direct motor actuators (models/kitchen_scene.xml:145-159)
            # and no sensor or noise model, so F2 is not claimed; no physical device was compared, so F3 is not
            # claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The runner has no seed or RNG call and the served scene has no random element (sim/runner.py:414;
                # models/kitchen_scene.xml:9).  The bridge reset calls mj_resetData + mj_forward and the reset seed
                # is accepted for the class contract but not used
                # (MHS/sdk/src/mhs/bridge/mujoco.py:526-529).
                "kind": "exact",
                "seed_control": "none",
                "notes": "the upstream runner has no seed or RNG call and the served scene has no random element, "
                         "so the same reset state, ctrl sequence and tick count repeat mujoco.mj_step "
                         "(sim/runner.py:414). The MuJoCo bridge's reset calls mj_resetData + mj_forward and the "
                         "cap.world.reset.v1 seed is accepted for the class contract but does not control the "
                         "reset, so seed_control is none. Exact repeatability is the served MuJoCo build's; the "
                         "upstream states no determinism guarantee.",
            },
            # The scene sets <option timestep="0.002"> (models/kitchen_scene.xml:9); the runner steps that model
            # directly (sim/runner.py:414).
            "timestep_ms": 2.0,
            # The runner's loop calls mj_step and records, with no sleep or wall-clock pacing (sim/runner.py:414-419).
            "realtime_factor": 0,
            # mjData.time advances only inside the mj_step the runner calls (sim/runner.py:414); there is no
            # background loop.
            "clock": "lockstep",
            # The served bridge reset calls mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-529);
            # the scene states no keyframe and the runner builds fresh model/data (sim/runner.py:117-118).
            "reset": "full",
            # The MuJoCo bridge restores with mj_getState/mj_setState
            # (MHS/sdk/src/mhs/bridge/mujoco.py:608-812).  The upstream runner states no snapshot/restore method;
            # this is the driver's served mechanism (see gaps).
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts, stepped by mujoco.mj_step (sim/runner.py:414); contact "
                "parameters are the scene's MJCF and were not validated against a physical device, so F3 is not "
                "claimed",
                "actuator and sensor fidelity are not claimed: the scene declares fourteen direct motor actuators "
                "(models/kitchen_scene.xml:145-159) and no motor dynamics, sensor or noise model, so F2 is not "
                "claimed",
                "the upstream states no determinism or seeding guarantee; the served scene has no random element "
                "and the runner has no seeding call, so exact repeatability is the engine build's, not a stated "
                "upstream contract",
                "the upstream states no wall-clock pacing or realtime factor; its loop calls mj_step without "
                "sleeping (sim/runner.py:414-419), so realtime_factor is 0 and clock is lockstep",
                "the upstream runner states no snapshot/restore method; snapshot_restore true is the MuJoCo "
                "bridge's mj_getState/mj_setState codec for the served model, not an upstream feature",
                "only models/kitchen_scene.xml is served: the clone's pan_flip, pan_pour, bottle, cook and "
                "omelette_* scenes (and their free joints and generated props) are not exposed by this package",
                "the scene has no keyframe; the served reset calls mj_resetData + mj_forward and starts from the "
                "model defaults, not from a home pose, and cap.world.reset.v1's seed does not control it",
                "no rendering, cameras or sensor publication: the scene has no sensor stream and the bridge "
                "exposes only time, qpos, qvel and ctrl",
                "the upstream states no duration for a step or a reset; the package declares no long_running bound "
                "and the simulator's wall-clock time is not stated",
                "no physical robot or kitchen is modelled and no physical device was compared, so F3 is not "
                "claimed",
            ],
        },
    }
