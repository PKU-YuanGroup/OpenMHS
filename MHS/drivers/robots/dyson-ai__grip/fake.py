"""Fake backend of the Grip PickAndPlaceEnvironment driver: a pure-Python kinematic stand-in.

The upstream environment imports pybullet, NumPy, Open3D, OpenCV and the
repository's own modules (template_env.py:1-12, pick_and_place_env.py:1-18), and
package code never imports or runs the clone.  This module therefore implements
only the public surface of ``PickAndPlaceEnvironment`` that the driver calls:
``reset``, ``step`` and ``close`` (gate G7).  It is not the upstream simulator:
there is no pybullet, rigid-body dynamics, contact, gripper physics, camera
rendering or point-cloud pipeline.  The default ``camera_mode`` is ``on_shoulder``
(template_env.py:51), which registers ``shoulder_camera`` (template_env.py:127-128).
``init`` also registers ``plane`` and ``table`` (template_env.py:123-125).
``obs`` copies each entity's ``state`` and that camera's rgb, depth, seg and
pose (template_env.py:190-202).  ``tick`` is the driver's read, not an
observation key.
The fake serves rgb at the upstream uint8 shape ``(512, 512, 3)`` (camera.py:18-19
and :201).  Depth is float32 (camera.py:204-213) and seg is the raw mask with the
uint8 cast commented out (camera.py:215-216), so both are omitted: a receipt must
not carry those arrays.  The rgb bytes are a deterministic placeholder, not a
rendered picture.  Every number below is test data, not a device fact or a source,
and each is marked ``# placeholder``.
"""

import math
from collections.abc import Mapping

#: The seven joints of the Franka Panda arm (panda_robot.py:57-59).
JOINT_COUNT = 7                                                    # placeholder
#: Start joint angles of the stand-in, in radians.
START_JOINTS = [0.0] * JOINT_COUNT                                 # placeholder
#: Start gripper finger displacement, in metres. Both fingers share it.
START_GRIPPER = 0.04                                              # placeholder
#: Default Panda gripper joint names (panda_gripper.py:34).
GRIPPER_JOINTS = ("panda_finger_joint1", "panda_finger_joint2")
#: Lower and upper finger displacement limits of the stand-in, in metres.
GRIPPER_LOW = 0.0                                                 # placeholder
GRIPPER_HIGH = 0.04                                               # placeholder
#: Tray and object positions of the upstream pick-and-place scene
#: (pick_and_place_env.py:39-43, :55-60), repeated here as test data.
START_TRAY = [0.3, -0.7, 0.0]                                      # placeholder
START_OBJECT = [0.3, -0.7, 0.1]                                    # placeholder
#: Plane and table poses.  ``TemplateEnvironment.init`` registers both
#: (template_env.py:83-92, :123-125) and ``obs`` publishes ``entity.state()``
#: (template_env.py:190-191), which is ``{"pose": (position, quaternion)}``
#: (object.py:476-488).  The numbers are the constructor defaults
#: (object.py:39-40, template_env.py:45), repeated here as test data.
START_PLANE = [0.0, 0.0, -0.3]                                     # placeholder
START_TABLE = [0.0, 0.0, 0.0]                                      # placeholder
_IDENTITY = [0.0, 0.0, 0.0, 1.0]                                   # placeholder
#: Fraction of the joint error removed by one tick.
JOINT_GAIN = 0.25                                                 # placeholder
#: Upstream RGB frame (camera.py:18-19, :201): height 512, width 512, uint8 RGB.
RGB_SHAPE = (512, 512, 3)


