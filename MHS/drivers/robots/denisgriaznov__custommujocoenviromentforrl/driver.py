"""OpenMHS driver for gh.denisgriaznov/custommujocoenviromentforrl: the BallBalanceEnv MuJoCo model.

A ``MujocoDriver`` is configuration only: ``model_path`` names the MJCF model (the card's ``models[0]``,
``assets/ball_balance.xml``) and the bridge derives the whole contract from the model it loads.  ``cap.world.step.v1``
takes ``{ticks, action}`` with ``action.ctrl`` bounded per actuator by the model's ``actuator_ctrlrange`` (the two
``general`` actuators ``act_x`` and ``act_y`` each accept -1 to 1; ``assets/ball_balance.xml:25-27``), and
``cap.world.reset.v1`` takes ``{seed}`` and restores the model defaults.  The device is simulated (R0): no hardware
backend, no e-stop path to a machine and no operator-required limit.

The upstream repository is a Gymnasium/MuJoCo ball-balancing example.  ``BallBalanceEnv`` (ball_balance_env.py:9)
wraps the same model with a 10-value observation, a constant reward and its own episode end; this package serves the
underlying MuJoCo world named by the card's ``family: mujoco`` and ``helper: MujocoDriver``, so the bridge's
observation is the simulator's time/qpos/qvel and the environment's reward, termination and observation slicing are
not applied (fidelity ``gaps``).  The card's entry symbol was confirmed in the clone (ball_balance_env.py:9).

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py): it parses the MJCF for the joint count, actuator count, control ranges and start positions but integrates
a placeholder motion, not MuJoCo's physics.  Its F0 contract is the class-level ``fidelity`` below.  A backend name
that ``backends`` does not list (``sim``) imports the real ``mujoco`` library and loads the same model file;
``fidelity_by_backend["sim"]`` is that simulator's own F1 contract.  That path was not run here.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL = "assets/ball_balance.xml"
MODEL_PATH = "../../../../robots/denisgriaznov/custommujocoenviromentforrl/" + MODEL
ENV = "ball_balance_env.py"
VIEWER = "model_viewer.py"
README = "README.md"


class BallBalance(MujocoDriver):
    device_id = "ball-balance"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "BallBalanceEnv MuJoCo model (ball balancing)"
    vendor, model = "denisgriaznov", "CustomMuJoCoEnviromentForRL"
    tags = ["ball-balance", "mujoco", "reinforcement-learning", "simulation", "world-model"]
    facts = [
        Fact("The repository is an example of creating a custom MuJoCo model and training a reinforcement-learning "
             "agent with the Gymnasium shell and StableBaselines", source="vendor_doc", ref=f"{README}:3"),
        Fact("The README describes a ball-balancing environment with a 10-value observation (position and speed for "
             "rotating the platform along two axes and moving the ball along three axes), a reward of 1 per step "
             "and episodes of 500 steps by default", source="vendor_doc", ref=f"{README}:12"),
        Fact("BallBalanceEnv subclasses gymnasium's MujocoEnv and utils.EzPickle", source="upstream_code",
             ref=f"{ENV}:9"),
        Fact("BallBalanceEnv loads the MJCF model at os.path.abspath('assets/ball_balance.xml') and constructs "
             "MujocoEnv with frame_skip 5", source="upstream_code", ref=f"{ENV}:25-28"),
        Fact("The observation space is an unbounded 10-value Box of float64", source="upstream_code",
             ref=f"{ENV}:23"),
        Fact("The default episode length is 500 steps", source="upstream_code", ref=f"{ENV}:20"),
        Fact("The environment returns a constant reward of 1.0 and terminates when the observation is not finite "
             "or its third value obs[2] is below 0", source="upstream_code", ref=f"{ENV}:36-44"),
        Fact("The environment truncates once step_number exceeds episode_len", source="upstream_code",
             ref=f"{ENV}:43"),
        Fact("The environment's observation concatenates the ball's first three qpos values, its first three qvel "
             "values, and the qpos and qvel of rotate_x and rotate_y", source="upstream_code", ref=f"{ENV}:62-68"),
        Fact("The model's box body has two hinge joints rotate_x and rotate_y on the x and y axes, each with range "
             "-.25 to .25 and damping 20", source="upstream_code", ref=f"{MODEL}:13-16"),
        Fact("The model's ball body has a freejoint named ball and a sphere geom of radius .05", source="upstream_code",
             ref=f"{MODEL}:18-20"),
        Fact("The model has two general actuators, act_x on rotate_x and act_y on rotate_y, each with ctrlrange -1 "
             "to 1 and gainprm '1000 0 0'", source="upstream_code", ref=f"{MODEL}:25-27"),
        Fact("model_viewer.py loads the XML with mujoco.MjModel.from_xml_path, creates mujoco.MjData, steps with "
             "mujoco.mj_step and reads model.opt.timestep", source="upstream_code", ref=f"{VIEWER}:21-33"),
        Fact("The model's worldbody has a plane floor geom plus box and sphere geoms and a free ball joint, so "
             "MuJoCo resolves contacts between the ball, the platform and the floor", source="upstream_code",
             ref=f"{MODEL}:11-20"),
        Fact("The model XML has no <option timestep>: its top-level elements are only asset, worldbody and actuator",
             source="upstream_code", ref=f"{MODEL}:1-29"),
        Fact("BallBalanceEnv declares render_fps 100 and passes frame_skip 5 to MujocoEnv", source="upstream_code",
             ref=f"{ENV}:16-28"),
        Fact("BallBalanceEnv.reset_model adds uniform noise in [-0.01, 0.01] to every qpos and qvel value from "
             "self.np_random", source="upstream_code", ref=f"{ENV}:50-56"),
        Fact("model_viewer.py paces only its interactive viewer with time.sleep(model.opt.timestep - elapsed); the "
             "environment's step does not sleep", source="upstream_code", ref=f"{VIEWER}:28-35"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2; the gate serves this backend).  The stand-in parses
    #: the MJCF but never calls ``mujoco.mj_step``, so it has no dynamics and is F0 even though the upstream model is
    #: a MuJoCo world.  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; it does not
    #: inherit these gaps.
    fidelity = {
        # Not MuJoCo: the upstream step is mujoco.mj_step (model_viewer.py:31), reached through Gymnasium's
        # MujocoEnv.do_simulation (ball_balance_env.py:9 and :38).  fake.py integrates placeholder hinge motion and
        # free fall instead.
        "engine": "analytic:FakeMujoco (pure-Python MJCF stand-in, no MuJoCo physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "The stand-in has no random draw and no seed input; mj_resetData restores its own defaults, so "
                     "the same reset and step sequence repeats exactly.  Upstream BallBalanceEnv.reset_model draws "
                     "uniform noise from self.np_random (ball_balance_env.py:50-56), which Gymnasium's reset(seed) "
                     "would seed, but the bridge's reset is mj_resetData and the fake does not apply it.",
        },
        # Placeholder: MuJoCo's library default when the model sets no <option timestep>
        # (assets/ball_balance.xml:1-29).  fake.py keeps the same number and marks it there.
        "timestep_ms": 2,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the stand-in never calls mujoco.mj_step (the upstream step is model_viewer.py:31 "
            "and Gymnasium's do_simulation from ball_balance_env.py:38); it parses the MJCF for the joint count, "
            "actuator count, control ranges and start positions and integrates a placeholder first-order hinge "
            "motion plus a placeholder free fall, with no contacts, friction, actuator forces, sensors or noise",
            "timestep_ms 2 is a placeholder for MuJoCo's library default because the model states no <option "
            "timestep> (assets/ball_balance.xml:1-29); the stand-in does not integrate MuJoCo's physics",
            "the bridge serves the raw MuJoCo world: observation is the simulator's time/qpos/qvel and the state "
            "adds ctrl/tick/timestep/seed; BallBalanceEnv's 10-value observation selection, constant reward 1.0, "
            "obs[2] < 0 termination, 500-step truncation and noisy reset (ball_balance_env.py:20-44, :50-56, "
            ":62-68) are not applied by this driver",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only; the upstream "
            "environment's step does not sleep (ball_balance_env.py:36-44), and the viewer's sleep "
            "(model_viewer.py:33-35) is not served",
            "no rendering, camera or visualisation is offered; the MJCF's camera, texture and light are part of the "
            "model tree but are not rendered by the bridge",
            "snapshot and restore use the bridge's fallback copy of time/qpos/qvel/ctrl (the stand-in has no "
            "mj_getState/mj_setState), so a restore is not the full integration state of the real engine",
            "the fake was not compared with MuJoCo and no physical device was compared: F3 is not claimed",
        ],
    }
    #: The SIM backend's own contract: this backend (not listed in ``backends``) imports the real ``mujoco``
    #: library and loads the same MJCF.  The entry replaces the fake contract for that backend (top-level merge
    #: after the common ``fidelity``), so an agent is told the engine, level and gaps it is actually driving.
    fidelity_by_backend = {
        "sim": {
            # The real library is MuJoCo and this is an MJCF model: assets/ball_balance.xml:1 is <mujoco>, and
            # model_viewer.py:21 loads it with MjModel.from_xml_path then model_viewer.py:31 advances it with
            # mujoco.mj_step.  The SDK MujocoBridge loads the same file for a backend that backends does not name.
            "engine": "mujoco:assets/ball_balance.xml",
            # F1: rigid-body dynamics with contacts.  The model has a plane floor and box and sphere geoms
            # (assets/ball_balance.xml:11-20) integrated by mj_step (model_viewer.py:31); its two general actuators
            # are direct-force gains (assets/ball_balance.xml:25-27) and it declares no sensor or noise model.  No
            # physical device was compared: not F2 or F3.
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim.  The served step is mujoco.mj_step with no random "
                         "draw (model_viewer.py:31; MHS/sdk/src/mhs/bridge/mujoco.py:564-569) and the served reset "
                         "is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-527), but no same-state "
                         "repeated-hash comparison was run and the clone does not establish determinism of the "
                         "pinned MuJoCo build, model and options.  The only upstream random draw is "
                         "BallBalanceEnv.reset_model's self.np_random uniform noise (ball_balance_env.py:50-56), "
                         "which this raw-world driver does not apply; cap.world.reset.v1 accepts a seed for the "
                         "class contract but the reset does not use it, so seed_control is none",
            },
            # The pinned source states no physics timestep: assets/ball_balance.xml:1-29 has no <option timestep>
            # (its top-level elements are only asset, worldbody and actuator), model_viewer.py:33 reads
            # model.opt.timestep without a number, and BallBalanceEnv's render_fps 100 and frame_skip 5
            # (ball_balance_env.py:16,25-28) are a 10 ms control period, not the integrator step.  timestep_ms is
            # 0 because no upstream line states the step; the bridge reports the effective model.opt.timestep.
            "timestep_ms": 0.0,
            # The bridge steps mj_step in a loop with no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); the
            # upstream environment's step does not sleep either (ball_balance_env.py:36-44).
            # model_viewer.py:33-35 sleeps only for its interactive viewer.
            "realtime_factor": 0,
            # Simulated time advances only inside mj_step (model_viewer.py:30-32); the bridge is lockstep.
            "clock": "lockstep",
            # The bridge's reset calls mj_resetData and mj_forward, clearing time, qpos, qvel and ctrl
            # (MHS/sdk/src/mhs/bridge/mujoco.py:522-529); the model supplies the defaults
            # (assets/ball_balance.xml:13-20).
            "reset": "full",
            # The SDK's MujocoBridge checkpoints MuJoCo's integration state with mj_getState/mj_setState when the
            # installed library provides them (requirements.txt:22 pins mujoco 3.1.4; bridge mujoco.py:488-502 and
            # :785-812).  The upstream itself defines no capture or restore of its state.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the model's plane floor, platform box and ball "
                "sphere (assets/ball_balance.xml:11-20 and model_viewer.py:31).  Contacts and the hinge damping 20 "
                "are the model file's (assets/ball_balance.xml:14-16); contact friction is MuJoCo's default because "
                "the XML states none.  The two general actuators are direct-force gains with ctrlrange -1 to 1 and "
                "gainprm '1000 0 0' (assets/ball_balance.xml:25-27), and no sensor or noise model is declared, so "
                "F2 is not claimed",
                "the pinned source does not state the physics timestep: assets/ball_balance.xml:1-29 has no "
                "<option timestep>, model_viewer.py:33 reads model.opt.timestep without a number, and "
                "BallBalanceEnv's render_fps 100 and frame_skip 5 (ball_balance_env.py:16,25-28) are a 10 ms "
                "control period, not the integrator step.  timestep_ms is 0 because no upstream line states the "
                "step; the bridge reports the effective model.opt.timestep in the world state",
                "the bridge serves the raw MuJoCo world, not BallBalanceEnv: observation selection "
                "(ball_balance_env.py:62-68), constant reward 1.0, obs[2] < 0 termination and truncation when the "
                "step counter exceeds 500 (first at step 501; episode_len 500 at ball_balance_env.py:20, the counter "
                "starts at 0 at :32, increments at :39, and truncates when step_number > episode_len at :43) are not "
                "applied",
                "the upstream reset_model adds uniform noise to qpos and qvel from self.np_random "
                "(ball_balance_env.py:50-56); the served reset is mj_resetData and does not use a seed, so the "
                "noise and seed control are not applied",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; the SDK bridge calls mj_step in a loop "
                "with no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569), and the upstream environment's step does "
                "not sleep (ball_balance_env.py:36-44).  The sleep in model_viewer.py:33-35 belongs to the "
                "interactive viewer, not this backend",
                "no rendering, camera or visualisation is offered; the MJCF's camera, texture and light "
                "(assets/ball_balance.xml:3-12) are loaded but not rendered",
                "snapshot_restore is the SDK bridge's MuJoCo integration-state checkpoint and needs the installed "
                "MuJoCo to provide mj_getState/mj_setState; the upstream defines no state capture or restore, and "
                "the checkpoint is not a determinism guarantee",
                "no physical device was compared and no validation record exists: F3 is not claimed",
            ],
        },
    }
