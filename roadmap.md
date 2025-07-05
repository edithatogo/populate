# Project Roadmap: Synthetic Population Generator (PopuLate)

This roadmap outlines the planned development for the PopuLate project, building upon the initial setup and Phase 2 enhancements.

## Phase 0: Foundation & Initial Setup (Completed)
*   **[DONE]** Project scaffolding, dependency management, core module placeholders.
*   **[DONE]** Basic StatsNZ OData client (`data_loader.py`) with collection listing and data fetching (including pagination and OData params).
*   **[DONE]** Basic SDV wrapper (`population_generator.py`) using `SingleTablePreset`.
*   **[DONE]** Unit tests for data loader and population generator.
*   **[DONE]** Tooling (`nox`, `pyproject.toml`) and CI (`GitHub Actions`) setup.
*   **[DONE]** Initial Markdown documentation (`README.md` (content logged), `docs/usage.md`, `docs/api.md`).
*   **[DONE]** Enhanced `StatsNZAPIClient` with better error handling, logging, User-Agent, and user guidance regarding `$metadata` and API keys. Updated tests accordingly.

---

## Phase 1: Enhancing Usability & Core SDV Capabilities
*Goal: Make the tool more practical for users by improving data handling, SDV model control, and providing a CLI.*

*   **1.1. `population_generator.py` Logging Consistency:**
    *   **Task:** Refactor `PopulationSynthesizer` to use the `logging` module instead of `print()` for progress and informational messages.
    *   **Benefit:** Consistent logging throughout the application, easier to control verbosity.
*   **1.2. Configuration Management (`config.yaml` or `.env`):**
    *   **Task:** Implement `utils.load_config()` to read configurations like API keys, default OData parameters, or preferred collection names from a user-provided file.
    *   **Benefit:** Securely manage secrets, allow user customization without code changes.
*   **1.3. Command-Line Interface (CLI) - Basic Operations:**
    *   **Task:** Develop a CLI using `Click` or `Typer`.
        *   `populate list-collections [--api-key KEY]`: Lists collections from StatsNZ OData.
        *   `populate fetch-data <collection_name> --output-file <path.csv> [--odata-filter "FILTER"] [--odata-select "SELECT"] [--odata-top N] [--api-key KEY]`: Fetches data and saves to CSV.
        *   `populate synthesize <input_path.csv> --output-file <synth_path.csv> --num-rows N [--metadata-path meta.json]`: Generates synthetic data.
    *   **Benefit:** Enables usage without writing Python scripts for common tasks.
*   **1.4. Advanced SDV Model Selection in `PopulationSynthesizer`:**
    *   **Task:** Modify `PopulationSynthesizer` to allow users to specify which SDV model to use (e.g., `GaussianCopulaSynthesizer`, `CTGANSynthesizer` in addition to `FAST_ML` preset).
    *   **Task:** Update CLI `synthesize` command to accept a `--model-name` option.
    *   **Benefit:** Greater flexibility in choosing the synthesis method appropriate for the data.
*   **1.5. SDV Metadata Customization:**
    *   **Task:** Allow `PopulationSynthesizer` and the CLI `synthesize` command to accept a path to a JSON file defining the full SDV metadata. This metadata would be loaded and passed to the SDV model.
    *   **Benefit:** Full control over SDV metadata for advanced users, improving data quality.
*   **1.6. Saving and Loading Fitted SDV Models:**
    *   **Task:** Add `save_model(path: str)` and `load_model(path: str)` methods to `PopulationSynthesizer`.
    *   **Task:** Add CLI commands: `populate save-model <fitted_model_path.pkl>` (after synthesis) and `populate sample-from-model <fitted_model_path.pkl> --num-rows N --output-file <synth.csv>`.
    *   **Benefit:** Avoids re-fitting models, speeds up generation of multiple samples.

---

## Phase 2: Documentation, User Guidance & Data Handling Utilities
*Goal: Improve user self-sufficiency through better documentation and provide tools for common data tasks.*

*   **2.1. Sphinx Documentation Setup & Deployment:**
    *   **Task:** Initialize Sphinx in `docs/` (`conf.py`, `index.rst` or `index.md` with MyST-Parser).
    *   **Task:** Configure `sphinx.ext.autodoc`, `sphinx.ext.napoleon` (for Google/NumPy style docstrings), `sphinx_rtd_theme`.
    *   **Task:** Write reStructuredText or Markdown files for user guide, API reference (using autodoc).
    *   **Task:** Set up GitHub Actions to build and deploy docs to GitHub Pages.
    *   **Benefit:** Professional, searchable, and auto-generated API documentation.
