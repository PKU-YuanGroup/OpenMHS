"""OpenMHS driver for gh.google-deepmind/mujoco_mpc: the Free-Floating Fingers MJCF task (a MuJoCo family driver).

A ``MujocoDriver`` is configuration only: ``model_path`` names the card's primary model (``models[0]``,
``mjpc/tasks/fingers/task.xml``) and the bridge derives the whole contract from the model it loads.  The step action
is ``{ticks, action: {ctrl: [...]}}``: the bridge checks each control against the model's ``actuator_ctrlrange``
(six ``intvelocity`` actuators, ``-.99`` to ``.99``) before it writes ``data.ctrl`` and calls ``mj_step`` ``ticks``
times.  ``cap.world.reset.v1`` restores the model defaults with ``mj_resetData`` + ``mj_forward``.  The world state
is the bridge's integration state (``time_ms``, ``qpos``, ``qvel``, ``ctrl``, ``tick``, ``timestep_ms``, ``seed``).

The upstream repository is MuJoCo MPC (MJPC), an interactive application and framework for real-time predictive
control with MuJoCo (README.md:14-16).  The Fingers task is one of its registered example tasks
(``mjpc/tasks/tasks.cc:54``); its C++ task class loads this MJCF (``fingers.cc:25-28``) and computes a residual from
the finger/object positions, the object/target site distances and the control values (``fingers.cc:34-54``).  This
package serves the MJCF world, not the C++ task, the planner or the GUI: the fidelity ``gaps`` say so.

The model file is read from the read-only clone at the pinned commit (it is never copied into this package and never
imported).  MuJoCo is not installed where the gate runs, so ``backends["fake"]`` is this package's stand-in
``mujoco`` module (fake.py): it reads the same MJCF text for the actuator count, the control ranges and the qpos/qvel
dimensions, but its integration is a placeholder, not MuJoCo's physics.  The class-level ``fidelity`` is that
stand-in's F0 contract; ``fidelity_by_backend["sim"]`` is the real simulator's F1 contract (the real ``mujoco``
module stepping the same file with ``mujoco.mj_step``).  A backend name that ``backends`` does not list (``sim``)
imports the real ``mujoco`` module and loads the same file; the orchestrator's recorded run of that backend is in
``sim.lock.json``.  The author's gate could not import MuJoCo, so the sim contract cites the upstream lines that state
its values and says where the clone states nothing.

Every Fact cites a line of the clone at commit ff572a21e7c2bf9fda62e1862a758da7e9a8719b.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and no hardware run is claimed.
"""

from mhs.driver import Fact, MujocoDriver

from .fake import fake_mujoco

TASK = "mjpc/tasks/fingers/task.xml"
FINGERS = "mjpc/tasks/fingers/fingers.cc"
#: The card's models[0], relative to this package directory: the read-only clone under robots/ at the pinned commit.
MODEL_PATH = "../../../../robots/google-deepmind/mujoco_mpc/" + TASK


