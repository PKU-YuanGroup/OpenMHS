"""Build and serve a simulator package on the upstream its ``sim.lock.json`` records.

``plan`` turns a package directory and its record into the image, the install script and the container
arguments of install, the gate and ``serve``. It starts no process and writes nothing. ``build`` exports the
pinned commit, installs it in a container that has a network, and runs the gate in a container that has none.
``serve`` replaces this process with that gate's container, so stdin, stdout and signals pass straight through.
Nothing listens on a network port. Progress and warnings go to stderr, and ``serve`` writes nothing before the
replacement. A container command has no timeout.

The home directory is ``$MHS_SIM_HOME`` or ``~/.mhs/sim`` (``--home`` overrides): ``src/<slug>``, ``env/<slug>``,
``state/<slug>``, ``assets/<slug>``, ``cache/uv``, ``cache/lfs``, ``cache/assets`` and ``build/<slug>.json``.
``<slug>`` is the package id with ``/`` replaced by ``__``. The state directory holds the e-stop latch and the
evidence chain; ``rm`` never removes it, and it leaves the lfs and asset caches in place.

Decisions the record does not spell out: the image is ``python:<minor>-slim-bookworm`` taken from
``environment.python`` (a patch version uses its minor), or ``python:<minor>-slim-trixie`` when ``graphics`` is
``vulkan``; the tag adds ``-amd64`` for ``linux/amd64``, ``-vulkan`` for that graphics mode and ``-x11`` for a
display, then 12 hex digits of the Dockerfile; ``build_env`` is passed through and never inferred from
``git describe``; a clone with modified tracked files is a warning, because the export is ``git archive`` of the
commit; ``--rebuild`` and a build for a different record digest, image or commit start from an empty ``src``
and ``env``. A record with ``lfs`` or ``assets`` is the only ``build`` that uses the host network, and only to
download the bytes the record names. ``plan``, ``serve``, ``list`` and ``rm`` do not.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence
from urllib.parse import urlsplit

from . import canonical
from .driver.package import find_root
from .market import drivers_root, resolve_package
from .schema import default_store
from .sim_lock import (
    SIM_LOCK_SCHEMA,
    check_record,
    container_asset_mount,
    read_sim_lock,
    run_settings,
    staleness,
)

__all__ = [
    "SimError",
    "SimUsage",
    "build",
    "dockerfile_text",
    "execute",
    "fetch_assets",
    "fetch_lfs",
    "fetch_url",
    "format_plan",
    "install_script",
    "list_environments",
    "plan",
    "record_digest",
    "remove",
    "serve",
    "start_process",
]

#: Operating-system packages added to a display image, in the order they are installed.
X11_PACKAGES: tuple[str, ...] = (
    "xvfb", "xauth", "libgl1-mesa-dri", "libglu1-mesa", "libxrandr2", "libxinerama1",
    "libxcursor1", "libxi6", "libglut3.12", "libtk8.6",
)
#: Packages a Vulkan image adds, besides the record's own ``system_packages``. Lavapipe is in Mesa.
VULKAN_PACKAGES: tuple[str, ...] = (
    "mesa-vulkan-drivers", "libvulkan1", "libgl1", "libegl1", "libgles2",
    "libglib2.0-0", "libsm6", "libxext6", "libxrender1",
)
#: Host downloads during ``build``. The flags refuse a larger declared total before any byte is fetched.
DEFAULT_MAX_LFS_BYTES = 4 * 1024 ** 3
DEFAULT_MAX_ASSET_BYTES = 8 * 1024 ** 3
_FETCH_TIMEOUT = 60.0
_FETCH_USER_AGENT = "openmhs-sim"
_LFS_MEDIA = "application/vnd.git-lfs+json"
_LFS_BATCH = 100
_LFS_POINTER_MAX = 1024
#: Uncompressed output of one asset archive. The download itself is already capped by the declared size.
_ARCHIVE_MEMBERS = 100_000
#: Image environment. A display run unsets ``PYOPENGL_PLATFORM`` so Xvfb's GL is used.
_IMAGE_ENV: tuple[tuple[str, str], ...] = (
    ("PYTHONDONTWRITEBYTECODE", "1"),
    ("PIP_DISABLE_PIP_VERSION_CHECK", "1"),
    ("UV_LINK_MODE", "copy"),
    ("MUJOCO_GL", "osmesa"),
    ("PYOPENGL_PLATFORM", "osmesa"),
    ("SDL_VIDEODRIVER", "dummy"),
    ("SDL_AUDIODRIVER", "dummy"),
)
_APT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
_PYTHON = re.compile(r"^3\.[0-9]+(?:\.[0-9]+)?$")
_BUILD_ENV_KEY = re.compile(r"^(?:SETUPTOOLS_SCM_PRETEND_VERSION(?:_FOR_[A-Z0-9_]+)?|PBR_VERSION)$")
_BUILD_ENV_VALUE = re.compile(r"^\S{1,64}$")
_MAX_SUBMODULE_DEPTH = 2
_XVFB = ("xvfb-run", "-a", "-s", "-screen 0 1280x1024x24", "env", "-u", "PYOPENGL_PLATFORM")


class SimUsage(Exception):
    """The command was used wrongly (exit 2): a bad flag, an unknown package, a record that does not validate."""


class SimError(Exception):
    """The command ran and failed (exit 1): the runtime, the clone, the install or the gate."""


def _note(message: str) -> None:
    """Progress for a person. stderr, so ``--json`` and a stdio endpoint keep stdout to themselves."""
    print(message, file=sys.stderr, flush=True)


def start_process(argv: Sequence[str], *, replace: bool = False, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    """Start one git or container command. Tests replace this function.

    ``replace=True`` is how :func:`serve` hands the process to the runtime: stdin, stdout and signals pass
    straight through, and the call does not return. Every other start in this module goes through here too.
    """
    if replace:
        os.execvp(argv[0], list(argv))
        raise OSError("execvp returned")  # pragma: no cover
    return subprocess.run(list(argv), check=False, **kwargs)


def record_digest(lock: Mapping[str, Any]) -> str:
    """``sha256:...`` of the record. A build is reused only for this digest, the same image and the same commit."""
    return canonical.digest(lock)


def _home(explicit: str | Path | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("MHS_SIM_HOME", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return (Path.home() / ".mhs" / "sim").resolve()


def _runtime_name(explicit: str | None) -> str:
    name = (explicit or os.environ.get("MHS_SIM_RUNTIME") or "docker").strip()
    if not name or re.search(r"\s", name):
        raise SimUsage(f"invalid container runtime {name!r}")
    return name


def require_runtime(explicit: str | None) -> str:
    """The runtime name, or :class:`SimError` when ``shutil.which`` cannot find it."""
    name = _runtime_name(explicit)
    if shutil.which(name) is None:
        raise SimError(
            f"container runtime {name!r} was not found on PATH. "
            "Install docker, pass --runtime podman, or set MHS_SIM_RUNTIME."
        )
    return name


def _package_id(package_dir: Path) -> str:
    package_dir = package_dir.resolve()
    drivers = drivers_root()
    if drivers is not None:
        try:
            return package_dir.relative_to(drivers.resolve()).as_posix()
        except ValueError:
            pass
    root = find_root(package_dir)
    if root is not None:
        try:
            return package_dir.relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    return package_dir.name


def _slug(package_id: str) -> str:
    return package_id.replace("/", "__")


def _python_minor(value: Any) -> str:
    if not isinstance(value, str) or not _PYTHON.fullmatch(value):
        raise SimUsage(f"environment.python {value!r} is not a Python version")
    major, minor, *_rest = value.split(".")
    return f"{major}.{minor}"


def _checked_build_env(settings: Mapping[str, Any]) -> dict[str, str]:
    raw = settings.get("build_env") or {}
    if not isinstance(raw, Mapping):
        raise SimUsage("environment.build_env is not an object")
    out: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not _BUILD_ENV_KEY.fullmatch(key):
            raise SimUsage(f"environment.build_env key {key!r} is not allowed")
        if not isinstance(value, str) or not _BUILD_ENV_VALUE.fullmatch(value):
            raise SimUsage(f"environment.build_env {key} is not a short version string")
        out[key] = value
    return out


def _package_names(system_packages: Sequence[str] | None, *, display: bool, graphics: str | None) -> list[str]:
    names = [str(item) for item in system_packages or []]
    if graphics == "vulkan":
        names.extend(item for item in VULKAN_PACKAGES if item not in names)
    if display:
        names.extend(item for item in X11_PACKAGES if item not in names)
    bad = [item for item in names if not _APT_NAME.fullmatch(item)]
    if bad:
        raise SimUsage(f"environment.system_packages has a name that is not an apt package: {bad[0]!r}")
    return names


def dockerfile_text(python: str, platform: str, *, display: bool | str | None = False,
                    graphics: str | None = None, system_packages: Sequence[str] | None = None) -> str:
    """The image the record builds. The same text is what a later ``mhs sim build`` rebuilds.

    ``python`` is ``environment.python`` (a patch version uses its minor). ``platform`` is
    ``linux/arm64`` or ``linux/amd64``; it is checked and is not written into the text, because the runtime
    receives it as ``--platform``. ``display`` is true or ``"xvfb"``. ``graphics`` is ``"vulkan"`` or absent.
    Vulkan uses ``python:<minor>-slim-trixie`` and :data:`VULKAN_PACKAGES`; anything else stays on bookworm.
    ``VK_ICD_FILENAMES`` is not set: the ICD file is named after the architecture and the loader finds it.
    """
    if platform not in ("linux/arm64", "linux/amd64"):
        raise SimUsage(f"environment.platform {platform!r} is not linux/arm64 or linux/amd64")
    if graphics not in (None, "vulkan"):
        raise SimUsage(f"environment.graphics {graphics!r} is invalid; the only value is vulkan")
    if display not in (True, False, None, "xvfb"):
        raise SimUsage("environment.display must be xvfb")
    minor = _python_minor(python)
    show_display = display is True or display == "xvfb"
    packages = _package_names(system_packages, display=show_display, graphics=graphics)
    suite = "trixie" if graphics == "vulkan" else "bookworm"
    lines = [f"FROM python:{minor}-slim-{suite}", "ENV \\"]
    for index, (key, value) in enumerate(_IMAGE_ENV):
        tail = " \\" if index < len(_IMAGE_ENV) - 1 else ""
        lines.append(f"    {key}={value}{tail}")
    if packages:
        lines.append("RUN apt-get update \\")
        lines.append(" && apt-get install -y --no-install-recommends \\")
        for index, name in enumerate(packages):
            tail = " \\" if index < len(packages) - 1 else " \\"
            lines.append(f"      {name}{tail}")
        lines.append(" && rm -rf /var/lib/apt/lists/*")
    lines.append("RUN pip install uv")
    lines.append("")
    return "\n".join(lines)


def _image_tag(minor: str, platform: str, display: bool, dockerfile: str, *, graphics: bool = False) -> str:
    digest = hashlib.sha256(dockerfile.encode("utf-8")).hexdigest()[:12]
    parts = [f"py{minor}"]
    if platform == "linux/amd64":
        parts.append("amd64")
    if graphics:
        parts.append("vulkan")
    if display:
        parts.append("x11")
    parts.append(digest)
    return "openmhs-sim:" + "-".join(parts)


def _has_interpreter(env_dir: Path) -> bool:
    """Whether the install made ``<env>/bin/python``.

    ``uv venv`` links it to the image's interpreter (``/usr/local/bin/python3.X``), a path that exists only inside
    the container, so the link itself is what the host can see.
    """
    return os.path.lexists(env_dir / "bin" / "python")


#: ``pip install`` options a record may use. Anything else, a URL or an absolute path is refused: the list is run
#: with a network, and a record must not be able to point the installer at another index or outside the source.
_PIP_OPTIONS_WITH_VALUE = {"-r", "--requirement", "-e", "--editable", "-c", "--constraint"}
_PIP_FLAGS = {"--no-build-isolation", "--no-deps", "--pre", "--no-binary", "--only-binary"}
_PIP_FLAGS_WITH_VALUE = {"--no-binary", "--only-binary"}


def _checked_pip_args(command: str, words: Sequence[str]) -> None:
    def refuse(why: str) -> None:
        raise SimUsage(f"environment.install command is refused ({why}): {command!r}")

    expect_value = False
    for word in words:
        if expect_value:
            expect_value = False
        elif word.startswith("-"):
            name = word.split("=", 1)[0]
            if name in _PIP_OPTIONS_WITH_VALUE or name in _PIP_FLAGS_WITH_VALUE:
                expect_value = "=" not in word
            elif name not in _PIP_FLAGS:
                refuse(f"pip option {name} is not allowed")
            if "=" not in word:
                continue
            word = word.split("=", 1)[1]
        if "://" in word or word.startswith(("git+", "/", "~")) or ".." in Path(word).parts:
            refuse("a URL, an absolute path or a path outside the source tree")
    if expect_value:
        refuse("an option without its value")


def install_script(python: str, commands: Sequence[str]) -> str:
    """The install container's shell script. Every command's status is checked on its own.

    ``pip install ARGS`` runs as ``uv pip install --python /env/bin/python -c /constraints.txt ARGS``; a command
    that is not ``pip install``, an option outside the short allowed list, a URL and an absolute path are refused
    (:func:`_checked_pip_args`). The last command prints ``uv pip freeze``. A conditional such as ``if ! A && B`` is not used: that form can succeed
    when a command failed.
    """
    lines = [
        "#!/bin/sh",
        "set -eu",
        "fail() {",
        "  printf '%s\\n' \"mhs sim: command failed: $1\" >&2",
        "  exit 1",
        "}",
    ]

    def emit(shell: str, shown: str) -> None:
        lines.append(f"{shell} || fail {shlex.quote(shown)}")

    emit(f"uv venv --python {shlex.quote(python)} /env >&2", f"uv venv --python {python} /env")
    for command in commands:
        if not isinstance(command, str) or not command.strip():
            raise SimUsage("environment.install has an empty command")
        try:
            words = shlex.split(command)
        except ValueError as exc:
            raise SimUsage(f"environment.install command cannot be parsed: {command!r} ({exc})") from exc
        if len(words) < 3 or words[0] != "pip" or words[1] != "install":
            # Every record so far holds only `pip install ...`; another command is not run by guessing.
            raise SimUsage(f"environment.install command is refused (only `pip install ...` is run): {command!r}")
        _checked_pip_args(command, words[2:])
        argv = ["uv", "pip", "install", "--python", "/env/bin/python", "-c", "/constraints.txt", *words[2:]]
        emit(" ".join(shlex.quote(part) for part in argv) + " >&2", " ".join(argv))
    emit("uv pip freeze --python /env/bin/python", "uv pip freeze --python /env/bin/python")
    lines.append("")
    return "\n".join(lines)


def _load_lock(package_dir: Path, lock: Mapping[str, Any] | None) -> dict[str, Any]:
    if lock is None:
        found = read_sim_lock(package_dir)
        if found is None:
            raise SimUsage(f"{package_dir} has no sim.lock.json (it has no recorded simulator run)")
        lock = found
    if not isinstance(lock, Mapping):
        raise SimUsage("sim.lock.json is not an object")
    document = dict(lock)
    # The checker's sentences (a bookworm base under graphics vulkan, an escaping asset path) are what
    # `mhs sim` prints. The schema rejects the same records; G1 stays on the schema alone.
    reasons = check_record(document)
    if reasons:
        raise SimUsage("sim.lock.json is invalid: " + reasons[0])
    problems = default_store().validate(document, SIM_LOCK_SCHEMA)
    if problems:
        raise SimUsage("sim.lock.json is invalid: " + problems[0])
    return document


def _card(package_dir: Path) -> dict[str, Any]:
    path = package_dir / "task.json"
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SimUsage(f"{package_dir} has no task.json") from exc
    except (OSError, ValueError) as exc:
        raise SimUsage(f"{package_dir}/task.json cannot be read: {exc}") from exc
    if not isinstance(document, dict):
        raise SimUsage(f"{package_dir}/task.json is not an object")
    return document


def _tree_root(package_dir: Path) -> Path:
    root = find_root(package_dir)
    if root is None:
        raise SimUsage("cannot find the OpenMHS tree (no MHS/sdk above the package or the working directory)")
    root = root.resolve()
    try:
        package_dir.resolve().relative_to(root)
    except ValueError as exc:
        raise SimError(f"{package_dir} is outside the OpenMHS tree {root}") from exc
    return root


def _local_path(package_dir: Path, card: Mapping[str, Any]) -> str:
    local = card.get("local_path")
    if not isinstance(local, str) or not local or local.startswith("/") or "\\" in local:
        raise SimError(f"{package_dir}/task.json has no relative local_path, so the gate cannot read the clone")
    if ".." in PurePosixPath(local).parts:
        raise SimError(f"{package_dir}/task.json local_path {local!r} leaves the tree")
    return local


def _gate_clone(root: Path, local_path: str) -> Path:
    """The absolute path the gate reads, which is ``(root / local_path).resolve()``."""
    return (root / local_path).resolve()


def _mount(host: Path | str, container: str, *, read_only: bool) -> str:
    spec = f"{host}:{container}"
    return spec + ":ro" if read_only else spec


def _command(display: bool, argv: Sequence[str]) -> list[str]:
    return [*_XVFB, *argv] if display else list(argv)


def _run_argv(runtime: str, platform: str, image: str, command: Sequence[str], *,
              network_none: bool, read_only: bool, interactive: bool, workdir: str,
              mounts: Sequence[str], env: Sequence[str], display: bool,
              cpus: str | None = None, memory: str | None = None) -> list[str]:
    argv = [runtime, "run", "--rm"]
    if interactive:
        argv.append("-i")
    argv += ["--platform", platform]
    if network_none:
        argv += ["--network", "none"]
    if read_only:
        argv += ["--read-only", "--tmpfs", "/tmp:rw,size=2g", "-e", "HOME=/tmp"]
    argv += ["-w", workdir]
    if display:
        argv += ["--init", "--tmpfs", "/var/lib/xkb:rw,size=16m"]
    if cpus is not None:
        argv += ["--cpus", str(cpus)]
    if memory is not None:
        argv += ["--memory", str(memory)]
    for item in mounts:
        argv += ["-v", item]
    for item in env:
        argv += ["-e", item]
    argv.append(image)
    argv.extend(command)
    return argv


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only when the next URL is ``https``. A download is data, not a script."""

    def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> urllib.request.Request | None:
        if urlsplit(newurl).scheme != "https":
            raise SimError(f"refusing redirect from {req.full_url} to non-https URL {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(request: urllib.request.Request, timeout: float) -> Any:
    """One HTTP round trip. Tests replace :func:`fetch_url` and :func:`_post_json`, which both call this."""
    opener = urllib.request.build_opener(_HttpsOnlyRedirect)
    try:
        return opener.open(request, timeout=timeout)
    except SimError:
        raise
    except urllib.error.HTTPError as exc:
        raise SimError(f"{request.full_url} returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
        reason = getattr(exc, "reason", exc)
        raise SimError(f"cannot fetch {request.full_url}: {reason}") from exc


def _request_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    merged = {str(key): str(value) for key, value in (headers or {}).items()}
    merged["User-Agent"] = _FETCH_USER_AGENT
    return merged


def _declared_length(headers: Any, url: str, max_bytes: int) -> None:
    raw = headers.get("Content-Length") if headers is not None else None
    if raw is None or raw == "":
        return
    try:
        declared = int(raw)
    except (TypeError, ValueError) as exc:
        raise SimError(f"{url} has a Content-Length that is not an integer") from exc
    if declared > max_bytes:
        raise SimError(f"{url} declares {declared} bytes, above the limit of {max_bytes}")


def fetch_url(url: str, dest: str | Path, *, sha256: str, max_bytes: int, headers: Mapping[str, str] | None = None) -> None:
    """Download ``url`` to ``dest``, streaming through a temporary file in the same directory.

    The temporary file is renamed onto ``dest`` only after the body is at most ``max_bytes`` and its SHA-256 is
    ``sha256``. A failure leaves ``dest`` untouched. Redirects are followed only to ``https`` URLs. The request
    sends ``User-Agent: openmhs-sim`` and times out. Nothing that was downloaded is executed.
    """
    if urlsplit(url).scheme != "https":
        raise SimError(f"refusing non-https URL {url}")
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise SimError(f"sha256 {sha256!r} is not 64 lower-case hex characters")
    if type(max_bytes) is not int or max_bytes < 1:
        raise SimError(f"max_bytes {max_bytes!r} is not a positive integer")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers=_request_headers(headers), method="GET")
    temporary: Path | None = None
    try:
        with _open(request, _FETCH_TIMEOUT) as response:
            _declared_length(response.headers, url, max_bytes)
            descriptor, name = tempfile.mkstemp(prefix=f".{dest.name}.", dir=dest.parent)
            temporary = Path(name)
            os.close(descriptor)
            digest = hashlib.sha256()
            total = 0
            with temporary.open("wb") as handle:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise SimError(f"{url} exceeded {max_bytes} bytes")
                    digest.update(chunk)
                    handle.write(chunk)
        actual = digest.hexdigest()
        if actual != sha256:
            raise SimError(f"{url} sha256 is {actual}, not {sha256}")
        os.replace(temporary, dest)
        temporary = None
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _post_json(url: str, payload: Mapping[str, Any], *, headers: Mapping[str, str] | None, max_bytes: int) -> Any:
    """POST a JSON object and return the JSON object in the response. Same https, size and timeout rules.

    The git-lfs batch response has no digest in the record, so it cannot go through :func:`fetch_url`. Object
    and asset bytes do. Tests replace this function together with :func:`fetch_url`.
    """
    if urlsplit(url).scheme != "https":
        raise SimError(f"refusing non-https URL {url}")
    if type(max_bytes) is not int or max_bytes < 1:
        raise SimError(f"max_bytes {max_bytes!r} is not a positive integer")
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=_request_headers(headers), method="POST")
    with _open(request, _FETCH_TIMEOUT) as response:
        _declared_length(response.headers, url, max_bytes)
        chunks = []
        total = 0
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise SimError(f"{url} exceeded {max_bytes} bytes")
            chunks.append(chunk)
    try:
        document = json.loads(b"".join(chunks).decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise SimError(f"{url} did not return JSON") from exc
    if not isinstance(document, dict):
        raise SimError(f"{url} did not return a JSON object")
    return document


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _cached_ok(path: Path, sha256: str, size: int) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        if path.stat().st_size != size:
            return False
    except OSError:
        return False
    return _file_sha256(path) == sha256


def _parse_pointer(data: bytes) -> tuple[str, int] | None:
    """A git-lfs pointer, or ``None``. A file longer than 1024 bytes is never one, even if it starts like one."""
    if not data or len(data) > _LFS_POINTER_MAX or b"\0" in data or b"\r" in data or not data.endswith(b"\n"):
        return None
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        return None
    lines = text.split("\n")[:-1]
    if len(lines) < 3 or lines[0] != "version https://git-lfs.github.com/spec/v1":
        return None
    oid = None
    size = None
    for line in lines[1:]:
        key, separator, value = line.partition(" ")
        if not separator or not key or not value or value != value.strip():
            return None
        if key == "oid":
            match = re.fullmatch(r"sha256:([0-9a-f]{64})", value)
            if match is None or oid is not None:
                return None
            oid = match.group(1)
        elif key == "size":
            if size is not None or not re.fullmatch(r"[0-9]+", value):
                return None
            size = int(value)
        elif not re.fullmatch(r"[a-z][a-z0-9.-]*", key):
            return None
    if oid is None or size is None:
        return None
    return oid, size


def _iter_pointers(source_dir: Path) -> list[tuple[Path, str, int]]:
    """Pointer files under ``source_dir``. Symlinks are not followed and are not pointers."""
    source_dir = Path(source_dir)
    if not source_dir.is_dir() or source_dir.is_symlink():
        return []
    found: list[tuple[Path, str, int]] = []
    for dirpath, dirnames, filenames in os.walk(source_dir, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = [name for name in dirnames if not (current / name).is_symlink()]
        for name in filenames:
            path = current / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                if path.stat().st_size > _LFS_POINTER_MAX:
                    continue
                parsed = _parse_pointer(path.read_bytes())
            except OSError:
                continue
            if parsed is not None:
                found.append((path, parsed[0], parsed[1]))
    return found


def _lfs_batch_url(repo_url: str) -> str:
    """``POST <repo_url>.git/info/lfs/objects/batch``. A trailing ``.git`` is not doubled."""
    base = repo_url.rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    return base + ".git/info/lfs/objects/batch"


def fetch_lfs(source_dir: str | Path, repo_url: str, cache_dir: str | Path, *, max_bytes: int,
              local_stores: Sequence[str | Path] = ()) -> dict[str, int]:
    """Replace git-lfs pointers in an exported tree with copies of their objects.

    Pointers are regular files of at most 1024 bytes in the git-lfs pointer format. An object is taken from
    ``<cache_dir>/<oid[:2]>/<oid>`` when that file has the pointer's size and SHA-256, else copied there from one
    of ``local_stores`` (git-lfs object stores, ``<store>/<oid[:2]>/<oid[2:4]>/<oid>``, read only, same check),
    else resolved through the batch API of ``repo_url`` (at most 100 per request) and downloaded. The server is
    contacted only for objects that neither the cache nor a local store has. The object is copied over the pointer. The copy is not a link:
    the tree is mounted into a container. A digest or size mismatch raises and leaves that pointer file as it was.
    ``max_bytes`` refuses a larger total of pointer sizes before any download. The result is ``objects`` and
    ``bytes``; the build compares them with the record.
    """
    if type(max_bytes) is not int or max_bytes < 1:
        raise SimError(f"max_bytes {max_bytes!r} is not a positive integer")
    if urlsplit(repo_url).scheme != "https":
        raise SimError(f"LFS repository URL {repo_url!r} is not https")
    pointers = _iter_pointers(Path(source_dir))
    total = sum(size for _path, _oid, size in pointers)
    if total > max_bytes:
        raise SimError(f"git-lfs objects are {total} bytes, above the limit of {max_bytes}")
    if not pointers:
        return {"objects": 0, "bytes": 0}
    by_oid: dict[str, int] = {}
    for _path, oid, size in pointers:
        previous = by_oid.get(oid)
        if previous is not None and previous != size:
            raise SimError(f"git-lfs oid {oid} is listed with two sizes ({previous} and {size})")
        by_oid[oid] = size
    cache = Path(cache_dir)
    wanted: dict[str, int] = {}
    for oid, size in by_oid.items():
        dest = cache / oid[:2] / oid
        if _cached_ok(dest, oid, size):
            continue
        for store in local_stores:
            local = Path(store) / oid[:2] / oid[2:4] / oid
            if _cached_ok(local, oid, size):
                dest.parent.mkdir(parents=True, exist_ok=True)
                temporary = dest.with_name(dest.name + f".{os.getpid()}.tmp")
                try:
                    shutil.copyfile(local, temporary)
                    os.replace(temporary, dest)
                finally:
                    if temporary.exists():
                        temporary.unlink()
                break
        else:
            wanted[oid] = size
    items = [{"oid": oid, "size": size} for oid, size in wanted.items()]
    downloads: dict[str, tuple[str, dict[str, str]]] = {}
    batch_url = _lfs_batch_url(repo_url)
    for start in range(0, len(items), _LFS_BATCH):
        chunk = items[start:start + _LFS_BATCH]
        response = _post_json(
            batch_url,
            {"operation": "download", "transfers": ["basic"], "objects": chunk},
            headers={"Accept": _LFS_MEDIA, "Content-Type": _LFS_MEDIA},
            max_bytes=min(max_bytes, 32 * 1024 * 1024),
        )
        objects = response.get("objects")
        if not isinstance(objects, list):
            raise SimError("LFS batch response has no objects array")
        for obj in objects:
            if not isinstance(obj, Mapping) or not isinstance(obj.get("oid"), str):
                raise SimError("LFS batch response has an object without an oid")
            if obj.get("error"):
                detail = obj["error"]
                message = detail.get("message") if isinstance(detail, Mapping) else detail
                raise SimError(f"LFS batch refused {obj['oid']}: {message}")
            action = obj.get("actions") if isinstance(obj.get("actions"), Mapping) else {}
            download = action.get("download") if isinstance(action.get("download"), Mapping) else {}
            href = download.get("href")
            if not isinstance(href, str):
                raise SimError(f"LFS batch gave no download URL for {obj['oid']}")
            header = download.get("header") or {}
            if not isinstance(header, Mapping) or any(not isinstance(key, str) or not isinstance(value, str)
                                                       for key, value in header.items()):
                raise SimError(f"LFS batch headers for {obj['oid']} are not strings")
            downloads[obj["oid"]] = (href, {str(key): str(value) for key, value in header.items()})
    missing = [oid for oid in wanted if oid not in downloads]
    if missing:
        raise SimError(f"LFS batch omitted {missing[0]}")
    for oid, size in wanted.items():
        dest = cache / oid[:2] / oid
        if not _cached_ok(dest, oid, size):
            href, header = downloads[oid]
            fetch_url(href, dest, sha256=oid, max_bytes=size, headers=header)
            _require_cached(dest, oid, size, f"git-lfs object {oid}")
    for path, oid, _size in pointers:
        cached = cache / oid[:2] / oid
        temporary = path.with_name(path.name + ".mhs-lfs")
        try:
            shutil.copyfile(cached, temporary)
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()
    return {"objects": len(pointers), "bytes": total}


def _require_cached(path: Path, sha256: str, size: int, what: str) -> None:
    """The cache file matches ``size`` and ``sha256``. A mismatch deletes it and raises.

    Checked after :func:`fetch_url` as well as on a cache hit, so a stand-in for ``fetch_url`` cannot leave
    a pointer or an asset path holding bytes the record did not name. The original file is not replaced
    until every object has passed.
    """
    actual_size = None
    actual_hash = None
    if path.is_file() and not path.is_symlink():
        actual_size = path.stat().st_size
        if actual_size == size:
            actual_hash = _file_sha256(path)
            if actual_hash == sha256:
                return
    if path.is_symlink() or path.is_file():
        path.unlink()
    if actual_size is not None and actual_size != size:
        raise SimError(f"{what} is {actual_size} bytes, not {size}")
    raise SimError(f"{what} sha256 is {actual_hash}, not {sha256}")


def _member_parts(name: str) -> tuple[str, ...]:
    """Path components of an archive member, or :class:`SimError` when the member would land outside."""
    if not isinstance(name, str) or not name or name.startswith("/") or "\\" in name or "\x00" in name:
        raise SimError(f"archive member {name!r} leaves the destination")
    pure = PurePosixPath(name)
    if pure.is_absolute() or not pure.parts or any(part in ("..", ".") for part in pure.parts):
        raise SimError(f"archive member {name!r} leaves the destination")
    return pure.parts


def _assert_real_parents(root: Path, parts: Sequence[str]) -> Path:
    """Walk ``parts`` under ``root`` and refuse to follow a symlink at any step."""
    current = root
    if current.is_symlink():
        raise SimError(f"refusing to follow a link at {current}")
    for part in parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise SimError(f"refusing to follow a link at {current}")
        if not current.exists():
            current.mkdir()
        elif not current.is_dir():
            raise SimError(f"{current} is not a directory")
    return current / parts[-1] if parts else current


def _extract_archive(archive: Path, dest: Path, kind: str, *, max_bytes: int) -> None:
    """Extract ``kind`` (``zip`` or ``tar``) into ``dest``. An escaping member, a device node or a link that
    leaves ``dest`` refuses the extract. Links are never followed while writing. ``dest`` is removed on failure.
    """
    dest.mkdir(parents=True, exist_ok=True)
    written = 0

    def take(count: int) -> None:
        nonlocal written
        written += count
        if written > max_bytes:
            raise SimError(f"archive extracts to more than {max_bytes} bytes")

    try:
        if kind == "zip":
            _extract_zip(archive, dest, take)
        elif kind == "tar":
            _extract_tar(archive, dest, take)
        else:
            raise SimError(f"unpack {kind!r} must be zip or tar")
    except Exception:
        if dest.exists() or dest.is_symlink():
            if dest.is_symlink() or dest.is_file():
                dest.unlink()
            else:
                shutil.rmtree(dest)
        raise


def _extract_zip(archive: Path, dest: Path, take: Any) -> None:
    try:
        package = zipfile.ZipFile(archive)
    except zipfile.BadZipFile as exc:
        raise SimError(f"asset is not a zip: {exc}") from exc
    with package:
        infos = package.infolist()
        if len(infos) > _ARCHIVE_MEMBERS:
            raise SimError(f"archive has {len(infos)} members, above {_ARCHIVE_MEMBERS}")
        for info in infos:
            _member_parts(info.filename.rstrip("/"))
            mode = info.external_attr >> 16
            special = _special_file(mode)
            if special:
                raise SimError(f"archive member {info.filename!r} is a {special}")
            if _is_symlink_mode(mode):
                target = package.read(info).decode("utf-8", "surrogateescape")
                if _link_leaves(info.filename, target):
                    raise SimError(f"archive member {info.filename!r} links outside the destination")
        for info in infos:
            name = info.filename.rstrip("/")
            parts = _member_parts(name) if name else ()
            if not parts:
                continue
            mode = info.external_attr >> 16
            target_path = _assert_real_parents(dest, parts)
            if target_path.is_symlink():
                raise SimError(f"refusing to follow a link at {target_path}")
            if info.is_dir() or info.filename.endswith("/"):
                target_path.mkdir(exist_ok=True)
                continue
            if _is_symlink_mode(mode):
                link = package.read(info).decode("utf-8", "surrogateescape")
                os.symlink(link, target_path)
                continue
            with package.open(info, "r") as src, target_path.open("wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    take(len(chunk))
                    out.write(chunk)


def _is_symlink_mode(mode: int) -> bool:
    return (mode & 0o170000) == 0o120000


def _special_file(mode: int) -> str | None:
    """A device node, fifo or socket. Extraction refuses these and never creates them."""
    kind = mode & 0o170000
    if kind == 0o020000:
        return "character device"
    if kind == 0o060000:
        return "block device"
    if kind == 0o010000:
        return "fifo"
    if kind == 0o140000:
        return "socket"
    return None


def _extract_tar(archive: Path, dest: Path, take: Any) -> None:
    try:
        package = tarfile.open(archive, mode="r:*")
    except tarfile.TarError as exc:
        raise SimError(f"asset is not a tar: {exc}") from exc
    with package:
        members = package.getmembers()
        if len(members) > _ARCHIVE_MEMBERS:
            raise SimError(f"archive has {len(members)} members, above {_ARCHIVE_MEMBERS}")
        for member in members:
            if member.isdev():
                raise SimError(f"archive member {member.name!r} is a device node")
            if member.isfifo():
                raise SimError(f"archive member {member.name!r} is a fifo")
            parts = _member_parts(member.name)
            if (member.issym() or member.islnk()) and _link_leaves(member.name, member.linkname):
                raise SimError(f"archive member {member.name!r} links outside the destination ({member.linkname})")
            if not parts:
                raise SimError(f"archive member {member.name!r} leaves the destination")
        for member in members:
            parts = _member_parts(member.name)
            target_path = _assert_real_parents(dest, parts)
            if target_path.is_symlink():
                raise SimError(f"refusing to follow a link at {target_path}")
            if member.isdir():
                target_path.mkdir(exist_ok=True)
            elif member.issym():
                os.symlink(member.linkname, target_path)
            elif member.islnk() or member.isfile():
                src = package.extractfile(member)
                if src is None:
                    raise SimError(f"archive member {member.name!r} has no contents")
                with src, target_path.open("wb") as out:
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk:
                            break
                        take(len(chunk))
                        out.write(chunk)
            else:
                raise SimError(f"archive member {member.name!r} is not a file, directory or link")


def fetch_assets(assets: Sequence[Mapping[str, Any]], asset_root: str | Path, cache_dir: str | Path, *,
                 max_bytes: int) -> list[dict[str, Any]]:
    """Download each asset to ``<cache_dir>/<sha256>`` and place it under ``asset_root``.

    A cache file with the right size and digest is not downloaded again. ``asset_root`` is rebuilt from the
    cache on every call, so a changed list replaces what was there. ``unpack`` extracts into
    ``<asset_root>/<path>/`` and does not keep the archive there. ``max_bytes`` refuses a larger declared total
    before any download. The archive is data: nothing in it is executed.
    """
    if type(max_bytes) is not int or max_bytes < 1:
        raise SimError(f"max_bytes {max_bytes!r} is not a positive integer")
    total = 0
    for item in assets:
        size = item.get("bytes")
        if type(size) is not int or size < 1:
            raise SimError(f"asset {item.get('path')!r} bytes is not a positive integer")
        total += size
    if total > max_bytes:
        raise SimError(f"assets declare {total} bytes, above the limit of {max_bytes}")
    root = Path(asset_root)
    cache = Path(cache_dir)
    if root.is_symlink() or root.is_file():
        root.unlink()
    elif root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    placed: list[dict[str, Any]] = []
    for item in assets:
        digest = str(item["sha256"])
        size = int(item["bytes"])
        cached = cache / digest
        if not _cached_ok(cached, digest, size):
            fetch_url(str(item["url"]), cached, sha256=digest, max_bytes=size)
            _require_cached(cached, digest, size, str(item["url"]))
        relative = PurePosixPath(str(item["path"]))
        destination = root.joinpath(*relative.parts)
        unpack = item.get("unpack")
        if unpack:
            _extract_archive(cached, destination, str(unpack), max_bytes=max_bytes)
        else:
            if destination.is_symlink():
                raise SimError(f"refusing to follow a link at {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cached, destination)
        placed.append({
            "path": str(item["path"]),
            "bytes": size,
            "sha256": digest,
            **({"unpack": unpack} if unpack else {}),
        })
    return placed


def plan(package_dir: str | Path, lock: Mapping[str, Any] | None = None, *,
         home: str | Path | None = None, runtime: str | None = None, mode: str = "stdio",
         state_dir: str | Path | None = None, site_limits: str | Path | None = None,
         cpus: str = "2", memory: str = "2500m", source: str | Path | None = None,
         artifacts: bool = False) -> dict[str, Any]:
    """The image, install script and container arguments. No process is started and nothing is written.

    ``mode`` is ``stdio`` (the default) or ``mcp``. ``source`` is recorded for :func:`build`; the export is the
    only thing it changes.
    """
    if mode not in ("stdio", "mcp"):
        raise SimUsage(f"unknown serve mode {mode!r} (stdio or mcp)")
    if artifacts and mode != "mcp":
        raise SimUsage("--artifacts is refused with --stdio; pass --mcp --artifacts")
    package_dir = Path(package_dir).resolve()
    document = _load_lock(package_dir, lock)
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    if not isinstance(environment, Mapping):
        raise SimUsage("sim.lock.json environment is not an object")
    platform = environment.get("platform")
    if platform not in ("linux/arm64", "linux/amd64"):
        raise SimUsage(f"environment.platform {platform!r} is not linux/arm64 or linux/amd64")
    minor = _python_minor(environment.get("python"))
    fetched = run_settings(document)
    if document.get("environment", {}).get("display") not in (None, "xvfb") and "display" in environment:
        raise SimUsage("environment.display must be xvfb")
    build_env = _checked_build_env(fetched)
    # Four keys only. A record with none of the fetch fields keeps the plan it had before they existed.
    settings = {
        "display": fetched["display"],
        "writable_env": fetched["writable_env"],
        "source_on_path": fetched["source_on_path"],
        "build_env": build_env,
    }
    display = settings["display"] == "xvfb"
    graphics = fetched["graphics"]
    raw_packages = environment.get("system_packages")
    if raw_packages is None:
        system_packages: list[str] | None = None
    elif isinstance(raw_packages, list) and all(isinstance(item, str) for item in raw_packages):
        system_packages = list(raw_packages)
    else:
        raise SimUsage("environment.system_packages is not a list of package names")
    dockerfile = dockerfile_text(
        str(environment.get("python")), str(platform),
        display=display, graphics=graphics, system_packages=system_packages,
    )
    tag = _image_tag(minor, str(platform), display, dockerfile, graphics=graphics == "vulkan")
    commands = environment.get("install") if isinstance(environment.get("install"), list) else None
    if commands is None:
        raise SimUsage("environment.install is not a list")
    script = install_script(minor, commands)
    root = _tree_root(package_dir)
    card = _card(package_dir)
    local = _local_path(package_dir, card)
    clone = _gate_clone(root, local)
    commit = (document.get("upstream") or {}).get("commit") if isinstance(document.get("upstream"), Mapping) else None
    if not isinstance(commit, str):
        raise SimUsage("sim.lock.json has no upstream.commit")
    package_id = _package_id(package_dir)
    slug = _slug(package_id)
    home_path = _home(home)
    src = home_path / "src" / slug
    env_dir = home_path / "env" / slug
    state = Path(state_dir).expanduser().resolve() if state_dir else home_path / "state" / slug
    runtime_name = _runtime_name(runtime)
    constraints = home_path / "build" / f"{slug}.constraints.txt"
    warnings: list[str] = []
    base = environment.get("base_image")
    suite = "trixie" if graphics == "vulkan" else "bookworm"
    expected = f"python:{minor}-slim-{suite}"
    if isinstance(base, str) and base != expected:
        warnings.append(f"environment.base_image is {base}; the image is built from {expected}")

    install_mounts = [
        _mount(src, "/src", read_only=False),
        _mount(env_dir, "/env", read_only=False),
        _mount(constraints, "/constraints.txt", read_only=True),
        _mount(home_path / "cache" / "uv", "/root/.cache/uv", read_only=False),
    ]
    install_env = ["UV_INDEX_STRATEGY=unsafe-best-match", *[f"{key}={value}" for key, value in build_env.items()]]
    if graphics == "vulkan":
        install_env.append("XDG_RUNTIME_DIR=/tmp")
    install_argv = _run_argv(
        runtime_name, str(platform), tag, ["sh", "/src/.mhs-sim-install.sh"],
        network_none=False, read_only=False, interactive=False, workdir="/src",
        mounts=install_mounts, env=install_env, display=False,
    )
    pythonpath = f"{root}/MHS/sdk/src"
    gate_mounts = [
        _mount(root, str(root), read_only=True),
        _mount(clone, str(clone), read_only=True),
        _mount(env_dir, "/env", read_only=not settings["writable_env"]),
    ]
    if settings["source_on_path"]:
        # An editable install (`pip install -e .`) keeps the package in /src. A record that also says the upstream
        # writes into its own installed package (writable_env) then needs that directory writable: it is the export
        # under the simulator home, this build's own copy of the pinned commit, never the clone.
        editable = any(" -e " in f" {command} " for command in commands)
        gate_mounts.append(_mount(src, "/src", read_only=not (settings["writable_env"] and editable)))
        pythonpath += ":/src"
    checkout_name = fetched.get("checkout_name")
    if checkout_name and checkout_name != clone.name:
        # The tree refers to its own checkout by name (../<name>/...): the same clone, read-only, under that name.
        gate_mounts.append(_mount(clone, str(clone.parent / checkout_name), read_only=True))
    asset_items = fetched["assets"]
    asset_root = home_path / "assets" / slug
    asset_mount = container_asset_mount(fetched["asset_mount"]) if asset_items else None
    if asset_items and asset_mount is not None:
        gate_mounts.append(_mount(asset_root, asset_mount, read_only=True))
    gate_env = [f"PYTHONPATH={pythonpath}"]
    if graphics == "vulkan":
        gate_env.append("XDG_RUNTIME_DIR=/tmp")
    # Record order, one argv element each. Never joined into a shell command.
    gate_env.extend(f"{key}={value}" for key, value in fetched["run_env"].items())
    gate_command = _command(display, [
        "/env/bin/python", "-m", "mhs.driver", "check", str(package_dir),
        "--root", str(root), "--backend", "sim", "--json", "--no-report",
    ])
    gate_argv = _run_argv(
        runtime_name, str(platform), tag, gate_command,
        network_none=True, read_only=True, interactive=False, workdir="/tmp",
        mounts=gate_mounts, env=gate_env, display=display,
    )
    serve_mounts = list(gate_mounts)
    serve_mounts.append(_mount(state, "/state", read_only=False))
    site = Path(site_limits).expanduser().resolve() if site_limits else None
    if site is not None:
        serve_mounts.append(_mount(site, str(site), read_only=True))
    serve_command = _command(display, [
        "/env/bin/python", "-m", "mhs", "serve", str(package_dir),
        "--backend", "sim", "--mcp" if mode == "mcp" else "--stdio",
        *(["--artifacts"] if artifacts else []),
        "--state-dir", "/state",
        *(["--site-limits", str(site)] if site is not None else []),
    ])
    serve_argv = _run_argv(
        runtime_name, str(platform), tag, serve_command,
        network_none=True, read_only=True, interactive=True, workdir="/tmp",
        mounts=serve_mounts, env=gate_env, display=display, cpus=str(cpus), memory=str(memory),
    )
    paths = {
        "home": str(home_path),
        "src": str(src),
        "env": str(env_dir),
        "state": str(state),
        "cache_uv": str(home_path / "cache" / "uv"),
        "constraints": str(constraints),
        "build_record": str(home_path / "build" / f"{slug}.json"),
        "log": str(home_path / "build" / f"{slug}.log"),
    }
    planned: dict[str, Any] = {
        "package": package_id,
        "package_dir": str(package_dir),
        "slug": slug,
        "root": str(root),
        "clone": str(clone),
        "record_digest": record_digest(document),
        "upstream_commit": commit,
        "settings": settings,
        "warnings": warnings,
        "image": {"tag": tag, "dockerfile": dockerfile, "platform": platform, "python": minor},
        "install": {"script": script, "argv": install_argv},
        "gate": {"argv": gate_argv},
        "serve": {"argv": serve_argv, "mode": mode},
        "paths": paths,
        "source": str(Path(source).expanduser().resolve()) if source else None,
    }
    if graphics == "vulkan":
        planned["graphics"] = "vulkan"
    lfs = fetched["lfs"]
    if isinstance(lfs, Mapping):
        repo = fetched["repo_url"]
        planned["lfs"] = {
            "objects": lfs["objects"],
            "bytes": lfs["bytes"],
            "repo_url": repo,
            "batch_url": _lfs_batch_url(repo) if isinstance(repo, str) else None,
            "cache": str(home_path / "cache" / "lfs"),
        }
        paths["cache_lfs"] = str(home_path / "cache" / "lfs")
    if asset_items:
        planned["assets"] = {
            "count": len(asset_items),
            "bytes": sum(int(item["bytes"]) for item in asset_items),
            "mount": asset_mount,
            "declared_mount": fetched["asset_mount"],
            "root": str(asset_root),
            "cache": str(home_path / "cache" / "assets"),
            "items": asset_items,
        }
        paths["assets"] = str(asset_root)
        paths["cache_assets"] = str(home_path / "cache" / "assets")
    if fetched["run_env"]:
        planned["run_env"] = dict(fetched["run_env"])
    return planned


def format_plan(planned: Mapping[str, Any]) -> str:
    """The human reading of :func:`plan`."""
    settings = planned["settings"]
    image = planned["image"]
    lines = [
        f"package: {planned['package']}",
        f"image: {image['tag']}",
        f"platform: {image['platform']}  python: {image['python']}",
        f"upstream: {planned['upstream_commit']}",
        "settings: display={display} writable_env={writable_env} source_on_path={source_on_path}".format(**settings),
    ]
    if settings.get("build_env"):
        lines.append("build_env: " + " ".join(f"{key}={value}" for key, value in settings["build_env"].items()))
    if planned.get("graphics") == "vulkan":
        lines.append("graphics: vulkan")
    lfs = planned.get("lfs")
    if isinstance(lfs, Mapping):
        lines.append(f"lfs: {lfs.get('objects')} objects, {lfs.get('bytes')} bytes")
    assets = planned.get("assets")
    if isinstance(assets, Mapping):
        lines.append(
            f"assets: {assets.get('count')} files, {assets.get('bytes')} bytes, mount {assets.get('mount')}"
        )
    run_env = planned.get("run_env")
    if isinstance(run_env, Mapping) and run_env:
        lines.append("run_env: " + " ".join(f"{key}={value}" for key, value in run_env.items()))
    lines += [
        "",
        "# Dockerfile",
        str(image["dockerfile"]).rstrip(),
        "",
        "# install script",
        str(planned["install"]["script"]).rstrip(),
        "",
        "# install (this container has a network)",
        shlex.join(planned["install"]["argv"]),
        "",
        "# gate (no network)",
        shlex.join(planned["gate"]["argv"]),
        "",
        "# serve (no network)",
        shlex.join(planned["serve"]["argv"]),
        "",
    ]
    if planned.get("warnings"):
        lines.append("# warnings")
        lines.extend(str(item) for item in planned["warnings"])
    return "\n".join(lines)


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["LC_ALL"] = "C"
    return env


def _git(clone: Path, *args: str, text: bool = True) -> subprocess.CompletedProcess[Any]:
    return start_process(
        ["git", "--no-optional-locks", "-C", str(clone), *args],
        capture_output=True, text=text, stdin=subprocess.DEVNULL, env=_git_env(),
    )


#: git-lfs installs a smudge filter that `git archive` runs: with it the export holds object contents on a host that
#: has git-lfs and the objects, and pointer files elsewhere, and a missing object makes the filter download into the
#: clone. The export switches the filter off, so every host exports the pointer files of the commit; `fetch_lfs`
#: then replaces them, digest by digest.
_NO_LFS_FILTER = ("-c", "filter.lfs.smudge=", "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false")


def _git_archive(clone: Path, treeish: str) -> subprocess.CompletedProcess[Any]:
    env = _git_env()
    env["GIT_LFS_SKIP_SMUDGE"] = "1"
    return start_process(
        ["git", "--no-optional-locks", *_NO_LFS_FILTER, "-C", str(clone), "archive", "--format=tar", treeish],
        capture_output=True, text=False, stdin=subprocess.DEVNULL, env=env,
    )


def lfs_stores(clone: str | Path) -> list[Path]:
    """The git-lfs object stores of a clone and of its checked-out submodules (``<git dir>/lfs/objects``).

    They are read, never written: an object found there with the pointer's size and SHA-256 needs no download.
    """
    found: list[Path] = []

    def git_dir(checkout: Path) -> Path | None:
        dot = checkout / ".git"
        if dot.is_dir():
            return dot
        if dot.is_file():
            try:
                first = dot.read_text(encoding="utf-8", errors="replace").splitlines()[0]
            except (OSError, IndexError):
                return None
            if first.startswith("gitdir:"):
                target = Path(first[len("gitdir:"):].strip())
                return target if target.is_absolute() else (checkout / target).resolve()
        return None

    top = git_dir(Path(clone))
    if top is None:
        return found
    pending, seen = [top], set()
    while pending and len(seen) < 256:
        current = pending.pop()
        if current in seen or not current.is_dir():
            continue
        seen.add(current)
        store = current / "lfs" / "objects"
        if store.is_dir():
            found.append(store)
        modules = current / "modules"
        if modules.is_dir():
            for config in sorted(modules.glob("**/config")):   # each submodule's git dir holds a config file
                if (config.parent / "HEAD").is_file():
                    pending.append(config.parent)
    return found


def _git_ok(result: subprocess.CompletedProcess[Any], what: str) -> None:
    if result.returncode == 0:
        return
    err = result.stderr or ""
    if isinstance(err, bytes):
        err = err.decode("utf-8", "replace")
    raise SimError(f"{what} failed: {err.strip()[-400:]}")


def _link_leaves(member_name: str, target: str) -> bool:
    """Whether a link at ``member_name`` with ``target`` points outside the directory the archive is extracted to."""
    if target.startswith("/"):
        return True
    depth = len(PurePosixPath(member_name).parent.parts)
    for part in PurePosixPath(target).parts:
        if part == "..":
            depth -= 1
            if depth < 0:
                return True
        elif part != ".":
            depth += 1
    return False


def _extract(blob: bytes, dest: Path) -> list[str]:
    """Extract a ``git archive`` tar into ``dest``; return the links that were left out.

    An upstream tree may hold a link to an absolute path or to a path above its own root (a ROS workspace's
    ``CMakeLists.txt`` -> ``/opt/ros/...``). Such a link is not created: it would point at the host's files from
    the export. It is returned so the build can report it.
    """
    try:
        tar = tarfile.open(fileobj=io.BytesIO(blob), mode="r:")
    except tarfile.TarError as exc:
        raise SimError(f"git archive is not a tar: {exc}") from exc
    left_out: list[str] = []
    with tar:
        members = []
        for member in tar.getmembers():
            if member.name.startswith("/") or ".." in PurePosixPath(member.name).parts:
                raise SimError(f"git archive member {member.name!r} leaves the export directory")
            if (member.issym() or member.islnk()) and _link_leaves(member.name, member.linkname):
                left_out.append(f"{member.name} -> {member.linkname}")
                continue
            members.append(member)
        dest.mkdir(parents=True, exist_ok=True)
        try:
            try:
                tar.extractall(dest, members=members, filter="data")
            except TypeError:  # Python 3.10 has no extractall filter
                tar.extractall(dest, members=members)
        except (tarfile.TarError, OSError) as exc:
            raise SimError(f"the export cannot be extracted: {exc}") from exc
    return left_out


def _gitlinks(clone: Path, commit: str) -> list[tuple[str, str]]:
    # -r: a submodule lives at any depth of the tree (robohive/simhive/Adroit); without it only top-level
    # gitlinks are listed and every other submodule is exported as an empty directory.
    result = _git(clone, "ls-tree", "-r", commit)
    _git_ok(result, f"git ls-tree {commit[:12]} in {clone}")
    found = []
    for line in str(result.stdout).splitlines():
        meta, sep, path = line.partition("\t")
        parts = meta.split()
        if sep and len(parts) >= 3 and parts[0] == "160000":
            found.append((path, parts[2]))
    return found


def _export_submodules(clone: Path, commit: str, dest: Path, depth: int) -> list[str]:
    left_out: list[str] = []
    if depth > _MAX_SUBMODULE_DEPTH:
        return left_out
    for path, gitlink in _gitlinks(clone, commit):
        checkout = clone / path
        if not (checkout / ".git").exists():
            continue
        head = _git(checkout, "rev-parse", "HEAD")
        _git_ok(head, f"git rev-parse in submodule {path}")
        if str(head.stdout).strip() != gitlink:
            raise SimError(
                f"submodule {path} is checked out at {str(head.stdout).strip()[:12] or '?'}, "
                f"not its gitlink {gitlink[:12]}"
            )
        target = dest / path
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        archive = _git_archive(checkout, gitlink)
        _git_ok(archive, f"git archive of submodule {path}")
        left_out += [f"{path}/{item}" for item in _extract(archive.stdout or b"", target)]
        left_out += [f"{path}/{item}" for item in _export_submodules(checkout, gitlink, target, depth + 1)]
    return left_out


def export_source(clone: Path, commit: str, dest: Path) -> list[str]:
    """Replace ``dest`` with ``git archive`` of ``commit`` and checked-out submodules, two levels deep.

    Returns the links of the tree that were left out because they point outside it (:func:`_extract`).
    """
    if dest.is_symlink():
        dest.unlink()
    elif dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    archive = _git_archive(clone, commit)
    _git_ok(archive, f"git archive {commit[:12]} in {clone}")
    left_out = _extract(archive.stdout or b"", dest)
    return left_out + _export_submodules(clone, commit, dest, 1)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return document if isinstance(document, dict) else None


def _write_json(path: Path, document: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _reusable(existing: Mapping[str, Any] | None, planned: Mapping[str, Any]) -> bool:
    if not isinstance(existing, Mapping) or existing.get("ok") is not True:
        return False
    same = (
        existing.get("record_digest") == planned["record_digest"]
        and existing.get("image") == planned["image"]["tag"]
        and existing.get("upstream_commit") == planned["upstream_commit"]
    )
    return bool(same) and _has_interpreter(Path(planned["paths"]["env"]))


def _ensure_dirs(planned: Mapping[str, Any]) -> None:
    home = Path(planned["paths"]["home"])
    for relative in ("src", "env", "state", "cache/uv", "build"):
        (home / relative).mkdir(parents=True, exist_ok=True)


def _image_present(runtime: str, tag: str) -> bool:
    result = start_process([runtime, "image", "inspect", "--format", "{{.Id}}", tag],
                           capture_output=True, text=True)
    return result.returncode == 0


def _build_image(runtime: str, planned: Mapping[str, Any]) -> None:
    image = planned["image"]
    if _image_present(runtime, image["tag"]):
        return
    result = start_process(
        [runtime, "build", "--platform", image["platform"], "-t", image["tag"], "-"],
        input=str(image["dockerfile"]).encode("utf-8"), capture_output=True,
    )
    if result.returncode != 0:
        err = result.stderr or b""
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        raise SimError(f"image build failed for {image['tag']}: {err.strip()[-500:]}")


def _freeze_diff(text: str, resolved: Sequence[Any]) -> list[str]:
    got = set()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            got.add(line)
    want = {str(item).strip() for item in resolved if str(item).strip()}
    warnings = [f"installed but not in the record: {item}" for item in sorted(got - want)]
    warnings += [f"recorded but not installed: {item}" for item in sorted(want - got)]
    return warnings


def _parse_report(text: str) -> dict[str, Any] | None:
    raw = text.strip()
    if not raw:
        return None
    try:
        document = json.loads(raw)
    except ValueError:
        start = raw.find("{")
        if start < 0:
            return None
        try:
            document, _end = json.JSONDecoder().raw_decode(raw[start:])
        except ValueError:
            return None
    if isinstance(document, dict) and isinstance(document.get("report"), dict):
        return document["report"]
    return document if isinstance(document, dict) else None


def _failure(planned: Mapping[str, Any], step: str, message: str, output: str = "") -> None:
    log = Path(planned["paths"]["log"])
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(output if output.endswith("\n") or not output else output + "\n", encoding="utf-8")
    if not log.read_text(encoding="utf-8").strip():
        log.write_text(message + "\n", encoding="utf-8")
    _write_json(Path(planned["paths"]["build_record"]), {
        "ok": False,
        "package": planned["package"],
        "package_dir": planned["package_dir"],
        "slug": planned["slug"],
        "record_digest": planned["record_digest"],
        "image": planned["image"]["tag"],
        "platform": planned["image"]["platform"],
        "upstream_commit": planned["upstream_commit"],
        "built_at": _now(),
        "step": step,
        "error": message,
        "log": str(log),
        "warnings": [],
        "gate": None,
    })
    raise SimError(message)


def _output(result: subprocess.CompletedProcess[Any]) -> str:
    parts = []
    for item in (result.stdout, result.stderr):
        if not item:
            continue
        parts.append(item if isinstance(item, str) else item.decode("utf-8", "replace"))
    return "".join(parts)


def fetch_command(package_dir: Path) -> str:
    """The command that fetches the clone. This module never runs it."""
    return "python3 tools/fetch_clone.py " + shlex.quote(str(Path(package_dir).resolve()))


def _require_clone(planned: Mapping[str, Any], package_dir: Path) -> Path:
    clone = Path(planned["clone"])
    commit = str(planned["upstream_commit"])
    if not clone.exists():
        _failure(planned, "clone",
                 f"the upstream clone {clone} is missing. Fetch it at the pinned commit with:\n"
                 f"{fetch_command(package_dir)}")
    if not clone.is_dir():
        _failure(planned, "clone", f"the upstream clone {clone} is not a directory")
    head = _git(clone, "rev-parse", "HEAD")
    if head.returncode != 0 or str(head.stdout).strip() != commit:
        _failure(planned, "clone",
                 f"{clone} is at {str(head.stdout).strip()[:12] or '?'}, not the record's commit {commit}. "
                 f"{fetch_command(package_dir)} does not reset an existing clone.")
    return clone


def _clone_changes(clone: Path) -> list[str]:
    """Tracked files of the clone that differ from its HEAD, as warnings.

    The export is ``git archive`` of the pinned commit, so the environment never contains them. The gate and the
    endpoint read the mounted clone; the gate applies its own rule to the paths a package uses and refuses a
    package that relies on a modified one. A changed file elsewhere (a mesh that an LFS filter or a line-ending
    setting rewrote) does not stop the build.
    """
    status = _git(clone, "status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:
        return [f"git status failed in {clone}; local changes of the clone are unknown"]
    changed = [line[3:].strip() for line in str(status.stdout).splitlines() if line.strip()]
    if not changed:
        return []
    shown = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
    return [f"the clone {clone} has local changes ({shown}); the export uses the pinned commit, the gate decides "
            "about the paths the package reads"]


def _require_source(planned: Mapping[str, Any], source: Path) -> None:
    commit = str(planned["upstream_commit"])
    if not source.is_dir():
        _failure(planned, "export", f"--source {source} is not a directory")
    verified = _git(source, "rev-parse", "--verify", f"{commit}^{{commit}}")
    if verified.returncode != 0 or str(verified.stdout).strip() != commit:
        _failure(planned, "export", f"--source {source} does not hold commit {commit}")


def _byte_limit(value: Any, default: int, flag: str) -> int:
    if value is None:
        return default
    if type(value) is not int or value < 1:
        raise SimUsage(f"{flag} must be an integer of at least 1")
    return value


def _fetch_declared(planned: Mapping[str, Any], src: Path, warnings: list[str], *,
                    max_lfs_bytes: int, max_asset_bytes: int) -> None:
    """git-lfs objects and assets named by the plan. A record with neither makes no request.

    Pointer files in an export whose record has no ``lfs`` are left as they are and counted in a warning.
    Declared totals above the caps fail before any download. A digest or size mismatch fails the build and
    leaves the pointer file untouched, because objects are copied only after every one has been checked.
    """
    lfs = planned.get("lfs")
    if not isinstance(lfs, Mapping):
        pointers = _iter_pointers(src)
        if pointers:
            warnings.append(
                f"the export has {len(pointers)} git-lfs pointer files; "
                "the record has no environment.lfs, so they were left as pointers"
            )
    else:
        declared_objects = int(lfs["objects"])
        declared_bytes = int(lfs["bytes"])
        if declared_bytes > max_lfs_bytes:
            _failure(planned, "lfs",
                     f"git-lfs objects are {declared_bytes} bytes, above the limit of {max_lfs_bytes}")
        repo = lfs.get("repo_url")
        if not isinstance(repo, str) or not repo:
            _failure(planned, "lfs", "environment.lfs needs upstream.repo_url")
        try:
            fetched = fetch_lfs(src, repo, Path(planned["paths"]["cache_lfs"]), max_bytes=max_lfs_bytes,
                                local_stores=lfs_stores(planned["clone"]))
        except SimError as exc:
            _failure(planned, "lfs", str(exc))
        if fetched["objects"] != declared_objects or fetched["bytes"] != declared_bytes:
            _failure(
                planned, "lfs",
                "lfs totals differ: the record says "
                f"{declared_objects} objects, {declared_bytes} bytes; "
                f"the tree has {fetched['objects']} objects, {fetched['bytes']} bytes",
            )
    assets = planned.get("assets")
    if isinstance(assets, Mapping):
        declared = int(assets["bytes"])
        if declared > max_asset_bytes:
            _failure(planned, "assets",
                     f"assets declare {declared} bytes, above the limit of {max_asset_bytes}")
        try:
            fetch_assets(list(assets["items"]), Path(planned["paths"]["assets"]),
                         Path(planned["paths"]["cache_assets"]), max_bytes=max_asset_bytes)
        except SimError as exc:
            _failure(planned, "assets", str(exc))


def build(package_dir: str | Path, *, home: str | Path | None = None, runtime: str | None = None,
          source: str | Path | None = None, rebuild: bool = False,
          max_lfs_bytes: int = DEFAULT_MAX_LFS_BYTES,
          max_asset_bytes: int = DEFAULT_MAX_ASSET_BYTES) -> dict[str, Any]:
    """Export, install and gate the package. A failed step leaves ``build/<slug>.json`` with ``ok`` false.

    An environment already built for this record digest, image and commit is kept, unless ``rebuild`` is set.
    ``uv pip freeze`` differences are warnings. A gate that passes with a different stable digest is still a
    successful build and is reported as ``passed, digest differs``. A record with ``lfs`` or ``assets`` downloads
    those bytes on the host after the export and before the install. A record with neither does not.
    """
    max_lfs_bytes = _byte_limit(max_lfs_bytes, DEFAULT_MAX_LFS_BYTES, "--max-lfs-bytes")
    max_asset_bytes = _byte_limit(max_asset_bytes, DEFAULT_MAX_ASSET_BYTES, "--max-asset-bytes")
    package_dir = Path(package_dir).resolve()
    planned = plan(package_dir, home=home, runtime=runtime, source=source)
    runtime_name = require_runtime(runtime)
    _ensure_dirs(planned)
    existing = _read_json(Path(planned["paths"]["build_record"]))
    if not rebuild and _reusable(existing, planned):
        _build_image(runtime_name, planned)
        _note(f"mhs sim: {planned['package']} is already built ({planned['image']['tag']})")
        return dict(existing or {})
    src = Path(planned["paths"]["src"])
    env_dir = Path(planned["paths"]["env"])
    if src.exists() or src.is_symlink():
        if src.is_symlink() or src.is_file():
            src.unlink()
        else:
            shutil.rmtree(src)
    if env_dir.exists() or env_dir.is_symlink():
        if env_dir.is_symlink() or env_dir.is_file():
            env_dir.unlink()
        else:
            shutil.rmtree(env_dir)
    env_dir.mkdir(parents=True)
    clone_notes = _clone_changes(_require_clone(planned, package_dir))
    export_from = Path(planned["clone"])
    if source:
        export_from = Path(source).expanduser().resolve()
        _require_source(planned, export_from)
    left_out: list[str] = []
    try:
        left_out = export_source(export_from, str(planned["upstream_commit"]), src)
    except (SimError, OSError) as exc:
        _failure(planned, "export", str(exc))
    fetch_warnings: list[str] = []
    _fetch_declared(planned, src, fetch_warnings, max_lfs_bytes=max_lfs_bytes, max_asset_bytes=max_asset_bytes)
    lock = _load_lock(package_dir, None)
    constraints = lock.get("environment", {}).get("constraints") or []
    text = "\n".join(str(item) for item in constraints)
    Path(planned["paths"]["constraints"]).write_text(text + ("\n" if text else ""), encoding="utf-8")
    (src / ".mhs-sim-install.sh").write_text(planned["install"]["script"], encoding="utf-8")
    try:
        _build_image(runtime_name, planned)
    except SimError as exc:
        _failure(planned, "image", str(exc))
    installed = start_process(planned["install"]["argv"], capture_output=True, text=True)
    if installed.returncode != 0:
        _failure(planned, "install", f"install exited {installed.returncode}", _output(installed))
    if not _has_interpreter(env_dir):
        _failure(planned, "install", "the install container did not create /env/bin/python", _output(installed))
    warnings = list(planned.get("warnings") or [])
    warnings.extend(fetch_warnings)
    warnings.extend(clone_notes)
    warnings.extend(f"left out of the export, a link that points outside the tree: {item}" for item in left_out)
    warnings.extend(_freeze_diff(installed.stdout or "", lock.get("environment", {}).get("resolved") or []))
    for item in warnings:
        _note(f"mhs sim: warning: {item}")
    gated = start_process(planned["gate"]["argv"], capture_output=True, text=True)
    report = _parse_report(gated.stdout or "")
    if gated.returncode != 0 or not isinstance(report, dict) or report.get("passed") is not True:
        why = f"the gate exited {gated.returncode}"
        if isinstance(report, dict) and report.get("failed"):
            why += " (failed " + ", ".join(str(item) for item in report["failed"]) + ")"
        _failure(planned, "gate", why, _output(gated))
    from .driver.check import stable_digest

    actual = stable_digest(report)
    recorded = (lock.get("gate") or {}).get("digest") if isinstance(lock.get("gate"), Mapping) else None
    note = "passed" if actual == recorded else "passed, digest differs"
    if note != "passed":
        _note(f"mhs sim: passed, digest differs (record {recorded}, this run {actual})")
    document = {
        "ok": True,
        "package": planned["package"],
        "package_dir": planned["package_dir"],
        "slug": planned["slug"],
        "record_digest": planned["record_digest"],
        "image": planned["image"]["tag"],
        "platform": planned["image"]["platform"],
        "upstream_commit": planned["upstream_commit"],
        "built_at": _now(),
        "step": None,
        "error": None,
        "log": None,
        "warnings": warnings,
        "graphics": planned.get("graphics"),
        "asset_bytes": int(planned["assets"]["bytes"]) if isinstance(planned.get("assets"), Mapping) else 0,
        "lfs_bytes": int(planned["lfs"]["bytes"]) if isinstance(planned.get("lfs"), Mapping) else 0,
        "gate": {
            "exit_code": gated.returncode,
            "passed": True,
            "digest": actual,
            "recorded_digest": recorded,
            "note": note,
        },
    }
    _write_json(Path(planned["paths"]["build_record"]), document)
    return document


def _built_for_serve(planned: Mapping[str, Any]) -> dict[str, Any]:
    path = Path(planned["paths"]["build_record"])
    built = _read_json(path)
    package = planned["package"]
    if built is None:
        raise SimError(f"no built environment for {package}. Run: python3 -m mhs sim build {package}")
    if built.get("record_digest") != planned["record_digest"]:
        raise SimError(f"the built environment of {package} is for a different record digest. "
                       "Run mhs sim build again.")
    if built.get("ok") is not True:
        extra = f": {built.get('error')}" if built.get("error") else ""
        log = f" (log {built.get('log')})" if built.get("log") else ""
        raise SimError(f"the last build of {package} failed{extra}{log}")
    if built.get("image") != planned["image"]["tag"] or built.get("upstream_commit") != planned["upstream_commit"]:
        raise SimError(f"the built environment of {package} does not match this record's image or commit. "
                       "Run mhs sim build again.")
    return built


def serve(package_dir: str | Path, *, home: str | Path | None = None, runtime: str | None = None,
          mode: str = "stdio", state_dir: str | Path | None = None, site_limits: str | Path | None = None,
          cpus: str = "2", memory: str = "2500m", artifacts: bool = False) -> int:
    """Replace this process with the serve container. Refuses a stale record or a build that is not current."""
    package_dir = Path(package_dir).resolve()
    if site_limits is not None and not Path(site_limits).expanduser().is_file():
        raise SimUsage(f"--site-limits {site_limits} is not a file")
    document = _load_lock(package_dir, None)
    reasons = staleness(package_dir, document)
    if reasons:
        raise SimError("the simulator record is stale: " + "; ".join(reasons))
    planned = plan(package_dir, document, home=home, runtime=runtime, mode=mode, state_dir=state_dir,
                   site_limits=site_limits, cpus=cpus, memory=memory, artifacts=artifacts)
    _built_for_serve(planned)
    if not _has_interpreter(Path(planned["paths"]["env"])):
        raise SimError(f"the built environment of {planned['package']} has no interpreter. Run mhs sim build again.")
    clone = Path(planned["clone"])
    if not clone.is_dir():
        raise SimError(f"the upstream clone {clone} is missing. Fetch it at the pinned commit with:\n"
                       f"{fetch_command(package_dir)}")
    runtime_name = require_runtime(runtime)
    Path(planned["paths"]["state"]).mkdir(parents=True, exist_ok=True)
    argv = planned["serve"]["argv"]
    if argv[0] != runtime_name:
        argv = [runtime_name, *argv[1:]]
    try:
        start_process(argv, replace=True)
    except OSError as exc:
        raise SimError(f"cannot start {runtime_name}: {exc}") from exc
    return 0


def _remove_path(path: Path) -> bool:
    if path.is_symlink() or path.is_file():
        path.unlink()
        return True
    if path.is_dir():
        shutil.rmtree(path)
        return True
    return False


def _positive_or_zero(value: Any) -> int:
    return value if type(value) is int and value >= 0 else 0


def _assets_in_place(root: Path, items: Sequence[Mapping[str, Any]]) -> bool:
    if not items or root.is_symlink() or not root.is_dir():
        return False
    for item in items:
        path = root.joinpath(*PurePosixPath(str(item.get("path"))).parts)
        if item.get("unpack"):
            if path.is_symlink() or not path.is_dir():
                return False
        elif path.is_symlink() or not path.is_file():
            return False
    return True


def _fetch_status(home: Path, slug: str, lock: Mapping[str, Any] | None,
                  built: Mapping[str, Any] | None) -> dict[str, Any]:
    """``graphics``, and whether the recorded assets and git-lfs objects are on disk, with their bytes."""
    settings = run_settings(lock) if isinstance(lock, Mapping) else None
    if settings is not None:
        graphics = settings["graphics"]
        asset_items = settings["assets"]
        asset_bytes = sum(int(item["bytes"]) for item in asset_items) if asset_items else 0
        lfs = settings["lfs"]
        lfs_bytes = int(lfs["bytes"]) if isinstance(lfs, Mapping) else 0
        lfs_declared = isinstance(lfs, Mapping)
    else:
        graphics = built.get("graphics") if isinstance(built, Mapping) else None
        if graphics != "vulkan":
            graphics = None
        asset_bytes = _positive_or_zero(built.get("asset_bytes") if isinstance(built, Mapping) else 0)
        lfs_bytes = _positive_or_zero(built.get("lfs_bytes") if isinstance(built, Mapping) else 0)
        asset_items = []
        lfs_declared = lfs_bytes > 0
    if asset_items:
        assets_ready = _assets_in_place(home / "assets" / slug, asset_items)
    else:
        assets_ready = False
    src = home / "src" / slug
    if lfs_declared and lfs_bytes and src.is_dir() and not src.is_symlink():
        lfs_ready = not _iter_pointers(src)
    else:
        lfs_ready = False
    return {
        "graphics": graphics,
        "assets": {"in_place": assets_ready, "bytes": asset_bytes},
        "lfs": {"in_place": lfs_ready, "bytes": lfs_bytes},
    }


def list_environments(home: str | Path | None = None) -> list[dict[str, Any]]:
    """Built environments: the record digest, and whether it is still the package's record.

    Each row also carries ``graphics`` and whether the recorded assets and git-lfs objects are in place,
    with the byte totals the record declares. Listing reads the disk only.
    """
    root = _home(home)
    directory = root / "build"
    if not directory.is_dir():
        return []
    rows = []
    empty_fetch = {"graphics": None, "assets": {"in_place": False, "bytes": 0},
                   "lfs": {"in_place": False, "bytes": 0}}
    for path in sorted(directory.glob("*.json")):
        document = _read_json(path)
        if document is None:
            rows.append({"package": path.stem, "slug": path.stem, "ok": False, "matches": False,
                         "record_digest": None, "error": f"{path.name} is not a build record", **empty_fetch})
            continue
        package_dir = Path(document["package_dir"]) if isinstance(document.get("package_dir"), str) else None
        if package_dir is None or not package_dir.is_dir():
            package = document.get("package")
            package_dir = resolve_package(package) if isinstance(package, str) else None
        lock = read_sim_lock(package_dir) if package_dir is not None and package_dir.is_dir() else None
        matches = lock is not None and record_digest(lock) == document.get("record_digest")
        slug = str(document.get("slug") or path.stem)
        rows.append({
            "package": document.get("package") or path.stem,
            "slug": slug,
            "ok": document.get("ok") is True,
            "record_digest": document.get("record_digest"),
            "image": document.get("image"),
            "upstream_commit": document.get("upstream_commit"),
            "built_at": document.get("built_at"),
            "matches": matches,
            "stale": staleness(package_dir, lock) if lock is not None and package_dir is not None else [],
            **_fetch_status(root, slug, lock, document),
        })
    return rows


def _kept_lines(state: Path | str, home_path: Path) -> str:
    return (f"kept {state} (it holds the e-stop latch and the evidence chain; remove it yourself if you mean to)\n"
            f"kept {home_path / 'cache' / 'lfs'} and {home_path / 'cache' / 'assets'} "
            "(downloaded objects stay in the cache)")


def remove(package_dir: str | Path, *, home: str | Path | None = None) -> str:
    """Remove ``src``, ``env``, ``assets/<slug>`` and the build record. State and the download caches stay."""
    package_dir = Path(package_dir).resolve()
    planned = plan(package_dir, home=home)
    home_path = Path(planned["paths"]["home"])
    removed = []
    for key in ("src", "env"):
        if _remove_path(Path(planned["paths"][key])):
            removed.append(key)
    if _remove_path(home_path / "assets" / planned["slug"]):
        removed.append("assets")
    for name in (f"{planned['slug']}.json", f"{planned['slug']}.log", f"{planned['slug']}.constraints.txt"):
        if _remove_path(home_path / "build" / name):
            removed.append(name)
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return f"removed {what} for {planned['package']}\n" + _kept_lines(planned["paths"]["state"], home_path)


def _remove_leftover(name: str, home: str | Path | None, missing: BaseException) -> str:
    """Remove ``src``, ``env`` and the build record of a package id whose directory is gone.

    ``rm`` still has to be able to drop an environment after the package itself was removed. The state
    directory is kept, as in :func:`remove`.
    """
    home_path = _home(home)
    slug = _slug(name.strip().strip("/"))
    src = home_path / "src" / slug
    env_dir = home_path / "env" / slug
    assets = home_path / "assets" / slug
    record = home_path / "build" / f"{slug}.json"
    present = (record.is_file() or src.exists() or src.is_symlink() or env_dir.exists() or env_dir.is_symlink()
               or assets.exists() or assets.is_symlink())
    if not slug or slug in (".", "..") or not present:
        raise missing
    removed = []
    for label, path in (("src", src), ("env", env_dir), ("assets", assets)):
        if _remove_path(path):
            removed.append(label)
    for filename in (f"{slug}.json", f"{slug}.log", f"{slug}.constraints.txt"):
        if _remove_path(home_path / "build" / filename):
            removed.append(filename)
    state = home_path / "state" / slug
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return f"removed {what} for {name}\n" + _kept_lines(state, home_path)


def resolve_target(target: str) -> Path:
    """A driver directory, as ``mhs serve`` resolves a market package: an existing path, or a market id or name."""
    path = Path(target)
    if not path.is_absolute():
        path = Path.cwd() / path
    if path.exists():
        return path.resolve()
    found = resolve_package(target)
    if found is None:
        raise SimUsage(f"{target} is neither a driver directory nor a market package (mhs market search <words>)")
    return found.resolve()


def execute(args: Any) -> int:
    """Run one ``mhs sim`` subcommand. :class:`SimUsage` and :class:`SimError` propagate to the CLI."""
    command = getattr(args, "sim_command", None)
    if command not in {"plan", "build", "serve", "list", "rm"}:
        raise SimUsage("mhs sim needs a command: plan, build, serve, list, rm")
    home = getattr(args, "home", None)
    runtime = getattr(args, "runtime", None)
    as_json = bool(getattr(args, "json", False))
    if command == "list":
        rows = list_environments(home)
        if as_json:
            print(json.dumps({"environments": rows}, indent=2, sort_keys=True))
        elif not rows:
            print("no built simulator environments")
        else:
            for row in rows:
                state = "ok" if row.get("ok") else "failed"
                match = "matches" if row.get("matches") else "differs"
                line = f"{row.get('package')}  {state}  {row.get('record_digest') or '-'}  {match}"
                extras = []
                if row.get("graphics") == "vulkan":
                    extras.append("vulkan")
                assets = row.get("assets") if isinstance(row.get("assets"), Mapping) else {}
                if assets.get("bytes"):
                    extras.append("assets " + ("ready" if assets.get("in_place") else "missing"))
                lfs = row.get("lfs") if isinstance(row.get("lfs"), Mapping) else {}
                if lfs.get("bytes"):
                    extras.append("lfs " + ("ready" if lfs.get("in_place") else "missing"))
                if extras:
                    line += "  " + "  ".join(extras)
                print(line)
        return 0
    if command == "rm":
        try:
            package = resolve_target(args.package)
        except SimUsage as exc:
            print(_remove_leftover(str(args.package), home, exc))
            return 0
        print(remove(package, home=home))
        return 0
    package = resolve_target(args.package)
    if command == "plan":
        planned = plan(package, home=home, runtime=runtime, source=getattr(args, "source", None))
        print(json.dumps(planned, indent=2, sort_keys=True) if as_json else format_plan(planned))
        return 0
    if command == "build":
        document = build(package, home=home, runtime=runtime, source=getattr(args, "source", None),
                         rebuild=bool(getattr(args, "rebuild", False)),
                         max_lfs_bytes=_byte_limit(getattr(args, "max_lfs_bytes", None), DEFAULT_MAX_LFS_BYTES,
                                                   "--max-lfs-bytes"),
                         max_asset_bytes=_byte_limit(getattr(args, "max_asset_bytes", None),
                                                     DEFAULT_MAX_ASSET_BYTES, "--max-asset-bytes"))
        if as_json:
            print(json.dumps(document, indent=2, sort_keys=True))
        else:
            note = ((document.get("gate") or {}) if isinstance(document.get("gate"), dict) else {}).get("note") or ""
            print(f"{document.get('package')}: {'ok' if document.get('ok') else 'failed'} {note}".rstrip())
        return 0 if document.get("ok") else 1
    stdio = bool(getattr(args, "stdio", False))
    mcp = bool(getattr(args, "mcp", False))
    artifacts = bool(getattr(args, "artifacts", False))
    if stdio and mcp:
        raise SimUsage("choose one of --stdio and --mcp")
    if artifacts and not mcp:
        raise SimUsage("--artifacts is refused with --stdio; pass --mcp --artifacts")
    return serve(package, home=home, runtime=runtime, mode="mcp" if mcp else "stdio",
                 state_dir=getattr(args, "state_dir", None), site_limits=getattr(args, "site_limits", None),
                 cpus=str(getattr(args, "cpus", None) or "2"), memory=str(getattr(args, "memory", None) or "2500m"),
                 artifacts=artifacts)
