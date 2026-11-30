# Facts and tags for gh.learnsyslab/safe-control-gym

Every fact cites its source at commit `6b5391d014f36fdfa0f9d22d92c77387e5274308`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone:LINE`). The same facts are written into `facts = [...]` in `driver.py`; `reference.json` and
`REFERENCE.md` are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The environment is registered under the id 'cartpole' with entry point 'safe_control_gym.envs.gym_control.cartpole:CartPole' | upstream_code | safe_control_gym/envs/__init__.py:5-7 |
| Importing safe_control_gym runs the registrations: its __init__ imports safe_control_gym.envs, whose module body calls register(...) | upstream_code | safe_control_gym/__init__.py:1-5 |
| register stores the Spec in the module-level Registry; make(idx) calls registry.make, which calls Spec.make | upstream_code | safe_control_gym/utils/registration.py:85-89 |
| Spec.make loads the entry point and instantiates it with the kwargs it is given; make('cartpole') passes none | upstream_code | safe_control_gym/utils/registration.py:61-69 |
| The module-level registry is the upstream's own Registry singleton, not gymnasium's registration table | upstream_code | safe_control_gym/utils/registration.py:111-139 |
| BenchmarkEnv's constructor defaults gui to False | upstream_code | safe_control_gym/envs/benchmark_env.py:54-57 |
| BenchmarkEnv uses os.getcwd() as output_dir when none is passed | upstream_code | safe_control_gym/envs/benchmark_env.py:129-131 |
| CartPole connects PyBullet's DIRECT client when GUI is false and disables URDF file caching | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:173-180 |
| CartPole.reset adds pybullet_data's data path to the PyBullet search path | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:285 |
| CartPole.reset writes the randomized URDF into output_dir, loads it and removes it | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:298-306 |
| The package declares python ^3.10 and its dependency ranges in [tool.poetry.dependencies] | upstream_code | pyproject.toml:8-34 |
| pyproject.toml selects the poetry.core.masonry.api build backend | upstream_code | pyproject.toml:38-40 |
| The README installs the repository with pip install -e . and says to install libgmp-dev for pycddlib | vendor_doc | README.md:57-76 |
| CartPole extends BenchmarkEnv, the benchmark's base gymnasium environment | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:29 |
| CartPole is a physics-based environment that uses PyBullet | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:1-8 |
| The action space is a one-element Box with low -10 and high 10; the physical action bounds are also -10 and 10 and the action unit is N unless normalized_rl_action_space is set | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:439-447 |
| A control action is denormalized when needed, disturbed, and clipped to the physical action bounds before it is applied | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:479-500 |
| The state and observation labels are x, x_dot, theta and theta_dot with units m, m/s, rad and rad/s | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:475-477 |
| The state and observation spaces are Box spaces bounded by +-4.8 for x, +-20 for x_dot, +-pi for theta and +-20 for theta_dot; the state bound is twice the failure threshold | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:449-473 |
| The failure thresholds are +-2.4 for the cart position and +-90 degrees (pi/2 rad) for the pole angle | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:452-454 |
| The stabilization goal tolerance is 0.05 in the state norm | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:115-123 |
| The episode terminates when the cart position or the pole angle passes its threshold, or when the stabilization goal is reached | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:654-672 |
| The default reward is the exponential of the negative quadratic state error plus an action penalty, so it lies in (0, 1] | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:611-635 |
| The default physics and control frequencies are both 50 Hz | upstream_code | safe_control_gym/envs/benchmark_env.py:64-65 |
| The control timestep is 1/ctrl_freq = 0.02 s and the physics timestep is 1/pyb_freq; the default frequencies give one physics step per control step | upstream_code | safe_control_gym/envs/benchmark_env.py:143-145 |
| The default episode length is 5 s | upstream_code | safe_control_gym/envs/benchmark_env.py:66 |
| after_step marks the episode done at the control-step limit and records info['TimeLimit.truncated'] when it was not already done | upstream_code | safe_control_gym/envs/benchmark_env.py:497-501 |
| The initial state is randomized by default (randomized_init=True) | upstream_code | safe_control_gym/envs/benchmark_env.py:69 |
| The initial-state randomization draws x, x_dot, theta and theta_dot uniformly from (-0.05, 0.05) | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:88-112 |
| BenchmarkEnv.seed seeds numpy's generator and the action space and returns the seed | upstream_code | safe_control_gym/envs/benchmark_env.py:193-214 |
| reset accepts an optional seed and passes it to before_reset, which reseeds when it is not None | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:266-279 |
| step returns the legacy (observation, reward, done, info) tuple; done covers failure, goal and the time limit | upstream_code | safe_control_gym/envs/gym_control/cartpole.py:238-264 |

Limits: the driver declares none. The only bounds are derived from the environment's action space by the Gymnasium
bridge: `action.values` from the one-element `Box(-10, 10)`, and `ticks` from the bridge's `max_ticks` (1 to 10000).
The device is simulated (R0), so no limit is `operator_required`, and there is no hardware stop path.

Fidelity contracts (`driver.py`): the class-level `fidelity = {...}` describes the packaged fake: engine `analytic`,
level F0 (two-link Euler approximation, no PyBullet physics), determinism `seeded` with `seed_control` `parameter`,
timestep 20 ms (1/50 s, `benchmark_env.py:143-145`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot
and restore. `fidelity_by_backend["sim"]` describes the real environment: engine `pybullet 3.2.7` for the
recorded deployment (`sim.lock.json:37,112`; `setup.py:18` names `pybullet` with no version, and
`cartpole.py:173-180,281-285` connects PyBullet DIRECT). The level is F1: the served default integrates articulated
cart-pole dynamics with an ideal force at the slider and resolves no body contacts
(`cartpole.py:281-322,552-583`; `assets/cartpole_template.urdf:4-76`). Determinism is `none` with `seed_control`
`parameter`: `CartPole.reset(seed)` reseeds numpy's
Generator (`benchmark_env.py:193-214`, `:340-341`) before the initial state is drawn (`cartpole.py:286-330`), but the
MHS Gymnasium bridge includes an incrementing episode counter and the tick in every state hash
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761`, `:2226`), so successive resets of one endpoint differ and no
determinism kind is claimed; timestep 20 ms (physics and control are both 50 Hz with one PyBullet step per control step;
`benchmark_env.py:64-65`, `:143-145`; `cartpole.py:283`), `realtime_factor` 0 (`cartpole.py:284`), `lockstep`, reset
`full`, no snapshot. One tick is one control call that integrates one physics step of 20 ms (1 x 20 ms), so the
control period is that same 20 ms and `timestep_ms` names that physics timestep. Those physics steps are not counted:
the pinned source stores `PYB_TIMESTEP` and increments `pyb_step_counter` (`benchmark_env.py:145`, `:329`, `:463`)
and does not expose a time-valued physics clock, so `timing_by_backend` is not declared. The stock family publishes
no operating notes for an untimed backend. The legacy episode limit can shorten a multi-tick request: `after_step`
sets `done` when `ctrl_step_counter` reaches `CTRL_STEPS` (`benchmark_env.py:497-502`) and the untimed step loop
breaks when the episode has ended (`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`). Both gap lists say what is not
modelled; the sim gaps name the unresolved body contacts, the simplified URDF/inertia, the ideal
force input, the unset contact/friction/solver parameters and unexercised contact path, the unbound renderer, the
legacy four-tuple truncation mapping, the 1 x 20 ms disclosure and the episode-limit shortening, the absent
determinism claim and the missing validation.

