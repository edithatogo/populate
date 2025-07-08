# This module will handle interactions with the Statistics NZ API.
import requests
import pandas as pd
import logging

STATS_NZ_ODATA_API_BASE_URL = "https://api.stats.govt.nz/opendata/v1"
CLIENT_USER_AGENT = "PopuLateSyntheticPopulationGenerator/0.1.0"
logger = logging.getLogger(__name__)

class StatsNZAPIClient:
    def __init__(self, api_key: str = None, session: requests.Session = None, config: dict = None):
        """
        Initialize a StatsNZ OData API client with optional API key, session, and configuration.
        
        If both an API key and a config dictionary are provided, the direct API key takes precedence. Sets up HTTP headers for authenticated or unauthenticated requests and prepares a requests session for API communication.
        """
        resolved_api_key = api_key # Direct api_key takes precedence

        if resolved_api_key is None and config:
            resolved_api_key = config.get("statsnz_api", {}).get("api_key")
            if resolved_api_key:
                logger.info("Using StatsNZ API key from configuration file.")
            else:
                logger.info("No StatsNZ API key provided directly or found in configuration. Proceeding without API key.")
        elif resolved_api_key:
             logger.info("Using StatsNZ API key provided directly to client.")
        else:
            logger.info("No StatsNZ API key provided. Proceeding without API key.")

        self.api_key = resolved_api_key
        self.headers = {
            "Accept": "application/json",
            "User-Agent": CLIENT_USER_AGENT
        }
        if self.api_key:
            self.headers["Ocp-Apim-Subscription-Key"] = self.api_key

        self.session = session or requests.Session()
        self.session.headers.update(self.headers)

    def list_collections(self) -> list:
        """
        Retrieve a list of available collections (datasets) from the StatsNZ OData service root.
        
        Returns:
            list: A list of collection metadata dictionaries, or an empty list if none are found.
        
        Raises:
            requests.exceptions.HTTPError: If the API request fails.
            ValueError: If the response cannot be decoded as JSON.
        """
        logger.info(f"Attempting to list collections from OData service root: {STATS_NZ_ODATA_API_BASE_URL}")
        try:
            response = self.session.get(STATS_NZ_ODATA_API_BASE_URL)
            response.raise_for_status()
            data = response.json()
            collections = data.get("value", [])

            if collections and isinstance(collections, list):
                logger.info(f"Successfully retrieved {len(collections)} items from service root.")
                if not all(isinstance(c, dict) and 'name' in c and 'url' in c for c in collections):
                    logger.warning("Some collection items from service root might be missing 'name' or 'url' keys, or are not dictionaries. Structure may vary.")
            elif not collections:
                logger.warning("No 'value' array found in the response from service root, or it's empty.")
            else: # `collections` is not a list
                 logger.warning(f"Expected 'value' at service root to be a list, but got {type(collections)}.")

            if not collections or not isinstance(collections, list):
                 logger.info(f"For a definitive list of queryable collections (EntitySets), please inspect the $metadata document: "
                            f"{STATS_NZ_ODATA_API_BASE_URL}/$metadata")
            return collections
        except requests.exceptions.RequestException as e:
            logger.error(f"Error listing collections from OData root: {e}")
            logger.info(f"Consider inspecting the $metadata document directly: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")
            raise
        except ValueError as e:
            logger.error(f"Error decoding JSON response when listing collections: {e}")
            logger.error(f"The OData service root ({STATS_NZ_ODATA_API_BASE_URL}) might not return a standard JSON collection list.")
            logger.info(f"Consider inspecting the $metadata document directly: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")
            raise

    def get_data_from_collection(self, collection_name: str, odata_query_params: dict = None) -> pd.DataFrame:
        """
        Retrieve data from a specified OData collection, supporting OData query parameters and automatic pagination.
        
        Parameters:
            collection_name (str): Name of the OData collection to query.
            odata_query_params (dict, optional): Dictionary of OData query parameters (e.g., $filter, $select, $top, $skip) to refine the data request.
        
        Returns:
            pd.DataFrame: DataFrame containing all retrieved rows from the collection, or an empty DataFrame if no data is found.
        
        Raises:
            requests.exceptions.HTTPError: If the API request fails (e.g., authentication or collection not found).
            ValueError: If collection_name is missing or the response format is invalid.
        """
        if not collection_name:
            raise ValueError("collection_name must be provided.")

        current_url = f"{STATS_NZ_ODATA_API_BASE_URL}/{collection_name}"
        logger.info(f"Fetching data from collection: {collection_name}")
        logger.debug(f"Initial request URL: {current_url}, OData params: {odata_query_params}")

        all_data_rows = []
        current_params = odata_query_params.copy() if odata_query_params else {}
        page_count = 0

        try:
            while current_url:
                page_count += 1
                logger.info(f"Fetching page {page_count} from {current_url} with params {current_params if page_count == 1 else ' (from nextLink)'}")
                response = self.session.get(current_url, params=current_params if page_count == 1 else None)
                response.raise_for_status()
                data = response.json()

                page_rows = data.get("value", [])
                if not isinstance(page_rows, list):
                    logger.error(f"OData response format error: 'value' field was expected to be a list, but got {type(page_rows)} for collection '{collection_name}'. The data structure might be non-standard.")
                    raise ValueError(f"OData response format error: 'value' is not a list for {collection_name}.")

                all_data_rows.extend(page_rows)
                current_url = data.get("@odata.nextLink")
                if current_url:
                    logger.info(f"Found next page link: {current_url}")
                else:
                    logger.info("No more pages to fetch for this collection.")

            if not all_data_rows:
                logger.warning(f"No data returned from collection '{collection_name}' with specified parameters.")
                return pd.DataFrame()

            df = pd.DataFrame(all_data_rows)
            logger.info(f"Successfully fetched {len(df)} rows in {page_count} page(s) from '{collection_name}'.")
            return df

        except requests.exceptions.HTTPError as he:
            status_code = he.response.status_code
            logger.error(f"API request failed for collection '{collection_name}' with status {status_code}.")
            logger.debug(f"Failed URL: {he.request.url}, Response text: {he.response.text[:500]}...")
            if status_code == 404:
                logger.error(f"Collection '{collection_name}' not found (404). Please verify the collection name. "
                             f"Check the $metadata document: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")
            elif status_code in [401, 403]:
                logger.error(f"Authentication/Authorization error ({status_code}) for '{collection_name}'. "
                             "This collection might require a valid API key (Ocp-Apim-Subscription-Key).")
            raise
        except requests.exceptions.RequestException as e: # Other request exceptions (timeout, connection error)
            logger.error(f"API request failed for collection '{collection_name}': {e}")
            raise
        except ValueError as e: # JSON decoding errors or format issues raised by us
            logger.error(f"Error processing data for collection '{collection_name}': {e}")
            raise


