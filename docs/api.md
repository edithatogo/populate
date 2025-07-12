# API Reference

This section provides detailed documentation for the modules, classes, and functions in the `synthetic-population-generator` project.

## `src.synthetic_population_generator.data_loader`

This module is responsible for fetching and loading data from the Statistics NZ (StatsNZ) OData API.

### Class `StatsNZAPIClient`

```python
StatsNZAPIClient(api_key: str = None, session: requests.Session = None, config: dict = None)
```

Client to interact with the StatsNZ OData API (`https://api.stats.govt.nz/opendata/v1`).

The API key can be provided directly or loaded from the `config` dictionary.
If an `api_key` is provided directly, it takes precedence over the one in `config`.

**Parameters:**

*   `api_key` (str, optional): The API key (Ocp-Apim-Subscription-Key) for authenticated access.
                                 StatsNZ may require this for certain datasets. Check their documentation.
                                 Defaults to `None`.
*   `session` (requests.Session, optional): A `requests.Session` object to use for making HTTP requests.
                                             If `None`, a new session will be created. Defaults to `None`.
*   `config` (dict, optional): A configuration dictionary, typically loaded from `config.yaml` via
                               `utils.load_config()`. Expected to have a structure like:
                               `{'statsnz_api': {'api_key': 'YOUR_KEY'}}`. If provided, the API key
                               from this config will be used if `api_key` parameter is not set.
                               Defaults to `None`.

**Attributes:**

*   `STATS_NZ_ODATA_API_BASE_URL` (str): The base URL for the StatsNZ OData API.
*   `headers` (dict): HTTP headers used for requests, including the API key if provided.
*   `session` (requests.Session): The session object used for requests.

**Methods:**

*   `list_collections() -> list`
    *   Attempts to list available collections (datasets) from the OData service root URL.
    *   **Note:** The reliability of this method depends on the OData service's implementation at its root. For a definitive list of queryable collections (EntitySets), inspecting the `$metadata` document (`<base_url>/$metadata`) is recommended.
    *   **Returns:** `list` of dictionaries, where each dictionary might represent a collection (e.g., containing `name`, `kind`, `url`). Returns an empty list if unsuccessful or the format is not as expected.
    *   **Raises:** `requests.exceptions.HTTPError` if the API request fails; `ValueError` if JSON decoding fails.

*   `get_data_from_collection(collection_name: str, odata_query_params: dict = None) -> pd.DataFrame`
    *   Fetches data from a specific OData collection (EntitySet). Handles OData pagination using `@odata.nextLink`.
    *   **Parameters:**
        *   `collection_name` (str): The name of the OData collection (e.g., "DPEEstimatesAndProjections"). This **must** be a valid name found from the service's `$metadata` document.
        *   `odata_query_params` (dict, optional): OData query parameters such as `$filter`, `$select`, `$top`, `$skip`, `$orderby`. Example: `{"$top": "10", "$filter": "Year eq 2023"}`. It is highly recommended to use `$top` and/or `$filter` for large datasets to avoid fetching excessive amounts of data.
    *   **Returns:** `pd.DataFrame` containing the data from the collection. Returns an empty DataFrame if no data is found matching the query or if the collection is empty.
    *   **Raises:**
        *   `ValueError`: If `collection_name` is not provided, or if the OData response format is unexpected (e.g., 'value' field is not a list).
        *   `requests.exceptions.HTTPError`: If an API request fails (e.g., 404 if collection not found, 401/403 for auth issues, 500 for server errors).

### Class `ABSApiClient`

```python
ABSApiClient(config: dict = None)
```

Client for interacting with the Australian Bureau of Statistics (ABS) Data API.
The ABS Data API is SDMX 2.1 compliant and does not require an API key for access.
API User Guide: [https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide](https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide)

**Parameters:**

*   `config` (dict, optional): Application configuration dictionary. Can be used for future settings like default request timeout or proxy configurations. Defaults to `None`.

**Attributes:**

*   `ABS_API_BASE_URL` (str): The base URL for the ABS REST API (`https://data.api.abs.gov.au/rest/`).
*   `session` (requests.Session): The session object used for making requests, configured with a User-Agent.

**Methods:**

*   `get_data(dataflow_id: str, series_key: str = "all", agency_id: str = "ABS", query_params: dict = None, output_format: str = "csv") -> pd.DataFrame`
    *   Fetches data for a given dataflow from the ABS API.
    *   The primary method for data retrieval, designed to return a pandas DataFrame.
    *   **Parameters:**
        *   `dataflow_id` (str): The ID of the dataflow (e.g., "ABS_ANNUAL_ERP_ASGS2021"). Users typically find this from the ABS website.
        *   `series_key` (str, optional): The SDMX series key for filtering dimensions (e.g., "AUS.MALE.15-19" or "all"). Defaults to "all". Constructing valid series keys requires understanding the specific dataflow's structure (dimensions and their codes).
        *   `agency_id` (str, optional): The agency ID, part of the SDMX REST URL structure (providerRef). Defaults to "ABS".
        *   `query_params` (dict, optional): Other URL query parameters supported by the ABS API, such as `startPeriod`, `endPeriod`, `updatedAfter`, `firstNObservations`, `lastNObservations`, `dimensionAtObservation`, `detail`.
        *   `output_format` (str, optional): Desired output format. Currently supports "csv" (recommended and default) and "json".
    *   **Returns:** `pd.DataFrame` containing the fetched data. For "csv" format, this is directly parsed. For "json", parsing is currently basic and might raise `NotImplementedError` for complex SDMX-JSON structures; CSV is preferred.
    *   **Raises:**
        *   `ValueError`: If an unsupported `output_format` is requested.
        *   `ABSApiClientError`: For various API interaction or data parsing issues (e.g., HTTP errors, data not found, CSV/JSON parsing failures).
        *   `NotImplementedError`: If `output_format="json"` is used and the SDMX-JSON structure cannot be simply converted to a DataFrame by the current basic implementation.

