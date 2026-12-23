"""Build and serve a simulator package on the upstream its ``sim.lock.json`` records.

``plan`` turns a package directory and its record into the image, the install script and the container
arguments of install, the gate and ``serve``. It starts no process and writes nothing, including when a task
card names a fetched companion: the mount path comes from the card and the lock file, and planning does not
build an upstream tree. ``build`` exports the pinned commit, installs it in a container that has a network, and
runs the gate in a container that has none. ``serve`` replaces this process with that gate's container, so
stdin, stdout and signals pass straight through. Nothing listens on a network port. Progress and warnings go
to stderr. A ROS ``serve`` publishes the deployment bytes and the entry script as immutable files named by
the SHA-256 of their contents (``build/inputs/<sha256>.json`` and ``build/inputs/<sha256>.sh``), then replaces
this process with the container, the same way a non-ROS ``serve`` does. A container command has no timeout.
One ``build`` or ``record`` of a package runs in a home at a time. The lock is an advisory lock on the open
descriptor of ``build/<slug>.lock`` (``fcntl.flock``, or ``msvcrt.locking`` where fcntl is absent). The kernel
releases it when the process exits, so there is no stale lock to take over.

The home directory is ``$MHS_SIM_HOME`` or ``~/.mhs/sim`` (``--home`` overrides): ``src/<slug>``, ``env/<slug>``,
``state/<slug>``, ``assets/<slug>``, ``cache/uv``, ``cache/lfs``, ``cache/assets``, ``build/<slug>.json`` and
``build/inputs/``. ``<slug>`` is the package id with ``/`` replaced by ``__``. The state directory holds the
e-stop latch and the evidence chain; ``rm`` never removes it, and it leaves the lfs and asset caches and the
immutable inputs in place.

Decisions the record does not spell out: the image is ``python:<minor>-slim-bookworm`` taken from
``environment.python`` (a patch version uses its minor), or ``python:<minor>-slim-trixie`` when ``graphics`` is
``vulkan``; the tag adds ``-amd64`` for ``linux/amd64``, ``-vulkan`` for that graphics mode and ``-x11`` for a
display, then 12 hex digits of the Dockerfile; ``build_env`` is passed through and never inferred from
``git describe``; a clone with modified tracked files is a warning, because the export is ``git archive`` of the
commit; ``--rebuild`` and a build for a different record digest, image or commit start from an empty ``src``
and ``env``. A record with ``lfs`` or ``assets`` is the only ``build`` that uses the host network, and only to
download the bytes the record names. ``plan``, ``serve``, ``list`` and ``rm`` do not.

A record with ``environment.ros`` uses ``ros:<distro>-ros-base`` instead (Humble or Jazzy; ROS 1 Noetic is out of
scope because its interpreter is Python 3.8). Its tag is ``openmhs-sim:ros-<distro>-<platform>-<12 hex>``, with
the platform's slash written as a dash (``linux-arm64``), so an image is reused only for the platform it was
built for. The workspace is built with colcon in a container that has no network, then the pip commands run in
``/env/venv`` in a container that has one. The gate and serve containers source the ROS and workspace setups with the saved protocol descriptor closed for
those files and their children, start the recorded processes and rosbridge on ``127.0.0.1``, and exec the gate or
``mhs serve`` only after the ready topics are listed. ``{src}`` and ``{ws}`` in a process argument expand to
``/src`` and ``/env/ws``.
"""
from __future__ import annotations

