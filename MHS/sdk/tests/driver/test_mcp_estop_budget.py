"""The MCP e-stop's budget, and what G6 counts while the latch is held.

The protective transaction is one command exchange plus a fresh observation
(``McpClientBridge._stop``). Each exchange is capped at ``request_timeout_ms``
and the whole transaction at ``stop_timeout_ms``. The server waits
``safety.estop.latency_ms`` from the call and never past the caller's
``deadline_ms``. A class that declares this transaction publishes a latency at
least as long as ``stop_timeout_ms``.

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
from mhs.bridge.mcp_client import McpClientBridge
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


def _install_bridge_clock(offset: list[float]):
    """Move only the MCP bridge's monotonic clock. The server keeps the real one."""
    import mhs.bridge.mcp_client as bridge

    original = bridge.time

    class _Clock:
        def monotonic(self):
            return original.monotonic() + offset[0]

        def __getattr__(self, name):
            return getattr(original, name)

    bridge.time = _Clock()
    return original


class ProtectiveBudgetTests(unittest.TestCase):
    def tearDown(self):
        import mhs.bridge.mcp_client as bridge

        if getattr(self, "_clock", None) is not None:
            bridge.time = self._clock
            self._clock = None
        if getattr(self, "_exchange", None) is not None:
            McpClientBridge._exchange = self._exchange
            self._exchange = None

    def test_command_slice_still_leaves_the_confirmation(self):
        """A stop command that uses its whole request slice must still be confirmed.

        After the protective ``run_control`` has been accepted, the bridge clock
        advances by the dispatch budget that exchange was given (plus the
        millisecond ``timeout_ms`` truncates). The peer answered immediately;
        only the budget moves. When ``stop_timeout_ms`` is that one slice, the
        fresh ``get_status`` is already past ``deadline_at`` and the server
        reports the safe state unreached. When the stop covers a second slice,
        the same advance leaves the observation inside the transaction.
        """
        module = import_driver_module(EXEMPLAR)
        peer, client, server, device, session = _open(EXEMPLAR)
        self.addCleanup(close_server, server)
        self.addCleanup(client.close)
        offset = [0.0]
        self._clock = _install_bridge_clock(offset)
        spent = {"done": False}
        original = McpClientBridge._exchange
        self._exchange = original

        def exchange(self, tool, arguments, context, epoch, protective=False):
            result = original(self, tool, arguments, context, epoch, protective=protective)
            if not spent["done"] and protective and tool == "run_control":
                spent["done"] = True
                # One request slice, measured as the budget this call was given.
                offset[0] += peer.calls[-1]["timeout_ms"] / 1000.0 + 0.001
            return result

        McpClientBridge._exchange = exchange
        stopped = client.estop("budget", device_id=device, session_id=session)
        self.assertTrue(spent["done"], peer.calls)
        protective = [call for call in peer.calls if call["lane"] == "protective"]
        self.assertGreaterEqual(len(protective), 1, peer.calls)
        self.assertEqual(protective[0]["message"]["params"]["name"], "run_control")
        self.assertGreaterEqual(protective[0]["timeout_ms"], module.CONTROLLED_REQUEST_TIMEOUT_MS - 50)
        self.assertEqual(stopped["status"], "completed", stopped)
        self.assertTrue(stopped["output"]["safe_state_achieved"], stopped)
        self.assertEqual(protective[1]["message"]["params"]["name"], "get_status")
        self.assertGreaterEqual(module.CONTROLLED_STOP_TIMEOUT_MS, module.CONTROLLED_REQUEST_TIMEOUT_MS * 2)
        self.assertGreaterEqual(module.RigolDhoMcp.estop_latency_ms or 0, module.CONTROLLED_STOP_TIMEOUT_MS)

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

    def test_a_stop_of_one_request_still_confirms_when_the_command_uses_its_slice(self):
        """A protective transaction declared as one request slice still confirms.

        ``request_timeout_ms`` and ``stop_timeout_ms`` are both 400 ms. After
        ``run_control`` the bridge clock advances by the dispatch budget that
        exchange was given. An equal share of the stop leaves ``get_status``
        inside the transaction. Giving the command the whole stop does not.
        """
        import importlib

        from mhs.driver.mcp_client_config import compile_mcp_client
        from mhs.driver.mcp_client_driver import _command_maps

        module = import_driver_module(FIXTURE)
        peer = importlib.import_module(".fake", module.__package__).ControlledPeer()
        raw = dict(module.CONFIG)
        raw["request_timeout_ms"] = 400
        raw["stop_timeout_ms"] = 400
        config = compile_mcp_client(raw, _command_maps(module.Driver), module.Driver.reads)
        bridge = McpClientBridge(config, transport=peer)
        self.addCleanup(bridge.close)
        offset = [0.0]
        self._clock = _install_bridge_clock(offset)
        spent = {"done": False}
        original = McpClientBridge._exchange
        self._exchange = original

        def exchange(self, tool, arguments, context, epoch, protective=False):
            result = original(self, tool, arguments, context, epoch, protective=protective)
            if not spent["done"] and protective and tool == "run_control":
                spent["done"] = True
                offset[0] += peer.calls[-1]["timeout_ms"] / 1000.0 + 0.001
            return result

        McpClientBridge._exchange = exchange
        stopped = bridge.estop("budget")
        self.assertTrue(spent["done"], peer.calls)
        protective = [call for call in peer.calls if call["lane"] == "protective"]
        self.assertGreaterEqual(len(protective), 2, peer.calls)
        self.assertEqual(protective[0]["message"]["params"]["name"], "run_control")
        self.assertLessEqual(protective[0]["timeout_ms"], 250)
        self.assertTrue(stopped["safe_state_achieved"], stopped)
        self.assertEqual(protective[1]["message"]["params"]["name"], "get_status")

    def test_a_delay_before_entry_does_not_extend_the_manifest_budget(self):
        """Both budgets are 400 ms, the bridge is entered 200 ms late, and the command takes 242 ms.

        The server answers within ``safety.estop.latency_ms`` of the call
        (CORE-074), so this receipt fails around 400 ms. A 900 ms caller
        deadline does not extend that wait, and the stop is not given a fresh
        400 ms at the moment the bridge is entered.
        """
        peer, client, server, device, session = _open(FIXTURE)
        self.addCleanup(close_server, server)
        self.addCleanup(client.close)
        live = server.devices[device]
        live.safety.estop["latency_ms"] = 400
        live.bridge.inner._config["stop_timeout_ms"] = 400
        burned = {"done": False}

        def before(message, lane):
            params = message.get("params") or {}
            if burned["done"] or lane != "protective" or params.get("name") != "run_control":
                return
            burned["done"] = True
            time.sleep(0.242)

        peer.before = before
        original = McpClientBridge.estop

        def delayed(self, reason="", ctx=None):
            time.sleep(0.200)
            return original(self, reason, ctx)

        McpClientBridge.estop = delayed
        self.addCleanup(setattr, McpClientBridge, "estop", original)
        started = time.monotonic()
        stopped = client.estop("budget", device_id=device, session_id=session, deadline_ms=900)
        elapsed = time.monotonic() - started
        self.assertTrue(burned["done"])
        self.assertEqual(stopped["status"], "failed", stopped)
        self.assertFalse(stopped["output"]["safe_state_achieved"], stopped)
        self.assertGreater(elapsed, 0.35)
        self.assertLess(elapsed, 0.55)
        # The command is still inside the bridge's own 400 ms when the server
        # has already answered. Let it return before the server is closed.
        time.sleep(0.25)

    def test_an_immediate_failure_does_not_wait_out_the_caller_deadline(self):
        """A stop that fails before it can publish a deadline returns at once.

        Latency is 400 ms and the caller allowed 900 ms. The receipt is
        ``native_failed`` well inside the manifest budget.
        """
        _peer, client, server, device, session = _open(FIXTURE)
        self.addCleanup(close_server, server)
        self.addCleanup(client.close)
        live = server.devices[device]
        live.safety.estop["latency_ms"] = 400
        original = McpClientBridge.estop

        def boom(self, reason="", ctx=None):
            raise RuntimeError("stop refused before any deadline")

        McpClientBridge.estop = boom
        self.addCleanup(setattr, McpClientBridge, "estop", original)
        started = time.monotonic()
        stopped = client.estop("boom", device_id=device, session_id=session, deadline_ms=900)
        elapsed = time.monotonic() - started
        self.assertEqual(stopped["status"], "failed", stopped)
        self.assertLess(elapsed, 0.25, elapsed)
        self.assertEqual(stopped["error"]["details"]["reason"], "native_failed")

    def test_a_stop_that_cannot_fund_its_command_is_refused_at_compile(self):
        """The initial command slice is 0 only when the stop is 1 ms and shorter than the request.

        ``monotonic() >= deadline`` is the pre-dispatch check, so a positive
        fraction of a millisecond can still send. ``stop_timeout_ms`` 1 with
        ``request_timeout_ms`` 1 leaves a 0.5 ms slice and is accepted. The
        worker's 1 ms floor applies only after admission.
        """
        import importlib

        from mhs.driver.mcp_client_config import compile_mcp_client
        from mhs.driver.mcp_client_driver import _command_maps
        from mhs.driver.spec import DriverDefinitionError

        module = import_driver_module(FIXTURE)
        raw = dict(module.CONFIG)
        raw["request_timeout_ms"] = 500
        raw["stop_timeout_ms"] = 1
        with self.assertRaises(DriverDefinitionError) as caught:
            compile_mcp_client(raw, _command_maps(module.Driver), module.Driver.reads)
        self.assertIn("cannot fund dispatch", str(caught.exception))
        raw["request_timeout_ms"] = 1
        raw["stop_timeout_ms"] = 1
        compiled = compile_mcp_client(raw, _command_maps(module.Driver), module.Driver.reads)
        self.assertEqual(compiled["stop_timeout_ms"], 1)
        self.assertEqual(compiled["request_timeout_ms"], 1)
        peer = importlib.import_module(".fake", module.__package__).ControlledPeer()
        bridge = McpClientBridge(compiled, transport=peer)
        self.addCleanup(bridge.close)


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