*   `list_dataflows(agency_id: str = "ABS", resource_id: str = "all", version: str = "latest", params: dict = None) -> dict`
    *   **(Placeholder/Experimental)** Attempts to list available dataflows from the ABS API by querying a standard SDMX `/dataflow/...` endpoint.
    *   The success and structure of the response depend heavily on the ABS API's specific implementation of this SDMX feature. Full parsing of SDMX StructureMessages is complex.
    *   Users are generally advised to discover dataflow IDs from the ABS website.
    *   **Returns:** `dict` containing the parsed JSON response if successful, or an error dictionary.

*   `get_dataflow_details(dataflow_id: str, agency_id: str = "ABS", version: str = "latest", params: dict = None) -> dict`
    *   **(Placeholder/Experimental)** Fetches the Data Structure Definition (DSD) for a given dataflow by querying a standard SDMX `/datastructure/...` endpoint.
    *   Parsing the full DSD to extract a user-friendly summary of dimensions, codes, and measures is highly complex and not fully implemented. This method currently returns the raw JSON response or an error dictionary.
    *   Users should refer to the ABS website or data exploration tools to understand dataflow structures.
    *   **Returns:** `dict` containing the parsed JSON DSD response if successful, or an error dictionary.

### Exception `ABSApiClientError`
```python
ABSApiClientError
```
Custom exception raised for errors specific to `ABSApiClient` operations.

---

## `src.synthetic_population_generator.population_generator`

This module handles the generation of synthetic populations using the SDV (Synthetic Data Vault) library.

### Class `PopulationSynthesizer`

```python
PopulationSynthesizer(metadata_dict: dict = None, model_name: str = 'FAST_ML', model_kwargs: dict = None)
```

A wrapper around SDV to fit models and generate synthetic data.
Allows selection from supported SDV single-table synthesizers.

**Supported Models (`model_name`):**
*   `'FAST_ML'` (default): Uses `sdv.lite.SingleTablePreset`. Good for quick results.
*   `'GaussianCopula'`: Uses `sdv.single_table.GaussianCopulaSynthesizer`.
*   `'CTGAN'`: Uses `sdv.single_table.ctgan.CTGANSynthesizer`. GAN-based model.
*   `'TVAE'`: Uses `sdv.single_table.tvhae.TVAESynthesizer`. VAE-based model.

**Parameters:**

*   `metadata_dict` (dict, optional): An SDV metadata dictionary. If provided, it's loaded during
                                     initialization. If `None`, metadata will be auto-detected from data
                                     during the `fit()` operation.
*   `model_name` (str, optional): The name of the SDV model to use. Defaults to `'FAST_ML'`.
                                  See "Supported Models" above.
*   `model_kwargs` (dict, optional): Additional keyword arguments to pass to the constructor
                                     of the chosen SDV model (e.g., `{'epochs': 500}` for CTGAN).

**Attributes:**

*   `model`: The fitted SDV model object (e.g., an instance of `SingleTablePreset`). `None` until `fit()` is successfully called.
*   `metadata` (sdv.metadata.SingleTableMetadata): The metadata object associated with the data and model.

**Methods:**

*   `fit(data: pd.DataFrame, metadata_dict: dict = None)`
    *   Fits an SDV model to the provided `data`.
    *   Metadata handling priority:
        1.  If `metadata_dict` is provided directly to this `fit()` method, it will be used.
        2.  Else, if `metadata_dict` was provided to the `PopulationSynthesizer` during its `__init__` (and thus `self.metadata` has columns), that `self.metadata` will be used.
        3.  Else (no metadata provided at `__init__` or `fit`), metadata will be auto-detected from the input `data` using `SingleTableMetadata.detect_from_dataframe()`.
    *   The `self.metadata` attribute of the synthesizer instance is updated to reflect the metadata that was actually used for fitting (whether provided or auto-detected).
    *   **Parameters:**
        *   `data` (pd.DataFrame): The input Pandas DataFrame to fit the model on. Must not be empty.
        *   `metadata_dict` (dict, optional): An SDV metadata dictionary. If provided here, it takes precedence over any metadata set during `__init__`. If `None`, the synthesizer will use metadata from `__init__` or auto-detect.
    *   **Raises:** `ValueError` if input `data` is empty.

*   `sample(num_rows: int) -> pd.DataFrame`
    *   Generates synthetic samples from the fitted model.
    *   **Parameters:**
        *   `num_rows` (int): The number of synthetic rows (records) to generate.
    *   **Returns:** `pd.DataFrame` containing the synthetic population.
    *   **Raises:** `RuntimeError` if the model has not been fitted yet (i.e., `fit()` has not been called or failed).

