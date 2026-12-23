# Contributing to `populate`

- Keep `crates/populate-core` minimal, deterministic, and domain-agnostic.
- Run `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D
  warnings`, and `cargo test --workspace` before opening a PR.
- Keep all GitHub Actions pinned to full 40-character commit SHAs and use
  Renovate (`renovate.json`) rather than Dependabot.
- Legacy Python files under `src/` remain untouched until Stage A parity
  receipts pass (see `conductor/tracks/rust_contract_core_20261223/`).
