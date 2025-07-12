# Utility functions for the synthetic population generator project.
import logging
import sys

def setup_logging(log_level_str: str = "INFO", default_level=logging.INFO):
    """
    Configure the Python logging system with a specified log level.
    
    Removes existing handlers to prevent duplicate logs, interprets the log level string (case-insensitive), and falls back to a default level if the string is invalid. Sets up logging to output to standard output with a standard format.
    
    Parameters:
        log_level_str (str): Desired logging level as a string (e.g., "DEBUG", "INFO", "WARNING"). Case-insensitive.
        default_level (int): Logging level to use if `log_level_str` is invalid.
    """
    # Ensure existing handlers are removed to avoid duplicate logs if called multiple times,
    # especially relevant in interactive sessions or tests.
    # Get the root logger
    root_logger = logging.getLogger()
    if root_logger.hasHandlers():
        for handler in root_logger.handlers[:]: # Iterate over a copy
            root_logger.removeHandler(handler)
            handler.close() # Close handler to release resources, if any

    numeric_level = getattr(logging, log_level_str.upper(), None)
    if not isinstance(numeric_level, int):
        logging.warning(f"Invalid log level string: '{log_level_str}'. Using default level '{logging.getLevelName(default_level)}'.")
        numeric_level = default_level

    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )

def load_config(config_path="config.yaml"):
    """
    Load configuration from a YAML file, returning a default configuration if loading fails.
    
    Attempts to read and parse the specified YAML configuration file. If the file is missing, empty, or contains errors, a default configuration dictionary is returned instead.
    
    Parameters:
        config_path (str): Path to the YAML configuration file. Defaults to "config.yaml".
    
    Returns:
        dict: The loaded configuration dictionary, or a default configuration if loading fails.
    """
    # import yaml
    # try:
    #     with open(config_path, 'r') as f:
    #         config = yaml.safe_load(f)
    #     return config
    # except FileNotFoundError:
    #     logging.warning(f"Configuration file {config_path} not found.")
    #     return {}
    # except Exception as e:
    #     logging.error(f"Error loading configuration from {config_path}: {e}")
    #     return {}
    import yaml # Added import
    logger_utils = logging.getLogger(__name__)

    DEFAULT_CONFIG = {
        "statsnz_api": {
            "api_key": None
        },
        "logging": {
            "level": "INFO"
        }
    }

    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
            logger_utils.info(f"Successfully loaded configuration from {config_path}")
            # Simple merge for top-level keys, could be made more sophisticated
            # For nested defaults, a deep merge might be needed if only partial user config is provided.
            # For now, if file exists, it's expected to be complete or user accepts missing keys result in None.
            # A more robust approach would be to recursively update DEFAULT_CONFIG with loaded config.
            return config if config else DEFAULT_CONFIG # Return default if file is empty
    except FileNotFoundError:
        logger_utils.warning(f"Configuration file '{config_path}' not found. Using default configuration.")
        return DEFAULT_CONFIG
    except yaml.YAMLError as e:
        logger_utils.error(f"Error parsing YAML configuration file '{config_path}': {e}. Using default configuration.")
        return DEFAULT_CONFIG
    except Exception as e:
        logger_utils.error(f"An unexpected error occurred while loading configuration from '{config_path}': {e}. Using default configuration.")
        return DEFAULT_CONFIG

if __name__ == '__main__':
    # Example of using load_config and then setting up logging based on it.
    # This order is important: load config first, then set up logging.

    # Attempt to load configuration
    loaded_config = load_config() # Tries to load 'config.yaml' by default

    # Determine logging level from config, default to INFO if not found or invalid
    config_log_level_str = loaded_config.get("logging", {}).get("level", "INFO")

    # Setup logging with the determined level string
    setup_logging(log_level_str=config_log_level_str) # Pass the string directly

    # Now get a logger for this specific module for further logging
    main_logger = logging.getLogger(__name__) # Or use the same 'logger_utils'

    main_logger.info("Logging setup complete based on configuration.")
    main_logger.debug("This is a debug message (will only show if level is DEBUG).")
    main_logger.info(f"Loaded configuration: {loaded_config}")

    # Example of accessing a config value
    api_key_example = loaded_config.get("statsnz_api", {}).get("api_key")
    if api_key_example:
        main_logger.info(f"StatsNZ API Key found in config: {'*' * len(api_key_example[:-4]) + api_key_example[-4:]}") # Masked
    else:
        main_logger.info("StatsNZ API Key not found in config or is None.")


