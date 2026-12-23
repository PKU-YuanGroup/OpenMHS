"""``mhs sim``: the plan of a recorded simulator run, and the build and serve that follow it.

No test starts a container, uses a network or needs an upstream clone. Process starts go through
``mhs.simenv.start_process``, which these tests replace. The install script is the exception: it is run
with ``sh`` against stub ``uv`` and ``python`` executables, because that is the script the container runs.
"""
from __future__ import annotations

import copy
import io
import json
import os
import shlex
import stat
import subprocess
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

from mhs.cli import main
from mhs.driver.check import stable_digest
from mhs.simenv import (
    SimError,
    SimUsage,
    build,
    execute,
    export_source,
    fetch_command,
    format_plan,
    install_script,
    list_environments,
    plan,
    record_digest,
    remove,
    serve,
)

COMMIT = "a" * 40
OTHER = "b" * 40
DIGEST = "sha256:" + "b" * 64
GATE = "sha256:" + "c" * 64
X11 = ("xvfb", "xauth", "libgl1-mesa-dri", "libglu1-mesa", "libxrandr2", "libxinerama1", "libxcursor1",
       "libxi6", "libglut3.12", "libtk8.6")
RECORD = {
    "openmhs": "0.9",
    "backend": "sim",
    "environment": {"platform": "linux/arm64", "base_image": "python:3.10-slim-bookworm", "python": "3.10",
                    "install": ["pip install ."], "constraints": ["pymunk<7"], "resolved": ["gymnasium==1.4.0"]},
    "upstream": {"commit": COMMIT},
    "gate": {"sdk_version": "0.9.0.dev0", "digest": GATE, "evidence_state": "contract_checked", "warnings": []},
    "fake_gate_digest": DIGEST,
    "checked_at": "2026-11-17",
}
_ENV_KEYS = ("MHS_DRIVERS", "MHS_SIM_HOME", "MHS_SIM_RUNTIME")


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _empty_tar() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w"):
        pass
    return buffer.getvalue()


def _mounts(argv: list[str]) -> list[str]:
    return [argv[index + 1] for index, item in enumerate(argv[:-1]) if item == "-v"]


def _envs(argv: list[str]) -> list[str]:
    return [argv[index + 1] for index, item in enumerate(argv[:-1]) if item == "-e"]


def _command(argv: list[str]) -> list[str]:
    for index, item in enumerate(argv):
        if str(item).startswith("openmhs-sim:"):
            return argv[index + 1:]
    raise AssertionError(argv)


def _has(argv: list[str], flag: str, value: str | None = None) -> bool:
    if value is None:
        return flag in argv
    return any(argv[index] == flag and index + 1 < len(argv) and argv[index + 1] == value
               for index in range(len(argv)))


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = {key: os.environ.pop(key, None) for key in _ENV_KEYS}
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "tree"
        (self.root / "MHS" / "sdk").mkdir(parents=True)
        self.pkg = self.root / "pkg"
        self.pkg.mkdir()
        (self.root / "upstream").mkdir()
        self.home = Path(self.tmp.name) / "home"
        self._write(copy.deepcopy(RECORD))
        self._result("pass", DIGEST)

    def tearDown(self) -> None:
        self.tmp.cleanup()
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _write(self, lock: dict[str, Any]) -> None:
        card = {"local_path": "upstream", "upstream": {"commit": lock["upstream"]["commit"]}}
        (self.pkg / "task.json").write_text(json.dumps(card), encoding="utf-8")
        (self.pkg / "sim.lock.json").write_text(json.dumps(lock), encoding="utf-8")

    def _result(self, status: str, digest: str) -> None:
        (self.pkg / "RESULT.json").write_text(
            json.dumps({"status": status, "gate": {"digest": digest}}), encoding="utf-8")

    def _lock(self, notes: str | None = None, **environment: Any) -> dict[str, Any]:
        lock = copy.deepcopy(RECORD)
        if notes is not None:
            lock["notes"] = notes
        lock["environment"].update(environment)
        return lock

    def _plan(self, notes: str | None = None, **environment: Any) -> dict[str, Any]:
        return plan(self.pkg, self._lock(notes, **environment), home=self.home)


