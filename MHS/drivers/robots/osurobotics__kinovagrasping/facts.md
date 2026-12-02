# Facts and tags for gh.osurobotics/kinovagrasping

Every fact cites its source at commit `f22af60d3683fdc4ffecf49ccff179fbc6750748`: `vendor_doc` (a text file of
the clone, here README.md or setup.md) or `upstream_code` (`path/in/clone.py:LINE`, as the clone root has it).
The same facts are declared in `driver.py` and the reference file is generated from the driver, not from this
page.

MHS source line numbers refer to OpenMHS main at `9b97607c`, which includes the `reset_defaults` changes relative
to `cee7e0bd`.

| fact | source | ref |
|---|---|---|
| The action space is a Box whose low is -0.8 and whose high is 0.8 on every element | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:128` |
| The constructor default frame_skip is 15 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:51` |
| The default hand model declares a timestep of 0.01 s | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_mbox.xml:10` |
| The environment sets max_episode_steps to 30 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:123` |
| The gym registration is kinovagripper-v0 with max_episode_steps 100 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/__init__.py:3-6` |
| Importing gym_kinova_gripper runs the register(...) call that creates kinovagripper-v0 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/__init__.py:1-6` |
| reset takes shape_keys and hand_orientation as positional arguments | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1310` |
| The upstream teleoperation resets with hand_orientation 'random' and shape_keys ['CubeM','CubeS'] | upstream_code | `gym-kinova-gripper/teleop.py:74` |
| step returns the observation, reward, done flag and info as a four-tuple | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1552` |
| seed stores the numpy random generator and returns the seed in a list | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1487-1489` |
| An action whose length is 4 is padded with two zeros to 6 values | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1502-1503` |
| The local observation documentation runs from index 0 to index 81 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:440-454` |
| The observation_space Box is built from 48 values even though _get_obs documents 82 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:229-237` |
| The object-height target is 0.2 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:634` |
| The lift reward is 50.0 and done becomes true when the object z is within 0.005 of the target or above it | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:661-663` |
| Python 3.7 and MuJoCo 1.50 are the documented requirements | vendor_doc | `README.md:7-10` |
| The module imports the sibling classifier_network at import time | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:36` |
| The module imports mujoco_py, glfw, matplotlib, scipy and torch at import time | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:17-38` |
| The constructor opens ./shape_orientations/<file> relative to the process working directory | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:263` |
| The shape keys populate the object lookup and drive schedule generation if the CSV needs creation | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:807-818` |
| The explicit small-cube override selects j2s7s300_end_effector_v1.xml, whose line 162 is an active absolute include of /objects.xml | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1.xml:162` |
| The CSV-mapped CubeS model is j2s7s300_end_effector_v1_CubeS.xml, where the /objects.xml include is commented out | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_CubeS.xml:149-153` |
| objects.csv ends in CubeS, so omitting obj_params selects the CSV-mapped CubeS model on the first reset | upstream_code | `gym-kinova-gripper/objects.csv:39967` |
| The medium-box model defines its box inline | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_mbox.xml:149-154` |
| The shapes and sizes in KinovaGripper_Env.test_self include Cube and M | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1581-1583` |
| test_self calls reset with only obj_params, omitting shape_keys and hand_orientation, which the current signature requires | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1621-1623` |
| The constructor unpickles kinova_description/gc_model.pkl with pickle.load | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:248` |
| The pinned gc_model.pkl records _sklearn_version at pickle offset 500 and 0.22.2.post1 at offset 523 | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/gc_model.pkl:500-523` |
| reset selects the object coordinate row with numpy's global random generator | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1044` |
| A random hand orientation for CubeM samples normal, rotated or top with numpy's global random generator; any other string leaves normal | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1186-1222` |
| A reset reads objects.csv while obj_keys is empty, and the explicit object pair bypasses get_object's pop-and-rewrite path | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1165-1175` |
| An absent or empty objects.csv is generated from the shape keys | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:966-975` |
| get_object pops an object key, truncates and rewrites objects.csv, and loads the mapped model | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:986-1005` |
| write_xml rewrites the selected MJCF hand euler in the package directory and reloads MjSim | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:875-879` |
| The native reset returns the state vector alone | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1381-1410` |
| The medium-box model declares object-ground and object-finger friction pairs | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_mbox.xml:150-165` |
| The medium-box model declares velocity servos for the sliders and fingers and motor actuators for the sliders | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_mbox.xml:211-222` |
| The medium-box model declares nine joint-position channels and 17 rangefinders without configured sensor noise | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_description/j2s7s300_end_effector_v1_mbox.xml:244-291` |
| The rangefinder reader returns 17 values | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:552-561` |
| The step loop runs its frame skips without wall-clock pacing | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1495-1552` |
| One native step call runs frame_skip=15 MuJoCo steps | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1516-1535` |
| get_sim_state returns qpos and set_sim_state sets qpos and calls forward | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:346-353` |
| The constructor sets _viewer to None | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:108` |
| render() and render_img() each create MjViewer only when called | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1414-1427` |
| classifier_network imports gpytorch and its variational modules at import time | upstream_code | `gym-kinova-gripper/classifier_network.py:16-19` |
| _set_state assigns qpos and calls forward | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:692-703` |
| close only drops the viewer and makes no simulator call | upstream_code | `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:1478-1480` |
| The nested setup.py declares only gym and names no packages or modules | upstream_code | `gym-kinova-gripper/setup.py:6` |
| The export root requirements.txt lists torch, gpytorch, numpy, pandas, matplotlib, tensorboardX and gym without versions | upstream_code | `requirements.txt:1-9` |
| The upstream setup says its scripts must run from inside the gym-kinova-gripper directory | vendor_doc | `setup.md:78` |