# Initialize logger for this module, distinct from logger_utils in load_config
logger = logging.getLogger(__name__)

def filter_dataframe(df, conditions: dict):
    """
    Filter a Pandas DataFrame according to specified column conditions.

    Each key in the `conditions` dictionary represents a column name, and its associated
    value defines the filter for that column. All conditions for different columns
    are applied using AND logic (i.e., a row must satisfy all specified column conditions
    to be included in the result).

    Supports:
    - Exact value matching: `{"column_name": "exact_value"}`
    - Inclusion in a list (OR logic for values within that column): `{"column_name": ["value1", "value2"]}`
    - Comparison operators: `{"column_name": [operator_string, value]}`
      Supported `operator_string`s: `">", "<", ">=", "<=", "==", "!="`.

    Example for range filtering on a column (e.g., 18 <= age <= 65):
    While this function doesn't directly parse a single "range" operator, you can achieve
    this by providing two separate conditions for the same column if your input `conditions`
    dictionary is built that way, or by applying the function sequentially if using it
    programmatically. The `populate filter-data` CLI command currently processes conditions
    as provided; for ranges, this often means two separate filter steps if not combined
    into a more complex (tool-specific) condition string format.
    If the `conditions` dict is `{"age_min": [">=", 18], "age_max": ["<=", 65]}` and you map these
    to the 'age' column appropriately before calling this function, or if the `conditions`
    dict was `{"age": [">=", 18], "another_condition_for_age": ["<=", 65]}` (which is unusual),
    this function would attempt to apply them. Simpler for programmatic use is two calls or
    pre-filtering one part of the range.

    The function returns a new DataFrame containing only rows that satisfy all provided conditions.
    
    Parameters:
        df (pd.DataFrame): The DataFrame to filter.
        conditions (dict): Dictionary mapping column names to filter criteria as described above.
    
    Returns:
        pd.DataFrame: The filtered DataFrame.
    
    Raises:
        ValueError: If a specified column does not exist or an invalid operator is used.
        TypeError: If input types are incorrect.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input 'df' must be a Pandas DataFrame.")
    if not isinstance(conditions, dict):
        raise TypeError("Input 'conditions' must be a dictionary.")

    if not conditions:
        logger.info("No filter conditions provided. Returning original DataFrame.")
        return df

    logger.info(f"Applying filter conditions: {conditions}")
    filtered_df = df.copy() # Work on a copy

    for column, condition_value in conditions.items():
        if column not in filtered_df.columns:
            raise ValueError(f"Column '{column}' not found in DataFrame columns: {filtered_df.columns.tolist()}")

        if isinstance(condition_value, list) and len(condition_value) == 2 and \
           isinstance(condition_value[0], str) and condition_value[0] in ['>', '<', '>=', '<=', '==', '!=']:
            # Comparison operator [operator, value]
            op_str, value = condition_value
            logger.debug(f"Applying comparison filter: {column} {op_str} {value}")
            if op_str == '>':
                filtered_df = filtered_df[filtered_df[column] > value]
            elif op_str == '<':
                filtered_df = filtered_df[filtered_df[column] < value]
            elif op_str == '>=':
                filtered_df = filtered_df[filtered_df[column] >= value]
            elif op_str == '<=':
                filtered_df = filtered_df[filtered_df[column] <= value]
            elif op_str == '==':
                filtered_df = filtered_df[filtered_df[column] == value]
            elif op_str == '!=':
                filtered_df = filtered_df[filtered_df[column] != value]
        elif isinstance(condition_value, list) and not (len(condition_value) == 2 and condition_value[0] in ['>', '<', '>=', '<=', '==', '!=']):
            # List of exact matches (OR logic using .isin())
            logger.debug(f"Applying list inclusion filter: {column} in {condition_value}")
            filtered_df = filtered_df[filtered_df[column].isin(condition_value)]
        else:
            # Exact match
            logger.debug(f"Applying exact match filter: {column} == {condition_value}")
            filtered_df = filtered_df[filtered_df[column] == condition_value]

        if filtered_df.empty:
            logger.warning(f"DataFrame became empty after applying filter on column '{column}'. Further filters will not change the result.")
            break # No point continuing if df is empty

    logger.info(f"Filtering complete. Original rows: {len(df)}, Filtered rows: {len(filtered_df)}")
    return filtered_df

def combine_dataframes(dfs: list[pd.DataFrame],
                       ignore_index: bool = True,
                       sort: bool = False,
                       source_column_name: str = None) -> pd.DataFrame:
    """
    Concatenates a list of Pandas DataFrames into a single DataFrame.
    Optionally adds a source identifier column.

    The function uses `pandas.concat`. If DataFrames have different columns, by default,
    `pandas.concat` will include all columns from all DataFrames, filling missing values
    with `NaN` (this is equivalent to an outer join on the columns).
    
    If the input list of DataFrames is empty, this function returns an empty DataFrame.
    It raises a TypeError if any element in the input list is not a Pandas DataFrame.
    
    Parameters:
        dfs (list[pd.DataFrame]): List of DataFrames to concatenate.
        ignore_index (bool): If True, the index of the resulting DataFrame will be reset to
                             0, 1, ..., n-1. Defaults to True.
        sort (bool): If True, sorts the columns of the resulting DataFrame if they are not already
                     aligned (i.e., if a union of columns is performed). Defaults to False,
                     which preserves the order of columns as they appear.
        source_column_name (str, optional): If provided, a new column with this name will be
                                            added to the output DataFrame. For each original DataFrame
                                            in the input list `dfs`, this column will be populated
                                            with the 0-based index of that DataFrame in the list.
                                            Defaults to None (no source column added).
    
    Returns:
        pd.DataFrame: The concatenated DataFrame, optionally with a source identifier column.
    """
                       Concatenates a list of Pandas DataFrames into a single DataFrame, with optional source identification.
                       
                       If `source_column_name` is provided, adds a new column to each DataFrame indicating its index in the input list before concatenation. Returns an empty DataFrame if the input list is empty. Raises a `TypeError` if any element in the list is not a DataFrame, and a `ValueError` if `source_column_name` is not a non-empty string when specified.
                       
                       Parameters:
                           dfs (list of pd.DataFrame): DataFrames to concatenate.
                           ignore_index (bool): If True, resets the index in the combined DataFrame. Defaults to True.
                           sort (bool): If True, sorts columns when combining DataFrames with different columns. Defaults to False.
                           source_column_name (str, optional): Name of a new column to indicate the source DataFrame index for each row.
                       
                       Returns:
                           pd.DataFrame: The concatenated DataFrame, optionally with a source identifier column.
                       """
    if not dfs:
        logger.warning("Input list of DataFrames is empty. Returning an empty DataFrame.")
        return pd.DataFrame()

    if not all(isinstance(df, pd.DataFrame) for df in dfs):
        raise TypeError("All elements in the input list must be Pandas DataFrames.")

    if source_column_name:
        if not isinstance(source_column_name, str) or not source_column_name:
            raise ValueError("source_column_name must be a non-empty string if provided.")

        dfs_to_concat = []
        for i, df_item in enumerate(dfs):
            df_copy = df_item.copy()
            if source_column_name in df_copy.columns:
                logger.warning(f"Source column '{source_column_name}' already exists in DataFrame at index {i}. It will be overwritten.")
            df_copy[source_column_name] = i
            dfs_to_concat.append(df_copy)
        logger.info(f"Adding source identifier column '{source_column_name}'.")
    else:
        dfs_to_concat = dfs # Use original list if no source column needed

    logger.info(f"Combining {len(dfs_to_concat)} DataFrames.")
    if not dfs_to_concat: # Should not happen if original dfs was not empty, but good check
        logger.warning("No DataFrames to combine after processing for source column. Returning an empty DataFrame.")
        return pd.DataFrame()

    combined_df = pd.concat(dfs_to_concat, ignore_index=ignore_index, sort=sort)
    logger.info(f"Combined DataFrame created with shape: {combined_df.shape}")
    return combined_df