class PlannerTests(_Case):
    def test_plan_starts_nothing_and_writes_nothing(self) -> None:
        def explode(*_args: Any, **_kwargs: Any) -> None:
            raise AssertionError("plan started a process")

        with patch("mhs.simenv.start_process", explode), patch("mhs.simenv.shutil.which", explode):
            planned = self._plan()
        self.assertFalse(self.home.exists())
        self.assertEqual(planned["package"], "pkg")
        self.assertEqual(planned["slug"], "pkg")
        self.assertTrue(planned["image"]["tag"].startswith("openmhs-sim:py3.10-"))
        self.assertNotIn("-amd64-", planned["image"]["tag"])
        self.assertNotIn("-x11-", planned["image"]["tag"])
        self.assertEqual(len(planned["image"]["tag"].rsplit("-", 1)[-1]), 12)

    def test_planning_a_fetched_companion_does_not_run_git(self) -> None:
        commit = "c" * 40
        name = "owner__repo@" + ("c" * 12)
        clone = self.root / "work" / "companions" / name
        clone.mkdir(parents=True)
        (clone / ".git").mkdir()
        (clone.parent / "LOCK.json").write_text("{}\n", encoding="utf-8")
        card = json.loads((self.pkg / "task.json").read_text(encoding="utf-8"))
        card["companions"] = [{
            "alias": "gz_sim",
            "package_id": "gh.example/helper",
            "commit": commit,
            "profile": "ros2-humble-gzsim6",
            "local_path": f"work/companions/{name}",
            "lock": "owner__repo@main",
            "ref": "main",
            "version_evidence": [{"side": "companion", "ref": "README.md:1", "token": "x"}],
        }]
        (self.pkg / "task.json").write_text(json.dumps(card), encoding="utf-8")

        def explode(*args: Any, **_kwargs: Any) -> None:
            raise AssertionError(f"plan ran a process: {args[:1]}")

        with patch("mhs.driver.upstream.subprocess.run", explode), \
             patch("mhs.driver.upstream.tempfile.mkdtemp", explode), \
             patch("mhs.simenv.start_process", explode):
            planned = plan(self.pkg, home=self.home)
        self.assertFalse(self.home.exists())
        resolved = clone.resolve()
        self.assertIn(f"{resolved}:{resolved}:ro", planned["gate"]["argv"])
        self.assertNotIn(f"{resolved}:{resolved}:ro", planned["serve"]["argv"])

    def test_a_companion_outside_its_source_root_is_a_warning(self) -> None:
        escaped = self.root / "escaped"
        escaped.mkdir()
        card = json.loads((self.pkg / "task.json").read_text(encoding="utf-8"))
        card["companions"] = [{
            "alias": "helper",
            "package_id": "gh.example/helper",
            "commit": "c" * 40,
            "profile": "ros2-humble-gzsim6",
            "local_path": "labs/../escaped",
            "version_evidence": [{"side": "companion", "ref": "README.md:1", "token": "x"}],
        }]
        (self.pkg / "task.json").write_text(json.dumps(card), encoding="utf-8")
        planned = plan(self.pkg, home=self.home)
        self.assertFalse(self.home.exists())
        resolved = escaped.resolve()
        self.assertNotIn(f"{resolved}:{resolved}:ro", planned["gate"]["argv"])
        self.assertTrue(
            any(".." in item and "labs/../escaped" in item for item in planned["warnings"]),
            planned["warnings"],
        )

    def test_companions_root_is_a_gate_argument_only_when_given(self) -> None:
        plain = self._plan()
        self.assertNotIn("--companions-root", plain["gate"]["argv"])
        root = self.root / "companions"
        given = plan(self.pkg, home=self.home, companions_root=root)
        self.assertIn("--companions-root", given["gate"]["argv"])
        self.assertIn(str(root.resolve()), given["gate"]["argv"])
        self.assertNotIn("--companions-root", given["serve"]["argv"])
        self.assertFalse(root.exists())
        self.assertFalse(self.home.exists())

    def test_a_plain_record(self) -> None:
        planned = self._plan()
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("FROM python:3.10-slim-bookworm", dockerfile)
        for key in ("PYTHONDONTWRITEBYTECODE=1", "PIP_DISABLE_PIP_VERSION_CHECK=1", "UV_LINK_MODE=copy",
                    "MUJOCO_GL=osmesa", "PYOPENGL_PLATFORM=osmesa", "SDL_VIDEODRIVER=dummy",
                    "SDL_AUDIODRIVER=dummy"):
            self.assertIn(key, dockerfile)
        self.assertIn("RUN pip install uv", dockerfile)
        self.assertNotIn("apt-get", dockerfile)
        self.assertIn("uv venv --python 3.10 /env", planned["install"]["script"])
        self.assertIn("uv pip install --python /env/bin/python -c /constraints.txt .", planned["install"]["script"])
        install, gate, served = planned["install"]["argv"], planned["gate"]["argv"], planned["serve"]["argv"]
        self.assertNotIn("run_env", planned)
        for argv in (install, gate, served):
            self.assertFalse(any(item.startswith(("MUJOCO_GL=", "PYOPENGL_PLATFORM=", "EGL_PLATFORM="))
                                 for item in _envs(argv)))
        self.assertFalse(_has(install, "--network"))
        self.assertFalse(_has(install, "--read-only"))
        self.assertEqual(_command(install), ["sh", "/src/.mhs-sim-install.sh"])
        self.assertIn("UV_INDEX_STRATEGY=unsafe-best-match", _envs(install))
        self.assertTrue(any(item.endswith(":/src") for item in _mounts(install)))
        self.assertTrue(any(item.endswith(":/env") for item in _mounts(install)))
        self.assertTrue(any(item.endswith("/constraints.txt:ro") for item in _mounts(install)))
        self.assertTrue(any(item.endswith(":/root/.cache/uv") for item in _mounts(install)))
        self.assertEqual(_command(gate)[:3], ["/env/bin/python", "-m", "mhs.driver"])
        self.assertIn("--backend", _command(gate))
        self.assertIn("sim", _command(gate))
        self.assertIn("--no-report", _command(gate))
        self.assertIn("--json", _command(gate))
        self.assertTrue(any(item.endswith(":/env:ro") for item in _mounts(gate)))
        pythonpath = next(item for item in _envs(gate) if item.startswith("PYTHONPATH="))
        self.assertEqual(pythonpath, f"PYTHONPATH={self.root.resolve()}/MHS/sdk/src")
        self.assertNotIn(":/src", pythonpath)
        self.assertIn("-i", served)
        self.assertNotIn("-t", served)
        self.assertTrue(_has(served, "--cpus", "2"))
        self.assertTrue(_has(served, "--memory", "2500m"))
        self.assertFalse(_has(gate, "--cpus"))
        self.assertNotIn("--memory", gate)
        self.assertEqual(_command(served)[:3], ["/env/bin/python", "-m", "mhs"])
        self.assertIn("--stdio", _command(served))
        self.assertIn("--state-dir", _command(served))
        self.assertIn("/state", _command(served))
        self.assertTrue(any(item.endswith(":/state") for item in _mounts(served)))

    def test_surfaceless_egl_reaches_gate_and_serve_through_run_env(self) -> None:
        run_env = {
            "MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "EGL_PLATFORM": "surfaceless",
            "LIBGL_ALWAYS_SOFTWARE": "1",
        }
        self._write(self._lock(run_env=run_env))
        plain = self._plan()
        overrides = [f"{name}={value}" for name, value in run_env.items()]
        for mode in ("stdio", "mcp"):
            with self.subTest(mode=mode):
                planned = plan(self.pkg, home=self.home, mode=mode)
                self.assertEqual(planned["run_env"], run_env)
                self.assertEqual(planned["image"], plain["image"])
                self.assertEqual(planned["install"], plain["install"])
                for step in ("gate", "serve"):
                    env = _envs(planned[step]["argv"])
                    self.assertEqual([item for item in env if item.split("=", 1)[0] in run_env], overrides)

    def test_xvfb_preserves_an_explicit_pyopengl_egl_override(self) -> None:
        planned = self._plan(display="xvfb", run_env={"PYOPENGL_PLATFORM": "egl"})
        for step in ("gate", "serve"):
            argv = planned[step]["argv"]
            self.assertIn("PYOPENGL_PLATFORM=egl", _envs(argv))
            command = _command(argv)
            self.assertEqual(command[:5], ["xvfb-run", "-a", "-s", "-screen 0 1280x1024x24", "/env/bin/python"])

    def test_pinned_git_dependency_adds_git_to_the_planned_image(self) -> None:
        requirement = f"sim-dep[render] @ git+https://example.invalid/Owner/repo.git@{'a' * 40}"
        planned = self._plan(install=["pip install numpy", f"pip install '{requirement}'"])
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("apt-get install", dockerfile)
        self.assertIn("git", dockerfile.split())
        self.assertNotEqual(planned["image"]["tag"], self._plan()["image"]["tag"])
        script = planned["install"]["script"]
        self.assertIn(f"-c /constraints.txt '{requirement}' >&2", script)
        self.assertIn("uv pip list --python /env/bin/python --format freeze", script)

    def test_gate_and_serve_have_no_network_and_install_is_the_only_one_with_one(self) -> None:
        planned = self._plan()
        install, gate, served = planned["install"]["argv"], planned["gate"]["argv"], planned["serve"]["argv"]
        self.assertFalse(_has(install, "--network", "none"))
        self.assertFalse(_has(install, "--read-only"))
        for argv in (gate, served):
            self.assertTrue(_has(argv, "--network", "none"), argv)
            self.assertIn("--read-only", argv)
            self.assertIn("--rm", argv)
            self.assertIn("/tmp:rw,size=2g", argv)
            self.assertIn("HOME=/tmp", _envs(argv))
        for forbidden in ("--allow-hardware", "--arm", "-p", "--publish"):
            self.assertNotIn(forbidden, served)
        self.assertNotIn("--mcp", _command(served))

    def test_a_display_record(self) -> None:
        planned = self._plan(display="xvfb", system_packages=["git"])
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("-x11-", planned["image"]["tag"])
        self.assertLess(dockerfile.index("\n      git"), dockerfile.index("\n      xvfb"))
        for name in X11:
            self.assertEqual(dockerfile.split().count(name), 1, name)
        self.assertIn("--no-install-recommends", dockerfile)
        gate, served = planned["gate"]["argv"], planned["serve"]["argv"]
        for argv in (gate, served):
            self.assertIn("--init", argv)
            self.assertIn("/var/lib/xkb:rw,size=16m", argv)
            command = _command(argv)
            self.assertEqual(command[:7], ["xvfb-run", "-a", "-s", "-screen 0 1280x1024x24", "env", "-u",
                                           "PYOPENGL_PLATFORM"])
        install = planned["install"]["argv"]
        self.assertNotIn("--init", install)
        self.assertNotIn("xvfb-run", _command(install))

    def test_a_writable_environment_record(self) -> None:
        planned = self._plan(writable_env=True)
        for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
            mounts = [item for item in _mounts(argv) if ":/env" in item]
            self.assertEqual(mounts, [item for item in mounts if item.endswith(":/env")])
            self.assertFalse(any(item.endswith(":/env:ro") for item in mounts))

    def test_a_source_on_path_record(self) -> None:
        planned = self._plan(source_on_path=True)
        for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
            self.assertTrue(any(item.endswith(":/src:ro") for item in _mounts(argv)))
            pythonpath = next(item for item in _envs(argv) if item.startswith("PYTHONPATH="))
            self.assertTrue(pythonpath.endswith(":/src"))

    def test_a_source_on_path_directory_is_used_by_gate_and_serve(self) -> None:
        directory = "projects/gym-kinova-gripper"
        for writable in (False, True):
            planned = self._plan(source_on_path=directory, writable_env=writable)
            export = f"{planned['paths']['src']}:/src" + ("" if writable else ":ro")
            for step in ("gate", "serve"):
                with self.subTest(writable=writable, step=step):
                    argv = planned[step]["argv"]
                    self.assertIn(export, _mounts(argv))
                    pythonpath = next(item for item in _envs(argv) if item.startswith("PYTHONPATH="))
                    self.assertEqual([entry for entry in pythonpath.split(":") if entry.startswith("/src")],
                                     [f"/src/{directory}"])
            with self.subTest(writable=writable):
                self.assertEqual(planned["settings"]["source_on_path"], directory)
                self.assertIn(f"source_on_path={directory}", format_plan(planned))

    def test_an_amd64_record(self) -> None:
        planned = self._plan(platform="linux/amd64")
        self.assertIn("-amd64-", planned["image"]["tag"])
        self.assertNotIn("-x11-", planned["image"]["tag"])
        for argv in (planned["install"]["argv"], planned["gate"]["argv"], planned["serve"]["argv"]):
            self.assertTrue(_has(argv, "--platform", "linux/amd64"))

    def test_schema_fields_and_the_legacy_notes_plan_the_same_containers(self) -> None:
        notes = ("the installed environment was writable during the gate: the upstream writes into its package. "
                 "The gate ran under Xvfb, a virtual display. "
                 "the source tree of the pinned commit is on PYTHONPATH")
        by_notes = self._plan(notes=notes)
        by_fields = self._plan(display="xvfb", writable_env=True, source_on_path=True)
        self.assertNotEqual(by_notes["record_digest"], by_fields["record_digest"])
        for key in ("dockerfile",):
            self.assertEqual(by_notes["image"][key], by_fields["image"][key])
        self.assertEqual(by_notes["image"]["tag"], by_fields["image"]["tag"])
        self.assertEqual(by_notes["install"]["script"], by_fields["install"]["script"])
        self.assertEqual(by_notes["install"]["argv"], by_fields["install"]["argv"])
        self.assertEqual(by_notes["gate"]["argv"], by_fields["gate"]["argv"])
        self.assertEqual(by_notes["serve"]["argv"], by_fields["serve"]["argv"])
        self.assertEqual(by_notes["settings"], by_fields["settings"])

    def test_a_false_field_wins_over_the_notes_phrase(self) -> None:
        notes = ("the installed environment was writable during the gate. "
                 "the source tree of the pinned commit is on PYTHONPATH")
        planned = self._plan(notes=notes, writable_env=False, source_on_path=False)
        self.assertFalse(planned["settings"]["writable_env"])
        self.assertFalse(planned["settings"]["source_on_path"])
        self.assertTrue(any(item.endswith(":/env:ro") for item in _mounts(planned["gate"]["argv"])))
        self.assertFalse(any(item.endswith(":/src:ro") for item in _mounts(planned["gate"]["argv"])))

    def test_build_env_is_passed_only_to_the_install_and_a_bad_key_is_refused(self) -> None:
        planned = self._plan(build_env={"SETUPTOOLS_SCM_PRETEND_VERSION": "1.2.3", "PBR_VERSION": "1.2.3"})
        self.assertIn("SETUPTOOLS_SCM_PRETEND_VERSION=1.2.3", _envs(planned["install"]["argv"]))
        self.assertIn("PBR_VERSION=1.2.3", _envs(planned["install"]["argv"]))
        self.assertFalse(any(item.startswith("PBR_VERSION=") for item in _envs(planned["gate"]["argv"])))
        self.assertFalse(any(item.startswith("SETUPTOOLS_") for item in _envs(planned["serve"]["argv"])))
        with self.assertRaises(SimUsage):
            self._plan(build_env={"PATH": "/tmp"})

    def test_a_changed_package_list_changes_the_image_tag(self) -> None:
        first = self._plan(system_packages=["git"])
        second = self._plan(system_packages=["git", "cmake"])
        self.assertNotEqual(first["image"]["tag"], second["image"]["tag"])
        self.assertIn("cmake", second["image"]["dockerfile"])

    def test_a_patch_python_uses_its_minor_and_a_different_base_image_is_a_warning(self) -> None:
        planned = self._plan(python="3.10.12", base_image="python:3.11-slim-bookworm")
        self.assertIn("FROM python:3.10-slim-bookworm", planned["image"]["dockerfile"])
        self.assertIn("uv venv --python 3.10 /env", planned["install"]["script"])
        self.assertTrue(any("base_image" in item for item in planned["warnings"]))

    def test_mcp_cpus_memory_and_site_limits(self) -> None:
        limits = self.root / "site-limits.json"
        limits.write_text("{}", encoding="utf-8")
        planned = plan(self.pkg, home=self.home, mode="mcp", cpus="4", memory="1g", site_limits=limits)
        command = _command(planned["serve"]["argv"])
        self.assertIn("--mcp", command)
        self.assertNotIn("--stdio", command)
        self.assertTrue(_has(planned["serve"]["argv"], "--cpus", "4"))
        self.assertTrue(_has(planned["serve"]["argv"], "--memory", "1g"))
        mounted = f"{limits.resolve()}:{limits.resolve()}:ro"
        self.assertIn(mounted, _mounts(planned["serve"]["argv"]))
        self.assertIn("--site-limits", command)
        self.assertIn(str(limits.resolve()), command)

    def test_record_memory_limits_the_gate_and_endpoint(self) -> None:
        planned = self._plan(resources={"memory_mb": 8192.0})
        for step in ("gate", "serve"):
            argv = planned[step]["argv"]
            self.assertEqual(argv.count("--memory"), 1)
            self.assertTrue(_has(argv, "--memory", "8192m"))
        self.assertNotIn("--memory", planned["install"]["argv"])

    def test_artifacts_appends_to_the_serve_command_and_the_default_plan_is_unchanged(self) -> None:
        # The tail is the in-container argv, written out so a change of every plan cannot compare equal.
        package = str(self.pkg.resolve())
        for mode in ("stdio", "mcp"):
            flag = "--mcp" if mode == "mcp" else "--stdio"
            tail = [
                "/env/bin/python", "-m", "mhs", "serve", package, "--backend", "sim", flag,
                "--state-dir", "/state",
            ]
            with self.subTest(mode=mode, artifacts=False):
                omitted = plan(self.pkg, home=self.home, mode=mode)
                same = plan(self.pkg, home=self.home, mode=mode, artifacts=False)
                self.assertEqual(_command(omitted["serve"]["argv"]), tail)
                self.assertEqual(_command(same["serve"]["argv"]), tail)
                self.assertNotIn("--artifacts", format_plan(omitted))
                self.assertNotIn("--artifacts", format_plan(same))
            with self.subTest(mode=mode, artifacts=True):
                given = plan(self.pkg, home=self.home, mode=mode, artifacts=True)
                self.assertEqual(_command(given["serve"]["argv"]), [*tail, "--artifacts"])
        limits = self.root / "site-limits.json"
        limits.write_text("{}\n", encoding="utf-8")
        cases: list[tuple[str, Path | None, dict[str, Any]]] = [
            ("stdio", None, {}),
            ("mcp", None, {}),
            ("stdio", limits, {}),
            ("mcp", limits, {}),
            ("stdio", None, {"display": "xvfb"}),
            ("mcp", limits, {"display": "xvfb"}),
        ]
        for mode, site, environment in cases:
            with self.subTest(mode=mode, site=site is not None, environment=sorted(environment)):
                lock = self._lock(**environment)
                baseline = plan(self.pkg, lock, home=self.home, mode=mode, site_limits=site)
                given = plan(self.pkg, lock, home=self.home, mode=mode, site_limits=site, artifacts=True)
                self.assertEqual(
                    given["serve"]["argv"],
                    [*baseline["serve"]["argv"], "--artifacts"],
                )
                self.assertEqual(given["gate"]["argv"], baseline["gate"]["argv"])
                self.assertEqual(given["install"]["argv"], baseline["install"]["argv"])
                self.assertEqual(given["record_digest"], baseline["record_digest"])
                command = _command(given["serve"]["argv"])
                self.assertEqual(command[-1:], ["--artifacts"])
                self.assertEqual(command.count("--artifacts"), 1)
                if site is not None:
                    self.assertLess(command.index("--site-limits"), command.index("--artifacts"))
                else:
                    self.assertNotIn("--site-limits", command)
                self.assertNotIn("--artifacts", format_plan(baseline))
                self.assertEqual(
                    format_plan(given),
                    format_plan(baseline).replace(
                        shlex.join(baseline["serve"]["argv"]),
                        shlex.join(given["serve"]["argv"]),
                        1,
                    ),
                )
        for name in ("TMPDIR", "TEMP", "TMP"):
            message = (
                f"--artifacts is refused for a record that sets {name}: "
                "the store must stay on the serve container's /tmp"
            )
            for value in ("/state", "", "anywhere"):
                for mode in ("stdio", "mcp"):
                    with self.subTest(name=name, value=value, mode=mode):
                        lock = self._lock(run_env={name: value, "ASSET_ROOT": "/assets/models"})
                        omitted = plan(self.pkg, lock, home=self.home, mode=mode)
                        self.assertNotIn("--artifacts", omitted["serve"]["argv"])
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
                        with self.assertRaises(SimError) as missing:
                            serve(self.pkg, home=self.home, mode=mode)
                        self.assertIn("no built environment", str(missing.exception))
        # Checked-in plan of one fixture. Nothing here runs git or reads another commit.
        fixture = {
            "openmhs": "0.9",
            "backend": "sim",
            "environment": {
                "platform": "linux/arm64",
                "base_image": "python:3.10-slim-bookworm",
                "python": "3.10",
                "install": ["pip install ."],
                "constraints": ["pymunk<7"],
                "resolved": ["gymnasium==1.4.0"],
            },
            "upstream": {"commit": "a" * 40},
            "gate": {
                "sdk_version": "0.9.0.dev0",
                "digest": "sha256:" + "c" * 64,
                "evidence_state": "contract_checked",
                "warnings": [],
            },
            "fake_gate_digest": "sha256:" + "b" * 64,
            "checked_at": "2026-11-17",
        }
        bare = plan(self.pkg, fixture, home=self.home, mode="stdio")
        self.assertEqual(
            bare["record_digest"],
            "sha256:b906294650caf6dbefad49dcb46ed46244e57b81427c6b2f167832189c1e8a83",
        )
        package = str(self.pkg.resolve())
        tail = [
            "/env/bin/python", "-m", "mhs", "serve", package, "--backend", "sim", "--stdio",
            "--state-dir", "/state",
        ]
        for name in ("TMPDIR", "TEMP", "TMP"):
            with self.subTest(variable=name):
                recorded = copy.deepcopy(fixture)
                recorded["environment"]["run_env"] = {name: "/state"}
                omitted = plan(self.pkg, recorded, home=self.home, mode="stdio")
                endpoint = _command(omitted["serve"]["argv"])
                self.assertEqual(endpoint, tail)
                self.assertNotIn("--artifacts", endpoint)
                self.assertEqual(_envs(omitted["serve"]["argv"]).count(f"{name}=/state"), 1)
        # tempfile tries TMPDIR, then TEMP, then TMP. The message names the first that is set.
        ranked = self._lock(run_env={"TMP": "/state", "TEMP": "", "TMPDIR": "anywhere"})
        with self.assertRaises(SimUsage) as first:
            plan(self.pkg, ranked, home=self.home, artifacts=True)
        self.assertEqual(
            str(first.exception),
            "--artifacts is refused for a record that sets TMPDIR: "
            "the store must stay on the serve container's /tmp",
        )

    def test_a_symlink_clone_is_mounted_at_the_path_the_gate_resolves(self) -> None:
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        link = self.root / "upstream"
        link.rmdir()
        link.symlink_to(outside)
        planned = self._plan()
        resolved = str(outside.resolve())
        for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
            self.assertIn(f"{resolved}:{resolved}:ro", _mounts(argv))
            symlink_path = self.root.resolve() / "upstream"
            self.assertTrue(symlink_path.is_symlink())
            self.assertFalse(any(item.startswith(f"{symlink_path}:") for item in _mounts(argv)))
            self.assertIn(f"{self.root.resolve()}:{self.root.resolve()}:ro", _mounts(argv))

    def test_the_runtime_name_comes_from_the_flag_or_the_environment(self) -> None:
        self.assertEqual(self._plan()["install"]["argv"][0], "docker")
        os.environ["MHS_SIM_RUNTIME"] = "podman"
        self.assertEqual(plan(self.pkg, home=self.home)["gate"]["argv"][0], "podman")
        self.assertEqual(plan(self.pkg, home=self.home, runtime="docker")["serve"]["argv"][0], "docker")


