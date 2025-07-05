# This module will handle interactions with the Statistics NZ API.
import requests
import pandas as pd
import logging

STATS_NZ_ODATA_API_BASE_URL = "https://api.stats.govt.nz/opendata/v1"
logger = logging.getLogger(__name__)

class StatsNZAPIClient:
    def __init__(self, api_key: str = None, session: requests.Session = None):
        """
        Initializes the API client for the StatsNZ OData API.

        Args:
            api_key (str, optional): The API key (Ocp-Apim-Subscription-Key) for authenticated access.
                                     Defaults to None.
            session (requests.Session, optional): A requests Session object to use for making HTTP requests.
                                                 If None, a new session will be created.
        """
        self.api_key = api_key
        self.headers = {"Accept": "application/json"}
        if self.api_key:
            self.headers["Ocp-Apim-Subscription-Key"] = self.api_key

        self.session = session or requests.Session()
        self.session.headers.update(self.headers)

    def list_collections(self) -> list:
        """
        Attempts to list available collections (datasets) from the OData service root.
        The actual structure of the response needs to be verified by inspecting the API.
        This method is speculative and depends on the OData service providing a list of collections at its root.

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
            # OData service documents often list collections under a "value" field.
            collections = data.get("value", [])
            if collections and isinstance(collections, list):
                logger.info(f"Successfully retrieved {len(collections)} items from service root.")
                # Minimal check: are items dictionaries with a 'name' and 'url'?
                if all(isinstance(c, dict) and 'name' in c and 'url' in c for c in collections):
                    logger.info("Collection items appear to have 'name' and 'url' keys.")
                else:
                    logger.warning("Some collection items might be missing 'name' or 'url' keys, or are not dictionaries.")
            elif not collections:
                logger.warning("No 'value' array found in the response, or it's empty. The service root might not list collections directly.")
                logger.info("Consider checking the $metadata endpoint for a list of EntitySets: "
                            f"{STATS_NZ_ODATA_API_BASE_URL}/$metadata")
            else: # `collections` is not a list
                 logger.warning(f"Expected 'value' to be a list, but got {type(collections)}. Response structure may differ.")

            return collections
        except requests.exceptions.RequestException as e:
            logger.error(f"Error listing collections from OData root: {e}")
            raise
        except ValueError as e:
            logger.error(f"Error decoding JSON response when listing collections: {e}")
            logger.error("The OData service root might not return a standard collection list or might not be a JSON response.")
            raise

    def get_data_from_collection(self, collection_name: str, odata_query_params: dict = None) -> pd.DataFrame:
        """
        Fetches data from a specific OData collection (dataset).
        Handles OData pagination using "@odata.nextLink".

        Args:
            collection_name (str): The name of the OData collection (e.g., "AbsSampleDataset").
                                   This needs to be discovered by exploring the API, often via the
                                   service document or $metadata endpoint.
            odata_query_params (dict, optional): OData query parameters like $filter, $select, $top, $skip.
                                      Example: {"$filter": "SEX eq '1'", "$select": "SEX,REGION,VALUE"}
                                      Defaults to None (fetch all data, which might be very large and slow).
                                      It's highly recommended to use $top and $filter for large datasets.

        Returns:
            pd.DataFrame: A Pandas DataFrame containing the data. Returns an empty DataFrame if no data found.

        Raises:
            requests.exceptions.HTTPError: If an API request fails.
            ValueError: If the collection_name is not provided, or if JSON/data format is unexpected.
        """
        if not collection_name:
            raise ValueError("collection_name must be provided.")

        # Initial data URL for the specified collection
        current_url = f"{STATS_NZ_ODATA_API_BASE_URL}/{collection_name}"

        logger.info(f"Fetching data from collection: {collection_name}")
        logger.debug(f"Initial request URL: {current_url}, OData params: {odata_query_params}")

        all_data_rows = []

        # Use a copy of params for the first request, then it's part of next_link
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
                    logger.error(f"Expected 'value' field in OData response to be a list, but got {type(page_rows)}.")
                    raise ValueError("OData response format error: 'value' is not a list.")

                all_data_rows.extend(page_rows)

                # Get the next link for pagination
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

        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed for collection '{collection_name}': {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response status: {e.response.status_code}, Response text: {e.response.text[:500]}...") # Log first 500 chars
            raise
        except ValueError as e: # Handles JSON decoding errors or format issues
            logger.error(f"Error processing data for collection '{collection_name}': {e}")
            raise


if __name__ == '__main__':
    # Configure basic logging for the example from utils
    from src.synthetic_population_generator.utils import setup_logging
    setup_logging(logging.INFO) # Set to logging.DEBUG for more verbose request logging

    # --- IMPORTANT USER ACTION REQUIRED ---
    # To run this example effectively:
    # 1. API Key: If the StatsNZ OData API requires an API key for the datasets you're interested in,
    #    obtain one and pass it to the client: `StatsNZAPIClient(api_key="YOUR_API_KEY_HERE")`.
    #    Many public APIs offer some access without keys, but production/extensive use usually requires one.
    #
    # 2. Collection Name: You MUST identify a valid `collection_name`.
    #    - Explore the StatsNZ data portal (Tatauranga Aotearoa).
    #    - Look for datasets that mention OData access or API availability.
    #    - The OData service document (usually at STATS_NZ_ODATA_API_BASE_URL) or the $metadata
    #      endpoint (STATS_NZ_ODATA_API_BASE_URL + "/$metadata") lists "EntitySets", which are the
    #      collections you can query.
    #    - The name "AbsSampleDataset" used below is a common placeholder in OData tutorials and
    #      is UNLIKELY to be the correct one for actual StatsNZ population data.
    #      REPLACE IT with a valid name you discover.
    # --- ------------------------------ ---

    logger.info("Initializing StatsNZ API Client...")
    # nz_client = StatsNZAPIClient(api_key="YOUR_API_KEY_IF_NEEDED") # With API key
    nz_client = StatsNZAPIClient() # Without API key (for datasets not requiring one)

    # Example 1: List available collections (datasets) from the OData service root
    # This is speculative; the service root might not list collections directly.
    # The $metadata endpoint is usually more reliable for discovering EntitySets.
    logger.info("\n--- Attempting to list collections from OData Service Root ---")
    try:
        collections = nz_client.list_collections()
        if collections:
            logger.info("Available collections/entities found at the service root:")
            for i, coll in enumerate(collections):
                name = coll.get('name', 'N/A')
                kind = coll.get('kind', 'N/A') # e.g. "EntitySet"
                url = coll.get('url', 'N/A')  # Relative URL of the collection
                logger.info(f"  {i+1}. Name: {name}, Kind: {kind}, URL: {url}")
        else:
            logger.info("No collections listed directly at the service root, or the response structure was unexpected.")
            logger.info(f"Consider inspecting the $metadata document for EntitySet names: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")
    except Exception as e:
        logger.error(f"Could not list collections from service root: {e}")
        logger.info(f"Try accessing the $metadata document directly in a browser: {STATS_NZ_ODATA_API_BASE_URL}/$metadata")


    # Example 2: Fetch data from a specific collection
    # !!! REPLACE "AbsSampleDataset" with a REAL collection name from StatsNZ OData API !!!
    # You can find these names by inspecting the $metadata document of the OData service.
    COLLECTION_TO_QUERY = "DPEEstimatesAndProjections" # An example. This might or might not be valid or require a key.
                                                       # Check $metadata for actual available collections.
    logger.info(f"\n--- Attempting to fetch data from collection: '{COLLECTION_TO_QUERY}' ---")
    try:
        # Define OData query parameters (optional but recommended for large datasets)
        # These are examples; actual filterable/selectable fields depend on the specific dataset's schema.
        # Consult the dataset's metadata or documentation.
        query_params = {
            "$top": "5",  # Get only the top 5 records for this example to keep it quick. Remove for all data.
            # "$filter": "Year eq 2023 and Sex eq 'Female'", # Example: Filter by year and sex
            # "$select": "Year,AgeGroup,PopulationCount,RegionName", # Example: Select specific columns
            # "$skip": "10" # Example: Skip the first 10 records
        }

        logger.info(f"Querying collection '{COLLECTION_TO_QUERY}' with parameters: {query_params}")
        data_df = nz_client.get_data_from_collection(COLLECTION_TO_QUERY, odata_query_params=query_params)

        if not data_df.empty:
            logger.info(f"\nSuccessfully fetched data from '{COLLECTION_TO_QUERY}':")
            print(data_df.to_string()) # Print full DataFrame for this example
        else:
            logger.warning(
                f"No data returned from '{COLLECTION_TO_QUERY}'. This could be due to: \n"
                f"  - Invalid collection name (check {STATS_NZ_ODATA_API_BASE_URL}/$metadata).\n"
                f"  - Incorrect query parameters (e.g., $filter criteria match no records).\n"
                f"  - The collection being empty for the given query.\n"
                f"  - API key missing/invalid if required for this collection."
            )

    except ValueError as ve: # Catch issues like missing collection_name
        logger.error(f"Configuration or data format error for '{COLLECTION_TO_QUERY}': {ve}")
    except requests.exceptions.HTTPError as he:
        logger.error(f"HTTP error fetching data for '{COLLECTION_TO_QUERY}': Status {he.response.status_code}")
        logger.error(f"Response content: {he.response.text[:500]}...") # Show first 500 chars of error
        if he.response.status_code == 401 or he.response.status_code == 403:
            logger.error("This might indicate an authentication/authorization issue. Does this dataset require an API key?")
        elif he.response.status_code == 404:
            logger.error(f"Collection '{COLLECTION_TO_QUERY}' not found. Verify the name against $metadata.")
    except Exception as e: # Catch any other unexpected errors
        logger.error(f"An unexpected error occurred while fetching from '{COLLECTION_TO_QUERY}': {e}", exc_info=True)

    logger.info("\n--- Important Reminder ---")
    logger.info("To use this client effectively with real StatsNZ data:")
    logger.info("1. Discover valid collection names from the StatsNZ OData service ($metadata).")
    logger.info("2. Understand the schema (available fields, filterable properties) for those collections.")
    logger.info("3. Use an API key if the chosen dataset requires one.")
    logger.info("4. Start with restrictive queries (e.g., using $top) to test, then expand as needed.")
    logger.info("--------------------------")
```
