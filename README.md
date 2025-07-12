# populate: Synthetic Population Generator

**populate** is a Python-based tool designed for generating synthetic population datasets. It integrates various techniques, including Iterative Proportional Fitting (IPF) and Synthetic Data Vault (SDV) models, to create realistic microdata based on aggregate statistics or seed datasets. The tool also provides utilities for fetching data from national statistics APIs (like StatsNZ and ABS), defining and analyzing cohorts, evaluating synthetic data quality, and comparing datasets.

## Key Features

*   **Multiple Synthesis Techniques:**
    *   **Iterative Proportional Fitting (IPF):** Generate populations that match known aggregate marginal constraints using a custom IPF implementation.
    *   **SDV-Powered Synthesis:** Utilize various Synthetic Data Vault (SDV) models (e.g., `FAST_ML`, `GaussianCopula`, `CTGAN`, `TVAE`) to generate synthetic data or enhance existing datasets.
    *   **Parameter-Driven Seed Generation:** Create initial seed microdata based on user-defined YAML configurations specifying column types, distributions, and categories.
    *   **Hybrid Attribute Enhancement:** Refine IPF-generated populations by synthesizing or improving specific attributes using SDV models.
*   **Data Ingestion:**
    *   Fetch data from **StatsNZ OData API** and **Australian Bureau of Statistics (ABS) Data API**.
*   **Data Manipulation & Analysis:**
    *   Filter datasets based on complex conditions to prepare for cohort-specific analysis.
    *   Combine multiple datasets.
    *   Compare datasets with side-by-side statistical summaries.
*   **Evaluation Suite:**
    *   Assess the quality of synthetic data against real data using SDV's evaluation metrics.
    *   Supports cohort-specific evaluation.
    *   Outputs reports in JSON and (placeholder) HTML.
*   **Command-Line Interface (CLI):**
    *   Provides a comprehensive CLI (`populate`) for all major functionalities.
*   **Configurability:**
    *   Manage API keys, logging levels, and default IPF parameters via a `config.yaml` file.

## Installation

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

For detailed installation and usage instructions, please refer to the [Full Usage Guide](docs/usage.md).

## Quick Start Example (CLI)

This example demonstrates a basic IPF workflow:

1.  **Generate a seed dataset from parameters (if you don't have one):**
    Assume `config/seed_params.yaml` defines your desired seed structure.
    ```bash
    populate generate-seed -p config/seed_params.yaml -o data/my_seed.csv -n 1000
    ```

2.  **Fetch aggregate constraint data (e.g., from ABS):**
    Assume `ABS_REGIONAL_POP_DATAFLOW` is a valid dataflow ID for regional population counts by age and sex.
    ```bash
    populate fetch-abs-data --dataflow-id ABS_REGIONAL_POP_DATAFLOW \
      -o data/abs_age_sex_region_constraints.csv \
      --series-key "YOUR_REGION.TOTAL_SEX.TOTAL_AGE" # Adjust series key as needed
      # Ensure the output CSV is formatted correctly for IPF (dimension columns, value column)
    ```
    *(Note: You might need to pre-process `abs_age_sex_region_constraints.csv` to match the column names and categories in `my_seed.csv` and ensure it has the correct structure for an IPF constraint table.)*

3.  **Run IPF Synthesis:**
    ```bash
    populate synthesize-ipf --seed data/my_seed.csv \
      -cc data/abs_age_sex_region_constraints.csv \
      -ck "age_group,sex,region" \
      -cv "population_count" \
      -o data/synthetic_population_ipf.csv -n 10000
    ```

For more examples and detailed explanations of each command and feature, please see the [Usage Guide](docs/usage.md) and the [API Reference](docs/api.md).

## Documentation

*   **[Usage Guide](docs/usage.md):** Detailed instructions on how to use the CLI and Python library.
*   **[API Reference](docs/api.md):** Documentation for modules, classes, and functions.
*   **[Cohort-Based Workflows](docs/cohort_workflows.md):** Guide for advanced cohort synthesis.
*   **[Publishing Guide](docs/publishing.md):** Instructions for package maintainers on publishing to PyPI/TestPyPI.
*   **[Research Notes](docs/research/):** Includes notes on conditional synthesis and other topics.

## License

This project is licensed under the Apache License 2.0 - see the [LICENSE](LICENSE) file for details.

## Contributing

Contributions are welcome! Please refer to [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.