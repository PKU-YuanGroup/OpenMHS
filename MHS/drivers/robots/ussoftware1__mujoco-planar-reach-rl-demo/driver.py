"""OpenMHS driver for gh.ussoftware1/mujoco-planar-reach-rl-demo: the planar two-link reach MJCF as a simulated world.

A ``MujocoDriver`` is configuration only.  ``model_path`` names the card's ``models[0]``,
``mujoco_planar_reach_rl/assets/planar_reach.xml``, and the bridge loads it with the MuJoCo engine and derives the whole
contract from the model it loads.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [2 numbers]}}``: ``ctrl`` is
``data.ctrl`` of the model's two motors, bounded per actuator by ``actuator_ctrlrange`` (-1 to 1, planar_reach.xml:8
and :48-49), and the bridge writes it before running ``mj_step`` for ``ticks``.  ``cap.world.reset.v1`` calls
``mj_resetData`` + ``mj_forward``.  The world state is the bridge's integration state (``time_ms``, ``qpos``,
``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``), with two hinge coordinates (``shoulder`` and ``elbow``).

The device is simulated (R0): there is no hardware backend and no physical robot is driven.  The MJCF is read from the
read-only clone at the pinned commit and is not copied into this package.  MuJoCo is not installed where the acceptance
gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), which reads the model shape
from the same MJCF but integrates a placeholder motion instead of the engine's physics.  The class-level ``fidelity``
is that stand-in's F0 contract and its ``gaps`` state every difference.  A backend name that ``backends`` does not list
(``sim``) imports the real ``mujoco`` module and loads the same file; ``fidelity_by_backend["sim"]`` is the real
engine's F1 contract.  The fake and the sim backend are different implementations, so an agent can tell the stand-in
from the simulator in the manifest; that path was not run here.

Every Fact cites a line of the clone at commit 863bd473bc478e93cb05bbef22fcbf5905fb977d.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and nothing here ran the MuJoCo engine or a
physical arm.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

MODEL = "mujoco_planar_reach_rl/assets/planar_reach.xml"
ENV = "mujoco_planar_reach_rl/env.py"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/ussoftware1/mujoco-planar-reach-rl-demo/" + MODEL


class PlanarReach(MujocoDriver):
    device_id = "planar-reach"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "MuJoCo planar reach (two-link arm)"
    vendor, model = "ussoftware1", "MuJoCo Planar Reach RL Demo"
    tags = ["mujoco", "planar-arm", "two-link", "robot-arm", "reinforcement-learning", "simulation"]
    facts = [
        Fact("The card's model is the MJCF 'planar_reach', whose root element is '<mujoco model=\"planar_reach\">'",
             source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The model is compiled with angles in radians and autolimits enabled", source="upstream_code",
             ref=f"{MODEL}:2"),
        Fact("The model integrates with the RK4 integrator at a 0.002 s timestep under gravity 0 0 -9.81",
             source="upstream_code", ref=f"{MODEL}:3"),
        Fact("The default joint attributes are armature 0.01, damping 0.8 and limited true; the default motor is "
             "ctrl-limited with ctrlrange -1 to 1", source="upstream_code", ref=f"{MODEL}:5-9"),
        Fact("The shoulder joint turns about the +z axis with the range -3.1416 to 3.1416 rad", source="upstream_code",
             ref=f"{MODEL}:27"),
        Fact("The elbow joint turns about the +z axis with the range -3.1416 to 3.1416 rad", source="upstream_code",
             ref=f"{MODEL}:32"),
        Fact("The arm is two links of 0.25 m: the link bodies sit 0.25 m apart and each capsule spans -0.25 to "
             "0.25 m", source="upstream_code", ref=f"{MODEL}:30-36"),
        Fact("The end effector is the site ee_site at the tip of link2, 0.25 m from the elbow", source="upstream_code",
             ref=f"{MODEL}:37"),
        Fact("The target is the mocap body target_body, placed at 0.45 0.10 0.045; it is not a joint of the arm",
             source="upstream_code", ref=f"{MODEL}:42"),
        Fact("The actuator section declares two motors: shoulder_motor with gear 2.0 and elbow_motor with gear 1.5, "
             "both with ctrlrange -1 to 1", source="upstream_code", ref=f"{MODEL}:47-50"),
        Fact("The environment loads the MJCF with mujoco.MjModel.from_xml_path and creates its state with "
             "mujoco.MjData", source="upstream_code", ref=f"{ENV}:76-77"),
        Fact("The environment's observation is 12 numbers: cos and sin of both joint positions, both joint "
             "velocities, the end-effector xy, the target xy and the target delta", source="upstream_code",
             ref=f"{ENV}:49-51"),
        Fact("The environment's action is the two shoulder and elbow torque commands in [-1, 1]",
             source="upstream_code", ref=f"{ENV}:53-54"),
        Fact("The environment defaults to frame_skip 10, max_episode_steps 250 and a success_threshold of 0.035 m",
             source="upstream_code", ref=f"{ENV}:33-35"),
        Fact("The target is sampled at an angle uniform in -pi to pi and at a radius uniform in 0.18 to 0.48 m",
             source="upstream_code", ref=f"{ENV}:195-198"),
        Fact("A reset draws both joint positions uniformly from -0.35 to 0.35 rad and both joint velocities from a "
             "normal distribution with scale 0.02", source="upstream_code", ref=f"{ENV}:116-117"),
        Fact("Each control step applies the action to data.ctrl and advances frame_skip (10) MuJoCo steps",
             source="upstream_code", ref=f"{ENV}:132-135"),
        Fact("The episode succeeds when the end-effector distance to the target is at or below the success "
             "threshold and truncates at max_episode_steps", source="upstream_code", ref=f"{ENV}:144-146"),
        Fact("The package requires Python 3.10 or newer and depends on mujoco 3.2.0 or newer, gymnasium 1.0.0 or "
             "newer and numpy 1.26 or newer", source="upstream_code", ref="pyproject.toml:10-16"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step or reset is accepted until "
                  "mhs.safety.reset clears the latch, and the integration state stays readable")
    #: The fake backend's contract (the gate serves this backend).  The stand-in in fake.py is not MuJoCo and its
    #: integration is a placeholder, so the level is F0 (driver-authoring.md, the fidelity_by_backend paragraph;
    #: 05-fidelity.md FID-002 and FID-041).  The real simulator's contract is ``fidelity_by_backend["sim"]`` and
    #: does not inherit these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "fake.py draws no random number: mj_resetData restores fixed zeros and mj_step applies the same "
                     "placeholder first-order update for the same ctrl sequence, so a reset repeats the stand-in "
                     "exactly. That repeatability is fake.py's, not MuJoCo's; cap.world.reset.v1 accepts a seed for "
                     "the class contract and ignores it, so no seed selects a different state.",
        },
        #: fake.py parses the model's <option timestep="0.002"/> (planar_reach.xml:3) and steps that value; the
        #: placeholder fraction 0.05 is fake.py's own.
        "timestep_ms": 2.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo: it parses "
            "planar_reach.xml for the 2 ms step, the two hinge coordinates and the two motor ctrlranges and gears, "
            "then moves each joint toward gear * ctrl; it resolves no inertia, contact, friction, damping, armature "
            "or RK4 integration, so no trajectory here is a MuJoCo result",
            "the fake resets to zero qpos and qvel with mj_resetData and does not apply the upstream environment's "
            "seeded start: env.py:109 seeds self.np_random through Gymnasium's reset(seed), and env.py:116-117 draws "
            "the joint positions from -0.35 to 0.35 rad and the velocities from a normal distribution with scale "
            "0.02; env.py:195-206 samples and writes a target the fake never moves",
            "the upstream environment's 12-number observation (env.py:49-51), its reward shaping "
            "(env.py:227-235), its 0.035 m success threshold and truncation (env.py:35, :144-146) and its "
            "frame_skip 10 control period (env.py:33, :134-135) are not served: cap.world.step.v1 advances one "
            "2 ms placeholder step per tick and returns the bridge's {time, qpos, qvel} observation and the world "
            "state {time_ms, qpos, qvel, ctrl, tick, timestep_ms, seed}",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's 2 ms step only; "
            "the environment's render_fps 50 (env.py:57) is a rendering rate, not the integration rate",
            "no rendering, camera, viewer or sensor publication is served, only the integration state (the "
            "upstream render method is env.py:162-178)",
            "snapshot and restore use the stand-in's own integration state (time, qpos, qvel and ctrl), not "
            "MuJoCo's full integration state, and the upstream defines no snapshot or restore",
            "the fake was not compared with MuJoCo and the model is a simulation asset for a two-link planar arm: "
            "no physical robot is modelled or controlled and nothing here was validated against hardware",
        ],
    }
    #: The real simulator's complete contract, served by the real ``mujoco`` module.  The upstream imports MuJoCo
    #: (env.py:24), loads the MJCF with mujoco.MjModel.from_xml_path and creates MjData (env.py:76-77), and steps it
    #: with mujoco.mj_step (env.py:134-135); the model declares the RK4 integrator at a 0.002 s timestep
    #: (planar_reach.xml:3).  The served sim backend is the MuJoCo bridge, which advances only on cap.world.step.v1;
    #: every value below cites the pinned upstream or the SDK bridge that serves it, and the values neither source
    #: states are named in gaps.
    fidelity_by_backend = {
        "sim": {
            #: MuJoCo is the engine: env.py:24 imports it, env.py:76-77 loads MjModel/MjData, env.py:134-135 calls
            #: mujoco.mj_step; planar_reach.xml:1 names the model and :3 sets the integrator and timestep.
            "engine": "mujoco:planar_reach",
            #: F1: the MJCF has a floor plane, masses, joint damping/armature and contact/friction geoms
            #: (planar_reach.xml:3-8, :22-45) integrated by mj_step (env.py:134-135).  No actuator, sensor or noise
            #: model beyond the direct motor ctrl (planar_reach.xml:47-50), so F2 is not claimed; no physical device
            #: was compared, so F3 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                #: No determinism claim: the pinned source states no bit-identical determinism guarantee (its
                #: "reproducible reset and evaluation" at env.py:14 is a seeding intention, not a hash comparison),
                #: this package ran no repeat or replay comparison, and the SDK bridge publishes determinism "none"
                #: for its step and reset (MHS/sdk/src/mhs/bridge/mujoco.py:445).
                "kind": "none",
                "seed_control": "none",
                "notes": "the pinned source states no bit-identical determinism guarantee (its \"reproducible reset "
                         "and evaluation\" at env.py:14 is a seeding intention, not a repeated-hash comparison) and "
                         "this package ran no repeat or replay comparison, so bit-identical state hashes are not "
                         "established and the kind is none.  The served step is mujoco.mj_step with no random draw "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569), as the upstream does (env.py:134-135), and "
                         "the served reset is mj_resetData + mj_forward "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-527), but neither establishes determinism of the "
                         "pinned MuJoCo build, model and options.  The upstream reset(seed) seeds self.np_random "
                         "through Gymnasium's reset (env.py:109) and draws qpos, qvel and the target "
                         "(env.py:116-117, :195-198); the served sim backend is the raw MuJoCo world, not "
                         "PlanarReachEnv, and its reset takes no seed, so no seed reproduces or selects a "
                         "trajectory (seed_control none).",
            },
            #: FID-015 physics timestep: the MJCF sets 0.002 s (planar_reach.xml:3); the bridge reads
            #: model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and steps it with mj_step
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:564-569), as the upstream does (env.py:134-135); the environment's
            #: frame_skip 10 (env.py:33) makes its control period 20 ms, noted in gaps.
            "timestep_ms": 2.0,
            #: The upstream step loops frame_skip mj_step calls and returns without sleeping (env.py:129-137);
            #: render_fps 50 (env.py:57) is a rendering rate.  The bridge's step loop also calls mj_step without
            #: sleeping (MHS/sdk/src/mhs/bridge/mujoco.py:564-569).
            "realtime_factor": 0,
            #: mjData.time advances only inside mj_step (env.py:134-135; MHS/sdk/src/mhs/bridge/mujoco.py:564-569);
            #: the bridge is lockstep.
            "clock": "lockstep",
            #: The upstream reset calls mj_resetData (env.py:110); the served bridge reset calls mj_resetData +
            #: mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), a full reset to the model defaults.
            "reset": "full",
            #: The upstream defines reset (env.py:103) and step (env.py:129) but no snapshot/restore; the SDK
            #: MuJoCo bridge checkpoints mj_getState/mj_setState integration state
            #: (MHS/sdk/src/mhs/bridge/mujoco.py:502, :793; sim.lock.json resolves mujoco 3.17.0), which this
            #: driver serves on the sim backend.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts: mj_step integrates the model's floor plane, masses, joint "
                "damping and armature, and the geoms' contact and friction parameters (planar_reach.xml:3-8, "
                ":22-45; env.py:134-135; MHS/sdk/src/mhs/bridge/mujoco.py:564-569).  There is no actuator, sensor "
                "or noise model beyond the direct motor controls (planar_reach.xml:47-50), so F2 is not claimed",
                "no determinism claim: the pinned source states no bit-identical determinism guarantee (its "
                "\"reproducible reset and evaluation\" at env.py:14 is a seeding intention, not a repeated-hash "
                "comparison) and no repeat or replay comparison was run here, so bit-identical state hashes are not "
                "established (kind none); the SDK MuJoCo bridge publishes determinism none for its step and reset "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:445)",
                "timestep_ms 2.0 is the MJCF physics timestep (planar_reach.xml:3); the upstream environment applies "
                "frame_skip 10 mj_step calls per control step (env.py:33 and :134-135), a 20 ms control period this "
                "raw-world driver does not apply: one cap.world.step.v1 tick is one mj_step of 2 ms "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:564-569)",
                "the served sim backend is the raw MuJoCo world, not PlanarReachEnv: its 12-number observation "
                "(env.py:237-253), reward shaping (env.py:227-235), 0.035 m success threshold and truncation "
                "(env.py:35, :144-146), target sampling (env.py:195-198) and optional domain randomization "
                "(env.py:208-218) are not applied",
                "the upstream reset(seed) seeds self.np_random through Gymnasium's reset (env.py:109) and draws "
                "random qpos and qvel (env.py:116-117) and a target (env.py:195-198); the served reset is "
                "mj_resetData (MHS/sdk/src/mhs/bridge/mujoco.py:526-527) and takes no seed, so the random start "
                "and its seed control are not applied",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep, because mj_step is called as fast as "
                "the command runs (env.py:129-137; MHS/sdk/src/mhs/bridge/mujoco.py:564-569); render_fps 50 "
                "(env.py:57) is a rendering rate, not the integration rate",
                "no rendering, camera, viewer or sensor publication is served; the upstream render method "
                "(env.py:162-178) is not part of this backend",
                "snapshot_restore is the SDK MuJoCo bridge's mj_getState/mj_setState integration checkpoint "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:502, :793), not an upstream method: the upstream defines no "
                "snapshot or restore method (its reset is env.py:103 and its step env.py:129)",
                "no physical planar arm was compared and no validation record exists: F3 is not claimed",
            ],
        },
    }
