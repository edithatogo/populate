import pytest
import pandas as pd
import numpy as np
from src.synthetic_population_generator.ipf_synthesizer import IPFSynthesizer

# --- Fixtures ---
@pytest.fixture
def sample_seed_data():
    """
    Return a sample seed DataFrame representing a small synthetic population with demographic attributes.
    
    Returns:
        DataFrame: A DataFrame with columns 'id', 'age_group', 'sex', and 'region' for six individuals.
    """
    return pd.DataFrame({
        'id': range(1, 7),
        'age_group': ['18-34', '18-34', '35-54', '35-54', '55+', '55+'],
        'sex': ['M', 'F', 'M', 'F', 'M', 'F'],
        'region': ['N', 'N', 'S', 'S', 'N', 'S']
    })

@pytest.fixture
def constraint_age_sex(sample_seed_data): # Constraint 1: age_group by sex
    # Target totals:
    # 18-34, M: 30
    # 18-34, F: 20
    # 35-54, M: 25
    # 35-54, F: 35
    # 55+,   M: 15
    # 55+,   F: 25
    # Total: 150
    """
    Return a DataFrame specifying target population counts for each combination of age group and sex.
    
    The returned DataFrame is used as a constraint for IPF-based synthetic population generation, with columns for `age_group`, `sex`, and the corresponding `target_count`.
    """
    return pd.DataFrame({
        'age_group': ['18-34', '18-34', '35-54', '35-54', '55+', '55+'],
        'sex': ['M', 'F', 'M', 'F', 'M', 'F'],
        'target_count': [30, 20, 25, 35, 15, 25]
    })

@pytest.fixture
def constraint_region(sample_seed_data): # Constraint 2: region
    # Target totals:
    # N: 80
    # S: 70
    # Total: 150
    """
    Create a constraint DataFrame specifying target population counts for each region.
    
    Returns:
        DataFrame: A DataFrame with columns 'region' and 'target_count' representing the desired population totals for regions 'N' and 'S'.
    """
    return pd.DataFrame({
        'region': ['N', 'S'],
        'target_count': [80, 70]
    })

# --- Tests for __init__ ---

def test_ipfsynthesizer_init_success(sample_seed_data, constraint_age_sex, constraint_region):
    """
    Test that IPFSynthesizer initializes correctly with valid seed data, constraints, keys, and value columns.
    
    Verifies that initial weights are set to one, the total population target matches the sum of constraint targets, and default parameters are assigned.
    """
    keys = [['age_group', 'sex'], ['region']]
    values = ['target_count', 'target_count']
    synthesizer = IPFSynthesizer(sample_seed_data, [constraint_age_sex, constraint_region], keys, values)
    assert len(synthesizer.weights) == len(sample_seed_data)
    assert np.allclose(synthesizer.weights, 1.0)
    assert synthesizer.total_population_target == constraint_age_sex['target_count'].sum()
    assert synthesizer.max_iterations == 100 # Default
    assert synthesizer.tolerance == 1e-4    # Default

def test_ipfsynthesizer_init_with_config_params(sample_seed_data, constraint_age_sex, caplog):
    """
    Test that IPFSynthesizer initializes with parameters from a configuration dictionary and logs the correct messages.
    """
    config = {
        "ipf_synthesizer": {
            "max_iterations": 50,
            "tolerance": 0.001
        }
    }
    keys = [['age_group', 'sex']]
    values = ['target_count']
    with caplog.at_level(logging.INFO):
        synthesizer = IPFSynthesizer(sample_seed_data, [constraint_age_sex], keys, values, config=config)

    assert synthesizer.max_iterations == 50
    assert synthesizer.tolerance == 0.001
    assert "Using max_iterations from config: 50" in caplog.text
    assert "Using tolerance from config: 0.001" in caplog.text

