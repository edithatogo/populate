"""Compare the compiled Rust/PyO3 allocator with Python's independent Fraction.

All fixtures are invented. Run after `cargo build -p populate-python --locked`:
python tests/verify_exact_allocation.py target/debug/lib_populate_native.so
"""
from fractions import Fraction
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys


def digest(value):
    return sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def main():
    library = Path(sys.argv[1]).resolve(strict=True)
    spec = spec_from_file_location("_populate_native", library)
    native = module_from_spec(spec)
    spec.loader.exec_module(native)
    assert native.EXACT_ALLOCATION_POLICY == "largest_remainder_exact_rational_v1"
    comparisons = []

    def compare(weights, target):
        assert sum(weights) == target
        expected = [value.numerator // value.denominator for value in weights]
        order = sorted(range(len(weights)), key=lambda i: (-(weights[i] - expected[i]), i))
        for index in order[:target - sum(expected)]:
            expected[index] += 1
        payload = [{"numerator": str(value.numerator), "denominator": str(value.denominator)} for value in weights]
        actual = json.loads(native.integerize_largest_remainder_exact_json(json.dumps(payload), target))
        assert all(type(value) is int for value in actual)
        assert actual == expected, (payload, target, actual, expected)
        assert sum(actual) == target
        comparisons.append([payload, target, actual])
        return actual

    factors = [[220, 130, 1050, 400], [900, 300, 400, 100], [750, 450, 500]]
    products = [a * b * c for a, b, c in product(*factors)]
    total_products = sum(products)
    historical = [[total, compare([Fraction(total * cell, total_products) for cell in products], total)] for total in [1, 48, 111, 500, 5209]]
    assert digest(historical) == "456c50a0c11b427c503157611f560e57e8d81f612745ff7cb8a9aadfdf2cb8c9"
    near_tie = [Fraction(499999999999999999, 10**18), Fraction(500000000000000001, 10**18)]
    exact = compare(near_tie, 1)
    binary64 = json.loads(native.integerize_largest_remainder_json(json.dumps([float(x) for x in near_tie])))
    assert exact == [0, 1] and binary64 == [1, 0]
    compare([Fraction(1, 2)] * 4, 2)
    compare([Fraction(0), Fraction(0)], 0)
    compare([Fraction(2**64 - 1), Fraction(0)], 2**64 - 1)
    denominator = 2**16383
    compare([Fraction(denominator // 2 - 1, denominator), Fraction(denominator // 2 + 1, denominator)], 1)
    rng = random.Random(20261230)
    for _ in range(1024):
        raw = [rng.randrange(0, 10**12) for _ in range(rng.randrange(1, 49))]
        if not sum(raw):
            raw[0] = 1
        target = rng.randrange(0, 10000)
        compare([Fraction(value * target, sum(raw)) for value in raw], target)
    refused = 0
    invalid = [
        ([], 0),
        ([{"numerator": "1", "denominator": "0"}], 1),
        ([{"numerator": "01", "denominator": "1"}], 1),
        ([{"numerator": "1", "denominator": "01"}], 1),
        ([{"numerator": "-1", "denominator": "1"}], 1),
        ([{"numerator": "+1", "denominator": "1"}], 1),
        ([{"numerator": "1.0", "denominator": "1"}], 1),
        ([{"numerator": 1, "denominator": "1"}], 1),
        ([{"numerator": "1", "denominator": "1", "extra": 0}], 1),
        ([{"numerator": "1", "denominator": "3"}] * 2, 1),
        ([{"numerator": "1", "denominator": "1"}], 0),
        ([{"numerator": str(2**64), "denominator": "1"}], 2**64 - 1),
        ([{"numerator": "0", "denominator": str(2**16384)}], 0),
        ([{"numerator": "1" * 5001, "denominator": "1"}], 1),
    ]
    for weights, target in invalid:
        try:
            native.integerize_largest_remainder_exact_json(json.dumps(weights), target)
        except ValueError:
            refused += 1
        else:
            raise AssertionError(("invalid request accepted", weights, target))
    print(json.dumps({
        "schema_version": 1,
        "policy": native.EXACT_ALLOCATION_POLICY,
        "synthetic_only": True,
        "historical_cells": 240,
        "historical_sha256": digest(historical),
        "exact_near_tie": exact,
        "binary64_near_tie": binary64,
        "comparison_cases": len(comparisons),
        "comparison_sha256": digest(comparisons),
        "refused_requests": refused,
        "native_library_sha256": sha256(library.read_bytes()).hexdigest(),
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "source_tree": subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip(),
        "python_version": sys.version.split()[0],
        "stage_a_received": False,
        "publication_authorised": False,
    }, indent=2))


if __name__ == "__main__":
    sys.set_int_max_str_digits(0)  # The provider enforces its own 16,384-bit bound.
    main()
