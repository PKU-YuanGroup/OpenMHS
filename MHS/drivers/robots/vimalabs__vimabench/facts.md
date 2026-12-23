# Facts and tags for gh.vimalabs/vimabench

Line numbers under `MHS/` refer to OpenMHS main at `9de2ec9e`.

Every fact cites its source at commit `97e0af11e126fd477c9d81eeabfb6c739021c680`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same list is in `facts = [Fact(text, source=..., ref=...)]` in
`driver.py`; the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| With `record_gui=False` and `render_prompt=False`, `vima_bench.make` returns `VIMAEnvBase` directly | upstream_code | `vima_bench/__init__.py:23-53` |
| `vima_bench.make` requires a `task_name` and forwards `task_name` and `task_kwargs` to `VIMAEnvBase` | upstream_code | `vima_bench/__init__.py:14-50` |
| `VIMAEnvBase` is a `gym.Env` subclass | upstream_code | `vima_bench/env/base.py:25` |
| The README calls the interface Gym-style and shows `make(task_name=...)`, `env.reset()` | vendor_doc | `README.md:30-40` |
| The README installs the checkout with `pip install -e .` | vendor_doc | `README.md:24-27` |
| The README builds `make(task_name="visual_manipulation")` and then calls `env.reset()` | vendor_doc | `README.md:33-37` |
| `SimpleManipulation.task_name` is `visual_manipulation` | upstream_code | `vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:27` |
| `SimpleManipulation` accepts `dragged_obj_express_types` and `base_obj_express_types` of `image` or `name` and passes them into each placeholder expression | upstream_code | `vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:35-76` |
| `PlaceholderObj.get_expression` for the `image` expression opens a temporary `DIRECT` client and requests `ER_BULLET_HARDWARE_OPENGL`; the `name` branch formats the object name and adds its color when configured | upstream_code | `vima_bench/tasks/components/placeholders/placeholder_obj.py:115-193` |
| `VIMAEnvBase` computes `assets_root` from its own package directory and asserts that it exists | upstream_code | `vima_bench/env/base.py:42-45` |
| `connect_pybullet_hook` uses `p.DIRECT` unless `display_debug_window` is true | upstream_code | `vima_bench/env/base.py:156-157` |
| `VIMAEnvBase` loads the `fileIOPlugin` from the PyBullet client it opened | upstream_code | `vima_bench/env/base.py:116-125` |
| `VIMAEnvBase` seeds itself with `np.random.default_rng(seed)` from its constructor argument | upstream_code | `vima_bench/env/base.py:147` |
| `vima_bench.make` passes `seed=None` to `VIMAEnvBase` by default | upstream_code | `vima_bench/__init__.py:42-49` |
| VIMA-Bench is a PyBullet simulation of a UR5 workspace: `reset` loads the plane, workspace and UR5 URDFs and sets gravity to -9.8 m/s^2 | upstream_code | `vima_bench/env/base.py:248-287` |
| The constructor defaults are `hz=240` and `max_sim_steps_to_static=1000` | upstream_code | `vima_bench/env/base.py:36-37` |
| `VIMAEnvBase` sets `p.setTimeStep(1.0 / hz)`, the physics integration step | upstream_code | `vima_bench/env/base.py:131` |
| `reset(workspace_only=False)` takes only the `workspace_only` keyword | upstream_code | `vima_bench/env/base.py:248` |
| A tick requests one pick-and-place primitive. On a non-timeout return, the settle loop makes zero to 1,002 additional physics calls at the default threshold of 1,000. The control period varies. The physics step is 1/240 s, about 4.167 ms | upstream_code | `vima_bench/env/base.py:36-727` |
| The action space is a `Dict` of four `Box`es: `pose0_position` and `pose1_position` are `[0.25, -0.5]` to `[0.75, 0.50]`, and `pose0_rotation` and `pose1_rotation` are -1.0 to 1.0 with four elements | upstream_code | `vima_bench/env/base.py:180-196` |
| `step` reads the four action keys `pose0_position`, `pose0_rotation`, `pose1_position` and `pose1_rotation` | upstream_code | `vima_bench/env/base.py:402-408` |
| `step` returns the legacy four-tuple `(obs, reward, done, info)` | upstream_code | `vima_bench/env/base.py:455` |
| The reward is always 0 in VIMA-Bench | upstream_code | `vima_bench/env/base.py:437-438` |
| `done` is the task's success or failure flag | upstream_code | `vima_bench/env/base.py:452-455` |
| A primitive timeout returns `done=True` before the settle loop and normal goal-update path. The returned info still checks task success | upstream_code | `vima_bench/env/base.py:420-682` |
| The `info` dict carries the prompt, success and failure | upstream_code | `vima_bench/env/base.py:675-682` |
| The default observation modalities are `rgb` and `segm`, each a `Dict` over the camera views, plus an `ee` `Discrete(2)` indicator | upstream_code | `vima_bench/env/base.py:60-111` |
| A task's default observation image size is (128, 256) and its default views are `front` and `top` | upstream_code | `vima_bench/tasks/task_suite/base.py:56-114` |
| The observations are rendered per view; `ee` is 0 for the `Suction` end effector and 1 for `Spatula` | upstream_code | `vima_bench/env/base.py:660-673` |
| `render_camera` calls `p.getCameraImage` with `renderer=p.ER_BULLET_HARDWARE_OPENGL` | upstream_code | `vima_bench/env/base.py:622-630` |
| `reset` reloads the scene, resets the task, generates the prompt and returns the first observation | upstream_code | `vima_bench/env/base.py:248-389` |
| `reset` ends by calling `step()` with no action and returns its observation | upstream_code | `vima_bench/env/base.py:387-389` |
| `reset` generates the prompt with `Task.generate_prompt`, which returns the prompt string and an assets dict | upstream_code | `vima_bench/env/base.py:330` |
| The text expressions fill the prompt but leave the prompt-assets map empty | upstream_code | `vima_bench/tasks/task_suite/base.py:454-474` |
| `seed` creates a numpy `default_rng`, stores the seed and seeds the task generator | upstream_code | `vima_bench/env/base.py:224-229` |
| `Task.set_seed` creates the task's numpy `default_rng` and stores the seed | upstream_code | `vima_bench/tasks/task_suite/base.py:141-143` |
| `reset` can draw temporary URDF file names for templated URDFs from Python's global `random` through `fill_template`, which `VIMAEnvBase.seed` does not set | upstream_code | `vima_bench/tasks/utils/pybullet_utils.py:27-132` |
| The `Suction` constructor creates a fixed constraint and then changes it without a `physicsClientId`, so those calls use the process's default PyBullet client | upstream_code | `vima_bench/tasks/components/end_effectors.py:193-203` |
| `Suction.activate` reads contacts and creates the object constraint without a `physicsClientId` | upstream_code | `vima_bench/tasks/components/end_effectors.py:257-288` |
| `movej` stops after a 5 second wall-clock timeout, and `movep` calls it after solving IK | upstream_code | `vima_bench/env/base.py:692-727` |
| The pick-and-place primitive calls `movep` several times: a pre-pick move, a descent loop until contact, a post-pick move, a place descent loop and a post-place move | upstream_code | `vima_bench/tasks/components/action_primitives.py:183-241` |
| `close` disconnects the PyBullet client | upstream_code | `vima_bench/env/base.py:221-222` |
| The package imports `cv2`, `kornia`, `matplotlib.pyplot`, `torch` and `transforms3d` at module scope | upstream_code | `vima_bench/tasks/utils/misc_utils.py:2-9` |
| `PromptRenderer` imports `einops.rearrange` at module scope | upstream_code | `vima_bench/env/wrappers/prompt_renderer.py:8` |
| The package imports `PromptRenderer` at package import | upstream_code | `vima_bench/__init__.py:6` |
| `tasks/__init__.py` imports `importlib_resources` and `OmegaConf` and loads the partition yaml through `importlib_resources.files` used as a context manager | upstream_code | `vima_bench/tasks/__init__.py:3-75` |
| `_texture_fpath` uses `importlib_resources.files` as a context manager | upstream_code | `vima_bench/tasks/components/encyclopedia/textures.py:15` |
| `setup.py` imports `pkg_resources` and parses `requirements.txt` | upstream_code | `setup.py:3-22` |
| `find_packages` is called with the include strings `vima_bench.*` and `vimasim.*`, and `include_package_data` is set with no `package_data` map | upstream_code | `setup.py:41-45` |
| The install requirements are `pybullet` and `gym==0.21.0` | vendor_doc | `requirements.txt:1-2` |

