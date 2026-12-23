"""FID-015: a declared tick lasts ``timestep_ms`` and a step receipt reports ticks and the simulated duration.

The physics-tick binding is the SDK's own (``physics_ticks_v1``) over a synthetic clock. The control-tick binding is that
endpoint seen through a transport that restates it in control ticks, because the SDK has no control-tick accounting; the
same transport falsifies one statement at a time.
"""

from __future__ import annotations

import copy
import unittest
import warnings

from mhs.conformance import run_suite
from mhs.driver import build_server
from tests.conformance import support
from tests.conformance.support import entry
from tests.driver.test_gymnasium_timing import timed_driver

STEP = "cap.world.step.v1"
TIMING = "openmhs_simulation_timing"
DECIMATION = 5


def _walk(value, visit):
    if isinstance(value, dict):
        visit(value)
        for item in value.values():
            _walk(item, visit)
    elif isinstance(value, list):
        for item in value:
            _walk(item, visit)


class Restated(support.Loopback):
    """The endpoint with its manifests and step receipts passed through ``manifest`` and ``receipt``."""

    def __init__(self, server, manifest=None, receipt=None):
        super().__init__(server)
        self._manifest, self._receipt = manifest, receipt

    def request(self, message, timeout=None):
        response = copy.deepcopy(super().request(message, timeout))

        def visit(node):
            # hello carries a summary of each device without the descriptor; it stays as it is
            if self._manifest and isinstance(node.get("fidelity"), dict) and any(
                    TIMING in (item.get("x-vendor") or {}) for item in node.get("capabilities") or []
                    if isinstance(item, dict)):
                self._manifest(node)
            if self._receipt and node.get("capability_id") == STEP and isinstance(node.get("progress"), dict) \
                    and TIMING in (node.get("x-vendor") or {}):
                self._receipt(node)

        _walk(response, visit)
        return response


def _descriptor(manifest):
    return next(item for item in manifest["capabilities"] if item["capability_id"] == STEP)["x-vendor"][TIMING]


def control_manifest(manifest):
    _descriptor(manifest)["tick_unit"] = "control"
    manifest["fidelity"]["timestep_ms"] = _descriptor(manifest)["control_period_ms"]
    manifest["fidelity"]["gaps"] = [*manifest["fidelity"]["gaps"], f"one tick is {DECIMATION} physics steps"]


def control_receipt(receipt):
    receipt["progress"]["ticks"] //= DECIMATION


class SimulatedTimeTests(unittest.TestCase):
    def verdict(self, *, manifest=None, receipt=None, server=None):
        from mhs.client import MHSClient

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if server is None:
                driver = timed_driver()
                self.addCleanup(driver.close)
                server = build_server(driver)
                self.addCleanup(server.close)
            client = MHSClient(Restated(server, manifest, receipt))
            client.hello()
            return entry(run_suite(client, profile="MHS-Sim", level="CL4"), "FID-015")

    def test_physics_ticks_pass_with_the_duration_they_report(self):
        case = self.verdict()
        self.assertEqual((case["status"], case["required"], case["spec_ref"]), ("pass", True, "FID-015"), case)
        self.assertIn("5 physics tick(s) of 2 ms = 10 ms", case["detail"])

    def test_control_ticks_pass_with_the_control_period(self):
        case = self.verdict(manifest=control_manifest, receipt=control_receipt)
        self.assertEqual((case["status"], case["required"]), ("pass", True), case)
        self.assertIn("1 control tick(s) of 10 ms = 10 ms", case["detail"])

    def test_each_false_statement_fails(self):
        def timestep_is_the_control_period(manifest):
            manifest["fidelity"]["timestep_ms"] = 10

        def control_ticks_named_by_the_physics_timestep(manifest):
            control_manifest(manifest)
            manifest["fidelity"]["timestep_ms"] = 2

        def undisclosed(manifest):
            control_manifest(manifest)
            manifest["fidelity"]["gaps"] = ["no wall-clock pacing"]

        def unknown_unit(manifest):
            _descriptor(manifest)["tick_unit"] = "frame"

        def no_count(receipt):
            receipt["progress"].pop("ticks")

        def too_many(receipt):
            receipt["progress"]["ticks"] += 1

        def no_duration(receipt):
            receipt["x-vendor"][TIMING]["simulated_duration_ms"] = None

        def wrong_duration(receipt):
            receipt["x-vendor"][TIMING]["simulated_duration_ms"] /= DECIMATION

        for name, changes, reason in (
            ("control period for physics ticks", {"manifest": timestep_is_the_control_period}, "timestep_ms is 10"),
            ("physics timestep for control ticks",
             {"manifest": control_ticks_named_by_the_physics_timestep}, "timestep_ms is 2"),
            ("undisclosed physics steps", {"manifest": undisclosed}, "not disclosed"),
            ("unknown unit", {"manifest": unknown_unit}, "tick_unit 'frame'"),
            ("no count", {"receipt": no_count}, "progress.ticks None"),
            ("more ticks than requested", {"receipt": too_many}, "progress.ticks 6"),
            ("no duration", {"receipt": no_duration}, "duration of None"),
            ("wrong duration", {"receipt": wrong_duration}, "duration of 2.0"),
        ):
            with self.subTest(name):
                case = self.verdict(**changes)
                self.assertEqual((case["status"], case["required"]), ("fail", True), case)
                self.assertIn(reason, case["detail"])

    def test_an_endpoint_without_an_account_of_time_is_skipped_and_not_capped(self):
        case = self.verdict(server=support.heater_server()[0])
        self.assertEqual((case["status"], case["required"]), ("skip", False), case)
        self.assertIn("were not shown", case["detail"])


if __name__ == "__main__":
    unittest.main()
