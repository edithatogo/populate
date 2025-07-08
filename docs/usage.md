# Usage Guide

This guide explains how to install and use the Synthetic Population Generator.

## Configuration (Optional but Recommended)

Before running the tool, you can create a `config.yaml` file in the root of the project to store settings like your StatsNZ API key and default logging level. Copy `config.yaml.example` to `config.yaml` and modify it:

```yaml
# config.yaml
statsnz_api:
  api_key: "YOUR_STATS_NZ_API_KEY_HERE" # Or null if not needed

logging:
  level: "INFO" # DEBUG, INFO, WARNING, ERROR, CRITICAL

# Optional defaults for IPF Synthesizer
ipf_synthesizer:
  max_iterations: 150
  tolerance: 0.0001
  # total_population_target: null # or a specific number
```

*   `statsnz_api:api_key`: Used by `StatsNZAPIClient` if not overridden by direct parameter or CLI option.
*   `logging:level`: Sets the application-wide logging verbosity. Can be overridden by the `--log-level` CLI option.
*   `ipf_synthesizer`: Provides default values for `max_iterations` and `tolerance` for the `IPFSynthesizer` and the `populate synthesize-ipf` command. These can be overridden by direct parameters to the class or options to the CLI command.
*   Ensure `config.yaml` is in your `.gitignore` if it contains sensitive keys.

## Installation

### Prerequisites

*   Python 3.8+
*   pip (Python package installer)
*   Git

### Steps

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/synthetic-population-generator.git # Replace with your actual repository URL
    cd synthetic-population-generator
    ```

2.  **Create and activate a virtual environment (recommended):**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: venv\Scripts\activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
    For development, also install development dependencies:
    ```bash
    pip install -r requirements-dev.txt
    ```

### Installing from a Built Package (Advanced)

If you have built the package from source (e.g., using `python -m build`), you will find `.whl` (wheel) and `.tar.gz` (sdist) files in a `dist/` directory. You can install the package directly from the wheel file:

```bash
pip install dist/synthetic_population_generator-<version>-py3-none-any.whl
```
Replace `<version>` with the actual version number of the built package. This method is typically used for testing local builds or for distribution in environments without PyPI access. For general use, installing from PyPI (once published) or from source as described above is recommended.

## Basic Workflow

The tool can be used as a Python library or via its Command Line Interface (CLI).

### Using as a Python Library

The core functionality involves two main steps:
1.  **Loading data:** Fetching data from the Statistics NZ OData API.
2.  **Generating a synthetic population:** Using the fetched data to train an SDV model and sample synthetic data.

---

#### Step 1: Load Data from Statistics NZ OData API

The `StatsNZAPIClient` in `src.synthetic_population_generator.data_loader` is used to interact with the StatsNZ OData API (`https://api.stats.govt.nz/opendata/v1`).

**Important Considerations:**

*   **API Key:** Some datasets on the StatsNZ OData API might require an API key (`Ocp-Apim-Subscription-Key`). You'll need to obtain this from StatsNZ if necessary.
*   **Collection Name:** You must identify the correct **collection name** (EntitySet name) for the dataset you want to query. This information can typically be found by:
    *   Exploring the StatsNZ data portal (Tatauranga Aotearoa).
    *   Inspecting the OData service's metadata document, usually available at `https://api.stats.govt.nz/opendata/v1/$metadata`.
*   **OData Query Parameters:** For large datasets, it's crucial to use OData query parameters like `$top` (to limit records), `$filter` (to specify conditions), and `$select` (to choose specific columns) to manage the amount of data retrieved.

