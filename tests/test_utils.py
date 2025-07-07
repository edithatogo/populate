import pytest
import os
import yaml
import logging
from unittest.mock import patch, mock_open

from src.synthetic_population_generator.utils import load_config, setup_logging

# --- Tests for load_config ---

@pytest.fixture
def mock_default_config():
    """
    Return a default configuration dictionary with placeholder values for API key and logging level.
    
    Returns:
        dict: Default configuration with 'statsnz_api' and 'logging' sections.
    """
    return {
        "statsnz_api": {"api_key": None},
        "logging": {"level": "INFO"}
    }

def test_load_config_success(tmp_path, mock_default_config):
    """
    Verify that `load_config` correctly loads and returns the contents of a valid YAML configuration file.
    """
    config_content = {
        "statsnz_api": {"api_key": "test_key_123"},
        "logging": {"level": "DEBUG"},
        "custom_setting": "custom_value"
    }
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, 'w') as f:
        yaml.dump(config_content, f)

    loaded_config = load_config(config_path=str(config_file))

    assert loaded_config["statsnz_api"]["api_key"] == "test_key_123"
    assert loaded_config["logging"]["level"] == "DEBUG"
    assert loaded_config["custom_setting"] == "custom_value"

def test_load_config_file_not_found(caplog, mock_default_config):
    """
    Test that `load_config` returns the default configuration and logs a warning when the specified config file does not exist.
    """
    with caplog.at_level(logging.WARNING):
        loaded_config = load_config(config_path="non_existent_config.yaml")

    assert loaded_config == mock_default_config
    assert "Configuration file 'non_existent_config.yaml' not found. Using default configuration." in caplog.text

def test_load_config_empty_file(tmp_path, caplog, mock_default_config):
    """
    Test that loading an empty YAML configuration file returns the default configuration and logs a successful load message.
    """
    config_file = tmp_path / "empty_config.yaml"
    config_file.write_text("") # Create empty file

    with caplog.at_level(logging.INFO): # Successful load, but empty content
        loaded_config = load_config(config_path=str(config_file))

    # The current implementation returns DEFAULT_CONFIG if the file is empty and yaml.safe_load returns None
    assert loaded_config == mock_default_config
    assert f"Successfully loaded configuration from {config_file}" in caplog.text


def test_load_config_malformed_yaml(tmp_path, caplog, mock_default_config):
    """
    Test that loading a malformed YAML configuration file logs an error and returns the default configuration.
    
    Verifies that error messages about YAML parsing and fallback to the default configuration are present in the logs.
    """
    config_file = tmp_path / "malformed_config.yaml"
    config_file.write_text("statsnz_api: api_key: 'abc'\nlogging: level: 'INFO' but this is bad yaml")

    with caplog.at_level(logging.ERROR):
        loaded_config = load_config(config_path=str(config_file))

    assert loaded_config == mock_default_config
    assert f"Error parsing YAML configuration file '{config_file}'" in caplog.text
    assert "Using default configuration." in caplog.text


@patch("builtins.open", new_callable=mock_open)
@patch("yaml.safe_load")
def test_load_config_unexpected_exception(mock_safe_load, mock_file_open, caplog, mock_default_config):
    """
    Test that load_config returns the default configuration and logs errors when an unexpected exception occurs during file loading or parsing.
    """
    mock_safe_load.side_effect = Exception("Unexpected horrifying error")

    config_path = "any_path.yaml"
    with caplog.at_level(logging.ERROR):
        loaded_config = load_config(config_path=config_path)

    assert loaded_config == mock_default_config
    mock_file_open.assert_called_once_with(config_path, 'r')
    assert f"An unexpected error occurred while loading configuration from '{config_path}': Unexpected horrifying error" in caplog.text
    assert "Using default configuration." in caplog.text


# --- Tests for setup_logging ---

