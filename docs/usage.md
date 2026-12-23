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
1.  **Loading data:** Fetching data from the Statistics NZ OData API or other sources using the Data Access Layer.
2.  **Generating a synthetic population:** Using various techniques like IPF or SDV models.

---

#### Step 1: Load Data

**Using Specific API Clients (e.g., StatsNZAPIClient):**

The `StatsNZAPIClient` in `src.synthetic_population_generator.data_loader` is used to interact directly with the StatsNZ OData API (`https://api.stats.govt.nz/opendata/v1`). Similar clients exist for other specific APIs like ABS.

**Important Considerations (Direct Client Usage):**
*   **API Key:** Some APIs might require an API key.
*   **Collection/Dataflow Name:** You must identify the correct dataset identifier.
*   **API-Specific Query Parameters:** Use parameters specific to that API (e.g., OData for StatsNZ, SDMX for ABS).

```python
# Example: Direct use of StatsNZAPIClient
from src.synthetic_population_generator.data_loader import StatsNZAPIClient
from src.synthetic_population_generator.utils import setup_logging, load_config
import logging
import pandas as pd

config = load_config()
setup_logging(config.get("logging", {}).get("level", "INFO"))
logger = logging.getLogger(__name__)

nz_client = StatsNZAPIClient(config=config)
# ... (rest of direct client usage example as before) ...
```

**Using the Data Access Layer (DAAL) (Recommended for new integrations):**

The Data Access Layer (DAAL) provides a standardized way to fetch data from different sources.

```python
# Example: Using the Data Access Layer
from src.synthetic_population_generator.data_access_layer import get_data_provider, StandardizedQuery, DAALError
from src.synthetic_population_generator.utils import setup_logging, load_config
import logging
import pandas as pd

config = load_config()
setup_logging(config.get("logging", {}).get("level", "INFO"))
logger = logging.getLogger(__name__)

try:
    # Get a data provider for StatsNZ
    statsnz_provider = get_data_provider(source_name="StatsNZ", config=config)

    # Define a standardized query
    query = StandardizedQuery(
        dataset_id="DPEEstimatesAndProjections", # This is the collection name for StatsNZ
        dimensions=["Region", "Sex"],
        measures=["Value"],
        filters={"Year": 2023, "Age": "TOTAL"}, # Simplified filter example
        limit=10
    )

    logger.info(f"Fetching data using DAAL with query: {query}")
    data_df = statsnz_provider.get_data(query)

    if not data_df.empty:
        logger.info(f"Successfully fetched {len(data_df)} rows via DAAL.")
        print(data_df.head())
    else:
        logger.warning("No data returned via DAAL for the given query.")

except DAALError as e:
    logger.error(f"DAAL Error: {e}")
except Exception as e:
    logger.error(f"An unexpected error occurred: {e}")

```
*(Note: The DAAL is an evolving feature. The `StandardizedQuery` structure and adapter capabilities will expand over time. Refer to `docs/api.md` and `docs/research/data_access_abstraction.md` for more details as it develops.)*


---

#### Step 2: Generate Synthetic Population
(This section remains largely the same, using `PopulationSynthesizer` with data from any source)

