"""Main's stop and this branch's stop, on one scripted peer.

Main is ``mcp_client.py`` at commit 286e6884. A schedule places one normal
``get_status`` in one window of the stop. Both bridges read an injected monotonic clock. A budget that ends with the
read still pending moves that stop's deadline behind the clock, so the suite
does not sleep the budget. A read that retires inside the budget is released
when this branch begins its wait, and only after main has already answered.

The two results agree except where main is unconfirmed only because the read
was still pending and the read retires inside the budget. There this branch
confirms from a protective sample taken after that retirement, and the peer
is STOP.
"""
from __future__ import annotations

import importlib
import subprocess
import sys
import threading
import time
import types
import unittest
from pathlib import Path

from mhs.adapter import load_driver
from mhs.bridge import mcp_client as head_bridge
from mhs.client import InProcessTransport, MHSClient
from mhs.driver import build_server, close_server
from tests.driver.test_mcp_client import compiled, fixture

REPO = Path(__file__).resolve().parents[4]
PIN = "286e6884"
TABLE_PATH = Path("/tmp/estop-schedule-table.txt")
ControlledPeer = importlib.import_module(".fake", fixture.__package__).ControlledPeer


def _load_main():
    """Return main's bridge class, or None when the pinned commit is absent."""
    try:
        kind = subprocess.run(
            ["git", "cat-file", "-t", PIN], cwd=REPO, capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        raise unittest.SkipTest(f"git cannot read {PIN}: {exc}") from exc
    if kind.returncode != 0 or kind.stdout.strip() != "commit":
        raise unittest.SkipTest(
            f"pinned commit {PIN} is not in this repository ({kind.stderr.strip() or kind.stdout.strip()})"
        )
    show = subprocess.run(
        ["git", "show", f"{PIN}:MHS/sdk/src/mhs/bridge/mcp_client.py"],
        cwd=REPO, capture_output=True, text=True, check=True,
    )
    name = "mhs.bridge._mcp_client_main_286e6884"
    module = types.ModuleType(name)
    module.__package__ = "mhs.bridge"
    module.__file__ = f"<git {PIN}:MHS/sdk/src/mhs/bridge/mcp_client.py>"
    sys.modules[name] = module
    exec(compile(show.stdout, module.__file__, "exec"), module.__dict__)
    return module


def _clock(module, offset):
    original = module.time

    class _Clock:
        def monotonic(self):
            return original.monotonic() + offset[0]

        def __getattr__(self, name):
            return getattr(original, name)

    module.time = _Clock()
    return original


def _name(message):
    params = message.get("params") or {}
    return params.get("name")


class _Schedule:
    def __init__(self, name, window, *, flip="none", pending=False, budget_ends=False, review=""):
        self.name = name
        self.window = window
        self.flip = flip  # none, after (sample, then RUN), before (sample is RUN)
        self.pending = pending
        self.budget_ends = budget_ends
        self.review = review

    @property
    def exception(self):
        """Main fails only because the read is pending, and it retires in budget."""
        return self.pending and not self.budget_ends


SCHEDULES = [
    _Schedule("before_issued/plain", "before_issued"),
    _Schedule("before_issued/flip", "before_issued", flip="after"),
    _Schedule("between_command_and_observation/plain", "between_command_and_observation"),
    _Schedule("between_command_and_observation/flip", "between_command_and_observation", flip="after"),
    _Schedule("between_observation_and_commit/plain", "between_observation_and_commit"),
    _Schedule("between_observation_and_commit/flip", "between_observation_and_commit", flip="after"),
    _Schedule("after_commit_before_check/plain", "after_commit_before_check"),
    _Schedule("after_commit_before_check/flip", "after_commit_before_check", flip="after",
              review="public read retires between commit and the safety check"),
    _Schedule("during_receipt/plain", "during_receipt"),
    _Schedule("during_receipt/flip_after", "during_receipt", flip="after"),
    _Schedule("during_receipt/flip_returns_run", "during_receipt", flip="before",
              review="server receipt read returns RUN"),
    _Schedule("after_receipt/plain", "after_receipt"),
    _Schedule("after_receipt/flip", "after_receipt", flip="after"),
    _Schedule("pending_at_check_retires/plain", "pending_at_check", pending=True),
    _Schedule("pending_at_check_retires/flip", "pending_at_check", pending=True, flip="after"),
    _Schedule("pending_at_check_budget_ends/plain", "pending_at_check", pending=True, budget_ends=True),
    _Schedule("pending_at_check_budget_ends/flip", "pending_at_check", pending=True, budget_ends=True, flip="after"),
]


def _protective(peer):
    names = []
    for call in peer.calls:
        if call["lane"] != "protective":
            continue
        names.append(_name(call["message"]))
    return tuple(names)


def _run_bridge(cls, module, schedule):
    """One schedule against one bridge class. ``module`` is the class's home."""
    config = compiled()
    config["request_timeout_ms"] = 100
    config["stop_timeout_ms"] = 300
    peer = ControlledPeer()
    offset = [0.0]
    previous_time = _clock(module, offset)
    bridge = cls(config, transport=peer)
    release = threading.Event()
    entered = threading.Event()
    marks = []
    state = {"scheduled": False, "injected": False, "held": False}
    errors = []
    worker = None
    original_wait = getattr(cls, "_wait_normal_if_pending", None)

    def scheduled_read():
        state["scheduled"] = True
        try:
            bridge.read("main")
        finally:
            state["scheduled"] = False

    def before(message, lane):
        name = _name(message)
        if lane == "protective" and name == "get_status":
            marks.append("sample")
        if state["scheduled"] and schedule.pending and lane == "normal" and name == "get_status" and not state["held"]:
            state["held"] = True
            entered.set()
            release.wait(2)
        if state["scheduled"] and schedule.flip == "before" and lane == "normal" and name == "get_status":
            peer.trigger_status = "RUN"

    def after(message, response, lane):
        name = _name(message)
        if (schedule.window == "between_command_and_observation" and lane == "protective"
                and name == "run_control" and not state["injected"]):
            state["injected"] = True
            scheduled_read()
        if (schedule.window == "between_observation_and_commit" and lane == "protective"
                and name == "get_status" and not state["injected"]):
            state["injected"] = True
            scheduled_read()
        if state["scheduled"] and lane == "normal" and name == "get_status":
            marks.append("read_done")
            if schedule.flip == "after":
                peer.trigger_status = "RUN"
        return response

    peer.before = before
    peer.after = after
    try:
        bridge.call(fixture.CAPS["identify"], {})
        if schedule.pending and original_wait is not None:
            def wait(self, context, epoch):
                if schedule.budget_ends:
                    # The deadline is on the injected clock. Put it in the past
                    # so the wait ends without sleeping, and without moving the
                    # clock under the read that is still in flight.
                    context.extra["deadline_at"] = module.time.monotonic() - 0.001
                else:
                    release.set()
                return original_wait(self, context, epoch)

            cls._wait_normal_if_pending = wait
        if schedule.window == "after_commit_before_check":
            original_estop = bridge.estop

            def estop(reason="", ctx=None, _orig=original_estop):
                result = _orig(reason, ctx)
                scheduled_read()
                return result

            bridge.estop = estop
        if schedule.window == "before_issued":
            scheduled_read()
        if schedule.pending:
            def read():
                try:
                    scheduled_read()
                except Exception as exc:
                    errors.append(exc)

            state["scheduled"] = True
            worker = threading.Thread(target=read)
            worker.start()
            if not entered.wait(1):
                raise AssertionError("the scheduled read never reached the peer")
            # scheduled_read sets the flag itself; the pre-set keeps before()
            # matching if the worker passes the flag before its own set.
        stopped = bridge.estop()
        checked = bridge.safety_status()["safe_state"]["achieved"]
        if schedule.pending and not release.is_set():
            release.set()
        if worker is not None:
            worker.join(2)
            if worker.is_alive():
                errors.append(TimeoutError("scheduled read did not retire"))
            state["scheduled"] = False
        if schedule.window == "during_receipt":
            scheduled_read()
        elif schedule.window != "after_commit_before_check":
            # The server hashes state after it has already decided the receipt.
            bridge.read("main")
        else:
            bridge.read("main")
        if schedule.window == "after_receipt":
            scheduled_read()
        proof_after = False
        seen_read = False
        for mark in marks:
            if mark == "read_done":
                seen_read = True
            elif mark == "sample" and seen_read:
                proof_after = True
        return {
            "performed": bool(stopped["performed"]),
            "estop_achieved": bool(stopped["safe_state_achieved"]),
            "achieved": bool(checked),
            "latch": bool(bridge._latched),
            "protective": _protective(peer),
            "peer": peer.trigger_status,
            "live_after_receipt": bool(bridge.safety_status()["safe_state"]["achieved"]),
            "proof_after": proof_after,
            "errors": errors,
        }
    finally:
        if original_wait is not None:
            cls._wait_normal_if_pending = original_wait
        release.set()
        if worker is not None:
            worker.join(2)
        module.time = previous_time
        bridge.close()


def _format(rows):
    header = (
        f"{'schedule':<44} {'main performed/achieved/peer':<32} "
        f"{'head performed/achieved/peer':<32} verdict"
    )
    lines = [header]
    for row in rows:
        main = row["main"]
        head = row["head"]
        lines.append(
            f"{row['name']:<44} "
            f"{main['performed']!s:<5} {main['achieved']!s:<5} {main['peer']:<18} "
            f"{head['performed']!s:<5} {head['achieved']!s:<5} {head['peer']:<18} "
            f"{row['verdict']}"
        )
        lines.append(f"    main protective: {main['protective']}")
        lines.append(f"    head protective: {head['protective']}")
        if row.get("review"):
            lines.append(f"    review: {row['review']}")
    return "\n".join(lines)


class DifferentialScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = _load_main()

    def test_schedules_match_main_except_a_pending_read_that_retires(self):
        rows = []
        failures = []
        for schedule in SCHEDULES:
            main = _run_bridge(self.main.McpClientBridge, self.main, schedule)
            head = _run_bridge(head_bridge.McpClientBridge, head_bridge, schedule)
            same = (
                main["performed"] == head["performed"]
                and main["achieved"] == head["achieved"]
                and main["estop_achieved"] == head["estop_achieved"]
                and main["latch"] == head["latch"]
                and main["protective"] == head["protective"]
                and main["peer"] == head["peer"]
                and main["live_after_receipt"] == head["live_after_receipt"]
            )
            if same:
                verdict = "agree"
            elif (schedule.exception and not main["achieved"] and head["achieved"]
                    and head["peer"] == "STOP" and head["proof_after"] and head["latch"]
                    and head["performed"]):
                verdict = "head proves after the read retires"
            else:
                verdict = "DIFF"
                failures.append(schedule.name)
            rows.append({
                "name": schedule.name, "main": main, "head": head,
                "verdict": verdict, "review": schedule.review,
            })
        text = _format(rows)
        TABLE_PATH.write_text(text + "\n", encoding="utf-8")
        print("\n" + text)
        self.assertFalse(failures, text)
        reviewed = [row for row in rows if row["review"]]
        self.assertGreaterEqual(len(reviewed), 2, text)
        for row in rows:
            self.assertNotEqual(row["verdict"], "DIFF", text)
            if row["verdict"].startswith("head"):
                self.assertEqual(row["head"]["peer"], "STOP")
                self.assertTrue(row["head"]["proof_after"])
            self.assertFalse(row["main"]["errors"], row)
            self.assertFalse(row["head"]["errors"], row)

    def test_server_receipt_rows_match_main(self):
        """The two review reproductions, through the server's own estop receipt."""
        cases = (
            ("server receipt read returns RUN", "before"),
            ("public read retires between commit and the safety check", "after"),
        )
        lines = []
        for label, flip in cases:
            main = self._server_row(self.main.McpClientBridge, flip)
            head = self._server_row(head_bridge.McpClientBridge, flip)
            lines.append(f"{label}: main={main} head={head}")
            self.assertEqual(main["receipt"], head["receipt"], lines)
            self.assertEqual(main["peer"], head["peer"], lines)
            self.assertEqual(main["live"], head["live"], lines)
            self.assertTrue(main["receipt"], lines)
            if flip == "before":
                self.assertEqual(main["peer"], "RUN")
                self.assertFalse(main["live"])
            else:
                self.assertEqual(main["peer"], "RUN")
                # The public read sampled STOP and then switched the peer.
                # The receipt was decided from that check. The hash read
                # afterwards samples RUN, so the live flag is false.
                self.assertTrue(main["at_check"])
                self.assertFalse(main["live"])
        print("\n".join(lines))

    def _server_row(self, cls, flip):
        import mhs.bridge.mcp_client as bridge_module

        previous = bridge_module.McpClientBridge
        bridge_module.McpClientBridge = cls
        driver = load_driver(REPO / "MHS/sdk/tests/fixtures/mcp_rigol", backend="fake")
        server = build_server(driver)
        client = MHSClient(InProcessTransport(server))
        try:
            client.hello()
            device = next(iter(server.devices))
            session = client.open_session([device], mode=server.devices[device].mode)["session_id"]
            peer = driver.native
            live_box = {}
            inner = server.devices[device].bridge.inner
            armed = {"on": False}
            if flip == "after":
                original = inner.estop

                def estop(reason="", ctx=None, _orig=original):
                    result = _orig(reason, ctx)
                    armed["on"] = True
                    try:
                        inner.read(inner._resource_id)
                    finally:
                        armed["on"] = False
                    live_box["at_check"] = inner.safety_status()["safe_state"]["achieved"]
                    return result

                inner.estop = estop

                def after(message, response, lane):
                    if armed["on"] and lane == "normal" and _name(message) == "get_status":
                        peer.trigger_status = "RUN"
                    return response

                peer.after = after
            else:
                def before(message, lane):
                    name = _name(message)
                    if lane == "protective" and name == "run_control":
                        armed["on"] = True
                    if armed["on"] and lane == "normal" and name == "get_status":
                        peer.trigger_status = "RUN"

                peer.before = before
            stopped = client.estop("review", device_id=device, session_id=session)
            return {
                "receipt": bool(stopped["output"]["safe_state_achieved"]),
                "status": stopped["status"],
                "peer": peer.trigger_status,
                "live": bool(inner.safety_status()["safe_state"]["achieved"]),
                "at_check": live_box.get("at_check"),
            }
        finally:
            client.close()
            close_server(server)
            bridge_module.McpClientBridge = previous


if __name__ == "__main__":
    unittest.main()
