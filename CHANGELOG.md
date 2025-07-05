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
*   N/A (New changes will go here for the next version)

### Changed
*   **Project Direction & Roadmap V4:**
    *   Significant strategic pivot based on user feedback: short-term focus is now on generating microdata from **aggregate data tables** (e.g., from StatsNZ) and user-defined parameters/distributions, likely using **Iterative Proportional Fitting (IPF)**.
    *   The existing SDV-based microdata synthesis capabilities are now considered secondary for the immediate term, potentially for generating seed microdata for IPF or for advanced attribute enhancement on an IPF-generated base population.
    *   Updated `roadmap.md` to **Roadmap V4**, reflecting this new strategy. Key elements include phases for IPF engine research/implementation, parameter-driven seed generation (using SDV), multi-constraint IPF, cohort analysis integration, and then advanced SDV integration, evaluation, and packaging.
    *   Logged this pivot and new strategy outline in `jules.md`.
*   **IPF Engine Research Planning & Custom IPF Design:**
    *   Defined key research questions and decision criteria for evaluating `populationsim` or other IPF libraries.
    *   Conducted a simulated evaluation of `populationsim` and, due to lack of specific library details, made a preliminary decision to proceed with a custom IPF implementation.
    *   Designed the `IPFSynthesizer` class and core N-dimensional IPF algorithm structure. (Roadmap V4 - Task 1.1 planning & design)
*   **IPF Synthesizer (Basic Custom Implementation):**
    *   Implemented `IPFSynthesizer` class in `ipf_synthesizer.py` with `fit` (N-D IPF logic, zero-handling, convergence) and `sample` methods.
    *   Added comprehensive unit tests in `tests/test_ipf_synthesizer.py`. (Roadmap V4 - Task 1.2 of current plan)
*   **CLI for IPF:**
    *   Added `populate synthesize-ipf` command to `cli.py` for using `IPFSynthesizer`.
    *   Supports multiple constraint tables and flexible key mapping via CLI options.
    *   Added tests for the new CLI command in `tests/test_cli.py`. (Roadmap V4 - Task 1.4 of current plan, now 1.4 of previous iteration or 4th step in current plan)
*   **Documentation for IPF & Data Ingestion for IPF:**
    *   Documented `IPFSynthesizer` in `docs/api.md`.
    *   Added usage instructions for `populate synthesize-ipf` in `docs/usage.md`.
    *   Added a workflow example in `docs/usage.md` on using `populate fetch-data` to acquire aggregate tables from StatsNZ for IPF constraints. (Roadmap V4 - Tasks 1.3 and 1.7 of current plan, now 1st and 5th step in current plan)
*   **Parameter-Driven Seed Generation:**
    *   Designed YAML configuration format (`seed_params.yaml`) for defining parameters to generate seed microdata.
    *   Implemented `SeedGenerator` class in `seed_generator.py` to parse parameters and generate data for various column types (ID, numerical, categorical, datetime) and distributions.
    *   Added `populate generate-seed` CLI command.
    *   Added comprehensive tests for `SeedGenerator` and the `generate-seed` CLI command.
    *   Updated documentation (`docs/api.md`, `docs/usage.md`) for this feature. (Roadmap V4 - Task 2.1)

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
