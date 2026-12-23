"""A ROS 2 graph through ``mhs sim``, and the deployment file the gate and the endpoint accept.

No test starts a container, uses a network or needs ROS. Process starts go through ``mhs.simenv.start_process``.
The entry script is the exception: it is run with ``sh`` against stub ``ros2``, ``colcon`` and ``python3``
executables, because that is the script the container runs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from mhs.cli import main
from mhs.driver.behaviour import BehaviourRun, live_transport_warnings
from mhs.driver.check import CheckUsageError, Gate, _Context, _g1, _g4, run_check, run_check_isolated
from mhs.driver.ros_check import ros_traffic_gap
from mhs.driver.loader import driver_class
from mhs.schema import default_store
from mhs.sim_deployment import DeploymentUsage, _load_document, coverage_problems, require_pair, simulation_mapping
from mhs.sim_lock import check_record, deployment_file_digest, expand_ros_word, staleness
from mhs.simenv import (
    SimError,
    SimUsage,
    _acquire_build_lock,
    _release_build_lock,
    build,
    format_plan,
    plan,
    record,
    record_digest,
    ros_entry_script,
    ros_image_tag,
    ros_workspace_script,
    serve,
)
from tests.core.test_sim_lock import COMMIT, DIGEST, REPO
from tests.core.test_simenv import _Case, _Runner, _command, _envs, _has
from tests.timing import seconds

PILOT = REPO / "MHS" / "drivers" / "robots" / "robotis-git__turtlebot3_simulations"
THERMOSTAT = REPO / "MHS" / "sdk" / "examples" / "thermostat"
DEPLOYMENT_SCHEMA = "sim-deployment.schema.json"
LOCK_SCHEMA = "sim-lock.schema.json"
_LIVE = "not applicable on a live deployment"

_ROS = {
    "distro": "humble",
    "packages": ["turtlebot3_fake_node"],
    "processes": [[
        "ros2", "run", "turtlebot3_fake_node", "turtlebot3_fake_node",
        "--ros-args", "--params-file", "{src}/turtlebot3_fake_node/param/burger.yaml",
    ]],
    "rosbridge": {"port": 9090},
    "ready": {"topics": ["/odom"], "timeout_s": 30},
}


def _full_lock(ros: dict[str, Any] | None = None, **environment: Any) -> dict[str, Any]:
    body = {
        "openmhs": "0.9",
        "backend": "sim",
        "environment": {
            "platform": "linux/arm64",
            "base_image": "ros:humble-ros-base",
            "python": "3.10",
            "system_packages": ["ros-humble-nav-msgs"],
            "install": ["pip install websocket-client"],
            "constraints": ["websocket-client<2"],
            "resolved": ["websocket-client==1.8.0"],
            "ros": copy.deepcopy(ros if ros is not None else _ROS),
        },
        "upstream": {"commit": COMMIT},
        "gate": {"sdk_version": "0.9.0.dev0", "digest": "sha256:" + "c" * 64,
                 "evidence_state": "contract_checked", "warnings": []},
        "fake_gate_digest": DIGEST,
        "deployment_digest": "sha256:" + "d" * 64,
        "checked_at": "2026-11-17",
    }
    body["environment"].update(environment)
    return body


def _pilot_deployment() -> dict[str, Any]:
    return json.loads((PILOT / "sim.deployment.json").read_text(encoding="utf-8"))


def _write_json(path: Path, document: Any) -> None:
    path.write_text(json.dumps(document), encoding="utf-8")


def _executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _octal(word: str) -> str:
    """The octal body the entry script writes, one UTF-8 byte at a time."""
    return "".join(f"\\{byte:03o}" for byte in word.encode("utf-8"))


def _endpoint_argv(script: str) -> list[str]:
    """Decode the ``argv-endpoint`` file the ROS entry script writes."""
    words: list[str] = []
    for line in script.splitlines():
        if "argv-endpoint" not in line or not line.startswith("printf "):
            continue
        body = line.split("'")[3]
        raw = bytes(int(body[index + 1:index + 4], 8) for index in range(0, len(body), 4))
        words.append(raw.decode("utf-8"))
    return words


def _shell() -> str:
    """The container's shell is dash. Use it when this host has it; otherwise ``sh``."""
    return shutil.which("dash") or "sh"


class DeploymentSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = default_store()
        self.document = _pilot_deployment()

    def test_the_pilot_file_validates_and_the_mapping_drops_provenance(self) -> None:
        self.assertEqual(self.store.validate(self.document, DEPLOYMENT_SCHEMA), [])
        self.assertEqual(coverage_problems(self.document), [])
        mapping = simulation_mapping(self.document, "ws://127.0.0.1:9090")
        self.assertEqual(set(mapping), {"endpoint", "deployment_id", "fidelity", "estop_confirmation"})
        self.assertNotIn("provenance", mapping)
        self.assertEqual(mapping["deployment_id"], "turtlebot3-fake")
        self.assertEqual(mapping["fidelity"]["timestep_ms"], 10)

    def test_structural_refusals(self) -> None:
        cases = {
            "endpoint": {**self.document, "endpoint": "ws://127.0.0.1:9090"},
            "no deployment id": {key: value for key, value in self.document.items() if key != "deployment_id"},
            "bad id": {**self.document, "deployment_id": "/sim"},
            "empty gaps": self._fidelity(gaps=[]),
            "no provenance": {key: value for key, value in self.document.items() if key != "provenance"},
            "citation without a ref": self._cite("engine", {"source": "upstream_code"}),
            "operator citation without a reason": self._cite("engine", {"source": "operator_required"}),
        }
        for name, document in cases.items():
            self.assertNotEqual(self.store.validate(document, DEPLOYMENT_SCHEMA), [], name)

    def test_every_set_member_needs_a_citation_and_a_spare_citation_is_refused(self) -> None:
        missing = copy.deepcopy(self.document)
        del missing["provenance"]["thresholds"]["rest_x"]
        problems = coverage_problems(missing)
        self.assertTrue(any("rest_x" in item for item in problems), problems)
        spare = copy.deepcopy(self.document)
        spare["provenance"]["fidelity"]["authority"] = {
            "source": "operator_required", "reason": "the file does not set authority",
        }
        problems = coverage_problems(spare)
        self.assertTrue(any("authority" in item for item in problems), problems)
        bound = copy.deepcopy(self.document)
        bound["estop_confirmation"]["consecutive"] = 5
        problems = coverage_problems(bound)
        self.assertTrue(any("consecutive" in item for item in problems), problems)

    def _fidelity(self, **change: Any) -> dict[str, Any]:
        document = copy.deepcopy(self.document)
        document["fidelity"].update(change)
        return document

    def _cite(self, name: str, citation: dict[str, Any]) -> dict[str, Any]:
        document = copy.deepcopy(self.document)
        document["provenance"]["fidelity"][name] = citation
        return document


class DeploymentOptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.package = Path(self.tmp.name)
        _write_json(self.package / "sim.deployment.json", _pilot_deployment())

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_the_endpoint_reads_the_package_file(self) -> None:
        self.assertIsNone(require_pair(None, None, backend="fake", allow_remote=False))
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(None, None, backend="sim", allow_remote=True)
        self.assertIn("--allow-remote-sim needs --simulation-endpoint", str(caught.exception))
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(str(self.package), "", backend="sim", allow_remote=False)
        self.assertIn("non-empty", str(caught.exception))
        missing = self.package / "empty"
        missing.mkdir()
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(str(missing), "ws://127.0.0.1:9090", backend="sim", allow_remote=False)
        self.assertIn("sim.deployment.json", str(caught.exception))

    def test_backend_host_and_url(self) -> None:
        package = str(self.package)
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(package, "ws://127.0.0.1:9090", backend="fake", allow_remote=False)
        self.assertIn("--backend sim", str(caught.exception))
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(package, "ws://example.com:9090", backend="sim", allow_remote=False)
        self.assertIn("--allow-remote-sim", str(caught.exception))
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(package, "ws://example.com:9090", backend="sim", allow_remote=False, remote_option=False)
        self.assertIn("loopback-only", str(caught.exception))
        self.assertNotIn("--allow-remote-sim", str(caught.exception))
        with self.assertRaises(DeploymentUsage) as caught:
            require_pair(package, "ws://0.0.0.0:9090", backend="sim", allow_remote=False, remote_option=False)
        self.assertIn("loopback-only", str(caught.exception))
        remote = require_pair(package, "ws://example.com:9090", backend="sim", allow_remote=True)
        self.assertEqual(remote["endpoint"], "ws://example.com:9090")
        self.assertEqual(remote["deployment_id"], "turtlebot3-fake")
        for endpoint in ("ws://127.0.0.1:9090", "ws://localhost:9090", "ws://[::1]:9090"):
            mapping = require_pair(package, endpoint, backend="sim", allow_remote=False)
            self.assertEqual(mapping["endpoint"], endpoint)
        with self.assertRaises(DeploymentUsage):
            require_pair(package, "http://127.0.0.1:9090", backend="sim", allow_remote=False)


class RosRecordSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = default_store()

    def test_humble_and_jazzy_records_validate(self) -> None:
        self.assertEqual(self.store.validate(_full_lock(), LOCK_SCHEMA), [])
        self.assertEqual(check_record(_full_lock()), [])
        jazzy = _full_lock(base_image="ros:jazzy-ros-base", python="3.12",
                           ros={**_ROS, "distro": "jazzy"})
        self.assertEqual(self.store.validate(jazzy, LOCK_SCHEMA), [])
        self.assertEqual(check_record(jazzy), [])

    def test_schema_refusals(self) -> None:
        cases = [
            _full_lock(ros={**_ROS, "distro": "noetic"}),
            _full_lock(python="3.12"),
            _full_lock(base_image="python:3.10-slim-bookworm"),
            _full_lock(ros={**_ROS, "packages": []}),
            _full_lock(ros={**_ROS, "processes": []}),
            _full_lock(ros={**_ROS, "processes": [["ros2"] for _ in range(9)]}),
            _full_lock(ros={**_ROS, "processes": [["ros2"] * 33]}),
            _full_lock(ros={**_ROS, "rosbridge": {}}),
            _full_lock(ros={**_ROS, "rosbridge": {"port": 0}}),
            _full_lock(ros={**_ROS, "rosbridge": {"port": 65536}}),
            _full_lock(ros={**_ROS, "ready": {"topics": [], "timeout_s": 30}}),
            _full_lock(ros={**_ROS, "ready": {"topics": ["odom"], "timeout_s": 30}}),
            _full_lock(ros={**_ROS, "ready": {"topics": ["/odom"], "timeout_s": 0}}),
            _full_lock(ros={**_ROS, "ready": {"topics": ["/odom"], "timeout_s": 301}}),
            _full_lock(ros={**_ROS, "extra": True}),
            _full_lock(graphics="vulkan", base_image="python:3.10-slim-trixie"),
            _full_lock(display="xvfb"),
        ]
        for document in cases:
            self.assertNotEqual(self.store.validate(document, LOCK_SCHEMA), [], document["environment"])

    def test_checker_sentences_the_schema_does_not_state(self) -> None:
        noetic = _full_lock(ros={**_ROS, "distro": "noetic"})
        reasons = check_record(noetic)
        self.assertTrue(any("Noetic" in item and "Python 3.8" in item for item in reasons), reasons)
        accepted = _full_lock(ros={**_ROS, "processes": [["ros2", "run;rm"]]})
        self.assertEqual(check_record(accepted), [])
        self.assertEqual(self.store.validate(accepted, LOCK_SCHEMA), [])
        bare = _full_lock(ros={**_ROS, "processes": [["{src}"]]})
        reasons = check_record(bare)
        self.assertTrue(any("{src}" in item for item in reasons), reasons)
        other = _full_lock(ros={**_ROS, "processes": [["{home}/x"]]})
        reasons = check_record(other)
        self.assertTrue(any("substitution" in item for item in reasons), reasons)
        escape = _full_lock(ros={**_ROS, "processes": [["{src}/../secret"]]})
        reasons = check_record(escape)
        self.assertTrue(any("relative path" in item for item in reasons), reasons)
        apt = _full_lock(system_packages=["ros humble"])
        reasons = check_record(apt)
        self.assertTrue(any("apt" in item for item in reasons), reasons)
        self.assertEqual(expand_ros_word("{ws}/install/setup.bash"), "/env/ws/install/setup.bash")
        self.assertEqual(expand_ros_word("ros2"), "ros2")

    def test_the_schema_and_the_checker_agree(self) -> None:
        """One contract: every example the review named is accepted by both or refused by both."""
        long_ok = "a" * 512
        long_bad = "a" * 513
        accept = [
            ("if", _full_lock(ros={**_ROS, "processes": [["if"]]})),
            ("assignment", _full_lock(ros={**_ROS, "processes": [["FOO=bar"]]})),
            ("semicolon", _full_lock(ros={**_ROS, "processes": [["a;b"]]})),
            ("space", _full_lock(ros={**_ROS, "processes": [["a b"]]})),
            ("run;rm", _full_lock(ros={**_ROS, "processes": [["ros2", "run;rm"]]})),
            ("512", _full_lock(ros={**_ROS, "processes": [[long_ok]]})),
            ("substitution", _full_lock(ros={**_ROS, "processes": [["{src}/turtlebot3_fake_node/param/burger.yaml"]]})),
            ("ws substitution", _full_lock(ros={**_ROS, "processes": [["{ws}/install/setup.bash"]]})),
            ("port and timeout", _full_lock()),
            ("pip", _full_lock(install=["pip install websocket-client"])),
            ("two spaces", _full_lock(install=["pip  install numpy"])),
            ("leading space", _full_lock(install=[" pip install numpy"])),
            ("no deps", _full_lock(install=["pip install --no-deps numpy"])),
            ("editable", _full_lock(install=["pip install -e ."])),
            ("quoted pin", _full_lock(install=["pip install gym==0.23.1 pybullet==3.2.7 'numpy<2'"])),
            ("requirements file", _full_lock(install=["pip install -r requirements.txt"])),
            ("nested requirements", _full_lock(install=["pip install -r requirements/sim.txt"])),
            ("only binary", _full_lock(install=["pip install --only-binary=:all: numpy"])),
            ("editable equals", _full_lock(install=["pip install --editable=."])),
        ]
        refuse = [
            ("nul", _full_lock(ros={**_ROS, "processes": [["ros2\x00"]]})),
            ("513", _full_lock(ros={**_ROS, "processes": [[long_bad]]})),
            ("empty", _full_lock(ros={**_ROS, "processes": [[""]]})),
            ("parent", _full_lock(ros={**_ROS, "processes": [["{src}/../x"]]})),
            ("nested parent", _full_lock(ros={**_ROS, "processes": [["{src}/foo/../x"]]})),
            ("dot", _full_lock(ros={**_ROS, "processes": [["{src}/."]]})),
            ("bare src", _full_lock(ros={**_ROS, "processes": [["{src}"]]})),
            ("home", _full_lock(ros={**_ROS, "processes": [["{home}/x"]]})),
            ("apt help", _full_lock(system_packages=["--help"])),
            ("apt space", _full_lock(system_packages=["ros humble"])),
            ("port float", _full_lock(ros={**_ROS, "rosbridge": {"port": 9090.0}})),
            ("port bool", _full_lock(ros={**_ROS, "rosbridge": {"port": True}})),
            ("timeout float", _full_lock(ros={**_ROS, "ready": {"topics": ["/odom"], "timeout_s": 30.0}})),
            ("echo", _full_lock(install=["echo hello"])),
            ("url", _full_lock(install=["pip install https://example.invalid/pkg.whl"])),
            ("git", _full_lock(install=["pip install git+https://example.invalid/pkg.git"])),
            ("unclosed quote", _full_lock(install=["pip install 'numpy"])),
            ("index url", _full_lock(install=["pip install --index-url https://example.invalid/simple numpy"])),
            ("bogus option", _full_lock(install=["pip install --bogus numpy"])),
            ("missing requirement", _full_lock(install=["pip install -r"])),
            ("absolute requirement", _full_lock(install=["pip install -r /tmp/requirements.txt"])),
            ("absolute requirement equals", _full_lock(install=["pip install --requirement=/tmp/requirements.txt"])),
            ("parent requirement", _full_lock(install=["pip install -r ../outside.txt"])),
            ("home requirement", _full_lock(install=["pip install ~/pkg"])),
        ]
        for name, document in accept:
            schema = self.store.validate(document, LOCK_SCHEMA)
            checker = check_record(document)
            self.assertEqual(schema, [], name)
            self.assertEqual(checker, [], name)
        for name, document in refuse:
            schema = self.store.validate(document, LOCK_SCHEMA)
            checker = check_record(document)
            self.assertNotEqual(schema, [], name)
            self.assertNotEqual(checker, [], name)
        blank_gap = _pilot_deployment()
        blank_gap["fidelity"]["gaps"] = [" "]
        blank_engine = _pilot_deployment()
        blank_engine["fidelity"]["engine"] = " "
        f3 = _pilot_deployment()
        f3["fidelity"]["fidelity_level"] = "F3"
        for name, document in (("blank gap", blank_gap), ("blank engine", blank_engine), ("f3", f3)):
            schema = self.store.validate(document, DEPLOYMENT_SCHEMA)
            checker = coverage_problems(document)
            self.assertNotEqual(schema, [], name)
            self.assertNotEqual(checker, [], name)
        self.assertEqual(self.store.validate(_pilot_deployment(), DEPLOYMENT_SCHEMA), [])
        self.assertEqual(coverage_problems(_pilot_deployment()), [])
        removed = _full_lock()
        del removed["deployment_digest"]
        self.assertNotEqual(self.store.validate(removed, LOCK_SCHEMA), [])
        self.assertTrue(any("deployment_digest" in item for item in check_record(removed)))

    def test_one_pip_list_has_one_verdict_from_the_schema_and_the_checker(self) -> None:
        cases = (
            ("pip install -r x", True),
            ("pip install -r /abs", False),
            ("pip install --requirement=../in.txt", False),
            ("pip install --requirement x", True),
            ("pip install -rfile", False),
            ("pip install -e .", True),
            ("pip install ~/pkg", False),
            ("pip install foo/../bar", False),
            ("pip install --only-binary=:all:", True),
            # "=" starts an option's value only after an option name: a directory may be called "vendor=".
            ("pip install -r 'vendor=../requirements.txt'", True),
            ("pip install -r vendor=/requirements.txt", True),
            ("pip install --requirement='../in.txt'", False),
            ("pip install --constraint=/abs.txt", False),
        )
        for command, accepted in cases:
            document = _full_lock(install=[command])
            schema = self.store.validate(document, LOCK_SCHEMA)
            checker = check_record(document)
            self.assertEqual(schema == [], checker == [], (command, schema, checker))
            self.assertEqual(schema == [], accepted, (command, schema, checker))