On 2026-10-30 the original gate was fake-only: the upstream package was not installed or imported and the simulator
was not run. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (16 kept, 2 corrected, 0
turned into gaps, and one gap added). An independent review the same day found 2 values unsupported and a model
(grok-4.7) applied that first correction round. The first simulator run was recorded on 2026-11-29. The confirmation
review of 2026-11-29 did not object to the fidelity level or to the tick interval; it held the package for a defect
of the package itself, the timing disclosure. The question that applies is the level of a model without contact
resolution, filed as OpenMHS issue 30 and not decided. The package declares what recorded packages on main declare
(F1, with the gap that the served default integrates articulated cart-pole dynamics and resolves no body contacts;
the served tick is one physics step of 20 ms at `benchmark_env.py:64-65` and `:143-145`, so `timestep_ms` names
that physics timestep), and the separate question of `timestep_ms` when a tick is a control call of several physics
steps does not apply. Model grok-4.7 applied the second round on 2026-11-29. The present `sim.lock.json` is the
record of the simulator run made after those corrections (checked_at 2026-11-29). A model (grok-4.7) applied this
third round on 2026-11-29.

Sim path: `_build_sim_cartpole` imports `safe_control_gym.envs` (which runs the upstream `register` call) and calls
`registration.make('cartpole')`; the factory returns the upstream `CartPole` with its constructor defaults (`gui=False`
and `pyb_freq=ctrl_freq=50` Hz at `benchmark_env.py:57`, `:64-65`; DIRECT PyBullet at `cartpole.py:173-178`). The
default 50/50 Hz frequencies are what `make('cartpole')` serves; the README's 1000 Hz headless benchmark configuration
(`README.md:182-183`) is not loaded by the registry factory and is not the served timestep. The upstream registers in
its own `Registry`, not with `gymnasium`, so `env_module`/`gymnasium.make` cannot serve it. The installation is the
card's `pip install .`, repaired by `apt.txt` (`libgmp-dev` from `README.md:66-76`) and the pins in `constraints.txt`;
`requirements.txt` adds the undeclared scipy import (`controllers/lqr/lqr_utils.py:4`).

Safety: simulated R0 device. The e-stop is the runtime's software latch (there is no native stop); after it no step,
reset or seed is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the
last state stays readable.

Tags: cartpole, safe-control-gym, pybullet, reinforcement-learning, simulation, gymnasium
