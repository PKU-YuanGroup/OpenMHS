"""OpenMHS driver for gh.tudelft-cns-atm/bluesky-gym: the ``DescentEnv-v0`` environment (a Gymnasium family driver).

BlueSky-Gym registers seven air-traffic environments (``bluesky_gym/__init__.py:4-46``).  This package serves
``DescentEnv-v0``: the vertical-control task in which the agent commands the aircraft's vertical speed while the
aircraft approaches a runway (``bluesky_gym/envs/descent_env.py:31``).  A ``GymnasiumDriver`` is configuration only:
``env_id`` names the environment and the bridge derives the whole contract from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values: [v]}`` bounded by ``Box(-1, 1, (1,))``
(``descent_env.py:61``), ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.
The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.

The gate cannot import the upstream package at import time (it needs ``bluesky-simulator``, gymnasium, numpy, pygame,
torch and stable-baselines3, ``pyproject.toml:4-11``, and package code never imports the clone), so the ``fake``
backend is the package's own pure-Python stand-in (fake.py).  Importing ``bluesky_gym`` does not register
``DescentEnv-v0``: ``register_envs`` is defined at ``bluesky_gym/__init__.py:4`` and the ``register`` call is inside
it (``:6-10``), and the module never calls the function.  The ``sim`` backend is ``_build_sim_env``, which follows
the documented sequence ``bluesky_gym.register_envs()`` then ``gym.make`` (``README.md:22-26``) with
``render_mode=None`` (``README.md:43``, the constructor default at ``descent_env.py:47``).  That path was not run
here.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): a pure-Python stand-in that
moves altitude by the commanded vertical speed and never runs BlueSky.  ``fidelity_by_backend["sim"]`` is the real
simulator's own contract: the upstream steps the ``bluesky-simulator`` library (``README.md:3``,
``pyproject.toml:10``, ``descent_env.py:4`` and ``:187-189``), a kinematic aircraft-performance model rather than a
force/contact engine, so that contract is F0 too but has its own engine, timing, determinism, reset and gaps.  The
served ``DescentEnv`` constructs no force, contact, actuator, sensor or noise model; the clone's wind and uncertainty
wrappers are not applied.  The reset is partial, and the engine timestep is BlueSky's ``DT 1`` step, run 30 times per
environment step.  Every constant and rule cites a line of the pinned clone; the ``DT`` unit and the duplicate-callsign
behaviour come from the resolved ``bluesky-simulator`` 1.1.1 source recorded in ``sim.lock.json``.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and its evidence is ``contract_checked``, never
an MHS-Device level.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "bluesky_gym/envs/descent_env.py"
INIT = "bluesky_gym/__init__.py"
README = "README.md"


def _build_sim_env(**_options):
    """Build the real ``DescentEnv-v0`` for the ``sim`` backend.

    Importing ``bluesky_gym`` only defines ``register_envs`` (``bluesky_gym/__init__.py:1-4``).  The
    ``register(id="DescentEnv-v0", ...)`` call is inside that function (``:6-10``), and the module body does not
    call it, so an ``env_module`` import cannot put the id in the registry.  ``README.md:22-26`` is the documented
    sequence: ``bluesky_gym.register_envs()`` then ``gym.make``.  ``render_mode=None`` is the constructor default
    (``descent_env.py:47``) and the training example (``README.md:43``); ``pygame.display.set_mode`` runs only when
    ``render_mode == "human"`` (``descent_env.py:211-214``).  The constructor starts BlueSky with
    ``bs.init(mode='sim', detached=True)`` (``descent_env.py:67-68``).  ``register_envs`` has no
    already-registered guard, and the gate builds more than one driver in one process, so a second call is skipped
    once ``gym.spec`` finds the id.  The return value is ``gym.make``'s object, including the
    ``max_episode_steps=300`` TimeLimit from the registration.  Nothing here wraps that object or changes its step.
    The fake backend never imports it.
    """
    import gymnasium as gym
    import bluesky_gym

    try:
        gym.spec("DescentEnv-v0")
    except gym.error.NameNotFound:
        bluesky_gym.register_envs()
    return gym.make("DescentEnv-v0", render_mode=None)


class Descent(GymnasiumDriver):
    device_id = "bluesky-descent"
    env_id = "DescentEnv-v0"
    native = "bluesky_gym.envs.descent_env:DescentEnv"
    #: ``fake`` is the package stand-in.  ``sim`` calls register_envs (the register calls are not at import) and
    #: returns gym.make("DescentEnv-v0", render_mode=None), the documented headless environment.
    backends = {"fake": ".fake:FakeDescentEnv", "sim": _build_sim_env}
    display_name = "BlueSky-Gym DescentEnv-v0 (vertical control)"
    vendor, model = "TU Delft CNS/ATM", "DescentEnv-v0"
    tags = ["air-traffic-management", "bluesky", "descent", "vertical-control", "reinforcement-learning",
            "simulation", "gymnasium"]
    facts = [
        Fact("DescentEnv-v0 is registered with entry point bluesky_gym.envs.descent_env:DescentEnv and "
             "max_episode_steps=300", source="upstream_code", ref=f"{INIT}:6-10"),
        Fact("register_envs is defined in the module body and the DescentEnv-v0 register call is inside that "
             "function; importing bluesky_gym does not call register_envs", source="upstream_code",
             ref=f"{INIT}:1-10"),
        Fact("The documented setup calls bluesky_gym.register_envs() and then gym.make", source="vendor_doc",
             ref=f"{README}:22-26"),
        Fact("The training example passes render_mode=None to gym.make", source="vendor_doc",
             ref=f"{README}:43"),
        Fact("DescentEnv.__init__ defaults render_mode to None", source="upstream_code", ref=f"{ENV}:47"),
        Fact("When bs.sim is None the constructor calls bs.init(mode='sim', detached=True)",
             source="upstream_code", ref=f"{ENV}:67-68"),
        Fact("The environment imports bluesky as bs", source="upstream_code", ref=f"{ENV}:4"),
        Fact("The package declares bluesky-simulator>=1.0.7 as a dependency", source="upstream_code",
             ref="pyproject.toml:10"),
        Fact("The README says BlueSky-Gym is built on BlueSky and Gymnasium", source="vendor_doc",
             ref=f"{README}:3"),
        Fact("pygame.display.set_mode runs only when render_mode is human", source="upstream_code",
             ref=f"{ENV}:211-214"),
        Fact("DescentEnv is a gymnasium.Env subclass", source="upstream_code", ref=f"{ENV}:31"),
        Fact("The action space is a Box from -1 to 1 with shape (1,)", source="upstream_code", ref=f"{ENV}:61"),
        Fact("The observation space is a Dict of altitude, vz, target_altitude and runway_distance, each a Box "
             "from -inf to +inf", source="upstream_code", ref=f"{ENV}:52-59"),
        Fact("ACTION_2_MS is 12.5", source="upstream_code", ref=f"{ENV}:17"),
        Fact("_get_action multiplies the action by ACTION_2_MS and its comment says the result is metres per "
             "second", source="upstream_code", ref=f"{ENV}:145-147"),
        Fact("A non-negative action sets the target altitude to 1000000 (a climb command) and a negative action "
             "sets it to 0 (a descent command) before setting the selected vertical speed",
             source="upstream_code", ref=f"{ENV}:154-159"),
        Fact("The environment sends BlueSky the stack command 'DT 1;FF'; the clone does not state the unit of the "
             "DT value", source="upstream_code", ref=f"{ENV}:71"),
        Fact("ACTION_FREQUENCY is 30", source="upstream_code", ref=f"{ENV}:29"),
        Fact("step calls bs.sim.step() ACTION_FREQUENCY times before it reads the observation",
             source="upstream_code", ref=f"{ENV}:187-194"),
        Fact("A reset calls super().reset(seed=seed) and then draws the initial altitude with np.random.randint("
             "ALT_MIN, ALT_MAX) and the target altitude as that altitude plus np.random.randint("
             "-TARGET_ALT_DIF, TARGET_ALT_DIF); the clone calls no np.random.seed",
             source="upstream_code", ref=f"{ENV}:161-170"),
        Fact("DescentEnv defines reset, step and close and no get_state or set_state", source="upstream_code",
             ref=f"{ENV}:161-276"),
        Fact("ALT_MIN is 2000, ALT_MAX is 4000 and TARGET_ALT_DIF is 500", source="upstream_code",
             ref=f"{ENV}:23-25"),
        Fact("A reset calls bs.traf.cre('KL001', actype='A320', acalt=alt_init, acspd=AC_SPD) and switches VNAV "
             "off; it does not delete existing traffic or call bs.sim.reset (the only reset call is commented out "
             "at :199)", source="upstream_code", ref=f"{ENV}:161-181"),
        Fact("AC_SPD is 150", source="upstream_code", ref=f"{ENV}:27"),
        Fact("The observation normalisation constants are ALT_MEAN 1500, ALT_STD 3000, VZ_MEAN 0, VZ_STD 5, "
             "RWY_DIS_MEAN 100 and RWY_DIS_STD 200", source="upstream_code", ref=f"{ENV}:10-15"),
        Fact("The observation divides (altitude - ALT_MEAN) by ALT_STD, (vz - VZ_MEAN) by VZ_STD, "
             "(target_altitude - ALT_MEAN) by ALT_STD and (runway_distance - RWY_DIS_MEAN) by RWY_DIS_STD",
             source="upstream_code", ref=f"{ENV}:104-107"),
        Fact("runway_distance is DEFAULT_RWY_DIS (200) minus the great-circle distance from 52N 4E to the "
             "aircraft times NM2KM (1.852)", source="upstream_code", ref=f"{ENV}:94-101"),
        Fact("The reward is abs(target_altitude - altitude) * ALT_DIF_REWARD_SCALE while the runway is ahead and "
             "the altitude is positive, CRASH_PENALTY when the altitude is zero or below, and altitude * "
             "RWY_ALT_DIF_REWARD_SCALE when the runway is reached", source="upstream_code", ref=f"{ENV}:127-143"),
        Fact("ALT_DIF_REWARD_SCALE is -5/3000, CRASH_PENALTY is -100 and RWY_ALT_DIF_REWARD_SCALE is -50/3000",
             source="upstream_code", ref=f"{ENV}:19-21"),
        Fact("A terminated step deletes every aircraft from the BlueSky traffic", source="upstream_code",
             ref=f"{ENV}:200-203"),
        Fact("close sends 'quit' to the BlueSky stack", source="upstream_code", ref=f"{ENV}:276-277"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop the runtime refuses step and reset until "
                  "mhs.safety.reset clears the latch, and the last world state stays readable")
    #: The FAKE backend's contract (the gate serves this backend).  ``FakeDescentEnv`` (fake.py:81) is a
    #: pure-Python kinematic stand-in: it moves altitude by the commanded vertical speed and never calls BlueSky
    #: (fake.py:146-159).  The real simulator's own contract is ``fidelity_by_backend["sim"]`` below; the two are
    #: different implementations and do not share this object.
    fidelity = {
        "engine": "analytic:FakeDescentEnv (pure-Python kinematic stand-in, no BlueSky)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random and draws the initial altitude and "
                     "target in the upstream ranges (fake.py:106-117), and its step rule is deterministic. Upstream "
                     "reset(seed) calls gymnasium's super().reset(seed=seed) (descent_env.py:163) but draws the "
                     "altitude and target with numpy's global generator (descent_env.py:169-170), so one seed does "
                     "not replay both implementations",
        },
        # 30000 ms is this fake's copied 30 x DT 1 period (fake.py:47-49 and :152-154); the clone states no unit for
        # DT (descent_env.py:29, :71 and :187-189).
        "timestep_ms": 30000.0,
        # The fake never sleeps and has no wall-clock loop (fake.py:146-159).
        "realtime_factor": 0,
        # Only reset and step change the fake's state (fake.py:141 and :146).
        "clock": "lockstep",
        # _reset rewrites every fake state attribute (fake.py:106-117).
        "reset": "full",
        # The fake has reset, step and close and no get_state/set_state (fake.py:141, :146 and :161).
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake moves altitude by the commanded vertical speed and closes the runway "
            "distance at a placeholder rate (fake.py:146-159); it runs no BlueSky aircraft performance, force, "
            "contact, actuator, sensor or noise model",
            "the fake ignores the upstream's selected-altitude switch that sets a climb or descent target before "
            "the vertical speed (descent_env.py:154-159); it applies the vertical speed directly",
            "the fake draws the reset altitude and target with Python's random.Random, while upstream draws them "
            "with numpy's global generator (descent_env.py:169-170), so one seed gives different initial states on "
            "the two implementations",
            "the fake's initial runway distance and closure rate are placeholders, not BlueSky's aircraft position "
            "and ground speed; upstream computes runway_distance from the great-circle distance to 52N 4E "
            "(descent_env.py:94-101)",
            "the fake does not render the rgb_array or human frames the environment declares (descent_env.py:45)",
            "the fake offers no snapshot or restore; DescentEnv exposes reset (descent_env.py:161), step (:183) and "
            "close (:276) and no get_state or set_state",
            "no physical device is modelled and the fake was never compared with the upstream simulator or a "
            "physical aircraft",
            "no wall-clock pacing: realtime_factor 0, and one tick advances the fake's state by the copied "
            "30000 ms period only",
            "timestep_ms 30000.0 copies ACTION_FREQUENCY=30 and the DT 1 setting (descent_env.py:29, :71 and "
            ":187-189); the clone does not state the unit of DT, so the fake's simulated time is not an "
            "upstream-stated duration",
        ],
    }
    #: The SIM backend's own contract: the real ``DescentEnv-v0`` steps the ``bluesky-simulator`` library.  Each
    #: value cites the pinned clone; the DT unit and the duplicate-callsign behaviour are from the resolved
    #: ``bluesky-simulator`` 1.1.1 source recorded in sim.lock.json.  ``engine``: README.md:3 ("Built on BlueSky"),
    #: pyproject.toml:10 (bluesky-simulator>=1.0.7), descent_env.py:4 (import bluesky as bs), :68
    #: (bs.init(mode='sim', detached=True)) and :189 (bs.sim.step()).
    #: ``fidelity_level`` F0: the agent commands a selected altitude and vertical speed (descent_env.py:145-159) and
    #: BlueSky advances a kinematic aircraft-performance model (descent_env.py:187-189); the served DescentEnv
    #: constructs no force, contact, actuator, sensor or noise model (the clone's wind and uncertainty wrappers are
    #: not applied), so F1/F2 are not claimed.
    #: ``determinism`` statistical with no seed control: reset(seed) calls super().reset(seed=seed)
    #: (descent_env.py:163), which seeds gymnasium's own generator, but the altitude and target are drawn with
    #: np.random.randint from numpy's global generator (descent_env.py:169-170) and the clone calls no
    #: np.random.seed, so the reset seed does not control those draws; they are uniform over the stated ranges
    #: (descent_env.py:23-25 and :169-170), which is the declared statistical distribution.
    #: ``timestep_ms`` 1000.0 is BlueSky's engine step: ``DT 1`` sets the simulation timestep (descent_env.py:71),
    #: whose unit is seconds (bluesky-simulator 1.1.1, sim.lock.json:34; bluesky/core/simtime.py:20-30,
    #: bluesky/simulation/simulation.py:47-48 and bluesky/stack/basecmds.py:200-205).  One cap.world.step.v1 tick
    #: runs ACTION_FREQUENCY=30 of those steps (descent_env.py:29 and :187-189), a 30000 ms control period; the
    #: package has no operating_notes field, so the repeat is disclosed in the gaps.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: step calls bs.sim.step() 30 times and returns without a sleep
    #: or wall-clock loop (descent_env.py:187-194); the constructor sets BlueSky's FF fast-forward mode
    #: (descent_env.py:71), and only step advances the simulation.
    #: ``reset`` partial: reset clears the episode totals and redraws the start (descent_env.py:161-181), but it
    #: does not call bs.sim.reset() (the only call is commented out at :199) and bs.traf.cre refuses an existing
    #: KL001 (bluesky-simulator 1.1.1, bluesky/traffic/traffic.py:208-210), so a reset after a truncated episode
    #: keeps the old aircraft and BlueSky state.
    #: ``snapshot_restore`` false: the served lifecycle is reset, step and close (descent_env.py:161, :183 and
    #: :276), no get_state/set_state, and the driver declares no checkpoint_by_backend.
    fidelity_by_backend = {
        "sim": {
            "engine": "bluesky-simulator:bs.sim.step (BlueSky air-traffic simulation)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "statistical",
                "seed_control": "none",
                "notes": "reset(seed) calls gymnasium's super().reset(seed=seed) (descent_env.py:163), but the "
                         "initial altitude and target are drawn with np.random.randint from numpy's global "
                         "generator (descent_env.py:169-170); the clone calls no np.random.seed, so the reset seed "
                         "does not control those draws and the same seed does not repeat a trajectory. The draws "
                         "are uniform over ALT_MIN..ALT_MAX-1 and -TARGET_ALT_DIF..TARGET_ALT_DIF-1 "
                         "(descent_env.py:23-25 and :169-170), which is the declared statistical distribution",
            },
            # DT 1 is the engine step (descent_env.py:71); the unit is seconds in bluesky-simulator 1.1.1 at the
            # sim.lock version (bluesky/core/simtime.py:20-30 and bluesky/simulation/simulation.py:47-48).
            # ACTION_FREQUENCY=30 such steps run per cap.world.step.v1 tick (descent_env.py:29 and :187-189), a
            # 30000 ms control period disclosed in the gaps.
            "timestep_ms": 1000.0,
            # Step runs 30 bs.sim.step() calls and returns without a sleep or wall-clock loop
            # (descent_env.py:187-194); the constructor also sets BlueSky's FF fast-forward mode
            # (descent_env.py:71).
            "realtime_factor": 0,
            # Only step advances the BlueSky simulation; the constructor sets FF but no background clock or loop
            # runs in the served code (descent_env.py:71 and :187-194).
            "clock": "lockstep",
            # Reset clears the episode totals and redraws the start, but it does not call bs.sim.reset() (the call
            # is commented out at :199) and bs.traf.cre refuses an existing KL001, so it is not a full reset
            # (descent_env.py:161-181; bluesky-simulator 1.1.1, bluesky/traffic/traffic.py:208-210).
            "reset": "partial",
            # The served lifecycle is reset, step and close (descent_env.py:161, :183 and :276); no
            # get_state/set_state, and the driver declares no checkpoint_by_backend.
            "snapshot_restore": False,
            "gaps": [
                "F0 kinematic aircraft-performance model, not F1 rigid-body dynamics: the action selects a target "
                "altitude and vertical speed (descent_env.py:145-159) and bs.sim.step advances BlueSky "
                "(descent_env.py:187-189); the served DescentEnv constructs no force, contact, actuator, sensor or "
                "noise model, and the clone's wind and uncertainty wrappers are not applied",
                "the pinned bluesky-gym clone sets DT 1 (descent_env.py:71) but does not state its unit; the 1000 ms "
                "engine step uses the seconds unit of bluesky-simulator 1.1.1 at the sim.lock version "
                "(bluesky/core/simtime.py:20-30, bluesky/simulation/simulation.py:47-48 and "
                "bluesky/stack/basecmds.py:200-205). One cap.world.step.v1 tick runs ACTION_FREQUENCY=30 of those "
                "engine steps (descent_env.py:29 and :187-189), a 30000 ms control period",
                "no wall-clock pacing: realtime_factor 0; step runs 30 bs.sim.step() calls and returns without a "
                "sleep or wall-clock loop (descent_env.py:187-194), the constructor sets FF fast-forward "
                "(descent_env.py:71), and the clone states no wall-clock rate",
                "the reset seed is not wired to the draws: reset(seed) calls super().reset(seed=seed) "
                "(descent_env.py:163), which seeds gymnasium's own generator, but the altitude and target come from "
                "numpy's global generator (descent_env.py:169-170) and no np.random.seed call exists in the clone, "
                "so a seed does not replay an episode",
                "reset is partial: reset clears the episode totals and redraws the start (descent_env.py:161-181), "
                "but it does not call bs.sim.reset() (the only call is commented out at :199); it calls "
                "bs.traf.cre('KL001', ...) (:172), and BlueSky's cre refuses a callsign that already exists "
                "(bluesky-simulator 1.1.1, bluesky/traffic/traffic.py:208-210), so a reset after a truncated episode "
                "leaves the old aircraft and BlueSky time/state in place",
                "no snapshot or restore: DescentEnv serves reset (descent_env.py:161), step (:183) and close "
                "(:276), defines no get_state or set_state, and the driver declares no checkpoint_by_backend, so "
                "the Gymnasium bridge serves no protocol snapshot or restore",
                "the served DescentEnv applies none of the clone's wind or uncertainty wrappers and creates no "
                "intruders; BlueSky's own wind, turbulence and noise models are not enabled by the served code, so "
                "this contract makes no claim about them",
                "no physical aircraft is modelled or validated: F3 is not claimed and no measured trajectory was "
                "compared",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in in fake.py "
                "and was never compared with this simulator",
            ],
        },
    }
