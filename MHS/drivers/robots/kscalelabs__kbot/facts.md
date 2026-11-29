# Facts and tags for gh.kscalelabs/kbot

Every fact cites its source at commit `76aba70e3372fecf3583ed6dbe5f379d44c8511c`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (a file of the clone at its pinned commit). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| K-Bot is an open-source humanoid robot from K-Scale Labs | vendor_doc | README.md:3 |
| The project is in public alpha and the README warns that breaking changes are expected | vendor_doc | README.md:15 |
| The repository tracks ksim-kbot as a git submodule at path ksim-kbot with URL git@github.com:kscalelabs/ksim-kbot.git | upstream_code | .gitmodules:5-8 |
| The mechanical design notes say the hands can be swapped through a lens mount interface and use the same 48 volt power and CAN bus lines as the arm actuators | vendor_doc | mechanical/README.md:11 |

## Model citations and the git submodule

The card's model files (`ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/scene.mjcf` and its `robot.mjcf` include)
live inside the `ksim-kbot` git submodule. The pinned superproject commit records `ksim-kbot` as a gitlink
(`160000 commit e7681a1b908f606a8bb7322e8ae58662bb27ac0e`), and the checkout is at that commit, so the gate's G4
reader can read a `ksim-kbot/...:LINE` citation at the gitlink commit (it reports `G1.SUBMODULE_SOURCE` as
information). The fidelity comments in `driver.py` cite those model lines; the four `facts` entries still cite the
superproject files only. The model is read from the read-only checkout at run time and is never copied into this
package or imported, and the control envelope is derived by the bridge from `actuator_ctrlrange`, not copied into a
`Limit` or a Fact.

## Limits

The driver declares none. `cap.world.step.v1` takes `action.ctrl` with one interval per actuator, and the bridge
derives that interval from the loaded model's `actuator_ctrlrange` (source `upstream_code`, ref
`kbot-v2-feet/scene.mjcf:actuator_ctrlrange`; the bridge marks it as derived, so it is not a package Limit). `ticks` is bounded
by the family (1 to `max_ticks`, 10000 by default). The device is simulated (R0), so no limit is
`operator_required`.

## Fidelity contract

`driver.py` publishes two contracts. The class-level `fidelity` is the fake backend's: engine
`analytic:FakeMujoco (stand-in mujoco module, placeholder joint integration, no MuJoCo)`, level F0, determinism
`exact` with `seed_control` `none`, `timestep_ms` 2.0 (the stand-in's placeholder copy of MuJoCo's library default;
the served scene sets no `<option timestep>`), `realtime_factor` 0, clock `lockstep`, reset `full`,
`snapshot_restore` true (the bridge's basic checkpoint profile), and gaps that list the absent dynamics, the
mesh/contact/actuator/sensor omissions and the unvalidated engine.

`fidelity_by_backend["sim"]` is the real simulator's own complete contract. Each value cites the line that
establishes it (the clone or its pinned `ksim-kbot` submodule for model facts, the SDK MuJoCo bridge for
bridge-owned behaviour, and `sim.lock.json` for the engine version):

| field | value | evidence |
|---|---|---|
| engine | `mujoco` | the upstream imports `mujoco` (`ksim-kbot/ksim_kbot/standing/standing.py:14`) and loads a `scene.mjcf` with `mujoco.MjModel.from_xml_path` (`:252-254`; its default asset path at `:186-188` is the sibling `kbot-v2-lw-feet` scene); KSim owns the training step and imports MJX (`:18`); the served bridge loads the same file with `MjModel.from_xml_path` and calls `mj_step` (`MHS/sdk/src/mhs/bridge/mujoco.py:164`, `:568`) |
| fidelity_level | F1 | rigid-body scene with 20 motors (`ksim-kbot/ksim_kbot/kscale-assets/kbot-v2-feet/robot.mjcf:189-210`), collision boxes and contact pairs (`:145`, `:171`, `:212-215`) on a heightfield floor (`scene.mjcf:17`, `:21`); the 7 sensors, three with a noise attribute (`:217-225`), are not served, so F2 is not claimed |
| determinism | `none`, `seed_control` `none` | the clone states no determinism claim; the training task constructs KSim reset components (`standing.py:333-338`; the fixed `ResetDefaultJointPosition` is `common.py:104-117`) and samples actions with `seed=rng` (`standing.py:589`), but the served reset is `mj_resetData` and does not use the seed; the bridge publishes `none` (`MHS/sdk/src/mhs/bridge/mujoco.py:444-460`) |
| timestep_ms | 2.0 | the scene sets no `<option timestep>` (`scene.mjcf:1-23`, `robot.mjcf:1-226`), so the bridge reads MuJoCo's library default (`MHS/sdk/src/mhs/bridge/mujoco.py:178-181`); the pinned source does not state the number, and the training config for the sibling lw-feet scene states `dt=0.002` (`standing.py:639`) and assigns it (`:256`) |
| control period / frame skip | 20 ms, 10:1 | the asset metadata states `control_frequency` 50 (`.../kbot-v2-feet/metadata.json:104`) and the training config uses `ctrl_dt=0.02` (`standing.py:640`); the served step applies `ctrl` at every physics tick and has no decimation (`MHS/sdk/src/mhs/bridge/mujoco.py:561-569`), so this is a gap |
| realtime_factor / clock | 0 / `lockstep` | the clone states no pacing or step loop for the raw scene; the SDK bridge calls `mj_step` as the caller requests ticks and does not sleep (`MHS/sdk/src/mhs/bridge/mujoco.py:546-570`) |
| reset | `full` | the served reset is `mj_resetData` + `mj_forward` (`MHS/sdk/src/mhs/bridge/mujoco.py:526-527`); the clone's training reset components are not reproduced |
| snapshot_restore | true | the pinned `mujoco==3.17.0` (`sim.lock.json`) provides `mj_getState`/`mj_setState`; the bridge's `snapshot_exact` path restores `mjSTATE_INTEGRATION` (`MHS/sdk/src/mhs/bridge/mujoco.py:608-618`, `:785-812`); the model states nothing about snapshots |

The real simulator's gaps also say that the pinned source does not state the timestep, that no physical K-Bot was
compared, and that the engine version is outside the clone (the sim-backend run recorded in `sim.lock.json` resolves
`mujoco==3.17.0`).

## Safety

Simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or reset is
accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state stays
readable.

Tags: humanoid, k-scale, kbot, mujoco, robot, simulation
