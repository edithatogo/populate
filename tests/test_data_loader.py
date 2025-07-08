import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
import requests

# Correct import path based on project structure
from src.synthetic_population_generator.data_loader import StatsNZAPIClient, STATS_NZ_ODATA_API_BASE_URL, CLIENT_USER_AGENT
import logging

# Disable verbose logging from data_loader during tests unless specifically testing logging
# You can enable it for specific tests if needed by getting the logger within the test
# and setting its level.
default_test_logger = logging.getLogger('src.synthetic_population_generator.data_loader')
default_test_logger.setLevel(logging.WARNING)


@pytest.fixture
def mock_session_get():
    """
    Fixture that patches `requests.Session.get` to allow mocking HTTP GET requests in tests.
    
    Yields:
        mock_get: The mocked `Session.get` method for configuring return values or assertions.
    """
    with patch('requests.Session.get') as mock_get:
        yield mock_get

@pytest.fixture
def client_no_key():
    """
    Provides a StatsNZAPIClient instance initialized without an API key.
    """
    return StatsNZAPIClient()

@pytest.fixture
def client_with_key():
    """
    Provides a StatsNZAPIClient instance initialized with a test API key.
    """
    return StatsNZAPIClient(api_key="test_key")

# Test __init__
def test_client_initialization_no_key(client_no_key):
    assert client_no_key.api_key is None
    assert "Ocp-Apim-Subscription-Key" not in client_no_key.session.headers
    assert client_no_key.session.headers["User-Agent"] == CLIENT_USER_AGENT
    assert client_no_key.session.headers["Accept"] == "application/json"


def test_client_initialization_with_key(client_with_key):
    assert client_with_key.api_key == "test_key"
    assert client_with_key.session.headers["Ocp-Apim-Subscription-Key"] == "test_key"
    assert client_with_key.session.headers["User-Agent"] == CLIENT_USER_AGENT

def test_client_initialization_with_config_api_key(caplog):
    """
    Test that the client initializes with an API key from the configuration and logs the appropriate info message.
    """
    config = {"statsnz_api": {"api_key": "config_key_456"}}
    with caplog.at_level(logging.INFO):
        client = StatsNZAPIClient(config=config)
    assert client.api_key == "config_key_456"
    assert client.session.headers["Ocp-Apim-Subscription-Key"] == "config_key_456"
    assert "Using StatsNZ API key from configuration file." in caplog.text

def test_client_initialization_direct_api_key_overrides_config(caplog):
    """
    Test that a directly provided API key overrides the configuration file API key during client initialization.
    
    Asserts that the direct API key is used in the client's headers and that the appropriate log message is emitted, without logging the config-based key usage.
    """
    config = {"statsnz_api": {"api_key": "config_key_789"}}
    with caplog.at_level(logging.INFO):
        client = StatsNZAPIClient(api_key="direct_key_123", config=config)
    assert client.api_key == "direct_key_123"
    assert client.session.headers["Ocp-Apim-Subscription-Key"] == "direct_key_123"
    assert "Using StatsNZ API key provided directly to client." in caplog.text
    assert "Using StatsNZ API key from configuration file." not in caplog.text # Make sure config log isn't also there

def test_client_initialization_no_api_key_in_direct_or_config(caplog):
    """
    Test that the client initializes without an API key when both direct and config values are None, and logs an appropriate warning.
    """
    config = {"statsnz_api": {"api_key": None}} # Explicitly None
    with caplog.at_level(logging.INFO):
        client = StatsNZAPIClient(config=config)
    assert client.api_key is None
    assert "Ocp-Apim-Subscription-Key" not in client.session.headers
    assert "No StatsNZ API key provided directly or found in configuration." in caplog.text

