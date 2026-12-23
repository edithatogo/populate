# Spec: Contract-First Rust `populate-core`

## Goal
Replace the unparseable Python prototype incrementally with a minimal,
contract-first Rust library reusing standard crates (`serde`, `schemars`,
`rand`/`rand_chacha`, `sha2`, `thiserror`, `tracing`).

## Non-Goals (YAGNI)
- No port of `sdv` or live ABS/StatsNZ HTTP scrapers into `populate-core`.
- No Anthropic Rattle compiler dependency (unmaintained research preview, x86-64 Linux only).
- No removal of legacy Python `src/` files until Stage A parity is confirmed.
