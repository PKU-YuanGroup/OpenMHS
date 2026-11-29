"""Build and serve a simulator package on the upstream its ``sim.lock.json`` records.

``plan`` turns a package directory and its record into the image, the install script and the container
arguments of install, the gate and ``serve``. It starts no process and writes nothing. ``build`` exports the
pinned commit, installs it in a container that has a network, and runs the gate in a container that has none.
``serve`` replaces this process with that gate's container, so stdin, stdout and signals pass straight through.
Nothing listens on a network port. Progress and warnings go to stderr, and ``serve`` writes nothing before the
replacement. A container command has no timeout.

The home directory is ``$MHS_SIM_HOME`` or ``~/.mhs/sim`` (``--home`` overrides): ``src/<slug>``, ``env/<slug>``,
``state/<slug>``, ``cache/uv`` and ``build/<slug>.json``. ``<slug>`` is the package id with ``/`` replaced by
``__``. The state directory holds the e-stop latch and the evidence chain; ``rm`` never removes it.

Decisions the record does not spell out: the image is ``python:<minor>-slim-bookworm`` taken from
``environment.python`` (a patch version uses its minor); the tag adds ``-amd64`` for ``linux/amd64`` and ``-x11``
for a display, then 12 hex digits of the Dockerfile; ``build_env`` is passed through and never inferred from
``git describe``; a clone with modified tracked files is refused before the install, because the gate would
refuse it; ``--rebuild`` and a build for a different record digest, image or commit start from an empty ``src``
and ``env``.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

from . import canonical
from .driver.package import find_root
from .market import drivers_root, resolve_package
from .schema import default_store
from .sim_lock import SIM_LOCK_SCHEMA, read_sim_lock, run_settings, staleness

__all__ = [
    "SimError",
    "SimUsage",
    "build",
    "execute",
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


def _apt_packages(environment: Mapping[str, Any], display: bool) -> list[str]:
    names = [str(item) for item in environment.get("system_packages") or []]
    if display:
        names.extend(item for item in X11_PACKAGES if item not in names)
    bad = [item for item in names if not _APT_NAME.fullmatch(item)]
    if bad:
        raise SimUsage(f"environment.system_packages has a name that is not an apt package: {bad[0]!r}")
    return names


def _dockerfile(minor: str, packages: Sequence[str]) -> str:
    lines = [f"FROM python:{minor}-slim-bookworm", "ENV \\"]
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


def _image_tag(minor: str, platform: str, display: bool, dockerfile: str) -> str:
    digest = hashlib.sha256(dockerfile.encode("utf-8")).hexdigest()[:12]
    parts = [f"py{minor}"]
    if platform == "linux/amd64":
        parts.append("amd64")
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
    settings = run_settings(document)
    if document.get("environment", {}).get("display") not in (None, "xvfb") and "display" in environment:
        raise SimUsage("environment.display must be xvfb")
    build_env = _checked_build_env(settings)
    settings = {**settings, "build_env": build_env}
    display = settings["display"] == "xvfb"
    packages = _apt_packages(environment, display)
    dockerfile = _dockerfile(minor, packages)
    tag = _image_tag(minor, str(platform), display, dockerfile)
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
    expected = f"python:{minor}-slim-bookworm"
    if isinstance(base, str) and base != expected:
        warnings.append(f"environment.base_image is {base}; the image is built from {expected}")

    install_mounts = [
        _mount(src, "/src", read_only=False),
        _mount(env_dir, "/env", read_only=False),
        _mount(constraints, "/constraints.txt", read_only=True),
        _mount(home_path / "cache" / "uv", "/root/.cache/uv", read_only=False),
    ]
    install_env = ["UV_INDEX_STRATEGY=unsafe-best-match", *[f"{key}={value}" for key, value in build_env.items()]]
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
        gate_mounts.append(_mount(src, "/src", read_only=True))
        pythonpath += ":/src"
    gate_env = [f"PYTHONPATH={pythonpath}"]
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
    return {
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
        "paths": {
            "home": str(home_path),
            "src": str(src),
            "env": str(env_dir),
            "state": str(state),
            "cache_uv": str(home_path / "cache" / "uv"),
            "constraints": str(constraints),
            "build_record": str(home_path / "build" / f"{slug}.json"),
            "log": str(home_path / "build" / f"{slug}.log"),
        },
        "source": str(Path(source).expanduser().resolve()) if source else None,
    }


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
        archive = _git(checkout, "archive", "--format=tar", gitlink, text=False)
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
    archive = _git(clone, "archive", "--format=tar", commit, text=False)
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


def build(package_dir: str | Path, *, home: str | Path | None = None, runtime: str | None = None,
          source: str | Path | None = None, rebuild: bool = False) -> dict[str, Any]:
    """Export, install and gate the package. A failed step leaves ``build/<slug>.json`` with ``ok`` false.

    An environment already built for this record digest, image and commit is kept, unless ``rebuild`` is set.
    ``uv pip freeze`` differences are warnings. A gate that passes with a different stable digest is still a
    successful build and is reported as ``passed, digest differs``.
    """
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


def list_environments(home: str | Path | None = None) -> list[dict[str, Any]]:
    """Built environments: the record digest, and whether it is still the package's record."""
    root = _home(home)
    directory = root / "build"
    if not directory.is_dir():
        return []
    rows = []
    for path in sorted(directory.glob("*.json")):
        document = _read_json(path)
        if document is None:
            rows.append({"package": path.stem, "slug": path.stem, "ok": False, "matches": False,
                         "record_digest": None, "error": f"{path.name} is not a build record"})
            continue
        package_dir = Path(document["package_dir"]) if isinstance(document.get("package_dir"), str) else None
        if package_dir is None or not package_dir.is_dir():
            package = document.get("package")
            package_dir = resolve_package(package) if isinstance(package, str) else None
        lock = read_sim_lock(package_dir) if package_dir is not None and package_dir.is_dir() else None
        matches = lock is not None and record_digest(lock) == document.get("record_digest")
        rows.append({
            "package": document.get("package") or path.stem,
            "slug": document.get("slug") or path.stem,
            "ok": document.get("ok") is True,
            "record_digest": document.get("record_digest"),
            "image": document.get("image"),
            "upstream_commit": document.get("upstream_commit"),
            "built_at": document.get("built_at"),
            "matches": matches,
            "stale": staleness(package_dir, lock) if lock is not None and package_dir is not None else [],
        })
    return rows


