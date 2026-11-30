"""OpenMHS driver for gh.kagisokgwahla/capstone-molecule-environment: the molecule-v0 simulation.

The upstream is a small reinforcement-learning environment for inverse drug design.  It is not a Gymnasium
environment in the sense of the bridge: ``MoleculeEnvironment`` has no ``action_space`` and no
``observation_space``, its ``reset()`` returns ``None``, its ``step()`` returns an ``Observation`` object instead of
the Gymnasium five-tuple, and its ``seed(Smiles)`` takes a SMILES string, not an integer seed
(``gym_molecule/envs/molecule_env.py:38-85``).  A ``GymnasiumDriver`` derives the contract from the environment's
spaces, so that shape cannot express this interface.  This package is therefore a direct ``Driver`` over the
upstream class (see RESULT.json, "DEVIATION FROM THE CARD").

The two bound capabilities are ``cap.world.step.v1`` and ``cap.world.reset.v1``.  A step accepts the catalogue
class's ``ticks`` and an ``action`` object shaped like the upstream ``Action`` class (``action_c``, ``pos`` and
``mol``; ``molecule_env.py:87-96``); the driver builds a plain stand-in object with those three attributes and calls
``MoleculeEnvironment.step`` once per tick.  A reset calls ``MoleculeEnvironment.reset`` and then
``MoleculeEnvironment.seed("C")`` so that both the current molecule and ``molecule_list`` are the documented carbon
start state (``molecule_env.py:39-41`` and ``:77-79``); the upstream ``reset`` alone leaves ``molecule_list``
untouched.

``cap.world.seed.v1`` is deliberately not bound: the upstream ``seed`` is a SMILES start-molecule setter, not a
random-number-generator seed, so the class's integer ``seed`` input cannot be carried without inventing a mapping.
The environment exposes no state snapshot either, so the fidelity contract claims no determinism kind.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.  The fake backend (``fake.py``) is the package's own pure Python stand-in; it was not compared with the
upstream environment.  The ``sim`` backend constructs the upstream ``MoleculeEnvironment`` itself
(``gym_molecule/envs/molecule_env.py:14,38-43``), which needs RDKit (``molecule_env.py:4-12``);
``fidelity_by_backend["sim"]`` is its contract and ``sim.lock.json`` the record of the gate on it.  This package is
model-authored and unreviewed (``reviewed_by`` stays null).
"""

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass

from mhs import canonical
from mhs.driver import Driver, DriverFailed, Fact, Field, action, read

MOLECULE_ENV = "gym_molecule/envs/molecule_env.py"
INIT = "gym_molecule/__init__.py"


@dataclass
class _Action:
    """The three fields ``MoleculeEnvironment.step`` reads from an action object (``molecule_env.py:45-55``)."""

    action_c: str
    pos: str
    mol: str


def _make_sim_env(**_options):
    """Construct the upstream environment (``gym_molecule/envs/molecule_env.py:14,38-43``); nothing is wrapped."""
    from gym_molecule.envs import MoleculeEnvironment

    return MoleculeEnvironment()


