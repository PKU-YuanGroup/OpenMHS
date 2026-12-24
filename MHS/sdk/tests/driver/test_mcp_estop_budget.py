"""What the server waits for an MCP e-stop.

The protective transaction of an MCP client bridge runs inside ``stop_timeout_ms``.
The server waits ``safety.estop.latency_ms``, or 1000 ms when no positive
latency is declared. A class whose stop is longer than what the server would
wait publishes the stop as the latency, so the server does not give up on a
stop that is still inside its own declaration; the wait is never shortened.
"""
from __future__ import annotations

import asyncio
import contextvars
from dataclasses import replace
import io
import json
from pathlib import Path
import queue
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

from mhs import server as server_module, signals
from mhs.adapter import load_driver
from mhs.bridge.base import Bridge
from mhs.bridge.mcp_client import McpClientBridge
from mhs.client import InProcessTransport, MHSClient
from mhs.driver import build_server, close_server
from mhs.driver.loader import import_driver_module
from mhs.mcp import MCPProjection

REPO = Path(__file__).resolve().parents[4]
EXEMPLAR = REPO / "MHS/drivers/labs/mattjax16__rigol-dho-mcp"
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/mcp_rigol"
HANG_GUARD = 10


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


class ProtectiveReceiptTests(unittest.TestCase):
    def setUp(self):
        self.peer, self.client, self.server, self.did, self.session_id = _open(FIXTURE)
        self.addCleanup(close_server, self.server)
        self.addCleanup(self.client.close)
        self.device = self.server.devices[self.did]
        self.session = self.server._session(self.session_id)
        self.resource = self.device.primary_resource.resource_id
        self.enterContext(patch.object(time, "monotonic", return_value=100.0))
        self.enterContext(patch.object(server_module.MHSServer, "_estop_budget_ms", return_value=60_000))
        self.supervise = self.enterContext(patch.object(self.server, "_ensure_estop_supervisor"))
        self.state_hash = self.server._resource_state_hash
        self.hash_read = self.enterContext(patch.object(
            self.server, "_resource_state_hash", wraps=self.state_hash))
        self.receipt_join = self.join
        test = self

        class Worker(threading.Thread):
            def join(self, timeout=None):
                if self.name == "mhs-state-read" and timeout is not None:
                    test.receipt_join(self)
                else:
                    super().join(timeout)

        self.enterContext(patch.object(server_module, "threading", Mock(
            wraps=threading, Thread=Worker, Event=threading.Event)))

    def join(self, worker):
        threading.Thread.join(worker, HANG_GUARD)
        self.assertFalse(worker.is_alive(), f"{worker.name} did not finish")

    def wait(self, event):
        self.assertTrue(event.wait(HANG_GUARD), "scripted step was not reached")

    def stop(self, device_id=None):
        return self.client.estop("stop test", device_id=device_id or self.did,
                                 session_id=self.session_id, deadline_ms=60_000)

    def projection(self, name):
        projection = MCPProjection(self.client)
        return projection._tools_call(1, {"name": name, "arguments": {"device_id": self.did}})["structuredContent"]

    def retire_run(self, *, wait_for_listener=True):
        previous = self.peer.after
        workers = []

        def capture_worker(message, response, lane):
            if lane == "normal" and message["params"].get("name") == "get_status":
                workers.append(threading.current_thread())

        self.peer.trigger_status = "RUN"
        self.peer.after = capture_worker
        try:
            read = self.client.read(self.resource, self.did, session_id=self.session_id)
            self.assertEqual(read["state"]["trigger_status"], "RUN")
            self.assertEqual(len(workers), 1)
            if wait_for_listener:
                self.join(workers[0])
            return workers[0]
        finally:
            self.peer.after = previous

    def assert_unconfirmed(self, device_id=None):
        status = self.client.safety_status(device_id or self.did)
        self.assertTrue(status["estop"]["engaged"], status)
        self.assertFalse(status["estop"]["confirmed"], status)

    def assert_failed_stop(self, receipt):
        self.assertEqual(receipt["status"], "failed", receipt)
        self.assertTrue(receipt["output"]["latched"])
        self.assertFalse(receipt["output"]["safe_state_achieved"])
        self.assertEqual(receipt["error"]["mhs_code"], "MHS.SAFETY.SAFE_STATE_UNREACHED")
        self.assertTrue(receipt["error"]["details"]["retrying"])
        self.assert_unconfirmed()
        self.supervise.assert_called_once()

    def run_after_hash_read(self):
        def read(*args, **kwargs):
            digest = self.state_hash(*args, **kwargs)
            self.retire_run()
            return digest

        self.hash_read.side_effect = read

    def test_foreground_run_retires_before_grant(self):
        self.run_after_hash_read()
        receipt = self.projection("mhs__estop")["estop"]
        self.assert_failed_stop(receipt)
        self.assertEqual(self.server.export_evidence()["receipts"][-1]["status"], "failed")

    def test_first_sessionless_stop_requires_a_grant(self):
        driver = import_driver_module(FIXTURE).Driver(backend="fake", base_dir=FIXTURE)
        server = build_server(driver)
        self.addCleanup(close_server, server)
        self.client = MHSClient(InProcessTransport(server))
        self.addCleanup(self.client.close)
        self.server, self.did = server, next(iter(server.devices))
        self.supervise = self.enterContext(patch.object(server, "_ensure_estop_supervisor"))
        self.assertFalse("_inner_bridge" in vars(driver))
        self.client.hello()
        self.assertFalse(server._sessions)
        peer = driver.native
        self.assertFalse("_inner_bridge" in vars(driver))
        observed = []

        def receipt_reads_run(message, lane):
            if lane == "normal" and message["params"].get("name") == "get_status":
                observed.append(peer.trigger_status)
                peer.trigger_status = "RUN"

        peer.before = receipt_reads_run
        receipt = self.projection("mhs__estop")["estop"]
        self.assertEqual(observed, ["STOP"])
        self.assert_failed_stop(receipt)

    def test_supervisor_run_retires_before_grant(self):
        def fail_stop(message, lane):
            if lane == "protective" and message["params"].get("name") == "run_control":
                raise RuntimeError("scripted first stop failure")

        self.peer.before = fail_stop
        first = self.stop()
        self.assert_failed_stop(first)
        self.peer.before = None
        state = self.server._estop_state[self.did]
        self.run_after_hash_read()
        checked, resume, next_stop = threading.Event(), threading.Event(), threading.Event()
        self.addCleanup(resume.set)
        confirm = self.server._confirm_estop

        def confirm_then_pause(*args, **kwargs):
            try:
                return confirm(*args, **kwargs)
            finally:
                checked.set()
                self.wait(resume)

        def observe_retry(message, lane):
            if checked.is_set() and lane == "protective" and message["params"].get("name") == "run_control":
                next_stop.set()
                raise RuntimeError("scripted end of test")

        self.peer.before = observe_retry
        with patch.object(self.server, "_confirm_estop", side_effect=confirm_then_pause), patch.object(
                server_module, "_ESTOP_RETRY_INITIAL_S", 0):
            supervisor = threading.Thread(target=self.server._supervise_estop, args=(
                self.device, self.session, "stop test", state["generation"]), daemon=True)
            state["supervisor"] = supervisor
            supervisor.start()
            try:
                self.wait(checked)
                self.assert_unconfirmed()
                self.assertEqual(state["unconfirmed"], [first["command_id"]])
                self.assertEqual(len(self.server.export_evidence()["receipts"]), 1)
                resume.set()
                self.wait(next_stop)
            finally:
                self.server.close()
                resume.set()
                self.join(supervisor)

    def test_late_run_revokes_live_status_and_restarts_recovery(self):
        first = self.stop()
        self.assertEqual(first["status"], "completed", first)
        self.supervise.assert_not_called()
        self.retire_run()
        status = self.projection("mhs__safety")["safety"]
        self.assertFalse(status["status"]["safe_state"]["achieved"])
        self.assertFalse(status["estop"]["confirmed"], status)
        self.supervise.assert_called_once()
        recorded = self.server.export_evidence()["receipts"][-1]
        self.assertEqual(recorded["receipt_id"], first["receipt_id"])
        self.assertEqual(recorded["status"], "completed")
        self.assertTrue(recorded["output"]["safe_state_achieved"])

    def revoke_before_attempt_done(self):
        run = self.server._run_estop_attempt
        retired = threading.Event()

        def run_then_retire(device, reason, attempt):
            run(device, reason, attempt)
            self.assertTrue(attempt.ok)
            self.retire_run()
            retired.set()

        self.enterContext(patch.object(self.server, "_run_estop_attempt", side_effect=run_then_retire))
        return retired

    def test_reassertion_refuses_revoked_proof(self):
        self.assertEqual(self.stop()["status"], "completed")
        retired = self.revoke_before_attempt_done()
        confirmed = self.server._reassert_estop(self.device, self.session, HANG_GUARD)
        self.assertTrue(retired.is_set())
        self.assertFalse(confirmed)
        self.assert_unconfirmed()
        self.supervise.assert_called_once()

    def test_restored_replay_refuses_revoked_proof(self):
        first = self.stop()
        self.assertEqual(first["status"], "completed")
        # Supply the latch bookkeeping restored on startup and its retained receipt.
        self.server._estop_state[self.did].update(restored=True, confirmed=False, attempt=None)
        retired = self.revoke_before_attempt_done()
        replay = self.client.request("mhs.safety.estop", {
            "session_id": self.session_id, "device_id": self.did, "reason": "stop test",
            "command_id": first["command_id"], "deadline_ms": 60_000,
        })
        self.assertTrue(retired.is_set())
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["receipt_id"], first["receipt_id"])
        self.assert_unconfirmed()
        self.supervise.assert_called_once()

    def use_direct_bridge(self, bridge_type):
        driver = self.device.bridge
        self.addCleanup(driver.close)
        self.device.bridge = bridge_type(driver._mcp_config, transport=self.peer, device_id=self.did,
                                         resource_id=self.resource)

    def test_reason_only_stop_overrides_preserve_dispatch_and_proof(self):
        class DirectBridge(McpClientBridge):
            def estop(self, reason=""):
                if delegates:
                    return super().estop(reason)
                peer.exchange({"jsonrpc": "2.0", "id": "override", "method": "tools/call",
                               "params": {"name": "run_control", "arguments": {"action": "stop"}}},
                              timeout_ms=60_000, lane="protective")

            def safety_status(self):
                if delegates:
                    return super().safety_status()
                return {"safe_state": {"achieved": peer.trigger_status == "STOP"}}

        self.use_direct_bridge(DirectBridge)
        peer = self.peer
        for delegates, status in ((True, "completed"), (False, "failed")):
            with self.subTest(delegates=delegates):
                peer.trigger_status = "RUN"
                peer.calls.clear()
                receipt = self.stop()
                stop_calls = [call for call in peer.calls if call["lane"] == "protective"
                              and call["message"]["params"].get("name") == "run_control"]
                self.assertEqual(len(stop_calls), 1, receipt)
                self.assertEqual(peer.trigger_status, "STOP")
                self.assertEqual(receipt["status"], status, receipt)
                if status == "failed":
                    self.assert_failed_stop(receipt)
                else:
                    self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])

    def test_inheriting_subclass_requires_proof(self):
        class DirectBridge(McpClientBridge):
            pass

        self.use_direct_bridge(DirectBridge)
        self.run_after_hash_read()
        self.assert_failed_stop(self.stop())

    def test_subclass_unsafe_report_vetoes_confirmation(self):
        class UnsafeBridge(McpClientBridge):
            def safety_status(self):
                return {"safe_state": {"achieved": False}}

        self.use_direct_bridge(UnsafeBridge)
        receipt = self.stop()
        self.assert_failed_stop(receipt)
        self.assertIs(receipt["error"]["details"]["bridge_safe_state"], False)

    def share_the_bridge(self):
        """Serve a second device on the same MCP bridge; returns its id."""
        self.use_direct_bridge(McpClientBridge)
        other = replace(self.device, device_id=self.did + "-other", instance_id=None)
        server = server_module.MHSServer(self.server.endpoint_id, [self.device, other], strict=True)
        self.addCleanup(server.close)
        self.server = server
        self.client = MHSClient(InProcessTransport(server))
        self.addCleanup(self.client.close)
        self.client.hello()
        self.session_id = self.client.open_session([self.did, other.device_id], mode=self.device.mode)["session_id"]
        self.supervise = self.enterContext(patch.object(server, "_ensure_estop_supervisor"))
        return other.device_id

    def test_shared_bridge_revokes_both_devices(self):
        other = self.share_the_bridge()
        for did in (self.did, other):
            self.assertEqual(self.stop(did)["status"], "completed")
        for did in (self.did, other):
            self.assertTrue(self.client.safety_status(did)["estop"]["confirmed"])
        self.retire_run()
        for did in (self.did, other):
            self.assert_unconfirmed(did)
        self.assertCountEqual([args[0].device_id for args, _ in self.supervise.call_args_list], [self.did, other])

    # -- a plain Bridge adapter in front of the MCP bridge (issue 88, item 1) --

    def use_adapter(self, stop, *others, **attributes):
        """Serve the device through a plain ``Bridge`` that holds the MCP driver; ``stop(adapter)`` is its e-stop.

        The adapter forwards calls and reads and reports no ``safety_status`` of its own, so nothing but the stop
        itself tells the server that an MCP peer is behind it.
        """
        class Adapter(Bridge):
            def call(self, capability_id, args=None, ctx=None):
                return self.inner.call(capability_id, args, ctx)

            def read(self, resource_id, fields=None, ctx=None):
                return self.inner.read(resource_id, fields, ctx)

            def estop(self, reason="", ctx=None):
                return stop(self)

        for name, value in attributes.items():
            setattr(Adapter, name, value)
        inner = self.device.bridge
        adapter = Adapter(device_id=self.did)
        adapter.inner, adapter.others = inner, others
        self.addCleanup(inner.close)
        self.device.bridge = adapter
        return adapter

    def second_peer(self):
        """Another MCP bridge with a peer of its own."""
        driver = import_driver_module(FIXTURE).Driver(backend="fake", base_dir=FIXTURE)
        self.addCleanup(driver.close)
        return driver, driver.native

    def assert_confirmed_until_run(self, retire=None):
        receipt = self.stop()
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])
        self.supervise.assert_not_called()
        (retire or self.retire_run)()
        self.assert_unconfirmed()
        self.supervise.assert_called_once()

    @staticmethod
    def on_another_thread(stop):
        results = []
        worker = threading.Thread(target=lambda: results.append(stop()), daemon=True)
        worker.start()
        worker.join(HANG_GUARD)
        return results[0]

    def test_forwarded_stop_is_revoked_by_a_late_run(self):
        self.use_adapter(lambda adapter: adapter.inner.estop())
        self.assert_confirmed_until_run()

    def test_forwarded_stop_needs_a_grant(self):
        self.use_adapter(lambda adapter: adapter.inner.estop())
        self.run_after_hash_read()
        self.assert_failed_stop(self.stop())

    def test_forwarded_safe_state_is_a_forwarded_stop(self):
        self.use_adapter(lambda adapter: adapter.inner.inner.safe_state())
        self.assert_confirmed_until_run()

    def test_forwarded_stop_through_two_adapters(self):
        inner = self.use_adapter(lambda adapter: adapter.inner.estop())
        self.use_adapter(lambda adapter: adapter.inner.estop())
        self.assertIs(self.device.bridge.inner, inner)
        self.assert_confirmed_until_run()

    def test_forwarded_stop_that_did_not_stop_the_peer_is_not_confirmed(self):
        def refuse(message, lane):
            if lane == "protective":
                raise RuntimeError("the peer refuses the stop")

        self.use_adapter(lambda adapter: adapter.inner.estop())
        self.peer.trigger_status, self.peer.before = "RUN", refuse
        self.assert_failed_stop(self.stop())
        self.assertEqual(self.peer.trigger_status, "RUN")

    def test_a_stop_capability_and_a_safe_state_action_forward_too(self):
        """The other two ways the stop path reaches the bridge: ``call`` of a stop class, and of a safe-state action."""
        for name, capability_id, path in (("capability", "cap.motion.estop.v1", "capability"),
                                          ("safe-state action", "x-cap.test.stop.v1", None)):
            with self.subTest(name):
                adapter = self.use_adapter(None, call=lambda adapter, *_args: adapter.inner.estop())
                binding = server_module.Capability(capability_id, self.resource)
                safe_state = {} if path else {"achieved_by": [capability_id]}
                self.peer.trigger_status = "RUN"
                with (patch.object(self.server, "_native_estop_path", return_value=path),
                      patch.object(self.device, "bindings_of", return_value=[binding]),
                      patch.object(self.device.safety, "safe_state", safe_state)):
                    self.assert_confirmed_until_run()
                self.supervise.reset_mock()
                self.device.bridge = adapter.inner

    def test_stop_forwarded_in_the_context_of_the_stop_hook(self):
        """An event loop, ``asyncio.to_thread`` and a copied context carry the record of the stop to other threads."""
        async def through_a_loop(stop):
            return await asyncio.to_thread(stop)

        def copied(stop):
            context = contextvars.copy_context()
            return self.on_another_thread(lambda: context.run(stop))

        for name, forward in (("asyncio.to_thread", lambda stop: asyncio.run(through_a_loop(stop))),
                              ("copied context", copied)):
            with self.subTest(name):
                adapter = self.use_adapter(lambda adapter: forward(adapter.inner.estop))
                self.assert_confirmed_until_run()
                self.supervise.reset_mock()
                self.device.bridge = adapter.inner

    def test_stop_forwarded_outside_the_context_of_the_stop_hook(self):
        """Issue 88, item 1: a plain new thread or an empty context has no record, and the stop still needs its proof."""
        def refuse(message, lane):
            if lane == "protective":
                raise RuntimeError("the peer refuses the stop")

        for name, forward in (("plain thread", self.on_another_thread),
                              ("empty context", lambda stop: contextvars.Context().run(stop))):
            with self.subTest(name):
                adapter = self.use_adapter(lambda adapter: forward(adapter.inner.estop))
                self.assert_confirmed_until_run()
                self.supervise.reset_mock()
                self.peer.before = refuse
                self.assert_failed_stop(self.stop())
                self.assertEqual(self.peer.trigger_status, "RUN")
                self.peer.before = None
                self.supervise.reset_mock()
                self.device.bridge = adapter.inner

    def test_super_stop_outside_the_context_of_the_stop_hook_keeps_its_proof(self):
        """Issue 88, item 5: the device's own MCP bridge runs ``super().estop()`` on a thread of its own."""
        driver = self.device.bridge
        for name, forward in (("plain thread", self.on_another_thread),
                              ("empty context", lambda stop: contextvars.Context().run(stop))):
            with self.subTest(name):
                self.device.bridge = driver

                class Threaded(McpClientBridge):
                    def estop(self, reason=""):
                        stop = super().estop
                        return forward(lambda: stop(reason))

                self.use_direct_bridge(Threaded)
                self.assert_confirmed_until_run()
                self.supervise.reset_mock()

    def test_a_stop_begun_before_this_one_is_no_proof_of_it(self):
        """A stop that another caller sent earlier returns while this one runs, and this one sent nothing."""
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        class Silent(McpClientBridge):
            def estop(self, reason=""):
                if threading.current_thread() is earlier:
                    return super().estop(reason)
                release.set()
                earlier.join(HANG_GUARD)

        def hold(message, lane):
            if lane == "protective" and not entered.is_set():
                entered.set()
                self.wait(release)

        self.use_direct_bridge(Silent)
        self.peer.before = hold
        results = []
        earlier = threading.Thread(target=lambda: results.append(self.device.bridge.estop()), daemon=True)
        earlier.start()
        self.wait(entered)
        self.assert_failed_stop(self.stop())
        self.assertTrue(results[0]["safe_state_achieved"])

    def test_a_stop_without_a_context_belongs_to_every_stop_path_in_progress(self):
        """Nothing says which of two devices sent it, so both need its proof; a stop with a context is one device's."""
        other, peer = self.second_peer()
        for with_context, confirmed in ((False, False), (True, True)):
            with self.subTest(context=with_context):
                def refuse(message, lane):
                    if lane == "protective":
                        raise RuntimeError("the peer refuses the stop")

                peer.before = refuse
                context = contextvars.Context()
                adapter = self.use_adapter(lambda adapter: self.on_another_thread(
                    lambda: context.run(other.estop)))
                with signals.stop_path() as neighbour:
                    if with_context:
                        context.run(signals.STOP_PATH.set, neighbour)
                    receipt = self.stop()
                if confirmed:
                    self.assertEqual(receipt["status"], "completed", receipt)
                else:
                    self.assert_failed_stop(receipt)
                self.assertEqual([proof for _source, proof in neighbour.sent], [None] if with_context else [])
                self.assertEqual([proof for _source, proof in neighbour.stray], [] if with_context else [None])
                self.supervise.reset_mock()
                self.device.bridge = adapter.inner

    def test_a_worker_that_keeps_the_context_of_an_earlier_stop_is_seen(self):
        """The adapter starts its worker in the context of the first stop and sends every later stop through it."""
        jobs, workers = queue.SimpleQueue(), []

        def serve():
            for stop, done in iter(jobs.get, None):
                stop()
                done.set()

        def through_the_worker(adapter):
            if not workers:
                context = contextvars.copy_context()
                workers.append(threading.Thread(target=lambda: context.run(serve), daemon=True))
                workers[0].start()
            done = threading.Event()
            jobs.put((adapter.inner.estop, done))
            self.wait(done)

        self.addCleanup(jobs.put, None)
        self.use_adapter(through_the_worker)
        for _stop in ("first", "second"):
            self.peer.trigger_status = "STOP"
            self.assert_confirmed_until_run()
            self.supervise.reset_mock()

    def finish_after_the_stop_path(self, bridge, peer):
        """Another caller's stop of ``bridge``: begins inside the stop hook, returns when the bridge reports safety."""
        begin, entered, finish = threading.Event(), threading.Event(), threading.Event()
        self.addCleanup(finish.set)

        def hold(message, lane):
            if lane == "protective" and not entered.is_set():
                entered.set()
                self.wait(finish)
                if bridge is not self.device.bridge:
                    raise RuntimeError("the peer refuses the stop")

        def independent():
            self.wait(begin)
            McpClientBridge.estop(getattr(bridge, "inner", bridge))

        def start():
            begin.set()
            self.wait(entered)

        def end():
            finish.set()
            self.join(worker)

        worker = threading.Thread(target=independent, daemon=True)
        worker.start()
        peer.before = hold
        return start, end

    def test_a_stop_that_ends_after_the_stop_path_does_not_refuse_it(self):
        other, peer = self.second_peer()
        start, end = self.finish_after_the_stop_path(other, peer)

        def stop(adapter):
            adapter.inner.estop()
            start()

        self.use_adapter(stop, safety_status=lambda adapter: end())
        self.assert_confirmed_until_run()

    def test_a_stop_that_ends_after_the_stop_path_is_no_proof_of_it(self):
        class Silent(McpClientBridge):
            def estop(self, reason=""):
                start()

            def safety_status(self):
                end()
                return super().safety_status()

        self.use_direct_bridge(Silent)
        start, end = self.finish_after_the_stop_path(self.device.bridge, self.peer)
        self.assert_failed_stop(self.stop())

    def test_a_stop_that_was_looked_up_before_the_stop_path_ended_is_not_listed(self):
        """The lookup holds the path and appends after its end: the two lists grow, what the server reads does not."""
        with signals.stop_path() as path:
            [stray] = contextvars.Context().run(signals.stop_records)
            [sent] = signals.stop_records()
            stray.append(("other", None))
            sent.append(("own", "proof"))
        for late in (path.stray, path.sent):
            late.append(("late", None))
        self.assertEqual(path.stops, (("other", None), ("own", "proof")))

    def test_a_stop_path_is_never_out_of_the_register_and_still_open(self):
        """A stop that returns while the ended path leaves the register is late as well."""
        with signals.stop_path() as path:
            [stray] = contextvars.Context().run(signals.stop_records)

            class Lock:
                def __enter__(self):
                    stray.append(("late", "proof"))

                def __exit__(self, *_exc):
                    stray.append(("late", "proof"))

            self.enterContext(patch.object(signals, "_stop_paths_lock", Lock()))
        self.assertEqual(path.stops, ())

    def test_a_finished_stop_path_takes_no_further_stop(self):
        self.use_adapter(lambda adapter: None)
        self.assertEqual(self.stop()["status"], "completed")
        self.on_another_thread(self.device.bridge.inner.estop)
        self.assertEqual(signals.stop_records(), ())
        self.retire_run()
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])
        self.supervise.assert_not_called()

    def test_stop_forwarded_to_a_bridge_first_imported_by_the_stop_hook(self):
        name = McpClientBridge.__module__
        module = sys.modules[name]

        def stop(adapter):
            sys.modules[name] = module
            return adapter.inner.estop()

        self.use_adapter(stop)
        self.enterContext(patch.dict(sys.modules))
        del sys.modules[name]
        self.assert_confirmed_until_run()

    def test_an_mcp_bridge_that_forwards_to_a_second_one_needs_both(self):
        other, peer = self.second_peer()

        class Pair(McpClientBridge):
            def estop(self, reason=""):
                other.estop()
                return super().estop(reason)

        self.use_direct_bridge(Pair)

        def retire_other():
            peer.trigger_status = "RUN"
            other.read(self.resource, ["trigger_status"])

        self.assert_confirmed_until_run(retire_other)

    def test_a_stop_of_someone_else_is_no_proof_of_this_one(self):
        """The forwarded stop is refused, then another caller stops the same peer before the adapter returns."""
        def refuse(message, lane):
            if lane == "protective":
                raise RuntimeError("the peer refuses the stop")

        def stop(adapter):
            self.peer.before = refuse
            self.assertFalse(adapter.inner.estop()["safe_state_achieved"])
            self.peer.before = None
            self.assertTrue(self.on_another_thread(adapter.inner.estop)["safe_state_achieved"])

        self.use_adapter(stop)
        self.assert_failed_stop(self.stop())

    def test_a_peer_seen_running_before_the_second_grant_refuses_the_stop(self):
        other, _peer = self.second_peer()

        def stop(adapter):
            adapter.inner.estop()
            other.estop()

        self.use_adapter(stop)
        grant = other.inner._grant_stop_confirmation

        def run_then_grant(*args):
            self.retire_run()
            return grant(*args)

        self.enterContext(patch.object(other.inner, "_grant_stop_confirmation", side_effect=run_then_grant))
        self.assert_failed_stop(self.stop())

    def test_stop_forwarded_to_two_peers_needs_both(self):
        other, peer = self.second_peer()

        def stop(adapter):
            adapter.inner.estop()
            other.estop()

        def retire_other():
            peer.trigger_status = "RUN"
            other.read(self.resource, ["trigger_status"])

        self.use_adapter(stop, other)
        self.assert_confirmed_until_run(retire_other)

        def refuse(message, lane):
            if lane == "protective":
                raise RuntimeError("the second peer refuses the stop")

        peer.before = refuse
        self.supervise.reset_mock()
        self.assert_failed_stop(self.stop())

    def test_an_adapter_with_its_own_stop_does_not_answer_for_a_peer_it_only_reads(self):
        stops = []
        self.use_adapter(lambda adapter: stops.append("own"))
        receipt = self.stop()
        self.assertEqual((receipt["status"], stops), ("completed", ["own"]), receipt)
        self.retire_run()
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])
        self.supervise.assert_not_called()

    def test_run_after_close_clears_without_recovery(self):
        self.assertEqual(self.stop()["status"], "completed")
        self.server.close()
        self.retire_run()
        self.assert_unconfirmed()
        self.assertFalse(self.server._estop_state[self.did]["confirmed"])
        self.supervise.assert_not_called()

    def hold_append(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        append = self.server._evidence.append_receipt

        def hold_first(receipt):
            if not entered.is_set():
                entered.set()
                self.wait(release)
            return append(receipt)

        self.enterContext(patch.object(self.server._evidence, "append_receipt", side_effect=hold_first))
        return entered, release

    def start_confirmation_attempt(self):
        with self.server._lock:
            state = self.server._estop_state[self.did]
            attempt = self.server._start_estop_attempt(self.device, "stop test")
            state.update(attempt=attempt, confirmed=False)
        self.wait(attempt.done)
        self.assertTrue(attempt.ok, attempt.reason)
        return attempt

    def test_supervisor_events_follow_live_revocation_order(self):
        self.assertEqual(self.stop()["status"], "completed")
        subscription = self.client.subscribe("control", device_id=self.did, session_id=self.session_id)

        def confirmations():
            return [event.params["payload"]["confirmed"]
                    for event in self.server.take_notifications_for(subscription)
                    if event.params.get("type") == "safety" and "confirmed" in event.params["payload"]]

        confirm = self.server._confirm_estop
        check = getattr(self.server, "_check_estop_confirmation", None)
        if check is not None:
            def retire_after_check(attempt):
                valid = check(attempt)
                self.assertTrue(valid)
                self.retire_run()
                return valid

            attempt = self.start_confirmation_attempt()
            with patch.object(self.server, "_check_estop_confirmation", side_effect=retire_after_check):
                confirm(self.device, self.session, "stop test", attempt)
            self.assert_unconfirmed()
            self.assertEqual(confirmations(), [False])  # corrects the event of the foreground stop

        attempt = self.start_confirmation_attempt()
        confirm(self.device, self.session, "stop test", attempt)
        self.retire_run()
        self.assertEqual(confirmations(), [True, False])
        self.assert_unconfirmed()

    # -- the safety events of a revoked confirmation (issue 88, items 2 to 4) --

    def subscribe(self):
        subscription = self.client.subscribe("control", device_id=self.did, session_id=self.session_id)
        self.last_subscription = subscription

        def achieved():
            return [event.params["payload"]["safe_state_achieved"]
                    for event in self.server.take_notifications_for(subscription)
                    if event.params.get("type") == "safety"]

        return achieved

    def hold_listeners(self):
        """Every confirmation granted from now on is revoked as usual, and its listener waits for ``release``."""
        inner = self.device.bridge.inner
        grant, release, revoked = inner._grant_stop_confirmation, threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def held(proof, key, revoke):
            def listener():
                revoked.set()
                self.wait(release)
                revoke()

            return grant(proof, key, listener)

        self.enterContext(patch.object(inner, "_grant_stop_confirmation", side_effect=held))
        return revoked, release

    def test_no_confirmation_event_after_a_revocation(self):
        """Item 2: the proof is gone and its listener has not run when the supervisor announces the confirmation."""
        self.assertEqual(self.stop()["status"], "completed")
        achieved = self.subscribe()
        revoked, release = self.hold_listeners()
        attempt = self.start_confirmation_attempt()
        check, readers = self.server._check_estop_confirmation, []

        def retire_after_check(checked):
            valid = check(checked)
            self.assertTrue(valid)
            readers.append(self.retire_run(wait_for_listener=False))
            self.wait(revoked)
            return valid

        with patch.object(self.server, "_check_estop_confirmation", side_effect=retire_after_check):
            self.server._confirm_estop(self.device, self.session, "stop test", attempt)
        self.assert_unconfirmed()
        self.assertEqual(achieved(), [False])  # the foreground stop had announced the safe state
        release.set()
        self.join(readers[0])
        self.assertEqual(achieved(), [])
        self.supervise.assert_called_once()

    def test_foreground_event_is_corrected_by_a_later_revocation(self):
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        self.assertEqual(achieved(), [True])
        self.retire_run()
        self.assertEqual(achieved(), [False])
        self.assert_unconfirmed()

    def test_foreground_event_after_a_revocation_reports_it(self):
        """Item 3: the peer is seen running between the check of the proof and the event."""
        for held in (False, True):
            with self.subTest(listener="held" if held else "done"):
                achieved, readers = self.subscribe(), []
                revoked, release = self.hold_listeners() if held else (None, None)
                finish = self.server._finish_command

                def finish_then_run(*args, **kwargs):
                    receipt = finish(*args, **kwargs)
                    readers.append(self.retire_run(wait_for_listener=not held))
                    if held:
                        self.wait(revoked)
                    return receipt

                with patch.object(self.server, "_finish_command", side_effect=finish_then_run):
                    receipt = self.stop()
                # The receipt states the check; the event states what holds when it is sent.
                self.assertEqual(receipt["status"], "completed", receipt)
                self.assertEqual(achieved(), [False])
                self.assert_unconfirmed()
                if held:
                    release.set()
                    self.join(readers[0])
                    self.assertEqual(achieved(), [])
                self.supervise.assert_called_once()
                self.supervise.reset_mock()

    def test_a_revocation_after_the_reset_sends_no_event(self):
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        self.assertEqual(achieved(), [True])
        self.client.reset(self.did, session_id=self.session_id)
        self.assertFalse(self.client.safety_status(self.did)["estop"]["engaged"])
        self.server.take_notifications_for(self.last_subscription)  # the release
        self.retire_run()
        self.assertEqual(achieved(), [])
        self.supervise.assert_not_called()

    def test_the_release_event_comes_before_those_of_the_next_stop(self):
        """Another client engages the e-stop while the reset has released the latch and not yet answered."""
        subscription = self.client.subscribe("control", device_id=self.did, session_id=self.session_id)
        self.assertEqual(self.stop()["status"], "completed")
        finish, stops = self.server._finish_command, []

        def finish_then_stop(*args, **kwargs):
            receipt = finish(*args, **kwargs)
            if kwargs["capability_id"] == "cap.internal.safety_reset.v1" and not stops:
                stops.append(None)
                stops.append(self.stop()["status"])
            return receipt

        with patch.object(self.server, "_finish_command", side_effect=finish_then_stop):
            self.client.reset(self.did, session_id=self.session_id)
        self.assertEqual(stops, [None, "completed"])
        self.assertEqual([event.params["payload"]["estop"] for event in self.server.take_notifications_for(subscription)
                          if event.params.get("type") == "safety"], ["engaged", "released", "engaged"])
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])

    def test_an_event_after_the_release_is_followed_by_another_release(self):
        """Another client resets the device while the e-stop has its receipt and not yet its event."""
        subscription = self.client.subscribe("control", device_id=self.did, session_id=self.session_id)
        finish, resets = self.server._finish_command, []

        def finish_then_reset(*args, **kwargs):
            receipt = finish(*args, **kwargs)
            if kwargs["capability_id"] != "cap.internal.safety_reset.v1" and not resets:
                resets.append(None)
                resets.append(self.client.reset(self.did, session_id=self.session_id)["status"])
            return receipt

        with patch.object(self.server, "_finish_command", side_effect=finish_then_reset):
            self.assertEqual(self.stop()["status"], "completed")
        self.assertEqual(resets, [None, "completed"])
        self.assertFalse(self.client.safety_status(self.did)["estop"]["engaged"])
        events = [event.params["payload"] for event in self.server.take_notifications_for(subscription)
                  if event.params.get("type") == "safety"]
        self.assertEqual([event["estop"] for event in events], ["released", "engaged", "released"])
        self.assertTrue(events[1]["safe_state_achieved"])
        self.assertFalse(events[2]["latched"])

    def test_a_silent_confirmation_keeps_the_correction_of_the_event_before_it(self):
        """A reasserted stop confirms without an event; subscribers still believe the event of the stop before it."""
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        self.assertTrue(self.server._reassert_estop(self.device, self.session, HANG_GUARD))
        self.assertEqual(achieved(), [True])
        self.retire_run()
        self.assertEqual(achieved(), [False])

    def test_a_late_event_of_an_older_stop_reports_the_current_one(self):
        """The first stop does not reach the MCP bridge; its event is due after the second one was revoked."""
        def stop(adapter):
            if entered.is_set():
                adapter.inner.estop()

        self.use_adapter(stop)
        achieved = self.subscribe()
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        finish = self.server._finish_command

        def finish_then_wait(*args, **kwargs):
            receipt = finish(*args, **kwargs)
            if not entered.is_set():
                entered.set()
                self.wait(release)
            return receipt

        self.enterContext(patch.object(self.server, "_finish_command", side_effect=finish_then_wait))
        receipts = []
        older = threading.Thread(target=lambda: receipts.append(self.stop()), daemon=True)
        older.start()
        self.wait(entered)
        self.assertEqual(self.stop()["status"], "completed")
        self.retire_run()
        self.assertEqual(achieved(), [True, False])
        release.set()
        self.join(older)
        self.assertEqual(receipts[0]["status"], "completed")
        self.assertEqual(achieved(), [False])
        self.assert_unconfirmed()

    def test_an_unconfirmed_repeated_stop_corrects_the_event_before_it(self):
        """The peer is seen running while the reasserted stop waits for its grant: the old listener has no say left."""
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        self.revoke_before_attempt_done()
        self.assertFalse(self.server._reassert_estop(self.device, self.session, HANG_GUARD))
        self.assert_unconfirmed()
        self.assertEqual(achieved(), [True, False])

    def test_an_unconfirmed_stop_without_a_receipt_corrects_the_event_before_it(self):
        def stop(_adapter):
            if refused:
                raise RuntimeError("the device refuses the stop")

        refused = []
        self.use_adapter(stop)
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        refused.append(True)
        with patch.object(self.server._evidence, "append_receipt", side_effect=OSError("disk full")):
            with self.assertRaises(Exception):
                self.stop()
        self.assert_unconfirmed()
        self.assertEqual(achieved(), [True, False])
        self.supervise.assert_called_once()

    def test_a_revocation_during_a_repeated_stop_is_announced(self):
        """The peer is seen running before the repeated stop reaches it; that stop then succeeds."""
        def stop(adapter):
            if repeated:
                self.retire_run()
            adapter.inner.estop()

        repeated = []
        self.use_adapter(stop)
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        repeated.append(True)
        self.assertTrue(self.server._reassert_estop(self.device, self.session, HANG_GUARD))
        self.assertEqual(achieved(), [True, False, True])
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])
        self.supervise.assert_not_called()

    def test_an_event_queued_during_a_repeated_stop_is_followed_by_its_result(self):
        """The e-stop call has its receipt and not yet its event when a reset repeats the stop."""
        started, answer = threading.Event(), threading.Event()
        self.addCleanup(answer.set)

        def stop(_adapter):
            if repeated:
                started.set()
                self.wait(answer)

        repeated, workers = [], []
        self.use_adapter(stop)
        achieved, finish = self.subscribe(), self.server._finish_command

        def finish_then_repeat(*args, **kwargs):
            receipt = finish(*args, **kwargs)
            repeated.append(True)
            workers.append(threading.Thread(target=self.server._reassert_estop, args=(
                self.device, self.session, HANG_GUARD), daemon=True))
            workers[0].start()
            self.wait(started)
            return receipt

        with patch.object(self.server, "_finish_command", side_effect=finish_then_repeat):
            self.assertEqual(self.stop()["status"], "completed")
        self.assertEqual(achieved(), [False])
        self.assert_unconfirmed()
        answer.set()
        self.join(workers[0])
        self.assertEqual(achieved(), [True])
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])

    def test_a_repeated_stop_of_another_bridge_corrects_the_event_too(self):
        def stop(adapter):
            if refused:
                raise RuntimeError("the device refuses the stop")

        refused = []
        self.use_adapter(stop)
        achieved = self.subscribe()
        self.assertEqual(self.stop()["status"], "completed")
        refused.append(True)
        self.assertFalse(self.server._reassert_estop(self.device, self.session, HANG_GUARD))
        self.assertEqual(achieved(), [True, False])
        refused.clear()
        self.assertTrue(self.server._reassert_estop(self.device, self.session, HANG_GUARD))
        self.assertEqual(achieved(), [True])

    def block_push(self):
        """Attach a push transport whose reader has stopped reading."""
        writing, release = threading.Event(), threading.Event()

        def emit(event):
            writing.set()
            release.wait()

        self.server._emit = emit
        self.addCleanup(setattr, self.server, "_emit", None)
        self.addCleanup(release.set)
        return writing, release

    def test_a_blocked_push_write_does_not_delay_the_next_device(self):
        """Item 4: two devices share the MCP bridge; no listener waits for a subscriber."""
        other = self.share_the_bridge()
        for did in (self.did, other):
            self.client.subscribe("control", device_id=did, session_id=self.session_id)
            self.assertEqual(self.stop(did)["status"], "completed")
        self.block_push()
        self.retire_run()  # returns once every listener has run
        self.assertCountEqual([args[0].device_id for args, _ in self.supervise.call_args_list], [self.did, other])
        for did in (self.did, other):
            self.assertFalse(self.server._estop_state[did]["confirmed"])
        self.assertEqual(len(self.server._outbox), 2)

    def test_a_blocked_push_write_does_not_delay_the_recovery_of_a_failed_stop(self):
        def refuse(message, lane):
            if lane == "protective":
                raise RuntimeError("the peer refuses the stop")

        self.client.subscribe(["state", "control"], device_id=self.did, session_id=self.session_id)
        self.peer.before = refuse
        writing, release = self.block_push()
        recovering = threading.Event()
        self.supervise.side_effect = lambda *_args: recovering.set()
        receipts = []
        caller = threading.Thread(target=lambda: receipts.append(self.stop()), daemon=True)
        caller.start()
        try:
            self.wait(writing)
            self.assertTrue(recovering.is_set(), "the event was written before the recovery was started")
        finally:
            release.set()
            self.join(caller)
        self.assert_failed_stop(receipts[0])

    def test_an_event_queued_while_stdio_ends_is_written(self):
        """The proof is revoked after the input ended and the writer thread of the transport has returned."""
        test, join, output = self, threading.Thread.join, io.BytesIO()

        class Input(io.BytesIO):
            def readline(self, *_args):
                test.client.subscribe("control", device_id=test.did, session_id=test.session_id)
                test.assertEqual(test.stop()["status"], "completed")
                return b""

        def join_then_run(worker, timeout=None):
            join(worker, timeout)
            if worker.name == "mhs-stdio-events":
                self.retire_run()

        self.receipt_join = lambda worker: join(worker, HANG_GUARD)
        with (patch.object(threading.Thread, "join", join_then_run),
              patch.object(sys, "stdin", io.TextIOWrapper(Input()))):
            self.server.run_stdio(stdout=output)
        payloads = [json.loads(line)["params"]["payload"] for line in output.getvalue().splitlines()]
        self.assertEqual([payload["safe_state_achieved"] for payload in payloads], [True, False])
        self.assertFalse(self.server._outbox)
        self.assertIsNone(self.server._emit)

    def test_a_blocked_push_write_does_not_hold_the_supervisor(self):
        self.assertEqual(self.stop()["status"], "completed")
        self.client.subscribe(["state", "control"], device_id=self.did, session_id=self.session_id)
        self.start_confirmation_attempt()
        self.server._announce_change(self.did)  # as after a failed stop
        self.block_push()
        state = self.server._estop_state[self.did]
        supervisor = threading.Thread(target=self.server._supervise_estop, args=(
            self.device, self.session, "stop test", state["generation"]), daemon=True)
        state["supervisor"] = supervisor
        supervisor.start()
        self.join(supervisor)
        self.assertTrue(state["confirmed"])
        self.assertIsNone(state["supervisor"])
        self.assertEqual(len(self.server._outbox), 2)

    def test_status_keeps_the_token_that_belonged_to_its_flag(self):
        self.assertEqual(self.stop()["status"], "completed")
        state = self.server._estop_state[self.did]
        [(bridge, token)] = state["attempt"].mcp_tokens
        retired, release_listener = threading.Event(), threading.Event()
        sampled, release_status = threading.Event(), threading.Event()
        results, validated = [], []
        status_thread = "mhs-bounded-mhs.safety.status"

        def hold_listener():
            retired.set()
            self.wait(release_listener)
            revoke()

        class StopState(dict):
            def get(bookkeeping, key, default=None):
                value = super().get(key, default)
                if (key == "confirmed" and threading.current_thread().name == status_thread
                        and not self.server._lock_held()):
                    sampled.set()
                    self.wait(release_status)
                return value

        def validate(sampled_token):
            if threading.current_thread().name == status_thread:
                validated.append((sampled_token, self.server._lock_held()))
                sampled.set()
                self.wait(release_status)
            return valid(sampled_token)

        self.server._estop_state[self.did] = StopState(state)
        status_worker = threading.Thread(
            target=lambda: results.append(self.projection("mhs__safety")["safety"]), daemon=True)
        if token is not None:
            revoke = token.revoke
            self.enterContext(patch.object(token, "revoke", side_effect=hold_listener))
            valid = bridge._stop_confirmation_valid
            self.enterContext(patch.object(bridge, "_stop_confirmation_valid", side_effect=validate))

        entered, release_append = self.hold_append()
        reader = supervisor = None
        try:
            reader = self.retire_run(wait_for_listener=False)
            if token is not None:
                self.wait(retired)
            status_worker.start()
            self.wait(sampled)
            attempt = self.start_confirmation_attempt()
            supervisor = threading.Thread(target=self.server._confirm_estop,
                args=(self.device, self.session, "stop test", attempt), daemon=True)
            supervisor.start()
            self.wait(entered)
            release_status.set()
            self.join(status_worker)
            self.assertEqual(len(results), 1)
            self.assertFalse(results[0]["status"]["safe_state"]["achieved"])
            self.assertFalse(results[0]["estop"]["confirmed"], results)
            if token is not None:
                self.assertEqual(len(validated), 1)
                self.assertIs(validated[0][0], token)
                self.assertFalse(validated[0][1])
        finally:
            release_status.set()
            release_append.set()
            release_listener.set()
            for worker in (reader, status_worker, supervisor):
                if worker is not None and worker.ident is not None:
                    self.join(worker)

    def test_second_stop_dispatches_while_first_receipt_append_is_held(self):
        entered, release = self.hold_append()
        dispatched = threading.Event()

        def observe_stop(message, lane):
            if entered.is_set() and lane == "protective" and message["params"].get("name") == "run_control":
                dispatched.set()

        self.peer.before = observe_stop
        with_stop = []
        first = threading.Thread(target=lambda: with_stop.append(self.stop()), daemon=True)
        second = threading.Thread(target=lambda: with_stop.append(self.stop()), daemon=True)
        first.start()
        try:
            self.wait(entered)
            second.start()
            self.wait(dispatched)
        finally:
            release.set()
            self.join(first)
            if second.ident is not None:
                self.join(second)
        self.assertEqual([receipt["status"] for receipt in with_stop], ["completed", "completed"])

    def test_run_after_supervisor_grant_before_live_set(self):
        self.assertEqual(self.stop()["status"], "completed")
        with self.server._lock:
            state = self.server._estop_state[self.did]
            attempt = self.server._start_estop_attempt(self.device, "stop test")
            state.update(attempt=attempt, confirmed=False)
        self.wait(attempt.done)
        self.assertTrue(attempt.ok)

        entered, release = self.hold_append()
        worker = threading.Thread(target=self.server._confirm_estop, args=(
            self.device, self.session, "stop test", attempt, state["generation"]), daemon=True)
        worker.start()
        try:
            self.wait(entered)
            self.retire_run()
            self.supervise.assert_not_called()
        finally:
            release.set()
            self.join(worker)
        self.assertFalse(state["confirmed"])
        self.assert_unconfirmed()
        self.supervise.assert_called_once()
        first, background = self.server.export_evidence()["receipts"]
        self.assertNotEqual(first["receipt_id"], background["receipt_id"])
        self.assertEqual(background["status"], "completed")
        self.assertTrue(background["output"]["safe_state_achieved"])

    def hold_receipt_read(self, observed):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        readers = []

        def set_status(message, lane):
            if lane == "normal" and message["params"].get("name") == "get_status":
                self.peer.trigger_status = observed

        def hold_reply(message, response, lane):
            if lane == "normal" and message["params"].get("name") == "get_status":
                entered.set()
                self.wait(release)

        def expire_wait(reader):
            # The server's timed join expires with the actual receipt reader
            # still blocked. Its normal fallback-hash branch then runs.
            readers.append(reader)
            self.wait(entered)

        self.peer.before = set_status
        self.peer.after = hold_reply
        self.receipt_join = expire_wait

        def retire():
            self.assertEqual(len(readers), 1)
            release.set()
            self.join(readers[0])

        return retire

    def test_timed_out_receipt_read_retires_run_before_grant(self):
        retire = self.hold_receipt_read("RUN")
        def read(*args, **kwargs):
            digest = self.state_hash(*args, **kwargs)
            retire()
            return digest

        self.hash_read.side_effect = read
        self.assert_failed_stop(self.stop())
        self.hash_read.assert_called_once()

    def test_pending_stop_read_preserves_confirmation(self):
        retire = self.hold_receipt_read("STOP")
        result = self.stop()
        self.assertEqual(result["status"], "completed", result)
        status = self.client.safety_status(self.did)
        self.assertEqual(status["status"]["pending_mcp"], 1)
        self.assertTrue(status["estop"]["confirmed"])
        retire()
        self.assertTrue(self.client.safety_status(self.did)["estop"]["confirmed"])
        self.supervise.assert_not_called()


if __name__ == "__main__":
    unittest.main()