```python
# In your script:
from src.synthetic_population_generator.data_loader import StatsNZAPIClient
from src.synthetic_population_generator.utils import setup_logging, load_config # Import load_config
import logging
import pandas as pd

# Load configuration (optional, but good practice)
config = load_config() # Looks for config.yaml by default

# Setup logging based on config or defaults
log_level_str = config.get("logging", {}).get("level", "INFO")
setup_logging(log_level_str=log_level_str) # Pass the string from config

logger = logging.getLogger(__name__)

# Initialize the client. It will use api_key from config if not given directly.
# nz_client = StatsNZAPIClient(api_key="DIRECT_KEY_IF_NEEDED_OVERRIDES_CONFIG", config=config)
nz_client = StatsNZAPIClient(config=config)

logger.info(f"Client initialized. API key in use: {'Yes' if nz_client.api_key else 'No'}")

# --- Discovering Collection Names (Conceptual) ---
# The client has a `list_collections()` method, but its success depends on the API's root endpoint structure.
# It's generally more reliable to find collection names from the $metadata document.
# try:
#     logger.info("Attempting to list available collections from API root...")
#     collections = nz_client.list_collections()
#     if collections:
#         logger.info("Found collections/entities:")
#         for coll in collections:
#             logger.info(f"  Name: {coll.get('name')}, URL: {coll.get('url')}")
#     else:
#         logger.info(f"No collections listed at root. Check $metadata: {nz_client.STATS_NZ_ODATA_API_BASE_URL}/$metadata")
# except Exception as e:
#     logger.error(f"Error listing collections: {e}")
# -------------------------------------------------

# --- Fetching Data from a Specific Collection ---
# !!! REPLACE "DPEEstimatesAndProjections" with a valid collection name found from $metadata !!!
COLLECTION_NAME = "DPEEstimatesAndProjections" # Example: Demographic Projection Estimates

# Define OData query parameters (highly recommended)
odata_params = {
    "$top": "50",                               # Get the first 50 records for this example
    # "$filter": "Year eq 2022 and Sex eq 'Total'", # Example: Filter by year and sex
    # "$select": "Year,Age,PopulationCount,Region"  # Example: Select specific columns
}

logger.info(f"Attempting to fetch data from collection: '{COLLECTION_NAME}' with params: {odata_params}")
try:
    real_data_df = nz_client.get_data_from_collection(
        collection_name=COLLECTION_NAME,
        odata_query_params=odata_params
    )
    if not real_data_df.empty:
        logger.info(f"Successfully fetched {len(real_data_df)} rows from '{COLLECTION_NAME}'.")
        print("\nSample of fetched data:")
        print(real_data_df.head())
    else:
        logger.warning(f"No data returned from '{COLLECTION_NAME}'. "
                       "Check collection name, parameters, and if an API key is needed.")
except requests.exceptions.HTTPError as he:
    logger.error(f"HTTP Error fetching data: {he.response.status_code} - {he.response.text[:200]}")
except Exception as e:
    logger.error(f"An unexpected error occurred: {e}", exc_info=True)

# If data fetching failed or returned empty, create a placeholder for subsequent steps
if 'real_data_df' not in locals() or real_data_df.empty:
    logger.warning("Using placeholder data for demonstration as data fetching was not successful.")
    real_data_df = pd.DataFrame({
        'age': [25, 30, 22, 45, 33, 50, 28, 35, 40, 29],
        'income': [50000, 60000, 45000, 90000, 75000, 120000, 55000, 80000, 100000, 62000],
        'education_level': ['Bachelors', 'Masters', 'High School', 'PhD', 'Bachelors', 'Masters', 'Bachelors', 'PhD', 'Masters', 'Bachelors']
    })
    logger.info("\nUsing sample placeholder data:")
    logger.info(f"Placeholder Data Head:\n{real_data_df.head()}")

```

---

#### Step 2: Generate Synthetic Population

Once you have your data in a Pandas DataFrame (from StatsNZ or another source), use the `PopulationSynthesizer` from `src.synthetic_population_generator.population_generator`.

```python
# Assuming real_data_df is loaded as shown above
from src.synthetic_population_generator.population_generator import PopulationSynthesizer

if real_data_df.empty:
    logger.error("Input data (real_data_df) is empty. Cannot proceed with synthesis.")
else:
    logger.info("\n--- Synthetic Population Generation ---")
    # Initialize the synthesizer, optionally specifying the model
    # synthesizer = PopulationSynthesizer(model_name='GaussianCopula')
    synthesizer = PopulationSynthesizer(model_name='FAST_ML') # Default, or choose another

    # Fit the model to your data.
    # SDV will attempt to auto-detect metadata if not provided during __init__ or to fit().
    # You can also provide explicit metadata if needed (see docs/api.md and SDV documentation).
    try:
        logger.info("Fitting the SDV model to the fetched data...")
        synthesizer.fit(real_data_df) # Auto-detects metadata
        logger.info("SDV model fitting complete.")
        logger.debug(f"Detected/used metadata: {synthesizer.get_metadata()}")

        # Generate a synthetic population of a desired size
        num_synthetic_rows = 100 # Generate 100 synthetic individuals
        logger.info(f"Generating {num_synthetic_rows} synthetic individuals...")
        synthetic_df = synthesizer.sample(num_rows=num_synthetic_rows)

        logger.info("Synthetic population generated successfully:")
        logger.info(f"Generated Synthetic Data Head:\n{synthetic_df.head()}") # Changed from print to logger
        # print(f"\nGenerated {len(synthetic_df)} synthetic rows with {len(synthetic_df.columns)} columns.")

        # Optional: Save the synthetic data
        # synthetic_df.to_csv("synthetic_population_output.csv", index=False)
        # logger.info("Synthetic data saved to synthetic_population_output.csv")

    except ValueError as ve:
        logger.error(f"ValueError during synthesis: {ve}")
    except RuntimeError as re:
        logger.error(f"RuntimeError during synthesis: {re}")
    except Exception as e:
        logger.error(f"An unexpected error occurred during synthesis: {e}", exc_info=True)
```

---
### Using the Command Line Interface (CLI)

The `populate` CLI provides commands for common operations. Ensure you have installed the package (e.g., `pip install .` from the project root, or `pip install synthetic-population-generator` if published).

**Global Options:**
*   `--config-file FILEPATH`: Path to your `config.yaml`. Default: `config.yaml`.
*   `--log-level LEVEL`: Overrides log level from config. Options: `DEBUG, INFO, WARNING, ERROR, CRITICAL`.
*   `-h, --help`: Show help message.
*   `--version`: Show package version.

**Commands:**

1.  **`list-collections`**: Lists available data collections from the StatsNZ OData API root.
    ```bash
    populate list-collections
    populate list-collections --api-key "YOUR_API_KEY"
    ```
    *Note: This provides a speculative list. Always check the `$metadata` document of the service for definitive collection names.*

