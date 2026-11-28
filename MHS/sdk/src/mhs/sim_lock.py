"""``sim.lock.json``: the record of a simulator package's passing gate on its real upstream (``--backend sim``).

The run itself happens outside CI (an isolated environment with the upstream installed at the pinned commit); this
module only reads the record and decides whether it still describes the package. A record is *fresh* when its
``fake_gate_digest`` equals ``RESULT.json`` ``gate.digest`` and its upstream commit equals the card's pin; any change
of the driver, the SDK result or the pin makes it stale, and the market then ignores it.

``environment`` may name how that run was started (``display``, ``writable_env``, ``source_on_path``, ``build_env``).
:func:`run_settings` returns those settings, and for a record written before the fields existed it reads the same
facts from ``notes``: notes that contain ``Xvfb`` (a virtual display), notes that start with ``the installed
environment was writable during the gate``, and notes that contain ``the source tree of the pinned commit is on
PYTHONPATH``. ``build_env`` was never written in notes, so only the field supplies it.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

SIM_LOCK_FILE = "sim.lock.json"
SIM_LOCK_SCHEMA = "sim-lock.schema.json"

__all__ = ["SIM_LOCK_FILE", "SIM_LOCK_SCHEMA", "market_sim", "read_sim_lock", "run_settings", "staleness"]

#: ``notes`` phrases of records written before ``environment`` carried run settings.
_NOTE_DISPLAY = "Xvfb"
_NOTE_WRITABLE = "the installed environment was writable during the gate"
_NOTE_SOURCE = "the source tree of the pinned commit is on PYTHONPATH"


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_sim_lock(package_dir: Path) -> dict[str, Any] | None:
    """The parsed record, or ``None`` when the package has none (or it is not a JSON object)."""
    document = _json(Path(package_dir) / SIM_LOCK_FILE)
    return document if isinstance(document, dict) else None


def staleness(package_dir: Path, lock: dict[str, Any] | None = None) -> list[str]:
    """Why the record no longer describes the package (empty: fresh). No record gives no reasons."""
    package_dir = Path(package_dir)
    lock = read_sim_lock(package_dir) if lock is None else lock
    if lock is None:
        return []
    reasons = []
    result = _json(package_dir / "RESULT.json") or {}
    digest = ((result.get("gate") or {}) if isinstance(result, dict) else {}).get("digest")
    if result.get("status") != "pass" if isinstance(result, dict) else True:
        reasons.append("RESULT.json does not say pass")
    if lock.get("fake_gate_digest") != digest:
        reasons.append(f"fake_gate_digest {lock.get('fake_gate_digest')} is not RESULT.json gate.digest {digest}")
    task = _json(package_dir / "task.json") or {}
    pin = ((task.get("upstream") or {}) if isinstance(task, dict) else {}).get("commit")
    recorded = (lock.get("upstream") or {}).get("commit") if isinstance(lock.get("upstream"), dict) else None
    if recorded != pin:
        reasons.append(f"upstream.commit {recorded} is not the card's pin {pin}")
    return reasons


def market_sim(package_dir: Path) -> dict[str, Any] | None:
    """The market's ``sim`` field for a fresh record, else ``None``."""
    lock = read_sim_lock(package_dir)
    if lock is None or staleness(package_dir, lock):
        return None
    gate = lock.get("gate") or {}
    environment = lock.get("environment") or {}
    if gate.get("evidence_state") != "contract_checked":
        return None
    return {"status": "contract_checked", "platform": environment.get("platform"),
            "python": environment.get("python"), "checked_at": lock.get("checked_at")}


def run_settings(lock: Mapping[str, Any]) -> dict[str, Any]:
    """How to start the recorded run: display, writable environment, source on ``PYTHONPATH``, build variables.

    A field that is present wins, including a false boolean. Otherwise the ``notes`` phrases of records written
    before the fields existed supply the first three. ``build_env`` has no notes form; an absent field is ``{}``.
    """
    environment = lock.get("environment") if isinstance(lock.get("environment"), Mapping) else {}
    notes = lock.get("notes") if isinstance(lock.get("notes"), str) else ""
    if "display" in environment:
        display = environment.get("display")
    else:
        display = "xvfb" if _NOTE_DISPLAY in notes else None
    if "writable_env" in environment:
        writable = bool(environment.get("writable_env"))
    else:
        writable = notes.startswith(_NOTE_WRITABLE)
    if "source_on_path" in environment:
        source = bool(environment.get("source_on_path"))
    else:
        source = _NOTE_SOURCE in notes
    raw = environment.get("build_env") if isinstance(environment.get("build_env"), Mapping) else {}
    build_env = {str(key): value for key, value in raw.items() if isinstance(value, str)}
    return {
        "display": display if display == "xvfb" else None,
        "writable_env": writable,
        "source_on_path": source,
        "build_env": build_env,
    }
