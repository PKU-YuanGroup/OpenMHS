# Simulator environments (`mhs sim`)

A simulator package may carry `sim.lock.json`. That file records a gate run with `--backend sim`: the package's real upstream, at the pinned commit, installed in a container. CI does not repeat the run and does not trust the file. `mhs sim` rebuilds the recorded environment and serves the package in it, so a user of OpenMHS, of OpenAI4S's Lab or of the Playground can reach the same simulator the record names.

The market shows a `sim` field only while the record is fresh: `RESULT.json` still says pass, its `gate.digest` is the record's `fake_gate_digest`, and `upstream.commit` is still the card's pin. `mhs sim serve` refuses a stale record and prints the reason.

## Commands

From a checkout:

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=MHS/sdk/src
python3 -m mhs sim plan  robots/huggingface__gym-pusht          # what build and serve would run
python3 -m mhs sim build robots/huggingface__gym-pusht          # build the environment and run the gate
python3 -m mhs sim serve robots/huggingface__gym-pusht --stdio  # the endpoint, on the real simulator
python3 -m mhs sim serve robots/huggingface__gym-pusht --mcp    # the same endpoint as an MCP server
python3 -m mhs sim serve robots/klintan__ros2_video_streamer --stdio --artifacts
python3 -m mhs sim list                                         # built environments
python3 -m mhs sim rm    robots/huggingface__gym-pusht          # drop src, env and the build record
python3 -m mhs sim plan  <package> --lock <draft>               # plan a draft that is not yet sim.lock.json
python3 -m mhs sim record <package> --draft <draft>             # write sim.lock.json after a passing gate
```

The package is what `mhs serve` accepts for a market package: an id such as `robots/huggingface__gym-pusht`, a unique name, or a driver directory.

`plan` prints the image, the install script and the container arguments of install, the gate and `serve`. `--json` prints that plan as one JSON document. `plan` starts no process and writes nothing, and it does not need a container runtime or the upstream clone. `--lock FILE` plans that file instead of `<package>/sim.lock.json`. The file may be a draft: `resolved`, `gate`, `fake_gate_digest` and `checked_at` are all present or all absent.

`record <package> --draft FILE` builds from a draft exactly as `build` does. When the gate passes it writes `<package>/sim.lock.json` with the freeze list, the gate's stable digest, `RESULT.json`'s `gate.digest` as `fake_gate_digest`, and the UTC date. A failed gate leaves no record. An existing `sim.lock.json` is refused. The command is the first record of any simulator package, including one whose environment is only pip.

`build` exports the pinned commit, installs it, and runs the gate. `serve` replaces this process with the serve container, for a ROS record and for every other record, so stdin, stdout and signals pass straight through. `--stdio` is the default. `--mcp` serves the MCP projection. Choose one.

A served simulator answers its first request only after its environment is built, which can take minutes (a Genesis scene on CPU took between 51 s and 116 s in four measurements on one machine). A stdio client that sets no `timeout` (`mhs.connect(argv)`, `mhs devices --endpoint "stdio:<command>"`, `mhs.mcp --command <command>`) therefore waits up to `DEFAULT_STARTUP_TIMEOUT_S`, 600 s, for that first reply; every later request gets the usual 60 s. `MHS_STDIO_STARTUP_TIMEOUT_S` replaces the 600 s, `connect(argv, startup_timeout=<seconds>)` sets it for one client, and an explicit `timeout` bounds the first reply as well. A request's `deadline_ms` is measured from its receipt, so the wait does not change any deadline.

`mhs sim serve --artifacts` appends `--artifacts` to the in-container `mhs serve` command, for `--stdio` and for `--mcp`, on a Python environment and on a ROS environment. `mhs sim serve --artifacts` refuses a record whose `run_env` sets `TMPDIR`, `TEMP` or `TMP`. The store is then created in Python's effective temporary directory: the container's tmpfs `/tmp` is the usual choice, when it is writable and no earlier candidate (a temporary-directory variable set inside the container) takes precedence. Without `--artifacts` those record variables are passed to the container as before. `mhs sim plan` does not take serve options, so it does not take `--artifacts`. Image bytes stay unreadable over the stdio pipe. See [image-artifacts.md](image-artifacts.md).

Exit codes are the CLI table. 2 is usage: a bad flag, an unknown package, or a record that does not validate. 1 is a command that ran and failed: the runtime is missing, the clone is missing, the install or the gate fails, the record is stale, or `serve` has no successful build for this record's digest.

## What runs with a network

| Step | Network | Command |
|---|---|---|
| host fetch | the build host, only when the record has `lfs` or `assets` | download the named git-lfs objects and asset files; the bytes are data and nothing is executed. A git-lfs object that the clone's own object store (`.git/lfs/objects`, read only) or the cache already holds with the pointer's size and SHA-256 is not downloaded |
| install | the container's default network | `uv venv --python <minor> /env`, then each command of `environment.install`, then an inventory of installed distributions |
| gate | `--network none`, read-only | `/env/bin/python -m mhs.driver check <package> --root <tree> --backend sim --json --no-report` |
| serve | `--network none`, read-only, and `-i` | `/env/bin/python -m mhs serve <package> --backend sim --stdio --state-dir /state` |

A record with `checkout_name` gets the clone mounted a second time, read-only, as a sibling directory with that name, for an upstream whose files refer to their own checkout directory by name.

The export never runs git-lfs's smudge filter: `git archive` is called with the filter switched off, so every host exports the pointer files of the commit, and only a record with `lfs` gets them replaced. Without that the export held object contents on a host with git-lfs and the objects, pointer files on any other, and a missing object made the filter download into the clone.

`serve --mcp` passes `--mcp` in place of `--stdio`. Nothing listens on a network port. The serve command never includes `--allow-hardware`, `--arm`, `-p` or `--publish`.

A record with `environment.ros` inserts a workspace build before the install. That container has `--network none`. The install container is still the one with a network. The gate and `serve` stay on `--network none`. The ROS section below is that path.

A record command `pip install ARGS` runs as `uv pip install --python /env/bin/python -c /constraints.txt ARGS`. The installer accepts only `pip install` and the options `-r`, `-e`, `-c`, `--no-build-isolation`, `--no-deps`, `--pre`, `--no-binary` and `--only-binary` (including supported long forms). It rejects alternate indexes, paths outside the source tree, and URLs other than the pinned Git requirement below. The build stops if any command fails. The install container sets `UV_INDEX_STRATEGY=unsafe-best-match`.

A non-ROS record can install a Git dependency declared by the pinned upstream. Quote the entire requirement as one argument. For example:

```sh
pip install 'example[render] @ git+https://git.example.org/owner/repo.git@0123456789abcdef0123456789abcdef01234567'
```

Use `NAME[extras] @ git+https://HOST/OWNER/REPO[.git]@<40 lowercase hex commit sha>`, with optional extras and a repository name that may end in `.git`. Use HTTPS without credentials, query strings, or fragments. Cite the file and line where the pinned upstream declares that repository. Use the same repository, including the same fork if the upstream names one. If the upstream uses SSH for a public repository, use its HTTPS URL. If the upstream names a tag, resolve it to a full commit SHA and record the tag-to-SHA mapping with the citation. Keep the direct reference in `environment.install` and the installed `name==version` in `environment.resolved`. The planned image adds Git for these installs. The ROS schema continues to disallow install URLs.

