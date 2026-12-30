# populate: Synthetic Population Generator

**populate** generates synthetic population datasets using Iterative
Proportional Fitting (IPF) and Synthetic Data Vault (SDV) models from aggregate
statistics or seed datasets. It also includes utilities for national statistics
APIs (StatsNZ and ABS), cohort analysis, evaluation, and dataset comparison.

## Key Features

- **Multiple Synthesis Techniques:**
  - **Iterative Proportional Fitting (IPF):** Generate populations that match
    known aggregate marginal constraints using a custom IPF implementation.
  - **SDV-Powered Synthesis:** Utilize SDV models (`FAST_ML`, `GaussianCopula`,
    `CTGAN`, `TVAE`) to generate or enhance synthetic datasets.
  - **Parameter-Driven Seed Generation:** Create initial seed microdata from
    YAML configurations specifying column types, distributions, and categories.
  - **Hybrid Attribute Enhancement:** Refine IPF-generated populations by
    synthesizing or improving specific attributes using SDV models.
- **Data Ingestion:**
  - Fetch data from **StatsNZ OData API** and **ABS Data API**.
- **Data Manipulation & Analysis:**
  - Filter datasets based on conditions for cohort-specific analysis.
  - Combine multiple datasets.
  - Compare datasets with side-by-side statistical summaries.
- **Evaluation Suite:**
  - Assess synthetic data quality against real data using SDV metrics.
  - Supports cohort-specific evaluation.
  - Outputs reports in JSON and (placeholder) HTML.
- **Command-Line Interface (CLI):**
  - Provides a comprehensive CLI (`populate`) for all major functionalities.
- **Configurability:**
  - Manage API keys, logging levels, and default IPF parameters via
    `config.yaml`.

## Installation

1. **Clone the repository:**

   ```bash
   git clone https://github.com/edithatogo/populate.git
   cd populate
   ```

2. **Create and activate a virtual environment (recommended):**

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

   For development, also install development dependencies:

   ```bash
   pip install -r requirements-dev.txt
   ```

For details, see the [Full Usage Guide](docs/usage.md).

## Quick Start Example (CLI)

This example demonstrates a basic IPF workflow:

1. **Generate a seed dataset from parameters (if you do not have one):**

   Assume `config/seed_params.yaml` defines your desired seed structure.

   ```bash
   populate generate-seed -p config/seed_params.yaml -o data/my_seed.csv -n 1000
   ```

2. **Fetch aggregate constraint data (e.g., from ABS):**

   Assume `ABS_REGIONAL_POP_DATAFLOW` is a valid dataflow ID.

   ```bash
   populate fetch-abs-data --dataflow-id ABS_REGIONAL_POP_DATAFLOW \
     -o data/abs_age_sex_region_constraints.csv \
     --series-key "YOUR_REGION.TOTAL_SEX.TOTAL_AGE"
   ```

   *Note: You may need to pre-process the CSV to match `my_seed.csv` columns
   and categories for IPF.*

3. **Run IPF Synthesis:**

   ```bash
   populate synthesize-ipf --seed data/my_seed.csv \
     -cc data/abs_age_sex_region_constraints.csv \
     -ck "age_group,sex,region" \
     -cv "population_count" \
     -o data/synthetic_population_ipf.csv -n 10000
   ```

See the [Usage Guide](docs/usage.md) and [API Reference](docs/api.md) for more.

## Documentation

- **[Usage Guide](docs/usage.md):** CLI and Python library instructions.
- **[API Reference](docs/api.md):** Module, class, and function reference.
- **[Cohort-Based Workflows](docs/cohort_workflows.md):** Cohort synthesis.
- **[Exact Allocation](docs/exact-allocation.md):** Rational Hamilton policy.
- **[Research Notes](docs/research/):** Conditional synthesis notes.

## License

This project is licensed under the Apache License 2.0 - see [LICENSE](LICENSE).

## Contributing

Contributions are welcome. Please refer to [CONTRIBUTING.md](CONTRIBUTING.md).
