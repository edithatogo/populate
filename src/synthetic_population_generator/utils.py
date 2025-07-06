# Utility functions for the synthetic population generator project.
import logging
import sys

def setup_logging(log_level_str: str = "INFO", default_level=logging.INFO):
    """
    Sets up basic logging for the application.

    Args:
        log_level_str (str, optional): The desired logging level as a string (e.g., "DEBUG", "INFO", "WARNING").
                                       Defaults to "INFO". Case-insensitive.
        default_level (int, optional): The logging level to use if `log_level_str` is invalid.
                                       Defaults to `logging.INFO`.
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
    Placeholder for loading configuration from a file (e.g., YAML).
    Not implemented yet.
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
    Filters a Pandas DataFrame based on a dictionary of conditions.

    Args:
        df (pd.DataFrame): The DataFrame to filter.
        conditions (dict): A dictionary where keys are column names and values define the filter.
            Supported condition formats for values:
            - Exact match: "exact_value"  (e.g., {"country": "NZ"})
            - List of exact matches (OR logic): ["value1", "value2"] (e.g., {"region": ["Auckland", "Wellington"]})
            - Comparison: [operator_string, value] (e.g., {"age": [">", 18], "income": ["<=", 50000]})
              Supported operators: ">", "<", ">=", "<=", "==", "!=".

    Returns:
        pd.DataFrame: The filtered DataFrame.

    Raises:
        ValueError: If a column in conditions is not in the DataFrame or an invalid operator is used.
        TypeError: If a comparison is attempted on an unsuitable data type (though pandas might also raise this).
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

def combine_dataframes(dfs: list[pd.DataFrame], ignore_index: bool = True, sort: bool = False) -> pd.DataFrame:
    """
    Combines a list of Pandas DataFrames into a single DataFrame.

    Args:
        dfs (list[pd.DataFrame]): A list of DataFrames to concatenate.
        ignore_index (bool, optional): If True, do not use the index values along the
                                       concatenation axis. The resulting axis will be labeled
                                       0, ..., n - 1. Defaults to True.
        sort (bool, optional): Sort non-concatenation axis if it is not already aligned.
                               Defaults to False.

    Returns:
        pd.DataFrame: The combined DataFrame.

    Raises:
        ValueError: If the input list of DataFrames is empty.
        TypeError: If any element in the input list is not a Pandas DataFrame.
    """
    if not dfs:
        # raise ValueError("Input list of DataFrames cannot be empty.")
        logger.warning("Input list of DataFrames is empty. Returning an empty DataFrame.")
        return pd.DataFrame() # Return empty df if list is empty

    if not all(isinstance(df, pd.DataFrame) for df in dfs):
        raise TypeError("All elements in the input list must be Pandas DataFrames.")

    logger.info(f"Combining {len(dfs)} DataFrames.")
    combined_df = pd.concat(dfs, ignore_index=ignore_index, sort=sort)
    logger.info(f"Combined DataFrame created with shape: {combined_df.shape}")
    return combined_df
