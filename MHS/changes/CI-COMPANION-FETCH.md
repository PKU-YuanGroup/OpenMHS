# CI fetches the companion sources a changed package cites

The CI job "driver packages" runs the acceptance gate on every package a pull request changes. It fetched the package's
own upstream clone, but not the companion sources that 28 packages cite, so gate G1 refused every pull request that
changed one of them. The job now fetches those sources too, each at the commit the card pins.

## Decision

`tools/fetch_companions.py` uses the network only as an act the user authorised. On 2026-12-23 the repository owner was
asked whether CI may fetch companion sources over the network when it checks driver packages, and answered: allow the
change of CI. That is the recorded authorisation for this one use. It is option (a) of pull request 24.

## What the job does

| Kind of companion | Packages cite | Fetched by |
|---|---|---|
| a clone at its own pinned commit (`lock`) | 46 times, 14 clones | `tools/fetch_companions.py <changed packages> --network` |
| another repository of the corpus | 17 times, 2 repositories | `tools/fetch_clone.py <package> --companions` (new option) |

- Only packages the pull request changes are considered, and only the companions their cards name.
- The first command is called once for all changed packages. Packages share clones, and `LOCK.json` lists every package
  that needs one; a second call for another package would be refused.
- A companion that cannot be fetched is not an error of the fetch step. The gate then refuses the package
  (`G1.NO_COMPANION_CLONE`), so the job is still red.
- `--companions` refuses a corpus companion whose pin or path differs from that repository's own card.

## What it does not change

The gate, its rules and every record are the same. The fetch is the one the tools already had: a shallow fetch of one
commit, without git hooks, credentials, git-lfs downloads or submodules for `lock` companions, then a check of the commit
and the work tree. The gate reads companion sources as text and runs none of them. The job's token can only read
repository contents, as before. A package whose own upstream repository is gone (issue 89) still makes the job red.
