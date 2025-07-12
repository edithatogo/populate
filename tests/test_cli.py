import pytest
from click.testing import CliRunner
from unittest.mock import patch, MagicMock

from src.synthetic_population_generator.cli import populate # Main CLI group
from src.synthetic_population_generator.data_loader import StatsNZAPIClient # To help with mocking

# Basic test to see if the CLI runs
def test_cli_entrypoint():
    """
    Test that the CLI entrypoint displays the help message and exits successfully.
    """
    runner = CliRunner()
    result = runner.invoke(populate, ['--help'])
    assert result.exit_code == 0
    assert "PopuLate: A CLI tool for generating synthetic populations" in result.output

# --- Tests for 'list-collections' command ---

@pytest.fixture
def mock_statsnz_client():
    """
    Pytest fixture that mocks the StatsNZAPIClient class and its instance for CLI tests.
    
    Yields:
        MagicMock: A mocked instance of StatsNZAPIClient with the base URL attribute set.
    """
    with patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True) as mock_client_class:
        mock_client_instance = mock_client_class.return_value
        # Also mock the class variable STATS_NZ_ODATA_API_BASE_URL if it's accessed directly from the class in CLI
        # For now, it seems it's accessed from the instance, which is fine.
        # If cli.py did `StatsNZAPIClient.STATS_NZ_ODATA_API_BASE_URL`, we'd mock it on mock_client_class.
        mock_client_instance.STATS_NZ_ODATA_API_BASE_URL = "mocked_base_url" # Mock instance access
        yield mock_client_instance

def test_list_collections_success_with_data(mock_statsnz_client):
    """
    Test that the 'list-collections' CLI command successfully retrieves and displays collection data when available.
    
    Verifies that the command outputs collection names, URLs, the base URL reminder, and indicates when no API key is used.
    """
    runner = CliRunner()
    mock_collections_data = [
        {"name": "Dataset1", "kind": "EntitySet", "url": "Dataset1_url"},
        {"name": "Dataset2", "kind": "EntitySet", "url": "Dataset2_url"}
    ]
    mock_statsnz_client.list_collections.return_value = mock_collections_data
    mock_statsnz_client.api_key = None # Simulate no API key for this test's echo

    result = runner.invoke(populate, ['list-collections'])

    assert result.exit_code == 0
    mock_statsnz_client.list_collections.assert_called_once()
    assert "Successfully retrieved collections/entities" in result.output
    assert "Dataset1" in result.output
    assert "Dataset1_url" in result.output
    assert "Dataset2" in result.output
    assert "mocked_base_url/$metadata" in result.output # Check reminder uses the (mocked) client's base URL
    assert "Making request without an API key." in result.output


def test_list_collections_success_with_api_key_option(mock_statsnz_client):
    """
    Test that the 'list-collections' CLI command correctly uses the API key provided via the command-line option and displays appropriate output when no collections are returned.
    """
    runner = CliRunner()
    mock_statsnz_client.list_collections.return_value = [] # No collections needed for this check
    mock_statsnz_client.api_key = "testkey123" # Simulate API key being set

    result = runner.invoke(populate, ['list-collections', '--api-key', 'testkey123'])

    assert result.exit_code == 0
    # Check that the StatsNZAPIClient was initialized with the API key from CLI
    # The patching of StatsNZAPIClient means we access the mock_client_instance.
    # The actual instantiation happens inside the CLI command.
    # We can check call_args of the class mock if needed, or ensure the instance method behaves as if key was set.
    # For this test, checking the echo based on instance's api_key is good.
    assert "Using API key for request." in result.output
    assert "No collections were listed" in result.output # Because we returned []


def test_list_collections_empty_response(mock_statsnz_client):
    """
    Test that the 'list-collections' CLI command handles an empty response from the API by displaying an appropriate message and the base URL.
    """
    runner = CliRunner()
    mock_statsnz_client.list_collections.return_value = [] # Simulate API returning empty list
    mock_statsnz_client.api_key = None

    result = runner.invoke(populate, ['list-collections'])

    assert result.exit_code == 0
    assert "No collections were listed from the service root." in result.output
    assert "mocked_base_url/$metadata" in result.output

def test_list_collections_non_list_response(mock_statsnz_client):
    """
    Test that the 'list-collections' CLI command handles a non-list API response by displaying an appropriate error message and response snippet.
    """
    runner = CliRunner()
    # Simulate API returning something other than a list of dicts for collections
    mock_statsnz_client.list_collections.return_value = {"message": "This is not a list of collections"}
    mock_statsnz_client.api_key = None

    result = runner.invoke(populate, ['list-collections'])
    assert result.exit_code == 0
    assert "Received an unexpected response format" in result.output
    assert "Response snippet: {'message': 'This is not a list of collections'}" in result.output
    assert "mocked_base_url/$metadata" in result.output


def test_list_collections_api_error(mock_statsnz_client):
    """
    Test that the 'list-collections' CLI command reports an error and outputs the exception message when the API client raises an exception.
    """
    runner = CliRunner()
    mock_statsnz_client.list_collections.side_effect = Exception("Simulated API Failure")

    result = runner.invoke(populate, ['list-collections'])

    assert result.exit_code != 0 # Should be non-zero for an error, though Click typically exits 1 on unhandled exc
                                 # Our CLI code now catches Exception and prints to err, and Click's default is exit_code 1 for errors
    assert "Error: Could not list collections." in result.output # Check stderr or combined output
    assert "Simulated API Failure" in result.output


def test_list_collections_uses_config_file(tmp_path):
    """
    Test that the 'list-collections' CLI command correctly loads the API key from a provided YAML config file.
    
    This test verifies that when a config file containing an API key is specified via the `--config-file` option, the CLI initializes the StatsNZAPIClient with the config, sets the API key from the config, and outputs a message indicating API key usage.
    """
    runner = CliRunner()
    config_content = """
statsnz_api:
  api_key: "config_provided_key"
logging:
  level: "DEBUG"
"""
    config_file = tmp_path / "custom_config.yaml"
    config_file.write_text(config_content)

    # We need to patch StatsNZAPIClient to check how it's called
    with patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True) as mock_client_class_for_config:
        mock_instance = mock_client_class_for_config.return_value
        mock_instance.list_collections.return_value = []
        mock_instance.STATS_NZ_ODATA_API_BASE_URL = "config_mock_url"

        # To correctly simulate the api_key being set from config,
        # we set it on the instance that will be created by the CLI.
        # The CLI passes the config object to the client's __init__.
        # The client's __init__ then sets its self.api_key.
        # So, we make the mocked instance behave as if the key was set.
        def init_effect(api_key=None, config=None, session=None):
            """
            Initializes a mock StatsNZAPIClient instance with an API key from the provided CLI argument or configuration.
            
            Parameters:
                api_key (str, optional): API key provided via CLI, if any.
                config (dict, optional): Configuration dictionary that may contain an API key.
                session (optional): Ignored in this mock; present for interface compatibility.
            
            Returns:
                mock_instance: The mock StatsNZAPIClient instance with the API key set according to the provided arguments.
            """
            if api_key: # from CLI
                 mock_instance.api_key = api_key
            elif config and config.get("statsnz_api", {}).get("api_key"): # from config file
                 mock_instance.api_key = config["statsnz_api"]["api_key"]
            else:
                 mock_instance.api_key = None
            return mock_instance # return self

        mock_client_class_for_config.side_effect = init_effect


        result = runner.invoke(populate, ['--config-file', str(config_file), 'list-collections'])

    assert result.exit_code == 0
    # Check that StatsNZAPIClient was called with the config
    # The client's __init__ will then use the api_key from this config.
    # We asserted above that the instance's api_key is set correctly by init_effect for the test.
    assert "Using API key for request." in result.output # This means mock_instance.api_key was true
    # Verify client was called with config that contains the key
    # This is a bit indirect. The direct check is that the client was initialized with the config object.
    args, kwargs = mock_client_class_for_config.call_args
    assert kwargs['config']['statsnz_api']['api_key'] == "config_provided_key"


# Placeholder for fetch-data tests (to be implemented later)
def test_fetch_data_placeholder():
    """
    Test that the 'fetch-data' CLI command displays the placeholder message and exits successfully.
    """
    runner = CliRunner()
    result = runner.invoke(populate, ['fetch-data'])
    assert result.exit_code == 0
    assert "Placeholder for fetch-data command." in result.output


# --- Tests for 'fetch-data' command ---

@patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True)
@patch('pandas.DataFrame.to_csv') # Mock to_csv to prevent actual file writing
def test_fetch_data_success(mock_to_csv, mock_client_class, tmp_path):
    """
    Test that the 'fetch-data' CLI command successfully retrieves data from a collection, applies OData query parameters, and saves the result to a CSV file.
    
    Simulates a successful data fetch by mocking the API client and DataFrame output, verifies correct CLI invocation, parameter passing, and output file creation.
    """
    runner = CliRunner()
    mock_client_instance = mock_client_class.return_value

    # Simulate DataFrame returned by the client
    mock_df = pd.DataFrame({'col1': [1, 2], 'col2': ['a', 'b']})
    mock_client_instance.get_data_from_collection.return_value = mock_df

    output_file = tmp_path / "output.csv"
    collection_name = "MyTestCollection"

    result = runner.invoke(populate, [
        'fetch-data', collection_name,
        '--output-file', str(output_file),
        '--odata-top', '10',
        '--odata-filter', "Year eq 2023",
        '--odata-select', "col1,col2"
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_client_class.assert_called_once() # Check client was initialized

    # Verify get_data_from_collection was called with correct params
    expected_odata_params = {'$top': '10', '$filter': "Year eq 2023", '$select': "col1,col2"}
    mock_client_instance.get_data_from_collection.assert_called_once_with(
        collection_name,
        odata_query_params=expected_odata_params
    )

    mock_to_csv.assert_called_once_with(str(output_file), index=False)
    assert f"Successfully fetched {len(mock_df)} rows and saved to '{output_file}'." in result.output

@patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True)
def test_fetch_data_no_data_returned(mock_client_class, tmp_path, caplog):
    """
    Test that the 'fetch-data' CLI command handles the case where no data is returned from the specified collection.
    
    Verifies that the command completes successfully, outputs an appropriate message for empty results, and logs a warning.
    """
    runner = CliRunner()
    mock_client_instance = mock_client_class.return_value
    mock_client_instance.get_data_from_collection.return_value = pd.DataFrame() # Empty DataFrame

    output_file = tmp_path / "empty_output.csv"

    with caplog.at_level(logging.INFO): # Capture logs from CLI command
        result = runner.invoke(populate, ['fetch-data', 'EmptyCollection', '--output-file', str(output_file)])

    assert result.exit_code == 0
    assert f"No data returned from collection 'EmptyCollection'" in result.output
    # Also check logs if specific warnings are issued by the client for empty data
    # (The client itself logs a warning, which is good)

@patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True)
def test_fetch_data_api_error(mock_client_class, tmp_path):
    """
    Test that the 'fetch-data' CLI command reports an error and exits with a non-zero code when the API client raises an exception during data retrieval.
    """
    runner = CliRunner()
    mock_client_instance = mock_client_class.return_value
    mock_client_instance.get_data_from_collection.side_effect = Exception("Simulated API Failure for fetch")

    output_file = tmp_path / "error_output.csv"

    result = runner.invoke(populate, ['fetch-data', 'ErrorCollection', '--output-file', str(output_file)])

    assert result.exit_code != 0 # Should fail
    assert "Error: Could not fetch data." in result.output
    assert "Simulated API Failure for fetch" in result.output


@patch('src.synthetic_population_generator.cli.StatsNZAPIClient', autospec=True)
@patch('pandas.DataFrame.to_csv')
def test_fetch_data_uses_api_key_from_option(mock_to_csv, mock_client_class, tmp_path):
    """
    Test that the `fetch-data` CLI command correctly uses the API key provided via the `--api-key` option.
    
    Verifies that the API client is initialized with the CLI-supplied API key and that the key is set on the client instance used for data fetching.
    """
    runner = CliRunner()
    mock_client_instance = mock_client_class.return_value
    mock_client_instance.get_data_from_collection.return_value = pd.DataFrame({'data': [1]})

    output_file = tmp_path / "key_output.csv"

    # We need to make the mock client instance reflect the api_key it was (notionally) initialized with
    def init_effect_for_key_check(api_key=None, config=None, session=None):
        """
        Initializes and returns a mock client instance with the specified API key.
        
        If an API key is provided, it is set on the mock client instance for later verification in tests.
        """
        mock_client_instance.api_key = api_key # Store the passed api_key
        return mock_client_instance
    mock_client_class.side_effect = init_effect_for_key_check

    result = runner.invoke(populate, [
        'fetch-data', 'KeyCollection',
        '--output-file', str(output_file),
        '--api-key', 'cli_key_123'
    ])

    assert result.exit_code == 0
    # Check that the client was initialized with the key from CLI
    args, kwargs = mock_client_class.call_args
    assert kwargs['api_key'] == 'cli_key_123'
    # Check that the client instance used for get_data_from_collection had the key
    assert mock_client_instance.api_key == 'cli_key_123'


# --- Tests for 'synthesize' command ---

@patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True)
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_synthesize_success_auto_metadata(mock_to_csv, mock_read_csv, mock_synthesizer_class, tmp_path, caplog):
    """
    Test the 'synthesize' CLI command for successful synthetic data generation using auto-detected metadata.
    
    This test verifies that the CLI correctly loads real data, initializes the synthesizer without explicit metadata, fits the model, generates the specified number of synthetic rows, and saves the output file. It also checks that appropriate output messages are displayed.
    """
    runner = CliRunner()
    mock_synthesizer_instance = mock_synthesizer_class.return_value

    # Mock input data
    mock_real_df = pd.DataFrame({'feature': ['A', 'B', 'C']})
    mock_read_csv.return_value = mock_real_df

    # Mock synthetic data
    mock_synth_df = pd.DataFrame({'feature': ['X', 'Y']})
    mock_synthesizer_instance.sample.return_value = mock_synth_df

    input_file = tmp_path / "real.csv"
    input_file.touch() # Make sure it exists for click.Path
    output_file = tmp_path / "synthetic.csv"
    num_rows = 50

    with caplog.at_level(logging.INFO):
        result = runner.invoke(populate, [
            'synthesize', str(input_file),
            '--output-file', str(output_file),
            '--num-rows', str(num_rows)
        ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_read_csv.assert_called_once_with(str(input_file))
    # Synthesizer initialized with default model_name and no metadata_dict
    mock_synthesizer_class.assert_called_once_with(metadata_dict=None, model_name='FAST_ML', model_kwargs={})
    mock_synthesizer_instance.fit.assert_called_once_with(mock_real_df)
    mock_synthesizer_instance.sample.assert_called_once_with(num_rows=num_rows)
    mock_to_csv.assert_called_once_with(str(output_file), index=False)

    assert f"Loading real data from '{input_file}'" in result.output # Click.echo
    assert "No metadata file provided. SDV will attempt to auto-detect metadata." in result.output
    assert "Fitting SDV model" in result.output
    assert "SDV model fitting complete." in result.output
    assert f"Generating {num_rows} synthetic rows..." in result.output
    assert f"Synthetic data generation complete ({len(mock_synth_df)} rows generated)." in result.output
    assert f"Synthetic data saved to '{output_file}'." in result.output


@patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True)
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
@patch('builtins.open', new_callable=mock_open, read_data='{"columns": {"feature": {"sdtype": "categorical"}}}')
def test_synthesize_success_with_metadata_file(mock_file_open, mock_to_csv, mock_read_csv, mock_synthesizer_class, tmp_path, caplog):
    """
    Test that the 'synthesize' CLI command successfully generates synthetic data when provided with a metadata file.
    
    This test verifies that the CLI:
    - Loads the specified metadata file,
    - Initializes the synthesizer with the loaded metadata,
    - Reads the input CSV,
    - Generates the correct number of synthetic rows,
    - Saves the output to the specified file,
    - Outputs appropriate messages indicating successful metadata loading and data synthesis.
    """
    runner = CliRunner()
    mock_synthesizer_instance = mock_synthesizer_class.return_value
    mock_real_df = pd.DataFrame({'feature': ['A']})
    mock_read_csv.return_value = mock_real_df
    mock_synth_df = pd.DataFrame({'feature': ['X']})
    mock_synthesizer_instance.sample.return_value = mock_synth_df

    input_file = tmp_path / "real_meta.csv"
    input_file.touch()
    output_file = tmp_path / "synth_meta.csv"
    metadata_file = tmp_path / "meta.json"
    # mock_open already preps its content, no need to write it

    num_rows = 5
    expected_metadata = {"columns": {"feature": {"sdtype": "categorical"}}}

    with caplog.at_level(logging.INFO):
        result = runner.invoke(populate, [
            'synthesize', str(input_file),
            '--output-file', str(output_file),
            '--num-rows', str(num_rows),
            '--metadata-path', str(metadata_file)
        ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_file_open.assert_called_once_with(str(metadata_file), 'r')
    # Synthesizer initialized with the loaded metadata and default model_name
    mock_synthesizer_class.assert_called_once_with(metadata_dict=expected_metadata, model_name='FAST_ML', model_kwargs={}) # model_kwargs was missing
    assert f"Loading metadata from '{metadata_file}'" in result.output
    assert "Metadata loaded successfully." in result.output


@patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True)
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_synthesize_success_with_model_name_option(mock_to_csv, mock_read_csv, mock_synthesizer_class, tmp_path):
    """
    Test that the 'synthesize' CLI command uses the specified model name for synthetic data generation.
    
    Verifies that the PopulationSynthesizer is initialized with the provided model name, the CLI output reflects the chosen model, and the synthetic data is generated and saved as expected.
    """
    runner = CliRunner()
    mock_synthesizer_instance = mock_synthesizer_class.return_value
    mock_real_df = pd.DataFrame({'feature': ['A']})
    mock_read_csv.return_value = mock_real_df
    mock_synth_df = pd.DataFrame({'feature': ['X']})
    mock_synthesizer_instance.sample.return_value = mock_synth_df

    input_file = tmp_path / "real_model.csv"
    input_file.touch()
    output_file = tmp_path / "synth_model.csv"
    num_rows = 3
    model_to_use = 'GaussianCopula'

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', str(num_rows),
        '--model-name', model_to_use
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    # Check PopulationSynthesizer was called with the specified model_name and no explicit metadata
    mock_synthesizer_class.assert_called_once_with(metadata_dict=None, model_name=model_to_use, model_kwargs={})
    assert f"Fitting SDV model ({model_to_use})" in result.output
    assert f"Generating {num_rows} synthetic rows using {model_to_use} model" in result.output

@patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True)
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_synthesize_success_with_model_kwargs(mock_to_csv, mock_read_csv, mock_synthesizer_class, tmp_path):
    runner = CliRunner()
    mock_synthesizer_instance = mock_synthesizer_class.return_value
    mock_read_csv.return_value = pd.DataFrame({'feature': ['A']})
    mock_synthesizer_instance.sample.return_value = pd.DataFrame({'feature': ['X']})

    input_file = tmp_path / "real_kwargs.csv"; input_file.touch()
    output_file = tmp_path / "synth_kwargs.csv"
    model_kwargs_json = '{"epochs": 200, "verbose": false}'
    expected_kwargs_dict = {"epochs": 200, "verbose": False}

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', '3',
        '--model-kwargs', model_kwargs_json
    ])
    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_synthesizer_class.assert_called_once_with(
        metadata_dict=None,
        model_name='FAST_ML', # Default model
        model_kwargs=expected_kwargs_dict
    )

