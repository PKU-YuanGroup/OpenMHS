"""Local evidence verification, and a fast failure for an over-limit request.

Each test names the behaviour it guards. Removing that behaviour makes the
test fail: a client that sends the bundle back either times out or accepts a
stub that always says ``valid: true``; a transport that keeps a null-id error
or a foreign id fails the matching case below.
"""

from __future__ import annotations

import json
import os
import queue
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from mhs import connect
from mhs.bridge.base import Bridge
from mhs.client import MHSClient, StdioTransport
from mhs.errors import MHSError
from mhs.protocol import make_request, request_id_from_prefix
from mhs.server import Capability, Device, MHSServer, Resource

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / "src"
ENDPOINT_ID = "mhs://localhost/tests/blob-endpoint"
DEVICE_ID = "mhs://localhost/tests/blob"
BLOB_N = 1_200_000

BLOB_SCRIPT = r'''
import argparse

from mhs.bridge.base import Bridge
from mhs.server import Capability, Device, MHSServer, Resource

ENDPOINT_ID = "__ENDPOINT__"
DEVICE_ID = "__DEVICE__"


class BlobBridge(Bridge):
    bridge_id = "tests.blob"

    def __init__(self):
        super().__init__(device_id=DEVICE_ID)
        self.state = {"n": 0}

    def read(self, resource_id, fields=None, ctx=None):
        self.ensure_open()
        return dict(self.state)

    def call(self, capability_id, args=None, ctx=None):
        self.ensure_open()
        self.state["n"] = int((args or {}).get("n", 0))
        return {"blob": "a" * self.state["n"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-dir", required=True)
    args = parser.parse_args()
    device = Device(
        DEVICE_ID,
        "blob",
        mode="simulated",
        resources=[Resource("world", "generic", state={"n": 0})],
        capabilities=[Capability(
            "x-cap.blob.v1",
            "world",
            input_schema={"type": "object", "properties": {"n": {"type": "integer"}}, "additionalProperties": True},
            output_schema={"type": "object", "additionalProperties": True},
        )],
        bridge=BlobBridge(),
    )
    server = MHSServer(ENDPOINT_ID, [device], log_ready=False, strict=False, state_dir=args.state_dir)
    try:
        server.run_stdio()
    finally:
        server.close()


if __name__ == "__main__":
    main()
'''

STUB_SCRIPT = r'''
import json
import sys

bundle = json.loads(open(sys.argv[1], encoding="utf-8").read())


def answer(request):
    method = request.get("method")
    request_id = request.get("id")
    params = request.get("params") if isinstance(request.get("params"), dict) else {}
    if method == "mhs.hello":
        result = {
            "mhs_version": "1.0",
            "protocol_versions": ["1.0"],
            "endpoint_id": "mhs://stub",
            "limits": {"max_request_bytes": 1048576},
        }
    elif method == "mhs.evidence.export":
        result = bundle
    elif method == "mhs.evidence.verify":
        # A client that sends the bundle here would take this true verdict.
        # A client that asks for the endpoint's own log gets the false one.
        if "bundle" in params:
            result = {"valid": True, "checked": 0, "head_digest": None, "errors": [],
                      "signature": "absent", "schema": "skipped"}
        else:
            result = {
                "valid": False, "checked": 0, "head_digest": bundle.get("head_digest"),
                "errors": [{"seq": None, "mhs_code": "MHS.EVIDENCE.UNKNOWN", "detail": "endpoint stub"}],
                "signature": "absent", "schema": "skipped",
            }
    else:
        return {
            "jsonrpc": "2.0", "id": request_id,
            "error": {"code": -32601, "message": "not found",
                      "data": {"mhs_code": "MHS.PROTOCOL.METHOD_NOT_FOUND", "retryable": False}},
        }
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


while True:
    line = sys.stdin.buffer.readline()
    if not line:
        break
    if not line.strip():
        continue
    request = json.loads(line)
    if "id" not in request:
        continue
    sys.stdout.buffer.write(json.dumps(answer(request), separators=(",", ":")).encode() + b"\n")
    sys.stdout.buffer.flush()
'''


