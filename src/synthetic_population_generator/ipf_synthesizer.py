import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)

class IPFSynthesizer:
    def __init__(self,
                 seed_df: pd.DataFrame,
                 constraint_dfs: list[pd.DataFrame],
                 constraint_keys: list[list[str]],
                 constraint_value_cols: list[str],
                 max_iterations: int = None, # Default will be handled from const or config
                 tolerance: float = None,    # Default will be handled from const or config
                 total_population_target: float = None,
                 config: dict = None):
        """
                 Initialize the IPFSynthesizer with seed microdata, marginal constraints, and IPF parameters.
                 
                 Validates and stores the seed DataFrame, constraint DataFrames, constraint keys, and value columns. Determines IPF parameters (`max_iterations`, `tolerance`) from direct arguments, configuration, or defaults. Initializes uniform weights for the seed data and sets the total population target, resolving from direct argument, configuration, or the sum of the first constraint's value column if available. Prepares the synthesizer for fitting and sampling synthetic populations.
                 
                 Raises:
                     ValueError: If input DataFrames are empty, types are incorrect, or required columns are missing.
                 """
        # --- Input Validations ---
        if not isinstance(seed_df, pd.DataFrame) or seed_df.empty:
            raise ValueError("seed_df must be a non-empty Pandas DataFrame.")
        if not (isinstance(constraint_dfs, list) and all(isinstance(df, pd.DataFrame) for df in constraint_dfs)):
            raise ValueError("constraint_dfs must be a list of Pandas DataFrames.")
        if not (isinstance(constraint_keys, list) and all(isinstance(cl, list) for cl in constraint_keys)):
            raise ValueError("constraint_keys must be a list of lists of strings.")
        if not (isinstance(constraint_value_cols, list) and all(isinstance(s, str) for s in constraint_value_cols)):
            raise ValueError("constraint_value_cols must be a list of strings.")
        if len(constraint_dfs) != len(constraint_keys) != len(constraint_value_cols):
            raise ValueError("Lengths of constraint_dfs, constraint_keys, and constraint_value_cols must match.")

        for i, c_df in enumerate(constraint_dfs):
            if c_df.empty:
                raise ValueError(f"Constraint DataFrame at index {i} is empty.")
            keys = constraint_keys[i]
            val_col = constraint_value_cols[i]
            for key_col in keys:
                if key_col not in seed_df.columns:
                    raise ValueError(f"Constraint key column '{key_col}' (for constraint {i}) not found in seed_df columns.")
                if key_col not in c_df.columns:
                     raise ValueError(f"Constraint key column '{key_col}' (for constraint {i}) not found in constraint_df {i} columns.")
            if val_col not in c_df.columns:
                raise ValueError(f"Constraint value column '{val_col}' not found in constraint_df {i} columns.")

        self.seed_df = seed_df.copy() # Work with a copy
        self.constraint_dfs = [df.copy() for df in constraint_dfs]
        self.constraint_keys = constraint_keys
        self.constraint_value_cols = constraint_value_cols

        # Resolve IPF parameters: direct arg > config > class default
        ipf_config = config.get('ipf_synthesizer', {}) if config else {}

        DEFAULT_MAX_ITERATIONS = 100
        DEFAULT_TOLERANCE = 1e-4

        self.max_iterations = max_iterations
        if self.max_iterations is None:
            self.max_iterations = ipf_config.get('max_iterations', DEFAULT_MAX_ITERATIONS)
            logger.info(f"Using max_iterations from {'config' if 'max_iterations' in ipf_config else 'default'}: {self.max_iterations}")
        else:
            logger.info(f"Using max_iterations from direct argument: {self.max_iterations}")

        self.tolerance = tolerance
        if self.tolerance is None:
            self.tolerance = ipf_config.get('tolerance', DEFAULT_TOLERANCE)
            logger.info(f"Using tolerance from {'config' if 'tolerance' in ipf_config else 'default'}: {self.tolerance}")
        else:
            logger.info(f"Using tolerance from direct argument: {self.tolerance}")

        # Initialize weights
        self.weights = pd.Series(np.ones(len(self.seed_df)), index=self.seed_df.index, name='ipf_weight')

        # Resolve total_population_target: direct arg > config > default (sum of first constraint)
        # total_population_target is the direct argument from __init__
        if total_population_target is not None:
            self.total_population_target = total_population_target
            logger.info(f"Using total_population_target from direct argument: {self.total_population_target}")
        else:
            config_total_pop = ipf_config.get('total_population_target', None)
            if config_total_pop is not None:
                self.total_population_target = config_total_pop
                logger.info(f"Using total_population_target from config: {self.total_population_target}")
            elif self.constraint_dfs: # If still None and constraints exist, use default
                self.total_population_target = self.constraint_dfs[0][self.constraint_value_cols[0]].sum()
                logger.info(f"Total population target not specified directly or in config, defaulting to sum of first constraint: {self.total_population_target}")
            else: # No direct arg, no config, no constraints to derive default
                 self.total_population_target = None # Explicitly set to None
                 logger.info("Total population target not specified and no constraints to derive a default. It will remain None.")

        self.converged_ = False
        self.iterations_done_ = 0

        logger.info(f"IPFSynthesizer initialized. Seed data: {len(self.seed_df)} records. Constraints: {len(self.constraint_dfs)} tables.")

    def fit(self):
        """
        Adjusts the weights on the seed microdata using Iterative Proportional Fitting (IPF) to match the specified marginal constraints.
        
        The method updates `self.weights` in place by iteratively scaling weights so that the weighted marginals of the seed data align with the target values in the constraint DataFrames. Convergence is determined by the maximum absolute difference between weighted marginals and targets across all constraints falling below the specified tolerance, or by reaching the maximum number of iterations. If a total population target is set, weights are rescaled to match it after each iteration.
        
        Logs warnings if categories in the constraints are not represented in the seed data or if all weights become zero. Marks the instance as converged if the tolerance criterion is met.
        """
        logger.info("Starting IPF fit process...")
        if self.seed_df.empty or not self.constraint_dfs:
            logger.warning("Seed data or constraints are empty. IPF cannot run.")
            return

        for iteration in range(self.max_iterations):
            self.iterations_done_ = iteration + 1
            max_diff_all_constraints = 0.0

            original_weights_sum = self.weights.sum() # For overall scaling later if not using total_pop_target

            for i, (constraint_df, keys, value_col) in enumerate(zip(self.constraint_dfs, self.constraint_keys, self.constraint_value_cols)):
                logger.debug(f"Iteration {self.iterations_done_}, Constraint {i+1}/{len(self.constraint_dfs)} (Keys: {keys}, Value: {value_col})")

                # 1. Calculate current weighted marginals from seed_df
                # Add current weights as a temporary column for groupby sum
                self.seed_df['_current_weight_for_fit_'] = self.weights
                current_marginals = self.seed_df.groupby(keys)['_current_weight_for_fit_'].sum().reset_index()
                current_marginals = current_marginals.rename(columns={'_current_weight_for_fit_': '_current_sum_'})
                self.seed_df.drop(columns=['_current_weight_for_fit_'], inplace=True)

                # 2. Align current marginals with target marginals (constraint_df)
                #    Target marginals are in constraint_df, with value_col being the target counts
                target_marginals_df = constraint_df[keys + [value_col]].copy()
                target_marginals_df = target_marginals_df.rename(columns={value_col: '_target_sum_'})

                # Merge to align and get scaling factors
                # Using an outer merge to capture all categories from both current and target
                merged_df = pd.merge(current_marginals, target_marginals_df, on=keys, how='outer')

                # Handle zero/NaNs for scaling factors
                # If current_sum is 0 (or NaN from merge) and target_sum > 0: seed doesn't cover this category. Cannot scale. Log warning.
                missing_in_seed = merged_df[merged_df['_current_sum_'].fillna(0) == 0 & (merged_df['_target_sum_'].fillna(0) > 0)]
                if not missing_in_seed.empty:
                    logger.warning(f"Constraint {i+1}: Categories present in target constraints but not in (weighted) seed data or have zero sum: \n{missing_in_seed[keys].to_string(index=False)}")

                # If target_sum is 0 (or NaN) and current_sum > 0: weights for these seed records should become 0.
                # If current_sum is 0 (or NaN) and target_sum is 0 (or NaN): scaling factor is 1 (no change).
                # If current_sum > 0 and target_sum > 0: standard scaling.

                merged_df['_scaling_factor_'] = merged_df['_target_sum_'].fillna(0) / merged_df['_current_sum_'].replace(0, np.nan) # Avoid true div by zero, handle NaNs next

                # Where current_sum was 0 (now NaN from replace(0,np.nan)):
                #  - If target_sum was also 0 or NaN, factor should be 1 (no change to zero weight).
                #  - If target_sum > 0, this is the missing_in_seed case (factor remains NaN, weights effectively unchanged for non-existent seed records).
                merged_df['_scaling_factor_'].fillna(1, inplace=True) # Default to 1 for NaNs (e.g. 0/0 or target_missing/current_exists)

                # Ensure that if target is 0, factor is 0 (unless current is also 0, then factor 1 is fine)
                merged_df.loc[merged_df['_target_sum_'].fillna(0) == 0, '_scaling_factor_'] = 0
                # But if both target and current are zero (or current is zero for a category not in target), factor should be 1
                merged_df.loc[(merged_df['_target_sum_'].fillna(0) == 0) & (merged_df['_current_sum_'].fillna(0) == 0), '_scaling_factor_'] = 1


                # 3. Update weights in self.seed_df by mapping scaling factors
                # Create a multi-index from seed_df's key columns to map scaling factors
                if not merged_df.empty and keys: # Check if keys exist
                    merged_df.set_index(keys, inplace=True)

                    # Get current weights, apply scaling, then update self.weights
                    temp_weights = self.weights.copy()

                    # This is a common way to apply grouped scaling factors:
                    # Iterate over each group in the seed data defined by the constraint keys
                    for group_vals, group_indices in self.seed_df.groupby(keys).groups.items():
                        # Ensure group_vals is a tuple for multi-index lookup, even if only one key
                        key_for_lookup = group_vals if isinstance(group_vals, tuple) else (group_vals,)
                        if key_for_lookup in merged_df.index:
                            scale_factor_for_group = merged_df.loc[key_for_lookup, '_scaling_factor_']
                            temp_weights.loc[group_indices] *= scale_factor_for_group
                        else:
                            # This group in seed is not in constraints (or current_marginals was 0 and target was 0/NaN)
                            # If not in constraints, implies target is 0 for this group.
                            # Current logic of merged_df.loc[...'_target_sum_']==0, factor=0 should handle this implicitly
                            # if the merge included it. If it was an outer merge and target was NaN, factor became 1.
                            # This might need refinement if we want to zero out weights for seed groups not in target.
                            # For now, if a seed group isn't in the merged_df (e.g. not in target constraint), its factor is 1.
                            pass
                    self.weights = temp_weights


                # Calculate difference for convergence check for this constraint
                # This needs to be done *after* weights are updated for this constraint.
                self.seed_df['_current_weight_for_check_'] = self.weights
                final_marginals_this_constraint = self.seed_df.groupby(keys)['_current_weight_for_check_'].sum().reset_index()
                self.seed_df.drop(columns=['_current_weight_for_check_'], inplace=True)

                compare_df = pd.merge(final_marginals_this_constraint, target_marginals_df, on=keys, how='outer').fillna(0)
                diff = abs(compare_df['_current_weight_for_check_'] - compare_df['_target_sum_']).sum()
                max_diff_all_constraints = max(max_diff_all_constraints, diff)
                logger.debug(f"Constraint {i+1} SumAbsDiff: {diff:.6f}")

            # Overall scaling of weights (optional, but helps maintain total population size)
            if self.total_population_target is not None and self.weights.sum() > 0: # Avoid division by zero
                scale_to_total = self.total_population_target / self.weights.sum()
                self.weights *= scale_to_total
                logger.debug(f"Iteration {self.iterations_done_}: Weights scaled to sum to {self.total_population_target:.2f}")
            elif self.weights.sum() == 0 and original_weights_sum > 0 : # All weights became zero
                 logger.warning(f"Iteration {self.iterations_done_}: All weights became zero. This might indicate issues with constraints (e.g., all targets are zero).")


            logger.info(f"Iteration {self.iterations_done_} complete. Max SumAbsDiff across constraints: {max_diff_all_constraints:.6f}")
            if max_diff_all_constraints < self.tolerance:
                self.converged_ = True
                logger.info(f"IPF converged after {self.iterations_done_} iterations.")
                break

        if not self.converged_:
            logger.warning(f"IPF did not converge after {self.max_iterations} iterations. "
                           f"Final Max SumAbsDiff: {max_diff_all_constraints:.6f}")

    def sample(self, num_rows: int) -> pd.DataFrame:
        """
        Generate a synthetic sample from the seed data using the fitted IPF weights.
        
        Parameters:
            num_rows (int): Number of synthetic records to generate.
        
        Returns:
            pd.DataFrame: DataFrame containing the sampled synthetic population.
        
        Raises:
            RuntimeError: If the IPF model has not been fitted with `fit()`.
        """
        if self.weights is None or self.weights.empty or self.iterations_done_ == 0:
            raise RuntimeError("IPF model has not been fitted yet. Call fit() first.")
        if self.weights.sum() == 0:
            logger.warning("Total sum of weights is zero. Cannot sample. Returning empty DataFrame.")
            return pd.DataFrame(columns=self.seed_df.columns)

        logger.info(f"Sampling {num_rows} records using IPF weights...")
        # Normalize weights to ensure they sum to 1 for probabilities if not already
        sampling_weights = self.weights / self.weights.sum()

        synthetic_df = self.seed_df.sample(n=num_rows, weights=sampling_weights, replace=True, random_state=None) # Add random_state for reproducibility if needed
        logger.info(f"Successfully sampled {len(synthetic_df)} records.")
        return synthetic_df.reset_index(drop=True)

```
