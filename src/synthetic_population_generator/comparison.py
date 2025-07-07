import pandas as pd
from typing import Dict, List, Any, Tuple

def get_numerical_metrics(series: pd.Series) -> Dict[str, Any]:
    """
    Compute summary statistics for a numerical pandas Series.
    
    Returns a dictionary containing count, mean, standard deviation, median, minimum, maximum, null count, and null percentage. If the input is not numerical, returns an error dictionary. If the Series is empty or contains only nulls, statistical values are set to NaN.
    """
    if not pd.api.types.is_numeric_dtype(series):
        return {"error": f"Expected numerical series, got {series.dtype}"}

    count = series.count() # Non-null count
    total_count = len(series)
    null_count = series.isnull().sum()
    null_percentage = (null_count / total_count) * 100 if total_count > 0 else 0

    if count == 0: # All nulls or empty
        return {
            "count": 0,
            "mean": float('nan'),
            "std": float('nan'),
            "median": float('nan'),
            "min": float('nan'),
            "max": float('nan'),
            "null_count": null_count,
            "null_percentage": round(null_percentage, 2)
        }

    metrics = {
        "count": int(count),
        "mean": round(series.mean(), 4),
        "std": round(series.std(), 4),
        "median": round(series.median(), 4),
        "min": round(series.min(), 4),
        "max": round(series.max(), 4),
        "null_count": int(null_count),
        "null_percentage": round(null_percentage, 2)
    }
    return metrics