The declared observation Box is built at `gym-kinova-gripper/gym_kinova_gripper/envs/kinova_gripper_env.py:211-237`
(minimum and maximum lists and `self.observation_space`), and `_get_obs` returns the 82-value local vector
documented at `:440-454` instead; the package publishes the upstream value unchanged and states the mismatch.
The registered environment id and its step limit are at
`gym-kinova-gripper/gym_kinova_gripper/__init__.py:3-6`.

## Sim backend

The `sim` backend is the real registered environment, built in the SDK isolated simulator host
(`backends["sim"] = ".host:make_env"`, `process_by_backend["sim"]`).  The gate puts the pinned
`gym-kinova-gripper` directory on `PYTHONPATH` (`source-path.txt`; the record's `environment.source_on_path`
names that relative directory), so both `gym_kinova_gripper` and `classifier_network` import from the pinned
project.  The nested `setup.py:3-6` declares only `gym` and no packages, so a normal install would expose
neither; the gate does not install it.  `host.py` imports `gym` and the registering `gym_kinova_gripper`
package, whose import runs the registration at `__init__.py:1-7`, and returns `gym.make("kinovagripper-v0")`
from the same legacy `gym`; the upstream caller constructs the id with no arguments (`teleop.py:16`).
`kinova_gripper_env.py:36` imports the sibling `classifier_network` when Gym loads the registered class; the
factory imports neither again and changes no `sys.path`.  It changes the child's working directory to the
pinned project for `./shape_orientations/<file>` (`:263`) and the relative CSV and coordinate paths
(`:1157-1168`, `:1245-1247`; `setup.md:78`).

The constructor's defaults are `arm_or_end_effector="hand"` and `frame_skip=15` (`kinova_gripper_env.py:51`); it
loads the default medium-box MJCF at `:62`, builds `MjSim` at `:102`, unpickles `gc_model.pkl` at `:248` and reads
`./shape_orientations` at `:263`.  The reset signature is `reset(self, shape_keys, hand_orientation, ...)`
(`:1310`), which accepts neither `seed` nor `options`.  The package combines the teleoperation's
`hand_orientation="random"` and `shape_keys=['CubeM','CubeS']` (`teleop.py:74`) with `obj_params=['Cube','M']`
(`:1061-1070`) as a deployment choice, not a call the upstream makes in one piece: the shape/size loop in
`KinovaGripper_Env.test_self` reaches that pair but omits the two required reset arguments in the current
signature (`:1581-1583`, `:1621-1623`).  For CubeM, `"random"` samples normal, rotated or top (`:1186-1222`); any
other string, including `"top"`, leaves the selector at normal.  The shape keys populate the object lookup and
drive schedule generation if the CSV needs creation (`:807-818`, `:895-898`, `:966-981`, `:1149-1175`); different
valid keys change that lookup and the generated schedule, and an empty or invalid list fails upstream
(`:812-817`).  The explicit pair selects the medium-box model for this deployment (`:1061-1070`), which defines
its box inline (`j2s7s300_end_effector_v1_mbox.xml:149-154`).  Without `obj_params`, `objects.csv:39967` ends in
CubeS and the first reset selects the CSV-mapped CubeS model, whose
`j2s7s300_end_effector_v1_CubeS.xml` comments out the `/objects.xml` include (`:149-153`); the explicit small-cube
branch uses `j2s7s300_end_effector_v1.xml` with the active absolute include (`:162`).