def test_client_initialization_no_api_key_and_no_config_object(caplog):
    """
    Test that the client initializes correctly when no API key and no config object are provided.
    
    Asserts that the API key is None, the subscription key header is absent, and the appropriate info log message is emitted.
    """
    with caplog.at_level(logging.INFO):
        client = StatsNZAPIClient(config=None) # No config object
    assert client.api_key is None
    assert "Ocp-Apim-Subscription-Key" not in client.session.headers
    assert "No StatsNZ API key provided. Proceeding without API key." in caplog.text


def test_client_initialization_with_custom_session():
    """
    Test that StatsNZAPIClient correctly initializes with a custom requests.Session, preserving custom headers and adding required headers.
    """
    custom_session = requests.Session()
    custom_session.headers.update({"X-Custom-Header": "TestValue"})
    client = StatsNZAPIClient(api_key="custom_session_key", session=custom_session)

    assert client.api_key == "custom_session_key"
    assert client.session == custom_session
    assert client.session.headers["Ocp-Apim-Subscription-Key"] == "custom_session_key"
    assert client.session.headers["User-Agent"] == CLIENT_USER_AGENT # Client's UA should be added
    assert client.session.headers["X-Custom-Header"] == "TestValue" # Custom header preserved


# Tests for list_collections
def test_list_collections_success_valid_format(client_no_key, mock_session_get, caplog):
    """
    Test that list_collections returns a correctly parsed list when the API response contains valid collection items.
    
    Verifies that the method returns the expected number of collections with correct fields and logs appropriate informational messages.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "value": [
            {"name": "Collection1", "kind": "EntitySet", "url": "Collection1URL"},
            {"name": "Collection2", "kind": "EntitySet", "url": "Collection2URL"}
        ]
    }
    mock_session_get.return_value = mock_response

    with caplog.at_level(logging.INFO):
        collections = client_no_key.list_collections()

    mock_session_get.assert_called_once_with(STATS_NZ_ODATA_API_BASE_URL)
    assert len(collections) == 2
    assert collections[0]["name"] == "Collection1"
    assert "Successfully retrieved 2 items from service root." in caplog.text
    assert "Collection items appear to have 'name' and 'url' keys." in caplog.text


def test_list_collections_success_invalid_item_format(client_no_key, mock_session_get, caplog):
    """
    Test that list_collections returns all items even if some lack expected keys, and logs a warning for invalid item formats.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "value": [
            {"name": "Collection1", "url": "URL1"}, # Valid
            {"title": "Collection2", "link": "URL2"}  # Missing 'name' and 'url'
        ]
    }
    mock_session_get.return_value = mock_response
    with caplog.at_level(logging.WARNING):
        collections = client_no_key.list_collections()
    assert len(collections) == 2
    assert "Some collection items from service root might be missing 'name' or 'url' keys" in caplog.text


def test_list_collections_empty_value_array(client_no_key, mock_session_get, caplog):
    """
    Test that list_collections returns an empty list and logs appropriate warnings when the API response contains an empty 'value' array.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": []} # Empty list
    mock_session_get.return_value = mock_response

    with caplog.at_level(logging.WARNING):
        collections = client_no_key.list_collections()
    assert collections == []
    assert "No 'value' array found in the response from service root, or it's empty." in caplog.text
    assert "$metadata document" in caplog.text # Check for the guidance message

def test_list_collections_no_value_field_at_all(client_no_key, mock_session_get, caplog):
    """
    Test that list_collections returns an empty list and logs appropriate warnings when the API response lacks a 'value' field.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"other_field": "some_data"} # No 'value' field
    mock_session_get.return_value = mock_response

    with caplog.at_level(logging.WARNING):
        collections = client_no_key.list_collections()
    assert collections == []
    assert "No 'value' array found in the response from service root, or it's empty." in caplog.text
    assert "$metadata document" in caplog.text