*   `get_metadata() -> dict`
    *   Returns the metadata that was used or detected during the most recent successful `fit()` process.
    *   **Returns:** `dict` representing the SDV `SingleTableMetadata` in dictionary format.

---
## `src.synthetic_population_generator.seed_generator`

This module provides tools for generating seed microdata based on user-defined parameters.

### Class `SeedGenerator`

```python
SeedGenerator(params_config: dict)
```

Generates seed data based on a detailed configuration dictionary, typically loaded from a YAML file.
This class allows for the creation of synthetic datasets with specified column structures,
data types, and distributions without requiring an existing real dataset as input.

**Parameters:**

*   `params_config` (dict): A dictionary containing the configuration for seed generation.
    Expected structure:
    ```yaml
    dataset_name: str
    description: str (optional)
    num_rows: int (default number of rows, can be overridden in `generate_seed_data`)
    columns: list
      - name: str (column name)
        sdtype: str (SDV sdtype: "numerical", "categorical", "datetime", "id", "boolean")
        parameters: dict (specific to sdtype)
          # For numerical:
          subtype: "integer" | "float" (optional)
          distribution: "gaussian" | "uniform" | "lognormal" | "beta" | "gamma" | "custom_list" (optional, default uniform)
          min: float (for uniform, or general clip)
          max: float (for uniform, or general clip)
          mean: float (for gaussian)
          std: float (for gaussian)
          alpha: float (for beta, gamma)
          beta: float (for beta)
          # For categorical:
          categories: list[str|int|float]
          probabilities: list[float] (optional, sum to 1)
          # For datetime:
          format: str (e.g., "%Y-%m-%d")
          start: str (start date string, parsable by format)
          end: str (end date string, parsable by format)
          # For id:
          id_type: "integer_sequential" | "uuid"
          # For boolean:
          true_probability: float (optional, default 0.5)
    ```

**Attributes:**

*   `params_config` (dict): The validated and processed configuration dictionary.
*   `num_rows` (int): The default number of rows to generate, taken from `params_config`.
*   `columns_config` (list): The list of column configurations.

**Methods:**

*   `generate_seed_data(num_rows: int = None) -> pd.DataFrame`
    *   Generates the seed DataFrame based on the loaded configuration.
    *   **Parameters:**
        *   `num_rows` (int, optional): Number of rows to generate. If provided, this
                                       overrides the `num_rows` specified in the initial
                                       `params_config`. If not provided, the `num_rows`
                                       from `params_config` is used.
    *   **Returns:** `pd.DataFrame` - The generated seed data.
    *   **Raises:** `ValueError` if `num_rows` is not specified either in `params_config`
                    or as an argument, or if column parameters are invalid/missing.
---

## `src.synthetic_population_generator.utils`

This module contains utility functions for the project, such as logging setup,
configuration loading, and data filtering.

### Function `setup_logging`

```python
setup_logging(log_level_str: str = "INFO", default_level=logging.INFO)
```

Sets up basic application-wide logging to standard output. Clears existing root handlers before configuring.

**Parameters:**

*   `log_level_str` (str, optional): The desired logging level as a string (e.g., "DEBUG", "INFO", "WARNING").
                                       Defaults to "INFO". Case-insensitive.
*   `default_level` (int, optional): The `logging` module level (e.g., `logging.INFO`) to use if `log_level_str` is invalid.
                                       Defaults to `logging.INFO`.

### Function `load_config`

```python
load_config(config_path: str = "config.yaml") -> dict
```

Loads configuration from a YAML file. If the file is not found, is empty, or contains errors,
it logs a warning/error and returns a default configuration dictionary.

The default configuration structure is:
```python
{
    "statsnz_api": {"api_key": None},
    "logging": {"level": "INFO"}
}
```

**Parameters:**

*   `config_path` (str, optional): Path to the YAML configuration file. Defaults to `"config.yaml"` in the current working directory.
*   **Returns:** `dict` containing the loaded configuration, or the default configuration in case of errors.

### Function `filter_dataframe`

```python
filter_dataframe(df: pd.DataFrame, conditions: dict) -> pd.DataFrame
```

Filters a Pandas DataFrame according to specified column conditions.

Each key in the `conditions` dictionary represents a column name, and its associated
value defines the filter for that column. All conditions for different columns
are applied using AND logic (i.e., a row must satisfy all specified column conditions
to be included in the result).

Supports:
- Exact value matching: `{"column_name": "exact_value"}`
- Inclusion in a list (OR logic for values within that column): `{"column_name": ["value1", "value2"]}`
- Comparison operators: `{"column_name": [operator_string, value]}`
    Supported `operator_string`s: `">", "<", ">=", "<=", "==", "!="`.

Example for range filtering on a column (e.g., 18 <= age <= 65):
While this function doesn't directly parse a single "range" operator, you can achieve
this by providing two separate conditions for the same column if your input `conditions`
dictionary is built that way (e.g. `{"age_min_cond": [">=", 18], "age_max_cond": ["<=", 65]}` where both keys map to the 'age' column if processed before this function, or this function is called sequentially), or by applying the function sequentially if using it programmatically. The `populate filter-data` CLI command currently processes conditions as provided in the JSON; for ranges on the same column, this often means two separate filter steps or a JSON where keys imply sequential application if `filter_dataframe` were to be called multiple times by the CLI for such a structure.