Every reset rewrites the selected MJCF's hand euler (`:875-879`) and recreates `MjSim` (`:875-879`, `:1281`).  On
the first reset, while `obj_keys` is empty, `select_object` reads the populated `objects.csv` (`:966-981`,
`:1165-1168`); an absent or empty CSV is generated from the shape keys (`:969-975`, `:895-964`).  The explicit
object pair bypasses `get_object`'s pop-and-rewrite path (`:986-999`, `:1171-1175`) and leaves the keys cached
across later resets; `:1002-1003` belongs to the CSV-selected branch.  The simulated model therefore is the
upstream's runtime file, not an immutable copy, and the pinned source mount is writable for this reason
(`writable-env.txt`).

`reset` is full: it creates a new `MjSim` and assigns the initial state (`:875-880`, `:1331-1347`, `:1367-1410`).
Gym 0.17.2's `TimeLimit` resets its counter and passes the native result through
(`gym/wrappers/time_limit.py:23-25`); the native reset returns `states` alone (`:1381-1410`), and the upstream
caller supplies its own `done=False` (`main_DDPGfD.py:158`).  The child sends one result, which the bridge
stores as the observation with empty info and both terminal flags cleared
(`MHS/sdk/src/mhs/bridge/sim_host_child.py:198-215,607-610`;
`MHS/sdk/src/mhs/bridge/gymnasium.py:3804-3823`); its tuple branch takes the first member as the observation and
uses the second only if it is a mapping.

The sim determinism kind is `none`: the bridge discards a supplied seed for this profile and returns the neutral
seed field `0` (`MHS/sdk/src/mhs/bridge/gymnasium.py:3651-3673`).  The deployed reset draws the CubeM orientation
with `np.random.rand()` (`:1208-1220`) and samples a row from one of the three populated
`with_noise/train_coords` files with `np.random.randint()` (`:1044`, `:1231-1247`); the alternate SciPy/NumPy
position fallback (`:821-849`, `:1248-1251`) is outside that populated-file path.  The native `seed()` stores a
separate `self.np_random` (`:1487-1489`).  The deployed native step and its reward/observation path show no
additional random draw (`:438-534`, `:631-685`, `:1495-1552`), while bridge autoreset repeats the reset draws
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3442-3452,3651-3673,3776-3802`).

One request tick executes one native control call of 15 MuJoCo steps at 10 ms each, for a 150 ms control period
(`:51`, `:130`, `:1516-1535`; `j2s7s300_end_effector_v1_mbox.xml:10`; installed
`mujoco_py/mjsim.pyx:68-78,115-129`).  The step loop runs its frame skips without wall-clock pacing (`:1495-1552`;
`MHS/spec/05-fidelity.md:76,169-174`).  `clock` is `lockstep`: the native loop advances only when called
(`:1516-1535`) and the bridge dispatches one native step per tick
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3442-3460`); reset creates a fresh simulation and calls `forward()` after
positioning (`:692-703`, `:875-880`).

The medium-box model integrates rigid bodies and contacts with explicitly parameterized object-ground and
object-finger friction pairs and velocity servos plus slider gravity-compensation motors
(`j2s7s300_end_effector_v1_mbox.xml:150-165,211-222`; `kinova_gripper_env.py:1510-1535`), but the package has no
measured match to physical contact or actuator response.  It declares nine joint-position channels and 17
rangefinders without configured sensor noise (`j2s7s300_end_effector_v1_mbox.xml:244-291`); the reset's
`with_noise` refers to stored starting poses (`kinova_gripper_env.py:552-561,1231-1255`).  The class attribute
`max_episode_steps` 30 (`:123`) is not applied by `step`; the registration configures 100 and installed Gym
0.17.2's `TimeLimit` wrapper adds that limit and sets `done` at call 100
(`gym-kinova-gripper/gym_kinova_gripper/__init__.py:3-6`; installed `gym/envs/registration.py:84-100`,
`gym/wrappers/time_limit.py:14-25`).  Native `done` comes from the lift rule (`:661-666,1545-1552`); the bridge's legacy
four-tuple path publishes `terminated=bool(done)` and `truncated=false`, preserving Gym's `TimeLimit.truncated`
marker in info (`MHS/sdk/src/mhs/bridge/gymnasium.py:3611-3636`).

