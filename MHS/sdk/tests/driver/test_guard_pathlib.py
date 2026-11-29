"""The gate's process guard and pathlib on Python 3.10.

Python 3.10's ``pathlib`` binds ``io.open`` in a class body when it is imported. A process that applied the guard
first and imported ``pathlib`` afterwards (the simulator host's child process does) bound the guard's replacement,
a plain function, as a method: it received the accessor as its first argument and every ``Path.open()`` raised
``TypeError: open() argument 'mode' must be str, not PosixPath``. Found on 2026-11-28 by running a hosted
environment on its real simulator (robodesk on Python 3.10); the suite ran on newer interpreters, where pathlib has
no accessor, and on processes that had imported pathlib already.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"

PROBE = r"""
import importlib.util, sys
assert sys.dont_write_bytecode, "the probe must not write bytecode"
assert "pathlib" not in sys.modules, "this probe must apply the guard before pathlib is imported"
spec = importlib.util.spec_from_file_location("_guard_copy", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.disable_devices()
import pathlib
path = pathlib.Path(sys.argv[2]) / "probe.txt"
with path.open("w") as handle:
    handle.write("written")
print(path.read_text())
try:
    pathlib.Path("/dev/ttyUSB0").open("rb")     # a serial device: refused by the guard whether or not it exists
except PermissionError as exc:
    text = str(exc)
    if "device files are not opened while the acceptance gate runs" not in text:
        raise SystemExit("permission message missing: " + text)
    print("refused:", type(exc).__name__, text)
except BaseException as exc:
    raise SystemExit("expected PermissionError, got %s: %s" % (type(exc).__name__, exc))
else:
    raise SystemExit("device path was opened")
"""

# Imported before the guard, these three keep the opener they copied at import time.
CAPTURED = r"""
import bz2, sys, tarfile, tokenize, importlib.util
assert sys.dont_write_bytecode, "the probe must not write bytecode"
spec = importlib.util.spec_from_file_location("_guard_copy", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.disable_devices()
message = "device files are not opened while the acceptance gate runs"
dest = sys.argv[2] + "/note.txt"
with open(dest, "w", encoding="utf-8") as handle:
    handle.write("ok\n")
with tokenize.open(dest) as handle:
    if handle.read() != "ok\n":
        raise SystemExit("tokenize.open did not read the file")
packed = sys.argv[2] + "/note.bz2"
with bz2.open(packed, "wb") as handle:
    handle.write(b"ok\n")
with bz2.open(packed, "rb") as handle:
    if handle.read() != b"ok\n":
        raise SystemExit("bz2.open did not read the file")
archive = sys.argv[2] + "/note.tar"
with tarfile.open(archive, "w") as handle:
    handle.add(dest, arcname="note.txt")
with tarfile.open(archive, "r:") as handle:
    if handle.getnames() != ["note.txt"]:
        raise SystemExit("tarfile.open did not read the archive")
print("read tokenize bz2 tarfile")
device = "/dev/ttyUSB0"
for label, opener in (
        ("tokenize", lambda: tokenize.open(device)),
        ("bz2", lambda: bz2.open(device)),
        ("tarfile", lambda: tarfile.open(device, "r:")),
):
    try:
        opener()
    except PermissionError as exc:
        if message not in str(exc):
            raise SystemExit("permission message missing for %s: %s" % (label, exc))
        print("refused", label)
    except BaseException as exc:
        raise SystemExit("expected PermissionError from %s, got %s: %s" % (label, type(exc).__name__, exc))
    else:
        raise SystemExit(label + " opened a device path")
"""


def _probe(script, guard, tmp):
    # -B: -I ignores PYTHONDONTWRITEBYTECODE, so the flag is what keeps the source loader from writing a cache.
    # -S -I: no site and no user paths.
    return subprocess.run([sys.executable, "-B", "-S", "-I", "-c", script, str(guard), tmp],
                          capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"})


class GuardBeforePathlibTests(unittest.TestCase):
    def test_path_open_works_and_devices_stay_refused_when_the_guard_runs_before_pathlib_is_imported(self) -> None:
        guard = SRC / "mhs" / "driver" / "_repotests.py"
        with tempfile.TemporaryDirectory() as tmp:
            done = _probe(PROBE, guard, tmp)
        self.assertEqual(done.returncode, 0, done.stderr[-800:] + done.stdout[-800:])
        lines = done.stdout.split()
        self.assertEqual(lines[0], "written", done.stdout)
        self.assertIn("PermissionError", done.stdout)
        self.assertIn("device files are not opened while the acceptance gate runs", done.stdout)

    def test_preloaded_tokenize_bz2_and_tarfile_refuse_device_paths(self) -> None:
        guard = SRC / "mhs" / "driver" / "_repotests.py"
        with tempfile.TemporaryDirectory() as tmp:
            done = _probe(CAPTURED, guard, tmp)
        self.assertEqual(done.returncode, 0, done.stderr[-800:] + done.stdout[-800:])
        self.assertIn("read tokenize bz2 tarfile", done.stdout)
        for label in ("tokenize", "bz2", "tarfile"):
            self.assertIn("refused " + label, done.stdout)


if __name__ == "__main__":
    unittest.main()