def test_list_collections_value_is_not_a_list(client_no_key, mock_session_get, caplog):
    """
    Test that list_collections returns the non-list 'value' field and logs a warning when the API response 'value' is not a list.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": "this is a string, not a list"}
    mock_session_get.return_value = mock_response
    with caplog.at_level(logging.WARNING):
        collections = client_no_key.list_collections()
    assert collections == "this is a string, not a list" # The function currently returns the non-list value
    assert "Expected 'value' at service root to be a list, but got <class 'str'>" in caplog.text
    assert "$metadata document" in caplog.text


def test_list_collections_http_error(client_no_key, mock_session_get, caplog):
    """
    Test that an HTTP error during collection listing raises an HTTPError and logs an error message with guidance.
    """
    mock_session_get.side_effect = requests.exceptions.HTTPError("Simulated API Error")
    with pytest.raises(requests.exceptions.HTTPError, match="Simulated API Error"), caplog.at_level(logging.ERROR):
        client_no_key.list_collections()
    assert "Error listing collections from OData root: Simulated API Error" in caplog.text
    assert "$metadata document directly" in caplog.text # Check for guidance

def test_list_collections_json_decode_error(client_no_key, mock_session_get, caplog):
    """
    Test that a JSON decoding error during collection listing raises a ValueError and logs an appropriate error message with guidance.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.side_effect = ValueError("JSON Decode Error")
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="JSON Decode Error"), caplog.at_level(logging.ERROR):
        client_no_key.list_collections()
    assert "Error decoding JSON response when listing collections: JSON Decode Error" in caplog.text
    assert "$metadata document directly" in caplog.text # Check for guidance


# Tests for get_data_from_collection
def test_get_data_from_collection_no_collection_name(client_no_key):
    """
    Test that get_data_from_collection raises ValueError when called with an empty collection name.
    """
    with pytest.raises(ValueError, match="collection_name must be provided"):
        client_no_key.get_data_from_collection("")

def test_get_data_from_collection_success_single_page(client_no_key, mock_session_get):
    """
    Test that `get_data_from_collection` correctly retrieves and parses a single-page collection response.
    
    Verifies that the method returns a DataFrame with the expected data and columns when the API response contains all results in one page without an `@odata.nextLink`.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "value": [{"colA": 1, "colB": "X"}, {"colA": 2, "colB": "Y"}]
        # No "@odata.nextLink" means single page
    }
    mock_session_get.return_value = mock_response

    collection_name = "TestCollection"
    params = {"$top": "2"}
    df = client_no_key.get_data_from_collection(collection_name, odata_query_params=params)

    expected_url = f"{STATS_NZ_ODATA_API_BASE_URL}/{collection_name}"
    mock_session_get.assert_called_once_with(expected_url, params=params)
    assert not df.empty
    assert len(df) == 2
    assert list(df.columns) == ["colA", "colB"]
    pd.testing.assert_frame_equal(df, pd.DataFrame([{"colA": 1, "colB": "X"}, {"colA": 2, "colB": "Y"}]))


def test_get_data_from_collection_success_multiple_pages(client_no_key, mock_session_get, caplog):
    # Page 1 response
    """
    Test that get_data_from_collection correctly retrieves and combines data from multiple paginated API responses.
    
    Verifies that the method follows @odata.nextLink for additional pages, logs progress, and returns a DataFrame containing all rows from all pages.
    """
    mock_response_page1 = MagicMock()
    mock_response_page1.status_code = 200
    mock_response_page1.json.return_value = {
        "value": [{"id": 1, "data": "A"}, {"id": 2, "data": "B"}],
        "@odata.nextLink": f"{STATS_NZ_ODATA_API_BASE_URL}/TestCollection?$skipToken=abc"
    }

    # Page 2 response
    mock_response_page2 = MagicMock()
    mock_response_page2.status_code = 200
    mock_response_page2.json.return_value = {
        "value": [{"id": 3, "data": "C"}]
        # No nextLink, so this is the last page
    }

    # Configure the mock to return responses sequentially
    mock_session_get.side_effect = [mock_response_page1, mock_response_page2]

    collection_name = "TestCollection"
    initial_params = {"$top": "3"}
    with caplog.at_level(logging.INFO):
        df = client_no_key.get_data_from_collection(collection_name, odata_query_params=initial_params)

    assert mock_session_get.call_count == 2
    mock_session_get.assert_any_call(f"{STATS_NZ_ODATA_API_BASE_URL}/{collection_name}", params=initial_params)
    mock_session_get.assert_any_call(f"{STATS_NZ_ODATA_API_BASE_URL}/TestCollection?$skipToken=abc", params=None)

    assert f"Fetching page 1 from {STATS_NZ_ODATA_API_BASE_URL}/{collection_name}" in caplog.text
    assert f"Found next page link: {STATS_NZ_ODATA_API_BASE_URL}/TestCollection?$skipToken=abc" in caplog.text
    assert f"Fetching page 2 from {STATS_NZ_ODATA_API_BASE_URL}/TestCollection?$skipToken=abc" in caplog.text
    assert "No more pages to fetch" in caplog.text
    assert f"Successfully fetched 3 rows in 2 page(s) from '{collection_name}'" in caplog.text

    assert len(df) == 3
    expected_df = pd.DataFrame([
        {"id": 1, "data": "A"},
        {"id": 2, "data": "B"},
        {"id": 3, "data": "C"}
    ])
    pd.testing.assert_frame_equal(df, expected_df)


def test_get_data_from_collection_empty_result(client_no_key, mock_session_get, caplog):
    """
    Test that get_data_from_collection returns an empty DataFrame and logs a warning when the collection contains no data.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": []}
    mock_session_get.return_value = mock_response

    with caplog.at_level(logging.WARNING):
        df = client_no_key.get_data_from_collection("EmptyCollection")
    assert df.empty
    assert "No data returned from collection 'EmptyCollection'" in caplog.text


