"""OpenMHS driver for gh.clementperroud/gym-trading-env: the ``TradingEnv`` Gymnasium environment.

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the environment and the bridge derives the whole
contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{index}`` bounded by ``spaces.Discrete(len(positions))``, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python stand-in (fake.py).  A backend name that ``backends`` does
not list (``sim``) is served by ``gymnasium.make(env_id, **env_kwargs)`` (``GymnasiumDriver.open_native``): the
driver names ``env_module = "gym_trading_env"`` because importing it runs the module-level ``register`` calls
(``src/gym_trading_env/__init__.py:1-14``), and ``env_kwargs`` supplies the constructor's required ``df``
(``src/gym_trading_env/environments.py:37`` and ``:79-80``) as a deterministic 120-row OHLC frame with one
``feature_close`` column and a second-resolution ``DatetimeIndex``, so the observation space is one static plus the
two default dynamic features (the same width the fake models).  The index resolution matters: reset and step copy
``self.df.index.values[idx]`` into the history info (``environments.py:189`` and ``:256``), and a nanosecond
``datetime64`` turns into an integer nanoseconds count above 2**53-1, which the bridge's canonical state hash
refuses; a second-resolution one turns into a Python datetime, which the bridge treats as non-JSON info and omits.
The gate's fake-only interpreter may not have pandas; then ``env_kwargs`` is empty, which the fake backend ignores.
The sim install has pandas because it is a declared dependency (``pyproject.toml:20``).

The class-level ``fidelity`` attribute is the FAKE backend's contract (F0: the pure-Python stand-in of fake.py,
which integrates none of the upstream's dynamics).  ``fidelity_by_backend["sim"]`` is the real upstream
``TradingEnv``'s own contract on the ``sim`` backend.  Every constant and rule cites a line of the clone at the
pinned commit (a86fc03d29759374fae2db7df4d878485808a730).  This package is model-authored and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "src/gym_trading_env/environments.py"
INIT = "src/gym_trading_env/__init__.py"
FRAME_ROWS = 120

try:  # pandas is a declared dependency (pyproject.toml:20); the fake gate's interpreter need not have it
    import numpy as _np
    import pandas as _pd
except ImportError:  # the fake backend ignores env_kwargs; the sim install provides both distributions
    _np = _pd = None


def _market_frame():
    """The deterministic market DataFrame the constructor requires (environments.py:37 and :79-80)."""
    close = _np.arange(100.0, 100.0 + FRAME_ROWS)
    return _pd.DataFrame(
        {
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "feature_close": _np.concatenate(([0.0], close[1:] / close[:-1] - 1.0)),
        },
        # A DatetimeIndex is required (environments.py:37) but its resolution is free.  reset and step record the
        # row date from df.index.values (environments.py:189 and :256); a nanosecond datetime64 becomes an integer
        # nanoseconds count above 2**53-1, which the bridge's canonical state hash refuses, while a second-resolution
        # datetime64 becomes a Python datetime, which the bridge's jsonable() refuses as info, so the state is JSON.
        index=_pd.date_range("2024-01-01", periods=FRAME_ROWS, freq="h", unit="s"),
    )


class TradingEnvDriver(GymnasiumDriver):
    device_id = "gym-trading-env"
    env_id = "TradingEnv"
    env_module = "gym_trading_env"  # importing it runs register(...) at src/gym_trading_env/__init__.py:3-14
    env_kwargs = {"df": _market_frame()} if _pd is not None else {}
    native = "gym_trading_env.environments:TradingEnv"
    backends = {"fake": ".fake:FakeTradingEnv"}
    display_name = "Gym Trading Env TradingEnv"
    vendor, model = "Clement Perroud", "gym-trading-env"
    tags = ["trading", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing gym_trading_env runs the module-level register(...) call that registers TradingEnv with "
             "entry point gym_trading_env.environments:TradingEnv", source="upstream_code", ref=f"{INIT}:1-8"),
        Fact("The package also registers MultiDatasetTradingEnv, a TradingEnv that switches dataset on reset",
             source="upstream_code", ref=f"{INIT}:9-14"),
        Fact("The TradingEnv constructor requires a pandas DataFrame df whose columns contain open, high, low and "
             "close and whose index is a DatetimeIndex; each column whose name contains 'feature' is an "
             "observation", source="upstream_code", ref=f"{ENV}:37"),
        Fact("df is the constructor's first argument and has no default", source="upstream_code",
             ref=f"{ENV}:79-80"),
        Fact("Reset records the row's date in the history info as self.df.index.values[idx]; step records it the "
             "same way at environments.py:256", source="upstream_code", ref=f"{ENV}:189"),
        Fact("The constructor's default positions list is [0, 1]", source="upstream_code", ref=f"{ENV}:81"),
        Fact("The action space is spaces.Discrete(len(positions)): the integer action indexes the positions list",
             source="upstream_code", ref=f"{ENV}:112"),
        Fact("The observation space is a Box from -np.inf to +np.inf with one element per static feature plus one "
             "dynamic feature per function", source="upstream_code", ref=f"{ENV}:113-123"),
        Fact("A column of the DataFrame is a static feature when its name contains 'feature'", source="upstream_code",
             ref=f"{ENV}:130"),
        Fact("Two dynamic features are added by default: the last position taken and the real position of the "
             "portfolio", source="upstream_code", ref=f"{ENV}:43-46"),
        Fact("The default reward is the logarithm of the portfolio valuation at a step divided by the valuation "
             "at the previous step", source="upstream_code", ref=f"{ENV}:17-18"),
        Fact("Step first trades to positions[position_index] when an action is given, then advances the row index",
             source="upstream_code", ref=f"{ENV}:233-235"),
        Fact("The portfolio starts at portfolio_initial_value, 1000 by default", source="upstream_code",
             ref=f"{ENV}:87"),
        Fact("The episode is done when the portfolio valuation is 0 or below", source="upstream_code",
             ref=f"{ENV}:246-247"),
        Fact("The episode is truncated when the row index reaches the last row of the DataFrame",
             source="upstream_code", ref=f"{ENV}:248"),
        Fact("A reset sets step 0 and row index 0, and draws the position uniformly from positions when "
             "initial_position is 'random'", source="upstream_code", ref=f"{ENV}:163-167"),
        Fact("When windows is an integer W, the observation is a stack of the last W rows", source="upstream_code",
             ref=f"{ENV}:118-123"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's fidelity contract (the gate serves this backend).  The stand-in integrates none of the
    #: upstream's dynamics: it replays a canned 120-row price series in pure Python (fake.py) and never runs
    #: TradingEnv, pandas or numpy, so its level is F0 (MHS/spec/05-fidelity.md section 2.3).
    fidelity = {
        "engine": "analytic:FakeTradingEnv (pure-Python stand-in over a canned 120-row price series; no pandas, "
                  "numpy or upstream TradingEnv code)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py:126-132 reseeds Python's random.Random(seed) on reset; the whole canned trajectory then
            # repeats.  Upstream reset(seed) seeds gymnasium's env.np_random (environments.py:164) but draws from
            # numpy's global RNG (environments.py:167 and :174-177), so one seed does not replay both backends.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "fake.py reseeds Python's random.Random(seed) on reset, so one fake repeats its canned "
                     "trajectory for the same seed and actions.  The upstream reset(seed) seeds gymnasium's "
                     "env.np_random (environments.py:164) and then draws from numpy's global RNG "
                     "(environments.py:167), so a seed picks a different position on the two backends",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is an analytic stand-in that never runs gym_trading_env.TradingEnv; it "
            "has a canned price series instead of a caller's DataFrame and models no order book, slippage, "
            "latency, market impact or borrow interest (fake.py leaves the borrow interest at zero), so its fees "
            "and rewards are not a market model",
            "the fake replays a fixed synthetic 120-row price series in pure Python (100, 101, ... are placeholders "
            "in fake.py) and was not compared with the upstream environment: its observations and trajectories "
            "differ from a real run",
            "the fake's reset(seed) reseeds Python's random.Random, while upstream reset(seed) seeds gymnasium's "
            "env.np_random (environments.py:164) and draws the initial position from numpy's global RNG "
            "(environments.py:167), so the two backends do not replay the same seed",
            "timestep_ms is 0: the fake advances one canned row per step and models no dataset interval or "
            "wall-clock pacing",
            "no physical device is modelled and the fake was never validated against a market or a device",
            "snapshot_restore is false: the stand-in exposes reset and step only, like TradingEnv "
            "(environments.py:163 and :233)",
        ],
    }
    #: The REAL simulator's own contract, selected on ``--backend sim``.  The family default factory is
    #: ``gymnasium.make("TradingEnv", **env_kwargs)``, so this is gym_trading_env.environments:TradingEnv itself;
    #: nothing here is inherited from the fake gaps above (the mapping is a top-level merge, so every field is set).
    fidelity_by_backend = {
        "sim": {
            # TradingEnv is the class at environments.py:26.  A step trades to a position and advances one row of
            # the supplied DataFrame (environments.py:233-239); the state is numpy arrays built from that frame
            # (environments.py:140-143).  No physics engine is stepped.
            "engine": "analytic:gym_trading_env.TradingEnv (numpy/pandas market replay over a caller-supplied "
                      "DataFrame; no physics engine)",
            # F0 (MHS/spec/05-fidelity.md section 2.3): positions and state transitions are modelled directly;
            # there is no force, contact, actuator or sensor dynamics (environments.py:233-272).
            "fidelity_level": "F0",
            "determinism": {
                # reset(seed) forwards the seed to gymnasium Env.reset (environments.py:164), but the served
                # constructor call supplies only df: initial_position keeps its 'random' default (:88) and the
                # initial position is drawn with np.random.choice (:167) from numpy's global RNG.  The clone never
                # calls np.random.seed, so the seed does not control that draw and no replay is claimed.  The
                # max_episode_duration random-start branch (:174-177) is not executed because that option keeps its
                # 'max' default (:89).
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed) forwards the seed to gymnasium Env.reset (environments.py:164), but the "
                         "served constructor call supplies only df, so initial_position keeps its 'random' default "
                         "(:88) and the initial position is drawn with np.random.choice (:167) from numpy's global "
                         "RNG; the clone calls no np.random.seed, so the seed does not control reset and the same "
                         "seed does not guarantee a repeated trajectory. The max_episode_duration random-start "
                         "branch (:174-177) is not executed because that option keeps its 'max' default (:89)",
            },
            # Step advances exactly one row (environments.py:235) and never sleeps or paces (environments.py:233-272).
            # The clone states no interval between rows; the DatetimeIndex value is recorded only as history
            # (environments.py:189 and :256).  The model is therefore event-driven: timestep_ms 0, no wall clock.
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            # Only a step or reset command advances _idx and the portfolio; there is no background clock
            # (environments.py:233-236).
            "clock": "lockstep",
            # reset rewrites step, position, row index, portfolio and history (environments.py:163-199).
            "reset": "full",
            # The served lifecycle is reset and step (environments.py:163 and :233); there is no get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: step trades to a position and advances one row of the supplied DataFrame "
                "(environments.py:233-272); there is no physics, contact, actuator, sensor or noise model",
                "the market data and features are those of the caller's DataFrame; the served call passes only df, "
                "so trading_fees and borrow_interest_rate keep their 0 defaults (environments.py:85-86) and the "
                "reward is the default log-return function (:17-18, :83), while trade arithmetic is "
                "utils/portfolio.py:18-46: no order book, slippage, latency or market impact is modelled (the "
                "optional limit-order dict at environments.py:217-231 is never populated because the bridge exposes "
                "no add_limit_order command)",
                "the served market is a deterministic 120-row OHLC frame supplied by this driver (driver.py "
                "_market_frame; the constructor requires df at environments.py:37 and :79-80): it is test data, "
                "not market data",
                "the upstream states no step interval or wall-clock pacing: one step advances one row "
                "(environments.py:235), the DatetimeIndex value is only recorded as history (environments.py:189 "
                "and :256), and step never sleeps (environments.py:233-272); timestep_ms is 0 and "
                "realtime_factor is 0",
                "seed does not control replay: reset(seed) forwards the seed to gymnasium's Env.reset "
                "(environments.py:164), but the served call leaves initial_position at its 'random' default (:88), "
                "so the initial position is drawn with np.random.choice (:167) from numpy's global RNG; the "
                "max_episode_duration random-start branch (:174-177) does not run (default 'max', :89), the clone "
                "calls no np.random.seed, and determinism is none",
                "snapshot_restore is false: no checkpoint_by_backend profile is configured, and TradingEnv exposes "
                "reset (environments.py:163) and step (environments.py:233) but no get_state or set_state",
                "no physical device and no market were compared: F3 is not claimed",
                "the fake backend is a separate F0 stand-in (fake.py), not this simulator; it was not compared with "
                "the upstream TradingEnv, so its canned trajectories are not evidence about this environment",
            ],
        },
    }
