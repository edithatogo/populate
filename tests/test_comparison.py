import pytest
import pandas as pd
import numpy as np
from typing import Dict, Any

from src.synthetic_population_generator.comparison import (
    get_numerical_metrics,
    get_categorical_metrics,
    compare_columns
)

# Helper to check if all expected keys are in the metrics dict and values are approximately equal for floats
def assert_metrics_equal(calculated: Dict[str, Any], expected: Dict[str, Any], rel_tol=1e-4):
    """
    Assert that two metric dictionaries have matching keys and values, allowing for approximate equality of floats and treating NaNs as equal.
    
    Parameters:
    	calculated (Dict[str, Any]): The dictionary of calculated metric values.
    	expected (Dict[str, Any]): The dictionary of expected metric values.
    	rel_tol (float, optional): Relative tolerance for comparing float values. Defaults to 1e-4.
    
    Raises:
    	AssertionError: If keys differ, or if any corresponding values do not match (with floats compared approximately and NaNs considered equal).
    """
    assert calculated.keys() == expected.keys(), \
        f"Keys mismatch. Got {calculated.keys()}, expected {expected.keys()}"
    for key, exp_val in expected.items():
        calc_val = calculated[key]
        if isinstance(exp_val, float) and not (np.isnan(exp_val) and np.isnan(calc_val)):
            assert np.isclose(calc_val, exp_val, rtol=rel_tol) or (np.isnan(calc_val) and np.isnan(exp_val)), \
                f"Float mismatch for {key}: Got {calc_val}, expected {exp_val}"
        elif isinstance(exp_val, float) and (np.isnan(exp_val) and np.isnan(calc_val)):
            assert True # Both are NaN, considered equal for test purposes
        else:
            assert calc_val == exp_val, f"Value mismatch for {key}: Got {calc_val}, expected {exp_val}"


class TestGetNumericalMetrics:
    def test_basic_numerical_series(self):
        """
        Tests that `get_numerical_metrics` correctly computes metrics for a basic numerical pandas Series without null values.
        """
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        expected = {
            "count": 5, "mean": 3.0, "std": 1.5811, "median": 3.0,
            "min": 1.0, "max": 5.0, "null_count": 0, "null_percentage": 0.0
        }
        assert_metrics_equal(get_numerical_metrics(s), expected)

    def test_numerical_series_with_nulls(self):
        """
        Test that `get_numerical_metrics` correctly computes metrics for a numerical Series containing null values.
        """
        s = pd.Series([1.0, 2.0, None, 4.0, 5.0, None]) # Total 6, 4 non-null
        expected = {
            "count": 4, "mean": 3.0, "std": 1.8257, "median": 3.0,
            "min": 1.0, "max": 5.0, "null_count": 2, "null_percentage": round((2/6)*100, 2)
        }
        assert_metrics_equal(get_numerical_metrics(s), expected)

    def test_all_nulls_numerical_series(self):
        """
        Test that `get_numerical_metrics` correctly handles a numerical Series containing only null values.
        
        Verifies that the count is zero, all statistical metrics are NaN, and null count and percentage are correctly reported as 3 and 100%.
        """
        s = pd.Series([None, None, None], dtype=float)
        expected = {
            "count": 0, "mean": np.nan, "std": np.nan, "median": np.nan,
            "min": np.nan, "max": np.nan, "null_count": 3, "null_percentage": 100.0
        }
        assert_metrics_equal(get_numerical_metrics(s), expected)

    def test_empty_numerical_series(self):
        """
        Test that get_numerical_metrics returns correct metrics for an empty numerical Series.
        
        Verifies that all statistical metrics are NaN, counts are zero, and null percentage is zero for an empty input.
        """
        s = pd.Series([], dtype=float)
        expected = {
            "count": 0, "mean": np.nan, "std": np.nan, "median": np.nan,
            "min": np.nan, "max": np.nan, "null_count": 0, "null_percentage": 0.0
        }
        assert_metrics_equal(get_numerical_metrics(s), expected)

    def test_non_numerical_series_returns_error(self):
        """
        Test that get_numerical_metrics returns an error when given a non-numerical pandas Series.
        """
        s = pd.Series(['a', 'b', 'c'])
        result = get_numerical_metrics(s)
        assert "error" in result
        assert "Expected numerical series" in result["error"]

    def test_single_value_numerical_series(self):
        """
        Tests that `get_numerical_metrics` correctly computes metrics for a numerical series containing a single value, expecting standard deviation to be NaN and all other statistics to match the single value.
        """
        s = pd.Series([42.0])
        expected = {
            "count": 1, "mean": 42.0, "std": np.nan, "median": 42.0, # Pandas std of single value is NaN
            "min": 42.0, "max": 42.0, "null_count": 0, "null_percentage": 0.0
        }
        assert_metrics_equal(get_numerical_metrics(s), expected)

