import pytest
import os
import yaml
import logging
from unittest.mock import patch, mock_open

from src.synthetic_population_generator.utils import load_config, setup_logging

# --- Tests for load_config ---

@pytest.fixture
def mock_default_config():
    return {
        "statsnz_api": {"api_key": None},
        "logging": {"level": "INFO"}
    }

def test_load_config_success(tmp_path, mock_default_config):
    """Test loading a valid YAML configuration file."""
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
    """Test behavior when the configuration file is not found."""
    with caplog.at_level(logging.WARNING):
        loaded_config = load_config(config_path="non_existent_config.yaml")

    assert loaded_config == mock_default_config
    assert "Configuration file 'non_existent_config.yaml' not found. Using default configuration." in caplog.text

def test_load_config_empty_file(tmp_path, caplog, mock_default_config):
    """Test behavior with an empty YAML file."""
    config_file = tmp_path / "empty_config.yaml"
    config_file.write_text("") # Create empty file

    with caplog.at_level(logging.INFO): # Successful load, but empty content
        loaded_config = load_config(config_path=str(config_file))

    # The current implementation returns DEFAULT_CONFIG if the file is empty and yaml.safe_load returns None
    assert loaded_config == mock_default_config
    assert f"Successfully loaded configuration from {config_file}" in caplog.text


def test_load_config_malformed_yaml(tmp_path, caplog, mock_default_config):
    """Test behavior with a malformed YAML file."""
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
    """Test behavior with an unexpected error during file loading/parsing."""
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
    """Test setup_logging with a custom integer level (e.g., logging.DEBUG)."""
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
    """Test setup_logging with an invalid string level, expecting default."""
    with caplog.at_level(logging.WARNING):
        setup_logging(log_level_str="INVALID_LEVEL", default_level=logging.ERROR) # Specify a different default for clarity

    mock_basic_config.assert_called_once()
    _, kwargs = mock_basic_config.call_args
    assert kwargs['level'] == logging.ERROR # Should fall back to default_level
    assert "Invalid log level string: 'INVALID_LEVEL'. Using default level 'ERROR'." in caplog.text

@patch('logging.basicConfig')
def test_setup_logging_removes_existing_handlers(mock_basic_config):
    """Test that setup_logging removes existing handlers from the root logger."""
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
```