def test_ipfsynthesizer_init_direct_params_override_config(sample_seed_data, constraint_age_sex, caplog):
    """
    Test that direct arguments for max_iterations and tolerance override config values in IPFSynthesizer initialization.
    
    Verifies that the synthesizer uses the directly provided max_iterations and tolerance values instead of those from the config dictionary, and that appropriate log messages are generated indicating the use of direct arguments.
    """
    config = {
        "ipf_synthesizer": {
            "max_iterations": 50,
            "tolerance": 0.001
        }
    }
    keys = [['age_group', 'sex']]
    values = ['target_count']
    with caplog.at_level(logging.INFO):
        synthesizer = IPFSynthesizer(sample_seed_data, [constraint_age_sex], keys, values,
                                     max_iterations=75, tolerance=1e-5, config=config)

    assert synthesizer.max_iterations == 75
    assert synthesizer.tolerance == 1e-5
    assert "Using max_iterations from direct argument: 75" in caplog.text
    assert "Using tolerance from direct argument: 1e-05" in caplog.text
    assert "from config" not in caplog.text # Ensure config messages aren't shown when direct used


def test_ipfsynthesizer_init_validations():
    """
    Test that IPFSynthesizer initialization raises ValueError for various invalid input scenarios, including empty or incorrectly typed arguments, mismatched lengths, and missing required columns.
    """
    seed = pd.DataFrame({'a': [1]})
    constraint = pd.DataFrame({'a': [1], 'val': [10]})
    with pytest.raises(ValueError, match="seed_df must be a non-empty Pandas DataFrame"):
        IPFSynthesizer(pd.DataFrame(), [constraint], [['a']], ['val']) # Empty seed
    with pytest.raises(ValueError, match="constraint_dfs must be a list of Pandas DataFrames"):
        IPFSynthesizer(seed, "not_a_list", [['a']], ['val'])
    with pytest.raises(ValueError, match="constraint_keys must be a list of lists of strings"):
        IPFSynthesizer(seed, [constraint], "not_a_list_of_lists", ['val'])
    with pytest.raises(ValueError, match="constraint_value_cols must be a list of strings"):
        IPFSynthesizer(seed, [constraint], [['a']], ["not_a_list_of_strings", 123])
    with pytest.raises(ValueError, match="Lengths of constraint_dfs, constraint_keys, and constraint_value_cols must match"):
        IPFSynthesizer(seed, [constraint], [['a']], []) # Mismatched lengths
    with pytest.raises(ValueError, match="Constraint DataFrame at index 0 is empty"):
        IPFSynthesizer(seed, [pd.DataFrame()], [['a']], ['val'])
    with pytest.raises(ValueError, match="Constraint key column 'b' .* not found in seed_df columns"):
        IPFSynthesizer(seed, [constraint], [['b']], ['val']) # Key 'b' not in seed
    with pytest.raises(ValueError, match="Constraint key column 'a' .* not found in constraint_df 0 columns"):
         IPFSynthesizer(seed, [pd.DataFrame({'x':[1], 'val':[10]})], [['a']], ['val']) # Key 'a' not in constraint
    with pytest.raises(ValueError, match="Constraint value column 'count' not found in constraint_df 0 columns"):
        IPFSynthesizer(seed, [constraint], [['a']], ['count']) # Value col 'count' not in constraint

# --- Tests for fit() ---

def test_fit_single_1d_constraint(sample_seed_data):
    # Target: Region N = 60, Region S = 40. Seed has N:3, S:3
    """
    Test that fitting the synthesizer with a single 1D region constraint converges and produces weights matching the target marginals within tolerance.
    """
    constraint_reg = pd.DataFrame({'region': ['N', 'S'], 'target': [60, 40]})
    keys = [['region']]
    values = ['target']

    synthesizer = IPFSynthesizer(sample_seed_data, [constraint_reg], keys, values, tolerance=1e-3, max_iterations=10)
    synthesizer.fit()

    assert synthesizer.converged_

    # Verify marginals
    weighted_seed = sample_seed_data.copy()
    weighted_seed['weight'] = synthesizer.weights
    marginals = weighted_seed.groupby('region')['weight'].sum()

    pd.testing.assert_series_equal(
        marginals.sort_index(),
        pd.Series([60.0, 40.0], index=pd.Index(['N', 'S'], name='region'), name='weight').sort_index(),
        check_dtype=False, # IPF can result in float weights
        rtol=0.01 # Allow 1% relative tolerance
    )
    assert np.isclose(synthesizer.weights.sum(), 100) # Check total population scaling