The function returns a new DataFrame containing only rows that satisfy all provided conditions.

**Parameters:**
*   `df` (pd.DataFrame): The DataFrame to filter.
*   `conditions` (dict): Dictionary mapping column names to filter criteria as described above.

**Returns:**
*   `pd.DataFrame`: The filtered DataFrame.

**Raises:**
*   `ValueError`: If a specified column does not exist or an invalid operator is used.
*   `TypeError`: If input types are incorrect or a comparison is attempted on an unsupported data type.


### Function `combine_dataframes`
```python
combine_dataframes(dfs: list[pd.DataFrame],
                   ignore_index: bool = True,
                   sort: bool = False,
                   source_column_name: str = None) -> pd.DataFrame
```
Concatenates a list of Pandas DataFrames into a single DataFrame.
Optionally adds a source identifier column.

The function uses `pandas.concat`. If DataFrames have different columns, by default,
`pandas.concat` will include all columns from all DataFrames, filling missing values
with `NaN` (this is equivalent to an outer join on the columns).

If the input list of DataFrames is empty, this function returns an empty DataFrame.
It raises a TypeError if any element in the input list is not a Pandas DataFrame.

**Parameters:**
*   `dfs` (list[pd.DataFrame]): List of DataFrames to concatenate.
*   `ignore_index` (bool): If True, the index of the resulting DataFrame will be reset to
                            0, 1, ..., n-1. Defaults to True.
*   `sort` (bool): If True, sorts the columns of the resulting DataFrame if they are not already
                    aligned (i.e., if a union of columns is performed). Defaults to False,
                    which preserves the order of columns as they appear.
*   `source_column_name` (str, optional): If provided, a new column with this name will be
                                           added to the output DataFrame. For each original DataFrame
                                           in the input list `dfs`, this column will be populated
                                           with the 0-based index of that DataFrame in the list.
                                           Defaults to None (no source column added).

**Returns:**
*   `pd.DataFrame`: The concatenated DataFrame, optionally with a source identifier column.

---
## `src.synthetic_population_generator.ipf_synthesizer`

This module provides tools for generating synthetic populations using Iterative Proportional Fitting (IPF).

### Class `IPFSynthesizer`

```python
IPFSynthesizer(
    seed_df: pd.DataFrame,
    constraint_dfs: list[pd.DataFrame],
    constraint_keys: list[list[str]],
    constraint_value_cols: list[str],
    max_iterations: int = 100,
    tolerance: float = 1e-4,
    total_population_target: float = None
)
```

Performs Iterative Proportional Fitting to adjust weights in a seed microdata sample
to match aggregate constraint totals.

**Parameters:**

*   `seed_df` (pd.DataFrame): A DataFrame containing the seed microdata. Each row is an individual
                               or household, and columns represent their attributes. Must contain
                               columns specified in `constraint_keys`.
*   `constraint_dfs` (list[pd.DataFrame]): A list of DataFrames. Each DataFrame represents an
                                          aggregate constraint table (e.g., population counts by
                                          age group and sex).
*   `constraint_keys` (list[list[str]]): A list of lists of column names. Each inner list
                                         corresponds to a DataFrame in `constraint_dfs`. These are the
                                         names of columns in `seed_df` that define the dimensions
                                         of that constraint. For example, if `constraint_dfs[0]`
                                         is for age by sex, and `seed_df` has columns 'age_category'
                                         and 'gender', then `constraint_keys[0]` would be
                                         `['age_category', 'gender']`. The columns in the
                                         corresponding `constraint_dfs[i]` must also contain these
                                         key column names.
*   `constraint_value_cols` (list[str]): A list of strings. Each string is the name of the
                                        column in the corresponding `constraint_dfs[i]` DataFrame
                                        that holds the target count or total for that marginal.
*   `max_iterations` (int, optional): The maximum number of iterations for the IPF algorithm.
                                     Defaults to `100`.
*   `tolerance` (float, optional): The convergence tolerance. The IPF process stops if the
                                  maximum sum of absolute differences between current weighted
                                  marginals and target marginals (across all constraints)
                                  falls below this value. Defaults to `1e-4`.
*   `total_population_target` (float, optional): If provided, the final calculated weights will be
                                               scaled so that their sum equals this target. If `None`,
                                               the weights will sum to the total of the first
                                               constraint table. Defaults to `None`.
*   `config` (dict, optional): A configuration dictionary, typically from `config.yaml`.
                                 If provided, `max_iterations`, `tolerance`, and `total_population_target`
                                 can be sourced from `config['ipf_synthesizer']` if not given as
                                 direct arguments. Direct arguments take precedence over config values,
                                 which take precedence over hardcoded defaults. Defaults to `None`.


**Attributes:**

*   `weights` (pd.Series): A Pandas Series containing the calculated IPF weights, aligned with the
                           index of the input `seed_df`. Available after `fit()` is called.
*   `converged_` (bool): `True` if the IPF process converged within `max_iterations`, `False` otherwise.
*   `iterations_done_` (int): The number of iterations performed during the last `fit()` call.

