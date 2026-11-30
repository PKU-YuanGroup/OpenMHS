# SERVE-CLOSE-SIGNALS — a stop signal no longer interrupts `mhs serve` while it closes

`mhs serve` turns SIGTERM into the same unwinding as Ctrl-C, so that a stopped endpoint closes its drivers, its state directory and its artifact store. That handler stayed active while the close itself ran. A stdio client closes the pipe and then terminates the process: the pipe makes the serving mode return and the close begin, and the signal then raised `KeyboardInterrupt` inside the close. The rest of the close was skipped (the exit status became 130), and a native resource could be interrupted between two steps of its release.

One recorded simulation showed it as a process that never ended. `isri-aist/RoboManipBaselines` holds four OSMesa contexts. The interrupt arrived inside the destruction of the first one, after the native call and before its Python owner cleared the reference; when the interpreter exited, the owner's finalizer destroyed the same context again, and that call did not return. The simulator container stayed, using a full processor core, after every client session. In eight sessions on one machine, three of four ended that way without this change and none of four with it.

While `mhs serve` closes a driver directory or adapter (`--stdio`, `--mcp` and `--port`), SIGTERM and SIGINT are now noted and have no other effect; the handlers that were installed before come back afterwards. An interrupt before the close begins behaves as before: 130 before serving is entered, 0 after.

`tests/test_serve_stdio_artifacts.py` delivers each signal to the process in the middle of a server's close, for `--stdio` and `--mcp`, and checks that the close ends, the store directory is gone, the stdio channel is released, the exit status is 0 and the previous handlers are back. The case fails on the code before this change.

Not changed: a client that terminates the endpoint before the pipe is closed still interrupts serving, as intended. The reference endpoints (`conveyor`, `lab`, `arm`, `replay`) own no driver and keep their path.