class MoleculeEnvironmentDriver(Driver):
    device_id = "molecule-v0"
    device_kind = "world.sim"
    resource_id = "world"
    mode = "simulated"
    risk = "R0"
    native = "gym_molecule.envs:MoleculeEnvironment"
    backends = {"fake": ".fake:FakeMoleculeEnvironment", "sim": _make_sim_env}
    display_name = "molecule-v0 molecular editing environment"
    vendor, model = "kagisokgwahla", "capstone-molecule-environment"
    tags = ["molecule", "drug-design", "reinforcement-learning", "simulation", "smiles"]
    facts = [
        Fact("The environment is registered under the id molecule-v0 with entry point "
             "gym_molecule.envs:MoleculeEnvironment", source="upstream_code", ref=f"{INIT}:3-6"),
        Fact("MoleculeEnvironment is a gym.Env subclass", source="upstream_code", ref=f"{MOLECULE_ENV}:14"),
        Fact("The constructor starts the current molecule as carbon, Chem.MolFromSmiles('C')",
             source="upstream_code", ref=f"{MOLECULE_ENV}:39"),
        Fact("The constructor starts molecule_list as ['C']", source="upstream_code", ref=f"{MOLECULE_ENV}:41"),
        Fact("step adds action_ob.mol at the front or the back of molecule_list when action_c is Add",
             source="upstream_code", ref=f"{MOLECULE_ENV}:46-50"),
        Fact("step removes the first or the last molecule_list element when action_c is Remove",
             source="upstream_code", ref=f"{MOLECULE_ENV}:51-55"),
        Fact("step rebuilds current_molecule from listToSmiles, updates obs and returns only self.obs: no reward, "
             "terminated or truncated value", source="upstream_code", ref=f"{MOLECULE_ENV}:57-63"),
        Fact("reset sets current_molecule to carbon and returns nothing", source="upstream_code",
             ref=f"{MOLECULE_ENV}:65-66"),
        Fact("seed takes a SMILES string and sets current_molecule and molecule_list from it", source="upstream_code",
             ref=f"{MOLECULE_ENV}:77-79"),
        Fact("listToSmiles concatenates every molecule_list entry into one SMILES string", source="upstream_code",
             ref=f"{MOLECULE_ENV}:81-85"),
        Fact("render returns a grid image of mol_Steps drawn with Draw.MolsToGridImage", source="upstream_code",
             ref=f"{MOLECULE_ENV}:68-74"),
        Fact("Action.setAction stores action_c, mol (default 'C') and pos", source="upstream_code",
             ref=f"{MOLECULE_ENV}:93-96"),
        Fact("Observation.getObservation returns Chem.MolToSmiles of its molecule", source="upstream_code",
             ref=f"{MOLECULE_ENV}:114-116"),
        Fact("The README describes the project as a reinforcement learning environment for inverse drug design",
             source="vendor_doc", ref="README.md:16"),
        Fact("The README names step, reset, render, seed and close as the essential methods", source="vendor_doc",
             ref="README.md:41-42"),
        Fact("The test constructs MoleculeEnvironment and asserts that it is a gym.Env", source="upstream_code",
             ref="tests/environment_test.py:5-7"),
        Fact("environment.yml lists Python 3.7.7 with gym and rdkit", source="vendor_doc",
             ref="environment.yml:7-15"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the molecule and tick stay readable")
    #: The model as deployed.  The upstream environment is a discrete molecule-list editor: it has no time step, no
    #: seed control and no state snapshot, and its transitions are functional-group list operations.
    fidelity = {
        "engine": "custom:gym_molecule-molecule-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "the list edits are deterministic, but the upstream exposes no integer seed (its seed() takes a "
                     "SMILES string) and no get_state/set_state, so this package makes no replay claim",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no dynamics: each transition adds or removes a SMILES fragment in molecule_list; there is no physics, "
            "no time step and no continuous state",
            "the fake backend replaces RDKit's MolFromSmiles/MolToSmiles with plain SMILES string concatenation; it "
            "does not parse, validate or canonicalise a molecule, and it was not compared with the upstream "
            "environment",
            "the upstream defines no action_space or observation_space, returns an Observation object from step and "
            "None from reset, and has no reward, terminated, truncated or info values",
            "no seed control: the upstream seed(Smiles) selects a start molecule and is not an integer RNG seed, so "
            "cap.world.seed.v1 is not bound",
            "rendering is not served: render() returns a PIL image and cap.world.render.v1 needs an artifact store",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The contract of the real upstream class (the sim backend).  It is the same list editor; what differs from the
    #: fake is that RDKit parses the concatenated SMILES after every edit.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:gym_molecule-molecule-v0",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the environment's step, reset and start-state setter make no explicit RNG calls "
                         f"({MOLECULE_ENV}:45-66,77-79). seed(Smiles) sets the start molecule. The endpoint makes "
                         "no replay claim",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "recognized Add and Remove operations at front or back edit the fragment list. Each successful "
                "step parses the concatenated SMILES. The model has no dynamics, physics timestep or continuous "
                f"state ({MOLECULE_ENV}:45-63,81-85)",
                "no wall-clock pacing. Each tick invokes one synchronous molecule-edit call "
                f"({MOLECULE_ENV}:38-63)",
                "the upstream distribution is gym_molecule 0.0.1 (setup.py:3-5) and names no RDKit release "
                "(environment.yml:9); the simulator record installs RDKit 2022.9.5 and gym 0.26.2, and the parse "
                "results are those of that RDKit release",
                f"the class initializes no action or observation spaces ({MOLECULE_ENV}:38-43). step returns an "
                "Observation and reset returns None. There is no Gym-style reward, termination, truncation or "
                f"separate info return ({MOLECULE_ENV}:45-66). The observation object's feature accessor is "
                f"unbound ({MOLECULE_ENV}:100-112)",
                f"no seed control: the upstream seed(Smiles) selects a start molecule ({MOLECULE_ENV}:77-79), so "
                "cap.world.seed.v1 is not bound",
                "the reset restores the selected start molecule, the fragment list and the protocol tick; the "
                "native observation object and the two lists that render() draws from are kept "
                f"({MOLECULE_ENV}:38-43,65-79); rendering is not served",
                "no protocol snapshot or restore. The native API can read the current SMILES and select a start "
                f"molecule, with no complete-state capture or restore hook ({MOLECULE_ENV}:38-85)",
                "the model edits molecular graphs. It has no physical dynamics, contact model, or sensor/noise "
                f"model ({MOLECULE_ENV}:38-63,100-119)",
            ],
        },
    }

    def fidelity_for(self, backend=None):
        """The contract of the backend actually selected: the fake above, the real class's for ``sim``."""
        selected = self.backend if backend is None else backend
        contract = deepcopy(dict(type(self).fidelity or {}))
        override = type(self).fidelity_by_backend.get(selected)
        if isinstance(override, Mapping):
            contract.update(deepcopy(dict(override)))
        return contract

    # ------------------------------------------------------------------ state
    def _tick_value(self) -> int:
        return int(getattr(self, "_tick", 0))

    def _episode_value(self) -> int:
        return int(getattr(self, "_episode", 0))

    def _observation(self) -> dict:
        """The current molecule as the SMILES string the upstream listToSmiles builds (``molecule_env.py:81-85``)."""
        return {"smiles": str(self.native.listToSmiles())}

    @read("observation", type="object", description="Current molecule as the concatenated molecule_list SMILES string",
          properties={"smiles": Field("string", description="SMILES string of the current molecule_list")})
    def observation(self) -> dict:
        return self._observation()

    @read("tick", type="integer", unit="1", description="Transitions applied since the last reset")
    def tick(self) -> int:
        return self._tick_value()

    @read("episode", type="integer", unit="1", description="Resets performed since the backend opened")
    def episode(self) -> int:
        return self._episode_value()

    # ---------------------------------------------------------------- actions
    @action(cap="cap.world.step.v1",
            description="Apply one molecule edit per tick to the upstream MoleculeEnvironment list",
            input={
                "ticks": Field("integer", unit="1",
                               description="Transitions to advance; the edit is applied at every tick"),
                "action": Field("object", description="The upstream action object: action_c, pos and mol",
                                properties={
                                    "action_c": Field("string", description="Add or Remove, as the upstream step reads it"),
                                    "pos": Field("string", description="front or back, as the upstream step reads it"),
                                    "mol": Field("string", description="SMILES fragment added to molecule_list"),
                                }),
            })
    def step(self, ticks: int, action: dict) -> dict:
        edit = _Action(str(action["action_c"]), str(action["pos"]), str(action["mol"]))
        for _ in range(int(ticks)):
            self.native.step(edit)
        self._tick = self._tick_value() + int(ticks)
        observation = self._observation()
        return {
            "observation": observation,
            "tick": self._tick,
            "state_hash": canonical.digest({"observation": observation, "tick": self._tick}),
        }

    @action(cap="cap.world.reset.v1",
            description="Reset the current molecule and molecule_list to the carbon start state",
            input={"options": Field("object", description="Environment-specific reset options",
                                    properties={
                                        "smiles": Field("string",
                                                        description="Start SMILES passed to MoleculeEnvironment.seed"),
                                    })})
    def reset_world(self, options=None) -> dict:
        start = "C"
        if options is not None:
            if not isinstance(options, Mapping):
                raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "options must be an object")
            start = options.get("smiles", "C")
            if not isinstance(start, str) or not start:
                raise DriverFailed("MHS.CAPABILITY.INPUT_INVALID", "options.smiles must be a non-empty string")
        self.native.reset()
        self.native.seed(start)
        self._tick = 0
        self._episode = self._episode_value() + 1
        return {"observation": self._observation(), "seed": 0}
