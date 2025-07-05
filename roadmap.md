# Project Roadmap: Synthetic Population Generator

This document outlines the planned development phases for the Synthetic Population Generator.

## Phase 1: Core Functionality & Setup (Current)

*   **[DONE]** **Project Scaffolding:**
    *   Set up directory structure (`src`, `tests`, `docs`).
    *   Initialize version control (`.gitignore`).
    *   License (MIT).
    *   Basic `README.md`.
*   **[DONE]** **Dependency Management:**
    *   `requirements.txt` for core dependencies (pandas, requests, sdv).
    *   `requirements-dev.txt` for development tools.
    *   `pyproject.toml` for PEP 517/518 build system and tool configuration.
*   **[DONE]** **Core Modules - Initial Implementation:**
    *   `data_loader.py`: Placeholder/conceptual `StatsNZAPIClient` for fetching data. Needs actual API endpoint research and implementation.
    *   `population_generator.py`: Basic `PopulationSynthesizer` using SDV's `SingleTablePreset`.
    *   `utils.py`: Basic utilities (e.g., logging setup).
*   **[DONE]** **Testing Framework:**
    *   Set up `pytest`.
    *   Initial unit tests for `data_loader` (mocking API calls) and `population_generator`.
*   **[DONE]** **Automation & Linting:**
    *   `noxfile.py` for automating linting, testing, docs.
    *   Integration of `black`, `flake8`, `mypy`.
*   **[DONE]** **Continuous Integration (CI):**
    *   Basic GitHub Actions workflow (`.github/workflows/ci.yml`) to run tests, linters on push/PR.
    *   Code coverage reporting (e.g., Codecov).
*   **[DONE]** **Initial Documentation:**
    *   `docs/index.md`, `docs/usage.md`, `docs/api.md` placeholders.
    *   Agent instructions (`agents.md`), session logs (`jules.md`, `gemini.md`).
    *   `CHANGELOG.md`.
*   **[DONE]** This `roadmap.md` file.

## Phase 2: StatsNZ API Integration & Data Handling

*   **Detailed StatsNZ API Research:**
    *   Identify specific, usable API endpoints from StatsNZ for downloading datasets relevant to population synthesis.
    *   Understand authentication mechanisms, query parameters, data formats, and rate limits.
*   **Implement `StatsNZAPIClient`:**
    *   Robust methods for discovering and fetching datasets.
    *   Proper error handling and resilience.
    *   Conversion of API responses to Pandas DataFrames.
*   **Data Selection & Filtering:**
    *   Allow users to specify which datasets or variables they want to use from StatsNZ.
    *   Implement client-side filtering if API filtering is limited.
*   **Data Preprocessing Utilities:**
    *   Basic functions for cleaning or transforming data before feeding it to SDV (e.g., handling missing values, type conversion if necessary). This might be part of `utils.py` or a new module.
*   **Advanced Mocking for Tests:**
    *   More comprehensive mocking of StatsNZ API responses for testing `data_loader.py`.

## Phase 3: Enhancing SDV Integration & Synthesis Control

*   **Support for Multiple SDV Models:**
    *   Allow users to choose different SDV synthesizers (e.g., `GaussianCopulaSynthesizer`, `CTGAN`, `TVAE`) beyond the default `SingleTablePreset`.
    *   Abstract the model selection in `PopulationSynthesizer`.
*   **Metadata Management:**
    *   Improved handling of SDV metadata.
    *   Allow users to easily provide and customize metadata dictionaries.
    *   Functions to help inspect or generate initial metadata templates.
*   **Constraint Handling:**
    *   Integrate SDV's constraint features to generate more realistic data (e.g., if A > B then C must be True).
*   **Conditional Sampling:**
    *   Explore and implement capabilities for conditional sampling if supported robustly by selected SDV models.
*   **Synthetic Data Quality Evaluation:**
    *   Integrate SDV's evaluation tools (e.g., `sdv.evaluation.evaluate`) or provide wrappers.
    *   Allow users to generate quality reports.
*   **Saving/Loading Models:**
    *   Implement functionality to save fitted SDV models and load them later to avoid re-fitting.

## Phase 4: Usability & Application Features

*   **Command-Line Interface (CLI):**
    *   Develop a CLI using `argparse` or a library like `Click`/`Typer` for running common tasks (e.g., fetch data, generate population, evaluate).
*   **Configuration Files:**
    *   Support for project configuration via YAML or TOML files (e.g., API keys, default parameters, dataset mappings).
*   **Example Notebooks/Scripts:**
    *   Develop more comprehensive examples demonstrating various features and use cases.
*   **Output Management:**
    *   Options to save generated synthetic data in various formats (CSV, Parquet, etc.).
    *   Organized output directories.
*   **Enhanced Logging and Monitoring:**
    *   More detailed logging throughout the pipeline.

## Phase 5: Documentation, Packaging & Distribution

*   **Comprehensive Documentation:**
    *   Detailed user guides, tutorials, and API documentation using Sphinx.
    *   Publish documentation (e.g., Read the Docs, GitHub Pages).
*   **Packaging:**
    *   Prepare the project for distribution on PyPI.
    *   Ensure `pyproject.toml` and `setup.cfg` (if used) are complete.
*   **Tutorials and Use Cases:**
    *   Develop detailed tutorials for common scenarios.
    *   Showcase how the tool can be used in research or microsimulation contexts.
*   **Community & Contribution Guidelines:**
    *   Formalize `CONTRIBUTING.md`.
    *   Set up issue templates.

## Future Considerations (Post-Core Development)

*   **GUI Interface:** A simple web-based GUI (e.g., using Streamlit or Flask/Dash) for easier interaction.
*   **Integration with other Microsimulation Tools:** Explore potential APIs or data formats for easier integration.
*   **Advanced Anonymization Techniques:** If dealing with sensitive-like synthetic data, explore further anonymization or privacy-preserving features beyond SDV's inherent capabilities.
*   **Support for Multi-Table Synthesis (if applicable):** If StatsNZ data involves relational datasets, extend to use SDV's multi-table capabilities.

This roadmap is a living document and may be updated as the project progresses and new requirements emerge.
```