def get_categorical_metrics(series: pd.Series) -> Dict[str, Any]:
    """
    Compute summary statistics for a categorical, object, or string pandas Series.
    
    Returns a dictionary containing the number of unique non-null values, the mode (most frequent value), the frequency and percentage of the mode, and null value counts and percentages. If the Series is empty or contains only nulls, returns zero counts and "N/A" for the mode. If the input is not categorical-like, returns an error dictionary.
    """
    # Also treat object dtype as categorical for this purpose
    if not (pd.api.types.is_categorical_dtype(series) or pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
        return {"error": f"Expected categorical, object or string series, got {series.dtype}"}

    count = series.count() # Non-null count
    total_count = len(series)
    null_count = series.isnull().sum()
    null_percentage = (null_count / total_count) * 100 if total_count > 0 else 0

    unique_count = series.nunique()

    if count == 0: # All nulls or empty
        return {
            "unique_count": 0,
            "mode": "N/A",
            "mode_frequency": 0,
            "mode_percentage": float('nan'),
            "null_count": null_count,
            "null_percentage": round(null_percentage, 2)
        }

    mode_series = series.mode()
    mode = mode_series.iloc[0] if not mode_series.empty else "N/A"

    mode_frequency = 0
    if mode != "N/A":
        mode_frequency = int(series[series == mode].count())

    mode_percentage = (mode_frequency / count) * 100 if count > 0 else float('nan')

    metrics = {
        "unique_count": int(unique_count),
        "mode": mode,
        "mode_frequency": mode_frequency,
        "mode_percentage": round(mode_percentage, 2) if not pd.isna(mode_percentage) else float('nan'),
        "null_count": int(null_count),
        "null_percentage": round(null_percentage, 2)
    }
    return metrics

def compare_columns(df1: pd.DataFrame, df2: pd.DataFrame, columns: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Compare specified columns between two DataFrames and return summary metrics for each.
    
    For each column in the input list, determines its presence and type in both DataFrames, computes appropriate summary statistics (numerical or categorical), and reports type mismatches or missing columns with structured error messages.
    
    Parameters:
        df1 (pd.DataFrame): The first DataFrame to compare.
        df2 (pd.DataFrame): The second DataFrame to compare.
        columns (List[str]): List of column names to compare.
    
    Returns:
        Dict[str, Dict[str, Any]]: A dictionary keyed by column name, where each value contains:
            - 'type': Indicates the comparison result ('numerical', 'categorical', 'mixed_types', 'only_in_df1', 'only_in_df2', or 'not_found').
            - 'df1_metrics': Summary metrics or error information for df1.
            - 'df2_metrics': Summary metrics or error information for df2.
    """
    results: Dict[str, Dict[str, Any]] = {}

    for col in columns:
        col_in_df1 = col in df1.columns
        col_in_df2 = col in df2.columns

        current_col_results: Dict[str, Any] = {
            'df1_metrics': {"status": "N/A"},
            'df2_metrics': {"status": "N/A"}
        }

        if col_in_df1 and col_in_df2:
            s1 = df1[col]
            s2 = df2[col]

            is_s1_numeric = pd.api.types.is_numeric_dtype(s1)
            is_s2_numeric = pd.api.types.is_numeric_dtype(s2)
            is_s1_categorical_like = pd.api.types.is_categorical_dtype(s1) or pd.api.types.is_object_dtype(s1) or pd.api.types.is_string_dtype(s1)
            is_s2_categorical_like = pd.api.types.is_categorical_dtype(s2) or pd.api.types.is_object_dtype(s2) or pd.api.types.is_string_dtype(s2)

            if is_s1_numeric and is_s2_numeric:
                current_col_results['type'] = 'numerical'
                current_col_results['df1_metrics'] = get_numerical_metrics(s1)
                current_col_results['df2_metrics'] = get_numerical_metrics(s2)
            elif is_s1_categorical_like and is_s2_categorical_like:
                current_col_results['type'] = 'categorical'
                current_col_results['df1_metrics'] = get_categorical_metrics(s1)
                current_col_results['df2_metrics'] = get_categorical_metrics(s2)
            else: # Mixed or other unsupported types
                current_col_results['type'] = 'mixed_types'
                current_col_results['df1_metrics'] = {'error': f"Type: {s1.dtype}"}
                current_col_results['df2_metrics'] = {'error': f"Type: {s2.dtype}"}

        elif col_in_df1:
            s1 = df1[col]
            current_col_results['type'] = 'only_in_df1'
            if pd.api.types.is_numeric_dtype(s1):
                current_col_results['df1_metrics'] = get_numerical_metrics(s1)
                current_col_results['df2_metrics'] = {'error': 'Column not found in df2'}
            elif pd.api.types.is_categorical_dtype(s1) or pd.api.types.is_object_dtype(s1) or pd.api.types.is_string_dtype(s1):
                current_col_results['df1_metrics'] = get_categorical_metrics(s1)
                current_col_results['df2_metrics'] = {'error': 'Column not found in df2'}
            else:
                current_col_results['df1_metrics'] = {'error': f"Unsupported type: {s1.dtype}"}
                current_col_results['df2_metrics'] = {'error': 'Column not found in df2'}

        elif col_in_df2:
            s2 = df2[col]
            current_col_results['type'] = 'only_in_df2'
            if pd.api.types.is_numeric_dtype(s2):
                current_col_results['df2_metrics'] = get_numerical_metrics(s2)
                current_col_results['df1_metrics'] = {'error': 'Column not found in df1'}
            elif pd.api.types.is_categorical_dtype(s2) or pd.api.types.is_object_dtype(s2) or pd.api.types.is_string_dtype(s2):
                current_col_results['df2_metrics'] = get_categorical_metrics(s2)
                current_col_results['df1_metrics'] = {'error': 'Column not found in df1'}
            else:
                current_col_results['df2_metrics'] = {'error': f"Unsupported type: {s2.dtype}"}
                current_col_results['df1_metrics'] = {'error': 'Column not found in df1'}

        else: # Not in either df
            current_col_results['type'] = 'not_found'
            current_col_results['df1_metrics'] = {'error': 'Column not found in df1'}
            current_col_results['df2_metrics'] = {'error': 'Column not found in df2'}

        results[col] = current_col_results

    return results

if __name__ == '__main__':
    # Example Usage
    data1 = {
        'Age': [25, 30, 35, 25, None, 40],
        'City': ['A', 'B', 'A', 'C', 'B', None],
        'Income': [50000, 60000, 50000, 75000, 60000, 80000.55555],
        'OnlyIn1': [1,2,3,4,5,6]
    }
    df1 = pd.DataFrame(data1)
    df1['City'] = df1['City'].astype('category')


    data2 = {
        'Age': [26, 31, 35, 25, 28, 42, 30],
        'City': ['A', 'B', 'A', 'D', 'B', 'A', 'A'],
        'Income': [52000, 61000, 50500, 78000, 62000, 85000, 50000.333],
        'OnlyIn2': ['x','y','z','x','y','z','a']
    }
    df2 = pd.DataFrame(data2)

    cols_to_compare = ['Age', 'City', 'Income', 'OnlyIn1', 'OnlyIn2', 'NotInAny']

    comparison_results = compare_columns(df1, df2, cols_to_compare)

    import json
    print(json.dumps(comparison_results, indent=2, default=str)) # Using default=str for NaNs etc.

    print("\n--- Individual Metric Functions ---")
    print("\nDF1 Age (Numerical):")
    print(json.dumps(get_numerical_metrics(df1['Age']), indent=2))

    print("\nDF1 City (Categorical):")
    print(json.dumps(get_categorical_metrics(df1['City']), indent=2))

    # Example of all nulls
    all_null_num = pd.Series([None, None, None], dtype=float)
    print("\nAll Null Numerical:")
    print(json.dumps(get_numerical_metrics(all_null_num), indent=2))

    all_null_cat = pd.Series([None, None, None], dtype=object)
    print("\nAll Null Categorical:")
    print(json.dumps(get_categorical_metrics(all_null_cat), indent=2))

    empty_num = pd.Series([], dtype=float)
    print("\nEmpty Numerical:")
    print(json.dumps(get_numerical_metrics(empty_num), indent=2))

    empty_cat = pd.Series([], dtype=object)
    print("\nEmpty Categorical:")
    print(json.dumps(get_categorical_metrics(empty_cat), indent=2))

    # Example of non-numeric/non-categorical type (e.g. datetime, not handled by these)
    # date_series = pd.to_datetime(pd.Series(["2023-01-01", "2023-01-02"]))
    # print("\nDate Series (Numerical check):")
    # print(json.dumps(get_numerical_metrics(date_series), indent=2)) # Should error
    # print("\nDate Series (Categorical check):")
    # print(json.dumps(get_categorical_metrics(date_series), indent=2)) # Should error

    # Example of mixed types for compare_columns
    df_mixed1 = pd.DataFrame({'MixedCol': [1, 'a', 2.0]})
    df_mixed2 = pd.DataFrame({'MixedCol': [True, 3, 'b']})
    print("\nMixed Column Comparison:")
    print(json.dumps(compare_columns(df_mixed1, df_mixed2, ['MixedCol']), indent=2, default=str))

    df_num_cat_mix1 = pd.DataFrame({'MixNumCat': [1,2,3]})
    df_num_cat_mix2 = pd.DataFrame({'MixNumCat': ['a','b','c']})
    print("\nNumeric vs Categorical Column Comparison:")
    print(json.dumps(compare_columns(df_num_cat_mix1, df_num_cat_mix2, ['MixNumCat']), indent=2, default=str))
```

**Summary of Implementation:**

*   Created `src/synthetic_population_generator/comparison.py`.
*   **`get_numerical_metrics(series)`:**
    *   Calculates: count (non-null), mean, std, median, min, max, null_count, null_percentage.
    *   Rounds floats to 4 decimal places. Null percentage to 2.
    *   Handles all-null or empty series by returning NaN for relevant stats and correct null counts.
    *   Returns an error dict if input series is not numerical.
*   **`get_categorical_metrics(series)`:**
    *   Calculates: unique_count, mode, mode_frequency, mode_percentage, null_count, null_percentage.
    *   Mode percentage rounded to 2 decimal places.
    *   Handles cases where mode might not be unique (pandas `mode()` returns a Series, so `iloc[0]` is used).
    *   Handles all-null or empty series.
    *   Returns an error dict if input series is not categorical, object, or string type.
*   **`compare_columns(df1, df2, columns)`:**
    *   Iterates through the provided list of `columns`.
    *   For each column:
        *   Checks existence in `df1` and `df2`.
        *   Determines column type (numerical, categorical, or mixed/unknown if types in `df1` and `df2` for the same column are incompatible for a single metric type).
        *   Calls `get_numerical_metrics` or `get_categorical_metrics` accordingly for each DataFrame's series.
        *   Stores results in the designed nested dictionary structure, including 'type', 'df1_metrics', and 'df2_metrics'.
        *   Handles cases where a column is only in one DataFrame or not found in either.
        *   If types are mixed between dataframes for the same column (e.g., numeric in df1, string in df2), it reports this as 'mixed_types' and includes raw dtype info in the 'error' field of metrics.
*   Included an `if __name__ == '__main__':` block for basic demonstration and testing of the functions with various scenarios (numerical, categorical, missing columns, all nulls, empty series, mixed types).

This provides the core logic for calculating and structuring the comparison metrics. The next step will be to write comprehensive unit tests.
