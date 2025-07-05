import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
import requests

# Correct import path based on project structure
from src.synthetic_population_generator.data_loader import StatsNZAPIClient, STATS_NZ_ODATA_API_BASE_URL
import logging

# Disable verbose logging from data_loader during tests unless specifically testing logging
logging.getLogger('src.synthetic_population_generator.data_loader').setLevel(logging.WARNING)


@pytest.fixture
def mock_session_get():
    with patch('requests.Session.get') as mock_get:
        yield mock_get

@pytest.fixture
def client_no_key():
    """StatsNZAPIClient without an API key."""
    return StatsNZAPIClient()

@pytest.fixture
def client_with_key():
    """StatsNZAPIClient with a test API key."""
    return StatsNZAPIClient(api_key="test_key")

def test_client_initialization_no_key(client_no_key):
    assert client_no_key.api_key is None
    assert "Ocp-Apim-Subscription-Key" not in client_no_key.session.headers

def test_client_initialization_with_key(client_with_key):
    assert client_with_key.api_key == "test_key"
    assert client_with_key.session.headers["Ocp-Apim-Subscription-Key"] == "test_key"

def test_list_collections_success(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "value": [
            {"name": "Collection1", "kind": "EntitySet", "url": "Collection1URL"},
            {"name": "Collection2", "kind": "EntitySet", "url": "Collection2URL"}
        ]
    }
    mock_session_get.return_value = mock_response

    collections = client_no_key.list_collections()

    mock_session_get.assert_called_once_with(STATS_NZ_ODATA_API_BASE_URL)
    assert len(collections) == 2
    assert collections[0]["name"] == "Collection1"

def test_list_collections_empty(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": []} # Empty list
    mock_session_get.return_value = mock_response
    collections = client_no_key.list_collections()
    assert collections == []

def test_list_collections_no_value_field(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"other_field": "some_data"} # No 'value'
    mock_session_get.return_value = mock_response
    collections = client_no_key.list_collections()
    assert collections == [] # Expect empty or specific handling

def test_list_collections_http_error(client_no_key, mock_session_get):
    mock_session_get.side_effect = requests.exceptions.HTTPError("API Error")
    with pytest.raises(requests.exceptions.HTTPError):
        client_no_key.list_collections()

def test_list_collections_json_decode_error(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.side_effect = ValueError("JSON Decode Error")
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="JSON Decode Error"):
        client_no_key.list_collections()


def test_get_data_from_collection_no_collection_name(client_no_key):
    with pytest.raises(ValueError, match="collection_name must be provided"):
        client_no_key.get_data_from_collection("")

def test_get_data_from_collection_success_single_page(client_no_key, mock_session_get):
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


def test_get_data_from_collection_success_multiple_pages(client_no_key, mock_session_get):
    # Page 1 response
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
    initial_params = {"$top": "3"} # This $top might be for the whole query or per page depending on API
    df = client_no_key.get_data_from_collection(collection_name, odata_query_params=initial_params)

    assert mock_session_get.call_count == 2
    # Call 1
    mock_session_get.assert_any_call(f"{STATS_NZ_ODATA_API_BASE_URL}/{collection_name}", params=initial_params)
    # Call 2 (nextLink URL, no initial_params as they are part of nextLink)
    mock_session_get.assert_any_call(f"{STATS_NZ_ODATA_API_BASE_URL}/TestCollection?$skipToken=abc", params=None)

    assert len(df) == 3
    expected_df = pd.DataFrame([
        {"id": 1, "data": "A"},
        {"id": 2, "data": "B"},
        {"id": 3, "data": "C"}
    ])
    pd.testing.assert_frame_equal(df, expected_df)


def test_get_data_from_collection_empty_result(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": []} # Empty data
    mock_session_get.return_value = mock_response

    df = client_no_key.get_data_from_collection("EmptyCollection")
    assert df.empty

def test_get_data_from_collection_http_error_on_first_page(client_no_key, mock_session_get):
    mock_session_get.side_effect = requests.exceptions.HTTPError("API Error on first page")
    with pytest.raises(requests.exceptions.HTTPError):
        client_no_key.get_data_from_collection("ErrorCollection")

def test_get_data_from_collection_http_error_on_subsequent_page(client_no_key, mock_session_get):
    mock_response_page1 = MagicMock()
    mock_response_page1.status_code = 200
    mock_response_page1.json.return_value = {
        "value": [{"id": 1}],
        "@odata.nextLink": f"{STATS_NZ_ODATA_API_BASE_URL}/ErrorCollection?$skipToken=next"
    }
    # Let the second call (for the next page) raise an error
    mock_session_get.side_effect = [mock_response_page1, requests.exceptions.HTTPError("API Error on second page")]

    with pytest.raises(requests.exceptions.HTTPError, match="API Error on second page"):
        client_no_key.get_data_from_collection("ErrorCollection")

    assert mock_session_get.call_count == 2 # Should attempt both pages

def test_get_data_from_collection_json_decode_error(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.side_effect = ValueError("Bad JSON")
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="Bad JSON"):
        client_no_key.get_data_from_collection("BadJSONCollection")

def test_get_data_from_collection_unexpected_value_type(client_no_key, mock_session_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"value": "not_a_list"} # 'value' is not a list
    mock_session_get.return_value = mock_response
    with pytest.raises(ValueError, match="OData response format error: 'value' is not a list."):
        client_no_key.get_data_from_collection("WrongFormatCollection")


if __name__ == "__main__":
    pytest.main()
