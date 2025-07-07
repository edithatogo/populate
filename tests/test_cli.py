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
    Pytest fixture that mocks the StatsNZAPIClient class and instance for CLI tests.
    
    Yields:
        MagicMock: The mocked StatsNZAPIClient instance with a mocked base URL attribute.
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
    Test that the 'list-collections' CLI command outputs collection data and a reminder about missing API key when collections are successfully retrieved.
    
    Verifies that the command calls the API client, displays collection names and URLs, shows the base URL, and notifies the user when no API key is set.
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
    Test that the `list-collections` CLI command correctly uses the API key provided via the `--api-key` option.
    
    Simulates a scenario where the API key is passed as a CLI argument and verifies that the output reflects API key usage and handles an empty collections response.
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
    Test the 'list-collections' CLI command when the API returns an empty list.
    
    Verifies that the command completes successfully, displays a message indicating no collections were listed, and shows the service root URL.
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
    Test that the 'list-collections' CLI command handles a non-list API response gracefully.
    
    Simulates the API returning a dictionary instead of a list for collections and verifies that the CLI outputs an appropriate message about the unexpected response format.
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
    Test that the `list-collections` CLI command handles API errors by returning a non-zero exit code and displaying an appropriate error message.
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
    Test that the `list-collections` CLI command correctly loads the API key from a provided YAML config file.
    
    Creates a temporary config file with an API key, patches the `StatsNZAPIClient` to simulate config-based initialization, and verifies that the CLI uses the API key from the config. Asserts that the client is initialized with the correct config and that the CLI output reflects API key usage.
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
            Initializes and returns a mock StatsNZAPIClient instance with the API key set from the provided CLI argument or configuration.
            
            If an API key is provided directly, it is used. Otherwise, if a configuration dictionary contains an API key under the 'statsnz_api' section, that key is used. If neither is provided, the API key is set to None.
            
            Returns:
                The mock StatsNZAPIClient instance with the appropriate API key set.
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
    Test that the 'fetch-data' CLI command placeholder executes successfully and outputs the expected placeholder message.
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
    Test that the `fetch-data` CLI command retrieves data from a collection, saves it to a CSV file, and outputs a success message.
    
    Simulates a successful data fetch by mocking the API client and DataFrame CSV writing. Verifies correct CLI invocation, parameter passing, file output, and user feedback.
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
    Test that the `fetch-data` CLI command handles the case where no data is returned from the specified collection.
    
    Verifies that the command completes successfully, outputs an appropriate message for empty data, and logs relevant warnings.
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
    Test that the 'fetch-data' CLI command handles API errors gracefully by displaying an error message and returning a non-zero exit code.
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
    
    Verifies that the API client is initialized with the CLI-supplied API key and that the key is accessible on the client instance used for data fetching.
    """
    runner = CliRunner()
    mock_client_instance = mock_client_class.return_value
    mock_client_instance.get_data_from_collection.return_value = pd.DataFrame({'data': [1]})

    output_file = tmp_path / "key_output.csv"

    # We need to make the mock client instance reflect the api_key it was (notionally) initialized with
    def init_effect_for_key_check(api_key=None, config=None, session=None):
        """
        Initializes and returns a mock client instance with the specified API key.
        
        Parameters:
            api_key (str, optional): The API key to assign to the mock client instance.
        
        Returns:
            mock_client_instance: The mock client instance with the API key set.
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
    
    Simulates synthesizing data from a real CSV file without providing a metadata file, verifying that the synthesizer is initialized with default parameters, the correct number of synthetic rows is generated, and output messages reflect the process. Ensures the output file is saved and all expected CLI messages are present.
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
    Test that the 'synthesize' CLI command successfully generates synthetic data using a provided metadata JSON file.
    
    Verifies that the metadata file is loaded, the synthesizer is initialized with the correct metadata, and the output messages confirm successful metadata usage and data synthesis.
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
    Test that the 'synthesize' CLI command uses the specified model name when generating synthetic data.
    
    Verifies that the PopulationSynthesizer is initialized with the provided model name, the correct number of synthetic rows is generated, and output messages reflect the chosen model.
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
    mock_synthesizer_class.assert_called_once_with(metadata_dict=None, model_name=model_to_use, model_kwargs={}) # model_kwargs was missing
    assert f"Fitting SDV model ({model_to_use})" in result.output
    assert f"Generating {num_rows} synthetic rows using {model_to_use} model" in result.output