After the install, the installed distributions are compared with `environment.resolved`. The installer uses `uv pip list --format freeze` for records with pinned Git requirements and `uv pip freeze` for other non-ROS records. A difference produces a warning. The build succeeds when the gate exits 0 and its report says passed. The report's stable digest (`mhs.driver.check.stable_digest`) is compared with `gate.digest`. A different digest is reported as `passed, digest differs` and the build still counts as built. The digest covers the SDK version, so a record made with an earlier SDK always has another digest. When the version is the only difference, the build says `passed, same findings as the record` instead.

The gate and `serve` containers are `--read-only`, with `HOME=/tmp` and a 2 GiB tmpfs on `/tmp`. A container command has no timeout.

Set `"resources": {"memory_mb": 8192}` inside `environment` to give the build gate and the served endpoint an `8192m` container memory limit each. The optional `resources` object requires `memory_mb`, a whole number from 512 to 65536 MiB, and accepts only that field. Without `resources`, the build gate runs without a runtime memory flag and `serve` uses `2500m`. An explicit `mhs sim serve --memory` overrides the endpoint limit. The market entry for a fresh simulation record exposes the declared value as `sim.resources.memory_mb` for launchers.

## What is mounted

Install mounts the exported source read-write at `/src`, an empty directory read-write at `/env`, the constraints file read-only at `/constraints.txt`, and the uv cache read-write at `/root/.cache/uv`. Its working directory is `/src`. `environment.build_env`, when the record has it, is passed into this container only.

