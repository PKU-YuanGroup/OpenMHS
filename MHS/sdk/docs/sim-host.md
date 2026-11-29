# Isolated simulator host (`isolated_process_v1`)

Some simulator environments cannot share the endpoint's process. Their constructor launches ROS and a simulator,
their `close()` signals a global `rospy` shutdown and calls `sys.exit`, and a failed service call can end in
`sys.exit` too. Others keep native objects that belong to one
thread: an OpenGL or EGL context, or a physics client's handle, whose finalizer deadlocks when the cyclic garbage
collector runs it on a different thread. The endpoint runs each command on its own worker, and any allocating thread
of that process can be the one that collects, so a thread inside the endpoint cannot own those objects.

A `GymnasiumDriver` backend can declare that its environment is built and driven in a child process that the endpoint
starts and owns (`mhs.bridge.sim_host`; the child is `mhs.bridge.sim_host_child`). The SDK owns that process, so
automatic garbage collection is off there and only the world thread collects. Use the host for an environment that
renders with OpenGL or EGL, or that keeps a native client, and for an environment whose constructor or `close` must
not run in the endpoint. A profile that can name a real simulator stop still names it and reads it back:

```python
class PandaReach(GymnasiumDriver):
    backends = {"fake": ".fake:FakePandaReachEnv", "sim": ".host:make_env"}
    process_by_backend = {"sim": {
        "mode": "isolated_process_v1",
        "reset_kwargs": ["seed", "options"],          # the exact keywords the native reset accepts
        "start_timeout_s": 900.0,                      # child start, construction and the space description
        "step_timeout_s": 60.0, "reset_timeout_s": 300.0, "close_timeout_s": 60.0,
        "stop": "gazebo.pause_proxy",                  # a public attribute path, called with no argument
        "readback": {"path": "gazebo.get_physics_properties", "field": "pause", "equals": True},
        "stop_timeout_s": 5.0,                         # each stop, read-back and unfence round trip
        "settle_timeout_s": 60.0,                      # a world call in flight at the stop must end within this
        "source_refs": ["src/ros_gazebo_gym/core/gazebo_connection.py:136-148"],
    }, "fake": {...}}
```

An environment with no native stop omits `stop`, `readback`, `stop_timeout_s` and `settle_timeout_s` together. Naming
one of `stop` or `readback` without the other is refused. An empty string is a declared path, not an omission.

```python
process_by_backend = {"sim": {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],                    # the exact keywords the native reset accepts
    "start_timeout_s": 120.0,              # package choice: import and a cold render, not a hang workaround
    "step_timeout_s": 30.0, "reset_timeout_s": 60.0, "close_timeout_s": 30.0,
    "source_refs": ["robodesk/robodesk.py:114-133", "robodesk/robodesk.py:380-381"],
}}
```

The e-stop of that form is the endpoint's software latch: no step, reset or seed is accepted until the safety reset,
and the last observation stays readable from the parent. The manifest says `safety.estop.kind` `software` and
`safety.estop.native` null. A bridge served directly reports the same `software_only` receipt. It does
not say the simulator stopped. Ending the child is not that stop. A profile that names a stop is fenced, confirmed
and checked exactly as before, including gate G7 `HOST_PATH` and G6 `HOST_FAIL_OPEN`.

The declaration is a contract about a source-reviewed backend: the paths, bounds and citation strings configure the
SDK; they prove nothing about the simulator. The bounds are package choices and must be labelled as such.
The host is POSIX only (descriptor passing, process sessions and process-group signals).

## Threads of the child

Automatic collection is off from the start of the child (`gc.disable()`). The world lane starts before the
environment exists. It imports and calls the backend entry, then runs `step`, `reset` and `close`. `gc.collect()`
runs only on that lane: once when the lane starts, and after every world call returns, including construction,
after the result has been converted to JSON and before the reply is sent. After each of those collections, if
automatic collection is enabled, the lane disables it and counts the moment. `close` drops the environment on
that lane first, so interpreter shutdown does not finalize it on the pipe reader. No other SDK thread of the
child keeps an environment object the factory returned.

