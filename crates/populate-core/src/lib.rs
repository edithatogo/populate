//! Contract-first deterministic Iterative Proportional Fitting (IPF) core.

use std::collections::{BTreeMap, BTreeSet};

use num_bigint::BigUint;
use num_rational::Ratio;
use num_traits::{ToPrimitive, Zero};
use rand::distr::weighted::WeightedIndex;
use rand::distr::Distribution;
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha8Rng;
use schemars::{schema_for, JsonSchema};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;
use tracing::debug;

pub const SCHEMA_VERSION: u32 = 1;
pub const EPISTEMIC_CLASS: &str = "modelled_scenario";
pub const MEDALLION_LAYER: &str = "silver";
pub const EXACT_ALLOCATION_POLICY: &str = "largest_remainder_exact_rational_v1";

/// Non-negative exact weight. Decimal integer strings avoid binary64 conversion.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct ExactWeight {
    pub numerator: String,
    pub denominator: String,
}

/// Optional differential-privacy / disclosure-control budget recorded in receipts.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq)]
pub struct PrivacyBudget {
    pub epsilon: f64,
    pub delta: f64,
    pub mechanism: String,
}

impl PrivacyBudget {
    #[must_use]
    pub fn is_valid(&self) -> bool {
        self.epsilon.is_finite()
            && self.epsilon > 0.0
            && self.delta.is_finite()
            && self.delta >= 0.0
            && !self.mechanism.trim().is_empty()
    }
}

/// Domain-agnostic signed governance receipt used to lift a promotion hold.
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
    pub protected_strata_present: bool,
    #[serde(default)]
    pub care_receipt: Option<CareReceipt>,
    #[serde(default)]
    pub privacy_budget: Option<PrivacyBudget>,
}

impl Default for SynthesisSpec {
    fn default() -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            max_iterations: 200,
            tolerance: 1e-9,
            seed: 20_261_223,
            total_population_target: None,
            protected_strata_present: false,
            care_receipt: None,
            privacy_budget: None,
        }
    }
}

/// One category-tuple target entry within a [`MarginalConstraint`].
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct MarginalTarget {
    /// Category values aligned positionally with `MarginalConstraint::dimensions`.
    pub keys: Vec<String>,
    /// Target population count (non-negative, finite).
    pub target: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct MarginalConstraint {
    /// One or more dimension column names (1D marginal or joint cross-tab).
    pub dimensions: Vec<String>,
    /// Target counts for each unique key tuple.
    pub targets: Vec<MarginalTarget>,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct SynthesisReceipt {
    pub schema_version: u32,
    pub medallion_layer: String,
    pub epistemic_class: String,
    pub converged: bool,
    pub iterations: usize,
    pub max_marginal_residual: f64,
    pub srmse: f64,
    pub total_weight: f64,
    pub input_sha256: String,
    pub output_sha256: String,
    pub public_promotion_hold: bool,
    #[serde(default)]
    pub privacy_budget: Option<PrivacyBudget>,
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
    #[error("constraint dimensions must be non-empty")]
    EmptyDimensions,
    #[error("constraint contains duplicate dimension '{0}'")]
    DuplicateDimension(String),
    #[error("constraint for dimensions {0:?} must have non-empty targets")]
    EmptyTargets(Vec<String>),
    #[error("target key length {got} does not match dimension count {expected}")]
    KeyLengthMismatch { expected: usize, got: usize },
    #[error("constraint contains duplicate target key tuple {0:?}")]
    DuplicateTargetKey(Vec<String>),
    #[error("invalid max_iterations {0}; must be > 0")]
    InvalidMaxIterations(usize),
    #[error("invalid tolerance {0}; must be finite and > 0")]
    InvalidTolerance(f64),
    #[error("invalid total_population_target {0}; must be finite and > 0")]
    InvalidTotalTarget(f64),
    #[error(
        "invalid privacy_budget: epsilon must be > 0, delta >= 0, finite, and mechanism non-blank"
    )]
    InvalidPrivacyBudget,
    #[error(
        "invalid interval bounds [{low}, {high}] for dimensions {dimensions:?}, keys {keys:?}"
    )]
    InvalidIntervalBounds {
        dimensions: Vec<String>,
        keys: Vec<String>,
        low: f64,
        high: f64,
    },
    #[error("invalid sensitivity {0}; must be finite and > 0")]
    InvalidSensitivity(f64),
    #[error("invalid draw count {0}; must be >= 1")]
    InvalidDrawCount(usize),
    #[error("invalid person target {value} for '{person_type}'; must be finite and >= 0")]
    InvalidPersonTarget { person_type: String, value: f64 },
    #[error("columnar column '{dimension}' length {got} does not match n_rows {expected}")]
    ColumnLengthMismatch {
        dimension: String,
        expected: usize,
        got: usize,
    },
    #[error(
        "columnar category code {code} out of bounds for '{dimension}' (cardinality {cardinality})"
    )]
    CategoryOutOfBounds {
        dimension: String,
        code: u32,
        cardinality: usize,
    },
    #[error("columnar marginal target count {got} does not match cardinality {expected} for '{dimension}'")]
    MarginalCardinalityMismatch {
        dimension: String,
        expected: usize,
        got: usize,
    },
    #[error("invalid weight {value} at index {index}; must be finite and >= 0")]
    InvalidWeight { index: usize, value: f64 },
    #[error("invalid exact weight at index {index}: {reason}")]
    InvalidExactWeight { index: usize, reason: &'static str },
    #[error("exact weights do not sum to target_total {0}")]
    ExactTotalMismatch(u64),
    #[error("row {row} is missing dimension '{dimension}'")]
    MissingDimension { row: usize, dimension: String },
    #[error("constraint '{dimensions:?}' has invalid target {value} for keys '{keys:?}'")]
    InvalidTarget {
        dimensions: Vec<String>,
        keys: Vec<String>,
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

fn row_key<'a>(row: &'a BTreeMap<String, String>, dimensions: &[String]) -> Vec<&'a str> {
    dimensions.iter().map(|d| row[d].as_str()).collect()
}