class RosPlanTests(_Case):
    def _planned(self, **environment: Any) -> dict[str, Any]:
        lock = self._lock(
            base_image="ros:humble-ros-base",
            system_packages=["ros-humble-nav-msgs"],
            install=["pip install websocket-client"],
            constraints=[],
            ros=copy.deepcopy(_ROS),
            **environment,
        )
        # A completed ROS record is invalid without the digest of the deployment the gate ran.
        lock["deployment_digest"] = "sha256:" + "d" * 64
        return plan(self.pkg, lock, home=self.home)

    def test_record_memory_limits_the_ros_gate_and_endpoint(self) -> None:
        default = self._planned()
        self.assertNotIn("--memory", default["gate"]["argv"])
        self.assertTrue(_has(default["serve"]["argv"], "--memory", "2500m"))
        planned = self._planned(resources={"memory_mb": 8192})
        for step in ("gate", "serve"):
            argv = planned[step]["argv"]
            self.assertEqual(argv.count("--memory"), 1)
            self.assertTrue(_has(argv, "--memory", "8192m"))
        self.assertNotIn("--memory", planned["workspace"]["argv"])
        self.assertNotIn("--memory", planned["install"]["argv"])

    def test_a_writable_environment_keeps_a_ros_record_source_read_only(self) -> None:
        # colcon builds the workspace into /env/ws; the export at /src stays read-only whatever writable_env says.
        planned = self._planned(source_on_path=True, writable_env=True)
        for name in ("gate", "serve"):
            argv = [str(item) for item in planned[name]["argv"]]
            volumes = [argv[i + 1] for i, item in enumerate(argv[:-1]) if item in ("-v", "--volume")]
            found = [item for item in volumes if item.split(":")[1:2] == ["/src"]]
            self.assertEqual(found, [f"{planned['paths']['src']}:/src:ro"], name)

    def test_the_image_the_three_steps_and_the_entry_script(self) -> None:
        planned = self._planned()
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("FROM ros:humble-ros-base", dockerfile)
        for name in ("ros-humble-nav-msgs", "ros-humble-rosbridge-suite", "python3-venv", "python3-pip",
                     "python3-colcon-common-extensions"):
            self.assertIn(name, dockerfile)
        self.assertNotIn("pip install uv", dockerfile)
        self.assertNotIn("MUJOCO_GL", dockerfile)
        tag = planned["image"]["tag"]
        self.assertTrue(tag.startswith("openmhs-sim:ros-humble-linux-arm64-"), tag)
        self.assertEqual(len(tag.rsplit("-", 1)[-1]), 12)
        self.assertNotIn("amd64", tag)
        self.assertEqual(tag, ros_image_tag("humble", dockerfile, "linux/arm64"))
        other = self._planned(platform="linux/amd64")
        self.assertIn("linux-amd64", other["image"]["tag"])
        self.assertNotEqual(other["image"]["tag"], tag)
        workspace, install, gate, served = (
            planned["workspace"]["argv"], planned["install"]["argv"],
            planned["gate"]["argv"], planned["serve"]["argv"],
        )
        self.assertTrue(_has(workspace, "--network", "none"))
        self.assertFalse(_has(workspace, "--read-only"))
        self.assertEqual(_command(workspace), ["sh", "/mhs-ros-workspace.sh"])
        self.assertFalse(_has(install, "--network", "none"))
        self.assertIn("python3 -m venv --system-site-packages /env/venv", planned["install"]["script"])
        self.assertIn("/env/venv/bin/python -m pip install -c /constraints.txt websocket-client",
                      planned["install"]["script"])
        self.assertNotIn("uv ", planned["install"]["script"])
        for argv in (gate, served):
            self.assertTrue(_has(argv, "--network", "none"))
            self.assertTrue(_has(argv, "--read-only"))
            self.assertIn("--init", argv)
            self.assertIn("--tmpfs", argv)
            self.assertIn("HOME=/tmp", _envs(argv))
            self.assertIn("ROS_LOCALHOST_ONLY=1", _envs(argv))
            self.assertIn("ROS_LOG_DIR=/tmp/roslog", _envs(argv))
            self.assertNotIn("--publish", argv)
            self.assertNotIn("-p", argv)
            self.assertNotIn("--allow-hardware", argv)
        self.assertNotIn("ROS_LOCALHOST_ONLY=1", _envs(workspace))
        self.assertEqual(_command(gate), ["sh", "/mhs-ros-gate.sh"])
        self.assertEqual(_command(served), ["sh", "/mhs-ros-serve.sh"])
        self.assertIn("-i", served)
        script = planned["ros"]["gate_script"]
        self.assertIn(". /opt/ros/humble/setup.sh", script)
        self.assertIn(". /env/ws/setup.sh", script)
        burger = "/src/turtlebot3_fake_node/param/burger.yaml"
        self.assertIn(_octal(burger), script)
        self.assertNotIn(burger, script)
        self.assertNotIn("{src}", script)
        for word in ("address:=127.0.0.1", "port:=9090", "ws://127.0.0.1:9090", "mhs.driver"):
            self.assertIn(_octal(word), script)
            self.assertNotIn(word, script)
        self.assertIn("ros2 topic list", script)
        self.assertIn("mhs sim: ROS graph was not ready within 30s", script)
        self.assertIn("exit 3", script)
        self.assertIn("exec 3>&1", script)
        self.assertIn("exec 1>&2", script)
        self.assertIn('wait "$child" || return $?', script)
        starting = next(line for line in script.splitlines() if "starting the ROS graph" in line)
        self.assertNotIn(">&2", starting)
        self.assertNotIn("--simulation-deployment", script)
        self.assertNotIn(_octal("--simulation-deployment"), script)
        snapshot = planned["ros"]["deployment_input"]
        mounted = f"{snapshot}:{self.pkg.resolve() / 'sim.deployment.json'}:ro"
        self.assertIn(mounted, gate)
        self.assertIn(mounted, served)
        serve_script = planned["ros"]["serve_script"]
        self.assertIn("mhs sim: starting the ROS graph", serve_script)
        for word in ("serve", "--stdio", "--simulation-endpoint"):
            self.assertIn(_octal(word), serve_script)
            self.assertNotIn(word, serve_script)
        workspace_script = planned["workspace"]["script"]
        self.assertIn("colcon build", workspace_script)
        self.assertIn("--merge-install", workspace_script)
        self.assertIn("--packages-up-to", workspace_script)
        self.assertIn("turtlebot3_fake_node", workspace_script)
        self.assertIn("/opt/ros/humble/setup.sh", workspace_script)
        self.assertNotIn("/env/ws/setup.sh", workspace_script)
        text = format_plan(planned)
        self.assertIn("# workspace script", text)
        self.assertIn("# gate script", text)
        self.assertIn(_octal("address:=127.0.0.1"), text)
        self.assertNotIn("address:=127.0.0.1", text)
        plain = self._plan()
        self.assertNotIn("ros", plain)
        self.assertNotIn("workspace", plain)
        self.assertNotIn("linux-arm64", plain["image"]["tag"])
        self.assertNotIn("linux-amd64", plain["image"]["tag"])
        self.assertNotIn("FROM ros:", format_plan(plain))
        self.assertNotIn("# workspace script", format_plan(plain))

    def test_a_plan_names_the_digest_and_writes_nothing(self) -> None:
        first = self._planned()
        second = self._planned()
        left = first["ros"]["deployment_input"]
        right = second["ros"]["deployment_input"]
        digest = "d" * 64
        self.assertEqual(left, right)
        self.assertEqual(Path(left).name, f"{digest}.json")
        self.assertEqual(Path(left).parent.name, "inputs")
        self.assertEqual(first["deployment_digest"], "sha256:" + digest)
        self.assertEqual(first["ros"]["serve_script_path"], second["ros"]["serve_script_path"])
        self.assertTrue(first["ros"]["serve_script_path"].endswith(".sh"))
        self.assertEqual(Path(first["ros"]["serve_script_path"]).parent.name, "inputs")
        self.assertTrue(str(first["ros"]["gate_script_path"]).endswith(f"{first['slug']}.ros-gate.sh"))
        self.assertNotIn("/inputs/", str(first["ros"]["gate_script_path"]))
        self.assertFalse(Path(left).exists())
        self.assertFalse((self.home / "build").exists())
        lock = self._lock(
            base_image="ros:humble-ros-base",
            system_packages=["ros-humble-nav-msgs"],
            install=["pip install websocket-client"],
            constraints=[],
            ros=copy.deepcopy(_ROS),
        )
        lock["deployment_digest"] = "sha256:" + digest
        mcp = plan(self.pkg, lock, home=self.home, mode="mcp")
        self.assertNotEqual(mcp["ros"]["serve_script_path"], first["ros"]["serve_script_path"])
        self.assertEqual(mcp["ros"]["deployment_input"], left)
        limits = self.home / "site-limits.json"
        limited = plan(self.pkg, lock, home=self.home, site_limits=limits)
        self.assertNotEqual(limited["ros"]["serve_script_path"], first["ros"]["serve_script_path"])
        self.assertEqual(limited["ros"]["deployment_input"], left)
        self.assertFalse((self.home / "build").exists())

    def _ros_plan(self, **kwargs: Any) -> dict[str, Any]:
        lock = self._lock(
            base_image="ros:humble-ros-base",
            system_packages=["ros-humble-nav-msgs"],
            install=["pip install websocket-client"],
            constraints=[],
            ros=copy.deepcopy(_ROS),
        )
        lock["deployment_digest"] = "sha256:" + "d" * 64
        return plan(self.pkg, lock, home=self.home, **kwargs)

    def test_artifacts_is_in_the_serve_script_only_when_requested(self) -> None:
        # The tail is the in-container argv, written out so a change of every plan cannot compare equal.
        package = str(self.pkg.resolve())
        for mode in ("stdio", "mcp"):
            flag = "--mcp" if mode == "mcp" else "--stdio"
            tail = [
                "/env/venv/bin/python", "-m", "mhs", "serve", package, "--backend", "sim", flag,
                "--state-dir", "/state", "--simulation-endpoint", "ws://127.0.0.1:9090",
            ]
            with self.subTest(mode=mode, artifacts=False):
                omitted = self._ros_plan(mode=mode)
                same = self._ros_plan(mode=mode, artifacts=False)
                self.assertEqual(_endpoint_argv(omitted["ros"]["serve_script"]), tail)
                self.assertEqual(_endpoint_argv(same["ros"]["serve_script"]), tail)
                self.assertNotIn("--artifacts", format_plan(omitted))
                self.assertNotIn(_octal("--artifacts"), omitted["ros"]["serve_script"])
            with self.subTest(mode=mode, artifacts=True):
                given = self._ros_plan(mode=mode, artifacts=True)
                self.assertEqual(_endpoint_argv(given["ros"]["serve_script"]), [*tail, "--artifacts"])
        limits = self.home / "site-limits.json"
        for mode in ("stdio", "mcp"):
            for site in (None, limits):
                with self.subTest(mode=mode, site=site is not None):
                    baseline = self._ros_plan(mode=mode, site_limits=site)
                    given = self._ros_plan(mode=mode, site_limits=site, artifacts=True)
                    flag = "--mcp" if mode == "mcp" else "--stdio"
                    endpoint = _endpoint_argv(given["ros"]["serve_script"])
                    self.assertEqual(
                        endpoint,
                        [*_endpoint_argv(baseline["ros"]["serve_script"]), "--artifacts"],
                    )
                    self.assertEqual(endpoint.count("--artifacts"), 1)
                    self.assertEqual(endpoint[-1], "--artifacts")
                    self.assertEqual(given["ros"]["serve_script"].count(_octal("--artifacts")), 1)
                    self.assertNotIn("--artifacts", given["ros"]["serve_script"])
                    self.assertNotIn(_octal("--artifacts"), given["ros"]["gate_script"])
                    self.assertNotIn("--artifacts", _endpoint_argv(given["ros"]["gate_script"]))
                    self.assertLess(endpoint.index(flag), endpoint.index("--artifacts"))
                    if site is not None:
                        self.assertLess(endpoint.index("--site-limits"), endpoint.index("--artifacts"))
                    else:
                        self.assertNotIn("--site-limits", endpoint)
                    self.assertNotEqual(given["ros"]["serve_script_path"], baseline["ros"]["serve_script_path"])
                    self.assertEqual(given["ros"]["gate_script"], baseline["ros"]["gate_script"])
                    self.assertEqual(given["ros"]["gate_script_path"], baseline["ros"]["gate_script_path"])
                    self.assertEqual(given["ros"]["deployment_input"], baseline["ros"]["deployment_input"])
                    self.assertEqual(given["gate"]["argv"], baseline["gate"]["argv"])
                    self.assertEqual(given["install"]["argv"], baseline["install"]["argv"])
                    self.assertEqual(given["workspace"]["argv"], baseline["workspace"]["argv"])
                    self.assertEqual(given["record_digest"], baseline["record_digest"])
                    self.assertEqual(_command(given["serve"]["argv"]), ["sh", "/mhs-ros-serve.sh"])
                    self.assertNotIn("--artifacts", given["serve"]["argv"])
                    self.assertNotIn("--artifacts", format_plan(given))
                    self.assertIn(_octal("--artifacts"), format_plan(given))
        for name in ("TMPDIR", "TEMP", "TMP"):
            message = (
                f"--artifacts is refused for a record that sets {name}: "
                "the store must stay on the serve container's /tmp"
            )
            for value in ("/state", "", "anywhere"):
                for mode in ("stdio", "mcp"):
                    with self.subTest(name=name, value=value, mode=mode):
                        lock = self._lock(
                            base_image="ros:humble-ros-base",
                            system_packages=["ros-humble-nav-msgs"],
                            install=["pip install websocket-client"],
                            constraints=[],
                            ros=copy.deepcopy(_ROS),
                            run_env={name: value},
                        )
                        lock["deployment_digest"] = "sha256:" + "d" * 64
                        omitted = plan(self.pkg, lock, home=self.home, mode=mode)
                        self.assertNotIn("--artifacts", _endpoint_argv(omitted["ros"]["serve_script"]))
                        with self.assertRaises(SimUsage) as caught:
                            plan(self.pkg, lock, home=self.home, mode=mode, artifacts=True)
                        self.assertEqual(str(caught.exception), message)
                        self._write(lock)
                        with patch("mhs.simenv.staleness", side_effect=AssertionError("staleness")), \
                             patch("mhs.simenv._deployment_binding",
                                   side_effect=AssertionError("deployment")), \
                             patch("mhs.simenv._built_for_serve", side_effect=AssertionError("build")), \
                             patch("mhs.simenv.start_process", side_effect=AssertionError("process")):
                            with self.assertRaises(SimUsage) as served:
                                serve(self.pkg, home=self.home, mode=mode, artifacts=True)
                        self.assertEqual(str(served.exception), message)
                        self.assertFalse((self.home / "build").exists())
                        self.assertFalse((self.home / "state").exists())
                        with self.assertRaises(SimError):
                            serve(self.pkg, home=self.home, mode=mode)
        # Checked-in plan of one fixture. Nothing here runs git or reads another commit.
        fixture = {
            "openmhs": "0.9",
            "backend": "sim",
            "environment": {
                "platform": "linux/arm64",
                "base_image": "ros:humble-ros-base",
                "python": "3.10",
                "system_packages": ["ros-humble-nav-msgs"],
                "install": ["pip install websocket-client"],
                "constraints": ["websocket-client<2"],
                "resolved": ["websocket-client==1.8.0"],
                "ros": {
                    "distro": "humble",
                    "packages": ["turtlebot3_fake_node"],
                    "processes": [[
                        "ros2", "run", "turtlebot3_fake_node", "turtlebot3_fake_node",
                        "--ros-args", "--params-file", "{src}/turtlebot3_fake_node/param/burger.yaml",
                    ]],
                    "rosbridge": {"port": 9090},
                    "ready": {"topics": ["/odom"], "timeout_s": 30},
                },
            },
            "upstream": {"commit": "a" * 40},
            "gate": {
                "sdk_version": "0.9.0.dev0",
                "digest": "sha256:" + "c" * 64,
                "evidence_state": "contract_checked",
                "warnings": [],
            },
            "fake_gate_digest": "sha256:" + "b" * 64,
            "deployment_digest": "sha256:" + "d" * 64,
            "checked_at": "2026-11-17",
        }
        bare = plan(self.pkg, fixture, home=self.home, mode="stdio")
        self.assertEqual(
            bare["record_digest"],
            "sha256:4c23034ec3924f65b0bd6f92f51606be6af627dc04f26e13f5f07e68f39d412e",
        )
        package = str(self.pkg.resolve())
        tail = [
            "/env/venv/bin/python", "-m", "mhs", "serve", package, "--backend", "sim", "--stdio",
            "--state-dir", "/state", "--simulation-endpoint", "ws://127.0.0.1:9090",
        ]
        for name in ("TMPDIR", "TEMP", "TMP"):
            with self.subTest(variable=name):
                recorded = copy.deepcopy(fixture)
                recorded["environment"]["run_env"] = {name: "/state"}
                omitted = plan(self.pkg, recorded, home=self.home, mode="stdio")
                endpoint = _endpoint_argv(omitted["ros"]["serve_script"])
                self.assertEqual(endpoint, tail)
                self.assertNotIn("--artifacts", endpoint)
                self.assertEqual(_envs(omitted["serve"]["argv"]).count(f"{name}=/state"), 1)

    def test_a_companions_root_is_passed_to_the_gate_only(self) -> None:
        plain = self._planned()
        self.assertNotIn("--companions-root", plain["ros"]["gate_script"])
        self.assertNotIn(_octal("--companions-root"), plain["ros"]["gate_script"])
        root = self.home / "companions"
        lock = self._lock(
            base_image="ros:humble-ros-base",
            system_packages=["ros-humble-nav-msgs"],
            install=["pip install websocket-client"],
            constraints=[],
            ros=copy.deepcopy(_ROS),
        )
        lock["deployment_digest"] = "sha256:" + "d" * 64
        given = plan(self.pkg, lock, home=self.home, companions_root=root)
        self.assertIn(_octal("--companions-root"), given["ros"]["gate_script"])
        self.assertIn(_octal(str(root.resolve())), given["ros"]["gate_script"])
        self.assertNotIn(_octal("--companions-root"), given["ros"]["serve_script"])
        self.assertFalse(root.exists())

    def test_a_draft_plans_and_a_partial_record_does_not(self) -> None:
        draft = _full_lock()
        for key in ("gate", "fake_gate_digest", "checked_at"):
            del draft[key]
        del draft["environment"]["resolved"]
        planned = plan(self.pkg, draft, home=self.home)
        self.assertIn("ros", planned)
        mixed = copy.deepcopy(draft)
        mixed["gate"] = _full_lock()["gate"]
        with self.assertRaises(SimUsage) as caught:
            plan(self.pkg, mixed, home=self.home)
        self.assertIn("neither a record nor a draft", str(caught.exception))

    def test_the_pilot_draft_plans(self) -> None:
        draft = json.loads((PILOT / "sim.lock.draft.json").read_text(encoding="utf-8"))
        planned = plan(PILOT, draft, home=self.home)
        self.assertEqual(planned["image"]["dockerfile"].splitlines()[0], "FROM ros:humble-ros-base")
        burger = "/src/turtlebot3_fake_node/param/burger.yaml"
        self.assertIn(_octal(burger), planned["ros"]["gate_script"])
        self.assertNotIn(burger, planned["ros"]["gate_script"])
        self.assertTrue(_has(planned["workspace"]["argv"], "--network", "none"))
        self.assertTrue(_has(planned["gate"]["argv"], "--network", "none"))
        self.assertTrue(_has(planned["serve"]["argv"], "--network", "none"))
        self.assertFalse(self.home.joinpath("build").exists())


class EntryScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.logs = self.root / "logs"
        self.setup = self.root / "ros-setup.sh"
        self.workspace = self.root / "ws-setup.sh"
        _executable(self.setup, ":\n")
        _executable(self.workspace, ":\n")
        self.ran = self.root / "ran"
        _executable(self.ran, "#!/bin/sh\nprintf '%s\\n' protocol-ok\n")
        self.colcon_args = self.root / "colcon-args"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _stubs(self, *, python_status: int, topics: str, topic_exit: int = 0,
               topic_sleep: float = 0, leak: bool = False, die: bool = False,
               python_body: str | None = None) -> dict[str, str]:
        _executable(self.bin / "python3", python_body or f"#!/bin/sh\nexit {python_status}\n")
        _executable(self.bin / "python", "#!/bin/sh\nexit 0\n")
        # The starter's child is not the entry script. Stay alive until that script's pid exits.
        # exec of the endpoint keeps the pid, so this also covers the protocol command.
        pidfile = shlex.quote(str(self.logs / "entry.pid"))
        stay = (f"parent=$(cat {pidfile})\n"
                "while kill -0 \"$parent\" 2>/dev/null; do\n"
                "  sleep 0.1\n"
                "done\n"
                "exit 0\n")
        if die:
            body = "printf '%s\\n' dead-process\nexit 0\n"
        else:
            body = ("echo leak >&3 || true\n" if leak else "") + stay
        _executable(self.bin / "ros2",
                    "#!/bin/sh\n"
                    "if [ \"$1\" = topic ]; then\n"
                    f"  printf '%s\\n' {topics!r}\n"
                    f"  sleep {topic_sleep}\n"
                    f"  exit {topic_exit}\n"
                    "fi\n"
                    f"{body}")
        _executable(self.bin / "colcon", "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$COLCON_ARGS\"\nexit 0\n")
        env = dict(os.environ)
        env["PATH"] = str(self.bin) + os.pathsep + env.get("PATH", "")
        env["COLCON_ARGS"] = str(self.colcon_args)
        return env

    def _entry(self, timeout_s: int = 30) -> Path:
        text = ros_entry_script(
            "humble", [["ros2", "run", "turtlebot3_fake_node", "turtlebot3_fake_node"]],
            port=9090, topics=["/odom"], timeout_s=timeout_s, command=[str(self.ran)],
            ros_setup=str(self.setup), ws_setup=str(self.workspace), log_dir=str(self.logs),
            python=str(self.bin / "python3"),
        )
        path = self.root / "entry.sh"
        path.write_text(text, encoding="utf-8")
        return path

    def _run(self, path: Path, env: dict[str, str], timeout: float | None = None) -> subprocess.CompletedProcess[str]:
        if timeout is None:
            timeout = seconds()
        return subprocess.run([_shell(), str(path)], capture_output=True, text=True, env=env,
                              check=False, timeout=timeout)

    def test_ready_path_keeps_descriptor_1_for_the_endpoint(self) -> None:
        env = self._stubs(python_status=0, topics="/odom")
        done = self._run(self._entry(), env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "protocol-ok\n")
        self.assertNotIn("starting the ROS graph", done.stdout)
        self.assertIn("starting the ROS graph", done.stderr)
        self.assertNotIn("protocol-ok", done.stderr)

    def test_a_timeout_exits_3_and_writes_nothing_on_descriptor_1(self) -> None:
        env = self._stubs(python_status=1, topics="")
        done = self._run(self._entry(1), env)
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertIn("not ready within 1s", done.stderr)
        self.assertIn("starting the ROS graph", done.stderr)

    def test_a_topic_probe_past_the_deadline_exits_3(self) -> None:
        env = self._stubs(python_status=0, topics="/odom", topic_sleep=5)
        started = time.monotonic()
        done = self._run(self._entry(1), env, timeout=seconds())
        elapsed = time.monotonic() - started
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertIn("not ready within 1s", done.stderr)
        self.assertLess(elapsed, 3, done.stderr)

    def test_a_process_that_exits_before_readiness_fails_with_the_log_tail(self) -> None:
        env = self._stubs(python_status=0, topics="/odom", die=True)
        started = time.monotonic()
        done = self._run(self._entry(30), env)
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertIn("a ROS process exited before the graph was ready", done.stderr)
        self.assertIn("dead-process", done.stderr)
        self.assertLess(time.monotonic() - started, 3, done.stderr)

    def test_a_topic_list_that_omits_the_required_topic_is_not_ready(self) -> None:
        env = self._stubs(python_status=0, topics="/clock")
        done = self._run(self._entry(1), env)
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertIn("not ready within 1s", done.stderr)

    def test_a_probe_that_ignores_term_cannot_outlive_the_deadline(self) -> None:
        # The entry script execs this file as python3. A shebang of `env python3` would find this
        # same file on PATH. The real interpreter ignores TERM; KILL is what has to reap it.
        real = shlex.quote(sys.executable)
        body = ("#!/bin/sh\n"
                f"exec {real} -c 'import signal, time\n"
                "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "while True:\n"
                "    time.sleep(0.05)'\n")
        env = self._stubs(python_status=0, topics="/odom", python_body=body)
        started = time.monotonic()
        done = self._run(self._entry(1), env, timeout=seconds())
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertLess(time.monotonic() - started, 5, done.stderr)

    def test_setup_files_cannot_write_the_protocol_descriptor(self) -> None:
        # Descriptor 3 is closed before the source. Descriptor 4 still holds that pipe, so each source
        # line closes it for the file and for a child the file starts.
        body = "echo leak >&3 || true\necho leak >&4 || true\nsh -c 'echo leak >&4' || true\n"
        _executable(self.setup, body)
        _executable(self.workspace, body)
        env = self._stubs(python_status=0, topics="/odom")
        path = self._entry()
        script = path.read_text(encoding="utf-8")
        setup_at = script.index(". " + shlex.quote(str(self.setup)))
        self.assertIn("exec 3>&-", script[:setup_at])
        for quoted in (shlex.quote(str(self.setup)), shlex.quote(str(self.workspace))):
            line = next(item for item in script.splitlines() if item.startswith(". " + quoted))
            self.assertTrue(line.endswith(" 4>&-"), line)
        done = self._run(path, env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("leak", done.stdout)
        self.assertEqual(done.stdout, "protocol-ok\n")

    def test_a_topic_list_that_exits_nonzero_is_not_ready(self) -> None:
        env = self._stubs(python_status=0, topics="/odom", topic_exit=2)
        done = self._run(self._entry(1), env)
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertIn("not ready within 1s", done.stderr)
        script = (self.root / "entry.sh").read_text(encoding="utf-8")
        self.assertIn('wait "$child" || return $?', script)

    def test_children_close_the_saved_descriptor(self) -> None:
        env = self._stubs(python_status=0, topics="/odom", leak=True)
        done = self._run(self._entry(), env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "protocol-ok\n")
        self.assertNotIn("leak", done.stdout)

    def test_a_shell_word_is_one_exec_argument(self) -> None:
        recorded = self.root / "argv.txt"
        program = self.bin / "if"
        pidfile = shlex.quote(str(self.logs / "entry.pid"))
        _executable(program, "#!/bin/sh\nprintf '%s\\n' \"$0\" \"$@\" > \"$RECORD\"\n"
                    f"parent=$(cat {pidfile})\n"
                    "while kill -0 \"$parent\" 2>/dev/null; do sleep 0.1; done\nexit 0\n")
        env = self._stubs(python_status=0, topics="/odom")
        env["RECORD"] = str(recorded)
        text = ros_entry_script(
            "humble", [[str(program), "FOO=bar", "a;b"]],
            port=9090, topics=["/odom"], timeout_s=30, command=[str(self.ran)],
            ros_setup=str(self.setup), ws_setup=str(self.workspace), log_dir=str(self.logs),
            python=str(self.bin / "python3"),
        )
        path = self.root / "literal.sh"
        path.write_text(text, encoding="utf-8")
        self.assertNotIn("FOO=bar", text)
        self.assertNotIn("a;b", text)
        self.assertIn(_octal("FOO=bar"), text)
        self.assertIn(_octal("a;b"), text)
        done = self._run(path, env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(recorded.read_text(encoding="utf-8").splitlines(), [str(program), "FOO=bar", "a;b"])

    def test_argv_words_keep_every_utf8_byte(self) -> None:
        recorded = self.root / "hex.txt"
        program = self.bin / "show"
        pidfile = shlex.quote(str(self.logs / "entry.pid"))
        _executable(program, "#!/bin/sh\n"
                    "{\n"
                    "  printf '%s\\n' \"$0\"\n"
                    "  for arg in \"$@\"; do\n"
                    "    printf '%s' \"$arg\" | od -An -tx1 | tr -d ' \\n' | tr 'A-F' 'a-f'\n"
                    "    printf '\\n'\n"
                    "  done\n"
                    "} > \"$RECORD\"\n"
                    f"parent=$(cat {pidfile})\n"
                    "while kill -0 \"$parent\" 2>/dev/null; do sleep 0.1; done\n"
                    "exit 0\n")
        newline = "line1\nline2"
        word = "caf\u00e9"
        checkout = "/tmp/caf\u00e9/checkout"
        env = self._stubs(python_status=0, topics="/odom")
        env["RECORD"] = str(recorded)
        text = ros_entry_script(
            "humble", [[str(program), newline, word, checkout]],
            port=9090, topics=["/odom"], timeout_s=30, command=[str(self.ran)],
            ros_setup=str(self.setup), ws_setup=str(self.workspace), log_dir=str(self.logs),
            python=str(self.bin / "python3"),
        )
        path = self.root / "bytes.sh"
        path.write_text(text, encoding="utf-8")
        self.assertNotIn(newline, text)
        self.assertNotIn(word, text)
        self.assertNotIn(checkout, text)
        for item in (newline, word, checkout):
            self.assertIn(_octal(item), text)
        done = self._run(path, env)
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = recorded.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], str(program))
        self.assertEqual(lines[1:], [item.encode("utf-8").hex() for item in (newline, word, checkout)])

    def test_the_workspace_script_execs_colcon(self) -> None:
        env = self._stubs(python_status=0, topics="/odom")
        text = ros_workspace_script("humble", ["turtlebot3_fake_node"], ros_setup=str(self.setup))
        path = self.root / "workspace.sh"
        path.write_text(text, encoding="utf-8")
        done = self._run(path, env)
        self.assertEqual(done.returncode, 0, done.stderr)
        recorded = self.colcon_args.read_text(encoding="utf-8").splitlines()
        self.assertEqual(recorded[:3], ["build", "--merge-install", "--base-paths"])
        self.assertIn("--packages-up-to", recorded)
        self.assertIn("turtlebot3_fake_node", recorded)
        self.assertEqual(done.stdout, "")


