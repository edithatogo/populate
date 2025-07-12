# Project Roadmap: Synthetic Population Generator (populate) - V4

This roadmap reflects a strategic pivot to prioritize Iterative Proportional Fitting (IPF) for generating base microdata from aggregate data, with SDV supporting seed generation and attribute enhancement. Cohort analysis is a key theme.

## Phase 0: Initial Foundation (Completed)
*   **[DONE]** Project scaffolding, core Python modules (`data_loader`, `population_generator`, `utils`), basic SDV wrapper.
*   **[DONE]** StatsNZ OData client with error handling, logging, User-Agent.
*   **[DONE]** Unit tests, tooling (`nox`, `pyproject.toml`), CI (`GitHub Actions`, Codecov).
*   **[DONE]** Initial Markdown documentation, agent logs, `config.yaml.example`.
*   **[DONE]** Basic CLI structure (`click`) with `list-collections`, `fetch-data`, `synthesize` (SDV-based), and `filter-data` commands.
*   **[DONE]** SDV Model Selection in `PopulationSynthesizer` and CLI.
*   **[DONE]** Configuration management (`config.yaml` for API key, log level).
*   **[DONE]** Logging consistency refactor for `PopulationSynthesizer`.
*   **[DONE]** Review and refinement of SDV metadata handling (tests and docs).
*   **[DONE]** Logging of strategic pivot discussion and this V4 outline in `jules.md`.

---

## Phase 1: Core IPF Workflow & Seed Generation from Parameters
*Goal: Implement a foundational IPF-based synthesis workflow, addressing the immediate need for generation from aggregate data and parameters (by creating seed data via SDV).*

*   **1.1. Research & Select/Implement IPF Engine:**
    *   **Task:** In-depth research of `populationsim`: API, data input/output formats (seed, constraints, population), dependencies, performance, and suitability for our use case.
    *   **Task:** Decision:
        *   If `populationsim` is suitable: Add as a dependency.
        *   If not (e.g., too complex, restrictive, heavy dependencies): Outline and implement a basic, direct IPF algorithm within the project (potentially as a new class in a new `ipf_synthesizer.py` module). This would be a significant sub-project.
    *   **Deliverable:** Chosen IPF engine integrated or basic custom IPF implemented.
*   **1.2. Parameter-driven Seed Generation (High Priority):**
    *   **Task:** Design a configuration format (e.g., YAML or JSON extension in `config.yaml` or separate file) for users to define a population's structure: column names, data types (SDV `sdtype`), and basic distributional parameters or categories (e.g., for age: uniform 18-65; for gender: categorical M/F with probabilities).
    *   **Task:** Enhance `PopulationSynthesizer` (or a new focused utility in `seed_management.py`) to take these parameters, generate corresponding SDV metadata, fit an appropriate SDV model (e.g., `GaussianCopula` for structure, or even simpler sampling), and sample a specified number of rows to create a seed microdata CSV file.
    *   **Task:** Add CLI command: `populate generate-seed --parameters <params_definition.yaml> --output-seed <seed_output.csv> --num-rows <N>`.
    *   **Deliverable:** Ability to generate a basic seed microdata CSV from user-defined parameters.
*   **1.3. Basic `IPFSynthesizer` Implementation:**
    *   **Task:** Create `ipf_synthesizer.py` with an `IPFSynthesizer` class.
    *   **Task:** `__init__` to take paths to seed microdata CSV and one or more aggregate constraint table CSVs. It should also take parameters for the IPF process (e.g., max iterations, convergence criteria).
    *   **Task:** `fit()` method to prepare/validate inputs and run the chosen IPF engine.
    *   **Task:** `sample()` method (or similar) to generate/output the final synthetic population DataFrame.
    *   **Deliverable:** `IPFSynthesizer` capable of running a basic IPF process.
*   **1.4. Enhance `data_ingestion` for Aggregate Constraint Tables:**
    *   **Task:** Ensure `StatsNZAPIClient` (and `populate fetch-data` CLI) can robustly fetch and save aggregate tables that are suitable for use as IPF constraints. This involves users identifying correct OData collections and parameters.
    *   **Task:** Document expected format for constraint CSVs if users provide them manually.
    *   **Deliverable:** Clear process for acquiring constraint tables.
*   **1.5. Basic CLI for IPF Workflow:**
    *   **Task:** Add `populate synthesize-ipf --seed <seed.csv> --constraints <constraint1.csv> [<constraint2.csv>...] --output <output_pop.csv> [IPF_OPTIONS]` command.
    *   **Deliverable:** CLI command to run the basic IPF workflow.
