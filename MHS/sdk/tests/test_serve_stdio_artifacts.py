"""``mhs serve --stdio --artifacts`` for a camera package, and the refusals around it.

The child is the recorded video-streamer driver on its fake backend. No ROS graph,
video file or camera is contacted. Artifact bytes stay in the child: this module
never reads them back.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

from mhs.cli import main
from mhs.client import connect
from mhs.errors import MHSError
from tests.timing import seconds

_REPO = Path(__file__).resolve().parents[3]
_SDK_SRC = _REPO / "MHS" / "sdk" / "src"
_CAMERA = _REPO / "MHS" / "drivers" / "robots" / "klintan__ros2_video_streamer"
_IMAGE = "cap.sensing.image.v1"
_USAGE = ("mhs: usage error: --artifacts requires a driver directory or adapter "
          "with --stdio or --mcp")


#: The child of test_a_stop_signal_during_the_close_does_not_interrupt_it: argv is the mode and the signal's name.
_STOP_DURING_CLOSE = r'''
import json, os, signal, sys, tempfile
from unittest.mock import patch

mode, name = sys.argv[1], sys.argv[2]
signal.signal(signal.SIGINT, signal.default_int_handler)
signal.signal(signal.SIGTERM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT, signal.SIGTERM})

from mhs._server.stdio_channel import stdio_protocol_claimed
from mhs.cli import main

steps, holder, seen = [], {}, []


class Server:
    def close(self):
        steps.append("close begins")
        seen.append(signal.getsignal(getattr(signal, name)))      # the handler that will receive it
        os.kill(os.getpid(), getattr(signal, name))
        holder["store"].close()                                   # an interrupt would skip this
        steps.append("close ends")

    def run_stdio(self, stdout=None):
        return 0                                                  # the client closed the pipe


def fake_load(*_args, **kwargs):
    holder["store"] = kwargs["artifact_store"]
    return Server()


before = [signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)]
with tempfile.TemporaryDirectory() as directory:
    with patch("mhs.adapter.load", side_effect=fake_load), \
         patch("mhs.cli._serve_mcp", side_effect=lambda *a, **k: 0):
        code = main(["serve", directory, mode, "--artifacts"])
after = [signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)]
cells = getattr(seen[0], "__closure__", None) or () if seen else ()
stops = next((c.cell_contents for c in cells if hasattr(c.cell_contents, "noted")), None)
sys.stderr.write(json.dumps({
    "code": code, "steps": steps, "store_closed": bool(holder["store"]._closed),
    "store_gone": not holder["store"]._root.exists(), "channel_claimed": bool(stdio_protocol_claimed()),
    "handlers_restored": after == before,
    "delivered": bool(stops is not None and getattr(stops, "noted", 0) == 1),
}) + "\n")
sys.exit(code)
'''


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    previous = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(_SDK_SRC) + (os.pathsep + previous if previous else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


class StdioArtifactTests(unittest.TestCase):
    def _open(self, *flags: str):
        client = connect(
            [sys.executable, "-m", "mhs", "serve", str(_CAMERA), "--stdio", *flags],
            timeout=seconds(),
            env=_child_env(),
        )
        self.addCleanup(client.close)
        return client

    def _capture(self, client):
        hello = client.hello()
        devices = list(hello.get("devices") or [])
        self.assertTrue(devices, client.stderr_tail())
        device_id = devices[0]["device_id"]
        client.open_session([device_id])
        return client.invoke(
            _IMAGE, {"camera": "color"}, device_id=device_id,
            wait=True, wait_timeout_s=seconds(),
        )

    def test_stdio_capture_completes_and_no_method_returns_the_bytes(self) -> None:
        client = self._open("--artifacts")
        receipt = self._capture(client)
        self.assertEqual(receipt.status, "completed", receipt)
        ref = receipt["output"]["image_ref"]
        self.assertTrue(str(ref).startswith("mhs+artifact://"), ref)
        self.assertEqual(receipt["output"]["media_type"], "image/png")
        artifact = receipt["artifacts"][0]
        self.assertEqual(artifact["uri"], ref)
        self.assertEqual(artifact["media_type"], "image/png")
        self.assertGreater(artifact["size_bytes"], 0)
        with self.assertRaises(MHSError) as caught:
            client.request("artifacts.read", {"uri": ref})
        self.assertEqual(caught.exception.code, "MHS.PROTOCOL.METHOD_NOT_FOUND")
        self.assertIn("unknown method", caught.exception.message)
        self.assertIn("artifacts.read", caught.exception.message)
        with self.assertRaises(MHSError) as local:
            client.read_artifact(ref, session_id=client.session_id)
        self.assertEqual(local.exception.code, "MHS.PROTOCOL.UNSUPPORTED_FEATURE")

    def test_stdio_without_artifacts_is_not_bound(self) -> None:
        client = self._open()
        receipt = self._capture(client)
        self.assertEqual(receipt.status, "failed", receipt)
        self.assertEqual(receipt.code, "MHS.CAPABILITY.NOT_BOUND")
        self.assertIn("artifact store", receipt["error"]["message"])
        self.assertNotIn("artifacts", receipt)

    def test_port_and_reference_endpoints_refuse_artifacts(self) -> None:
        cases = (
            ["serve", str(_CAMERA), "--port", "0", "--artifacts"],
            ["serve", "lab", "--mcp", "--artifacts"],
            ["serve", "conveyor", "--stdio", "--artifacts"],
            ["serve", "arm", "--artifacts"],
            ["serve", "replay", "--port", "9", "--artifacts"],
        )
        reached: list[str] = []

        def forbid(label: str):
            def inner(*_args, **_kwargs):
                reached.append(label)
                raise AssertionError(f"{label} was reached")
            return inner

        for argv in cases:
            with self.subTest(argv=argv):
                reached.clear()
                out, err = io.StringIO(), io.StringIO()
                with patch("mhs.server.MHSServer.start_http", forbid("start_http")), \
                     patch("mhs.server.MHSServer.run_stdio", forbid("run_stdio")), \
                     patch("mhs.cli._serve_mcp", forbid("_serve_mcp")), \
                     patch("mhs.reference.serve", forbid("reference.serve")), \
                     contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main(argv)
                self.assertEqual(reached, [], err.getvalue())
                self.assertEqual(code, 2, err.getvalue())
                self.assertEqual(err.getvalue(), _USAGE + "\n")
                self.assertEqual(out.getvalue(), "")

    def test_a_channel_claim_failure_closes_the_store(self) -> None:
        from mhs.artifacts import LocalArtifactStore

        real = LocalArtifactStore
        for mode in ("--stdio", "--mcp"):
            with self.subTest(mode=mode):
                stores = []

                def tracking(*args, **kwargs):
                    store = real(*args, **kwargs)
                    stores.append(store)
                    return store

                with tempfile.TemporaryDirectory() as directory:
                    with patch("mhs.artifacts.LocalArtifactStore", side_effect=tracking), \
                         patch("mhs.cli._claim_protocol", side_effect=RuntimeError("claim failed")):
                        with self.assertRaises(RuntimeError) as caught:
                            main(["serve", directory, mode, "--artifacts"])
                    self.assertEqual(str(caught.exception), "claim failed")
                self.assertEqual(len(stores), 1)
                self.assertTrue(stores[0]._closed)
                self.assertFalse(stores[0]._root.exists())

    def test_an_interrupt_after_load_closes_the_server_and_the_store(self) -> None:
        # KeyboardInterrupt is the exception _install_sigterm raises for SIGTERM.
        # "handoff" is the first line event after load() assigns server, before serving
        # is entered: the exit status is 130 and the finally still closes. "serving" is
        # an interrupt inside the mode, which returns 0. No line of cleanup is skipped.
        from mhs._server.stdio_channel import release_stdio_protocol, stdio_protocol_claimed

        for mode in ("--stdio", "--mcp"):
            for when, expected in (("handoff", 130), ("serving", 0)):
                with self.subTest(mode=mode, when=when):
                    counts = {"server": 0, "store": 0, "store_through_server": 0, "channel": 0}
                    holder: dict = {}

                    class _Server:
                        def close(self) -> None:
                            counts["server"] += 1
                            holder["in_server_close"] = True
                            try:
                                holder["store"].close()
                            finally:
                                holder["in_server_close"] = False

                        def run_stdio(self, stdout=None) -> int:
                            if when == "serving" and mode == "--stdio":
                                raise KeyboardInterrupt
                            raise AssertionError("stdio serve started")

                    def fake_load(*_args, **kwargs):
                        store = kwargs["artifact_store"]
                        original = store.close

                        def counting_close() -> None:
                            counts["store"] += 1
                            if holder.get("in_server_close"):
                                counts["store_through_server"] += 1
                            original()

                        store.close = counting_close
                        holder["store"] = store
                        return _Server()

                    def trace(frame, event, _arg):
                        if event != "line" or frame.f_code.co_name != "_serve_driver":
                            return trace
                        if frame.f_locals.get("server") is not None:
                            raise KeyboardInterrupt
                        return trace

                    def counting_release() -> None:
                        counts["channel"] += 1
                        release_stdio_protocol()

                    def mcp(*_args, **_kwargs):
                        if when == "serving" and mode == "--mcp":
                            raise KeyboardInterrupt
                        raise AssertionError("mcp serve started")

                    with tempfile.TemporaryDirectory() as directory:
                        if when == "handoff":
                            sys.settrace(trace)
                        try:
                            with patch("mhs.adapter.load", side_effect=fake_load), \
                                 patch("mhs.cli._serve_mcp", side_effect=mcp), \
                                 patch("mhs._server.stdio_channel.release_stdio_protocol", counting_release):
                                code = main(["serve", directory, mode, "--artifacts"])
                            self.assertEqual(code, expected)
                            self.assertEqual(
                                counts,
                                {"server": 1, "store": 1, "store_through_server": 1, "channel": 1},
                            )
                            self.assertTrue(holder["store"]._closed)
                            self.assertFalse(holder["store"]._root.exists())
                            self.assertFalse(stdio_protocol_claimed())
                        finally:
                            sys.settrace(None)
                            if stdio_protocol_claimed():
                                release_stdio_protocol()

    @unittest.skipUnless(os.name == "posix", "the case delivers a signal to a child process of its own")
    def test_a_stop_signal_during_the_close_does_not_interrupt_it(self) -> None:
        # A stdio client closes the pipe and then terminates the process, so SIGTERM arrives
        # while the server closes.  The close runs to its end, the exit status is the pending
        # one, and the handlers that were installed before are back afterwards.  The case runs
        # in a child: the signal is delivered there, with dispositions the child sets itself,
        # so the runner's handlers and mask neither decide the result nor change.  Ctrl-C is
        # not part of the change and is not tested.
        import json
        import subprocess

        for mode in ("--stdio", "--mcp"):
            for name in ("SIGTERM",):
                with self.subTest(mode=mode, signal=name):
                    done = subprocess.run(
                        [sys.executable, "-c", _STOP_DURING_CLOSE, mode, name],
                        env=_child_env(), capture_output=True, text=True, timeout=seconds(),
                    )
                    lines = [line for line in done.stderr.splitlines() if line.startswith("{")]
                    self.assertTrue(lines, f"exit {done.returncode}: {done.stderr[-400:]}")
                    self.assertEqual(json.loads(lines[-1]), {
                        "code": 0, "steps": ["close begins", "close ends"], "store_closed": True,
                        "store_gone": True, "channel_claimed": False, "handlers_restored": True,
                        "delivered": True,
                    })
                    self.assertEqual(done.returncode, 0, done.stderr[-400:])

    def test_a_store_close_that_raises_after_load_failure_releases_the_channel(self) -> None:
        from mhs.adapter import LoadError
        from mhs.artifacts import LocalArtifactStore
        from mhs._server.stdio_channel import release_stdio_protocol, stdio_protocol_claimed

        real = LocalArtifactStore
        for mode in ("--stdio", "--mcp"):
            with self.subTest(mode=mode):
                stores = []

                def tracking(*args, **kwargs):
                    store = real(*args, **kwargs)
                    original = store.close

                    def boom() -> None:
                        original()
                        raise RuntimeError("close failed")

                    store.close = boom
                    stores.append(store)
                    return store

                def fail_load(*_args, **_kwargs):
                    raise LoadError("no driver", reason="not_found")

                with tempfile.TemporaryDirectory() as directory:
                    try:
                        with patch("mhs.artifacts.LocalArtifactStore", side_effect=tracking), \
                             patch("mhs.adapter.load", side_effect=fail_load):
                            with self.assertRaises(RuntimeError) as caught:
                                main(["serve", directory, mode, "--artifacts"])
                        self.assertEqual(str(caught.exception), "close failed")
                        self.assertFalse(stdio_protocol_claimed())
                    finally:
                        if stdio_protocol_claimed():
                            release_stdio_protocol()
                self.assertEqual(len(stores), 1)
                self.assertTrue(stores[0]._closed)
                self.assertFalse(stores[0]._root.exists())

    def test_a_store_that_cannot_be_created_prints_no_path(self) -> None:
        secret = "/var/tmp/openmhs-artifacts-do-not-print"
        created: list[Path] = []

        def refuse(path, _mode):
            created.append(Path(path))
            error = OSError(13, "Permission denied")
            error.filename = secret
            raise error

        for mode in ("--stdio", "--mcp"):
            with self.subTest(mode=mode):
                created.clear()
                with tempfile.TemporaryDirectory() as directory:
                    out, err = io.StringIO(), io.StringIO()
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always", ResourceWarning)
                        with patch("mhs.artifacts.os.chmod", side_effect=refuse), \
                             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                            code = main(["serve", directory, mode, "--artifacts"])
                text = err.getvalue()
                self.assertEqual(code, 1, text)
                self.assertEqual(len(created), 1)
                self.assertTrue(created[0].name.startswith("openmhs-artifacts-"))
                self.assertFalse(created[0].exists())
                self.assertFalse(any("openmhs-artifacts" in str(item.message) for item in caught))
                self.assertEqual(
                    text,
                    "mhs serve: the driver cannot be served: the artifact store cannot be created\n",
                )
                self.assertNotIn(secret, text)
                self.assertNotIn("openmhs-artifacts", text)
                self.assertNotIn(directory, text)
                self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