/// Fit deterministic IPF weights against 1D or multi-dimensional marginal constraints.
///
/// Reuses uniform initialization and scales each category tuple independently.
/// Preserves promotion holds when `spec.protected_strata_present` is true and
/// no valid signed [`CareReceipt`] is supplied.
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
    if let Some(budget) = &spec.privacy_budget {
        if !budget.is_valid() {
            return Err(PopulateError::InvalidPrivacyBudget);
        }
    }

    let mut target_maps: Vec<BTreeMap<Vec<&str>, f64>> = Vec::with_capacity(constraints.len());
    for constraint in constraints {
        if constraint.dimensions.is_empty() {
            return Err(PopulateError::EmptyDimensions);
        }
        let mut seen_dims = BTreeSet::new();
        for dim in &constraint.dimensions {
            if !seen_dims.insert(dim.as_str()) {
                return Err(PopulateError::DuplicateDimension(dim.clone()));
            }
            for (idx, row) in rows.iter().enumerate() {
                if !row.contains_key(dim) {
                    return Err(PopulateError::MissingDimension {
                        row: idx,
                        dimension: dim.clone(),
                    });
                }
            }
        }
        if constraint.targets.is_empty() {
            return Err(PopulateError::EmptyTargets(constraint.dimensions.clone()));
        }
        let mut map = BTreeMap::new();
        for entry in &constraint.targets {
            if entry.keys.len() != constraint.dimensions.len() {
                return Err(PopulateError::KeyLengthMismatch {
                    expected: constraint.dimensions.len(),
                    got: entry.keys.len(),
                });
            }
            if !entry.target.is_finite() || entry.target < 0.0 {
                return Err(PopulateError::InvalidTarget {
                    dimensions: constraint.dimensions.clone(),
                    keys: entry.keys.clone(),
                    value: entry.target,
                });
            }
            let key_refs: Vec<&str> = entry.keys.iter().map(String::as_str).collect();
            if map.insert(key_refs, entry.target).is_some() {
                return Err(PopulateError::DuplicateTargetKey(entry.keys.clone()));
            }
        }
        target_maps.push(map);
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
        for (constraint, target_map) in constraints.iter().zip(target_maps.iter()) {
            let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
            for (row, &w) in rows.iter().zip(weights.iter()) {
                *current
                    .entry(row_key(row, &constraint.dimensions))
                    .or_insert(0.0) += w;
            }
            for (row, w) in rows.iter().zip(weights.iter_mut()) {
                let key = row_key(row, &constraint.dimensions);
                if let Some(&target) = target_map.get(key.as_slice()) {
                    let cur = current.get(key.as_slice()).copied().unwrap_or(0.0);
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
        for (constraint, target_map) in constraints.iter().zip(target_maps.iter()) {
            let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
            for (row, &w) in rows.iter().zip(weights.iter()) {
                *current
                    .entry(row_key(row, &constraint.dimensions))
                    .or_insert(0.0) += w;
            }
            for (key, &target) in target_map {
                let cur = current.get(key.as_slice()).copied().unwrap_or(0.0);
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
    let total_weight: f64 = weights.iter().sum();
    let output_sha256 = sha256_hex(&serde_json::to_vec(&weights)?);
    let has_care_signed = spec
        .care_receipt
        .as_ref()
        .is_some_and(CareReceipt::is_valid);
    let public_promotion_hold = !converged || (spec.protected_strata_present && !has_care_signed);

    Ok(SynthesisResult {
        weights,
        receipt: SynthesisReceipt {
            schema_version: SCHEMA_VERSION,
            medallion_layer: MEDALLION_LAYER.to_string(),
            epistemic_class: EPISTEMIC_CLASS.to_string(),
            converged,
            iterations,
            max_marginal_residual: max_residual,
            srmse,
            total_weight,
            input_sha256,
            output_sha256,
            public_promotion_hold,
            privacy_budget: spec.privacy_budget.clone(),
        },
    })
}

/// Household seed record for joint household-and-person Iterative Proportional Updating (IPU).
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct HouseholdRow {
    pub household_id: String,
    pub attributes: BTreeMap<String, String>,
    pub person_counts: BTreeMap<String, usize>,
}

/// One interval-valued target entry for credal marginal ensembles.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct IntervalMarginalTarget {
    pub keys: Vec<String>,
    pub low: f64,
    pub high: f64,
}

/// Multi-dimensional marginal constraint with interval bounds `[low, high]`.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct IntervalMarginalConstraint {
    pub dimensions: Vec<String>,
    pub targets: Vec<IntervalMarginalTarget>,
}

/// One deterministic synthesis draw from a credal marginal ensemble.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct CredalDraw {
    pub draw_id: usize,
    pub result: SynthesisResult,
}

/// Joint household-and-person Iterative Proportional Updating (IPU).
pub fn synthesize_ipu(
    households: &[HouseholdRow],
    household_constraints: &[MarginalConstraint],
    person_targets: &BTreeMap<String, f64>,
    spec: &SynthesisSpec,
) -> Result<SynthesisResult, PopulateError> {
    if spec.schema_version != SCHEMA_VERSION {
        return Err(PopulateError::UnsupportedSchemaVersion(spec.schema_version));
    }
    if households.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    if household_constraints.is_empty() && person_targets.is_empty() {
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
    if let Some(budget) = &spec.privacy_budget {
        if !budget.is_valid() {
            return Err(PopulateError::InvalidPrivacyBudget);
        }
    }
    for (person_type, &val) in person_targets {
        if !val.is_finite() || val < 0.0 {
            return Err(PopulateError::InvalidPersonTarget {
                person_type: person_type.clone(),
                value: val,
            });
        }
    }

    let mut target_maps: Vec<BTreeMap<Vec<&str>, f64>> =
        Vec::with_capacity(household_constraints.len());
    for constraint in household_constraints {
        if constraint.dimensions.is_empty() {
            return Err(PopulateError::EmptyDimensions);
        }
        let mut seen_dims = BTreeSet::new();
        for dim in &constraint.dimensions {
            if !seen_dims.insert(dim.as_str()) {
                return Err(PopulateError::DuplicateDimension(dim.clone()));
            }
            for (idx, hh) in households.iter().enumerate() {
                if !hh.attributes.contains_key(dim) {
                    return Err(PopulateError::MissingDimension {
                        row: idx,
                        dimension: dim.clone(),
                    });
                }
            }
        }
        if constraint.targets.is_empty() {
            return Err(PopulateError::EmptyTargets(constraint.dimensions.clone()));
        }
        let mut map = BTreeMap::new();
        for entry in &constraint.targets {
            if entry.keys.len() != constraint.dimensions.len() {
                return Err(PopulateError::KeyLengthMismatch {
                    expected: constraint.dimensions.len(),
                    got: entry.keys.len(),
                });
            }
            if !entry.target.is_finite() || entry.target < 0.0 {
                return Err(PopulateError::InvalidTarget {
                    dimensions: constraint.dimensions.clone(),
                    keys: entry.keys.clone(),
                    value: entry.target,
                });
            }
            let key_refs: Vec<&str> = entry.keys.iter().map(String::as_str).collect();
            if map.insert(key_refs, entry.target).is_some() {
                return Err(PopulateError::DuplicateTargetKey(entry.keys.clone()));
            }
        }
        target_maps.push(map);
    }

    let input_sha256 = sha256_hex(&serde_json::to_vec(&(
        households,
        household_constraints,
        person_targets,
        spec,
    ))?);

    let mut weights = vec![1.0_f64; households.len()];
    let mut converged = false;
    let mut iterations = 0usize;
    let mut max_residual = f64::INFINITY;
    let mut sq_err_sum = 0.0_f64;
    let mut n_cells = 0usize;
    let mut target_sum_for_srmse = 0.0_f64;

    for iter in 1..=spec.max_iterations {
        iterations = iter;
        for (constraint, target_map) in household_constraints.iter().zip(target_maps.iter()) {
            let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
            for (hh, &w) in households.iter().zip(weights.iter()) {
                *current
                    .entry(row_key(&hh.attributes, &constraint.dimensions))
                    .or_insert(0.0) += w;
            }
            for (hh, w) in households.iter().zip(weights.iter_mut()) {
                let key = row_key(&hh.attributes, &constraint.dimensions);
                if let Some(&target) = target_map.get(key.as_slice()) {
                    let cur = current.get(key.as_slice()).copied().unwrap_or(0.0);
                    if target == 0.0 {
                        *w = 0.0;
                    } else if cur > 0.0 {
                        *w *= target / cur;
                    }
                }
            }
        }

        for (person_type, &target) in person_targets {
            let cur: f64 = households
                .iter()
                .zip(weights.iter())
                .map(|(hh, &w)| w * hh.person_counts.get(person_type).copied().unwrap_or(0) as f64)
                .sum();
            // Count-normalized multiplicative update. Unlike a presence-only
            // update, this can change relative weights of households with
            // different numbers of the same person type. Retain the explicit
            // residual/convergence test rather than assuming feasibility.
            let max_count = households
                .iter()
                .map(|hh| hh.person_counts.get(person_type).copied().unwrap_or(0))
                .max()
                .unwrap_or(0);
            for (hh, w) in households.iter().zip(weights.iter_mut()) {
                let cnt = hh.person_counts.get(person_type).copied().unwrap_or(0);
                if cnt > 0 {
                    if target == 0.0 {
                        *w = 0.0;
                    } else if cur > 0.0 && cur.is_finite() {
                        let log_ratio = target.ln() - cur.ln();
                        *w *= (log_ratio * cnt as f64 / max_count as f64).exp();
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
        for (constraint, target_map) in household_constraints.iter().zip(target_maps.iter()) {
            let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
            for (hh, &w) in households.iter().zip(weights.iter()) {
                *current
                    .entry(row_key(&hh.attributes, &constraint.dimensions))
                    .or_insert(0.0) += w;
            }
            for (key, &target) in target_map {
                let cur = current.get(key.as_slice()).copied().unwrap_or(0.0);
                let err = (cur - target).abs();
                max_residual = max_residual.max(err);
                sq_err_sum += err * err;
                target_sum_for_srmse += target;
                n_cells += 1;
            }
        }
        for (person_type, &target) in person_targets {
            let cur: f64 = households
                .iter()
                .zip(weights.iter())
                .map(|(hh, &w)| w * hh.person_counts.get(person_type).copied().unwrap_or(0) as f64)
                .sum();
            let err = (cur - target).abs();
            max_residual = max_residual.max(err);
            sq_err_sum += err * err;
            target_sum_for_srmse += target;
            n_cells += 1;
        }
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
    let total_weight: f64 = weights.iter().sum();
    let output_sha256 = sha256_hex(&serde_json::to_vec(&weights)?);
    let has_care_signed = spec
        .care_receipt
        .as_ref()
        .is_some_and(CareReceipt::is_valid);
    let public_promotion_hold = !converged || (spec.protected_strata_present && !has_care_signed);

    Ok(SynthesisResult {
        weights,
        receipt: SynthesisReceipt {
            schema_version: SCHEMA_VERSION,
            medallion_layer: MEDALLION_LAYER.to_string(),
            epistemic_class: EPISTEMIC_CLASS.to_string(),
            converged,
            iterations,
            max_marginal_residual: max_residual,
            srmse,
            total_weight,
            input_sha256,
            output_sha256,
            public_promotion_hold,
            privacy_budget: spec.privacy_budget.clone(),
        },
    })
}

// Recompute violation of the original bounds, not the independently proposed
// point targets. Include the common total when specified.
fn interval_diagnostics(
    rows: &[BTreeMap<String, String>],
    constraints: &[IntervalMarginalConstraint],
    weights: &[f64],
    total_target: Option<f64>,
) -> (f64, f64) {
    let mut max_residual = 0.0_f64;
    let mut sum_squared = 0.0;
    let mut sum_reference = 0.0;
    let mut cells = 0usize;
    for constraint in constraints {
        let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
        for (row, weight) in rows.iter().zip(weights) {
            *current
                .entry(row_key(row, &constraint.dimensions))
                .or_default() += weight;
        }
        for target in &constraint.targets {
            let key: Vec<&str> = target.keys.iter().map(String::as_str).collect();
            let actual = current.get(key.as_slice()).copied().unwrap_or(0.0);
            let reference = actual.clamp(target.low, target.high);
            let residual = (actual - reference).abs();
            max_residual = max_residual.max(residual);
            sum_squared += residual * residual;
            sum_reference += reference;
            cells += 1;
        }
    }
    if let Some(target) = total_target {
        let residual = (weights.iter().sum::<f64>() - target).abs();
        max_residual = max_residual.max(residual);
        sum_squared += residual * residual;
        sum_reference += target;
        cells += 1;
    }
    let srmse = if cells > 0 && sum_reference > 0.0 {
        (sum_squared / cells as f64).sqrt() / (sum_reference / cells as f64)
    } else {
        0.0
    };
    (max_residual, srmse)
}

// For incompatible point proposals, seek a feasible weight vector by bounded
// cyclic proportional projection onto the original marginal intervals and total.
// This is a feasibility repair, not a sampler of a calibrated joint distribution.
fn project_interval_bounds(
    rows: &[BTreeMap<String, String>],
    constraints: &[IntervalMarginalConstraint],
    weights: &mut [f64],
    total_target: Option<f64>,
) {
    for constraint in constraints {
        let mut current: BTreeMap<Vec<&str>, f64> = BTreeMap::new();
        for (row, weight) in rows.iter().zip(weights.iter()) {
            *current
                .entry(row_key(row, &constraint.dimensions))
                .or_default() += weight;
        }
        let bounds: BTreeMap<Vec<&str>, (f64, f64)> = constraint
            .targets
            .iter()
            .map(|t| (t.keys.iter().map(String::as_str).collect(), (t.low, t.high)))
            .collect();
        for (row, weight) in rows.iter().zip(weights.iter_mut()) {
            let key = row_key(row, &constraint.dimensions);
            if let Some(&(low, high)) = bounds.get(key.as_slice()) {
                let actual = current.get(key.as_slice()).copied().unwrap_or(0.0);
                if high == 0.0 {
                    *weight = 0.0;
                } else if actual > 0.0 {
                    *weight *= actual.clamp(low, high) / actual;
                }
            }
        }
    }
    if let Some(target) = total_target {
        let actual: f64 = weights.iter().sum();
        if actual > 0.0 {
            for weight in weights.iter_mut() {
                *weight *= target / actual;
            }
        }
    }
}

/// Generate deterministic candidate scenarios within interval marginal bounds.
/// Lower, upper and seeded interior point proposals are tried first. Infeasible
/// point proposals are repaired against the joint bounds when possible. Each
/// draw retains its actual feasibility disposition; no joint probability,
/// complete vertex enumeration or calibrated PSA distribution is implied.
pub fn synthesize_credal_ensemble(
    rows: &[BTreeMap<String, String>],
    interval_constraints: &[IntervalMarginalConstraint],
    spec: &SynthesisSpec,
    n_draws: usize,
) -> Result<Vec<CredalDraw>, PopulateError> {
    if n_draws == 0 {
        return Err(PopulateError::InvalidDrawCount(n_draws));
    }
    for ic in interval_constraints {
        for t in &ic.targets {
            if !t.low.is_finite() || !t.high.is_finite() || t.low < 0.0 || t.low > t.high {
                return Err(PopulateError::InvalidIntervalBounds {
                    dimensions: ic.dimensions.clone(),
                    keys: t.keys.clone(),
                    low: t.low,
                    high: t.high,
                });
            }
        }
    }

    let mut draws = Vec::with_capacity(n_draws);
    for draw_id in 0..n_draws {
        let mut rng = ChaCha8Rng::seed_from_u64(spec.seed.wrapping_add(draw_id as u64));
        let concrete: Vec<MarginalConstraint> = interval_constraints
            .iter()
            .map(|ic| MarginalConstraint {
                dimensions: ic.dimensions.clone(),
                targets: ic
                    .targets
                    .iter()
                    .map(|t| {
                        let val = if draw_id == 0 {
                            t.low
                        } else if draw_id == 1 {
                            t.high
                        } else {
                            t.low + (t.high - t.low) * rng.random::<f64>()
                        };
                        MarginalTarget {
                            keys: t.keys.clone(),
                            target: val,
                        }
                    })
                    .collect(),
            })
            .collect();
        let draw_spec = SynthesisSpec {
            seed: spec.seed.wrapping_add(draw_id as u64),
            ..spec.clone()
        };
        // Reuse IPF validation and retain feasible point proposals unchanged.
        let mut result = synthesize_ipf(rows, &concrete, &draw_spec)?;
        let mut diagnostics = interval_diagnostics(
            rows,
            interval_constraints,
            &result.weights,
            draw_spec.total_population_target,
        );
        if diagnostics.0 > draw_spec.tolerance {
            // A proposed point may have set a cell to zero despite a positive
            // admissible upper bound. Start the bounded fallback with support
            // on all supplied seed rows, never fabricate an unsupported row.
            if result.weights.contains(&0.0) {
                result.weights.fill(1.0);
            }
            for _ in 0..draw_spec.max_iterations {
                project_interval_bounds(
                    rows,
                    interval_constraints,
                    &mut result.weights,
                    draw_spec.total_population_target,
                );
                result.receipt.iterations = result.receipt.iterations.saturating_add(1);
                diagnostics = interval_diagnostics(
                    rows,
                    interval_constraints,
                    &result.weights,
                    draw_spec.total_population_target,
                );
                if diagnostics.0 <= draw_spec.tolerance {
                    break;
                }
            }
        }
        for (index, &weight) in result.weights.iter().enumerate() {
            if !weight.is_finite() || weight < 0.0 {
                return Err(PopulateError::InvalidWeight {
                    index,
                    value: weight,
                });
            }
        }
        let total_weight: f64 = result.weights.iter().sum();
        let converged = diagnostics.0.is_finite()
            && diagnostics.1.is_finite()
            && total_weight.is_finite()
            && diagnostics.0 <= draw_spec.tolerance;
        result.receipt.converged = converged;
        result.receipt.max_marginal_residual = diagnostics.0;
        result.receipt.srmse = diagnostics.1;
        result.receipt.total_weight = total_weight;
        result.receipt.input_sha256 = sha256_hex(&serde_json::to_vec(&(
            "joint-interval-v1",
            rows,
            interval_constraints,
            &draw_spec,
            draw_id,
        ))?);
        result.receipt.output_sha256 = sha256_hex(&serde_json::to_vec(&result.weights)?);
        let has_care_signed = draw_spec
            .care_receipt
            .as_ref()
            .is_some_and(CareReceipt::is_valid);
        result.receipt.public_promotion_hold =
            !converged || (draw_spec.protected_strata_present && !has_care_signed);
        draws.push(CredalDraw { draw_id, result });
    }
    Ok(draws)
}

/// Apply deterministic Laplace perturbation to marginal targets under `budget`.
pub fn perturb_marginals_laplace(
    constraints: &[MarginalConstraint],
    sensitivity: f64,
    budget: &PrivacyBudget,
    seed: u64,
) -> Result<Vec<MarginalConstraint>, PopulateError> {
    if !sensitivity.is_finite() || sensitivity <= 0.0 {
        return Err(PopulateError::InvalidSensitivity(sensitivity));
    }
    if !budget.is_valid() {
        return Err(PopulateError::InvalidPrivacyBudget);
    }
    let scale = sensitivity / budget.epsilon;
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let perturbed = constraints
        .iter()
        .map(|c| MarginalConstraint {
            dimensions: c.dimensions.clone(),
            targets: c
                .targets
                .iter()
                .map(|t| {
                    let u = rng.random_range(-0.5_f64..0.5_f64);
                    let abs_u = u.abs().min(0.499_999_999_999);
                    let noise = -scale * u.signum() * (1.0 - 2.0 * abs_u).ln();
                    MarginalTarget {
                        keys: t.keys.clone(),
                        target: (t.target + noise).max(0.0),
                    }
                })
                .collect(),
        })
        .collect();
    Ok(perturbed)
}

/// Compact dictionary-encoded seed table for high-throughput columnar IPF.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct ColumnarSeed {
    pub n_rows: usize,
    pub columns: BTreeMap<String, Vec<u32>>,
    pub cardinalities: BTreeMap<String, usize>,
}

/// Marginal targets indexed directly by category code `0..cardinalities[dimension]`.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct ColumnarMarginal {
    pub dimension: String,
    pub targets: Vec<f64>,
}

/// High-throughput IPF over compact `Vec<u32>` category codes with zero per-row heap allocations.
pub fn synthesize_ipf_columnar(
    seed: &ColumnarSeed,
    marginals: &[ColumnarMarginal],
    spec: &SynthesisSpec,
) -> Result<SynthesisResult, PopulateError> {
    if spec.schema_version != SCHEMA_VERSION {
        return Err(PopulateError::UnsupportedSchemaVersion(spec.schema_version));
    }
    if seed.n_rows == 0 {
        return Err(PopulateError::EmptySeed);
    }
    if marginals.is_empty() {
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
    if let Some(budget) = &spec.privacy_budget {
        if !budget.is_valid() {
            return Err(PopulateError::InvalidPrivacyBudget);
        }
    }

    let mut cols: Vec<(&[u32], &[f64], usize)> = Vec::with_capacity(marginals.len());
    for m in marginals {
        let Some(col) = seed.columns.get(&m.dimension) else {
            return Err(PopulateError::MissingDimension {
                row: 0,
                dimension: m.dimension.clone(),
            });
        };
        let Some(&cardinality) = seed.cardinalities.get(&m.dimension) else {
            return Err(PopulateError::MissingDimension {
                row: 0,
                dimension: m.dimension.clone(),
            });
        };
        if col.len() != seed.n_rows {
            return Err(PopulateError::ColumnLengthMismatch {
                dimension: m.dimension.clone(),
                expected: seed.n_rows,
                got: col.len(),
            });
        }
        if m.targets.len() != cardinality {
            return Err(PopulateError::MarginalCardinalityMismatch {
                dimension: m.dimension.clone(),
                expected: cardinality,
                got: m.targets.len(),
            });
        }
        for &code in col {
            if code as usize >= cardinality {
                return Err(PopulateError::CategoryOutOfBounds {
                    dimension: m.dimension.clone(),
                    code,
                    cardinality,
                });
            }
        }
        for (idx, &val) in m.targets.iter().enumerate() {
            if !val.is_finite() || val < 0.0 {
                return Err(PopulateError::InvalidTarget {
                    dimensions: vec![m.dimension.clone()],
                    keys: vec![idx.to_string()],
                    value: val,
                });
            }
        }
        cols.push((col.as_slice(), m.targets.as_slice(), cardinality));
    }

    let input_sha256 = sha256_hex(&serde_json::to_vec(&(seed, marginals, spec))?);
    let mut weights = vec![1.0_f64; seed.n_rows];
    let mut buffers: Vec<Vec<f64>> = cols.iter().map(|(_, _, k)| vec![0.0_f64; *k]).collect();
    let mut scales: Vec<Vec<f64>> = cols.iter().map(|(_, _, k)| vec![1.0_f64; *k]).collect();

    let mut converged = false;
    let mut iterations = 0usize;
    let mut max_residual = f64::INFINITY;
    let mut sq_err_sum = 0.0_f64;
    let mut n_cells = 0usize;
    let mut target_sum_for_srmse = 0.0_f64;

    for iter in 1..=spec.max_iterations {
        iterations = iter;
        for (m_idx, &(col, targets, _)) in cols.iter().enumerate() {
            let cur = &mut buffers[m_idx];
            let scale = &mut scales[m_idx];
            cur.fill(0.0);
            for (&code, &w) in col.iter().zip(weights.iter()) {
                cur[code as usize] += w;
            }
            for ((s, &t), &c) in scale.iter_mut().zip(targets.iter()).zip(cur.iter()) {
                *s = if t == 0.0 {
                    0.0
                } else if c > 0.0 {
                    t / c
                } else {
                    1.0
                };
            }
            for (&code, w) in col.iter().zip(weights.iter_mut()) {
                *w *= scale[code as usize];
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
        for (m_idx, &(col, targets, _)) in cols.iter().enumerate() {
            let cur = &mut buffers[m_idx];
            cur.fill(0.0);
            for (&code, &w) in col.iter().zip(weights.iter()) {
                cur[code as usize] += w;
            }
            for (&c, &t) in cur.iter().zip(targets.iter()) {
                let err = (c - t).abs();
                max_residual = max_residual.max(err);
                sq_err_sum += err * err;
                target_sum_for_srmse += t;
                n_cells += 1;
            }
        }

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
    let total_weight: f64 = weights.iter().sum();
    let output_sha256 = sha256_hex(&serde_json::to_vec(&weights)?);
    let has_care_signed = spec
        .care_receipt
        .as_ref()
        .is_some_and(CareReceipt::is_valid);
    let public_promotion_hold = !converged || (spec.protected_strata_present && !has_care_signed);

    Ok(SynthesisResult {
        weights,
        receipt: SynthesisReceipt {
            schema_version: SCHEMA_VERSION,
            medallion_layer: MEDALLION_LAYER.to_string(),
            epistemic_class: EPISTEMIC_CLASS.to_string(),
            converged,
            iterations,
            max_marginal_residual: max_residual,
            srmse,
            total_weight,
            input_sha256,
            output_sha256,
            public_promotion_hold,
            privacy_budget: spec.privacy_budget.clone(),
        },
    })
}

/// Deterministic Truncate-Replicate-Sample (TRS) integerization of continuous weights.
///
/// Guarantees `counts.iter().sum::<u64>() == weights.iter().sum::<f64>().round() as u64`
/// for non-negative finite weights using `ChaCha8Rng`.
pub fn integerize_trs(weights: &[f64], seed: u64) -> Result<Vec<u64>, PopulateError> {
    if weights.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    let mut floors = Vec::with_capacity(weights.len());
    let mut remainders = Vec::with_capacity(weights.len());
    let mut total = 0.0_f64;
    for (index, &value) in weights.iter().enumerate() {
        if !value.is_finite() || value < 0.0 {
            return Err(PopulateError::InvalidWeight { index, value });
        }
        let floored = value.floor();
        floors.push(floored as u64);
        remainders.push((value - floored).max(0.0));
        total += value;
    }

    let total_rounded = total.round() as u64;
    let floor_sum: u64 = floors.iter().sum();
    let deficit = total_rounded.saturating_sub(floor_sum);
    if deficit == 0 {
        return Ok(floors);
    }

    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut drawn = 0u64;
    while drawn < deficit {
        let rem_sum: f64 = remainders.iter().sum();
        if rem_sum <= 0.0 {
            break;
        }
        let dist =
            WeightedIndex::new(&remainders).map_err(|e| PopulateError::Sampling(e.to_string()))?;
        let idx = dist.sample(&mut rng);
        floors[idx] += 1;
        remainders[idx] = 0.0;
        drawn += 1;
    }
    Ok(floors)
}

/// Deterministic largest-remainder (Hamilton) integerization of continuous weights.
///
/// Allocates `floor(w_i)` to each cell and distributes the remaining units to the
/// cells with the largest fractional remainders, breaking ties deterministically by
/// ascending index. Preserves the quota property (`floor(w_i) <= c_i <= floor(w_i) + 1`)
/// and conserves the rounded total for non-negative finite weights.
pub fn integerize_largest_remainder(weights: &[f64]) -> Result<Vec<u64>, PopulateError> {
    const TWO_POW_64: f64 = 18_446_744_073_709_551_616.0_f64;

    if weights.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    let mut floors = Vec::with_capacity(weights.len());
    let mut remainders = Vec::with_capacity(weights.len());
    let mut floor_sum = 0_u64;
    let mut rem_sum = 0.0_f64;
    let mut total = 0.0_f64;
    for (index, &value) in weights.iter().enumerate() {
        if !value.is_finite() || value < 0.0 {
            return Err(PopulateError::InvalidWeight { index, value });
        }
        let floored = value.floor();
        if floored >= TWO_POW_64 {
            return Err(PopulateError::InvalidWeight { index, value });
        }
        let floor_u64 = floored as u64;
        floor_sum = floor_sum
            .checked_add(floor_u64)
            .ok_or(PopulateError::InvalidTotalTarget(total + value))?;
        let remainder = (value - floored).max(0.0);
        floors.push(floor_u64);
        remainders.push(remainder);
        rem_sum += remainder;
        total += value;
    }

    if !total.is_finite() || !rem_sum.is_finite() {
        return Err(PopulateError::InvalidTotalTarget(total));
    }
    let deficit = (rem_sum.round() as u64).min(weights.len() as u64);
    floor_sum
        .checked_add(deficit)
        .ok_or(PopulateError::InvalidTotalTarget(total))?;
    if deficit == 0 {
        return Ok(floors);
    }

    let mut order: Vec<usize> = (0..weights.len()).collect();
    order.sort_by(|&a, &b| {
        remainders[b]
            .total_cmp(&remainders[a])
            .then_with(|| a.cmp(&b))
    });
    for idx in order.into_iter().take(deficit as usize) {
        floors[idx] += 1;
    }
    Ok(floors)
}

/// Exact-rational Hamilton allocation with an explicit, conserved integer total.
///
/// Unlike [`integerize_largest_remainder`], this policy never converts weights
/// to binary64 or rounds their sum. The exact sum must equal `target_total`.
/// Equal exact remainders are ordered by ascending input index. Both component
/// strings must use ASCII decimal digits without leading zeros (except `"0"`).
/// Denominators are positive and at most 16,384 bits; numerators allow 64 more
/// bits for a `u64` count. Non-reduced fractions are accepted and normalized.
pub fn integerize_largest_remainder_exact(
    weights: &[ExactWeight],
    target_total: u64,
) -> Result<Vec<u64>, PopulateError> {
    if weights.is_empty() {
        return Err(PopulateError::EmptySeed);
    }
    let mut floors = Vec::with_capacity(weights.len());
    let mut remainders = Vec::with_capacity(weights.len());
    let mut total = Ratio::<BigUint>::zero();
    let mut floor_sum = 0_u64;
    for (index, weight) in weights.iter().enumerate() {
        let invalid = |reason| PopulateError::InvalidExactWeight { index, reason };
        let component = |value: &str, max_bits| -> Result<BigUint, PopulateError> {
            if value.is_empty()
                || value.len() > 5_000
                || !value.bytes().all(|byte| byte.is_ascii_digit())
                || (value.len() > 1 && value.starts_with('0'))
            {
                return Err(invalid("expected a canonical decimal integer string"));
            }
            let parsed = BigUint::parse_bytes(value.as_bytes(), 10)
                .ok_or_else(|| invalid("invalid decimal integer"))?;
            if parsed.bits() > max_bits {
                return Err(invalid("exact component exceeds the arithmetic limit"));
            }
            Ok(parsed)
        };
        let numerator = component(&weight.numerator, 16_448)?;
        let denominator = component(&weight.denominator, 16_384)?;
        if denominator.is_zero() {
            return Err(invalid("denominator must be positive"));
        }
        let value = Ratio::new(numerator, denominator);
        let floor = value
            .to_integer()
            .to_u64()
            .ok_or_else(|| invalid("integer count exceeds u64"))?;
        floor_sum = floor_sum
            .checked_add(floor)
            .ok_or(PopulateError::ExactTotalMismatch(target_total))?;
        total += &value;
        remainders.push(value - Ratio::from_integer(BigUint::from(floor)));
        floors.push(floor);
    }
    if total != Ratio::from_integer(BigUint::from(target_total)) {
        return Err(PopulateError::ExactTotalMismatch(target_total));
    }
    let deficit = target_total
        .checked_sub(floor_sum)
        .and_then(|value| usize::try_from(value).ok())
        .filter(|value| *value <= weights.len())
        .ok_or(PopulateError::ExactTotalMismatch(target_total))?;
    let mut order: Vec<usize> = (0..weights.len()).collect();
    order.sort_by(|&a, &b| remainders[b].cmp(&remainders[a]).then_with(|| a.cmp(&b)));
    for index in order.into_iter().take(deficit) {
        floors[index] += 1;
    }
    Ok(floors)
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

    fn target(keys: &[&str], val: f64) -> MarginalTarget {
        MarginalTarget {
            keys: keys.iter().map(|s| (*s).to_string()).collect(),
            target: val,
        }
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
                dimensions: vec!["age_band".into()],
                targets: vec![target(&["18-44"], 60.0), target(&["45+"], 40.0)],
            },
            MarginalConstraint {
                dimensions: vec!["remoteness".into()],
                targets: vec![target(&["outer_regional"], 70.0), target(&["remote"], 30.0)],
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
    fn ipf_supports_2d_joint_marginal_constraints() {
        let rows = vec![
            row(&[("age_band", "18-44"), ("remoteness", "outer_regional")]),
            row(&[("age_band", "18-44"), ("remoteness", "remote")]),
            row(&[("age_band", "45+"), ("remoteness", "outer_regional")]),
            row(&[("age_band", "45+"), ("remoteness", "remote")]),
        ];
        let constraints = vec![MarginalConstraint {
            dimensions: vec!["age_band".into(), "remoteness".into()],
            targets: vec![
                target(&["18-44", "outer_regional"], 45.0),
                target(&["18-44", "remote"], 15.0),
                target(&["45+", "outer_regional"], 25.0),
                target(&["45+", "remote"], 15.0),
            ],
        }];
        let res = synthesize_ipf(&rows, &constraints, &SynthesisSpec::default()).unwrap();
        assert!(res.receipt.converged);
        assert_eq!(res.weights, vec![45.0, 15.0, 25.0, 15.0]);
    }

    #[test]
    fn trs_integerization_conserves_total_and_is_deterministic() {
        let weights = [1.4, 2.6, 0.3, 3.7, 2.0];
        let a = integerize_trs(&weights, 42).unwrap();
        let b = integerize_trs(&weights, 42).unwrap();
        assert_eq!(a, b);
        let expected_total = weights.iter().sum::<f64>().round() as u64;
        assert_eq!(a.iter().sum::<u64>(), expected_total);
    }

    #[test]
    fn largest_remainder_matches_hamilton_quota_and_tie_breaking() {
        assert_eq!(
            integerize_largest_remainder(&[1.9, 2.1, 1.9, 2.1]).unwrap(),
            vec![2, 2, 2, 2]
        );
        assert_eq!(
            integerize_trs(&[1.9, 2.1, 1.9, 2.1], 42).unwrap(),
            vec![1, 2, 2, 3]
        );
        assert_eq!(
            integerize_largest_remainder(&[0.5, 0.5, 0.5, 0.5]).unwrap(),
            vec![1, 1, 0, 0]
        );
        assert_eq!(
            integerize_largest_remainder(&[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]).unwrap(),
            vec![1, 0, 0]
        );
        assert_eq!(
            integerize_largest_remainder(&[0.0, 0.0, 0.0]).unwrap(),
            vec![0, 0, 0]
        );
        assert_eq!(
            integerize_largest_remainder(&[3.0, 0.0, 7.0]).unwrap(),
            vec![3, 0, 7]
        );
        // Large integer base plus fractional remainders should not lose fractional mass.
        assert_eq!(
            integerize_largest_remainder(&[1e16, 0.6, 0.6]).unwrap(),
            vec![10_000_000_000_000_000, 1, 0]
        );
        for weights in [
            vec![1.4, 2.6, 0.3, 3.7, 2.0],
            vec![0.1, 0.2, 0.3, 0.4, 0.5, 0.5],
            vec![12.75, 27.25, 18.4, 41.6],
            vec![0.99, 0.02, 0.99],
        ] {
            let counts = integerize_largest_remainder(&weights).unwrap();
            let expected_total = weights.iter().sum::<f64>().round() as u64;
            assert_eq!(counts.iter().sum::<u64>(), expected_total);
            for (&w, &c) in weights.iter().zip(counts.iter()) {
                assert!(c >= w.floor() as u64 && c <= w.ceil() as u64);
            }
        }
        assert!(matches!(
            integerize_largest_remainder(&[]),
            Err(PopulateError::EmptySeed)
        ));
        for bad in [-0.1, f64::NAN, f64::INFINITY, f64::NEG_INFINITY, 1e20] {
            assert!(matches!(
                integerize_largest_remainder(&[1.0, bad]),
                Err(PopulateError::InvalidWeight { index: 1, .. })
            ));
        }
        assert!(matches!(
            integerize_largest_remainder(&[u64::MAX as f64 - 2048.0, u64::MAX as f64 - 2048.0]),
            Err(PopulateError::InvalidTotalTarget(_))
        ));
    }

    #[test]
    fn protected_strata_hold_requires_signed_receipt() {
        let rows = vec![row(&[("band", "a")]), row(&[("band", "b")])];
        let constraints = vec![MarginalConstraint {
            dimensions: vec!["band".into()],
            targets: vec![target(&["a"], 10.0), target(&["b"], 10.0)],
        }];
        let unsigned = SynthesisSpec {
            protected_strata_present: true,
            care_receipt: Some(CareReceipt {
                receipt_id: "gov-1".into(),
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
            protected_strata_present: true,
            care_receipt: Some(CareReceipt {
                receipt_id: "gov-1".into(),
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
    fn medallion_layer_and_privacy_budget_validated() {
        let rows = vec![row(&[("band", "a")]), row(&[("band", "b")])];
        let constraints = vec![MarginalConstraint {
            dimensions: vec!["band".into()],
            targets: vec![target(&["a"], 5.0), target(&["b"], 5.0)],
        }];
        let bad = SynthesisSpec {
            privacy_budget: Some(PrivacyBudget {
                epsilon: 0.0,
                delta: 1e-6,
                mechanism: "laplace".into(),
            }),
            ..SynthesisSpec::default()
        };
        assert!(matches!(
            synthesize_ipf(&rows, &constraints, &bad),
            Err(PopulateError::InvalidPrivacyBudget)
        ));

        let good_budget = PrivacyBudget {
            epsilon: 1.0,
            delta: 1e-6,
            mechanism: "rr3".into(),
        };
        let good = SynthesisSpec {
            privacy_budget: Some(good_budget.clone()),
            ..SynthesisSpec::default()
        };
        let res = synthesize_ipf(&rows, &constraints, &good).unwrap();
        assert_eq!(res.receipt.medallion_layer, "silver");
        assert_eq!(res.receipt.privacy_budget, Some(good_budget));
    }

    #[test]
    fn ipu_fits_coupled_household_and_person_targets() {
        let households = vec![
            HouseholdRow {
                household_id: "h1".into(),
                attributes: row(&[("hh_type", "family")]),
                person_counts: BTreeMap::from([("adult".into(), 2), ("child".into(), 2)]),
            },
            HouseholdRow {
                household_id: "h2".into(),
                attributes: row(&[("hh_type", "single")]),
                person_counts: BTreeMap::from([("adult".into(), 1), ("child".into(), 0)]),
            },
        ];
        let hh_constraints = vec![MarginalConstraint {
            dimensions: vec!["hh_type".into()],
            targets: vec![target(&["family"], 10.0), target(&["single"], 20.0)],
        }];
        let person_targets = BTreeMap::from([("adult".into(), 40.0), ("child".into(), 20.0)]);
        let res = synthesize_ipu(
            &households,
            &hh_constraints,
            &person_targets,
            &SynthesisSpec::default(),
        )
        .unwrap();
        assert!(res.receipt.converged);
        assert!(res.receipt.max_marginal_residual < 1e-6);
        assert!((res.weights[0] - 10.0).abs() < 1e-6);
        assert!((res.weights[1] - 20.0).abs() < 1e-6);
    }

    #[test]
    fn credal_ensemble_brackets_interval_vertices_and_is_deterministic() {
        let rows = vec![row(&[("band", "a")]), row(&[("band", "b")])];
        let ic = vec![IntervalMarginalConstraint {
            dimensions: vec!["band".into()],
            targets: vec![
                IntervalMarginalTarget {
                    keys: vec!["a".into()],
                    low: 10.0,
                    high: 20.0,
                },
                IntervalMarginalTarget {
                    keys: vec!["b".into()],
                    low: 30.0,
                    high: 50.0,
                },
            ],
        }];
        let spec = SynthesisSpec::default();
        let d1 = synthesize_credal_ensemble(&rows, &ic, &spec, 5).unwrap();
        let d2 = synthesize_credal_ensemble(&rows, &ic, &spec, 5).unwrap();
        assert_eq!(d1.len(), 5);
        assert!(d1[0].result.receipt.total_weight <= d1[1].result.receipt.total_weight);
        assert_eq!(d1[3].result.weights, d2[3].result.weights);
    }

    #[test]
    fn dp_laplace_perturbation_is_nonnegative_and_deterministic() {
        let constraints = vec![MarginalConstraint {
            dimensions: vec!["band".into()],
            targets: vec![target(&["a"], 100.0), target(&["b"], 50.0)],
        }];
        let budget = PrivacyBudget {
            epsilon: 1.0,
            delta: 0.0,
            mechanism: "laplace".into(),
        };
        let p1 = perturb_marginals_laplace(&constraints, 1.0, &budget, 7).unwrap();
        let p2 = perturb_marginals_laplace(&constraints, 1.0, &budget, 7).unwrap();
        assert_eq!(p1[0].targets[0].target, p2[0].targets[0].target);
        assert!(p1[0].targets.iter().all(|t| t.target >= 0.0));
        assert!(matches!(
            perturb_marginals_laplace(&constraints, 0.0, &budget, 7),
            Err(PopulateError::InvalidSensitivity(_))
        ));
    }

    #[test]
    fn bounded_invariant_50_seeds_trs_conservation_and_nonnegativity() {
        let weights = [3.2, 1.8, 0.4, 7.6, 2.0];
        let expected_total = weights.iter().sum::<f64>().round() as u64;
        for seed in 0..50u64 {
            let counts = integerize_trs(&weights, seed).unwrap();
            assert_eq!(counts.iter().sum::<u64>(), expected_total);
        }
    }

    #[test]
    fn columnar_ipf_matches_row_ipf_exact_2x2() {
        let seed = ColumnarSeed {
            n_rows: 4,
            columns: BTreeMap::from([
                ("age_band".into(), vec![0, 0, 1, 1]),
                ("remoteness".into(), vec![0, 1, 0, 1]),
            ]),
            cardinalities: BTreeMap::from([("age_band".into(), 2), ("remoteness".into(), 2)]),
        };
        let marginals = vec![
            ColumnarMarginal {
                dimension: "age_band".into(),
                targets: vec![60.0, 40.0],
            },
            ColumnarMarginal {
                dimension: "remoteness".into(),
                targets: vec![70.0, 30.0],
            },
        ];
        let spec = SynthesisSpec {
            total_population_target: Some(100.0),
            ..SynthesisSpec::default()
        };
        let res = synthesize_ipf_columnar(&seed, &marginals, &spec).unwrap();
        assert!(res.receipt.converged);
        let expected = [42.0, 18.0, 28.0, 12.0];
        for (a, e) in res.weights.iter().zip(expected.iter()) {
            assert!((a - e).abs() < 1e-12, "got {a}, expected {e}");
        }
    }

    #[test]
    fn columnar_ipf_scales_to_10k_rows_deterministically() {
        let n_rows = 10_000usize;
        let age: Vec<u32> = (0..n_rows).map(|i| (i % 4) as u32).collect();
        let region: Vec<u32> = (0..n_rows).map(|i| ((i / 4) % 5) as u32).collect();
        let seed = ColumnarSeed {
            n_rows,
            columns: BTreeMap::from([("age".into(), age), ("region".into(), region)]),
            cardinalities: BTreeMap::from([("age".into(), 4), ("region".into(), 5)]),
        };
        let marginals = vec![
            ColumnarMarginal {
                dimension: "age".into(),
                targets: vec![2000.0, 3000.0, 2500.0, 2500.0],
            },
            ColumnarMarginal {
                dimension: "region".into(),
                targets: vec![1500.0, 2000.0, 2500.0, 2000.0, 2000.0],
            },
        ];
        let res = synthesize_ipf_columnar(&seed, &marginals, &SynthesisSpec::default()).unwrap();
        assert!(res.receipt.converged);
        assert!(res.receipt.max_marginal_residual < 1e-6);
        assert!((res.receipt.total_weight - 10_000.0).abs() < 1e-6);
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