class Fingers(MujocoDriver):
    device_id = "mujoco-mpc-fingers"
    model_path = MODEL_PATH
    backends = {"fake": fake_mujoco}
    display_name = "MuJoCo MPC Free-Floating Fingers (simulation)"
    vendor, model = "Google DeepMind", "Free-Floating Fingers"
    tags = ["mujoco", "mujoco-mpc", "simulation", "manipulation", "fingers", "world-sim"]
    facts = [
        Fact("MJPC is an interactive application and software framework for real-time predictive control with "
             "MuJoCo, developed by Google DeepMind", source="vendor_doc", ref="README.md:14-16"),
        Fact("MJPC supports multiple shooting-based planners: iLQG and Gradient Descent are derivative-based and "
             "Predictive Sampling is derivative-free", source="vendor_doc", ref="README.md:18-21"),
        Fact("An MJPC task needs an MJCF file that describes the simulated model and the task parameters and a C++ "
             "file that implements the residual", source="vendor_doc", ref="docs/OVERVIEW.md:108-111"),
        Fact("The Fingers task loads fingers/task.xml from XmlPath and is named FreeFingers", source="upstream_code",
             ref=f"{FINGERS}:25-28"),
        Fact("The Fingers task is registered in the MJPC task list", source="upstream_code",
             ref="mjpc/tasks/tasks.cc:54"),
        Fact("The task XML's root model is named 'Free-Floating Fingers'", source="upstream_code", ref=f"{TASK}:1"),
        Fact("The task XML includes ../common.xml, the shared visual assets and materials", source="upstream_code",
             ref=f"{TASK}:2"),
        Fact("The model integrates with timestep 0.001 s, an elliptic friction cone, five noslip iterations and the "
             "implicit integrator", source="upstream_code", ref=f"{TASK}:4"),
        Fact("The object and target bodies each have a free joint and a box geom; the object's collision default "
             "class sets mass 0.2 and its visual class mass 0.001", source="upstream_code", ref=f"{TASK}:43-68"),
        Fact("The finger_a and finger_b bodies each have three slide joints along x, y and z", source="upstream_code",
             ref=f"{TASK}:73-84"),
        Fact("The six intvelocity actuators A_x, A_y, A_z, B_x, B_y and B_z each have ctrlrange -.99 to .99, "
             "ctrllimited true and kp 1000; the x and y actranges are -1 to 1 and the z actranges 0 to 1.4",
             source="upstream_code", ref=f"{TASK}:93-100"),
        Fact("The home keyframe holds 20 qpos values (two free joints of 7 and six slides) and 6 act values",
             source="upstream_code", ref=f"{TASK}:20-34"),
        Fact("The sensors are the user sensors Reach (dim 6), Bring (dim 3) and Control (dim 6), plus framepos "
             "sensors for both fingers, the object and the six sites", source="upstream_code", ref=f"{TASK}:101-114"),
        Fact("The Fingers residual subtracts each finger's position from the object's, writes the distance of three "
             "object sites to their target sites, and copies data->ctrl for each of model->nu actuators",
             source="upstream_code", ref=f"{FINGERS}:34-54"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the integration state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``backends["fake"]`` is this package's stand-in ``mujoco`` module (fake.py), not MuJoCo: it
    #: parses the same MJCF for the six actuator control ranges, the qpos/qvel dimensions and the 0.001 s step
    #: (task.xml:4, :59-100) but integrates a placeholder first-order motion, so it has no rigid-body dynamics and
    #: cannot claim the model's F1.  The real simulator's contract is ``fidelity_by_backend["sim"]`` below; it does
    #: not inherit this engine, level or gaps.
    fidelity = {
        "engine": "analytic:fake_mujoco (stand-in mujoco module, placeholder first-order motion, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the stand-in draws no random numbers: mj_resetData restores its zero arrays (and identity "
                     "free-joint quaternions) and mj_step applies the same first-order update for the same ctrl "
                     "sequence, so a reset repeats the stand-in exactly.  The bridge's reset accepts a seed for the "
                     "class contract but does not use it.  That repeatability is fake.py's placeholder update, not "
                     "MuJoCo's mj_step",
        },
        # fake.py reads the model's <option timestep="0.001"> (task.xml:4) and advances data.time by it.
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        # fake.py has no mj_getState/mj_setState; the bridge falls back to its time/qpos/qvel/act/ctrl checkpoint.
        "snapshot_restore": True,
        "gaps": [
            "absence of dynamics: the fake backend is a stand-in for the mujoco library, not MuJoCo.  It reads the "
            "MJCF for the six intvelocity actuator control ranges, the qpos/qvel dimensions and the 0.001 s step "
            "(task.xml:4, :59-100), then integrates a placeholder first-order motion of each actuated slide joint "
            "toward its control target; it resolves no contact, friction, inertia, equality, tendon, actuator or "
            "sensor dynamics and produces no MuJoCo trajectory",
            "the two free bodies (object and target) are not integrated and no mesh or texture is loaded by the "
            "stand-in; the floor, the box geoms, the contact exclusion (task.xml:89-91) and the site geometry are "
            "not resolved",
            "the stand-in exposes no mj_getState/mj_setState/mj_stateSize, so the bridge uses its basic checkpoint "
            "profile (time, qpos, qvel, act and ctrl), not MuJoCo's full integration state",
            "the MJPC task layer is not served: the C++ Fingers residual (fingers.cc:30-57), the custom planner "
            "settings of task.xml:7-18, the planners and the GUI are outside this driver, which exposes the raw "
            "ctrl vector and the MuJoCo integration state",
            "the bridge's reset calls mj_resetData, so the model defaults are restored, not the home keyframe of "
            "task.xml:20-34",
            "no wall-clock pacing is modelled: realtime_factor 0 and clock lockstep; the stand-in's step advances "
            "time by the model's 1 ms only",
            "no rendering, camera or image is produced, and no physical device is modelled or was validated",
            "the fake was not compared with MuJoCo; MuJoCo is not installed where the fake gate runs",
        ],
    }
    #: The REAL simulator's contract (MHS-005 section 2.3 F1; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  A backend the ``backends`` mapping does not name (``sim``) leaves ``native`` None, so
    #: MujocoBridge imports the real ``mujoco`` library, loads mjpc/tasks/fingers/task.xml with
    #: MjModel.from_xml_path and steps it with ``mujoco.mj_step``; the upstream MJPC physics loop calls ``mj_step``
    #: (app.cc:330 and :356) on the same model.  Every value cites the upstream line that states it; where the
    #: clone states nothing, the gaps say so rather than inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The MJPC README names MuJoCo as the engine (README.md:14-16) and the Python setup installs it with
            # ``pip install mujoco`` (README.md:173-175); the task's physics loop calls mj_step (app.cc:330, :356)
            # on the MJCF at task.xml:1.
            "engine": "mujoco:Free-Floating Fingers (mujoco.mj_step on mjpc/tasks/fingers/task.xml)",
            # F1 (MHS-005 section 2.3): task.xml gives the free-floating object and target and two actuated
            # fingers with collision geoms, friction, an elliptic cone, five noslip iterations and the implicit
            # integrator (task.xml:4, :43-100); mj_step integrates them (app.cc:330).  Not F2: the served state
            # exposes no sensor or noise model; the model's sensors (task.xml:101-114) are not read by the bridge.
            "fidelity_level": "F1",
            "determinism": {
                # The clone states no seed control for its physics: mj_step is called on m, d (app.cc:330, :356)
                # and the app reset is mj_resetDataKeyframe (app.cc:421-423); the only RNGs are planner draws
                # (trajectory.cc:139-153; planners/sampling/planner.cc:331-345) and the optional control noise
                # (app.cc:292-300, mju_standardNormal(nullptr)), none of which this bridge runs.  The served reset
                # is mj_resetData and ignores cap.world.reset.v1's seed.
                "kind": "none",
                "seed_control": "none",
                "notes": "the clone states no determinism claim or seed control for the MJCF physics.  The served "
                         "step calls mj_step (app.cc:330 and :356) and the served reset calls mj_resetData, which "
                         "takes no seed; cap.world.reset.v1 accepts a seed for the class contract but it selects no "
                         "trajectory.  The clone's random draws are the planner's absl::BitGen "
                         "(trajectory.cc:139-153; planners/sampling/planner.cc:331-345) and the optional control "
                         "noise mju_standardNormal(nullptr) (app.cc:292-300); neither runs in this bridge.  MuJoCo "
                         "may repeat a run for a fixed build, model and options, but the clone does not state it",
            },
            # task.xml:4 sets <option timestep="0.001">, the 1 ms physics step the bridge reads.  The custom
            # agent_timestep 0.005 (task.xml:11) is the planner's step (agent.cc:104 and :288), not the served
            # physics step; the gap says so.
            "timestep_ms": 1.0,
            # The upstream MJPC app paces its physics loop toward FLAGS_sim_percent_realtime (app.cc:44-45,
            # :306-312) using syncMisalign and simRefreshFraction (app.cc:59-64); that app loop is not served.
            # The bridge's lockstep step calls mj_step and never sleeps, and the clone states no wall-clock
            # factor for the model, so realtime_factor is 0.
            "realtime_factor": 0,
            # Simulated time advances only inside the served mj_step, as d->time advances only in the app's
            # physics loop (app.cc:330, :356); there is no background clock.
            "clock": "lockstep",
            # The bridge reset is mj_resetData + mj_forward: the full model defaults (time, qpos, qvel, ctrl).
            # The upstream app resets to the home keyframe (app.cc:421-423; task.xml:20-34), which is not the
            # served reset; see gaps.
            "reset": "full",
            # The real mujoco module provides mj_getState/mj_setState/mj_stateSize, so the bridge restores
            # mjSTATE_INTEGRATION.  The clone states nothing about snapshot/restore; see gaps.
            "snapshot_restore": True,
            "gaps": [
                "F1 rigid-body dynamics only: mj_step integrates the object and target free bodies and the two "
                "actuated fingers with the MJCF contacts, friction, elliptic cone, five noslip iterations and "
                "implicit integrator (task.xml:4, :43-100), but the served state exposes no sensor or noise model; "
                "the model's Reach, Bring, Control and framepos sensors (task.xml:101-114) are declared and not read "
                "by the bridge, so F2 is not claimed",
                "the MJPC task layer is NOT COVERED: the C++ Fingers residual (fingers.cc:30-57), the custom planner "
                "settings of task.xml:7-18, the planners (which draw from an unseeded absl::BitGen, "
                "trajectory.cc:139-153 and planners/sampling/planner.cc:331-345) and the GUI are outside this "
                "driver, which exposes the raw ctrl vector and the MuJoCo integration state",
                "the served reset is the bridge's mj_resetData + mj_forward and restores the model defaults, not the "
                "home keyframe of task.xml:20-34 that the upstream app applies with mj_resetDataKeyframe "
                "(app.cc:421-423); the served reset takes no seed that changes a trajectory",
                "the clone states no determinism claim or seed control for the physics; its random draws are the "
                "planner's absl::BitGen (trajectory.cc:139-153; planners/sampling/planner.cc:331-345) and the "
                "optional control noise mju_standardNormal(nullptr) (app.cc:292-300), none of which this bridge "
                "runs.  The served reset ignores cap.world.reset.v1's seed, so no seed replays a trajectory; MuJoCo "
                "may repeat a fixed run but the clone does not state it",
                "no wall-clock pacing: realtime_factor 0 is the bridge's lockstep deployment.  The upstream MJPC app "
                "paces its physics loop toward FLAGS_sim_percent_realtime (app.cc:44-45, :306-312) with syncMisalign "
                "0.1 s and simRefreshFraction 0.7 (app.cc:59-64); that app loop is not served, and simulated time "
                "advances only by mj_step (app.cc:330, :356)",
                "the task XML's custom agent_timestep 0.005 s (task.xml:11) is the planner's timestep "
                "(agent.cc:104, :288), not the physics step; this driver serves the 0.001 s physics step of "
                "task.xml:4 and no planner",
                "the clone states nothing about snapshot/restore; snapshot_restore true is the SDK bridge's MuJoCo "
                "integration-state codec (mj_getState/mj_setState), not an upstream feature, and it does not "
                "certify callbacks, plugins, RNG or hardware fidelity",
                "no physical device is modelled or was validated: MJPC is a simulator application (README.md:14-16) "
                "with no hardware record, no physical device was compared, and F3 is not claimed",
                "the recorded sim environment installs the modern ``mujoco`` wheel (sim.lock.json: pip install "
                "mujoco; mujoco 3.17.0) while the upstream only says ``pip install mujoco`` (README.md:173-175); the "
                "engine is MuJoCo, but the clone pins no exact build",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in (fake.py) and "
                "was not compared with this simulator",
            ],
        },
    }
