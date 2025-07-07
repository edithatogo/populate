# Detailed Cohort Synthesis Workflow Example

This document provides a detailed example of how to use the `populate` toolset to generate synthetic populations for different cohorts, each potentially with its own characteristics and constraints. This allows for more nuanced and targeted population synthesis.

**Scenario:**

We want to synthesize a population with two distinct cohorts:
1.  **Cohort 1 (Young Urban):** Individuals aged 18-39, living in 'Urban' regions. We aim to synthesize their 'Education' level based on urban-specific income constraints.
2.  **Cohort 2 (Old Rural):** Individuals aged 40-75, living in 'Rural' regions. We aim to synthesize their 'Education' level based on rural-specific income constraints.

**Overall Workflow:**

The general process involves these stages:
1.  **Prepare Initial Seed Data:** Create or obtain a broad seed dataset that covers the attributes of all potential cohorts. This can be generated using `populate generate-seed` or from an existing microdata source.
2.  **Filter Seed Data for Each Cohort:** Use `populate filter-data` to create separate seed files tailored to each cohort's defining characteristics.
3.  **Prepare Constraint Tables:** Obtain or prepare aggregate constraint tables specific to each cohort or the attributes being synthesized for them. These might come from `populate fetch-data` or other sources.
4.  **Synthesize Each Cohort:** Run `populate synthesize-ipf` for each cohort, using its specific seed data and constraint tables.
5.  **Combine Synthesized Cohorts:** Use `populate combine-datasets` to merge the individually synthesized cohorts into a single final dataset, optionally adding a source identifier.

---

## Step 0: Mock Data Definitions (Conceptual)

For this example, we'll assume the following data files.

**A. Initial Seed Parameters (`seed_params_general.yaml`):**
Used if we need to generate a base seed population from scratch.

```yaml
# seed_params_general.yaml
num_rows: 20000 # Or as desired
columns:
  - name: "PersonID"
    sdtype: "id"
    id_details: { type: "integer_sequential", start_value: 1 }
  - name: "Age"
    sdtype: "numerical"
    computer_representation: "Int64"
    distribution: { type: "uniform", low: 18, high: 75 } # Covers both cohorts' age ranges
  - name: "Region"
    sdtype: "categorical"
    distribution: { type: "categorical_probabilities", categories: ["Urban", "Rural", "Suburban"], probabilities: [0.5, 0.3, 0.2] }
  - name: "Income_Bracket" # Pre-existing characteristic in the seed
    sdtype: "categorical"
    distribution: { type: "categorical_probabilities", categories: ["Low", "Medium", "High"], probabilities: [0.3, 0.5, 0.2] }
  - name: "Education_Base" # A base education level, will be re-weighted by IPF
    sdtype: "categorical"
    distribution: { type: "categorical_probabilities", categories: ["HighSchool", "Bachelors", "Masters", "PhD"], probabilities: [0.4, 0.3, 0.2, 0.1]}
```

**B. Urban Constraint Table (`constraints_urban_edu_income.csv`):**
Target counts for `Education_Base` by `Income_Bracket` for the Urban cohort.

```csv
Education_Base,Income_Bracket,TargetCount
HighSchool,Low,500
HighSchool,Medium,300
HighSchool,High,100
Bachelors,Low,200
Bachelors,Medium,600
Bachelors,High,400
Masters,Low,50
Masters,Medium,300
Masters,High,500
PhD,Low,10
PhD,Medium,100
PhD,High,250
```

**C. Rural Constraint Table (`constraints_rural_edu_income.csv`):**
Target counts for `Education_Base` by `Income_Bracket` for the Rural cohort. (Note different counts reflecting different demographics).

```csv
Education_Base,Income_Bracket,TargetCount
HighSchool,Low,800
HighSchool,Medium,600
HighSchool,High,200
Bachelors,Low,300
Bachelors,Medium,400
Bachelors,High,150
Masters,Low,30
Masters,Medium,100
Masters,High,80
PhD,Low,5
PhD,Medium,20
PhD,High,30
```

---

## Step 1: Prepare Initial Broad Seed Data

If you don't have a suitable existing microdata file, you can generate one:

```bash
populate generate-seed --params-file seed_params_general.yaml --output-file initial_seed.csv --num-rows 20000
```
This creates `initial_seed.csv` with columns: `PersonID`, `Age`, `Region`, `Income_Bracket`, `Education_Base`.

If you have an existing microdata file, ensure it contains the necessary columns (`Age`, `Region`, `Income_Bracket`, `Education_Base`) for filtering and IPF.

---

## Step 2: Filter Seed Data for Each Cohort

Now, we create cohort-specific seed files from `initial_seed.csv`.

**A. Filter for Cohort 1 (Young Urban: Age 18-39, Region 'Urban'):**

To filter by age range and region, you might need to apply filters sequentially or use a more advanced filtering tool if available. With `populate filter-data`, a sequence could be:

