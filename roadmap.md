# Project Roadmap: Synthetic Population Generator (PopuLate) - V3

This roadmap incorporates requirements for cohort-based analysis and other enhancements, building upon previous versions.

## Phase 0: Foundation & Initial Setup (Completed)
*   **[DONE]** Project scaffolding, dependency management, core module placeholders.
*   **[DONE]** StatsNZ OData client (`data_loader.py`) with collection listing, data fetching, pagination, OData param support, User-Agent, and improved error handling/logging.
*   **[DONE]** Basic SDV wrapper (`population_generator.py`) using `SingleTablePreset`.
*   **[DONE]** Unit tests for data loader and population generator, including new client features.
*   **[DONE]** Tooling (`nox`, `pyproject.toml`) and CI (`GitHub Actions`, Codecov) setup.
*   **[DONE]** Initial Markdown documentation (`README.md` (content logged), `docs/usage.md`, `docs/api.md`).
*   **[DONE]** Previous roadmap versions and project review.

---

## Phase 1: Core Cohort Capabilities & Enhanced Usability
*Goal: Implement foundational features for cohort analysis and improve general tool usability.*

*   **1.1. `population_generator.py` Logging Consistency:**
    *   **Task:** Refactor `PopulationSynthesizer` to use the `logging` module instead of `print()`.
*   **1.2. Configuration Management (`config.yaml` or `.env`):**
    *   **Task:** Implement `utils.load_config()` to read API keys, default OData parameters, or preferred collection names from a user-provided file. Test loading.
*   **1.3. Command-Line Interface (CLI) - Foundational Operations:**
    *   **Task:** Develop basic CLI structure using `Click` or `Typer`.
        *   `populate list-collections [--api-key KEY]`: Lists collections from StatsNZ OData.
        *   `populate fetch-data <collection_name> --output-file <path.csv> [--odata-filter "FILTER"] [--odata-select "SELECT"] [--odata-top N] [--api-key KEY] [--config FILE]`: Fetches data.
        *   `populate synthesize <input_path.csv> --output-file <synth_path.csv> --num-rows N [--metadata-path meta.json] [--config FILE]`: Basic synthesis.
*   **1.4. SDV Model Selection in `PopulationSynthesizer` & CLI:**
    *   **Task:** Modify `PopulationSynthesizer` to accept a `model_name` (e.g., 'FAST_ML', 'GaussianCopula', 'CTGAN') and instantiate the corresponding SDV synthesizer.
    *   **Task:** Update CLI `synthesize` command with a `--model-name` option. Add relevant model dependencies to `requirements.txt` / `pyproject.toml`.
*   **1.5. SDV Metadata File Input in `PopulationSynthesizer` & CLI:**
    *   **Task:** Enhance `PopulationSynthesizer` to load and apply full SDV metadata from a user-supplied JSON file path.
    *   **Task:** Update CLI `synthesize` command: `--metadata-path <meta.json>` should now accept this full metadata file (superseding simpler individual column metadata if previously planned).
*   **1.6. Data Filtering Utility for Cohort Preparation:**
    *   **Task:** Add a utility function in `utils.py` (e.g., `filter_dataframe(df, filter_conditions_dict)`) that takes a DataFrame and a dictionary of filter conditions (e.g., `{"column_name": "value"}` or `{"column_name": [">", 10]}`) and returns a filtered DataFrame.
    *   **Task:** Add a basic CLI command: `populate filter-data <input.csv> --output <filtered.csv> --conditions '{"col1":"val1", "col2":">10"}'` (conditions as JSON string).
    *   **Benefit:** Helps users prepare cohort-specific datasets from a larger dataset for separate cohort modeling.

---

## Phase 2: Implementing Cohort Simulation Strategies & Advanced SDV
*Goal: Enable distinct simulation of cohorts and integrate more advanced SDV features.*

*   **2.1. Separate Cohort Modeling Workflow Support:**
    *   **Task:** Design and document a workflow for users to:
        1.  Filter their real data into cohort-specific CSVs (using `populate filter-data` or manually).
        2.  Train separate SDV models on each cohort CSV using `populate synthesize` (potentially saving each model).
        3.  Generate synthetic data for each cohort.
        4.  (Optional) Combine the synthetic cohort datasets.
    *   **Task:** Add a utility script or notebook in `examples/` demonstrating this workflow.
    *   **Task:** (If needed) A CLI command `populate combine-datasets <file1.csv> <file2.csv> ... --output <combined.csv>`.
*   **2.2. Conditional Synthesis (High Priority):**
    *   **Task:** Thoroughly investigate SDV's `sample_conditions` method and its applicability with chosen models (e.g., `GaussianCopula`, `CTGAN`).
    *   **Task:** Implement `sample_conditional(self, conditions: list[sdv.sampling.Condition], num_rows: int)` in `PopulationSynthesizer`.
    *   **Task:** Add CLI command: `populate synthesize-conditional <input_path.csv> --conditions <conditions.json> --num-rows N --output-file <synth_path.csv> [--model-name NAME] [--metadata-path meta.json]`. (Conditions JSON would define `sdv.sampling.Condition` parameters).
