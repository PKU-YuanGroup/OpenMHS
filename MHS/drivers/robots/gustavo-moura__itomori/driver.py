"""OpenMHS driver for gh.gustavo-moura/itomori: the Navigation2DEnv UAV environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` the Box order
``[angle change, velocity change]``, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The gate cannot import gymnasium (it is not installed where the gate runs) and package code never imports the clone,
so the ``fake`` backend is the package's own pure Python model of the default no-obstacle map.  A backend name that
``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native): the bridge
imports ``itomori`` first, whose module-level ``register`` calls (itomori/__init__.py:1-13) put the id in gymnasium's
registry, and then makes it with the clone's 10x10 no-obstacle map because the constructor's own default path
(navigation2d.py:22) does not exist.  The constructor defaults ``render_mode`` to ``human`` (:21) and reset and step
then call the pygame frame renderer (:232-233, :258-259), which opens a display (:388-392), so the sim run is served
under a virtual X display supplied by the run.

The ``fidelity`` attribute is the fake's contract (spec 05-fidelity FID-002) and
``fidelity_by_backend["sim"]`` publishes the real environment's contract, so the sim endpoint does not publish the
fake's engine, gaps or determinism notes.  Every fact cites a line of the clone at the pinned commit
(0c2da173bf989736f919772d3c6cbc2fea098b72).  This package is model-authored and unreviewed: the acceptance gate
checks the fake backend, and sim.lock.json records the gate run of the sim backend on the real upstream.

Line numbers under ``MHS/`` are those of OpenMHS main at 2b057e79.
"""

from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

NAV = "itomori/envs/navigation2d.py"
CONFIG = "itomori/envs/configs.py"
MAP = "itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json"
README = "README.md"
SETUP = "setup.py"

#: The pinned clone beside the driver package; the export the editable fallback mounts at /src is the other place.
_CLONE = Path("robots") / "gustavo-moura" / "itomori"


def _map_file() -> str:
    """Absolute path of the map the constructor is given, in the exported tree or the read-only clone.

    The constructor's default ``map_filepath`` names ``itomori/navigation2d_config/...`` (navigation2d.py:22), a
    directory the clone does not contain; the shipped default map is ``itomori/envs/navigation2d_configs/...``
    (:1-6) and ``read_map`` opens it as given (:169-175).  The pinned tree is at ``/src`` when the run mounts the
    export there and in the read-only clone beside this package otherwise.  The file is read by the upstream, never
    copied or changed.
    """
    workspace = Path(__file__).resolve().parents[4]
    for clone in (Path("/src"), workspace / _CLONE):
        candidate = clone / MAP
        if candidate.is_file():
            return str(candidate.resolve())
    return str((Path("/src") / MAP).resolve())


