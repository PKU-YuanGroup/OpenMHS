"""``sim.lock.json``: the record of a simulator package's passing gate on its real upstream (``--backend sim``).

The run itself happens outside CI (an isolated environment with the upstream installed at the pinned commit); this
module only reads the record and decides whether it still describes the package. A record is *fresh* when its
``fake_gate_digest`` equals ``RESULT.json`` ``gate.digest`` and its upstream commit equals the card's pin; any change
of the driver, the SDK result or the pin makes it stale, and the market then ignores it.

``environment`` may name how that run was started (``display``, ``writable_env``, ``source_on_path``, ``build_env``)
and, when the upstream needs more than pip, what the build fetches on the host (``graphics``, ``lfs``, ``assets``,
``asset_mount``, ``run_env``). :func:`run_settings` returns every one of those, which is what the planner needs.
For a record written before the run-setting fields existed it reads the same three facts from ``notes``: notes that
contain ``Xvfb`` (a virtual display), notes that start with ``the installed environment was writable during the
gate``, and notes that contain ``the source tree of the pinned commit is on PYTHONPATH``. ``build_env`` and the
fetch fields were never written in notes, so only the field supplies them.

:func:`check_record` states the rules the schema does not say as a sentence, including a ``graphics: vulkan`` record
whose ``base_image`` is Debian bookworm. The schema rejects that record too; the check is what a person reads.
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

SIM_LOCK_FILE = "sim.lock.json"
SIM_LOCK_SCHEMA = "sim-lock.schema.json"

__all__ = [
    "SIM_LOCK_FILE",
    "SIM_LOCK_SCHEMA",
    "ROS_DISTROS",
    "check_record",
    "container_asset_mount",
    "deployment_file_digest",
    "expand_ros_word",
    "market_sim",
    "read_sim_lock",
    "run_settings",
    "staleness",
]

#: ``notes`` phrases of records written before ``environment`` carried run settings.
_NOTE_DISPLAY = "Xvfb"
_NOTE_WRITABLE = "the installed environment was writable during the gate"
_NOTE_SOURCE = "the source tree of the pinned commit is on PYTHONPATH"

#: A run variable may not be, or start with, any of these. ``PYTHON`` covers ``PYTHONPATH`` and ``PYTHONHOME``.
#: Exact exceptions are ``LD_LIBRARY_PATH`` (:data:`_LIBRARY_PATH`) and the two EGL variables.
_RUN_ENV_FORBIDDEN = (
    "PATH", "HOME", "PYTHON", "LD_", "DYLD_", "MHS_", "DOCKER_", "UV_", "PIP_",
    "MUJOCO_GL", "PYOPENGL_PLATFORM", "SDL_", "XDG_RUNTIME_DIR", "VK_", "DISPLAY",
)
_RUN_ENV_NAME = re.compile(
    r"^(?!PATH)(?!HOME)(?!PYTHON)(?!LD_(?!LIBRARY_PATH$))(?!DYLD_)(?!MHS_)(?!DOCKER_)(?!UV_)(?!PIP_)"
    r"(?!MUJOCO_GL)(?!PYOPENGL_PLATFORM)(?!SDL_)(?!XDG_RUNTIME_DIR)(?!VK_)(?!DISPLAY)"
    r"[A-Z][A-Z0-9_]{1,63}$"
)
_RUN_ENV_EGL_NAMES = ("MUJOCO_GL", "PYOPENGL_PLATFORM")
#: ``LD_LIBRARY_PATH`` names where an upstream's own native libraries are (a simulator binary that came as an asset,
#: a library its package builds into itself): one to eight absolute directories under ``/assets`` or ``/env``,
#: separated by ``:``. Never a system directory, a relative path, an empty entry (the current directory) or a
#: ``.`` or ``..`` component. Matched with ``fullmatch``, so a final line feed is refused as well.
_LIBRARY_PATH = re.compile(
    r"^(?:/assets|/env)(?:/(?!\.{1,2}(?:[/:]|$))[A-Za-z0-9._+-]+)*"
    r"(?::(?:/assets|/env)(?:/(?!\.{1,2}(?:[/:]|$))[A-Za-z0-9._+-]+)*){0,7}$"
)
#: Printable ASCII, spaces allowed, ``$`` and backtick excluded. No tab, newline or other whitespace.
_RUN_ENV_VALUE = re.compile(r"^[ -#%-_a-~]{0,256}$")
_SOURCE_ON_PATH = re.compile(
    r"(?!(?:[A-Za-z0-9._-]+/)*\.{1,2}(?:/|$))[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*"
)
_ASSET_PATH = re.compile(
    r"^(?!\.{1,2}$)(?!\.{1,2}/)(?!.*/\.{1,2}(?:/|$))[A-Za-z0-9._+-]+(?:/[A-Za-z0-9._+-]+)*$"
)
_MOUNT_PART = r"(?:[A-Za-z0-9][A-Za-z0-9._+-]*|\.[A-Za-z0-9][A-Za-z0-9._+-]*)"
_ASSET_MOUNT = re.compile(rf"^/assets(?:/{_MOUNT_PART})*$|^~/{_MOUNT_PART}(?:/{_MOUNT_PART})*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_PYTHON = re.compile(r"^3\.[0-9]+(?:\.[0-9]+)?$")
#: Debian package names. The same rule as ``mhs.simenv``'s apt check.
_APT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
#: Humble is Python 3.10 and Jazzy is Python 3.12. ROS 1 Noetic (Python 3.8) is out of scope.
ROS_DISTROS: dict[str, dict[str, str]] = {
    "humble": {"base_image": "ros:humble-ros-base", "python": "3.10"},
    "jazzy": {"base_image": "ros:jazzy-ros-base", "python": "3.12"},
}
_ROS_KEYS = ("distro", "packages", "processes", "rosbridge", "ready")
_COLCON_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_TOPIC_NAME = re.compile(r"^/(?:[A-Za-z_][A-Za-z0-9_]*)(?:/[A-Za-z_][A-Za-z0-9_]*)*$")
_REL_PATH = re.compile(r"^[A-Za-z0-9._+-]+(?:/[A-Za-z0-9._+-]+)*$")
_ARG_MAX = 512
#: ``pip install`` options shared by the record checker and the install scripts.
_PIP_OPTIONS_WITH_VALUE = {"-r", "--requirement", "-e", "--editable", "-c", "--constraint"}
_PIP_FLAGS = {"--no-build-isolation", "--no-deps", "--pre", "--no-binary", "--only-binary"}
_PIP_FLAGS_WITH_VALUE = {"--no-binary", "--only-binary"}
_DISTRIBUTION_NAME = r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?"
_HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_PINNED_GIT_REQUIREMENT = re.compile(
    rf"{_DISTRIBUTION_NAME}(?:\[{_DISTRIBUTION_NAME}(?:,{_DISTRIBUTION_NAME})*\])?"
    rf" @ git\+https://{_HOST_LABEL}(?:\.{_HOST_LABEL})*"
    r"/(?!\.{1,2}/)[A-Za-z0-9._-]+/(?!\.{1,2}@)[A-Za-z0-9._-]+@[0-9a-f]{40}"
)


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
    recorded_deployment = lock.get("deployment_digest")
    environment = lock.get("environment") if isinstance(lock.get("environment"), dict) else {}
    ros = isinstance(environment, dict) and "ros" in environment
    if ros and not isinstance(recorded_deployment, str):
        reasons.append("a ROS record has no deployment_digest")
    elif isinstance(recorded_deployment, str):
        current = deployment_file_digest(package_dir)
        if current != recorded_deployment:
            reasons.append("sim.deployment.json changed since this record; the environment is stale")
    return reasons


def deployment_file_digest(package_dir: Path) -> str | None:
    """``sha256:`` of ``sim.deployment.json`` bytes, or ``None`` when the package has no such file.

    ``is_file`` follows a symlink, so the digest is the file the gate would read. A missing path, including a
    dangling symlink, is ``None``.
    """
    path = Path(package_dir) / "sim.deployment.json"
    try:
        if not path.is_file():
            return None
        data = path.read_bytes()
    except OSError:
        return None
    return "sha256:" + hashlib.sha256(data).hexdigest()


def market_sim(package_dir: Path) -> dict[str, Any] | None:
    """The market's ``sim`` field for a fresh record, else ``None``."""
    lock = read_sim_lock(package_dir)
    if lock is None or staleness(package_dir, lock):
        return None
    gate = lock.get("gate") or {}
    environment = _environment(lock)
    if gate.get("evidence_state") != "contract_checked":
        return None
    sim = {"status": "contract_checked", "platform": environment.get("platform"),
           "python": environment.get("python"), "checked_at": lock.get("checked_at")}
    resources = environment.get("resources")
    if "resources" in environment and not _check_resources(resources):
        sim["resources"] = {"memory_mb": int(resources["memory_mb"])}
    return sim


