"""``sim.deployment.json``: the deployed fidelity of one ROS graph, without its endpoint.

The file is what a package ships. :func:`simulation_mapping` adds the endpoint the operator passed and drops
``provenance``, which is the citation record the loader does not accept inside ``fidelity``. The mapping is the
``simulation_deployment`` argument of :func:`mhs.adapter.load`. ROS 1 Noetic is out of scope (Python 3.8).
"""
from __future__ import annotations

import ipaddress
import json
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

SIM_DEPLOYMENT_FILE = "sim.deployment.json"
SIM_DEPLOYMENT_SCHEMA = "sim-deployment.schema.json"

__all__ = [
    "SIM_DEPLOYMENT_FILE",
    "SIM_DEPLOYMENT_SCHEMA",
    "DeploymentUsage",
    "coverage_problems",
    "host_is_loopback",
    "open_deployment",
    "require_pair",
    "simulation_mapping",
]

_FIDELITY_REQUIRED = (
    "engine", "fidelity_level", "determinism", "timestep_ms", "realtime_factor",
    "reset", "snapshot_restore", "gaps",
)
_FIDELITY_OPTIONAL = ("clock", "authority", "validation")
_BOUND_NAMES = ("consecutive", "min_span_ms", "max_gap_ms", "confirm_within_ms")
_CONFIRM_KEYS = ("thresholds", "history", *_BOUND_NAMES)


class DeploymentUsage(Exception):
    """The deployment file or the endpoint was used wrongly (a usage error)."""


def host_is_loopback(host: str) -> bool:
    """True for ``localhost``, ``ip6-localhost`` and any loopback address (``127.0.0.0/8``, ``::1``).

    ``0.0.0.0`` is not loopback.
    """
    name = host.strip().strip("[]").lower()
    if name in {"localhost", "ip6-localhost"}:
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def coverage_problems(document: Mapping[str, Any]) -> list[str]:
    """Citations that do not cover the fidelity members and the confirmation values the file sets.

    The schema requires a citation for each of the eight fidelity members. This check also requires one for every
    extra fidelity member, every threshold, every ROS 2 history and every client bound, and refuses a citation for
    a member the file does not set.
    """
    if not isinstance(document, Mapping):
        return ["sim.deployment.json is not an object"]
    problems: list[str] = []
    fidelity = document.get("fidelity")
    provenance = document.get("provenance")
    if not isinstance(fidelity, Mapping):
        problems.append("fidelity is not an object")
        fidelity = {}
    if not isinstance(provenance, Mapping):
        problems.append("provenance is not an object")
        return problems
    cited = provenance.get("fidelity")
    if not isinstance(cited, Mapping):
        problems.append("provenance.fidelity is not an object")
        cited = {}
    present = [key for key in (*_FIDELITY_REQUIRED, *_FIDELITY_OPTIONAL) if key in fidelity]
    for key in present:
        if key not in cited:
            problems.append(f"provenance.fidelity has no citation for {key}")
    for key in cited:
        if key not in fidelity:
            problems.append(f"provenance.fidelity cites {key}, which fidelity does not set")
    gaps = fidelity.get("gaps") if isinstance(fidelity, Mapping) else None
    if not isinstance(gaps, list) or not gaps or not all(isinstance(item, str) and item.strip() for item in gaps):
        problems.append("fidelity.gaps must be a non-empty list of strings")
    engine = fidelity.get("engine") if isinstance(fidelity, Mapping) else None
    if isinstance(fidelity, Mapping) and "engine" in fidelity and (not isinstance(engine, str) or not engine.strip()):
        problems.append("fidelity.engine must name the engine or model")
    if isinstance(fidelity, Mapping) and fidelity.get("fidelity_level") == "F3":
        validation = fidelity.get("validation")
        metrics = validation.get("metrics") if isinstance(validation, Mapping) else None
        named = ("against_device", "evidence_ref", "validated_at")
        if (not isinstance(validation, Mapping)
                or not all(isinstance(validation.get(key), str) and validation[key].strip() for key in named)
                or not isinstance(metrics, Mapping) or not metrics):
            problems.append("an F3 claim needs fidelity.validation with against_device, nonempty metrics, "
                            "evidence_ref and validated_at")
    confirmation = document.get("estop_confirmation")
    if confirmation is None:
        for name in ("thresholds", "history", "bounds"):
            if name in provenance:
                problems.append(f"provenance.{name} is set but estop_confirmation is absent")
        return problems
    if not isinstance(confirmation, Mapping):
        problems.append("estop_confirmation is not an object")
        return problems
    _cover_map(problems, "thresholds", confirmation.get("thresholds"), provenance.get("thresholds"), confirmation)
    _cover_map(problems, "history", confirmation.get("history"), provenance.get("history"), confirmation)
    bounds_present = [name for name in _BOUND_NAMES if name in confirmation]
    bound_cited = provenance.get("bounds")
    if bounds_present:
        if not isinstance(bound_cited, Mapping):
            problems.append("provenance.bounds is not an object")
            bound_cited = {}
        for name in bounds_present:
            if name not in bound_cited:
                problems.append(f"provenance.bounds has no citation for {name}")
        for name in bound_cited:
            if name not in bounds_present:
                problems.append(f"provenance.bounds cites {name}, which estop_confirmation does not set")
    elif "bounds" in provenance:
        problems.append("provenance.bounds is set but estop_confirmation sets no bound")
    return problems