The gate and `serve` mount the OpenMHS tree read-only at its own absolute path, so `PYTHONPATH` is `<tree>/MHS/sdk/src` and the package directory keeps its real path. They mount the upstream clone read-only at the absolute path the gate reads, which is `<root>/<local_path>` with a symlink resolved. When that path is a symlink to somewhere outside the tree, the resolved directory is mounted at the resolved path, so the link works inside the container. `/env` is mounted read-only.

`serve` also mounts the state directory read-write at `/state`. `--state-dir DIR` overrides the default. `--site-limits FILE` is mounted read-only at that file's own path and passed to the endpoint. `--cpus` defaults to 2.

When the record has `assets`, the gate and `serve` also mount `<home>/assets/<slug>` read-only. The mount point is `environment.asset_mount`, or `/assets` when that field is absent. A path that starts with `~/` is under `/tmp`, because those containers run with `HOME=/tmp`: `~/.cache/foo` is `/tmp/.cache/foo`. The install container does not get this mount, and it does not get `run_env`. The gate container also gets, read-only and at their own resolved paths, the companion clones the package's task card declares (`companions`) and their `LOCK.json`, because the gate checks citations into them; the endpoint container does not. A lock clone is mounted only when that resolved path is inside `work/companions` (or the companions root the plan was given). A corpus clone is mounted only when it is inside `labs` or `robots`. A `local_path` that contains `..` as written is not mounted, including when the path resolves back inside `labs` or `robots` (`labs/../alias`). An absolute path, or a link that leaves those directories, is not mounted either, and the plan says why. `LOCK.json` is mounted only with a lock clone, and only when it too resolves inside the companions root. A `run_env` name may not start with `LD_`, with one exception: `LD_LIBRARY_PATH`, whose value is a list of one to eight absolute directories under `/assets` or `/env` separated by `:` (no `.` or `..` component, no empty entry), for an upstream that loads a native library it downloads or builds into its own package (mujoco-py and MuJoCo 2.1's `libmujoco210.so`).

## The image

The image is `python:<minor>-slim-bookworm`, or `python:<minor>-slim-trixie` when `graphics` is `vulkan`. `<minor>` comes from `environment.python`; a patch version such as `3.10.12` uses `3.10`. `environment.system_packages` are installed with `apt-get install -y --no-install-recommends`, and the image then runs `pip install uv`. The image environment is `PYTHONDONTWRITEBYTECODE=1`, `PIP_DISABLE_PIP_VERSION_CHECK=1`, `UV_LINK_MODE=copy`, `MUJOCO_GL=osmesa`, `PYOPENGL_PLATFORM=osmesa`, `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`.

The tag is `openmhs-sim:py<minor>`, then `-amd64` for a `linux/amd64` record, then `-vulkan` when `graphics` is `vulkan`, then `-x11` when the run needs a display, then 12 hex digits of the Dockerfile text. A changed package list is a different tag, and `build` builds the image when the tag is missing: `docker build` reads the Dockerfile on stdin and uses no build context. `--platform` on build and run is the record's `environment.platform`. A record without `graphics` keeps the tag it had before that field existed. A record with `environment.ros` uses a different image, described below, and its tag has no architecture suffix.

The runtime is `docker`, or `--runtime NAME`, or `$MHS_SIM_RUNTIME` (for example `podman`). `build` and `serve` look it up with `PATH`. A missing runtime is an error that names `--runtime podman` and `MHS_SIM_RUNTIME`.

## How a run was started

`environment` may record four facts about the original run. A record that omits them stays valid.