## Deployment

- The package serves the real environment through the Gymnasium family and the SDK's isolated simulator host
  (`isolated_process_v1`): `backends["sim"]` is `.host:make_env`, which calls
  `vima_bench.make("visual_manipulation", display_debug_window=False, task_kwargs={...name...})` in the child and
  returns the environment unchanged. The host gives every driver its own process, which is what the suction
  constraint calls without `physicsClientId` need (`vima_bench/tasks/components/end_effectors.py:193-203,257-288`).
  The SDK host supplies the halt; that refusal is not an upstream function. The native `close()` disconnects the
  PyBullet client (`MHS/sdk/docs/sim-host.md:124-131`; `vima_bench/env/base.py:221-222`).
- The factory does not reset. `VIMAEnvBase.reset` takes only `workspace_only`
  (`vima_bench/env/base.py:248`), so the hosted profile declares `reset_kwargs = []`: no seed is passed and the sim
  backend serves no `cap.world.seed.v1` binding. If no explicit reset precedes the first step, the bridge resets
  first and that command includes the scene-load and reset-render cost
  (`MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3428,3804-3821`; `vima_bench/env/base.py:387-389`).
- The bridge is configured `autoreset = True`. `VIMAEnvBase.step` sets `done` on a primitive timeout
  (`vima_bench/env/base.py:420-424`) or on the task's success/failure (`:452-455`) and leaves the next reset to the
  caller. With `autoreset`, the bridge resets before the next native step after termination or truncation,
  including between ticks of one command (`MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3452`); the native `done` value,
  physics, observation, reward and action are unchanged. The class-level declaration covers the fake too, but on
  the fake it only adds a reset between episodes.