class TestGetCategoricalMetrics:
    def test_basic_categorical_series(self):
        """
        Tests that `get_categorical_metrics` correctly computes metrics for a categorical series without null values, including unique count, mode, mode frequency, mode percentage, and null statistics.
        """
        s = pd.Series(['A', 'B', 'A', 'C', 'B', 'A'])
        expected = {
            "unique_count": 3, "mode": "A", "mode_frequency": 3,
            "mode_percentage": round((3/6)*100, 2), "null_count": 0, "null_percentage": 0.0
        }
        assert_metrics_equal(get_categorical_metrics(s), expected)

    def test_categorical_series_with_nulls(self):
        """
        Tests that `get_categorical_metrics` correctly computes metrics for a categorical series containing null values, including proper handling of mode ties and null percentages.
        """
        s = pd.Series(['A', 'B', None, 'C', 'B', None, 'A']) # Total 7, 5 non-null
        expected = {
            "unique_count": 3, "mode": "A", # 'A' and 'B' are tied, pandas mode() returns first
            "mode_frequency": 2,
            "mode_percentage": round((2/5)*100, 2), "null_count": 2, "null_percentage": round((2/7)*100, 2)
        }
        # Pandas mode can return multiple if tied, we take the first. Let's ensure our test reflects that.
        # If mode is 'B', also accept.
        calculated = get_categorical_metrics(s)
        if calculated["mode"] == "B": # If mode was B due to tie-breaking
            expected["mode"] = "B"
        assert_metrics_equal(calculated, expected)


    def test_all_nulls_categorical_series(self):
        """
        Test that get_categorical_metrics correctly handles a categorical series containing only null values.
        
        Verifies that the function returns zero unique count, "N/A" for mode, zero mode frequency, NaN mode percentage, and 100% null percentage.
        """
        s = pd.Series([None, None, None], dtype=object)
        expected = {
            "unique_count": 0, "mode": "N/A", "mode_frequency": 0,
            "mode_percentage": np.nan, "null_count": 3, "null_percentage": 100.0
        }
        assert_metrics_equal(get_categorical_metrics(s), expected)

    def test_empty_categorical_series(self):
        """
        Tests that `get_categorical_metrics` correctly handles an empty categorical pandas Series, returning zero counts, "N/A" for mode, and NaN for mode percentage.
        """
        s = pd.Series([], dtype=object)
        expected = {
            "unique_count": 0, "mode": "N/A", "mode_frequency": 0,
            "mode_percentage": np.nan, "null_count": 0, "null_percentage": 0.0
        }
        assert_metrics_equal(get_categorical_metrics(s), expected)

    def test_non_categorical_series_returns_error(self):
        """
        Test that get_categorical_metrics returns an error when given a non-categorical series.
        """
        s = pd.Series([1, 2, 3], dtype=int) # int is not object/category/string
        result = get_categorical_metrics(s)
        assert "error" in result
        assert "Expected categorical, object or string series" in result["error"]

    def test_all_unique_categorical(self):
        """
        Test that `get_categorical_metrics` correctly handles a categorical series where all values are unique, verifying unique count, mode frequency, mode percentage, null counts, and that any value may be selected as the mode.
        """
        s = pd.Series(['X', 'Y', 'Z'])
        expected = { # Mode can be any, let's check freq and pct
            "unique_count": 3, "mode": "X", # Or Y or Z
            "mode_frequency": 1, "mode_percentage": round((1/3)*100, 2),
            "null_count": 0, "null_percentage": 0.0
        }
        calculated = get_categorical_metrics(s)
        assert calculated["unique_count"] == expected["unique_count"]
        assert calculated["mode_frequency"] == expected["mode_frequency"]
        assert np.isclose(calculated["mode_percentage"], expected["mode_percentage"])
        assert calculated["null_count"] == expected["null_count"]
        assert calculated["null_percentage"] == expected["null_percentage"]
        assert calculated["mode"] in ['X', 'Y', 'Z']


