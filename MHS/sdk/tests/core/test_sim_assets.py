"""Vulkan, git-lfs and declared assets on a simulator record.

No test starts a container or uses a network. Process starts go through ``mhs.simenv.start_process`` and
downloads through ``mhs.simenv.fetch_url`` (the git-lfs batch body through ``_post_json``); these tests replace
both. The 136 shipped records are planned here only to assert they gain none of the new fields.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request

from mhs.market import drivers_root
from mhs.schema import default_store
from mhs.sim_lock import check_record
from mhs.simenv import (
    SimError,
    SimUsage,
    VULKAN_PACKAGES,
    X11_PACKAGES,
    _HttpsOnlyRedirect,
    _iter_pointers,
    _parse_pointer,
    build,
    execute,
    fetch_assets,
    fetch_lfs,
    fetch_url,
    format_plan,
    list_environments,
    plan,
    remove,
    lfs_stores,
)
from tests.core.test_sim_lock import REPO
from tests.core.test_simenv import _Case, _Runner, _command, _envs, _has, _mounts, _tar

STORE = default_store()
SCHEMA = "sim-lock.schema.json"
REPO_URL = "https://github.com/example/robot"
VULKAN_BASE = "python:3.11-slim-trixie"
FORBIDDEN_NAMES = (
    "PATH", "PATHETIC", "HOME", "PYTHONPATH", "PYTHONHOME", "LD_PRELOAD", "LD_AUDIT",
    "DYLD_INSERT_LIBRARIES", "MHS_SIM_HOME", "DOCKER_HOST", "UV_INDEX_STRATEGY", "PIP_INDEX_URL",
    "MUJOCO_GL", "MUJOCO_GL_EXTRA", "PYOPENGL_PLATFORM", "SDL_VIDEODRIVER", "XDG_RUNTIME_DIR",
    "VK_ICD_FILENAMES", "VK_DRIVER_FILES", "DISPLAY", "DISPLAY_FOO", "A", "lower",
)
FORBIDDEN_VALUES = (
    "a\tb",
    "a\nb",
    "a\rb",
    "$HOME",
    "`id`",
    "x" * 257,
    "café",
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pointer(oid: str, size: int) -> bytes:
    return f"version https://git-lfs.github.com/spec/v1\noid sha256:{oid}\nsize {size}\n".encode()


def _asset(data: bytes, path: str, **extra: object) -> dict:
    item = {"url": f"https://example.com/{path}", "sha256": _sha(data), "bytes": len(data), "path": path}
    item.update(extra)
    return item


def _zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _tar_bytes(members: list[tuple[str, bytes | None, str | None]]) -> bytes:
    """``(name, data, link)``. ``link`` set means a symlink; ``data`` None and type set via ``link`` of ``!dev``."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data, link in members:
            info = tarfile.TarInfo(name)
            if link == "!dev":
                info.type = tarfile.CHRTYPE
                archive.addfile(info)
                continue
            if link is not None:
                info.type = tarfile.SYMTYPE
                info.linkname = link
                archive.addfile(info)
                continue
            payload = data or b""
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


class _Body:
    def __init__(self, data: bytes, headers: dict[str, str] | None = None) -> None:
        self._data = data
        self.headers = headers or {}

    def read(self, count: int = -1) -> bytes:
        if count is None or count < 0:
            count = len(self._data)
        chunk, self._data = self._data[:count], self._data[count:]
        return chunk

    def __enter__(self) -> "_Body":
        return self

    def __exit__(self, *_exc: object) -> bool:
        return False


class RecordRulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = json.loads((REPO / "MHS" / "schema" / "examples" / "valid" / "sim-lock.vulkan.json").read_text())

    def _copy(self) -> dict:
        return json.loads(json.dumps(self.base))

    def test_the_worked_example_passes_the_schema_and_the_checker(self) -> None:
        self.assertEqual(STORE.validate(self.base, SCHEMA), [])
        self.assertEqual(check_record(self.base), [])

    def test_every_forbidden_run_env_name_and_value_is_rejected_by_schema_and_checker(self) -> None:
        for name in FORBIDDEN_NAMES:
            document = self._copy()
            document["environment"]["run_env"] = {name: "ok"}
            self.assertTrue(STORE.validate(document, SCHEMA), name)
            self.assertTrue(check_record(document), name)
        for value in FORBIDDEN_VALUES:
            document = self._copy()
            document["environment"]["run_env"] = {"ASSET_ROOT": value}
            self.assertTrue(STORE.validate(document, SCHEMA), repr(value))
            self.assertTrue(check_record(document), repr(value))
        document = self._copy()
        document["environment"]["run_env"] = {f"V{index:02d}": "x" for index in range(17)}
        self.assertTrue(STORE.validate(document, SCHEMA))
        self.assertTrue(check_record(document))
        # A space is the only whitespace a value may contain. More than one space is still a space.
        for value in ("a b", "a  b", ""):
            document = self._copy()
            document["environment"]["run_env"] = {"ASSET_ROOT": value}
            self.assertEqual(STORE.validate(document, SCHEMA), [], repr(value))
            self.assertEqual(check_record(document), [], repr(value))

    def test_ld_library_path_is_the_one_ld_variable_and_only_names_asset_or_environment_directories(self) -> None:
        # mujoco-py loads MuJoCo 2.1's libmujoco210.so from a directory the upstream downloads; the record names it.
        for value in ("/assets/mujoco210/bin", "/env/lib/python3.10/site-packages/pkg/lib",
                      "/assets/mujoco210/bin:/env/native", "/assets"):
            document = self._copy()
            document["environment"]["run_env"] = {"LD_LIBRARY_PATH": value}
            self.assertEqual(STORE.validate(document, SCHEMA), [], value)
            self.assertEqual(check_record(document), [], value)
        for value in ("/assets/.libs", "/env/_native", "/assets/..a"):   # a name may start with a dot or underscore
            document = self._copy()
            document["environment"]["run_env"] = {"LD_LIBRARY_PATH": value}
            self.assertEqual(STORE.validate(document, SCHEMA), [], value)
            self.assertEqual(check_record(document), [], value)
        for value in ("/usr/lib", "/assets/../etc", "assets/lib", "/assets/a::/assets/b", ":/assets/a", "/assets/a:",
                      "/assets/a:/tmp/x", "/assetsfoo", "/env/lib /assets", "", "/assets/", "/assets//a",
                      "/assets/./a", "/assets/a/..", "/assets/..", "/assets/a/.:/env", "/assets/a\n",
                      "/assets/a\n/env/b", "/assets/" + "a" * 250,
                      ":".join(["/assets/d%d" % i for i in range(9)])):
            document = self._copy()
            document["environment"]["run_env"] = {"LD_LIBRARY_PATH": value}
            self.assertTrue(STORE.validate(document, SCHEMA), repr(value))
            self.assertTrue(check_record(document), repr(value))
        for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH_EXTRA", "LD_LIBRARY", "LD_LIBRARY_PATH\n"):
            document = self._copy()
            document["environment"]["run_env"] = {name: "/assets/x"}
            self.assertTrue(STORE.validate(document, SCHEMA), name)
            self.assertTrue(check_record(document), name)

    def test_asset_paths_urls_and_duplicates_are_rejected(self) -> None:
        for path in ("../etc/passwd", "foo/../../etc", "/etc/passwd", "/tmp/x"):
            document = self._copy()
            document["environment"]["assets"][0]["path"] = path
            self.assertTrue(STORE.validate(document, SCHEMA), path)
            self.assertTrue(check_record(document), path)
        document = self._copy()
        document["environment"]["assets"][0]["url"] = "http://example.com/robot.zip"
        self.assertTrue(STORE.validate(document, SCHEMA))
        self.assertTrue(check_record(document))
        document = self._copy()
        document["environment"]["assets"].append(dict(document["environment"]["assets"][0]))
        self.assertEqual(STORE.validate(document, SCHEMA), [])
        problems = check_record(document)
        self.assertTrue(problems)
        self.assertIn("duplicates", problems[0])

    def test_a_bookworm_vulkan_record_is_rejected_with_that_sentence(self) -> None:
        document = self._copy()
        document["environment"]["base_image"] = "python:3.11-slim-bookworm"
        self.assertTrue(STORE.validate(document, SCHEMA))
        problems = check_record(document)
        self.assertTrue(any("Debian bookworm" in item and "slim-trixie" in item for item in problems))

    def test_asset_mount_is_only_valid_with_assets_and_a_closed_path(self) -> None:
        document = self._copy()
        document["environment"].pop("assets")
        self.assertTrue(STORE.validate(document, SCHEMA))
        self.assertTrue(check_record(document))
        for mount in ("/assetsfoo", "~/", "~/../.ssh", "/assets/../etc"):
            document = self._copy()
            document["environment"]["asset_mount"] = mount
            self.assertTrue(STORE.validate(document, SCHEMA), mount)
            self.assertTrue(check_record(document), mount)
        for mount in ("/assets", "/assets/x", "~/.cache/x"):
            document = self._copy()
            document["environment"]["asset_mount"] = mount
            self.assertEqual(STORE.validate(document, SCHEMA), [], mount)
            self.assertEqual(check_record(document), [], mount)