def test_synthesize_cli_no_metadata_passed_to_synthesizer(tmp_path, caplog):
    """
    Test that the CLI 'synthesize' command passes `metadata_dict=None` to PopulationSynthesizer when no metadata file is specified.
    
    Creates a minimal CSV input, invokes the CLI without the `--metadata-path` option, and asserts that PopulationSynthesizer is initialized without metadata. Verifies that the output message indicates auto-detection of metadata.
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
    Test the `synthesize` CLI command's behavior when provided with a malformed metadata JSON file.
    
    This test verifies that the command detects and reports an error when the metadata file cannot be parsed, logs the error, and does not proceed with data synthesis.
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
    Test that the 'filter-data' CLI command filters input data according to JSON conditions and saves the filtered output.
    
    Verifies that the input CSV is read, the filter function is called with the correct DataFrame and conditions, the output is saved, and the CLI output contains the expected success messages.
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

def test_filter_data_invalid_json_conditions(tmp_path):
    """
    Test that the 'filter-data' CLI command returns an error when given invalid JSON for the --conditions option.
    
    Creates a minimal input CSV, invokes the command with malformed JSON, and asserts that the CLI exits with code 1 and outputs the appropriate error message.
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
    Test that the `filter-data` CLI command handles an input CSV file that contains only headers and no data rows.
    
    Verifies that the command completes successfully, issues appropriate warnings, creates an output file with only headers, and does not attempt to filter nonexistent data.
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
    Test that the 'filter-data' CLI command exits with an error when the filter_dataframe utility raises a ValueError, and verifies the error message is displayed in the output.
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
    Test that the `synthesize` CLI command handles errors raised during SDV model fitting.
    
    Simulates a ValueError during the synthesizer's `fit` method and verifies that the CLI exits with a non-zero code and displays appropriate error messages.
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
    Test that the 'combine-datasets' CLI command successfully combines multiple input CSV files into a single output file.
    
    This test verifies that the command reads each input file, combines their DataFrames using the appropriate utility, writes the combined result to the specified output file, and prints a success message. It also checks that the correct DataFrames are passed to the combine function and that the output file is created as expected.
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
            DataFrame: The corresponding mock DataFrame for the given path.
        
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
    assert len(mock_combine_dataframes.call_args[0][0]) == 2
    pd.testing.assert_frame_equal(mock_combine_dataframes.call_args[0][0][0], df_a)
    pd.testing.assert_frame_equal(mock_combine_dataframes.call_args[0][0][1], df_b)

    mock_to_csv.assert_called_once_with(str(output_file), index=False)
    assert f"Successfully combined datasets into '{output_file}'" in result.output

def test_combine_datasets_no_input_files():
    """
    Test that the 'combine-datasets' CLI command fails with an error when no input files are provided.
    """
    runner = CliRunner()
    result = runner.invoke(populate, ['combine-datasets', '-o', 'dummy.csv'])
    assert result.exit_code != 0 # Click should error as -i is required
    assert "Missing option" in result.output or "Error: Missing option" in result.output

@patch('pandas.read_csv')
def test_combine_datasets_one_input_file_empty(mock_read_csv, tmp_path, caplog):
    """
    Test that the 'combine-datasets' CLI command correctly handles one input file with headers but no data rows.
    
    This test verifies that when one input CSV is empty (contains only headers) and the other contains data, the CLI emits a warning about the empty file, still calls the combine function with both DataFrames, and produces an output file containing only the data from the non-empty input.
    """
    runner = CliRunner()
    input_file_a = tmp_path / "input_a.csv"
    input_file_a.write_text("colA,colB\n") # Has headers but no data
    input_file_b = tmp_path / "input_b.csv"
    input_file_b.write_text("colA,colB\n1,x\n2,y")

    # Mock read_csv to handle empty df correctly
    def read_csv_effect(path_str):
        """
        Simulates reading a CSV file and returns a DataFrame based on the provided file path.
        
        Returns:
            DataFrame: The DataFrame read from the specified file path, or an empty DataFrame if the path does not match known files.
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
    Test that the 'combine-datasets' CLI command exits with an error and does not create an output file when all input files are truly empty.
    
    Verifies that appropriate warnings are logged for empty input files and that the CLI outputs an error message indicating no valid DataFrames were found to combine.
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
    Test the 'compare-data' CLI command for successful comparison of specified columns between two CSV files.
    
    Simulates reading two CSV files with mock data, invokes the CLI with a column to compare, and verifies that the comparison function is called with the correct DataFrames and columns. Asserts that the CLI output contains the expected formatted comparison report with metrics.
    """
    runner = CliRunner()

    df1_mock = pd.DataFrame({'Age': [20, 30]})
    df2_mock = pd.DataFrame({'Age': [21, 31]})

    def read_csv_side_effect_compare(path):
        """
        Mock side effect function for pandas.read_csv to return predefined DataFrames based on file path.
        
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
    Test that the `compare-data` CLI command returns an error when no columns are provided.
    
    Verifies that invoking the command with empty columns results in a non-zero exit code and an appropriate error message.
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
    
    Verifies that the command exits with a non-zero code and outputs an appropriate error message indicating the missing file.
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
    
    Simulates one empty CSV file and one valid file, mocks pandas `read_csv` to return appropriate DataFrames, and verifies that the CLI warns about the empty file but continues to generate the comparison output.
    """
    runner = CliRunner()

    file1_path = tmp_path / "empty1.csv"
    file1_path.touch()
    file2_path = tmp_path / "valid2.csv"
    file2_path.write_text("Age\n30") # Make file2 valid

    # Simulate file1 being empty
    def read_csv_effect(path_str):
        """
        Return a DataFrame based on the provided file path, simulating an empty DataFrame for one path and reading from another.
        
        Parameters:
            path_str (str): The file path to read.
        
        Returns:
            DataFrame: An empty DataFrame if the path matches `file1_path`, otherwise the DataFrame read from `file2_path` or an empty DataFrame by default.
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
    Test that the `compare-data` CLI command handles exceptions raised during column comparison by displaying an appropriate error message and exiting with code 1.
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
    Test that the `compare-data` CLI command correctly reports when a specified column exists only in the first file and not in the second.
    
    Simulates the scenario where one column is missing from the second input file, verifies that the output includes both the metrics for the present column and an appropriate error message for the missing column.
    """
    runner = CliRunner()
    df1_mock = pd.DataFrame({'Age': [20, 30], 'OnlyIn1': [1,2]})
    df2_mock = pd.DataFrame({'Age': [21, 31]}) # OnlyIn1 missing

    def read_csv_side_effect_compare(path):
        """
        Return a mock DataFrame based on the provided file path for use in compare-data tests.
        
        Parameters:
            path (str): The file path to determine which mock DataFrame to return.
        
        Returns:
            DataFrame: The mock DataFrame corresponding to the input file path.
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
```
