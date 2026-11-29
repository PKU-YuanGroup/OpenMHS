"""Optional e-stop timing trace. Off unless ``MHS_ESTOP_TRACE`` is set.

The variable is read once, at import. When it is unset or empty, :data:`on` is
false and :func:`event` returns without formatting a record. When it is a
path, each event is appended to an in-memory buffer (a lock, then a list).
:func:`flush` writes ``<path>.<pid>`` and is registered with ``atexit`` only
when the trace is on. Timestamps are ``time.time_ns`` (``t_ns``, comparable
across processes) and ``time.monotonic_ns`` (``mono_ns``, for intervals inside
one process).
"""
from __future__ import annotations

import atexit
import json
import os
import threading
import time

_PATH = os.environ.get("MHS_ESTOP_TRACE") or ""
on = bool(_PATH)
run_id: int | None = None
_lock = threading.Lock()
_buffer: list[dict] = []
_flushed = False


def event(name: str, **fields: object) -> None:
    """Record one event. A no-op when the trace is off."""
    if not on:
        return
    record = {"e": name, "t_ns": time.time_ns(), "mono_ns": time.monotonic_ns()}
    if run_id is not None:
        record["run"] = run_id
    record.update(fields)
    with _lock:
        _buffer.append(record)


def flush() -> None:
    """Write buffered events. A no-op when the trace is off or the buffer is empty."""
    if not on:
        return
    with _lock:
        rows = list(_buffer)
        _buffer.clear()
    if not rows:
        return
    path = _PATH + "." + str(os.getpid())
    payload = "".join(json.dumps(row, separators=(",", ":"), default=str) + "\n" for row in rows)
    with open(path, "a", encoding="utf-8") as stream:
        stream.write(payload)


def _flush_at_exit() -> None:
    global _flushed
    if _flushed:
        return
    _flushed = True
    try:
        flush()
    except Exception:
        return


if on:
    atexit.register(_flush_at_exit)