- The served task is the README task `visual_manipulation` (`README.md:33-37`,
  `vima_bench/tasks/task_suite/instruction_following/simple_manipulation.py:27`) with the task's configurable `name`
  prompt expressions (`simple_manipulation.py:35-36,66-76`). The image branch opens a temporary `DIRECT` client and
  requests `ER_BULLET_HARDWARE_OPENGL`; the name branch formats the object name and adds its color when configured
  (`vima_bench/tasks/components/placeholders/placeholder_obj.py:115-193`). The scene, objects,
  observations, action space, reward and success/failure logic are unchanged; the
  prompt expresses the two placeholder objects by color and name and `prompt_assets` is empty
  (`vima_bench/tasks/task_suite/base.py:454-474`).
- `cap.world.step.v1` declares a 105,590 ms execution budget (`STEP_MAX_DURATION_MS` in `driver.py`), ten times the
  10,559 ms longest world step of the end-to-end check of 2026-12-01, and stays non-cancellable. One tick executes one pick-and-place primitive
  whose `movej` calls each have a 5 s wall-clock timeout (`vima_bench/env/base.py:391-435,692-727`) and then renders
  (`:660-673`). The budget is the binding's execution budget, not a duration the upstream states and not a safety
  limit; it changes no physics, observation, reward or action.
- The recorded sim environment runs on `linux/arm64` with Python 3.10 (`sim.lock.json:6,27`); these are deployment
  choices. It uses no Xvfb and sets `MPLBACKEND=Agg` for matplotlib (`sim.lock.json:84-86`). VIMA-Bench connects
  with DIRECT and renders camera observations through PyBullet (`vima_bench/env/base.py:156-157,622-630`;
  `vima_bench/tasks/utils/misc_utils.py:4-5`).
