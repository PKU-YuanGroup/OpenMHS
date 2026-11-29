"""OpenMHS driver for gh.hewlettpackard/sustain-cluster: the TaskSchedulingEnv Gymnasium environment.

SustainCluster is a benchmark and Gymnasium-compatible simulation of a geo-distributed datacenter cluster; the
environment RL agents interact with is ``envs.task_scheduling_env:TaskSchedulingEnv``.  A GymnasiumDriver is
configuration only: ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by the
environment's ``Discrete`` action space, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.

The environment has no ``gymnasium.register`` entry.  Its constructor needs a DatacenterClusterManager, a start and
end time and a reward function (``envs/task_scheduling_env.py:28-30``), and ``train_SAC_agent.make_env`` is the
upstream function that builds that object from the shipped YAML (``train_SAC_agent.py:63-95``).  The ``sim`` backend
calls the same constructors.  The only path it changes is the workload file: the YAML names a ``.pkl`` that this
commit does not contain (``.gitignore:38``), and the README ships that pickle inside the sibling ``.zip``
(``README.md:846-848``).  The loader reads an existing path with ``pd.read_pickle``
(``simulation/cluster_manager.py:358-362``), so the factory passes the absolute path of that zip, which is already
in the clone.  It does not extract the archive, rewrite a config, or write any file.  The ``fake`` backend remains
the package's pure Python stand-in (``fake.py``).  This package is model-authored and unreviewed.  The original
workspace did not install or run the upstream stack; the sim contract below is read from the pinned code.

The class-level ``fidelity`` attribute is the FAKE backend's contract (F0: the pure-Python stand-in of ``fake.py``,
which never runs the upstream's step at ``envs/task_scheduling_env.py:255-386``).  ``fidelity_by_backend["sim"]`` is
the real upstream simulator's own contract (F0: the analytic ``TaskSchedulingEnv -> DatacenterClusterManager ->
SustainDC`` stack).  The two backends are different implementations, so their contracts differ
(``envs/task_scheduling_env.py:255-386``, ``simulation/cluster_manager.py:186-346``,
``envs/sustaindc/sustaindc_env.py:362``).  Every constant and rule cites a
line of the clone at the pinned commit (3f6ea95cb835b89ba50b0ef76d66d14b8037643e).
"""

from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

ENV = "envs/task_scheduling_env.py"
SIM_CONFIG = "configs/env/sim_config.yaml"
#: The pickle named by the shipped simulation config (configs/env/sim_config.yaml:9).  .gitignore:38 ignores
#: ``*.pkl``, so this commit tracks only the sibling zip the README describes (README.md:846-848).
WORKLOAD_ZIP = "data/workload/alibaba_2020_dataset/result_df_full_year_2020.zip"


def _clone_root() -> Path:
    """The pinned tree that holds the workload zip and the YAML ``make_env`` reads.

    The sim run puts that tree on ``PYTHONPATH`` (it has no setup.py).  ``envs/task_scheduling_env.py`` then
    lives one directory under the clone root, next to ``configs/`` and ``data/``.
    """
    import envs.task_scheduling_env as scheduling

    root = Path(scheduling.__file__).resolve().parents[1]
    if (root / WORKLOAD_ZIP).is_file() and (root / SIM_CONFIG).is_file():
        return root
    raise FileNotFoundError(
        f"{WORKLOAD_ZIP} is not next to the imported envs.task_scheduling_env ({scheduling.__file__})")


