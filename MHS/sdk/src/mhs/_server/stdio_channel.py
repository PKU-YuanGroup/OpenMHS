"""Keep native writes off a stdio or MCP protocol channel.

JSON-RPC and MCP frames travel on file descriptor 1. A vendor library, and
the C code it calls, writes there too. Rebinding ``sys.stdout`` does not
catch ``write(1)``. :func:`claim_stdio_protocol` flushes Python's stdout,
duplicates descriptor 1 for the protocol writer, then points descriptor 1 at
descriptor 2 (``os.dup2(2, 1)``) and rebinds ``sys.stdout`` to that
descriptor, so later ``print`` and native writes reach stderr.

The returned stream is the only place frames are written. A second call
returns that same stream: descriptor 1 is already stderr, and duplicating it
again would make the protocol writer log to stderr. :func:`release_stdio_protocol`
restores descriptor 1 after the serve loop returns, so a process that claimed
in order to serve, then returned, keeps the stdout it had. Importing this
module does not change any descriptor.
"""

from __future__ import annotations

import io
import os
import sys
import threading
from typing import BinaryIO, TextIO

_lock = threading.Lock()
_claimed = False
_protocol: BinaryIO | None = None
_restore_fd: int | None = None
# The previous ``sys.stdout`` still names descriptor 1. Closing it (including
# by garbage collection) would close descriptor 1, which after the claim is
# the stderr duplicate. It is kept alive until release, and never closed here.
_previous_stdout: TextIO | None = None
_redirected_stdout: TextIO | None = None


def stdio_protocol_claimed() -> bool:
    """True when this process has an open protocol stream from :func:`claim_stdio_protocol`."""
    with _lock:
        return _claimed and _protocol is not None and not _protocol.closed


def claim_stdio_protocol() -> BinaryIO:
    """Point descriptor 1 at stderr and return the binary protocol stream.

    Idempotent: a second call returns the stream from the first call.
    """
    global _claimed, _protocol, _restore_fd, _previous_stdout, _redirected_stdout
    with _lock:
        if _claimed:
            if _protocol is None or _protocol.closed:
                raise RuntimeError("the stdio protocol channel was already released")
            return _protocol
        if sys.stdout is not None:
            try:
                sys.stdout.flush()
            except (OSError, ValueError):
                pass
        if sys.stderr is not None:
            try:
                sys.stderr.flush()
            except (OSError, ValueError):
                pass
        protocol_fd = os.dup(1)
        restore_fd = os.dup(1)
        try:
            # The protocol descriptor must not leak into a driver child.
            os.set_inheritable(protocol_fd, False)
            os.set_inheritable(restore_fd, False)
            os.dup2(2, 1)
            protocol: BinaryIO = io.BufferedWriter(io.FileIO(protocol_fd, "w", closefd=True))
            protocol_fd = -1
            redirected = io.TextIOWrapper(
                io.BufferedWriter(io.FileIO(1, "w", closefd=False)),
                encoding="utf-8",
                errors="backslashreplace",
                newline="\n",
                line_buffering=True,
            )
        except BaseException:
            if protocol_fd >= 0:
                os.close(protocol_fd)
            try:
                os.dup2(restore_fd, 1)
            except OSError:
                pass
            os.close(restore_fd)
            raise
        _previous_stdout = sys.stdout
        _redirected_stdout = redirected
        _protocol = protocol
        _restore_fd = restore_fd
        _claimed = True
        sys.stdout = redirected
        return protocol


def release_stdio_protocol() -> None:
    """Restore descriptor 1 and ``sys.stdout`` after :func:`claim_stdio_protocol`.

    A no-op when this process has not claimed. Buffered text is flushed while
    descriptor 1 still points at stderr, so it does not land on the protocol
    pipe. The caller's original stdout object is put back and left open.
    """
    global _claimed, _protocol, _restore_fd, _previous_stdout, _redirected_stdout
    with _lock:
        if not _claimed:
            return
        current = sys.stdout
        previous = _previous_stdout
        protocol = _protocol
        restore_fd = _restore_fd
        redirected = _redirected_stdout
        _claimed = False
        _protocol = None
        _restore_fd = None
        _previous_stdout = None
        _redirected_stdout = None
        for stream in (current, previous, redirected):
            flush = getattr(stream, "flush", None)
            if not callable(flush):
                continue
            try:
                flush()
            except (OSError, ValueError):
                pass
        if protocol is not None:
            try:
                protocol.flush()
            except (OSError, ValueError):
                pass
            try:
                protocol.close()
            except (OSError, ValueError):
                pass
        # Close the temporary wrapper before descriptor 1 is restored. Its
        # final flush then still targets stderr, and ``closefd=False`` leaves
        # the descriptor itself open for the restore.
        if redirected is not None and redirected is not previous:
            try:
                redirected.close()
            except (OSError, ValueError):
                pass
        try:
            if restore_fd is not None:
                try:
                    os.dup2(restore_fd, 1)
                finally:
                    os.close(restore_fd)
        finally:
            sys.stdout = previous
