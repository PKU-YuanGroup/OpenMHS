# MCP stop: the events of a revoked proof, and stops without a context

Issue 88, items 2 to 5, and what was left of item 1 ([`FORWARDED-MCP-STOP.md`](FORWARDED-MCP-STOP.md)). An e-stop that
reaches an MCP peer is confirmed only while the peer's bridge holds the proof of that stop. The status followed that rule.
The events, the retry and two ways to send the stop did not.

## The defects and the rules now

| Item | Before | Now |
|---|---|---|
| 1, rest | An adapter that forwarded the stop on a plain new thread or a thread pool was confirmed without a proof, also when the peer had refused the stop | The stop counts and needs its proof |
| 2 | The background retry could queue `confirmed: true` after the proof was revoked, until the listener of the revocation ran | Every event is decided on the proofs, under the lock it is queued with. A revocation marks its token before it waits for that lock, so no confirmation is decided after one |
| 3 | The event of the e-stop call reported the check made before the receipt. A revocation after that check was never corrected | The event reports what `mhs.safety.status` says when it is queued. When that changes later, another event follows |
| 4 | The listener of one device wrote push events itself. A subscriber that did not read held up the clearing and the retry of the next device | A listener queues its event and never writes. The writer thread of the stdio transport sends it as soon as earlier writes are through, and what is still queued when that thread has ended is written before the transport is detached |
| 5 | `super().estop()` on a thread of its own lost its proof: the stop was never confirmed and was retried without end | The stop counts and keeps its proof |

Items 1 and 5 have one cause. A stop is recorded in the context of the stop path, and a plain new thread, a thread pool or
an empty `contextvars.Context()` has none. Such a stop now counts for every stop path that was in progress in the process
from its beginning to its end (`mhs.signals.stop_records`). It never replaces a stop that the stop path sent to the same
bridge in its own context: a refused stop stays refused when somebody else stops the peer. A context that outlives its stop
path, as in a worker thread started by an earlier stop, counts as none. Where Python lets a new thread inherit the context
(`-X thread_inherit_context=1`, the default of free-threaded builds from 3.14), the stop of such a thread has one.

Item 4 had the same effect in two more places, for every bridge: the call of a failed e-stop and the background retry wrote
events before they went on. A client that had stopped reading its pipe could so hold back the retry of SAFE-040. The call
now starts the retry first and writes afterwards. The retry thread never writes.

Items 2 and 3 have one rule now, for every bridge. After each change of the confirmation, by a revocation, by the retry, or
by a stop that the server repeats by itself (after an e-stop during a reset, a replay or a restore), the endpoint compares
what holds with the last safety event of the device and sends `confirmed: true` or `confirmed: false` when they differ. The
last safety event of a latched device therefore agrees with `estop.confirmed`. Before, a repeated stop sent no event, so an
earlier event could stay wrong. The event of a reset is queued when the latch is released and no longer after its receipt,
so it cannot come after the events of the next e-stop. When a reset releases an e-stop whose call has not queued its event
yet, that event still follows. If the device is still released then, the event has the result of the call and a second
release event comes after it. If another e-stop holds the device, the event reports what holds now, like every other.

## What it does not cover

- A stop without a context counts for every stop path in progress, whoever sent it: the adapter of another device whose
  e-stop runs at the same moment, or code that calls `estop` of an MCP bridge by itself. A device can so be reported
  unconfirmed because of a peer that is not its own, and the retry then stops it again. Stops that carry their context
  avoid this: they count for one stop path only.
- An adapter that returns before its forwarded stop has returned is still confirmed without a proof. It must wait
  (`MHS/sdk/docs/mcp-client.md`).
- The receipt still states the check, not what follows it. Evidence is not rewritten.

No specification text, schema, wire field or package record changes; the event has the form the background retry already
sent. Tests: `MHS/sdk/tests/driver/test_mcp_estop_budget.py`. Those for each item fail without the change.
