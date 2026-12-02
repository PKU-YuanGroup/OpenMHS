# Isolated simulator host (`isolated_process_v1`)

Some simulator environments cannot share the endpoint's process. Their constructor launches ROS and a simulator,
their `close()` signals a global `rospy` shutdown and calls `sys.exit`, a failed service call can end in
`sys.exit` too, and ROS 1 must initialise its node on a main thread. A `GymnasiumDriver` backend can declare that its
environment is built and driven in a child process that the endpoint starts and owns, and how that environment's
simulator is stopped and how the stop is read back (`mhs.bridge.sim_host`; the child is
`mhs.bridge.sim_host_child`):

```python
class PandaReach(GymnasiumDriver):
    backends = {"fake": ".fake:FakePandaReachEnv", "sim": ".host:make_env"}
    process_by_backend = {"sim": {
        "mode": "isolated_process_v1",
        "reset_kwargs": ["seed", "options"],          # the reset inputs to forward to the native environment
        "start_timeout_s": 900.0,                      # child start, construction and the space description
        "step_timeout_s": 60.0, "reset_timeout_s": 300.0, "close_timeout_s": 60.0,
        "stop": "gazebo.pause_proxy",                  # a public attribute path, called with no argument
        "readback": {"path": "gazebo.get_physics_properties", "field": "pause", "equals": True},
        "stop_timeout_s": 5.0,                         # each stop, read-back and unfence round trip
        "settle_timeout_s": 60.0,                      # a world call in flight at the stop must end within this
        "source_refs": ["src/ros_gazebo_gym/core/gazebo_connection.py:136-148"],
    }, "fake": {...}}
```

`reset_kwargs` selects which of `seed` and `options` the bridge forwards. If a native `reset` requires additional
arguments, declare them in that backend's optional `reset_defaults` mapping, for example
`"reset_defaults": {"shape_keys": ["cube"], "hand_orientation": {"yaw": 0.5}}`. The host passes these constants
alongside the forwarded keywords on every native reset, including the first step's implicit reset, explicit resets
and autoresets. As with `env_kwargs`, the values are deployment configuration. Cite the upstream reset signature
and the basis for the chosen values in the package's source references. Only the bridge's existing reset inputs are
published in the reset input schema.

The mapping accepts up to 16 Python identifier keys (in NFKC form, the spelling Python binds) and 4 KiB of compact
JSON, nested at most 32 levels. `seed` and `options` are reserved, and keys must be disjoint from `reset_kwargs`.
Values may be strings, integers, finite floats, booleans, `None`, or lists and dictionaries of those values.
Dictionary keys must be strings, and strings must be valid Unicode text. The native parameters must accept
keywords: a positional-only parameter cannot be supplied this way. The constants travel in every reset request, so
they share the host's request size limit with the forwarded `options`.

A simulation that has no upstream stop names the reserved built-in on both sides. The spelling is not an attribute path:

```python
process_by_backend = {"sim": {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],                           # forward neither seed nor options
    "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0, "close_timeout_s": 60.0,
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "stop_timeout_s": 5.0, "settle_timeout_s": 60.0,
}}
```

`halt` is the only built-in. `stop` and `readback` are both that declaration, or both attribute paths; a mix, an extra key or another name is refused where the profile is resolved (`ProcessProfile.resolve`, which `GymnasiumDriver` runs for every `process_by_backend` entry). The same rules as any process host apply: `fake` and `sim` only, and `hardware` is refused. The bounds above are one package's choices, not SDK limits.

The declaration is a contract about a source-reviewed backend: the paths, bounds and citation strings configure the
SDK; they prove nothing about the simulator. The bounds are package choices and must be labelled as such.
The host is POSIX only (descriptor passing, process sessions and process-group signals).

## What the backend entry is