def _environment(lock: Mapping[str, Any]) -> Mapping[str, Any]:
    environment = lock.get("environment")
    return environment if isinstance(environment, Mapping) else {}


def _upstream(lock: Mapping[str, Any]) -> Mapping[str, Any]:
    upstream = lock.get("upstream")
    return upstream if isinstance(upstream, Mapping) else {}


def _python_minor(value: Any) -> str | None:
    if not isinstance(value, str) or not _PYTHON.fullmatch(value):
        return None
    major, minor, *_rest = value.split(".")
    return f"{major}.{minor}"


def _https_url(value: Any) -> bool:
    """An ``https`` URL with a host and no whitespace. Userinfo is refused: the build would send it."""
    if not isinstance(value, str) or not value or any(ord(char) < 33 or ord(char) > 126 for char in value):
        return False
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    return True


def _positive_int(value: Any) -> bool:
    return type(value) is int and value >= 1


def container_asset_mount(value: str | None) -> str:
    """The asset root's path inside the gate and serve containers.

    The default is ``/assets``. A declared path ``~/rest`` is ``/tmp/rest`` because those containers run with
    ``HOME=/tmp``. ``~/.cache/foo`` is therefore ``/tmp/.cache/foo``.
    """
    if not value:
        return "/assets"
    if value.startswith("~/"):
        rest = value[2:].lstrip("/")
        return "/tmp/" + rest if rest else "/tmp"
    return value


