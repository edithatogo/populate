# Plan: Contract-First Rust `populate-core`

- [x] Scaffold Cargo workspace with `crates/populate-core` (`SynthesisSpec`, `MarginalConstraint`, `SynthesisResult`, `SynthesisReceipt`, `CareReceipt`).
- [x] Implement `synthesize_ipf`, `sample_indices` (`ChaCha8Rng`), JSON Schema export (`schemars`), and SHA-256 receipts.
- [x] Align with `edithatogo/repository-standards` via `.github/repository-standards.json` and pinned `.github/workflows/rust-maintenance.yml`.
- [ ] Add `crates/populate-py` (`pyo3` + `maturin` transport-only bindings) and Arrow/Polars I/O.
- [ ] Repair/retire legacy corrupted Python files under `src/` after Stage A parity is signed off by `edithatogo/digitalequity`.
