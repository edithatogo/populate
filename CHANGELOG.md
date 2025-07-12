# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
*   **`PopulationSynthesizer` Logging:** Refactored `PopulationSynthesizer` in `population_generator.py` to use the `logging` module for informational messages instead of `print()`. Updated corresponding tests in `test_population_generator.py` to use `caplog` to verify log outputs. (Roadmap V3 - Task 1.1)
*   **Roadmap V3:** Revised `roadmap.md` to incorporate new core requirements for cohort-based analysis and comparison, and to integrate other discussed features like scenario management and visualization support. Roadmap re-phased to prioritize these. (This was the last step of the previous plan, now formally logged here).
*   The previous "Unreleased" section detailing Roadmap V2 development is now part of `0.1.0-alpha.2`.
*   The items related to Roadmap V3 development (Logging, Config, CLI, Model Selection, Metadata Handling, Filtering Utility) are now part of `0.1.0-alpha.3`.

### Added
*   **Australian Bureau of Statistics (ABS) API Integration:** (Addresses user request for non-API-key data source)
    *   Implemented `ABSApiClient` in `src/synthetic_population_generator/data_loader.py` for fetching data from the ABS Data API (SDMX compatible).
        *   Client supports fetching data primarily as CSV (using `dimensionAtObservation=AllDimensions` for flat tables), and basic JSON retrieval.
        *   Includes error handling for API requests and data parsing.
        *   Placeholder methods for `list_dataflows` and `get_dataflow_details` are included, with current discovery reliant on user exploration of ABS website.
    *   Added `populate fetch-abs-data` CLI command to `src/synthetic_population_generator/cli.py`.
        *   Supports various ABS API query parameters like `dataflow-id`, `series-key`, time periods, etc.
    *   Added unit tests for `ABSApiClient` (in `tests/test_data_loader.py`) and the `fetch-abs-data` CLI command (in `tests/test_cli.py`).
    *   Updated documentation (`docs/usage.md`, `docs/api.md`) for the new client and CLI command.
*   **Hybrid Attribute Synthesis (SDV on IPF Output):** (Roadmap V4 - Task 3.1)
    *   Implemented `AttributeEnhancer` class in `src/synthetic_population_generator/attribute_enhancer.py`. This class takes a base population (e.g., from IPF) and a YAML configuration to synthesize new attributes or overwrite existing ones using specified SDV models.
    *   Added `populate enhance-attributes` CLI command for using this feature. It requires an input population CSV, a configuration YAML, and an output path.
    *   The YAML configuration allows specifying `base_columns_for_fitting` (columns from input to train SDV), `columns_to_synthesize` (name, sdtype, and optional SDV parameters for target columns), and `sdv_model_settings` (model name and kwargs).
    *   Added unit tests for `AttributeEnhancer` (in `tests/test_attribute_enhancer.py`) and the new CLI command (in `tests/test_cli.py`).
    *   Updated documentation (`docs/usage.md`, `docs/api.md`) with details on the new feature, CLI command, and YAML configuration format.
*   **Comprehensive Evaluation Suite:** (Roadmap V4 - Task 3.2)
    *   Implemented `evaluation.py` module with `generate_evaluation_report` function. This function compares real and synthetic datasets using `sdv.evaluation.evaluate`.
    *   Supports evaluation of the full dataset and specific cohorts defined in a JSON configuration file.
    *   Generates a JSON file with detailed metrics (overall quality score, column shape scores, column pair trend scores) for the full dataset and each cohort.
    *   Generates a placeholder HTML report that currently embeds the JSON metrics.
    *   Added `populate evaluate` CLI command to `cli.py` for accessing this functionality.
    *   Added unit tests for `evaluation.py` (in `tests/test_evaluation.py`) and the `populate evaluate` CLI command (in `tests/test_cli.py`).
    *   Updated documentation (`docs/api.md`, `docs/usage.md`) for the new module and CLI command.