import copy
import errno
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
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
from .sim_deployment import SIM_DEPLOYMENT_FILE
from .sim_lock import (
    SIM_LOCK_FILE,
    SIM_LOCK_SCHEMA,
    ROS_DISTROS,
    check_record,
    container_asset_mount,
    deployment_file_digest,
    expand_ros_word,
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
    "record",
    "record_digest",
    "remove",
    "ros_dockerfile",
    "ros_entry_script",
    "ros_image_tag",
    "ros_install_script",
    "ros_workspace_script",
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
#: Image defaults. Gate and serve runs can select EGL through ``run_env``.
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
_XVFB = ("xvfb-run", "-a", "-s", "-screen 0 1280x1024x24")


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


def ros_dockerfile(distro: str, system_packages: Sequence[str] | None = None) -> str:
    """The ROS image. ``system_packages`` come first, then rosbridge, a venv, pip and colcon.

    The tag is :func:`ros_image_tag`. ``python3-pip`` is on the image because the install step runs
    ``python -m pip`` inside the venv; the image does not install uv.
    """
    known = ROS_DISTROS.get(distro)
    if known is None:
        raise SimUsage(
            f"environment.ros.distro {distro!r} is not humble or jazzy "
            "(ROS 1 Noetic is out of scope: its interpreter is Python 3.8)"
        )
    extra = [
        f"ros-{distro}-rosbridge-suite",
        "python3-venv",
        "python3-pip",
        "python3-colcon-common-extensions",
    ]
    names: list[str] = []
    for item in [*(system_packages or []), *extra]:
        if item not in names:
            names.append(item)
    lines = [
        f"FROM {known['base_image']}",
        "RUN apt-get update \\",
        " && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \\",
    ]
    for name in names:
        lines.append(f"      {name} \\")
    lines.append(" && rm -rf /var/lib/apt/lists/*")
    lines.append("")
    return "\n".join(lines)


def ros_image_tag(distro: str, dockerfile: str, platform: str) -> str:
    """``openmhs-sim:ros-<distro>-<platform>-<12 hex of the Dockerfile>``.

    ``platform`` is ``linux/arm64`` or ``linux/amd64``. The slash becomes a dash because a Docker tag cannot
    contain one. A tag is present only for the platform it names, so reuse does not cross architectures.
    """
    if platform not in ("linux/arm64", "linux/amd64"):
        raise SimUsage(f"environment.platform {platform!r} is not linux/arm64 or linux/amd64")
    digest = hashlib.sha256(dockerfile.encode("utf-8")).hexdigest()[:12]
    return f"openmhs-sim:ros-{distro}-{platform.replace('/', '-')}-{digest}"


def ros_install_script(commands: Sequence[str]) -> str:
    """The pip step of a ROS record: a venv that sees the image's packages, then the record's pip commands.

    Freeze stays on stdout, as :func:`install_script` does, so the build can read the installed list. The
    same pip restrictions apply.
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

    emit("python3 -m venv --system-site-packages /env/venv >&2",
         "python3 -m venv --system-site-packages /env/venv")
    for command in commands:
        if not isinstance(command, str) or not command.strip():
            raise SimUsage("environment.install has an empty command")
        try:
            words = shlex.split(command)
        except ValueError as exc:
            raise SimUsage(f"environment.install command cannot be parsed: {command!r} ({exc})") from exc
        if len(words) < 3 or words[0] != "pip" or words[1] != "install":
            raise SimUsage(f"environment.install command is refused (only `pip install ...` is run): {command!r}")
        _checked_pip_args(command, words[2:])
        argv = ["/env/venv/bin/python", "-m", "pip", "install", "-c", "/constraints.txt", *words[2:]]
        emit(" ".join(shlex.quote(part) for part in argv) + " >&2", " ".join(argv))
    emit("/env/venv/bin/python -m pip freeze", "/env/venv/bin/python -m pip freeze")
    lines.append("")
    return "\n".join(lines)


def ros_workspace_script(distro: str, packages: Sequence[str], *, ros_setup: str | None = None) -> str:
    """Build the workspace with no network. The script sources only the distribution: ``/env/ws`` does not exist yet."""
    setup = ros_setup or f"/opt/ros/{distro}/setup.sh"
    argv = [
        "colcon", "build", "--merge-install", "--base-paths", "/src",
        "--install-base", "/env/ws", "--build-base", "/tmp/build",
        "--packages-up-to", *[str(item) for item in packages],
    ]
    return "\n".join([
        "#!/bin/sh",
        "set -eu",
        "set +u",
        f". {shlex.quote(setup)}",
        "set -u",
        "exec " + " ".join(shlex.quote(part) for part in argv),
        "",
    ])


def _octal_bytes(word: str) -> str:
    """Octal text of every UTF-8 byte of ``word``. A code point is not a byte."""
    return "".join(f"\\{byte:03o}" for byte in str(word).encode("utf-8"))


def _printf_word(word: str) -> str:
    """One ``printf '%b'`` that writes ``word`` decoded, for a file ``grep`` reads as text.

    Topic names are matched as lines. Argv uses :func:`_argv_file_lines`, which keeps the octal text literal
    so one word stays one argument.
    """
    return f"printf '%b\\n' '{_octal_bytes(word)}'"


def _argv_file_lines(path: str, argv: Sequence[str]) -> list[str]:
    """One literal octal line per argv word. The reader decodes each line into one argument."""
    quoted = shlex.quote(path)
    lines = [f": > {quoted}"]
    for word in argv:
        lines.append(f"printf '%s\\n' '{_octal_bytes(str(word))}' >> {quoted}")
    return lines


def ros_entry_script(distro: str, processes: Sequence[Sequence[str]], *, port: int, topics: Sequence[str],
                     timeout_s: int, command: Sequence[str], ros_setup: str | None = None,
                     ws_setup: str | None = None, log_dir: str = "/tmp/roslog",
                     python: str = "python3") -> str:
    """Start the recorded processes and rosbridge, then exec ``command`` once the graph is ready.

    Descriptor 1 is saved and pointed at stderr, so the script's own lines never write the protocol channel.
    Descriptor 3 is closed before the ROS setup files are sourced and restored afterwards. Each source line
    closes descriptor 4, which holds the same pipe, for that file and any child it starts; the shell restores
    descriptor 4 when the line ends. A setup script cannot write the protocol channel. Every process and every
    probe runs in a child that closes the saved descriptor. The starter also drops
    standard input, output and error, so a process that is still running cannot hold the protocol pipes open.
    Each argv, including the
    final command, is written as octal text of its UTF-8 bytes and exec'd from that file: one word is one
    argument, and no word of a record is in a position the shell parses. The starter reaps that process and
    writes its status. A status file before readiness means
    the process has exited, including with status 0, and the script fails with exit 3 and the log tails.
    ``kill -0`` is also checked, and it is not enough on its own: an unreaped child still answers it. The TCP
    probe and ``ros2 topic list`` are killed when the deadline is reached: TERM, one second, KILL, then reap.
    A non-zero topic list, or a list that omits a required topic, is not ready. ``ros_setup``, ``ws_setup``,
    ``log_dir`` and ``python`` default to the container paths; a test points them at a temporary tree.
    """
    if type(port) is not int or not 1 <= port <= 65535:
        raise SimUsage("rosbridge port must be an integer from 1 to 65535")
    if type(timeout_s) is not int or not 1 <= timeout_s <= 300:
        raise SimUsage("ready timeout_s must be an integer from 1 to 300")
    setup = ros_setup or f"/opt/ros/{distro}/setup.sh"
    workspace = ws_setup or "/env/ws/setup.sh"
    bridge = [
        "ros2", "launch", "rosbridge_server", "rosbridge_websocket_launch.xml",
        "address:=127.0.0.1", f"port:={port}",
    ]
    lines = [
        "#!/bin/sh",
        "exec 3>&1",
        "exec 1>&2",
        "set -eu",
        "printf '%s\\n' 'mhs sim: starting the ROS graph'",
        "exec 4>&3",
        "exec 3>&-",
        "set +u",
        f". {shlex.quote(setup)} 4>&-",
        f". {shlex.quote(workspace)} 4>&-",
        "set -u",
        "exec 3>&4",
        "exec 4>&-",
        f"logdir={shlex.quote(log_dir)}",
        "mkdir -p \"$logdir\"",
        "printf '%s\\n' \"$$\" > \"$logdir/entry.pid\"",
        "pids=",
        "mhs_exec_lines() {",
        "  file=$1",
        "  set --",
        "  while IFS= read -r encoded || [ -n \"$encoded\" ]; do",
        "    word=$(printf '%b' \"$encoded\"; printf x)",
        "    word=${word%x}",
        "    set -- \"$@\" \"$word\"",
        "  done < \"$file\"",
        "  exec \"$@\"",
        "}",
        "mhs_start() {",
        "  file=$1",
        "  log=$2",
        "  status=$3",
        "  (",
        "    exec 3>&-",
        "    exec </dev/null >/dev/null 2>&1",
        "    mhs_exec_lines \"$file\" > \"$log\" 2>&1 &",
        "    child=$!",
        "    code=0",
        "    wait \"$child\" || code=$?",
        "    printf '%s\\n' \"$code\" > \"$status\"",
        "  ) &",
        "  pids=\"$pids $!\"",
        "}",
        "mhs_fail() {",
        "  printf '%s\\n' \"$1\" >&2",
        "  for log in \"$logdir\"/*.log; do",
        "    if [ -f \"$log\" ]; then",
        "      printf '%s\\n' \"--- $log ---\" >&2",
        "      tail -n 40 \"$log\" >&2 || true",
        "    fi",
        "  done",
        "  exit 3",
        "}",
        "mhs_alive() {",
        "  for status in \"$logdir\"/*.status; do",
        "    if [ -f \"$status\" ]; then",
        "      mhs_fail 'mhs sim: a ROS process exited before the graph was ready'",
        "    fi",
        "  done",
        "  for pid in $pids; do",
        "    if ! kill -0 \"$pid\" 2>/dev/null; then",
        "      mhs_fail 'mhs sim: a ROS process exited before the graph was ready'",
        "    fi",
        "  done",
        "}",
        "mhs_bounded() {",
        "  now=$(date +%s)",
        "  if [ \"$now\" -ge \"$deadline\" ]; then",
        "    return 1",
        "  fi",
        "  (",
        "    exec 3>&-",
        "    exec \"$@\"",
        "  ) &",
        "  child=$!",
        "  while kill -0 \"$child\" 2>/dev/null; do",
        "    now=$(date +%s)",
        "    if [ \"$now\" -ge \"$deadline\" ]; then",
        "      kill \"$child\" 2>/dev/null || true",
        "      grace=10",
        "      while kill -0 \"$child\" 2>/dev/null; do",
        "        if [ \"$grace\" -le 0 ]; then",
        "          kill -9 \"$child\" 2>/dev/null || true",
        "          break",
        "        fi",
        "        grace=$((grace - 1))",
        "        sleep 0.1",
        "      done",
        "      wait \"$child\" 2>/dev/null || true",
        "      return 1",
        "    fi",
        "    sleep 0.1",
        "  done",
        "  wait \"$child\" || return $?",
        "}",
        "cat > \"$logdir/probe.py\" << 'END_MHS_PROBE'",
        "import socket, sys",
        "socket.create_connection(('127.0.0.1', int(sys.argv[1])), 0.5).close()",
        "END_MHS_PROBE",
        "cat > \"$logdir/topics.sh\" << 'END_MHS_TOPICS'",
        "#!/bin/sh",
        "exec 3>&-",
        "exec ros2 topic list",
        "END_MHS_TOPICS",
        ": > \"$logdir/topics.wanted\"",
    ]
    for topic in topics:
        lines.append(f"{_printf_word(str(topic))} >> \"$logdir/topics.wanted\"")
    for index, argv in enumerate(processes):
        target = f"{log_dir}/argv-{index}"
        lines.extend(_argv_file_lines(target, [str(part) for part in argv]))
        lines.append(
            f"mhs_start {shlex.quote(target)} "
            f"\"$logdir/process-{index}.log\" \"$logdir/process-{index}.status\""
        )
    lines.extend(_argv_file_lines(f"{log_dir}/argv-rosbridge", bridge))
    lines.append(
        f"mhs_start {shlex.quote(log_dir + '/argv-rosbridge')} "
        "\"$logdir/rosbridge.log\" \"$logdir/rosbridge.status\""
    )
    lines.extend(_argv_file_lines(f"{log_dir}/argv-endpoint", [str(part) for part in command]))
    lines.extend([
        "mhs_alive",
        f"deadline=$(( $(date +%s) + {timeout_s} ))",
        "ready=0",
        "while [ \"$(date +%s)\" -lt \"$deadline\" ]; do",
        "  mhs_alive",
        f"  if mhs_bounded {shlex.quote(python)} \"$logdir/probe.py\" '{port}' >/dev/null 2>&1; then",
        "    if mhs_bounded sh \"$logdir/topics.sh\" > \"$logdir/topics.out\" 2>\"$logdir/topics.err\"; then",
        "      ok=1",
        "      while IFS= read -r topic || [ -n \"$topic\" ]; do",
        "        grep -Fxq -- \"$topic\" \"$logdir/topics.out\" || ok=0",
        "      done < \"$logdir/topics.wanted\"",
        "      if [ \"$ok\" -eq 1 ]; then",
        "        mhs_alive",
        "        ready=1",
        "        break",
        "      fi",
        "    fi",
        "  fi",
        "  sleep 0.2",
        "done",
        "if [ \"$ready\" -ne 1 ]; then",
        f"  mhs_fail 'mhs sim: ROS graph was not ready within {timeout_s}s'",
        "fi",
        "exec 1>&3",
        "exec 3>&-",
        f"mhs_exec_lines {shlex.quote(log_dir + '/argv-endpoint')}",
        "",
    ])
    return "\n".join(lines)


def _expanded_processes(raw: Any) -> list[list[str]]:
    if not isinstance(raw, list) or not raw:
        raise SimUsage("environment.ros.processes is not a list of commands")
    expanded: list[list[str]] = []
    for index, argv in enumerate(raw):
        if not isinstance(argv, list) or not argv:
            raise SimUsage(f"environment.ros.processes[{index}] is not an argv list")
        words: list[str] = []
        for word in argv:
            try:
                words.append(expand_ros_word(word))
            except ValueError as exc:
                raise SimUsage(f"environment.ros.processes[{index}]: {exc}") from exc
        expanded.append(words)
    return expanded


def _mounted_at(mounts: Sequence[str], container: str) -> bool:
    for item in mounts:
        if item.endswith(":" + container) or item.endswith(":" + container + ":ro"):
            return True
    return False


def _ros_exec(package_dir: Path, root: Path, port: int, *, mode: str, site: Path | None,
              serve: bool, companions_root: Path | None = None, artifacts: bool = False) -> list[str]:
    endpoint = f"ws://127.0.0.1:{int(port)}"
    if serve:
        return [
            "/env/venv/bin/python", "-m", "mhs", "serve", str(package_dir),
            "--backend", "sim", "--mcp" if mode == "mcp" else "--stdio",
            "--state-dir", "/state",
            "--simulation-endpoint", endpoint,
            *(["--site-limits", str(site)] if site is not None else []),
            *(["--artifacts"] if artifacts else []),
        ]
    return [
        "/env/venv/bin/python", "-m", "mhs.driver", "check", str(package_dir),
        "--root", str(root), "--backend", "sim", "--json", "--no-report",
        "--simulation-endpoint", endpoint,
        *(["--companions-root", str(companions_root)] if companions_root is not None else []),
    ]


_RECORD_MARKS = ("gate", "fake_gate_digest", "checked_at")


def _record_marks(document: Mapping[str, Any]) -> dict[str, bool]:
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    marks = {name: name in document for name in _RECORD_MARKS}
    marks["environment.resolved"] = isinstance(environment, Mapping) and "resolved" in environment
    return marks


def _draft_for_schema(document: Mapping[str, Any]) -> dict[str, Any]:
    """A copy a draft can be schema-checked as. The original is what plan and record keep."""
    copied = copy.deepcopy(dict(document))
    copied["gate"] = {
        "sdk_version": "0.0",
        "digest": "sha256:" + ("0" * 64),
        "evidence_state": "contract_checked",
        "warnings": [],
    }
    copied["fake_gate_digest"] = "sha256:" + ("0" * 64)
    copied["checked_at"] = "2026-01-01"
    environment = copied.get("environment")
    if isinstance(environment, dict):
        environment["resolved"] = ["unresolved==0"]
        if "ros" in environment and "deployment_digest" not in copied:
            # The schema requires the digest on every ROS record. The copy is not written.
            copied["deployment_digest"] = "sha256:" + ("0" * 64)
    return copied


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
    marks = _record_marks(document)
    if not all(marks.values()) and any(marks.values()):
        present = ", ".join(name for name, flag in marks.items() if flag) or "none"
        absent = ", ".join(name for name, flag in marks.items() if not flag) or "none"
        raise SimUsage(
            "sim.lock.json is neither a record nor a draft: "
            f"resolved, gate, fake_gate_digest and checked_at are all present or all absent "
            f"(present: {present}; absent: {absent})"
        )
    checked = _draft_for_schema(document) if not any(marks.values()) else document
    problems = default_store().validate(checked, SIM_LOCK_SCHEMA)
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


def _command(display: bool, argv: Sequence[str], *, pyopengl_egl: bool) -> list[str]:
    if not display:
        return list(argv)
    # Let PyOpenGL use Xvfb's GL by default. An explicit EGL selection takes precedence.
    unset = () if pyopengl_egl else ("env", "-u", "PYOPENGL_PLATFORM")
    return [*_XVFB, *unset, *argv]


def _run_argv(runtime: str, platform: str, image: str, command: Sequence[str], *,
              network_none: bool, read_only: bool, interactive: bool, workdir: str,
              mounts: Sequence[str], env: Sequence[str], display: bool,
              cpus: str | None = None, memory: str | None = None, init: bool = False) -> list[str]:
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
    elif init:
        argv += ["--init"]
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


def _strictly_inside(path: Path, root: Path) -> bool:
    """True when resolved ``path`` is inside resolved ``root`` and is not ``root`` itself."""
    try:
        resolved = path.resolve()
        base = root.resolve()
        resolved.relative_to(base)
    except (OSError, ValueError):
        return False
    return resolved != base


def _companion_mounts(root: Path, card: Mapping[str, Any], *,
                      companions_root: Path | None = None,
                      warnings: list[str] | None = None) -> list[str]:
    """Read-only mounts of companion clones that resolve inside their source roots.

    A lock companion is mounted only when its resolved path is inside the companions root
    (``<root>/work/companions``, or ``companions_root`` when the plan was given one). A corpus companion is
    mounted only when its resolved path is inside ``<root>/labs`` or ``<root>/robots``. A ``local_path`` that
    contains ``..`` as written is not mounted, including when that path resolves back inside the root
    (``labs/../alias``). An absolute path, or a link that leaves those directories, is not mounted either,
    and the reason is added to ``warnings``. ``LOCK.json`` is mounted only together with a lock clone, and
    only when that file also resolves inside the companions root. A missing clone is left for the gate (G1)
    and adds no warning, unless the written path already contains ``..``.
    Planning passes ``load_tree=False``: the card and the lock file name the directory, and no git command runs.
    """
    from .driver.upstream import COMPANION_LOCK_FILE, companion_sources

    if warnings is None:
        warnings = []
    root = Path(root)
    sources, problems = companion_sources(card, root, companions_root, load_tree=False)
    for problem in problems:
        warnings.append(f"companion not mounted: {problem}")
    lock_base = (Path(companions_root).expanduser().resolve() if companions_root is not None
                 else (root / "work" / "companions").resolve())
    corpus_bases = [(root / name).resolve() for name in ("labs", "robots")]
    wanted: set[Path] = set()
    lock_roots: list[Path] = []
    for source in sources.values():
        if source.path is None:
            continue
        # Refuse ``..`` in the path as written, before resolve. ``labs/../alias`` matches the
        # card's path shape and can resolve back inside ``labs`` when ``alias`` is a link.
        written = source.local_path
        if any(part == ".." for part in PurePosixPath(str(written)).parts):
            warnings.append(
                f"companion not mounted: {source.alias} local_path {written!r} has a '..' component"
            )
            continue
        # Resolve before asking whether the clone exists. A path can fail to be a directory
        # while its parent is missing, and the normalized path can still be one.
        candidate = Path(source.path)
        try:
            resolved = candidate.resolve()
        except OSError as exc:
            warnings.append(
                f"companion not mounted: {source.alias} clone {candidate} cannot be resolved ({exc})"
            )
            continue
        try:
            present = resolved.is_dir()
        except OSError:
            present = False
        if not present:
            continue
        if source.lock is not None:
            allowed = _strictly_inside(resolved, lock_base)
            allowed_text = str(lock_base)
        else:
            containing = next((base for base in corpus_bases if _strictly_inside(resolved, base)), None)
            allowed = containing is not None
            allowed_text = " or ".join(str(base) for base in corpus_bases)
        if not allowed:
            warnings.append(
                f"companion not mounted: {source.alias} clone {source.path} resolves to {resolved}, "
                f"outside {allowed_text}"
            )
            continue
        wanted.add(resolved)
        if source.lock is not None and source.lock_root is not None:
            lock_root = Path(source.lock_root)
            if lock_root not in lock_roots:
                lock_roots.append(lock_root)
    for lock_root in lock_roots:
        lock_file = lock_root / COMPANION_LOCK_FILE
        try:
            present = lock_file.is_symlink() or lock_file.exists()
        except OSError as exc:
            warnings.append(f"companion not mounted: LOCK.json {lock_file} cannot be resolved ({exc})")
            continue
        if not present:
            continue
        try:
            lock_resolved = lock_file.resolve()
        except OSError as exc:
            warnings.append(f"companion not mounted: LOCK.json {lock_file} cannot be resolved ({exc})")
            continue
        if not _strictly_inside(lock_resolved, lock_base) or not lock_file.is_file():
            warnings.append(
                f"companion not mounted: LOCK.json {lock_file} resolves to {lock_resolved}, outside {lock_base}"
            )
            continue
        wanted.add(lock_resolved)
    return [_mount(item, str(item), read_only=True) for item in sorted(wanted)]


_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")


def _hex_digest(value: str | None) -> str | None:
    """The 64 hex digits of a ``sha256:`` digest, or ``None`` when ``value`` is not one."""
    if not isinstance(value, str) or not value.startswith("sha256:"):
        return None
    hex_part = value[len("sha256:"):]
    if _SHA256_HEX.fullmatch(hex_part):
        return hex_part
    return None


def _deployment_hex(explicit: str | None, document: Mapping[str, Any], package_dir: Path) -> str:
    """The hex digest that names ``build/inputs/<sha256>.json`` for this plan.

    The argument wins, so ``build`` and ``serve`` do not read the file again after the binding read.
    Otherwise the lock's ``deployment_digest`` is used. A draft that has neither, and that has
    ``sim.deployment.json`` on disk, uses the digest of that file. This function does not write.
    """
    found = _hex_digest(explicit)
    if found is not None:
        return found
    recorded = document.get("deployment_digest")
    found = _hex_digest(recorded if isinstance(recorded, str) else None)
    if found is not None:
        return found
    path = package_dir / SIM_DEPLOYMENT_FILE
    try:
        present = path.is_file()
    except OSError as exc:
        raise SimError(f"{path} cannot be read: {exc}") from exc
    if present:
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise SimError(f"{path} cannot be read: {exc}") from exc
        return hashlib.sha256(data).hexdigest()
    raise SimUsage(f"{package_dir} has environment.ros and no deployment digest")


#: ``tempfile.gettempdir`` tries these in order. Any one of them moves the store off the container's ``/tmp``.
_ARTIFACT_TEMP_ENV = ("TMPDIR", "TEMP", "TMP")


def _refuse_artifact_temp_env(document: Mapping[str, Any]) -> None:
    """Refuse ``--artifacts`` when ``environment.run_env`` sets ``TMPDIR``, ``TEMP`` or ``TMP``.

    The message names the first of those that is present. Callers run this before they start a process,
    look up a build or write a file.
    """
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    run_env = environment.get("run_env") if isinstance(environment, Mapping) else None
    if not isinstance(run_env, Mapping):
        return
    for name in _ARTIFACT_TEMP_ENV:
        if name in run_env:
            raise SimUsage(
                f"--artifacts is refused for a record that sets {name}: "
                "the store must stay on the serve container's /tmp"
            )


def plan(package_dir: str | Path, lock: Mapping[str, Any] | None = None, *,
         home: str | Path | None = None, runtime: str | None = None, mode: str = "stdio",
         state_dir: str | Path | None = None, site_limits: str | Path | None = None,
         cpus: str = "2", memory: str | None = None, source: str | Path | None = None,
         deployment_digest: str | None = None,
         companions_root: str | Path | None = None, artifacts: bool = False) -> dict[str, Any]:
    """The image, install script and container arguments. No process is started and nothing is written.

    ``mode`` is ``stdio`` (the default) or ``mcp``. ``source`` is recorded for :func:`build`; the export is the
    only thing it changes. ``companions_root`` is the gate's ``--companions-root`` for this plan. The default
    leaves the gate command unchanged. ``artifacts`` appends ``--artifacts`` to the in-container ``mhs serve``
    command. The default leaves that command unchanged. A record whose ``environment.run_env`` sets ``TMPDIR``,
    ``TEMP`` or ``TMP`` is refused when ``artifacts`` is set, so that the record cannot move the store off the serve
    container's ``/tmp`` (the usual choice of Python's temporary directory there, not a guarantee).
    ``memory`` overrides the endpoint limit from the record or its ``2500m`` default.
    A ROS plan names ``build/inputs/<sha256>.json`` and ``build/inputs/<sha256>.sh`` and does not create them.
    """
    if mode not in ("stdio", "mcp"):
        raise SimUsage(f"unknown serve mode {mode!r} (stdio or mcp)")
    package_dir = Path(package_dir).resolve()
    document = _load_lock(package_dir, lock)
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    if not isinstance(environment, Mapping):
        raise SimUsage("sim.lock.json environment is not an object")
    resources = environment.get("resources")
    gate_memory = f"{int(resources['memory_mb'])}m" if resources is not None else None
    serve_memory = memory if memory is not None else (gate_memory or "2500m")
    platform = environment.get("platform")
    if platform not in ("linux/arm64", "linux/amd64"):
        raise SimUsage(f"environment.platform {platform!r} is not linux/arm64 or linux/amd64")
    minor = _python_minor(environment.get("python"))
    fetched = run_settings(document)
    if document.get("environment", {}).get("display") not in (None, "xvfb") and "display" in environment:
        raise SimUsage("environment.display must be xvfb")
    # tempfile.gettempdir() tries TMPDIR, then TEMP, then TMP. The serve container
    # mounts a tmpfs at /tmp and sets none of them. One of them pointed at the
    # host-backed /state mount would put captured images there.
    if artifacts:
        _refuse_artifact_temp_env(document)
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
    ros_raw = environment["ros"] if "ros" in environment else None
    if ros_raw is not None and not isinstance(ros_raw, Mapping):
        raise SimUsage("environment.ros is not an object")
    if isinstance(ros_raw, Mapping):
        # Computed after the plain image so a record without ros keeps that Dockerfile and tag.
        distro_name = ros_raw.get("distro")
        if not isinstance(distro_name, str) or distro_name not in ROS_DISTROS:
            raise SimUsage(
                f"environment.ros.distro {distro_name!r} is not humble or jazzy "
                "(ROS 1 Noetic is out of scope: its interpreter is Python 3.8)"
            )
        dockerfile = ros_dockerfile(distro_name, system_packages)
        tag = ros_image_tag(distro_name, dockerfile, str(platform))
        script = ros_install_script(commands)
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
    resolved_companions = (
        Path(companions_root).expanduser().resolve() if companions_root is not None else None
    )
    base = environment.get("base_image")
    suite = "trixie" if graphics == "vulkan" else "bookworm"
    expected = f"python:{minor}-slim-{suite}"
    if isinstance(ros_raw, Mapping):
        expected = ROS_DISTROS[str(ros_raw["distro"])]["base_image"]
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
    source_on_path = settings["source_on_path"]
    if source_on_path:
        # /src is the export under the simulator home, this build's own copy of the pinned commit, never the clone. A
        # record that says the upstream writes into its own installed package (writable_env) gets it writable as well
        # as /env: the package lives in /src after an editable install, or when the install commands only install
        # its dependencies (an editable install that could not build); after a non-editable install of the tree it
        # lives in /env and the writable /src goes unused. A ROS record builds its workspace into /env/ws and keeps
        # /src read-only.
        writable_src = bool(settings["writable_env"]) and not isinstance(ros_raw, Mapping)
        gate_mounts.append(_mount(src, "/src", read_only=not writable_src))
        pythonpath += f":/src/{source_on_path}" if isinstance(source_on_path, str) else ":/src"
    checkout_name = fetched.get("checkout_name")
    if checkout_name and checkout_name != clone.name:
        # The tree refers to its own checkout by name (../<name>/...): the same clone, read-only, under that name.
        gate_mounts.append(_mount(clone, str(clone.parent / checkout_name), read_only=True))
    asset_items = fetched["assets"]
    asset_root = home_path / "assets" / slug
    asset_mount = container_asset_mount(fetched["asset_mount"]) if asset_items else None
    if asset_items and asset_mount is not None:
        gate_mounts.append(_mount(asset_root, asset_mount, read_only=True))
    # Only the gate reads citations: the endpoint does not get the companion clones.
    companion_mounts = _companion_mounts(
        root, card, companions_root=resolved_companions, warnings=warnings,
    )
    gate_env = [f"PYTHONPATH={pythonpath}"]
    if graphics == "vulkan":
        gate_env.append("XDG_RUNTIME_DIR=/tmp")
    run_env = fetched["run_env"]
    # One argv element per entry, in record order. Docker or Podman applies these over the image defaults.
    gate_env.extend(f"{key}={value}" for key, value in run_env.items())
    pyopengl_egl = run_env.get("PYOPENGL_PLATFORM") == "egl"
    gate_command = _command(display, [
        "/env/bin/python", "-m", "mhs.driver", "check", str(package_dir),
        "--root", str(root), "--backend", "sim", "--json", "--no-report",
        *(["--companions-root", str(resolved_companions)] if resolved_companions is not None else []),
    ], pyopengl_egl=pyopengl_egl)
    gate_argv = _run_argv(
        runtime_name, str(platform), tag, gate_command,
        network_none=True, read_only=True, interactive=False, workdir="/tmp",
        mounts=[*gate_mounts, *companion_mounts], env=gate_env, display=display,
        memory=gate_memory,
    )
    serve_mounts = list(gate_mounts)
    serve_mounts.append(_mount(state, "/state", read_only=False))
    site = Path(site_limits).expanduser().resolve() if site_limits else None
    if site is not None:
        serve_mounts.append(_mount(site, str(site), read_only=True))
    serve_command = _command(display, [
        "/env/bin/python", "-m", "mhs", "serve", str(package_dir),
        "--backend", "sim", "--mcp" if mode == "mcp" else "--stdio", "--state-dir", "/state",
        *(["--site-limits", str(site)] if site is not None else []),
        *(["--artifacts"] if artifacts else []),
    ], pyopengl_egl=pyopengl_egl)
    serve_argv = _run_argv(
        runtime_name, str(platform), tag, serve_command,
        network_none=True, read_only=True, interactive=True, workdir="/tmp",
        mounts=serve_mounts, env=gate_env, display=display, cpus=str(cpus), memory=serve_memory,
    )
    workspace_plan: dict[str, Any] | None = None
    ros_plan: dict[str, Any] | None = None
    if isinstance(ros_raw, Mapping):
        distro_name = str(ros_raw["distro"])
        processes = _expanded_processes(ros_raw.get("processes"))
        bridge = ros_raw.get("rosbridge") if isinstance(ros_raw.get("rosbridge"), Mapping) else {}
        ready = ros_raw.get("ready") if isinstance(ros_raw.get("ready"), Mapping) else {}
        port = int(bridge["port"])
        topic_names = [str(item) for item in ready["topics"]]
        timeout_s = int(ready["timeout_s"])
        package_names = [str(item) for item in ros_raw["packages"]]
        build_dir = home_path / "build"
        ws_path = build_dir / f"{slug}.ros-workspace.sh"
        gate_path = build_dir / f"{slug}.ros-gate.sh"
        if not _mounted_at(gate_mounts, "/src"):
            gate_mounts.append(_mount(src, "/src", read_only=True))
        shared_mounts = list(gate_mounts)
        gate_env.extend(["ROS_LOCALHOST_ONLY=1", "ROS_LOG_DIR=/tmp/roslog"])
        gate_script = ros_entry_script(
            distro_name, processes, port=port, topics=topic_names, timeout_s=timeout_s,
            command=_ros_exec(package_dir, root, port, mode=mode, site=None, serve=False,
                              companions_root=resolved_companions),
        )
        serve_script = ros_entry_script(
            distro_name, processes, port=port, topics=topic_names, timeout_s=timeout_s,
            command=_ros_exec(package_dir, root, port, mode=mode, site=site, serve=True,
                              artifacts=artifacts),
        )
        # The names are the digests. plan does not create the files. build and serve publish them.
        deployment_hex = _deployment_hex(deployment_digest, document, package_dir)
        deployment_input = home_path / "build" / "inputs" / f"{deployment_hex}.json"
        serve_hex = hashlib.sha256(serve_script.encode("utf-8")).hexdigest()
        serve_path = home_path / "build" / "inputs" / f"{serve_hex}.sh"
        deployment_mount = _mount(
            deployment_input, str(package_dir / SIM_DEPLOYMENT_FILE), read_only=True,
        )
        gate_mounts = [
            *shared_mounts,
            deployment_mount,
            _mount(gate_path, "/mhs-ros-gate.sh", read_only=True),
            *companion_mounts,
        ]
        serve_mounts = [
            *shared_mounts,
            deployment_mount,
            _mount(serve_path, "/mhs-ros-serve.sh", read_only=True),
            _mount(state, "/state", read_only=False),
        ]
        if site is not None:
            serve_mounts.append(_mount(site, str(site), read_only=True))
        workspace_argv = _run_argv(
            runtime_name, str(platform), tag, ["sh", "/mhs-ros-workspace.sh"],
            network_none=True, read_only=False, interactive=False, workdir="/src",
            mounts=[
                _mount(src, "/src", read_only=False),
                _mount(env_dir, "/env", read_only=False),
                _mount(ws_path, "/mhs-ros-workspace.sh", read_only=True),
            ],
            env=[], display=False,
        )
        gate_argv = _run_argv(
            runtime_name, str(platform), tag, ["sh", "/mhs-ros-gate.sh"],
            network_none=True, read_only=True, interactive=False, workdir="/tmp",
            mounts=gate_mounts, env=gate_env, display=False, init=True,
            memory=gate_memory,
        )
        serve_argv = _run_argv(
            runtime_name, str(platform), tag, ["sh", "/mhs-ros-serve.sh"],
            network_none=True, read_only=True, interactive=True, workdir="/tmp",
            mounts=serve_mounts, env=gate_env, display=False, init=True,
            cpus=str(cpus), memory=serve_memory,
        )
        workspace_plan = {
            "script": ros_workspace_script(distro_name, package_names),
            "argv": workspace_argv,
            "path": str(ws_path),
        }
        ros_plan = {
            "distro": distro_name,
            "port": port,
            "gate_script": gate_script,
            "serve_script": serve_script,
            "gate_script_path": str(gate_path),
            "serve_script_path": str(serve_path),
            "deployment_input": str(deployment_input),
            "deployment_hex": deployment_hex,
        }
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
    if workspace_plan is not None and ros_plan is not None:
        planned["workspace"] = workspace_plan
        planned["ros"] = ros_plan
        planned["deployment_digest"] = "sha256:" + str(ros_plan["deployment_hex"])
        paths["deployment_input"] = str(ros_plan["deployment_input"])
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
    lines += ["", "# Dockerfile", str(image["dockerfile"]).rstrip(), ""]
    workspace = planned.get("workspace")
    if isinstance(workspace, Mapping):
        lines += [
            "# workspace script (no network)",
            str(workspace["script"]).rstrip(),
            "",
            "# workspace (no network)",
            shlex.join(workspace["argv"]),
            "",
        ]
    lines += [
        "# install script",
        str(planned["install"]["script"]).rstrip(),
        "",
        "# install (this container has a network)",
        shlex.join(planned["install"]["argv"]),
        "",
    ]
    ros_text = planned.get("ros")
    if isinstance(ros_text, Mapping):
        lines += ["# gate script", str(ros_text["gate_script"]).rstrip(), ""]
    lines += ["# gate (no network)", shlex.join(planned["gate"]["argv"]), ""]
    if isinstance(ros_text, Mapping):
        lines += ["# serve script", str(ros_text["serve_script"]).rstrip(), ""]
    lines += ["# serve (no network)", shlex.join(planned["serve"]["argv"]), ""]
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


def _interpreter_path(env_dir: Path, ros: bool) -> Path:
    """The interpreter the install step creates. A ROS record uses the venv; every other record uses ``/env/bin/python``."""
    return (env_dir / "venv" / "bin" / "python") if ros else (env_dir / "bin" / "python")


def _reusable(existing: Mapping[str, Any] | None, planned: Mapping[str, Any]) -> bool:
    if not isinstance(existing, Mapping) or existing.get("ok") is not True:
        return False
    same = (
        existing.get("record_digest") == planned["record_digest"]
        and existing.get("image") == planned["image"]["tag"]
        and existing.get("upstream_commit") == planned["upstream_commit"]
    )
    env_dir = Path(planned["paths"]["env"])
    if planned.get("ros"):
        # A cached pass is the deployment it gated. A different sim.deployment.json is a new build.
        return (bool(same) and existing.get("deployment_digest") == planned.get("deployment_digest")
                and os.path.lexists(_interpreter_path(env_dir, True)))
    return bool(same) and _has_interpreter(env_dir)


def _freeze_lines(text: str) -> list[str]:
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            lines.append(line)
    return lines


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


class _HeldBuildLock:
    """One advisory lock this process holds. Closing ``fd`` is what releases it."""

    __slots__ = ("key", "fd")

    def __init__(self, key: tuple[str, str], fd: int) -> None:
        self.key = key
        self.fd = fd


_LOCK_GUARD = threading.Lock()
#: In-process holders, keyed by resolved home and slug. A second acquire in this process fails here, before
#: it opens another descriptor: closing that descriptor must not drop the holder's lock.
_HELD_LOCKS: dict[tuple[str, str], _HeldBuildLock | None] = {}


def _build_lock_path(home: Path, slug: str) -> Path:
    return Path(home) / "build" / f"{slug}.lock"


def _lock_busy(package: str, home: Path) -> SimError:
    return SimError(f"a build of {package} is already running in {home}")


def _lock_fd(fd: int) -> None:
    """Exclusive non-blocking advisory lock on ``fd``.

    ``fcntl.flock`` is used where it exists. Otherwise ``msvcrt.locking`` locks one byte. A platform with
    neither raises ``OSError`` ``ENOTSUP``: two builds at once cannot be excluded, so the caller refuses
    to run. ``BlockingIOError`` means another holder has the lock.
    """
    flock = None
    try:
        import fcntl
    except ImportError:
        fcntl = None
    if fcntl is not None and hasattr(fcntl, "flock"):
        flock = fcntl.flock
        try:
            flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            raise
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES):
                raise BlockingIOError(exc.errno, os.strerror(exc.errno)) from exc
            raise
    try:
        import msvcrt
    except ImportError:
        msvcrt = None
    if msvcrt is not None and hasattr(msvcrt, "locking"):
        os.lseek(fd, 0, os.SEEK_SET)
        # The locked region has to exist. One byte is enough; it is not a pid.
        if os.fstat(fd).st_size < 1:
            os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise BlockingIOError(exc.errno, os.strerror(exc.errno)) from exc
            raise
    raise OSError(errno.ENOTSUP, "no fcntl.flock and no msvcrt.locking")


def _acquire_build_lock(home: Path, slug: str, package: str) -> _HeldBuildLock:
    """Hold ``build/<slug>.lock`` until :func:`_release_build_lock` or this process exits.

    The file stays. Removing it would free the name for a second inode, and a second writer could lock
    that. A second ``build`` or ``record`` of this package in this home fails at once. There is no stale
    lock to take over: the kernel drops the lock when the holder exits.
    """
    home = Path(home).resolve()
    key = (str(home), slug)
    with _LOCK_GUARD:
        if key in _HELD_LOCKS:
            raise _lock_busy(package, home)
        _HELD_LOCKS[key] = None
    directory = home / "build"
    path = _build_lock_path(home, slug)
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    fd = -1
    try:
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise SimError(f"cannot write {directory}: {exc}") from exc
        try:
            fd = os.open(path, flags, 0o644)
        except OSError as exc:
            raise SimError(f"cannot write {path}: {exc}") from exc
        try:
            _lock_fd(fd)
        except BlockingIOError as exc:
            raise _lock_busy(package, home) from exc
        except OSError as exc:
            if exc.errno == errno.ENOTSUP:
                raise SimError(
                    "this platform cannot keep two builds of one package from running at once "
                    "(no fcntl.flock and no msvcrt.locking)"
                ) from exc
            raise SimError(f"cannot lock {path}: {exc}") from exc
        held = _HeldBuildLock(key, fd)
        fd = -1
        with _LOCK_GUARD:
            _HELD_LOCKS[key] = held
        return held
    except Exception:
        if fd >= 0:
            os.close(fd)
        with _LOCK_GUARD:
            if _HELD_LOCKS.get(key) is None:
                _HELD_LOCKS.pop(key, None)
        raise


def _release_build_lock(held: _HeldBuildLock | None) -> None:
    """Close the descriptor this call acquired. Another holder's lock is left in place.

    The lock file is not removed. Closing the descriptor is what tells the kernel the section is over.
    """
    if held is None or held.fd < 0:
        return
    with _LOCK_GUARD:
        if _HELD_LOCKS.get(held.key) is not held:
            return
        _HELD_LOCKS.pop(held.key, None)
    try:
        os.close(held.fd)
    except OSError:
        pass
    held.fd = -1


def _unlink_quiet(path: Path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _deployment_binding(package_dir: Path, document: Mapping[str, Any]) -> tuple[bytes | None, str | None]:
    """The deployment bytes one run will mount, read once, and their ``sha256:`` digest.

    A completed ROS record fails here when those bytes are not the lock's ``deployment_digest``.
    The caller writes these bytes and does not read the file again. A draft may carry a placeholder
    digest; that value is not the file the gate will run, so the compare waits until ``record`` is
    about to create ``sim.lock.json``. A record without ``environment.ros`` returns ``(None, None)``.
    """
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    if not isinstance(environment, Mapping) or "ros" not in environment:
        return None, None
    path = package_dir / SIM_DEPLOYMENT_FILE
    try:
        if not path.is_file():
            raise SimError(
                f"{package_dir} has environment.ros and no {SIM_DEPLOYMENT_FILE}; "
                "the gate has no deployment to run"
            )
        data = path.read_bytes()
    except OSError as exc:
        raise SimError(f"{path} cannot be read: {exc}") from exc
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    # Completed means every record mark is present. A draft omits them all, even when it
    # still holds a deployment_digest string that does not name these bytes.
    recorded = document.get("deployment_digest")
    if all(_record_marks(document).values()) and isinstance(recorded, str) and digest != recorded:
        raise SimError(
            "the simulator record is stale: sim.deployment.json changed since this record; "
            "the environment is stale"
        )
    return data, digest


def _publish_input(home: Path, data: bytes, suffix: str, expected: Path | None = None) -> Path:
    """Write ``data`` once as ``build/inputs/<sha256><suffix>`` and return that path.

    A temporary file in the same directory is renamed into place. An existing regular file whose
    bytes hash to the name is reused and not modified. A file whose bytes do not, or that is not a
    regular file, is an error naming the path; it is left as it was. Two writers of the same bytes
    may both rename: the last rename leaves the same bytes. A crash can leave
    ``inputs/.<sha256>.*.tmp``, which is not a published name.
    """
    digest = hashlib.sha256(data).hexdigest()
    directory = Path(home) / "build" / "inputs"
    final = directory / f"{digest}{suffix}"
    if expected is not None and Path(expected) != final:
        raise SimError(f"the planned input {expected} is not the digest of the bytes ({final})")
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SimError(f"cannot write {directory}: {exc}") from exc

    def _verify(path: Path) -> Path:
        try:
            info = os.lstat(path)
        except OSError as exc:
            raise SimError(f"cannot read {path}: {exc}") from exc
        if not stat.S_ISREG(info.st_mode):
            raise SimError(f"{path} is named {digest} and is not a regular file of those bytes")
        try:
            existing = path.read_bytes()
        except OSError as exc:
            raise SimError(f"cannot read {path}: {exc}") from exc
        got = hashlib.sha256(existing).hexdigest()
        if got != digest:
            raise SimError(f"{path} is named {digest} but its bytes hash to {got}")
        return path

    try:
        present = os.path.lexists(final)
    except OSError as exc:
        raise SimError(f"cannot read {final}: {exc}") from exc
    if present:
        return _verify(final)

    tmp_fd = -1
    tmp_name: str | None = None
    try:
        tmp_fd, tmp_name = tempfile.mkstemp(prefix=f".{digest}.", suffix=".tmp", dir=directory)
        try:
            os.fchmod(tmp_fd, 0o644)
        except (AttributeError, OSError):
            os.chmod(tmp_name, 0o644)
        view = memoryview(data)
        while view:
            written = os.write(tmp_fd, view)
            if written <= 0:
                raise SimError(f"cannot write {directory}")
            view = view[written:]
        os.fsync(tmp_fd)
        os.close(tmp_fd)
        tmp_fd = -1
        # The name may have appeared while the temporary file was written. Do not replace it.
        if os.path.lexists(final):
            _unlink_quiet(Path(tmp_name))
            tmp_name = None
            return _verify(final)
        os.replace(tmp_name, final)
        tmp_name = None
        return _verify(final)
    except SimError:
        raise
    except OSError as exc:
        if tmp_name is not None and os.path.lexists(final):
            try:
                return _verify(final)
            except SimError:
                pass
        raise SimError(f"cannot write {final}: {exc}") from exc
    finally:
        if tmp_fd >= 0:
            os.close(tmp_fd)
        if tmp_name is not None:
            _unlink_quiet(Path(tmp_name))


def _publish_deployment(planned: Mapping[str, Any], data: bytes) -> Path:
    """Publish the deployment bytes the binding read. The mounted file is this path."""
    return _publish_input(
        Path(planned["paths"]["home"]), data, ".json", Path(planned["ros"]["deployment_input"]),
    )


def _publish_serve_script(planned: Mapping[str, Any]) -> Path:
    """Publish the serve entry script. Its name is the digest of the bytes the container mounts."""
    script = str(planned["ros"]["serve_script"]).encode("utf-8")
    return _publish_input(
        Path(planned["paths"]["home"]), script, ".sh", Path(planned["ros"]["serve_script_path"]),
    )


def build(package_dir: str | Path, *, home: str | Path | None = None, runtime: str | None = None,
          source: str | Path | None = None, rebuild: bool = False,
          max_lfs_bytes: int = DEFAULT_MAX_LFS_BYTES,
          max_asset_bytes: int = DEFAULT_MAX_ASSET_BYTES,
          lock: Mapping[str, Any] | None = None, _keep_lock: bool = False) -> dict[str, Any]:
    """Export, install and gate the package. A failed step leaves ``build/<slug>.json`` with ``ok`` false.

    An environment already built for this record digest, image and commit is kept, unless ``rebuild`` is set.
    ``uv pip freeze`` differences are warnings. A gate that passes with a different stable digest is still a
    successful build and is reported as ``passed, digest differs``. A record with ``lfs`` or ``assets`` downloads
    those bytes on the host after the export and before the install. A record with neither does not.
    The package's build lock is held on an open descriptor until this call returns. ``record`` passes
    ``_keep_lock`` and releases that descriptor after ``sim.lock.json`` is created. The deployment bytes
    are published under ``build/inputs/`` before the gate and are left there: the file is named by its
    digest and is shared with every later run of those bytes.
    """
    max_lfs_bytes = _byte_limit(max_lfs_bytes, DEFAULT_MAX_LFS_BYTES, "--max-lfs-bytes")
    max_asset_bytes = _byte_limit(max_asset_bytes, DEFAULT_MAX_ASSET_BYTES, "--max-asset-bytes")
    package_dir = Path(package_dir).resolve()
    loaded = _load_lock(package_dir, lock)
    # A draft passed in by record is not the on-disk record. Only the record build and serve
    # reload is checked for staleness, including a changed sim.deployment.json.
    if lock is None:
        reasons = staleness(package_dir, loaded)
        if reasons:
            raise SimError("the simulator record is stale: " + "; ".join(reasons))
    # One read. A completed lock whose digest is not these bytes fails before any container.
    # The published input is these bytes; the live file is not read again.
    deployment_bytes, deployment_digest = _deployment_binding(package_dir, loaded)
    planned = plan(package_dir, loaded, home=home, runtime=runtime, source=source,
                   deployment_digest=deployment_digest)
    runtime_name = require_runtime(runtime)
    home_path = Path(planned["paths"]["home"])
    held = _acquire_build_lock(home_path, planned["slug"], planned["package"])
    try:
        try:
            result = _run_build(
                planned, runtime_name, package_dir, loaded, deployment_bytes, deployment_digest,
                source=source, rebuild=rebuild, max_lfs_bytes=max_lfs_bytes,
                max_asset_bytes=max_asset_bytes,
            )
        except BaseException:
            _release_build_lock(held)
            held = None
            raise
        if _keep_lock:
            handed = dict(result)
            handed["_build_lock"] = held
            held = None
            return handed
        return result
    finally:
        if held is not None:
            _release_build_lock(held)


def _run_build(planned: dict[str, Any], runtime_name: str, package_dir: Path, loaded: Mapping[str, Any],
               deployment_bytes: bytes | None, deployment_digest: str | None, *,
               source: str | Path | None, rebuild: bool, max_lfs_bytes: int,
               max_asset_bytes: int) -> dict[str, Any]:
    """Write this build's files. The caller holds the package lock."""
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
    constraints = loaded.get("environment", {}).get("constraints") or []
    text = "\n".join(str(item) for item in constraints)
    Path(planned["paths"]["constraints"]).write_text(text + ("\n" if text else ""), encoding="utf-8")
    (src / ".mhs-sim-install.sh").write_text(planned["install"]["script"], encoding="utf-8")
    try:
        _build_image(runtime_name, planned)
    except SimError as exc:
        _failure(planned, "image", str(exc))
    if planned.get("workspace"):
        ws_path = Path(planned["workspace"]["path"])
        ws_path.parent.mkdir(parents=True, exist_ok=True)
        ws_path.write_text(str(planned["workspace"]["script"]), encoding="utf-8")
        built_ws = start_process(planned["workspace"]["argv"], capture_output=True, text=True)
        if built_ws.returncode != 0:
            tail = _output(built_ws).strip()[-1500:]
            _failure(planned, "workspace", f"colcon build exited {built_ws.returncode}: {tail}", _output(built_ws))
    installed = start_process(planned["install"]["argv"], capture_output=True, text=True)
    if installed.returncode != 0:
        _failure(planned, "install", f"install exited {installed.returncode}", _output(installed))
    if planned.get("ros"):
        if not os.path.lexists(_interpreter_path(env_dir, True)):
            _failure(planned, "install", "the install container did not create /env/venv/bin/python",
                     _output(installed))
        gate_script = Path(planned["ros"]["gate_script_path"])
        gate_script.parent.mkdir(parents=True, exist_ok=True)
        gate_script.write_text(str(planned["ros"]["gate_script"]), encoding="utf-8")
        if deployment_bytes is None:
            _failure(planned, "gate", f"{package_dir} has environment.ros and no deployment bytes")
        _publish_deployment(planned, deployment_bytes)
    elif not _has_interpreter(env_dir):
        _failure(planned, "install", "the install container did not create /env/bin/python", _output(installed))
    warnings = list(planned.get("warnings") or [])
    warnings.extend(fetch_warnings)
    warnings.extend(clone_notes)
    warnings.extend(f"left out of the export, a link that points outside the tree: {item}" for item in left_out)
    environment = loaded.get("environment") if isinstance(loaded.get("environment"), Mapping) else {}
    freeze = _freeze_lines(installed.stdout or "")
    if isinstance(environment, Mapping) and "resolved" in environment:
        warnings.extend(_freeze_diff(installed.stdout or "", environment.get("resolved") or []))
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
    recorded = (loaded.get("gate") or {}).get("digest") if isinstance(loaded.get("gate"), Mapping) else None
    if isinstance(recorded, str) and actual != recorded:
        note = "passed, digest differs"
        _note(f"mhs sim: passed, digest differs (record {recorded}, this run {actual})")
    else:
        note = "passed"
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
        "freeze": freeze,
        "gate_report": report,
    }
    if deployment_digest is not None:
        document["deployment_digest"] = deployment_digest
    _write_json(Path(planned["paths"]["build_record"]), document)
    return document


