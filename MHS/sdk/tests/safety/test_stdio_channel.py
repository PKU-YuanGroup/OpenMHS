"""Native writes must not share the stdio or MCP protocol channel.

The defect is at the file-descriptor level, so these tests start a real
subprocess. A backend that ``write``s to descriptor 1 at import, at
construction and inside a capability call used to glue that text onto the
next JSON-RPC frame. ``sys.stdout`` rebinding does not catch a C ``write``.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import mhs
from mhs.client import MHSClient, StdioTransport
from mhs.errors import MHSError
from mhs.protocol import MHS_VERSION, make_request

_SDK_SRC = str(Path(mhs.__file__).resolve().parents[1])
_CAPABILITY = "x-cap.openmhs.noise.v1"

_DRIVER = textwrap.dedent(
    """\
    from mhs.driver import Driver, Field, action, read


    class Meter(Driver):
        device_id = "noisy-meter"
        device_kind = "thermal.zone"
        mode = "simulated"
        risk = "R0"
        backends = {"fake": ".backend:connect"}
        fidelity = {
            "engine": "test",
            "fidelity_level": "F0",
            "determinism": {"kind": "exact"},
            "timestep_ms": 0,
            "realtime_factor": 0,
            "reset": "full",
            "snapshot_restore": False,
            "gaps": ["test"],
        }

        @read("reading", unit="1", description="A reading")
        def reading(self):
            return self.native.read_value()

        @action(
            name="x-cap.openmhs.noise.v1",
            description="Emit one native write",
            output={"ok": Field("boolean", description="True when the write finished")},
        )
        def poke(self):
            print("x")
            return {"ok": bool(self.native.pulse())}
    """
)

_BACKEND = textwrap.dedent(
    """\
    import ctypes
    import os


    def _emit(payload: bytes) -> None:
        if os.environ.get("MHS_NOISE") == "ctypes":
            libc = ctypes.CDLL(None, use_errno=True)
            libc.write.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
            libc.write.restype = ctypes.c_ssize_t
            buffer = ctypes.create_string_buffer(payload)
            written = libc.write(1, buffer, len(payload))
            if written != len(payload):
                raise OSError(ctypes.get_errno(), f"write(1) returned {written}")
            return
        os.write(1, payload)


    _emit(b"noise-import")


    class Backend:
        def __init__(self, **_options: object) -> None:
            _emit(b"noise-construct")
            self.value = 7

        def read_value(self) -> int:
            return self.value

        def pulse(self) -> bool:
            _emit(b"noise-call")
            return True


    def connect(**options: object) -> Backend:
        return Backend(**options)
    """
)


class _PipeTap:
    """Record every byte read from a child pipe."""

    def __init__(self, raw: Any, bucket: bytearray) -> None:
        self._raw = raw
        self.bucket = bucket

    def readline(self, *args: Any, **kwargs: Any) -> bytes:
        data = self._raw.readline(*args, **kwargs)
        self.bucket.extend(data)
        return data

    def __iter__(self) -> Any:
        for line in self._raw:
            self.bucket.extend(line)
            yield line

    def close(self) -> None:
        self._raw.close()


def _env(noise: str | None = None) -> dict[str, str]:
    env = dict(os.environ)
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = _SDK_SRC if not current else _SDK_SRC + os.pathsep + current
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if noise is None:
        env.pop("MHS_NOISE", None)
    else:
        env["MHS_NOISE"] = noise
    return env


def _package(directory: Path) -> None:
    (directory / "driver.py").write_text(_DRIVER, encoding="utf-8")
    (directory / "backend.py").write_text(_BACKEND, encoding="utf-8")


def _protocol_lines(raw: bytes) -> list[bytes]:
    return [line for line in raw.split(b"\n") if line.strip()]


def _assert_clean_protocol(testcase: unittest.TestCase, raw: bytes) -> None:
    lines = _protocol_lines(raw)
    testcase.assertTrue(lines, f"protocol channel was empty: {raw!r}")
    for line in lines:
        testcase.assertNotIn(b"noise-", line, raw)
        testcase.assertNotEqual(line.strip(), b"x", raw)
        json.loads(line.decode("utf-8"))


class StdioChannelTests(unittest.TestCase):
    def _open_stdio(self, package: Path, *, noise: str | None) -> tuple[MHSClient, bytearray, bytearray]:
        protocol = bytearray()
        diagnostic = bytearray()
        argv = [sys.executable, "-m", "mhs", "serve", str(package), "--backend", "fake", "--stdio"]
        real = subprocess.Popen

        def popen(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
            proc = real(*args, **kwargs)
            proc.stdout = _PipeTap(proc.stdout, protocol)  # type: ignore[assignment]
            proc.stderr = _PipeTap(proc.stderr, diagnostic)  # type: ignore[assignment]
            return proc

        with mock.patch("mhs.client.subprocess.Popen", popen):
            transport = StdioTransport(argv, env=_env(noise), timeout=20)
        return MHSClient(transport), protocol, diagnostic

    def _exercise(self, *, noise: str | None) -> tuple[bytes, bytes]:
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            _package(package)
            client, protocol, diagnostic = self._open_stdio(package, noise=noise)
            try:
                try:
                    hello = client.hello()
                    device = hello["devices"][0]
                    device_id = device["device_id"]
                    resource_id = device["resources"][0]
                    client.open_session([device_id], mode="simulated")
                    state = client.read(resource_id, device_id=device_id)
                    receipt = client.invoke(_CAPABILITY, {}, device_id=device_id)
                except Exception as exc:
                    client.close()
                    self.fail(f"{exc}\nstdout={bytes(protocol)!r}\nstderr={bytes(diagnostic)!r}")
            finally:
                client.close()
        self.assertEqual(state["state"]["reading"], 7, state)
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertIs(receipt["output"]["ok"], True, receipt)
        _assert_clean_protocol(self, bytes(protocol))
        stderr = bytes(diagnostic)
        for marker in (b"noise-import", b"noise-construct", b"noise-call"):
            self.assertIn(marker, stderr, stderr)
        self.assertIn(b"\nx\n", stderr, stderr)
        return bytes(protocol), stderr

    def test_stdio_native_write_stays_off_the_protocol(self) -> None:
        self._exercise(noise=None)

    def test_ctypes_write_stays_off_the_protocol(self) -> None:
        self._exercise(noise="ctypes")

    def test_print_inside_the_driver_reaches_stderr(self) -> None:
        _protocol, stderr = self._exercise(noise=None)
        self.assertIn(b"\nx\n", stderr)
        self.assertNotIn(b"\nx\n", _protocol)

    def test_mcp_native_write_stays_off_the_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            _package(package)
            proc, stderr, drain = _spawn(
                [sys.executable, "-m", "mhs", "serve", str(package), "--backend", "fake", "--mcp"],
                _env(None),
            )
            started = _arm(proc)
            try:
                init = _mcp(proc, 1, "initialize", {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "stdio-channel", "version": "0"},
                }, started)
                self.assertEqual(init["result"]["protocolVersion"], "2025-06-18", init)
                listed = _mcp(proc, 2, "tools/list", {}, started)
                names = [tool["name"] for tool in listed["result"]["tools"]]
                tool = next(name for name in names if "noise" in name)
                called = _mcp(proc, 3, "tools/call", {"name": tool, "arguments": {}}, started)
                self.assertIs(called["result"].get("isError"), False, called)
                receipt = called["result"]["structuredContent"]["receipt"]
                self.assertEqual(receipt["status"], "completed", receipt)
                self.assertIs(receipt["output"]["ok"], True, receipt)
            finally:
                started.cancel()
                _finish(proc, drain)
        text = bytes(stderr)
        for marker in (b"noise-import", b"noise-construct", b"noise-call"):
            self.assertIn(marker, text, text)
        self.assertIn(b"\nx\n", text, text)

    def test_mcp_command_reaches_a_noisy_stdio_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            _package(package)
            command = " ".join(shlex.quote(part) for part in (
                sys.executable, "-m", "mhs", "serve", str(package), "--backend", "fake", "--stdio",
            ))
            proc, stderr, drain = _spawn(
                [sys.executable, "-m", "mhs.mcp", "--command", command],
                _env(None),
            )
            started = _arm(proc)
            try:
                init = _mcp(proc, 1, "initialize", {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "stdio-channel", "version": "0"},
                }, started)
                self.assertIn("protocolVersion", init["result"], init)
                listed = _mcp(proc, 2, "tools/list", {}, started)
                self.assertTrue(any("noise" in tool["name"] for tool in listed["result"]["tools"]), listed)
            finally:
                started.cancel()
                _finish(proc, drain)
        # The child's native writes stay on the child's stderr. ``mhs.mcp`` keeps
        # them on its StdioTransport diagnostic and does not copy them here.
        # A glued hello inside that child would have failed the initialize above.
        self.assertNotIn(b"noise-", bytes(stderr))

    def test_http_serve_keeps_its_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            _package(package)
            proc, stderr, drain = _spawn(
                [sys.executable, "-m", "mhs", "serve", str(package), "--backend", "fake", "--port", "0"],
                _env(None),
            )
            client = None
            started = _arm(proc)
            try:
                assert proc.stdout is not None
                line = proc.stdout.readline()
                self.assertTrue(line, f"no ready line; stderr={bytes(stderr)!r}")
                self.assertIn(b"noise-import", line, line)
                self.assertIn(b"noise-construct", line, line)
                start = line.find(b'{"mhs_ready"')
                self.assertGreaterEqual(start, 0, line)
                ready = json.loads(line[start:].decode("utf-8"))
                self.assertTrue(ready["mhs_ready"], ready)
                self.assertEqual(ready["transport"], "http", ready)
                from mhs import connect

                client = connect(ready["url"], timeout=10)
                hello = client.hello()
                self.assertTrue(hello.get("devices"), hello)
            finally:
                started.cancel()
                if client is not None:
                    client.close()
                _finish(proc, drain)
        text = bytes(stderr)
        self.assertNotIn(b"noise-import", text, text)
        self.assertNotIn(b"noise-construct", text, text)

    def test_claim_is_idempotent_and_a_non_stdio_release_restores_stdout(self) -> None:
        script = textwrap.dedent(
            """\
            import os
            import sys
            import ctypes
            from mhs._server.stdio_channel import claim_stdio_protocol, release_stdio_protocol

            first = claim_stdio_protocol()
            second = claim_stdio_protocol()
            assert first is second, "a second claim must return the same stream"
            os.write(1, b"native-noise")
            print("printed", flush=True)
            libc = ctypes.CDLL(None, use_errno=True)
            libc.write.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
            libc.write.restype = ctypes.c_ssize_t
            payload = b"ctypes-noise"
            written = libc.write(1, ctypes.create_string_buffer(payload), len(payload))
            assert written == len(payload), written
            first.write(b"FRAME\\n")
            first.flush()
            release_stdio_protocol()
            os.write(1, b"restored-stdout")
            print("after", flush=True)
            """
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "claim.py"
            path.write_text(script, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(path)],
                env=_env(None),
                capture_output=True,
                timeout=20,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, b"FRAME\nrestored-stdoutafter\n", proc.stderr)
        self.assertIn(b"native-noise", proc.stderr)
        self.assertIn(b"printed", proc.stderr)
        self.assertIn(b"ctypes-noise", proc.stderr)
        self.assertNotIn(b"FRAME", proc.stderr)


class StdioReaderTests(unittest.TestCase):
    """What ``StdioTransport`` does with a child line that is not a JSON object.

    A whole line that is one JSON object, or one JSON array (a batch), is a
    frame. Anything else is appended to ``stderr_tail`` and the next line is
    read. The line is not scanned for an embedded object, so a frame glued
    onto noise stays one undecodable line and the in-flight request ends at
    its deadline (``MHS.OUTCOME.TIMEOUT``), not by accepting the suffix.
    """

    def _child(self, source: str, *, timeout: float) -> tuple[StdioTransport, MHSClient]:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as handle:
            handle.write(textwrap.dedent(source))
            path = handle.name
        self.addCleanup(lambda: os.unlink(path) if os.path.exists(path) else None)
        transport = StdioTransport([sys.executable, path], timeout=timeout)
        self.addCleanup(transport.close)
        return transport, MHSClient(transport)

    def test_non_object_lines_are_kept_and_the_next_frame_arrives(self) -> None:
        transport, client = self._child(
            """\
            import json
            import sys

            sys.stdout.buffer.write(b"vendor warning\\n")
            sys.stdout.buffer.write(b"12345\\n")
            sys.stdout.buffer.flush()
            request = json.loads(sys.stdin.buffer.readline().decode())
            body = {"jsonrpc": "2.0", "id": request["id"],
                    "result": {"endpoint_id": "mhs://test", "devices": []}}
            sys.stdout.buffer.write((json.dumps(body) + "\\n").encode())
            sys.stdout.buffer.flush()
            while sys.stdin.buffer.readline():
                pass
            """,
            timeout=10,
        )
        hello = client.hello()
        self.assertEqual(hello["endpoint_id"], "mhs://test", hello)
        tail = "\n".join(transport.stderr_tail(20))
        self.assertIn("vendor warning", tail, tail)
        self.assertIn("12345", tail, tail)

    def test_a_json_array_batch_stays_one_frame(self) -> None:
        transport, _client = self._child(
            """\
            import json
            import sys

            sys.stdout.buffer.write(b"batch-noise\\n")
            sys.stdout.buffer.flush()
            request = json.loads(sys.stdin.buffer.readline().decode())
            responses = [
                {"jsonrpc": "2.0", "id": item["id"], "result": {"endpoint_id": "mhs://test", "devices": []}}
                for item in request
            ]
            sys.stdout.buffer.write((json.dumps(responses) + "\\n").encode())
            sys.stdout.buffer.flush()
            while sys.stdin.buffer.readline():
                pass
            """,
            timeout=10,
        )
        message = make_request("mhs.hello", {"protocol_versions": [MHS_VERSION]}, id="batch-1").to_dict()
        responses = transport.request_batch([message], timeout=10)
        self.assertEqual(responses[0]["id"], message["id"], responses)
        self.assertEqual(responses[0]["result"]["endpoint_id"], "mhs://test", responses)
        self.assertIn("batch-noise", "\n".join(transport.stderr_tail(20)))

    def test_a_frame_glued_to_noise_is_not_accepted(self) -> None:
        transport, client = self._child(
            """\
            import json
            import sys

            request = json.loads(sys.stdin.buffer.readline().decode())
            body = {"jsonrpc": "2.0", "id": request["id"],
                    "result": {"endpoint_id": "mhs://test", "devices": []}}
            sys.stdout.buffer.write(b"vendor warning" + (json.dumps(body) + "\\n").encode())
            sys.stdout.buffer.flush()
            while sys.stdin.buffer.readline():
                pass
            """,
            timeout=1.5,
        )
        with self.assertRaises(MHSError) as caught:
            client.hello()
        self.assertEqual(caught.exception.code, "MHS.OUTCOME.TIMEOUT", caught.exception)
        tail = "\n".join(transport.stderr_tail(20))
        self.assertIn("vendor warning", tail, tail)
        self.assertIn('"endpoint_id"', tail, tail)
        self.assertEqual(transport._responses, {})


def _spawn(argv: list[str], env: dict[str, str]) -> tuple[subprocess.Popen[bytes], bytearray, threading.Thread]:
    proc = subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    stderr = bytearray()

    def drain() -> None:
        assert proc.stderr is not None
        stderr.extend(proc.stderr.read())

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    return proc, stderr, thread


def _arm(proc: subprocess.Popen[bytes], seconds: float = 20) -> threading.Timer:
    timer = threading.Timer(seconds, proc.kill)
    timer.daemon = True
    timer.start()
    return timer


def _finish(proc: subprocess.Popen[bytes], drain: threading.Thread) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    if proc.stdin is not None:
        try:
            proc.stdin.close()
        except OSError:
            pass
    drain.join(timeout=5)
    for stream in (proc.stdout, proc.stderr):
        if stream is None:
            continue
        try:
            stream.close()
        except OSError:
            pass


def _mcp(proc: subprocess.Popen[bytes], mid: int, method: str, params: dict[str, Any],
         started: threading.Timer) -> dict[str, Any]:
    assert proc.stdin is not None and proc.stdout is not None
    message = {"jsonrpc": "2.0", "id": mid, "method": method, "params": params}
    proc.stdin.write((json.dumps(message) + "\n").encode())
    proc.stdin.flush()
    for _ in range(8):
        line = proc.stdout.readline()
        if not line:
            started.cancel()
            raise AssertionError(f"EOF waiting for {method}; exit={proc.poll()}")
        if b"noise-" in line or line.strip() == b"x":
            started.cancel()
            raise AssertionError(f"protocol channel carried native output: {line!r}")
        decoded = json.loads(line.decode("utf-8"))
        if not isinstance(decoded, dict):
            started.cancel()
            raise AssertionError(f"protocol line is not an object: {line!r}")
        if decoded.get("id") == mid:
            if "error" in decoded:
                started.cancel()
                raise AssertionError(decoded)
            return decoded
    started.cancel()
    raise AssertionError(f"no response to {method}")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