2.  **`fetch-data`**: Fetches data from a specified StatsNZ OData collection.
    ```bash
    populate fetch-data <COLLECTION_NAME> -o <output_file.csv> [OPTIONS]
    ```
    *   **Example:**
        ```bash
        populate fetch-data DPEEstimatesAndProjections -o data/estimates.csv --odata-top 500 --odata-filter "Year eq 2023"
        ```
    *   **Key Options:**
        *   `<COLLECTION_NAME>`: (Required) Name of the OData collection.
        *   `-o, --output-file FILEPATH`: (Required) Path to save the CSV.
        *   `--odata-filter "QUERY"`: Filter data (e.g., `"Year eq 2023 and Sex eq 'Female'"`).
        *   `--odata-select "COLUMNS"`: Select specific columns (e.g., `"Year,Age,Value"`).
        *   `--odata-top N`: Fetch only the top N records.
        *   `--api-key KEY_STRING`: API key, overrides config.

3.  **`fetch-abs-data`**: Fetches data from an Australian Bureau of Statistics (ABS) dataflow.
    ```bash
    populate fetch-abs-data --dataflow-id <DATAFLOW_ID> -o <output_file.csv> [OPTIONS]
    ```
    *   **Purpose:** Retrieves data from the ABS Data API, which uses an SDMX-based RESTful service. This is useful for obtaining Australian statistical data for analysis or as input for synthetic data generation (e.g., as constraint tables for IPF). The ABS API does not require an API key.
    *   **Finding `dataflow-id` and `series-key`:**
        *   `dataflow-id`: You will need to find the specific ID for the dataset you want. These are often found by browsing the ABS website, looking for data cubes, or using their TableBuilder/DataExplorer tools which might reference underlying dataflow IDs. Example: `ABS_ANNUAL_ERP_ASGS2021` (Estimated Resident Population).
        *   `series-key`: This is an SDMX concept to filter by specific dimensions. It's a dot-separated string of dimension values (e.g., `REGION.SEX.AGEGROUP`). Use `"all"` to get all series. Constructing these keys requires understanding the dataflow's structure (dimensions).
    *   **Example:**
        ```bash
        # Fetch all series for Estimated Resident Population (hypothetical dataflow ID)
        populate fetch-abs-data --dataflow-id ABS_ANNUAL_ERP_ASGS2021 \
          -o data/abs_erp_all.csv \
          --start-period 2021 --end-period 2022 \
          --output-format csv

        # Fetch specific series (e.g., total persons for Australia)
        # The series key 'AUS.3.ALL_AGES.TT' would be specific to the dataflow's dimensions
        populate fetch-abs-data --dataflow-id SOME_DATAFLOW_ID \
          --series-key "AUS.3.ALL_AGES.TT" \
          -o data/abs_specific_series.csv \
          --output-format csv
        ```
    *   **Key Options:**
        *   `--dataflow-id TEXT`: (Required) The ID of the ABS dataflow.
        *   `-o, --output-file FILEPATH`: (Required) Path to save the fetched data.
        *   `--agency-id TEXT`: Agency ID for the dataflow (default: `ABS`).
        *   `--series-key TEXT`: Series key to filter dimensions (default: `all`).
        *   `--start-period TEXT`, `--end-period TEXT`: Filter by time period.
        *   `--updated-after TEXT`: Filter data updated after a specific date (YYYY-MM-DD).
        *   `--first-n-observations INT`, `--last-n-observations INT`: Limit observations.
        *   `--dimension-at-observation TEXT`: How dimensions are represented (default: `AllDimensions` for flat CSV).
        *   `--detail TEXT`: Level of detail (e.g., `dataonly`, `serieskeysonly`, `full`; default: `dataonly`).
        *   `--output-format [csv|json]`: Desired output format (default: `csv`). CSV is generally recommended for direct use in data frames.

4.  **`synthesize`**: Generates a synthetic population from an input CSV file.
    ```bash
    populate synthesize <input_file.csv> -o <synthetic_output.csv> -n <num_rows> [OPTIONS]
    ```
    *   **Example:**
        ```bash
        populate synthesize data/estimates.csv -o data/synthetic_estimates.csv -n 1000
        populate synthesize data/estimates.csv -o data/synth_meta.csv -n 500 --metadata-path config/my_metadata.json
        ```
    *   **Key Options:**
        *   `<INPUT_CSV_PATH>`: (Required) Path to the real data CSV.
        *   `-o, --output-file FILEPATH`: (Required) Path to save the synthetic CSV.
        *   `-n, --num-rows N`: (Required) Number of synthetic rows to generate.
        *   `--metadata-path METADATA_JSON_PATH`: Path to an SDV metadata JSON file. If not given, metadata is auto-detected.
        *   `-m, --model-name MODEL`: Name of the SDV model to use (e.g., `FAST_ML`, `GaussianCopula`, `CTGAN`, `TVAE`). Default: `FAST_ML`.
        *   `--model-kwargs JSON_STRING`: (Optional) JSON string of keyword arguments for the SDV model constructor (e.g., `'{"epochs": 100, "verbose": false}'`). This allows passing specific hyperparameters to the selected SDV model. Ensure quotes within the JSON string are properly escaped if providing directly on the command line.