| Field | Effect |
|---|---|
| `display` | `"xvfb"` only. The gate and the endpoint run under `xvfb-run -a -s "-screen 0 1280x1024x24"`. `PYOPENGL_PLATFORM` is unset so the virtual display's GL is used, unless `run_env` explicitly sets it to `egl`. The container gets `--init` and a 16 MiB tmpfs on `/var/lib/xkb`. The image adds `xvfb`, `xauth`, `libgl1-mesa-dri`, `libglu1-mesa`, `libxrandr2`, `libxinerama1`, `libxcursor1`, `libxi6`, `libglut3.12` and `libtk8.6`. |
| `writable_env` | `/env` is read-write during the gate and while serving, because the upstream writes into its own installed package. |
| `source_on_path` | `true` appends the export root (`/src`) to `PYTHONPATH` for the gate and serve. A string such as `"gym-kinova-gripper"` appends only that directory (`/src/gym-kinova-gripper`), so Python can import modules directly from an upstream subdirectory. `false` disables this addition. |
| `build_env` | Variables of the install, for a tree versioned by setuptools-scm, hatch-vcs or pbr. A key is `SETUPTOOLS_SCM_PRETEND_VERSION`, `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_<DISTRIBUTION>` or `PBR_VERSION`. A value is a version string with no whitespace, at most 64 characters. `mhs sim` passes the field through and does not run `git describe` to invent one. |

The string form is a relative POSIX path of at most 255 characters. Separate one or more segments with `/`. Each segment uses only ASCII letters, digits, `_`, `-` and `.`. Empty segments and the segments `.` and `..` are invalid. With either `true` or a string, the full export is mounted at `/src`. The mount is writable when `writable_env` is true for a non-ROS record, and read-only otherwise.

Records written before the fields existed keep the same facts in `notes`. Notes that contain `Xvfb` select a display. Notes that start with `the installed environment was writable during the gate` select a writable environment. Notes that contain `the source tree of the pinned commit is on PYTHONPATH` put the export root on `PYTHONPATH`. When a field is present, including a false boolean, it wins.

## A ROS 2 graph

`environment.ros` records a ROS 2 graph that `mhs sim` builds and starts inside the containers, then checks through rosbridge. ROS 1 Noetic is out of scope: its interpreter is Python 3.8, and the gate runs on the interpreters of Humble and Jazzy.

| Field | Meaning |
|---|---|
| `distro` | `humble` (Python 3.10) or `jazzy` (Python 3.12). |
| `base_image` | `ros:<distro>-ros-base`. `python` is that distribution's interpreter and must agree (`3.10` or `3.10.x` for Humble, `3.12` or `3.12.x` for Jazzy). |
| `system_packages` | Debian package names. They supply the colcon dependencies (`ros-<distro>-...` and plain names). |
| `packages` | One to 32 colcon package names. |
| `processes` | One to 8 commands. Each is an argv of at most 32 strings, each at most 512 characters. The entry script execs that argv literally. `if`, `FOO=bar` and `a;b` are legal arguments. A NUL byte is not an OS argument and is refused, and so is a word longer than 512 characters. |
| `rosbridge.port` | The port rosbridge binds on `127.0.0.1`. |
| `ready.topics` | One to 32 absolute topic names. |
| `ready.timeout_s` | An integer from 1 to 300. |
| `install` | A list of `pip install` commands, for what the gate itself needs (`websocket-client`, for example). A URL, `--index-url`, `-i`, an unclosed quote and a pip option outside `-r`/`--requirement`, `-e`/`--editable`, `-c`/`--constraint`, `--no-build-isolation`, `--no-deps`, `--pre`, `--no-binary` and `--only-binary` are refused. So is an option with no value (`pip install -r`), an absolute path, a `~` path and a `..` component, including after `=` (`pip install --requirement=../in.txt`). A leading space, `pip install -e .`, `pip install --requirement x` and a relative requirements file are accepted. The schema and the checker give the same verdict on each of these. A record without `environment.ros` keeps any non-empty install string. |

`graphics` and `display` cannot be combined with `ros`. An argv element may start with `{src}/` (the exported tree at `/src`) or `{ws}/` (the built workspace at `/env/ws`). Any other brace, a `..` component, or a path that leaves that root is refused. Nothing else is substituted.

The image is `FROM ros:<distro>-ros-base`. It installs the record's `system_packages`, then `ros-<distro>-rosbridge-suite`, `python3-venv`, `python3-pip` and `python3-colcon-common-extensions`. `python3-pip` is there so the venv can run `python -m pip`. The image does not install uv. The tag is `openmhs-sim:ros-<distro>-<platform>-<12 hex of the Dockerfile>`, with `linux/arm64` written `linux-arm64` (a Docker tag cannot contain `/`). An image is reused only when that tag already exists, so a tag built for one platform is not reused for the other. A record without `environment.ros` keeps the tag it had (`openmhs-sim:py<minor>[-amd64][-vulkan][-x11]-<12 hex>`).

`build` then does four things:

