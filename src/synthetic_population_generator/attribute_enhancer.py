import pandas as pd
import yaml
import logging
from sdv.metadata import SingleTableMetadata

from .population_generator import PopulationSynthesizer

logger = logging.getLogger(__name__)

class AttributeEnhancerError(Exception):
    """Custom exception for AttributeEnhancer errors."""
    pass

class AttributeEnhancer:
    """
    Enhances an existing population dataset by synthesizing additional attributes or
    re-synthesizing existing ones using SDV models.
    """
    def __init__(self, base_pop_df: pd.DataFrame, config_path: str):
        """
        Initialize the AttributeEnhancer with a base population DataFrame and a YAML configuration file.
        
        Validates the input DataFrame and loads the enhancement configuration, raising an AttributeEnhancerError if the inputs are invalid or the configuration cannot be loaded or parsed.
        """
        if not isinstance(base_pop_df, pd.DataFrame) or base_pop_df.empty:
            raise AttributeEnhancerError("Input base_pop_df must be a non-empty Pandas DataFrame.")

        self.base_pop_df = base_pop_df.copy() # Work on a copy
        self.num_base_rows = len(self.base_pop_df)

        try:
            with open(config_path, 'r') as f:
                self.config = yaml.safe_load(f)
            if not self.config:
                raise AttributeEnhancerError(f"Configuration file '{config_path}' is empty or not valid YAML.")
            logger.info(f"Successfully loaded enhancement configuration from '{config_path}'.")
        except FileNotFoundError:
            logger.error(f"Enhancement configuration file not found: {config_path}")
            raise AttributeEnhancerError(f"Configuration file '{config_path}' not found.")
        except yaml.YAMLError as e:
            logger.error(f"Error parsing YAML configuration file '{config_path}': {e}", exc_info=True)
            raise AttributeEnhancerError(f"Error parsing YAML from '{config_path}': {e}")

        self._validate_config()

    def _validate_config(self):
        """
        Validate the enhancement configuration for required structure and consistency.
        
        Raises:
            AttributeEnhancerError: If required keys are missing, lists are empty or incorrectly typed, synthesized column definitions are invalid, model settings are incomplete, or specified fitting columns do not exist in the base DataFrame.
        """
        required_keys = ['base_columns_for_fitting', 'columns_to_synthesize', 'sdv_model_settings']
        for key in required_keys:
            if key not in self.config:
                raise AttributeEnhancerError(f"Missing required key '{key}' in enhancement configuration.")

        if not isinstance(self.config['base_columns_for_fitting'], list) or \
           not self.config['base_columns_for_fitting']:
            raise AttributeEnhancerError("'base_columns_for_fitting' must be a non-empty list.")

        if not isinstance(self.config['columns_to_synthesize'], list) or \
           not self.config['columns_to_synthesize']:
            raise AttributeEnhancerError("'columns_to_synthesize' must be a non-empty list.")

        for col_def in self.config['columns_to_synthesize']:
            if not isinstance(col_def, dict) or 'name' not in col_def or 'sdtype' not in col_def:
                raise AttributeEnhancerError(
                    "Each item in 'columns_to_synthesize' must be a dictionary with 'name' and 'sdtype'."
                )

        model_settings = self.config['sdv_model_settings']
        if not isinstance(model_settings, dict) or 'model_name' not in model_settings:
            raise AttributeEnhancerError("'sdv_model_settings' must be a dictionary with 'model_name'.")

        # Check if base_columns_for_fitting exist in base_pop_df
        for col_name in self.config['base_columns_for_fitting']:
            if col_name not in self.base_pop_df.columns:
                raise AttributeEnhancerError(
                    f"Column '{col_name}' listed in 'base_columns_for_fitting' not found in input population DataFrame."
                )
        logger.debug("Enhancement configuration validated successfully.")

    def _construct_sdv_metadata(self) -> dict:
        """
        Builds an SDV metadata dictionary for the columns specified in the configuration, combining auto-detected metadata for fitting columns with explicit metadata for synthesized columns.
        
        Returns:
            dict: The constructed SDV metadata dictionary for use in model fitting and synthesis.
        """
        metadata_dict = {'columns': {}}

        # Metadata for columns used for fitting (auto-detect from base_pop_df if not also in columns_to_synthesize)
        temp_fit_df = self.base_pop_df[self.config['base_columns_for_fitting']]
        temp_sdv_metadata = SingleTableMetadata()
        temp_sdv_metadata.detect_from_dataframe(data=temp_fit_df)
        detected_fit_metadata = temp_sdv_metadata.to_dict()['columns']

        for col_name in self.config['base_columns_for_fitting']:
            if col_name in detected_fit_metadata:
                 metadata_dict['columns'][col_name] = detected_fit_metadata[col_name]
            else: # Should not happen if column exists in df
                logger.warning(f"Could not auto-detect metadata for fitting column '{col_name}'. It might be problematic for SDV.")


        # Explicit metadata for columns to be synthesized (overrides auto-detected if names clash)
        for col_def in self.config['columns_to_synthesize']:
            col_name = col_def['name']
            col_meta = {'sdtype': col_def['sdtype']}
            if 'parameters' in col_def and isinstance(col_def['parameters'], dict):
                # Example: map 'subtype' to 'computer_representation', 'min'/'max' could be transformer hints
                if 'subtype' in col_def['parameters']:
                    col_meta['computer_representation'] = col_def['parameters']['subtype']
                if 'format' in col_def['parameters'] and col_def['sdtype'] == 'datetime':
                    col_meta['datetime_format'] = col_def['parameters']['format']
                # Note: SDV's direct handling of min/max via metadata for generation varies by model.
                # Constraints are often applied via 'Constraint' objects or model-specific params.
                # For now, these 'parameters' are mostly for sdtype/subtype hints.
            metadata_dict['columns'][col_name] = col_meta

        # TODO: Consider primary key handling if it's relevant for the models or synthesis process.
        # if self.config.get('primary_key'):
        #     metadata_dict['primary_key'] = self.config['primary_key']

        logger.info(f"Constructed SDV metadata for {len(metadata_dict['columns'])} columns.")
        logger.debug(f"Constructed metadata: {metadata_dict}")
        return metadata_dict

    def enhance(self) -> pd.DataFrame:
        """
        Enhances the base population DataFrame by synthesizing and integrating additional or updated attributes using an SDV model.
        
        The method fits an SDV model on specified base columns, samples synthetic data for the configured attributes, and merges the synthesized columns into a copy of the original DataFrame. Existing columns may be overwritten, and new columns may be added as defined in the configuration.
        
        Returns:
            pd.DataFrame: The enhanced DataFrame containing synthesized attributes.
        
        Raises:
            AttributeEnhancerError: If SDV model fitting or sampling fails.
        """
        logger.info(f"Starting attribute enhancement for {self.num_base_rows} records.")

        # 1. Prepare data for SDV fitting
        base_cols_for_fitting = self.config['base_columns_for_fitting']
        fit_df = self.base_pop_df[base_cols_for_fitting].copy()
        logger.info(f"Fitting SDV model on {len(base_cols_for_fitting)} columns: {', '.join(base_cols_for_fitting)}")

        # 2. Construct metadata for SDV
        sdv_metadata_dict = self._construct_sdv_metadata()

        # 3. Initialize and Fit SDV Model
        model_settings = self.config['sdv_model_settings']
        model_name = model_settings['model_name']
        model_kwargs = model_settings.get('model_kwargs', {})

        try:
            synthesizer = PopulationSynthesizer(
                metadata_dict=sdv_metadata_dict,
                model_name=model_name,
                model_kwargs=model_kwargs
            )
            logger.info(f"Fitting {model_name} model...")
            synthesizer.fit(fit_df)
            logger.info(f"{model_name} model fitting complete.")
        except Exception as e:
            logger.error(f"Error during SDV model fitting: {e}", exc_info=True)
            raise AttributeEnhancerError(f"SDV model fitting failed: {e}") from e

        # 4. Sample New Attributes
        try:
            logger.info(f"Sampling {self.num_base_rows} records from the fitted SDV model...")
            # The sampled_df will contain all columns known to the metadata passed to PopulationSynthesizer
            sampled_df = synthesizer.sample(num_rows=self.num_base_rows)
            logger.info(f"Successfully sampled {len(sampled_df)} records from SDV model.")
        except Exception as e:
            logger.error(f"Error during SDV model sampling: {e}", exc_info=True)
            raise AttributeEnhancerError(f"SDV model sampling failed: {e}") from e

        # 5. Combine Synthesized Attributes with Base Population
        enhanced_df = self.base_pop_df.copy()
        num_cols_added = 0
        num_cols_overwritten = 0

        for col_def in self.config['columns_to_synthesize']:
            target_col_name = col_def['name']
            if target_col_name in sampled_df.columns:
                if target_col_name in enhanced_df.columns:
                    logger.debug(f"Overwriting existing column '{target_col_name}' with synthesized values.")
                    num_cols_overwritten += 1
                else:
                    logger.debug(f"Adding new synthesized column '{target_col_name}'.")
                    num_cols_added += 1
                # Ensure indices align for direct assignment if base_pop_df had a non-standard index.
                # If base_pop_df has default 0..N-1 index, this direct assignment is fine.
                enhanced_df[target_col_name] = sampled_df[target_col_name].values
            else:
                logger.warning(
                    f"Column '{target_col_name}' specified in 'columns_to_synthesize' "
                    f"was not found in the SDV sample output. It will be skipped. "
                    f"Ensure it's part of 'base_columns_for_fitting' or SDV model can generate it."
                )

        logger.info(f"Attribute enhancement complete. Added {num_cols_added} new columns. Overwrote {num_cols_overwritten} columns.")
        return enhanced_df

