"""What the server waits for an MCP e-stop, and what G6 counts while the latch is held.

The protective transaction of an MCP client bridge runs inside ``stop_timeout_ms``.
The server waits ``safety.estop.latency_ms`` (1000 ms when the manifest states
none). A class that declares the transaction publishes a latency at least as
long as ``stop_timeout_ms``, so the server does not give up on a stop that is
still inside its own declaration.

G6 counts a command that reaches the native or the bridge after the latch.
The server's own protective retries (phase ``estop``) are not commands that
got past the latch.
"""
from __future__ import annotations

import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from mhs.adapter import load_driver
from mhs.client import InProcessTransport, MHSClient
from mhs.driver import build_server, close_server
from mhs.driver.behaviour import BehaviourRun
from mhs.driver.loader import import_driver_module
from mhs.testing.recorder import Call

REPO = Path(__file__).resolve().parents[4]
EXEMPLAR = REPO / "MHS/drivers/labs/mattjax16__rigol-dho-mcp"
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/mcp_rigol"
# Inside the fixture's 1500 ms stop and past the server's undeclared 1000 ms wait.
_SERVER_GAP_S = 1.10


def _open(directory: Path):
    driver = load_driver(directory, backend="fake")
    server = build_server(driver)
    client = MHSClient(InProcessTransport(server))
    client.hello()
    device = next(iter(server.devices))
    session = client.open_session([device], mode=server.devices[device].mode)["session_id"]
    return driver.native, client, server, device, session


class ProtectiveBudgetTests(unittest.TestCase):
    def test_server_waits_out_a_stop_that_is_still_inside_its_declaration(self):
        """A protective command of 1.10 s finishes inside the fixture's 1500 ms stop.

        The server used to wait its undeclared 1000 ms and report a timeout while
        that command was still inside ``stop_timeout_ms``. The model raises
        ``estop_latency_ms`` to the stop, so this confirmation completes.
        """
        module = import_driver_module(FIXTURE)
        peer, client, server, device, session = _open(FIXTURE)
        self.addCleanup(close_server, server)
        self.addCleanup(client.close)
        burned = {"done": False}

        def before(message, lane):
            params = message.get("params") or {}
            if burned["done"] or lane != "protective" or params.get("name") != "run_control":
                return
            burned["done"] = True
            deadline = time.monotonic() + _SERVER_GAP_S
            while time.monotonic() < deadline:
                pass

        peer.before = before
        stopped = client.estop("budget", device_id=device, session_id=session)
        self.assertTrue(burned["done"])
        self.assertEqual(stopped["status"], "completed", stopped)
        self.assertTrue(stopped["output"]["safe_state_achieved"], stopped)
        model = module.Driver.driver_model()
        self.assertGreaterEqual(model.estop_latency_ms or 0, module.CONFIG["stop_timeout_ms"])


class LatchCountTests(unittest.TestCase):
    def _run(self, phase: str) -> BehaviourRun:
        refused = {"status": "rejected", "error": {"mhs_code": "MHS.SAFETY.ESTOP_ENGAGED"}}

        class Session:
            def command(self, capability_id, payload):
                return refused

        class Endpoint:
            session = Session()

            def mark(self):
                return (0, 0)

            def actuations(self, mark):
                return [Call(0, "exchange", "call", phase), Call(1, "exchange", "call", phase)], []

        run = BehaviourRun(endpoint=lambda **_kwargs: None, model=None, hardware_view=None)
        run._latched(Endpoint(), SimpleNamespace(capability_id="x-cap.example.v1"), {}, "x-cap.example.v1")
        return run

    def test_estop_phase_retries_are_not_commands_past_the_latch(self):
        self.assertEqual(self._run("estop").findings, [])

    def test_an_act_phase_call_while_latched_is_still_a_finding(self):
        findings = self._run("act").findings
        self.assertTrue(any(code == "G6.LATCH_NOT_ENFORCED" for code, *_rest in findings), findings)

    def test_a_reset_phase_call_while_latched_is_still_a_finding(self):
        findings = self._run("reset").findings
        self.assertTrue(any(code == "G6.LATCH_NOT_ENFORCED" for code, *_rest in findings), findings)

    def test_a_bridge_call_beside_an_estop_retry_is_still_a_finding(self):
        """Filtering phase ``estop`` must not drop a command the bridge forwarded."""
        refused = {"status": "rejected", "error": {"mhs_code": "MHS.SAFETY.ESTOP_ENGAGED"}}

        class Session:
            def command(self, capability_id, payload):
                return refused

        class Endpoint:
            session = Session()

            def mark(self):
                return (0, 0)

            def actuations(self, mark):
                return [Call(0, "exchange", "call", "estop")], [Call(1, "call", "call", "act")]

        run = BehaviourRun(endpoint=lambda **_kwargs: None, model=None, hardware_view=None)
        run._latched(Endpoint(), SimpleNamespace(capability_id="x-cap.example.v1"), {}, "x-cap.example.v1")
        self.assertEqual(len(run.findings), 1, run.findings)
        self.assertEqual(run.findings[0][0], "G6.LATCH_NOT_ENFORCED")
        self.assertIn("0 native and 1 bridge call(s) were made", run.findings[0][1])


if __name__ == "__main__":
    unittest.main()