#: ``environment.checkout_name``: one directory name, never a path.
_CHECKOUT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def run_settings(lock: Mapping[str, Any]) -> dict[str, Any]:
    """Everything the planner needs to start the recorded run.

    The four run settings (display, writable environment, source on ``PYTHONPATH``, build variables) and the
    fetch settings (``graphics``, ``lfs``, ``assets``, ``asset_mount``, ``run_env``, and ``upstream.repo_url``).
    A field that is present wins, including a false boolean. Otherwise the ``notes`` phrases of records written
    before the fields existed supply the first three. ``build_env`` and the fetch fields have no notes form.
    ``checkout_name`` is the name the tree uses for its own checkout, or ``None``.
    An absent fetch field is ``None`` (``graphics``, ``lfs``, ``asset_mount``, ``repo_url``) or an empty
    collection (``assets``, ``run_env``, ``build_env``). This does not decide validity; :func:`check_record` does.
    """
    environment = _environment(lock)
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
        source = environment["source_on_path"]
    else:
        source = _NOTE_SOURCE in notes
    raw_build = environment.get("build_env") if isinstance(environment.get("build_env"), Mapping) else {}
    build_env = {str(key): value for key, value in raw_build.items() if isinstance(value, str)}
    graphics = environment.get("graphics") if "graphics" in environment else None
    lfs = _lfs_settings(environment)
    assets = _asset_settings(environment)
    asset_mount = environment.get("asset_mount") if isinstance(environment.get("asset_mount"), str) else None
    if "asset_mount" not in environment:
        asset_mount = None
    run_env = _run_env_settings(environment)
    repo = _upstream(lock).get("repo_url")
    checkout = environment.get("checkout_name")
    return {
        "display": display if display == "xvfb" else None,
        "writable_env": writable,
        "source_on_path": source,
        "build_env": build_env,
        "graphics": graphics if graphics == "vulkan" else None,
        "lfs": lfs,
        "assets": assets,
        "asset_mount": asset_mount,
        "run_env": run_env,
        "repo_url": repo if isinstance(repo, str) else None,
        "checkout_name": checkout if isinstance(checkout, str) and _CHECKOUT_NAME.match(checkout) else None,
    }