5.  **`generate-seed`**: Generates seed microdata from a YAML parameter definition file.
    ```bash
    populate generate-seed --parameters <params.yaml> --output-seed <output_seed.csv> --num-rows <N>
    ```
    *   **Purpose:** Creates a synthetic seed dataset based on user-defined parameters for each column, such as data types, ranges, categories, and distributions. This is useful when a real seed dataset is unavailable or needs to be constructed with specific characteristics.
    *   **Example YAML (`params.yaml`):**
        ```yaml
        # params.yaml
        dataset_name: "my_custom_seed"
        description: "Seed data for testing population synthesis."
        num_rows: 1000 # Default number of rows if --num-rows CLI option is not used

        columns:
          - name: "person_id"
            sdtype: "id"
            parameters:
              id_type: "uuid" # Or "integer_sequential"
          - name: "age"
            sdtype: "numerical"
            parameters:
              subtype: "integer"
              min: 0
              max: 95
          - name: "gender"
            sdtype: "categorical"
            parameters:
              categories: ["Male", "Female", "Other"]
              # probabilities: [0.48, 0.49, 0.03] # Optional
          - name: "income_band"
            sdtype: "numerical"
            parameters:
              subtype: "integer"
              distribution: "uniform"
              min: 1
              max: 5
          - name: "registration_date"
            sdtype: "datetime"
            parameters:
              format: "%Y-%m-%d"
              start: "2021-01-01"
              end: "2023-12-31"
        ```
    *   **Example CLI Usage:**
        ```bash
        populate generate-seed --parameters config/seed_definitions.yaml --output-seed data/generated_seed.csv --num-rows 5000
        ```
    *   **Key Options:**
        *   `--parameters FILEPATH, -p FILEPATH`: (Required) Path to the YAML file defining seed generation parameters.
        *   `--output-seed FILEPATH, -o FILEPATH`: (Required) Path to save the generated seed data CSV file.
        *   `--num-rows N, -n N`: (Required) Number of seed records to generate. Overrides `num_rows` in the YAML file if both are present.

6.  **`filter-data`**: Filters rows from an input CSV based on JSON conditions. Useful for preparing cohort-specific seed data or constraints.
    ```bash
    populate filter-data <INPUT_CSV> -o <OUTPUT_CSV> -c <CONDITIONS_JSON_STRING>
    # OR using a conditions file:
    populate filter-data <INPUT_CSV> -o <OUTPUT_CSV> -cf <conditions_file.json>
    ```
    *   **Purpose:** Filters rows from an input CSV file based on conditions defined either as a JSON string directly on the command line (`-c`) or loaded from a JSON file (`-cf`). This is highly useful for preparing cohort-specific seed datasets or for tailoring aggregate constraint tables for IPF by selecting relevant subsets.
    *   **Conditions Format:** The JSON (whether provided as a string or in a file) must be an object where keys are column names and values define the filter criteria. Supported formats include:
        *   Exact match: `{"column_name": "exact_value"}`
        *   List of exact matches (OR logic for that column): `{"column_name": ["value1", "value2"]}`
        *   Comparison: `{"column_name": [operator_string, value]}` (e.g., `{"age": [">=", 18]}`). Supported operators: `">", "<", ">=", "<=", "==", "!="`.
    *   **Example (using JSON string):**
        ```bash
        populate filter-data full_seed_data.csv -o cohort_A_seed.csv -c '{"age_group": ["<", "50"], "region_code": "REG12"}'
        ```
    *   **Example (using JSON file `filters.json`):**
        Content of `filters.json`:
        ```json
        {
          "age_group": ["<", "50"],
          "region_code": "REG12"
        }
        ```
        Command:
        ```bash
        populate filter-data full_seed_data.csv -o cohort_A_seed.csv -cf filters.json
        ```
    *   **Key Options:** (See `populate filter-data -h` for full list)
        *   `<INPUT_CSV>`: (Required) Path to the input CSV file.
        *   `-o, --output-file OUTPUT_CSV`: (Required) Path to save the filtered CSV.
        *   `-c, --conditions JSON_STRING`: JSON string defining filter conditions.
        *   `-cf, --conditions-file FILEPATH`: Path to a JSON file defining filter conditions. (Use either `-c` or `-cf`).

7.  **`synthesize-ipf`**: Generates a synthetic population using Iterative Proportional Fitting.
    ```bash
    populate synthesize-ipf --seed <seed.csv> -cc <constraint1.csv> -ck <keys1> -cv <val1> \
                            [-cc <constraint2.csv> -ck <keys2> -cv <val2> ...] \
                            -o <output_pop.csv> -n <num_rows> [IPF_OPTIONS]
    ```
    *   **Example (Two Constraints):**
        ```bash
        populate synthesize-ipf --seed seed_microdata.csv \
          --constraint-csv age_sex_marginals.csv --constraint-keys "age_group,sex" --constraint-values "count" \
          --constraint-csv region_income_marginals.csv --constraint-keys "region,income_band" --constraint-values "population" \
          -o ipf_synthetic_pop.csv -n 10000 \
          --max-iterations 150 --tolerance 1e-5
        ```
    *   **Key Options:** (See `populate synthesize-ipf -h` for full list)
        *   `--seed-csv FILEPATH`: (Required) Seed microdata.
        *   `-cc, --constraint-csv FILEPATH`: (Required, Multiple) Path to a constraint table CSV.
        *   `-ck, --constraint-keys "KEYS"`: (Required, Multiple) Comma-separated seed column names for dimensions of the corresponding constraint table.
        *   `-cv, --constraint-values NAME`: (Required, Multiple) Name of the value/count column in the corresponding constraint table.
        *   `-o, --output-file FILEPATH`: (Required) Output path for the synthetic population.
        *   `-n, --num-rows N`: (Required) Number of synthetic individuals to sample.
        *   `--max-iterations INT`: Max iterations for IPF. Defaults to value in `config.yaml` or 100.
        *   `--tolerance FLOAT`: Convergence tolerance. Defaults to value in `config.yaml` or 1e-4.
        *   `--total-pop-target FLOAT`: Optional target total population. Defaults to value in `config.yaml` or sum of first constraint.
    *   **IPF Parameter Configuration:** The `max-iterations`, `tolerance`, and `total-pop-target` for the IPF process can be set in the `config.yaml` file under the `ipf_synthesizer` section. CLI options for these parameters will override any values set in the configuration file. If neither CLI nor config specifies a value, internal defaults are used (100 for iterations, 1e-4 for tolerance, and sum of first constraint for total population target if applicable).
    *   **Constraint Table CSV Format:**
        *   Each constraint table provided via `--constraint-csv` must be a CSV file.
        *   It should contain columns that match the dimension names specified in the corresponding `--constraint-keys` option. These dimension column names in the constraint CSV must also match column names present in your `--seed-csv` file.
        *   It must also contain one column holding the target numerical values (e.g., population counts, household counts) for each combination of dimension categories. The name of this value column is specified using the `--constraint-values` option.
        *   **Example Constraint CSV (`age_sex_marginals.csv`):**
            ```csv
            age_group,sex,target_pop
            "0-19",Male,5000
            "0-19",Female,4800
            "20-39",Male,7000
            "20-39",Female,7200
            "40-59",Male,6500
            "40-59",Female,6800
            "60+",Male,4000
            "60+",Female,4500
            ```
            If using this with `... -cc age_sex_marginals.csv -ck "age_group,sex" -cv "target_pop" ...`, your seed data must also have `age_group` and `sex` columns with matching categories.

