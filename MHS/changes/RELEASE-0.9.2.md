# Release 0.9.2: the forwarded MCP stop, and the version move of every package

SDK 0.9.2 releases what `main` gained since `v0.9.1` (2026-12-22), on the repository owner's instruction of 2026-12-23:

- pull request 92, an e-stop that a `Bridge` adapter forwards to an MCP bridge needs the same proof
  ([`FORWARDED-MCP-STOP.md`](FORWARDED-MCP-STOP.md));
- pull request 90, CI fetches the companion sources a changed package cites
  ([`CI-COMPANION-FETCH.md`](CI-COMPANION-FETCH.md)).

No proposal is accepted and no rule changes. The specification text, the schemas, the capability catalogue, the
conformance suite and the wire revision are those of 0.9.1; only the version number in their examples moved.

## What stays open

Item 1 of issue 88 is fixed for a stop forwarded in the context of the stop path. An adapter that forwards it on a plain
new thread without passing the context on is still confirmed without a proof. Items 2 to 5, listed in
[`RELEASE-0.9.1.md`](RELEASE-0.9.1.md), are unchanged.

## How the packages moved to 0.9.2

As for 0.9.1. The SDK version was replaced in `reference.json`, `REFERENCE.md` and `driver.lock.json` of the 879 packages
that have them, the gate was run again on the fake backend for all 914 package records, and the new digest was written
only where the new report, with the old version put back, has exactly the digest that was recorded. That held for 911
records, among them all 799 that are recorded as a pass. The other three are blocked and stay blocked:

- `robots/autorally__autorally`: a finding quotes a measured time, 2.00 s then and 2.01 s now, against a bound of 2.0 s.
  Nothing else differs. The record holds the digest of the new run, which three more runs repeated.
- `labs/k-dense-ai__lab-instrument-mcps` and `labs/qcodespp__qcodespp`: their failing test prints ids that differ in
  every run, so no digest can be reproduced. Left as recorded.

`fake_gate_digest` in `sim.lock.json` was moved together with `gate.digest` under the same condition. `gate.sdk_version`
in `sim.lock.json` still says which SDK the run on the real simulator used, and `checked_at` is unchanged. No
`reviewed_by` changed; every one is null.

The CI job "driver packages" gates every changed package, and a version move changes all of them. It is red on the
release pull request, as it was for 0.9.1: three packages name an upstream repository that is no longer on GitHub (issue
89), and the job stops at the first one it cannot fetch.