**Methods:**

*   `fit()`
    *   Performs the Iterative Proportional Fitting procedure. This method modifies the
        `self.weights` attribute in place. It logs information about the fitting process,
        including convergence status.
    *   **Raises:** `ValueError` for invalid inputs (e.g., empty seed/constraints, mismatched column names).

*   `sample(num_rows: int) -> pd.DataFrame`
    *   Samples `num_rows` from the original `seed_df` with replacement, using the calculated
        `self.weights` as sampling probabilities.
    *   **Parameters:**
        *   `num_rows` (int): The number of synthetic records to generate.
    *   **Returns:** `pd.DataFrame` containing the synthetic population.
    *   **Raises:** `RuntimeError` if `fit()` has not been called successfully or if weights sum to zero.

---
## `src.synthetic_population_generator.comparison`

This module provides functions to compare columns between two DataFrames,
calculating and returning key statistical metrics for evaluation.

### Function `get_numerical_metrics`

```python
get_numerical_metrics(series: pd.Series) -> Dict[str, Any]
```

Calculates summary statistics for a numerical pandas Series.

**Parameters:**
*   `series` (pd.Series): The input numerical series.

**Returns:**
*   `Dict[str, Any]`: A dictionary containing the following metrics:
    *   `count` (int): Number of non-null values.
    *   `mean` (float): Mean of the series.
    *   `std` (float): Standard deviation of the series.
    *   `median` (float): Median of the series.
    *   `min` (float): Minimum value in the series.
    *   `max` (float): Maximum value in the series.
    *   `null_count` (int): Number of null values.
    *   `null_percentage` (float): Percentage of null values (0-100).
    Returns `{'error': 'message'}` if the series is not numerical or an issue occurs.
    For all-null or empty series, relevant stats will be `NaN`.

### Function `get_categorical_metrics`

```python
get_categorical_metrics(series: pd.Series) -> Dict[str, Any]
```

Calculates summary statistics for a categorical (or object/string) pandas Series.

**Parameters:**
*   `series` (pd.Series): The input categorical-like series.

**Returns:**
*   `Dict[str, Any]`: A dictionary containing the following metrics:
    *   `unique_count` (int): Number of unique non-null values.
    *   `mode` (Any): The most frequent value. If multiple modes, returns the first one. "N/A" if all nulls/empty.
    *   `mode_frequency` (int): Frequency of the mode.
    *   `mode_percentage` (float): Percentage of the mode frequency relative to non-null count (0-100). `NaN` if no non-nulls.
    *   `null_count` (int): Number of null values.
    *   `null_percentage` (float): Percentage of null values (0-100).
    Returns `{'error': 'message'}` if the series type is not suitable or an issue occurs.

### Function `compare_columns`

```python
compare_columns(df1: pd.DataFrame, df2: pd.DataFrame, columns: List[str]) -> Dict[str, Dict[str, Any]]
```

Compares specified columns between two DataFrames and returns a dictionary of metrics.

**Parameters:**
*   `df1` (pd.DataFrame): The first DataFrame.
*   `df2` (pd.DataFrame): The second DataFrame.
*   `columns` (List[str]): A list of column names to compare.

**Returns:**
*   `Dict[str, Dict[str, Any]]`: A nested dictionary structured as follows:
    ```
    {
        'column_name': {
            'type': 'numerical' | 'categorical' | 'mixed_types' | 'only_in_df1' | 'only_in_df2' | 'not_found',
            'df1_metrics': { ...metrics from get_numerical/categorical_metrics or {'error': ...} ... },
            'df2_metrics': { ...metrics from get_numerical/categorical_metrics or {'error': ...} ... }
        },
        ...
    }
    ```
    The `type` key indicates the determined type for comparison or the status of the column's presence.
    `df1_metrics` and `df2_metrics` contain the statistical summaries for the column from each DataFrame,
    or an error message if the column is missing, not comparable, or an error occurred during metric calculation.
    The `comparison_type` key indicates how the comparison was made (e.g., 'numerical', 'categorical', 'type_mismatch', 'missing_in_df1', etc.).

---

## `src.synthetic_population_generator.evaluation`

This module provides tools for evaluating the quality of synthetic data against real data,
leveraging the SDV library's evaluation metrics and reports. It supports overall
dataset evaluation as well as targeted evaluation of specific cohorts.

### Function `generate_evaluation_report`

```python
generate_evaluation_report(
    real_df: pd.DataFrame,
    synthetic_df: pd.DataFrame,
    sdv_metadata_path: str = None,
    cohort_definitions_path: str = None,
    report_html_path: str = None,
    output_json_metrics_path: str = None
) -> dict
```

Generates a comprehensive evaluation comparing synthetic data to real data.
It can produce an HTML report (currently placeholder), a JSON file with detailed metrics,
and can perform evaluations on specified cohorts.

**Parameters:**

*   `real_df` (pd.DataFrame): DataFrame containing the real (ground truth) data.
*   `synthetic_df` (pd.DataFrame): DataFrame containing the synthetic data to be evaluated.
*   `sdv_metadata_path` (str, optional): Path to an SDV metadata JSON file. If not provided,
                                       metadata will be auto-detected from `real_df`.