def _build_sim_env(**_options):
    """Build the real ``TaskSchedulingEnv`` the way ``train_SAC_agent.make_env`` does (train_SAC_agent.py:63-95).

    Two upstream paths are relative to the process working directory, so construction runs with the working
    directory set to the clone and restores it afterwards: the transmission matrix
    (``utils/transmission_cost_loader.py:16-20``) and each datacenter's ``dc_config_file``, which ``DC_Config``
    turns into an absolute path (``utils/dc_config_reader.py:20``, ``configs/env/datacenters.yaml:9``).  Carbon,
    weather and price files are opened next to ``utils/managers.py``, not from the working directory
    (``utils/managers.py:232-239``, ``:351-358``, ``:509-517``).
    """
    import datetime
    import os

    import pandas as pd

    from envs.task_scheduling_env import TaskSchedulingEnv
    from rewards.predefined.composite_reward import CompositeReward
    from simulation.cluster_manager import DatacenterClusterManager
    from utils.config_loader import load_yaml

    root = _clone_root()
    previous = os.getcwd()
    try:
        os.chdir(root)
        sim_cfg = load_yaml(SIM_CONFIG)["simulation"]
        # The YAML names a missing .pkl (configs/env/sim_config.yaml:9).  The loader's existing-file branch is
        # pd.read_pickle (simulation/cluster_manager.py:358-362).  Pandas infers zip compression from a .zip
        # path and unpickles the archive's single member in memory, which is that pickle
        # (README.md:846-848).  Pointing at the zip avoids the extractall into the clone at
        # simulation/cluster_manager.py:368-369, which a read-only tree cannot accept.
        sim_cfg["workload_path"] = str(root / WORKLOAD_ZIP)
        dc_cfg = load_yaml("configs/env/datacenters.yaml")["datacenters"]
        reward_cfg = load_yaml("configs/env/reward_config.yaml")["reward"]

        start = pd.Timestamp(datetime.datetime(
            sim_cfg["year"], sim_cfg["month"], sim_cfg["init_day"], sim_cfg["init_hour"], 0,
            tzinfo=datetime.timezone.utc))
        end = start + datetime.timedelta(days=sim_cfg["duration_days"])
        cluster = DatacenterClusterManager(
            config_list=dc_cfg, simulation_year=sim_cfg["year"],
            init_day=int(sim_cfg["month"] * 30.5 + sim_cfg["init_day"]),
            init_hour=sim_cfg["init_hour"], strategy=sim_cfg["strategy"],
            tasks_file_path=sim_cfg["workload_path"],
            shuffle_datacenter_order=sim_cfg.get("shuffle_datacenters", True),
            cloud_provider=sim_cfg["cloud_provider"], logger=None)
        reward_fn = CompositeReward(
            components=reward_cfg["components"],
            normalize=reward_cfg.get("normalize", False),
            freeze_stats_after_steps=reward_cfg.get("freeze_stats_after_steps", None))
        # make_env forwards a SummaryWriter only when the caller supplies one (train_SAC_agent.py:94).  None
        # writes no TensorBoard directory.  sim_config still selects single_action_mode (train_SAC_agent.py:95).
        return TaskSchedulingEnv(
            cluster_manager=cluster, start_time=start, end_time=end, reward_fn=reward_fn,
            writer=None, sim_config=sim_cfg)
    finally:
        os.chdir(previous)