The backend's `backends` entry must be a package-relative `.module:attribute`. The endpoint never imports it: the host
process loads the driver directory as a private package, imports the module and calls the attribute with the driver's
options (JSON values), and the result is the environment. An attribute-path profile does that on the child's main
thread (ROS 1 must initialise its node there). A built-in halt profile does it on the world lane, the thread that
later resets, steps and closes the environment. The host describes its action and
observation spaces (`Box`, `Discrete`, `MultiDiscrete`, `MultiBinary`, `Dict`, `Tuple`) to the endpoint, which builds
the contract from them as for any Gymnasium environment. An integer `Box` publishes integer items. Actions go to the
host as JSON and are converted to the real space's arrays there. The stop and read-back paths are resolved on
`env.unwrapped` when the environment has one (a Gymnasium wrapper chain), else on the environment.

### Deriving the observation space at startup

A backend whose environment leaves `observation_space` absent or `None` can declare
`"observation_space": "from_reset"` in its host profile. Startup fails if the environment already defines a space.
Immediately after construction, within `start_timeout_s`, the child calls the native `reset` once with the profile's
`reset_defaults` and without forwarding `seed` or `options`. The package must disclose this extra reset and that it
advances the environment's random stream before the bridge's first reset.

The host derives the space from the returned observation. NumPy arrays produce `Box` spaces with the same shape
and dtype. Boolean bounds are 0 and 1, integer bounds are the dtype's range (0 through 255 for `uint8`), and
floating-point bounds are unbounded. Python booleans, integers and floats produce scalar boxes. Dictionaries
produce `Dict` spaces in observation key order. Tuples and lists of arrays produce `Tuple` spaces. A reset that
returns a tuple must be `(observation, info)` with a dictionary `info`, as the bridge reads it; any other tuple
result is ambiguous and fails startup. Masked arrays, extended-precision floats (such as `longdouble`) and any other
unsupported value fail startup and report their path in the observation; declare the space for such environments.

The derived space is fixed for the host's lifetime, and the bridge encodes later observations against it exactly as
against a declared space: it does not validate their shape, dtype or keys in general. A shorter vector or an added
key is published as returned; a camera observation with the wrong shape is returned inline and fails a render request
for that camera. The existing frame and checkpoint rules apply to the derived space.

### Array transport

The child embeds a `numpy.ndarray` (any subclass except a masked array) with at least 4,096 elements and at most 32 axes
in the JSON reply as
`{"__mhs_ndarray__": {"dtype": "|u1", "shape": [720, 1280, 3], "data": "..."}}`.
The fields are NumPy's `dtype.str`, a list of axis lengths, and base64 of the raw C-order bytes.
`__mhs_ndarray__` is reserved in environment mappings, including `info`. The encoding supports bool, 8-, 16-, 32-
and 64-bit signed and unsigned integers, and 16-, 32- and 64-bit floats, in either byte order where applicable.
The endpoint uses NumPy to rebuild writable, C-contiguous arrays. Large NumPy `Box` bounds can use this same
encoding when their shape matches the declared space. Other bounds retain the flat-list encoding.

Smaller arrays, other array subclasses, NumPy scalars and other dtypes use the existing JSON conversion. Unsupported leaves in `info`
become type labels. Each world result field retains its 1,000,000-item JSON budget, and a binary array counts as one
item. A reply has a combined budget of 64 MiB of raw array data and a 104 MiB line limit including base64 and JSON.
The parent checks every marker's metadata and the combined budget before allocating arrays. During decoding it
holds up to 64 MiB of array storage for the reply, plus less than 1 MiB of temporary base64 and decoded chunks.
This is in addition to the wire line (up to 104 MiB) and the parsed JSON objects, including base64 strings.
Line extraction can briefly hold both the receive buffer and the extracted line. JSON parsing also holds the
decoded Unicode text alongside the wire line and parsed objects. The text takes about one byte per character for
ASCII replies and can take up to four for replies containing Unicode. The limits bound the wire and array
payloads. Total peak memory also depends on Python's parsed-object overhead and the JSON contents.