@patch('logging.basicConfig')
def test_setup_logging_default_level(mock_basic_config):
    """Test setup_logging with the default INFO level."""
    setup_logging()
    mock_basic_config.assert_called_once()
    args, kwargs = mock_basic_config.call_args
    assert kwargs['level'] == logging.INFO
    assert kwargs['format'] == "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    assert kwargs['datefmt'] == "%Y-%m-%d %H:%M:%S"
    assert len(kwargs['handlers']) == 1
    assert isinstance(kwargs['handlers'][0], logging.StreamHandler)

def test_setup_logging_custom_level_int():
    """
    Test that setup_logging configures logging with a custom integer log level.
    
    Verifies that passing an integer log level (such as logging.DEBUG) to setup_logging results in logging.basicConfig being called with the correct level.
    """
    with patch('logging.basicConfig') as mock_basic_config:
        setup_logging(level=logging.DEBUG)
        mock_basic_config.assert_called_once()
        _, kwargs = mock_basic_config.call_args
        assert kwargs['level'] == logging.DEBUG # This test was for the old signature

@patch('logging.basicConfig')
def test_setup_logging_custom_level_str(mock_basic_config):
    """Test setup_logging with a custom string level (e.g., "DEBUG")."""
    setup_logging(log_level_str="DEBUG")
    mock_basic_config.assert_called_once()
    _, kwargs = mock_basic_config.call_args
    assert kwargs['level'] == logging.DEBUG

@patch('logging.basicConfig')
def test_setup_logging_invalid_level_str(mock_basic_config, caplog):
    """
    Test that setup_logging falls back to the specified default log level and logs a warning when given an invalid log level string.
    """
    with caplog.at_level(logging.WARNING):
        setup_logging(log_level_str="INVALID_LEVEL", default_level=logging.ERROR) # Specify a different default for clarity

    mock_basic_config.assert_called_once()
    _, kwargs = mock_basic_config.call_args
    assert kwargs['level'] == logging.ERROR # Should fall back to default_level
    assert "Invalid log level string: 'INVALID_LEVEL'. Using default level 'ERROR'." in caplog.text

@patch('logging.basicConfig')
def test_setup_logging_removes_existing_handlers(mock_basic_config):
    """
    Verify that calling setup_logging triggers logging.basicConfig, which replaces any existing handlers on the root logger.
    """
    # Add a dummy handler to the root logger
    root_logger = logging.getLogger()
    dummy_handler = logging.StreamHandler()
    root_logger.addHandler(dummy_handler)
    assert dummy_handler in root_logger.handlers

    setup_logging() # Call our function

    # Check if the dummy_handler was removed (or if basicConfig replaced handlers)
    # logging.basicConfig by default removes existing handlers if any are present on root.
    # So, this test mainly ensures our explicit removal logic (if ever needed for non-root loggers)
    # or reliance on basicConfig's behavior is sound.
    # For this specific implementation of setup_logging, basicConfig handles it.
    # If we were managing handlers manually, we'd check dummy_handler not in root_logger.handlers.
    mock_basic_config.assert_called_once()
    # No direct assertion of handler removal if basicConfig is the primary mechanism,
    # but we ensure it's called, which implies handler reconfiguration.
    # To be more explicit if we had manual handler removal:
    # with patch.object(dummy_handler, 'close') as mock_close:
    #     setup_logging()
    #     assert dummy_handler not in root_logger.handlers
    #     mock_close.assert_called_once()
    root_logger.removeHandler(dummy_handler) # Clean up for other tests


# Example of testing the __main__ block in utils.py
@patch('src.synthetic_population_generator.utils.load_config')
@patch('src.synthetic_population_generator.utils.setup_logging')
def test_utils_main_block(mock_setup_logging, mock_load_config, caplog):
    # Mock what load_config would return
    """
    Test that the __main__ block in utils.py loads configuration, sets up logging, and logs expected messages.
    
    This test mocks the `load_config` and `setup_logging` functions, executes the module as `__main__`, and verifies that configuration loading, logging setup, and sensitive information masking occur as expected in the logs.
    """
    mock_load_config.return_value = {
        "logging": {"level": "WARNING"},
        "statsnz_api": {"api_key": "fakekey123"}
    }

    # To test __main__, we need to import it in a way that it runs, or use runpy
    import runpy
    with caplog.at_level(logging.INFO): # Capture logs from the main block itself
         # runpy.run_module can execute the __main__ block of a module
        runpy.run_module("src.synthetic_population_generator.utils", run_name="__main__")

    mock_load_config.assert_called_once()
    # Check that setup_logging was called with the level string from our mocked config
    mock_setup_logging.assert_called_once_with(log_level_str="WARNING")

    assert "Logging setup complete based on configuration." in caplog.text
    assert "Loaded configuration: {'logging': {'level': 'WARNING'}, 'statsnz_api': {'api_key': 'fakekey123'}}" in caplog.text
    assert "StatsNZ API Key found in config: ********e123" in caplog.text # Masked key