class InstallScriptTests(unittest.TestCase):
    def _run(self, commands: list[str], *, fail: str = "", fail_python: bool = False) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        script = install_script("3.10", commands)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            log = root / "log"
            (bindir / "uv").write_text(
                "#!/bin/sh\n"
                "printf '%s\\n' \"$(basename \"$0\") $*\" >> \"$LOG\"\n"
                "if [ -n \"${FAIL:-}\" ] && [ \"$(basename \"$0\") $*\" = \"$FAIL\" ]; then\n"
                "  exit 1\n"
                "fi\n"
                "exit 0\n",
                encoding="utf-8",
            )
            (bindir / "python").write_text(
                "#!/bin/sh\n"
                "printf '%s\\n' \"python $*\" >> \"$LOG\"\n"
                "if [ \"${FAIL_PYTHON:-}\" = 1 ]; then\n"
                "  exit 1\n"
                "fi\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for name in ("uv", "python"):
                (bindir / name).chmod((bindir / name).stat().st_mode | stat.S_IEXEC)
            path = root / "install.sh"
            path.write_text(script, encoding="utf-8")
            env = os.environ.copy()
            env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
            env["LOG"] = str(log)
            env["FAIL"] = fail
            env["FAIL_PYTHON"] = "1" if fail_python else "0"
            result = subprocess.run(["sh", str(path)], env=env, capture_output=True, text=True, check=False)
            lines = log.read_text(encoding="utf-8").splitlines() if log.is_file() else []
            return result, lines

    def test_pip_install_is_rewritten_and_every_command_is_checked(self) -> None:
        script = install_script("3.10", ["pip install .", "pip install 'pkg[extra]==1.2'",
                                         "pip install -r requirements.txt"])
        self.assertEqual(script.count("|| fail"), 5)  # venv, three installs, freeze
        self.assertNotIn("if !", script)
        self.assertNotIn("sh -c", script)
        self.assertIn("uv pip install --python /env/bin/python -c /constraints.txt .", script)
        self.assertIn("'pkg[extra]==1.2'", script)
        self.assertIn("-c /constraints.txt -r requirements.txt", script)
        self.assertTrue(script.strip().endswith("|| fail 'uv pip freeze --python /env/bin/python'"))

    def test_only_pip_install_with_plain_arguments_is_run(self) -> None:
        # The list runs in a container that has a network: a record cannot run another program, name another
        # index, fetch a URL or reach outside the source tree.
        for refused in (
            "python setup.py build",
            "curl https://example.invalid/x | sh",
            "pip download pkg",
            "pip install",
            "pip install --index-url https://example.invalid/simple pkg",
            "pip install --extra-index-url=https://example.invalid/simple pkg",
            "pip install --trusted-host example.invalid pkg",
            "pip install https://example.invalid/pkg.whl",
            "pip install git+https://example.invalid/repo.git",
            "pip install -r /etc/requirements.txt",
            "pip install -r ../outside.txt",
            "pip install -e ~/elsewhere",
            "pip install -r",
        ):
            with self.subTest(refused=refused), self.assertRaises(SimUsage):
                install_script("3.10", [refused])
        for allowed in ("pip install .", "pip install -e .", "pip install --no-build-isolation .",
                        "pip install --no-deps 'a==1' b", "pip install -r requirements/sim.txt",
                        "pip install --only-binary=:all: numpy"):
            with self.subTest(allowed=allowed):
                self.assertIn("uv pip install", install_script("3.10", [allowed]))

    def test_the_interpreter_check_accepts_the_link_uv_venv_makes(self) -> None:
        # `uv venv` links <env>/bin/python to the image's interpreter, which exists only inside the container: on
        # the host the link is dangling. A real build failed on 2026-11-28 because the check followed the link.
        from mhs.simenv import _has_interpreter

        with tempfile.TemporaryDirectory() as tmp:
            env_dir = Path(tmp) / "env"
            (env_dir / "bin").mkdir(parents=True)
            self.assertFalse(_has_interpreter(env_dir))
            (env_dir / "bin" / "python").symlink_to("/usr/local/bin/python3.10-only-in-the-image")
            self.assertFalse((env_dir / "bin" / "python").is_file())
            self.assertTrue(_has_interpreter(env_dir))

    def test_a_failing_install_command_fails_the_script_and_stops_it(self) -> None:
        first = "uv pip install --python /env/bin/python -c /constraints.txt ."
        second = "uv pip install --python /env/bin/python -c /constraints.txt pkg[extra]==1.2"
        failed, lines = self._run(["pip install .", "pip install 'pkg[extra]==1.2'"], fail=first)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(lines, ["uv venv --python 3.10 /env", first])
        self.assertNotIn("uv pip freeze --python /env/bin/python", lines)
        third = "uv pip install --python /env/bin/python -c /constraints.txt -r requirements.txt"
        later, lines = self._run(["pip install .", "pip install 'pkg[extra]==1.2'",
                                  "pip install -r requirements.txt"], fail=second)
        self.assertNotEqual(later.returncode, 0)
        self.assertIn(first, lines)
        self.assertIn(second, lines)
        self.assertNotIn(third, lines)
        self.assertNotIn("uv pip freeze --python /env/bin/python", lines)

    def test_a_script_whose_commands_succeed_ends_with_the_freeze(self) -> None:
        result, lines = self._run(["pip install .", "pip install -r requirements.txt"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(lines[-1], "uv pip freeze --python /env/bin/python")
        self.assertIn("uv pip install --python /env/bin/python -c /constraints.txt -r requirements.txt", lines)


class _Runner:
    """Stand-in for docker and git. Records every argv and returns what the test configured."""

    def __init__(self, *, head: str = COMMIT, status: str = "", tar: bytes | None = None,
                 install_code: int = 0, install_stdout: str = "gymnasium==1.4.0\n",
                 gate_code: int = 0, gate_stdout: str = "", image_present: bool = True,
                 create_python: bool = True, source_ok: bool = True) -> None:
        self.calls: list[list[str]] = []
        self.head = head
        self.status = status
        self.tar = _empty_tar() if tar is None else tar
        self.install_code = install_code
        self.install_stdout = install_stdout
        self.gate_code = gate_code
        self.gate_stdout = gate_stdout
        self.image_present = image_present
        self.create_python = create_python
        self.source_ok = source_ok
        self.build_input: bytes | None = None
        self.replaced: list[str] | None = None

    def __call__(self, argv: list[str], *, replace: bool = False, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        argv = [str(item) for item in argv]
        self.calls.append(argv)
        if replace:
            self.replaced = argv
            return subprocess.CompletedProcess(argv, 0)
        if argv[0] == "git":
            return self._git(argv, bool(kwargs.get("text", True)))
        if len(argv) > 1 and argv[1] == "image":
            return subprocess.CompletedProcess(argv, 0 if self.image_present else 1, "", "missing")
        if len(argv) > 1 and argv[1] == "build":
            self.build_input = kwargs.get("input")
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        if argv[-2:] == ["sh", "/src/.mhs-sim-install.sh"]:
            if self.install_code == 0 and self.create_python:
                for item in argv:
                    if item.endswith(":/env"):
                        env = Path(item[: -len(":/env")])
                        (env / "bin").mkdir(parents=True, exist_ok=True)
                        (env / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, self.install_code, self.install_stdout, "boom" if self.install_code else "")
        if "mhs.driver" in argv:
            return subprocess.CompletedProcess(argv, self.gate_code, self.gate_stdout, "")
        raise AssertionError(argv)

    def _git(self, argv: list[str], text: bool) -> subprocess.CompletedProcess[Any]:
        def done(code: int, out: str) -> subprocess.CompletedProcess[Any]:
            payload: Any = out if text else out.encode()
            return subprocess.CompletedProcess(argv, code, payload, "" if text else b"")

        if "--verify" in argv:
            return done(0 if self.source_ok else 1, COMMIT + "\n" if self.source_ok else "")
        if "status" in argv:
            return done(0, self.status)
        if "archive" in argv:
            blob = self.tar
            return subprocess.CompletedProcess(argv, 0, blob if not text else blob.decode("latin1"), b"")
        if "ls-tree" in argv:
            return done(0, "")
        if "rev-parse" in argv:
            return done(0, self.head + "\n")
        return done(1, "")


class BuildTests(_Case):
    def _build(self, runner: _Runner, **kwargs: Any) -> dict[str, Any]:
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            return build(self.pkg, home=self.home, runtime="docker", **kwargs)

    def test_a_missing_runtime_fails_before_any_build_record(self) -> None:
        with patch("mhs.simenv.shutil.which", return_value=None):
            with self.assertRaises(SimError) as caught:
                build(self.pkg, home=self.home, runtime="podman")
        self.assertIn("podman", str(caught.exception))
        self.assertIn("MHS_SIM_RUNTIME", str(caught.exception))
        self.assertFalse(self.home.exists())

    def test_a_missing_clone_names_the_fetch_command_and_records_the_failure(self) -> None:
        (self.root / "upstream").rmdir()
        runner = _Runner()
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            with self.assertRaises(SimError) as caught:
                build(self.pkg, home=self.home, runtime="docker")
        self.assertIn(fetch_command(self.pkg), str(caught.exception))
        self.assertEqual(runner.calls, [])
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        self.assertEqual(saved["step"], "clone")
        self.assertTrue(Path(saved["log"]).is_file())

    def test_the_wrong_commit_fails_the_build_and_local_changes_are_a_warning(self) -> None:
        with self.assertRaises(SimError) as caught:
            self._build(_Runner(head=OTHER))
        self.assertIn("does not reset", str(caught.exception))
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        # The export is `git archive` of the pinned commit, so a changed tracked file never reaches the
        # environment; the gate decides about the paths the package reads. Three recorded packages have such a
        # file in their clone (a mesh) and build all the same.
        runner = _Runner(status=" M meshes/base.dae\n M README\n", gate_stdout=json.dumps({"passed": True}))
        built = self._build(runner)
        self.assertTrue(built["ok"])
        notes = [item for item in built["warnings"] if "local changes" in item]
        self.assertEqual(len(notes), 1)
        self.assertIn("meshes/base.dae", notes[0])

    def test_gitlinks_are_listed_at_every_depth_of_the_tree(self) -> None:
        # A stubbed `git ls-tree` cannot tell `-r` from its absence, so this runs git itself: a gitlink in a
        # subdirectory (robohive/simhive/Adroit) is listed only by a recursive ls-tree. Without -r every such
        # submodule was exported as an empty directory and the package's simulator assets were missing.
        import shutil as _shutil

        if _shutil.which("git") is None:
            self.skipTest("git is not installed")

        def git(cwd: Path, *args: str) -> str:
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            done = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True)
            return done.stdout.strip()

        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp) / "outer"
            inner = outer / "pkg" / "assets" / "sub"
            inner.mkdir(parents=True)
            git(inner, "init", "-q")
            (inner / "model.xml").write_text("<mujoco/>\n", encoding="utf-8")
            git(inner, "add", "model.xml")
            git(inner, "commit", "-q", "-m", "inner")
            inner_commit = git(inner, "rev-parse", "HEAD")
            git(outer, "init", "-q")
            (outer / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            git(outer, "add", "pkg/__init__.py")
            git(outer, "update-index", "--add", "--cacheinfo", f"160000,{inner_commit},pkg/assets/sub")
            git(outer, "commit", "-q", "-m", "outer")
            outer_commit = git(outer, "rev-parse", "HEAD")
            from mhs.simenv import _gitlinks

            self.assertEqual(_gitlinks(outer, outer_commit), [("pkg/assets/sub", inner_commit)])
            dest = Path(tmp) / "export"
            self.assertEqual(export_source(outer, outer_commit, dest), [])
            self.assertTrue((dest / "pkg" / "__init__.py").is_file())
            self.assertEqual((dest / "pkg" / "assets" / "sub" / "model.xml").read_text(encoding="utf-8"),
                             "<mujoco/>\n")

    def test_the_export_does_not_run_the_lfs_smudge_filter(self) -> None:
        # git-lfs configures a smudge filter that `git archive` runs. With it the export held object contents on a
        # host that had git-lfs and the objects (2026-11-28, seven recorded packages) and pointer files anywhere
        # else, and a missing object made the filter download into the clone. The export must hold the committed
        # blob on every host; fetch_lfs replaces it afterwards, digest by digest. Runs git itself: a stub cannot
        # tell whether a filter ran.
        import shutil as _shutil

        if _shutil.which("git") is None:
            self.skipTest("git is not installed")

        def git(cwd: Path, *args: str) -> str:
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            done = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True)
            return done.stdout.strip()

        pointer = ("version https://git-lfs.github.com/spec/v1\n"
                   "oid sha256:" + "ab" * 32 + "\nsize 4\n")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            git(repo, "init", "-q")
            (repo / ".gitattributes").write_text("*.bin filter=lfs -text\n", encoding="utf-8")
            (repo / "mesh.bin").write_text(pointer, encoding="utf-8")
            git(repo, "add", ".gitattributes", "mesh.bin")
            git(repo, "commit", "-q", "-m", "pointer")
            commit = git(repo, "rev-parse", "HEAD")
            # a required smudge filter in the clone's own config, as `git lfs install --local` writes it; this one
            # rewrites every filtered file, so a filtered export is visible
            git(repo, "config", "filter.lfs.smudge", "sh -c 'cat >/dev/null; printf SMUDGED'")
            git(repo, "config", "filter.lfs.required", "true")
            plain = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit], capture_output=True,
                                   check=True, env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull,
                                                        GIT_CONFIG_SYSTEM=os.devnull))
            self.assertIn(b"SMUDGED", plain.stdout)   # the hazard is real with this git: a plain archive is filtered
            dest = Path(tmp) / "export"
            self.assertEqual(export_source(repo, commit, dest), [])
            self.assertEqual((dest / "mesh.bin").read_text(encoding="utf-8"), pointer)

    def test_a_link_that_points_outside_the_tree_is_left_out_of_the_export(self) -> None:
        # hanshangzhu/collab_qrc has jetson_ws/src/CMakeLists.txt -> /opt/ros/...: the export stopped with a
        # traceback (tarfile.AbsoluteLinkError). Such a link is not created and is reported.
        from mhs.simenv import _extract

        blob = io.BytesIO()
        with tarfile.open(fileobj=blob, mode="w") as tar:
            def add(name: str, kind: bytes, link: str = "", data: bytes = b"") -> None:
                info = tarfile.TarInfo(name)
                info.type, info.linkname, info.size = kind, link, len(data)
                tar.addfile(info, io.BytesIO(data) if data else None)

            add("ws/src/file.txt", tarfile.REGTYPE, data=b"x")
            add("ws/src/CMakeLists.txt", tarfile.SYMTYPE, "/opt/ros/toplevel.cmake")
            add("ws/up", tarfile.SYMTYPE, "../../outside")
            add("ws/inside", tarfile.SYMTYPE, "src/file.txt")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "export"
            left_out = _extract(blob.getvalue(), dest)
            self.assertEqual(left_out, ["ws/src/CMakeLists.txt -> /opt/ros/toplevel.cmake", "ws/up -> ../../outside"])
            self.assertTrue((dest / "ws" / "src" / "file.txt").is_file())
            self.assertFalse(os.path.lexists(dest / "ws" / "src" / "CMakeLists.txt"))
            self.assertFalse(os.path.lexists(dest / "ws" / "up"))
            self.assertTrue((dest / "ws" / "inside").is_symlink())

    def test_a_failing_install_fails_the_build_and_the_gate_does_not_run(self) -> None:
        runner = _Runner(install_code=1, image_present=False)
        with self.assertRaises(SimError) as caught:
            self._build(runner)
        self.assertIn("install exited 1", str(caught.exception))
        self.assertFalse(any("mhs.driver" in argv for argv in runner.calls))
        built = next(argv for argv in runner.calls if len(argv) > 1 and argv[1] == "build")
        self.assertEqual(built[-1], "-")
        self.assertTrue(_has(built, "--platform", "linux/arm64"))
        planned = plan(self.pkg, home=self.home)
        self.assertEqual(runner.build_input, planned["image"]["dockerfile"].encode())
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        self.assertEqual(saved["step"], "install")
        self.assertIn("boom", Path(saved["log"]).read_text(encoding="utf-8"))

    def test_an_install_that_creates_no_interpreter_fails(self) -> None:
        with self.assertRaises(SimError) as caught:
            self._build(_Runner(create_python=False))
        self.assertIn("/env/bin/python", str(caught.exception))

    def test_a_failing_gate_fails_the_build(self) -> None:
        report = json.dumps({"passed": False, "failed": ["G5"]})
        with self.assertRaises(SimError) as caught:
            self._build(_Runner(gate_code=1, gate_stdout=report))
        self.assertIn("the gate exited 1", str(caught.exception))
        self.assertIn("G5", str(caught.exception))
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        self.assertEqual(saved["step"], "gate")

    def test_a_pass_with_another_digest_is_built_and_freeze_differences_are_warnings(self) -> None:
        runner = _Runner(install_stdout="other==1.0\n", gate_stdout=json.dumps({"passed": True, "gates": []}))
        err = io.StringIO()
        with redirect_stderr(err):
            document = self._build(runner)
        self.assertTrue(document["ok"])
        self.assertEqual(document["gate"]["note"], "passed, digest differs")
        text = err.getvalue()
        self.assertIn("passed, digest differs", text)
        self.assertIn("installed but not in the record: other==1.0", text)
        self.assertIn("recorded but not installed: gymnasium==1.4.0", text)
        self.assertEqual(document["warnings"], [
            "installed but not in the record: other==1.0",
            "recorded but not installed: gymnasium==1.4.0",
        ])

    def test_a_record_of_an_earlier_sdk_is_compared_by_its_findings(self) -> None:
        # gate.digest covers the SDK version, so every record made before a release has another digest after it
        report = {"passed": True, "sdk_version": "0.0.2", "gates": [{"id": "G1", "status": "pass", "findings": []}]}
        path = self.pkg / "sim.lock.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        record["gate"].update(sdk_version="0.0.1", digest=stable_digest({**report, "sdk_version": "0.0.1"}))
        path.write_text(json.dumps(record), encoding="utf-8")
        changed = {**report, "gates": [{"id": "G1", "status": "warn", "findings": []}]}
        for found, note in ((report, "passed, same findings as the record"), (changed, "passed, digest differs")):
            err = io.StringIO()
            with redirect_stderr(err):
                document = self._build(_Runner(gate_stdout=json.dumps(found)), rebuild=True)
            self.assertEqual(document["gate"]["note"], note)
            self.assertEqual(document["gate"]["digest"], stable_digest(found))
            self.assertIn(note, err.getvalue())

    def test_build_json_keeps_stdout_to_the_document(self) -> None:
        report = {"passed": True, "gates": [{"id": "G1", "duration_ms": 3, "status": "pass"}]}
        lock = self._lock()
        lock["gate"]["digest"] = stable_digest(report)
        self._write(lock)
        runner = _Runner(install_stdout="other==1\n", gate_stdout=json.dumps(report))
        args = type("A", (), {})()
        args.sim_command = "build"
        args.package = str(self.pkg)
        args.home = str(self.home)
        args.runtime = "docker"
        args.json = True
        args.source = None
        args.rebuild = False
        out, err = io.StringIO(), io.StringIO()
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner), \
             redirect_stdout(out), redirect_stderr(err):
            code = execute(args)
        self.assertEqual(code, 0)
        document = json.loads(out.getvalue())
        self.assertTrue(document["ok"])
        self.assertEqual(document["gate"]["note"], "passed")
        self.assertIn("warning:", err.getvalue())
        self.assertNotIn("warning:", out.getvalue())

    def test_a_build_is_reused_only_for_the_same_record_image_and_commit(self) -> None:
        report = {"passed": True, "gates": []}
        lock = self._lock()
        lock["gate"]["digest"] = stable_digest(report)
        self._write(lock)
        runner = _Runner(gate_stdout=json.dumps(report))
        with redirect_stderr(io.StringIO()):
            first = self._build(runner)
        self.assertTrue(first["ok"])
        runner.calls.clear()
        err = io.StringIO()
        with redirect_stderr(err):
            second = self._build(runner)
        self.assertEqual(second["record_digest"], first["record_digest"])
        self.assertIn("already built", err.getvalue())
        self.assertFalse(any(argv[-2:] == ["sh", "/src/.mhs-sim-install.sh"] for argv in runner.calls))
        runner.calls.clear()
        with redirect_stderr(io.StringIO()):
            self._build(runner, rebuild=True)
        self.assertTrue(any(argv[-2:] == ["sh", "/src/.mhs-sim-install.sh"] for argv in runner.calls))
        lock["upstream"]["commit"] = OTHER
        self._write(lock)
        runner.calls.clear()
        with self.assertRaises(SimError):
            self._build(runner)
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        self.assertNotEqual(saved["record_digest"], first["record_digest"])

    def test_source_is_export_only_and_a_bad_archive_fails_the_build(self) -> None:
        other = Path(self.tmp.name) / "other-clone"
        other.mkdir()
        runner = _Runner(source_ok=False)
        with self.assertRaises(SimError) as caught:
            self._build(runner, source=other)
        self.assertIn("does not hold commit", str(caught.exception))
        runner = _Runner(tar=b"not a tar")
        with self.assertRaises(SimError) as caught:
            self._build(runner)
        self.assertIn("not a tar", str(caught.exception))
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["ok"])
        self.assertEqual(saved["step"], "export")
        runner = _Runner(gate_stdout=json.dumps({"passed": True}))
        with redirect_stderr(io.StringIO()):
            self._build(runner, source=other)
        archived = [argv[argv.index("-C") + 1] for argv in runner.calls if argv[0] == "git" and "archive" in argv]
        self.assertEqual(archived, [str(other.resolve())])