Requests keep their 16 MiB line limit. If the result of a step or reset cannot be encoded, exceeds a budget, or
contains a malformed array marker on receipt, the outcome is unknown and the bridge applies no part of that result.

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
- The e-stop. The endpoint latches first (and cancels running operations); the bridge then fences the host before it
  writes the stop request, so no world call is sent after it, and the host itself refuses a world call it receives
  after the stop. The stop runs in the host; when a world call was in flight, the bridge waits for it (at most
  `settle_timeout_s`) and sends the stop again, because the call may have undone the first one; then the read-back
  must return exactly `equals` (`True` is not `1`). Only then is the e-stop confirmed. A dead, broken or unresponsive
  host, a stop or read-back that raises or does not answer within `stop_timeout_s`, or any other value is an
  unreached safe state: `MHS.SAFETY.SAFE_STATE_UNREACHED`, the latch stays, the endpoint retries in the background
  (each retry stops afresh), and safety reset is refused until a stop is confirmed. A world call in flight that ends
  after the e-stop budget is confirmed by a later retry. The safety reset lifts the fence in the host; it changes
  nothing in the simulator. For the built-in halt the same path applies: see below.
- Close sends the stop and the read-back once more, waits for a world call in flight, calls `env.close()` in the host
  (an exit it raises is the environment's own close), closes the request pipe and waits for the host to exit, each
  bounded. A host that does not exit gets SIGTERM, which ends it with an ordinary interpreter exit, so `atexit`
  cleanup the environment registered still runs, and then SIGKILL of its process group. The outcome is `settled` only
  when the stop was confirmed, the close returned and the host exited by itself; otherwise `unsettled: ...` says
  what happened. Processes the environment launched outside the host's process group (ROS nodes start their own
  sessions) can survive a killed host. A host whose endpoint vanished without closing it (its request pipe closed)
  runs the stop, waits for a call in flight and closes the environment, each at most 10 s, then exits.

`readback` must name a state the simulator's stepping depends on: a read-back path equal to the stop, or a final
name that acknowledges a request (`success`, `status`, `status_message`, `ok`, `result` ...) is refused at
definition. The profile does not combine with physics timing, JSON checkpoints, the asynchronous profile or the dm_env
profile on one backend, and a manifest built on one backend is never projected onto another whose profile differs.
The Gymnasium bridge applies its usual frame rules to the reconstructed observation space. It publishes recognised
uint8 frames as descriptors, keeps float depth arrays as JSON, and binds `cap.world.render.v1` for publishable
cameras. Render uses the latest observation the bridge holds. A frame reaches the bridge as an array only when it has at least 4,096 elements; with a `frame_min_samples` below that, a smaller hosted frame arrives as JSON and is published as the main branch publishes it, unlike the same frame in process.

## The built-in halt

`{"builtin": "halt"}` is a declared stop that the child implements itself. The public label, and the native stop the
manifest records, is `builtin:halt`. On the control lane, `halt` sets a flag and fences the host. It does not call the
environment. From then on `step` and `reset` are refused with the same fenced-host error an attribute-path stop gives.
`close` stays accepted. The read-back value is `True` only when the flag is set and no world call is running. The
read-back does not wait: a step that was already running finishes (it cannot be interrupted), the bridge's existing
settle wait bounds that, and the read-back confirms only after the step has returned. Past `settle_timeout_s` the
e-stop is the same unreached safe state a declared stop reports when a world call does not settle (the bridge raises
`MHS.OUTCOME.UNKNOWN` and reports `safe_state_achieved` false; an endpoint's receipt for it is
`MHS.SAFETY.SAFE_STATE_UNREACHED` with the latch engaged). A direct read-back during that step returns false and does
not confirm. A world call ends in one place, in a fixed order: the environment's native results are dropped, a raised
exception is reduced to its wire form and then dropped whole (its frames and whatever the exception object refers
to), the collection runs on the world lane, and only then is the call reported idle. While
a finalizer of that call still runs (garbage the step left behind, or an object its `info` owned), the call counts
as running and the read-back stays false. A collection that itself fails is reported as the outcome of that call
(the call took effect, its result is unknown) and the lane is idle again.