The served backend has no checkpoint profile: upstream's `get_sim_state` and `set_sim_state` are position helpers
and do not capture the complete environment, wrapper and RNG state (`:346-353`;
`MHS/sdk/src/mhs/driver/families.py:2005-2019,2112-2116`).  `render()` and `render_img()` each create an `MjViewer`
and a GLFW window when called (`:1414-1419`, `:1424-1427`; installed `mujoco_py/mjviewer.py:15,27-28,110,136-137`,
`opengl_context.pyx:88-99`), and the constructor leaves `_viewer` `None` (`:108`); the served reset and step paths
never invoke either rendering entry point, and the isolated backend binds no render capability
(`MHS/sdk/src/mhs/driver/families.py:1893-1895`).  The deployment sets no display (`display.txt` is absent):
the served reset and step paths never call either entry point, so no X server is needed.

Deployment substitution: the clone documents MuJoCo 1.50 and a manual mujoco-py 1.50.1.0 build (`README.md:10`,
`:31-38`; `setup.md:5`, `:45-57`), whose native library needs a licence key (`README.md:15-24`,
`setup.md:11-30`); it documents Python 3.7 (`README.md:7-10`).  The run uses the public Linux x86-64 MuJoCo 2.1.0
archive (the run's asset input) and the PyPI `mujoco-py==2.1.2.14` binding
(the run's extra requirements and constraints); mujoco-py 2.1.2.14
builds and links `cymj` against `libmujoco210` and retains the `load_model_from_path`, `MjSim` and `MjViewer` APIs
the clone imports (`kinova_gripper_env.py:21-22`; installed `mujoco_py/__init__.py:1-12`, `utils.py:61-80`,
`builder.py:70-79,204-217,267-281,503-504`); numerical equivalence with the documented stack is not claimed.
The run inputs select Linux/amd64 (`platform.txt`), Python
3.10 (the default; no `python.txt`), the apt packages (`apt.txt`, including `patchelf` for the cymj link step),
the pins (`constraints.txt` and `requirements.txt`), the writable environment and pinned source mount
(`writable-env.txt`), the archive (`assets.json`), the loader variables (`run-env.json`, including
`MUJOCO_PY_FORCE_CPU=1` to skip the NVIDIA-driver probe; mujoco-py 2.1.2.14 then selects its Linux CPU builder
and builds the OSMesa shim against the archive's `libglewosmesa.so` and Mesa's software OSMesa, installed
`mujoco_py/builder.py:70-79,267-281`), and the `gym-kinova-gripper` source directory
(`source-path.txt`).  Gym 0.17.2 uses the legacy registration and adds `TimeLimit` without an observation checker;
the native 48-value Box and 82-value local result are supported by `kinova_gripper_env.py:211-237,496-534` and
installed `gym/envs/registration.py:84-100`.  NumPy 1.23.5 covers the upstream `xs == []` comparison
(`kinova_gripper_env.py:319-328,1381,1545`; installed `numpy/core/tests/test_deprecations.py:143-155`).  Cython
0.29.x is the build dependency for the binding's Cython callbacks and extension (`mujoco_py/cymj.pyx:67-92,104-109`;
`builder.py:89-110,239`).  Scikit-learn 1.2.2 loads the artifact at `kinova_gripper_env.py:248`
(the run's constraints).  GLFW, SciPy and Pillow correspond to the
imports at `kinova_gripper_env.py:17,28,38,43`; the compiler, GL/OSMesa libraries and loader variables support
the installed binding's Linux CPU build and load path (`mujoco_py/builder.py:70-79,204-217,267-281`,
`gl/osmesashim.c:1`, `utils.py:61-80`), and the writable run accommodates the binding build and the upstream MJCF
rewrite (`builder.py:89-110`; `kinova_gripper_env.py:875-879`).  The host's stop is the built-in `halt`, and
`close` only drops the viewer (`:1478-1480`).

Tags (short lowercase keywords): `grasping`, `kinova`, `j2s7s300`, `gym`, `mujoco`,
`reinforcement-learning`, `simulation`.
