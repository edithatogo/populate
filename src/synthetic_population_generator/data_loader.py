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
        Initializes the API client for the StatsNZ OData API.

        The API key can be provided directly or loaded from the `config` dictionary.
        If an `api_key` is provided directly, it takes precedence over the one in `config`.

        Args:
            api_key (str, optional): The API key (Ocp-Apim-Subscription-Key) for authenticated access.
                                     StatsNZ may require this for certain datasets. Check their documentation.
                                     Defaults to None.
            session (requests.Session, optional): A requests Session object to use for making HTTP requests.
                                                 If None, a new session will be created. Defaults to None.
            config (dict, optional): A configuration dictionary, typically loaded from `config.yaml`.
                                     Expected to have a structure like:
                                     `{'statsnz_api': {'api_key': 'YOUR_KEY'}}`.
                                     Defaults to None.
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
        Attempts to list available collections (datasets) from the OData service root.
        The actual structure of the response needs to be verified by inspecting the API.
        This method is speculative and depends on the OData service providing a list of collections at its root.
        For a definitive list, consult the $metadata document of the service.

        Returns:
            list: A list of collection details (often including 'name', 'kind', 'url'),
                  or an empty list if unsuccessful or the format is not as expected.

        Raises:
            requests.exceptions.HTTPError: If the API request fails.
            ValueError: If JSON decoding fails.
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
        Fetches data from a specific OData collection (dataset).
        Handles OData pagination using "@odata.nextLink".

        Args:
            collection_name (str): The name of the OData collection (e.g., "AbsSampleDataset").
                                   This needs to be discovered by exploring the API, typically via the
                                   service's $metadata document (e.g., https://api.stats.govt.nz/opendata/v1/$metadata).
            odata_query_params (dict, optional): OData query parameters like $filter, $select, $top, $skip.
                                      Example: {"$filter": "SEX eq '1'", "$select": "SEX,REGION,VALUE"}
                                      Defaults to None (fetch all data).
                                      WARNING: Fetching all data from large collections can be very slow and resource-intensive.
                                      It is STRONGLY recommended to use $top for initial exploration and $filter
                                      to narrow down results for production queries.

        Returns:
            pd.DataFrame: A Pandas DataFrame containing the data. Returns an empty DataFrame if no data found.

        Raises:
            requests.exceptions.HTTPError: If an API request fails. Specific messages are logged for 401/403 and 404.
            ValueError: If the collection_name is not provided, or if JSON/data format is unexpected.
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
```