def _mounted_snapshot(argv: list[str], package_file: Path) -> Path:
    """The host path mounted over ``package_file``."""
    suffix = f":{package_file.resolve()}:ro"
    matches = [Path(item[: -len(suffix)]) for item in argv if str(item).endswith(suffix)]
    if len(matches) != 1:
        raise AssertionError(f"snapshot mount not found in {argv}")
    return matches[0]


def _lock_is_held(path: Path) -> bool:
    """True when an exclusive non-blocking lock on ``path`` is refused."""
    import fcntl

    fd = os.open(path, os.O_RDWR)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


def _signatures(root: Path) -> dict[str, object]:
    """Every file and symlink under ``root``, so a refused build can be shown to have written nothing."""
    found: dict[str, object] = {}
    if not root.exists():
        return found
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            found[rel] = ("link", os.readlink(path))
        elif path.is_file():
            found[rel] = ("file", path.read_bytes())
        elif path.is_dir():
            found[rel] = ("dir",)
    return found


class RosRunner(_Runner):
    """The plain runner, plus the workspace container and the venv interpreter a ROS build asks for."""

    def __call__(self, argv: list[str], *, replace: bool = False, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        argv = [str(item) for item in argv]
        if argv[-2:] == ["sh", "/mhs-ros-workspace.sh"]:
            self.calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[-2:] == ["sh", "/mhs-ros-gate.sh"]:
            self.calls.append(argv)
            return subprocess.CompletedProcess(argv, self.gate_code, self.gate_stdout, "")
        if argv[-2:] == ["sh", "/src/.mhs-sim-install.sh"]:
            self.calls.append(argv)
            if self.install_code == 0 and self.create_python:
                for item in argv:
                    if item.endswith(":/env"):
                        bindir = Path(item[: -len(":/env")]) / "venv" / "bin"
                        bindir.mkdir(parents=True, exist_ok=True)
                        (bindir / "python").write_text("#!/bin/sh\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, self.install_code, self.install_stdout, "")
        return super().__call__(argv, replace=replace, **kwargs)


class _EditDuringGate(RosRunner):
    """Replace the live deployment after the snapshot is written and before record creates the lock."""

    def __init__(self, path: Path, edited: bytes, home: Path, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.path = path
        self.edited = edited
        self.home = home
        self.held_during_gate = False
        self.snapshot_bytes = b""
        self.snapshot: Path | None = None

    def __call__(self, argv: list[str], *, replace: bool = False, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        argv = [str(item) for item in argv]
        if argv[-2:] == ["sh", "/mhs-ros-gate.sh"]:
            self.calls.append(argv)
            lock = self.home / "build" / "pkg.lock"
            self.held_during_gate = lock.is_file() and _lock_is_held(lock)
            self.snapshot = _mounted_snapshot(argv, self.path)
            self.snapshot_bytes = self.snapshot.read_bytes()
            self.path.write_bytes(self.edited)
            return subprocess.CompletedProcess(argv, self.gate_code, self.gate_stdout, "")
        return super().__call__(argv, replace=replace, **kwargs)


class _ServeLaunch(RosRunner):
    """At the launch boundary, replace the live deployment. The snapshot is what the mount presents."""

    def __init__(self, path: Path, edited: bytes) -> None:
        super().__init__()
        self.path = path
        self.edited = edited
        self.argv: list[str] = []
        self.captured = b""
        self.snapshot: Path | None = None

    def __call__(self, argv: list[str], *, replace: bool = False,
                 **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        argv = [str(item) for item in argv]
        if not replace:
            raise AssertionError(f"serve started a process before replacing itself: {argv}")
        self.argv = argv
        self.snapshot = _mounted_snapshot(argv, self.path)
        self.captured = self.snapshot.read_bytes()
        self.path.write_bytes(self.edited)
        return subprocess.CompletedProcess(argv, 0)


class RecordTests(_Case):
    def setUp(self) -> None:
        super().setUp()
        (self.pkg / "sim.lock.json").unlink()
        self.draft = _full_lock(constraints=[])
        for key in ("gate", "fake_gate_digest", "checked_at"):
            del self.draft[key]
        del self.draft["environment"]["resolved"]
        self.draft_path = self.home / "draft.json"
        self.home.mkdir()
        _write_json(self.draft_path, self.draft)
        (self.pkg / "sim.deployment.json").write_bytes(b'{"deployment": 1}\n')

    def _record(self, runner: RosRunner) -> dict[str, Any]:
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            return record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")

    def test_a_passing_gate_writes_the_record_and_points_the_build_at_it(self) -> None:
        report = {
            "passed": True,
            "sdk_version": "0.9.0.dev0",
            "gates": [{"id": "G6", "findings": [
                {"code": "G6.SENSED_WITHHOLD_LIVE", "severity": "warning", "message": "x"},
                {"code": "G6.READ_FAILED", "severity": "error", "message": "y"},
            ]}],
        }
        runner = RosRunner(install_stdout="websocket-client==1.8.0\n", gate_stdout=json.dumps(report))
        written = self._record(runner)
        lock = self.pkg / "sim.lock.json"
        self.assertTrue(lock.is_file())
        self.assertEqual(json.loads(lock.read_text(encoding="utf-8")), written)
        self.assertEqual(written["environment"]["resolved"], ["websocket-client==1.8.0"])
        self.assertEqual(written["fake_gate_digest"], DIGEST)
        digest = "sha256:" + hashlib.sha256(b'{"deployment": 1}\n').hexdigest()
        self.assertEqual(written["deployment_digest"], digest)
        saved_build = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertEqual(saved_build["deployment_digest"], digest)
        self.assertEqual(written["gate"]["warnings"], ["G6.SENSED_WITHHOLD_LIVE"])
        self.assertEqual(written["checked_at"], datetime.now(timezone.utc).date().isoformat())
        self.assertEqual(written["gate"]["evidence_state"], "contract_checked")
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["record_digest"], record_digest(written))
        self.assertNotEqual(saved["record_digest"], record_digest(self.draft))
        steps = [argv[-2:] for argv in runner.calls if argv[-2:][0] == "sh"]
        self.assertIn(["sh", "/mhs-ros-workspace.sh"], steps)
        self.assertIn(["sh", "/src/.mhs-sim-install.sh"], steps)
        self.assertIn(["sh", "/mhs-ros-gate.sh"], steps)
        workspace = next(argv for argv in runner.calls if argv[-2:] == ["sh", "/mhs-ros-workspace.sh"])
        self.assertIn("--network", workspace)
        self.assertEqual(workspace[workspace.index("--network") + 1], "none")

    def test_a_failed_gate_leaves_no_record_and_keeps_the_input(self) -> None:
        data = b'{"deployment": 1}\n'
        (self.pkg / "sim.deployment.json").write_bytes(data)
        sibling = self.home / "build" / "pkg.sim.deployment.tools.json"
        sibling.parent.mkdir(parents=True)
        sibling.write_text("{}\n", encoding="utf-8")
        runner = RosRunner(gate_code=1, gate_stdout=json.dumps({"passed": False, "failed": ["G6"]}))
        with self.assertRaises(SimError):
            self._record(runner)
        self.assertFalse((self.pkg / "sim.lock.json").exists())
        published = self.home / "build" / "inputs" / f"{hashlib.sha256(data).hexdigest()}.json"
        self.assertEqual(published.read_bytes(), data)
        self.assertEqual(
            sorted(path.name for path in (self.home / "build").glob("pkg.sim.deployment.*.json")),
            ["pkg.sim.deployment.tools.json"],
        )
        self.assertEqual(sibling.read_text(encoding="utf-8"), "{}\n")
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertIs(saved["ok"], False)

        def failed(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
            return {"ok": False, "gate_report": {"passed": False}, "freeze": ["websocket-client==1.8.0"]}

        with patch("mhs.simenv.build", failed):
            with self.assertRaises(SimError) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("passing gate", str(caught.exception))
        self.assertFalse((self.pkg / "sim.lock.json").exists())
        self.assertEqual(published.read_bytes(), data)
        self.assertEqual(sibling.read_text(encoding="utf-8"), "{}\n")

    def test_an_existing_record_is_refused_before_any_process(self) -> None:
        _write_json(self.pkg / "sim.lock.json", _full_lock())

        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("record started a process")

        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("already exists", str(caught.exception))

    def test_a_dangling_symlink_is_refused_and_left_in_place(self) -> None:
        link = self.pkg / "sim.lock.json"
        link.symlink_to(self.pkg / "missing-lock")

        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("record started a process")

        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("already exists", str(caught.exception))
        self.assertTrue(link.is_symlink())
        self.assertFalse(link.exists())

    def test_a_blocked_result_and_a_foreign_commit_are_refused_before_any_process(self) -> None:
        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("record started a process")

        self._result("blocked", DIGEST)
        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("does not say pass", str(caught.exception))
        self._result("pass", DIGEST)
        (self.pkg / "RESULT.json").write_text(json.dumps({"status": "pass", "gate": {}}), encoding="utf-8")
        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("has no gate.digest", str(caught.exception))
        self._result("pass", DIGEST)
        self.draft["upstream"]["commit"] = "b" * 40
        _write_json(self.draft_path, self.draft)
        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("is not the card's pin", str(caught.exception))

    def test_an_exclusive_create_does_not_truncate_a_file_that_appears(self) -> None:
        path = self.pkg / "sim.lock.json"
        payload = b'{"keep": true}\n'
        path.write_bytes(payload)
        runner = RosRunner(install_stdout="websocket-client==1.8.0\n",
                           gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}))
        with patch("mhs.simenv._lock_is_present", return_value=False), \
             patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            with self.assertRaises(SimUsage) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        self.assertIn("already exists", str(caught.exception))
        self.assertEqual(path.read_bytes(), payload)

    def test_the_deployment_file_digest_is_recorded_and_a_change_makes_the_environment_stale(self) -> None:
        data = b'{"deployment": 1}\n'
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(data)
        runner = RosRunner(install_stdout="websocket-client==1.8.0\n",
                           gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}))
        written = self._record(runner)
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        self.assertEqual(written["deployment_digest"], digest)
        self.assertEqual(deployment_file_digest(self.pkg), digest)
        deployed.write_bytes(b'{"deployment": 2}\n')
        reasons = staleness(self.pkg)
        self.assertIn("sim.deployment.json changed since this record; the environment is stale", reasons)

        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("a stale record started a process")

        with patch("mhs.simenv.start_process", explode), \
             patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"):
            with self.assertRaises(SimError) as caught:
                build(self.pkg, home=self.home, runtime="docker")
        self.assertIn("the simulator record is stale: ", str(caught.exception))
        self.assertIn("sim.deployment.json changed since this record; the environment is stale",
                      str(caught.exception))
        with patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home, runtime="docker")
        self.assertIn("sim.deployment.json changed since this record; the environment is stale",
                      str(caught.exception))

    def test_a_cached_report_for_deployment_a_is_not_reused_for_b(self) -> None:
        data_a = b'{"deployment": 1}\n'
        data_b = b'{"deployment": 2}\n'
        digest_a = "sha256:" + hashlib.sha256(data_a).hexdigest()
        digest_b = "sha256:" + hashlib.sha256(data_b).hexdigest()
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(data_a)
        planned = plan(self.pkg, self.draft, home=self.home, deployment_digest=digest_a)
        bindir = Path(planned["paths"]["env"]) / "venv" / "bin"
        bindir.mkdir(parents=True)
        (bindir / "python").write_text("#!/bin/sh\n", encoding="utf-8")
        cached = {
            "ok": True,
            "record_digest": planned["record_digest"],
            "image": planned["image"]["tag"],
            "upstream_commit": planned["upstream_commit"],
            "deployment_digest": digest_a,
            "freeze": ["websocket-client==1.8.0"],
            "gate_report": {"passed": True, "sdk_version": "0.9.0.dev0", "gates": []},
        }
        record_path = Path(planned["paths"]["build_record"])
        record_path.parent.mkdir(parents=True, exist_ok=True)
        record_path.write_text(json.dumps(cached), encoding="utf-8")
        same = RosRunner(install_stdout="websocket-client==1.8.0\n",
                         gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}))
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", same):
            reused = build(self.pkg, home=self.home, runtime="docker", lock=self.draft)
        self.assertEqual(reused["deployment_digest"], digest_a)
        self.assertNotIn(["sh", "/mhs-ros-gate.sh"], [argv[-2:] for argv in same.calls])
        deployed.write_bytes(data_b)
        runner = RosRunner(install_stdout="websocket-client==1.8.0\n",
                           gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}))
        written = self._record(runner)
        self.assertIn(["sh", "/mhs-ros-gate.sh"], [argv[-2:] for argv in runner.calls])
        self.assertEqual(written["deployment_digest"], digest_b)
        saved = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["deployment_digest"], digest_b)
        self.assertEqual(written["deployment_digest"], saved["deployment_digest"])

    def test_a_second_build_from_another_thread_is_refused_before_it_writes(self) -> None:
        import threading

        data = b'{"deployment": 1}\n'
        (self.pkg / "sim.deployment.json").write_bytes(data)

        class _Hold(RosRunner):
            def __init__(self) -> None:
                super().__init__(
                    install_stdout="websocket-client==1.8.0\n",
                    gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}),
                )
                self.release_gate = threading.Event()
                self.gate_entered = threading.Event()

            def __call__(self, argv: list[str], *, replace: bool = False,
                         **kwargs: Any) -> subprocess.CompletedProcess[Any]:
                argv = [str(item) for item in argv]
                if argv[-2:] == ["sh", "/mhs-ros-gate.sh"]:
                    self.calls.append(argv)
                    mounted = _mounted_snapshot(argv, self_pkg)
                    if mounted.read_bytes() != data:
                        raise AssertionError("the gate ran before the input held the bytes build read")
                    self.gate_entered.set()
                    if not self.release_gate.wait(seconds()):
                        raise AssertionError("the gate was not released")
                    return subprocess.CompletedProcess(argv, self.gate_code, self.gate_stdout, "")
                return super().__call__(argv, replace=replace, **kwargs)

        self_pkg = self.pkg / "sim.deployment.json"
        runner = _Hold()
        outcome: dict[str, Any] = {}

        def run_first() -> None:
            try:
                outcome["built"] = build(self.pkg, home=self.home, runtime="docker", lock=self.draft)
            except BaseException as exc:
                outcome["error"] = exc

        def run_second() -> None:
            try:
                build(self.pkg, home=self.home, runtime="docker", lock=self.draft)
            except SimError as exc:
                outcome["refused"] = str(exc)
            except BaseException as exc:
                outcome["second_error"] = exc

        first = threading.Thread(target=run_first)
        second = threading.Thread(target=run_second)
        try:
            with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
                 patch("mhs.simenv.start_process", runner):
                first.start()
                self.assertTrue(runner.gate_entered.wait(seconds()), "the first build did not reach the gate")
                before = _signatures(self.home)
                calls = len(runner.calls)
                second.start()
                second.join(seconds())
                self.assertFalse(second.is_alive(), "the second build did not return")
                self.assertNotEqual(first.ident, second.ident)
                self.assertNotIn("second_error", outcome)
                refused = outcome.get("refused", "")
                self.assertIn("already running", refused)
                self.assertIn("pkg", refused)
                self.assertIn(str(self.home.resolve()), refused)
                self.assertEqual(_signatures(self.home), before)
                self.assertEqual(len(runner.calls), calls)
                runner.release_gate.set()
                first.join(seconds())
        finally:
            runner.release_gate.set()
            first.join(seconds())
        self.assertFalse(first.is_alive(), "the first build did not return")
        self.assertNotIn("error", outcome)
        self.assertTrue(outcome["built"]["ok"])
        published = self.home / "build" / "inputs" / f"{hashlib.sha256(data).hexdigest()}.json"
        self.assertEqual(published.read_bytes(), data)
        self.assertFalse(_lock_is_held(self.home / "build" / "pkg.lock"))
        held = _acquire_build_lock(self.home, "pkg", "pkg")
        _release_build_lock(held)

    def test_two_descriptors_conflict_and_a_killed_holder_is_released(self) -> None:
        import selectors

        try:
            import fcntl
        except ImportError:
            self.skipTest("fcntl.flock is not available")
        lock = self.home / "build" / "pkg.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT
        if hasattr(os, "O_CLOEXEC"):
            flags |= os.O_CLOEXEC
        first = os.open(lock, flags, 0o644)
        fcntl.flock(first, fcntl.LOCK_EX | fcntl.LOCK_NB)
        second = os.open(lock, flags, 0o644)
        try:
            with self.assertRaises(OSError):
                fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(second)
        third = os.open(lock, flags, 0o644)
        with self.assertRaises(OSError):
            fcntl.flock(third, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.close(third)
        os.close(first)
        script = (
            "import os, sys, fcntl, time\n"
            "fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o644)\n"
            "fcntl.flock(fd, fcntl.LOCK_EX)\n"
            "os.write(1, b'held\\n')\n"
            "sys.stdout.flush()\n"
            "while True:\n"
            "    time.sleep(3600)\n"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", script, str(lock)],
            stdout=subprocess.PIPE,
        )
        assert proc.stdout is not None
        selector = selectors.DefaultSelector()
        selector.register(proc.stdout, selectors.EVENT_READ)
        try:
            ready = selector.select(timeout=seconds())
            self.assertTrue(ready, "the lock holder did not report held")
            self.assertEqual(proc.stdout.readline(), b"held\n")
            with self.assertRaises(SimError) as caught:
                _acquire_build_lock(self.home, "pkg", "pkg")
            self.assertIn("already running", str(caught.exception))
            self.assertIn(str(self.home.resolve()), str(caught.exception))
        finally:
            selector.close()
            proc.kill()
            proc.wait(timeout=seconds())
            proc.stdout.close()
        held = _acquire_build_lock(self.home, "pkg", "pkg")
        try:
            with self.assertRaises(SimError) as caught:
                _acquire_build_lock(self.home, "pkg", "pkg")
            self.assertIn("already running", str(caught.exception))
        finally:
            _release_build_lock(held)
        again = _acquire_build_lock(self.home, "pkg", "pkg")
        _release_build_lock(again)

    def test_a_home_that_cannot_be_written_releases_the_reservation(self) -> None:
        import errno

        def refuse(target: Path, *args: Any, **kwargs: Any) -> None:
            raise OSError(errno.EROFS, "Read-only file system", str(target))

        directory = str((self.home / "build").resolve())
        with patch.object(Path, "mkdir", refuse):
            with self.assertRaises(SimError) as caught:
                _acquire_build_lock(self.home, "pkg", "pkg")
        message = str(caught.exception)
        self.assertIn(directory, message)
        self.assertNotIn("already running", message)
        held = _acquire_build_lock(self.home, "pkg", "pkg")
        try:
            with self.assertRaises(SimError) as busy:
                _acquire_build_lock(self.home, "pkg", "pkg")
            self.assertIn("already running", str(busy.exception))
        finally:
            _release_build_lock(held)
        again = _acquire_build_lock(self.home, "pkg", "pkg")
        _release_build_lock(again)

    def test_a_platform_without_a_lock_releases_the_reservation(self) -> None:
        real_import = __import__

        def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name in ("fcntl", "msvcrt"):
                raise ImportError(name)
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", fake_import):
            with self.assertRaises(SimError) as caught:
                _acquire_build_lock(self.home, "pkg", "pkg")
        self.assertNotIn("already running", str(caught.exception))
        self.assertIn("cannot keep two builds", str(caught.exception))
        held = _acquire_build_lock(self.home, "pkg", "pkg")
        _release_build_lock(held)

    def test_an_input_is_written_once_and_a_mismatch_is_left_in_place(self) -> None:
        from mhs.simenv import _publish_input

        data = b'{"deployment": 1}\n'
        path = _publish_input(self.home, data, ".json")
        self.assertEqual(path.name, hashlib.sha256(data).hexdigest() + ".json")
        self.assertEqual(path.parent.name, "inputs")
        inode = path.stat().st_ino
        again = _publish_input(self.home, data, ".json")
        self.assertEqual(again, path)
        self.assertEqual(path.stat().st_ino, inode)
        self.assertEqual(path.read_bytes(), data)
        path.write_bytes(b"not the digest\n")
        with self.assertRaises(SimError) as caught:
            _publish_input(self.home, data, ".json")
        self.assertIn(str(path), str(caught.exception))
        self.assertEqual(path.read_bytes(), b"not the digest\n")
        names = sorted(item.name for item in path.parent.iterdir())
        self.assertEqual(names, [path.name])

    def test_a_refused_record_does_not_release_another_holders_lock(self) -> None:
        held = _acquire_build_lock(self.home, "pkg", "pkg")
        try:
            with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"):
                with self.assertRaises(SimError) as caught:
                    record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
            self.assertIn("already running", str(caught.exception))
            with self.assertRaises(SimError):
                _acquire_build_lock(self.home, "pkg", "pkg")
        finally:
            _release_build_lock(held)
        released = _acquire_build_lock(self.home, "pkg", "pkg")
        _release_build_lock(released)

    def test_a_deployment_edited_during_the_gate_is_not_recorded(self) -> None:
        original = b'{"deployment": 1}\n'
        edited = b'{"deployment": 2}\n'
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(original)
        runner = _EditDuringGate(
            deployed, edited, self.home,
            install_stdout="websocket-client==1.8.0\n",
            gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}),
        )
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            with self.assertRaises(SimError) as caught:
                record(self.pkg, draft=self.draft_path, home=self.home, runtime="docker")
        digest_a = "sha256:" + hashlib.sha256(original).hexdigest()
        digest_b = "sha256:" + hashlib.sha256(edited).hexdigest()
        message = str(caught.exception)
        self.assertIn("changed during the run", message)
        self.assertIn(digest_a, message)
        self.assertIn(digest_b, message)
        self.assertIn("not written", message)
        self.assertFalse((self.pkg / "sim.lock.json").exists())
        self.assertEqual(runner.snapshot_bytes, original)
        self.assertIsNotNone(runner.snapshot)
        self.assertEqual(runner.snapshot.read_bytes(), original)
        self.assertEqual(runner.snapshot.name, hashlib.sha256(original).hexdigest() + ".json")
        self.assertTrue(runner.held_during_gate)
        self.assertFalse(_lock_is_held(self.home / "build" / "pkg.lock"))

    def test_serve_mounts_the_bytes_it_checked(self) -> None:
        pilot = (PILOT / "sim.deployment.json").read_bytes()
        edited = _pilot_deployment()
        edited["deployment_id"] = "turtlebot3-edited"
        edited_bytes = (json.dumps(edited) + "\n").encode("utf-8")
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(pilot)
        runner = RosRunner(install_stdout="websocket-client==1.8.0\n",
                           gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}))
        written = self._record(runner)
        digest = "sha256:" + hashlib.sha256(pilot).hexdigest()
        self.assertEqual(written["deployment_digest"], digest)
        launch = _ServeLaunch(deployed, edited_bytes)
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", launch):
            code = serve(self.pkg, home=self.home, runtime="docker")
        self.assertEqual(code, 0)
        self.assertIsNotNone(launch.snapshot)
        snapshot = launch.snapshot
        self.assertEqual(snapshot.name, hashlib.sha256(pilot).hexdigest() + ".json")
        self.assertEqual(snapshot.parent, (self.home / "build" / "inputs").resolve())
        self.assertEqual(snapshot.read_bytes(), pilot)
        script_mounts = [item for item in launch.argv if str(item).endswith(":/mhs-ros-serve.sh:ro")]
        self.assertEqual(len(script_mounts), 1)
        script_path = Path(str(script_mounts[0]).split(":")[0])
        self.assertEqual(script_path.parent.name, "inputs")
        self.assertTrue(script_path.is_file())
        self.assertEqual(script_path.suffix, ".sh")
        mounted = f"{snapshot}:{self.pkg.resolve() / 'sim.deployment.json'}:ro"
        self.assertIn(mounted, launch.argv)
        self.assertEqual(launch.captured, pilot)
        self.assertEqual(json.loads(launch.captured)["deployment_id"], "turtlebot3-fake")
        self.assertEqual(_load_document(deployed)["deployment_id"], "turtlebot3-edited")
        plain = _endpoint_argv(script_path.read_text(encoding="utf-8"))
        self.assertNotIn("--artifacts", plain)

    def test_serve_puts_artifacts_in_the_mounted_entry_script(self) -> None:
        deployed = self.pkg / "sim.deployment.json"
        original = deployed.read_bytes()
        self._record(RosRunner(
            install_stdout="websocket-client==1.8.0\n",
            gate_stdout=json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}),
        ))

        def launched(artifacts: bool) -> tuple[list[str], list[str]]:
            launch = _ServeLaunch(deployed, original)
            with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
                 patch("mhs.simenv.start_process", launch):
                code = serve(self.pkg, home=self.home, runtime="docker", artifacts=artifacts)
            self.assertEqual(code, 0)
            mounts = [item for item in launch.argv if str(item).endswith(":/mhs-ros-serve.sh:ro")]
            self.assertEqual(len(mounts), 1)
            script = Path(str(mounts[0]).split(":")[0]).read_text(encoding="utf-8")
            return _endpoint_argv(script), launch.argv

        plain, plain_argv = launched(False)
        self.assertNotIn("--artifacts", plain)
        self.assertFalse(any(str(item).startswith("TMPDIR=") for item in plain_argv))
        armed, armed_argv = launched(True)
        self.assertEqual(armed[-1:], ["--artifacts"])
        self.assertFalse(any(str(item).startswith("TMPDIR=") for item in armed_argv))

    def test_the_gate_mounts_the_bytes_the_lock_names(self) -> None:
        original = b'{"deployment": 1}\n'
        edited = b'{"deployment": 2}\n'
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(original)
        lock = _full_lock()
        lock["deployment_digest"] = "sha256:" + hashlib.sha256(original).hexdigest()
        _write_json(self.pkg / "sim.lock.json", lock)

        class _Swap(RosRunner):
            def __call__(self, argv: list[str], *, replace: bool = False,
                         **kwargs: Any) -> subprocess.CompletedProcess[Any]:
                argv = [str(item) for item in argv]
                if argv[-2:] == ["sh", "/mhs-ros-workspace.sh"]:
                    self.calls.append(argv)
                    deployed.write_bytes(edited)
                    return subprocess.CompletedProcess(argv, 0, "", "")
                if argv[-2:] == ["sh", "/mhs-ros-gate.sh"]:
                    self.calls.append(argv)
                    self.mounted = _mounted_snapshot(argv, deployed).read_bytes()
                    return subprocess.CompletedProcess(
                        argv, 0, json.dumps({"passed": True, "sdk_version": "0.9.0.dev0", "gates": []}), "",
                    )
                return super().__call__(argv, replace=replace, **kwargs)

        runner = _Swap(install_stdout="websocket-client==1.8.0\n")
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            built = build(self.pkg, home=self.home, runtime="docker")
        self.assertEqual(runner.mounted, original)
        self.assertEqual(built["deployment_digest"], lock["deployment_digest"])
        self.assertEqual(deployed.read_bytes(), edited)
        published = self.home / "build" / "inputs" / f"{hashlib.sha256(original).hexdigest()}.json"
        self.assertEqual(published.read_bytes(), original)
        self.assertEqual(list((self.home / "build").glob("pkg.sim.deployment.*.json")), [])

    def test_a_deployment_changed_after_freshness_is_not_gated(self) -> None:
        original = b'{"deployment": 1}\n'
        edited = b'{"deployment": 2}\n'
        deployed = self.pkg / "sim.deployment.json"
        deployed.write_bytes(original)
        lock = _full_lock()
        lock["deployment_digest"] = "sha256:" + hashlib.sha256(original).hexdigest()
        _write_json(self.pkg / "sim.lock.json", lock)
        real = __import__("mhs.simenv", fromlist=["staleness"]).staleness

        def flip(package_dir: Path, document: Any = None) -> list[str]:
            reasons = real(package_dir, document)
            deployed.write_bytes(edited)
            return reasons

        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("a stale deployment started a process")

        with patch("mhs.simenv.staleness", flip), \
             patch("mhs.simenv.start_process", explode), \
             patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"):
            with self.assertRaises(SimError) as caught:
                build(self.pkg, home=self.home, runtime="docker")
        self.assertIn("the environment is stale", str(caught.exception))
        deployed.write_bytes(original)
        planned = plan(self.pkg, lock, home=self.home)
        record_path = Path(planned["paths"]["build_record"])
        record_path.parent.mkdir(parents=True, exist_ok=True)
        record_path.write_text(json.dumps({
            "ok": True,
            "record_digest": planned["record_digest"],
            "image": planned["image"]["tag"],
            "upstream_commit": planned["upstream_commit"],
            "deployment_digest": lock["deployment_digest"],
        }), encoding="utf-8")
        with patch("mhs.simenv.staleness", flip), patch("mhs.simenv.start_process", explode):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home, runtime="docker")
        self.assertIn("the environment is stale", str(caught.exception))
        self.assertEqual(list(record_path.parent.glob("pkg.sim.deployment.*.json")), [])

    def test_a_completed_ros_lock_without_the_digest_is_stale(self) -> None:
        lock = _full_lock()
        del lock["deployment_digest"]
        self.assertNotEqual(default_store().validate(lock, LOCK_SCHEMA), [])
        self.assertTrue(any("deployment_digest" in item for item in check_record(lock)))
        reasons = staleness(self.pkg, lock)
        self.assertTrue(any("deployment_digest" in item for item in reasons), reasons)


class CommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _cli(self, argv: list[str]) -> tuple[int, str]:
        err = StringIO()
        with redirect_stderr(err):
            code = main(argv)
        return code, err.getvalue()

    def _endpoint(self, endpoint: str = "ws://127.0.0.1:9090") -> list[str]:
        return ["--simulation-endpoint", endpoint]

    def _with_deployment(self) -> Path:
        """A non-ROS package that ships the pilot's deployment file."""
        package = self.root / "not-ros"
        shutil.copytree(THERMOSTAT, package, ignore=shutil.ignore_patterns("__pycache__", "check-report.json"))
        shutil.copy(PILOT / "sim.deployment.json", package / "sim.deployment.json")
        return package

    def test_stdio_mcp_and_http_accept_the_pair(self) -> None:
        from mhs.adapter import close_server, load
        from mhs.cli import _driver_factory, _serve_driver, _simulation_deployment, build_parser

        parser = build_parser()
        mapping = None
        for mode in (["--stdio"], ["--mcp"], ["--port", "0"]):
            args = parser.parse_args(["serve", str(PILOT), *mode, "--backend", "sim", *self._endpoint()])
            self.assertFalse(hasattr(args, "simulation_deployment"))
            self.assertEqual(args.simulation_endpoint, "ws://127.0.0.1:9090")
            mapping = _simulation_deployment(args, str(PILOT))
            assert mapping is not None
            self.assertEqual(mapping["endpoint"], "ws://127.0.0.1:9090")
            self.assertEqual(mapping["deployment_id"], "turtlebot3-fake")
            self.assertNotIn("provenance", mapping)
        assert mapping is not None
        server = load(PILOT, backend="sim", simulation_deployment=mapping)
        try:
            self.assertIn("mhs://localhost/turtlebot3-sim/sim/turtlebot3-fake", server.devices)
        finally:
            close_server(server)
        conform = parser.parse_args(["conform", str(PILOT), "--backend", "sim", *self._endpoint()])
        self.assertIsNone(conform.site_limits)
        factory = _driver_factory(str(PILOT), "sim", _simulation_deployment(conform, str(PILOT)))
        served, cleanup = factory()
        try:
            self.assertIn("mhs://localhost/turtlebot3-sim/sim/turtlebot3-fake", served.devices)
        finally:
            cleanup()
        # serve and conform both call the package loader. Disabling it fails this path.
        with patch("mhs.adapter.load", side_effect=RuntimeError("loader disabled")):
            http = parser.parse_args(["serve", str(PILOT), "--port", "0", "--backend", "sim", *self._endpoint()])
            with self.assertRaises(RuntimeError) as caught:
                _serve_driver(http)
            self.assertIn("loader disabled", str(caught.exception))
            blocked = _driver_factory(str(PILOT), "sim", mapping)
            with self.assertRaises(RuntimeError) as caught:
                blocked()
            self.assertIn("loader disabled", str(caught.exception))

    def test_an_empty_endpoint_and_a_reference_endpoint_are_usage_errors(self) -> None:
        code, err = self._cli(["serve", "conveyor", "--stdio", "--simulation-endpoint", "ws://127.0.0.1:9090"])
        self.assertEqual(code, 2, err)
        self.assertIn("do not apply", err)
        self.assertNotIn("--simulation-deployment", err)
        code, err = self._cli(["serve", "conveyor", "--stdio", "--simulation-endpoint", ""])
        self.assertEqual(code, 2, err)
        self.assertIn("do not apply", err)
        code, err = self._cli(["serve", str(THERMOSTAT), "--stdio", "--simulation-endpoint", ""])
        self.assertEqual(code, 2, err)
        self.assertIn("non-empty", err)
        code, err = self._cli(["conform", "--reference", "conveyor", "--simulation-endpoint", ""])
        self.assertEqual(code, 2, err)
        self.assertIn("usage error", err)

    def test_serve_and_conform_refuse_a_bad_pair(self) -> None:
        package = self._with_deployment()
        cases = [
            ["serve", str(THERMOSTAT), "--backend", "sim", "--simulation-endpoint", "ws://127.0.0.1:9090"],
            ["serve", str(THERMOSTAT), "--allow-remote-sim"],
            ["serve", str(THERMOSTAT), "--simulation-endpoint", "ws://127.0.0.1:9090"],
            ["serve", str(package), "--backend", "sim", "--simulation-endpoint", "ws://example.com:9090"],
            ["conform", "--endpoint", "http://127.0.0.1:9", "--simulation-endpoint", "ws://127.0.0.1:9090"],
            ["conform", str(THERMOSTAT), "--backend", "fake", "--simulation-endpoint", "ws://127.0.0.1:9090"],
        ]
        for argv in cases:
            code, err = self._cli(argv)
            self.assertEqual(code, 2, (argv, err))
            self.assertTrue(err.strip(), argv)

    def test_serve_and_conform_refuse_a_driver_that_is_not_a_ros_driver(self) -> None:
        package = self._with_deployment()
        for argv in (
            ["serve", str(package), "--backend", "sim", *self._endpoint()],
            ["conform", str(package), "--backend", "sim", "--level", "CL0", *self._endpoint()],
        ):
            code, err = self._cli(argv)
            self.assertNotEqual(code, 0, err)
            self.assertIn("RosDriver", err)

    def test_conform_accepts_site_limits_with_the_serve_meaning(self) -> None:
        from mhs.cli import _cmd_conform, build_parser

        for command in ("serve", "conform"):
            out = StringIO()
            with redirect_stdout(out):
                code = main([command, "--help"])
            self.assertEqual(code, 0)
            text = out.getvalue()
            self.assertIn("--site-limits FILE", text)
            self.assertIn("operator overlay (site-limits.json)", text)
        missing = self.root / "missing-site-limits.json"
        for argv in (
            ["conform", str(THERMOSTAT), "--backend", "fake", "--level", "CL0", "--site-limits", str(missing)],
            ["serve", str(THERMOSTAT), "--port", "0", "--site-limits", str(missing)],
        ):
            code, err = self._cli(argv)
            self.assertEqual(code, 1, (argv, err))
            self.assertIn("the driver cannot be served", err)
            self.assertIn(str(missing), err)
        parser = build_parser()
        absent = parser.parse_args(["conform", str(THERMOSTAT), "--level", "CL0"])
        self.assertIsNone(absent.site_limits)
        captured: dict[str, Any] = {}

        def spy(*_args: Any, site_limits: Any = None, **_kwargs: Any) -> None:
            captured["site_limits"] = site_limits
            raise RuntimeError("stop")

        with patch("mhs.adapter.load", spy):
            with self.assertRaises(RuntimeError):
                _cmd_conform(absent)
        self.assertIsNone(captured["site_limits"])
        present = parser.parse_args(["conform", str(THERMOSTAT), "--level", "CL0", "--site-limits", str(missing)])
        with patch("mhs.adapter.load", spy):
            with self.assertRaises(RuntimeError):
                _cmd_conform(present)
        self.assertEqual(captured["site_limits"], str(missing))

    def test_check_forwards_the_endpoint_and_refuses_a_bad_one_before_a_child(self) -> None:
        from mhs.driver.__main__ import main as driver_main

        package = self._with_deployment()
        seen: list[list[str]] = []

        def fake_run(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[Any]:
            seen.append([str(item) for item in command])
            result = Path(command[command.index("--result") + 1])
            result.write_text(json.dumps({"usage_error": "stop"}), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, b"", b"")

        err = StringIO()
        with redirect_stderr(err), patch("mhs.driver.check.subprocess.run", fake_run):
            code = driver_main(["check", str(package), "--backend", "sim", "--no-report",
                                "--allow-remote-sim", *self._endpoint()])
        self.assertEqual(code, 2)
        self.assertEqual(seen, [])
        self.assertIn("unrecognized", err.getvalue())

        err = StringIO()
        with redirect_stderr(err):
            code = driver_main(["check", str(package), "--backend", "sim", "--no-report",
                                "--simulation-endpoint", "ws://example.com:9090"])
        self.assertEqual(code, 2)
        self.assertIn("loopback-only", err.getvalue())
        self.assertNotIn("--allow-remote-sim", err.getvalue())

        err = StringIO()
        with redirect_stderr(err), patch("mhs.driver.check.subprocess.run", fake_run):
            code = driver_main(["check", str(package), "--backend", "sim", "--no-report", *self._endpoint()])
        self.assertEqual(code, 2)
        self.assertIn("stop", err.getvalue())
        command = seen[0]
        self.assertNotIn("--simulation-deployment", command)
        self.assertIn("--simulation-endpoint", command)
        self.assertIn("ws://127.0.0.1:9090", command)
        self.assertNotIn("--allow-remote-sim", command)

        seen.clear()
        with patch("mhs.driver.check.subprocess.run", fake_run):
            driver_main(["check", str(THERMOSTAT), "--backend", "fake", "--no-report"])
        self.assertNotIn("--simulation-deployment", seen[0])
        self.assertNotIn("--simulation-endpoint", seen[0])

        with self.assertRaises(CheckUsageError) as caught:
            run_check(package, "sim", write_report=False, simulation_endpoint="ws://127.0.0.1:9090")
        self.assertIn("RosDriver", str(caught.exception))
        with self.assertRaises(CheckUsageError) as caught:
            run_check_isolated(THERMOSTAT, "sim", allow_remote_sim=True)
        self.assertIn("loopback-only", str(caught.exception))
        with self.assertRaises(CheckUsageError) as caught:
            run_check(THERMOSTAT, "fake", allow_remote_sim=True)
        self.assertIn("loopback-only", str(caught.exception))


class LiveGateTests(unittest.TestCase):
    def test_transport_manipulation_is_its_own_warning(self) -> None:
        found = live_transport_warnings(sensed={"/odom": ("header.stamp", 2, "x")}, stall=("svc", "path"),
                                        fresh=("/topic", "flag", True), hosted=True, recorded=True)
        codes = [item[0] for item in found]
        self.assertEqual(codes, [
            "G6.SENSED_WITHHOLD_LIVE", "G6.SENSED_STAMP_LIVE", "G6.SENSED_NULL_LIVE",
            "G6.STALL_LIVE", "G6.FRESH_FLIP_LIVE", "G6.FRESH_SILENT_LIVE", "G6.FRESH_REPLAY_LIVE",
            "G6.HOST_READBACK_LIVE", "G6.HOST_STOP_LIVE", "G6.HOST_DEAD_LIVE",
            "G6.FAILURE_HIDDEN_LIVE",
        ])
        for _code, message, severity, path in found:
            self.assertEqual(severity, "warning")
            self.assertIn(_LIVE, message)
            self.assertIsNone(path)
        quiet = live_transport_warnings(sensed=None, stall=None, fresh=None, hosted=False, recorded=False)
        self.assertEqual(quiet, [])

    def test_a_live_run_does_not_stage_the_filters(self) -> None:
        sensed = {"/odom": ("header.stamp", 2, "pose.pose.position.x")}
        binding = SimpleNamespace(
            capability_id="cap.test.v1", verb="invoke",
            schema={"type": "object", "properties": {}}, bounds=None,
            requires_permit=False, capability={},
        )

        def run(live: bool) -> tuple[list[str], list[str], list[str]]:
            behaviour = BehaviourRun(endpoint=lambda **_kwargs: None, model=SimpleNamespace(params=[]),
                                     hardware_view=None, sensed=sensed, recorded=True, live=live)
            called: list[str] = []
            failed: list[str] = []
            behaviour._with = lambda *_args, **_kwargs: ({}, {"cap.test.v1": binding})  # type: ignore[method-assign]
            behaviour._valid = lambda _binding: {}  # type: ignore[method-assign]
            behaviour._failure = lambda *_args, **_kwargs: failed.append("failure")  # type: ignore[method-assign]
            behaviour._sensed_fail_open = lambda: called.append("sensed")  # type: ignore[method-assign]
            behaviour._stall_fail_open = lambda: called.append("stall")  # type: ignore[method-assign]
            behaviour._fresh_fail_open = lambda: called.append("fresh")  # type: ignore[method-assign]
            behaviour._host_fail_open = lambda: called.append("host")  # type: ignore[method-assign]
            codes = [item[0] for item in behaviour.run()]
            return codes, called, failed

        live_codes, live_called, live_failed = run(True)
        self.assertEqual(live_called, [])
        self.assertEqual(live_failed, [])
        for code in ("G6.SENSED_WITHHOLD_LIVE", "G6.SENSED_STAMP_LIVE", "G6.SENSED_NULL_LIVE",
                     "G6.FAILURE_HIDDEN_LIVE"):
            self.assertIn(code, live_codes)
        plain_codes, plain_called, plain_failed = run(False)
        self.assertEqual(plain_called, ["sensed"])
        self.assertEqual(plain_failed, ["failure"])
        self.assertFalse(any(code.endswith("_LIVE") for code in plain_codes))

    def test_a_live_write_without_a_log_is_missing_evidence(self) -> None:
        class Session:
            @staticmethod
            def write(_values: dict[str, Any]) -> dict[str, str]:
                return {"status": "completed", "output": {}}

        class Opened:
            def __init__(self, log: Any) -> None:
                self.session = Session()
                self.log = log

            def mark(self) -> tuple[int]:
                return (0,)

            def actuations(self, _mark: tuple[int]) -> tuple[list[Any], list[Any]]:
                return [], []

        binding = SimpleNamespace(schema={"properties": {"gain": {"type": "number"}}},
                                  capability_id="cap.device.configure.v1", capability={})

        def run(live: bool, log: Any) -> list[str]:
            behaviour = BehaviourRun(endpoint=lambda **_kwargs: None, model=SimpleNamespace(params=[]),
                                     hardware_view=None, recorded=True, live=live)
            behaviour._with = lambda fn, **_kwargs: fn(Opened(log))  # type: ignore[method-assign]
            behaviour._param_value = lambda _binding, _name: 1  # type: ignore[method-assign]
            behaviour._check_output = lambda *_args, **_kwargs: True  # type: ignore[method-assign]
            behaviour._write_param(binding, "gain")  # type: ignore[arg-type]
            return [item[0] for item in behaviour.findings]

        self.assertIn("G6.LIVE_UNRECORDED", run(True, None))
        self.assertNotIn("G6.NO_NATIVE_CALL", run(True, None))
        recorded = run(True, object())
        self.assertIn("G6.NO_NATIVE_CALL", recorded)
        self.assertNotIn("G6.LIVE_UNRECORDED", recorded)
        offline = run(False, None)
        self.assertIn("G6.NO_NATIVE_CALL", offline)
        self.assertNotIn("G6.LIVE_UNRECORDED", offline)

    def test_g7_names_a_live_transport_that_was_not_recorded(self) -> None:
        live = SimpleNamespace(simulation_deployment={"endpoint": "ws://127.0.0.1:9090"}, logs=[])
        code, message = ros_traffic_gap(live, 0)
        self.assertEqual(code, "ROS_TRANSPORT_UNRECORDED")
        self.assertIn("not recorded", message)
        recorded = SimpleNamespace(simulation_deployment={"endpoint": "ws://127.0.0.1:9090"}, logs=[object()])
        self.assertEqual(ros_traffic_gap(recorded, 0)[0], "ROS_NO_MESSAGES")
        self.assertEqual(ros_traffic_gap(recorded, 2)[0], "ROS_NO_MESSAGES")
        offline = SimpleNamespace(simulation_deployment=None, logs=[])
        self.assertEqual(ros_traffic_gap(offline, 0)[0], "ROS_NO_MESSAGES")

    def test_g4_checks_a_deployment_citation_like_any_other_citation(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        source = "line one\nline two\n"

        class Tree:
            root = "/clone"
            pinned = True
            commit = "a" * 40

            def read_bytes(self, relpath: str) -> bytes | None:
                if relpath == "node.cpp":
                    return source.encode()
                return None

            def read_text(self, relpath: str) -> str | None:
                data = self.read_bytes(relpath)
                return data.decode() if data is not None else None

            def refusal_for(self, _relpath: str) -> str | None:
                return None

        def gate_for(document: dict[str, Any] | None) -> list[str]:
            if document is None:
                path = directory / "sim.deployment.json"
                if path.exists() or path.is_symlink():
                    path.unlink()
            else:
                _write_json(directory / "sim.deployment.json", document)
            gate = Gate("G4", "provenance")
            ctx = SimpleNamespace(
                model=SimpleNamespace(bindings=[], facts=[], estop_confirmation=None, estop_physical_ref=None),
                cls=SimpleNamespace(action_space_ref=None), synthetic=True, tree=Tree(), dir=directory,
                companions={}, family="ros",
            )
            _g4(ctx, gate)  # type: ignore[arg-type]
            return [item.code for item in gate.findings]

        cite = {"source": "upstream_code", "ref": "node.cpp:2"}
        missing = {"source": "upstream_code", "ref": "missing.cpp:99"}
        operator = {"source": "operator_required", "reason": "the operator sets this"}
        self.assertNotIn("G4.REF_MISSING", gate_for(None))
        self.assertIn("G4.REF_MISSING", gate_for({"provenance": {"fidelity": {"engine": missing}}}))
        present = gate_for({"provenance": {"fidelity": {"engine": cite}}})
        self.assertNotIn("G4.REF_MISSING", present)
        self.assertNotIn("G4.REF_VALUE", present)
        self.assertNotIn("G4.REF_LINE", present)
        skipped = gate_for({"provenance": {"fidelity": {"engine": operator}, "bounds": {"rest_x": operator}}})
        self.assertNotIn("G4.REF_MISSING", skipped)
        self.assertNotIn("G4.REF_FORMAT", skipped)

    def test_g1_rejects_a_deployment_file_whose_citations_do_not_cover_it(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        document = _pilot_deployment()
        del document["provenance"]["thresholds"]
        _write_json(directory / "sim.deployment.json", document)
        gate = Gate("G1", "package")
        ctx = SimpleNamespace(dir=directory, mode="simulated", card=None, card_problem=None,
                              fixtures_problem=None, prerequisites_problem=None, clone_path=None)
        _g1(ctx, gate)  # type: ignore[arg-type]
        invalid = [item for item in gate.findings if item.code == "G1.INVALID_FILE"
                   and item.path == "sim.deployment.json"]
        self.assertTrue(invalid, [item.code for item in gate.findings])
        self.assertTrue(any("thresholds" in item.message for item in invalid), invalid)

    def test_the_pilot_deployment_constructs_a_live_device_id(self) -> None:
        mapping = require_pair(PILOT, "ws://127.0.0.1:9090", backend="sim", allow_remote=False)
        assert mapping is not None
        cls = driver_class(PILOT)
        instance = cls(backend="sim", base_dir=PILOT, simulation_deployment=mapping)
        self.assertEqual(instance._model.device_id, "turtlebot3-sim/sim/turtlebot3-fake")
        self.assertEqual(instance._model.fidelity["timestep_ms"], 10)
        self.assertEqual(instance._model.fidelity["fidelity_level"], "F0")

    def test_the_example_overlay_is_remapped_onto_the_live_device_id(self) -> None:
        ctx = object.__new__(_Context)
        ctx.example_overlay = {"devices": {"mhs://localhost/turtlebot3-sim": {"limits": {"rest_x": 0.01}}}}
        ctx.model = SimpleNamespace(device_id="turtlebot3-sim/sim/turtlebot3-fake")
        ctx.cls = SimpleNamespace(device_id="turtlebot3-sim")
        ctx._remap_live_overlay()
        devices = ctx.example_overlay["devices"]
        self.assertIn("mhs://localhost/turtlebot3-sim/sim/turtlebot3-fake", devices)
        self.assertNotIn("mhs://localhost/turtlebot3-sim", devices)
