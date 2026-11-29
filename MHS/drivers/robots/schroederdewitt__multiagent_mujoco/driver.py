"""OpenMHS driver for gh.schroederdewitt/multiagent_mujoco: the coupled half-cheetah MJCF world (MuJoCo family driver).

MAMuJoCo is a benchmark for continuous multi-agent robotic control built on OpenAI's MuJoCo Gym environments
(README.md:7).  Its ``MujocoMulti`` environment (the card's entry symbol,
``multiagent_mujoco/mujoco_multi.py:29``) reads ``scenario`` and ``agent_conf`` from ``env_args``, builds one MuJoCo
scene per scenario and maps per-agent action blocks onto that scene's actuator vector
(``mujoco_multi.py:33-34`` and ``:108-121``).  The card is ``family-config`` with the ``MujocoDriver`` helper, and its
``models`` are the MJCF files of those scenarios, so this package serves the card's first model,
``multiagent_mujoco/assets/coupled_half_cheetah.xml``, as a simulated ``world.sim``.

A ``MujocoDriver`` is configuration only.  ``cap.world.step.v1`` takes ``{ticks, action: {ctrl: [nu numbers]}}``;
the bridge checks each ``ctrl`` element against the model's per-actuator ``actuator_ctrlrange`` before writing
``data.ctrl`` and then runs ``mj_step`` ``ticks`` times.  The served model gives all twelve motors the default
``ctrlrange`` -1 to 1 (``coupled_half_cheetah.xml:36`` and ``:126-138``) and sets ``timestep`` 0.01 s (``:39``).
``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state is the
bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit; the control envelope is the model's own.  MuJoCo and mujoco-py are not installed and cannot be installed
where the gate runs (no network, no pip), so ``backends["fake"]`` is this package's stand-in ``mujoco`` module
(fake.py).  It reads the same MJCF file for the joint layout, the actuator count, the control ranges and the option
timestep but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that
stand-in's own F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract (the MuJoCo engine
stepping the same file with ``mj_step``).  A backend name that ``backends`` does not list (``sim``) imports the real
``mujoco`` module and loads the same file.  The orchestrator's recorded run of that backend is in ``sim.lock.json``;
the values of both contracts cite the upstream lines that state them, and where the clone states nothing the gaps
say so instead of inventing a value.

The multi-agent layer of ``MujocoMulti`` (scenario partitions, per-agent observations, reward, episode limit and the
``TimeLimit`` wrapper) is not served: the MuJoCo bridge carries the model's integration state and control vector
only.  The model file is read from the read-only clone at the pinned commit and is never copied into this package or
imported.  This package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import FakeMujoco

MODEL = "multiagent_mujoco/assets/coupled_half_cheetah.xml"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/schroederdewitt/multiagent_mujoco/" + MODEL
MUJOCO_MULTI = "multiagent_mujoco/mujoco_multi.py"
CHEETAH_ENV = "multiagent_mujoco/coupled_half_cheetah.py"
SETUP = "setup.py"


class MultiAgentMujocoCheetah(MujocoDriver):
    device_id = "mamujoco-cheetah"
    model_path = MODEL_PATH
    native = "multiagent_mujoco.mujoco_multi:MujocoMulti"
    backends = {"fake": FakeMujoco}
    display_name = "MAMuJoCo coupled half-cheetah world (MuJoCo)"
    vendor, model = "Christian Schroeder de Witt et al.", "MAMuJoCo coupled_half_cheetah"
    tags = ["cheetah", "coupled", "mujoco", "multi-agent", "reinforcement-learning", "simulation", "world"]
    facts = [
        Fact("The repository is a benchmark for continuous multi-agent robotic control based on OpenAI's MuJoCo Gym "
             "environments", source="vendor_doc", ref="README.md:7"),
        Fact("The documented requirement is OpenAI Gym 0.10.8 and MuJoCo 2.1", source="vendor_doc",
             ref="README.md:15"),
        Fact("The install_requires list is numpy, gym, mujoco-py, scipy, Jinja2, glfw and Cython: there is no "
             "serial, VISA, USB or vendor-SDK transport package", source="upstream_code", ref=f"{SETUP}:41-48"),
        Fact("MujocoMulti is a MultiAgentEnv subclass", source="upstream_code",
             ref=f"{MUJOCO_MULTI}:29"),
        Fact("MujocoMulti reads scenario and agent_conf from env_args", source="upstream_code",
             ref=f"{MUJOCO_MULTI}:33-34"),
        Fact("For the coupled_half_cheetah scenario MujocoMulti builds the local CoupledHalfCheetah environment "
             "under a TimeLimit and wraps it in NormalizedActions", source="upstream_code",
             ref=f"{MUJOCO_MULTI}:86-90"),
        Fact("step maps the per-agent action blocks into one MuJoCo action vector and steps the wrapped "
             "environment", source="upstream_code", ref=f"{MUJOCO_MULTI}:108-121"),
        Fact("reset resets the wrapped environment and returns the per-agent observations", source="upstream_code",
             ref=f"{MUJOCO_MULTI}:188-192"),
        Fact("CoupledHalfCheetah builds gym's MuJoCoEnv from assets/coupled_half_cheetah.xml with frame_skip 5",
             source="upstream_code", ref=f"{CHEETAH_ENV}:7-9"),
        Fact("The scenario observation concatenates qpos[1:] and qvel", source="upstream_code",
             ref=f"{CHEETAH_ENV}:28-32"),
        Fact("The served model is the MJCF root '<mujoco model=\"cheetah\">'", source="upstream_code",
             ref=f"{MODEL}:31"),
        Fact("The default motor class sets ctrllimited true and ctrlrange -1 1", source="upstream_code",
             ref=f"{MODEL}:36"),
        Fact("The model sets gravity 0 0 -9.81 and the integration timestep 0.01 s", source="upstream_code",
             ref=f"{MODEL}:39"),
        Fact("The first cheetah torso has three root joints: rootx and rootz slides and rooty a hinge",
             source="upstream_code", ref=f"{MODEL}:53-55"),
        Fact("The second cheetah torso torso2 has three root joints: rootx2 and rootz2 slides and rooty2 a hinge",
             source="upstream_code", ref=f"{MODEL}:88-90"),
        Fact("A spatial tendon named tendon1 couples the sites t1 and t2 and is limited to range 1.5 to 3.5",
             source="upstream_code", ref=f"{MODEL}:120-124"),
        Fact("The actuator block declares twelve motors, bthigh to ffoot on the first cheetah and bthigh2 to ffoot2 "
             "on the second", source="upstream_code", ref=f"{MODEL}:126-138"),
        Fact("The twelve motors declare no ctrlrange of their own, so they inherit the default motor ctrlrange -1 1 "
             "of line 36", source="upstream_code", ref=f"{MODEL}:127-138"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The fake backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").  ``fake`` is
    #: this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: its integration is a placeholder first-order
    #: motion and it has no rigid-body dynamics.  The real simulator's contract is ``fidelity_by_backend["sim"]``
    #: below; it does not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:FakeMujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores its zero state and mj_step applies "
                     "the same first-order update to the same ctrl sequence, so a run repeats exactly. The bridge's "
                     "reset accepts a seed for the class contract but does not use it. That repeatability is the "
                     "placeholder in fake.py, not MuJoCo's mj_step",
        },
        # fake.py reads the served model's <option timestep="0.01"> (coupled_half_cheetah.xml:39) and advances its
        # data.time by that step; the 0.002 s library default is only a placeholder for a model without one.
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo. It parses the "
            "MJCF for the joint layout, the actuator count, the per-actuator control ranges and the option timestep, "
            "then moves each actuated joint by a placeholder fraction of the remaining distance to its control "
            "value; it computes no inertia, torque, contact, friction, damping, gear or actuator dynamics and so "
            "produces no MuJoCo trajectory",
            "the stand-in has no transmission model: the motor gear ratios and the spatial tendon coupling sites t1 "
            "and t2 with its 1.5 to 3.5 range (coupled_half_cheetah.xml:120-124) are not applied",
            "the stand-in applies no joint ranges, armature, damping or stiffness defaults (coupled_half_cheetah.xml:"
            "34) and its reset restores zeros rather than the model's qpos0",
            "the stand-in loads no mesh or texture and resolves no collision: the floor and capsule contacts "
            "(coupled_half_cheetah.xml:47-118) are not simulated",
            "no wall-clock pacing: realtime_factor 0; the fake advances simulated time by the 10 ms step only",
            "the fake was not compared with MuJoCo or with the upstream mujoco-py scenario, and no physical robot "
            "was measured",
        ],
    }
    #: The real simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so the
    #: MujocoBridge imports the real ``mujoco`` module and steps the same model with ``mujoco.mj_step``.  Each value
    #: cites the upstream line that states it, or the SDK bridge for bridge-owned behavior; where neither states it,
    #: the gaps say so.
    #: The upstream steps MuJoCo through gym's ``mujoco_env.MujocoEnv`` (coupled_half_cheetah.py:3 and :7), pinned to
    #: MuJoCo 2.1 (README.md:15) and mujoco-py >= 2.1.2.14 (setup.py:44); the sim backend uses the ``mujoco`` module
    #: (sim.lock.json resolves mujoco 3.17.0) and loads the same MJCF file.
    #: F1: ``mujoco.mj_step`` integrates the model's rigid bodies and contacts (coupled_half_cheetah.xml:47-118) with
    #: its motors and tendon (coupled_half_cheetah.xml:120-139); the served MJCF has no <sensor> block or noise model,
    #: so F2 is not claimed.
    #: Determinism: the bridge declares ``none`` (MHS/sdk/src/mhs/bridge/mujoco.py:444-445); its reset is
    #: mj_resetData + mj_forward and its step is mj_step, and no replay comparison was run. The clone states no
    #: determinism claim or seed control either: ``MujocoMulti.seed`` is a no-op (mujoco_multi.py:200-201);
    #: ``MultiAgentEnv.__init__`` builds a RandomState from ``env_args.seed`` (multiagentenv.py:17-19) but no code in
    #: the clone reads ``self.rs``; the scenario reset draws ``self.np_random`` noise (coupled_half_cheetah.py:35-36)
    #: that the entry class never seeds. The served reset is mj_resetData defaults and the bridge's seed input does
    #: not select a state.
    #: timestep_ms 10.0 is the model option timestep 0.01 s (coupled_half_cheetah.xml:39); the upstream scenario
    #: advances five of those per step (frame_skip 5, coupled_half_cheetah.py:9), a 50 ms control period that the
    #: bridge does not reproduce because it steps one physics tick per tick.
    #: realtime_factor 0: the environment code contains no sleep or wall-clock pacing (step calls do_simulation and
    #: the wrapped step, coupled_half_cheetah.py:15 and mujoco_multi.py:121); the README example loop sleeps 0.1 s
    #: between steps (README.md:64), and the bridge's step loop is unpaced (MHS/sdk/src/mhs/bridge/mujoco.py:564-568).
    #: clock lockstep: simulated time advances only inside the served step (MHS/sdk/src/mhs/bridge/mujoco.py:564-568).
    #: reset full: the bridge reset is mj_resetData + mj_forward (MHS/sdk/src/mhs/bridge/mujoco.py:526-529); upstream
    #: reset resets the wrapped environment (mujoco_multi.py:188-192) and adds the noise of
    #: coupled_half_cheetah.py:34-38, which this backend does not.
    #: snapshot_restore true: the bridge serves its MuJoCo checkpoint codec (mjSTATE_INTEGRATION when the installed
    #: mujoco provides it, else the basic time/qpos/qvel/act/ctrl profile; MHS/sdk/src/mhs/bridge/mujoco.py:608-635,
    #: :700-743); the clone states nothing about snapshots.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:coupled_half_cheetah.xml (MuJoCo engine; upstream through mujoco-py >= 2.1.2.14 "
                      "and MuJoCo 2.1, the sim backend through the mujoco module)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the served backend makes no determinism claim: the bridge declares none "
                         "(MHS/sdk/src/mhs/bridge/mujoco.py:444-445), its reset is mj_resetData + mj_forward and its "
                         "step is mj_step, and cap.world.reset.v1's seed does not select a state. The clone states no "
                         "determinism claim or seed control either: MujocoMulti.seed is pass "
                         "(mujoco_multi.py:200-201), MultiAgentEnv.__init__ builds a RandomState from env_args.seed "
                         "(multiagentenv.py:17-19) that no code reads, and the upstream scenario reset draws "
                         "self.np_random noise (coupled_half_cheetah.py:35-36) that the entry class never seeds. No "
                         "replay comparison was run",
            },
            "timestep_ms": 10.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": True,
            "gaps": [
                "the multi-agent layer of MujocoMulti is not served: scenario and agent_conf partitions, per-agent "
                "observations, reward, episode limit and the TimeLimit wrapper (mujoco_multi.py:86-90, :108-133, "
                ":188-192) are absent, and cap.world.step.v1 carries no reward, terminated or truncated; only the "
                "selected MJCF model is stepped",
                "the upstream scenario wraps this model in gym's mujoco_env.MujocoEnv (coupled_half_cheetah.py:3 and "
                ":7) under mujoco-py >= 2.1.2.14 (setup.py:44) with MuJoCo 2.1 (README.md:15); the sim backend uses "
                "the mujoco module and loads the same file, and sim.lock.json resolves mujoco 3.17.0, so the binding "
                "and engine version differ and the clone states no equivalence between them",
                "the upstream scenario advances frame_skip 5 model ticks per step (coupled_half_cheetah.py:9) at the "
                "model's 0.01 s timestep (coupled_half_cheetah.xml:39), a 50 ms control period; the bridge advances "
                "one physics tick per tick, so a served tick is 10 ms and five served ticks are not the upstream "
                "step boundary",
                "the upstream reset draws qpos from init_qpos + U(-0.1, 0.1) and qvel from init_qvel + N(0, 0.1^2) "
                "(coupled_half_cheetah.py:34-38); the served reset restores the model defaults with mj_resetData + "
                "mj_forward and applies no noise",
                "the clone states no determinism claim or seed control: MujocoMulti.seed is pass "
                "(mujoco_multi.py:200-201), the RandomState of multiagentenv.py:17-19 is never read, and the reset "
                "noise uses self.np_random (coupled_half_cheetah.py:35-36), which the entry class never seeds; the "
                "served reset's seed input does not select a state",
                "F1 rigid-body dynamics only, with the model's idealized contact and actuator model: mj_step "
                "integrates the model's bodies, contacts, joints, tendon and motors (coupled_half_cheetah.xml:34-39, "
                ":47-139), but contacts use the file's default condim, friction, solimp and solref (line 35) and are "
                "not calibrated, deformable or adhesive contact, and the motors are ideal gear x ctrl torque sources "
                "(line 36, :126-139) with no motor dynamics, delay, backlash or noise; the served MJCF has no sensor "
                "block and no noise model, so F2 is not claimed",
                "only the card's first model, coupled_half_cheetah.xml, is served; the manyagent_ant and "
                "manyagent_swimmer models, and the manyagent assets generated at construction, are other models and "
                "are not part of this driver",
                "the environment code states no wall-clock duration or pacing for a step and contains no sleep; the "
                "README example loop sleeps 0.1 s between steps (README.md:64), which is not part of the environment. "
                "realtime_factor 0 and clock lockstep are the bridge's deployment, not a measured rate, and "
                "sim.lock.json records one container run, not a throughput bound",
                "the clone states nothing about snapshot/restore; the bridge serves its MuJoCo checkpoint codec "
                "(mjSTATE_INTEGRATION when available, else the basic time/qpos/qvel/act/ctrl profile), which is not a "
                "certificate of physical state",
                "no viewer, rendering, camera stream, reward or multi-agent observation is exposed: the package serves "
                "only the cap.world.* integration state and control vector",
                "no physical robot is modelled and nothing was validated against hardware; F3 is not claimed",
            ],
        },
    }
