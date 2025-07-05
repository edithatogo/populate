# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
*   **Project Review and New Roadmap:**
    *   Conducted a comprehensive project review covering structure, code, features, tooling, docs, and tests.
    *   Developed a new detailed project roadmap (`roadmap.md`) outlining phases for enhancing usability, core SDV capabilities, documentation, advanced synthesis features, and packaging.
*   All items from `0.1.0-alpha.1` are included.

### Changed
*   Updated `roadmap.md` with a new detailed multi-phase plan.

### Deprecated
*   N/A

### Removed
*   N/A

### Fixed
*   N/A

### Security
*   N/A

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