# Example Usage (for testing purposes, can be removed or put under if __name__ == "__main__":)
# if __name__ == '__main__':
#     # Create a dummy base population
#     data = {
#         'id': range(100),
#         'age_group': np.random.choice(['18-35', '36-55', '56+'], 100),
#         'sex': np.random.choice(['Male', 'Female'], 100),
#         'region': np.random.choice(['Urban', 'Rural'], 100),
#         'education_level': np.random.choice(['HighSchool', 'Bachelors'], 100) # To be overwritten
#     }
#     base_df = pd.DataFrame(data)

#     # Create a dummy config file
#     dummy_config_content = {
#         'base_columns_for_fitting': ['age_group', 'sex', 'region', 'education_level'],
#         'columns_to_synthesize': [
#             {'name': 'education_level', 'sdtype': 'categorical'}, # Overwrite
#             {'name': 'annual_income', 'sdtype': 'numerical', 'parameters': {'subtype': 'integer', 'min': 10000}}
#         ],
#         'sdv_model_settings': {
#             'model_name': 'GaussianCopula', # FAST_ML might be quicker for example
#             'model_kwargs': {'enforce_min_max_values': True}
#         }
#     }
#     config_file_path = 'temp_sdv_enhance_config.yaml'
#     with open(config_file_path, 'w') as f:
#         yaml.dump(dummy_config_content, f)

#     try:
#         # Setup logging for the example
#         from .utils import setup_logging
#         setup_logging("DEBUG")

#         enhancer = AttributeEnhancer(base_pop_df=base_df, config_path=config_file_path)
#         enhanced_population_df = enhancer.enhance()
#         logger.info("Enhanced population head:")
#         print(enhanced_population_df.head())
#         logger.info(f"Original columns: {base_df.columns.tolist()}")
#         logger.info(f"Enhanced columns: {enhanced_population_df.columns.tolist()}")
#         logger.info(f"Info for annual_income: \n{enhanced_population_df['annual_income'].describe()}")
#         logger.info(f"Value counts for education_level: \n{enhanced_population_df['education_level'].value_counts(dropna=False)}")

#     except AttributeEnhancerError as e:
#         logger.error(f"AttributeEnhancerError: {e}")
#     except Exception as e:
#         logger.error(f"An unexpected error occurred in example: {e}", exc_info=True)
#     finally:
#         import os
#         if os.path.exists(config_file_path):
#             os.remove(config_file_path)

```