1. Export the pinned commit, as every other record does.
2. A container with `--network none` builds the workspace. `/src` is read-write (it is the export under the simulator home, never the clone) and `/env` is writable. The script sources `/opt/ros/<distro>/setup.sh` and execs `colcon build --merge-install --base-paths /src --install-base /env/ws --build-base /tmp/build --packages-up-to <packages>`. A missing dependency fails with colcon's own message.
3. A container with a network creates `/env/venv` with `python3 -m venv --system-site-packages` and runs the record's pip commands under `/constraints.txt`, then freezes. The same pip restrictions apply.
4. The gate container. For a completed lock, `build` reads `sim.deployment.json` once. When that digest is not the lock's `deployment_digest`, `build` stops before any container. Otherwise those same bytes are published as `build/inputs/<sha256>.json` and mounted read-only over the package file. The file is written once: a temporary file in that directory, then an atomic rename. An existing file with the same name is checked by digest and reused; a file whose bytes do not match the name is an error naming that file, and the file is left as it was. `serve` does the same read and the same check, and mounts those bytes. An edit after that read is not what the gate or the endpoint opens. The input is not removed when the run ends. Every run that mounts those bytes shares the file.

The gate and `serve` containers are `--network none --read-only --tmpfs /tmp --init`, with `ROS_LOCALHOST_ONLY=1`, `ROS_LOG_DIR=/tmp/roslog` and `HOME=/tmp`. They mount the exported source read-only at `/src`. `mhs sim plan` prints a generated entry script and does not write it. `build` writes `<slug>.ros-workspace.sh` and `<slug>.ros-gate.sh` under `<home>/build/` while it holds the package lock, and only that build reads them. `serve` publishes its entry script as `build/inputs/<sha256>.sh`, the same write-once rule as the deployment bytes, and mounts that file read-only. Two serves with different arguments (stdio and mcp, or a different `--site-limits`) name different files. The workspace and gate scripts stay per package: a second build of the same package cannot run while the lock is held, and `serve` does not rewrite them. The script saves descriptor 1 and points descriptor 1 at stderr, so its own lines and the ROS processes never write the protocol channel of `--stdio` or `--mcp`. It closes that saved descriptor before it sources the ROS setup files and restores it afterwards. Each source line also closes descriptor 4, which holds the same pipe, for the setup file and any child it starts, and the shell restores descriptor 4 when the line ends. A setup file cannot write the protocol channel. Every child closes the saved descriptor before it execs. Each argv, including rosbridge and the final command, is written as octal bytes into a file and exec'd from that file: one word stays one argument, including a line feed and a non-ASCII byte, and no word of the record is in a position the shell parses. It sources `/opt/ros/<distro>/setup.sh` and `/env/ws/setup.sh` (nounset is off for those two lines, because the setup files read variables they have not set), starts every process in the background and starts rosbridge bound to `127.0.0.1` on the record's port. The starter closes the saved descriptor, drops standard input, output and error, execs the argv, waits for that process and writes its exit status. Any status written before the graph is ready, including status 0, fails at once. `kill -0` is checked as well, and an unreaped child still answers it, so the status file is what shows the exit. The TCP probe and `ros2 topic list` run under the deadline; a probe that is still running is sent TERM, then KILL after one second, and reaped. A non-zero topic list, or a list that omits a required topic, is not ready. On that failure, or when the deadline passes, the script prints the tails of the process logs to stderr and exits 3. It then restores descriptor 1, closes the saved descriptor, and execs `/env/venv/bin/python -m mhs.driver check <dir> --backend sim --simulation-endpoint ws://127.0.0.1:<port> ...`, or the `mhs serve` form of that command. The gate and `serve` both see `build/inputs/<sha256>.json` mounted over `<dir>/sim.deployment.json`. The container publishes no port and never passes `--allow-hardware`.

The gate child allows loopback and refuses every other host, so the endpoint inside the container is `127.0.0.1`. `--allow-remote-sim` is for `mhs serve` and `mhs conform` outside that child. `mhs driver check` does not accept it.