*   **1.6. Documentation & Unit Tests for Phase 1:**
    *   **Task:** Document the parameter-driven seed generation process, IPF synthesizer usage (API and CLI), and expected data formats for seed and constraints.
    *   **Task:** Write unit tests for `generate-seed`, `IPFSynthesizer`, and new/updated CLI commands.
    *   **Deliverable:** Tested and documented initial IPF workflow with seed generation.

---

## Phase 2: Multi-Constraint IPF, Cohort Workflows & Usability
*Goal: Enhance IPF capabilities, integrate cohort analysis, and improve overall usability.*

*   **2.1. Multi-Constraint & Multi-Level IPF:**
    *   **Task:** If using `populationsim` or custom IPF, ensure it robustly handles multiple constraint tables across different dimensions and potentially multiple geographic/hierarchical levels (if applicable to user needs).
    *   **Task:** Refine `IPFSynthesizer` and `synthesize-ipf` CLI to easily accept and map multiple constraint tables to seed data columns/levels.
    *   **Deliverable:** More flexible and powerful IPF process.
*   **2.2. Cohort Definition & Filtering Workflow:**
    *   **Task:** Solidify the use of `utils.filter_dataframe` and `populate filter-data` CLI for preparing cohort-specific seed data and/or filtering aggregate constraint tables.
    *   **Task:** Document this workflow with clear examples for creating inputs for cohort-specific IPF runs.
    *   **Deliverable:** Clear, documented method for users to prepare data for cohort-specific synthesis.
*   **2.3. Separate Cohort IPF Runs & Combination:**
    *   **Task:** Provide examples/guidance on running the `synthesize-ipf` workflow multiple times for different, filtered cohort inputs.
    *   **Task:** Implement a utility function and CLI command `populate combine-datasets --input-files <file1.csv> <file2.csv> ... --output-file <combined.csv>` to merge separately generated synthetic cohort populations.
    *   **Deliverable:** Support for generating populations where cohorts are modeled distinctly.
*   **2.4. Configuration for IPF Parameters:**
    *   **Task:** Allow key IPF parameters (e.g., convergence criteria, max iterations, fitting algorithm if selectable) to be set via `config.yaml` and overridden by CLI options for `synthesize-ipf`.
    *   **Deliverable:** Configurable IPF process.
*   **2.5. CLI Enhancements (General):**
    *   **Task:** Review all CLI commands for consistency, clarity of help messages, and user experience.
    *   **Task:** Add `--model-kwargs` (as JSON string) to `populate synthesize` (SDV-based) and potentially IPF-specific params to `synthesize-ipf`.
    *   **Deliverable:** Improved CLI.

---

## Phase 3: Advanced Synthesis, Evaluation & Documentation
*Goal: Integrate advanced SDV for attribute synthesis, provide robust evaluation tools, and create comprehensive documentation.*

*   **3.1. Attribute Synthesis using SDV (on IPF Output):**
    *   **Task:** Design workflow and implement functionality (API and CLI) to take an IPF-generated base population and use the SDV-based `PopulationSynthesizer` to learn and synthesize additional, more complex attributes (e.g., continuous variables, detailed categorical variables not well handled by IPF reweighting alone).
    *   **Task:** This might involve a new CLI command like `populate enhance-attributes --input-ipf-pop <ipf_pop.csv> --sdv-config <sdv_params.yaml> --output <enhanced_pop.csv>`.
    *   **Deliverable:** Hybrid synthesis capability.
*   **3.2. Comprehensive Evaluation Suite (with Cohort Support):**
    *   **Task:** Develop `evaluation.py` module.
    *   **Task:** Integrate SDV's `sdv.evaluation.evaluate` and other relevant quality/diagnostic reports.
    *   **Task:** Implement ability to evaluate specific cohorts within a population (e.g., by passing filter conditions to evaluation functions/CLI).
    *   **Task:** Add CLI command `populate evaluate <real_data.csv> <synthetic_data.csv> [--cohort-filter <conditions.json>] [--report-path <report.html>]`.
    *   **Deliverable:** Robust tools for assessing synthetic data quality.
*   **3.3. (Research) Conditional Synthesis for Cohorts (IPF/SDV):**
    *   **Task:** Deeper research into conditional sampling for the chosen IPF engine (if it supports it) or for SDV models when used for attribute enhancement.
    *   **Task:** If feasible, implement and test conditional generation for specific cohort characteristics within a single synthesis run.
    *   **Deliverable:** (Potentially) More efficient cohort-specific synthesis.