| Thread | What it does | Why it does not finalize the environment |
|---|---|---|
| Main thread (pipe reader) | Reads requests. `unfence` and `ping` touch flags only. It does not call the factory and it does not keep the environment. | Automatic collection is off, and this thread never calls `gc.collect()`. |
| World lane `mhs-sim-host-world` | Constructs the environment, then `step`, `reset`, `close`, the JSON conversion, and every `gc.collect()`. The factory runs here, before any other SDK thread of the child holds the environment. | This is the thread that creates the environment and the thread that may finalize it. |
| Control lane `mhs-sim-host-control` | The declared stop and read-back, when the profile names them. It starts only after construction has succeeded. A stop-less host never enters the environment on this lane. | It never collects and it does not keep the environment. Cyclic garbage it creates is collected later on the world thread. A refcount `__del__` of an object this call itself drops still runs here; a declared stop is the same call as before. |
| No timer thread | The child starts none. | |
| Parent reader `mhs-sim-host-reader-<pid>` | Parses JSON replies in the endpoint. | The observation is plain JSON produced in the child. Nothing of the environment's object graph is in the reply. The endpoint's collector is not disabled or tuned. |

A thread the environment starts itself, and a call the environment makes to `gc.collect()` or `gc.enable()`, stay outside this confinement. The child turns automatic collection off again after every world call, including construction, when it finds collection enabled, and counts those moments in the ping field `gc_reenabled`, which the parent reads. The count records that the environment re-enabled collection; a collection that already ran on the environment's thread is unchanged.

A library that initialises only on the process main thread, including ROS 1 `init_node`, is outside what this host sets up: the world lane is a worker thread. `SIGINT`/`SIGTERM` still ends the child with an ordinary interpreter exit so `atexit` handlers run. A signal that
arrives while a world call is still inside the environment can let shutdown collection run on the main thread; the
normal close drops the environment on the world thread before the process exits.

## What the backend entry is

The backend's `backends` entry must be a package-relative `.module:attribute`. The endpoint never imports it: the host
process loads the driver directory as a private package, imports the module and calls the attribute on the world thread
with the driver's options (JSON values), and the result is the environment. The host describes its action and
observation spaces (`Box`, `Discrete`, `MultiDiscrete`, `MultiBinary`, `Dict`, `Tuple`) to the endpoint, which builds
the contract from them as for any Gymnasium environment; an integer `Box` publishes integer items. Actions go to the
host as JSON and are converted to the real space's arrays there; observations come back as JSON values. An `info`
value that is not JSON is sent as a type label, never failing the call; an observation that is not JSON makes the
call's outcome unknown (it ran). The stop and read-back paths are resolved on `env.unwrapped` when the environment has
one (a Gymnasium wrapper chain), else on the environment.

The child's standard input, output and error are `/dev/null`: nothing the environment prints reaches the endpoint's
streams (a stdio MCP server stays intact) or the protocol, which uses two private pipes. The child imports nothing of
the SDK and is Python 3.8 syntax, so it can run under the simulator's own interpreter: `MHS_SIM_HOST_PYTHON` (an
absolute path) selects it; the default is the endpoint's interpreter.

## Guarantees

- Containment. A `SystemExit`, `KeyboardInterrupt` or global ROS shutdown inside the environment ends that call in
  the host, never the endpoint; after one, the host accepts only `close`. `os._exit` or a crash ends the host, which
  the endpoint sees as a dead host.
- Bounded calls. Every request waits at most its declared bound. A world call (`step`, `reset`) that outlives its bound
  is never cancelled: its outcome is `unknown` (`may_have_effect`), it stays owned (new world calls are refused
  `MHS.DEVICE.BUSY` with nothing sent, the safety status is unachieved, safety reset is refused), its late answer is
  recorded and never applied, and steps need an explicit world reset afterwards. A host that dies during a call makes
  that call's outcome unknown too.
- The e-stop, when the profile names a stop. The endpoint latches first (and cancels running operations); the bridge
  then fences the host before it writes the stop request, so no world call is sent after it, and the host itself
  refuses a world call it receives after the stop. The stop runs in the host; when a world call was in flight, the
  bridge waits for it (at most `settle_timeout_s`) and sends the stop again, because the call may have undone the
  first one; then the read-back must return exactly `equals` (`True` is not `1`). Only then is the e-stop confirmed.
  A dead, broken or unresponsive host, a stop or read-back that raises or does not answer within `stop_timeout_s`, or
  any other value is an unreached safe state: `MHS.SAFETY.SAFE_STATE_UNREACHED`, the latch stays, the endpoint retries
  in the background (each retry stops afresh), and safety reset is refused until a stop is confirmed. A world call in
  flight that ends after the e-stop budget is confirmed by a later retry. The safety reset lifts the fence in the
  host; it changes nothing in the simulator.
