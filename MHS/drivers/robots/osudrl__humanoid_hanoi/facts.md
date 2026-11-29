# Facts and tags for gh.osudrl/humanoid_hanoi

Every fact cites its source at commit `64bc880efe38c7a357f57ac2d2bb888334ec0284`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated
from the driver, not from this page.

The package serves the card's first model, the MJCF scene `sim/digit_sim/digit-v3-box-tower-of-hanoi.xml` (`models[0]`),
as a `MujocoDriver`. Digit is the default `--robot` of the upstream evaluation entry point (`eval.py:12`; README.md:47).
The card also lists the g1 and h1 scenes; one `MujocoDriver` serves one model file, so those two are not served by this
package. It reads the model file from the read-only clone; the package copies neither the model nor its assets.

| fact | source | ref |
|---|---|---|
| The card's first model is the MJCF scene digit-v3-box-tower-of-hanoi.xml, whose root element is `<mujoco model='digit'>` | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:1 |
| The model integrates with timestep 0.0005 s, Newton solver, 50 iterations, impratio 20, elliptic cone and gravity 0 0 -9.80665 | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:3 |
| The floating base of the torso is three slide joints (x, y and z, the z joint with ref 1.01) and a ball joint | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:89-92 |
| The scene adds three box bodies (box0, box1 and box2), each with three slide joints and a ball joint | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:360-391 |
| The actuator section has 20 motor actuators, one per named leg and arm joint, with per-motor ctrlrange: hip-roll, shoulder-roll, shoulder-pitch and elbow -1.4125 to 1.4125; hip-yaw and shoulder-yaw -1.5835307242068533 to 1.5835307242068533; hip-pitch -13.557993638726353 to 13.557993638726353; knee -14.457309387714753 to 14.457309387714753; toe-a and toe-b -0.8395188473154137 to 0.8395188473154137 | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:404-423 |
| The joint tree gives 82 qpos and 72 qvel coordinates: the base 3 slides and 1 ball, the three boxes 9 slides and 3 balls, and 30 hinges plus 6 balls in the legs and arms | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:89-387 |
| The equality section has six connect constraints coupling the left and right achilles rods, toe-a rods and toe-b rods | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:394-401 |
| The model has a gyro, an accelerometer and a magnetometer on the torso IMU site, with cutoff 34.9, 157 and 2.5 and noise 0.00173, 0.0396 and 0.001 | upstream_code | sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:425-428 |
| The upstream evaluation entry point defaults --robot to "digit", with "h1" and "g1" as the other choices | upstream_code | eval.py:12 |
| The README names the Digit humanoid robot as the default robot | vendor_doc | README.md:47 |
| The upstream sim_forward advances the model with mj.mj_step(self.model, self.data, nstep=num_steps); it uses nstep=1 when no dt is given | upstream_code | sim/mujoco_sim.py:91-100 |
| MjDigitSim sets simulator_rate = int(1 / model.opt.timestep), 2000 Hz for the 0.0005 s model step | upstream_code | sim/digit_sim/mj_digitsim.py:62 |
| The BoxTowerOfHanoiEnv policy-rate default is 50 Hz | upstream_code | env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:113 |
| For its first two calls BoxTowerOfHanoiEnv advances int(simulator_rate / policy_rate) physics steps per policy step, 40 steps (0.02 s) at the 2000 Hz simulator rate and the 50 Hz policy rate | upstream_code | env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:87-89 |
| BoxTowerOfHanoiEnv seeds numpy's global generator to 24 in its constructor and then sets dynamics_randomization True | upstream_code | env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:44-46 |
| MujocoSim.reset calls mj_resetData, restores its own reset_qpos and calls mj_forward | upstream_code | sim/mujoco_sim.py:74-89 |
| MujocoSim.set_PD computes a torque from kp, the setpoint and the motor positions and writes kd as joint damping | upstream_code | sim/mujoco_sim.py:118-134 |
| MjDigitSim sets torque_delay_cycles 6 and torque_efficiency 1.0 | upstream_code | sim/digit_sim/mj_digitsim.py:15-16 |
| Digit's get_raw_robot_state reads the torso/base/imu-gyro sensor | upstream_code | env/robots/digit/digit.py:101 |
| The interactive evaluation loop sleeps to hold 1/default_policy_rate per policy step | upstream_code | util/evaluation_factory.py:49-50 |