class BlobBridge(Bridge):
    bridge_id = "tests.blob"

    def __init__(self) -> None:
        super().__init__(device_id=DEVICE_ID)
        self.state = {"n": 0}

    def read(self, resource_id, fields=None, ctx=None):
        self.ensure_open()
        return dict(self.state)

    def call(self, capability_id, args=None, ctx=None):
        self.ensure_open()
        self.state["n"] = int((args or {}).get("n", 0))
        return {"blob": "a" * self.state["n"]}


def _server(state_dir: str) -> MHSServer:
    device = Device(
        DEVICE_ID,
        "blob",
        mode="simulated",
        resources=[Resource("world", "generic", state={"n": 0})],
        capabilities=[Capability(
            "x-cap.blob.v1",
            "world",
            input_schema={"type": "object", "properties": {"n": {"type": "integer"}}, "additionalProperties": True},
            output_schema={"type": "object", "additionalProperties": True},
        )],
        bridge=BlobBridge(),
    )
    return MHSServer(ENDPOINT_ID, [device], log_ready=False, strict=False, state_dir=state_dir)


def _child_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    previous = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(SRC) + (os.pathsep + previous if previous else "")
    return env


def _write_script(directory: str, name: str, source: str) -> str:
    path = str(Path(directory) / name)
    Path(path).write_text(source, encoding="utf-8")
    return path


class PrefixIdTest(unittest.TestCase):
    def test_request_object_writes_id_before_params(self) -> None:
        message = make_request("mhs.hello", {"pad": "x"}, id="abc").to_dict()
        encoded = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
        self.assertLess(encoded.index('"id"'), encoded.index('"params"'))

    def test_prefix_recovers_a_top_level_string_or_integer(self) -> None:
        self.assertEqual(request_id_from_prefix(b'{"jsonrpc":"2.0","id":"early","method":"m"}'), "early")
        self.assertEqual(request_id_from_prefix(b'{"id": 2, "method": "ping"}'), 2)
        self.assertEqual(request_id_from_prefix(b'{"id":-7,"method":"m"}'), -7)

    def test_prefix_ignores_a_nested_or_quoted_id_and_an_unfinished_value(self) -> None:
        self.assertEqual(
            request_id_from_prefix(b'{"params":{"id":"nested"},"id":"top"}'),
            "top",
        )
        self.assertEqual(
            request_id_from_prefix(b'{"note":"see \\"id\\": 5","id":"real"}'),
            "real",
        )
        self.assertIsNone(request_id_from_prefix(b'[{"id":"batch"}]'))
        self.assertIsNone(request_id_from_prefix(b'{"id":1.5,"method":"m"}'))
        self.assertIsNone(request_id_from_prefix(b'{"id":true}'))
        huge = b'{"method":"m","params":"' + (b"a" * 200) + b'","id":"late"}'
        self.assertIsNone(request_id_from_prefix(huge, limit=64))


class OversizedRequestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        source = BLOB_SCRIPT.replace("__ENDPOINT__", ENDPOINT_ID).replace("__DEVICE__", DEVICE_ID)
        self.script = _write_script(self.tmp.name, "blob_server.py", source)
        self.stub = _write_script(self.tmp.name, "stub_endpoint.py", STUB_SCRIPT)

    def _state(self, name: str) -> str:
        path = Path(self.tmp.name) / name
        path.mkdir()
        return str(path)

    def _record(self, state: str, n: int) -> dict:
        server = _server(state)
        try:
            client = connect(server)
            try:
                device_id = client.devices()[0]["device_id"]
                client.open_session([device_id], capabilities=None, mode="simulated", ttl_s=60)
                receipt = client.invoke(
                    "x-cap.blob.v1", {"n": n}, device_id=device_id, deadline_ms=60000,
                )
                self.assertEqual(receipt["status"], "completed", receipt.get("error"))
                bundle = client.export_evidence()
            finally:
                client.close()
        finally:
            server.close()
        return bundle

    def _argv(self, state: str) -> list[str]:
        return [sys.executable, self.script, "--state-dir", state]

    def test_evidence_verify_of_a_bundle_over_the_request_limit_is_local(self) -> None:
        state = self._state("large")
        self._record(state, BLOB_N)
        evidence = Path(state) / "evidence.jsonl"
        self.assertGreater(evidence.stat().st_size, 1024 * 1024)
        command = " ".join(shlex.quote(part) for part in self._argv(state))
        started = time.monotonic()
        result = subprocess.run(
            [sys.executable, "-m", "mhs", "evidence", "--endpoint", "stdio:" + command,
             "--verify", "--json"],
            env=_child_env(),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 20, result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["valid"], report)
        self.assertEqual(report["verified_by"], "client")
        self.assertGreaterEqual(report["checked"], 1)
        self.assertIn("head_digest", report)
        self.assertIsInstance(report["errors"], list)
        self.assertIn(report["signature"], ("absent", "unverifiable", "valid", "invalid"))
        self.assertIn(report["schema"], ("validated", "unavailable", "skipped"))

    def test_a_tampered_bundle_is_invalid_in_the_client(self) -> None:
        state = self._state("small")
        bundle = self._record(state, 8)
        self.assertTrue(bundle["receipts"])
        tampered = json.loads(json.dumps(bundle))
        tampered["receipts"][0]["output"] = {"blob": "tampered"}
        path = str(Path(self.tmp.name) / "tampered.json")
        Path(path).write_text(json.dumps(tampered), encoding="utf-8")
        command = " ".join(shlex.quote(part) for part in [sys.executable, self.stub, path])
        result = subprocess.run(
            [sys.executable, "-m", "mhs", "evidence", "--endpoint", "stdio:" + command,
             "--verify", "--json"],
            env=_child_env(),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertFalse(report["valid"], report)
        self.assertEqual(report["verified_by"], "client")
        self.assertTrue(report["errors"])
        self.assertNotIn("endpoint_verdict", report)

    def test_endpoint_verdict_is_added_beside_the_local_report(self) -> None:
        state = self._state("verdict")
        bundle = self._record(state, 4)
        path = str(Path(self.tmp.name) / "valid.json")
        Path(path).write_text(json.dumps(bundle), encoding="utf-8")
        command = " ".join(shlex.quote(part) for part in [sys.executable, self.stub, path])
        result = subprocess.run(
            [sys.executable, "-m", "mhs", "evidence", "--endpoint", "stdio:" + command,
             "--verify", "--endpoint-verdict", "--json"],
            env=_child_env(),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["valid"], report)
        self.assertEqual(report["verified_by"], "client")
        self.assertFalse(report["endpoint_verdict"]["valid"])

    def test_stdio_client_raises_payload_too_large_and_the_next_request_works(self) -> None:
        state = self._state("stdio-limit")
        client = connect(self._argv(state), timeout=10)
        self.addCleanup(client.close)
        started = time.monotonic()
        with self.assertRaises(MHSError) as caught:
            client.request("mhs.devices.list", {"pad": "x" * (1024 * 1024)}, timeout_s=5)
        self.assertEqual(caught.exception.code, "MHS.LIMIT.PAYLOAD_TOO_LARGE")
        self.assertLess(time.monotonic() - started, 2.5)
        hello = client.hello()
        self.assertEqual(hello.get("mhs_version"), "1.0")

    def test_a_null_id_error_answers_the_one_request_in_flight(self) -> None:
        # The id sits after the oversized params, so a prefix cannot recover it.
        # The process stays up: without adopting id null the client waits out
        # its deadline and this assertion fails.
        state = self._state("late-id")
        transport = StdioTransport(self._argv(state), timeout=5)
        self.addCleanup(transport.close)
        transport.request(
            {"jsonrpc": "2.0", "id": "warm", "method": "mhs.hello", "params": {}},
            timeout=10,
        )
        message = {
            "jsonrpc": "2.0",
            "method": "mhs.devices.list",
            "params": {"pad": "x" * (1024 * 1024)},
            "id": "late-id",
        }
        encoded = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertGreater(encoded.find(b'"id"'), 8192)
        started = time.monotonic()
        response = transport.request(message, timeout=5)
        self.assertLess(time.monotonic() - started, 2.5)
        self.assertIsNone(response.get("id"))
        self.assertEqual(response["error"]["data"]["mhs_code"], "MHS.LIMIT.PAYLOAD_TOO_LARGE")
        follow = transport.request(
            {"jsonrpc": "2.0", "id": "next", "method": "mhs.hello", "params": {}},
            timeout=5,
        )
        self.assertEqual(follow.get("id"), "next")
        self.assertIn("result", follow)

    def test_server_echoes_an_id_that_a_prefix_contains(self) -> None:
        state = self._state("early-id")
        proc = subprocess.Popen(
            self._argv(state),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=_child_env(),
        )

        def _stop_proc() -> None:
            for stream in (proc.stdin, proc.stdout):
                if stream is not None and not stream.closed:
                    stream.close()
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)

        self.addCleanup(_stop_proc)
        lines: queue.Queue[bytes] = queue.Queue()

        def _read() -> None:
            assert proc.stdout is not None
            for line in proc.stdout:
                lines.put(line)

        threading.Thread(target=_read, daemon=True).start()
        assert proc.stdin is not None
        proc.stdin.write(b'{"jsonrpc":"2.0","id":"warm","method":"mhs.hello","params":{}}\n')
        proc.stdin.flush()
        self.assertIn(b'"warm"', lines.get(timeout=15))
        body = (
            b'{"jsonrpc":"2.0","id":"early-id","method":"mhs.devices.list","params":{"pad":"'
            + (b"x" * (1024 * 1024))
            + b'"}}\n'
        )
        self.assertIn(b'"id":"early-id"', body[:8192])
        started = time.monotonic()
        proc.stdin.write(body)
        proc.stdin.flush()
        refused = json.loads(lines.get(timeout=10))
        self.assertLess(time.monotonic() - started, 2.5)
        self.assertEqual(refused.get("id"), "early-id")
        self.assertEqual(refused["error"]["data"]["mhs_code"], "MHS.LIMIT.PAYLOAD_TOO_LARGE")
        proc.stdin.write(b'{"jsonrpc":"2.0","id":"next","method":"mhs.hello","params":{}}\n')
        proc.stdin.flush()
        follow = json.loads(lines.get(timeout=10))
        self.assertEqual(follow.get("id"), "next")
        self.assertIn("result", follow)

    def test_http_client_raises_payload_too_large_and_the_next_request_works(self) -> None:
        state = self._state("http-limit")
        server = _server(state)
        self.addCleanup(server.close)
        handle = server.start_http("127.0.0.1", 0)
        self.addCleanup(handle.shutdown)
        client = connect(handle.url, timeout=10)
        self.addCleanup(client.close)
        started = time.monotonic()
        with self.assertRaises(MHSError) as caught:
            client.request("mhs.devices.list", {"pad": "x" * (1024 * 1024)}, timeout_s=5)
        self.assertEqual(caught.exception.code, "MHS.LIMIT.PAYLOAD_TOO_LARGE", caught.exception)
        self.assertLess(time.monotonic() - started, 2.5)
        hello = client.hello()
        self.assertEqual(hello.get("mhs_version"), "1.0")

    def test_a_response_with_another_requests_id_is_not_accepted(self) -> None:
        script = (
            "import sys\n"
            "sys.stdin.buffer.readline()\n"
            "sys.stdout.buffer.write("
            "b'{\"jsonrpc\":\"2.0\",\"id\":\"other\",\"result\":{\"stolen\":true}}\\n')\n"
            "sys.stdout.buffer.flush()\n"
        )
        transport = StdioTransport([sys.executable, "-c", script], timeout=5)
        self.addCleanup(transport.close)
        started = time.monotonic()
        with self.assertRaises(MHSError) as caught:
            transport.request(
                {"jsonrpc": "2.0", "id": "mine", "method": "mhs.hello", "params": {}},
                timeout=5,
            )
        self.assertLess(time.monotonic() - started, 3)
        self.assertNotEqual(getattr(caught.exception, "code", ""), "")
        self.assertNotIn("stolen", str(caught.exception))

    def test_an_oversized_response_is_payload_too_large(self) -> None:
        script = (
            "import sys, time\n"
            "sys.stdin.buffer.readline()\n"
            "sys.stdout.buffer.write(b'x' * 200 + b'\\n')\n"
            "sys.stdout.buffer.flush()\n"
            "time.sleep(30)\n"
        )
        with patch("mhs.client.MAX_MESSAGE_BYTES", 64):
            transport = StdioTransport([sys.executable, "-c", script], timeout=5)
            self.addCleanup(transport.close)
            started = time.monotonic()
            with self.assertRaises(MHSError) as caught:
                transport.request(
                    {"jsonrpc": "2.0", "id": "mine", "method": "mhs.hello", "params": {}},
                    timeout=5,
                )
        self.assertEqual(caught.exception.code, "MHS.LIMIT.PAYLOAD_TOO_LARGE")
        self.assertLess(time.monotonic() - started, 2.5)


