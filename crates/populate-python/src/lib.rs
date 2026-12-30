//! Thin transport-only PyO3 bindings for `populate-core` (zero solver logic).

use std::collections::BTreeMap;

use populate_core::{
    integerize_largest_remainder, integerize_largest_remainder_exact, integerize_trs,
    perturb_marginals_laplace, synthesis_spec_schema_json as spec_schema,
    synthesize_credal_ensemble, synthesize_ipf, synthesize_ipf_columnar, synthesize_ipu,
    ColumnarMarginal, ColumnarSeed, ExactWeight, HouseholdRow, IntervalMarginalConstraint,
    MarginalConstraint, PrivacyBudget, SynthesisSpec, EXACT_ALLOCATION_POLICY,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

fn py_err(err: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(err.to_string())
}

#[pyfunction]
fn synthesize_ipf_json(
    rows_json: &str,
    constraints_json: &str,
    spec_json: &str,
) -> PyResult<String> {
    let rows: Vec<BTreeMap<String, String>> = serde_json::from_str(rows_json).map_err(py_err)?;
    let constraints: Vec<MarginalConstraint> =
        serde_json::from_str(constraints_json).map_err(py_err)?;
    let spec: SynthesisSpec = serde_json::from_str(spec_json).map_err(py_err)?;
    let result = synthesize_ipf(&rows, &constraints, &spec).map_err(py_err)?;
    serde_json::to_string(&result).map_err(py_err)
}

#[pyfunction]
fn synthesize_ipf_columnar_json(
    seed_json: &str,
    marginals_json: &str,
    spec_json: &str,
) -> PyResult<String> {
    let seed: ColumnarSeed = serde_json::from_str(seed_json).map_err(py_err)?;
    let marginals: Vec<ColumnarMarginal> = serde_json::from_str(marginals_json).map_err(py_err)?;
    let spec: SynthesisSpec = serde_json::from_str(spec_json).map_err(py_err)?;
    let result = synthesize_ipf_columnar(&seed, &marginals, &spec).map_err(py_err)?;
    serde_json::to_string(&result).map_err(py_err)
}

#[pyfunction]
fn synthesize_ipu_json(
    households_json: &str,
    constraints_json: &str,
    person_targets_json: &str,
    spec_json: &str,
) -> PyResult<String> {
    let households: Vec<HouseholdRow> = serde_json::from_str(households_json).map_err(py_err)?;
    let constraints: Vec<MarginalConstraint> =
        serde_json::from_str(constraints_json).map_err(py_err)?;
    let person_targets: BTreeMap<String, f64> =
        serde_json::from_str(person_targets_json).map_err(py_err)?;
    let spec: SynthesisSpec = serde_json::from_str(spec_json).map_err(py_err)?;
    let result =
        synthesize_ipu(&households, &constraints, &person_targets, &spec).map_err(py_err)?;
    serde_json::to_string(&result).map_err(py_err)
}

#[pyfunction]
fn synthesize_credal_ensemble_json(
    rows_json: &str,
    interval_constraints_json: &str,
    spec_json: &str,
    n_draws: usize,
) -> PyResult<String> {
    let rows: Vec<BTreeMap<String, String>> = serde_json::from_str(rows_json).map_err(py_err)?;
    let constraints: Vec<IntervalMarginalConstraint> =
        serde_json::from_str(interval_constraints_json).map_err(py_err)?;
    let spec: SynthesisSpec = serde_json::from_str(spec_json).map_err(py_err)?;
    let draws = synthesize_credal_ensemble(&rows, &constraints, &spec, n_draws).map_err(py_err)?;
    serde_json::to_string(&draws).map_err(py_err)
}

#[pyfunction]
fn perturb_marginals_laplace_json(
    constraints_json: &str,
    sensitivity: f64,
    budget_json: &str,
    seed: u64,
) -> PyResult<String> {
    let constraints: Vec<MarginalConstraint> =
        serde_json::from_str(constraints_json).map_err(py_err)?;
    let budget: PrivacyBudget = serde_json::from_str(budget_json).map_err(py_err)?;
    let perturbed =
        perturb_marginals_laplace(&constraints, sensitivity, &budget, seed).map_err(py_err)?;
    serde_json::to_string(&perturbed).map_err(py_err)
}

#[pyfunction]
fn integerize_trs_json(weights_json: &str, seed: u64) -> PyResult<String> {
    let weights: Vec<f64> = serde_json::from_str(weights_json).map_err(py_err)?;
    let counts = integerize_trs(&weights, seed).map_err(py_err)?;
    serde_json::to_string(&counts).map_err(py_err)
}

#[pyfunction]
fn integerize_largest_remainder_json(weights_json: &str) -> PyResult<String> {
    let weights: Vec<f64> = serde_json::from_str(weights_json).map_err(py_err)?;
    let counts = integerize_largest_remainder(&weights).map_err(py_err)?;
    serde_json::to_string(&counts).map_err(py_err)
}

#[pyfunction]
fn integerize_largest_remainder_exact_json(
    weights_json: &str,
    target_total: u64,
) -> PyResult<String> {
    let weights: Vec<ExactWeight> = serde_json::from_str(weights_json).map_err(py_err)?;
    let counts = integerize_largest_remainder_exact(&weights, target_total).map_err(py_err)?;
    serde_json::to_string(&counts).map_err(py_err)
}

#[pyfunction]
fn synthesis_spec_schema_json() -> PyResult<String> {
    spec_schema().map_err(py_err)
}

#[pymodule]
fn _populate_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(synthesize_ipf_json, m)?)?;
    m.add_function(wrap_pyfunction!(synthesize_ipf_columnar_json, m)?)?;
    m.add_function(wrap_pyfunction!(synthesize_ipu_json, m)?)?;
    m.add_function(wrap_pyfunction!(synthesize_credal_ensemble_json, m)?)?;
    m.add_function(wrap_pyfunction!(perturb_marginals_laplace_json, m)?)?;
    m.add_function(wrap_pyfunction!(integerize_trs_json, m)?)?;
    m.add_function(wrap_pyfunction!(integerize_largest_remainder_json, m)?)?;
    m.add_function(wrap_pyfunction!(
        integerize_largest_remainder_exact_json,
        m
    )?)?;
    m.add("EXACT_ALLOCATION_POLICY", EXACT_ALLOCATION_POLICY)?;
    m.add_function(wrap_pyfunction!(synthesis_spec_schema_json, m)?)?;
    Ok(())
}