def test_fit_two_constraints_converge(sample_seed_data, constraint_age_sex, constraint_region):
    """
    Test that fitting the synthesizer with two constraints converges and produces weighted marginals matching target counts within tolerance.
    
    Verifies that after fitting with both age/sex and region constraints, the weighted seed data matches the target marginals for each constraint within 5% relative tolerance, and that the total weight equals the total target population.
    """
    keys = [['age_group', 'sex'], ['region']]
    values = ['target_count', 'target_count']

    synthesizer = IPFSynthesizer(
        sample_seed_data,
        [constraint_age_sex, constraint_region],
        keys,
        values,
        tolerance=1e-3,
        max_iterations=20 # Increase iterations for more complex cases
    )
    synthesizer.fit()
    assert synthesizer.converged_

    weighted_seed = sample_seed_data.copy()
    weighted_seed['weight'] = synthesizer.weights

    # Check constraint 1 (age_group, sex)
    marginals_as = weighted_seed.groupby(['age_group', 'sex'])['weight'].sum().reset_index()
    expected_as = constraint_age_sex.rename(columns={'target_count': 'weight'})
    # Merge to align and then compare
    merged_as = pd.merge(marginals_as, expected_as, on=['age_group', 'sex'], suffixes=('_actual', '_expected'))
    assert np.allclose(merged_as['weight_actual'], merged_as['weight_expected'], rtol=0.05) # 5% tolerance

    # Check constraint 2 (region)
    marginals_r = weighted_seed.groupby('region')['weight'].sum().reset_index()
    expected_r = constraint_region.rename(columns={'target_count': 'weight'})
    merged_r = pd.merge(marginals_r, expected_r, on=['region'], suffixes=('_actual', '_expected'))
    assert np.allclose(merged_r['weight_actual'], merged_r['weight_expected'], rtol=0.05)

    assert np.isclose(synthesizer.weights.sum(), 150)


def test_fit_zero_in_constraint_target(sample_seed_data, caplog):
    # Age 55+, M target is 0. Seed has one such person. Their weight should become 0.
    """
    Test that fitting with a zero target in the constraint sets weights to zero for the corresponding category in the seed data, and that weights for other categories sum to their target values.
    """
    constraint_df = pd.DataFrame({
        'age_group': ['18-34', '55+'],
        'target': [100, 0] # Total target 100
    })
    keys = [['age_group']]
    values = ['target']

    synthesizer = IPFSynthesizer(sample_seed_data, [constraint_df], keys, values, tolerance=1e-3)
    with caplog.at_level(logging.DEBUG): # To see scaling factor logs
        synthesizer.fit()

    assert synthesizer.converged_
    weighted_seed = sample_seed_data.copy()
    weighted_seed['weight'] = synthesizer.weights

    # People in '55+' age group should have zero weight
    assert np.allclose(weighted_seed[weighted_seed['age_group'] == '55+']['weight'], 0)
    # People in '18-34' should sum to 100 (approx)
    assert np.isclose(weighted_seed[weighted_seed['age_group'] == '18-34']['weight'].sum(), 100, rtol=0.01)
    assert np.isclose(synthesizer.weights.sum(), 100)