*   `cohort_definitions_path` (str, optional): Path to a JSON file defining cohorts for
                                             targeted evaluation. The JSON should be a dictionary
                                             where keys are cohort names and values are filter
                                             condition dictionaries compatible with
                                             `utils.filter_dataframe`.
*   `report_html_path` (str, optional): Path to save the generated HTML report.
                                        (Note: Full HTML report generation with plots is currently
                                        a placeholder; a basic HTML file with JSON dump of metrics
                                        will be created).
*   `output_json_metrics_path` (str, optional): Path to save detailed evaluation metrics
                                               as a JSON file.

**Returns:**

*   `dict`: A summary dictionary containing key overall quality metrics from the full dataset
            evaluation (e.g., `{"overall_quality_score": 0.85}`). If cohort evaluations
            are performed, it may also include counts of evaluated/skipped/errored cohorts.
            If no file output paths (`report_html_path`, `output_json_metrics_path`) are
            provided, this summary is intended for console display by the CLI.

**Raises:**

*   `EvaluationError`: If critical issues occur during the evaluation process, such as
                       empty input data or failure to load essential configuration.
*   `FileNotFoundError`: If specified file paths (e.g., for metadata or cohort definitions)
                         are not found.
*   `json.JSONDecodeError`: If cohort definition file is not valid JSON.

### Exception `EvaluationError`
```python
EvaluationError
```
Custom exception raised for errors specific to the evaluation module.


---

## `src.synthetic_population_generator.attribute_enhancer`

This module provides tools for enhancing an existing population dataset by synthesizing
additional attributes or re-synthesizing existing ones using SDV models.

### Class `AttributeEnhancer`

```python
AttributeEnhancer(base_pop_df: pd.DataFrame, config_path: str)
```

Orchestrates the attribute enhancement process. It takes a base population DataFrame
and a YAML configuration file that specifies which columns to use for fitting an
SDV model, which new or existing columns to synthesize, and the SDV model settings.

**Parameters:**

*   `base_pop_df` (pd.DataFrame): The base population DataFrame to be enhanced.
*   `config_path` (str): Path to the YAML configuration file. The YAML file should define:
    *   `base_columns_for_fitting` (list): Columns from `base_pop_df` to train the SDV model.
    *   `columns_to_synthesize` (list of dicts): Each dict defines a column to synthesize,
        including `name` (str), `sdtype` (str), and optional `parameters` (dict) for SDV metadata hints
        (e.g., `{"subtype": "integer", "min": 0}`).
    *   `sdv_model_settings` (dict): Contains `model_name` (str) for the SDV model and
        `model_kwargs` (dict) for the SDV model's constructor.

**Methods:**

*   `enhance() -> pd.DataFrame`
    *   Performs the attribute enhancement.
    *   It fits an SDV model (specified in the config) on the `base_columns_for_fitting`
        from the input `base_pop_df`.
    *   It then samples a new dataset of the same length as `base_pop_df`.
    *   Columns specified in `columns_to_synthesize` are taken from this new sample and
        are used to overwrite existing columns or add new columns to the original `base_pop_df`.
    *   **Returns:** `pd.DataFrame` - The enhanced population DataFrame with new/overwritten attributes.
    *   **Raises:** `AttributeEnhancerError` if configuration is invalid, file operations fail,
                    or SDV model fitting/sampling fails.

### Exception `AttributeEnhancerError`
```python
AttributeEnhancerError
```
Custom exception raised for errors specific to `AttributeEnhancer` operations.

---

## `src.synthetic_population_generator.visualization`

This module provides utility functions for creating basic plots to compare
real and synthetic data distributions, or to visualize single datasets.

### Function `plot_histogram_comparison`

```python
plot_histogram_comparison(
    series1: pd.Series,
    series2: Optional[pd.Series] = None,
    column_name: str = 'Data',
    bins: Any = 'auto',
    title: Optional[str] = None,
    save_path: Optional[str] = None
) -> plt.Figure
```

Plots one or two histograms on the same axes for numerical data comparison.
If `series2` is provided, both are plotted with transparency for overlap.

**Parameters:**
*   `series1` (pd.Series): Primary data series.
*   `series2` (pd.Series, optional): Secondary data series for comparison.
*   `column_name` (str): Name of the data column, used for labeling.
*   `bins` (Any): Binning strategy for `seaborn.histplot` (e.g., int, 'auto').
*   `title` (str, optional): Custom plot title.
*   `save_path` (str, optional): If provided, saves the plot to this path.

**Returns:**
*   `matplotlib.figure.Figure`: The generated Matplotlib figure object.

### Function `plot_kde_comparison`

```python
plot_kde_comparison(
    series1: pd.Series,
    series2: Optional[pd.Series] = None,
    column_name: str = 'Data',
    title: Optional[str] = None,
    save_path: Optional[str] = None
) -> plt.Figure
```

Plots one or two Kernel Density Estimate (KDE) plots for numerical data comparison.

**Parameters:** (Similar to `plot_histogram_comparison`)
*   `series1` (pd.Series): Primary data series.
*   `series2` (pd.Series, optional): Secondary data series.
*   `column_name` (str): Column name for labels.
*   `title` (str, optional): Custom plot title.
*   `save_path` (str, optional): Path to save the plot.