class ItomoriNavigation2D(GymnasiumDriver):
    device_id = "itomori_navigation2d"
    env_id = "itomori/Navigation2DEnv-v0"
    #: The id is registered only by the module-level register calls in the package __init__ (itomori/__init__.py:1-13);
    #: the bridge imports that module before gymnasium.make, as the clone's own example does (hello_world.py:4-12).
    env_module = "itomori"
    #: The constructor's own map path (navigation2d.py:22) is not in the clone; this is the shipped default map
    #: (itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json:1-6) read by read_map (:169-175).  No
    #: render_mode is passed: the constructor accepts only human and rgb_array (:39), so the sim run keeps the
    #: upstream default and renders into the run's virtual X display.
    env_kwargs = {"map_filepath": _map_file()}
    native = "itomori.envs:Navigation2DEnv"
    backends = {"fake": ".fake:FakeNavigation2DEnv"}
    display_name = "Itomori Navigation2D UAV environment"
    vendor, model = "Gustavo de Moura", "Navigation2DEnv-v0"
    tags = ["uav", "navigation", "risk-aware", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("itomori/Navigation2DEnv-v0 is registered with entry point itomori.envs:Navigation2DEnv and "
             "max_episode_steps=300", source="upstream_code", ref="itomori/__init__.py:3-7"),
        Fact("Importing itomori executes both module-level register calls, so the id is in the gymnasium registry "
             "before gymnasium.make", source="upstream_code", ref="itomori/__init__.py:1-13"),
        Fact("hello_world.py imports itomori, then makes itomori/Navigation2DEnv-v0 with rgb_array rendering and an "
             "explicit map", source="upstream_code", ref="hello_world.py:4-12"),
        Fact("navigation2d.py imports gymnasium, matplotlib, numpy, pygame, gymnasium.spaces and scipy.stats.norm "
             "at module scope", source="upstream_code", ref=f"{NAV}:4-13"),
        Fact("itomori.envs.utils imports yaml at module scope and navigation2d imports euclidean_distance from it "
             "(itomori/envs/navigation2d.py:12)", source="upstream_code", ref="itomori/envs/utils.py:3"),
        Fact("The constructor defaults render_mode to 'human' and accepts only 'human' or 'rgb_array'",
             source="upstream_code", ref=f"{NAV}:21-39"),
        Fact("The constructor's default map_filepath is the relative path "
             "itomori/navigation2d_config/maps/10x10/10x10_NoObstacle.json", source="upstream_code",
             ref=f"{NAV}:22"),
        Fact("default_uav_args sets velocity_initial 0, velocity_min 0, velocity_max 50, velocity_change_min -10, "
             "velocity_change_max 100, angle_initial 0, angle_change_min -10, angle_change_max 10, delta_T 0.1, "
             "gps_uncertainty_initial 0.5 and gps_uncertainty_increment 0.02", source="upstream_code",
             ref=f"{CONFIG}:2-13"),
        Fact("load_uav_args documents velocity in m/s, angle change in degrees/s, velocity change in m/s**2, "
             "delta_T in s and GPS uncertainty in m", source="upstream_code", ref=f"{NAV}:133-140"),
        Fact("The observation space is a Dict of origin (x, y in 0..50), destination (x, y in 0..size) and "
             "agent_location (x, y in 0..size; velocity in velocity_min..velocity_max; angle unbounded and "
             "risk/GPS uncertainty in 0..inf)", source="upstream_code", ref=f"{NAV}:79-98"),
        Fact("The action space is a Box(2) of [angle change, velocity change] with low "
             "[angle_change_min, velocity_change_min] and high [angle_change_max, velocity_change_max], dtype float",
             source="upstream_code", ref=f"{NAV}:100-111"),
        Fact("The starting agent location is [origin x, origin y, velocity_initial, angle_initial]",
             source="upstream_code", ref=f"{NAV}:55-62"),
        Fact("_move unpacks the action as ac, vc = action, so the first action value is the angle change and the "
             "second the velocity change", source="upstream_code", ref=f"{NAV}:325"),
        Fact("A step sets velocity to v + velocity_change*delta_T clipped to [velocity_min, velocity_max] and the "
             "angle to a + angle_change*delta_T clipped to [angle_change_min, angle_change_max]", source="upstream_code",
             ref=f"{NAV}:329-335"),
        Fact("A step then advances x by v_next*cos(angle_next)*delta_T + velocity_change*cos(angle_next)*delta_T**2/2 "
             "(sin for y) and clips each coordinate to [0, size]", source="upstream_code", ref=f"{NAV}:337-343"),
        Fact("reset sets timestep 0, previous_agent_location None, the agent at the starting location with risk from "
             "chance_constraint and the current gps_uncertainty, and the history to that one location",
             source="upstream_code", ref=f"{NAV}:217-235"),
        Fact("step increments timestep, adds gps_uncertainty_increment to gps_uncertainty, appends the new location "
             "to the history, and returns observation, reward, terminated, truncated=False and info",
             source="upstream_code", ref=f"{NAV}:237-261"),
        Fact("destination_tolerance is 1.5 m", source="upstream_code", ref=f"{NAV}:46"),
        Fact("is_done is true when the distance to the destination is below destination_tolerance or the agent "
             "failed", source="upstream_code", ref=f"{NAV}:202-212"),
        Fact("is_outofbounds is true when any coordinate is <= 0 or >= size", source="upstream_code",
             ref=f"{NAV}:214-215"),
        Fact("is_failed is true when the agent is out of bounds or its segment hits an obstacle", source="upstream_code",
             ref=f"{NAV}:194-200"),
        Fact("The reward is distance_weight*distance + steps_weight*len(agent_location_history) + risk_weight*risk, "
             "and math.inf when the agent failed", source="upstream_code", ref=f"{NAV}:349-369"),
        Fact("reward_weights defaults to distance 0.9, steps 0.1 and risk 0, and the constructor asserts that the "
             "weights sum to 1", source="upstream_code", ref=f"{NAV}:24-42"),
        Fact("A map JSON declares size in m, origin [x, y], destination [x, y] and a list of polygon obstacles",
             source="upstream_code", ref=f"{NAV}:162-166"),
        Fact("The 10x10_NoObstacle.json map has size 10, origin [1, 1], destination [9, 9] and no obstacles",
             source="upstream_code", ref=f"{MAP}:1-6"),
        Fact("step always returns truncated=False", source="upstream_code", ref=f"{NAV}:255"),
        Fact("reset calls _render_frame when render_mode is 'human'", source="upstream_code", ref=f"{NAV}:232-233"),
        Fact("step calls _render_frame when render_mode is 'human'", source="upstream_code", ref=f"{NAV}:258-259"),
        Fact("_render_frame initializes pygame and opens the display with pygame.display.set_mode",
             source="upstream_code", ref=f"{NAV}:388-392"),
        Fact("The shipped default no-obstacle map is at itomori/envs/navigation2d_configs/maps/10x10/"
             "10x10_NoObstacle.json, not at the constructor's default itomori/navigation2d_config/... path "
             "(navigation2d.py:22)", source="upstream_code", ref=f"{MAP}:1-6"),
        Fact("README documents pip install -e . for this package", source="vendor_doc", ref=f"{README}:62-68"),
        Fact("setup.py calls setup() twice, first for itomori 1.0.0 with find_packages() and then for itomori "
             "0.0.1 without packages", source="upstream_code", ref=f"{SETUP}:3-18"),
        Fact("Neither setup call declares the map JSON as package data", source="upstream_code",
             ref=f"{SETUP}:3-18"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The bridge derives the
    #: engine, the determinism kind and the lockstep clock; they are written out so the whole contract reads in one
    #: place.  ``fidelity_by_backend["sim"]`` below is the real environment's contract.
    fidelity = {
        "engine": "itomori:Navigation2DEnv-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) and cap.world.seed.v1 are accepted, but the environment draws no random numbers: "
                     "a reset always starts at the map origin, so the same seed and actions reproduce the same "
                     "trajectory.  The bridge reports seeded because the environment exposes no get_state/set_state "
                     "for exact replay; the fake uses the same equations as the upstream class.",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0 kinematic point model: an action applies a velocity change and an angle change directly; there is "
            "no mass, force, drag, actuator, contact or friction model",
            "no sensor or noise model: GPS uncertainty is a deterministic increment per step and risk is the "
            "obstacle chance constraint; the fake models the no-obstacle map, so its risk is always 0",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (delta_T 0.1 s) "
            "only",
            "no physical device is modelled and the model was never validated against one",
            "the fake backend re-implements only the default 10x10 no-obstacle map, ignores map files, obstacles and "
            "the uav/reward configuration, and was not compared with the upstream environment",
            "the upstream default map_filepath (itomori/navigation2d_config/maps/10x10/10x10_NoObstacle.json) does "
            "not match the data in the clone (itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json); "
            "the fake models the shipped map, and the sim backend passes that file explicitly through env_kwargs",
            "the fake has no renderer and opens no window; the upstream reset and step render through pygame in "
            "human mode (navigation2d.py:232-233, :258-259, :388-392), which the fake does not model",
            "the fake returns Python lists where upstream returns numpy arrays; both compute in float64 but the "
            "trigonometric calls and operation order differ, so state hashes can differ in the last bits",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The fidelity contract of the real itomori environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  The model is F0: it is a kinematic point model with no mass, force, contact or contact dynamics
    #: (navigation2d.py:306-347).  The clock is ``lockstep``: reset sets the native timestep to zero, each
    #: native step increments it once (:217-239), and the bridge calls one native step per dispatched tick
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3290); the human render clock limits throughput (:17, :549-557).
    #: ``realtime_factor`` is 0.4: four rendered frames per second (:17, :258-259, :549-557) times delta_T = 0.1 s
    #: (configs.py:11) give the nominal render-limited ceiling of 4 × 0.1 simulated seconds per wall-clock second;
    #: actual throughput can be lower.  ``reset`` is
    #: ``partial``: it restores the agent start, timestep and history (:217-235) but the observation carries the
    #: accumulated GPS uncertainty (:151-154, :217-250; configs.py:12-13).  ``snapshot_restore`` is false: the driver
    #: declares no checkpoint profile and the SDK's protocol snapshot support depends on that profile
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214).  The sim backend keeps the reset seed parameter and the SDK's
    #: next-reset seed capability (MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224, 3581-3596), but the seed does not
    #: restore the accumulated GPS uncertainty, so the determinism kind is ``none``.  The constructor defaults
    #: render_mode to human (:21) and reset/step call the pygame renderer (:232-233, :258-259, :388-392), so the
    #: gate's display is a virtual X display supplied for the run.  The sim stop is the runtime's software latch: the
    #: environment publishes no stop and the driver declares no process host.
    fidelity_by_backend = {
        "sim": {
            "engine": "itomori:Navigation2DEnv-v0 (kinematic point model)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "notes": "Reset forwards `seed` to Gymnasium. The served transition uses fixed arithmetic, and episode "
                         "reset preserves accumulated GPS uncertainty. A fresh environment instance starts with the "
                         "configured uncertainty (navigation2d.py:50-52, 151-154, 217-250, 325-347, 630-658; "
                         "configs.py:12-13).",
            },
            "timestep_ms": 100.0,
            "realtime_factor": 0.4,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "F0 kinematic point model: an action applies a velocity change and an angle change directly "
                "(navigation2d.py:329-343); there is no mass, force, drag, actuator, contact or friction model",
                "Observations return the simulated position without sampled sensor noise. GPS uncertainty increases "
                "by 0.02 m per step and is used as the Gaussian scale for analytic obstacle risk. The served map has "
                "no obstacles, so risk is zero (navigation2d.py:178-183, 242-250, 630-658; "
                "itomori/envs/navigation2d_configs/maps/10x10/10x10_NoObstacle.json:5).",
                "reset is partial: it restores the agent start, timestep and history (navigation2d.py:217-235) but "
                "not gps_uncertainty, which keeps its accumulated value across episodes (:151-154, :217-250; "
                "configs.py:12-13); the GPS uncertainty in the reset observation therefore depends on the previous "
                "episode",
                "the environment reads the map file it is given (navigation2d.py:156-176) and its own default path "
                "(:22) is not in the clone; the sim backend passes the shipped 10x10 no-obstacle map explicitly "
                "(driver.py env_kwargs), so the served scene is that map, not the broken default path",
                "the constructor defaults render_mode to human (:21) and reset/step call _render_frame, which "
                "opens a pygame display (:232-233, :258-259, :388-392); the sim gate runs under a virtual X display "
                "supplied for the run",
                "Each step advances 100 ms of simulated time. Synchronous human rendering limits completed steps to "
                "at most four per second. The state update uses fixed `delta_T` (navigation2d.py:555-557, :258-261; "
                "configs.py:11).",
                "snapshot and restore are not offered: the upstream `Navigation2DEnv` class exposes no state capture "
                "or restore method (navigation2d.py:16-708)",
                "A step that enters the upstream failure state (out of bounds, or a segment that hits an obstacle) "
                "gets the reward math.inf and ends the episode (navigation2d.py:194-212,253-254,349-352). The bridge "
                "rejects a non-finite reward and reports MHS.DEVICE.FAULTED for that step "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3460-3462), so a failed episode ends in a device fault, not in "
                "a terminal step.",
                "The served point model identifies no physical airframe and supplies no hardware-validation evidence",
                "the e-stop is the runtime's software latch, not an upstream function: the environment publishes "
                "no stop or pause method (navigation2d.py:16-761), so the endpoint refuses further step/reset after "
                "the latch and the last state stays readable",
            ],
        },
    }