class SustainClusterTaskSchedulingEnv(GymnasiumDriver):
    device_id = "sustain-cluster"
    # No gymnasium.register call exists.  The fake backend is the package stand-in; sim builds the real class
    # through the same constructors as train_SAC_agent.make_env (train_SAC_agent.py:63-95).
    env_id = None
    native = "envs.task_scheduling_env:TaskSchedulingEnv"
    backends = {"fake": ".fake:FakeTaskSchedulingEnv", "sim": _build_sim_env}
    display_name = "SustainCluster TaskSchedulingEnv (geo-distributed datacenter scheduling benchmark)"
    vendor, model = "Hewlett Packard Enterprise", "SustainCluster"
    tags = ["sustain-cluster", "datacenter", "scheduling", "energy", "carbon",
            "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("TaskSchedulingEnv subclasses gymnasium.Env: it is the Gymnasium interface of the benchmark",
             source="upstream_code", ref=f"{ENV}:18"),
        Fact("The number of datacenters is read from the cluster manager (self.num_dcs = len(...))",
             source="upstream_code", ref=f"{ENV}:51"),
        Fact("One simulation step advances the clock by 15 minutes (pd.Timedelta(minutes=15))",
             source="upstream_code", ref=f"{ENV}:37"),
        Fact("In single-action mode with deferral disabled, the action space is Discrete(num_dcs)",
             source="upstream_code", ref=f"{ENV}:90-92"),
        Fact("With deferral disabled, an agent action 0..N-1 is shifted by one and assigned to datacenter 1..N",
             source="upstream_code", ref=f"{ENV}:280-282"),
        Fact("The aggregated observation dimension is 4 time features + 5 aggregated task features + 5 features "
             "per datacenter", source="upstream_code", ref=f"{ENV}:81-86"),
        Fact("The time features are the sine and cosine of the day of year and of the hour of day",
             source="upstream_code", ref=f"{ENV}:188-195"),
        Fact("The per-task features are origin datacenter id, cores, GPUs, duration and minutes to the SLA deadline",
             source="upstream_code", ref=f"{ENV}:209-220"),
        Fact("The datacenter features are available/total cores, GPUs and memory, carbon intensity/1000 and "
             "price/100", source="upstream_code", ref=f"{ENV}:197-207"),
        Fact("reset(seed) increments the episode count, seeds Python's random generator and the cluster manager, "
             "and returns (observation, info)", source="upstream_code", ref=f"{ENV}:226-252"),
        Fact("step returns (observation, reward, terminated, truncated, info) after advancing the clock and "
             "loading the next tasks", source="upstream_code", ref=f"{ENV}:370-386"),
        Fact("An episode is done and truncated when current_time reaches end_time",
             source="upstream_code", ref=f"{ENV}:375-376"),
        Fact("The reward is 0.0 when the environment is constructed without a reward function",
             source="upstream_code", ref=f"{ENV}:360-362"),
        Fact("The shipped simulation config enables single_action_mode and disable_defer_action",
             source="upstream_code", ref=f"{SIM_CONFIG}:16-17"),
        Fact("The README documents a Gymnasium-compatible environment interface for RL agents",
             source="vendor_doc", ref="README.md:124"),
        Fact("The README documents the simulation timestep as 15 minutes",
             source="vendor_doc", ref="README.md:194"),
        Fact("The constructor takes a cluster manager, a start and end time, a reward function and an optional "
             "sim_config",
             source="upstream_code", ref=f"{ENV}:28-30"),
        Fact("train_SAC_agent.make_env is the upstream factory: it loads the shipped YAML, builds the cluster "
             "manager and the composite reward, and passes the simulation section as sim_config",
             source="upstream_code", ref="train_SAC_agent.py:63-95"),
        Fact("The shipped workload path is the pickle named in the simulation config",
             source="upstream_code", ref=f"{SIM_CONFIG}:9"),
        Fact("When that path already exists, the cluster manager loads it with pandas.read_pickle and does not "
             "extract the zip",
             source="upstream_code", ref="simulation/cluster_manager.py:358-362"),
        Fact("The README says the pickle is distributed inside the sibling zip in the same directory, and the "
             "loader extracts that zip only when the pickle path is absent",
             source="vendor_doc", ref="README.md:846-848"),
        Fact("The transmission-cost matrix is opened from data/network_cost relative to the working directory",
             source="upstream_code", ref="utils/transmission_cost_loader.py:16-20"),
        Fact("DC_Config stores dc_config_file as an absolute path, so a relative config is resolved from the "
             "working directory at construction",
             source="upstream_code", ref="utils/dc_config_reader.py:20"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2; FID-002).  The stand-in of fake.py replays a
    #: placeholder scheduler: it never runs TaskSchedulingEnv.step (envs/task_scheduling_env.py:255-386),
    #: DatacenterClusterManager.step (simulation/cluster_manager.py:186) or SustainDC.step
    #: (envs/sustaindc/sustaindc_env.py:362), so its level is F0 (MHS/spec/05-fidelity.md section 2.3).
    fidelity = {
        "engine": "analytic:FakeTaskSchedulingEnv (pure-Python stand-in; no DatacenterClusterManager, SustainDC, "
                  "pandas, torch or workload trace)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            # fake.py:106-114 reseeds Python's random.Random on reset, so one fake repeats its placeholder
            # trajectory for the same seed and actions.  The real simulator seeds different generators (see the
            # sim contract below), so one seed does not replay both backends.
            "notes": "the fake's reset(seed) reseeds Python's random.Random (fake.py:106-114), so the same seed and "
                     "actions repeat a fake trajectory.  The simulator seeds gymnasium's env.np_random, Python's "
                     "random and the cluster manager (envs/task_scheduling_env.py:239-242), which seeds numpy and "
                     "each SustainDC (simulation/cluster_manager.py:103-113, :122; "
                     "envs/sustaindc/sustaindc_env.py:246-256), so one seed does not replay both backends.  "
                     "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter.",
        },
        # fake.py:24-25 copies the upstream 15-minute time step (envs/task_scheduling_env.py:37;
        # configs/env/sim_config.yaml:7); the fake's step advances it.
        "timestep_ms": 900000.0,
        # fake.py:165-193 never sleeps; simulated time advances only inside step (fake.py:179).
        "realtime_factor": 0,
        # Only step advances current_time (fake.py:179); reset restores it (fake.py:115).
        "clock": "lockstep",
        # fake.py:106-121 rewrites the episode from its fixed scenario.
        "reset": "full",
        # fake.py exposes reset (fake.py:106) and step (fake.py:165) only: no get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure-Python stand-in (fake.py) that advances a placeholder "
            "scheduler clock and state; it never runs DatacenterClusterManager or SustainDC and models no "
            "rigid-body dynamics, contacts, actuators, sensors, energy, battery, carbon, weather or thermal model",
            "the fake models one fixed five-datacenter test configuration and generates placeholder tasks with "
            "Python's random.Random (fake.py:27-31, :78-104); its datacenter totals, prices, carbon intensities, "
            "start time and task sizes are placeholders, not the workload trace, reward engine or upstream "
            "managers",
            "the fake's reset(seed) reseeds Python's random.Random, while the simulator seeds gymnasium's "
            "env.np_random, Python's random, numpy and torch through TaskSchedulingEnv "
            "(envs/task_scheduling_env.py:239-242), DatacenterClusterManager (simulation/cluster_manager.py:103-113) "
            "and SustainDC (envs/sustaindc/sustaindc_env.py:246-256); one seed does not replay both backends",
            "timestep_ms 900000 copies the simulator's 15-minute step (envs/task_scheduling_env.py:37; "
            "configs/env/sim_config.yaml:7); the fake's step is a placeholder transition, not the upstream clock "
            "and data path",
            "no wall-clock pacing: realtime_factor 0; the fake never sleeps and its step advances simulated time "
            "only",
            "snapshot_restore is false: the fake exposes reset and step only (fake.py:106 and :165)",
            "no physical device is modelled, and the fake was not compared with the upstream simulator or a "
            "physical device: F3 is not claimed",
        ],
    }
    #: The REAL simulator's own contract, selected on ``--backend sim``.  It is the upstream stack this package
    #: builds in ``_build_sim_env``: TaskSchedulingEnv.step calls DatacenterClusterManager.step
    #: (envs/task_scheduling_env.py:359; simulation/cluster_manager.py:186), which steps each SustainDC
    #: (simulation/cluster_manager.py:248-251; envs/sustaindc/sustaindc_env.py:362).  The workload is a pandas
    #: pickle (simulation/cluster_manager.py:358-362) and one step advances 15 minutes of simulated time
    #: (envs/task_scheduling_env.py:37, :372).  No physics library is stepped, so the engine is the repository's
    #: own name, not an invented engine.  The override is a top-level merge, so every field is set here and none
    #: is inherited from the fake gaps above.
    fidelity_by_backend = {
        "sim": {
            # TaskSchedulingEnv (envs/task_scheduling_env.py:18) is the served class; its step delegates to
            # DatacenterClusterManager.step (envs/task_scheduling_env.py:359; simulation/cluster_manager.py:186)
            # and each SustainDC.step (simulation/cluster_manager.py:248-251;
            # envs/sustaindc/sustaindc_env.py:362).  The workload is replayed with pandas
            # (simulation/cluster_manager.py:358-362); no physics engine is stepped.
            "engine": "custom:sustain-cluster:DatacenterClusterManager/SustainDC (pandas workload replay and "
                      "analytic energy/battery/carbon models; no physics engine)",
            # F0 (MHS/spec/05-fidelity.md section 2.3): positions, durations and state transitions are modelled
            # directly.  Step assigns tasks and updates datacenter state (envs/task_scheduling_env.py:255-386;
            # simulation/cluster_manager.py:186-346; envs/sustaindc/sustaindc_env.py:362); there is no force,
            # contact, actuator or sensor dynamics.
            "fidelity_level": "F0",
            "determinism": {
                # The native path is seeded: reset(seed) seeds gymnasium's env.np_random and Python's random
                # (envs/task_scheduling_env.py:239-240), passes the seed to DatacenterClusterManager.reset
                # (envs/task_scheduling_env.py:242), which seeds numpy's global generator and draws the episode
                # start from default_rng(seed) (simulation/cluster_manager.py:103-113) and seeds each SustainDC
                # (simulation/cluster_manager.py:122); SustainDC.reset seeds numpy, Python and torch
                # (envs/sustaindc/sustaindc_env.py:246-256, :277) and passes the seed to its managers and
                # sub-environments (envs/sustaindc/sustaindc_env.py:307-316).  No seeded MHS determinism is
                # claimed: the Gymnasium bridge's state hash includes the incrementing episode counter and the
                # tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), and reset increments the episode
                # (:1862), so successive seeded resets of one endpoint do not compare.  cap.world.seed.v1
                # stores the seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436), so
                # seed_control is parameter.
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the native trajectory is seeded: reset(seed) seeds gymnasium's env.np_random and "
                         "Python's random (envs/task_scheduling_env.py:239-240) and passes the seed to "
                         "DatacenterClusterManager.reset (envs/task_scheduling_env.py:242), which seeds numpy and "
                         "draws the episode start from default_rng(seed) (simulation/cluster_manager.py:103-113) "
                         "and seeds each SustainDC (simulation/cluster_manager.py:122).  SustainDC.reset seeds "
                         "numpy, Python and torch (envs/sustaindc/sustaindc_env.py:246-256, :277) and passes the "
                         "seed to its managers and sub-environments (envs/sustaindc/sustaindc_env.py:307-316).  "
                         "No seeded MHS determinism is claimed: the Gymnasium bridge's state hash includes the "
                         "incrementing episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:"
                         "1388-1397), and reset increments the episode (:1862), so successive resets of one "
                         "endpoint with the same seed do not produce identical state hashes.  cap.world.seed.v1 "
                         "stores the seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436), so "
                         "seed_control is parameter.",
            },
            # One step advances the environment clock by pd.Timedelta(minutes=15)
            # (envs/task_scheduling_env.py:37, :372); the shipped simulation config also states timestep_minutes
            # 15 (configs/env/sim_config.yaml:7).  This is the model's step interval: no physics integrator runs
            # inside it, so there is no smaller physics step to report (MHS/spec/05-fidelity.md FID-015).
            "timestep_ms": 900000.0,
            # Step never sleeps (envs/task_scheduling_env.py:255-386); simulated time advances only at line 372.
            # The source states no wall-clock duration for reset or step.
            "realtime_factor": 0,
            # Only a reset or step changes current_time (envs/task_scheduling_env.py:241 and :372); there is no
            # background clock.
            "clock": "lockstep",
            # reset rewrites the clock, queues and cluster: TaskSchedulingEnv.reset
            # (envs/task_scheduling_env.py:226-252) calls DatacenterClusterManager.reset
            # (envs/task_scheduling_env.py:242; simulation/cluster_manager.py:93-122), which resets every
            # SustainDC (simulation/cluster_manager.py:122; envs/sustaindc/sustaindc_env.py:265-320).
            "reset": "full",
            # The served lifecycle is reset and step (envs/task_scheduling_env.py:226 and :255); the clone has no
            # get_state/set_state, and the driver configures no checkpoint_by_backend, whose default is empty
            # (MHS/sdk/src/mhs/driver/families.py:1794), so the driver serves no snapshot or restore.
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: step is an analytic scheduler and state transition, not rigid-body "
                "physics: TaskSchedulingEnv.step assigns tasks and calls DatacenterClusterManager.step "
                "(envs/task_scheduling_env.py:255-386; simulation/cluster_manager.py:186-346), which steps "
                "analytic SustainDC datacenter, energy, battery and carbon models "
                "(envs/sustaindc/sustaindc_env.py:362); there are no contacts, forces, actuators or sensor "
                "models.  The randomness is a seeded task-origin draw and coherent noise added to the weather "
                "trace at reset (utils/workload_utils.py:41; utils/managers.py:424-435); that noise enters the "
                "plant as an exogenous ambient temperature, and there is no measurement or process-noise model",
                "the datacenter plant, battery, HVAC, weather, carbon-intensity and price models are the "
                "repository's analytic models and data tables: the power and outlet-temperature formulas "
                "(envs/sustaindc/datacenter_model.py:507-566; envs/sustaindc/dc_gym.py:184-244), the battery "
                "model (envs/sustaindc/battery_model.py:12-103; envs/sustaindc/battery_env.py:183-244), the "
                "15-minute managers (utils/managers.py:161-193, :283-299, :463-484, :565-567) and the weather, "
                "carbon and price tables (utils/managers.py:232-299, :355-435, :500-567); they are not a "
                "physical facility, and no thermal or electrical fidelity is claimed",
                "the workload is the pinned Alibaba 2020 pandas pickle inside the shipped zip "
                "(README.md:846-848; simulation/cluster_manager.py:358-362; the sim factory overrides "
                "workload_path to that zip); task origins are drawn from numpy's global generator after reset "
                "seeds it (utils/workload_utils.py:41), while task CPU/GPU/memory requests come from the pickle "
                "row scaled by the fixed task_scale=5 (utils/workload_utils.py:77-82) and the size draws at "
                "utils/workload_utils.py:91-94 do not run because the served call uses scale=1 "
                "(simulation/cluster_manager.py:156-164); it is not a live cluster trace",
                "MHS state hashes are not repeatable across successive seeded resets of one endpoint: the "
                "Gymnasium bridge includes the incrementing episode counter and the tick in its state hash "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), and reset increments the episode (:1862), so "
                "no seeded determinism is claimed even though the native trajectory is seeded",
                "no wall-clock pacing: realtime_factor 0.  step advances 15 minutes of simulated time "
                "(envs/task_scheduling_env.py:37, :372) and never sleeps (envs/task_scheduling_env.py:255-386); "
                "the source states no wall-clock duration for reset or a step, so none is claimed",
                "snapshot_restore is false: the served lifecycle is reset (envs/task_scheduling_env.py:226) and "
                "step (envs/task_scheduling_env.py:255), the clone defines no get_state or set_state, and the "
                "driver configures no checkpoint_by_backend, whose default is empty "
                "(MHS/sdk/src/mhs/driver/families.py:1794), so no snapshot or restore is served",
                "no physical device is modelled or compared, and no rendering is exposed: F3 is not claimed",
            ],
        },
    }