def _built_for_serve(planned: Mapping[str, Any], lock: Mapping[str, Any] | None = None) -> dict[str, Any]:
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
    if planned.get("ros"):
        recorded = lock.get("deployment_digest") if isinstance(lock, Mapping) else None
        if built.get("deployment_digest") != recorded:
            raise SimError(
                f"the built environment of {package} was gated on a different sim.deployment.json. "
                "Run mhs sim build again."
            )
    return built


def serve(package_dir: str | Path, *, home: str | Path | None = None, runtime: str | None = None,
          mode: str = "stdio", state_dir: str | Path | None = None, site_limits: str | Path | None = None,
          cpus: str = "2", memory: str | None = None, artifacts: bool = False) -> int:
    """Start the serve container. Refuses a stale record or a build that is not current.

    This process is replaced by the container, for a ROS record and for every other record. stdin, stdout
    and signals pass straight through. A ROS record reads ``sim.deployment.json`` once before planning,
    checks a completed lock's ``deployment_digest``, and publishes those bytes and the entry script as
    immutable ``build/inputs/<sha256>`` files. An edit after that read is not what the endpoint opens.
    ``artifacts`` passes ``--artifacts`` through to the in-container ``mhs serve``. The default does not.
    A record whose ``environment.run_env`` sets ``TMPDIR``, ``TEMP`` or ``TMP`` is refused when ``artifacts``
    is set, so that the record cannot move the store off ``/tmp`` (the usual choice there, not a guarantee).
    """
    package_dir = Path(package_dir).resolve()
    if site_limits is not None and not Path(site_limits).expanduser().is_file():
        raise SimUsage(f"--site-limits {site_limits} is not a file")
    document = _load_lock(package_dir, None)
    # Before staleness, the deployment read, the build lookup, and any write or process.
    if artifacts:
        _refuse_artifact_temp_env(document)
    reasons = staleness(package_dir, document)
    if reasons:
        raise SimError("the simulator record is stale: " + "; ".join(reasons))
    deployment_bytes: bytes | None = None
    deployment_digest: str | None = None
    environment = document.get("environment") if isinstance(document.get("environment"), Mapping) else {}
    if isinstance(environment, Mapping) and "ros" in environment:
        deployment_bytes, deployment_digest = _deployment_binding(package_dir, document)
    planned = plan(package_dir, document, home=home, runtime=runtime, mode=mode, state_dir=state_dir,
                   site_limits=site_limits, cpus=cpus, memory=memory, deployment_digest=deployment_digest,
                   artifacts=artifacts)
    _built_for_serve(planned, document)
    env_dir = Path(planned["paths"]["env"])
    if planned.get("ros"):
        ready = os.path.lexists(_interpreter_path(env_dir, True))
    else:
        ready = _has_interpreter(env_dir)
    if not ready:
        raise SimError(f"the built environment of {planned['package']} has no interpreter. Run mhs sim build again.")
    clone = Path(planned["clone"])
    if not clone.is_dir():
        raise SimError(f"the upstream clone {clone} is missing. Fetch it at the pinned commit with:\n"
                       f"{fetch_command(package_dir)}")
    runtime_name = require_runtime(runtime)
    Path(planned["paths"]["state"]).mkdir(parents=True, exist_ok=True)
    if planned.get("ros"):
        if deployment_bytes is None:
            raise SimError(f"{package_dir} has environment.ros and no deployment bytes")
        _publish_deployment(planned, deployment_bytes)
        _publish_serve_script(planned)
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
    # ``*.json`` does not enter ``inputs/``. A content-addressed input is not a build record.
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
            "(downloaded objects stay in the cache)\n"
            f"kept {home_path / 'build' / 'inputs'} "
            "(immutable inputs shared by every run; delete the home directory to remove them)")


