//! Stage A numerical witnesses shared with the SysPop consumer.
//! All inputs are invented and the expected values are hand-computed.
use populate_core::*;
use std::collections::BTreeMap;

fn row(area: &str, age: &str) -> BTreeMap<String, String> {
    BTreeMap::from([
        ("area_id".into(), area.into()),
        ("age_group".into(), age.into()),
    ])
}

fn joint_fixture() -> (Vec<BTreeMap<String, String>>, Vec<MarginalConstraint>) {
    let rows = vec![
        row("A", "child"),
        row("A", "adult"),
        row("B", "child"),
        row("B", "adult"),
    ];
    let constraint = MarginalConstraint {
        dimensions: vec!["area_id".into(), "age_group".into()],
        targets: [
            ("A", "child", 3.0),
            ("A", "adult", 1.0),
            ("B", "child", 1.0),
            ("B", "adult", 3.0),
        ]
        .into_iter()
        .map(|(area, age, target)| MarginalTarget {
            keys: vec![area.into(), age.into()],
            target,
        })
        .collect(),
    };
    (rows, vec![constraint])
}

#[test]
fn shared_cohort_has_exact_stratum_counts_and_retains_hold() {
    let (rows, constraints) = joint_fixture();
    let spec = SynthesisSpec {
        total_population_target: Some(8.0),
        protected_strata_present: true,
        ..SynthesisSpec::default()
    };
    let result = synthesize_ipf(&rows, &constraints, &spec).unwrap();
    assert!(result.receipt.converged);
    assert_eq!(result.weights, [3.0, 1.0, 1.0, 3.0]);
    assert_eq!(
        integerize_trs(&result.weights, spec.seed).unwrap(),
        [3, 1, 1, 3]
    );
    assert!(result.receipt.public_promotion_hold);
    let replay = synthesize_ipf(&rows, &constraints, &spec).unwrap();
    assert_eq!(result.receipt.output_sha256, replay.receipt.output_sha256);
}

#[test]
fn ipu_uses_person_counts_not_merely_presence() {
    let households = vec![
        HouseholdRow {
            household_id: "H1".into(),
            attributes: BTreeMap::new(),
            person_counts: BTreeMap::from([("adult".into(), 2), ("child".into(), 1)]),
        },
        HouseholdRow {
            household_id: "H2".into(),
            attributes: BTreeMap::new(),
            person_counts: BTreeMap::from([("adult".into(), 1), ("child".into(), 2)]),
        },
    ];
    let targets = BTreeMap::from([("adult".into(), 40.0), ("child".into(), 50.0)]);
    let spec = SynthesisSpec {
        max_iterations: 10_000,
        tolerance: 1e-8,
        ..SynthesisSpec::default()
    };
    let result = synthesize_ipu(&households, &[], &targets, &spec).unwrap();
    assert!(result.receipt.converged, "{:?}", result.receipt);
    for (weight, expected) in result.weights.iter().zip([10.0, 20.0]) {
        assert!((weight - expected).abs() < 1e-7);
    }
    assert!((2.0 * result.weights[0] + result.weights[1] - 40.0).abs() < 1e-7);
    assert!((result.weights[0] + 2.0 * result.weights[1] - 50.0).abs() < 1e-7);
}

fn interval(
    dimension: &str,
    categories: &[&str],
    low: f64,
    high: f64,
) -> IntervalMarginalConstraint {
    IntervalMarginalConstraint {
        dimensions: vec![dimension.into()],
        targets: categories
            .iter()
            .map(|category| IntervalMarginalTarget {
                keys: vec![(*category).into()],
                low,
                high,
            })
            .collect(),
    }
}

#[test]
fn credal_draws_must_satisfy_all_joint_interval_constraints() {
    let (rows, _) = joint_fixture();
    let constraints = vec![
        interval("area_id", &["A", "B"], 45.0, 55.0),
        interval("age_group", &["child", "adult"], 30.0, 70.0),
    ];
    let spec = SynthesisSpec {
        total_population_target: Some(100.0),
        ..SynthesisSpec::default()
    };
    let draws = synthesize_credal_ensemble(&rows, &constraints, &spec, 2).unwrap();
    assert_eq!(draws.len(), 2);
    for (index, draw) in draws.iter().enumerate() {
        assert_eq!(draw.draw_id, index);
        assert!(draw.result.receipt.converged, "{:?}", draw.result.receipt);
        let w = &draw.result.weights;
        assert_eq!(w.len(), 4);
        assert!(w.iter().all(|x| x.is_finite() && *x >= 0.0));
        assert!((w.iter().sum::<f64>() - 100.0).abs() < 1e-7);
        for value in [w[0] + w[1], w[2] + w[3]] {
            assert!((45.0 - 1e-7..=55.0 + 1e-7).contains(&value));
        }
        for value in [w[0] + w[2], w[1] + w[3]] {
            assert!((30.0 - 1e-7..=70.0 + 1e-7).contains(&value));
        }
    }
}

#[test]
fn impossible_positive_marginal_is_not_converged() {
    let rows = vec![row("A", "child"), row("B", "child")];
    let constraints = vec![MarginalConstraint {
        dimensions: vec!["age_group".into()],
        targets: vec![
            MarginalTarget {
                keys: vec!["child".into()],
                target: 3.0,
            },
            MarginalTarget {
                keys: vec!["adult".into()],
                target: 1.0,
            },
        ],
    }];
    let spec = SynthesisSpec::default();
    if let Ok(result) = synthesize_ipf(&rows, &constraints, &spec) {
        assert!(!result.receipt.converged);
    }
}

#[test]
fn largest_remainder_conserves_ipf_totals_and_contrasts_with_trs() {
    let (rows, _) = joint_fixture();
    let constraints = vec![MarginalConstraint {
        dimensions: vec!["area_id".into(), "age_group".into()],
        targets: [
            ("A", "child", 1.9),
            ("A", "adult", 2.1),
            ("B", "child", 1.9),
            ("B", "adult", 2.1),
        ]
        .into_iter()
        .map(|(area, age, target)| MarginalTarget {
            keys: vec![area.into(), age.into()],
            target,
        })
        .collect(),
    }];
    let spec = SynthesisSpec {
        total_population_target: Some(8.0),
        seed: 42,
        ..SynthesisSpec::default()
    };
    let result = synthesize_ipf(&rows, &constraints, &spec).unwrap();
    assert!(result.receipt.converged);
    let hamilton = integerize_largest_remainder(&result.weights).unwrap();
    let trs = integerize_trs(&result.weights, spec.seed).unwrap();
    assert_eq!(hamilton, [2, 2, 2, 2]);
    assert_eq!(trs, [1, 2, 2, 3]);
    assert_eq!(hamilton.iter().sum::<u64>(), 8);
    assert_eq!(trs.iter().sum::<u64>(), 8);
}