class McpFrameIdTest(unittest.TestCase):
    def test_mcp_evidence_checks_a_tampered_bundle_locally(self) -> None:
        # The endpoint's own verify method says the bundle is valid. The
        # projection must not use that verdict.
        from mhs.evidence import verify_bundle
        from mhs.mcp import MCPProjection

        state = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(state, ignore_errors=True))
        server = _server(state)
        try:
            client = connect(server)
            try:
                device_id = client.devices()[0]["device_id"]
                client.open_session([device_id], capabilities=None, mode="simulated", ttl_s=60)
                client.invoke("x-cap.blob.v1", {"n": 8}, device_id=device_id, deadline_ms=60000)
                bundle = client.export_evidence()
            finally:
                client.close()
        finally:
            server.close()
        self.assertTrue(verify_bundle(bundle).valid)
        tampered = json.loads(json.dumps(bundle))
        tampered["receipts"][0]["output"] = {"blob": "tampered"}

        class LyingClient:
            def export_evidence(self) -> dict:
                return tampered

            def verify_evidence(self, bundle: dict | None = None) -> dict:
                return {"valid": True, "checked": 0, "errors": [], "signature": "absent", "schema": "skipped"}

        report = MCPProjection(LyingClient())._evidence({})
        self.assertFalse(report["valid"], report)
        self.assertEqual(report["verify"]["verified_by"], "client")
        self.assertTrue(report["verify"]["errors"])

    def test_an_oversized_mcp_frame_echoes_a_prefix_id(self) -> None:
        from mhs.mcp import serve_stdio

        class Projection:
            def handle_message(self, message):
                raise AssertionError(f"oversized frame was dispatched: {message!r}")

            def drain_notifications(self):
                return []

            def priority(self, message):
                return "work"

            def close(self):
                return None

        import io

        raw = json.dumps({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "ping",
            "params": {"oversize": "a" * 80},
        }).encode() + b"\n"
        output = io.BytesIO()
        with patch("mhs.mcp.MAX_FRAME_BYTES", 64):
            serve_stdio(Projection(), stdin=io.BytesIO(raw), stdout=output)
        message = json.loads(output.getvalue())
        self.assertEqual(message.get("id"), 2)
        self.assertIn("error", message)


if __name__ == "__main__":
    unittest.main()