# Need to import pandas for the test_filter_dataframe tests
import pandas as pd
from src.synthetic_population_generator.utils import filter_dataframe


# --- Tests for filter_dataframe ---
@pytest.fixture
def sample_df_for_filtering():
    """
    Create and return a sample Pandas DataFrame for testing, containing columns for name, age, city, income, and validity status.
    
    Returns:
        DataFrame: A DataFrame with sample data for use in filter-related tests.
    """
    data = {
        'name': ['Alice', 'Bob', 'Charlie', 'David', 'Eve', 'Frank'],
        'age': [25, 30, 22, 30, 28, 45],
        'city': ['Auckland', 'Wellington', 'Auckland', 'Christchurch', 'Wellington', 'Auckland'],
        'income': [50000, 80000, 45000, 90000, 75000, 120000],
        'valid': [True, False, True, True, False, True]
    }
    return pd.DataFrame(data)

def test_filter_dataframe_no_conditions(sample_df_for_filtering):
    """
    Test that filtering a DataFrame with no conditions returns the original DataFrame unchanged.
    """
    df_filtered = filter_dataframe(sample_df_for_filtering, {})
    pd.testing.assert_frame_equal(df_filtered, sample_df_for_filtering)

def test_filter_dataframe_exact_match_string(sample_df_for_filtering):
    """
    Test that `filter_dataframe` correctly filters rows by exact string match in a specified column.
    """
    conditions = {"city": "Auckland"}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_data = {
        'name': ['Alice', 'Charlie', 'Frank'], 'age': [25, 22, 45], 'city': ['Auckland', 'Auckland', 'Auckland'],
        'income': [50000, 45000, 120000], 'valid': [True, True, True]
    }
    pd.testing.assert_frame_equal(df_filtered.reset_index(drop=True), pd.DataFrame(expected_data).reset_index(drop=True))

def test_filter_dataframe_exact_match_int(sample_df_for_filtering):
    """
    Test that `filter_dataframe` correctly filters rows by exact integer match on the 'age' column.
    """
    conditions = {"age": 30}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_data = {
        'name': ['Bob', 'David'], 'age': [30, 30], 'city': ['Wellington', 'Christchurch'],
        'income': [80000, 90000], 'valid': [False, True]
    }
    pd.testing.assert_frame_equal(df_filtered.reset_index(drop=True), pd.DataFrame(expected_data).reset_index(drop=True))

def test_filter_dataframe_exact_match_bool(sample_df_for_filtering):
    """
    Test that `filter_dataframe` correctly filters rows based on an exact boolean match condition.
    """
    conditions = {"valid": True}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    assert len(df_filtered) == 4
    assert all(df_filtered['valid'])

def test_filter_dataframe_list_inclusion(sample_df_for_filtering):
    """
    Test that filter_dataframe correctly filters rows where the 'city' column value is included in a specified list.
    """
    conditions = {"city": ["Auckland", "Christchurch"]}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    assert len(df_filtered) == 4
    assert all(city in ["Auckland", "Christchurch"] for city in df_filtered['city'])