def remove(package_dir: str | Path, *, home: str | Path | None = None) -> str:
    """Remove ``src``, ``env`` and the build record. The state directory is kept."""
    package_dir = Path(package_dir).resolve()
    planned = plan(package_dir, home=home)
    home_path = Path(planned["paths"]["home"])
    removed = []
    for key in ("src", "env"):
        if _remove_path(Path(planned["paths"][key])):
            removed.append(key)
    for name in (f"{planned['slug']}.json", f"{planned['slug']}.log", f"{planned['slug']}.constraints.txt"):
        if _remove_path(home_path / "build" / name):
            removed.append(name)
    state = planned["paths"]["state"]
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return (f"removed {what} for {planned['package']}\n"
            f"kept {state} (it holds the e-stop latch and the evidence chain; remove it yourself if you mean to)")


def _remove_leftover(name: str, home: str | Path | None, missing: BaseException) -> str:
    """Remove ``src``, ``env`` and the build record of a package id whose directory is gone.

    ``rm`` still has to be able to drop an environment after the package itself was removed. The state
    directory is kept, as in :func:`remove`.
    """
    home_path = _home(home)
    slug = _slug(name.strip().strip("/"))
    src = home_path / "src" / slug
    env_dir = home_path / "env" / slug
    record = home_path / "build" / f"{slug}.json"
    present = record.is_file() or src.exists() or src.is_symlink() or env_dir.exists() or env_dir.is_symlink()
    if not slug or slug in (".", "..") or not present:
        raise missing
    removed = []
    for label, path in (("src", src), ("env", env_dir)):
        if _remove_path(path):
            removed.append(label)
    for filename in (f"{slug}.json", f"{slug}.log", f"{slug}.constraints.txt"):
        if _remove_path(home_path / "build" / filename):
            removed.append(filename)
    state = home_path / "state" / slug
    what = ", ".join(removed) if removed else "no source, environment or build record"
    return (f"removed {what} for {name}\n"
            f"kept {state} (it holds the e-stop latch and the evidence chain; remove it yourself if you mean to)")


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
                print(f"{row.get('package')}  {state}  {row.get('record_digest') or '-'}  {match}")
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
                         rebuild=bool(getattr(args, "rebuild", False)))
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