*   **Basic Data Comparison Feature:** (Roadmap V4 - Task 3.4)
    *   Added `src/synthetic_population_generator/comparison.py` module with functions:
        *   `get_numerical_metrics`: Calculates mean, std, median, min, max, count, nulls for numerical series.
        *   `get_categorical_metrics`: Calculates unique count, mode, mode frequency/percentage, nulls for categorical series.
        *   `compare_columns`: Compares specified columns between two DataFrames, returning a structured dictionary of metrics. Handles missing columns and type differences.
    *   Added `populate compare-data` CLI command:
        *   Takes two input CSV files and a list of columns to compare.
        *   Outputs a human-readable text report of side-by-side summary statistics.
    *   Added comprehensive unit tests for the `comparison.py` module (`tests/test_comparison.py`) and the new CLI command (`tests/test_cli.py`).
    *   Updated `docs/usage.md` with instructions for `populate compare-data` and `docs/api.md` with documentation for the `comparison` module.
*   **Data Access Abstraction Layer Research Document:** (Roadmap V4 - Task 4.3)
    *   Created `docs/research/data_access_abstraction.md` outlining the problem statement, goals, key data types for standardization, potential design approaches (Common Interface/Adapters, Standardized Query Language, Post-Fetch Transformation), considerations, and a proposed high-level design (recommending Common Interface with Adapters).
*   **Contribution Guidelines:** (Roadmap V4 - Original Task 4.3)
    *   Created `CONTRIBUTING.md` with guidelines for setting up the development environment, code style (Black, Flake8, MyPy), running tests via `nox`, and the process for submitting changes (branching, commit messages, Pull Requests).
    *   Updated `README.md` to link to `CONTRIBUTING.md`.
*   **PyPI Publishing Documentation:** (Roadmap V4 - Task 4.2)
    *   Added `twine` to `requirements-dev.txt`.
    *   Created `docs/publishing.md` detailing steps for configuring PyPI/TestPyPI API tokens, building the package, and uploading using `twine`.
    *   Updated `README.md` to link to `docs/publishing.md`.
*   **Visualization Utilities (Exploratory):** (Roadmap V4 - Original Task 4.1)
    *   Added `src/synthetic_population_generator/visualization.py` with functions:
        *   `plot_histogram_comparison` for numerical data.
        *   `plot_kde_comparison` for numerical data.
        *   `plot_categorical_bar_comparison` for categorical data.
    *   Added `populate plot-column` CLI command to generate and save/display plots for a single column from a CSV.
    *   Included basic unit tests for plotting functions and the CLI command.
    *   Updated `docs/api.md` and `docs/usage.md` with documentation for these features.