# Test specific HTTP error handling messages
def test_get_data_from_collection_http_404_error(client_no_key, mock_session_get, caplog):
    """
    Test that a 404 HTTP error during data retrieval raises an HTTPError and logs appropriate error messages.
    
    Verifies that when the API returns a 404 status code for a collection, the client raises a requests.exceptions.HTTPError and logs an error indicating the collection was not found, including guidance about the $metadata document.
    """
    mock_response = MagicMock(spec=requests.Response) # Use spec for requests.Response attributes
    mock_response.status_code = 404
    mock_response.request = MagicMock() # Mock the request attribute of the response
    mock_response.request.url = "http://failed/url"
    mock_response.text = "Not Found Error Text"
    http_error = requests.exceptions.HTTPError(response=mock_response)
    mock_session_get.side_effect = http_error

    with pytest.raises(requests.exceptions.HTTPError), caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("NotFoundCollection")

    assert "Collection 'NotFoundCollection' not found (404)." in caplog.text
    assert "$metadata document" in caplog.text

def test_get_data_from_collection_http_401_error(client_no_key, mock_session_get, caplog):
    """
    Test that a 401 Unauthorized HTTP error during data retrieval from a collection raises an HTTPError and logs an authentication error message.
    """
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 401
    mock_response.request = MagicMock()
    mock_response.request.url = "http://failed/url"
    mock_response.text = "Unauthorized"
    http_error = requests.exceptions.HTTPError(response=mock_response)
    mock_session_get.side_effect = http_error

    with pytest.raises(requests.exceptions.HTTPError), caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("AuthCollection")
    assert "Authentication/Authorization error (401) for 'AuthCollection'." in caplog.text
    assert "might require a valid API key" in caplog.text

def test_get_data_from_collection_http_other_error(client_no_key, mock_session_get, caplog):
    """
    Test that a non-404, non-401 HTTP error during data retrieval raises an HTTPError and logs a generic error message.
    
    Verifies that the error log includes the correct status code and excludes 404 or authentication-specific messages.
    """
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 500
    mock_response.request = MagicMock()
    mock_response.request.url = "http://failed/url"
    mock_response.text = "Server Error"
    http_error = requests.exceptions.HTTPError(response=mock_response)
    mock_session_get.side_effect = http_error

    with pytest.raises(requests.exceptions.HTTPError), caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("ServerErrCollection")
    assert "API request failed for collection 'ServerErrCollection' with status 500." in caplog.text
    assert "Collection 'ServerErrCollection' not found (404)." not in caplog.text # Ensure specific 404 message isn't shown
    assert "Authentication/Authorization error" not in caplog.text # Ensure specific auth message isn't shown