class TestCompareColumns:
    @pytest.fixture
    def sample_dfs(self):
        """
        Return two sample pandas DataFrames with overlapping and distinct columns for testing column comparison functions.
        
        Returns:
            Tuple[pd.DataFrame, pd.DataFrame]: The first DataFrame contains columns 'ID', 'Age', 'City', 'Income', and 'OnlyIn1'; the second contains 'ID', 'Age', 'City', 'Income', and 'OnlyIn2'. The 'City' column in the first DataFrame is categorical.
        """
        df1 = pd.DataFrame({
            'ID': [1, 2, 3, 4, 5],
            'Age': [25, 30, 35, 28, 22],
            'City': ['NY', 'LA', 'NY', 'CH', 'LA'],
            'Income': [50000, 60000, 55000, 62000, 48000.0],
            'OnlyIn1': [True, False, True, True, False]
        })
        df1['City'] = df1['City'].astype('category')

        df2 = pd.DataFrame({
            'ID': [1, 2, 3, 6, 7],
            'Age': [26, 31, 35, 30, 23],
            'City': ['NY', 'SF', 'NY', 'CH', 'SF'],
            'Income': [52000.0, 65000, 55000, 60000, 50000],
            'OnlyIn2': [10, 20, 30, 40, 50]
        })
        return df1, df2

    def test_compare_numerical_columns(self, sample_dfs):
        """
        Tests that numerical columns are correctly compared between two dataframes, verifying type detection and accuracy of computed metrics for each dataframe.
        """
        df1, df2 = sample_dfs
        results = compare_columns(df1, df2, ['Age', 'Income'])

        assert 'Age' in results
        assert results['Age']['type'] == 'numerical'
        assert_metrics_equal(results['Age']['df1_metrics'], get_numerical_metrics(df1['Age']))
        assert_metrics_equal(results['Age']['df2_metrics'], get_numerical_metrics(df2['Age']))

        assert 'Income' in results
        assert results['Income']['type'] == 'numerical'
        assert_metrics_equal(results['Income']['df1_metrics'], get_numerical_metrics(df1['Income']))
        assert_metrics_equal(results['Income']['df2_metrics'], get_numerical_metrics(df2['Income']))


    def test_compare_categorical_columns(self, sample_dfs):
        """
        Tests that the `compare_columns` function correctly compares a categorical column between two dataframes.
        
        Verifies that the column is identified as categorical and that the computed metrics for each dataframe match those produced by `get_categorical_metrics`.
        """
        df1, df2 = sample_dfs
        results = compare_columns(df1, df2, ['City'])

        assert 'City' in results
        assert results['City']['type'] == 'categorical'
        assert_metrics_equal(results['City']['df1_metrics'], get_categorical_metrics(df1['City']))
        assert_metrics_equal(results['City']['df2_metrics'], get_categorical_metrics(df2['City']))

    def test_column_only_in_one_df(self, sample_dfs):
        """
        Test that columns present only in one of the two dataframes are correctly identified and handled by `compare_columns`.
        
        Verifies that the function marks such columns as 'only_in_df1' or 'only_in_df2', computes metrics for the existing column, and returns an appropriate error message for the missing column in the other dataframe.
        """
        df1, df2 = sample_dfs
        results = compare_columns(df1, df2, ['OnlyIn1', 'OnlyIn2'])

        assert 'OnlyIn1' in results
        assert results['OnlyIn1']['type'] == 'only_in_df1'
        # For 'OnlyIn1', df1_metrics should be categorical (boolean treated as object/cat by our func)
        assert_metrics_equal(results['OnlyIn1']['df1_metrics'], get_categorical_metrics(df1['OnlyIn1']))
        assert 'error' in results['OnlyIn1']['df2_metrics']
        assert results['OnlyIn1']['df2_metrics']['error'] == 'Column not found in df2'

        assert 'OnlyIn2' in results
        assert results['OnlyIn2']['type'] == 'only_in_df2'
        assert 'error' in results['OnlyIn2']['df1_metrics']
        assert results['OnlyIn2']['df1_metrics']['error'] == 'Column not found in df1'
        assert_metrics_equal(results['OnlyIn2']['df2_metrics'], get_numerical_metrics(df2['OnlyIn2']))


    def test_column_not_in_any_df(self, sample_dfs):
        """
        Tests that comparing a column not present in either DataFrame returns a 'not_found' type and appropriate error messages in the metrics for both DataFrames.
        """
        df1, df2 = sample_dfs
        results = compare_columns(df1, df2, ['MissingCol'])

        assert 'MissingCol' in results
        assert results['MissingCol']['type'] == 'not_found'
        assert 'error' in results['MissingCol']['df1_metrics']
        assert 'error' in results['MissingCol']['df2_metrics']

    def test_compare_mixed_type_columns(self):
        """
        Test that compare_columns correctly identifies and reports columns with differing data types between two DataFrames.
        
        Verifies that a column present in both DataFrames but with different types is classified as 'mixed_types' and that appropriate error messages are included in the metrics for each DataFrame.
        """
        df1 = pd.DataFrame({'Mixed': [1, 2, 3]})
        df2 = pd.DataFrame({'Mixed': ['A', 'B', 'C']})
        results = compare_columns(df1, df2, ['Mixed'])

        assert 'Mixed' in results
        assert results['Mixed']['type'] == 'mixed_types'
        assert 'error' in results['Mixed']['df1_metrics']
        assert 'Type: int64' in results['Mixed']['df1_metrics']['error'] # or int32 depending on system
        assert 'error' in results['Mixed']['df2_metrics']
        assert 'Type: object' in results['Mixed']['df2_metrics']['error']

    def test_compare_empty_columns_list(self, sample_dfs):
        """
        Test that comparing an empty list of columns between two dataframes returns an empty result.
        """
        df1, df2 = sample_dfs
        results = compare_columns(df1, df2, [])
        assert results == {}

    def test_compare_with_empty_dataframes(self):
        """
        Test that `compare_columns` correctly handles empty DataFrames by verifying type detection and metric extraction for an empty column.
        """
        df1 = pd.DataFrame({'A': []})
        df2 = pd.DataFrame({'A': []})
        results = compare_columns(df1, df2, ['A'])

        assert 'A' in results
        # Type detection might be tricky for empty series, pandas often defaults to 'object' or float64 if specified
        # Let's assume our functions handle empty series correctly returning NaN/0s
        # If dtype is object for empty, it'll be categorical
        if pd.api.types.is_numeric_dtype(df1['A']) and pd.api.types.is_numeric_dtype(df2['A']):
             assert results['A']['type'] == 'numerical'
             assert_metrics_equal(results['A']['df1_metrics'], get_numerical_metrics(df1['A']))
             assert_metrics_equal(results['A']['df2_metrics'], get_numerical_metrics(df2['A']))
        else: # Assuming object then
             assert results['A']['type'] == 'categorical'
             assert_metrics_equal(results['A']['df1_metrics'], get_categorical_metrics(df1['A']))
             assert_metrics_equal(results['A']['df2_metrics'], get_categorical_metrics(df2['A']))


    def test_compare_column_with_all_nulls(self):
        """
        Test that `compare_columns` correctly handles columns with all null values in both dataframes for numerical and categorical types.
        
        Verifies that the function identifies the correct type, computes metrics using the appropriate metric extraction functions, and accurately reports null counts for each dataframe.
        """
        df1 = pd.DataFrame({'AllNullNum': pd.Series([None, None], dtype=float), 'AllNullCat': pd.Series([None,None], dtype=object)})
        df2 = pd.DataFrame({'AllNullNum': pd.Series([None, None, None], dtype=float), 'AllNullCat': pd.Series([None,None,None], dtype=object)})
        results = compare_columns(df1, df2, ['AllNullNum', 'AllNullCat'])

        assert results['AllNullNum']['type'] == 'numerical'
        assert_metrics_equal(results['AllNullNum']['df1_metrics'], get_numerical_metrics(df1['AllNullNum']))
        assert_metrics_equal(results['AllNullNum']['df2_metrics'], get_numerical_metrics(df2['AllNullNum']))
        assert results['AllNullNum']['df1_metrics']['null_count'] == 2
        assert results['AllNullNum']['df2_metrics']['null_count'] == 3

        assert results['AllNullCat']['type'] == 'categorical'
        assert_metrics_equal(results['AllNullCat']['df1_metrics'], get_categorical_metrics(df1['AllNullCat']))
        assert_metrics_equal(results['AllNullCat']['df2_metrics'], get_categorical_metrics(df2['AllNullCat']))
        assert results['AllNullCat']['df1_metrics']['null_count'] == 2
        assert results['AllNullCat']['df2_metrics']['null_count'] == 3

```