def _values(value, count):
    """A finite list of ``count`` floats from a list, tuple or array-like."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise ValueError(f"expected {count} values, got {value!r}")
    out = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item):
            raise ValueError("action values must be finite numbers")
        out.append(float(item))
    return out


class _Rgb:
    """Compact uint8 frame.  The driver reads ``shape``, ``dtype``, ``size`` and ``tobytes``."""

    def __init__(self, shape):
        self.shape = tuple(int(item) for item in shape)
        self.dtype = "uint8"
        self.size = self.shape[0] * self.shape[1] * self.shape[2]
        self._data = bytearray(self.size)

    def tobytes(self, order="C"):
        if order != "C":
            raise ValueError("only C order is available")
        return bytes(self._data)

    def put(self, pixel):
        """One placeholder sample.  The rest of the frame stays zero."""
        self._data[0] = pixel


class FakePickAndPlaceEnvironment:
    """The public surface of ``PickAndPlaceEnvironment`` with a placeholder kinematic model."""

    def __init__(self, **options):
        from .sim import configuration
        config = configuration(options)
        self.seed = config["seed"]
        self.sim_steps = config["sim_steps"]
        self.time_step = config["time_step"]
        self._closed = False
        self._joints = list(START_JOINTS)                          # placeholder
        self._velocities = [0.0] * JOINT_COUNT                    # placeholder
        self._gripper = START_GRIPPER                             # placeholder
        self._tray = list(START_TRAY)                             # placeholder
        self._object = list(START_OBJECT)                         # placeholder
        self._rgb = _Rgb(RGB_SHAPE)
        self._tick = 0

    def reset(self):
        """Restore the placeholder start state and return the observation, as upstream reset does."""
        if self._closed:
            raise RuntimeError("the fake environment is closed")
        self._joints = list(START_JOINTS)                          # placeholder
        self._velocities = [0.0] * JOINT_COUNT                    # placeholder
        self._gripper = START_GRIPPER                             # placeholder
        self._tray = list(START_TRAY)                             # placeholder
        self._object = list(START_OBJECT)                         # placeholder
        self._tick = 0
        return self._observation()

    def step(self, action):
        """Apply the placeholder joint and gripper commands and return ``(obs, reward, done, info)``."""
        if self._closed:
            raise RuntimeError("the fake environment is closed")
        if action is None:
            action = {}
        if not isinstance(action, Mapping):
            raise TypeError("action must be a mapping")
        joint = action.get("joint_position_cmd")
        if joint is not None:
            targets = _values(joint, JOINT_COUNT)
            for index, target in enumerate(targets):
                delta = target - self._joints[index]
                self._joints[index] += JOINT_GAIN * delta          # placeholder
                self._velocities[index] = JOINT_GAIN * delta       # placeholder
        gripper = action.get("gripper_cmd")
        if gripper is not None:
            if isinstance(gripper, str):
                if gripper not in ("open", "close"):
                    raise ValueError("gripper_cmd string must be 'open' or 'close'")
                self._gripper = GRIPPER_HIGH if gripper == "open" else GRIPPER_LOW  # placeholder
            else:
                if isinstance(gripper, bool) or not isinstance(gripper, (int, float)) \
                        or not math.isfinite(gripper):
                    raise ValueError("gripper_cmd must be a finite number or 'open'/'close'")
                self._gripper = min(GRIPPER_HIGH, max(GRIPPER_LOW, self._gripper + float(gripper)))  # placeholder
        self._tick += 1
        return self._observation(), 0.0, False, {}

    def close(self):
        """Mark the stand-in closed; upstream Env.close is a no-op cleanup hook."""
        self._closed = True

    def _observation(self):
        """Entity state plus the upstream shoulder rgb frame (one placeholder pixel)."""
        self._rgb.put(self._tick % 256)                            # placeholder
        return {
            # template_env.py:123-125 and obs() at :190-191.  The entity pointer
            # (object.py:488) is not JSON and is omitted, as the driver does.
            "plane": {"pose": [list(START_PLANE), list(_IDENTITY)]},  # placeholder
            "robot": {
                "joint_names": ["panda_joint{}".format(index) for index in range(1, JOINT_COUNT + 1)],
                "positions": list(self._joints),
                "velocities": list(self._velocities),
                "efforts": [0.0] * JOINT_COUNT,                   # placeholder
                "ee_pose": [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]],  # placeholder
                # panda_robot.py:78-82 copies gripper.state() into gripper_state.
                # BulletRobot.state (bullet_robot.py:668-684) publishes these keys.
                # The entity pointer is omitted, as the driver does. Both finger
                # positions repeat the stand-in scalar.
                "gripper_state": {
                    "joint_names": list(GRIPPER_JOINTS),
                    "positions": [self._gripper, self._gripper],  # placeholder
                    "velocities": [0.0, 0.0],                    # placeholder
                    "efforts": [0.0, 0.0],                       # placeholder
                    "ee_pose": [[0.0, 0.0, 0.0], list(_IDENTITY)],  # placeholder
                },
            },
            "table": {"pose": [list(START_TABLE), list(_IDENTITY)]},  # placeholder
            "tray": {"pose": [list(self._tray), list(_IDENTITY)]},   # placeholder
            "object": {"pose": [list(self._object), list(_IDENTITY)]},  # placeholder
            # template_env.py:127-128 and :197-202.  depth (camera.py:204-213) and seg
            # (camera.py:215-216) are not uint8 frames and are omitted.
            "shoulder_camera": {
                "rgb": self._rgb,
                "pose": [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]],  # placeholder; camera.py:512-516
            },
        }
