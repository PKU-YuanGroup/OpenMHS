OpenMHS is not affiliated with, endorsed by, or a reimplementation of Anthropic's MHS research preview.

# Facts and tags for gh.benelot/pybullet-gym

Every fact cites its source at commit `bc68201c8101c4e30dde95f425647a0709ee2f29`: `vendor_doc` (README.md) or
`upstream_code` (`path/in/clone:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference
files are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing pybulletgym.envs executes the module-level register(...) call that registers InvertedPendulumPyBulletEnv-v0, and pybulletgym/__init__.py imports pybulletgym.envs to trigger environment loading | upstream_code | pybulletgym/envs/__init__.py:1-10 |
| pybulletgym/__init__.py imports pybulletgym.envs to trigger environment loading | upstream_code | pybulletgym/__init__.py:1 |
| InvertedPendulumPyBulletEnv-v0 is registered with entry point pybulletgym.envs.roboschool.envs.pendulum.inverted_pendulum_env:InvertedPendulumBulletEnv | upstream_code | pybulletgym/envs/__init__.py:5-10 |
| The InvertedPendulumPyBulletEnv-v0 registration sets max_episode_steps to 1000 | upstream_code | pybulletgym/envs/__init__.py:8 |
| The inverted pendulum robot declares action_dim=1 and obs_dim=5 | upstream_code | pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:9 |
| The action space is a one-element Box with both bounds from np.ones([action_dim]), that is -1 and 1 | upstream_code | pybulletgym/envs/roboschool/robots/robot_bases.py:24-25 |
| The observation space is a Box of obs_dim elements with bounds from -np.inf to np.inf | upstream_code | pybulletgym/envs/roboschool/robots/robot_bases.py:26-27 |
| The observation vector is [cart position, cart velocity, cos(theta), sin(theta), theta angular velocity] | upstream_code | pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:48-51 |
| apply_action sets the slider motor torque to 100 times the action clipped to -1 to 1 | upstream_code | pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:25 |
| The reset draws the pole angle uniformly from -0.1 to 0.1 (the swing-up reset adds 3.1415) and sets the motor torque to 0 | upstream_code | pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:16-18 |
| The non-swing-up episode terminates when abs(theta) is greater than 0.2 and each step pays reward 1.0 | upstream_code | pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:34-39 |
| The environment creates a scene with gravity 9.8, timestep 0.0165 s and frame_skip 1 | upstream_code | pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:13-14 |
| The scene stores timestep and frame_skip and computes dt as timestep times frame_skip | upstream_code | pybulletgym/envs/roboschool/scenes/scene_bases.py:14-17 |
| The MJCF model gives the cart a slide joint named slider on the x axis with range -1 to 1 and the pole an unlimited hinge | upstream_code | pybulletgym/envs/assets/mjcf/inverted_pendulum.xml:15-18 |
| BaseBulletEnv subclasses gym.Env | upstream_code | pybulletgym/envs/roboschool/envs/env_bases.py:9 |
| BaseBulletEnv.__init__ takes render=False by default; the non-render reset branch creates bullet_client.BulletClient() with no connection mode, and the GUI connection is used only when isRender is true | upstream_code | pybulletgym/envs/roboschool/envs/env_bases.py:21-53 |
| The README installs the package with pip install -e . and warns that a non-editable install copies no assets | vendor_doc | README.md:87-90 |
| setup.py walks pybulletgym/envs/assets and collects the asset files with the listed extensions relative to that directory | upstream_code | setup.py:12-21 |
| setup.py passes those paths as package_data for the pybulletgym package, so they are looked up under the same relative path inside the pybulletgym package rather than under pybulletgym/envs/assets | upstream_code | setup.py:36 |
| MJCFBasedRobot.reset opens the model under the package directory's ../.. assets/mjcf | upstream_code | pybulletgym/envs/roboschool/robots/robot_bases.py:110-111 |
| The documented gym environment methods are reset(self), which returns the observation, and step(self, action), which returns observation, reward, done and info | vendor_doc | README.md:67-68 |
| The environments are reimplemented with the pybullet wrapper of Bullet Physics | vendor_doc | README.md:6 |

Limits: The checked fake keeps one action value in -1..1. The Gymnasium bridge derives these unchanged action bounds with source `upstream_code` and ref `pybulletgym/envs/roboschool/robots/robot_bases.py:24-25`, where the same-span ones assignment and Box construction state the bounds. The selected environment and width were source-reviewed separately; symbolic shapes alone do not prove a width. `ticks` remains the SDK bridge budget (1 to max_ticks, 10000 by default), not a device limit. This simulated R0 package declares no operator-required hardware limit.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the default fake backend, engine
`analytic:cart-pole (fake.py)`, level F0, determinism `seeded` with `seed_control` `parameter`, timestep 16.5 ms,
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps state that the fake replaces the
upstream dynamics with simplified equations and placeholder masses, draws the angle from Python's `random.Random`,
applies the 1000-step limit itself, and models no rendering or wall-clock pacing.

`fidelity_by_backend["sim"]` publishes the real PyBullet environment instead: engine
`pybullet-gym:InvertedPendulumPyBulletEnv-v0`, level F1 (Bullet integrates the slider torque in
`stepSimulation`, and no contacts are resolved: `inverted_pendulum.xml:3-19`, PyBullet 3.2.7
`BulletMJCFImporter.cpp:353-365,920-938,1624-1637` and `PhysicsServerCommandProcessor.cpp:839-851,2721`),
determinism `none` with `seed_control` `parameter` (the bridge's legacy reset falls back to
`env.seed(seed)` before `reset` when reset rejects the seed keyword,
`MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2179`; that reaches `BaseBulletEnv.seed` / `_seed`,
`pybulletgym/envs/roboschool/envs/env_bases.py:41-44,121`, and the robot draws the pole angle from that generator,
`pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:16-18`; the state hash includes the episode
counter and each reset increments it, `MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761,2225-2228`, so no
hash-equality claim is made), timestep
16.5 ms (the scene is created with timestep 0.0165 s and frame_skip 1, `dt` is that product, `fixedTimeStep` is
the same product, `numSubSteps` is frame_skip, and `stepSimulation` runs once per environment step,
`pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:13-14`,
`pybulletgym/envs/roboschool/scenes/scene_bases.py:14-17`, `:73-76`), `realtime_factor` 0, clock `lockstep`, reset
`full` (the environment restores its saved Bullet state on later resets and redraws the pole,
`pybulletgym/envs/roboschool/envs/pendulum/inverted_pendulum_env.py:16-24`,
`pybulletgym/envs/roboschool/envs/env_bases.py:41-44`,
`pybulletgym/envs/roboschool/robots/pendula/interted_pendulum.py:16-18`), no snapshot and restore. Its gaps state the
direct `TORQUE_CONTROL` slider drive (`interted_pendulum.py:20-25`, `robot_bases.py:363-367`) and the XML setup
whose default geom sets `contype="0"`, whose ground geom is commented out, and whose active rail, cart and pole
geoms set no contype (`inverted_pendulum.xml:5,12-19`). PyBullet 3.2.7 copies that zero contype into each geom's
collision group (`BulletMJCFImporter.cpp:353-365,920-938,1624-1637`) and applies the group/mask predicate
(`PhysicsServerCommandProcessor.cpp:839-851,2721`), so those geoms have zero group bits, there is no ground geom,
and the model has no collision contact response. The same gaps state that one tick is one control call of one
16.5 ms physics step, so the physics timestep and the control period are the same single-step interval and
`timestep_ms` is 16.5. Those steps are not counted: the pinned source stores the intervals and does not expose a
simulation clock (`env_bases.py:65` sets `frame` to 0 and the pendulum step never increments it), so
`timing_by_backend` is not declared. The stock Gymnasium family publishes no operating notes for an untimed backend.
The gaps also state no rendering or bridge checkpoint profile, no wall-clock pacing and no validation against a
physical device.

On 2026-10-29 the original fake-only gate passed and the simulator was not run. The first recorded simulator run was
on 2026-11-28 PST: the report at 20:28 PST records a passing simulator gate and completed reset and step checks. The
first fidelity review on 2026-11-29 (model deepseek-v4.1-flash:1017) kept 11 sim values, corrected 4 and turned 0 into
gaps; the same day an independent review found 3 unsupported values and a model (grok-4.7) applied that first
correction round. The historical FID-004 refusal was strict validation while `fidelity_for` stripped the level; it is
not a successful simulator record. The November 29 pre-correction gate, the live sim gate recorded before the
second-round corrections, is a later run, and that record is not the present `sim.lock.json`. The confirmation review
of 2026-11-29 did not object to the fidelity level or to the tick interval; it held this package for a defect of the
package itself, the run history. The question that applies is the level of a model without contact resolution. That
question is filed as OpenMHS issue 30 and is not decided. The sim backend declares what recorded packages on main
declare, F1 with the gap that no contacts are resolved. The second round (2026-11-29, model grok-4.7) removed
`fidelity_for` and declared F1. The present `sim.lock.json` is the record of the simulator run made after those
corrections (2026-11-29). A model (grok-4.7) applied this third round, dating the first recorded simulator run
2026-11-28 PST and identifying the November 29 pre-correction gate as a later run.

Sim path: `env_module = "pybulletgym.envs"` (the import-time `register(...)` at `pybulletgym/envs/__init__.py:1-10`).
The install is the README's editable one (`README.md:87`, which warns at `:90` that a non-editable install copies no
assets): `setup.py:12-21` collects the files relative to `pybulletgym/envs/assets` but `setup.py:36` keys them to the
`pybulletgym` package, while `MJCFBasedRobot.reset` opens them under `pybulletgym/envs/assets/mjcf`
(`robot_bases.py:110-111`).

Safety: simulated R0 device with no hardware backend. An e-stop is the runtime's software latch: it refuses further
step and reset calls and keeps the last observation readable until the runtime's safety reset clears the latch. No
physical stop exists to cite and none is claimed.

Tags: inverted-pendulum, roboschool, reinforcement-learning, simulation, pybullet
