"""sim.lock.json: the record of a simulator package's passing gate on its real upstream (--backend sim).

The schema, the freshness rule (fake gate digest and upstream pin), the market's ``sim`` field and gate G1's
validation of the file.
"""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mhs import market
from mhs.driver.check import run_check
from mhs.schema import default_store
from mhs.sim_lock import SIM_LOCK_FILE, _check_install, check_record, market_sim, run_settings, staleness
from mhs.simenv import SimUsage, install_script

REPO = Path(__file__).resolve().parents[4]
EXAMPLE = REPO / "MHS" / "sdk" / "examples" / "thermostat"
COMMIT = "a" * 40
DIGEST = "sha256:" + "b" * 64

RECORD = {
    "openmhs": "0.9",
    "backend": "sim",
    "environment": {"platform": "linux/arm64", "base_image": "python:3.10-slim-bookworm", "python": "3.10",
                    "install": ["pip install ."], "constraints": ["pymunk<7"], "resolved": ["gymnasium==1.4.0"]},
    "upstream": {"commit": COMMIT},
    "gate": {"sdk_version": "0.9.0.dev0", "digest": "sha256:" + "c" * 64, "evidence_state": "contract_checked",
             "warnings": ["G5.BACKEND_SURFACE"]},
    "fake_gate_digest": DIGEST,
    "checked_at": "2026-11-17",
}


def _package(tmp: Path, *, status: str = "pass", digest: str = DIGEST, pin: str = COMMIT) -> Path:
    d = tmp / "pkg"
    d.mkdir()
    (d / "RESULT.json").write_text(json.dumps({"status": status, "gate": {"digest": digest, "failed": []}}))
    (d / "task.json").write_text(json.dumps({"upstream": {"commit": pin}}))
    return d


