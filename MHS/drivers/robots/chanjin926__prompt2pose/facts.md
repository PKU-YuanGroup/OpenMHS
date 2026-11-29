# Facts and tags for gh.chanjin926/prompt2pose

Every fact cites its source at commit `615098ccc37f2af4e7e1a1ed2d705c5fef279c23`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| ArrayCan-v1 is registered with max_episode_steps=50 | upstream_code | envs/array_can.py:21 |
| The default robot is panda_wristcam, the initial joint-position noise is 0.02, and the task holds 5 cans | upstream_code | envs/array_can.py:27-30 |
| The supported robots are panda_wristcam, panda and fetch | upstream_code | envs/array_can.py:23 |
| The can model is loaded from ../../../assets/models/coke/coke.obj relative to envs/array_can.py | upstream_code | envs/array_can.py:64 |
| The can model is scaled by 0.03 with radius 1 m and height 3.5 m | upstream_code | envs/array_can.py:52-54 |
| Each can has mass 0.5 | upstream_code | envs/array_can.py:59 |
| The can xy positions start from torch.rand((b, 2)) * 0.26 - 0.13 and are sampled in the region [-0.15, -0.15] to [0.15, 0.15] | upstream_code | envs/array_can.py:85-86 |
| Equal spacing passes when at least one of the two smallest pairwise distance gaps is at most 0.01 | upstream_code | envs/array_can.py:111-114 |
| The linear arrangement is tested only for 3 cans, with an area tolerance of 0.001 | upstream_code | envs/array_can.py:116-124 |
| Success requires equal spacing, a linear arrangement and no grasped can | upstream_code | envs/array_can.py:128-131 |
| The dense reaching reward is 2 * (1 - tanh(5 * min_dist)) from the TCP to the nearest can | upstream_code | envs/array_can.py:153-161 |
| When obs_mode contains state the observation adds the TCP pose, each can pose, the TCP-to-can and the can-to-can position vectors | upstream_code | envs/array_can.py:140-150 |
| The base camera is 512x512 with a pi/2 field of view, near plane 0.01 and far plane 100 | upstream_code | envs/array_can.py:36 |
| The robot base is placed at [-0.615, 0, 0] | upstream_code | envs/array_can.py:44 |

Limits: the driver declares none. The `cap.world.step.v1` class bounds `ticks` to 1 to 10000, and the bridge
derives the action from the environment's action space on the sim backend; on the fake, the upstream space comes
from ManiSkill's `BaseEnv` and the Panda agent, which are external to the clone and not stated in it, so the fake
exposes no action space and the step action is an open object with no bounds. No limit is `operator_required`,
because the device is simulated (R0) and nothing in this repository states a physical bound.

Fidelity contract (`driver.py`, `fidelity = {...}`): this is the fake backend's contract. Engine
`ManiSkill:SAPIEN/ArrayCan-v1` names the task family the fake imitates, level F0 (the deployed fake is a kinematic
task model, not the SAPIEN physics), determinism `seeded` with `seed_control` `parameter`, `timestep_ms` 0 because
the clone does not state ManiSkill's control period, `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. The gaps say that the robot, contacts, action/observation arrays, camera images and upstream
dynamics are not modelled and that the fake was never compared with the upstream environment.

Sim backend (`backends["sim"] = make_sim_env`): it executes the pinned `envs/array_can.py` (the decorator at
`envs/array_can.py:21` registers `ArrayCan-v1`) and calls `gymnasium.make("ArrayCan-v1")` with the registered task's
default `panda_wristcam` robot (`envs/array_can.py:27`), `obs_mode="state"` (`envs/array_can.py:142`),
`sim_backend="physx_cpu"`, `render_backend="none"` and `render_mode=None`; ManiSkill's `CPUGymWrapper` only turns the
one-environment batched result into numpy values of the same numbers. `envs/array_can.py:64` resolves the coke model
as `/assets/models/coke/coke.obj` when the pinned tree is at `/src`, so `assets.json` mounts the upstream's own
unchanged `coke.obj`, `coke.mtl` and `coca_cola.jpg` there (`mtllib` at `models/coke/coke.obj:3`, `map_Kd` at
`models/coke/coke.mtl:22`). The default robot's URDF visual materials need a Vulkan device even with
`render_backend="none"`, so `graphics.txt` selects Mesa's software Vulkan driver (lavapipe).

The driver sets `seed = 3` for the bridge's first reset. At the bridge's default seed 0 the task's random placement
already satisfies `is_equally_spaced` (`envs/array_can.py:111-114`; the two smallest gaps differ by 0.0072, within
the 0.01 tolerance), so the first `step` returns `terminated=True` (`envs/array_can.py:128-131`) and the conformance
probe cannot advance. Seed 3 selects an initial placement that is not successful. The task code, physics, reward,
observation and success predicate are unchanged.

Fidelity contract for `--backend sim` (`fidelity_by_backend["sim"]`): engine `sapien:PhysX CPU (physx_cpu) in
ManiSkill 3.0.1, ArrayCan-v1`; level F1 (rigid-body dynamics with contacts, not validated against physical
hardware). `sim.lock.json:33,119` pins ManiSkill 3.0.1 and SAPIEN 3.0.3; the ManiSkill source cited below is that
3.0.1 distribution, not the overlay clone. Determinism is `none` with `seed_control` `parameter`: a reset seed
reaches ManiSkill's main and episode RNG and seeds torch before `_initialize_episode`
(`mani_skill/envs/sapien_env.py:911-922`, `:950-953`), and `envs/array_can.py:85-100` draws the can placement and
orientation from that RNG. `cap.world.seed.v1` stores the seed and the next reset applies it
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1791-1800`, `:2156-2179`). The bridge hash includes the episode count
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761`, `:2225-2228`), and cross-schedule PhysX replay remains unverified.
`timestep_ms` is the 10 ms PhysX physics step: ManiSkill 3.0.1 sets `sim_freq=100` and `control_freq=20`
(`mani_skill/utils/structs/types.py:83-86`), `mani_skill/envs/sapien_env.py:279-282` derives five simulation steps
per control step, and `mani_skill/envs/sapien_env.py:1236` sets `scene.px.timestep = 1.0 / self._sim_freq`; one
`env.step` is a 50 ms control period of five 10 ms PhysX steps (`mani_skill/envs/sapien_env.py:1132-1136`).
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore, no wall-clock pacing. Gaps say the
observation is state only with no camera images, the control period is 50 ms while `timestep_ms` is 10 ms, the
reset seed controls the task's placement draws, the fresh-endpoint trajectory matched, the bridge hash includes
episode count and cross-schedule PhysX replay remains unverified, contact and actuator fidelity are unvalidated
with no friction or solver parameters set by the task, no protocol snapshot is offered, and the model is not
validated against a physical robot.

Safety: simulated R0 device with only `cap.world.*` classes (all R0). The e-stop is the runtime's software latch (no
native stop exists); after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state
stays readable. The simulated Panda arm inside the upstream environment is part of the model; this package cannot
command hardware.

Tags: arraycan, maniskill, sapien, tabletop, reinforcement-learning, simulation, gymnasium