- The install, constraints and resolved versions are in `sim.lock.json:28-81`. The dependency roles are legacy Gym,
  NumPy and PyBullet (`vima_bench/env/base.py:8-15,116-125,389,455`); OpenCV, Kornia, matplotlib, Torch and
  transforms3d (`vima_bench/tasks/utils/misc_utils.py:2-9`); einops
  (`vima_bench/env/wrappers/prompt_renderer.py:5-8`); OmegaConf and importlib-resources
  (`vima_bench/tasks/__init__.py:3-4,54-75`; `vima_bench/tasks/components/encyclopedia/textures.py:14-16`); and
  `pkg_resources` (`setup.py:3-4,18-22`). The version choices and the transitive ANTLR dependency are deployment
  evidence; the record distinguishes the setuptools 69.5.1 constraint from the resolved 60.10.0 install.
- This deployment imports the pinned source tree from `PYTHONPATH`, as recorded in `sim.lock.json` (`:83,102`). The
  clone has packaging in `setup.py`, and assets resolve relative to the imported package
  (`vima_bench/env/base.py:42-45`).

## Limits in this package

The step action's numeric limits are not declared by `driver.py`: the Gymnasium bridge derives them from the
environment's action space and records the upstream source named by `action_space_ref`.

| capability | path | bound | source | ref |
|---|---|---|---|---|
| `cap.world.step.v1` | `action.pose0_position` | `[0.25, -0.5]` to `[0.75, 0.50]` (x, y, metres) | upstream_code | `vima_bench/env/base.py:180-196` |
| `cap.world.step.v1` | `action.pose1_position` | `[0.25, -0.5]` to `[0.75, 0.50]` (x, y, metres) | upstream_code | `vima_bench/env/base.py:180-196` |
| `cap.world.step.v1` | `action.pose0_rotation` | -1.0 to 1.0 per quaternion element | upstream_code | `vima_bench/env/base.py:190-196` |
| `cap.world.step.v1` | `action.pose1_rotation` | -1.0 to 1.0 per quaternion element | upstream_code | `vima_bench/env/base.py:193-196` |

The `ticks` schema bounds (1 to 10000) and the reset `seed` minimum (0) come from the catalogue classes
`cap.world.step.v1` and `cap.world.reset.v1`; the driver does not restate them as `Limit`s.

## Contract notes

- `cap.world.step.v1` takes `{ticks, action}`; the `action` object is the Dict of the four upstream action-space
  fields. A tick requests one pick-and-place primitive. On a non-timeout return, the settle loop makes zero to
  1,002 additional physics calls at the default threshold of 1,000. The control period varies. The physics step is
  1/240 s, about 4.167 ms (`vima_bench/env/base.py:36-37,131,401-435,581-583,692-727`).
- On the sim backend `cap.world.reset.v1` takes no effective seed: the hosted reset signature has none
  (`vima_bench/env/base.py:248`). The class contract keeps an optional `seed` field and says it is not used; the
  output seed is 0. On the fake backend the bridge seeds the fake through the legacy `env.seed()` path before
  `env.reset()`, so a seeded reset repeats the fake trajectory.
- The observation, reward, terminated, truncated, tick, episode, seed and info reads are the bridge's world state,
  not class fields; the prompt string is in the info read after a step.
- The fake's image arrays are 3 x 2 x 2 rgb and 2 x 2 segm placeholders; the real arrays are 3 x 128 x 256 and
  128 x 256 per view by `vima_bench/tasks/task_suite/base.py:56-57,67`, and the hosted bridge publishes recognised
  uint8 frames as descriptors (`MHS/sdk/docs/sim-host.md:120-122`).

Tags: `vima`, `robot-manipulation`, `pybullet`, `tabletop`, `multimodal-prompt`, `reinforcement-learning`,
`simulation`, `gym`.