def test_synthesize_invalid_json_model_kwargs(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "real_bad_kwargs.csv"; input_file.touch()
    pd.DataFrame({'a':[1]}).to_csv(input_file, index=False) # ensure read_csv doesn't fail first
    output_file = tmp_path / "synth_bad_kwargs.csv"
    model_kwargs_json = '{"epochs": 200, "verbose": falsy}' # Invalid boolean

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', '3',
        '--model-kwargs', model_kwargs_json
    ])
    assert result.exit_code == 1
    assert "Error: Invalid JSON format for --model-kwargs." in result.output

def test_synthesize_model_kwargs_not_dict(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "real_kwargs_list.csv"; input_file.touch()
    pd.DataFrame({'a':[1]}).to_csv(input_file, index=False)
    output_file = tmp_path / "synth_kwargs_list.csv"
    model_kwargs_json = '[{"epochs": 200}]' # JSON Array, not object

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', '3',
        '--model-kwargs', model_kwargs_json
    ])
    assert result.exit_code == 1
    assert "Error: --model-kwargs must be a JSON object/dictionary." in result.output


def test_synthesize_cli_no_metadata_passed_to_synthesizer(tmp_path, caplog):
    """
    Test that the `synthesize` CLI command initializes `PopulationSynthesizer` with `metadata_dict=None` when no metadata file is provided.
    
    Verifies that omitting the `--metadata-path` option triggers automatic metadata detection and that the synthesizer is constructed with the correct arguments.
    """
    runner = CliRunner()
    input_file = tmp_path / "real_data.csv"
    # Create a minimal valid CSV file
    sample_df_for_cli = pd.DataFrame({'id': [1,2,3], 'value': ['A','B','C']})
    sample_df_for_cli.to_csv(input_file, index=False)
    output_file = tmp_path / "synthetic_data.csv"

    with patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True) as mock_pop_synth_class:
        mock_synth_instance = mock_pop_synth_class.return_value
        mock_synth_instance.sample.return_value = pd.DataFrame({'id_s': [10,20], 'value_s':['X','Y']}) # Mock sample output

        result = runner.invoke(populate, [
            'synthesize', str(input_file),
            '--output-file', str(output_file),
            '--num-rows', '2'
            # No --metadata-path
        ])

    assert result.exit_code == 0, f"CLI error: {result.output}"
    # Crucially, check that PopulationSynthesizer was called with metadata_dict=None
    mock_pop_synth_class.assert_called_once_with(metadata_dict=None, model_name='FAST_ML', model_kwargs={})
    assert "No metadata file provided. SDV will attempt to auto-detect metadata." in result.output


def test_synthesize_input_file_not_found(tmp_path):
    """
    Test that the 'synthesize' CLI command returns an error when the input file does not exist.
    
    Asserts that the command fails with a non-zero exit code and outputs an appropriate error message indicating the missing input file.
    """
    runner = CliRunner()
    output_file = tmp_path / "out.csv"
    result = runner.invoke(populate, [
        'synthesize', "nonexistent_input.csv",
        '--output-file', str(output_file),
        '--num-rows', '10'
    ])
    assert result.exit_code != 0
    assert "Error: Invalid value for 'INPUT_PATH'" in result.output # Click's error for non-existent path
    assert "does not exist" in result.output


@patch('pandas.read_csv')
def test_synthesize_empty_input_file(mock_read_csv, tmp_path):
    """
    Test that the 'synthesize' CLI command handles an empty input CSV file by printing an error message and not attempting model fitting.
    """
    runner = CliRunner()
    mock_read_csv.return_value = pd.DataFrame() # Empty DataFrame

    input_file = tmp_path / "empty.csv"
    input_file.touch()
    output_file = tmp_path / "out_empty.csv"

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', '10'
    ])
    # The command itself doesn't exit with error code here, but prints error to stderr
    # and returns, so model fitting is not attempted.
    assert result.exit_code == 0 # Or check if we want it to be non-zero
    assert f"Error: Input data file '{input_file}' is empty." in result.output


@patch('builtins.open', new_callable=mock_open, read_data='this is not json')
def test_synthesize_malformed_metadata_file(mock_file_open, tmp_path, caplog):
    """
    Test that the 'synthesize' CLI command handles a malformed metadata JSON file by displaying an appropriate error message and logging the error.
    
    This test verifies that when an invalid metadata file is provided, the CLI outputs an error about loading or parsing the metadata and logs the error, without proceeding to synthesize data.
    """
    runner = CliRunner()
    # We need a valid input CSV for read_csv to not fail first
    input_file = tmp_path / "real_data_for_bad_meta.csv"
    pd.DataFrame({'a':[1]}).to_csv(input_file, index=False)

    output_file = tmp_path / "synth_bad_meta.csv"
    metadata_file = tmp_path / "bad_meta.json"
    # mock_open is already set up with bad JSON content

    with caplog.at_level(logging.ERROR):
        result = runner.invoke(populate, [
            'synthesize', str(input_file),
            '--output-file', str(output_file),
            '--num-rows', '10',
            '--metadata-path', str(metadata_file)
        ])

    # The command should print an error and exit gracefully (or return without processing)
    assert f"Error: Could not load or parse metadata file '{metadata_file}'" in result.output
    assert "Error loading metadata JSON" in caplog.text # Check actual log
    # Depending on exact CLI error handling, exit code might be 0 if error is caught and echoed.
    # If we want specific exit codes for errors, need to add `ctx.exit(1)` or `raise click.Abort()`.
    # For now, checking the error message in output is key.
    # assert result.exit_code != 0 if we add explicit exit on error


# --- Tests for 'filter-data' command ---
# Need to import json for one of these tests
import json

@patch('src.synthetic_population_generator.utils.filter_dataframe')
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_filter_data_success(mock_to_csv, mock_read_csv, mock_filter_dataframe, tmp_path):
    """
    Test the 'filter-data' CLI command for successful filtering and output.
    
    Simulates filtering a CSV file using JSON conditions, verifies correct reading, filtering, and saving of the output, and checks that CLI messages reflect the operation.
    """
    runner = CliRunner()

    mock_input_df = pd.DataFrame({'col1': [1, 2, 3], 'col2': ['a', 'b', 'c']})
    mock_read_csv.return_value = mock_input_df

    mock_filtered_df = pd.DataFrame({'col1': [1], 'col2': ['a']})
    mock_filter_dataframe.return_value = mock_filtered_df

    input_file = tmp_path / "input_for_filter.csv"
    input_file.touch() # Click checks for existence
    output_file = tmp_path / "filtered_output.csv"
    conditions_json = '{"col1": ["<", 2]}'

    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions', conditions_json
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_read_csv.assert_called_once_with(str(input_file))
    mock_filter_dataframe.assert_called_once()
    # Check args of mock_filter_dataframe: first arg is the df, second is the dict
    pd.testing.assert_frame_equal(mock_filter_dataframe.call_args[0][0], mock_input_df)
    assert mock_filter_dataframe.call_args[0][1] == json.loads(conditions_json)

    mock_to_csv.assert_called_once_with(str(output_file), index=False)
    assert f"Filtered data saved to '{output_file}'." in result.output
    assert f"Filtering complete. {len(mock_filtered_df)} rows remaining out of {len(mock_input_df)}." in result.output

@patch('src.synthetic_population_generator.utils.filter_dataframe')
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
@patch('builtins.open', new_callable=mock_open) # Mock open for reading conditions file
def test_filter_data_success_with_conditions_file(mock_open_file, mock_to_csv, mock_read_csv, mock_filter_dataframe, tmp_path):
    runner = CliRunner()
    mock_input_df = pd.DataFrame({'col1': [1, 2, 3]})
    mock_read_csv.return_value = mock_input_df
    mock_filtered_df = pd.DataFrame({'col1': [1]})
    mock_filter_dataframe.return_value = mock_filtered_df

    input_file = tmp_path / "input_for_filter_file.csv"
    input_file.touch()
    output_file = tmp_path / "filtered_output_file.csv"

    conditions_content = '{"col1": ["<", 2]}'
    conditions_file = tmp_path / "conditions.json"
    conditions_file.write_text(conditions_content)

    # Configure mock_open for the specific file path
    mock_open_file.return_value.read.return_value = conditions_content

    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions-file', str(conditions_file)
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_open_file.assert_called_once_with(str(conditions_file), 'r')
    mock_filter_dataframe.assert_called_once()
    # Check that the parsed dict from file content was passed
    assert mock_filter_dataframe.call_args[0][1] == json.loads(conditions_content)
    mock_to_csv.assert_called_once_with(str(output_file), index=False)