Two budgets apply and they are separate. `settle_timeout_s` bounds how long the host waits for a world call in
flight. The endpoint's e-stop receipt has its own deadline: the manifest's `safety.estop.latency_ms` (one second
unless the driver states another), further bounded by the request's deadline. When a step in flight outlasts that
deadline the receipt reports the safe state as not reached, with the latch engaged, even if the child's read-back
turns true a moment later. That is the conservative answer. The endpoint keeps confirming in the background;
`mhs.safety.reset` is refused (`MHS.SAFETY.RESET_REFUSED`) until the endpoint itself has confirmed the stop, so an
operator waits for that confirmation and does not go by the child's read-back alone.

`mhs.safety.reset` is the release, the same `unfence` an attribute-path host uses. It clears the halt flag and the
fence. World calls are accepted again and the read-back is no longer `True`. The simulation is not rewound. There is
no separate simulator pause left engaged: the flag is the stop.

Only a built-in halt profile changes how the child is threaded. The environment is constructed on the world lane.
Automatic garbage collection is off in the child, and that lane runs `gc.collect()` after construction and after each
world call (`step`, `reset`, `close`), so a finalizer of an object dropped on that lane runs there before the call's
reply. `close` drops the child's own references to the environment before that last collection, so what the
environment owns (a render context held through a reference cycle) is finalized on the world lane too, also when
`close` raises or asks the interpreter to exit; after `close` the child refuses further world calls. Two limits are outside this confinement: a library thread that enables or runs collection itself, and an
abnormal exit (SIGKILL) that skips finalizers. A factory that registers a signal handler fails construction, because
the world lane is not the main thread; the same factory still runs on an attribute-path profile, which constructs on
the main thread. An attribute-path profile keeps the main branch's construction thread, lanes, garbage collection and
operating notes.

The e-stop receipt is the declared-stop receipt. The stop was performed by the simulator's host and confirmed by
read-back, so the receipt's `estop` field is `engaged` when the read-back confirms, with `safe_state_achieved` true
and the device's `safe_state` text. The manifest's native stop name is `builtin:halt`. A stop that does not confirm
stays `MHS.SAFETY.SAFE_STATE_UNREACHED`. The driver's `safe_state` text says that this stop is the SDK simulation host
refusing to advance the simulation, not an upstream function.

## The gate

The acceptance gate runs the package's fake in a real host process, so every G6 and G8 check goes through the host:
the e-stop must reach the declared stop (the gate records the host's calls), latched commands are refused with zero
native calls, and an injected native failure gives a failed receipt. G6 `HOST_FAIL_OPEN` then puts a filter on the
host that makes the read-back answer another value, makes the stop fail, or kills the host before the stop: each
e-stop must end `failed` `MHS.SAFETY.SAFE_STATE_UNREACHED` with the latch held. G7 `HOST_PATH` checks every declared
path of every backend against the clone at the pin: the first name must be an attribute of the native class (read as
for the fake's members), and every further name and every name of the read-back field must occur in the clone. That
shows that the names exist upstream, not what they do: the reviewer traces the stop and the read-back to the state the
simulator's step loop reads (REVIEW.md item 5). The host's own members (`stop`, `readback` and the like) are not
looked up upstream. A built-in declaration is not a string path, so `HOST_PATH` does not look it up in the clone.
The gate's network and device guard reaches the host: under the gate it applies the same guard
before it imports package code, or refuses to start.

## Not proven

That the declared stop stops the simulator, that the read-back reads its state, that another client or a GUI does not
resume it, that the bounds suit the deployment, and anything about the processes the environment launches. For the
built-in halt, the stop is the host refusing further world calls; it is not a claim that an in-flight step can be
interrupted, that a library which collects on its own thread will finalize on the world lane, or that an abnormal
exit runs finalizers. A
`GymnasiumDriver` whose `native` is a factory (`native_factory`) is not supported with a hosted backend: G7 does not
resolve its paths and reports the host's members. Evidence on a fake stays `contract_checked`.