class PlannerTests(_Case):
    def _vulkan(self, **environment: object) -> dict:
        lock = self._lock(python="3.11", base_image=VULKAN_BASE, graphics="vulkan", **environment)
        if "lfs" in environment:
            lock["upstream"]["repo_url"] = REPO_URL
        return lock

    def _asset(self, path: str = "models/robot") -> dict:
        return {"url": "https://example.com/models/robot.bin", "sha256": "a" * 64, "bytes": 4, "path": path}

    def test_a_vulkan_record_uses_trixie_the_packages_the_tag_and_xdg(self) -> None:
        def explode(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("plan touched the network or a process")

        lock = self._vulkan()
        with patch("mhs.simenv.fetch_url", explode), patch("mhs.simenv._post_json", explode), \
             patch("mhs.simenv.start_process", explode):
            planned = plan(self.pkg, lock, home=self.home)
        self.assertFalse(self.home.exists())
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("FROM python:3.11-slim-trixie", dockerfile)
        self.assertNotIn("slim-bookworm", dockerfile)
        self.assertNotIn("VK_ICD", dockerfile)
        for name in VULKAN_PACKAGES:
            self.assertIn(f"      {name} ", dockerfile)
        self.assertIn("-vulkan-", planned["image"]["tag"])
        self.assertNotIn("-x11-", planned["image"]["tag"])
        for argv in (planned["install"]["argv"], planned["gate"]["argv"], planned["serve"]["argv"]):
            self.assertIn("XDG_RUNTIME_DIR=/tmp", _envs(argv))
            self.assertFalse(any(item.startswith("VK_") for item in _envs(argv)))
        self.assertIn("graphics: vulkan", format_plan(planned))

    def test_vulkan_with_xvfb_keeps_both(self) -> None:
        planned = plan(self.pkg, self._vulkan(display="xvfb"), home=self.home)
        dockerfile = planned["image"]["dockerfile"]
        self.assertIn("FROM python:3.11-slim-trixie", dockerfile)
        for name in (*VULKAN_PACKAGES, *X11_PACKAGES):
            self.assertIn(f"      {name} ", dockerfile)
        self.assertLess(dockerfile.index("mesa-vulkan-drivers"), dockerfile.index("xvfb"))
        tag = planned["image"]["tag"]
        self.assertIn("-vulkan-", tag)
        self.assertIn("-x11-", tag)
        self.assertTrue(tag.index("-vulkan-") < tag.index("-x11-"))
        self.assertEqual(_command(planned["gate"]["argv"])[:2], ["xvfb-run", "-a"])
        self.assertIn("XDG_RUNTIME_DIR=/tmp", _envs(planned["serve"]["argv"]))

    def test_a_checkout_name_mounts_the_clone_a_second_time_under_that_name(self) -> None:
        # vikashplus/Adroit: the model's mesh paths are ../Adroit/resources/meshes/..., the clone directory is
        # `adroit`, and the gate could only load the model where the file system ignored case.
        plain = plan(self.pkg, self._lock(), home=self.home)
        clone = Path(plain["clone"])
        document = self._lock(checkout_name="Adroit")
        self.assertEqual(STORE.validate(document, SCHEMA), [])
        planned = plan(self.pkg, document, home=self.home)
        alias = f"{clone}:{clone.parent / 'Adroit'}:ro"
        for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
            self.assertIn(alias, _mounts(argv), argv)
            self.assertIn(f"{clone}:{clone}:ro", _mounts(argv))
        self.assertNotIn(alias, _mounts(planned["install"]["argv"]))
        self.assertNotIn(alias, _mounts(plain["gate"]["argv"]))
        same = plan(self.pkg, self._lock(checkout_name=clone.name), home=self.home)   # already that name: no second mount
        self.assertEqual(_mounts(same["gate"]["argv"]), _mounts(plain["gate"]["argv"]))
        for bad in ("../x", "a/b", "", ".hidden", "x" * 101):
            self.assertTrue(STORE.validate(self._lock(checkout_name=bad), SCHEMA), repr(bad))

    def test_a_writable_environment_with_the_source_on_path_gets_a_writable_source_mount(self) -> None:
        # etaoxing/kitchen-shift: setup.py lists no package data, so only `pip install -e .` has the models, and the
        # constructor writes a generated MJCF into its own package directory, which is then the export at /src.
        # nplan/gym-line-follower: the editable install cannot build, so the record keeps the source on PYTHONPATH
        # and installs only the dependencies; every reset writes generated track files into the package at /src.
        src = "/src"
        def check(writable: bool, **environment: object) -> None:
            planned = plan(self.pkg, self._lock(**environment), home=self.home)
            # exactly one mount at /src per container, and its source is this build's export, never the clone
            want = [f"{planned['paths']['src']}:{src}" + ("" if writable else ":ro")]
            for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
                self.assertEqual([item for item in _mounts(argv) if item.split(":")[1] == src], want, environment)
        for install in (["pip install -e ."], ["pip install gym==0.17.2 numpy==1.23.5"], ["pip install ."]):
            check(True, install=install, source_on_path=True, writable_env=True)
            check(False, install=install, source_on_path=True)

    def test_assets_mount_and_run_env_stay_off_the_install_container(self) -> None:
        cases = (
            (None, "/assets"),
            ("/assets/x", "/assets/x"),
            ("~/.cache/x", "/tmp/.cache/x"),
        )
        for declared, container in cases:
            environment: dict[str, object] = {
                "assets": [self._asset()],
                "run_env": {"ASSET_ROOT": container, "MODEL_TAG": "a b"},
            }
            if declared is not None:
                environment["asset_mount"] = declared
            planned = plan(self.pkg, self._vulkan(**environment), home=self.home)
            for argv in (planned["gate"]["argv"], planned["serve"]["argv"]):
                self.assertTrue(_has(argv, "--network", "none"), argv)
                self.assertIn("--read-only", argv)
                mounts = [item for item in _mounts(argv) if item.endswith(":" + container + ":ro")]
                self.assertEqual(len(mounts), 1, argv)
                self.assertIn(f"ASSET_ROOT={container}", _envs(argv))
                self.assertIn("MODEL_TAG=a b", _envs(argv))
            install = planned["install"]["argv"]
            self.assertFalse(any(container in item for item in _mounts(install)))
            self.assertFalse(any(item.startswith("ASSET_ROOT=") or item.startswith("MODEL_TAG=")
                                 for item in _envs(install)))
            self.assertFalse(_has(install, "--network", "none"))
            self.assertIn(f"mount {container}", format_plan(planned))
            self.assertIn("run_env: ASSET_ROOT=", format_plan(planned))

    def test_a_bookworm_base_with_vulkan_fails_in_the_checker_sentence(self) -> None:
        lock = self._lock(graphics="vulkan", base_image="python:3.10-slim-bookworm")
        with self.assertRaises(SimUsage) as caught:
            plan(self.pkg, lock, home=self.home)
        self.assertIn("Debian bookworm", str(caught.exception))
        self.assertIn("python:3.10-slim-trixie", str(caught.exception))

    def test_a_duplicate_asset_path_fails_the_plan(self) -> None:
        item = self._asset()
        lock = self._vulkan(assets=[item, dict(item)])
        with self.assertRaises(SimUsage) as caught:
            plan(self.pkg, lock, home=self.home)
        self.assertIn("duplicates", str(caught.exception))

    def test_shipped_records_keep_the_plan_shape_they_had(self) -> None:
        locks = sorted((REPO / "MHS" / "drivers").rglob("sim.lock.json"))
        self.assertGreaterEqual(len(locks), 136)
        home = self.home / "unused"
        path_keys = {"home", "src", "env", "state", "cache_uv", "constraints", "build_record", "log"}
        with_lfs = 0
        with_ros = 0
        for path in locks:
            planned = plan(path.parent, home=home)
            declared = json.loads(path.read_text(encoding="utf-8"))["environment"]
            if "ros" in declared:
                # A ROS record has its own plan (a workspace step, a ROS image): tests/core/test_sim_ros.py.
                with_ros += 1
                self.assertIn("ros", planned, str(path))
                self.assertIn("FROM ros:", planned["image"]["dockerfile"], str(path))
                continue
            self.assertEqual(set(planned["settings"]),
                             {"display", "writable_env", "source_on_path", "build_env"}, str(path))
            # A record that states none of the fetch fields plans exactly what it planned before they existed.
            for key in ("graphics", "lfs", "assets", "run_env"):
                if key in declared:
                    self.assertIn(key, planned, str(path))
                else:
                    self.assertNotIn(key, planned, str(path))
            with_lfs += "lfs" in declared
            # A record without environment.ros keeps the plan it had: no workspace step and no ROS image.
            self.assertNotIn("ros", planned, str(path))
            self.assertNotIn("workspace", planned, str(path))
            self.assertNotIn("FROM ros:", planned["image"]["dockerfile"])
            if "lfs" in declared or "assets" in declared:
                self.assertTrue(path_keys <= set(planned["paths"]), str(path))
                continue
            self.assertEqual(set(planned["paths"]), path_keys, str(path))
            if "graphics" in declared:
                # Software Vulkan alone (no lfs, no assets) has its own image: trixie, a vulkan tag and
                # XDG_RUNTIME_DIR. The graphics tests of this module cover that plan.
                self.assertIn("slim-trixie", planned["image"]["dockerfile"], str(path))
                continue
            self.assertIn("slim-bookworm", planned["image"]["dockerfile"])
            self.assertIn("/env/bin/python", _command(planned["gate"]["argv"]))
            self.assertNotIn("-vulkan-", planned["image"]["tag"])
            self.assertNotIn("XDG_RUNTIME_DIR", _envs(planned["gate"]["argv"]))
            self.assertTrue(_has(planned["gate"]["argv"], "--network", "none"))
            self.assertTrue(_has(planned["serve"]["argv"], "--network", "none"))
        self.assertFalse(home.exists())

    def test_shipped_plans_match_the_baseline_planner_byte_for_byte(self) -> None:
        """The plans of the non-ROS records, compared with the planner at ``20bf1438``.

        The baseline is produced in this test by ``git archive 20bf1438``, the parent of this feature.
        Nothing is checked out. A record with ``environment.ros`` is planned by this feature and is not
        part of that comparison. Nor is a record whose ``environment.run_env`` names ``LD_LIBRARY_PATH``:
        the record format admits it since ``565e87b0``, after the baseline, whose loader refuses every
        ``LD_`` name (the record tests of this module check that name, and the shipped-plan test above
        plans such a record with this checkout). The test skips when that commit is not in the object
        store.
        """
        baseline = "20bf1438"
        probe = subprocess.run(
            ["git", "cat-file", "-e", f"{baseline}^{{commit}}"],
            cwd=REPO, check=False, capture_output=True,
        )
        if probe.returncode != 0:
            self.skipTest(
                f"{baseline} is not in the object store; the shipped-plan baseline cannot be loaded"
            )
        locks = []
        for path in sorted((REPO / "MHS" / "drivers").rglob("sim.lock.json")):
            declared = json.loads(path.read_text(encoding="utf-8")).get("environment") or {}
            if "ros" in declared:
                continue
            if "LD_LIBRARY_PATH" in (declared.get("run_env") or {}):
                continue
            locks.append(str(path))
        self.assertGreaterEqual(len(locks), 136)
        home = self.home / "unused-head"
        current = {
            path: json.dumps(plan(Path(path).parent, home=home), sort_keys=True, separators=(",", ":"))
            for path in locks
        }
        script = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "from mhs.simenv import plan\n"
            "home, listing, dest = sys.argv[1:]\n"
            "out = {}\n"
            "for path in Path(listing).read_text(encoding='utf-8').splitlines():\n"
            "    if not path:\n"
            "        continue\n"
            "    out[path] = json.dumps(plan(Path(path).parent, home=home), sort_keys=True, "
            "separators=(',', ':'))\n"
            "Path(dest).write_text(json.dumps(out), encoding='utf-8')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = subprocess.run(
                ["git", "archive", baseline, "MHS/sdk/src/mhs", "MHS/schema", "MHS/spec"],
                cwd=REPO, check=False, capture_output=True,
            )
            self.assertEqual(archive.returncode, 0, archive.stderr.decode("utf-8", "replace")[-2000:])
            extracted = subprocess.run(["tar", "-x"], cwd=root, input=archive.stdout, check=False, capture_output=True)
            self.assertEqual(extracted.returncode, 0, extracted.stderr.decode("utf-8", "replace")[-2000:])
            listing = root / "locks.txt"
            listing.write_text("\n".join(locks) + "\n", encoding="utf-8")
            planner = root / "plan_head.py"
            planner.write_text(script, encoding="utf-8")
            dest = root / "plans.json"
            env = os.environ.copy()
            env.pop("MHS_SCHEMA_DIR", None)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONPATH"] = str(root / "MHS" / "sdk" / "src")
            # The archive has no MHS/drivers. The package id is relative to that directory, so the
            # archived planner must be pointed at this checkout or every mount path differs.
            drivers = drivers_root()
            if drivers is not None:
                env["MHS_DRIVERS"] = str(drivers)
            done = subprocess.run(
                [sys.executable, str(planner), str(home), str(listing), str(dest)],
                cwd=root, env=env, check=False, capture_output=True, text=True,
            )
            self.assertEqual(done.returncode, 0, (done.stderr or "")[-4000:] + (done.stdout or "")[-1000:])
            head_plans = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual(set(head_plans), set(current))
        for path, blob in current.items():
            expected = head_plans[path]
            declared = json.loads(Path(path).read_text(encoding="utf-8")).get("environment") or {}
            if declared.get("source_on_path") and declared.get("writable_env"):
                # The one intended difference (OpenMHS #52): a writable_env record with the source on the path
                # mounts this build's export at /src writable in the gate and serve containers.
                slug = f"{Path(path).parent.parent.name}__{Path(path).parent.name}"
                expected = re.sub(r'"([^"]*/src/' + re.escape(slug) + r'):/src:ro"', r'"\1:/src"', expected)
            self.assertEqual(expected, blob, path)
        self.assertFalse(home.exists())


class FetchTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_pointer_detection_ignores_a_long_file_and_a_binary_file(self) -> None:
        oid = "a" * 64
        real = _pointer(oid, 4)
        self.assertEqual(_parse_pointer(real), (oid, 4))
        long = real + b"x" * 2048
        self.assertGreater(len(long), 1024)
        self.assertTrue(long.startswith(b"version https://git-lfs.github.com/spec/v1\n"))
        self.assertIsNone(_parse_pointer(long))
        tree = self.root / "tree"
        tree.mkdir()
        (tree / "real.bin").write_bytes(real)
        (tree / "long.bin").write_bytes(long)
        (tree / "binary.bin").write_bytes(b"\x00\x01" + real)
        found = _iter_pointers(tree)
        self.assertEqual([path.name for path, _oid, _size in found], ["real.bin"])

    def test_fetch_url_checks_https_the_digest_the_size_and_the_user_agent(self) -> None:
        payload = b"hello vulkan"
        digest = _sha(payload)
        dest = self.root / "out" / "file"
        seen: list[Request] = []

        def open_request(request: Request, timeout: float) -> _Body:
            seen.append(request)
            self.assertEqual(timeout, 60.0)
            return _Body(payload)

        with patch("mhs.simenv._open", open_request):
            fetch_url("https://example.com/file", dest, sha256=digest, max_bytes=len(payload),
                      headers={"User-Agent": "other", "Accept": "application/octet-stream"})
        self.assertEqual(dest.read_bytes(), payload)
        headers = {key.lower(): value for key, value in seen[0].header_items()}
        self.assertEqual(headers["user-agent"], "openmhs-sim")
        with patch("mhs.simenv._open", open_request):
            with self.assertRaises(SimError):
                fetch_url("http://example.com/file", dest, sha256=digest, max_bytes=10)
        self.assertEqual(len(seen), 1)
        bad = self.root / "bad"
        with patch("mhs.simenv._open", lambda _request, _timeout: _Body(b"nope")):
            with self.assertRaises(SimError):
                fetch_url("https://example.com/file", bad, sha256=digest, max_bytes=10)
        self.assertFalse(bad.exists())
        huge = self.root / "huge"
        with patch("mhs.simenv._open", lambda _request, _timeout: _Body(b"abcdef")):
            with self.assertRaises(SimError):
                fetch_url("https://example.com/file", huge, sha256=_sha(b"abcdef"), max_bytes=3)
        self.assertFalse(huge.exists())
        declared = self.root / "declared"
        with patch("mhs.simenv._open", lambda _request, _timeout: _Body(b"abcdef", {"Content-Length": "99"})):
            with self.assertRaises(SimError):
                fetch_url("https://example.com/file", declared, sha256=digest, max_bytes=4)
        self.assertFalse(declared.exists())
        request = Request("https://example.com/start")
        with self.assertRaises(SimError):
            _HttpsOnlyRedirect().redirect_request(request, None, 302, "Found", {}, "http://evil.example/x")

    def _lfs_tree(self, data: bytes = b"mesh") -> tuple[Path, Path, str]:
        oid = _sha(data)
        tree = self.root / "src"
        tree.mkdir()
        pointer = tree / "mesh.bin"
        pointer.write_bytes(_pointer(oid, len(data)))
        return tree, pointer, oid

    def test_the_batch_body_of_a_cache_miss(self) -> None:
        data = b"mesh"
        tree, pointer, oid = self._lfs_tree(data)
        posts: list[dict] = []

        def post(url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            posts.append({"url": url, "payload": payload, "headers": dict(headers)})
            obj = payload["objects"][0]
            return {"objects": [{"oid": obj["oid"], "size": obj["size"], "actions": {
                "download": {"href": "https://example.com/lfs/" + obj["oid"], "header": {"Authorization": "x"}}}}]}

        def fetch(url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            self.assertEqual((url, sha256, headers), ("https://example.com/lfs/" + oid, oid, {"Authorization": "x"}))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            result = fetch_lfs(tree, REPO_URL + ".git", self.root / "cache", max_bytes=100)
        self.assertEqual(result, {"objects": 1, "bytes": len(data)})
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["url"], REPO_URL + ".git/info/lfs/objects/batch")
        self.assertEqual(posts[0]["payload"], {
            "operation": "download", "transfers": ["basic"], "objects": [{"oid": oid, "size": len(data)}],
        })
        self.assertEqual(posts[0]["headers"]["Accept"], "application/vnd.git-lfs+json")
        self.assertEqual(posts[0]["headers"]["Content-Type"], "application/vnd.git-lfs+json")
        self.assertEqual(pointer.read_bytes(), data)
        self.assertFalse(pointer.is_symlink())

    def _no_network(self):
        def post(url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            raise AssertionError(f"the LFS server was contacted: {url}")

        def fetch(url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            raise AssertionError(f"an object was downloaded: {url}")

        return patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch)

    def test_a_cache_hit_contacts_no_server(self) -> None:
        data = b"mesh"
        tree, pointer, oid = self._lfs_tree(data)
        cache = self.root / "cache"
        cached = cache / oid[:2] / oid
        cached.parent.mkdir(parents=True)
        cached.write_bytes(data)
        post, fetch = self._no_network()
        with post, fetch:
            result = fetch_lfs(tree, REPO_URL + ".git", cache, max_bytes=100)
        self.assertEqual(result, {"objects": 1, "bytes": len(data)})
        self.assertEqual(pointer.read_bytes(), data)
        self.assertFalse(os.path.samefile(pointer, cached))                 # a copy: the tree is mounted elsewhere

    def test_an_object_in_the_clone_s_own_store_needs_no_download(self) -> None:
        data = b"mesh"
        tree, pointer, oid = self._lfs_tree(data)
        store = self.root / "clone" / ".git" / "lfs" / "objects"
        local = store / oid[:2] / oid[2:4] / oid
        local.parent.mkdir(parents=True)
        local.write_bytes(data)
        post, fetch = self._no_network()
        with post, fetch:
            result = fetch_lfs(tree, REPO_URL, self.root / "cache", max_bytes=100, local_stores=[store])
        self.assertEqual(result, {"objects": 1, "bytes": len(data)})
        self.assertEqual(pointer.read_bytes(), data)
        self.assertEqual(local.read_bytes(), data)                       # the store is read, never changed
        self.assertEqual(lfs_stores(self.root / "clone"), [store])

    def test_a_store_object_with_a_wrong_digest_is_not_used(self) -> None:
        data = b"mesh"
        tree, pointer, oid = self._lfs_tree(data)
        store = self.root / "clone" / ".git" / "lfs" / "objects"
        local = store / oid[:2] / oid[2:4] / oid
        local.parent.mkdir(parents=True)
        local.write_bytes(b"mesX")                                       # same size, other content
        asked: list[str] = []

        def post(url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            asked.append(url)
            raise SimError("offline")

        with patch("mhs.simenv._post_json", post):
            with self.assertRaises(SimError):
                fetch_lfs(tree, REPO_URL, self.root / "cache", max_bytes=100, local_stores=[store])
        self.assertEqual(len(asked), 1)                                  # the bad copy sent the fetch to the server
        self.assertEqual(pointer.read_bytes(), _pointer(oid, len(data)))  # and the pointer is untouched

    def test_one_hundred_and_one_pointers_are_two_batches(self) -> None:
        tree = self.root / "src"
        tree.mkdir()
        by_oid = {}
        for index in range(101):
            data = f"obj-{index:04d}".encode()
            oid = _sha(data)
            by_oid[oid] = data
            (tree / f"f{index:03d}.bin").write_bytes(_pointer(oid, len(data)))
        posts: list[list] = []

        def post(_url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            posts.append(payload["objects"])
            return {"objects": [{"oid": item["oid"], "actions": {"download": {
                "href": "https://example.com/o/" + item["oid"]}}} for item in payload["objects"]]}

        def fetch(url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(by_oid[sha256])

        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            result = fetch_lfs(tree, REPO_URL, self.root / "cache", max_bytes=10_000)
        self.assertEqual([len(chunk) for chunk in posts], [100, 1])
        self.assertEqual(result["objects"], 101)

    def test_a_wrong_digest_and_a_wrong_size_leave_the_pointer(self) -> None:
        tree = self.root / "src"
        tree.mkdir()
        good = b"good"
        oid = _sha(good)
        pointer = tree / "mesh.bin"
        original = _pointer(oid, len(good))
        pointer.write_bytes(original)

        def respond(payload_bytes: bytes):
            def post(_url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
                return {"objects": [{"oid": payload["objects"][0]["oid"], "actions": {"download": {
                    "href": "https://example.com/o"}}}]}

            def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
                Path(dest).parent.mkdir(parents=True, exist_ok=True)
                Path(dest).write_bytes(payload_bytes)

            return post, fetch

        post, fetch = respond(b"bad!")
        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            with self.assertRaises(SimError) as caught:
                fetch_lfs(tree, REPO_URL, self.root / "cache", max_bytes=100)
        self.assertIn(oid, str(caught.exception))
        self.assertEqual(pointer.read_bytes(), original)
        post, fetch = respond(b"way-too-long")
        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            with self.assertRaises(SimError) as caught:
                fetch_lfs(tree, REPO_URL, self.root / "cache2", max_bytes=100)
        self.assertIn("bytes", str(caught.exception))
        self.assertEqual(pointer.read_bytes(), original)

    def test_a_total_above_the_cap_does_not_call_the_batch_api(self) -> None:
        tree = self.root / "src"
        tree.mkdir()
        (tree / "mesh.bin").write_bytes(_pointer("b" * 64, 80))

        def post(*_args: object, **_kwargs: object) -> dict:
            raise AssertionError("batch api was called")

        with patch("mhs.simenv._post_json", post):
            with self.assertRaises(SimError):
                fetch_lfs(tree, REPO_URL, self.root / "cache", max_bytes=10)

    def test_asset_digest_and_size_mismatches_leave_nothing_placed(self) -> None:
        root = self.root / "assets"
        cache = self.root / "cache"
        good = b"model"
        item = _asset(good, "models/robot.bin")

        def write(payload: bytes):
            def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
                Path(dest).parent.mkdir(parents=True, exist_ok=True)
                Path(dest).write_bytes(payload)
            return fetch

        with patch("mhs.simenv.fetch_url", write(b"other")):
            with self.assertRaises(SimError):
                fetch_assets([item], root, cache, max_bytes=100)
        self.assertFalse((root / "models" / "robot.bin").exists())
        with patch("mhs.simenv.fetch_url", write(good + b"extra")):
            with self.assertRaises(SimError) as caught:
                fetch_assets([item], root, cache, max_bytes=100)
        self.assertIn("bytes", str(caught.exception))
        self.assertFalse((root / "models" / "robot.bin").exists())

    def test_an_escaping_zip_and_tar_member_are_refused(self) -> None:
        cache = self.root / "cache"
        root = self.root / "assets"
        outside = root / "escape.txt"

        def place(blob: bytes, unpack: str) -> None:
            item = _asset(blob, "nested", unpack=unpack)
            def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
                Path(dest).parent.mkdir(parents=True, exist_ok=True)
                Path(dest).write_bytes(blob)
            with patch("mhs.simenv.fetch_url", fetch):
                with self.assertRaises(SimError):
                    fetch_assets([item], root, cache, max_bytes=10_000)
            self.assertFalse(outside.exists())
            self.assertFalse((root / "nested").exists())

        place(_zip({"../escape.txt": b"pwned"}), "zip")
        place(_tar_bytes([("../escape.txt", b"pwned", None)]), "tar")
        place(_tar_bytes([("inside", None, "/etc/passwd")]), "tar")
        device = _tar_bytes([("dev", None, "!dev")])
        place(device, "tar")

    def test_a_good_archive_is_extracted_and_not_kept(self) -> None:
        blob = _zip({"hello.txt": b"hi"})
        item = _asset(blob, "models/robot", unpack="zip")
        root = self.root / "assets"
        cache = self.root / "cache"

        def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(blob)

        with patch("mhs.simenv.fetch_url", fetch):
            fetch_assets([item], root, cache, max_bytes=10_000)
        self.assertEqual((root / "models" / "robot" / "hello.txt").read_bytes(), b"hi")
        self.assertFalse((root / "models" / "robot").is_file())

    def test_a_cache_hit_and_a_changed_list_rebuilds_the_root(self) -> None:
        first = b"old-bytes"
        second = b"new-bytes"
        root = self.root / "assets"
        cache = self.root / "cache"
        calls: list[str] = []

        def fetch(url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            calls.append(sha256)
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(first if sha256 == _sha(first) else second)

        with patch("mhs.simenv.fetch_url", fetch):
            fetch_assets([_asset(first, "old.bin")], root, cache, max_bytes=100)
        self.assertEqual(calls, [_sha(first)])
        calls.clear()
        with patch("mhs.simenv.fetch_url", fetch):
            fetch_assets([_asset(first, "old.bin")], root, cache, max_bytes=100)
        self.assertEqual(calls, [])
        self.assertEqual((root / "old.bin").read_bytes(), first)
        with patch("mhs.simenv.fetch_url", fetch):
            fetch_assets([_asset(second, "new.bin")], root, cache, max_bytes=100)
        self.assertEqual(calls, [_sha(second)])
        self.assertFalse((root / "old.bin").exists())
        self.assertEqual((root / "new.bin").read_bytes(), second)
        self.assertEqual((cache / _sha(first)).read_bytes(), first)
        kept = root / "keep-me"
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(b"stay")
        with patch("mhs.simenv.fetch_url", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("downloaded"))):
            with self.assertRaises(SimError):
                fetch_assets([_asset(b"z" * 20, "too.bin")], root, cache, max_bytes=10)
        self.assertTrue(kept.is_file())


class BuildBookkeepingTests(_Case):
    def _lfs_lock(self, objects: int, nbytes: int) -> dict:
        lock = self._lock(lfs={"objects": objects, "bytes": nbytes})
        lock["upstream"]["repo_url"] = REPO_URL
        return lock

    def _run(self, runner: _Runner, lock: dict, **kwargs: object) -> dict:
        self._write(lock)
        with patch("mhs.simenv.shutil.which", return_value="/usr/bin/docker"), \
             patch("mhs.simenv.start_process", runner):
            return build(self.pkg, home=self.home, runtime="docker", **kwargs)

    def test_a_wrong_digest_fails_the_build_and_leaves_the_pointer(self) -> None:
        good = b"good"
        oid = _sha(good)
        original = _pointer(oid, len(good))
        runner = _Runner(tar=_tar({"mesh.bin": original}), gate_stdout=json.dumps({"passed": True}))

        def post(_url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            return {"objects": [{"oid": payload["objects"][0]["oid"], "actions": {"download": {
                "href": "https://example.com/o"}}}]}

        def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(b"bad!")

        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            with self.assertRaises(SimError):
                self._run(runner, self._lfs_lock(1, len(good)))
        pointer = self.home / "src" / "pkg" / "mesh.bin"
        self.assertEqual(pointer.read_bytes(), original)
        saved = json.loads((self.home / "build" / "pkg.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["step"], "lfs")
        self.assertFalse(any("mhs.driver" in " ".join(argv) or argv[-2:] == ["sh", "/src/.mhs-sim-install.sh"]
                             for argv in runner.calls))

    def test_a_wrong_size_fails_the_build_and_leaves_the_pointer(self) -> None:
        good = b"good"
        oid = _sha(good)
        original = _pointer(oid, len(good))
        runner = _Runner(tar=_tar({"mesh.bin": original}), gate_stdout=json.dumps({"passed": True}))

        def post(_url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            return {"objects": [{"oid": oid, "actions": {"download": {"href": "https://example.com/o"}}}]}

        def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(good + b"extra")

        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            with self.assertRaises(SimError) as caught:
                self._run(runner, self._lfs_lock(1, len(good)))
        self.assertIn("bytes", str(caught.exception))
        self.assertEqual((self.home / "src" / "pkg" / "mesh.bin").read_bytes(), original)

    def test_lfs_totals_that_differ_name_both_numbers(self) -> None:
        data = b"mesh"
        oid = _sha(data)
        runner = _Runner(tar=_tar({"mesh.bin": _pointer(oid, len(data))}),
                         gate_stdout=json.dumps({"passed": True}))

        def post(_url: str, payload: dict, *, headers: dict, max_bytes: int) -> dict:
            return {"objects": [{"oid": oid, "actions": {"download": {"href": "https://example.com/o"}}}]}

        def fetch(_url: str, dest: Path, *, sha256: str, max_bytes: int, headers: dict | None = None) -> None:
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(data)

        with patch("mhs.simenv._post_json", post), patch("mhs.simenv.fetch_url", fetch):
            with self.assertRaises(SimError) as caught:
                self._run(runner, self._lfs_lock(2, 100))
        message = str(caught.exception)
        self.assertIn("2 objects, 100 bytes", message)
        self.assertIn(f"1 objects, {len(data)} bytes", message)

    def test_a_record_without_lfs_does_not_contact_the_server(self) -> None:
        oid = "c" * 64
        first = _pointer(oid, 4)
        second = _pointer("d" * 64, 8)
        runner = _Runner(tar=_tar({"a.bin": first, "b.bin": second}),
                         gate_stdout=json.dumps({"passed": True}))

        def boom(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("the server was contacted")

        with patch("mhs.simenv._post_json", boom), patch("mhs.simenv.fetch_url", boom):
            document = self._run(runner, self._lock())
        self.assertTrue(document["ok"])
        notes = [item for item in document["warnings"] if "git-lfs" in item]
        self.assertEqual(notes, [
            "the export has 2 git-lfs pointer files; the record has no environment.lfs, so they were left as pointers",
        ])
        self.assertEqual((self.home / "src" / "pkg" / "a.bin").read_bytes(), first)

    def test_rm_removes_assets_and_says_the_caches_stay_and_list_reports_them(self) -> None:
        data = b"model"
        item = _asset(data, "models/robot.bin")
        lock = self._lock(python="3.11", base_image=VULKAN_BASE, graphics="vulkan", assets=[item],
                          lfs={"objects": 1, "bytes": 4})
        lock["upstream"]["repo_url"] = REPO_URL
        self._write(lock)
        planned = plan(self.pkg, home=self.home)
        slug = "pkg"
        asset = self.home / "assets" / slug / "models"
        asset.mkdir(parents=True)
        (asset / "robot.bin").write_bytes(data)
        (self.home / "src" / slug).mkdir(parents=True)
        (self.home / "cache" / "lfs" / "aa").mkdir(parents=True)
        (self.home / "cache" / "lfs" / "aa" / "object").write_bytes(b"keep-lfs")
        (self.home / "cache" / "assets").mkdir(parents=True)
        (self.home / "cache" / "assets" / item["sha256"]).write_bytes(b"keep-asset")
        (self.home / "build").mkdir(parents=True)
        record = {"ok": True, "package": "pkg", "package_dir": str(self.pkg), "slug": slug,
                  "record_digest": planned["record_digest"], "image": planned["image"]["tag"],
                  "upstream_commit": lock["upstream"]["commit"], "built_at": "2026-11-28T00:00:00Z",
                  "graphics": "vulkan", "asset_bytes": len(data), "lfs_bytes": 4}
        (self.home / "build" / "pkg.json").write_text(json.dumps(record), encoding="utf-8")
        rows = list_environments(self.home)
        self.assertEqual(rows[0]["graphics"], "vulkan")
        self.assertEqual(rows[0]["assets"], {"in_place": True, "bytes": len(data)})
        self.assertEqual(rows[0]["lfs"], {"in_place": True, "bytes": 4})
        (self.home / "src" / slug / "left.bin").write_bytes(_pointer("e" * 64, 1))
        rows = list_environments(self.home)
        self.assertFalse(rows[0]["lfs"]["in_place"])
        args = type("A", (), {})()
        args.sim_command = "list"
        args.home = str(self.home)
        args.json = True
        import io as _io
        from contextlib import redirect_stdout
        out = _io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(execute(args), 0)
        listed = json.loads(out.getvalue())["environments"][0]
        self.assertEqual(listed["graphics"], "vulkan")
        self.assertIn("assets", listed)
        self.assertIn("lfs", listed)
        text = remove(self.pkg, home=self.home)
        self.assertIn("e-stop latch", text)
        self.assertIn("cache/lfs", text)
        self.assertIn("cache/assets", text)
        self.assertFalse((self.home / "assets" / slug).exists())
        self.assertEqual((self.home / "cache" / "lfs" / "aa" / "object").read_bytes(), b"keep-lfs")
        self.assertEqual((self.home / "cache" / "assets" / item["sha256"]).read_bytes(), b"keep-asset")

    def test_rm_of_a_missing_package_still_drops_its_assets(self) -> None:
        slug = "robots__not-a-real-package-xyz"
        assets = self.home / "assets" / slug
        assets.mkdir(parents=True)
        (assets / "mesh.bin").write_bytes(b"x")
        (self.home / "cache" / "assets").mkdir(parents=True)
        (self.home / "cache" / "assets" / "kept").write_bytes(b"y")
        args = type("A", (), {})()
        args.sim_command = "rm"
        args.package = "robots/not-a-real-package-xyz"
        args.home = str(self.home)
        import io as _io
        from contextlib import redirect_stdout
        out = _io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(execute(args), 0)
        self.assertIn("cache", out.getvalue())
        self.assertFalse(assets.exists())
        self.assertTrue((self.home / "cache" / "assets" / "kept").is_file())

    def test_declared_bytes_above_the_cap_fail_before_a_download(self) -> None:
        runner = _Runner(tar=_tar({"mesh.bin": _pointer("a" * 64, 4)}),
                         gate_stdout=json.dumps({"passed": True}))

        def boom(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("downloaded")

        with patch("mhs.simenv.fetch_lfs", boom), patch("mhs.simenv.fetch_url", boom):
            with self.assertRaises(SimError) as caught:
                self._run(runner, self._lfs_lock(1, 100), max_lfs_bytes=10)
        self.assertIn("100", str(caught.exception))
        self.assertIn("10", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
