# Agent Instructions for `synthetic-population-generator`

This document provides guidance for AI agents working on this repository.

## Project Overview

The `synthetic-population-generator` is a Python tool designed to create synthetic datasets, primarily using data from Statistics New Zealand (StatsNZ) and the Synthetic Data Vault (SDV) library. The goal is to provide a flexible and robust tool for generating data suitable for research and microsimulation.

## Key Technologies

*   **Python 3.8+**
*   **SDV (Synthetic Data Vault):** Core library for data synthesis.
*   **Pandas:** For data manipulation.
*   **Requests:** For interacting with the StatsNZ API.
*   **Nox:** For task automation (linting, testing, docs).
*   **Pytest:** For unit and integration testing.
*   **Flake8, Black, Mypy:** For code quality and type checking.
*   **GitHub Actions:** For Continuous Integration.
*   **Markdown:** For documentation.

## Development Workflow

1.  **Understand the Task:** Clarify requirements before starting.
2.  **Create/Update Plan:** Use `set_plan()` to outline your approach.
3.  **Branching:** Work on feature branches (e.g., `feat/new-feature`, `fix/bug-fix`). The `submit` tool will handle branch naming based on your commit message.
4.  **Code Implementation:**
    *   Follow PEP 8 guidelines. `black` will enforce formatting.
    *   Write clear, commented code where necessary.
    *   Ensure type hints are used (`mypy` will check).
    *   Adhere to the project structure.
5.  **Testing:**
    *   Write unit tests for new functionality in the `tests/` directory.
    *   Ensure tests cover new code and pass before submitting.
    *   Run tests via `nox -s tests`.
6.  **Linting & Formatting:**
    *   Run `nox -s lint` to check for linting issues and formatting.
    *   Run `nox -s format` to automatically format code with `black`.
7.  **Type Checking:**
    *   Run `nox -s mypy` to perform static type analysis.
8.  **Documentation:**
    *   Update existing documentation in `docs/` or `README.md` if your changes affect usage, API, or project scope.
    *   For new modules/classes, consider adding to `docs/api.md`.
9.  **Commit Messages:**
    *   Follow conventional commit message formats (e.g., `feat: add user authentication`, `fix: correct data parsing error`). A short imperative subject line (max 50 chars), a blank line, and then a more detailed body if needed.
10. **`jules.md` / `gemini.md`:**
    *   Keep a concise log of your actions, decisions, and any significant findings or issues encountered in your respective agent markdown file. This is crucial for traceability.
11. **`CHANGELOG.md`:**
    *   After implementing a feature, fixing a bug, or making a notable change, add an entry to `CHANGELOG.md` under the "Unreleased" section.
12. **Submission:**
    *   Use the `submit(branch_name, commit_message)` tool when your work is complete and tested.

## Specific Guidelines

*   **StatsNZ API Interaction (`src/synthetic_population_generator/data_loader.py`):**
    *   The exact StatsNZ API for bulk data download is still being finalized. Initial implementations should be flexible.
    *   Refer to the URLs provided by the user:
        *   ADE User Guide: `https://www.stats.govt.nz/tools/aotearoa-data-explorer/ade-user-guide/`
        *   Data Tools Changes: `https://www.stats.govt.nz/tools/we-are-changing-our-data-tools/`
    *   Prioritize identifying how to programmatically query and download datasets suitable for input into SDV. This might involve finding specific dataset IDs or API endpoints not immediately obvious from the ADE GUI.
    *   Handle API keys securely if required (e.g., via environment variables or a config mechanism – do not hardcode).
    *   Implement robust error handling for API requests.
*   **SDV Integration (`src/synthetic_population_generator/population_generator.py`):**
    *   Start with `SingleTablePreset` from `sdv.lite` for simplicity, but design for potential extension to other SDV models.
    *   Handle metadata carefully. Allow for both auto-detection and user-provided metadata.
*   **Configuration:**
    *   Avoid hardcoding values. Future work may involve a `config.py` or YAML configuration files. For now, pass configurable parameters through function arguments or class initializers.
*   **Dependencies:**
    *   Add new dependencies to `requirements.txt` and `pyproject.toml`.
    *   Add development-only dependencies to `requirements-dev.txt` and `pyproject.toml` (`[project.optional-dependencies] dev`).
*   **Error Handling:** Implement comprehensive error handling and provide informative messages.
*   **Logging:** Use the `logging` module for application logs. `src/synthetic_population_generator/utils.py` has a `setup_logging` function.

## Tooling (`noxfile.py`, `pyproject.toml`)

*   If you add new types of checks or tasks, consider adding a new Nox session in `noxfile.py`.
*   Tool configurations (black, flake8, mypy, pytest) are primarily in `pyproject.toml`.

## Communication

*   If requirements are unclear, use `request_user_input`.
*   Provide updates on progress using `message_user`.
*   Keep your plan updated with `set_plan`. Mark steps complete with `plan_step_complete`.

By following these guidelines, you will help maintain a high-quality, consistent, and manageable codebase.
```
