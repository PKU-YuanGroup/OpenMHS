# Facts and tags for gh.chemgymrl/chemgymrl

Every fact cites its source at commit `ab8227b6b33f13617b7e551bdf6b894df7eec68d`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing chemistrylab runs a module-level registration: chemistrylab/__init__.py imports register from gymnasium (line 11) and calls register(id='GenWurtzExtract-v2', entry_point='chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2') at lines 15-18, so importing chemistrylab makes the id available to gymnasium.make | upstream_code | chemistrylab/__init__.py:11-18 |
| GenWurtzExtract-v2 is registered with entry point chemistrylab.benches.extract_bench:GeneralWurtzExtract_v2 | upstream_code | chemistrylab/__init__.py:15-18 |
| The registration passes only id and entry_point: there is no max_episode_steps wrapper, so the environment's own max_steps is the only step bound | upstream_code | chemistrylab/__init__.py:15-18 |
| GenBench defaults max_steps to 50 | upstream_code | chemistrylab/benches/general_bench.py:68 |
| The episode ends when the selected Action is terminal or the step counter reaches max_steps | upstream_code | chemistrylab/benches/general_bench.py:213 |
| GenBench counts n_actions as one action per parameter row of every Action | upstream_code | chemistrylab/benches/general_bench.py:85 |
| GenBench builds a discrete action space as gym.spaces.Discrete(self.n_actions) | upstream_code | chemistrylab/benches/general_bench.py:99 |
| GeneralWurtzExtract_v2 has nine Action entries and its amounts parameters hold five rows each; the last Action holds one row, so the flattened list has 41 discrete actions | upstream_code | chemistrylab/benches/extract_bench.py:166-179 |
| A discrete action is an index into the flattened (Action, parameter row) list, not into the nine Action entries | upstream_code | chemistrylab/benches/general_bench.py:229 |
| The last parameter row of GeneralWurtzExtract_v2 is terminal | upstream_code | chemistrylab/benches/extract_bench.py:178 |
| The extraction bench's shelf has three working vessels | upstream_code | chemistrylab/benches/extract_bench.py:165 |
| GeneralWurtzExtract_v2 observes layers and targets | upstream_code | chemistrylab/benches/extract_bench.py:186 |
| CharacterizationBench measures 100 layer values per vessel and a target vector whose length is the number of targets | upstream_code | chemistrylab/benches/characterization_bench.py:66-70 |
| encode_target returns a one-hot vector over the targets | upstream_code | chemistrylab/benches/characterization_bench.py:177-186 |
| The chloro-wurtz reaction file lists seven products | upstream_code | chemistrylab/reactions/available_reactions/chloro_wurtz.json:9-16 |
| GeneralWurtzExtract_v2 loads the chloro-wurtz PRODUCTS as its targets | upstream_code | chemistrylab/benches/extract_bench.py:181 |
| The observation space is gym.spaces.Box(0, 1, observation_shape, dtype=np.float32) | upstream_code | chemistrylab/benches/general_bench.py:90 |
| reset accepts seed and options, reseeds numpy's global generator and the action space, draws a target uniformly from targets, and returns (observation, {}) | upstream_code | chemistrylab/benches/general_bench.py:235-240 |
| step applies the selected action, advances every working vessel and returns (state, reward, done, False, {}) | upstream_code | chemistrylab/benches/general_bench.py:201-222 |
| Most actions advance a vessel by dt=0.01 s; the two solvent pours and the final mixing action use dt=0 and the final Action is terminal | upstream_code | chemistrylab/benches/extract_bench.py:169-178 |
| The bench metadata declares rgb_array rendering at 10 frames per second | upstream_code | chemistrylab/benches/extract_bench.py:152-155 |

Configuration: `env_id = "GenWurtzExtract-v2"`, `env_module = "chemistrylab"` (importing the module registers the id,
`chemistrylab/__init__.py:11-18`), and no `env_kwargs` (the registered constructor `GeneralWurtzExtract_v2.__init__`
takes no arguments, `chemistrylab/benches/extract_bench.py:157`). The `fake` backend stays
`.fake:FakeGeneralWurtzExtract`; the bridge imports `env_module` only when it builds the environment itself with
`gymnasium.make`, so the fake backend is unchanged.

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the fake
environment's `Discrete(41)` (`action.index` from 0 to 40, with no source and the ref
`action_space of the fake backend .fake:FakeGeneralWurtzExtract`) and `ticks` (1 to `max_ticks`, 10000 by default).
The device is simulated (R0), so no limit is `operator_required`.

Observation size: `CharacterizationBench` gives 100 layer values and a seven-element target one-hot per vessel for
three working vessels, so the flat observation has `3 * (100 + 7) = 321` values. The fake returns the full
321-value shape; its values are placeholder data, not chemistry.

Fidelity contract: the class-level `fidelity` in `driver.py` is the FAKE backend's contract. Its engine is
`analytic:FakeGeneralWurtzExtract (stand-in, no chemistrylab dynamics)`, level F0 because the stand-in does not
integrate the upstream dynamics, determinism `seeded` with `seed_control` `parameter` (the fake uses Python's
`random.Random`; the upstream seeds numpy's global generator at `chemistrylab/benches/general_bench.py:235-240`),
`timestep_ms` 0 because neither backend has a fixed integration interval, `realtime_factor` 0, clock `lockstep`,
reset `full`, no snapshot or restore, and gaps that say the stand-in leaves out vessels, materials, spectra, events,
the reward generator and the upstream numba layer-separation kernels.

The real simulator's complete contract is `fidelity_by_backend["sim"]` in `driver.py`: engine
`chemistrylab:GenWurtzExtract-v2 (numba layer-separation kernels)` (`chemistrylab/extract_algorithms/separate.py:20,175`,
called from `chemistrylab/vessel.py:524,553`), level F0 (the bench applies discrete vessel state transitions and an
analytic layer map, `chemistrylab/benches/general_bench.py:201-222` and
`chemistrylab/extract_algorithms/separate.py:20-22,175-177`; no rigid-body, contact, actuator or sensor dynamics),
determinism `none` with `seed_control` `none` (`reset(seed)` calls `np.random.seed(seed)` and `action_space.seed(seed)`
and draws the target with `np.random.choice` at `chemistrylab/benches/general_bench.py:235-240`, but
`separate.map_to_state` draws `np.random.rand` at `chemistrylab/extract_algorithms/separate.py:126` inside a numba
nopython kernel (`chemistrylab/extract_algorithms/separate.py:20`), whose RNG state `np.random.seed` does not seed, so
the same seed does not repeat the layer placement; the Gymnasium bridge's state hash also includes an incrementing
episode counter at `MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397,1862`), `timestep_ms` 0 because each Action carries
dt 0.01 s or 0 (`chemistrylab/benches/extract_bench.py:169-178`, passed at
`chemistrylab/benches/general_bench.py:184,189`), `realtime_factor` 0 because `step` has no sleep or wall-clock pacing
(`chemistrylab/benches/general_bench.py:201-222`; the metadata's `render_fps` 10 at
`chemistrylab/benches/extract_bench.py:152-155` is rendering only, and the source states no wall-clock step duration),
clock `lockstep`, reset `full` (`chemistrylab/benches/general_bench.py:224-240`), no snapshot or restore (`step` and
`reset` at `chemistrylab/benches/general_bench.py:192,235`, no `get_state`/`set_state`), and gaps for the analytic
chemistry model, the computed characterization instead of a sensor, the absent reaction ODE path in this bench, the
unseeded layer placement and the fact that no physical device was compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: chemistry, extraction, reinforcement-learning, simulation, gymnasium
