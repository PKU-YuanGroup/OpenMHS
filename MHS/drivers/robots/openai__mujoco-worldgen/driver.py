"""OpenMHS driver for gh.openai/mujoco-worldgen: the ``particle`` MJCF model as a MuJoCo world.

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model
(``assets/xmls/particle/main.xml``) and the bridge derives the contract from the model it loads.
``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [...]}}``; the bridge writes ``data.ctrl`` and
runs ``mj_step`` ``ticks`` times.  The model declares two motor actuators but no ``ctrlrange``: it
bounds no control value itself, so the bridge publishes ``action.ctrl`` as ``operator_required``: the endpoint refuses a step that sets
it (``MHS.SAFETY.LIMITS_UNSET``, before any native call) until the site's ``site-limits.json`` bounds it;
``site-limits.example.json`` is operator example data, not a bound of the model.
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world
state is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``,
``timestep_ms``, ``seed``).  The device is simulated (R0): there is no hardware backend and no native
stop.

The upstream repository builds randomized worlds around ``mujoco-py`` 1.50 (README.md:3-7, :13,
requirements.txt:7) and maps the action vector onto ``sim.data.ctrl`` (sim_funcs.py:12-25).  This
package serves the card's ``models[0]`` directly as a MuJoCo model, not the world-generation layer;
the card's second model (``assets/xmls/particle_hinge/main.xml``) is not served.

MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py).  It reads the same model file for the actuator count, the joint
dimensions and the option time step, but its integration is a placeholder, not MuJoCo's physics.
The class-level ``fidelity`` is that stand-in's F0 contract; ``fidelity_by_backend["sim"]`` is the real
simulator's F1 contract (the real ``mujoco`` module loading and stepping the same model with
``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same model file; the orchestrator's recorded run of that backend is in
``sim.lock.json``.  Every Fact cites a line of the clone at commit
39f52b1b47aed499925a6a214b58bdbdb4e2f75e.  This package is model-authored and unreviewed: it is
checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

#: The card's models[0], relative to this package directory: the read-only clone under robots/.
MODEL = "assets/xmls/particle/main.xml"
MODEL_PATH = "../../../../robots/openai/mujoco-worldgen/" + MODEL


class WorldgenParticle(MujocoDriver):
    device_id = "worldgen-particle"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "MuJoCo Worldgen particle (MuJoCo simulation)"
    vendor, model = "OpenAI", "worldgen particle"
    tags = ["mujoco", "particle", "reinforcement-learning", "robot", "simulation", "worldgen"]
    facts = [
        Fact("The card's primary model is assets/xmls/particle/main.xml: its root is a <mujoco> element whose "
             "worldbody contains the body 'particle' with three slide joints named slide0, slide1 and slide2 on "
             "the x, y and z axes", source="upstream_code", ref=f"{MODEL}:2-8"),
        Fact("The model's <option> element sets the integration timestep to 0.005 s", source="upstream_code",
             ref=f"{MODEL}:3"),
        Fact("slide0 and slide1 have damping 0.1, while slide2 has damping 10000", source="upstream_code",
             ref=f"{MODEL}:6-8"),
        Fact("The particle body has a sphere geom of mass 1, half-size 0.15 and position 0 0 0", source="upstream_code",
             ref=f"{MODEL}:9"),
        Fact("The model declares two <motor> actuators with gear 100 on slide0 and slide1, and neither actuator "
             "states a ctrlrange, so the model file gives the two controls no limit", source="upstream_code",
             ref=f"{MODEL}:16-19"),
        Fact("The README says actions in the action_space are all actuators of objects added during world building, "
             "and names ObjFromXML('particle') as an object with actuators", source="vendor_doc", ref="README.md:7"),
        Fact("The README states that worldgen uses meters, kilograms and radians, with angles in [-pi, pi]",
             source="vendor_doc", ref="README.md:33"),
        Fact("The README says the repository requires the MuJoCo physics engine, was tested with MuJoCo 1.50 and "
             "installs through mujoco-py", source="vendor_doc", ref="README.md:13"),
        Fact("requirements.txt pins mujoco-py to >=1.50.1 and <1.50.2", source="upstream_code",
             ref="requirements.txt:7"),
        Fact("The repository is archived and its code is provided as-is with no updates expected",
             source="vendor_doc", ref="README.md:1"),
        Fact("The simple_particle example loads the 'particle' object with ObjFromXML and builds a 4 x 4 x 2.5 world",
             source="upstream_code", ref="examples/simple_particle.py:13-17"),
        Fact("The simple_particle example runs the environment with horizon 30", source="upstream_code",
             ref="examples/simple_particle.py:25"),
        Fact("ctrl_set_action copies a torque actuator's action into sim.data.ctrl, and adds the current qpos for a "
             "position actuator", source="upstream_code", ref="mujoco_worldgen/util/sim_funcs.py:12-25"),
        Fact("When no explicit action bounds are given, Env's action space has nmocap * 7 + model.nu entries",
             source="upstream_code", ref="mujoco_worldgen/env.py:241-243"),
        Fact("Env.step clamps the action to the action space, calls set_action and then sim.step",
             source="upstream_code", ref="mujoco_worldgen/env.py:346-354"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").
    #: ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it reads the
    #: model file for the two motors, the three slide joints and the 0.005 s timestep
    #: (assets/xmls/particle/main.xml:3, :6-8, :16-19) but integrates a placeholder joint motion, so it has no
    #: rigid-body dynamics and cannot claim the model's F1.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, placeholder joint motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # fake.py draws no random number: mj_resetData zeroes qpos, qvel, ctrl and time, and mj_step applies
            # the same placeholder update for the same ctrl sequence.  The bridge's reset accepts a seed for the
            # class contract but does not use it.
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: its mj_resetData restores its zero state and its "
                     "mj_step applies the same placeholder update for the same ctrl sequence, so a run repeats "
                     "exactly. The bridge's reset accepts a seed for the class contract but does not use it. "
                     "That repeatability is the placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py copies the model's <option timestep="0.005"/> and advances data.time by it.
        "timestep_ms": 5.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It reads "
            "the model file for the two motors, the three slide joints, their damping and gear values and the "
            "0.005 s timestep, but its mj_step sets each actuated joint's velocity to control * gear * 0.01 and "
            "advances qpos by that velocity; it computes no inertia, force, damping, gravity, contact, "
            "constraint, friction or actuator dynamics, so it produces no MuJoCo trajectory",
            "the stand-in resolves no contact, constraint or friction: the model's only non-particle geom is the "
            "outer-bound box with contype 0 and conaffinity 0 (assets/xmls/particle/main.xml:13), so the served "
            "model has no active contact even under MuJoCo, and the fake computes none in any case",
            "the stand-in loads no rendering context, texture, mesh or camera; the model's camera line is "
            "commented out (assets/xmls/particle/main.xml:10), and no sensor, image or derived quantity is computed",
            "snapshot and restore use the bridge's basic checkpoint profile (time, qpos, qvel, act and ctrl) "
            "because the stand-in exposes no mj_getState/mj_setState/mj_stateSize; the full MuJoCo integration "
            "state is not preserved",
            "no wall-clock pacing: realtime_factor 0 and clock lockstep; the stand-in advances time only inside "
            "mj_step and never sleeps, so it does not model wall-clock timing or control-loop latency",
            "the upstream world-generation layer (WorldBuilder placements and randomization, "
            "mujoco_worldgen/builder.py:18-20 and :64-80) and the Env wrapper "
            "(mujoco_worldgen/env.py:232-250 and :346-386) are not part of this driver: it serves the bare MJCF "
            "model and its ctrl vector, not a generated world or a Gym environment",
            "the card's second model (assets/xmls/particle_hinge/main.xml) is not served: one package serves one "
            "device, and this driver uses the card's models[0]",
            "the fake was not compared with MuJoCo; MuJoCo itself was not importable where the gate ran, so no "
            "trajectory of this package was compared with the real engine",
            "no physical device is modelled and nothing was validated against hardware",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` library and loads and steps the same model with
    #: ``mujoco.mj_step``.  The upstream steps MuJoCo through mujoco-py (README.md:13, requirements.txt:7):
    #: WorldBuilder builds an MjSim (mujoco_worldgen/builder.py:80) and Env.step calls sim.step
    #: (mujoco_worldgen/env.py:354).  Each value cites the upstream line that states it; where the clone
    #: states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # MuJoCo is the physics engine the upstream requires and installs through mujoco-py (README.md:13;
            # requirements.txt:7); it builds MjSim (mujoco_worldgen/builder.py:6, :80) and steps it
            # (mujoco_worldgen/env.py:354).  The served model is the card's MJCF
            # (assets/xmls/particle/main.xml:2-19), loaded and stepped by the bridge with mujoco.mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:160-181, :568).  The recorded sim environment installs the modern
            # mujoco wheel (sim.lock.json:30, :39), not mujoco-py 1.50; see gaps.
            "engine": "mujoco:worldgen-particle (mujoco.mj_step on assets/xmls/particle/main.xml)",
            # F1: mj_step integrates the model's rigid body with its three slide joints, damping and gear forces
            # (assets/xmls/particle/main.xml:5-9, :16-19).  The only non-particle geom has contype and conaffinity 0
            # (:13), so the served model has no active contact; that limitation is in the gaps.  Not F2: the two
            # motors are ideal force sources with no actuator dynamics, the model file declares no <sensor>
            # (assets/xmls/particle/main.xml:2-19), and its camera is commented out (:10).
            "fidelity_level": "F1",
            "determinism": {
                # The clone seeds world generation, not the MJCF physics: Env.__init__ takes start_seed and builds
                # np.random.RandomState(start_seed) (mujoco_worldgen/env.py:97-108); _update_seed reseeds it
                # (mujoco_worldgen/env.py:213-224), and reset rebuilds the sim from that seed
                # (mujoco_worldgen/env.py:306-310; mujoco_worldgen/builder.py:18-20).  The served bare model draws
                # no random number; the bridge declares determinism none (MHS/sdk/src/mhs/bridge/mujoco.py:445),
                # and its reset is mj_resetData and ignores cap.world.reset.v1's seed
                # (MHS/sdk/src/mhs/bridge/mujoco.py:522-529).  The clone states no determinism claim or seed
                # control for the MJCF physics, so the contract makes none.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone seeds world generation, not the MJCF physics: Env.__init__ takes start_seed "
                         "and builds np.random.RandomState(start_seed) (mujoco_worldgen/env.py:97-108), "
                         "_update_seed reseeds it (mujoco_worldgen/env.py:213-224), and reset rebuilds the sim "
                         "from that seed (mujoco_worldgen/env.py:306-310; mujoco_worldgen/builder.py:18-20). The "
                         "served bare model draws no random number; the bridge declares determinism none "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:445), and its reset is mj_resetData and ignores "
                         "cap.world.reset.v1's seed (MHS/sdk/src/mhs/bridge/mujoco.py:522-529), so no seed selects "
                         "or replays a trajectory. The clone states no determinism claim or seed control for the "
                         "MJCF physics; MuJoCo may repeat a fixed run but the clone does not state it",
            },
            # The model's <option timestep="0.005"/> (assets/xmls/particle/main.xml:3) is the 5 ms physics step.
            # The bridge reads model.opt.timestep (MHS/sdk/src/mhs/bridge/mujoco.py:180-181) and runs one mj_step
            # per tick (MHS/sdk/src/mhs/bridge/mujoco.py:568).  The upstream builds MjSim with
            # nsubsteps=WorldParams.num_substeps (mujoco_worldgen/builder.py:80), whose default is 1
            # (mujoco_worldgen/core.py:20, README.md:37), but that wrapper is not served.
            "timestep_ms": 5.0,
            # The served step runs mj_step as fast as the caller requests and sleeps nowhere
            # (MHS/sdk/src/mhs/bridge/mujoco.py:560-572), so simulated seconds are not paced by wall-clock
            # seconds; 0 is the SDK bridge's lockstep deployment, not an upstream constant.  The upstream
            # Env.step also calls no sleep (mujoco_worldgen/env.py:346-357), and the clone states no realtime
            # factor.
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step
            # (MHS/sdk/src/mhs/bridge/mujoco.py:560-572); the family declares clock lockstep
            # (MHS/sdk/src/mhs/driver/families.py:2191), and the model declares no free-running clock.
            "clock": "lockstep",
            # The served reset is mj_resetData + mj_forward and restores the full model defaults (qpos, qvel, ctrl,
            # time) (MHS/sdk/src/mhs/bridge/mujoco.py:522-529); the family declares reset full
            # (MHS/sdk/src/mhs/driver/families.py:2192).  The upstream Env.reset rebuilds the world from a seed
            # and sets data.time to 0 (mujoco_worldgen/env.py:306-316), which the served bare model does not run;
            # see gaps.
            "reset": "full",
            # The upstream Env wrapper exposes get_state/set_state through mujoco-py's MjSim
            # (mujoco_worldgen/env.py:133-172), but that wrapper is not the served bare model.  The served
            # snapshot is the SDK bridge's MuJoCo integration-state codec: it uses mj_getState/mj_setState and
            # mjSTATE_INTEGRATION when the engine provides them (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, :635,
            # :785-796), and the recorded environment pins mujoco 3.17.0 (sim.lock.json:39); see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the model's three slide joints with damping 0.1, "
                "0.1 and 10000, the mass-1 sphere and the two gear-100 ideal motor actuators "
                "(assets/xmls/particle/main.xml:5-9, :16-19). The served state exposes no actuator dynamics, "
                "sensor model or noise model, so F2 is not claimed; the two motors are ideal force sources with "
                "no dynamics, the model file declares no <sensor> (assets/xmls/particle/main.xml:2-19), and its "
                "camera is commented out (:10)",
                "the served model's only non-particle geom is the outer-bound box with contype 0 and conaffinity 0 "
                "(assets/xmls/particle/main.xml:13), so it has no active contact; the world-generation layer that "
                "adds a floor (examples/simple_particle.py:13-18) is not served, so contact and friction fidelity "
                "are not exercised",
                "the upstream world-generation layer and Env wrapper are NOT COVERED: WorldBuilder placements and "
                "randomization (mujoco_worldgen/builder.py:18-20 and :64-80), the Env action space with its "
                "nmocap * 7 + model.nu entries (mujoco_worldgen/env.py:232-250), the action clamp and "
                "ctrl_set_action mapping (mujoco_worldgen/env.py:346-354; "
                "mujoco_worldgen/util/sim_funcs.py:12-25), and the observation, reward and done outputs "
                "(mujoco_worldgen/env.py:364-386); the driver serves the bare MJCF model and its direct ctrl vector",
                "the clone seeds world generation, not the MJCF physics: start_seed and np.random.RandomState "
                "(mujoco_worldgen/env.py:97-108), _update_seed (mujoco_worldgen/env.py:213-224) and a sim rebuilt "
                "from the seed on reset (mujoco_worldgen/env.py:306-310; mujoco_worldgen/builder.py:18-20) control "
                "the generated world. The served reset is mj_resetData and ignores cap.world.reset.v1's seed, so "
                "no seed replays a trajectory; the clone states no determinism claim for the MJCF physics",
                "reset is the bridge's mj_resetData + mj_forward, which restores the full model defaults "
                "(MHS/sdk/src/mhs/bridge/mujoco.py:522-529). Upstream Env.reset rebuilds the world from a seed and "
                "sets data.time to 0 (mujoco_worldgen/env.py:306-316), so the upstream task reset is not the served "
                "reset",
                "no wall-clock pacing: realtime_factor 0 is the SDK bridge's lockstep deployment; the bridge's "
                "step loop calls no sleep (MHS/sdk/src/mhs/bridge/mujoco.py:560-572), the clone states no realtime "
                "factor and its Env.step calls no sleep (mujoco_worldgen/env.py:346-357), and simulated time "
                "advances only by the model's 5 ms mj_step (assets/xmls/particle/main.xml:3)",
                "the clone's state API is the Env wrapper's get_state/set_state over mujoco-py "
                "(mujoco_worldgen/env.py:133-172), not a contract for the served bare MJCF; the served snapshot is "
                "the SDK bridge's MuJoCo integration-state codec (MHS/sdk/src/mhs/bridge/mujoco.py:608-617, "
                ":785-796), and it does not certify callbacks, plugins, RNG or hardware fidelity",
                "the served model declares no actuator ctrlrange (assets/xmls/particle/main.xml:16-19), so "
                "action.ctrl is operator_required and site-limits.example.json is operator example data, not a "
                "model bound; the values are simulated controls and nothing was validated against a physical device",
                "the upstream requires MuJoCo 1.50 and mujoco-py (README.md:13; requirements.txt:7), while the "
                "recorded sim environment installs the modern mujoco wheel (sim.lock.json:30, :39); the engine is "
                "MuJoCo, but not the upstream's exact build",
                "no physical device is modelled or compared: the upstream is a MuJoCo environment generator "
                "(README.md:3-5, :13) with no hardware record, and F3 is not claimed",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in (fake.py) and "
                "was not compared with this simulator",
            ],
        },
    }