```python
# Assuming real_data_df is loaded (either directly or via DAAL)
from src.synthetic_population_generator.population_generator import PopulationSynthesizer
# ... (rest of SDV synthesis example as before) ...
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
    *   **Purpose:** Retrieves data from the ABS Data API...
    *   **Finding `dataflow-id` and `series-key`:** ...
    *   **Example:** ...
    *   **Key Options:** ...

4.  **`synthesize`**: Generates a synthetic population from an input CSV file.
    ```bash
    populate synthesize <input_file.csv> -o <synthetic_output.csv> -n <num_rows> [OPTIONS]
    ```
    *   **Example:** ...
    *   **Key Options:** ...

5.  **`generate-seed`**: Generates seed microdata from a YAML parameter definition file.
    ```bash
    populate generate-seed --parameters <params.yaml> --output-seed <output_seed.csv> --num-rows <N>
    ```
    *   **Purpose:** ...
    *   **Example YAML (`params.yaml`):** ...
    *   **Example CLI Usage:** ...
    *   **Key Options:** ...

6.  **`filter-data`**: Filters rows from an input CSV based on JSON conditions.
    ```bash
    populate filter-data <INPUT_CSV> -o <OUTPUT_CSV> -c <CONDITIONS_JSON_STRING>
    # OR using a conditions file:
    populate filter-data <INPUT_CSV> -o <OUTPUT_CSV> -cf <conditions_file.json>
    ```
    *   **Purpose:** ...
    *   **Conditions Format:** ...
    *   **Example (using JSON string):** ...
    *   **Example (using JSON file `filters.json`):** ...
    *   **Key Options:** ...

7.  **`synthesize-ipf`**: Generates a synthetic population using Iterative Proportional Fitting.
    ```bash
    populate synthesize-ipf --seed <seed.csv> -cc <constraint1.csv> -ck <keys1> -cv <val1> \
                            [-cc <constraint2.csv> -ck <keys2> -cv <val2> ...] \
                            -o <output_pop.csv> -n <num_rows> [IPF_OPTIONS]
    ```
    *   **Example (Two Constraints):** ...
    *   **Key Options:** ...
    *   **IPF Parameter Configuration:** ...
    *   **Constraint Table CSV Format:** ...

8.  **`combine-datasets`**: Combines multiple input CSV files into a single output CSV file.
    ```bash
    populate combine-datasets -i <input1.csv> -i <input2.csv> ... -o <combined_output.csv>
    ```
    *   **Example:** ...
    *   **Key Options:** ...

9.  **`evaluate`**: Evaluates synthetic data quality against real data.
    ```bash
    populate evaluate --real <real_data.csv> --synthetic <synthetic_data.csv> [OPTIONS]
    ```
    *   **Purpose:** ...
    *   **Example:** ...
    *   **Key Options:** ...
    *   **Cohort Definition File Format (`cohorts.json` example):** ...

10. **`compare-data`**: Compares specified columns between two CSV datasets.
    ```bash
    populate compare-data --file1 <file1.csv> --file2 <file2.csv> --columns "col1,col2,..."
    ```
    *   **Purpose:** ...
    *   **Example:** ...
    *   **Key Options:** ...
    *   **Output:** ...

11. **`enhance-attributes`**: Enhances an existing population dataset by synthesizing additional or improved attributes using SDV models.
    ```bash
    populate enhance-attributes --input-pop <base_population.csv> --config <sdv_enhance_config.yaml> -o <enhanced_population.csv>
    ```
    *   **Purpose:** ...
    *   **Configuration (`sdv_enhance_config.yaml`):** ...
    *   **Example `sdv_enhance_config.yaml`:** ...
    *   **Example CLI Usage:** ...
    *   **Key Options:** ...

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

10. **`enhance-attributes`**: Enhances an existing population dataset by synthesizing additional or improved attributes using SDV models.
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

This workflow demonstrates how `fetch-data` (or `fetch-abs-data`) can be used to obtain the aggregate totals that `synthesize-ipf` then uses to reweight the seed population.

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
*   Check the project's [Roadmap (roadmap.md)](../roadmap.md) for planned features.

```python
# Example: Using the Data Access Layer
from src.synthetic_population_generator.data_access_layer import get_data_provider, StandardizedQuery, DAALError
from src.synthetic_population_generator.utils import setup_logging, load_config
import logging
import pandas as pd

config = load_config()
setup_logging(config.get("logging", {}).get("level", "INFO"))
logger = logging.getLogger(__name__)

try:
    # Get a data provider for StatsNZ
    statsnz_provider = get_data_provider(source_name="StatsNZ", config=config)

    # Define a standardized query
    query = StandardizedQuery(
        dataset_id="DPEEstimatesAndProjections", # This is the collection name for StatsNZ
        dimensions=["Region", "Sex"],
        measures=["Value"],
        filters={"Year": 2023, "Age": "TOTAL"}, # Simplified filter example
        limit=10
    )

    logger.info(f"Fetching data using DAAL with query: {query}")
    data_df = statsnz_provider.get_data(query)

    if not data_df.empty:
        logger.info(f"Successfully fetched {len(data_df)} rows via DAAL.")
        print(data_df.head())
    else:
        logger.warning("No data returned via DAAL for the given query.")

except DAALError as e:
    logger.error(f"DAAL Error: {e}")
except Exception as e:
    logger.error(f"An unexpected error occurred: {e}")

```
*(Note: The DAAL is an evolving feature. The `StandardizedQuery` structure and adapter capabilities will expand over time. Refer to `docs/api.md` and `docs/research/data_access_abstraction.md` for more details as it develops.)*