`plan`, `list` and `rm` are the same commands as for any other record. `plan` starts no process and writes nothing: a fetched companion is located from the card's `local_path` and the lock file, and planning does not run git. A completed ROS record must carry `deployment_digest`, the `sha256:` of the deployment bytes the gate ran. `build` and `record` read `sim.deployment.json` once and keep those bytes for the whole run. The cached build result stores that digest and is reused only when the file still has it. Freshness compares the record's digest with the live file, and a difference makes `build` and `serve` refuse with `sim.deployment.json changed since this record; the environment is stale`. The same sentence is what a completed build prints when the file changes after that freshness check and before the bytes that will be mounted are read. One `build` or `record` of a package runs in a home at a time. The lock is an advisory lock on the open descriptor of `build/<slug>.lock`. A second build fails at once. The kernel releases the lock when the process exits, so a killed holder does not leave a lock to take over, and the file itself stays. A home that cannot be written (for example a read-only file system on `mkdir` of `build/`) releases the in-process reservation and reports `cannot write <path>`; the next attempt is not told that a build is already running. `record` compares the live deployment digest with the gated one immediately before it creates `sim.lock.json`, and writes no record when the file changed during the run. A ROS record without the digest is stale. A non-ROS record is unchanged: a lock with no `deployment_digest` stays fresh when the file appears, and a recorded digest is compared when the lock has one. `rm <package>` deletes that package's build record, log, constraints file, workspace script, gate script and, when an older serve left one, the exact file `<slug>.ros-serve.sh`. It does not delete the lock file, and it does not delete `build/inputs/`. The interpreter a ROS build must leave behind is `/env/venv/bin/python`.

The pilot draft is `MHS/drivers/robots/robotis-git__turtlebot3_simulations/sim.lock.draft.json` (Humble, `turtlebot3_fake_node`, ready topic `/odom`). It becomes a record only after:

```bash
python3 -m mhs sim record MHS/drivers/robots/robotis-git__turtlebot3_simulations \
  --draft MHS/drivers/robots/robotis-git__turtlebot3_simulations/sim.lock.draft.json
```

`record` refuses any existing `sim.lock.json`, including a dangling symlink, and creates the file with an exclusive create so a name that appears during the build is left untouched. It also refuses, before any container, when the draft's `upstream.commit` is not the card's pin or when `RESULT.json` does not say pass with a `sha256:` digest. Both are checked again immediately before the write. Immediately before that create, a ROS record compares the live `sim.deployment.json` digest with the digest the gate ran and refuses, without creating the file, when they differ. The build lock is held across the build and that create.

## Vulkan, git-lfs and assets

Some upstreams need more than pip. The record can name three cases. `build` fetches what the record names, on the host, and checks every byte against a digest the record or the pointer states. `plan`, `serve`, `list` and `rm` do not use the network. A build of a record with neither `lfs` nor `assets` does not either. The gate and the endpoint stay on `--network none`.

| Field | Effect |
|---|---|
| `graphics` | `"vulkan"` only. The image is `python:<minor>-slim-trixie` and also installs `mesa-vulkan-drivers`, `libvulkan1`, `libgl1`, `libegl1`, `libgles2`, `libglib2.0-0`, `libsm6`, `libxext6` and `libxrender1`. Debian bookworm's Mesa 22.3 has no usable lavapipe for current SAPIEN; trixie's Mesa does. `base_image` must be that trixie image. A bookworm `base_image` with `graphics: vulkan` is invalid. Install, the gate and `serve` get `XDG_RUNTIME_DIR=/tmp`. `VK_ICD_FILENAMES` is not set: the ICD file is named after the architecture and the loader finds it. `display: xvfb` may be combined with this. |
| `lfs` | `{"objects": N, "bytes": M}`, both integers of at least 1. The pinned tree has N git-lfs pointer files whose objects total M bytes. After the export, `build` reads each pointer (`version https://git-lfs.github.com/spec/v1`, `oid sha256:<64 hex>`, `size <N>`, at most 1024 bytes), asks `POST <repo_url>.git/info/lfs/objects/batch` (batches of at most 100), and replaces the pointer with a copy of the object. The copy is not a link. `upstream.repo_url` is the https URL the batch call uses. The totals have to match the record. A record without `lfs` never calls the batch API; pointer files in its export are left as pointers and counted in a warning. |
| `assets` | One to 64 files. Each is `url` (https), `sha256`, `bytes` and `path`. `path` is relative to the asset root, unique, with no leading slash and no `..`. `unpack` of `zip` or `tar` extracts into the directory `<asset root>/<path>/` and does not keep the archive there. A member that would land outside that directory (an absolute name, `..`, a link that leaves) is refused, and so is a device node. Links are not followed while writing. |
| `asset_mount` | Where the asset root appears, read-only, in the gate and serve containers. An absolute path under `/assets` (the default is `/assets`) or a path that starts with `~/`. Only allowed together with `assets`. |
| `run_env` | At most 16 variables, set in the gate and serve containers and not in the install container. A name matches `^[A-Z][A-Z0-9_]{1,63}$` and is not, and does not start with, `PATH`, `HOME`, `PYTHON`, `LD_`, `DYLD_`, `MHS_`, `DOCKER_`, `UV_`, `PIP_`, `MUJOCO_GL`, `PYOPENGL_PLATFORM`, `SDL_`, `XDG_RUNTIME_DIR`, `VK_` or `DISPLAY`. The exact names `MUJOCO_GL` and `PYOPENGL_PLATFORM` are allowed only with the value `egl`. `LD_LIBRARY_PATH` is allowed for upstream native libraries with the directory limits above. A value is at most 256 printable ASCII characters. The only whitespace it may contain is a space. `$`, a backtick and a newline are refused. Each variable is one `-e NAME=VALUE` argument. |