**Returns:**
*   `matplotlib.figure.Figure`: The generated Matplotlib figure object.

### Function `plot_categorical_bar_comparison`

```python
plot_categorical_bar_comparison(
    series1: pd.Series,
    series2: Optional[pd.Series] = None,
    column_name: str = 'Data',
    title: Optional[str] = None,
    save_path: Optional[str] = None,
    normalize: bool = True
) -> plt.Figure
```

Plots one or two bar charts for categorical data comparison, showing frequencies or proportions.

**Parameters:** (Similar to `plot_histogram_comparison`, plus `normalize`)
*   `series1` (pd.Series): Primary data series.
*   `series2` (pd.Series, optional): Secondary data series.
*   `column_name` (str): Column name for labels.
*   `title` (str, optional): Custom plot title.
*   `save_path` (str, optional): Path to save the plot.
*   `normalize` (bool): If `True` (default), shows proportions; otherwise, shows raw counts.

**Returns:**
*   `matplotlib.figure.Figure`: The generated Matplotlib figure object.

---

## `src.synthetic_population_generator.data_access_layer`

This module introduces an abstraction layer for interacting with various data sources,
aiming to provide a standardized way to query and retrieve data.

### Exception `DAALError`

```python
DAALError(Exception)
```
Custom exception for Data Access Abstraction Layer (DAAL) specific errors.

### Data Classes

These `TypedDict` classes define standardized structures for DAAL interactions.

*   **`DatasetInfo`**: Basic information about a discoverable dataset.
    ```python
    class DatasetInfo(TypedDict):
        id: str
        name: str
        description: Optional[str]
        source: str
    ```

*   **`DatasetDimension`**: Information about a single dimension in a dataset.
    ```python
    class DatasetDimension(TypedDict):
        id: str
        name: str
        codes: Optional[List[Dict[str, str]]] # e.g., [{'code': 'c1', 'label': 'Code 1'}]
    ```

*   **`DatasetMeasure`**: Information about a single measure in a dataset.
    ```python
    class DatasetMeasure(TypedDict):
        id: str
        name: str
        unit: Optional[str]
    ```

*   **`DatasetDetails`**: Detailed metadata for a specific dataset.
    ```python
    class DatasetDetails(TypedDict):
        id: str
        name: str
        description: Optional[str]
        source: str
        dimensions: Optional[List[DatasetDimension]]
        measures: Optional[List[DatasetMeasure]]
    ```

*   **`StandardizedQuery`**: A structure for querying data. Fields are optional.
    ```python
    class StandardizedQuery(TypedDict, total=False):
        dataset_id: str # Typically required
        dimensions: Optional[List[str]]
        measures: Optional[List[str]]
        filters: Optional[Dict[str, Any]] # e.g., {"Year": 2023, "Age": {"min": 18}}
        time_period: Optional[Dict[str, str]] # e.g., {"start": "2020", "end": "2022"}
        source_hint: Optional[str] # e.g., "StatsNZ", "ABS"
        limit: Optional[int]
    ```

### Abstract Class `AbstractDataProvider`

```python
AbstractDataProvider(ABC)
```
Abstract Base Class defining the common interface for data provider adapters.

**Abstract Methods:**

*   `get_data(self, query: StandardizedQuery) -> pd.DataFrame`
    *   Fetches data based on a `StandardizedQuery`.
    *   Returns: A pandas DataFrame.
    *   Raises: `DAALError` or `NotImplementedError`.

*   `list_datasets(self, filters: Optional[Dict[str, Any]] = None) -> List[DatasetInfo]`
    *   Lists available datasets. (Note: Complex to generalize, may be stubbed).
    *   Returns: List of `DatasetInfo`.
    *   Raises: `DAALError`.

*   `get_dataset_details(self, dataset_id: str) -> DatasetDetails`
    *   Retrieves detailed metadata for a dataset. (Note: Complex, may be stubbed).
    *   Returns: `DatasetDetails` object.
    *   Raises: `DAALError`.


### Class `StatsNZAdapter`

```python
StatsNZAdapter(api_client: StatsNZAPIClient)
```
Adapter for the StatsNZ OData API, implementing `AbstractDataProvider`.

**Parameters:**
*   `api_client` (StatsNZAPIClient): An instance of `StatsNZAPIClient`.

**Methods:**

*   `get_data(self, query: StandardizedQuery) -> pd.DataFrame`
    *   Translates a `StandardizedQuery` to OData parameters and fetches data using the `StatsNZAPIClient`.
    *   Supports translation for `dataset_id` (as collection name), `dimensions`/`measures` (to `$select`), `filters` and `time_period` (to `$filter`), and `limit` (to `$top`).
    *   The filter translation is basic and handles simple equality, list-based OR conditions, and basic ranges (`min`/`max`).

*   `list_datasets(self, filters: Optional[Dict[str, Any]] = None) -> List[DatasetInfo]`
    *   (Basic Implementation) Calls the underlying `StatsNZAPIClient.list_collections()` and maps the result to `DatasetInfo` objects.

*   `get_dataset_details(self, dataset_id: str) -> DatasetDetails`
    *   (Not Implemented) Currently raises `NotImplementedError`. Full OData $metadata parsing is required for a complete implementation.

