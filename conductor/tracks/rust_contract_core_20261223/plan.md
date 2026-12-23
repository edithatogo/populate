# Plan: Contract-First Rust `populate-core`

- [x] **Slice 1 — Core Contracts & Self-Maintenance:**
  - [x] Scaffold Cargo workspace with `crates/populate-core` (`SynthesisSpec`, `MarginalConstraint`, `MarginalTarget`, `SynthesisResult`, `SynthesisReceipt`, `CareReceipt`).
  - [x] Support 1D and multi-dimensional joint marginal IPF (`dimensions: Vec<String>`), TRS integerization (`integerize_trs`), deterministic `ChaCha8Rng` sampling, JSON Schema export (`schemars`), and SHA-256 receipts.
  - [x] Keep `populate-core` domain-agnostic (`protected_strata_present` instead of hardcoded `ILOC`/`IARE`).
  - [x] Add `schemas/cohort_v1.schema.json` (JSON Schema 2020-12) with `medallion_layer: "silver"` and optional `privacy_budget`.
  - [x] Align with `edithatogo/repository-standards` via `.github/repository-standards.json` and pinned `.github/workflows/rust-maintenance.yml`.
- [ ] **Slice 2 — Columnar Storage & Python Transport:**
  - [ ] Switch internal IPF indexing to compact `Vec<u32>` category codes for 100k–2M rows.
  - [ ] Add `crates/populate-python` (`pyo3` + `maturin`) with Arrow IPC / Parquet / C Data Interface (`arrow-ffi`) I/O (zero solver logic in Python).
- [ ] **Slice 3 — Stage A Parity & Legacy Retirement:**
  - [ ] Record passing Stage A parity receipts for `cohort_v1` consumed by `edithatogo/Syspop` and `edithatogo/digitalequity`.
  - [ ] Only after Stage A parity is signed off, retire/archive corrupted legacy Python files under `src/`.
- [ ] **Slice 4 — Frontier Extensions (Reuse-First):**
  - [ ] Add IPU household + person coupling, credal interval-marginal ensemble draws (`draw_id`), `DP-IPF`/RR3 perturbation mechanisms, and `proptest` (+ optional `Kani`) kernel verification.