8.  **`combine-datasets`**: Combines multiple input CSV files into a single output CSV file.
    ```bash
    populate combine-datasets -i <input1.csv> -i <input2.csv> ... -o <combined_output.csv>
    ```
    *   **Example:**
        ```bash
        populate combine-datasets -i cohort_A_synth.csv -i cohort_B_synth.csv -o final_population.csv
        ```
    *   **Key Options:**
        *   `-i, --input-file FILEPATH`: (Required, Multiple) Path to an input CSV file.
        *   `-o, --output-file FILEPATH`: (Required) Path to save the combined CSV.
        *   `--add-source-column TEXT`: (Optional) If provided, this name is used for a new column that will be added to the combined dataset. This column will contain the 0-based index of the input file from which each row originated, allowing easy identification of records from different source datasets. For example, if two files are combined, rows from the first file will have '0' in this column, and rows from the second file will have '1'.

9.  **`evaluate`**: Evaluates synthetic data quality against real data.
    ```bash
    populate evaluate --real <real_data.csv> --synthetic <synthetic_data.csv> [OPTIONS]
    ```
    *   **Purpose:** This command provides a comprehensive suite for evaluating the quality of a synthetic dataset by comparing it against a real (ground truth) dataset. It leverages SDV's evaluation capabilities and can produce detailed metrics and reports. It also supports cohort-specific evaluation if cohort definitions are provided.
    *   **Example:**
        ```bash
        populate evaluate --real data/real_population.csv --synthetic data/ipf_synthetic_pop.csv \
          --sdv-metadata config/sdv_metadata.json \
          --cohort-definitions config/cohorts.json \
          --report-html reports/evaluation_report.html \
          --output-json-metrics reports/evaluation_metrics.json
        ```
    *   **Key Options:**
        *   `--real FILEPATH, -r FILEPATH`: (Required) Path to the CSV file containing the real data.
        *   `--synthetic FILEPATH, -s FILEPATH`: (Required) Path to the CSV file containing the synthetic data.
        *   `--sdv-metadata FILEPATH, -m FILEPATH`: (Optional) Path to an SDV metadata JSON file. If not provided, metadata will be auto-detected from the real data.
        *   `--cohort-definitions FILEPATH, -cd FILEPATH`: (Optional) Path to a JSON file defining cohorts for targeted evaluation.
        *   `--report-html FILEPATH, -rh FILEPATH`: (Optional) Path to save the generated HTML evaluation report. (Note: Full HTML report with plots is currently a placeholder; a basic HTML file with JSON dump of metrics will be created).
        *   `--output-json-metrics FILEPATH, -ojm FILEPATH`: (Optional) Path to save detailed evaluation metrics as a JSON file.
    *   **Cohort Definition File Format (`cohorts.json` example):**
        ```json
        {
          "cohort_young_urban": {
            "age_group": ["<", 30],
            "urban_rural_status": "Urban"
          },
          "cohort_senior_rural": {
            "age_group": [">=", 65],
            "urban_rural_status": "Rural"
          }
        }
        ```
        Each key is a cohort name, and the value is a dictionary of filter conditions compatible with `utils.filter_dataframe` (and thus the `populate filter-data` command).

10. **`compare-data`**: Compares specified columns between two CSV datasets.
    ```bash
    populate compare-data --file1 <file1.csv> --file2 <file2.csv> --columns "col1,col2,..."
    ```
    *   **Purpose:** Useful for evaluating the similarity between two datasets, such as a real dataset and a synthetic one, or two different synthetic cohorts. It calculates and displays key summary statistics side-by-side for the specified columns.
    *   **Example:**
        ```bash
        populate compare-data --file1 real_data.csv --file2 synthetic_data.csv --columns "Age,Income,Region"
        ```
    *   **Key Options:**
        *   `--file1 FILE_PATH`: (Required) Path to the first CSV dataset (e.g., baseline or real data).
        *   `--file2 FILE_PATH`: (Required) Path to the second CSV dataset (e.g., synthetic data).
        *   `--columns "COL_LIST"`: (Required) Comma-separated string of column names to compare.
    *   **Output:** The command prints a human-readable text report to the console, showing side-by-side metrics for each compared column. Metrics include mean, std, median, min, max, null counts for numerical columns, and unique counts, mode, mode frequency, null counts for categorical columns. The report also indicates the comparison type (e.g., numerical, categorical) and data types of the columns in each file.

