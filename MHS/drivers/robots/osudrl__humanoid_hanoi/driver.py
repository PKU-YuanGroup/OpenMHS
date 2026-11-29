"""OpenMHS driver for gh.osudrl/humanoid_hanoi: the Digit box-tower-of-Hanoi MuJoCo scene (a MuJoCo family driver).

A MujocoDriver is configuration only: ``model_path`` names the card's first model (``models[0]``,
``sim/digit_sim/digit-v3-box-tower-of-hanoi.xml``) and the bridge derives the whole contract from the MJCF it loads.
The step action is ``data.ctrl``, bounded per actuator by the model's ``actuator_ctrlrange`` (20 motors, one per named
leg and arm joint), and the state is the integration state of the model (``time_ms``, ``qpos``, ``qvel``, ``ctrl``)
plus the tick count; ``cap.world.reset.v1`` resets the data to the model defaults.  The device is simulated (R0): there
is no hardware backend, no e-stop path to a machine and no operator-required limit.

The card's ``models`` also lists the g1 and h1 MJCF scenes; this package serves the first one (Digit, the default
``--robot`` of the upstream evaluation entry point) because one MujocoDriver serves one model file.

The gate cannot install MuJoCo where it runs, so the ``fake`` backend is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same model file for the model shape (actuator count, control ranges, joint dimensions, time
step) but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is therefore the fake
backend's own F0 contract; the real simulator's contract is ``fidelity_by_backend["sim"]`` (F2: MuJoCo steps the same
MJCF with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real ``mujoco``
module and loads the same file; that path was not run here.

The model file is read from the read-only upstream clone at the pinned commit (it is never copied into this package
and never imported).  Every Fact cites a line of it at commit 64bc880efe38c7a357f57ac2d2bb888334ec0284.  This package
is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "sim/digit_sim/digit-v3-box-tower-of-hanoi.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/osudrl/humanoid_hanoi/" + MODEL
DIGIT_SIM = "sim/digit_sim/mj_digitsim.py"
MUJOCO_SIM = "sim/mujoco_sim.py"
ENV = "env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py"
EVAL_LOOP = "util/evaluation_factory.py"
DIGIT_ROBOT = "env/robots/digit/digit.py"


class DigitHanoi(MujocoDriver):
    device_id = "digit-hanoi"
    model_path = MODEL_PATH
    backends = {"fake": FakeMujoco}
    display_name = "Digit v3 box tower of Hanoi (MuJoCo model)"
    vendor, model = "OSU Dynamic Robotics Laboratory", "Digit v3 (box tower of Hanoi)"
    tags = ["digit", "humanoid", "hanoi", "manipulation", "mujoco", "simulation", "robot"]
    facts = [
        Fact("The card's first model is the MJCF scene digit-v3-box-tower-of-hanoi.xml, whose root element is "
             "<mujoco model='digit'>", source="upstream_code", ref=f"{MODEL}:1"),
        Fact("The model integrates with timestep 0.0005 s, Newton solver, 50 iterations, impratio 20, elliptic cone "
             "and gravity 0 0 -9.80665", source="upstream_code", ref=f"{MODEL}:3"),
        Fact("The floating base of the torso is three slide joints (x, y and z, the z joint with ref 1.01) and a "
             "ball joint", source="upstream_code", ref=f"{MODEL}:89-92"),
        Fact("The scene adds three box bodies (box0, box1 and box2), each with three slide joints and a ball joint",
             source="upstream_code", ref=f"{MODEL}:360-391"),
        Fact("The actuator section has 20 motor actuators, one per named leg and arm joint, with per-motor ctrlrange: "
             "hip-roll, shoulder-roll, shoulder-pitch and elbow -1.4125 to 1.4125; hip-yaw and shoulder-yaw "
             "-1.5835307242068533 to 1.5835307242068533; hip-pitch -13.557993638726353 to 13.557993638726353; "
             "knee -14.457309387714753 to 14.457309387714753; toe-a and toe-b -0.8395188473154137 to "
             "0.8395188473154137", source="upstream_code", ref=f"{MODEL}:404-423"),
        Fact("The joint tree gives 82 qpos and 72 qvel coordinates: the base 3 slides and 1 ball, the three boxes 9 "
             "slides and 3 balls, and 30 hinges plus 6 balls in the legs and arms", source="upstream_code",
             ref=f"{MODEL}:89-387"),
        Fact("The equality section has six connect constraints coupling the left and right achilles rods, toe-a rods "
             "and toe-b rods", source="upstream_code", ref=f"{MODEL}:394-401"),
        Fact("The model has a gyro, an accelerometer and a magnetometer on the torso IMU site, with cutoff 34.9, 157 "
             "and 2.5 and noise 0.00173, 0.0396 and 0.001", source="upstream_code", ref=f"{MODEL}:425-428"),
        Fact("The upstream evaluation entry point defaults --robot to \"digit\", with \"h1\" and \"g1\" as the other "
             "choices", source="upstream_code", ref="eval.py:12"),
        Fact("The README names the Digit humanoid robot as the default robot", source="vendor_doc",
             ref="README.md:47"),
        Fact("The upstream sim_forward advances the model with mj.mj_step(self.model, self.data, nstep=num_steps); "
             "it uses nstep=1 when no dt is given", source="upstream_code", ref=f"{MUJOCO_SIM}:91-100"),
        Fact("MjDigitSim sets simulator_rate = int(1 / model.opt.timestep), 2000 Hz for the 0.0005 s model step",
             source="upstream_code", ref=f"{DIGIT_SIM}:62"),
        Fact("The BoxTowerOfHanoiEnv policy-rate default is 50 Hz", source="upstream_code", ref=f"{ENV}:113"),
        Fact("For its first two calls BoxTowerOfHanoiEnv advances int(simulator_rate / policy_rate) physics steps per "
             "policy step, 40 steps (0.02 s) at the 2000 Hz simulator rate and the 50 Hz policy rate",
             source="upstream_code", ref=f"{ENV}:87-89"),
        Fact("BoxTowerOfHanoiEnv seeds numpy's global generator to 24 in its constructor and then sets "
             "dynamics_randomization True", source="upstream_code", ref=f"{ENV}:44-46"),
        Fact("MujocoSim.reset calls mj_resetData, restores its own reset_qpos and calls mj_forward",
             source="upstream_code", ref=f"{MUJOCO_SIM}:74-89"),
        Fact("MujocoSim.set_PD computes a torque from kp, the setpoint and the motor positions and writes kd as "
             "joint damping", source="upstream_code", ref=f"{MUJOCO_SIM}:118-134"),
        Fact("MjDigitSim sets torque_delay_cycles 6 and torque_efficiency 1.0", source="upstream_code",
             ref=f"{DIGIT_SIM}:15-16"),
        Fact("Digit's get_raw_robot_state reads the torso/base/imu-gyro sensor", source="upstream_code",
             ref=f"{DIGIT_ROBOT}:101"),
        Fact("The interactive evaluation loop sleeps to hold 1/default_policy_rate per policy step",
             source="upstream_code", ref=f"{EVAL_LOOP}:49-50"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0).  ``backends["fake"]`` is this package's stand-in
    #: ``mujoco`` module (fake.py), not MuJoCo: it parses the same MJCF for the actuator count, ctrlranges, joint
    #: dimensions and the 0.5 ms step, then moves each actuated joint by a placeholder first-order fraction toward
    #: its control target.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below; it does not
    #: inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: its mj_resetData restores the model's joint defaults "
                     "and its mj_step applies the same first-order update for the same ctrl sequence, so a run "
                     "repeats exactly. The bridge's reset accepts a seed for the class contract but does not use "
                     "it. That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads <option timestep='0.0005'> at model:3 and advances data.time by it.
        "timestep_ms": 0.5,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "MJCF for the 20 motor actuators and ctrlranges (model:404-423), the 82 qpos / 72 qvel joint tree "
            "(model:89-387) and the 0.5 ms option step (model:3), then moves each directly actuated joint by a "
            "placeholder first-order fraction toward its control target; it computes no inertia, torque, contact, "
            "friction, equality, tendon or actuator dynamics",
            "no mesh or texture of the stl asset directory is loaded and no contact, equality or tendon constraint "
            "is resolved; the six connect constraints (model:394-401) and the three box bodies (model:360-391) are "
            "not simulated",
            "the 20 motors are MuJoCo gear motors; the fake ignores the model's gear and joint limits and the "
            "upstream PD/torque control chain, so a control value drives the joint coordinate directly",
            "the gyro, accelerometer and magnetometer (model:425-428) are not simulated, so no sensor or noise model "
            "contributes to the state",
            "the fake reset restores the model's joint defaults and ignores the reset seed; the upstream reset sets "
            "its own reset_qpos (sim/digit_sim/mj_digitsim.py:38-57) after mj_resetData (sim/mujoco_sim.py:74-89), "
            "which the stand-in does not parse",
            "the stand-in declares no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile: time, qpos, qvel and ctrl are restored, not MuJoCo's full integration state",
            "MuJoCo itself was not importable where the gate ran, so the stand-in was not compared with the real "
            "engine",
            "no physical Digit robot is modelled and nothing was validated against the hardware",
            "the package serves the card's first model only; the g1 and h1 MJCF scenes are separate models",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F2; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library and steps the same model with ``mujoco.mj_step``
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:568; the upstream does the same at sim/mujoco_sim.py:100).  Each value
    #: cites the upstream line or the SDK bridge line that states it; where neither states it, the gaps say so
    #: rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The served bridge loads the MJCF (MHS/sdk/src/mhs/bridge/mujoco.py:164) and calls
            # mujoco.mj_step (MHS/sdk/src/mhs/bridge/mujoco.py:568); the upstream does the same
            # (sim/mujoco_sim.py:100), and the model is <mujoco model='digit'> (model:1).
            "engine": "mujoco:digit (mujoco.mj_step on sim/digit_sim/digit-v3-box-tower-of-hanoi.xml)",
            # F2: mj_step integrates the model's rigid bodies, contacts and six connect constraints
            # (model:394-401); the model carries twenty motor actuators with gear and ctrlrange
            # (model:404-423) and three IMU sensors with cutoff and noise (model:425-428).  The upstream
            # PD/torque control chain (sim/mujoco_sim.py:102-134, env/genericenv.py:239-264) is not run by
            # the served bridge (see gaps).  F3 is not claimed: no physical device was compared.
            "fidelity_level": "F2",
            "determinism": {
                # The upstream fixes numpy's global seed to 24 in the environment constructor
                # (env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:44) and exposes no seed input; the served
                # bridge reset is mj_resetData and takes no seed (MHS/sdk/src/mhs/bridge/mujoco.py:526-529).
                "kind": "none",
                "seed_control": "none",
                "notes": "the upstream environment calls np.random.seed(24) once in its constructor "
                         "(env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:44) and draws its reset "
                         "randomization from numpy's global generator (env/tasks/boxtowerofhanoienv/"
                         "boxtowerofhanoienv.py:148-228); it exposes no seed parameter, so a caller cannot "
                         "select the seed, and the pinned clone states no bit-identical replay guarantee. The "
                         "served backend steps the MJCF directly with the bridge's mj_resetData reset "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529), which takes no seed, and the bridge "
                         "advertises determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:445)",
            },
            # model:3 sets timestep='0.0005'; the bridge reads model.opt.timestep
            # (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and runs one mj_step per tick
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568).  The upstream simulator_rate is
            # int(1/model.opt.timestep) (sim/digit_sim/mj_digitsim.py:62) and the policy-rate default is
            # 50 Hz (env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:113); its step computes 40 physics
            # steps per policy step (env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:87-89), but that
            # call is for the first two steps with a zero action, so the served one-tick step needs
            # ticks=40 for the nominal 0.02 s period (see gaps).
            "timestep_ms": 0.5,
            # The served bridge does not pace to the wall clock; it steps as fast as the command arrives
            # (MHS/sdk/src/mhs/bridge/mujoco.py:546-570).  The upstream interactive evaluation sleeps to
            # hold 1/default_policy_rate per policy step (util/evaluation_factory.py:28, :49-50); that
            # pacing is the viewer loop, not the served backend.
            "realtime_factor": 0,
            # Simulated time advances only inside the served step's mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:568), and the model declares no clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward: full model defaults (qpos, qvel, ctrl, time)
            # (MHS/sdk/src/mhs/bridge/mujoco.py:526-527).  Upstream MujocoSim.reset does the same reset and
            # then sets its own reset_qpos and calls mj_forward (sim/mujoco_sim.py:74-89).
            "reset": "full",
            # The clone states no snapshot or restore API (its only full state reset is MujocoSim.reset,
            # sim/mujoco_sim.py:74-89); what this driver serves is the SDK bridge's MuJoCo integration-state
            # codec (mj_getState/mj_setState of the installed mujoco,
            # MHS/sdk/src/mhs/bridge/mujoco.py:500-506, :635-637, :790-796), which the gaps qualify.
            "snapshot_restore": True,
            "gaps": [
                "the served step writes data.ctrl directly and runs mj_step "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:568); the model's twenty motor actuators "
                "carry gear and ctrlrange (model:404-423), but the upstream's control chain is not run: set_PD "
                "with kp/kd (sim/mujoco_sim.py:118-134; sim/digit_sim/mj_digitsim.py:65-68), the six-cycle torque "
                "buffer and torque_efficiency (sim/digit_sim/mj_digitsim.py:15-16; sim/mujoco_sim.py:102-116), "
                "or the speed-dependent torque limit (sim/mujoco_sim.py:109-112)",
                "the served reset restores the mj_resetData model defaults with mj_forward; the upstream reset "
                "sets its own reset_qpos (sim/digit_sim/mj_digitsim.py:38-57) after mj_resetData "
                "(sim/mujoco_sim.py:74-89), so the initial pose is not the upstream evaluation pose",
                "the upstream environment computes int(simulator_rate/policy_rate)=40 physics steps per policy "
                "step (env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:87-89; simulator_rate "
                "sim/digit_sim/mj_digitsim.py:62; policy-rate default 50 Hz "
                "env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:113), a nominal 0.02 s control period, but "
                "its only step loop applies a zero action and runs only while time_step < 2 (lines 87-89); the "
                "served step is one 0.5 ms physics tick, so a client must send ticks=40 to match that period",
                "no wall-clock pacing: realtime_factor 0; the upstream interactive evaluation sleeps to hold "
                "1/default_policy_rate per policy step (util/evaluation_factory.py:28, :49-50), which is its "
                "viewer loop, not this backend",
                "the upstream randomizes target positions, box sizes, masses and friction from numpy's global "
                "generator after a fixed np.random.seed(24) (env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:44 "
                "and :148-228) and sets dynamics_randomization True (env/tasks/boxtowerofhanoienv/"
                "boxtowerofhanoienv.py:46; env/genericenv.py:211-225); the served backend loads the MJCF as written "
                "and never runs that environment, so none of that randomization applies and no seed is used",
                "the served state is time, qpos, qvel and ctrl; mj_step computes the model's gyro, "
                "accelerometer and magnetometer with cutoff 34.9/157/2.5 and noise 0.00173/0.0396/0.001 "
                "(model:425-428), and the upstream reads the gyro (env/robots/digit/digit.py:101), but the "
                "sensor arrays are not exposed; snapshot/restore is the SDK bridge's MuJoCo integration-state "
                "codec (the clone has no snapshot API), which does not certify callbacks, plugins, RNG or "
                "hardware fidelity",
                "only the card's first model (Digit) is served; the g1 and h1 MJCF scenes are separate models, "
                "and no physical device is driven or compared",
            ],
        },
    }