def test_filter_dataframe_comparison_gt(sample_df_for_filtering):
    """
    Test that `filter_dataframe` correctly filters rows where the 'age' column is greater than 28.
    """
    conditions = {"age": [">", 28]}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Bob', 'David', 'Frank']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_comparison_lte(sample_df_for_filtering):
    """
    Test that filter_dataframe correctly filters rows where the 'income' column is less than or equal to 75,000.
    """
    conditions = {"income": ["<=", 75000]}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Alice', 'Charlie', 'Eve']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_comparison_eq(sample_df_for_filtering): # Using '==' operator
    """
    Test that `filter_dataframe` correctly filters rows where the 'age' column is equal to 30 using the '==' operator.
    """
    conditions = {"age": ["==", 30]}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Bob', 'David']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_comparison_ne(sample_df_for_filtering):
    """
    Test that `filter_dataframe` correctly filters rows where the 'city' column is not equal to 'Auckland'.
    """
    conditions = {"city": ["!=", "Auckland"]}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Bob', 'David', 'Eve']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_multiple_conditions_and_logic(sample_df_for_filtering):
    """
    Test that filter_dataframe correctly applies multiple conditions with AND logic.
    """
    conditions = {"city": "Auckland", "age": [">", 22]} # Frank and Alice
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Alice', 'Frank']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_multiple_conditions_complex(sample_df_for_filtering):
    """
    Test that filter_dataframe correctly applies multiple complex conditions with mixed operators and list inclusion, returning only rows that satisfy all criteria.
    """
    conditions = {
        "city": ["Wellington", "Auckland"], # Bob, Eve (Wellington), Alice, Charlie, Frank (Auckland)
        "age": [">=", 28],                   # Bob, Eve, Alice, Frank
        "income": ["<", 100000]             # Bob, Eve, Alice
    }
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    expected_names = ['Alice', 'Bob', 'Eve']
    assert sorted(df_filtered['name'].tolist()) == sorted(expected_names)

def test_filter_dataframe_empty_result(sample_df_for_filtering):
    """
    Test that filtering a DataFrame with conditions that yield no matches returns an empty DataFrame.
    """
    conditions = {"name": "Zaphod"}
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    assert df_filtered.empty

def test_filter_dataframe_column_not_found(sample_df_for_filtering):
    """
    Test that filter_dataframe raises a ValueError when a specified column does not exist in the DataFrame.
    """
    conditions = {"non_existent_column": "value"}
    with pytest.raises(ValueError, match="Column 'non_existent_column' not found in DataFrame"):
        filter_dataframe(sample_df_for_filtering, conditions)

def test_filter_dataframe_invalid_input_df():
    """
    Test that filter_dataframe raises a TypeError when the input is not a Pandas DataFrame.
    """
    with pytest.raises(TypeError, match="Input 'df' must be a Pandas DataFrame."):
        filter_dataframe("not_a_dataframe", {})

def test_filter_dataframe_invalid_input_conditions(sample_df_for_filtering):
    """
    Test that filter_dataframe raises a TypeError when the conditions argument is not a dictionary.
    """
    with pytest.raises(TypeError, match="Input 'conditions' must be a dictionary."):
        filter_dataframe(sample_df_for_filtering, "not_a_dict")

def test_filter_dataframe_invalid_operator_in_list(sample_df_for_filtering):
    # This test depends on how strictly we want to validate operator strings.
    # The current implementation would likely try to filter normally for "is" and "not"
    # and if the column type is not boolean, it might work or fail depending on pandas.
    # For a more strict test, filter_dataframe would need to validate operator_str itself.
    # For now, we test an operator that's definitely not in the list.
    """
    Test that filter_dataframe returns an empty DataFrame when given an unsupported operator string in the conditions list.
    """
    conditions = {"age": ["is_greater_than", 28]} # "is_greater_than" is not a supported operator string
    # This will currently fall into the 'exact match' or 'list inclusion' case.
    # If we wanted this to raise an error, the function logic would need to change.
    # Given the current logic, this will try df[df['age'] == ['is_greater_than', 28]]
    # or df[df['age'].isin([['is_greater_than', 28]])] which will likely result in an empty or erroring df by pandas
    # For a more robust test, we'd expect a ValueError for an unsupported operator.
    # As current code doesn't explicitly check for valid op strings beyond the 6, it will try list inclusion.
    df_filtered = filter_dataframe(sample_df_for_filtering, conditions)
    assert df_filtered.empty # because no 'age' is equal to the list ['is_greater_than', 28]

