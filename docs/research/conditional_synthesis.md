# Research & Design: Conditional Synthesis

This document outlines the research, findings, and proposed designs for implementing conditional synthesis capabilities within the synthetic population generator.

## 1. Introduction and Goal

The goal of conditional synthesis is to generate synthetic microdata where certain attributes are synthesized differently based on predefined conditions or cohort memberships. This allows for more nuanced and realistic populations, reflecting dependencies between variables that simple IPF might not capture directly for newly added attributes.

**User Stories Driving this Research:**

*   **US1: Income Conditioned by Education and Region:** Synthesize income such that its distribution varies for different combinations of education and region, after a base population (age, sex, geography) is established by IPF.
*   **US2: Health Condition Probability by Age and Lifestyle:** Assign a binary health condition based on probabilities that differ for age groups and lifestyle factors, on top of an IPF base population.
*   **US3: Household Structure Refinement by Region and Income:** Ensure household compositions (e.g., single person, couple with children) are realistically distributed within specific region/income segments.

## 2. Conceptual Literature & Best Practice Review Summary

Several approaches exist for conditional synthesis in population generation:

*   **Segmented/Stratified IPF:** The population is pre-segmented, and independent IPF runs are performed for each segment using segment-specific seeds and constraints.
    *   *Relevance:* Our current documented cohort workflow (`docs/cohort_workflows.md`) aligns with this. It's effective when cohorts are distinct and have their own full constraint sets.
*   **IPF for Base + Behavioral/Regression Models:** IPF creates a structurally sound base. Other statistical models (regressions, decision trees, etc.) then generate or assign conditional attributes.
    *   *Relevance:* SDV models can serve as these "behavioral models." This is a strong candidate.
*   **IPF for Base + Microsimulation:** IPF creates the base. Dynamic microsimulation rules (often probabilistic and conditional) evolve the population or assign attributes.
    *   *Relevance:* Powerful but potentially very complex to implement custom microsimulation logic within this tool's scope.
*   **Conditional Machine Learning Models (e.g., C-GANs, C-VAEs):** These models can learn conditional distributions directly.
    *   *Relevance:* SDV includes models like `CTGANSynthesizer` and `TVAESynthesizer` which have conditional sampling capabilities post-training. Training these models from scratch often requires significant data and computational resources.

**Key Takeaway:** Hybrid approaches, particularly using IPF for base structural accuracy and then employing more specialized models (like those in SDV) for conditional attribute synthesis, appear most promising and align with modular design.

## 3. SDV Conditional Sampling Capabilities (Conceptual Deep Dive)

*   **Mechanism:** SDV's primary method for conditional sampling is via the `sample_conditions` method available on many of its synthesizers, used in conjunction with `sdv.sampling.Condition` objects.
*   **`Condition` Object:** Typically defined by a `column_name`, `operator` (e.g., '=', '>', '<'), and `value`. A list of conditions implies AND logic.
*   **Model Support:** Model-based synthesizers like `GaussianCopulaSynthesizer`, `CTGANSynthesizer`, and `TVAESynthesizer` generally offer good support. The effectiveness of `FAST_ML` (via `SingleTablePreset`) depends on the internally selected simple model.
*   **Limitations & Considerations:**
    *   **Complexity:** Expressing very complex logical conditions might require multiple sampling calls or data pre-processing.
    *   **Realism:** Generated data quality depends on the model having learned the conditional distribution well. Conditions in sparse data regions might yield less realistic samples.
    *   **Performance:** Highly restrictive or rare conditions can lead to slow sampling (potentially due to internal rejection sampling).
    *   **Integration Post-IPF:** This approach is well-suited for a pipeline:
        1.  IPF generates a base population (`df_ipf`) with key structural variables.
        2.  An SDV model (trained on data containing both conditioning variables and target conditional variables) is used.
        3.  For rows/segments in `df_ipf`, conditions are formed based on existing IPF attributes, and `sample_conditions` is called to generate the new conditional attribute(s).

## 4. Brainstorming `IPFSynthesizer` Modifications

Directly embedding complex, simultaneous conditional logic (beyond multi-dimensional marginal fitting) into the core `IPFSynthesizer` algorithm was deemed:
*   **Highly Complex:** Would deviate significantly from standard IPF, making convergence and weight management exceptionally difficult.
*   **Not Recommended:** The benefits are unlikely to outweigh the complexity compared to pipelined approaches.

