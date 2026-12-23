# Release 0.9.1: decisions, record fields and the version move of every package

SDK 0.9.1 releases what `main` gained since `v0.9.0.dev0` (2026-11-08) and the nine pull requests that were open on
2026-12-22. This file is the decision record of those that change a rule (MHS-010 GOV-003) and says how the driver
packages moved to the new version.

## Decisions

On 2026-12-22 the owner of the repository instructed that every open pull request be merged and the next version be
released. That instruction is the decision for each row. No other editor commented, no vote was held, no independent
implementer has reported, and the public comment period of MHS-010 §2.1 was not used. GOV-004 applies: anyone may bring
a question back with new evidence. The changes were written by models and merged by a model on that instruction.

| Pull request | Proposal | What is accepted |
|---|---|---|
| 85 | issue 79 | `environment.source_on_path` may name a relative directory of the export, besides `true` and `false` |
| 68 | issue 64 | `environment.run_env` may set `MUJOCO_GL` and `PYOPENGL_PLATFORM` to exactly `egl`, with `EGL_PLATFORM=surfaceless` |
| 69 | issue 67 | `environment.resources.memory_mb` (512 to 65536) states the memory limit of the gate and the endpoint container |
| 71 | issue 70 | a record that is not a ROS record may install `NAME[extras] @ git+https://HOST/OWNER/REPO@<40-hex commit>` |
| 76 | none | the MCP client bridge withholds or withdraws a stop confirmation when a later read observes the peer running |
| 54 | none | SAFE-014 treats a side at the largest float as a coverage gap: skipped, never passed |
| 29 | issue 30 | F1 is integrated dynamics and `timestep_ms` is the duration of one exposed tick; its own record is `FIDELITY-LEVELS-AND-TICKS.md` |
| 43, 24 | none | six ROS 2 packages that cite companion sources, merged on the local gate and their recorded results |

The four record fields are additive (GOV-024): every record already on `main` is valid as before and gives the same
container plan. Requirement changed: FID-015. None is added or removed. Suite: 1.4.1 to 1.5.0.

### Companion sources and CI

The CI job "driver packages" fetches the upstream clone of a changed package, not the companion sources a package cites.
`tools/fetch_companions.py` says that this fetch needs a recorded authorisation. Nothing here gives one, and the workflow
is unchanged. The job is therefore red on a pull request that changes such a package. The six packages passed the command
that job runs, `collect.py --recorded`, on a machine that has the pinned companions.

## What pull request 76 leaves open

Four rounds of independent model review did not end in "sound". Known and not fixed in 0.9.1:

1. A plain `Bridge` adapter that forwards to an `McpClientBridge` is not recognised; its stop is confirmed without the
   new check.
2. A supervisor can queue `confirmed: true` after a revocation and before its listener runs; the `false` event follows.
3. The foreground safety event carries the result at the instant of the check. If the revocation lands before that event
   is sent, no correcting event follows. The status is right.
4. Listeners run one after another, so a subscriber that blocks a push write delays the clearing of the next device.
   Status already reports that device unconfirmed.
5. A subclass that calls `super().estop()` in a worker thread loses the proof of that call: the stop is reported
   unconfirmed and recovery starts.

Items 1 to 3 were so before the change. Item 4 delays a recovery that did not exist before. Item 5 is new and reports
less than before, not more.

## How the packages moved to 0.9.1

`reference.json`, `REFERENCE.md` and `driver.lock.json` name the SDK version, and `gate.digest` in `RESULT.json` covers
it. The version was replaced in those three files of the 879 packages that have them, the gate was run again on the fake
backend for all 914 package records, and the new digest was written only where this held: the new report, with the old
version put back, has exactly the digest that was recorded. The gate then found the same thing as before, down to every
warning. That held for 910 records. The other four:

- `robots/darshmenon__ur3_ros2_pick_and_place` (pass): the recorded digest was that of a run beside a stray
  `__pycache__` directory, whose `G1.BYTECODE` warning it covered. Putting such a directory back gives that digest
  exactly. The package has not changed since; the record now holds the digest of a clean run.
- `labs/anoryth__alim_seq` (blocked): the digest was stale before this release. Refreshed; it stays blocked.
- `labs/k-dense-ai__lab-instrument-mcps` and `labs/qcodespp__qcodespp` (blocked): their failing test prints ids that
  differ in every run, so no digest can be reproduced. Left as recorded.

`fake_gate_digest` in `sim.lock.json` was moved together with `gate.digest` under the same condition. No simulator was
run for this. `gate.sdk_version` in `sim.lock.json` still says which SDK the run on the real simulator used
(`0.9.0.dev0`), and `checked_at` is unchanged. No `reviewed_by` changed; every one is null.
