# An MCP stop behind an adapter needs the same proof

Issue 88, item 1. Pull request 76 made the server ask an MCP bridge for a revocable proof before it confirms an e-stop.
It asked only when the device's bridge was an `McpClientBridge` or an `McpClientDriver` itself.

## The defect

A plain `Bridge` adapter that forwards `estop` to one of these was treated like any other bridge: the stop was confirmed
when the call returned. Two cases were wrong, and nothing else reported them:

- A read after the stop observes the peer in `RUN`. `estop.confirmed` stayed true and no recovery started.
- The peer refuses the stop and keeps running. The MCP bridge returns `safe_state_achieved: false`, the server does not
  read that value, and the receipt said `completed`.

## The rule now

A run of the stop path lists every MCP bridge it stopped. The e-stop is confirmed only while each of them holds the
proof of that stop. A stop without a proof is a failed stop: the latch stays, the receipt says `failed` and the SAFE-040
recovery runs. The list is made from what happened, not from the type of the device's bridge:

| The MCP bridge | How it is found |
|---|---|
| is the device's own bridge | as before |
| was stopped in the context of the stop path (`estop`, a bound stop capability, a safe-state action) | its `estop` records itself and its proof in a context variable (`mhs.signals.STOP_RECORD`) |

The context variable follows the stop into an event loop, `asyncio.to_thread` and a copied context. All proofs must hold
at one instant before the stop is confirmed. An MCP bridge that the adapter does not stop is not asked: an adapter with a
stop of its own may read an MCP peer without answering for it.

## What it does not cover

This section describes SDK 0.9.2. [`MCP-STOP-EVENTS.md`](MCP-STOP-EVENTS.md) covers stops on a plain new thread since.

An adapter that forwards the stop on a plain new thread or a thread pool, without passing the context on, is still not
recognised, and its stop is confirmed without a proof. `MHS/sdk/docs/mcp-client.md` says what such an adapter must do:
run the forwarded stop with `contextvars.copy_context().run`, and return only when it has returned. A search of the
adapter's attributes for MCP bridges was tried and taken out. Two independent model reviews showed that it could miss a
bridge, blame an adapter for a peer it only reads, and run adapter code before the stop is sent.

A class derived from `McpClientBridge` that calls `super().estop()` outside that context, on a plain new thread (item 5 of
issue 88) or in an empty `contextvars.Context()`, has no recorded proof. Its stop is reported unconfirmed, never confirmed.

Items 2 to 5 of issue 88 are unchanged. No specification text, schema, wire field or package record changes. No package
in this repository has such an adapter. The tests are in `MHS/sdk/tests/driver/test_mcp_estop_budget.py`; the ones for
the two cases above fail without the change.
