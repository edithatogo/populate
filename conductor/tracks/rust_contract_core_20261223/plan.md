# Plan: Contract-First Rust `populate-core`

- [x] **Slice 1 — Core Contracts & Self-Maintenance:**
  - [x] Scaffold Cargo workspace with `crates/populate-core` (`SynthesisSpec`,
    `MarginalConstraint`, `MarginalTarget`, `SynthesisResult`,
    `SynthesisReceipt`, `CareReceipt`).
  - [x] Support 1D and multi-dimensional joint marginal IPF (`dimensions:
    Vec<String>`), TRS integerization (`integerize_trs`), deterministic
    `ChaCha8Rng` sampling, JSON Schema export (`schemars`), and SHA-256
    receipts.
  - [x] Keep `populate-core` domain-agnostic (`protected_strata_present`
    instead of hardcoded `ILOC`/`IARE`).
  - [x] Add `schemas/cohort_v1.schema.json` (JSON Schema 2020-12) with
    `medallion_layer: "silver"` and optional `privacy_budget`.
  - [x] Align with `edithatogo/repository-standards` via
    `.github/repository-standards.json` and pinned
    `.github/workflows/rust-maintenance.yml`.
- [ ] **Slice 2 — Columnar Storage & Python Transport:**
  - [x] Switch internal IPF indexing to compact `Vec<u32>` category codes
    (`synthesize_ipf_columnar`) for 100k–2M rows.
  - [x] Add `crates/populate-python` (`pyo3` + `maturin` JSON transport, zero
    solver logic in Python).
  - [ ] Add Arrow IPC / Parquet / C Data Interface (`arrow-ffi`) transport.
- [ ] **Slice 3 — Stage A Parity & Legacy Retirement:**
  - [~] Qualify the separate
    [exact-rational allocation policy](../../../docs/exact-allocation.md)
    against the preserved near-tie control and independent integer and
    Fraction oracles. Retain binary64 and TRS policies. Upstream receiving,
    consumer exchange and full fitting parity remain separate gates.
    See the [implementation record](exact-allocation-20261230.md), including
    the failed initial local build.
  - [ ] Record passing Stage A parity receipts for `cohort_v1` consumed by
    `edithatogo/Syspop` and `edithatogo/digitalequity`.
  - [ ] Only after Stage A parity is signed off, retire/archive corrupted
    legacy Python files under `src/`.
- [ ] **Slice 4 — Frontier Extensions (Reuse-First):**
  - [x] Add IPU household + person coupling (`synthesize_ipu`), credal
    interval-marginal ensemble draws (`synthesize_credal_ensemble`), `DP-IPF`
    Laplace perturbation (`perturb_marginals_laplace`), and bounded 50-seed TRS
    invariant tests.
  - [ ] Add `crates/populate-python` Arrow C Data Interface (`arrow-ffi`) and
    optional `Kani` bounded proofs.
