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

    def test_artifacts_dir_requires_the_flag_and_an_existing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "missing")
            present = Path(directory) / "store"
            present.mkdir()
            not_dir = Path(directory) / "file"
            not_dir.write_text("x", encoding="utf-8")
            cases = (
                (["serve", directory, "--stdio", "--artifacts-dir", str(present)],
                 "mhs: usage error: --artifacts-dir requires --artifacts\n"),
                (["serve", directory, "--mcp", "--artifacts-dir", missing],
                 "mhs: usage error: --artifacts-dir requires --artifacts\n"),
                (["serve", directory, "--stdio", "--artifacts", "--artifacts-dir", missing],
                 f"mhs: usage error: --artifacts-dir {missing!r} is not an existing directory\n"),
                (["serve", directory, "--mcp", "--artifacts", "--artifacts-dir", str(not_dir)],
                 f"mhs: usage error: --artifacts-dir {str(not_dir)!r} is not an existing directory\n"),
            )
            for argv, message in cases:
                with self.subTest(argv=argv):
                    out, err = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = main(argv)
                    self.assertEqual(code, 2, err.getvalue())
                    self.assertEqual(err.getvalue(), message)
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

    def test_artifacts_dir_is_the_store_parent(self) -> None:
        from mhs.artifacts import LocalArtifactStore

        real = LocalArtifactStore
        parents = []

        def tracking(*args, **kwargs):
            store = real(*args, **kwargs)
            parents.append(store._root.parent)
            store.close()
            return store

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "artifacts"
            parent.mkdir()
            with patch("mhs.artifacts.LocalArtifactStore", side_effect=tracking), \
                 patch("mhs.cli._claim_protocol", side_effect=RuntimeError("claim failed")):
                with self.assertRaises(RuntimeError):
                    main(["serve", directory, "--stdio", "--artifacts", "--artifacts-dir", str(parent)])
        self.assertEqual(parents, [parent])

    def test_a_store_that_cannot_be_created_prints_no_path(self) -> None:
        secret = "/var/tmp/openmhs-artifacts-do-not-print"

        def refuse(_path, _mode):
            error = OSError(13, "Permission denied")
            error.filename = secret
            raise error

        for mode in ("--stdio", "--mcp"):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as directory:
                    out, err = io.StringIO(), io.StringIO()
                    with patch("mhs.artifacts.os.chmod", side_effect=refuse), \
                         contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = main(["serve", directory, mode, "--artifacts"])
                text = err.getvalue()
                self.assertEqual(code, 1, text)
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
