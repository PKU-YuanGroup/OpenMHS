"""``mhs serve --stdio --artifacts`` for a camera package, and the refusals around it.

The child is the recorded video-streamer driver on its fake backend. No ROS graph,
video file or camera is contacted. Artifact bytes stay in the child: this module
never reads them back.
"""
import contextlib
import io
import os
import sys
import unittest
from pathlib import Path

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
        for argv in cases:
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main(argv)
                self.assertEqual(code, 2, err.getvalue())
                self.assertEqual(err.getvalue(), _USAGE + "\n")
                self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