*   **2.3. Saving and Loading Fitted SDV Models (from previous roadmap):**
    *   **Task:** Add `save_model(path: str)` and `PopulationSynthesizer.load_model(path: str)` (static method to load) to `PopulationSynthesizer`.
    *   **Task:** Add CLI commands: `populate save-model` (integrated with `synthesize` or as a separate step if model is trained via API) and `populate sample-from-model <model_path.pkl> --num-rows N --output-file <synth.csv>`.
*   **2.4. SDV Constraints Integration:**
    *   **Task:** Allow `PopulationSynthesizer` to accept SDV constraints (e.g., from the metadata dict/file or a separate JSON file).
    *   **Task:** Update CLI `synthesize` and `synthesize-conditional` to accept `--constraints-path <constraints.json>`.

---

## Phase 3: Evaluation, Documentation & User Experience
*Goal: Provide tools for assessing synthetic data quality (including cohorts) and improve overall documentation and UX.*

*   **3.1. SDV Evaluation & Reporting (with Cohort Focus):**
    *   **Task:** Add `evaluate_synthetic_data(real_data_df, synthetic_data_df, cohort_column=None, cohort_value=None)` method to `PopulationSynthesizer` or a new `evaluation.py` module.
        *   If `cohort_column` and `cohort_value` are provided, filter both real and synthetic data to that cohort before evaluation.
        *   Utilize `sdv.evaluation.evaluate` and potentially other SDV diagnostic tools.
    *   **Task:** Add CLI command `populate evaluate <real.csv> <synth.csv> [--cohort-column COL] [--cohort-value VAL] [--output-report report.json/html]`.
*   **3.2. Sphinx Documentation Setup & Deployment (from previous roadmap):**
    *   **Task:** Initialize Sphinx, configure autodoc, Napoleon, theme. Write content. Deploy to GitHub Pages.
*   **3.3. User Guide for StatsNZ `$metadata` and Cohort Workflows (expanded):**
    *   **Task:** Enhance `docs/statsnz_odata_guide.md` (or similar).
    *   **Task:** Add a new page to docs explaining cohort simulation strategies (separate modeling, conditional synthesis) with examples.
*   **3.4. Example Gallery (Jupyter Notebooks - expanded for cohorts):**
    *   **Task:** Add notebooks for:
        1.  End-to-end separate cohort modeling workflow.
        2.  End-to-end conditional synthesis workflow.
        3.  Comparing two generated populations or cohorts.
*   **3.5. README.md Manual Update:**
    *   **Task:** Manually update `README.md` with the comprehensive content from `jules.md`.

---

## Phase 4: Advanced Features, Packaging & Polish
*Goal: Introduce more advanced analytical features, prepare for distribution, and refine the tool.*

*   **4.1. Scenario Management & Experiment Tracking (Exploratory Integration):**
    *   **Task:** Research simple ways to integrate with a library like `MLflow` (or a simpler custom logger) to track:
        *   Input data source/filters.
        *   SDV model type and key parameters.
        *   Metadata/constraints used.
        *   Paths to generated synthetic data and evaluation reports.
    *   **Task:** Implement basic tracking in CLI commands if feasible.
*   **4.2. Visualization Utilities for Comparison (Exploratory Integration):**
    *   **Task:** Add functions in `utils.py` or `evaluation.py` that use `matplotlib`/`seaborn` to generate common comparison plots (e.g., histograms, KDEs for selected columns) between two DataFrames (real vs. synth, cohort vs. cohort).
    *   **Task:** Optionally, make these callable from the `populate evaluate` CLI command (e.g., `--generate-plots`).
*   **4.3. PyPI Packaging (from previous roadmap):**
    *   **Task:** Ensure `pyproject.toml` is complete. Test builds. Publish.
*   **4.4. Refine Error Handling & CLI User Experience (from previous roadmap):**
    *   **Task:** Comprehensive review of all user-facing messages.
*   **4.5. Contribution Guidelines (`CONTRIBUTING.md`) (from previous roadmap):**
    *   **Task:** Create `CONTRIBUTING.md`.

---

## Future Considerations (Beyond Core Roadmap)
*   GUI Interface (Streamlit, etc.).
*   Advanced Sensitivity Analysis tools.
*   More Data Export Formats (Parquet, SQLite).
*   Direct `$metadata` Parsing (complex).
*   Integration with specific Microsimulation Frameworks.
*   Support for Multi-Table Synthesis (if StatsNZ data and user needs require it).
```

This roadmap (V3) prioritizes cohort analysis capabilities while building on the established foundation.
>>>>>>> REPLACE