def _package_build_files(slug: str) -> tuple[str, ...]:
    """Build-directory names that belong to ``slug`` and to no other package.

    The names are exact. ``pkg`` does not match ``pkg.sim.deployment.tools``. ``<slug>.ros-serve.sh`` is
    the per-package script an older serve wrote; the content-addressed script lives under ``inputs/``.
    """
    return (
        f"{slug}.json",
        f"{slug}.log",
        f"{slug}.constraints.txt",
        f"{slug}.ros-workspace.sh",
        f"{slug}.ros-gate.sh",
        f"{slug}.ros-serve.sh",
    )


def remove(package_dir: str | Path, *, home: str | Path | None = None) -> str:
    """Remove ``src``, ``env``, ``assets/<slug>`` and the build record of this package.

    State, the download caches and ``build/inputs/`` stay. There is no command that removes a whole
    home; deleting the home directory removes the inputs with it.
    """
    package_dir = Path(package_dir).resolve()
    planned = plan(package_dir, home=home)
    home_path = Path(planned["paths"]["home"])
    removed = []
    for key in ("src", "env"):
        if _remove_path(Path(planned["paths"][key])):
            removed.append(key)
    if _remove_path(home_path / "assets" / planned["slug"]):
        removed.append("assets")
    for name in _package_build_files(planned["slug"]):
        if _remove_path(home_path / "build" / name):
            removed.append(name)
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return f"removed {what} for {planned['package']}\n" + _kept_lines(planned["paths"]["state"], home_path)