*   **3.4. Full Sphinx Documentation & Example Gallery:**
    *   **Task:** Set up Sphinx (`conf.py`, theme), use autodoc for API reference.
    *   **Task:** Write comprehensive user guides, tutorials (including IPF workflow, seed generation, cohort analysis).
    *   **Task:** Create Jupyter notebooks in `examples/` for key use cases.
    *   **Task:** Deploy documentation to GitHub Pages.
    *   **Deliverable:** Published, high-quality project documentation.
*   **3.5. README.md Finalization:**
    *   **Task:** Manually update `README.md` with the full, polished content.
    *   **Deliverable:** Complete and informative README.

---

## Phase 4: Polish, Packaging & Long-Term Considerations
*Goal: Finalize the tool for distribution and consider future enhancements.*

*   **4.1. Visualization Utilities for Comparison (Exploratory):**
    *   **Task:** Add utility functions (and optional CLI flags) to generate basic comparison plots (histograms, KDEs) for key variables between real/synthetic data and between cohorts. Leverage `matplotlib`/`seaborn`.
    *   **Deliverable:** Basic visual diagnostics.
*   **4.2. PyPI Packaging & Distribution:**
    *   **Task:** Ensure `pyproject.toml` is complete. Test build process (`sdist`, `wheel`).
    *   **Task:** Publish to TestPyPI, then PyPI.
    *   **Deliverable:** Package available on PyPI.
*   **4.3. Contribution Guidelines (`CONTRIBUTING.md`):**
    *   **Task:** Create `CONTRIBUTING.md`.
*   **4.3. Research and Design Data Access Abstraction Layer (New - from User Feedback):**
    *   **Task:** Investigate and design an abstraction layer or a standardized data transformation strategy to enable consistent access to similar types of data (e.g., population estimates, regional indicators) from disparate national statistics APIs (e.g., StatsNZ, ABS).
    *   **Task:** Consider common data structures, query patterns, and potential mapping/adapter implementations.
    *   **Task:** Document findings and proposed design in `docs/research/data_access_abstraction.md`.
    *   **Deliverable:** A research document outlining design options for a data access abstraction layer.
*   **4.4. Final Code Review, Refinement & Test Coverage Push:**
    *   **Task:** Address any remaining TODOs, refactor for clarity/performance. Ensure high test coverage.
    *   **Deliverable:** Polished, well-tested codebase.
*   **4.5. (Optional) Scenario Management/Experiment Tracking (Exploratory):**
    *   **Task:** Basic research into integrating `MLflow` or similar for tracking synthesis runs, parameters, and evaluation results. Implement a very simple version if straightforward.
    *   **Deliverable:** Proof-of-concept for experiment tracking.

---

## Future Considerations (Post Core Roadmap)
*   GUI Interface (Streamlit, etc.).
*   Advanced Sensitivity Analysis tools for IPF/SDV parameters.
*   More Data Export Formats (Parquet, direct DB connections).
*   Direct parsing of StatsNZ OData `$metadata` to assist collection/field discovery (complex).
*   Support for Multi-Table Synthesis (SDV multi-table models, or multi-level IPF).
*   Advanced privacy-enhancing techniques.
*   **Integrate Australian Bureau of Statistics (ABS) API:** Research and implement a client for the ABS Data API (https://data.api.abs.gov.au/rest/) to fetch relevant datasets. This will involve understanding their SDMX-based API, data formats (XML, JSON, CSV), and identifying useful datasets for population synthesis.
*   **Detailed Geospatial Modeling:** Incorporate the ability to assign individuals to specific addresses and map them to precise locations like workplaces, schools, and other points of interest.
*   **Household-Level Synthesis:** Add a dedicated module for explicitly modeling and generating household structures.
*   **Agent Behavior Simulation:** Introduce capabilities to simulate agent-level behaviors, such as generating daily activity diaries and modeling commute patterns.
*   **Declarative Module System:** Introduce a YAML or JSON-based "module" system for defining synthesis steps. This would allow users to chain together operations like data fetching, seed generation, IPF, and attribute enhancement in a single, reproducible configuration file.
*   **Visual Module Builder:** A long-term goal could be a web-based tool that allows users to visually construct and configure these synthesis pipelines.
*   **Geospatial Address Assignment:** Add a feature to assign synthetic individuals to specific, plausible addresses within their geographic area, rather than just assigning them to a region.
*   **Points of Interest (POI) Assignment:** Extend the geospatial modeling to map individuals to key locations like workplaces, schools, and healthcare facilities.
*   **Data Cleaning and Harmonization:** Add more robust tools for cleaning and harmonizing input data, especially when combining data from different sources.

This roadmap (V4) will be the guide for subsequent development.
```