Objects are cached at `cache/lfs/<oid[:2]>/<oid>` and assets at `cache/assets/<sha256>`. A file already there with the right size and digest is not downloaded again. `<home>/assets/<slug>/` is rebuilt from that cache when the asset list changes. `--max-lfs-bytes` (default 4 GiB) and `--max-asset-bytes` (default 8 GiB) refuse a larger declared total before any download.

`mhs sim plan` prints the graphics mode, the lfs and asset totals, the asset mount and the `run_env` variables when the record has them. The same code (`dockerfile_text`, `fetch_lfs`, `fetch_assets`, `fetch_url`) is what a later build runs, so a record is made by the code that rebuilds it.

## Mesa surfaceless EGL

For off-screen rendering without a display, omit `display` and set these entries in `environment.run_env`.

```json
{
  "MUJOCO_GL": "egl",
  "PYOPENGL_PLATFORM": "egl",
  "EGL_PLATFORM": "surfaceless"
}
```

The gate and `mhs sim serve` apply these values over the image defaults. Add `"LIBGL_ALWAYS_SOFTWARE": "1"` to `run_env` to request Mesa software rendering. Declare any Mesa libraries the upstream needs in `environment.system_packages`. The install container uses the image defaults, including `MUJOCO_GL=osmesa` and `PYOPENGL_PLATFORM=osmesa` on Python images.

## Files on disk

The home directory is `$MHS_SIM_HOME`, or `~/.mhs/sim`. `--home` overrides it.

| Path | What it holds |
|---|---|
| `src/<slug>/` | `git archive` of `upstream.commit`, plus every git submodule the clone has checked out at its gitlink, two levels deep. git-lfs pointers are replaced when the record has `lfs` |
| `env/<slug>/` | the virtual environment the install created (`bin/python`, or `venv/bin/python` for a ROS record) |
| `build/<slug>.ros-workspace.sh`, `build/<slug>.ros-gate.sh` | the ROS workspace and gate scripts. `build` writes them under the package lock, and only that build reads them |
| `build/<slug>.constraints.txt` | the constraints file of that package's install, written under the same lock |
| `build/inputs/<sha256>.json` | the deployment bytes a ROS gate or `serve` mounts, named by the SHA-256 of those bytes. Written once, mounted read-only, shared by every run of the same bytes, and left in place |
| `build/inputs/<sha256>.sh` | the ROS serve entry script, named by the SHA-256 of the script. Same write-once rule |
| `assets/<slug>/` | files named by `environment.assets`, rebuilt from the asset cache |
| `state/<slug>/` | the default state directory of `serve`: the e-stop latch and the evidence chain |
| `cache/uv/` | the uv download cache, shared by every package |
| `cache/lfs/` | git-lfs objects, shared, keyed by `<oid[:2]>/<oid>` |
| `cache/assets/` | asset bytes, shared, one file per sha256 |
| `build/<slug>.json` | the build record: record digest, image tag, upstream commit, gate result and time |
| `build/<slug>.lock` | the advisory lock for the `build` or `record` that is writing this package's files. Held on an open descriptor until that command returns. The kernel releases it when the process exits. `rm` leaves the file |
| `src/<slug>/.mhs-sim-install.sh` | the install script `build` writes into the export under the package lock. Only that build's install runs it |