def _lfs_settings(environment: Mapping[str, Any]) -> dict[str, int] | None:
    if "lfs" not in environment:
        return None
    raw = environment.get("lfs")
    if not isinstance(raw, Mapping):
        return None
    objects, nbytes = raw.get("objects"), raw.get("bytes")
    if _positive_int(objects) and _positive_int(nbytes):
        return {"objects": objects, "bytes": nbytes}
    return None


def _asset_settings(environment: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw = environment.get("assets")
    if not isinstance(raw, list):
        return []
    items = []
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        kept = {
            "url": item.get("url"),
            "sha256": item.get("sha256"),
            "bytes": item.get("bytes"),
            "path": item.get("path"),
        }
        if "unpack" in item:
            kept["unpack"] = item.get("unpack")
        items.append(kept)
    return items


def _run_env_settings(environment: Mapping[str, Any]) -> dict[str, str]:
    raw = environment.get("run_env") if isinstance(environment.get("run_env"), Mapping) else {}
    return {str(key): value for key, value in raw.items() if isinstance(key, str) and isinstance(value, str)}


def check_record(lock: Mapping[str, Any]) -> list[str]:
    """Why the recorded environment cannot be built, as sentences. Empty means it can.

    The schema rejects the same records. This check is what ``mhs sim`` prints, and it is the place that says a
    ``graphics: vulkan`` record on a bookworm ``base_image`` is invalid. It also rejects an asset ``path`` that
    escapes, a URL that is not ``https``, a duplicated path, and a ``run_env`` name or value the schema forbids.
    """
    if not isinstance(lock, Mapping):
        return ["sim.lock.json is not an object"]
    environment = lock.get("environment")
    if not isinstance(environment, Mapping):
        return ["sim.lock.json environment is not an object"]
    problems: list[str] = []
    source = environment.get("source_on_path", False)
    if not isinstance(source, bool) and (
        not isinstance(source, str) or len(source) > 255 or not _SOURCE_ON_PATH.fullmatch(source)
    ):
        problems.append(
            "environment.source_on_path must be a boolean or a relative POSIX directory of at most 255 characters "
            "(use only ASCII letters, digits, '_', '-' and '.' in segments, with no empty, '.' or '..' segments)"
        )
    _check_graphics(environment, problems)
    _check_lfs(environment, _upstream(lock), problems)
    _check_assets(environment, problems)
    _check_run_env(environment, problems)
    if "resources" in environment:
        problems.extend(_check_resources(environment["resources"]))
    if "ros" in environment:
        # Non-ROS records enforce the pip rules when the install script is planned.
        # The ROS schema additionally rejects all URLs in install commands.
        _check_install(environment, problems)
        _check_ros(environment, problems)
        if all(name in lock for name in ("gate", "fake_gate_digest", "checked_at")):
            digest = lock.get("deployment_digest")
            if not isinstance(digest, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None:
                problems.append(
                    "a completed ROS record needs deployment_digest (sha256 of the sim.deployment.json the gate ran)"
                )
    return problems


def _check_resources(resources: Any) -> list[str]:
    if not isinstance(resources, Mapping):
        return ["environment.resources is not an object"]
    for key in resources:
        if key != "memory_mb":
            return [f"environment.resources has an unknown member {key!r}"]
    memory = resources.get("memory_mb")
    # JSON Schema also treats a number with a zero fractional part as an integer.
    integer = type(memory) is int or (isinstance(memory, float) and memory.is_integer())
    if not integer or not 512 <= memory <= 65536:
        return ["environment.resources.memory_mb must be an integer from 512 to 65536"]
    return []


def _check_graphics(environment: Mapping[str, Any], problems: list[str]) -> None:
    if "graphics" not in environment:
        return
    graphics = environment.get("graphics")
    if graphics != "vulkan":
        problems.append(f"environment.graphics {graphics!r} is invalid; the only value is vulkan")
        return
    minor = _python_minor(environment.get("python"))
    expected = f"python:{minor}-slim-trixie" if minor else "python:<minor>-slim-trixie"
    base = environment.get("base_image")
    if base == expected:
        return
    if isinstance(base, str) and "bookworm" in base:
        problems.append(
            f"environment.graphics is vulkan and base_image {base} is Debian bookworm, which is invalid; "
            f"a vulkan record's base_image must be {expected}"
        )
    else:
        problems.append(
            f"environment.graphics is vulkan, so base_image must be {expected} (got {base!r})"
        )


def _check_lfs(environment: Mapping[str, Any], upstream: Mapping[str, Any], problems: list[str]) -> None:
    if "lfs" not in environment:
        return
    raw = environment.get("lfs")
    if not isinstance(raw, Mapping):
        problems.append("environment.lfs is not an object of objects and bytes")
        return
    extra = sorted(key for key in raw if key not in ("objects", "bytes"))
    if extra:
        problems.append(f"environment.lfs has an unknown member {extra[0]!r}")
    for key in ("objects", "bytes"):
        if not _positive_int(raw.get(key)):
            problems.append(f"environment.lfs.{key} must be an integer of at least 1")
    repo = upstream.get("repo_url")
    if "repo_url" not in upstream or not _https_url(repo):
        problems.append(
            "environment.lfs needs upstream.repo_url to be an https URL with a host and no userinfo "
            f"(got {repo!r})"
        )


def _check_assets(environment: Mapping[str, Any], problems: list[str]) -> None:
    has_mount = "asset_mount" in environment
    has_assets = "assets" in environment
    if has_mount and not has_assets:
        problems.append("environment.asset_mount is only allowed together with environment.assets")
    if has_mount:
        mount = environment.get("asset_mount")
        if not isinstance(mount, str) or not _ASSET_MOUNT.fullmatch(mount) or ".." in mount.split("/"):
            problems.append(
                f"environment.asset_mount {mount!r} must be /assets or a path under it, or a path that starts with ~/"
            )
    if not has_assets:
        return
    raw = environment.get("assets")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 64:
        problems.append("environment.assets must be an array of 1 to 64 items")
        return
    seen: dict[str, int] = {}
    for index, item in enumerate(raw):
        where = f"environment.assets[{index}]"
        if not isinstance(item, Mapping):
            problems.append(f"{where} is not an object")
            continue
        url = item.get("url")
        if not _https_url(url):
            problems.append(f"{where} url {url!r} is not https")
        digest = item.get("sha256")
        if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
            problems.append(f"{where} sha256 must be 64 lower-case hex characters")
        if not _positive_int(item.get("bytes")):
            problems.append(f"{where} bytes must be an integer of at least 1")
        path = item.get("path")
        if not isinstance(path, str) or not _ASSET_PATH.fullmatch(path):
            problems.append(
                f"{where} path {path!r} must be relative, with no leading slash and no '..' component"
            )
        elif path in seen:
            problems.append(f"{where} path {path!r} duplicates environment.assets[{seen[path]}]")
        else:
            seen[path] = index
        if "unpack" in item and item.get("unpack") not in ("zip", "tar"):
            problems.append(f"{where} unpack {item.get('unpack')!r} must be zip or tar")
        unknown = sorted(key for key in item if key not in ("url", "sha256", "bytes", "path", "unpack"))
        if unknown:
            problems.append(f"{where} has an unknown member {unknown[0]!r}")
    paths = list(seen)
    for path in paths:
        for other in paths:
            if other != path and other.startswith(path + "/"):
                problems.append(f"environment.assets path {path!r} overlaps {other!r}")
                break


def _check_run_env(environment: Mapping[str, Any], problems: list[str]) -> None:
    if "run_env" not in environment:
        return
    raw = environment.get("run_env")
    if not isinstance(raw, Mapping):
        problems.append("environment.run_env is not an object")
        return
    if len(raw) > 16:
        problems.append(f"environment.run_env has {len(raw)} variables; the maximum is 16")
    for key, value in raw.items():
        if key in _RUN_ENV_EGL_NAMES:
            if not isinstance(value, str) or value != "egl":
                problems.append(f"environment.run_env {key} must be 'egl'")
            continue
        if not isinstance(key, str) or not _RUN_ENV_NAME.fullmatch(key):
            why = _run_env_name_why(key)
            problems.append(f"environment.run_env name {key!r} is not allowed ({why})")
        if not isinstance(value, str) or not _RUN_ENV_VALUE.fullmatch(value):
            problems.append(
                f"environment.run_env {key} must be at most 256 printable ASCII characters, "
                "with no '$', backtick or whitespace other than a space"
            )
        elif key == "LD_LIBRARY_PATH" and not _LIBRARY_PATH.fullmatch(value):
            problems.append(
                "environment.run_env LD_LIBRARY_PATH must be one to eight absolute directories under /assets or "
                "/env, separated by ':' (no system directory, no relative or empty entry, no '.' or '..' component)"
            )


def expand_ros_word(word: str) -> str:
    """The container path of one process argument.

    ``{src}/relative`` becomes ``/src/relative`` and ``{ws}/relative`` becomes ``/env/ws/relative``. Any other
    brace, or a path that leaves that root, is refused. The entry script execs the argv literally, so a word
    the shell would parse (``if``, ``FOO=bar``, ``a;b``, a space) is a legal argument. A NUL byte is not an
    OS argument, and a word longer than 512 characters is refused, the same bounds as the schema.
    """
    if not isinstance(word, str) or not word:
        raise ValueError("a process argument is empty")
    if "\x00" in word:
        raise ValueError(f"process argument contains a NUL byte, which cannot be an OS argument")
    if len(word) > _ARG_MAX:
        raise ValueError(f"process argument is longer than {_ARG_MAX} characters")
    expanded = word
    if word.startswith("{src}/") or word.startswith("{ws}/"):
        prefix, rest = ("/src/", word[len("{src}/"):]) if word.startswith("{src}/") else ("/env/ws/", word[len("{ws}/"):])
        parts = rest.split("/")
        if not _REL_PATH.fullmatch(rest) or any(part in (".", "..") for part in parts):
            raise ValueError(
                f"process argument {word!r} is not a relative path under {{src}} or {{ws}}"
            )
        expanded = prefix + rest
    elif "{" in word or "}" in word:
        raise ValueError(
            f"process argument {word!r} uses a substitution other than a {{src}}/ or {{ws}}/ prefix"
        )
    return expanded


def _pip_arg_problem(words: list[str]) -> str | None:
    """Why ``words`` (the arguments after ``pip install``) cannot be run, or ``None``."""
    expect_value = False
    for word in words:
        if expect_value:
            expect_value = False
        elif word.startswith("-"):
            name = word.split("=", 1)[0]
            if name in _PIP_OPTIONS_WITH_VALUE or name in _PIP_FLAGS_WITH_VALUE:
                expect_value = "=" not in word
            elif name not in _PIP_FLAGS:
                return f"pip option {name} is not allowed"
            if "=" not in word:
                continue
            word = word.split("=", 1)[1]
        elif _PINNED_GIT_REQUIREMENT.fullmatch(word):
            continue
        if "://" in word or word.startswith(("git+", "/", "~")) or ".." in Path(word).parts:
            return "a URL, an absolute path or a path outside the source tree"
    if expect_value:
        return "an option without its value"
    return None


def _check_install(environment: Mapping[str, Any], problems: list[str]) -> None:
    """The same pip-only rule :func:`mhs.simenv.install_script` enforces before it runs a command."""
    if "install" not in environment:
        return
    commands = environment.get("install")
    if not isinstance(commands, list):
        problems.append("environment.install is not a list of commands")
        return
    for index, command in enumerate(commands):
        where = f"environment.install[{index}]"
        if not isinstance(command, str) or not command.strip():
            problems.append(f"{where} is empty")
            continue
        try:
            words = shlex.split(command)
        except ValueError as exc:
            problems.append(f"{where} cannot be parsed: {command!r} ({exc})")
            continue
        if len(words) < 3 or words[0] != "pip" or words[1] != "install":
            problems.append(f"{where} is refused (only `pip install ...` is run): {command!r}")
            continue
        why = _pip_arg_problem(words[2:])
        if why is not None:
            problems.append(f"{where} is refused ({why}): {command!r}")


def _check_ros(environment: Mapping[str, Any], problems: list[str]) -> None:
    """Sentences for ``environment.ros``. The schema rejects the same records; this is what ``mhs sim`` prints.

    ROS 1 Noetic is not a ``distro`` value: its interpreter is Python 3.8, which the gate does not run.
    """
    if "ros" not in environment:
        return
    raw = environment.get("ros")
    if not isinstance(raw, Mapping):
        problems.append("environment.ros is not an object")
        return
    extra = sorted(key for key in raw if key not in _ROS_KEYS)
    if extra:
        problems.append(f"environment.ros has an unknown member {extra[0]!r}")
    if "graphics" in environment:
        problems.append("environment.ros cannot be combined with environment.graphics")
    if "display" in environment:
        problems.append("environment.ros cannot be combined with environment.display")
    distro = raw.get("distro")
    known = ROS_DISTROS.get(distro) if isinstance(distro, str) else None
    if known is None:
        problems.append(
            f"environment.ros.distro {distro!r} is not humble or jazzy "
            "(ROS 1 Noetic is out of scope: its interpreter is Python 3.8)"
        )
    else:
        if environment.get("base_image") != known["base_image"]:
            problems.append(
                f"environment.ros.distro is {distro}, so base_image must be {known['base_image']} "
                f"(got {environment.get('base_image')!r})"
            )
        python = environment.get("python")
        minor = known["python"]
        if not isinstance(python, str) or re.fullmatch(re.escape(minor) + r"(?:\.[0-9]+)?", python) is None:
            problems.append(
                f"environment.ros.distro is {distro}, so python must be {minor} (got {python!r})"
            )
    packages = raw.get("packages")
    if not isinstance(packages, list) or not 1 <= len(packages) <= 32:
        problems.append("environment.ros.packages must be an array of 1 to 32 colcon package names")
    else:
        for index, name in enumerate(packages):
            if not isinstance(name, str) or not _COLCON_NAME.fullmatch(name):
                problems.append(
                    f"environment.ros.packages[{index}] {name!r} is not a colcon package name"
                )
    processes = raw.get("processes")
    if not isinstance(processes, list) or not 1 <= len(processes) <= 8:
        problems.append("environment.ros.processes must be an array of 1 to 8 commands")
    else:
        for index, argv in enumerate(processes):
            where = f"environment.ros.processes[{index}]"
            if not isinstance(argv, list) or not 1 <= len(argv) <= 32:
                problems.append(f"{where} must be an argv list of 1 to 32 strings")
                continue
            for word in argv:
                try:
                    expand_ros_word(word)
                except ValueError as exc:
                    problems.append(f"{where}: {exc}")
    bridge = raw.get("rosbridge")
    if not isinstance(bridge, Mapping) or set(bridge) - {"port"}:
        problems.append("environment.ros.rosbridge must be an object with port")
    else:
        port = bridge.get("port")
        if type(port) is not int or not 1 <= port <= 65535:
            problems.append("environment.ros.rosbridge.port must be an integer from 1 to 65535")
    ready = raw.get("ready")
    if not isinstance(ready, Mapping) or set(ready) - {"topics", "timeout_s"}:
        problems.append("environment.ros.ready must be an object with topics and timeout_s")
    else:
        topics = ready.get("topics")
        if not isinstance(topics, list) or not 1 <= len(topics) <= 32:
            problems.append("environment.ros.ready.topics must be an array of 1 to 32 topic names")
        else:
            for index, topic in enumerate(topics):
                if not isinstance(topic, str) or not _TOPIC_NAME.fullmatch(topic):
                    problems.append(
                        f"environment.ros.ready.topics[{index}] {topic!r} is not an absolute topic name"
                    )
        timeout = ready.get("timeout_s")
        if type(timeout) is not int or not 1 <= timeout <= 300:
            problems.append("environment.ros.ready.timeout_s must be an integer from 1 to 300")
    packages_os = environment.get("system_packages")
    if packages_os is None:
        return
    if not isinstance(packages_os, list):
        problems.append("environment.system_packages is not a list of apt package names")
        return
    for index, name in enumerate(packages_os):
        if not isinstance(name, str) or not _APT_NAME.fullmatch(name):
            problems.append(
                f"environment.system_packages[{index}] {name!r} is not an apt package name"
            )


def _run_env_name_why(key: Any) -> str:
    if not isinstance(key, str):
        return "a name is a string"
    for prefix in _RUN_ENV_FORBIDDEN:
        if key == prefix or key.startswith(prefix):
            return f"it is or starts with {prefix}"
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,63}", key):
        return "a name matches ^[A-Z][A-Z0-9_]{1,63}$"
    return "it is reserved"