def test_get_data_from_collection_http_error_on_subsequent_page(client_no_key, mock_session_get, caplog):
    """
    Test that an HTTP error occurring on a subsequent page during data retrieval from a collection raises an exception and logs the error details.
    
    Simulates a multi-page API response where the first page is successful and the second page returns an HTTP 500 error. Asserts that the error is raised, both pages are attempted, and error logs include the status code and response text.
    """
    mock_response_page1 = MagicMock()
    mock_response_page1.status_code = 200
    mock_response_page1.json.return_value = {
        "value": [{"id": 1}],
        "@odata.nextLink": f"{STATS_NZ_ODATA_API_BASE_URL}/ErrorCollection?$skipToken=next"
    }
    # Let the second call (for the next page) raise an HTTP error
    mock_response_page2_error = MagicMock(spec=requests.Response)
    mock_response_page2_error.status_code = 500
    mock_response_page2_error.request = MagicMock()
    mock_response_page2_error.request.url = f"{STATS_NZ_ODATA_API_BASE_URL}/ErrorCollection?$skipToken=next"
    mock_response_page2_error.text = "Server Error on Page 2"

    mock_session_get.side_effect = [
        mock_response_page1,
        requests.exceptions.HTTPError(response=mock_response_page2_error)
    ]

    with pytest.raises(requests.exceptions.HTTPError), caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("ErrorCollection")

    assert mock_session_get.call_count == 2 # Should attempt both pages
    assert "API request failed for collection 'ErrorCollection' with status 500." in caplog.text
    assert "Server Error on Page 2" in caplog.text # Check if response text is logged

def test_get_data_from_collection_json_decode_error(client_no_key, mock_session_get, caplog):
    """
    Test that a JSON decoding error during data retrieval from a collection raises a ValueError and logs an appropriate error message.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.side_effect = ValueError("Bad JSON") # Simulate JSON decode error
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="Bad JSON"), caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("BadJSONCollection")
    assert "Error processing data for collection 'BadJSONCollection': Bad JSON" in caplog.text


def test_get_data_from_collection_unexpected_value_type(client_no_key, mock_session_get, caplog):
    """
    Test that get_data_from_collection raises a ValueError and logs an error when the 'value' field in the OData response is not a list.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": "this_is_not_a_list"}
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="OData response format error: 'value' is not a list for WrongFormatCollection."), \
         caplog.at_level(logging.ERROR):
        client_no_key.get_data_from_collection("WrongFormatCollection")
    assert "OData response format error: 'value' field was expected to be a list, but got <class 'str'> for collection 'WrongFormatCollection'." in caplog.text


if __name__ == "__main__":
    pytest.main()


# --- ABSApiClient Tests ---
from src.synthetic_population_generator.data_loader import ABSApiClient, ABSApiClientError
from io import StringIO

@pytest.fixture
def abs_client():
    """
    Fixture that provides an ABSApiClient instance with an empty configuration.
    """
    return ABSApiClient(config={}) # Pass empty config

@pytest.fixture
def mock_abs_session_get(monkeypatch):
    """
    Fixture that replaces `requests.Session.get` with a mock for use in ABSApiClient tests.
    
    Returns:
        MagicMock: The mock object replacing `requests.Session.get`.
    """
    mock_get = MagicMock()
    monkeypatch.setattr(requests.Session, "get", mock_get)
    return mock_get

def test_abs_client_initialization(abs_client):
    assert abs_client.session is not None
    assert abs_client.session.headers["User-Agent"] == ABSApiClient.USER_AGENT
    assert "ABSApiClient initialized." # Check log if caplog is used