`<slug>` is the package id with `/` replaced by `__`. A failed step leaves `build/<slug>.json` with `ok: false` and the path of the log. `build` reuses an environment only when that file says ok for the current record digest, the current image and the current commit, and the interpreter is present (`env/<slug>/bin/python`, or `env/<slug>/venv/bin/python` for a ROS record). `--rebuild` discards `src` and `env` and starts again. A build for a different record digest, image or commit does the same. The state directory is left in place.

The gate reads the clone at `<root>/<local_path>`. `build` needs that clone to be a directory at the pinned commit. A tracked file of the clone that differs from that commit is reported as a warning and does not stop the build: the export is `git archive` of the commit, and the gate decides about the paths the package reads. A link of the upstream tree that points to an absolute path or above the tree's root is left out of the export and reported. When the directory is missing, `build` stops and prints:

```text
python3 tools/fetch_clone.py <package dir>
```

`mhs sim` never clones a repository. `tools/fetch_clone.py` does not reset a clone that already exists at another commit; the message says so. `--source DIR` names a different clone that holds the commit. The export is taken from there. The gate still reads the checkout's own clone.

`list` prints each built environment, its record digest, and whether that digest is still the package's record. It reads `build/*.json` and does not look in `build/inputs/`. `--json` prints `{"environments": [...]}`. A row carries `graphics` (`vulkan` or null), `assets` (`in_place`, `bytes`) and `lfs` (`in_place`, `bytes`). `bytes` is the total the record declares. `in_place` is true when those files are on disk: each asset path is a file, or a directory when `unpack` is set, and a recorded lfs tree has no pointer files left. A row also carries the staleness reasons when the package is still on disk.

`rm <package>` removes that package's `src`, `env`, `assets/<slug>` and build record. The names are exact (`<slug>.json`, `<slug>.log`, `<slug>.constraints.txt`, `<slug>.ros-workspace.sh`, `<slug>.ros-gate.sh`, and a leftover `<slug>.ros-serve.sh`). `rm pkg` does not remove `pkg.sim.deployment.tools`. It does not remove the state directory, `cache/lfs`, `cache/assets`, or `build/inputs/`. The command says so: the state directory holds the e-stop latch and the evidence chain, the caches hold downloaded objects, and the inputs are shared immutable files. There is no command that removes a whole home. Deleting the home directory removes `build/inputs/` with it. If the package directory is already gone, `rm` still removes an environment whose slug is that package id, by those same exact names.

## Using the endpoint

The CLI launches the endpoint for one command. The state directory keeps the e-stop latch across commands:

```bash
python3 -m mhs devices -e "stdio:python3 -m mhs sim serve robots/huggingface__gym-pusht --stdio"
python3 -m mhs describe -e "stdio:python3 -m mhs sim serve robots/huggingface__gym-pusht --stdio"
```

An MCP host uses `serve --mcp` as the server command. The host process needs the SDK on `PYTHONPATH`; the simulator itself runs inside the container.

```json
{
  "mcpServers": {
    "gym-pusht": {
      "command": "python3",
      "args": ["-m", "mhs", "sim", "serve", "robots/huggingface__gym-pusht", "--mcp"],
      "env": {
        "PYTHONPATH": "/path/to/OpenMHS/MHS/sdk/src",
        "PYTHONDONTWRITEBYTECODE": "1"
      }
    }
  }
}
```

OpenAI4S's Lab will take the same package with `openai4s lab add robots/huggingface__gym-pusht --backend sim`. That flag is added by a separate change; until it lands, the stdio command above is the endpoint OpenAI4S would launch.

## Limits

`gate.evidence_state` in the record is `contract_checked`. That is evidence that the contract was checked against the simulator. It is not a hardware qualification, not an `MHS-Device` conformance level, and not a statement that a person reviewed the package.

The upstream is third-party code. It runs only inside the container. The install container has a network, so it can fetch the pinned dependencies. The gate and the endpoint have none. A record with `lfs` or `assets` also downloads those bytes on the host during `build`, and only those bytes: the URL, the size and the digest come from the record or from the pointer in the pinned tree. Nothing that was downloaded is executed.

`environment.platform` is passed through as `--platform`. A `linux/arm64` record on a host of another architecture runs when the runtime can emulate that platform, and it does not run when the runtime cannot. `mhs sim` does not rewrite the platform and does not hide an emulator failure.