def _cover_map(problems: list[str], name: str, values: Any, cited: Any, confirmation: Mapping[str, Any]) -> None:
    if name not in confirmation:
        if cited is not None:
            problems.append(f"provenance.{name} is set but estop_confirmation.{name} is absent")
        return
    if not isinstance(values, Mapping):
        problems.append(f"estop_confirmation.{name} is not an object")
        return
    if not isinstance(cited, Mapping):
        problems.append(f"provenance.{name} is not an object")
        return
    for key in values:
        if key not in cited:
            problems.append(f"provenance.{name} has no citation for {key}")
    for key in cited:
        if key not in values:
            problems.append(f"provenance.{name} cites {key}, which estop_confirmation.{name} does not set")


def _load_document(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise DeploymentUsage(f"{path} is not a file")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DeploymentUsage(f"{path} cannot be read: {exc}") from exc
    if not isinstance(document, dict):
        raise DeploymentUsage(f"{path} is not a JSON object")
    from .schema import default_store

    problems = default_store().validate(document, SIM_DEPLOYMENT_SCHEMA)
    problems.extend(coverage_problems(document))
    if problems:
        raise DeploymentUsage(f"{path} is invalid: {problems[0]}")
    return document


def simulation_mapping(document: Mapping[str, Any], endpoint: str) -> dict[str, Any]:
    """The loader's ``simulation_deployment``: endpoint, deployment id, fidelity, and confirmation when set."""
    mapping: dict[str, Any] = {
        "endpoint": endpoint,
        "deployment_id": document["deployment_id"],
        "fidelity": json.loads(json.dumps(document["fidelity"])),
    }
    if "estop_confirmation" in document:
        mapping["estop_confirmation"] = json.loads(json.dumps(document["estop_confirmation"]))
    return mapping


def _endpoint_host(endpoint: str) -> str:
    from .bridge.ros_transport import WebSocketTransport

    try:
        WebSocketTransport(endpoint)
    except (TypeError, ValueError) as exc:
        raise DeploymentUsage(f"simulation endpoint is refused: {exc}") from exc
    host = urlsplit(endpoint).hostname
    if not host:
        raise DeploymentUsage(f"simulation endpoint {endpoint!r} has no host")
    return host


def open_deployment(package_dir: str | Any | None, endpoint: str | None, *, backend: str | None,
                    allow_remote: bool, remote_option: bool = True) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """``(loader mapping, deployment document)`` for ``<package>/sim.deployment.json``.

    Both are ``None`` when the endpoint option is omitted. An empty endpoint, ``--allow-remote-sim`` without an
    endpoint, a backend other than ``sim``, a missing or invalid file, and a non-loopback host are
    :class:`DeploymentUsage`. An empty string is not the same as omitting the option. ``remote_option`` is false
    on the acceptance gate, which has no ``--allow-remote-sim`` and says so.
    """
    if endpoint is None:
        if allow_remote:
            raise DeploymentUsage("--allow-remote-sim needs --simulation-endpoint")
        return None, None
    if endpoint == "":
        raise DeploymentUsage("--simulation-endpoint must be non-empty")
    if backend != "sim":
        raise DeploymentUsage("a simulation deployment is only used with --backend sim")
    if package_dir is None or str(package_dir) == "":
        raise DeploymentUsage("a simulation endpoint needs the package directory that ships sim.deployment.json")
    document = _load_document(Path(package_dir).expanduser() / SIM_DEPLOYMENT_FILE)
    host = _endpoint_host(endpoint)
    if not host_is_loopback(host) and not allow_remote:
        if remote_option:
            raise DeploymentUsage(
                f"simulation endpoint host {host!r} is not loopback; pass --allow-remote-sim to use it"
            )
        raise DeploymentUsage(
            f"simulation endpoint host {host!r} is not loopback; the acceptance gate is loopback-only"
        )
    return simulation_mapping(document, endpoint), document


def require_pair(package_dir: str | Any | None, endpoint: str | None, *, backend: str | None,
                 allow_remote: bool, remote_option: bool = True) -> dict[str, Any] | None:
    """The loader mapping for the package's ``sim.deployment.json``, or ``None`` when no endpoint was passed."""
    mapping, _document = open_deployment(
        package_dir, endpoint, backend=backend, allow_remote=allow_remote, remote_option=remote_option,
    )
    return mapping