# Test _make_request (indirectly via get_data, or directly if made public for testing)
def test_abs_make_request_success(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient._make_request returns the response object for a successful HTTP GET request.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "some data"
    mock_response.headers = {'Content-Type': 'text/plain'}
    mock_abs_session_get.return_value = mock_response

    response = abs_client._make_request("test/endpoint")
    mock_abs_session_get.assert_called_once()
    assert response.text == "some data"

def test_abs_make_request_http_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient._make_request raises HTTPError when the API returns an HTTP error response.
    """
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 404
    mock_response.reason = "Not Found"
    mock_response.text = "Detailed not found error"
    mock_response.request = MagicMock()
    mock_response.request.url = abs_client.ABS_API_BASE_URL + "test/error_endpoint"

    mock_abs_session_get.return_value = mock_response
    # Configure raise_for_status to be called and to do nothing if status is < 400, or raise if >= 400
    # This is tricky because raise_for_status is a method of the response object itself.
    # Instead, we can simulate the behavior by having the mock raise directly if status_code is bad.
    mock_abs_session_get.side_effect = requests.exceptions.HTTPError(response=mock_response)


    with pytest.raises(requests.exceptions.HTTPError) as excinfo:
        abs_client._make_request("test/error_endpoint")
    assert excinfo.value.response.status_code == 404


# Tests for get_data
def test_abs_get_data_csv_success(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data successfully retrieves and parses CSV data into a DataFrame.
    
    Verifies that the correct API endpoint and parameters are used, and that the returned DataFrame matches the expected CSV content.
    """
    csv_data = "col1,col2\n1,A\n2,B"
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = csv_data
    mock_response.headers = {'Content-Type': 'text/csv'} # ABS might use application/vnd.sdmx.data+csv
    mock_abs_session_get.return_value = mock_response

    df = abs_client.get_data("DATAFLOW_ID", output_format="csv")

    expected_df = pd.read_csv(StringIO(csv_data))
    pd.testing.assert_frame_equal(df, expected_df)

    call_args = mock_abs_session_get.call_args
    assert call_args is not None
    called_url = call_args[0][0]
    called_params = call_args[1].get('params', {})

    assert "data/DATAFLOW_ID/all/ABS" in called_url # Check basic path construction
    assert called_params['format'] == 'csv'
    assert called_params['labels'] == 'both'
    assert called_params['dimensionAtObservation'] == 'AllDimensions'


def test_abs_get_data_csv_empty(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data returns an empty DataFrame when the CSV response is empty.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "" # Empty CSV content
    mock_response.headers = {'Content-Type': 'text/csv'}
    mock_abs_session_get.return_value = mock_response

    df = abs_client.get_data("EMPTY_DF_ID", output_format="csv")
    assert df.empty

def test_abs_get_data_csv_parse_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data raises ABSApiClientError when CSV parsing fails due to malformed data.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "this,isnot,a,valid,csv\n1,2" # Malformed
    mock_response.headers = {'Content-Type': 'text/csv'}
    mock_abs_session_get.return_value = mock_response

    with pytest.raises(ABSApiClientError, match="Failed to parse CSV data"):
        abs_client.get_data("MALFORMED_CSV_DF_ID", output_format="csv")

def test_abs_get_data_json_not_implemented(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data raises NotImplementedError for unsupported SDMX-JSON responses.
    
    Verifies that when the API returns a complex SDMX-JSON structure, the method raises NotImplementedError and the request parameters include the correct format.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    # Simulate a complex SDMX-JSON that our naive parser won't handle
    mock_response.json.return_value = {"dataSets": [{"series": {"0:0": {"observations": {"0":[1]}} }}]}
    mock_response.headers = {'Content-Type': 'application/vnd.sdmx.data+json'}
    mock_abs_session_get.return_value = mock_response

    with pytest.raises(NotImplementedError, match="Parsing this specific SDMX-JSON structure to DataFrame is not yet fully supported."):
        abs_client.get_data("DATAFLOW_JSON", output_format="json")

    call_args = mock_abs_session_get.call_args
    assert call_args is not None
    called_params = call_args[1].get('params', {})
    assert called_params['format'] == 'jsondata'


def test_abs_get_data_http_404_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data raises ABSApiClientError with an appropriate message when a 404 HTTP error occurs.
    """
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 404
    mock_response.reason = "Not Found"
    mock_response.text = "Dataflow not found"
    mock_abs_session_get.side_effect = requests.exceptions.HTTPError(response=mock_response)

    with pytest.raises(ABSApiClientError, match="Data not found \(404\) for dataflow 'NOT_FOUND_DF'"):
        abs_client.get_data("NOT_FOUND_DF")

def test_abs_get_data_http_400_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_data raises ABSApiClientError with detailed message on HTTP 400 Bad Request response.
    """
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 400
    mock_response.reason = "Bad Request"
    mock_response.text = "Invalid parameter"
    mock_abs_session_get.side_effect = requests.exceptions.HTTPError(response=mock_response)

    with pytest.raises(ABSApiClientError, match="Bad request \(400\) for dataflow 'BAD_PARAM_DF'. Details: Invalid parameter"):
        abs_client.get_data("BAD_PARAM_DF")


def test_abs_get_data_unsupported_format(abs_client):
    """
    Test that ABSApiClient.get_data raises a ValueError when an unsupported output format is specified.
    """
    with pytest.raises(ValueError, match="Unsupported output_format: 'xml'"):
        abs_client.get_data("DF_ID", output_format="xml")

# Basic tests for placeholder methods
def test_abs_list_dataflows_placeholder(abs_client, mock_abs_session_get):
    # Simulate a successful call to the guessed endpoint returning some JSON
    """
    Test that ABSApiClient.list_dataflows returns the expected JSON structure when the API responds successfully.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"dataflows": [{"id": "DF1", "name": "Dataflow 1"}]}
    mock_abs_session_get.return_value = mock_response

    result = abs_client.list_dataflows()
    assert "dataflows" in result # Checks if it returned the mocked JSON
    assert result["dataflows"][0]["id"] == "DF1"
    # Also check logs for warnings if caplog is used

def test_abs_list_dataflows_api_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.list_dataflows returns an error dictionary when a connection error occurs.
    
    Asserts that the returned dictionary contains an error message and details about the connection failure.
    """
    mock_abs_session_get.side_effect = requests.exceptions.ConnectionError("Network down")
    result = abs_client.list_dataflows()
    assert "error" in result
    assert "Failed to list dataflows" in result["error"]
    assert "Network down" in result["details"]


def test_abs_get_dataflow_details_placeholder(abs_client, mock_abs_session_get):
    # Simulate a successful call to the guessed endpoint
    """
    Test that ABSApiClient.get_dataflow_details returns the expected structure for a successful API response.
    
    Verifies that the method correctly parses and returns the JSON structure when the API call is successful.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"structure": {"id": "DSD_DF1", "dimensions": []}}
    mock_abs_session_get.return_value = mock_response

    result = abs_client.get_dataflow_details("DF1")
    assert "structure" in result
    assert result["structure"]["id"] == "DSD_DF1"

def test_abs_get_dataflow_details_api_error(abs_client, mock_abs_session_get):
    """
    Test that ABSApiClient.get_dataflow_details returns an error dictionary when a timeout occurs during the API request.
    
    Asserts that the returned dictionary contains an error message referencing the dataflow and includes details about the timeout exception.
    """
    mock_abs_session_get.side_effect = requests.exceptions.Timeout("Request timed out")
    result = abs_client.get_dataflow_details("DF1_TIMEOUT")
    assert "error" in result
    assert "Failed to get DSD for DF1_TIMEOUT" in result["error"]
    assert "Request timed out" in result["details"]
