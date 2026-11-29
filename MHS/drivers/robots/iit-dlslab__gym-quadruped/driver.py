"""OpenMHS driver for gh.iit-dlslab/gym-quadruped: the MuJoCo quadruped locomotion environment.

The upstream entry class is ``gym_quadruped.quadruped_env:QuadrupedEnv``, a ``gymnasium.Env`` that owns a MuJoCo
``MjModel``/``MjData`` pair and steps it with ``mujoco.mj_step`` (quadruped_env.py:71, :170-183, :281).  That is an
environment object, not a bare ``mujoco`` module, so this package uses ``GymnasiumDriver`` rather than the card's
``MujocoDriver``: the card's ``family``/``helper`` was a scan guess and the bridge that can express the real entry
symbol is the Gymnasium one.  This is a deliberate deviation from the card (also recorded in RESULT.json notes).

The bridge derives ``cap.world.step.v1`` (``{ticks, action}``) from the environment's action space, a
``gymnasium.spaces.Box`` of one torque per actuator (quadruped_env.py:224-235).  That construction yields no finite
bound, so the package declares the go2 motor ``ctrlrange`` on ``action.values`` (go2.xml:10-24, actuator order
go2.xml:248-261).  The observation comes from the environment's ``spaces.Dict``.  ``cap.world.reset.v1`` passes
``seed`` and ``options`` to ``QuadrupedEnv.reset`` (quadruped_env.py:319-326) and ``cap.world.seed.v1`` sets the seed
of the next reset.

The upstream registers no Gymnasium id: the clone contains no ``register(...)`` call, and its README constructs
``QuadrupedEnv`` directly (README.md:15-27).  ``env_id`` and ``env_module`` therefore stay unset.  The ``fake``
backend is the package's own pure Python stand-in (fake.py), built through the ``.fake:FakeQuadrupedEnv`` factory;
the ``sim`` backend is ``_build_sim_env``, which imports the real class and constructs it with the deployed
constructor arguments (``robot='go2'``, ``scene='flat'``; quadruped_env.py:85-99).  The import is inside the
factory, so the fake backend does not need ``mujoco``, ``numpy``, ``scipy`` or ``gymnasium``.  The real class is
``gym_quadruped.quadruped_env:QuadrupedEnv`` (quadruped_env.py:71).  The constructor resolves its scene and model
files from its own package directory and writes the composed scene to
``utils/mujoco/assets/{robot}-{scene}.xml`` there (quadruped_env.py:150-170).  The returned object is that
upstream instance; nothing on it is wrapped, patched or replaced.

The device is simulated (R0): there is no hardware backend and no physical stop.  The fake was not compared with
the upstream simulator.  Its published fidelity is F0: the stand-in integrates torque with one scalar step and
never calls ``mujoco.mj_step``.  The sim backend's own contract is ``fidelity_by_backend["sim"]`` (F1), because
the real step is ``mujoco.mj_step`` (quadruped_env.py:281).  Every fact cites a line of the clone at the pinned
commit (097a8d649ae2232d3c0ed5eb83dc0e4f77483019).  This package is model-authored and unreviewed.
"""

from mhs.driver import Action, Fact, GymnasiumDriver, Limit

ENV = "gym_quadruped/quadruped_env.py"
UTILS = "gym_quadruped/utils/quadruped_utils.py"
CONFIG = "gym_quadruped/robot_cfgs.py"
TERRAIN = "gym_quadruped/utils/mujoco/terrain.py"
MODEL = "gym_quadruped/robot_model/go2/go2.xml"

#: go2 actuator order (go2.xml:248-261): each leg is hip (class abduction), thigh (class hip), calf (class knee).
_GO2_ACTUATORS = (
    "FL_hip", "FL_thigh", "FL_calf",
    "FR_hip", "FR_thigh", "FR_calf",
    "RL_hip", "RL_thigh", "RL_calf",
    "RR_hip", "RR_thigh", "RR_calf",
)
#: Default motor ctrlrange (go2.xml:10).  Abduction and hip motors inherit it; the knee class does not.
_GO2_HIP_THIGH_NM = 23.7
#: Knee-class motor ctrlrange (go2.xml:24), used by the four calf actuators.
_GO2_CALF_NM = 45.43
_GO2_CTRL_MIN = [-_GO2_HIP_THIGH_NM, -_GO2_HIP_THIGH_NM, -_GO2_CALF_NM] * 4
_GO2_CTRL_MAX = [_GO2_HIP_THIGH_NM, _GO2_HIP_THIGH_NM, _GO2_CALF_NM] * 4