if __name__ == '__main__':
    from src.synthetic_population_generator.utils import setup_logging, load_config

    # Load configuration first
    config = load_config() # Tries 'config.yaml' by default

    # Setup logging based on config
    log_level_str = config.get("logging", {}).get("level", "INFO").upper()
    numeric_log_level = getattr(logging, log_level_str, logging.INFO)
    setup_logging(level=numeric_log_level)

    logger.info("Initializing StatsNZ API Client for example...")
    # Client initialization will now also check the loaded 'config' for an API key
    # if 'api_key' argument is not provided directly.
    # nz_client = StatsNZAPIClient(api_key="DIRECT_KEY_OVERRIDES_CONFIG", config=config)
    nz_client = StatsNZAPIClient(config=config)

    logger.info(f"Client initialized. API key in use: {'Yes' if nz_client.api_key else 'No'}")

    logger.info("\n--- Example 1: List available collections (speculative) ---")
    try:
        collections = nz_client.list_collections()
        if collections: # Will be true if data.get("value") was a list, even if empty
            logger.info(f"Service root reported {len(collections)} items in 'value' array:")
            for i, coll in enumerate(collections):
                logger.info(f"  {i+1}. Name: {coll.get('name', 'N/A')}, Kind: {coll.get('kind', 'N/A')}, URL: {coll.get('url', 'N/A')}")
        # If collections is empty or not a list, previous logs in list_collections() give guidance.
    except Exception as e:
        logger.error(f"Could not list collections from service root: {e}")
    logger.info(f"Reminder: For a definitive list of collections, check $metadata: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")

    COLLECTION_TO_QUERY = "DPEEstimatesAndProjections"
    logger.info(f"\n--- Example 2: Fetch data from collection: '{COLLECTION_TO_QUERY}' ---")
    try:
        query_params = {"$top": "3"} # Small query for example
        logger.info(f"Querying collection '{COLLECTION_TO_QUERY}' with parameters: {query_params}")
        data_df = nz_client.get_data_from_collection(COLLECTION_TO_QUERY, odata_query_params=query_params)

        if not data_df.empty:
            logger.info(f"\nSuccessfully fetched data from '{COLLECTION_TO_QUERY}':")
            print(data_df.to_string())
        else:
            logger.warning(f"No data returned from '{COLLECTION_TO_QUERY}'. See logs for potential reasons.")

    except Exception as e:
        logger.error(f"An error occurred while fetching from '{COLLECTION_TO_QUERY}': {e}", exc_info=True)

    logger.info("\n--- Important Reminder for Users ---")
    logger.info("1. Discover valid 'collection_name's from the StatsNZ OData service's $metadata document.")
    logger.info("2. Understand the schema (fields, types, filterable properties) for desired collections from $metadata.")
    logger.info("3. Use an API key if the chosen dataset/collection requires one.")
    logger.info("4. Use OData query parameters ($top, $filter, $select) to refine queries and manage data size.")
    logger.info("------------------------------------")

