//! Contract-first deterministic Iterative Proportional Fitting (IPF) core.

use std::collections::BTreeMap;

use rand::distr::weighted::WeightedIndex;
use rand::distr::Distribution;
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use schemars::{schema_for, JsonSchema};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;
use tracing::debug;

pub const SCHEMA_VERSION: u32 = 1;
pub const EPISTEMIC_CLASS: &str = "modelled_scenario";

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct CareReceipt {
    pub receipt_id: String,
    pub signed_by: String,
}

impl CareReceipt {
    #[must_use]
    pub fn is_valid(&self) -> bool {
        !self.receipt_id.trim().is_empty() && !self.signed_by.trim().is_empty()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct SynthesisSpec {
    pub schema_version: u32,
    pub max_iterations: usize,
    pub tolerance: f64,
    pub seed: u64,
    #[serde(default)]
    pub total_population_target: Option<f64>,
    #[serde(default)]
    pub care_receipt: Option<CareReceipt>,
}

impl Default for SynthesisSpec {
    fn default() -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            max_iterations: 200,
            tolerance: 1e-9,
            seed: 20_261_223,
            total_population_target: None,
            care_receipt: None,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct MarginalConstraint {
    /// Dimension column name in each seed row.
    pub dimension: String,
    /// Target population count per category value (non-negative, finite).
    pub targets: BTreeMap<String, f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct SynthesisReceipt {
    pub schema_version: u32,
    pub epistemic_class: String,
    pub converged: bool,
    pub iterations: usize,
    pub max_marginal_residual: f64,
    pub srmse: f64,
    pub total_weight: f64,
    pub input_sha256: String,
    pub output_sha256: String,
    pub public_promotion_hold: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct SynthesisResult {
    pub weights: Vec<f64>,
    pub receipt: SynthesisReceipt,
}

#[derive(Debug, Error)]
pub enum PopulateError {
    #[error("unsupported schema_version {0}; expected {SCHEMA_VERSION}")]
    UnsupportedSchemaVersion(u32),
    #[error("seed rows must be non-empty")]
    EmptySeed,
    #[error("constraints must be non-empty")]
    EmptyConstraints,
    #[error("invalid max_iterations {0}; must be > 0")]
    InvalidMaxIterations(usize),
    #[error("invalid tolerance {0}; must be finite and > 0")]
    InvalidTolerance(f64),
    #[error("invalid total_population_target {0}; must be finite and > 0")]
    InvalidTotalTarget(f64),
    #[error("row {row} is missing dimension '{dimension}'")]
    MissingDimension { row: usize, dimension: String },
    #[error("constraint '{dimension}' has invalid target {value} for category '{category}'")]
    InvalidTarget {
        dimension: String,
        category: String,
        value: f64,
    },
    #[error("serialization error: {0}")]
    Serialization(#[from] serde_json::Error),
    #[error("weighted sampling error: {0}")]
    Sampling(String),
}

/// Export the JSON Schema for [`SynthesisSpec`] as a single source of truth.
pub fn synthesis_spec_schema_json() -> Result<String, PopulateError> {
    Ok(serde_json::to_string_pretty(&schema_for!(SynthesisSpec))?)
}

/// Export the JSON Schema for [`SynthesisResult`] as a single source of truth.
pub fn synthesis_result_schema_json() -> Result<String, PopulateError> {
    Ok(serde_json::to_string_pretty(&schema_for!(SynthesisResult))?)
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    format!("{:x}", hasher.finalize())
}

fn contains_iloc_iare(rows: &[BTreeMap<String, String>]) -> bool {
    rows.iter().any(|row| {
        row.get("geography_level").is_some_and(|v| {
            let up = v.to_ascii_uppercase();
            up == "ILOC" || up == "IARE"
        })
    })
}

/// Fit deterministic IPF weights against marginal constraints.
///
/// Reuses uniform initialization and scales each category independently.
/// Preserves CARE promotion holds when `ILOC`/`IARE` rows lack a valid signed
/// [`CareReceipt`].
pub fn synthesize_ipf(
    rows: &[BTreeMap<String, String>],
    constraints: &[MarginalConstraint],
    spec: &SynthesisSpec,
) -> Result<SynthesisResult, PopulateError> {
    if spec.schema_version != SCHEMA_VERSION {
        return Err(PopulateError::UnsupportedSchemaVersion(spec.schema_version));
    }
    if rows.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    if constraints.is_empty() {
        return Err(PopulateError::EmptyConstraints);
    }
    if spec.max_iterations == 0 {
        return Err(PopulateError::InvalidMaxIterations(spec.max_iterations));
    }
    if !spec.tolerance.is_finite() || spec.tolerance <= 0.0 {
        return Err(PopulateError::InvalidTolerance(spec.tolerance));
    }
    if let Some(total) = spec.total_population_target {
        if !total.is_finite() || total <= 0.0 {
            return Err(PopulateError::InvalidTotalTarget(total));
        }
    }

    for constraint in constraints {
        for (idx, row) in rows.iter().enumerate() {
            if !row.contains_key(&constraint.dimension) {
                return Err(PopulateError::MissingDimension {
                    row: idx,
                    dimension: constraint.dimension.clone(),
                });
            }
        }
        for (category, &value) in &constraint.targets {
            if !value.is_finite() || value < 0.0 {
                return Err(PopulateError::InvalidTarget {
                    dimension: constraint.dimension.clone(),
                    category: category.clone(),
                    value,
                });
            }
        }
    }

    let input_bytes = serde_json::to_vec(&(rows, constraints, spec))?;
    let input_sha256 = sha256_hex(&input_bytes);

    let mut weights = vec![1.0_f64; rows.len()];
    let mut converged = false;
    let mut iterations = 0usize;
    let mut max_residual = f64::INFINITY;
    let mut sq_err_sum = 0.0_f64;
    let mut n_cells = 0usize;
    let mut target_sum_for_srmse = 0.0_f64;

    for iter in 1..=spec.max_iterations {
        iterations = iter;
        for constraint in constraints {
            let mut current: BTreeMap<&str, f64> = BTreeMap::new();
            for (row, &w) in rows.iter().zip(weights.iter()) {
                let key = row[&constraint.dimension].as_str();
                *current.entry(key).or_insert(0.0) += w;
            }
            for (row, w) in rows.iter().zip(weights.iter_mut()) {
                let key = row[&constraint.dimension].as_str();
                if let Some(&target) = constraint.targets.get(key) {
                    let cur = current.get(key).copied().unwrap_or(0.0);
                    if target == 0.0 {
                        *w = 0.0;
                    } else if cur > 0.0 {
                        *w *= target / cur;
                    }
                }
            }
        }

        if let Some(total_target) = spec.total_population_target {
            let cur_total: f64 = weights.iter().sum();
            if cur_total > 0.0 {
                let factor = total_target / cur_total;
                for w in &mut weights {
                    *w *= factor;
                }
            }
        }

        max_residual = 0.0;
        sq_err_sum = 0.0;
        n_cells = 0;
        target_sum_for_srmse = 0.0;
        for constraint in constraints {
            let mut current: BTreeMap<&str, f64> = BTreeMap::new();
            for (row, &w) in rows.iter().zip(weights.iter()) {
                let key = row[&constraint.dimension].as_str();
                *current.entry(key).or_insert(0.0) += w;
            }
            for (category, &target) in &constraint.targets {
                let cur = current.get(category.as_str()).copied().unwrap_or(0.0);
                let err = (cur - target).abs();
                if err > max_residual {
                    max_residual = err;
                }
                sq_err_sum += err * err;
                target_sum_for_srmse += target;
                n_cells += 1;
            }
        }

        debug!(iteration = iter, max_residual, "IPF iteration complete");
        if max_residual <= spec.tolerance {
            converged = true;
            break;
        }
    }

    let srmse = if n_cells > 0 && target_sum_for_srmse > 0.0 {
        let mean_target = target_sum_for_srmse / n_cells as f64;
        (sq_err_sum / n_cells as f64).sqrt() / mean_target
    } else {
        0.0
    };
    let output_sha256 = sha256_hex(&serde_json::to_vec(&weights)?);
    let has_care_signed = spec
        .care_receipt
        .as_ref()
        .is_some_and(CareReceipt::is_valid);
    let public_promotion_hold = contains_iloc_iare(rows) && !has_care_signed;

    let total_weight: f64 = weights.iter().sum();
    Ok(SynthesisResult {
        weights,
        receipt: SynthesisReceipt {
            schema_version: SCHEMA_VERSION,
            epistemic_class: EPISTEMIC_CLASS.to_string(),
            converged,
            iterations,
            max_marginal_residual: max_residual,
            srmse,
            total_weight,
            input_sha256,
            output_sha256,
            public_promotion_hold,
        },
    })
}

/// Deterministic weighted row sampling using `ChaCha8Rng`.
pub fn sample_indices(
    weights: &[f64],
    n_samples: usize,
    seed: u64,
) -> Result<Vec<usize>, PopulateError> {
    if weights.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    let dist = WeightedIndex::new(weights).map_err(|e| PopulateError::Sampling(e.to_string()))?;
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    Ok((0..n_samples).map(|_| dist.sample(&mut rng)).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn row(pairs: &[(&str, &str)]) -> BTreeMap<String, String> {
        pairs
            .iter()
            .map(|(k, v)| ((*k).to_string(), (*v).to_string()))
            .collect()
    }

    #[test]
    fn ipf_matches_exact_2x2_solution() {
        let rows = vec![
            row(&[("age_band", "18-44"), ("remoteness", "outer_regional")]),
            row(&[("age_band", "18-44"), ("remoteness", "remote")]),
            row(&[("age_band", "45+"), ("remoteness", "outer_regional")]),
            row(&[("age_band", "45+"), ("remoteness", "remote")]),
        ];
        let constraints = vec![
            MarginalConstraint {
                dimension: "age_band".into(),
                targets: BTreeMap::from([("18-44".into(), 60.0), ("45+".into(), 40.0)]),
            },
            MarginalConstraint {
                dimension: "remoteness".into(),
                targets: BTreeMap::from([("outer_regional".into(), 70.0), ("remote".into(), 30.0)]),
            },
        ];
        let spec = SynthesisSpec {
            total_population_target: Some(100.0),
            ..SynthesisSpec::default()
        };
        let res = synthesize_ipf(&rows, &constraints, &spec).expect("ipf succeeds");
        assert!(res.receipt.converged);
        assert_eq!(res.receipt.epistemic_class, EPISTEMIC_CLASS);
        assert!(!res.receipt.public_promotion_hold);
        let expected = [42.0, 18.0, 28.0, 12.0];
        for (actual, exp) in res.weights.iter().zip(expected.iter()) {
            assert!((actual - exp).abs() < 1e-9, "got {actual}, expected {exp}");
        }
        assert!((res.receipt.total_weight - 100.0).abs() < 1e-9);
    }

    #[test]
    fn care_hold_enforced_for_iloc_iare_without_signed_receipt() {
        let rows = vec![
            row(&[("geography_level", "ILOC"), ("band", "a")]),
            row(&[("geography_level", "ILOC"), ("band", "b")]),
        ];
        let constraints = vec![MarginalConstraint {
            dimension: "band".into(),
            targets: BTreeMap::from([("a".into(), 10.0), ("b".into(), 10.0)]),
        }];
        let unsigned = SynthesisSpec {
            care_receipt: Some(CareReceipt {
                receipt_id: "care-1".into(),
                signed_by: "   ".into(),
            }),
            ..SynthesisSpec::default()
        };
        assert!(
            synthesize_ipf(&rows, &constraints, &unsigned)
                .unwrap()
                .receipt
                .public_promotion_hold
        );

        let signed = SynthesisSpec {
            care_receipt: Some(CareReceipt {
                receipt_id: "care-1".into(),
                signed_by: "panel".into(),
            }),
            ..SynthesisSpec::default()
        };
        assert!(
            !synthesize_ipf(&rows, &constraints, &signed)
                .unwrap()
                .receipt
                .public_promotion_hold
        );
    }

    #[test]
    fn sampling_is_deterministic_for_same_seed() {
        let a = sample_indices(&[42.0, 18.0, 28.0, 12.0], 20, 99).unwrap();
        let b = sample_indices(&[42.0, 18.0, 28.0, 12.0], 20, 99).unwrap();
        assert_eq!(a, b);
    }

    #[test]
    fn schemas_export_valid_json() {
        let spec_schema: serde_json::Value =
            serde_json::from_str(&synthesis_spec_schema_json().unwrap()).unwrap();
        let result_schema: serde_json::Value =
            serde_json::from_str(&synthesis_result_schema_json().unwrap()).unwrap();
        assert_eq!(spec_schema["title"], "SynthesisSpec");
        assert_eq!(result_schema["title"], "SynthesisResult");
    }
}
