# Exact allocation policy

`largest_remainder_exact_rational_v1` allocates an explicitly supplied
integer population total from exact non-negative rational weights. It is
a separate policy from the existing binary64 largest-remainder and seeded
TRS operations. None of those existing operations changes.

The Rust API is `integerize_largest_remainder_exact(weights, target_total)`.
Each `ExactWeight` contains `numerator` and `denominator` as decimal integer
strings. The thin Python binding is
`integerize_largest_remainder_exact_json(weights_json, target_total)` and
returns a JSON array of unsigned 64-bit counts.

```python
import json
import _populate_native

weights = [
    {"numerator": "499999999999999999", "denominator": "1000000000000000000"},
    {"numerator": "500000000000000001", "denominator": "1000000000000000000"},
]
result = _populate_native.integerize_largest_remainder_exact_json(
    json.dumps(weights), 1
)
assert json.loads(result) == [0, 1]
```

Both weights round to `0.5` in binary64. The existing binary64 policy
therefore returns `[1, 0]`. This difference follows from lost input
precision; an output tolerance cannot reconcile the two integer answers.

## Contract

Components use ASCII digits without leading zeros except the value `0`.
The denominator must be positive. Equivalent non-reduced fractions are
accepted and normalized. Floating-point JSON numbers, unknown fields,
negative quantities, missing components and non-integer strings are
rejected. An empty input is rejected. An all-zero input with target zero
is supported.

Denominators may contain at most 16,384 bits. Numerators allow 16,448 bits
to represent a 64-bit count at that denominator precision. Decimal input
strings longer than 5,000 digits are rejected before parsing. These limits
cover the exact denominator limit of the existing Digital Equity fitting
control. The output count and target domains are `u64`.

The exact sum must equal `target_total`. The operation does not rescale or
round a non-integer sum. Each count is its weight's floor or ceiling, the
counts sum exactly to the target, and equal exact fractional remainders
are resolved in ascending input-index order. The order of input records
is therefore part of the contract. No fitting, population release or
governance decision is performed by this arithmetic operation.

## Evidence and receiving boundary

The native tests include the preserved near-tie counterexample, exact
ties, zero totals, `u64` boundaries, invalid representations and the
16,384-bit denominator limit. A separate bounded integer oracle covers
2,048 generated allocations. The Python driver uses `fractions.Fraction`
to compare the compiled binding with the historical 240-cell control and
1,024 seeded synthetic cases, plus boundary and refusal controls.

The Rust maintenance workflow builds the actual extension under Python
3.15.1 and retains the comparison receipt. A passing receipt establishes
only this exact allocation policy on synthetic controls. It does not
establish exact-versus-binary64 IPF fitting equivalence or complete a
consumer's Stage A gate. Consumer pinning, typed exchange, independent
review and protected receiving remain separate.

Rollback removes the new exact entry point and its consumer selection.
The binary64 and TRS APIs, historical controls and legacy Python source
remain intact.