*   **Data Access Layer (Phase 1 - Core & StatsNZ Adapter):** (Roadmap V4 - New Task 4.3 Implementation)
    *   Created `src/synthetic_population_generator/data_access_layer.py`.
    *   Defined core abstractions: `AbstractDataProvider` (ABC), `StandardizedQuery`, `DatasetInfo`, `DatasetDetails` (TypedDicts), and `DAALError` exception.
    *   Implemented a prototype `StatsNZAdapter(AbstractDataProvider)`:
        *   Includes `get_data` method with translation of `StandardizedQuery` to OData parameters for aggregate data fetching.
        *   Includes a basic `list_datasets` method (pass-through to client's `list_collections`).
        *   Stubbed `get_dataset_details` method (raises `NotImplementedError`).
    *   Implemented `get_data_provider` factory function to instantiate adapters (currently supports "StatsNZ").
    *   Added unit tests in `tests/test_data_access_layer.py` for data classes, `StatsNZAdapter` (mocking `StatsNZAPIClient`), and the factory.
    *   Updated `docs/api.md` with documentation for the new module and its components.
    *   Added a section to `docs/usage.md` with a programmatic example of using the DAAL.
*   **Data Access Layer (Phase 1 - ABSApiAdapter):** (Roadmap V4 - New Task 4.3 Implementation)
    *   Implemented `ABSApiAdapter(AbstractDataProvider)` in `src/synthetic_population_generator/data_access_layer.py`.
        *   Translates `StandardizedQuery` (dataset_id, dimensions for series_key, time_period) to parameters for `ABSApiClient`.
        *   Focuses on fetching base datasets, with complex filtering or measure selection often being post-fetch tasks for SDMX.
        *   Includes stubbed `list_datasets` and `get_dataset_details` methods, guiding users to ABS website for discovery.
    *   Updated `get_data_provider` factory in `data_access_layer.py` to support "ABS", instantiating `ABSApiClient` and `ABSApiAdapter`.
    *   Added unit tests in `tests/test_data_access_layer.py` for `ABSApiAdapter` (parameter translation, data fetching mocks, stubbed methods) and factory updates.
    *   Updated `docs/api.md` with `ABSApiAdapter` documentation and `docs/usage.md` with a DAAL/ABS example.
*   N/A (New changes will go here for the next version)

### Changed
*   **Code Review and Minor Refinements (Recent Features):** (Roadmap V4 - Task 4.4)
    *   Reviewed `evaluation.py`, `comparison.py`, `attribute_enhancer.py`, and recent additions to `cli.py` for clarity, error handling, docstrings, and style.
    *   Made minor internal code improvements: moved `import json` to top-level in `cli.py` and removed an example `if __name__ == '__main__'` block from `comparison.py`.
    *   Conceptually assessed test coverage for these modules and noted minor potential enhancements for future consideration. No new tests were added in this pass.
    *   No user-facing documentation changes were required as a result of these internal refinements.
*   **Documentation Finalization (Phase 1-3 Features):** (Roadmap V4 - Task 4.1)
    *   Updated `README.md` with comprehensive project description, key features, installation, quick start example, and links to detailed documentation.
    *   Reviewed and updated `docs/usage.md` for CLI command accuracy, numbering, examples, and overall clarity. Ensured consistency with current tool capabilities.
    *   Reviewed and updated `docs/api.md` to include all relevant public modules/classes/functions (including `SeedGenerator`) and ensure descriptions are accurate.
    *   Reviewed `docs/cohort_workflows.md` for clarity and consistency with current CLI tool usage.
    *   Reviewed `docs/research/conditional_synthesis.md` for continued relevance.
*   **Packaging and Distribution Preparations:** (Roadmap V4 - Task 4.2)
    *   Reviewed and updated `pyproject.toml`:
        *   Updated project `description` to be more comprehensive.
        *   Added relevant `keywords` like "ipf", "abs", "iterative proportional fitting".
        *   Moved `click` and `PyYAML` from dev dependencies to main dependencies.
        *   Corrected placeholder author email format to prevent build errors.
    *   Successfully simulated package build using `python -m build` after installing the `build` package.
    *   Added a section to `docs/usage.md` explaining how to install from a locally built wheel package.
*   **Project Direction & Roadmap V4:**
    *   Significant strategic pivot based on user feedback: short-term focus is now on generating microdata from **aggregate data tables** (e.g., from StatsNZ) and user-defined parameters/distributions, likely using **Iterative Proportional Fitting (IPF)**.
    *   The existing SDV-based microdata synthesis capabilities are now considered secondary for the immediate term, potentially for generating seed microdata for IPF or for advanced attribute enhancement on an IPF-generated base population.
    *   Updated `roadmap.md` to **Roadmap V4**, reflecting this new strategy. Key elements include phases for IPF engine research/implementation, parameter-driven seed generation (using SDV), multi-constraint IPF, cohort analysis integration, and then advanced SDV integration, evaluation, and packaging.
    *   Logged this pivot and new strategy outline in `jules.md`.
*   **IPF Engine Research Planning & Custom IPF Design:** (Roadmap V4 - Task 1.1 Design)
    *   Defined key research questions and decision criteria for evaluating `populationsim` or other IPF libraries.
    *   Conducted a simulated evaluation of `populationsim`. Due to lack of specific library details available to the agent, a decision was made to proceed with a custom IPF implementation.
    *   Designed the `IPFSynthesizer` class and core N-dimensional IPF algorithm structure.
*   **IPF Synthesizer (Basic Custom Implementation):** (Roadmap V4 - Task 1.2 Implement)
    *   Implemented `IPFSynthesizer` class in `src/synthetic_population_generator/ipf_synthesizer.py`.
        *   Includes `__init__` for setup, `fit` method for N-D IPF logic (zero-handling, convergence checks, optional total population target normalization), and `sample` method.
    *   Added comprehensive unit tests in `tests/test_ipf_synthesizer.py`.
*   **CLI for IPF:** (Roadmap V4 - Task 1.4 CLI for IPF)
    *   Added `populate synthesize-ipf` command to `src/synthetic_population_generator/cli.py`.
    *   Supports multiple constraint tables, flexible key mapping, and IPF control parameters via CLI options.
    *   Added tests for the new CLI command in `tests/test_cli.py`.
*   **Documentation for IPF & Data Ingestion for IPF:** (Roadmap V4 - Tasks 1.3 Doc Data Ingestion & 1.7 Doc IPF)
    *   Documented `IPFSynthesizer` in `docs/api.md`.
    *   Added usage instructions for `populate synthesize-ipf` in `docs/usage.md`.
    *   Added a workflow example in `docs/usage.md` on using `populate fetch-data` to acquire aggregate tables from StatsNZ for IPF constraints.
    *   Enhanced IPF workflow documentation in `docs/usage.md` to include guidance on using data fetched via `populate fetch-abs-data` as potential constraints, emphasizing the need for correct formatting.
*   **Parameter-Driven Seed Generation:** (Roadmap V4 - Task 2.1 Seed Generation)
    *   Designed YAML configuration format (`seed_params.yaml`) for defining parameters (column names, types, distributions, constraints) to generate seed microdata.
    *   Implemented `SeedGenerator` class in `src/synthetic_population_generator/seed_generator.py` to parse parameters and generate data. Supports various column types (ID, numerical, categorical, datetime) and distributions (gaussian, uniform, lognormal, beta, gamma, custom_list, categorical probabilities/uniform, uniform datetime).
    *   Added `populate generate-seed` CLI command to `src/synthetic_population_generator/cli.py`.
    *   Added comprehensive tests for `SeedGenerator` and the `generate-seed` CLI command in `tests/test_seed_generator.py` and `tests/test_cli.py`.
    *   Updated documentation (`docs/api.md`, `docs/usage.md`) for this feature.
*   **CLI `synthesize` Enhancement:**
    *   Added `--model-kwargs` option to `populate synthesize` command in `cli.py`. This allows passing a JSON string of keyword arguments directly to the constructor of the selected SDV model (e.g., for setting `epochs`, `batch_size`).
    *   Updated unit tests in `tests/test_cli.py` to cover this new option, including parsing and error handling for the JSON string.
    *   Updated documentation in `docs/usage.md` to include the `--model-kwargs` option.
*   **CLI `filter-data` Enhancement:**
    *   Added `--conditions-file` option to `populate filter-data` command in `cli.py`, allowing filter conditions to be loaded from a JSON file. This is mutually exclusive with the existing `--conditions` string option.
    *   Updated unit tests in `tests/test_cli.py` to cover the new option and its behavior.
    *   Updated documentation in `docs/usage.md` and `docs/cohort_workflows.md` to reflect the new option and clarify usage.
    *   Clarified docstring for `utils.filter_dataframe` regarding AND logic and range filtering.
*   **Configuration for IPF Parameters:** (Roadmap V4 - Task 2.4, enhances existing config for IPF defaults)
    *   Updated `IPFSynthesizer` to allow `total_population_target` to be sourced from `config.yaml` (under `ipf_synthesizer` section), in addition to being a direct parameter. The precedence is: direct argument > config value > default (sum of first constraint).
    *   This makes `total_population_target` consistent with `max_iterations` and `tolerance` in terms of configurability.
    *   `config.yaml.example` already included a placeholder for this.
    *   Relevant unit tests and documentation will be updated. (Note: This changelog entry assumes those updates are part of this change).
*   **Data Combination Utility Enhancement:** (Addresses previously documented but unimplemented part of Roadmap V4 - Task 3.2)
    *   Enhanced `utils.combine_dataframes` function to fully support adding a `source_column_name` which populates a new column with the 0-based index of the source DataFrame.
    *   Implemented the `--add-source-column TEXT` option in the `populate combine-datasets` CLI command, allowing users to specify the name for this source identifier column.
    *   Added comprehensive unit tests for the `source_column_name` functionality in `utils.combine_dataframes` (in `tests/test_utils.py`).
    *   Updated unit tests for the `populate combine-datasets` CLI command (in `tests/test_cli.py`) to cover the new option.
    *   Updated documentation (`docs/api.md`, `docs/usage.md`, `docs/cohort_workflows.md`) to accurately reflect the implemented feature and its usage.

### Added
*   **Cohort Workflow Documentation:** (Roadmap V4 - Phase 3.2 Documentation)
    *   Created `docs/cohort_workflows.md` with a detailed step-by-step example for synthesizing multiple cohorts (e.g., 'Young/Urban' vs. 'Old/Rural') using `filter-data`, `synthesize-ipf`, and `combine-datasets`. Includes mock data definitions and CLI command sequences.
    *   Updated `docs/usage.md` with a new section "Advanced Workflow: Cohort-Based Synthesis" that introduces the concept and links to the detailed guide in `cohort_workflows.md`.
*   **Basic Data Comparison Feature:** (Roadmap V4 - Task 3.4)
    *   Added `src/synthetic_population_generator/comparison.py` module with functions:
        *   `get_numerical_metrics`: Calculates mean, std, median, min, max, count, nulls for numerical series.
        *   `get_categorical_metrics`: Calculates unique count, mode, mode frequency/percentage, nulls for categorical series.
        *   `compare_columns`: Compares specified columns between two DataFrames, returning a structured dictionary of metrics. Handles missing columns and type differences.
    *   Added `populate compare-data` CLI command:
        *   Takes two input CSV files and a list of columns to compare.
        *   Outputs a human-readable text report of side-by-side summary statistics.
    *   Added comprehensive unit tests for the `comparison.py` module (`tests/test_comparison.py`) and the new CLI command (`tests/test_cli.py`).
    *   Updated `docs/usage.md` with instructions for `populate compare-data` and `docs/api.md` with documentation for the `comparison` module.
*   **Conditional Synthesis Research and Design Document:** (Roadmap V4 - Task 3.3 Research)
    *   Created `docs/research/conditional_synthesis.md` detailing conceptual review of conditional synthesis approaches (Segmented IPF, IPF + Behavioral Models/SDV, Microsimulation, Conditional ML), SDV's conditional sampling capabilities, brainstorming on `IPFSynthesizer` modifications (concluding against complex internal changes), user stories, proposed solution designs (Pipelined IPF + Conditional SDV recommended), and PoC steps for the recommended design.

### Deprecated
*   N/A

### Removed
*   N/A

### Fixed
*   N/A

### Security
*   N/A

## [0.1.0-alpha.3] - 2024-07-30
### Added
*   **SDV Model Selection:**
    *   `PopulationSynthesizer` now supports selection of different SDV models (`FAST_ML`, `GaussianCopula`, `CTGAN`, `TVAE`) via `model_name` and `model_kwargs` parameters in `__init__`.
    *   CLI `synthesize` command updated with a `--model-name` option to choose the synthesizer.
    *   Updated tests for `PopulationSynthesizer` to cover model selection and basic fitting with different models.
    *   Updated CLI tests for `synthesize` to include the `--model-name` option.
    *   Documentation (`docs/api.md`, `docs/usage.md`) updated to reflect this new feature. (Roadmap V3 - Task 1.4)
*   **Data Filtering Utility:**
    *   Added `utils.filter_dataframe()` for filtering DataFrames based on a conditions dictionary (supporting exact match, list inclusion, and comparisons).
    *   Added CLI command `populate filter-data` to use this utility, taking conditions as a JSON string.
    *   Included tests for both the utility function (`tests/test_utils.py`) and the CLI command (`tests/test_cli.py`).
    *   Updated documentation (`docs/api.md`, `docs/usage.md`) for the new function and CLI command. (Roadmap V3 - Task 1.6)
*   **Command-Line Interface (CLI) - Basic Operations:**
    *   Added `click` dependency.
    *   Created `src/synthetic_population_generator/cli.py` with a main `populate` command group.
    *   Added `populate` script entry point in `pyproject.toml`.
    *   Implemented `list-collections` subcommand to list StatsNZ OData collections.
    *   Implemented `fetch-data` subcommand to fetch data from a StatsNZ OData collection and save to CSV.
    *   Implemented `synthesize` subcommand to generate synthetic data from a CSV file using SDV (before model selection was added in task 1.4).
    *   CLI commands support `--config-file`, `--log-level`, and command-specific options.
    *   Added tests for CLI commands in `tests/test_cli.py`.
    *   Updated `docs/usage.md` with a section on CLI usage. (Roadmap V3 - Task 1.3)
*   **Configuration Management:**
    *   Added `PyYAML` to `requirements.txt`.
    *   Implemented `utils.load_config()` to load settings from `config.yaml`.
    *   `StatsNZAPIClient` can now use API key from `config.yaml`.
    *   Global logging level settable via `config.yaml`.
    *   Created `config.yaml.example` and added `config.yaml` to `.gitignore`.
    *   Updated documentation and tests. (Roadmap V3 - Task 1.2)

### Changed
*   **`PopulationSynthesizer` Logging:** Refactored to use `logging` module instead of `print()`. Updated tests. (Roadmap V3 - Task 1.1)
*   **SDV Metadata Handling:** Reviewed and confirmed existing metadata handling logic. Enhanced tests and clarified documentation. (Roadmap V3 - Task 1.5)

## [0.1.0-alpha.2] - 2024-07-30
### Added
*   **Project Review and New Roadmap (v2):**
    *   Conducted a comprehensive project review.
    *   Developed a new detailed project roadmap (`roadmap.md` v2).
*   All items from `0.1.0-alpha.1` are included.

### Changed
*   Updated `roadmap.md` with the v2 multi-phase plan.


## [0.1.0-alpha.1] - 2024-07-30

### Added
*   Initial project structure including `src`, `tests`, and `docs` directories.
*   Core modules:
    *   `src.synthetic_population_generator.data_loader` with `StatsNZAPIClient` for interacting with StatsNZ OData API. Client includes methods for listing collections (speculative) and fetching data from collections with OData parameter support and pagination handling. Includes a User-Agent string.
    *   `src.synthetic_population_generator.population_generator` with `PopulationSynthesizer` using SDV's `SingleTablePreset` for basic single-table synthetic data generation.
    *   `src.synthetic_population_generator.utils` for common utilities (logging setup, placeholder for config loading).
*   Unit tests for `data_loader` (mocking API calls, testing OData features, pagination, error handling, and logging) and `population_generator` (testing fitting, sampling, metadata).
*   `pyproject.toml` for project metadata, dependencies, and tool configurations (black, flake8, mypy, pytest including coverage).
*   `noxfile.py` for task automation (lint, test, format, mypy, docs placeholder).
*   `.gitignore` file.
*   `LICENSE` file (MIT License).
*   `README.md` (initial placeholder, full content logged in `jules.md` due to tool issue).
*   Initial Markdown documentation in `docs/` (`index.md`, `usage.md`, `api.md`) reflecting current functionalities.
*   GitHub Actions CI workflow (`.github/workflows/ci.yml`) for automated testing across multiple Python versions and Codecov integration.
*   `requirements.txt` and `requirements-dev.txt` for dependency management.
*   Agent instruction file `agents.md`.
*   Agent log files `jules.md` and `gemini.md` (template for Gemini).
*   This `CHANGELOG.md` file.
*   Initial `roadmap.md` outlining future development phases.

### Changed
*   Refined `StatsNZAPIClient` in `data_loader.py` with improved error handling, more specific logging messages to guide users (especially regarding `$metadata`, API keys, and collection names), and clearer docstrings.

### Deprecated
*   N/A

### Removed
*   N/A

### Fixed
*   N/A

### Security
*   N/A
```