```bash
# Filter by Age (18-39) and Region ('Urban')
# We can define these conditions in a JSON file, e.g., `filters_young_urban.json`:
# {
#   "Age": [[">=", 18], ["<=", 39]], --- Note: filter_dataframe currently processes these as separate filters on Age.
#                                     --- For a true AND on the same column, this JSON structure might need specific handling
#                                     --- in filter_dataframe or be split.
#                                     --- A simpler way for true range is sequential filtering as shown below,
#                                     --- or a single filter if filter_dataframe is enhanced.
#   "Region": "Urban"
# }
# For this example, let's use sequential filtering for clarity with current tool capabilities,
# or use a single JSON file with multiple conditions if that's preferred for management.

# Option 1: Sequential filtering (as previously shown, clear for current capabilities)
populate filter-data initial_seed.csv -o temp_age_gte18.csv -c '{"Age": [">=", 18]}'
populate filter-data temp_age_gte18.csv -o temp_age_lte39.csv -c '{"Age": ["<=", 39]}'
populate filter-data temp_age_lte39.csv -o seed_young_urban.csv -c '{"Region": "Urban"}'

# Option 2: Using a single conditions file (`filters_young_urban.json`)
# Create `filters_young_urban.json` with content:
# {
#   "Age_min": [">=", 18],
#   "Age_max": ["<=", 39],
#   "Region": "Urban"
# }
# Then, assuming your seed data has columns named "Age_min" and "Age_max" that are copies of "Age",
# or more practically, you'd filter sequentially or ensure your `filter_dataframe` can handle
# multiple conditions on the same actual column name if the JSON was structured like:
# {"Age": [[">=", 18], ["<=", 39]], "Region": "Urban"} -> This requires filter_dataframe to support such constructs.
#
# Given current `filter_dataframe`, to use a single file for all conditions for this cohort,
# it's best if the conditions naturally AND (i.e., different columns, or sequentially applied).
# Let's make a conditions file `young_urban_conditions.json`:
# {
#   "Age_min_placeholder_for_sequential_filter1": [">=", 18],
#   "Age_max_placeholder_for_sequential_filter2": ["<=", 39],
#   "Region_filter3": "Urban"
# }
# The above JSON isn't ideal for a single call. The most robust documented way currently is sequential:
#
# So, sticking to sequential for clarity or a single file if conditions are on different columns:
#
# Create `young_urban_filters.json` with:
# { "Region": "Urban" }
#
# And then:
# populate filter-data initial_seed.csv -o temp_age_gte18.csv -c '{"Age": [">=", 18]}'
# populate filter-data temp_age_gte18.csv -o temp_age_lte39.csv -c '{"Age": ["<=", 39]}'
# populate filter-data temp_age_lte39.csv -o seed_young_urban.csv -cf young_urban_filters.json

# For simplicity and directness with the new --conditions-file, let's assume a JSON file
# that applies all conditions that can be ANDed by filter_dataframe in one go.
# If Age >=18 AND Age <=39 is required, it's often cleaner to do it sequentially with the current filter_dataframe.
# However, if we had separate columns or a more advanced filter_dataframe, a single file would be great.
# Let's stick to the sequential example for filtering age ranges as it's unambiguous with current tools,
# then use --conditions-file for the region filter.

# Create `urban_filter.json`:
# {
#   "Region": "Urban"
# }
#
# Then the sequence:
populate filter-data initial_seed.csv -o temp_age_gte18.csv -c '{"Age": [">=", 18]}'
populate filter-data temp_age_gte18.csv -o temp_age_lte39.csv -c '{"Age": ["<=", 39]}'
populate filter-data temp_age_lte39.csv -o seed_young_urban.csv -cf config/filters/young_urban_region_filter.json
# (Assuming you create a file `config/filters/young_urban_region_filter.json` with `{"Region": "Urban"}`)
# For the example to be self-contained without assuming file creation, the original sequential approach is clearer.
# Reverting to the original clear sequential example, and noting the --conditions-file option.

# The current filter_dataframe applies conditions for different columns with AND logic.
# For a range on a single column like Age, sequential filtering is clearest:
populate filter-data initial_seed.csv -o temp_age_min_filtered_young.csv -c '{"Age": [">=", 18]}'
populate filter-data temp_age_min_filtered_young.csv -o temp_young_seed_for_region_filter.csv -c '{"Age": ["<=", 39]}'

# Now, use --conditions-file for the region filter.
# Create a file, e.g., `urban_region_filter.json`, with content:
# {
#   "Region": "Urban"
# }
# Then run:
# populate filter-data temp_young_seed_for_region_filter.csv -o seed_young_urban.csv -cf urban_region_filter.json
#
# To keep the example runnable without asking user to create files, we'll stick to -c for simple cases,
# but add a note about using -cf for more complex, managed conditions.
# The example for range filtering remains sequential.
populate filter-data initial_seed.csv -o temp_age_min_filtered_young.csv -c '{"Age": [">=", 18]}'
populate filter-data temp_age_min_filtered_young.csv -o temp_young_seed.csv -c '{"Age": ["<=", 39]}'
# For the region filter, we could use -c '{"Region": "Urban"}' or -cf with a file.
populate filter-data temp_young_seed.csv -o seed_young_urban.csv -c '{"Region": "Urban"}'
# Note: For more complex or reusable sets of conditions, using the --conditions-file option is recommended.
# For example, if you had `young_urban_conditions.json` with `{"Age_min": [">=", 18], "Age_max": ["<=", 39], "Region": "Urban"}`,
# and your `filter_dataframe` utility was enhanced to handle "Age_min" and "Age_max" by mapping them to "Age",
# or if your seed data had these as separate proxy columns, you could do it in one step.
# With current tools, sequential is clearest for ranges on the same column.
```
This results in `seed_young_urban.csv`.

