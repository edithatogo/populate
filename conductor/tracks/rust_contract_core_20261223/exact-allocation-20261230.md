# Exact allocation implementation record

## Baseline and ownership

The 30 December 2026 connector read identified `edithatogo/populate`,
repository `1014075028`, default branch `main`, at
`440118f6b2dc5c83177c4f941c6127f3aa33115b`. No open PR was returned.
All 72 source blobs and tree `c1fd3a1c3ccbb49fd7fb3318c51e32c8f72ba44b`
were checked against the GitHub identities before editing. The upstream
allocator from PR #22 was present. An exact-rational entry point was absent.

This change belongs to the existing Rust contract core track and Digital
Equity Track 20 upstream-integration workstream. Shared consumer registers,
empirical data, scientific acceptance and publication approval are outside
this change. The historical Markdown inventory and legacy Python source
are retained without edits.

## Change and controls

Add a separate exact-rational allocator and thin PyO3 entry point. Preserve
the binary64 and TRS operations. The
[policy description](../../../docs/exact-allocation.md) defines exact totals,
index tie-breaking and input/output limits. Native
tests compare a bounded integer oracle; the Python driver compares the
compiled provider with `Fraction`, including the frozen 240-cell digest
and the distinct near-tie result.

Arbitrary precision uses `num-bigint`, `num-rational` and `num-traits`.
The five new lock entries initially use the package versions and checksums
already recorded in the sibling Voiage Rust lock. The existing Populate
dependency entries are retained. The hosted locked build must validate
the dependency graph before receiving.

## Verification boundary

The initial local offline workspace test failed because `rand_chacha`
was absent from the available Cargo cache. This is missing build evidence,
not a passing native run. Local Rust 1.99 formatting is supplemental;
the hosted workflow builds and tests with its declared stable toolchain
and Python 3.15.1. Original failed runs and superseded results must be
retained separately from successful receiving evidence.

The workflow exports the independent comparison receipt with the compiled
library digest and actual source checkout identity. Upstream review and
protected receiving, the consumer's exact pin and typed exchange, and
full fitting parity remain outstanding until their own receipts exist.
No Digital Equity production mirror retires in this change.

Rollback removes the new exact entry point and its tests, documentation,
dependencies and new comparison step. Existing allocation APIs and
historical reproducibility controls remain available throughout.