class SchemaTests(unittest.TestCase):
    def test_the_record_validates(self) -> None:
        self.assertEqual(default_store().validate(RECORD, "sim-lock.schema.json"), [])

    def test_run_env_accepts_exact_egl_overrides(self) -> None:
        store = default_store()
        for run_env in (
            {"MUJOCO_GL": "egl"},
            {"PYOPENGL_PLATFORM": "egl"},
            {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "EGL_PLATFORM": "surfaceless",
             "LIBGL_ALWAYS_SOFTWARE": "1"},
        ):
            with self.subTest(run_env=run_env):
                record = copy.deepcopy(RECORD)
                record["environment"]["run_env"] = run_env
                self.assertEqual(store.validate(record, "sim-lock.schema.json"), [])
                self.assertEqual(check_record(record), [])

    def test_run_env_refuses_other_gl_values_and_similar_names(self) -> None:
        store = default_store()
        for name in ("MUJOCO_GL", "PYOPENGL_PLATFORM"):
            cases = [(name, value) for value in ("osmesa", "glfw", "EGL", "egl ", "egl\n", "", 1, None)]
            cases.extend(((name + "_EXTRA", "egl"), (name + "\n", "egl")))
            for key, value in cases:
                with self.subTest(name=key, value=value):
                    record = copy.deepcopy(RECORD)
                    record["environment"]["run_env"] = {key: value}
                    self.assertTrue(store.validate(record, "sim-lock.schema.json"))
                    self.assertTrue(check_record(record))

    def test_resource_memory_validates_against_the_schema_and_checker(self) -> None:
        store = default_store()
        self.assertEqual(check_record(RECORD), [])
        for resources, valid in (
            ({"memory_mb": 512}, True),
            ({"memory_mb": 8192}, True),
            ({"memory_mb": 8192.0}, True),
            ({"memory_mb": 65536}, True),
            ({"memory_mb": 511}, False),
            ({"memory_mb": 65537}, False),
            ({"memory_mb": 8192.5}, False),
            ({"memory_mb": "8192"}, False),
            ({"memory_mb": True}, False),
            ({"memory_mb": None}, False),
            ({"memory_mb": 8192, "cpus": 2}, False),
            ({}, False),
            ([], False),
            (None, False),
        ):
            with self.subTest(resources=resources):
                record = copy.deepcopy(RECORD)
                record["environment"]["resources"] = resources
                self.assertEqual(not store.validate(record, "sim-lock.schema.json"), valid)
                problems = check_record(record)
                self.assertEqual(not problems, valid)
                if problems:
                    self.assertIn("environment.resources", problems[0])

    def test_a_non_ros_install_keeps_any_non_empty_command(self) -> None:
        """The parent schema accepts these. The pip rules apply to a ROS record only."""
        store = default_store()
        for command in (
            "pip  install numpy",
            "pip install 'numpy",
            "pip install --index-url https://example.invalid/simple numpy",
            "echo hello",
        ):
            record = copy.deepcopy(RECORD)
            record["environment"]["install"] = [command]
            self.assertEqual(store.validate(record, "sim-lock.schema.json"), [], command)
            self.assertEqual(check_record(record), [], command)

    def test_a_record_without_gate_or_with_another_backend_is_invalid(self) -> None:
        for change in ({"gate": None}, {"backend": "fake"}):
            record = {k: v for k, v in copy.deepcopy(RECORD).items() if k not in change or change[k] is not None}
            record.update({k: v for k, v in change.items() if v is not None})
            self.assertNotEqual(default_store().validate(record, "sim-lock.schema.json"), [], change)

    def test_run_settings_are_optional_and_build_env_keys_are_closed(self) -> None:
        store = default_store()
        record = copy.deepcopy(RECORD)
        record["environment"].update({
            "display": "xvfb", "writable_env": True, "source_on_path": False,
            "build_env": {"SETUPTOOLS_SCM_PRETEND_VERSION": "1.2.3",
                          "SETUPTOOLS_SCM_PRETEND_VERSION_FOR_GYM": "1.2.3", "PBR_VERSION": "4.0"},
        })
        self.assertEqual(store.validate(record, "sim-lock.schema.json"), [])
        for build_env in ({"PATH": "1"}, {"setuptools_scm_pretend_version": "1"},
                          {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_gym": "1"},
                          {"SETUPTOOLS_SCM_PRETEND_VERSION": "1 2"},
                          {"PBR_VERSION": ""}, {"PBR_VERSION": "1" * 65}):
            bad = copy.deepcopy(RECORD)
            bad["environment"]["build_env"] = build_env
            self.assertNotEqual(store.validate(bad, "sim-lock.schema.json"), [], build_env)
        for change in ({"display": "screen"}, {"writable_env": "yes"}):
            bad = copy.deepcopy(RECORD)
            bad["environment"].update(change)
            self.assertNotEqual(store.validate(bad, "sim-lock.schema.json"), [], change)

    def test_source_on_path_accepts_and_preserves_relative_directories(self) -> None:
        store = default_store()
        record = copy.deepcopy(RECORD)
        record["notes"] = "the source tree of the pinned commit is on PYTHONPATH"
        for value in ("gym-kinova-gripper", "Vendor_1/.python/pkg.v2", "...", "a" * 255):
            with self.subTest(value=value):
                record["environment"]["source_on_path"] = value
                self.assertEqual(store.validate(record, "sim-lock.schema.json"), [])
                self.assertEqual(check_record(record), [])
                self.assertEqual(run_settings(record)["source_on_path"], value)

    def test_source_on_path_rejects_invalid_directories_and_types(self) -> None:
        store = default_store()
        record = copy.deepcopy(RECORD)
        for value in (
            "", ".", "..", "../python", "code/../python", "code/..", "./python", "code/./python", "code/.",
            "/python", "code//python", "code/", "code\\python", "code:python", "code+python", "café", "code\n",
            "a" * 254 + "/b", None, 1, ["python"], {"path": "python"},
        ):
            record["environment"]["source_on_path"] = value
            with self.subTest(value=value, validator="schema"):
                self.assertTrue(store.validate(record, "sim-lock.schema.json"))
            with self.subTest(value=value, validator="record"):
                self.assertTrue(any("environment.source_on_path" in reason for reason in check_record(record)))


class InstallValidationTests(unittest.TestCase):
    def test_pinned_git_requirements_are_allowed_as_pip_arguments(self) -> None:
        for requirement in (
            f"dep @ git+https://git.example.invalid/Owner/repo@{COMMIT}",
            f"Dep_name[render,io-extra] @ git+https://example.invalid/owner/repo.git@{COMMIT}",
        ):
            with self.subTest(requirement=requirement):
                command = f"pip install --no-deps '{requirement}' numpy"
                problems: list[str] = []
                _check_install({"install": [command]}, problems)
                self.assertEqual(problems, [])
                self.assertIn(f"'{requirement}' numpy", install_script("3.10", [command]))

    def test_only_pinned_git_requirements_get_the_url_exception(self) -> None:
        repo = "example.invalid/owner/repo.git"
        requirement = f"dep @ git+https://{repo}@{COMMIT}"
        for arguments in (
            f"'dep @ git+https://{repo}@main'",
            f"'dep @ git+https://{repo}@v1.0'",
            f"'dep @ git+https://{repo}@{COMMIT[:12]}'",
            f"'dep @ git+https://{repo}@{COMMIT.upper()}'",
            f"'dep @ git+http://{repo}@{COMMIT}'",
            f"'dep @ git+ssh://{repo}@{COMMIT}'",
            f"'dep @ git+https://user@{repo}@{COMMIT}'",
            f"'dep @ git+https://{repo}@{COMMIT}?ref=main'",
            f"'dep @ git+https://{repo}@{COMMIT}#subdirectory=src'",
            f"'dep @ git+https://example.invalid/owner/../repo@{COMMIT}'",
            f"'dep @ git+https://example.invalid/owner/nested/repo@{COMMIT}'",
            f"git+https://{repo}@{COMMIT}",
            f"'{requirement} https://example.invalid/other'",
            f"'{requirement}' https://example.invalid/other.whl",
            f"'{requirement}' /outside",
            f"-r '{requirement}'",
            f"--editable='{requirement}'",
        ):
            with self.subTest(arguments=arguments):
                command = f"pip install {arguments}"
                problems: list[str] = []
                _check_install({"install": [command]}, problems)
                self.assertEqual(len(problems), 1)
                self.assertIn("environment.install[0] is refused", problems[0])
                with self.assertRaisesRegex(SimUsage, "environment.install command is refused"):
                    install_script("3.10", [command])


class FreshnessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _with_record(self, **package: str) -> Path:
        d = _package(self.root, **package)
        (d / SIM_LOCK_FILE).write_text(json.dumps(RECORD))
        return d

    def test_no_record_is_neither_stale_nor_in_the_market(self) -> None:
        d = _package(self.root)
        self.assertEqual(staleness(d), [])
        self.assertIsNone(market_sim(d))

    def test_a_fresh_record_gives_the_market_field(self) -> None:
        d = self._with_record()
        self.assertEqual(staleness(d), [])
        self.assertEqual(market_sim(d), {"status": "contract_checked", "platform": "linux/arm64", "python": "3.10",
                                         "checked_at": "2026-11-17"})

    def test_a_changed_package_digest_makes_it_stale(self) -> None:
        d = self._with_record(digest="sha256:" + "d" * 64)
        self.assertTrue(any("fake_gate_digest" in r for r in staleness(d)))
        self.assertIsNone(market_sim(d))

    def test_a_moved_pin_makes_it_stale(self) -> None:
        d = self._with_record(pin="e" * 40)
        self.assertTrue(any("upstream.commit" in r for r in staleness(d)))
        self.assertIsNone(market_sim(d))

    def test_a_package_that_no_longer_passes_makes_it_stale(self) -> None:
        d = self._with_record(status="blocked")
        self.assertIn("RESULT.json does not say pass", staleness(d))

    def test_a_record_without_a_deployment_digest_stays_fresh_when_the_file_appears(self) -> None:
        d = self._with_record()
        (d / "sim.deployment.json").write_text("{}\n", encoding="utf-8")
        self.assertEqual(staleness(d), [])
        self.assertIsNotNone(market_sim(d))

    def test_a_changed_deployment_file_makes_a_recorded_digest_stale(self) -> None:
        d = self._with_record()
        (d / "sim.deployment.json").write_bytes(b'{"v":1}\n')
        lock = copy.deepcopy(RECORD)
        lock["deployment_digest"] = "sha256:" + "a" * 64
        (d / SIM_LOCK_FILE).write_text(json.dumps(lock), encoding="utf-8")
        self.assertIn("sim.deployment.json changed since this record; the environment is stale", staleness(d))
        (d / "sim.deployment.json").write_bytes(b"")
        # A dangling replacement is a different digest. The absent key above is what stays fresh.
        self.assertTrue(any("sim.deployment.json changed" in item for item in staleness(d)))


class GateAndMarketTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "thermostat"
        shutil.copytree(EXAMPLE, self.pkg, ignore=shutil.ignore_patterns("__pycache__", "check-report.json"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _g1_codes(self) -> list[str]:
        report = run_check(self.pkg, "fake", write_report=False)
        g1 = next(g for g in report["gates"] if g["id"] == "G1")
        return [f["code"] for f in g1["findings"]]

    def test_g1_rejects_an_invalid_record(self) -> None:
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps({"backend": "sim"}))
        self.assertIn("G1.INVALID_FILE", self._g1_codes())

    def test_g1_accepts_a_valid_record(self) -> None:
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(RECORD))
        self.assertNotIn("G1.INVALID_FILE", self._g1_codes())

    def test_g1_accepts_run_settings_and_rejects_a_build_env_key(self) -> None:
        record = copy.deepcopy(RECORD)
        record["environment"].update({"display": "xvfb", "writable_env": True, "source_on_path": True,
                                      "build_env": {"PBR_VERSION": "1.2.3"}})
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertNotIn("G1.INVALID_FILE", self._g1_codes())
        record["environment"]["build_env"] = {"LD_PRELOAD": "1"}
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertIn("G1.INVALID_FILE", self._g1_codes())

    def test_the_market_entry_carries_sim_only_when_fresh(self) -> None:
        root = Path(self.tmp.name)
        # The tutorial is synthetic (upstream null); give this copy's card a pin so a record can match it.
        task = json.loads((self.pkg / "task.json").read_text())
        task["upstream"] = {**(task.get("upstream") or {}), "commit": COMMIT}
        (self.pkg / "task.json").write_text(json.dumps(task))
        result = json.loads((self.pkg / "RESULT.json").read_text())
        self.assertEqual(result["status"], "pass")
        self.assertNotIn("sim", market.build_entry(self.pkg, root))
        record = copy.deepcopy(RECORD)
        record["fake_gate_digest"] = result["gate"]["digest"]
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertEqual(staleness(self.pkg), [])
        self.assertEqual(market.build_entry(self.pkg, root)["sim"]["platform"], "linux/arm64")
        self.assertNotIn("resources", market.build_entry(self.pkg, root)["sim"])
        record["environment"]["resources"] = {"memory_mb": 8192}
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertEqual(market.build_entry(self.pkg, root)["sim"]["resources"], {"memory_mb": 8192})
        record["environment"]["resources"]["memory_mb"] = 65537
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertNotIn("resources", market.build_entry(self.pkg, root)["sim"])
        record["environment"]["resources"]["memory_mb"] = 8192
        record["fake_gate_digest"] = DIGEST   # the driver changed after the run
        (self.pkg / SIM_LOCK_FILE).write_text(json.dumps(record))
        self.assertNotIn("sim", market.build_entry(self.pkg, root))


class RunSettingsTests(unittest.TestCase):
    """Fields win when they are present. Older records keep the same facts in ``notes``."""

    def test_notes_phrases_supply_the_three_settings(self) -> None:
        lock = copy.deepcopy(RECORD)
        lock["notes"] = ("the installed environment was writable during the gate: the upstream writes into its "
                         "package. The gate ran under Xvfb. the source tree of the pinned commit is on PYTHONPATH")
        self.assertEqual(run_settings(lock), {
            "display": "xvfb", "writable_env": True, "source_on_path": True, "build_env": {},
            "graphics": None, "lfs": None, "assets": [], "asset_mount": None, "run_env": {}, "repo_url": None,
            "checkout_name": None,
        })
        lock["notes"] = "see the installed environment was writable during the gate"
        self.assertFalse(run_settings(lock)["writable_env"])

    def test_a_present_field_wins_over_the_notes_phrase(self) -> None:
        lock = copy.deepcopy(RECORD)
        lock["notes"] = ("the installed environment was writable during the gate. "
                         "the source tree of the pinned commit is on PYTHONPATH. Xvfb was used.")
        lock["environment"]["writable_env"] = False
        lock["environment"]["source_on_path"] = False
        lock["environment"]["build_env"] = {"SETUPTOOLS_SCM_PRETEND_VERSION": "0.4"}
        settings = run_settings(lock)
        self.assertEqual(settings["display"], "xvfb")
        self.assertFalse(settings["writable_env"])
        self.assertFalse(settings["source_on_path"])
        self.assertEqual(settings["build_env"], {"SETUPTOOLS_SCM_PRETEND_VERSION": "0.4"})

    def test_every_shipped_record_still_validates_and_its_notes_still_parse(self) -> None:
        # G1's check of this file is the schema validation (driver.check, G1.INVALID_FILE).
        store = default_store()
        locks = sorted((REPO / "MHS" / "drivers").rglob("sim.lock.json"))
        self.assertGreaterEqual(len(locks), 136)
        for path in locks:
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(store.validate(document, "sim-lock.schema.json"), [], str(path))
        drivers = REPO / "MHS" / "drivers"

        def load(relative: str) -> dict:
            return json.loads((drivers / relative / "sim.lock.json").read_text(encoding="utf-8"))

        display = run_settings(load("robots/fmdazhar__mujoco_sim"))
        self.assertEqual(display["display"], "xvfb")
        self.assertFalse(display["writable_env"])
        self.assertFalse(display["source_on_path"])
        self.assertTrue(run_settings(load("robots/iit-dlslab__gym-quadruped"))["writable_env"])
        self.assertTrue(run_settings(load("labs/cooper-group-uol-robotics__panda_chemistry_gym"))["source_on_path"])
        plain = run_settings(load("robots/huggingface__gym-pusht"))
        self.assertEqual(plain, {
            "display": None, "writable_env": False, "source_on_path": False, "build_env": {},
            "graphics": None, "lfs": None, "assets": [], "asset_mount": None, "run_env": {}, "repo_url": None,
            "checkout_name": None,
        })


if __name__ == "__main__":
    unittest.main()
