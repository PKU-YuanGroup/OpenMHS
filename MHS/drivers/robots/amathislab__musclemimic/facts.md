# Facts and tags for gh.amathislab/musclemimic

Every fact cites its source at commit `47b653db2bce25de834360d2ee6b2dd88142bd78`: `vendor_doc` (text in the clone)
or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| MyoFullBody is a concrete MuJoCo environment class of a full-body humanoid model with muscle actuation, deriving from LocoEnv | upstream_code | musclemimic/environments/humanoids/myofullbody.py:17-22 |
| The repository's base class for MuJoCo environments is its own Mujoco class, declared at loco_mujoco/core/mujoco_base.py:44 | upstream_code | loco_mujoco/core/mujoco_base.py:44-46 |
| The constructor defaults are timestep 0.002 s, n_substeps 5 and disable_fingers True | upstream_code | musclemimic/environments/humanoids/myofullbody.py:56-58 |
| The action specification is every actuator name of the model, in the model's actuator order | upstream_code | musclemimic/environments/humanoids/myofullbody.py:394-407 |
| Every muscle actuator's control range is set to [-1, 1] with ctrllimited True | upstream_code | musclemimic/environments/humanoids/myofullbody.py:317-322 |
| The default control function normalizes the agent action space to [-1, 1] and rescales it to the actuator range | upstream_code | loco_mujoco/core/control_functions/default.py:24-90 |
| When disable_fingers is true the environment deletes the finger joints, finger muscles and their tendons | upstream_code | musclemimic/environments/humanoids/myofullbody.py:157-301 |
| The README model table lists MyoFullBody as free-root with 123 joints, 416 muscles and 72 DoFs, or 83 joints, 354 muscles and 32 DoFs with finger muscles disabled | vendor_doc | README.md:45-50 |
| The default model XML path is resolved by musclemimic_models.get_xml_path('myofullbody'), a separate package from this clone | upstream_code | musclemimic/environments/humanoids/myofullbody.py:449-453 |
| musclemimic_models is a declared runtime dependency of the project | upstream_code | pyproject.toml:70 |
| The environment registry registers MyoFullBody when the humanoids package is imported | upstream_code | musclemimic/environments/humanoids/__init__.py:1-9 |
| LocoEnv.reset forwards to the MuJoCo reset with a JAX key and returns the initial observation | upstream_code | musclemimic/environments/base.py:687-701 |
| The MuJoCo reset restores the data with mj_resetData and mj_forward and returns the initial observation | upstream_code | loco_mujoco/core/mujoco_base.py:194-228 |
| The MuJoCo reset installs the AdditionalCarry that step replaces and reads, so the environment has to be reset before its first step | upstream_code | loco_mujoco/core/mujoco_base.py:194-245 |
| The MuJoCo step preprocesses the action, writes data.ctrl, runs mj_step for n_substeps and returns observation, reward, absorbing, done and info | upstream_code | loco_mujoco/core/mujoco_base.py:230-288 |
| done is absorbing or the current step count reaches the configured episode horizon | upstream_code | loco_mujoco/core/mujoco_base.py:378-398 |
| The default episode horizon is 1000 steps | upstream_code | loco_mujoco/core/mujoco_base.py:80-85 |
| The environment timestep is model.opt.timestep and one environment step advances simulation_dt times n_intermediate_steps times n_substeps | upstream_code | loco_mujoco/core/mujoco_base.py:1315-1333 |

## Shape and limits

The card proposes a `MujocoDriver`, but this clone ships no MJCF and the card's `models` list is empty. The model is
supplied at runtime by the separate `musclemimic_models` package (`myofullbody.py:449-453`). The entry symbol is the
environment class, whose primary interface is `reset(key)` and `step(action)`; its spaces are exposed only through
`env.info` (`mujoco_base.py:158`, `:1296-1303`), not as `action_space`/`observation_space` attributes. The package is
therefore a direct `Driver` (see `RESULT.json`, DEVIATION FROM THE CARD) with two bound classes:
`cap.world.step.v1` and `cap.world.reset.v1`.

Limits: `action.values` is bounded to [-1, 1] per element, the control range the environment sets on every muscle
actuator (`myofullbody.py:317-322`). The vector length is model-dependent: the action specification takes every
actuator name (`myofullbody.py:394-407`), and the README lists 354 muscles with finger muscles disabled
(`README.md:48`), but this driver does not hard-code a length. The upstream control function rescales the row with
NumPy broadcasting (`loco_mujoco/core/control_functions/default.py:85-90` and `:104-116`), so a one-element row is
broadcast over every actuator and a row that matches neither one element nor the actuator count fails in the
native call. No `operator_required` limit is needed and no `site-limits.example.json` is shipped. The device is
simulated (R0).

## Backends and fidelity contract