Instead, `IPFSynthesizer` should remain focused on fitting a single dataset to a single set of constraints. "Conditional" effects involving IPF are best achieved by:
1.  **User-Orchestrated Segmentation (Pre-IPF):** As in `cohort_workflows.md`, the user prepares segmented inputs for separate IPF runs.
2.  **Pipelined Attribute Synthesis (Post-IPF):** Using IPF output as a base for subsequent conditional attribute generation by other tools (e.g., SDV).

## 5. Proposed Solution Designs

### Design 1: Pipelined IPF + Conditional SDV Attribute Synthesis (Primary Recommendation)

*   **Concept:**
    1.  IPF establishes the base population structure (e.g., age, sex, region totals).
    2.  A subsequent module/step uses SDV with conditional sampling to add/impute attributes whose distributions depend on the IPF-generated characteristics.
*   **Workflow:**
    1.  User provides seed data and aggregate constraints for IPF.
    2.  `populate synthesize-ipf` -> `base_population.csv`.
    3.  User defines conditional rules (e.g., via YAML or specific SDV metadata) specifying:
        *   New target attribute(s).
        *   Conditioning attribute(s) from `base_population.csv`.
        *   Cohort definitions (based on conditioning attributes) and the corresponding conditional SDV model parameters or pre-trained models.
    4.  New command `populate synthesize-conditional-attributes` (wrapping `PopulationSynthesizer`):
        *   Loads `base_population.csv`.
        *   Applies conditional sampling using SDV's `sample_conditions` for each defined cohort/segment.
        *   Outputs `enhanced_population.csv`.
*   **Pros:** Strong separation of concerns, leverages existing SDV strengths, good for User Stories 1 & 2.
*   **Cons:** User needs to manage IPF and SDV conditional logic; potential for drift from global totals for conditionally synthesized attributes if not carefully managed.

### Design 2: Enhanced Orchestration of Segmented IPF

*   **Concept:** Formalize and simplify the current multi-step cohort workflow (`docs/cohort_workflows.md`) into a single, more user-friendly command.
*   **Workflow:**
    1.  User provides a global seed, rules for segmenting it, and a mapping of segments to their specific constraint sets and target sizes.
    2.  New command `populate synthesize-segmented-population`:
        *   Internally filters seed for each segment.
        *   Runs `IPFSynthesizer` for each segment with its mapped constraints.
        *   Combines results.
*   **Pros:** Builds on tested components, good for User Story 3 if distinct constraints per segment are known.
*   **Cons:** Less about synthesizing *new* conditional attribute values and more about ensuring structural consistency for pre-defined, separable segments. Managing many segment definitions and constraint mappings could be complex.

**Recommendation:** Pursue **Design 1** as the primary strategy for new conditional synthesis functionality, as it offers greater flexibility for generating attribute values based on complex dependencies. Design 2 represents a usability improvement for an existing pattern.

## 6. Proof of Concept (PoC) Steps for Design 1

**Goal:** Demonstrate adding one new attribute conditionally to an IPF base using SDV.
1.  **Prepare Mock Data:**
    *   `base_population_poc.csv` (simulating IPF output): `PersonID, Age, Region` ('Urban'/'Rural').
    *   `training_data_for_sdv_poc.csv`: `Region, IncomeCategory` ('Low'/'Medium'/'High'), with different income distributions per region.
2.  **Develop PoC Script (Python/Jupyter):**
    *   Load mock data.
    *   Train a simple `PopulationSynthesizer` (e.g., `FAST_ML` or `GaussianCopula`) on `training_data_for_sdv_poc.csv`.
    *   Iterate through `base_population_poc.csv` (or its unique `Region` segments):
        *   For each `Region` value, create an `sdv.sampling.Condition`.
        *   Use `synthesizer.sample_conditions()` to generate `IncomeCategory` values for that region's segment size.
        *   Assign these back to the base DataFrame.
    *   Verify: Check if `IncomeCategory` distributions differ by `Region` in the final DataFrame.
3.  **Evaluate PoC:**
    *   Assess feasibility and identify challenges (performance, data mapping, realism).
    *   Consider implications for a full CLI command and user configuration.

This PoC will validate the core mechanism of Design 1.
