# Spec: Contract-First Rust `populate-core`

## Goal
Provide the domain-agnostic statistical weighting and microdata synthesis
kernel (`populate.cohort.v1`) for the `edithatogo` Rust-centred scientific
ecosystem, reusing standard crates (`serde`, `schemars`, `rand`/`rand_chacha`,
`sha2`, `thiserror`, `tracing`).

## MoSCoW Requirements

### Must Have
- Multi-dimensional IPF (`dimensions: Vec<String>`) supporting both 1D marginals and joint cross-tabulations.
- Deterministic `ChaCha8Rng` weighted sampling and Truncate-Replicate-Sample (`integerize_trs`) integerization with exact rounded-total conservation.
- Versioned JSON Schema 2020-12 manifest contract (`schemas/cohort_v1.schema.json`) with SHA-256 input/output digests, `epistemic_class: "modelled_scenario"`, residual/SRMSE diagnostics, and domain-agnostic `public_promotion_hold`.
- Two-stage non-destructive cutover: legacy Python files under `src/` remain untouched until Stage A parity is confirmed.
- Pinned `edithatogo/repository-standards` self-maintenance (`rust-audit.yml` + `merge-conflict-reconcile.yml`).

### Should Have
- Columnar/integer-indexed internal storage for 100k–2M synthetic households.
- Replicate/perturbed marginal draws (`draw_id`) feeding `voiage` probabilistic sensitivity analysis (PSA).
- Thin `crates/populate-python` (`pyo3` + `maturin`) Arrow IPC/Parquet transport layer (zero solver logic in Python).

### Could Have
- Optional `rayon` parallelism for multi-draw synthesis.
- Pre-fetched public ABS/StatsNZ marginal adapter crate kept outside `populate-core`.

### Won't Have (YAGNI)
- No port of `sdv` or live ABS/StatsNZ HTTP scrapers into `populate-core`.
- No GIS/spatial layers (`household`, `school`, `work`, `commute`, `diary`) — those belong in `edithatogo/Syspop`.
- No domain-specific AU `ILOC`/`IARE` strings inside `populate-core` (handled by `digitalequity` via `protected_strata_present`).
- No sibling crate internal imports or Anthropic Rattle compiler dependency.

## Ecosystem Architecture

```mermaid
flowchart TD
    M["ABS / StatsNZ / SEIFA Marginals"] --> P["populate (populate-core)"]
    P -->|"cohort_v1 (Arrow + JSON)"| S["Syspop (syspop-core)"]
    P -->|"cohort_v1 (subgroup M_g)"| I["innovate (diffusion_v1)"]
    P -->|"cohort_v1 (exposure shares)"| D["dapane (0.2 / intervals)"]
    P -->|"cohort_v1 (draw_id PSA weights)"| V["voiage (DCEA / EVPPI / EVSI)"]
    P -->|"cohort_v1 (payoff weights)"| G["paignia (UOGTO JSON-LD)"]
    P -->|"cohort_v1 (training microdata)"| R["mars (model_spec v1.0)"]
    S -->|"agent_population_v1 + activity_diary_v1"| K["kairos (event_log_v2)"]
    S --> DE["digitalequity (AU, CARE ILOC/IARE, TRACK-11)"]
    I --> DE
    D --> DE
    V --> DE
    G --> DE
    R --> DE
    K --> DE
```

## Contract Table (`schemas/cohort_v1.schema.json`)

| Field | Type / Invariant | Purpose |
|---|---|---|
| `schema_version` | `const 1` | Wire compatibility version |
| `medallion_layer` | `const "silver"` | 3-tier Medallion alignment (`Bronze` → `Silver` → `Gold`; Platinum conceptual only) |
| `epistemic_class` | `const "modelled_scenario"` | Prevents conflation with empirical counts |
| `producer` | `const "populate-core"` | Provenance identity |
| `seed`, `draw_id` | `integer >= 0` | Deterministic replay & PSA draw index |
| `row_count`, `total_weight` | `>= 1`, `> 0` | Population size conservation check |
| `converged`, `iterations`, `max_marginal_residual`, `srmse` | diagnostics | Solver admission & goodness-of-fit |
| `input_sha256`, `output_sha256` | 64-char hex | Byte-level provenance receipts |
| `public_promotion_hold` | `boolean` | Domain-agnostic governance gate |
| `arrow_payload_path`, `dimensions`, `integerized` | payload metadata | Interchange contract for downstream consumers |
| `privacy_budget` | optional `{epsilon, delta, mechanism}` | Disclosure-control tracking (`DP-IPF` / StatsNZ RR3 / ABS perturbation) |

## Frontier & Beyond-Frontier Roadmap (Reuse-First)
1. **IPU (Iterative Proportional Updating):** joint household + person marginal fitting (~40 lines on top of `populate-core`, feeding `Syspop` directly).
2. **Credal / Interval Marginal Ensembles (`draw_id`):** propagate Census suppression intervals `[lo, hi]` as ensemble draws into `paignia` credal hulls and `voiage` DCEA/EVPPI/EVSI.
3. **Disclosure-Controlled Synthesis (`DP-IPF` / RR3 / ABS perturbation):** calibrated `privacy_budget` (`epsilon`, `delta`, `mechanism`) without ML bloat.
4. **Zero-Copy Arrow C Data Interface (`arrow-ffi`):** align with `kairos` (`kairo-ecs-arrow-ffi`), `Polars`, and `DuckDB-Wasm`.
5. **Formal Bounded Verification (`proptest` + optional `Kani`):** prove conservation, non-negativity, and determinism on the small Rust kernel (practical replacement for unmaintained Rattle).
6. **Read-Only Hybrid GraphRAG Boundary:** `populate` emits Silver `cohort_v1` manifests with SHA-256 parent links only; never embeds unit records or runs vector/LLM indexing inside `populate-core`.
