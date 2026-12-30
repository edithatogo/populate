//! Exact integer allocation witnesses, independent of binary64 fitting.
use num_bigint::BigUint;
use populate_core::{
    integerize_largest_remainder, integerize_largest_remainder_exact, ExactWeight, PopulateError,
};

fn weight(numerator: impl ToString, denominator: impl ToString) -> ExactWeight {
    ExactWeight {
        numerator: numerator.to_string(),
        denominator: denominator.to_string(),
    }
}

#[test]
fn near_tie_remains_distinct_from_binary64_policy() {
    let weights = [
        weight(499_999_999_999_999_999_u64, 1_000_000_000_000_000_000_u64),
        weight(500_000_000_000_000_001_u64, 1_000_000_000_000_000_000_u64),
    ];
    assert_eq!(
        integerize_largest_remainder_exact(&weights, 1).unwrap(),
        [0, 1]
    );
    assert_eq!(integerize_largest_remainder(&[0.5, 0.5]).unwrap(), [1, 0]);
    assert!(matches!(
        integerize_largest_remainder_exact(&[], 0),
        Err(PopulateError::EmptySeed)
    ));
    let ties = vec![weight(1, 2), weight(2, 4), weight(3, 6), weight(4, 8)];
    assert_eq!(
        integerize_largest_remainder_exact(&ties, 2).unwrap(),
        [1, 1, 0, 0]
    );
}

#[test]
fn conserves_zero_and_u64_max_without_float_rounding() {
    assert_eq!(
        integerize_largest_remainder_exact(&[weight(0, 1)], 0).unwrap(),
        [0]
    );
    assert_eq!(
        integerize_largest_remainder_exact(&[weight(u64::MAX, 1), weight(0, 1)], u64::MAX).unwrap(),
        [u64::MAX, 0]
    );
    for weights in [
        vec![weight(u64::MAX, 1), weight(1, 1)],
        vec![weight(1, 3), weight(1, 3)],
        vec![weight(2, 1)],
    ] {
        assert!(integerize_largest_remainder_exact(&weights, 1).is_err());
    }
}

#[test]
fn rejects_noncanonical_invalid_or_oversized_rationals() {
    for value in ["", "01", "+1", "-1", "1.0", "1e3", " 1", "１"] {
        assert!(integerize_largest_remainder_exact(&[weight(value, 1)], 1).is_err());
        assert!(integerize_largest_remainder_exact(&[weight(1, value)], 1).is_err());
    }
    assert!(integerize_largest_remainder_exact(&[weight(1, 0)], 1).is_err());
    assert!(integerize_largest_remainder_exact(&[weight("1".repeat(5_001), 1)], 1).is_err());
    let too_large_denominator = BigUint::from(1_u32) << 16_384_usize;
    assert!(integerize_largest_remainder_exact(&[weight(0, too_large_denominator)], 0).is_err());
    let too_large_numerator = BigUint::from(1_u32) << 16_448_usize;
    assert!(integerize_largest_remainder_exact(&[weight(too_large_numerator, 1)], 0).is_err());
    assert!(integerize_largest_remainder_exact(&[weight("18446744073709551616", 1)], 0).is_err());
}

#[test]
fn resolves_near_tie_at_the_supported_denominator_limit() {
    let denominator = BigUint::from(1_u32) << 16_383_usize;
    let half = &denominator >> 1_usize;
    let weights = [
        weight(&half - 1_u32, &denominator),
        weight(&half + 1_u32, &denominator),
    ];
    assert_eq!(
        integerize_largest_remainder_exact(&weights, 1).unwrap(),
        [0, 1]
    );
}

#[test]
fn agrees_with_bounded_integer_oracle_and_preserves_quotas() {
    // The control uses only u128 division and remainder, not Ratio or binary64.
    for length in 1..=32_usize {
        for case in 0..64_u64 {
            let raw: Vec<u64> = (0..length)
                .map(|index| 1 + ((index as u64 + 1) * (case + 3) * 7) % 997)
                .collect();
            let denominator: u128 = raw.iter().map(|value| u128::from(*value)).sum();
            let target = case * 17;
            let numerators: Vec<u128> = raw
                .iter()
                .map(|value| u128::from(*value) * u128::from(target))
                .collect();
            let mut expected: Vec<u64> = numerators
                .iter()
                .map(|value| (value / denominator) as u64)
                .collect();
            let remainders: Vec<u128> =
                numerators.iter().map(|value| value % denominator).collect();
            let mut order: Vec<usize> = (0..length).collect();
            order.sort_by_key(|index| (std::cmp::Reverse(remainders[*index]), *index));
            let deficit = target - expected.iter().sum::<u64>();
            for index in order.into_iter().take(deficit as usize) {
                expected[index] += 1;
            }
            let weights: Vec<_> = numerators
                .iter()
                .map(|value| weight(value, denominator))
                .collect();
            let actual = integerize_largest_remainder_exact(&weights, target).unwrap();
            assert_eq!(actual, expected, "length={length} case={case}");
            assert_eq!(actual.iter().sum::<u64>(), target);
            for (count, numerator) in actual.iter().zip(numerators) {
                let floor = numerator / denominator;
                assert!(
                    u128::from(*count) >= floor
                        && u128::from(*count) <= floor + u128::from(numerator % denominator != 0)
                );
            }
        }
    }
}