11. **`enhance-attributes`**: Enhances an existing population dataset by synthesizing additional or improved attributes using SDV models.
    ```bash
    populate enhance-attributes --input-pop <base_population.csv> --config <sdv_enhance_config.yaml> -o <enhanced_population.csv>
    ```
    *   **Purpose:** This command allows you to take a base population (e.g., one generated by IPF that has good structural properties but might lack detailed inter-variable relationships or specific complex attributes) and use SDV to synthesize new attributes or refine existing ones.
    *   **Configuration (`sdv_enhance_config.yaml`):** This YAML file is crucial and defines:
        *   `base_columns_for_fitting`: Which columns from the input population to use for training the SDV model.
        *   `columns_to_synthesize`: A list of columns to be generated by SDV. Each entry specifies the `name`, `sdtype`, and optionally `parameters` (like SDV metadata hints, e.g., `{"subtype": "integer", "min": 0}`). If a synthesized column name matches one in the input population, it will be overwritten; otherwise, it's added as a new column.
        *   `sdv_model_settings`: Specifies the `model_name` (e.g., `GaussianCopula`, `CTGAN`) and any `model_kwargs` (e.g., `{"epochs": 100}`) for the SDV synthesizer.
    *   **Example `sdv_enhance_config.yaml`:**
        ```yaml
        # sdv_enhance_config.yaml
        base_columns_for_fitting:
          - "age_group"
          - "sex"
          - "region"
          - "education_level" # Existing column used for fitting
        columns_to_synthesize:
          - name: "detailed_occupation" # New column
            sdtype: "categorical"
          - name: "annual_income"       # New or to-be-refined column
            sdtype: "numerical"
            parameters: {"subtype": "integer", "min": 10000}
          - name: "education_level"       # Re-synthesize to capture learned relationships
            sdtype: "categorical"
        sdv_model_settings:
          model_name: "CTGAN"
          model_kwargs: {"epochs": 50, "verbose": false} # Example kwargs
        ```
    *   **Example CLI Usage:**
        ```bash
        populate enhance-attributes --input-pop output/ipf_result.csv --config config/sdv_refinement.yaml -o output/final_enhanced_pop.csv
        ```
    *   **Key Options:**
        *   `--input-pop FILEPATH`: (Required) Path to the base input population CSV.
        *   `--config FILEPATH` or `-cfg FILEPATH`: (Required) Path to the YAML configuration file for attribute enhancement.
        *   `-o, --output-pop FILEPATH`: (Required) Path to save the output CSV with enhanced attributes.

12. **`plot-column`**: Generates a plot for a specified column from a CSV file.
    ```bash
    populate plot-column -i <input.csv> -c <column_name> -pt <plot_type> [-o <output.png>] [OPTIONS]
    ```
    *   **Purpose:** Provides a quick way to visualize the distribution of a single column in a dataset. Supports histograms, bar plots (for categorical data), and Kernel Density Estimates (KDEs).
    *   **Example:**
        ```bash
        # Generate a histogram for the 'Age' column and save it
        populate plot-column -i data/my_data.csv -c Age -pt hist -o plots/age_histogram.png

        # Display a bar plot for the 'Region' column (interactively)
        populate plot-column -i data/my_data.csv -c Region -pt bar
        ```
    *   **Key Options:**
        *   `--input-file FILEPATH, -i FILEPATH`: (Required) Path to the input CSV data file.
        *   `--column-name TEXT, -c TEXT`: (Required) Name of the column to plot.
        *   `--plot-type [hist|bar|kde], -pt [hist|bar|kde]`: Type of plot to generate (default: `hist`).
        *   `--output-file FILEPATH, -o FILEPATH`: (Optional) Path to save the plot image. If not provided, the plot will be displayed interactively (requires a GUI backend for matplotlib).
        *   `--title TEXT, -t TEXT`: (Optional) Custom title for the plot.
        *   `--bins INT`: (Optional, default: 30) Number of bins to use for histograms.
        *   `--normalize / --no-normalize`: (Optional, default: True for normalize) For bar plots, whether to show proportions (normalized) or raw counts.

---
### Workflow Example: Generating a Population with IPF using StatsNZ Aggregate Data

This conceptual workflow shows how you might use the tools together.

**1. Identify Aggregate Data Needs for IPF:**
   Let's say you want to synthesize a population for a specific region, and you need marginal constraints for:
   *   Age group by Sex.
   *   Household size.
   You also have (or will generate) a seed microdata file (`seed.csv`) that contains columns like `age_group`, `sex`, `household_size`, and `region`.