# --- ABS API Client ---
from urllib.parse import urljoin
from io import StringIO # For handling CSV string data

class ABSApiClientError(Exception):
    """Custom exception for ABSApiClient errors."""
    pass

class ABSApiClient:
    """
    Client for interacting with the Australian Bureau of Statistics (ABS) Data API.
    API User Guide: https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide
    SDMX-REST Guide: https://github.com/sdmx-twg/sdmx-rest/blob/master/doc/rest.md
    """
    ABS_API_BASE_URL = "https://data.api.abs.gov.au/rest/"
    USER_AGENT = "SyntheticPopulationGenerator/1.0 (Python client)" # Consider making version dynamic

    def __init__(self, config: dict = None):
        """
        Initialize the ABSApiClient for accessing the Australian Bureau of Statistics Data API.
        
        Parameters:
            config (dict, optional): Optional configuration for future extensibility, such as timeout or proxy settings.
        """
        self.config = config if config is not None else {}
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        # No API key needed for ABS
        logger.info("ABSApiClient initialized.")

    def _make_request(self,
                      endpoint_path: str,
                      params: dict = None,
                      custom_headers: dict = None,
                      stream: bool = False,
                      timeout: int = 30) -> requests.Response:
        """
                      Send a GET request to the ABS API endpoint and return the response.
                      
                      Parameters:
                          endpoint_path (str): The API endpoint path to append to the base URL.
                          params (dict, optional): Query parameters to include in the request.
                          custom_headers (dict, optional): Additional headers to merge with the session headers.
                          stream (bool, optional): If True, stream the response content.
                          timeout (int, optional): Timeout for the request in seconds.
                      
                      Returns:
                          requests.Response: The HTTP response object.
                      
                      Raises:
                          requests.exceptions.HTTPError: If the response contains an HTTP error status code.
                          requests.exceptions.RequestException: For other request-related errors.
                      """
        full_url = urljoin(self.ABS_API_BASE_URL, endpoint_path)

        headers = self.session.headers.copy()
        if custom_headers:
            headers.update(custom_headers)

        logger.debug(f"Making GET request to {full_url} with params: {params}, headers: {headers}")

        try:
            response = self.session.get(full_url, params=params, headers=headers, stream=stream, timeout=timeout)
            response.raise_for_status()
            logger.debug(f"Request successful. Status: {response.status_code}, Content-Type: {response.headers.get('Content-Type')}")
            return response
        except requests.exceptions.HTTPError as he:
            logger.error(f"HTTP error occurred: {he.response.status_code} - {he.response.reason} for URL: {full_url}")
            logger.debug(f"Response content (first 500 chars): {he.response.text[:500]}")
            raise
        except requests.exceptions.RequestException as re:
            logger.error(f"Request exception occurred for URL {full_url}: {re}")
            raise

    def get_data(self,
                 dataflow_id: str,
                 series_key: str = "all",
                 agency_id: str = "ABS",
                 query_params: dict = None,
                 output_format: str = "csv") -> pd.DataFrame:
        """
                 Fetches data from the ABS Data API for a specified dataflow and series key, returning the result as a pandas DataFrame.
                 
                 Parameters:
                     dataflow_id (str): Identifier of the ABS dataflow to query.
                     series_key (str, optional): SDMX series key for filtering dimensions, or "all" for all series. Defaults to "all".
                     agency_id (str, optional): Agency identifier for the data provider. Defaults to "ABS".
                     query_params (dict, optional): Additional query parameters for the API request.
                     output_format (str, optional): Output format, either "csv" or "json". Defaults to "csv".
                 
                 Returns:
                     pd.DataFrame: DataFrame containing the requested data. For CSV output, the DataFrame is parsed directly from the CSV response. For JSON output, a basic DataFrame is constructed if possible; otherwise, a NotImplementedError is raised.
                 
                 Raises:
                     ValueError: If an unsupported output format is specified.
                     ABSApiClientError: If there are issues with the API request or data parsing.
                     NotImplementedError: If SDMX-JSON parsing is not supported for the returned structure.
                 """
        if output_format not in ["csv", "json"]:
            raise ValueError(f"Unsupported output_format: '{output_format}'. Must be 'csv' or 'json'.")

        endpoint_path = f"data/{dataflow_id}/{series_key}/{agency_id}"

        request_params = query_params.copy() if query_params else {}
        request_headers = {}

        if output_format == "csv":
            request_params['format'] = 'csv'
            request_params.setdefault('labels', 'both')
            request_params.setdefault('dimensionAtObservation', 'AllDimensions')
            logger.info(f"Requesting CSV data for dataflow '{dataflow_id}', series '{series_key}'.")
        elif output_format == "json":
            request_params['format'] = 'jsondata'
            logger.info(f"Requesting JSON data for dataflow '{dataflow_id}', series '{series_key}'.")

        try:
            response = self._make_request(endpoint_path, params=request_params, custom_headers=request_headers, stream=(output_format == "csv"))

            if output_format == "csv":
                try:
                    csv_content = StringIO(response.text)
                    df = pd.read_csv(csv_content)
                    logger.info(f"Successfully parsed CSV into DataFrame. Shape: {df.shape}")
                    return df
                except pd.errors.EmptyDataError:
                    logger.warning(f"CSV response for {dataflow_id} was empty.")
                    return pd.DataFrame()
                except Exception as e:
                    logger.error(f"Error parsing CSV response for {dataflow_id}: {e}")
                    logger.debug(f"Problematic CSV content (first 1000 chars):\n{response.text[:1000]}")
                    raise ABSApiClientError(f"Failed to parse CSV data: {e}") from e

            elif output_format == "json":
                try:
                    json_data = response.json()
                    logger.info(f"Successfully loaded JSON data for {dataflow_id}.")
                    # Full SDMX-JSON to DataFrame parsing is complex and not implemented here.
                    logger.warning("SDMX-JSON to DataFrame parsing is not fully implemented. Returning a basic representation.")
                    # This is a placeholder:
                    if 'dataSets' in json_data and json_data['dataSets'] and \
                       'series' in json_data['dataSets'][0] and json_data['dataSets'][0]['series']:
                        series_data = json_data['dataSets'][0]['series']
                        records = []
                        for series_id, series_obj in series_data.items():
                            if 'observations' in series_obj:
                                for obs_key, obs_values in series_obj['observations'].items():
                                    record = dict(zip(series_id.split(':'), obs_key.split(':'))) # Dimensions from keys
                                    record['value'] = obs_values[0] # Assuming first is value
                                    # Add other attributes if present obs_values[1:]
                                    records.append(record)
                        if records:
                            return pd.DataFrame(records)
                    raise NotImplementedError("Parsing this specific SDMX-JSON structure to DataFrame is not yet fully supported.")

                except ValueError as e:
                    logger.error(f"Error decoding JSON response for {dataflow_id}: {e}")
                    logger.debug(f"Problematic JSON content (first 1000 chars):\n{response.text[:1000]}")
                    raise ABSApiClientError(f"Failed to decode JSON data: {e}") from e
                except NotImplementedError as nie: # Catch our specific non-implementation
                    raise nie
                except Exception as e: # Catch other potential parsing errors
                    logger.error(f"Error processing JSON response for {dataflow_id}: {e}", exc_info=True)
                    raise ABSApiClientError(f"Failed to process JSON data: {e}") from e


        except requests.exceptions.HTTPError as he:
            if he.response.status_code == 404:
                msg = f"Data not found (404) for dataflow '{dataflow_id}', series '{series_key}', agency '{agency_id}'. Check identifiers."
            elif he.response.status_code == 400:
                msg = f"Bad request (400) for dataflow '{dataflow_id}'. Details: {he.response.text[:200]}"
            else:
                msg = f"HTTP error fetching data for '{dataflow_id}': {he.response.status_code} - {he.response.reason}"
            logger.error(msg)
            raise ABSApiClientError(msg) from he
        except requests.exceptions.RequestException as re:
            msg = f"Request failed for dataflow '{dataflow_id}': {re}"
            logger.error(msg)
            raise ABSApiClientError(msg) from re
        except Exception as e:
            msg = f"An unexpected error occurred while fetching data for '{dataflow_id}': {e}"
            logger.error(msg, exc_info=True)
            raise ABSApiClientError(msg) from e

    def list_dataflows(self, agency_id: str = "ABS", resource_id: str = "all", version: str = "latest", params: dict = None) -> dict:
        """
        Attempt to list available dataflows from the ABS API using a guessed SDMX REST endpoint.
        
        This method is experimental and relies on the ABS API supporting a standard SDMX dataflow listing endpoint. If successful, returns the parsed JSON response; otherwise, returns a dictionary with error details.
        
        Parameters:
            agency_id (str): The agency identifier to query. Defaults to "ABS".
            resource_id (str): The resource identifier or "all" for all dataflows. Defaults to "all".
            version (str): The version of the dataflow to query. Defaults to "latest".
            params (dict, optional): Additional query parameters for the request.
        
        Returns:
            dict: The JSON response from the ABS API if successful, or an error dictionary if the request fails or the endpoint is unsupported.
        """
        endpoint_path = f"dataflow/{agency_id}/{resource_id}/{version}"
        logger.info(f"Attempting to list dataflows from endpoint: {endpoint_path} (guessed SDMX standard).")
        logger.warning("Full dataflow listing from ABS API via a structured endpoint is not yet confirmed/implemented.")
        try:
            # Standard SDMX REST API would expect Accept: application/vnd.sdmx.structure+json
            # For simplicity, trying with default JSON if ABS API is lenient.
            response = self._make_request(endpoint_path, params=params, custom_headers={"Accept": "application/json"})
            return response.json()
        except Exception as e:
            logger.error(f"Could not list dataflows using guessed endpoint '{endpoint_path}': {e}")
            return {
                "error": "Failed to list dataflows or endpoint not supported as expected.",
                "details": str(e),
                "message": "Dataflow discovery for ABS is typically done via their website. This programmatic listing is experimental."
            }

    def get_dataflow_details(self, dataflow_id: str, agency_id: str = "ABS", version: str = "latest", params: dict = None) -> dict:
        """
        Fetches the Data Structure Definition (DSD) for a specified ABS dataflow and returns the raw JSON response.
        
        If the request fails or parsing is not possible, returns a dictionary with error details and guidance to consult the ABS website for further information.
        """
        endpoint_path = f"datastructure/{agency_id}/{dataflow_id}/{version}"
        logger.info(f"Attempting to fetch DSD for dataflow '{dataflow_id}' from endpoint: {endpoint_path}")
        logger.warning("Full DSD parsing and user-friendly summarization is complex and not yet implemented.")

        effective_params = params.copy() if params else {}
        # To get associated codelists, usually 'references=codelist' or 'references=all'
        effective_params.setdefault('references', 'codelist')

        try:
            # Standard SDMX REST API would expect Accept: application/vnd.sdmx.structure+json
            response = self._make_request(endpoint_path, params=effective_params, custom_headers={"Accept": "application/json"})
            # Parsing response.json() (an SDMX StructureMessage for DSD) is highly complex.
            # For now, just return the raw JSON.
            return response.json()
        except Exception as e:
            logger.error(f"Could not get dataflow details for '{dataflow_id}': {e}")
            return {
                "error": f"Failed to get DSD for {dataflow_id}.",
                "details": str(e),
                "message": "To understand the structure of this dataflow, please consult the ABS website or use their data browser tools."
            }
```