def test_fit_zero_in_seed_for_target_category(caplog):
    # Seed has no 'X' category, but constraint targets it.
    """
    Test that fitting with a constraint category absent from the seed logs a warning and only matches present categories.
    
    Verifies that when the constraint includes a category not found in the seed data, a warning is logged, the IPF algorithm converges for present categories, and the total weight matches the sum of targets for those categories only.
    """
    seed = pd.DataFrame({'category': ['A', 'A', 'B']})
    constraint = pd.DataFrame({'category': ['A', 'B', 'X'], 'target': [10, 20, 5]}) # Total 35

    synthesizer = IPFSynthesizer(seed, [constraint], [['category']], ['target'], tolerance=1e-3)
    with caplog.at_level(logging.WARNING):
        synthesizer.fit()

    assert "Categories present in target constraints but not in (weighted) seed data" in caplog.text
    assert "'category': 'X'" in caplog.text # Check specific warning content

    # The IPF will still converge for A and B, but total sum will not match target due to missing X
    weighted_seed = seed.copy()
    weighted_seed['weight'] = synthesizer.weights
    marginals = weighted_seed.groupby('category')['weight'].sum()

    assert np.isclose(marginals['A'], 10, rtol=0.01)
    assert np.isclose(marginals['B'], 20, rtol=0.01)
    assert np.isclose(synthesizer.weights.sum(), 30) # Should sum to A+B targets only


def test_fit_no_convergence(sample_seed_data, constraint_age_sex, caplog):
    # Use conflicting constraints or very few iterations to test non-convergence
    """
    Test that the IPFSynthesizer correctly identifies and logs non-convergence when constraints are conflicting or iteration limits are too low.
    
    Verifies that the `converged_` attribute is `False` and an appropriate warning is logged after fitting with incompatible constraints and a low iteration limit.
    """
    conflicting_constraint_region = pd.DataFrame({'region': ['N', 'S'], 'target_count': [10, 10]}) # Total 20 vs 150 for age/sex

    synthesizer = IPFSynthesizer(
        sample_seed_data,
        [constraint_age_sex, conflicting_constraint_region],
        [['age_group', 'sex'], ['region']],
        ['target_count', 'target_count'],
        max_iterations=2, tolerance=1e-6 # Force non-convergence
    )
    with caplog.at_level(logging.WARNING):
        synthesizer.fit()

    assert not synthesizer.converged_
    assert "IPF did not converge after 2 iterations" in caplog.text

# --- Tests for sample() ---

def test_sample_before_fit(sample_seed_data, constraint_age_sex):
    """
    Test that calling `sample()` before fitting the IPFSynthesizer raises a RuntimeError indicating the model is not fitted.
    """
    synthesizer = IPFSynthesizer(sample_seed_data, [constraint_age_sex], [['age_group', 'sex']], ['target_count'])
    with pytest.raises(RuntimeError, match="IPF model has not been fitted yet."):
        synthesizer.sample(100)

def test_sample_returns_correct_rows_and_columns(sample_seed_data, constraint_age_sex):
    """
    Test that the sample method returns a DataFrame with the requested number of rows and the same columns as the seed data after fitting.
    """
    synthesizer = IPFSynthesizer(sample_seed_data, [constraint_age_sex], [['age_group', 'sex']], ['target_count'])
    synthesizer.fit()

    num_samples = 150
    synthetic_df = synthesizer.sample(num_samples)

    assert len(synthetic_df) == num_samples
    assert list(synthetic_df.columns) == list(sample_seed_data.columns)

def test_sample_with_zero_weights(sample_seed_data):
    # Scenario where all weights become zero
    """
    Test that sampling with all zero weights returns an empty DataFrame with the correct columns.
    """
    constraint = pd.DataFrame({'age_group': ['18-34'], 'target': [0]}) # Target 0 for a group that exists
    synthesizer = IPFSynthesizer(sample_seed_data, [constraint], [['age_group']], ['target'])
    synthesizer.fit() # This should make weights for '18-34' zero, others might remain non-zero if not constrained

    # Force all weights to zero for this specific test case for sample()
    synthesizer.weights = pd.Series(np.zeros(len(sample_seed_data)), index=sample_seed_data.index)

    synthetic_df = synthesizer.sample(100)
    assert synthetic_df.empty
    assert list(synthetic_df.columns) == list(sample_seed_data.columns)
```