def _remove_leftover(name: str, home: str | Path | None, missing: BaseException) -> str:
    """Remove ``src``, ``env`` and the build record of a package id whose directory is gone.

    ``rm`` still has to be able to drop an environment after the package itself was removed. The state
    directory and ``build/inputs/`` are kept, as in :func:`remove`.
    """
    home_path = _home(home)
    slug = _slug(name.strip().strip("/"))
    src = home_path / "src" / slug
    env_dir = home_path / "env" / slug
    assets = home_path / "assets" / slug
    record = home_path / "build" / f"{slug}.json"
    build_files = [home_path / "build" / filename for filename in _package_build_files(slug)]
    present = (record.is_file() or src.exists() or src.is_symlink() or env_dir.exists() or env_dir.is_symlink()
               or assets.exists() or assets.is_symlink()
               or any(path.is_file() or path.is_symlink() for path in build_files))
    if not slug or slug in (".", "..") or not present:
        raise missing
    removed = []
    for label, path in (("src", src), ("env", env_dir), ("assets", assets)):
        if _remove_path(path):
            removed.append(label)
    for path in build_files:
        if _remove_path(path):
            removed.append(path.name)
    state = home_path / "state" / slug
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return f"removed {what} for {name}\n" + _kept_lines(state, home_path)