#: The constructor arguments the ``sim`` backend passes.  ``robot`` is required (quadruped_env.py:85-99) and
#: ``scene`` defaults to ``'flat'``, the scene this package deploys (quadruped_env.py:89).
_SIM_ENV_KWARGS = {"robot": "go2", "scene": "flat"}


def _build_sim_env(**_options):
    """Build the real upstream ``QuadrupedEnv`` for the ``sim`` backend.

    The import is inside the factory so the fake backend, and the gate that loads it, never needs the upstream
    stack.  ``QuadrupedEnv`` requires ``robot`` and defaults ``scene`` to ``'flat'`` (quadruped_env.py:85-99).
    The returned object is that upstream instance; nothing on it is wrapped, patched or replaced, and no
    attribute of the imported package is assigned.  The constructor arguments are the same ``env_kwargs`` the
    driver declares.  The constructor writes ``utils/mujoco/assets/{robot}-{scene}.xml`` beside its own module
    before loading it (quadruped_env.py:167-170); this factory does not redirect that write.
    """
    from gym_quadruped.quadruped_env import QuadrupedEnv

    return QuadrupedEnv(**_SIM_ENV_KWARGS)


class GymQuadruped(GymnasiumDriver):
    device_id = "gym-quadruped"
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    native = "gym_quadruped.quadruped_env:QuadrupedEnv"
    # `fake` is this package's stand-in; `sim` constructs the upstream environment class (quadruped_env.py:71)
    # through `_build_sim_env`.  The sim entry is a callable, so the lock's string entry (`fake` only) still
    # describes the package's declared string backend and G2 compares a lock only when every entry is a string.
    backends = {"fake": ".fake:FakeQuadrupedEnv", "sim": _build_sim_env}
    env_kwargs = dict(_SIM_ENV_KWARGS)
    # The Gymnasium Box at quadruped_env.py:224-235 is unbounded as written, so the bridge derives no action.values
    # rule.  The model the sim backend loads states the motor ctrlrange (go2.xml:10 for hip and thigh, go2.xml:24
    # for calf).  A declared rule is kept on both backends.  name stays "step", the family's reference name.
    actions = {
        "cap.world.step.v1": Action(name="step", limits={
            "action.values": Limit(
                min=_GO2_CTRL_MIN,
                max=_GO2_CTRL_MAX,
                names=list(_GO2_ACTUATORS),
                source="upstream_code",
                ref=f"{MODEL}:10-24",
            ),
        }),
    }
    display_name = "gym-quadruped MuJoCo quadruped locomotion environment"
    vendor, model = "IIT-DLSLab", "gym-quadruped"
    tags = ["quadruped", "legged-locomotion", "mujoco", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The upstream environment class is gym_quadruped.quadruped_env:QuadrupedEnv, a gymnasium.Env",
             source="upstream_code", ref=f"{ENV}:71"),
        Fact("QuadrupedEnv is constructed from a robot name and defaults to the flat scene, the default observation "
             "names, sim_dt 0.002 s, the forward velocity command of 0.5 m/s and 0.0 rad/s, ground friction 1.0 and "
             "the leg order FL, FR, RL, RR", source="upstream_code", ref=f"{ENV}:85-99"),
        Fact("The default observations are qpos, qvel, tau_ctrl_setpoint, feet_pos:base and feet_vel:base",
             source="upstream_code", ref=f"{ENV}:80"),
        Fact("The observation space is a gymnasium Dict of Box bounds built from the model's joint ranges and "
             "actuator control ranges", source="upstream_code", ref=f"{UTILS}:250-326"),
        Fact("The action space is a gymnasium Box of shape (mjModel.nu,): one torque per actuator. Its low and high "
             "are built from actuator_forcerange and actuator_forcelimited so that both branches are infinite",
             source="upstream_code", ref=f"{ENV}:224-235"),
        Fact("The go2 model sets compiler autolimits, so a stated motor ctrlrange is the actuator control limit",
             source="upstream_code", ref=f"{MODEL}:2"),
        Fact("The go2 default motor ctrlrange is -23.7 to 23.7; the knee class overrides the motor ctrlrange to "
             "-45.43 to 45.43, and the abduction and hip classes inherit the default motor",
             source="upstream_code", ref=f"{MODEL}:10-24"),
        Fact("The go2 actuators are twelve motors in order FL, FR, RL, RR, and each leg is hip (class abduction), "
             "thigh (class hip) and calf (class knee)",
             source="upstream_code", ref=f"{MODEL}:248-261"),
        Fact("The constructor resolves robot_model/scene_<scene>.xml and the procedural utils/mujoco/assets from "
             "its own package directory", source="upstream_code", ref=f"{ENV}:150-155"),
        Fact("The constructor writes the composed scene to utils/mujoco/assets/<robot>-<scene>.xml beside the "
             "package and loads that file with MjModel.from_xml_path", source="upstream_code", ref=f"{ENV}:167-170"),
        Fact("When robot_model/scene_<scene>.xml is absent (flat), generate_terrain parses the procedural "
             "utils/mujoco/assets/scene_flat.xml", source="upstream_code", ref=f"{TERRAIN}:318-358"),
        Fact("The go2 robot configuration uses robot_model/go2/go2.xml and a hip height of 0.28 m",
             source="upstream_code", ref=f"{CONFIG}:43-44"),
        Fact("The simulation timestep is the sim_dt constructor argument and is assigned to mjModel.opt.timestep",
             source="upstream_code", ref=f"{ENV}:182-183"),
        Fact("A step writes the action to mjData.ctrl, advances MuJoCo with one mj_step and then steps every "
             "configured sensor", source="upstream_code", ref=f"{ENV}:279-284"),
        Fact("A step returns the observation, reward, terminated, truncated and info; info carries time, step_num and "
             "invalid_contacts", source="upstream_code", ref=f"{ENV}:287-300"),
        Fact("The reward is the constant 0", source="upstream_code", ref=f"{ENV}:1147-1150"),
        Fact("An episode terminates on an invalid contact or on leaving the terrain bounds; step never truncates",
             source="upstream_code", ref=f"{ENV}:292-296"),
        Fact("A random reset adds white noise of +-20 degrees to joint positions and +-0.5 to joint velocities "
             "around the model keyframe, with an options angle_sweep override for the position amplitude",
             source="upstream_code", ref=f"{ENV}:352-360"),
        Fact("reset(seed) seeds numpy's global random generator", source="upstream_code", ref=f"{ENV}:348-349"),
        Fact("reset returns the observation dictionary from _get_obs()", source="upstream_code", ref=f"{ENV}:416"),
        Fact("A reset randomizes the ground tangential friction coefficient from the configured "
             "ground_friction_coeff range", source="upstream_code", ref=f"{ENV}:412-414"),
        Fact("close() closes the viewer if one was opened and clears it", source="upstream_code", ref=f"{ENV}:880-885"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state stays readable")
    #: The fake backend's contract (the gate serves this backend).  F0: the stand-in has no rigid-body dynamics.
    #: The real simulator's contract is ``fidelity_by_backend["sim"]`` and does not inherit these gaps.
    fidelity = {
        # Not MuJoCo.  The real engine path is mujoco.mj_step (quadruped_env.py:281).
        "engine": "analytic:FakeQuadrupedEnv (placeholder torque integration, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            # Upstream reset(seed) calls np.random.seed (quadruped_env.py:348-349).  The fake reseeds
            # Python's random.Random instead, so seed_control stays parameter and the trajectories differ.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "The fake's reset(seed) reseeds Python's random.Random. Upstream reset(seed) calls "
                     "np.random.seed (quadruped_env.py:348-349) and then draws the joint noise "
                     "(quadruped_env.py:352-360), so the same seed does not replay both. cap.world.seed.v1 "
                     "stores the seed for the next reset, so seed_control is parameter.",
        },
        # 2.0 ms copies the upstream sim_dt default 0.002 s (quadruped_env.py:90).  The fake does not assign
        # mjModel.opt.timestep (quadruped_env.py:183); the duration is a placeholder step.
        "timestep_ms": 2.0,
        # Step does not sleep.  Upstream sleeps only while is_paused (quadruped_env.py:275-277).
        "realtime_factor": 0,
        # Time advances only inside step, as mjData.time advances only inside step (quadruped_env.py:281, :298).
        "clock": "lockstep",
        # Upstream reset clears time and ctrl and calls mj_resetDataKeyframe (quadruped_env.py:341-353).
        "reset": "full",
        # QuadrupedEnv defines reset (quadruped_env.py:319) and close (quadruped_env.py:880), not get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake never calls mujoco.mj_step (the real step is quadruped_env.py:281); "
            "one scalar torque step is not rigid-body dynamics, and there are no contacts, friction, actuator "
            "model, sensors or terrain",
            "timestep_ms 2.0 copies the sim_dt default 0.002 s (quadruped_env.py:90) as a placeholder; the fake "
            "does not assign mjModel.opt.timestep (quadruped_env.py:183)",
            "no wall-clock pacing (realtime_factor 0); clock is lockstep because time advances only inside step, "
            "as upstream mjData.time advances only inside step via mj_step (quadruped_env.py:281 and :298). "
            "Upstream sleeps only while is_paused (quadruped_env.py:275-277)",
            "reset is full for the stand-in's own state. Upstream reset sets time and ctrl to 0 and calls "
            "mj_resetDataKeyframe (quadruped_env.py:341-353)",
            "snapshot_restore is false: QuadrupedEnv defines reset (quadruped_env.py:319) and close "
            "(quadruped_env.py:880) and no get_state or set_state",
            "the fake never terminates or truncates. Upstream terminates on an invalid contact or on leaving the "
            "terrain bounds and never truncates (quadruped_env.py:292-296)",
            "the fake seeds Python's random.Random. Upstream reset(seed) calls np.random.seed "
            "(quadruped_env.py:348-349), so one seed does not replay both",
            "no physical quadruped is modelled or validated: F3 is not claimed",
            "the fake was not compared with the upstream simulator",
        ],
    }
    #: The sim backend builds QuadrupedEnv(robot='go2', scene='flat') and steps it with mujoco.mj_step
    #: (quadruped_env.py:281).  This entry replaces the fake contract for that backend (shallow merge).
    fidelity_by_backend = {
        "sim": {
            # Class QuadrupedEnv (quadruped_env.py:71); robot and scene (quadruped_env.py:87-89);
            # MjModel.from_xml_path (quadruped_env.py:170); the step is mujoco.mj_step (quadruped_env.py:281).
            "engine": "mujoco:gym_quadruped.QuadrupedEnv(go2, flat)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset accepts seed (quadruped_env.py:323) and calls np.random.seed "
                         "(quadruped_env.py:348-349) before the keyframe reset and the joint noise "
                         "(quadruped_env.py:352-360). cap.world.seed.v1 stores that seed for the next reset, "
                         "so seed_control is parameter. One MuJoCo build repeats a trajectory for the same seed "
                         "and actions. The fake backend uses Python's random.Random and is a different contract.",
            },
            # sim_dt default 0.002 s (quadruped_env.py:90) assigned to mjModel.opt.timestep (quadruped_env.py:183).
            "timestep_ms": 2.0,
            # mj_step is not wall-clock paced; the only sleep is the pause loop (quadruped_env.py:275-277).
            "realtime_factor": 0,
            # mjData.time is reported from the step that called mj_step (quadruped_env.py:281 and :298).
            "clock": "lockstep",
            # reset sets time and ctrl to 0, calls mj_resetDataKeyframe, then mj_step
            # (quadruped_env.py:341-353 and :407).
            "reset": "full",
            # No get_state or set_state.  The state entry points are reset (quadruped_env.py:319) and step
            # (quadruped_env.py:261).
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics: step assigns mjData.ctrl and calls mujoco.mj_step "
                "(quadruped_env.py:280-281). Contacts and terrain are MuJoCo's; termination uses invalid contacts "
                "and terrain bounds (quadruped_env.py:292-296). There is no actuator, sensor or noise model beyond "
                "the direct torque, so F2 is not claimed",
                "engine is MuJoCo: QuadrupedEnv (quadruped_env.py:71) loads the composed scene with "
                "MjModel.from_xml_path (quadruped_env.py:170) for robot go2 and scene flat (quadruped_env.py:87-89)",
                "timestep_ms 2.0 is the sim_dt default 0.002 s (quadruped_env.py:90) assigned to "
                "mjModel.opt.timestep (quadruped_env.py:183)",
                "no wall-clock pacing (realtime_factor 0). The only sleep is while is_paused "
                "(quadruped_env.py:275-277). Clock is lockstep: mjData.time advances inside step "
                "(quadruped_env.py:281 and :298)",
                "reset is full: reset sets time and ctrl to 0, calls mj_resetDataKeyframe and then mj_step "
                "(quadruped_env.py:341-353 and :407)",
                "snapshot_restore is false: QuadrupedEnv defines reset (quadruped_env.py:319) and step "
                "(quadruped_env.py:261) and no get_state or set_state",
                "the reward is the constant 0 (quadruped_env.py:1147-1150)",
                "a random reset also draws the base pose (quadruped_env.py:362-383) and the ground tangential "
                "friction (quadruped_env.py:412-414) from numpy's global generator",
                "no physical quadruped is modelled or validated: F3 is not claimed",
                "this contract is the sim backend only. The fake backend is the separate F0 stand-in and was not "
                "compared with this simulator",
            ],
        },
    }
