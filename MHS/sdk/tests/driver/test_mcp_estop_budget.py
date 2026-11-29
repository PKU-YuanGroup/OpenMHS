"""What the server waits for an MCP e-stop.

The protective transaction of an MCP client bridge runs inside ``stop_timeout_ms``.
The server waits ``safety.estop.latency_ms``, or 1000 ms when no positive
latency is declared. A class whose stop is longer than what the server would
wait publishes the stop as the latency, so the server does not give up on a
stop that is still inside its own declaration; the wait is never shortened.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from mhs.adapter import load_driver
from mhs.client import InProcessTransport, MHSClient
from mhs.driver import build_server, close_server
from mhs.driver.loader import import_driver_module

REPO = Path(__file__).resolve().parents[4]
EXEMPLAR = REPO / "MHS/drivers/labs/mattjax16__rigol-dho-mcp"
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/mcp_rigol"


def _open(directory: Path):
    driver = load_driver(directory, backend="fake")
    server = build_server(driver)
    client = MHSClient(InProcessTransport(server))
    client.hello()
    device = next(iter(server.devices))
    session = client.open_session([device], mode=server.devices[device].mode)["session_id"]
    return driver.native, client, server, device, session


class ProtectiveBudgetTests(unittest.TestCase):
    def test_the_server_budget_covers_the_declared_stop(self):
        """The fixture's stop is 1500 ms and it declares no latency: the server must wait at least 1500 ms.

        On the main branch the server waited its 1000 ms default and reported a timeout for a protective
        command that was still inside ``stop_timeout_ms``.
        """
        module = import_driver_module(FIXTURE)
        _peer, client, server, device, _session = _open(FIXTURE)
        self.addCleanup(close_server, server)
        self.addCleanup(client.close)
        stop = module.CONFIG["stop_timeout_ms"]
        self.assertGreater(stop, 1000)
        self.assertGreaterEqual(server._estop_budget_ms(server.devices[device]), stop)
        self.assertEqual(module.Driver.driver_model().estop_latency_ms, stop)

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
        self.assertIsNone(self._latency(100, None))
        self.assertIsNone(self._latency(1000, None))
        # A stop longer than the default, or longer than a declared latency, is published.
        self.assertEqual(self._latency(1500, None), 1500)
        self.assertEqual(self._latency(100, 30), 100)
        # A declared latency longer than the stop is kept.
        self.assertEqual(self._latency(1500, 2000), 2000)
        self.assertEqual(self._latency(100, 250), 250)


if __name__ == "__main__":
    unittest.main()