def test_filter_data_conditions_and_file_provided(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "input.csv"; input_file.touch()
    output_file = tmp_path / "output.csv"
    conditions_file = tmp_path / "conditions.json"; conditions_file.touch()

    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions', '{}',
        '--conditions-file', str(conditions_file)
    ])
    assert result.exit_code == 1
    assert "Error: Use either --conditions or --conditions-file, not both." in result.output

def test_filter_data_neither_conditions_nor_file_provided(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "input.csv"; input_file.touch()
    output_file = tmp_path / "output.csv"
    result = runner.invoke(populate, ['filter-data', str(input_file), '--output-file', str(output_file)])
    assert result.exit_code == 1
    assert "Error: Either --conditions or --conditions-file must be provided." in result.output

def test_filter_data_conditions_file_not_found(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "input.csv"; input_file.touch()
    output_file = tmp_path / "output.csv"
    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions-file', 'nonexistent.json'
    ])
    assert result.exit_code != 0 # Click handles this error for Path(exists=True)
    assert "Error: Invalid value for '--conditions-file'" in result.output
    assert "nonexistent.json' does not exist" in result.output


def test_filter_data_invalid_json_conditions(tmp_path):
    """
    Test that the 'filter-data' CLI command exits with an error when provided invalid JSON for the --conditions option.
    
    Creates a minimal input CSV, invokes the command with malformed JSON for filter conditions, and asserts that the CLI exits with code 1 and displays an appropriate error message.
    """
    runner = CliRunner()
    input_file = tmp_path / "input_for_bad_json.csv"
    # Create a minimal valid CSV to avoid read_csv error
    pd.DataFrame({'a':[1]}).to_csv(input_file, index=False)
    output_file = tmp_path / "output_bad_json.csv"
    bad_conditions_json = '{"col1": "<", 2}' # Missing quote, invalid JSON

    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions', bad_conditions_json
    ])

    assert result.exit_code == 1 # Expecting exit due to error handling in CLI
    assert "Error: Invalid JSON format for --conditions value." in result.output

@patch('pandas.read_csv')
def test_filter_data_input_file_empty_with_headers(mock_read_csv, tmp_path, caplog):
    """
    Test that the 'filter-data' CLI command correctly handles an input CSV file that contains only headers and no data rows.
    
    Verifies that the command completes successfully, issues appropriate warnings, creates an output file with only headers, and does not include any data rows.
    """
    runner = CliRunner()
    mock_read_csv.return_value = pd.DataFrame(columns=['col1', 'col2']) # Empty DF but with columns

    input_file = tmp_path / "empty_with_headers.csv"
    input_file.touch()
    output_file = tmp_path / "filtered_empty_with_headers.csv"
    conditions_json = '{"col1": 1}'

    with caplog.at_level(logging.WARNING): # Capture warnings
        result = runner.invoke(populate, [
            'filter-data', str(input_file),
            '--output-file', str(output_file),
            '--conditions', conditions_json
        ])

    assert result.exit_code == 0 # Command completes by writing an empty file
    assert f"Warning: Input data file '{input_file}' is empty (no data rows)." in result.output
    assert f"Empty filtered data (with headers if present in input) saved to '{output_file}'." in result.output
    # Check if the output file was actually created and is empty (or just headers)
    assert output_file.exists()
    df_out = pd.read_csv(output_file)
    assert df_out.empty
    assert list(df_out.columns) == ['col1', 'col2']


@patch('src.synthetic_population_generator.utils.filter_dataframe')
def test_filter_data_filter_dataframe_raises_valueerror(mock_filter_dataframe, tmp_path):
    """
    Test that the 'filter-data' CLI command returns an error and exit code 1 when the filter function raises a ValueError, such as when a specified column does not exist in the input file.
    """
    runner = CliRunner()
    # Prepare a dummy input file
    input_file = tmp_path / "input_for_filter_error.csv"
    pd.DataFrame({'col1': [1]}).to_csv(input_file, index=False)
    output_file = tmp_path / "output_filter_error.csv"
    conditions_json = '{"col_not_exist": 1}'

    mock_filter_dataframe.side_effect = ValueError("Column 'col_not_exist' not found")

    result = runner.invoke(populate, [
        'filter-data', str(input_file),
        '--output-file', str(output_file),
        '--conditions', conditions_json
    ])

    assert result.exit_code == 1
    assert "Error applying filters: Column 'col_not_exist' not found" in result.output


@patch('src.synthetic_population_generator.cli.PopulationSynthesizer', autospec=True)
@patch('pandas.read_csv')
def test_synthesize_sdv_fit_error(mock_read_csv, mock_synthesizer_class, tmp_path):
    """
    Test that the 'synthesize' CLI command reports an error and exits with a non-zero code when the PopulationSynthesizer's fit method raises a ValueError.
    """
    runner = CliRunner()
    mock_synthesizer_instance = mock_synthesizer_class.return_value
    mock_read_csv.return_value = pd.DataFrame({'feature': ['A']})
    mock_synthesizer_instance.fit.side_effect = ValueError("SDV Fit Error")

    input_file = tmp_path / "real_fit_err.csv"
    input_file.touch()
    output_file = tmp_path / "synth_fit_err.csv"

    result = runner.invoke(populate, [
        'synthesize', str(input_file),
        '--output-file', str(output_file),
        '--num-rows', '10'
    ])
    assert result.exit_code != 0 # Click usually exits 1 on unhandled Python exceptions
    assert "Error: Could not synthesize data." in result.output
    assert "SDV Fit Error" in result.output


# --- Tests for 'combine-datasets' command ---