`backends["fake"]` is the package's pure Python stand-in and the default view; its contract is engine
`analytic:FakeMyoFullBody`, level F0, timestep 10 ms (0.002 s times 5 substeps per environment step,
`myofullbody.py:56-57` and `mujoco_base.py:1326-1333`), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. Determinism is `none`: the native reset takes a JAX key, the driver passes no key, and no
operator seed selects a trajectory.

`backends["sim"]` is `_build_sim_env`, which imports the upstream `MyoFullBody` class, builds the default model
(`myofullbody.py:17-22` and `:54-58`, model path `:449-453`) and calls its own `reset()` once. The reset is required
before the first step because the constructor leaves `_additional_carry` unset: `Mujoco.reset` installs it
(`mujoco_base.py:212`) and `Mujoco.step` replaces and reads it (`:244-245`). The returned object is the upstream
environment unchanged. The first recorded simulator run was on 2026-11-28 PST; the saved joint report from that
evening records completed reset and step checks. The present `sim.lock.json` (checked_at 2026-11-29) is the record
of the simulator run made after the corrections.

The sim contract is published through `fidelity_by_backend["sim"]` and `fidelity_for`: engine `mujoco`, level F1,
`timestep_ms` 10, the nominal control period (5 physics steps of 0.002 s; `myofullbody.py:56-57`,
`mujoco_base.py:253-260`, `:1315-1333`). The direct driver counts returned control calls and does not measure net
physics time: one native call per tick advanced, up to the requested count or the episode horizon. The physics
steps inside the call are not counted, and the pinned clone does not show the engine clock. The factory builds
`MyoFullBody()` with the default non-absorbing handler (`terminal_state_type` defaults to `NoTerminalStateHandler`
at `mujoco_base.py:93`, and `is_absorbing` returns false at
`loco_mujoco/core/terminal_state_handler/no_terminal.py:73`); `done` is absorbing or the horizon
(`mujoco_base.py:397`) and the driver breaks on those episode flags. The period is nominal because the locked
MuJoCo 3.4.0 engine can reset its own clock during a numerical failure, so a completed call can advance less than
10 ms.
The sim device profile's `operating_notes` and the step capability notes name the 2 ms physics timestep and the
nominal 10 ms control period. The stock Gymnasium family publishes no operating notes for an untimed backend; this
package is a direct Driver and publishes those sim notes from its own model. `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. Determinism is `none`: the driver makes no determinism claim or
replay comparison, `reset` takes a JAX key and uses `jax.random.key(0)` when none is passed
(`mujoco_base.py:194-209`), the served default has no domain randomization (`mujoco_base.py:95`), the driver passes
no key and does not apply an operator seed. The sim `gaps` name the locked `musclemimic_models==1.0.6` model: the
floor at `model/scene/musclemimic_scene.xml:16`, the contact pairs at `model/body/myofullbody.xml:38-58`, and the four
touch sensors at `model/leg/assets/myolegs_assets.xml:124-128`. The pinned clone selects that XML at
`myofullbody.py:449-453`, enables touch observations at line 66, and reads native touch values at
`loco_mujoco/core/observations/base.py:1415-1450`. The gaps also name the served default without a noise model, that
a tick is one control call of five 2 ms physics steps with no measured physics-tick count, the absent snapshot
support and the lack of validation against hardware or a reference trajectory.

On 2026-11-17 the original gate was fake-only (authored_by deepseek-v4.1-flash:1017, run retriage-drivers-1-026);
no sim backend ran. On 2026-11-17 gpt-6.1-sol reviewed the package and no live backend was loaded. The first
recorded simulator run was on 2026-11-28 PST and executed `_build_sim_env`; the saved joint report records
completed reset and step checks. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim values: 8 of 10 were
kept and 2 were corrected (timestep_ms 10.0 to 2.0), and 2 of 5 gaps were kept and 3 were corrected, with none
turned into a gap. An independent review on 2026-11-29 found 2 values unsupported, and grok-4.7 applied that
first correction round. The confirmation review of 2026-11-29 held the package until the direct driver had verified physics-tick
receipts and published the control period in the profile and the step binding. The question that applies is
`timestep_ms` when a tick is a control call, filed as OpenMHS issue 30 and not decided. The package declares what
recorded packages on main declare (F1 with the stated gap; the nominal 10 ms control period, with the 2 ms physics
timestep and 5 steps per call named in the notes), which leaves FID-015's sentence "timestep_ms MUST name the
physics timestep" unmet. grok-4.7 applied this second round. The confirmation review after that round did not
object to the fidelity level or the tick interval; the defects it left are the date of the first simulator run
and step wording that said a request ends on success and runs each requested tick. The present `sim.lock.json` is
the record of the simulator run made after the corrections. grok-4.7 applied this third round on 2026-11-29.

## Safety

Simulated R0 device with no hardware backend. The e-stop is the runtime's software latch; after it, no step or reset
is accepted until `mhs.safety.reset` clears the latch, and the last observation and tick stay readable. No native
stop exists, so the package declares no `@estop` and no safe-state action.

Tags: biomechanics, humanoid, jax, mujoco, muscle, musculoskeletal, simulation