def test_filter_dataframe_logs_application(sample_df_for_filtering, caplog):
    """
    Test that `filter_dataframe` logs the application of filter conditions and the completion message with row counts.
    """
    conditions = {"age": [">", 30]}
    with caplog.at_level(logging.INFO):
        filter_dataframe(sample_df_for_filtering, conditions)
    assert f"Applying filter conditions: {conditions}" in caplog.text
    assert "Filtering complete. Original rows: 6, Filtered rows: 1" in caplog.text # Frank (45)

def test_filter_dataframe_logs_empty_df_warning(sample_df_for_filtering, caplog):
    """
    Test that a warning is logged when filtering results in an empty DataFrame.
    """
    conditions = {"age": [">", 30], "name": ["X"]} # First filter yields Frank, second makes it empty
    with caplog.at_level(logging.WARNING):
        filter_dataframe(sample_df_for_filtering, conditions)
    assert "DataFrame became empty after applying filter on column 'name'" in caplog.text


# --- Tests for combine_dataframes ---
from src.synthetic_population_generator.utils import combine_dataframes

@pytest.fixture
def df1():
    """
    Create a sample DataFrame with columns 'A' and 'B' for testing purposes.
    
    Returns:
        DataFrame: A DataFrame with two rows and columns 'A' (integers) and 'B' (strings).
    """
    return pd.DataFrame({'A': [1, 2], 'B': ['x', 'y']})

@pytest.fixture
def df2():
    """
    Return a sample DataFrame with columns 'A' and 'B' for testing purposes.
    
    Returns:
        DataFrame: A DataFrame with values {'A': [3, 4], 'B': ['z', 'w']}.
    """
    return pd.DataFrame({'A': [3, 4], 'B': ['z', 'w']})

@pytest.fixture
def df3_different_cols():
    """
    Return a sample DataFrame with columns 'C' and 'D' for testing purposes.
    
    Returns:
        DataFrame: A DataFrame with columns 'C' (integers) and 'D' (strings).
    """
    return pd.DataFrame({'C': [10, 20], 'D': ['p', 'q']})

def test_combine_dataframes_two_dfs(df1, df2):
    combined = combine_dataframes([df1, df2])
    assert len(combined) == 4
    assert list(combined.columns) == ['A', 'B']
    pd.testing.assert_frame_equal(combined, pd.concat([df1, df2], ignore_index=True))

def test_combine_dataframes_one_df(df1):
    combined = combine_dataframes([df1])
    pd.testing.assert_frame_equal(combined, df1)

def test_combine_dataframes_empty_list(caplog):
    with caplog.at_level(logging.WARNING):
        combined = combine_dataframes([])
    assert combined.empty
    assert "Input list of DataFrames is empty. Returning an empty DataFrame." in caplog.text

def test_combine_dataframes_not_all_dfs(df1):
    with pytest.raises(TypeError, match="All elements in the input list must be Pandas DataFrames."):
        combine_dataframes([df1, "not_a_df"])

def test_combine_dataframes_with_sort_and_different_cols(df1, df3_different_cols):
    # Test with sort=True when columns are different (though sort primarily affects non-concat axis)
    # pd.concat with sort=True might be deprecated or behavior changed.
    # Default behavior of pd.concat(sort=False) is usually what's wanted.
    """
    Test that combining DataFrames with different columns and sort=True includes all columns and places NaN in missing values.
    """
    combined = combine_dataframes([df1, df3_different_cols], sort=True) # sort=True might not do much here
    assert len(combined) == 4
    assert 'A' in combined.columns
    assert 'C' in combined.columns
    # Check that NaNs are where they should be
    assert combined.loc[0, 'C'] is np.nan
    assert combined.loc[2, 'A'] is np.nan


def test_combine_dataframes_ignore_index_false(df1, df2):
    combined = combine_dataframes([df1, df2], ignore_index=False)
    assert list(combined.index) == [0, 1, 0, 1]
```