class ExportTests(_Case):
    def test_checked_out_submodules_are_exported_two_levels_deep(self) -> None:
        top, sub, nested, deep = ("1" * 40, "2" * 40, "3" * 40, "4" * 40)
        (self.root / "upstream" / "libs" / "a" / "nested").mkdir(parents=True)
        (self.root / "upstream" / "libs" / "a" / ".git").write_text("gitdir: a\n", encoding="utf-8")
        (self.root / "upstream" / "libs" / "a" / "nested" / ".git").write_text("gitdir: n\n", encoding="utf-8")
        (self.root / "upstream" / "libs" / "a" / "nested" / "deeper").mkdir()
        (self.root / "upstream" / "libs" / "a" / "nested" / "deeper" / ".git").write_text("gitdir: d\n", encoding="utf-8")
        blobs = {top: _tar({"README": b"top"}), sub: _tar({"from-sub": b"s"}),
                 nested: _tar({"from-nested": b"n"}), deep: _tar({"too-deep": b"d"})}
        trees = {top: f"160000 commit {sub}\tlibs/a\n", sub: f"160000 commit {nested}\tnested\n",
                 nested: f"160000 commit {deep}\tdeeper\n"}
        archived: list[str] = []

        def fake(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
            argv = [str(item) for item in argv]
            text = bool(kwargs.get("text", True))
            commit = argv[-1]
            if "archive" in argv:
                archived.append(commit)
                blob = blobs[commit]
                return subprocess.CompletedProcess(argv, 0, blob if not text else blob.decode("latin1"), b"")
            if "ls-tree" in argv:
                return subprocess.CompletedProcess(argv, 0, trees.get(commit, ""), "")
            if "rev-parse" in argv:
                cwd = argv[argv.index("-C") + 1]
                head = nested if cwd.endswith("nested") else sub
                return subprocess.CompletedProcess(argv, 0, head + "\n", "")
            raise AssertionError(argv)

        dest = Path(self.tmp.name) / "export"
        with patch("mhs.simenv.start_process", fake):
            export_source(self.root / "upstream", top, dest)
        self.assertEqual((dest / "README").read_bytes(), b"top")
        self.assertEqual((dest / "libs" / "a" / "from-sub").read_bytes(), b"s")
        self.assertEqual((dest / "libs" / "a" / "nested" / "from-nested").read_bytes(), b"n")
        self.assertFalse((dest / "libs" / "a" / "nested" / "deeper").exists())
        self.assertEqual(archived, [top, sub, nested])
        self.assertNotIn(deep, archived)

    def test_a_submodule_at_the_wrong_commit_fails_and_one_not_checked_out_is_skipped(self) -> None:
        top, sub = "5" * 40, "6" * 40
        (self.root / "upstream" / "libs" / "a").mkdir(parents=True)
        (self.root / "upstream" / "libs" / "a" / ".git").write_text("gitdir: a\n", encoding="utf-8")

        def fake(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
            argv = [str(item) for item in argv]
            text = bool(kwargs.get("text", True))
            if "archive" in argv:
                blob = _tar({"README": b"x"})
                return subprocess.CompletedProcess(argv, 0, blob if not text else blob.decode("latin1"), b"")
            if "ls-tree" in argv:
                line = f"160000 commit {sub}\tlibs/a\n" if argv[-1] == top else ""
                return subprocess.CompletedProcess(argv, 0, line, "")
            if "rev-parse" in argv:
                return subprocess.CompletedProcess(argv, 0, "f" * 40 + "\n", "")
            raise AssertionError(argv)

        dest = Path(self.tmp.name) / "export"
        with patch("mhs.simenv.start_process", fake):
            with self.assertRaises(SimError) as caught:
                export_source(self.root / "upstream", top, dest)
        self.assertIn("not its gitlink", str(caught.exception))
        (self.root / "upstream" / "libs" / "a" / ".git").unlink()

        def skipped(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
            argv = [str(item) for item in argv]
            text = bool(kwargs.get("text", True))
            if "archive" in argv:
                blob = _tar({"README": b"only"})
                return subprocess.CompletedProcess(argv, 0, blob if not text else blob.decode("latin1"), b"")
            if "ls-tree" in argv:
                line = f"160000 commit {sub}\tlibs/a\n" if argv[-1] == top else ""
                return subprocess.CompletedProcess(argv, 0, line, "")
            raise AssertionError(argv)

        dest2 = Path(self.tmp.name) / "export-2"
        with patch("mhs.simenv.start_process", skipped):
            export_source(self.root / "upstream", top, dest2)
        self.assertEqual((dest2 / "README").read_bytes(), b"only")
        self.assertFalse((dest2 / "libs" / "a" / "README").exists())

    def test_an_archive_member_that_leaves_the_export_is_refused(self) -> None:
        def fake(argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[Any]:
            return subprocess.CompletedProcess([str(item) for item in argv], 0, _tar({"../evil": b"no"}), b"")

        dest = Path(self.tmp.name) / "export"
        with patch("mhs.simenv.start_process", fake):
            with self.assertRaises(SimError) as caught:
                export_source(self.root / "upstream", COMMIT, dest)
        self.assertIn("leaves the export", str(caught.exception))
        self.assertFalse((Path(self.tmp.name) / "evil").exists())


class ServeTests(_Case):
    def _which_explodes(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("the runtime was looked up")

    def _record(self, *, digest: str | None = None, ok: bool = True, error: str | None = None,
                image: str | None = None) -> None:
        planned = plan(self.pkg, home=self.home)
        (self.home / "build").mkdir(parents=True)
        document = {
            "ok": ok, "package": "pkg", "package_dir": str(self.pkg), "slug": "pkg",
            "record_digest": planned["record_digest"] if digest is None else digest,
            "image": planned["image"]["tag"] if image is None else image,
            "upstream_commit": COMMIT, "error": error, "log": None,
        }
        (self.home / "build" / "pkg.json").write_text(json.dumps(document), encoding="utf-8")

    def test_serve_refuses_a_stale_record(self) -> None:
        self._result("blocked", DIGEST)
        with patch("mhs.simenv.shutil.which", self._which_explodes):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home)
        self.assertIn("stale", str(caught.exception))
        self.assertIn("RESULT.json does not say pass", str(caught.exception))

    def test_serve_refuses_when_nothing_was_built(self) -> None:
        with patch("mhs.simenv.shutil.which", self._which_explodes):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home)
        self.assertIn("no built environment", str(caught.exception))

    def test_serve_refuses_a_build_for_another_record_digest(self) -> None:
        self._record(digest="sha256:" + "0" * 64, ok=False, error="install exploded")
        with patch("mhs.simenv.shutil.which", self._which_explodes):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home)
        self.assertIn("different record digest", str(caught.exception))
        self.assertNotIn("install exploded", str(caught.exception))

    def test_serve_refuses_a_failed_build(self) -> None:
        self._record(ok=False, error="install exploded")
        with patch("mhs.simenv.shutil.which", self._which_explodes):
            with self.assertRaises(SimError) as caught:
                serve(self.pkg, home=self.home)
        self.assertIn("failed", str(caught.exception))
        self.assertIn("install exploded", str(caught.exception))

    def test_cli_serve_uses_record_memory_unless_explicitly_overridden(self) -> None:
        self._write(self._lock(resources={"memory_mb": 8192}))
        self._record()
        interpreter = self.home / "env" / "pkg" / "bin" / "python"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("#!/bin/sh\n", encoding="utf-8")
        argv = ["sim", "serve", str(self.pkg), "--home", str(self.home)]
        for flags, expected in (([], "8192m"), (["--memory", "2500m"], "2500m")):
            with self.subTest(flags=flags):
                runner = _Runner()
                with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
                     patch("mhs.simenv.start_process", runner):
                    self.assertEqual(main([*argv, *flags]), 0)
                self.assertTrue(_has(runner.replaced or [], "--memory", expected))

    def test_serve_replaces_the_process_with_the_container_and_writes_nothing(self) -> None:
        self._record()
        (self.home / "env" / "pkg" / "bin").mkdir(parents=True)
        (self.home / "env" / "pkg" / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
        runner = _Runner()
        out = io.StringIO()
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner), redirect_stdout(out):
            code = serve(self.pkg, home=self.home)
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIsNotNone(runner.replaced)
        argv = runner.replaced or []
        self.assertTrue(_has(argv, "--network", "none"))
        self.assertIn("--read-only", argv)
        self.assertIn("-i", argv)
        for forbidden in ("--allow-hardware", "--arm", "-p", "--publish"):
            self.assertNotIn(forbidden, argv)
        self.assertTrue((self.home / "state" / "pkg").is_dir())
        self.assertFalse((self.home / "build" / "inputs").exists())
        plain = _command(argv)
        self.assertNotIn("--artifacts", plain)
        self.assertFalse(any(item.startswith("TMPDIR=") for item in _envs(argv)))
        with_artifacts = _Runner()
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", with_artifacts), redirect_stdout(io.StringIO()):
            code = serve(self.pkg, home=self.home, artifacts=True)
        self.assertEqual(code, 0)
        armed = with_artifacts.replaced or []
        self.assertEqual(_command(armed)[-1:], ["--artifacts"])
        self.assertFalse(any(item.startswith("TMPDIR=") for item in _envs(armed)))
        limits = self.root / "limits.json"
        limits.write_text("{}", encoding="utf-8")
        with self.assertRaises(SimUsage):
            serve(self.pkg, home=self.home, site_limits=self.root / "missing.json")


class BookkeepingTests(_Case):
    def test_list_says_whether_the_build_still_matches_and_rm_keeps_the_state(self) -> None:
        planned = plan(self.pkg, home=self.home)
        (self.home / "build").mkdir(parents=True)
        (self.home / "src" / "pkg").mkdir(parents=True)
        (self.home / "env" / "pkg").mkdir(parents=True)
        state = self.home / "state" / "pkg"
        state.mkdir(parents=True)
        (state / "latch").write_text("engaged", encoding="utf-8")
        document = {"ok": True, "package": "pkg", "package_dir": str(self.pkg), "slug": "pkg",
                    "record_digest": planned["record_digest"], "image": planned["image"]["tag"],
                    "upstream_commit": COMMIT, "built_at": "2026-11-17T00:00:00Z"}
        (self.home / "build" / "pkg.json").write_text(json.dumps(document), encoding="utf-8")
        rows = list_environments(self.home)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["matches"])
        self.assertEqual(rows[0]["stale"], [])
        self._result("blocked", DIGEST)
        rows = list_environments(self.home)
        self.assertTrue(rows[0]["matches"])
        self.assertTrue(rows[0]["stale"])
        precious = Path(self.tmp.name) / "precious"
        precious.mkdir()
        (precious / "keep").write_text("x", encoding="utf-8")
        env = self.home / "env" / "pkg"
        env.rmdir()
        env.symlink_to(precious, target_is_directory=True)
        text = remove(self.pkg, home=self.home)
        self.assertIn("e-stop latch", text)
        self.assertFalse((self.home / "src" / "pkg").exists())
        self.assertFalse(env.exists())
        self.assertTrue((precious / "keep").is_file())
        self.assertEqual((state / "latch").read_text(encoding="utf-8"), "engaged")
        self.assertFalse((self.home / "build" / "pkg.json").exists())

    def test_rm_of_a_package_that_is_gone_still_drops_its_environment(self) -> None:
        slug = "robots__not-a-real-package-xyz"
        (self.home / "src" / slug).mkdir(parents=True)
        (self.home / "build").mkdir()
        (self.home / "build" / f"{slug}.json").write_text("{}", encoding="utf-8")
        state = self.home / "state" / slug
        state.mkdir(parents=True)
        (state / "evidence").write_text("kept", encoding="utf-8")
        args = type("A", (), {})()
        args.sim_command = "rm"
        args.package = "robots/not-a-real-package-xyz"
        args.home = str(self.home)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(execute(args), 0)
        self.assertIn("e-stop latch", out.getvalue())
        self.assertFalse((self.home / "src" / slug).exists())
        self.assertFalse((self.home / "build" / f"{slug}.json").exists())
        self.assertEqual((state / "evidence").read_text(encoding="utf-8"), "kept")

    def test_list_shows_both_packages_and_rm_removes_only_exact_names(self) -> None:
        directory = self.home / "build"
        directory.mkdir(parents=True)
        shared = directory / "inputs" / ("ab" * 32 + ".json")
        shared.parent.mkdir()
        shared.write_text('{"deployment": 1}\n', encoding="utf-8")
        tools = directory / "pkg.sim.deployment.tools.json"
        tools.write_text("{}\n", encoding="utf-8")
        (directory / "pkg.sim.deployment.tools.log").write_text("keep\n", encoding="utf-8")
        (directory / "pkg.json").write_text(json.dumps({
            "ok": True, "package": "pkg", "package_dir": str(self.pkg), "slug": "pkg",
            "record_digest": "sha256:" + "ab" * 32,
        }), encoding="utf-8")
        (directory / "pkg.log").write_text("log\n", encoding="utf-8")
        (directory / "pkg.ros-serve.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        self.assertEqual(
            sorted(row["slug"] for row in list_environments(self.home)),
            ["pkg", "pkg.sim.deployment.tools"],
        )
        lock = directory / "pkg.lock"
        lock.write_text("", encoding="utf-8")
        text = remove(self.pkg, home=self.home)
        self.assertIn("inputs", text)
        self.assertFalse((directory / "pkg.json").exists())
        self.assertFalse((directory / "pkg.log").exists())
        self.assertFalse((directory / "pkg.ros-serve.sh").exists())
        self.assertEqual(tools.read_text(encoding="utf-8"), "{}\n")
        self.assertEqual((directory / "pkg.sim.deployment.tools.log").read_text(encoding="utf-8"), "keep\n")
        self.assertEqual(shared.read_text(encoding="utf-8"), '{"deployment": 1}\n')
        self.assertTrue(lock.is_file())
        self.assertEqual(
            sorted(row["slug"] for row in list_environments(self.home)),
            ["pkg.sim.deployment.tools"],
        )

    def test_rm_of_a_missing_package_does_not_glob_another_name(self) -> None:
        slug = "robots__not-a-real-package-xyz"
        directory = self.home / "build"
        directory.mkdir(parents=True)
        (self.home / "src" / slug).mkdir(parents=True)
        (directory / f"{slug}.json").write_text("{}\n", encoding="utf-8")
        lookalike = directory / f"{slug}.sim.deployment.tools.json"
        lookalike.write_text("{}\n", encoding="utf-8")
        shared = directory / "inputs" / ("cd" * 32 + ".sh")
        shared.parent.mkdir()
        shared.write_text("#!/bin/sh\n", encoding="utf-8")
        args = type("A", (), {})()
        args.sim_command = "rm"
        args.package = "robots/not-a-real-package-xyz"
        args.home = str(self.home)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(execute(args), 0)
        self.assertFalse((self.home / "src" / slug).exists())
        self.assertFalse((directory / f"{slug}.json").exists())
        self.assertEqual(lookalike.read_text(encoding="utf-8"), "{}\n")
        self.assertEqual(shared.read_text(encoding="utf-8"), "#!/bin/sh\n")
        self.assertIn("inputs", out.getvalue())

    def test_list_json_of_an_empty_home(self) -> None:
        args = type("A", (), {})()
        args.sim_command = "list"
        args.home = str(self.home)
        args.json = True
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(execute(args), 0)
        self.assertEqual(json.loads(out.getvalue()), {"environments": []})


class CliTests(_Case):
    def _cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_usage_is_2_and_a_failed_command_is_1(self) -> None:
        self.assertEqual(self._cli("sim")[0], 2)
        self.assertEqual(self._cli("sim", "plan")[0], 2)
        code, _out, err = self._cli("sim", "plan", "no-such-package-xyz")
        self.assertEqual(code, 2)
        self.assertIn("usage error", err)
        code, out, err = self._cli("sim", "plan", str(self.pkg), "--home", str(self.home))
        self.assertEqual(code, 0, err)
        self.assertIn("openmhs-sim:py3.10-", out)
        self.assertIn("--network none", out)
        code, out, err = self._cli("sim", "plan", str(self.pkg), "--home", str(self.home), "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["record_digest"], record_digest(RECORD))
        code, _out, err = self._cli("sim", "serve", str(self.pkg), "--stdio", "--mcp", "--home", str(self.home))
        self.assertEqual(code, 2)
        self.assertIn("--stdio", err)
        self._result("blocked", DIGEST)
        code, _out, err = self._cli("sim", "serve", str(self.pkg), "--home", str(self.home))
        self.assertEqual(code, 1)
        self.assertIn("mhs sim:", err)
        self.assertIn("stale", err)

    def test_plan_of_a_market_package_needs_no_runtime(self) -> None:
        code, out, err = self._cli("sim", "plan", "robots/huggingface__gym-pusht", "--home", str(self.home))
        self.assertEqual(code, 0, err)
        self.assertIn("robots/huggingface__gym-pusht", out)
        self.assertIn("uv pip install --python /env/bin/python -c /constraints.txt .", out)
        self.assertIn("--network none", out)
        self.assertNotIn("--allow-hardware", out)

    def test_sim_serve_passes_artifacts_only_when_the_flag_is_given(self) -> None:
        seen: list[dict[str, Any]] = []

        def fake_serve(*_args: Any, **kwargs: Any) -> int:
            seen.append(kwargs)
            return 0

        with patch("mhs.simenv.serve", fake_serve):
            code, _out, err = self._cli("sim", "serve", str(self.pkg), "--home", str(self.home), "--artifacts")
        self.assertEqual(code, 0, err)
        self.assertEqual(seen[-1]["mode"], "stdio")
        self.assertIs(seen[-1]["artifacts"], True)
        with patch("mhs.simenv.serve", fake_serve):
            code, _out, err = self._cli(
                "sim", "serve", str(self.pkg), "--mcp", "--artifacts", "--home", str(self.home))
        self.assertEqual(code, 0, err)
        self.assertEqual(seen[-1]["mode"], "mcp")
        self.assertIs(seen[-1]["artifacts"], True)
        with patch("mhs.simenv.serve", fake_serve):
            code, _out, err = self._cli("sim", "serve", str(self.pkg), "--home", str(self.home))
        self.assertEqual(code, 0, err)
        self.assertEqual(seen[-1]["mode"], "stdio")
        self.assertIs(seen[-1]["artifacts"], False)
        code, out, err = self._cli("sim", "plan", str(self.pkg), "--home", str(self.home))
        self.assertEqual(code, 0, err)
        self.assertNotIn("--artifacts", out)
        code, _out, err = self._cli("sim", "plan", str(self.pkg), "--artifacts", "--home", str(self.home))
        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", err)


if __name__ == "__main__":
    unittest.main()
