"""OpenMHS driver for gh.turagalab/flybody: the Drosophila fruit fly MuJoCo body model as a simulated world.

A MujocoDriver (configuration only) over the model file the repository builds, ``flybody/fruitfly/assets/fruitfly.xml``
(a 918-line MJCF model of the fly's body and its 78 actuators, with a free root joint).  The package carries that model
as ``model.xml`` for the fake backend.  The sim backend loads the unmodified XML directly from the pinned clone,
using an absolute path computed at run time.  Its mesh filenames (``fruitfly.xml:219``) then resolve beside the
clone's XML, the path selected by ``fruitfly.py:21``.  The bridge serves ``cap.world.step.v1`` and
``cap.world.reset.v1`` on that raw model.

The card names the upstream simulator as the mock path.  The MuJoCo engine is not installed where the gate runs, so the
fake backend is a stand-in ``mujoco`` module (``fake.py``): it reads the integration step, the dimension counts and the
actuator control ranges of ``model.xml`` and advances a minimal state, and it does not reproduce the engine's dynamics.
The step limits are the model's own ``ctrlrange`` per actuator: the main default makes every actuator ctrl-limited
(``fruitfly.xml:11``) and the classes give the ranges.  The stand-in opens no mesh; a real load resolves the clone's
mesh filenames unchanged.

The class-level ``fidelity`` is the fake backend's contract (F0: the stand-in has no dynamics).  The real MuJoCo
engine's contract is ``fidelity_by_backend["sim"]`` (F1): the sim backend loads the clone's unmodified XML and steps it
with MuJoCo, and the comments there cite the upstream lines for every value.  ``sim.lock.json`` records the run of that
backend in its container.

Every Fact cites a line of the clone at the pinned commit (d015e9bfe441bd90ae431bac24c55cb74bdbce26).  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from pathlib import Path

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

class FlyBody(MujocoDriver):
    device_id = "flybody"
    model_path = "model.xml"
    backends = {"fake": fake_mujoco}
    display_name = "FlyBody fruit fly MuJoCo model"
    vendor, model = "Turaga Lab", "Drosophila melanogaster body model (fruitfly.xml)"
    tags = ["mujoco", "fruit-fly", "drosophila", "biomechanics", "simulation"]
    facts = [
        Fact("The model sets its integration step to 0.0001 s, gravity (0, 0, -981), density 0.00128 and viscosity "
             "0.000185", source="upstream_code", ref="flybody/fruitfly/assets/fruitfly.xml:4"),
        Fact("The environment loads the model from assets/fruitfly.xml (the file this package carries as model.xml)",
             source="upstream_code", ref="flybody/fruitfly/fruitfly.py:21"),
        Fact("The floor scene includes fruitfly.xml and adds a 5 by 5 plane floor at z -0.132",
             source="upstream_code", ref="flybody/fruitfly/assets/floor.xml:10-13"),
        Fact("The walker spawns at (0, 0, 0.1278) m", source="upstream_code",
             ref="flybody/fruitfly/fruitfly.py:23"),
        Fact("The action groups are adhesion, head, mouth, antennae, wings, abdomen, legs and user, each disabled "
             "until it is enabled", source="upstream_code", ref="flybody/fruitfly/fruitfly.py:24-32"),
        Fact("The root body carries the free joint named 'free'", source="upstream_code",
             ref="flybody/fruitfly/assets/fruitfly.xml:309"),
        Fact("The actuator section declares the model's actuators as general and adhesion elements",
             source="upstream_code", ref="flybody/fruitfly/assets/fruitfly.xml:819-898"),
        Fact("The default section scales the meshes by 0.1 and gives the geoms friction 0.5",
             source="upstream_code", ref="flybody/fruitfly/assets/fruitfly.xml:9-10"),
        Fact("The main default class makes every general actuator ctrl-limited", source="upstream_code",
             ref="flybody/fruitfly/assets/fruitfly.xml:11"),
        Fact("Each mesh asset is a file attribute naming an .obj in the same directory as fruitfly.xml, starting "
             "with head_body.obj", source="upstream_code", ref="flybody/fruitfly/assets/fruitfly.xml:219"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until mhs.safety.reset "
                  "clears the latch, and the world state stays readable")

    #: The fake backend's contract.  The stand-in is a pure-Python ``mujoco`` module (fake.py), not MuJoCo, so the
    #: level is F0 (driver-authoring.md, "Choosing the shape"; FID-002 and FID-041 in 05-fidelity.md).  The real
    #: simulator's contract is ``fidelity_by_backend["sim"]`` below; it does not inherit these gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, no MuJoCo engine)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in has no random element: its reset zeroes time, qpos, qvel and ctrl and its step "
                     "only advances time and qpos. The bridge's seed is recorded and echoed; it does not randomise "
                     "the model. The stand-in was not compared with the MuJoCo engine",
        },
        "timestep_ms": 0.1,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in mujoco module, not the MuJoCo engine. It parses the "
            "integration step, the joint counts and the actuator ctrlranges of model.xml and advances time (qpos "
            "follows qvel, which stays zero); it computes no equations of motion, contacts, adhesion or actuator "
            "dynamics, so a ctrl vector changes nothing in it",
            "the stand-in resolves each actuator's ctrlrange and ctrllimited from model.xml's default classes as the "
            "MJCF rules say (fruitfly.xml:11 makes every actuator ctrl-limited), so action.ctrl is bounded per "
            "actuator by the model's ranges; that resolution is the stand-in's, not MuJoCo's compiler",
            "the fake loads model.xml and opens no mesh, camera, sensor or texture, so it models no geometry, "
            "contact, adhesion or observation",
            "snapshot and restore use the bridge's copied time/qpos/qvel/ctrl fallback, not mjSTATE_INTEGRATION",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the model's timestep only",
            "the fake does not model the upstream's dm_control composer environment (observations, rewards, "
            "termination, task-specific body-part removal, actuator filters and the ellipsoid fluid model), and it "
            "was not compared with a real MuJoCo run of the model or with a physical fly",
        ],
    }
    #: The sim backend's own contract: the real MuJoCo engine over the clone's raw fruitfly.xml.
    #: engine "mujoco": the file is an MJCF document (fruitfly.xml:1).  The sim bridge loads it with
    #: mujoco.MjModel.from_xml_path and steps it with mujoco.mj_step
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:163-164,564-569), the same engine the upstream uses through
    #: dm_control's mjcf.from_path (flybody/fruitfly/fruitfly.py:181) and physics.set_control
    #: (flybody/fruitfly/fruitfly.py:544).
    #: fidelity_level F1: the model's rigid bodies, joints and collision geoms are integrated by MuJoCo; F2 is not
    #: claimed (see the gaps).
    #: determinism none/none: the served raw model has no random element, but the pinned source states no
    #: determinism guarantee and this package ran no repeat or replay comparison.  The bridge reset is mj_resetData
    #: + mj_forward and ignores the seed, which it records only (MHS/sdk/src/mhs/bridge/mujoco.py:526-529); upstream
    #: apply_action discards random_state (flybody/fruitfly/fruitfly.py:534) and the task reset only zeroes its step
    #: counter (flybody/tasks/base.py:193-195), while the upstream environment's random_state
    #: (flybody/fly_envs.py:94-97; flybody/tasks/base.py:177-179) drives task/arena/trajectory setup this package
    #: does not serve.
    #: timestep_ms 0.1: the XML option timestep 0.0001 s (fruitfly.xml:4), which the bridge reads as
    #: model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:179-181) and integrates once per tick with mj_step
    #: (mujoco.py:564-569).  The upstream task builds override the physics/control timestep to 5e-5/2e-4 s for
    #: flight and 2e-4/2e-3 s for walking (flybody/tasks/constants.py:9-17) through set_timesteps
    #: (flybody/tasks/base.py:158-160); this package serves the raw XML and has no control decimation (gaps).
    #: realtime_factor 0 and clock lockstep: the bridge steps only when commanded and does not sleep
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); upstream apply_action only sets ctrl
    #: (flybody/fruitfly/fruitfly.py:532-544) and the upstream states no wall-clock step duration (gaps).
    #: reset full: the bridge serves mj_resetData + mj_forward
    #: (MHS/sdk/src/mhs/bridge/mujoco.py:526-529).  snapshot_restore true: the bridge serves native checkpoints
    #: with mj_getState/mj_setState (MHS/sdk/src/mhs/bridge/mujoco.py:606-617,785-812); the SDK does not certify
    #: external callback, plugin or RNG completeness, and the upstream states no snapshot interface (gaps).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                # No determinism claim: the served raw model has no random element, but the pinned source states no
                # determinism guarantee and this package ran no repeat or replay comparison, so bit-identical state
                # hashes are not established.  The MuJoCo bridge publishes determinism "none" for its own step and
                # reset (MHS/sdk/src/mhs/bridge/mujoco.py:444-445).
                "kind": "none",
                "seed_control": "none",
                "notes": "the served raw model contains no random element; upstream apply_action discards "
                         "random_state (flybody/fruitfly/fruitfly.py:534) and the task reset only zeroes its step "
                         "counter (flybody/tasks/base.py:193-195). The bridge's cap.world.reset.v1 restores the "
                         "model defaults with mj_resetData + mj_forward and does not use the seed, which it records "
                         "only (MHS/sdk/src/mhs/bridge/mujoco.py:526-529). The upstream environment's random_state "
                         "(flybody/fly_envs.py:94-97; flybody/tasks/base.py:177-179) drives its "
                         "task/arena/trajectory setup, which this package does not serve. The pinned source states "
                         "no determinism guarantee and this package ran no repeat or replay comparison, so no "
                         "bit-identical state-hash claim is made.",
            },
            "timestep_ms": 0.1,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics with contacts only: the raw MJCF is integrated by MuJoCo (fruitfly.xml:1; "
                "MHS/sdk/src/mhs/bridge/mujoco.py:163-164,564-569), and no actuator, sensor or noise fidelity beyond "
                "the model file is claimed, so F2 is not claimed. The model's sensors (fruitfly.xml:900-916) and "
                "cameras (fruitfly.xml:311-317,335-336) are not exposed; the bridge's observation is time, qpos and "
                "qvel, and its world state adds ctrl and bookkeeping (tick, timestep, seed, native checkpoint)",
                "the served model is the raw XML with its free root joint (fruitfly.xml:309). The upstream "
                "environment removes that free joint (flybody/fruitfly/fruitfly.py:186-187) and attaches the fly to "
                "an arena at the spawn site (flybody/tasks/base.py:129-134); no arena, floor or scene is served, so "
                "the fly is free-floating rather than the task's walker",
                "the served step is the XML option timestep 0.0001 s (0.1 ms, fruitfly.xml:4). The upstream task "
                "builds set physics/control timesteps of 5e-5/2e-4 s (flight) and 2e-4/2e-3 s (walking) "
                "(flybody/tasks/constants.py:9-17) through set_timesteps (flybody/tasks/base.py:158-160); this "
                "package serves the raw XML and has no control decimation or frame skip, so one bridge tick is one "
                "0.1 ms physics step",
                "the upstream task build removes or retracts body parts and applies joint/adhesion filters, "
                "force-actuator choices, wing gains, stiffness and damping, and ellipsoid fluid coefficients "
                "(flybody/fruitfly/fruitfly.py:204-340; flybody/tasks/base.py:300-365); this package serves the "
                "unmodified XML and applies none of those. The wing-fluid geoms of the raw XML (fruitfly.xml:74-75 "
                "and :388, :399) get no fluidshape/fluidcoef, so no aerodynamic fluid force is applied",
                "the clone's dm_control composer environment (observations, rewards and termination; "
                "flybody/fly_envs.py:94-97) is not served; this package serves the raw model and the bridge's "
                "time/qpos/qvel/ctrl state",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; the bridge steps only when commanded "
                "and does not sleep (MHS/sdk/src/mhs/bridge/mujoco.py:564-569); upstream apply_action only sets "
                "ctrl (flybody/fruitfly/fruitfly.py:532-544) and the upstream states no wall-clock step duration",
                "cap.world.reset.v1 is the bridge's mj_resetData + mj_forward to the model defaults "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:526-529); the upstream environment reset also runs task "
                "initialization (flybody/tasks/base.py:177-195) and random_state-driven arena/trajectory setup "
                "(flybody/fly_envs.py:73-77,94-97; flybody/tasks/base.py:177-179), which this package does not "
                "serve. The upstream states no seed control for the raw model, so seed_control is none and the "
                "bridge's seed is recorded only",
                "snapshot and restore are the bridge's native checkpoint (integration profile), not an upstream API "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:606-617,785-812); the SDK does not certify external callback, "
                "plugin or RNG completeness (mujoco.py:20-22,444-445), and the upstream states no snapshot interface",
                "no physical fly or measured animal was compared with this model, and the pinned clone states no "
                "quantitative validation of it against a physical device; F3 is not claimed",
            ],
        },
    }

    def make_bridge(self, native):
        """Use the clone's XML on sim; retain the published fake loader and model citation."""
        if self.backend != "sim":
            return super().make_bridge(native)

        from mhs.bridge.mujoco import MujocoBridge

        # fruitfly.py:21 selects this XML; its meshes have bare filenames (fruitfly.xml:219).
        path = (Path(__file__).resolve().parent /
                "../../../../robots/turagalab/flybody/flybody/fruitfly/assets/fruitfly.xml").resolve()
        return MujocoBridge(model_path=str(path), model_name=self._model_name(), device_id=self.device_id,
                            seed=type(self).seed, mujoco=native, max_ticks=type(self).max_ticks)