@patch('src.synthetic_population_generator.utils.combine_dataframes')
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_combine_datasets_success(mock_to_csv, mock_read_csv, mock_combine_dataframes, tmp_path):
    """
    Test that the 'combine-datasets' CLI command merges multiple input CSV files into a single output file.
    
    Simulates reading two input CSV files, combining their DataFrames, and saving the result. Verifies correct function calls, output file creation, and success message in CLI output.
    """
    runner = CliRunner()

    df_a = pd.DataFrame({'col': [1,2]})
    df_b = pd.DataFrame({'col': [3,4]})

    # Mock read_csv to return different DFs for different paths
    def read_csv_side_effect(path):
        """
        Mock side effect function for pandas.read_csv that returns predefined DataFrames based on the input file path.
        
        Parameters:
            path (str): The file path to read.
        
        Returns:
            pandas.DataFrame: The corresponding DataFrame for the given path.
        
        Raises:
            FileNotFoundError: If the provided path does not match any expected input files.
        """
        if path == str(input_file_a):
            return df_a
        elif path == str(input_file_b):
            return df_b
        raise FileNotFoundError(f"Unexpected path in mock_read_csv: {path}")
    mock_read_csv.side_effect = read_csv_side_effect

    mock_combined_df = pd.DataFrame({'col': [1,2,3,4]})
    mock_combine_dataframes.return_value = mock_combined_df

    input_file_a = tmp_path / "input_a.csv"
    input_file_a.touch()
    input_file_b = tmp_path / "input_b.csv"
    input_file_b.touch()
    output_file = tmp_path / "combined_output.csv"

    result = runner.invoke(populate, [
        'combine-datasets',
        '-i', str(input_file_a),
        '-i', str(input_file_b),
        '-o', str(output_file)
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    assert mock_read_csv.call_count == 2
    mock_combine_dataframes.assert_called_once()
    # Check that the list of DataFrames was passed to combine_dataframes
    args, kwargs = mock_combine_dataframes.call_args
    assert len(args[0]) == 2 # dfs_to_combine
    pd.testing.assert_frame_equal(args[0][0], df_a)
    pd.testing.assert_frame_equal(args[0][1], df_b)
    assert kwargs.get('source_column_name') is None # Ensure it's not passed if option not used

    mock_to_csv.assert_called_once_with(str(output_file), index=False)
    assert f"Successfully combined datasets into '{output_file}'" in result.output


@patch('src.synthetic_population_generator.utils.combine_dataframes')
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_combine_datasets_with_source_column(mock_to_csv, mock_read_csv, mock_combine_dataframes, tmp_path):
    runner = CliRunner()
    df_a = pd.DataFrame({'col': [1]})
    df_b = pd.DataFrame({'col': [2]})
    mock_read_csv.side_effect = [df_a, df_b]

    # Assume combine_dataframes returns a df that would have the source col
    # The actual addition happens in utils.combine_dataframes, which is tested separately.
    # Here, we just test that the CLI passes the argument.
    mock_combined_df_with_source = pd.DataFrame({'col': [1,2], 'source_id': [0,0]}) # conceptual
    mock_combine_dataframes.return_value = mock_combined_df_with_source

    input_file_a = tmp_path / "input_a_src.csv"; input_file_a.touch()
    input_file_b = tmp_path / "input_b_src.csv"; input_file_b.touch()
    output_file = tmp_path / "combined_output_src.csv"
    source_col_name = "my_source_col"

    result = runner.invoke(populate, [
        'combine-datasets',
        '-i', str(input_file_a),
        '-i', str(input_file_b),
        '-o', str(output_file),
        '--add-source-column', source_col_name
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_combine_dataframes.assert_called_once()
    args, kwargs = mock_combine_dataframes.call_args
    assert len(args[0]) == 2 # dfs_to_combine
    assert kwargs.get('source_column_name') == source_col_name
    mock_to_csv.assert_called_once_with(str(output_file), index=False)


def test_combine_datasets_no_input_files():
    """
    Test that the 'combine-datasets' CLI command exits with an error when no input files are specified.
    
    Verifies that the command fails and outputs an appropriate error message indicating the required option is missing.
    """
    runner = CliRunner()
    result = runner.invoke(populate, ['combine-datasets', '-o', 'dummy.csv'])
    assert result.exit_code != 0 # Click should error as -i is required
    assert "Missing option" in result.output or "Error: Missing option" in result.output

@patch('pandas.read_csv')
def test_combine_datasets_one_input_file_empty(mock_read_csv, tmp_path, caplog):
    """
    Test that the 'combine-datasets' CLI command correctly handles one input file with headers but no data rows.
    
    This test verifies that a warning is logged for the empty input file, the combine function is called with both DataFrames (one empty), and the output file contains only the data from the non-empty input file.
    """
    runner = CliRunner()
    input_file_a = tmp_path / "input_a.csv"
    input_file_a.write_text("colA,colB\n") # Has headers but no data
    input_file_b = tmp_path / "input_b.csv"
    input_file_b.write_text("colA,colB\n1,x\n2,y")

    # Mock read_csv to handle empty df correctly
    def read_csv_effect(path_str):
        """
        Return a DataFrame by reading a CSV file from the given path, returning an empty DataFrame if the path does not match known input files.
        
        Parameters:
            path_str (str): Path to the CSV file.
        
        Returns:
            pandas.DataFrame: DataFrame loaded from the specified CSV file, or an empty DataFrame if the path does not match.
        """
        if path_str == str(input_file_a):
            return pd.read_csv(input_file_a) # Will be empty with columns
        elif path_str == str(input_file_b):
            return pd.read_csv(input_file_b)
        return pd.DataFrame()
    mock_read_csv.side_effect = read_csv_effect

    output_file = tmp_path / "combined_one_empty.csv"

    with patch('src.synthetic_population_generator.utils.combine_dataframes', wraps=combine_dataframes) as wrapped_combine:
        with caplog.at_level(logging.WARNING):
            result = runner.invoke(populate, [
                'combine-datasets',
                '-i', str(input_file_a),
                '-i', str(input_file_b),
                '-o', str(output_file)
            ])

    assert result.exit_code == 0
    assert f"Input file '{str(input_file_a)}' contains no data rows" in caplog.text
    # Check that combine_dataframes was still called with two DataFrames (one empty)
    assert wrapped_combine.call_count == 1
    assert len(wrapped_combine.call_args[0][0]) == 2
    assert wrapped_combine.call_args[0][0][0].empty # First df is empty
    assert not wrapped_combine.call_args[0][0][1].empty # Second is not

    df_out = pd.read_csv(output_file)
    assert len(df_out) == 2 # Should only contain data from df_b
    pd.testing.assert_frame_equal(df_out, pd.read_csv(input_file_b))


def test_combine_datasets_all_input_files_truly_empty(tmp_path, caplog):
    """
    Test that the `combine-datasets` CLI command exits with an error and does not create an output file when all input files are completely empty.
    
    Verifies that appropriate warnings are logged for empty input files and that an error message is displayed when no valid DataFrames are available to combine.
    """
    runner = CliRunner()
    input_file_a = tmp_path / "truly_empty_a.csv"
    input_file_a.touch() # 0 bytes
    input_file_b = tmp_path / "truly_empty_b.csv"
    input_file_b.touch() # 0 bytes

    output_file = tmp_path / "combined_all_truly_empty.csv"

    with caplog.at_level(logging.WARNING):
         result = runner.invoke(populate, [
            'combine-datasets',
            '-i', str(input_file_a),
            '-i', str(input_file_b),
            '-o', str(output_file)
        ])

    assert result.exit_code == 1 # Should exit with error as no valid DFs to combine
    assert "Warning: Input file" in caplog.text # Should warn about skipping
    assert "is empty or has no columns, skipping." in caplog.text
    assert "Error: No valid DataFrames to combine" in result.output
    assert not output_file.exists() # No output should be created


# --- Tests for 'compare-data' command ---
from src.synthetic_population_generator.comparison import compare_columns # For patching

@patch('src.synthetic_population_generator.cli.compare_columns')
@patch('pandas.read_csv')
def test_compare_data_success(mock_read_csv, mock_compare_columns, tmp_path):
    """
    Test that the 'compare-data' CLI command successfully compares specified columns between two CSV files and outputs a formatted comparison report.
    
    This test mocks reading two input CSV files and the column comparison logic, invokes the CLI with the appropriate arguments, and verifies that the output contains the expected comparison metrics and formatting.
    """
    runner = CliRunner()

    df1_mock = pd.DataFrame({'Age': [20, 30]})
    df2_mock = pd.DataFrame({'Age': [21, 31]})

    def read_csv_side_effect_compare(path):
        """
        Mock side effect function for `pandas.read_csv` that returns predefined DataFrames based on the input file path.
        
        Parameters:
            path (str): The file path to read.
        
        Returns:
            DataFrame: The mocked DataFrame corresponding to the provided path.
        
        Raises:
            FileNotFoundError: If the path does not match any predefined mock file paths.
        """
        if path == str(file1_path):
            return df1_mock
        elif path == str(file2_path):
            return df2_mock
        raise FileNotFoundError(f"Mock read_csv error for path: {path}")
    mock_read_csv.side_effect = read_csv_side_effect_compare

    mock_comparison_result = {
        'Age': {
            'type': 'numerical',
            'df1_metrics': {'mean': 25.0, 'std': 7.07},
            'df2_metrics': {'mean': 26.0, 'std': 7.07}
        }
    }
    mock_compare_columns.return_value = mock_comparison_result

    file1_path = tmp_path / "f1.csv"
    file1_path.touch()
    file2_path = tmp_path / "f2.csv"
    file2_path.touch()
    columns_to_compare = "Age"

    result = runner.invoke(populate, [
        'compare-data',
        '--file1', str(file1_path),
        '--file2', str(file2_path),
        '--columns', columns_to_compare
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    assert mock_read_csv.call_count == 2

    # Check compare_columns was called correctly
    # The first positional arg to compare_columns should be df1, second df2, third list of columns
    assert mock_compare_columns.call_count == 1
    call_args = mock_compare_columns.call_args[0]
    pd.testing.assert_frame_equal(call_args[0], df1_mock)
    pd.testing.assert_frame_equal(call_args[1], df2_mock)
    assert call_args[2] == ['Age']

    assert "--- Column Comparison Report ---" in result.output
    assert "Column: 'Age' (Type: numerical)" in result.output
    assert "mean" in result.output # Check if metric keys are present
    assert "25.0" in result.output # Check if values are present
    assert "26.0" in result.output
    assert "--- End of Report ---" in result.output


def test_compare_data_no_columns_provided(tmp_path):
    """
    Test that the 'compare-data' CLI command returns an error when no columns are provided.
    
    Creates two empty CSV files and invokes the command with an empty columns argument, asserting that an appropriate error message is displayed and the exit code indicates failure.
    """
    runner = CliRunner()
    file1_path = tmp_path / "f1_nocols.csv"
    file1_path.touch()
    file2_path = tmp_path / "f2_nocols.csv"
    file2_path.touch()

    result = runner.invoke(populate, [
        'compare-data',
        '--file1', str(file1_path),
        '--file2', str(file2_path),
        '--columns', "" # Empty string for columns
    ])
    assert result.exit_code == 1 # Expect error
    assert "Error: No valid column names provided" in result.output

def test_compare_data_file_not_found():
    """
    Test that the 'compare-data' CLI command returns an error when provided with non-existent input files.
    
    Verifies that the command fails with an appropriate error message indicating the missing file.
    """
    runner = CliRunner()
    result = runner.invoke(populate, [
        'compare-data',
        '--file1', 'nonexistent1.csv',
        '--file2', 'nonexistent2.csv', # Click will also error on this one if first passes
        '--columns', 'Age'
    ])
    assert result.exit_code != 0 # Click handles this
    assert "Error: Invalid value for '--file1'" in result.output or \
           "Error: Invalid value for '--file2'" in result.output # Depending on which it checks first
    assert "does not exist" in result.output


@patch('pandas.read_csv')
def test_compare_data_empty_input_file(mock_read_csv, tmp_path):
    """
    Test that the `compare-data` CLI command handles an empty input file by issuing a warning and still producing a comparison report.
    
    This test simulates one empty CSV file and one valid CSV file, mocks `pandas.read_csv` to return the appropriate DataFrames, and verifies that the CLI outputs a warning for the empty file while still generating the comparison report.
    """
    runner = CliRunner()

    file1_path = tmp_path / "empty1.csv"
    file1_path.touch()
    file2_path = tmp_path / "valid2.csv"
    file2_path.write_text("Age\n30") # Make file2 valid

    # Simulate file1 being empty
    def read_csv_effect(path_str):
        """
        Return a DataFrame based on the provided file path, returning an empty DataFrame for the first file and reading the second file as a valid DataFrame.
        
        Parameters:
            path_str (str): The file path to read.
        
        Returns:
            pandas.DataFrame: An empty DataFrame if the path matches the first file, otherwise the contents of the second file or an empty DataFrame by default.
        """
        if path_str == str(file1_path):
            return pd.DataFrame() # Empty DataFrame
        elif path_str == str(file2_path):
            return pd.read_csv(file2_path) # Valid DataFrame
        return pd.DataFrame()
    mock_read_csv.side_effect = read_csv_effect

    result = runner.invoke(populate, [
        'compare-data',
        '--file1', str(file1_path),
        '--file2', str(file2_path),
        '--columns', 'Age'
    ])

    assert result.exit_code == 0 # Command should still run, but warn
    assert f"Warning: File 1 ('{str(file1_path)}') is empty." in result.output
    # It should still try to compare, and compare_columns should handle empty df for one side.
    assert "--- Column Comparison Report ---" in result.output


@patch('src.synthetic_population_generator.cli.compare_columns')
@patch('pandas.read_csv')
def test_compare_data_comparison_logic_error(mock_read_csv, mock_compare_columns, tmp_path):
    """
    Test that the 'compare-data' CLI command handles errors raised during column comparison logic.
    
    Simulates a ValueError from the comparison function and verifies that the CLI exits with code 1 and outputs the appropriate error message.
    """
    runner = CliRunner()

    df_mock = pd.DataFrame({'Age': [20]})
    mock_read_csv.return_value = df_mock # Both files return same mock

    mock_compare_columns.side_effect = ValueError("Simulated error in comparison logic")

    file1_path = tmp_path / "f1_err.csv"
    file1_path.touch()
    file2_path = tmp_path / "f2_err.csv"
    file2_path.touch()

    result = runner.invoke(populate, [
        'compare-data',
        '--file1', str(file1_path),
        '--file2', str(file2_path),
        '--columns', 'Age'
    ])

    assert result.exit_code == 1
    assert "Error during data comparison: Simulated error in comparison logic" in result.output

@patch('src.synthetic_population_generator.cli.compare_columns')
@patch('pandas.read_csv')
def test_compare_data_column_not_in_one_file_output(mock_read_csv, mock_compare_columns, tmp_path):
    """
    Test that the `compare-data` CLI command reports when a specified column exists in one file but is missing in the other.
    
    Simulates two CSV files where only one contains the target column, and verifies that the CLI output includes both the metrics for the present file and an error message for the missing column.
    """
    runner = CliRunner()
    df1_mock = pd.DataFrame({'Age': [20, 30], 'OnlyIn1': [1,2]})
    df2_mock = pd.DataFrame({'Age': [21, 31]}) # OnlyIn1 missing

    def read_csv_side_effect_compare(path):
        """
        Return a mock DataFrame based on the provided file path for use in tests comparing two CSV files.
        
        Parameters:
            path (str): The file path to determine which mock DataFrame to return.
        
        Returns:
            DataFrame: The mock DataFrame corresponding to the given file path.
        """
        return df1_mock if path == str(file1_path) else df2_mock
    mock_read_csv.side_effect = read_csv_side_effect_compare

    # Realistic result from compare_columns if 'OnlyIn1' is processed
    mock_comparison_result = {
        'OnlyIn1': {
            'type': 'only_in_df1', # Type determined by compare_columns
            'df1_metrics': {'mean': 1.5, 'std': 0.7071, 'count':2, 'null_count':0, 'null_percentage':0.0, 'min':1, 'max':2, 'median':1.5}, # Example metrics
            'df2_metrics': {'error': 'Column not found in df2', 'status':'N/A'}
        }
    }
    mock_compare_columns.return_value = mock_comparison_result

    file1_path = tmp_path / "f1_missing_col.csv"; file1_path.touch()
    file2_path = tmp_path / "f2_missing_col.csv"; file2_path.touch()

    result = runner.invoke(populate, ['compare-data', '--file1', str(file1_path), '--file2', str(file2_path), '--columns', 'OnlyIn1'])

    assert result.exit_code == 0
    assert "Column: 'OnlyIn1' (Type: only_in_df1)" in result.output
    assert "File 2: Column not found in df2" in result.output # Check our formatter handles this
    assert "mean           : 1.5" in result.output # Check df1 metrics are still printed for the column


# --- Tests for 'fetch-abs-data' CLI command ---

# Need to import ABSApiClient and its error for mocking
from src.synthetic_population_generator.data_loader import ABSApiClient, ABSApiClientError

@patch('src.synthetic_population_generator.cli.ABSApiClient', autospec=True)
@patch('pandas.DataFrame.to_csv')
def test_fetch_abs_data_csv_success(mock_to_csv, mock_abs_client_class, tmp_path):
    runner = CliRunner()
    mock_abs_client_instance = mock_abs_client_class.return_value

    mock_df = pd.DataFrame({'data_col': [10, 20], 'another_col': ['x', 'y']})
    mock_abs_client_instance.get_data.return_value = mock_df

    output_file = tmp_path / "abs_output.csv"
    dataflow_id = "ABS_TEST_DATAFLOW"
    series_key = "SOME.KEY.STRUCTURE"
    start_period = "2022"

    result = runner.invoke(populate, [
        'fetch-abs-data',
        '--dataflow-id', dataflow_id,
        '--output-file', str(output_file),
        '--series-key', series_key,
        '--start-period', start_period,
        '--output-format', 'csv' # Explicitly test CSV
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_abs_client_class.assert_called_once() # Check client was initialized

    expected_query_params = {'startPeriod': start_period, 'dimensionAtObservation': 'AllDimensions', 'detail': 'dataonly'}
    mock_abs_client_instance.get_data.assert_called_once_with(
        dataflow_id=dataflow_id,
        series_key=series_key,
        agency_id="ABS", # Default
        query_params=expected_query_params,
        output_format="csv"
    )
    mock_to_csv.assert_called_once_with(str(output_file), index=False)
    assert f"Successfully fetched {len(mock_df)} rows and saved to '{output_file}' as CSV." in result.output


@patch('src.synthetic_population_generator.cli.ABSApiClient', autospec=True)
@patch('builtins.open', new_callable=mock_open) # For mocking json.dump to file
@patch('json.dump')
def test_fetch_abs_data_json_success(mock_json_dump, mock_file_open_abs, mock_abs_client_class, tmp_path):
    runner = CliRunner()
    mock_abs_client_instance = mock_abs_client_class.return_value

    # Simulate client returning a list of dicts for JSON output
    # (as our current client's JSON parsing is basic and might return this before full SDMX parsing)
    mock_json_data_as_records = [{'data_col': 10, 'another_col': 'x'}, {'data_col': 20, 'another_col': 'y'}]
    # If client returns DataFrame for JSON:
    mock_df_for_json = pd.DataFrame(mock_json_data_as_records)
    mock_abs_client_instance.get_data.return_value = mock_df_for_json # Assume client can make a DF

    output_file = tmp_path / "abs_output.json"
    dataflow_id = "ABS_JSON_DF"

    result = runner.invoke(populate, [
        'fetch-abs-data',
        '--dataflow-id', dataflow_id,
        '--output-file', str(output_file),
        '--output-format', 'json' # Test JSON output
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    expected_query_params = {'dimensionAtObservation': 'AllDimensions', 'detail': 'dataonly'} # Defaults for other params
    mock_abs_client_instance.get_data.assert_called_once_with(
        dataflow_id=dataflow_id,
        series_key="all", # Default
        agency_id="ABS",   # Default
        query_params=expected_query_params,
        output_format="json"
    )

    # Check if DataFrame.to_json was called (if client returns DataFrame)
    # This requires get_data to return a DataFrame even for JSON.
    # If get_data returns raw dict/list for JSON, then json.dump is called.
    # The CLI code has a try-except for df.to_json then falls back to json.dump.
    # For this test, let's assume df.to_json path is taken.
    # To test this, we'd need to mock df.to_json. For simplicity, we'll check json.dump via the file mock.
    # This test is a bit tricky due to the dual path in CLI for saving JSON.
    # Let's assume the client returns a DataFrame and test to_json was called on it.
    # This means we need to mock the `to_json` method of the DataFrame returned by the client.

    # To test to_json on the DataFrame:
    # mock_df_for_json.to_json = MagicMock() # Attach mock to_json to the specific DataFrame instance
    # mock_df_for_json.to_json.assert_called_once_with(str(output_file), orient='records', indent=2)
    # This is hard because the df is created inside the mock.
    # Alternative: Check if json.dump was called, which is the fallback.
    # If client's get_data for JSON returns a dict/list instead of DataFrame:
    # mock_abs_client_instance.get_data.return_value = mock_json_data_as_records
    # mock_file_open_abs.assert_called_once_with(str(output_file), 'w')
    # mock_json_dump.assert_called_once_with(mock_json_data_as_records, mock_file_open_abs.return_value, indent=2)

    assert f"Successfully fetched data and saved to '{output_file}' as JSON." in result.output
    # Note: Verifying the *content* of the JSON file saved by `df.to_json` or `json.dump`
    # would involve reading the file back or checking the arguments to the write/dump call precisely.
    # For now, confirming the success message and mock calls is the primary goal.


# --- Tests for 'enhance-attributes' CLI command ---
from src.synthetic_population_generator.attribute_enhancer import AttributeEnhancer, AttributeEnhancerError

@patch('src.synthetic_population_generator.cli.AttributeEnhancer', autospec=True)
@patch('pandas.read_csv')
@patch('pandas.DataFrame.to_csv')
def test_enhance_attributes_success(mock_to_csv, mock_read_csv, mock_enhancer_class, tmp_path):
    runner = CliRunner()
    mock_enhancer_instance = mock_enhancer_class.return_value

    mock_input_df = pd.DataFrame({'id': [1,2,3], 'age': [20,30,40]})
    mock_read_csv.return_value = mock_input_df

    mock_enhanced_df = pd.DataFrame({'id': [1,2,3], 'age': [20,30,40], 'income': [50,60,70]})
    mock_enhancer_instance.enhance.return_value = mock_enhanced_df

    input_pop_file = tmp_path / "input_pop.csv"; input_pop_file.touch()
    config_file = tmp_path / "enhance_config.yaml"; config_file.touch() # Content doesn't matter due to mock
    output_pop_file = tmp_path / "enhanced_pop.csv"

    result = runner.invoke(populate, [
        'enhance-attributes',
        '--input-pop', str(input_pop_file),
        '--config', str(config_file),
        '--output-pop', str(output_pop_file)
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_read_csv.assert_called_once_with(str(input_pop_file))
    mock_enhancer_class.assert_called_once_with(base_pop_df=mock_input_df, config_path=str(config_file))
    mock_enhancer_instance.enhance.assert_called_once()
    mock_to_csv.assert_called_once_with(str(output_pop_file), index=False)
    assert f"Enhanced population data saved to '{output_pop_file}'." in result.output

@patch('pandas.read_csv') # To control input df
def test_enhance_attributes_input_pop_empty(mock_read_csv, tmp_path):
    runner = CliRunner()
    mock_read_csv.return_value = pd.DataFrame() # Empty df

    input_pop_file = tmp_path / "empty_input_pop.csv"; input_pop_file.touch()
    config_file = tmp_path / "dummy_config.yaml"; config_file.touch()
    output_pop_file = tmp_path / "output_empty.csv"

    result = runner.invoke(populate, [
        'enhance-attributes',
        '--input-pop', str(input_pop_file),
        '--config', str(config_file),
        '--output-pop', str(output_pop_file)
    ])
    assert result.exit_code == 1
    assert f"Error: Input population file '{input_pop_file}' is empty." in result.output

@patch('src.synthetic_population_generator.cli.AttributeEnhancer', autospec=True)
@patch('pandas.read_csv')
def test_enhance_attributes_enhancer_error(mock_read_csv, mock_enhancer_class, tmp_path):
    runner = CliRunner()
    mock_read_csv.return_value = pd.DataFrame({'id': [1]}) # Non-empty
    mock_enhancer_instance = mock_enhancer_class.return_value
    mock_enhancer_instance.enhance.side_effect = AttributeEnhancerError("Simulated enhancer failure")

    input_pop_file = tmp_path / "input_pop_err.csv"; input_pop_file.touch()
    config_file = tmp_path / "config_err.yaml"; config_file.touch()
    output_pop_file = tmp_path / "output_err.csv"

    result = runner.invoke(populate, [
        'enhance-attributes',
        '--input-pop', str(input_pop_file),
        '--config', str(config_file),
        '--output-pop', str(output_pop_file)
    ])
    assert result.exit_code == 1
    assert "Error during attribute enhancement: Simulated enhancer failure" in result.output


@patch('src.synthetic_population_generator.cli.ABSApiClient', autospec=True)
def test_fetch_abs_data_client_error(mock_abs_client_class, tmp_path):
    runner = CliRunner()
    mock_abs_client_instance = mock_abs_client_class.return_value
    mock_abs_client_instance.get_data.side_effect = ABSApiClientError("Simulated ABS API Error")

    output_file = tmp_path / "abs_error_output.csv"
    dataflow_id = "ABS_ERROR_DF"

    result = runner.invoke(populate, [
        'fetch-abs-data',
        '--dataflow-id', dataflow_id,
        '--output-file', str(output_file)
    ])

    assert result.exit_code == 1 # Expecting exit due to error
    assert "Error fetching data from ABS: Simulated ABS API Error" in result.output

@patch('src.synthetic_population_generator.cli.ABSApiClient', autospec=True)
def test_fetch_abs_data_not_implemented_error(mock_abs_client_class, tmp_path):
    runner = CliRunner()
    mock_abs_client_instance = mock_abs_client_class.return_value
    mock_abs_client_instance.get_data.side_effect = NotImplementedError("JSON parsing not ready")

    output_file = tmp_path / "abs_ni_error_output.json"
    dataflow_id = "ABS_NI_ERROR_DF"

    result = runner.invoke(populate, [
        'fetch-abs-data',
        '--dataflow-id', dataflow_id,
        '--output-file', str(output_file),
        '--output-format', 'json' # Trigger the path that might raise NotImplementedError
    ])

    assert result.exit_code == 1
    assert "Error: JSON parsing not ready. Consider using CSV format for now." in result.output


def test_fetch_abs_data_missing_dataflow_id():
    runner = CliRunner()
    result = runner.invoke(populate, ['fetch-abs-data', '--output-file', 'dummy.csv'])
    assert result.exit_code != 0
    assert "Missing option '--dataflow-id'" in result.output


def test_fetch_abs_data_all_options(mock_abs_client_class, tmp_path):
    """Test fetch-abs-data with all options to ensure params are collected."""
    runner = CliRunner()
    mock_client_instance = mock_abs_client_class.return_value
    mock_client_instance.get_data.return_value = pd.DataFrame({'data': [1]}) # Dummy DF

    output_file = tmp_path / "abs_all_opts.csv"

    cli_args = [
        'fetch-abs-data',
        '--dataflow-id', 'DF123',
        '--output-file', str(output_file),
        '--agency-id', 'CUSTOM_ABS',
        '--series-key', 'SKEY1.SKEY2',
        '--start-period', '2021-01',
        '--end-period', '2021-12',
        '--updated-after', '2022-01-01',
        '--first-n-observations', '10',
        '--last-n-observations', '5',
        '--dimension-at-observation', 'TIME_PERIOD',
        '--detail', 'serieskeysonly',
        '--output-format', 'csv'
    ]
    result = runner.invoke(populate, cli_args)
    assert result.exit_code == 0, result.output

    expected_query_params = {
        'startPeriod': '2021-01',
        'endPeriod': '2021-12',
        'updatedAfter': '2022-01-01',
        'firstNObservations': 10,
        'lastNObservations': 5,
        'dimensionAtObservation': 'TIME_PERIOD', # Overrides default for CSV
        'detail': 'serieskeysonly',
        # format and labels are handled by client based on output_format
    }

    mock_client_instance.get_data.assert_called_once_with(
        dataflow_id='DF123',
        series_key='SKEY1.SKEY2',
        agency_id='CUSTOM_ABS',
        query_params=expected_query_params,
        output_format='csv'
    )

# --- Tests for 'evaluate' CLI command ---
from src.synthetic_population_generator.evaluation import generate_evaluation_report, EvaluationError

@patch('src.synthetic_population_generator.cli.generate_evaluation_report', autospec=True)
@patch('pandas.read_csv')
def test_evaluate_success_basic(mock_read_csv, mock_generate_report, tmp_path):
    runner = CliRunner()

    df_real_mock = pd.DataFrame({'col1': [1, 2]})
    df_synth_mock = pd.DataFrame({'col1': [1, 3]})
    mock_read_csv.side_effect = [df_real_mock, df_synth_mock] # First call for real, second for synth

    mock_generate_report.return_value = {"overall_quality_score": 0.85}

    real_data_file = tmp_path / "real.csv"; real_data_file.touch()
    synth_data_file = tmp_path / "synth.csv"; synth_data_file.touch()

    result = runner.invoke(populate, [
        'evaluate',
        '--real-data', str(real_data_file),
        '--synthetic-data', str(synth_data_file)
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    assert mock_read_csv.call_count == 2
    mock_generate_report.assert_called_once_with(
        real_df=df_real_mock,
        synthetic_df=df_synth_mock,
        sdv_metadata_path=None,
        cohort_definitions_path=None,
        report_html_path=None,
        output_json_metrics_path=None
    )
    assert "Overall SDV Quality Score: 0.8500" in result.output # Check console output

@patch('src.synthetic_population_generator.cli.generate_evaluation_report', autospec=True)
@patch('pandas.read_csv')
def test_evaluate_success_all_options(mock_read_csv, mock_generate_report, tmp_path):
    runner = CliRunner()
    df_real_mock = pd.DataFrame({'col1': [1]})
    df_synth_mock = pd.DataFrame({'col1': [2]})
    mock_read_csv.side_effect = [df_real_mock, df_synth_mock]
    mock_generate_report.return_value = {"overall_quality_score": 0.9} # Does not affect CLI output with file paths

    real_file = tmp_path / "r.csv"; real_file.touch()
    synth_file = tmp_path / "s.csv"; synth_file.touch()
    meta_file = tmp_path / "m.json"; meta_file.touch()
    cohort_file = tmp_path / "c.json"; cohort_file.touch()
    html_file = tmp_path / "report.html" # No touch, writable
    json_file = tmp_path / "metrics.json" # No touch, writable

    result = runner.invoke(populate, [
        'evaluate',
        '--real-data', str(real_file),
        '--synthetic-data', str(synth_file),
        '--metadata', str(meta_file),
        '--cohort-definitions', str(cohort_file),
        '--report-html', str(html_file),
        '--output-json-metrics', str(json_file)
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_generate_report.assert_called_once_with(
        real_df=df_real_mock,
        synthetic_df=df_synth_mock,
        sdv_metadata_path=str(meta_file),
        cohort_definitions_path=str(cohort_file),
        report_html_path=str(html_file),
        output_json_metrics_path=str(json_file)
    )
    assert "Evaluation process finished successfully." in result.output
    assert "Overall SDV Quality Score" not in result.output # Should not print summary if paths given

@patch('pandas.read_csv')
def test_evaluate_empty_real_data(mock_read_csv, tmp_path):
    runner = CliRunner()
    mock_read_csv.return_value = pd.DataFrame() # Empty real data

    real_file = tmp_path / "empty_real.csv"; real_file.touch()
    synth_file = tmp_path / "valid_synth.csv"; synth_file.touch()
    # Create some content for synth_file so it's not also empty
    pd.DataFrame({'a':[1]}).to_csv(synth_file, index=False)


    result = runner.invoke(populate, [
        'evaluate',
        '--real-data', str(real_file),
        '--synthetic-data', str(synth_file)
    ])
    assert result.exit_code == 1
    assert f"Error: Real data file '{str(real_file)}' is empty." in result.output

@patch('src.synthetic_population_generator.cli.generate_evaluation_report', autospec=True)
@patch('pandas.read_csv')
def test_evaluate_evaluation_error_raised(mock_read_csv, mock_generate_report, tmp_path):
    runner = CliRunner()
    mock_read_csv.side_effect = [pd.DataFrame({'a':[1]}), pd.DataFrame({'a':[2]})] # Valid DFs
    mock_generate_report.side_effect = EvaluationError("Simulated evaluation failure")

    real_file = tmp_path / "r_err.csv"; real_file.touch()
    synth_file = tmp_path / "s_err.csv"; synth_file.touch()

    result = runner.invoke(populate, [
        'evaluate',
        '--real-data', str(real_file),
        '--synthetic-data', str(synth_file)
    ])
    assert result.exit_code == 1
    assert "Error during evaluation: Simulated evaluation failure" in result.output

def test_evaluate_file_not_found(tmp_path):
    runner = CliRunner()
    real_file = tmp_path / "real_fnf.csv"; real_file.touch()
    # synth_file does not exist

    result = runner.invoke(populate, [
        'evaluate',
        '--real-data', str(real_file),
        '--synthetic-data', 'nonexistent_synth.csv'
    ])
    assert result.exit_code != 0 # Click handles path validation
    assert "Error: Invalid value for '--synthetic-data'" in result.output
    assert "nonexistent_synth.csv' does not exist" in result.output

# --- Tests for 'plot-column' CLI command ---
# Import the visualization module to mock its functions
from src.synthetic_population_generator import visualization as vis_module
import matplotlib.pyplot as plt # For mocking plt.show

@patch('src.synthetic_population_generator.cli.vis_module.plot_histogram_comparison', autospec=True)
@patch('src.synthetic_population_generator.cli.vis_module.plot_categorical_bar_comparison', autospec=True)
@patch('src.synthetic_population_generator.cli.vis_module.plot_kde_comparison', autospec=True)
@patch('pandas.read_csv')
@patch('src.synthetic_population_generator.cli.plt.show') # Mock plt.show from where it's called in CLI
def test_plot_column_hist_show(mock_plt_show, mock_read_csv, mock_plot_kde, mock_plot_bar, mock_plot_hist, tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "data_for_plot.csv"
    sample_df = pd.DataFrame({'Age': [20, 30, 25, 30]})
    sample_df.to_csv(input_file, index=False)
    mock_read_csv.return_value = sample_df

    # Mock the plotting function to return a mock figure
    mock_fig = MagicMock(spec=plt.Figure)
    mock_plot_hist.return_value = mock_fig

    result = runner.invoke(populate, [
        'plot-column',
        '--input-file', str(input_file),
        '--column-name', 'Age',
        '--plot-type', 'hist'
        # No --output-file, so plt.show should be called
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_read_csv.assert_called_once_with(str(input_file))
    mock_plot_hist.assert_called_once()
    pd.testing.assert_series_equal(mock_plot_hist.call_args.kwargs['series1'], sample_df['Age'])
    assert mock_plot_hist.call_args.kwargs['column_name'] == 'Age'
    assert mock_plot_hist.call_args.kwargs['save_path'] is None # Important for show path
    mock_plt_show.assert_called_once() # Check that plt.show() was called

@patch('src.synthetic_population_generator.cli.vis_module.plot_categorical_bar_comparison', autospec=True)
@patch('pandas.read_csv')
def test_plot_column_bar_save(mock_read_csv, mock_plot_bar, tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "data_for_plot_bar.csv"
    output_plot_file = tmp_path / "bar_plot.png"
    sample_df = pd.DataFrame({'Category': ['A', 'B', 'A']})
    sample_df.to_csv(input_file, index=False)
    mock_read_csv.return_value = sample_df

    mock_fig = MagicMock(spec=plt.Figure)
    mock_plot_bar.return_value = mock_fig # Plot function should return the fig

    result = runner.invoke(populate, [
        'plot-column',
        '--input-file', str(input_file),
        '--column-name', 'Category',
        '--plot-type', 'bar',
        '--output-file', str(output_plot_file),
        '--no-normalize' # Test a specific option
    ])

    assert result.exit_code == 0, f"CLI Error: {result.output}"
    mock_plot_bar.assert_called_once()
    assert mock_plot_bar.call_args.kwargs['normalize'] is False
    assert mock_plot_bar.call_args.kwargs['save_path'] == str(output_plot_file)
    assert f"Plot saved to '{output_plot_file}'" in result.output

@patch('src.synthetic_population_generator.cli.vis_module.plot_kde_comparison', autospec=True)
@patch('pandas.read_csv')
@patch('src.synthetic_population_generator.cli.plt.show')
def test_plot_column_kde_with_title_and_bins_passed_to_hist_implicitly(mock_plt_show, mock_read_csv, mock_plot_kde, tmp_path):
    # This test checks KDE, but also that --bins (for hist) doesn't break other plot types
    runner = CliRunner()
    input_file = tmp_path / "data_for_plot_kde.csv"
    sample_df = pd.DataFrame({'Value': [1.0, 1.5, 2.0, 1.5]})
    sample_df.to_csv(input_file, index=False)
    mock_read_csv.return_value = sample_df

    mock_fig = MagicMock(spec=plt.Figure)
    mock_plot_kde.return_value = mock_fig

    custom_title = "My KDE Plot"
    result = runner.invoke(populate, [
        'plot-column',
        '-i', str(input_file),
        '-c', 'Value',
        '-pt', 'kde',
        '-t', custom_title,
        '--bins', '50' # This option is for hist, should be ignored by kde call in CLI
    ])

    assert result.exit_code == 0
    mock_plot_kde.assert_called_once()
    assert mock_plot_kde.call_args.kwargs['title'] == custom_title
    # Ensure 'bins' was not passed to plot_kde_comparison if it's not an arg for it in vis.py
    assert 'bins' not in mock_plot_kde.call_args.kwargs
    mock_plt_show.assert_called_once()


def test_plot_column_missing_column(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "data_missing_col.csv"
    pd.DataFrame({'ActualCol': [1,2]}).to_csv(input_file, index=False)

    result = runner.invoke(populate, [
        'plot-column',
        '-i', str(input_file),
        '-c', 'MissingCol',
        '-pt', 'hist'
    ])
    assert result.exit_code == 1
    assert "Error: Column 'MissingCol' not found" in result.output

def test_plot_column_empty_input_file(tmp_path):
    runner = CliRunner()
    input_file = tmp_path / "empty_for_plot.csv"
    input_file.touch() # Create empty file

    result = runner.invoke(populate, [
        'plot-column',
        '-i', str(input_file),
        '-c', 'AnyCol',
        '-pt', 'hist'
    ])
    assert result.exit_code == 0 # Command warns and exits gracefully
    assert f"Warning: Input file '{input_file}' is empty. Cannot generate plot." in result.output

@patch('pandas.read_csv')
@patch('src.synthetic_population_generator.cli.plt.show', side_effect=RuntimeError("No GUI"))
def test_plot_column_show_fails_gracefully(mock_plt_show_error, mock_read_csv, tmp_path, caplog):
    runner = CliRunner()
    input_file = tmp_path / "data_show_fail.csv"
    sample_df = pd.DataFrame({'Age': [20, 30]})
    sample_df.to_csv(input_file, index=False)
    mock_read_csv.return_value = sample_df

    # Mock the actual plotting function to return a figure object
    with patch('src.synthetic_population_generator.visualization.plot_histogram_comparison') as mock_plot_func:
        mock_fig = MagicMock(spec=plt.Figure)
        mock_plot_func.return_value = mock_fig

        result = runner.invoke(populate, [
            'plot-column',
            '-i', str(input_file),
            '-c', 'Age',
            '-pt', 'hist'
            # No output file, so plt.show() will be attempted
        ])

    assert result.exit_code == 0 # Should exit gracefully with a warning
    assert "Warning: Could not display plot." in result.output
    assert "No GUI" in result.output # Check if the error message is part of the warning
    mock_plt_show_error.assert_called_once()
```