### Factory Function `get_data_provider`

```python
get_data_provider(source_name: str, config: Dict[str, Any]) -> AbstractDataProvider
```
Factory to get an instance of a data provider adapter.

**Parameters:**
*   `source_name` (str): Name of the data source (e.g., "StatsNZ"). Case-insensitive.
*   `config` (Dict[str, Any]): Application configuration dictionary.

**Returns:**
*   An instance implementing `AbstractDataProvider` (e.g., `StatsNZAdapter`).

**Raises:**
*   `DAALError`: If `source_name` is unknown or adapter initialization fails.

---

## `src.synthetic_population_generator.evaluation`

This module provides tools for evaluating the quality of synthetic data against real data,
leveraging the SDV library's evaluation metrics and reports. It supports overall
dataset evaluation as well as targeted evaluation of specific cohorts.

### Function `generate_evaluation_report`

```python
generate_evaluation_report(
    real_df: pd.DataFrame,
    synthetic_df: pd.DataFrame,
    sdv_metadata_path: str = None,
    cohort_definitions_path: str = None,
    report_html_path: str = None,
    output_json_metrics_path: str = None
) -> dict
```

Generates a comprehensive evaluation comparing synthetic data to real data.
It can produce an HTML report (currently placeholder), a JSON file with detailed metrics,
and can perform evaluations on specified cohorts.

**Parameters:**

*   `real_df` (pd.DataFrame): DataFrame containing the real (ground truth) data.
*   `synthetic_df` (pd.DataFrame): DataFrame containing the synthetic data to be evaluated.
*   `sdv_metadata_path` (str, optional): Path to an SDV metadata JSON file. If not provided,
                                       metadata will be auto-detected from `real_df`.
*   `cohort_definitions_path` (str, optional): Path to a JSON file defining cohorts for
                                             targeted evaluation. The JSON should be a dictionary
                                             where keys are cohort names and values are filter
                                             condition dictionaries compatible with
                                             `utils.filter_dataframe`.
*   `report_html_path` (str, optional): Path to save the generated HTML report.
                                        (Note: Full HTML report generation with plots is currently
                                        a placeholder; a basic HTML file with JSON dump of metrics
                                        will be created).
*   `output_json_metrics_path` (str, optional): Path to save detailed evaluation metrics
                                               as a JSON file.

**Returns:**

*   `dict`: A summary dictionary containing key overall quality metrics from the full dataset
            evaluation (e.g., `{"overall_quality_score": 0.85}`). If cohort evaluations
            are performed, it may also include counts of evaluated/skipped/errored cohorts.
            If no file output paths (`report_html_path`, `output_json_metrics_path`) are
            provided, this summary is intended for console display by the CLI.

**Raises:**

*   `EvaluationError`: If critical issues occur during the evaluation process, such as
                       empty input data or failure to load essential configuration.
*   `FileNotFoundError`: If specified file paths (e.g., for metadata or cohort definitions)
                         are not found.
*   `json.JSONDecodeError`: If cohort definition file is not valid JSON.

### Exception `EvaluationError`
```python
EvaluationError
```
Custom exception raised for errors specific to the evaluation module.


---

## `src.synthetic_population_generator.attribute_enhancer`

This module provides tools for enhancing an existing population dataset by synthesizing
additional attributes or re-synthesizing existing ones using SDV models.

### Class `AttributeEnhancer`

```python
AttributeEnhancer(base_pop_df: pd.DataFrame, config_path: str)
```

Orchestrates the attribute enhancement process. It takes a base population DataFrame
and a YAML configuration file that specifies which columns to use for fitting an
SDV model, which new or existing columns to synthesize, and the SDV model settings.

**Parameters:**

*   `base_pop_df` (pd.DataFrame): The base population DataFrame to be enhanced.
*   `config_path` (str): Path to the YAML configuration file. The YAML file should define:
    *   `base_columns_for_fitting` (list): Columns from `base_pop_df` to train the SDV model.
    *   `columns_to_synthesize` (list of dicts): Each dict defines a column to synthesize,
        including `name` (str), `sdtype` (str), and optional `parameters` (dict) for SDV metadata hints
        (e.g., `{"subtype": "integer", "min": 0}`).
    *   `sdv_model_settings` (dict): Contains `model_name` (str) for the SDV model and
        `model_kwargs` (dict) for the SDV model's constructor.

**Methods:**

*   `enhance() -> pd.DataFrame`
    *   Performs the attribute enhancement.
    *   It fits an SDV model (specified in the config) on the `base_columns_for_fitting`
        from the input `base_pop_df`.
    *   It then samples a new dataset of the same length as `base_pop_df`.
    *   Columns specified in `columns_to_synthesize` are taken from this new sample and
        are used to overwrite existing columns or add new columns to the original `base_pop_df`.
    *   **Returns:** `pd.DataFrame` - The enhanced population DataFrame with new/overwritten attributes.
    *   **Raises:** `AttributeEnhancerError` if configuration is invalid, file operations fail,
                    or SDV model fitting/sampling fails.

### Exception `AttributeEnhancerError`
```python
AttributeEnhancerError
```
Custom exception raised for errors specific to `AttributeEnhancer` operations.

---

*This API reference will be updated as the project evolves and new features are added.*
```
