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
    logger_utils = logging.getLogger(__name__) # Use a distinct logger name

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