**2. Fetch Aggregate Data (Constraint Tables) from StatsNZ:**
   *   **Research:** Use the StatsNZ Data Portal or its OData `$metadata` endpoint (`https://api.stats.govt.nz/opendata/v1/$metadata`) to find the OData `COLLECTION_NAME`s and relevant filter/select parameters for your desired aggregate tables.
   *   **Fetch Age by Sex table:**
     ```bash
     # (Hypothetical - replace with actual collection and params)
     populate fetch-data SomeAgeSexCollection -o age_sex_constraints.csv \
       --odata-filter "RegionID eq 'YOUR_REGION_ID' and Year eq 2023" \
       --odata-select "AgeGroup,Sex,PopulationCount" \
       --api-key "YOUR_KEY_IF_NEEDED"
     ```
     *Ensure `age_sex_constraints.csv` has columns like `AgeGroup`, `Sex`, `PopulationCount`.*
   *   **Fetch Household Size table:**
     ```bash
     # (Hypothetical)
     populate fetch-data SomeHouseholdSizeCollection -o hh_size_constraints.csv \
       --odata-filter "RegionID eq 'YOUR_REGION_ID' and Year eq 2023" \
       --odata-select "HouseholdSize,NumberOfHouseholds" \
       --api-key "YOUR_KEY_IF_NEEDED"
     ```
     *Ensure `hh_size_constraints.csv` has columns like `HouseholdSize`, `NumberOfHouseholds`.*
   *   **Alternative: Fetching Aggregate Data from ABS:**
     Similarly, you could use the `populate fetch-abs-data` command to retrieve data from the Australian Bureau of Statistics.
     ```bash
     # (Hypothetical - replace with actual ABS dataflow_id and params)
     populate fetch-abs-data --dataflow-id YOUR_ABS_DATAFLOW_ID \
       -o abs_constraint_table.csv \
       --series-key "YOUR.SERIES.KEY" \
       --start-period 2022 --end-period 2022 \
       --output-format csv
     ```
     *   **Important:** After fetching data from ABS (or any source), you must ensure the resulting CSV (`abs_constraint_table.csv` in this example) is formatted correctly to serve as an IPF constraint table. This means it needs appropriate dimension columns (that will match your seed data) and a single value column representing the target counts/totals. You might need to perform data cleaning, column renaming, or aggregation using other tools or scripts to prepare the fetched data. Refer to the "Constraint Table CSV Format" documented under the `populate synthesize-ipf` command for details.

**3. Prepare Seed Data (if necessary):**
   *   If your `seed.csv` is for a larger area or needs adjustment, you might use `populate filter-data` to create a region-specific seed, or ensure its columns match the dimensions in your constraint tables (e.g., `age_group` in seed matches `AgeGroup` in constraint).

**4. Run IPF Synthesis:**
   ```bash
   populate synthesize-ipf --seed seed.csv \
     -cc age_sex_constraints.csv -ck "age_group,sex" -cv "PopulationCount" \
     -cc hh_size_constraints.csv -ck "household_size" -cv "NumberOfHouseholds" \
     -o my_synthetic_population.csv -n 50000
   ```
   *   This assumes your `seed.csv` has columns named `age_group`, `sex`, and `household_size` that align with the dimensions in your fetched constraint tables.

This workflow demonstrates how `fetch-data` can be used to obtain the aggregate totals that `synthesize-ipf` then uses to reweight the seed population.

---

### Advanced Workflow: Cohort-Based Synthesis

For more complex scenarios, you might need to generate synthetic populations for different segments (cohorts) of the population, each with its own characteristics or constraints. This toolset allows you to perform such cohort-based synthesis by combining several commands:

1.  **Prepare Initial Seed Data:** Start with a broad seed dataset (either existing or generated using `populate generate-seed`).
2.  **Filter for Cohorts:** Use `populate filter-data` to create separate seed CSV files for each specific cohort based on their defining attributes (e.g., age group, region).
3.  **Apply Cohort-Specific Constraints:** Use `populate synthesize-ipf` for each cohort, applying constraint tables relevant to that cohort's specific demographic context or the attributes you are trying to model for them.
4.  **Combine Results:** Use `populate combine-datasets` to merge the synthesized data for each cohort into a single, comprehensive synthetic population file, optionally adding a column to identify the source cohort for each record.

This approach provides flexibility in modeling diverse populations where different segments behave differently or are subject to different external factors.

**For a detailed step-by-step example of a cohort-based workflow, please refer to the [Detailed Cohort Synthesis Workflow Guide](cohort_workflows.md).**

---
### Full Python Script Example (`run_full_example.py`)

You can combine the library steps into a script. Create a file named `run_full_example.py` in the project root:

