import pandas as pd
import numpy as np
import logging
from sdv.metadata import SingleTableMetadata
from uuid import uuid4

logger = logging.getLogger(__name__)

class SeedGenerator:
    def __init__(self, raw_yaml_config: dict):
        """
        Initialize the SeedGenerator with a raw YAML configuration dictionary.
        
        Validates the presence and structure of the configuration, extracts dataset metadata, and transforms the YAML column definitions into an internal format for seed data generation. Raises a TypeError if the input is not a dictionary and a ValueError if the required 'columns' list is missing or invalid.
        """
        if not isinstance(raw_yaml_config, dict):
            raise TypeError("raw_yaml_config must be a dictionary.")
        if 'columns' not in raw_yaml_config or not isinstance(raw_yaml_config['columns'], list):
            raise ValueError("raw_yaml_config must contain a 'columns' list.")

        self.default_num_rows = raw_yaml_config.get('num_rows', 100)  # Default to 100 if not in YAML
        if not (isinstance(self.default_num_rows, int) and self.default_num_rows > 0):
            logger.warning(f"Invalid 'num_rows' in YAML ({self.default_num_rows}), defaulting to 100.")
            self.default_num_rows = 100

        self.dataset_name = raw_yaml_config.get('dataset_name', 'synthetic_seed')
        self.description = raw_yaml_config.get('description', 'No description provided.')

        self.processed_columns_config = self._transform_yaml_columns_config(raw_yaml_config['columns'])
        logger.info(f"SeedGenerator initialized for dataset '{self.dataset_name}'. Default num_rows from config: {self.default_num_rows}.")
        logger.debug(f"Dataset description: {self.description}")


    def _transform_yaml_columns_config(self, yaml_columns_list: list) -> list:
        """
        Convert a YAML-style columns configuration list into the internal format required for seed data generation.
        
        Each column dictionary is processed according to its semantic data type (`sdtype`), extracting and mapping relevant parameters such as distributions, constraints, ID details, categories, and datetime formats. Columns missing a name or `sdtype` are skipped with a warning. The resulting list is suitable for use by the data generation and metadata construction methods.
         
        Parameters:
            yaml_columns_list (list): List of column configuration dictionaries from the YAML input.
        
        Returns:
            list: List of processed column configuration dictionaries in the internal format.
        """
        processed_columns = []
        for col_yaml in yaml_columns_list:
            name = col_yaml.get('name')
            sdtype = col_yaml.get('sdtype')
            # YAML parameters are nested under 'parameters' key
            params_yaml = col_yaml.get('parameters', {})

            if not name or not sdtype:
                logger.warning(f"Skipping column due to missing name/sdtype: {col_yaml}")
                continue

            # This will be the configuration dictionary for a single column for generate_seed_data
            col_config_internal = {'name': name, 'sdtype': sdtype}

            if sdtype == 'id':
                col_config_internal['id_details'] = {
                    'type': params_yaml.get('id_type', 'integer_sequential'),
                    'start_value': params_yaml.get('start_value', 1)
                }
            elif sdtype == 'numerical':
                # Infer distribution type if not explicitly given but min/max are
                dist_type = params_yaml.get('distribution', 'uniform' if ('min' in params_yaml and 'max' in params_yaml) else 'gaussian')

                dist_params_internal = {'type': dist_type}
                if 'min' in params_yaml: dist_params_internal['low'] = params_yaml['min'] # numpy uniform uses low/high
                if 'max' in params_yaml: dist_params_internal['high'] = params_yaml['max']
                if 'mean' in params_yaml: dist_params_internal['mean'] = params_yaml['mean']
                if 'std' in params_yaml: dist_params_internal['std'] = params_yaml['std']
                # TODO: Could add support for other distributions if params_yaml specifies them explicitly

                col_config_internal['distribution'] = dist_params_internal
                # Constraints are used for clamping after generation if needed, or can guide generation
                col_config_internal['constraints'] = {'min': params_yaml.get('min'), 'max': params_yaml.get('max')}
                col_config_internal['computer_representation'] = params_yaml.get('subtype', 'Float') # 'integer' or 'float'

            elif sdtype == 'categorical':
                cat_dist_type = 'categorical_uniform'
                if 'probabilities' in params_yaml and params_yaml.get('probabilities'):
                    cat_dist_type = 'categorical_probabilities'

                col_config_internal['distribution'] = {
                    'type': cat_dist_type,
                    'categories': params_yaml.get('categories', []),
                    'probabilities': params_yaml.get('probabilities') # Pass along, generate_seed_data will validate
                }
            elif sdtype == 'datetime':
                col_config_internal['datetime_details'] = {'format': params_yaml.get('format')} # For SDV metadata
                col_config_internal['distribution'] = {
                    # Default to uniform if not specified
                    'type': params_yaml.get('distribution', 'uniform_datetime'),
                    'start_date': params_yaml.get('start'), # Map 'start' from YAML to 'start_date'
                    'end_date': params_yaml.get('end')      # Map 'end' from YAML to 'end_date'
                }
            else:
                logger.warning(f"SDType '{sdtype}' for column '{name}' has no specific parameter transformation. Will be handled by default in generation.")
                # Allow it to pass through, generation logic will handle unknown sdtypes

            processed_columns.append(col_config_internal)
        return processed_columns

    def _generate_sdv_metadata(self) -> SingleTableMetadata:
        """
        Create and return an SDV SingleTableMetadata object based on the processed column configuration.
        
        Each column is added with its name, semantic data type, PII flag, computer representation, and datetime format if applicable.
        Returns:
            SingleTableMetadata: The generated metadata object describing the synthetic table schema.
        """
        metadata = SingleTableMetadata()
        logger.debug("Generating SDV metadata from processed parameters...")
        # Uses self.processed_columns_config which is already transformed
        for col_config in self.processed_columns_config:
            name = col_config.get('name')
            sdtype = col_config.get('sdtype')
            # No 'parameters' sub-dict here, structure is already flat for these keys

            pii = (sdtype == 'id')
            computer_representation = col_config.get('computer_representation')
            # Datetime format is now directly in datetime_details after transformation
            datetime_format = col_config.get('datetime_details', {}).get('format') if sdtype == 'datetime' else None

            metadata.add_column(
                column_name=name,
                sdtype=sdtype,
                PII=pii,
                computer_representation=computer_representation,
                datetime_format=datetime_format
            )
            logger.debug(f"Added column to SDV metadata: {name} (sdtype: {sdtype})")

        # TODO: Add primary key detection/setting if specified in raw_yaml_config or processed_config
        # Example: if 'primary_key' in self.raw_yaml_config: metadata.set_primary_key(...)
        return metadata

    def generate_seed_data(self, num_rows: int) -> pd.DataFrame:
        """
        Generate a synthetic dataset as a pandas DataFrame based on the processed column configuration.
        
        Each column is generated independently according to its specified type and distribution, supporting sequential or UUID IDs, various numerical distributions, categorical sampling (uniform or probability-weighted), and uniformly distributed datetimes.
        
        Parameters:
            num_rows (int): The number of rows to generate; must be a positive integer.
        
        Returns:
            pd.DataFrame: A DataFrame containing the generated synthetic seed data.
        
        Raises:
            ValueError: If num_rows is not positive, or if a column configuration or distribution type is invalid or unsupported.
        """
        if not isinstance(num_rows, int) or num_rows <= 0:
            raise ValueError("Number of rows to generate must be a positive integer.")

        logger.info(f"Generating {num_rows} rows of seed data for dataset '{self.dataset_name}'...")
        generated_columns = {}

        # Iterates over the already transformed column configurations
        for col_config in self.processed_columns_config:
            name = col_config.get('name')
            sdtype = col_config.get('sdtype')
            # These are now directly available from col_config after transformation
            dist_config = col_config.get('distribution', {})
            dist_type = dist_config.get('type')
            constraints = col_config.get('constraints', {})
            id_details = col_config.get('id_details', {})
            dt_details = col_config.get('datetime_details', {}) # Transformed from YAML parameters.format
            col_data = None

            logger.debug(f"Generating column '{name}' (type: {sdtype}, internal dist_config: {dist_config})")

            if sdtype == 'id':
                id_type_val = id_details.get('type', 'integer_sequential')
                start_value = id_details.get('start_value', 1)
                if id_type_val == 'integer_sequential':
                    col_data = np.arange(start_value, start_value + num_rows)
                elif id_type_val == 'uuid':
                    col_data = [str(uuid4()) for _ in range(num_rows)]
                else:
                    raise ValueError(f"Unsupported id_type '{id_type_val}' for column '{name}'.")

            elif sdtype == 'numerical':
                if dist_type == 'gaussian':
                    mean = dist_config.get('mean', 0)
                    std = dist_config.get('std', 1)
                    col_data = np.random.normal(mean, std, num_rows)
                elif dist_type == 'uniform':
                    low = dist_config.get('low', 0) # Expects 'low' and 'high' after transformation
                    high = dist_config.get('high', 1)
                    col_data = np.random.uniform(low, high, num_rows)
                elif dist_type == 'lognormal':
                    log_mean = dist_config.get('mean', 0)
                    log_std = dist_config.get('std', 1)
                    col_data = np.random.lognormal(log_mean, log_std, num_rows)
                else:
                    # Fallback for numerical if dist_type is unknown but min/max might be in constraints
                    min_val = constraints.get('min')
                    max_val = constraints.get('max')
                    if min_val is not None and max_val is not None:
                        logger.warning(f"Unsupported numerical distribution type '{dist_type}' for column '{name}'. Defaulting to uniform between min/max constraints if available.")
                        col_data = np.random.uniform(min_val, max_val, num_rows)
                    else:
                        raise ValueError(f"Unsupported numerical distribution type '{dist_type}' for column '{name}' and no min/max constraints for fallback.")


                # Apply min/max constraints (clamping)
                if constraints.get('min') is not None:
                    col_data = np.maximum(col_data, constraints['min'])
                if constraints.get('max') is not None:
                    col_data = np.minimum(col_data, constraints['max'])

                rep = col_config.get('computer_representation', 'Float')
                if rep.lower() == 'integer' or rep.lower() == 'int64': # Match YAML 'integer'
                    col_data = np.round(col_data).astype(np.int64)
                elif rep.lower() == 'float': # Match YAML 'float'
                     col_data = col_data.astype(np.float64)


            elif sdtype == 'categorical':
                categories = dist_config.get('categories')
                if not categories or not isinstance(categories, list):
                    raise ValueError(f"Missing or invalid 'categories' list for categorical column '{name}'.")

                if dist_type == 'categorical_probabilities':
                    probabilities = dist_config.get('probabilities')
                    if not probabilities or not isinstance(probabilities, list) or len(probabilities) != len(categories):
                        raise ValueError(f"Invalid 'probabilities' for column '{name}'. Must match categories length.")
                    if not np.isclose(sum(probabilities), 1.0):
                         raise ValueError(f"Probabilities for column '{name}' do not sum to 1.")
                    col_data = np.random.choice(categories, num_rows, p=probabilities)
                elif dist_type == 'categorical_uniform':
                    col_data = np.random.choice(categories, num_rows)
                else:
                    raise ValueError(f"Unsupported categorical distribution type '{dist_type}' for column '{name}'.")

            elif sdtype == 'datetime':
                # dt_format from dt_details is for metadata, generation uses start/end_date
                if dist_type == 'uniform_datetime':
                    # These come from the transformed config: distribution.start_date and distribution.end_date
                    start_date_str = dist_config.get('start_date')
                    end_date_str = dist_config.get('end_date')
                    if not start_date_str or not end_date_str:
                        raise ValueError(f"Missing 'start_date' or 'end_date' for uniform_datetime column '{name}'.")
                    try:
                        start_date = pd.to_datetime(start_date_str)
                        end_date = pd.to_datetime(end_date_str)
                    except Exception as e:
                        raise ValueError(f"Invalid date format for start/end_date in column '{name}': {e}")

                    if start_date >= end_date:
                        raise ValueError(f"start_date must be before end_date for column '{name}'.")

                    time_diff_ns = (end_date - start_date).value # Get nanoseconds
                    random_ns_offsets = np.random.uniform(0, time_diff_ns, num_rows)
                    col_data = start_date + pd.to_timedelta(random_ns_offsets, unit='ns')
                else:
                    raise ValueError(f"Unsupported datetime distribution type '{dist_type}' for column '{name}'.")
            else:
                logger.warning(f"SDType '{sdtype}' for column '{name}' not directly supported for data generation. Column will be filled with NaNs.")
                col_data = pd.Series([np.nan] * num_rows) # Use pd.Series to handle NaNs correctly

            generated_columns[name] = col_data

        df = pd.DataFrame(generated_columns)
        logger.info(f"Seed data generation complete for dataset '{self.dataset_name}'. DataFrame shape: {df.shape}")
        return df

```
