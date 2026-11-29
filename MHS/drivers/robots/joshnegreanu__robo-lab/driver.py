"""OpenMHS driver for gh.joshnegreanu/robo-lab: the TRLC DK1 blocks scene as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model
(``assets/trlc_dk1/scene_blocks.xml``) and the bridge derives the whole contract from the model it loads.
``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; every ``ctrl`` element is checked against the
model's ``actuator_ctrlrange`` (16 position actuators: six per arm plus two gripper channels per arm) before it
is written to ``data.ctrl``, then ``mj_step`` runs ``ticks`` times.  ``cap.world.reset.v1`` restores the data
with ``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``,
``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit; the control envelope is the
model's own.

The repository is teleoperated data collection and imitation learning for a TRLC DK1 bimanual arm pair, with a
MuJoCo simulator (README.md:3).  Each environment's scene is generated and committed as
``assets/trlc_dk1/scene_<env>.xml`` (README.md:327); this package serves the card's first model, the blocks
scene, and notes below that the dishes scene is the other environment.  The model file is read from the
read-only clone in place and is never copied into the package or imported.

MuJoCo is not installed where the gate runs and cannot be installed (no network, no pip), so
``backends['fake']`` is this package's stand-in ``mujoco`` module (fake.py).  It parses the same MJCF file for
the actuator control ranges, the joint dimensions and the option timestep, but its integration is a placeholder,
not MuJoCo's physics; the class-level ``fidelity`` is therefore the fake backend's contract (F0) and its ``gaps``
list every difference.  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco``
module and loads the same file; ``fidelity_by_backend["sim"]`` is that simulator's own contract (F1,
``mujoco.mj_step``) and ``sim.lock.json`` records a run of it.  This package is model-authored and unreviewed:
the gate checks the fake backend.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "assets/trlc_dk1/scene_blocks.xml"
DISHES = "assets/trlc_dk1/scene_dishes.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/joshnegreanu/robo-lab/" + MODEL


class RoboLab(MujocoDriver):
    device_id = "robo-lab"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "TRLC DK1 bimanual blocks scene (robo-lab)"
    vendor, model = "joshnegreanu", "robo-lab"
    tags = ["trlc-dk1", "bimanual", "robot-arm", "manipulation", "mujoco", "simulation", "robo-lab"]
    facts = [
        Fact("The repository is teleoperated data collection and imitation learning for a TRLC DK1 bimanual "
             "arm pair, with a MuJoCo simulator and WebXR control from a Meta Quest", source="vendor_doc",
             ref="README.md:3"),
        Fact("The two environments are blocks (default), two 4.5 cm cubes and a bowl with the instruction 'put "
             "both blocks in the bowl', and dishes, plate, bowl, cup, fork, knife, spoon and a static dish rack "
             "with the instruction 'put all the dishes and silverware in the dish rack'", source="vendor_doc",
             ref="README.md:110-113"),
        Fact("The gripper jaws open to 82 mm; the plate is 277 mm across, the bowl 144 mm and the cup 83 mm",
             source="vendor_doc", ref="README.md:131"),
        Fact("Each environment's scene is generated and committed as assets/trlc_dk1/scene_<env>.xml, one per "
             "environment", source="vendor_doc", ref="README.md:325-327"),
        Fact("The blocks scene is an MJCF model whose root element is '<mujoco model=\"MuJoCo Model\">'",
             source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The scene compiles angles in radians and resolves mesh files from the model's own directory",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The scene selects the implicitfast integrator and sets no timestep: its option element carries only "
             "integrator", source="upstream_code", ref=f"{MODEL}:4"),
        Fact("The left arm has six hinge joints named left_joint1 to left_joint6 with ranges +-2.0944, -0.0872665 "
             "to 3.14159, -0.0872665 to 4.71239, -1.95 to 1.5708, +-1.5708 and +-2.0944, and two slide joints "
             "left_gripper_left and left_gripper_right with range -0.045 to 0.001", source="upstream_code",
             ref=f"{MODEL}:82-112"),
        Fact("The right arm has six hinge joints named right_joint1 to right_joint6 with ranges +-2.0944, "
             "-0.0872665 to 3.14159, -0.0872665 to 4.71239, -1.95 to 1.5708, +-1.5708 and +-2.0944, and two slide "
             "joints right_gripper_left and right_gripper_right with range -0.045 to 0.001", source="upstream_code",
             ref=f"{MODEL}:133-163"),
        Fact("The two target bodies left_target and right_target are declared mocap bodies (mocap='true')",
             source="upstream_code", ref=f"{MODEL}:181-186"),
        Fact("The blocks scene places two free-jointed cubes, red_cube and blue_cube, with 0.045 kg box geoms of "
             "half-size 0.0225 m, and a free-jointed dish_bowl body", source="upstream_code", ref=f"{MODEL}:187-196"),
        Fact("The actuator block has 16 general actuators, eight per arm: one position actuator per hinge joint "
             "and per gripper slide joint", source="upstream_code", ref=f"{MODEL}:299-315"),
        Fact("The joint actuator control ranges are +-2.0944, -0.0872665 to 3.14159, -0.0872665 to 4.71239, "
             "-1.95 to 1.5708, +-1.5708 and +-2.0944 on both arms, and the four gripper actuators have ctrlrange "
             "-0.045 to 0.001", source="upstream_code", ref=f"{MODEL}:300-315"),
        Fact("The left gripper actuators are force-limited to -20 to 20 and carry a gain of 300", source="upstream_code",
             ref=f"{MODEL}:306-307"),
        Fact("The right gripper actuators are force-limited to -20 to 20 and carry a gain of 300",
             source="upstream_code", ref=f"{MODEL}:314-315"),
        Fact("The upstream imports the mujoco module", source="upstream_code", ref="sim/teleop.py:38"),
        Fact("The upstream teleop loads the selected scene with mujoco.MjModel.from_xml_path and constructs "
             "mujoco.MjData", source="upstream_code", ref="sim/teleop.py:195-196"),
        Fact("The upstream main loop steps the model with mujoco.mj_step physics_substeps times per tick",
             source="upstream_code", ref="sim/teleop.py:366-367"),
        Fact("The upstream teleop runs a 100 Hz RateLimiter and computes "
             "physics_substeps = max(1, round(rate.dt / model.opt.timestep)) so each tick covers a full control "
             "period", source="upstream_code", ref="sim/teleop.py:264-268"),
        Fact("Each teleop tick ends with rate.sleep(), so the upstream loop is paced to the wall clock",
             source="upstream_code", ref="sim/teleop.py:385-386"),
        Fact("The upstream reset calls mujoco.mj_resetData; with --randomize it scatters the task objects from a "
             "per-episode seed and then calls mujoco.mj_forward", source="upstream_code",
             ref="sim/teleop.py:250-262"),
        Fact("The upstream master seed defaults to a fresh OS-entropy SeedSequence and np.random.default_rng(seed) "
             "is the master generator", source="upstream_code", ref="sim/teleop.py:183-190"),
        Fact("draw_episode_seed returns a per-episode seed from rng.integers(0, 2**63 - 1)",
             source="upstream_code", ref="sim/teleop.py:244-249"),
        Fact("The scene generator add_standard_environment sets the implicitfast integrator and no timestep",
             source="upstream_code", ref="sim/scene.py:463-473"),
        Fact("The README says 30 Hz actions drive the 100 Hz sim", source="vendor_doc", ref="README.md:299"),
        Fact("The dishes scene, the card's second model, has a static dish_rack body with no joint and six "
             "free-jointed pieces: dish_plate, dish_bowl, dish_cup, utensil_fork, utensil_knife and utensil_spoon",
             source="upstream_code", ref=f"{DISHES}:330-516"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2, FID-002).  This package's default backend is ``fake``, so
    #: this is what the generated reference publishes.  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]`` below; the two are different implementations and must not share a contract.
    fidelity = {
        # Not MuJoCo.  The real step is mujoco.mj_step (sim/teleop.py:366-367); fake.py never calls it.
        "engine": "analytic:FakeMujoco (placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number and has no seed: mj_resetData restores fixed zeros and mj_step is a
            # fixed first-order update.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake has no RNG and no seed: mj_resetData restores fixed zeros and mj_step is a fixed "
                     "first-order update, so the same ctrl sequence repeats the fake. This is the fake's "
                     "determinism, not MuJoCo's.",
        },
        # fake.py's placeholder library default when a model sets no <option timestep> (fake.py:26);
        # scene_blocks.xml:4 carries only the integrator, so the upstream states no timestep.
        "timestep_ms": 2.0,
        # fake.py's mj_step does not sleep.
        "realtime_factor": 0,
        # Time advances only inside the fake mj_step.
        "clock": "lockstep",
        # fake.py's mj_resetData resets every qpos/qvel/ctrl to zero (a gap: not the model qpos0).
        "reset": "full",
        # The MuJoCo bridge's basic checkpoint works on the fake's time/qpos/qvel/ctrl; fake.py has no
        # mj_getState/mj_setState (see gaps).
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake is a stand-in for the mujoco library, not MuJoCo: it parses the "
            "committed MJCF for the actuator control ranges, the joint types and dimensions and the option "
            "timestep, but integrates a placeholder first-order motion of each actuated joint toward its control "
            "value, so trajectories, contacts, friction and actuator dynamics are not MuJoCo's (the real step is "
            "mujoco.mj_step, sim/teleop.py:366-367)",
            "timestep_ms 2.0 is the stand-in's placeholder library default (fake.py:26); scene_blocks.xml:4 "
            "carries only the integrator and states no timestep, so the upstream states no value for it",
            "no mesh, texture, material, inertia or contact exclusion of the scene is loaded and no contact, "
            "equality, tendon or actuator constraint is resolved; the dish_bowl collision hulls and the finger "
            "contact tuning are not simulated",
            "the real model resets free joints to their model qpos0; the stand-in resets every qpos to zero, so "
            "the initial state after a reset differs",
            "snapshot_restore true is the bridge's basic time/qpos/qvel/ctrl checkpoint; the stand-in has no "
            "mj_getState/mj_setState, so warm-start and derived quantities are not preserved",
            "no viewer, rendering or camera stream is exposed: the package serves only the cap.world.* integration "
            "state and control vector, not the scene cameras or the skybox visual backdrop",
            "only the card's first model, the blocks scene, is served; the dishes scene and the upstream teleop, "
            "capture, WebXR and training stacks are other components and are not part of this driver",
            "MuJoCo itself was not importable where the gate ran, so the fake was not compared with the real "
            "engine; sim.lock.json records a separate run of the real sim path",
            "no physical TRLC DK1 arm is modelled and nothing was validated against hardware",
        ],
    }
    #: The real simulator's contract (``--backend sim``).  The sim backend is the MujocoDriver family's real
    #: ``mujoco`` import: it loads the same committed scene and steps it with ``mujoco.mj_step``.  Each value cites
    #: the upstream line that states it, the SDK MujocoBridge for behavior the clone leaves to the served bridge,
    #: or the sim lock for the pinned engine; where the clone states nothing, the gaps say so rather than
    #: presenting an engine default as an upstream fact.
    fidelity_by_backend = {
        "sim": {
            # The upstream imports mujoco (sim/teleop.py:38), loads the scene (sim/teleop.py:195), and the SDK
            # MujocoBridge loads and steps the same file for the sim backend
            # (MHS/sdk/src/mhs/bridge/mujoco.py:160-181 and :546-568).
            "engine": "mujoco",
            # MHS-005 section 2.3: rigid-body dynamics with contacts is F1.  The scene has 16 position actuators
            # and contact/friction parameters (scene_blocks.xml:73, :78-220, :224-297 and :299-315) but no sensor or
            # noise model, so F2 is not claimed; no physical device was compared, so F3 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no determinism claim.  The upstream seeds only its optional --randomize scene
                # scatter (sim/teleop.py:183-188 and :244-257); the served reset is mj_resetData + mj_forward and
                # draws no random number (MHS/sdk/src/mhs/bridge/mujoco.py:526-529), and cap.world.reset.v1 accepts
                # a seed for the class contract but the bridge does not use it (families.py:2100-2104).  The bridge
                # publishes determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:444-445), and no same-state
                # repeated-hash or replay comparison was run, so no exact or seeded claim is made.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim and no same-state repeated-hash or replay "
                         "comparison was run. The upstream seeds only its optional --randomize scene scatter "
                         "(sim/teleop.py:187-188 and :244-257), which this package does not serve; the served reset "
                         "is mj_resetData + mj_forward, draws no random number, and ignores the reset seed the class "
                         "contract accepts (MHS/sdk/src/mhs/bridge/mujoco.py:444-445 and :526-529). The bridge "
                         "therefore publishes determinism none; MuJoCo results are not claimed bit-identical across "
                         "builds or platforms.",
            },
            # timestep_ms is not declared here: the pinned source states no physics timestep (scene_blocks.xml:1-317,
            # sim/scene.py:463-473 and sim/teleop.py:268, searched); the bridge reads the effective
            # model.opt.timestep at run time (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and reports it.  See the gap.
            # The bridge runs one mj_step per tick and sleeps nowhere, so the served simulator is not paced
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568).  The upstream teleop's 100 Hz loop and rate.sleep()
            # (:385-386) are not served.
            "realtime_factor": 0,
            # mjData.time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-568); there is no background loop.
            "clock": "lockstep",
            # The bridge calls mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-528); upstream
            # reset starts with mj_resetData (sim/teleop.py:253) and calls mj_forward (:257 and :262).
            "reset": "full",
            # The MuJoCo bridge restores the integration state with mj_getState/mj_setState
            # (MHS/sdk/src/mhs/bridge/mujoco.py:500-503, :608-617 and :785-812).  The upstream teleop states no
            # snapshot/restore method; this value is the served bridge's mechanism, not an upstream feature.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts, stepped by mujoco.mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:546-568); the scene's 16 general position actuators are the "
                "MJCF's (scene_blocks.xml:299-315), and the scene has no <sensor> element or noise model (searched "
                "scene_blocks.xml:1-317), so F2 is not claimed",
                "the 16 general actuators are the MJCF's position servos with fixed gains (scene_blocks.xml:"
                "300-315) and force limits (the arm joints' actuatorfrcrange at :82-163 and the four gripper "
                "actuators' forcerange at :306-307 and :314-315); motor electrical or thermal dynamics, backlash, "
                "compliance, cable effects and sensor noise are not modelled",
                "the engine is MuJoCo: the upstream imports mujoco (sim/teleop.py:38), loads the scene with "
                "MjModel.from_xml_path (sim/teleop.py:195), and the served sim backend is the SDK's MuJoCo bridge "
                "over the same committed scene (MHS/sdk/src/mhs/bridge/mujoco.py:160-181); the upstream teleop "
                "loop, IK, controller, WebXR server, capture and training stack are not served",
                "the pinned source does not state the physics timestep: scene_blocks.xml:1-317 (searched) has no "
                "<option timestep> (line 4 sets only the integrator), sim/scene.py:463-473 (searched) sets only the "
                "integrator, and sim/teleop.py:268 reads model.opt.timestep without a number; the MuJoCo bridge "
                "reads the effective model.opt.timestep at run time (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and "
                "reports it in the world state, and sim.lock.json:38 pins mujoco==3.17.0, so no static timestep is "
                "declared from the clone",
                "the upstream teleop runs a 100 Hz control loop (sim/teleop.py:264) and computes physics_substeps = "
                "max(1, round(rate.dt / model.opt.timestep)) (sim/teleop.py:268), then rate.sleep() (:385-386); that "
                "loop is not served.  The served bridge issues one mj_step per tick and does not sleep "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-570), so there is no wall-clock pacing: realtime_factor is 0 "
                "and clock is lockstep.  The pinned source states no timestep, so the upstream substep count is not "
                "evaluated here",
                "the upstream seeds only its optional --randomize scene scatter (sim/teleop.py:183-188 and "
                ":244-257); the served reset is mj_resetData + mj_forward and draws no random number, so "
                "cap.world.reset.v1 accepts a seed that the MuJoCo bridge does not use (seed_control none).  The "
                "clone states no determinism claim and no same-state repeated-hash or replay comparison was run, so "
                "the contract claims neither exact nor seeded determinism; the bridge publishes determinism none "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445)",
                "the served reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-528); the "
                "upstream reset also clears the controller state and, under --randomize, scatters the task objects "
                "(sim/teleop.py:250-262), which this package does not serve",
                "snapshot_restore true is the MuJoCo bridge's mj_getState/mj_setState codec "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:500-503, :608-617 and :785-812), not an upstream teleop feature; "
                "the upstream states no snapshot/restore method",
                "the model has head, left_wrist and right_wrist camera elements (scene_blocks.xml:74, :104 and "
                ":155) and a skybox visual backdrop, but the bridge serves the cap.world.* integration state and "
                "ctrl vector only (MHS/sdk/src/mhs/bridge/mujoco.py:467-508); no camera stream, rendering or "
                "sensor read is exposed",
                "contact, friction, actuator gain/force, mesh and inertia parameters are those of the committed "
                "MJCF (scene_blocks.xml:73, :78-220, :224-297 and :299-315), including the <contact> exclusions at "
                ":224-297, and were not identified or validated against a physical TRLC DK1; no physical device "
                "was compared, so F3 is not claimed",
                "only the card's models[0], the blocks scene, is served; the dishes scene (scene_dishes.xml) and "
                "the upstream teleop, WebXR, capture and training stacks are not part of this driver",
            ],
        },
    }

