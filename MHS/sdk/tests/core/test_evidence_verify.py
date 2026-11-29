"""Local evidence verification.

Each test names the behaviour it guards. A client that sends the bundle back
to be verified either times out on a large log or accepts a stub that always
says ``valid: true``.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from mhs import connect
from mhs.bridge.base import Bridge
from mhs.server import Capability, Device, MHSServer, Resource

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"   # MHS/sdk/src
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


class EvidenceVerifyCliTest(unittest.TestCase):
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


class EvidenceVerifyMcpTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