**B. Filter for Cohort 2 (Old Rural: Age 40-75, Region 'Rural'):**

Similarly, applying sequential filters for age and then region:
```bash
populate filter-data initial_seed.csv -o temp_age_min_filtered_old.csv -c '{"Age": [">=", 40]}'
populate filter-data temp_age_min_filtered_old.csv -o temp_old_seed.csv -c '{"Age": ["<=", 75]}'
populate filter-data temp_old_seed.csv -o seed_old_rural.csv -c '{"Region": "Rural"}'
# As above, the final step could use --conditions-file if preferred for the region filter.
```
This results in `seed_old_rural.csv`.

*(Cleanup: You might want to remove temporary files like `temp_young_seed.csv`, `temp_old_seed.csv`, `temp_age_min_filtered_young.csv`, and `temp_age_min_filtered_old.csv` after this step.)*

---

## Step 3: Prepare Constraint Tables

Ensure your constraint tables (`constraints_urban_edu_income.csv` and `constraints_rural_edu_income.csv` as defined in Step 0) are available. If these need to be fetched from an API, you would use `populate fetch-data` (for StatsNZ) or `populate fetch-abs-data` (for ABS) at this stage. For instance:

```bash
# Hypothetical command for fetching StatsNZ urban constraints
# populate fetch-data UrbanEduIncomeStatsNZ -o constraints_urban_edu_income.csv --odata-filter "Year eq 2023" --api-key "YOUR_KEY"

# Hypothetical command for fetching ABS rural constraints
# populate fetch-abs-data --dataflow-id RuralEduDataflowABS --series-key "YOUR_RURAL_SERIES" -o constraints_rural_edu_income.csv --start-period 2023
```
Remember that data fetched from APIs might require cleaning or reshaping to match the expected format for constraint tables (dimension columns and a value column).
```
For this example, we assume these CSVs are already prepared as described.

---

## Step 4: Synthesize Each Cohort using IPF

Now we run IPF for each cohort.

**A. Synthesize Cohort 1 (Young Urban):**
We want to generate, for example, 5,000 individuals for this cohort.

```bash
populate synthesize-ipf \
  --seed-csv seed_young_urban.csv \
  --constraint-csv constraints_urban_edu_income.csv \
  --constraint-keys "Education_Base,Income_Bracket" \
  --constraint-values "TargetCount" \
  -o synth_young_urban.csv \
  -n 5000 \
  --max-iterations 150 \
  --tolerance 1e-4
```
This creates `synth_young_urban.csv`. The `Education_Base` column in this output will now be distributed according to the `constraints_urban_edu_income.csv` for the individuals in the `seed_young_urban.csv` (who are already filtered by age and region).

**B. Synthesize Cohort 2 (Old Rural):**
We want to generate, for example, 3,000 individuals for this cohort.

```bash
populate synthesize-ipf \
  --seed-csv seed_old_rural.csv \
  --constraint-csv constraints_rural_edu_income.csv \
  --constraint-keys "Education_Base,Income_Bracket" \
  --constraint-values "TargetCount" \
  -o synth_old_rural.csv \
  -n 3000 \
  --max-iterations 150 \
  --tolerance 1e-4
```
This creates `synth_old_rural.csv`, with `Education_Base` distribution reflecting rural constraints.

---

## Step 5: Combine Synthesized Cohorts

Finally, merge the two synthesized cohort datasets into a single file.

```bash
populate combine-datasets \
  --input-file synth_young_urban.csv \
  --input-file synth_old_rural.csv \
  -o final_synthetic_population.csv \
  --add-source-column "CohortSource"
```
This produces `final_synthetic_population.csv` containing 8,000 individuals (5000 from Young/Urban, 3000 from Old/Rural). The new column named `CohortSource` will contain `0` for rows originating from `synth_young_urban.csv` (the first input file) and `1` for rows from `synth_old_rural.csv` (the second input file). These numerical identifiers can be mapped to more descriptive labels (e.g., "YoungUrban", "OldRural") using other data manipulation tools if desired.

---

## Conclusion

This workflow demonstrates how to:
*   Prepare distinct seed datasets for different cohorts using filtering.
*   Apply cohort-specific constraints during IPF synthesis.
*   Combine the results into a comprehensive synthetic population.

By adapting the filtering criteria, constraint tables, and IPF parameters, you can model various complex population structures and simulate different scenarios for your research or microsimulation needs.
Remember to manage temporary files and adjust paths and parameters according to your specific project setup.