Limits: the driver declares none. The only bound is the bridge's `cap.world.step.v1` input `action.ctrl`, which the
bridge derives from the model itself (one interval per actuator, `actuator_ctrlrange`; source `upstream_code` and the
reference is the model file). The 20 intervals are listed in the actuator fact above: the widest are the knee
+-14.457309387714753 and the hip-pitch +-13.557993638726353, the narrowest the toe +-0.8395188473154137. No limit is
`operator_required`: every numeric bound is stated by the model at the cited lines.

Fidelity contract: the class-level `fidelity` in `driver.py` is the FAKE backend's own contract, because `fake.py` is a
package stand-in for the MuJoCo library and not MuJoCo. It is F0: engine
`analytic:FakeMujoco (stand-in mujoco module, placeholder first-order joint motion, no MuJoCo)`, timestep 0.5 ms read
from the model (`sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:3`), determinism `exact` with `seed_control` `none` (the
stand-in draws no random numbers), `realtime_factor` 0, clock `lockstep`, reset `full`, and snapshot/restore through the
bridge's basic profile. Its gaps say the stand-in has no dynamics, contacts, equality or tendon constraints, sensors or
actuator model, that its reset is not the upstream `reset_qpos`, and that it was not compared with the real engine.

`fidelity_by_backend["sim"]` is the real simulator's separate contract. It is F2: the served bridge loads the same
MJCF and advances it with `mujoco.mj_step` (`MHS/sdk/src/mhs/bridge/mujoco.py:568`; the upstream does the same at
`sim/mujoco_sim.py:100`); the model's rigid bodies, contacts and six connect constraints
(`sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:394-401`) are integrated by mj_step, and the model carries the twenty
motor actuators with gear and ctrlrange (`sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:404-423`) and the three IMU
sensors with cutoff and noise (`sim/digit_sim/digit-v3-box-tower-of-hanoi.xml:425-428`). The upstream PD/torque control
chain (`sim/mujoco_sim.py:102-134`, `env/genericenv.py:239-264`) is not run by the served bridge, and the served state
does not expose the sensor arrays; both are gaps. The timestep is 0.5 ms (`...:3`); `realtime_factor` is 0 because the
served bridge is not paced (the upstream viewer loop sleeps at 50 Hz, `util/evaluation_factory.py:49-50`), clock is
`lockstep`, reset is `full`, and snapshot/restore is true through the SDK bridge's MuJoCo integration-state codec.
Determinism is `none` with `seed_control` `none`: the upstream fixes numpy's seed to 24
(`env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:44`) but exposes no seed input, and the served `mj_resetData` reset
takes none. Its gaps say the served step does not run the upstream control chain, the served reset is the model default
rather than the upstream `reset_qpos`, the upstream computes 40 physics ticks per policy step but its only step loop
applies a zero action for the first two steps (`env/tasks/boxtowerofhanoienv/boxtowerofhanoienv.py:87-89`;
`sim/digit_sim/mj_digitsim.py:62`), sensor arrays are not exposed, there is no wall-clock pacing, and no physical Digit
was compared.

The fake backend (`fake.py`) is a stand-in for the `mujoco` library, not MuJoCo: it parses the MJCF for the actuator
count, control ranges, joint dimensions and time step, but integrates a placeholder first-order motion of each actuated
joint toward its control target. It loads no mesh or texture, resolves no contact, equality or tendon constraint,
simulates none of the three IMU sensors, and was never compared with the real engine. MuJoCo was not installable where
the gate ran (no network, no pip), so the real `sim` backend was not run here; the orchestrator records a new simulator
run in `sim.lock.json` after reviewing this change.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable. No operator-required limit and no hardware stop apply.

Tags: digit, humanoid, hanoi, manipulation, mujoco, simulation, robot