def _lock_is_present(path: Path) -> bool:
    """True when any directory entry is at ``path``, including a dangling symlink.

    ``Path.exists`` is false for a dangling symlink. ``lstat`` sees the entry itself.
    """
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    return True


def _lock_exists_message(path: Path) -> str:
    return f"{path} already exists; record writes the first simulator record"


def _create_lock_exclusive(path: Path, document: Mapping[str, Any]) -> None:
    """Create ``path`` only when it is absent. A symlink, including a dangling one, is refused.

    The open is ``O_CREAT|O_EXCL|O_NOFOLLOW``, so a name that appears between the last check and
    this call is left untouched.
    """
    payload = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o644)
    except FileExistsError as exc:
        raise SimUsage(_lock_exists_message(path)) from exc
    except OSError as exc:
        if exc.errno in (errno.EEXIST, errno.ELOOP):
            raise SimUsage(_lock_exists_message(path)) from exc
        raise SimError(f"cannot write {path}: {exc}") from exc
    try:
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise SimError(f"cannot write {path}")
            view = view[written:]
    except Exception:
        os.close(fd)
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    os.close(fd)


def _record_preflight(package_dir: Path, draft: Mapping[str, Any]) -> str:
    """The passing fake-gate digest, or a refusal before a lock that serve would call stale.

    The draft's ``upstream.commit`` must be the card's pin, and ``RESULT.json`` must say ``pass``
    with a ``sha256:`` digest. A schema-valid blocked result is refused. Called before the build
    and again immediately before the lock is created.
    """
    task = _read_json(package_dir / "task.json") or {}
    pin = ((task.get("upstream") or {}) if isinstance(task, dict) else {}).get("commit")
    recorded = (draft.get("upstream") or {}).get("commit") if isinstance(draft.get("upstream"), dict) else None
    if recorded != pin:
        raise SimUsage(
            f"the draft's upstream.commit {recorded} is not the card's pin {pin}"
        )
    result_path = package_dir / "RESULT.json"
    result = _read_json(result_path)
    status = result.get("status") if isinstance(result, dict) else None
    if status != "pass":
        raise SimUsage(f"{result_path} does not say pass; record writes a lock only from a passing fake gate")
    gate = result.get("gate") if isinstance(result, dict) and isinstance(result.get("gate"), dict) else {}
    fake = gate.get("digest")
    if not isinstance(fake, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", fake):
        raise SimUsage(f"{result_path} has no gate.digest")
    return fake


def record(package_dir: str | Path, *, draft: str | Path, home: str | Path | None = None,
           runtime: str | None = None, source: str | Path | None = None, rebuild: bool = False,
           max_lfs_bytes: int = DEFAULT_MAX_LFS_BYTES,
           max_asset_bytes: int = DEFAULT_MAX_ASSET_BYTES) -> dict[str, Any]:
    """Build from a draft and, only when the gate passes, write ``sim.lock.json``.

    The draft is a simulator record without ``resolved``, ``gate``, ``fake_gate_digest`` and ``checked_at``.
    A failed gate raises and leaves no record. Any existing entry at ``sim.lock.json``, including a
    dangling symlink, is refused, and the file is created with an exclusive create. The draft's commit
    must be the card's pin and ``RESULT.json`` must say pass, both before the build and again before
    the write. A ROS record stores the digest of the deployment bytes the gate ran. The build lock is held
    until that file is created. Immediately before the create, a ROS record compares the live deployment
    digest with the gated one and writes no record when the file changed during the run.
    """
    package_dir = Path(package_dir).resolve()
    lock_path = package_dir / SIM_LOCK_FILE
    if _lock_is_present(lock_path):
        raise SimUsage(_lock_exists_message(lock_path))
    draft_path = Path(draft).expanduser()
    if not draft_path.is_file():
        raise SimUsage(f"--draft {draft} is not a file")
    try:
        raw = json.loads(draft_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SimUsage(f"--draft {draft} cannot be read: {exc}") from exc
    if not isinstance(raw, dict):
        raise SimUsage(f"--draft {draft} is not a JSON object")
    document = _load_lock(package_dir, raw)
    if any(_record_marks(document).values()):
        raise SimUsage(
            "record needs a draft: omit resolved, gate, fake_gate_digest and checked_at"
        )
    _record_preflight(package_dir, document)
    # Only a lock this call's build actually acquired is released. A refusal must not close
    # a descriptor another build in this process still holds.
    holders: list[_HeldBuildLock] = []
    try:
        return _complete_record(
            package_dir, document, lock_path, holders, home=home, runtime=runtime, source=source,
            rebuild=rebuild, max_lfs_bytes=max_lfs_bytes, max_asset_bytes=max_asset_bytes,
        )
    finally:
        for held in holders:
            _release_build_lock(held)


def _complete_record(package_dir: Path, document: dict[str, Any], lock_path: Path,
                     holders: list[_HeldBuildLock], *,
                     home: str | Path | None, runtime: str | None, source: str | Path | None,
                     rebuild: bool, max_lfs_bytes: int, max_asset_bytes: int) -> dict[str, Any]:
    """Finish a record that already passed the draft checks. The caller releases ``holders``."""
    built = build(package_dir, home=home, runtime=runtime, source=source, rebuild=rebuild,
                  max_lfs_bytes=max_lfs_bytes, max_asset_bytes=max_asset_bytes, lock=document,
                  _keep_lock=True)
    held = built.pop("_build_lock", None)
    if isinstance(held, _HeldBuildLock):
        holders.append(held)
    report = built.get("gate_report")
    freeze = built.get("freeze")
    if built.get("ok") is not True or not isinstance(report, dict) or report.get("passed") is not True \
            or not isinstance(freeze, list):
        raise SimError(
            "the built environment has no passing gate report. Run mhs sim build --rebuild, then record again"
        )
    fake = _record_preflight(package_dir, document)
    from .driver.check import stable_digest
    from ._ids import SDK_VERSION

    warnings: list[str] = []
    for gate in report.get("gates") or []:
        if not isinstance(gate, Mapping):
            continue
        for finding in gate.get("findings") or []:
            if not isinstance(finding, Mapping) or finding.get("severity") != "warning":
                continue
            code = str(finding.get("code") or "")
            if re.fullmatch(r"G[0-9]\.[A-Z0-9_]+", code) and code not in warnings:
                warnings.append(code)
    completed = copy.deepcopy(document)
    environment = completed.get("environment")
    if not isinstance(environment, dict):
        raise SimError("the draft has no environment")
    environment["resolved"] = [str(item) for item in freeze]
    completed["gate"] = {
        "sdk_version": str(report.get("sdk_version") or SDK_VERSION),
        "digest": stable_digest(report),
        "evidence_state": "contract_checked",
        "warnings": warnings,
    }
    completed["fake_gate_digest"] = fake
    completed["checked_at"] = datetime.now(timezone.utc).date().isoformat()
    if "ros" in environment:
        deployed = built.get("deployment_digest")
        if not isinstance(deployed, str):
            raise SimError("the build did not record the deployment it gated")
        completed["deployment_digest"] = deployed
    else:
        deployed = deployment_file_digest(package_dir)
        if deployed is not None:
            completed["deployment_digest"] = deployed
    problems = default_store().validate(completed, SIM_LOCK_SCHEMA)
    reasons = check_record(completed)
    if problems or reasons:
        raise SimError("the completed record is invalid: " + (problems or reasons)[0])
    if _lock_is_present(lock_path):
        raise SimUsage(_lock_exists_message(lock_path))
    if isinstance(environment, dict) and "ros" in environment:
        live = deployment_file_digest(package_dir)
        gated = completed.get("deployment_digest")
        if live != gated:
            raise SimError(
                "sim.deployment.json changed during the run "
                f"(the gate ran {gated}; the file is now {live}); the record was not written"
            )
    _create_lock_exclusive(lock_path, completed)
    # The written record's digest differs from the draft the build stored. Point the build record at
    # the written digest so serve accepts this environment; the image and the commit did not change.
    written = plan(package_dir, completed, home=home, runtime=runtime)
    record_path = Path(written["paths"]["build_record"])
    saved = _read_json(record_path)
    if isinstance(saved, dict):
        saved["record_digest"] = written["record_digest"]
        _write_json(record_path, saved)
    return completed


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


def _read_lock_arg(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    file = Path(path).expanduser()
    if not file.is_file():
        raise SimUsage(f"--lock {path} is not a file")
    try:
        document = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SimUsage(f"--lock {path} cannot be read: {exc}") from exc
    if not isinstance(document, dict):
        raise SimUsage(f"--lock {path} is not a JSON object")
    return document


def execute(args: Any) -> int:
    """Run one ``mhs sim`` subcommand. :class:`SimUsage` and :class:`SimError` propagate to the CLI."""
    command = getattr(args, "sim_command", None)
    if command not in {"plan", "build", "serve", "list", "rm", "record"}:
        raise SimUsage("mhs sim needs a command: plan, build, serve, list, rm, record")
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
        planned = plan(package, _read_lock_arg(getattr(args, "lock", None)), home=home, runtime=runtime,
                       source=getattr(args, "source", None))
        print(json.dumps(planned, indent=2, sort_keys=True) if as_json else format_plan(planned))
        return 0
    if command == "record":
        draft = getattr(args, "draft", None)
        if not draft:
            raise SimUsage("mhs sim record needs --draft FILE")
        document = record(package, draft=draft, home=home, runtime=runtime,
                          source=getattr(args, "source", None), rebuild=bool(getattr(args, "rebuild", False)),
                          max_lfs_bytes=_byte_limit(getattr(args, "max_lfs_bytes", None), DEFAULT_MAX_LFS_BYTES,
                                                    "--max-lfs-bytes"),
                          max_asset_bytes=_byte_limit(getattr(args, "max_asset_bytes", None),
                                                      DEFAULT_MAX_ASSET_BYTES, "--max-asset-bytes"))
        if as_json:
            print(json.dumps(document, indent=2, sort_keys=True))
        else:
            print(f"wrote {package / SIM_LOCK_FILE}")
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
    if stdio and mcp:
        raise SimUsage("choose one of --stdio and --mcp")
    return serve(package, home=home, runtime=runtime, mode="mcp" if mcp else "stdio",
                 state_dir=getattr(args, "state_dir", None), site_limits=getattr(args, "site_limits", None),
                 cpus=str(getattr(args, "cpus", None) or "2"), memory=getattr(args, "memory", None) or None,
                 artifacts=bool(getattr(args, "artifacts", False)))