- The e-stop, when the profile names no stop. That host has exactly one stop, the endpoint's software latch. The
  server calls no native stop and no capability, including when the bridge method overrides `Bridge.estop` and when
  a hand-built manifest lists `safe_state.achieved_by`. It does not fence the child. The receipt says `software_only`.
  The latch refuses step, reset and seed until the safety reset; the last observation stays readable. A world call
  already in flight is waited for with the e-stop budget (`settle_native_work`), the same wait an in-process bridge
  gets: if it ends within the budget the e-stop completes, and if it does not the safe state is unreached, the latch
  stays and the endpoint retries. Nothing in that path reports a simulator stop.
- Close, when a stop is declared, sends the stop and the read-back once more, waits for a world call in flight, calls
  `env.close()` in the host (an exit it raises is the environment's own close), closes the request pipe and waits for
  the host to exit, each bounded. Without a stop, close does not call a stop: it waits for a world call in flight,
  calls `env.close()`, and waits for the host to exit. A host that does not exit gets SIGTERM, which ends it with an
  ordinary interpreter exit, so `atexit` cleanup the environment registered still runs, and then SIGKILL of its
  process group. The outcome is `settled` only when a declared stop was confirmed (if the profile names one), the
  close returned and the host exited by itself; otherwise `unsettled: ...` says what happened. Processes the
  environment launched outside the host's process group (ROS nodes start their own sessions) can survive a killed
  host. A host whose endpoint vanished without closing it (its request pipe closed) runs the stop when one is
  declared, waits for a call in flight and closes the environment, each at most 10 s, then exits. A stop-less orphan
  only closes.

`readback`, when the profile names a stop, must name a state the simulator's stepping depends on: a read-back path
equal to the stop, or a final name that acknowledges a request (`success`, `status`, `status_message`, `ok`,
`result` ...) is refused at definition. The profile does not combine with physics timing, JSON checkpoints, the
asynchronous profile or the dm_env profile on one backend, and a manifest built on one backend is never projected
onto another whose profile differs.

What matches the in-process bridge: the lockstep clock, determinism reporting (from `reset_kwargs`; no seed means
determinism is not seeded), action limits derived from the described spaces, and the unsupported-snapshot result
when no checkpoint profile is declared. What cannot: physics timing needs a live `control_timestep` sample, and a
JSON checkpoint needs its getter and setter inside the child. Those combinations stay refused. The parent re-walks
the JSON observation; it does not see the environment's objects.

## The gate

The acceptance gate runs the package's fake in a real host process when that backend declares one, so every G6 and G8
check goes through the host: latched commands are refused with zero native calls, and an injected native failure gives
a failed receipt. When the profile names a stop, the e-stop must reach that stop (the gate records the host's calls).
G6 `HOST_FAIL_OPEN` then puts a filter on the host that makes the read-back answer another value, makes the stop fail,
or kills the host before the stop: each e-stop must end `failed` `MHS.SAFETY.SAFE_STATE_UNREACHED` with the latch
held. A stop-less profile is not put through `HOST_FAIL_OPEN`; the ordinary e-stop check accepts `software_only`.
G7 `HOST_PATH` checks every declared path of every backend against the clone at the pin: the first name must be an
attribute of the native class (read as for the fake's members), and every further name and every name of the read-back
field must occur in the clone. A profile that omits both paths has nothing to look up. An empty string is reported,
not skipped. A profile that names a stop is checked exactly as before. That shows that the names exist upstream, not
what they do: the reviewer traces the stop and the read-back to the state the simulator's step loop reads (REVIEW.md
item 5). The host's own members (`stop`, `readback` and the like) are not looked up upstream. The gate's network and
device guard reaches the host: under the gate it applies the same guard before it imports package code, or refuses to
start.

## Not proven

That the declared stop stops the simulator, that the read-back reads its state, that another client or a GUI does not
resume it, that the bounds suit the deployment, and anything about the processes the environment launches. A
`GymnasiumDriver` whose `native` is a factory (`native_factory`) is not supported with a hosted backend: G7 does not
resolve its paths and reports the host's members. Evidence on a fake stays `contract_checked`.
