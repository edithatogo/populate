# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
*   Initial project structure including source, tests, and docs directories.
*   Core modules:
    *   `src.synthetic_population_generator.data_loader` with a placeholder `StatsNZAPIClient`.
    *   `src.synthetic_population_generator.population_generator` with `PopulationSynthesizer` using SDV.
    *   `src.synthetic_population_generator.utils` for common utilities like logging.
*   Basic unit tests for `data_loader` and `population_generator`.
*   `pyproject.toml` for project metadata, dependencies, and tool configurations (black, flake8, mypy, pytest).
*   `noxfile.py` for task automation (lint, test, format, mypy, docs).
*   `.gitignore` file.
*   `LICENSE` file (MIT License).
*   `README.md` with project overview, setup, and usage instructions.
*   Initial documentation structure in `docs/` (`index.md`, `usage.md`, `api.md`).
*   GitHub Actions CI workflow (`.github/workflows/ci.yml`) for automated testing and linting.
*   `requirements.txt` and `requirements-dev.txt` for dependency management.
*   Agent instruction file `agents.md`.
*   Agent log files `jules.md` and `gemini.md` (template for Gemini).
*   This `CHANGELOG.md` file.
*   `roadmap.md` outlining future development phases.

### Changed
*   N/A (Initial release)

### Deprecated
*   N/A

### Removed
*   N/A

### Fixed
*   N/A

### Security
*   N/A

## [0.1.0] - YYYY-MM-DD (To be tagged once initial setup is stable)
*   This will mark the first functional version based on the "Unreleased" additions.
```