*   **2.2. User Guide for StatsNZ `$metadata` Exploration:**
    *   **Task:** Create a new page in `docs/` (e.g., `statsnz_odata_guide.md`) explaining how to find and interpret the StatsNZ OData `$metadata` document to identify collection names and field properties. Include examples.
    *   **Benefit:** Empowers users to find the necessary inputs for `StatsNZAPIClient`.
*   **2.3. Basic Data Preprocessing Utilities (Optional):**
    *   **Task:** In `utils.py` or a new `preprocessing.py` module, add simple functions for common data preparation tasks that users might need before SDV (e.g., inferring date columns, handling specific missing value encodings if common in StatsNZ data).
    *   **Benefit:** Reduces boilerplate for users. To be driven by common needs identified during use.
*   **2.4. Example Gallery (Jupyter Notebooks):**
    *   **Task:** Create a new `examples/` directory with 2-3 Jupyter notebooks demonstrating end-to-end workflows:
        1.  Fetching data from a known StatsNZ collection and synthesizing it.
        2.  Using a local CSV file for synthesis.
        3.  Advanced synthesis: custom metadata, different model.
    *   **Benefit:** Practical, runnable examples for users to adapt.
*   **2.5. README.md Manual Update:**
    *   **Task:** Manually update `README.md` with the comprehensive content previously logged in `jules.md`.
    *   **Benefit:** Provides a proper project overview on the main repository page.

---

## Phase 3: Advanced Synthesis Features & Evaluation
*Goal: Incorporate more sophisticated SDV capabilities and enable synthetic data quality assessment.*

*   **3.1. SDV Constraints Integration:**
    *   **Task:** Allow users to define and pass SDV constraints to `PopulationSynthesizer` (e.g., via the metadata file or a separate constraints file).
    *   **Task:** Update CLI to accept a `--constraints-path <constraints.json>` option.
    *   **Benefit:** Generates more realistic data by enforcing known rules.
*   **3.2. SDV Evaluation & Reporting:**
    *   **Task:** Add a method to `PopulationSynthesizer` (e.g., `evaluate(real_data_df, synthetic_data_df)`) that uses `sdv.evaluation.evaluate` or specific SDV diagnostic tools.
    *   **Task:** Add a CLI command `populate evaluate <real_data.csv> <synthetic_data.csv> [--output-report report.html/json]` to generate a quality report.
    *   **Benefit:** Allows users to assess the statistical similarity and utility of the generated data.
*   **3.3. (Exploratory) Conditional Sampling:**
    *   **Task:** Research SDV capabilities for conditional sampling (generating data based on given conditions for a subset of columns).
    *   **Task:** If feasible with supported models, implement in `PopulationSynthesizer` and CLI.
    *   **Benefit:** More targeted synthetic data generation.

---

## Phase 4: Packaging & Polish
*Goal: Prepare the project for wider distribution and ensure robustness.*

*   **4.1. PyPI Packaging:**
    *   **Task:** Ensure `pyproject.toml` is complete for PyPI distribution.
    *   **Task:** Create `setup.py` or `setup.cfg` if needed by build backend, or rely solely on `pyproject.toml` if using modern standards like Hatch/Flit/PDM (currently setuptools).
    *   **Task:** Test building wheels and source distributions.
    *   **Task:** (Manual) Publish to TestPyPI and then PyPI.
*   **4.2. Refine Error Handling & CLI User Experience:**
    *   **Task:** Review all error messages, CLI prompts, and logging for clarity and helpfulness.
    *   **Task:** Add more verbose/debug logging options to CLI commands.
*   **4.3. Contribution Guidelines (`CONTRIBUTING.md`):**
    *   **Task:** Create `CONTRIBUTING.md` with guidelines for development setup, running tests, coding standards, and submitting PRs.
*   **4.4. Final Review of Test Coverage:**
    *   **Task:** Ensure all new CLI commands and major functionalities are well-tested. Aim for high coverage (>85-90%).

---

## Future Considerations (Beyond Core Roadmap)
*   **GUI Interface:** A simple web UI (Streamlit, Gradio, Flask) for key operations.
*   **Multi-Table Synthesis:** Support for relational datasets if StatsNZ OData provides them and SDV's multi-table features are desired.
*   **Direct `$metadata` Parsing (Experimental):** Attempt to parse the `$metadata` XML to provide users with lists of collections and their fields directly (complex, lower priority).
*   **Integration with Microsimulation Frameworks:** Explore data export formats or APIs for common microsimulation tools.
*   **Advanced Anonymization/Privacy Features:** Research and potentially integrate additional privacy-enhancing techniques if required beyond SDV's defaults.
```

This roadmap is a living document and can be adjusted based on user feedback and development priorities.
```