```python
# run_full_example.py
import pandas as pd
import logging
import requests # For specific exception handling

from src.synthetic_population_generator.data_loader import StatsNZAPIClient
from src.synthetic_population_generator.population_generator import PopulationSynthesizer
from src.synthetic_population_generator.utils import setup_logging, load_config # Import load_config

def main():
    # Load configuration first
    config = load_config()

    # Setup logging based on config or defaults
    log_level_str = config.get("logging", {}).get("level", "INFO")
    setup_logging(log_level_str=log_level_str)

    logger = logging.getLogger(__name__)
    logger.info("--- Starting Synthetic Population Generation Example ---")
    logger.debug(f"Using configuration: {config}")


    # --- Step 1: Load Data from StatsNZ ---
    logger.info("\n--- Stage 1: Data Loading ---")
    # Initialize client, passing the loaded config.
    # API key from config will be used if 'api_key' is not directly passed to StatsNZAPIClient.
    nz_client = StatsNZAPIClient(config=config)
    logger.info(f"StatsNZAPIClient initialized. API key in use: {'Yes' if nz_client.api_key else 'No'}")


    # !!! CRITICAL: Replace with a valid collection name from StatsNZ OData $metadata !!!
    # Example: "DPEEstimatesAndProjections", "BenefitFactSheets", etc.
    # Check https://api.stats.govt.nz/opendata/v1/$metadata
    COLLECTION_NAME = "DPEEstimatesAndProjections" # <<< MUST BE VERIFIED AND VALID (Example name)

    odata_params = {
        "$top": "200", # Fetch a small sample for the example
        # Add $filter or $select as needed for the chosen COLLECTION_NAME
        # Example: "$filter": "Dim_Time_GenericKey eq '2023M06'" # This field may not exist in DPE...
    }

    real_data_df = pd.DataFrame() # Initialize empty DataFrame

    logger.info(f"Attempting to fetch data from StatsNZ collection: '{COLLECTION_NAME}' with params: {odata_params}")
    try:
        real_data_df = nz_client.get_data_from_collection(
            collection_name=COLLECTION_NAME,
            odata_query_params=odata_params
        )
        if not real_data_df.empty:
            logger.info(f"Successfully fetched {len(real_data_df)} rows from '{COLLECTION_NAME}'.")
            logger.debug(f"Fetched data sample:\n{real_data_df.head()}")
        else:
            logger.warning(f"No data returned from '{COLLECTION_NAME}'.")
    except requests.exceptions.HTTPError as he:
        logger.error(f"HTTP Error during data fetching: {he.response.status_code} - {he.response.text[:200]}...")
        if he.response.status_code == 404:
             logger.error(f"Collection '{COLLECTION_NAME}' not found. Please verify the name against $metadata.")
        elif he.response.status_code in [401, 403]:
             logger.error("Authentication/Authorization error. Does this collection require an API key?")
    except Exception as e:
        logger.error(f"An unexpected error occurred during data fetching: {e}", exc_info=True)

    if real_data_df.empty:
        logger.error("Data fetching failed or returned no data. Cannot proceed with synthesis based on API data.")
        logger.info("Consider using a local CSV or placeholder data if API access is an issue.")
        # Example: real_data_df = pd.read_csv("my_local_data.csv")
        return # Exit if no data

    # --- Step 2: Generate Synthetic Population ---
    logger.info("\n--- Stage 2: Synthetic Population Generation ---")

    # Choose the model to use
    # model_to_use = 'GaussianCopula'
    # model_to_use = 'CTGAN' # Requires PyTorch, can be slower
    model_to_use = 'FAST_ML' # Default
    # model_kwargs_for_example = {'epochs': 5} if model_to_use in ['CTGAN', 'TVAE'] else {} # Small epochs for example
    model_kwargs_for_example = {}


    synthesizer = PopulationSynthesizer(model_name=model_to_use, model_kwargs=model_kwargs_for_example)

    try:
        logger.info(f"Fitting the SDV model ({model_to_use}) to the fetched data...")
        synthesizer.fit(real_data_df)
        logger.info("SDV model fitting complete.")
        logger.debug(f"SDV Metadata used/detected: {synthesizer.get_metadata()}")

        num_synthetic_rows = 500
        logger.info(f"Generating {num_synthetic_rows} synthetic individuals...")
        synthetic_df = synthesizer.sample(num_rows=num_synthetic_rows)

        logger.info(f"Synthetic population generated successfully ({len(synthetic_df)} rows).")
        logger.info(f"Sample of synthetic data:\n{synthetic_df.head()}")

        # To save the output:
        # output_filename = f"synthetic_data_{COLLECTION_NAME}.csv"
        # synthetic_df.to_csv(output_filename, index=False)
        # logger.info(f"Synthetic data saved to {output_filename}")

    except Exception as e:
        logger.error(f"An error occurred during synthetic data generation: {e}", exc_info=True)

    logger.info("\n--- Example Finished ---")

if __name__ == "__main__":
    main()
```

**To run this example:**
1.  Save the code above as `run_full_example.py` in the root of your project.
2.  **Crucially, update `COLLECTION_NAME`** in the script to a valid collection name you have identified from the StatsNZ OData API.
3.  Ensure your virtual environment is active and dependencies are installed.
4.  Run from the terminal: `python run_full_example.py`.

---

## Advanced Usage

*   **Customizing SDV Models:** The `PopulationSynthesizer` currently uses SDV's `SingleTablePreset(name='FAST_ML')`. You can modify `population_generator.py` to:
    *   Use other SDV synthesizers. The `PopulationSynthesizer` class now supports `FAST_ML` (default), `GaussianCopula`, `CTGAN`, and `TVAE` via the `model_name` parameter during initialization.
    *   Pass model-specific keyword arguments (e.g., `epochs` for CTGAN/TVAE) using the `model_kwargs` parameter in `PopulationSynthesizer`.
    *   The CLI `synthesize` command also supports a `--model-name` option.
*   **Explicit Metadata:** Provide accurate metadata to SDV for better results. This can be done when initializing `PopulationSynthesizer` (via `metadata_dict`) or in its `fit` method, or via the `--metadata-path` option in the CLI `synthesize` command. Refer to the [SDV Metadata Documentation](https://sdv.dev/SDV/user_guides/metadata/index.html).
*   **Data Cleaning:** Always inspect and clean your input data before feeding it to SDV.
*   **Evaluation:** Use SDV's evaluation framework (`sdv.evaluation.evaluate`) or other statistical methods to assess the quality and utility of the generated synthetic data.

## Next Steps

*   Refer to the [API Documentation (api.md)](api.md) for details on modules and classes.
*   Check the project's [Roadmap (roadmap.md)](roadmap.md) for planned features.
```
