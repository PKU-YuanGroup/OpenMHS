"""What the server waits for an MCP e-stop, and what G6 counts while the latch is held.

The protective transaction of an MCP client bridge runs inside ``stop_timeout_ms``.
The server waits ``safety.estop.latency_ms`` (1000 ms when the manifest states
none). A class that declares the transaction publishes a latency at least as
long as ``stop_timeout_ms``, so the server does not give up on a stop that is
still inside its own declaration.

G6 counts a command that reaches the native or the bridge after the latch.
Native calls of phase ``estop`` made while the server itself called the
bridge's ``estop`` are the server's protective retries, not commands that got
past the latch; without such a server call the phase proves nothing.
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

    def _latency(self, stop_ms: int, declared_ms: int | None):
        """The latency a variant of the fixture driver publishes (None: the manifest states none)."""
        module = import_driver_module(FIXTURE)
        attributes = {"mcp_config": {**module.CONFIG, "stop_timeout_ms": stop_ms}}
        if declared_ms is not None:
            attributes["estop_latency_ms"] = declared_ms
        variant = type("Variant", (module.Driver,), attributes)
        return variant.driver_model().estop_latency_ms

    def test_the_published_latency_never_shortens_the_servers_wait(self):
        from mhs import server
        from mhs.driver import mcp_client_driver

        self.assertEqual(mcp_client_driver._SERVER_STOP_WAIT_MS, server._DEFAULT_ESTOP_BUDGET_MS)
        # A stop shorter than the server's default wait, with no latency declared: nothing is published,
        # so the server keeps waiting its default (publishing 100 ms would cut that wait to 100 ms).
        self.assertFalse(self._latency(100, None))
        self.assertFalse(self._latency(1000, None))
        # A stop longer than the default, or longer than a declared latency, is published.
        self.assertEqual(self._latency(1500, None), 1500)
        self.assertEqual(self._latency(100, 30), 100)
        # A declared latency longer than the stop is kept.
        self.assertEqual(self._latency(1500, 2000), 2000)
        self.assertEqual(self._latency(100, 250), 250)


class LatchCountTests(unittest.TestCase):
    """``_latched`` over a stand-in endpoint: which calls made during a refused command are findings."""

    REFUSED = {"status": "rejected", "error": {"mhs_code": "MHS.SAFETY.ESTOP_ENGAGED"}}

    def _run(self, native, bridge=(), *, server_stops=0, in_flight=False) -> BehaviourRun:
        refused = self.REFUSED

        class Session:
            def command(self, capability_id, payload):
                return refused

        class Harness:
            def estops(self, device_id, *, since=0):
                return [object()] * server_stops

            def busy(self, device_id):
                return in_flight

        class Endpoint:
            session = Session()
            harness = Harness()
            device_id = "device"

            def mark(self):
                return (0, 0)

            def actuations(self, mark):
                return list(native), list(bridge)

        run = BehaviourRun(endpoint=lambda **_kwargs: None, model=None, hardware_view=None)
        run._latched(Endpoint(), SimpleNamespace(capability_id="x-cap.example.v1"), {}, "x-cap.example.v1")
        return run

    @staticmethod
    def _calls(phase: str):
        return [Call(0, "exchange", "call", phase), Call(1, "exchange", "call", phase)]

    def _is_finding(self, run: BehaviourRun) -> bool:
        return any(code == "G6.LATCH_NOT_ENFORCED" for code, *_rest in run.findings)

    def test_estop_phase_calls_of_a_server_stop_are_not_commands_past_the_latch(self):
        self.assertEqual(self._run(self._calls("estop"), server_stops=1).findings, [])
        self.assertEqual(self._run(self._calls("estop"), in_flight=True).findings, [])

    def test_an_estop_phase_call_without_a_server_stop_is_a_finding(self):
        """The phase alone proves nothing: a driver can reach its stop hook from a read."""
        self.assertTrue(self._is_finding(self._run(self._calls("estop"))))

    def test_an_endpoint_that_cannot_tell_keeps_the_strict_count(self):
        refused = self.REFUSED

        class Session:
            def command(self, capability_id, payload):
                return refused

        class Endpoint:   # no harness: nothing shows a server stop
            session = Session()
            device_id = "device"

            def mark(self):
                return (0, 0)

            def actuations(self, mark):
                return [Call(0, "exchange", "call", "estop")], []

        run = BehaviourRun(endpoint=lambda **_kwargs: None, model=None, hardware_view=None)
        run._latched(Endpoint(), SimpleNamespace(capability_id="x-cap.example.v1"), {}, "x-cap.example.v1")
        self.assertTrue(self._is_finding(run))

    def test_an_act_phase_call_while_latched_is_still_a_finding(self):
        self.assertTrue(self._is_finding(self._run(self._calls("act"), server_stops=1)))

    def test_a_reset_phase_call_while_latched_is_still_a_finding(self):
        self.assertTrue(self._is_finding(self._run(self._calls("reset"), server_stops=1)))

    def test_a_bridge_call_beside_an_estop_retry_is_still_a_finding(self):
        """Filtering phase ``estop`` must not drop a command the bridge forwarded."""
        run = self._run([Call(0, "exchange", "call", "estop")], [Call(1, "call", "call", "act")], server_stops=1)
        self.assertEqual(len(run.findings), 1, run.findings)
        self.assertEqual(run.findings[0][0], "G6.LATCH_NOT_ENFORCED")
        self.assertIn("0 native and 1 bridge call(s) were made", run.findings[0][1])


if __name__ == "__main__":
    unittest.main()
