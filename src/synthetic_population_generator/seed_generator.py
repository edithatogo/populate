import pandas as pd
import numpy as np
import logging
from sdv.metadata import SingleTableMetadata
from uuid import uuid4

logger = logging.getLogger(__name__)

class SeedGenerator:
    def __init__(self, params_config: dict):
        """
        Initialize a SeedGenerator instance with a parameter configuration dictionary.
        
        Validates that the configuration includes a positive integer 'num_rows' and a list of column definitions under 'columns'.
        Raises a TypeError or ValueError if the configuration is invalid.
        """
        if not isinstance(params_config, dict):
            raise TypeError("params_config must be a dictionary.")
        if 'columns' not in params_config or not isinstance(params_config['columns'], list):
            raise ValueError("params_config must contain a 'columns' list.")
        if 'num_rows' not in params_config or not isinstance(params_config['num_rows'], int) or params_config['num_rows'] <= 0:
            raise ValueError("params_config must contain a positive integer 'num_rows'.")

        self.params_config = params_config
        self.num_rows = params_config['num_rows']
        logger.info(f"SeedGenerator initialized for {self.num_rows} rows.")

    def _generate_sdv_metadata(self) -> SingleTableMetadata:
        """
        Create an SDV SingleTableMetadata object from the column definitions in the parameter configuration.
        
        Returns:
            SingleTableMetadata: Metadata object describing the table schema for SDV, including column types, PII flags, and optional representations.
        """
        metadata = SingleTableMetadata()
        logger.debug("Generating SDV metadata from parameters...")
        for col_params in self.params_config.get('columns', []):
            name = col_params.get('name')
            sdtype = col_params.get('sdtype')
            if not name or not sdtype:
                logger.warning(f"Skipping column definition due to missing 'name' or 'sdtype': {col_params}")
                continue

            pii = (sdtype == 'id') # IDs are often PII by default in SDV context
            computer_representation = col_params.get('computer_representation')
            datetime_format = col_params.get('datetime_details', {}).get('format') if sdtype == 'datetime' else None

            metadata.add_column(
                column_name=name,
                sdtype=sdtype,
                PII=pii, # Example, might need more nuance
                computer_representation=computer_representation,
                datetime_format=datetime_format
            )
            logger.debug(f"Added column to metadata: {name} (sdtype: {sdtype})")
        # TODO: Add primary key detection/setting if specified in params_config
        return metadata

    def generate_seed_data(self, num_rows: int = None) -> pd.DataFrame:
        """
        Generate a synthetic seed dataset as a Pandas DataFrame according to the parameter configuration.
        
        Each column is generated independently based on its specified type and distribution, supporting IDs (sequential or UUID), numerical (Gaussian, uniform, lognormal), categorical (uniform or probability-weighted), and datetime (uniform between dates) columns. The number of rows can be overridden.
        
        Parameters:
            num_rows (int, optional): Number of rows to generate. If not provided, uses the value from the initial configuration.
        
        Returns:
            pd.DataFrame: DataFrame containing the generated synthetic seed data.
        
        Raises:
            ValueError: If the configuration for a column is invalid or a specified distribution type is unsupported.
        """
        target_num_rows = num_rows if num_rows is not None and num_rows > 0 else self.num_rows
        if target_num_rows <= 0:
            raise ValueError("Number of rows to generate must be positive.")

        logger.info(f"Generating {target_num_rows} rows of seed data...")
        generated_columns = {}

        for col_idx, col_params in enumerate(self.params_config.get('columns', [])):
            name = col_params.get('name')
            sdtype = col_params.get('sdtype')
            dist_config = col_params.get('distribution', {})
            dist_type = dist_config.get('type')
            constraints = col_params.get('constraints', {})
            col_data = None

            logger.debug(f"Generating column '{name}' (type: {sdtype}, dist: {dist_type})")

            if sdtype == 'id':
                id_details = col_params.get('id_details', {})
                id_type = id_details.get('type', 'integer_sequential')
                start_value = id_details.get('start_value', 1)
                if id_type == 'integer_sequential':
                    col_data = np.arange(start_value, start_value + target_num_rows)
                elif id_type == 'uuid':
                    col_data = [str(uuid4()) for _ in range(target_num_rows)]
                else:
                    raise ValueError(f"Unsupported id_type '{id_type}' for column '{name}'.")

            elif sdtype == 'numerical':
                if dist_type == 'gaussian':
                    mean = dist_config.get('mean', 0)
                    std = dist_config.get('std', 1)
                    col_data = np.random.normal(mean, std, target_num_rows)
                elif dist_type == 'uniform':
                    low = dist_config.get('low', 0)
                    high = dist_config.get('high', 1)
                    col_data = np.random.uniform(low, high, target_num_rows)
                elif dist_type == 'lognormal':
                    # mean and std for lognormal in numpy are of the underlying normal dist
                    log_mean = dist_config.get('mean', 0)
                    log_std = dist_config.get('std', 1)
                    col_data = np.random.lognormal(log_mean, log_std, target_num_rows)
                # TODO: Add beta, gamma, custom_list for numerical
                else:
                    raise ValueError(f"Unsupported numerical distribution type '{dist_type}' for column '{name}'.")

                # Apply min/max constraints
                if 'min' in constraints:
                    col_data = np.maximum(col_data, constraints['min'])
                if 'max' in constraints:
                    col_data = np.minimum(col_data, constraints['max'])

                # Handle computer representation (e.g., Int64)
                rep = col_params.get('computer_representation', 'Float') # Default to float for numerical
                if rep.lower() == 'int64' or rep.lower() == 'integer':
                    col_data = np.round(col_data).astype(np.int64)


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
                    col_data = np.random.choice(categories, target_num_rows, p=probabilities)
                elif dist_type == 'categorical_uniform':
                    col_data = np.random.choice(categories, target_num_rows) # Uniform by default
                # TODO: Add custom_list for categorical (similar to numerical but with categories)
                else:
                    raise ValueError(f"Unsupported categorical distribution type '{dist_type}' for column '{name}'.")

            elif sdtype == 'datetime':
                dt_details = col_params.get('datetime_details', {})
                dt_format = dt_details.get('format') # For potential string conversion later, not direct generation here

                if dist_type == 'uniform_datetime':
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

                    time_diff = (end_date - start_date).total_seconds()
                    random_seconds = np.random.uniform(0, time_diff, target_num_rows)
                    col_data = start_date + pd.to_timedelta(random_seconds, unit='s')
                else:
                    raise ValueError(f"Unsupported datetime distribution type '{dist_type}' for column '{name}'.")

            else:
                logger.warning(f"SDType '{sdtype}' for column '{name}' not directly supported for data generation in this basic version. Column will be empty or filled with NaNs if not ID.")
                col_data = [np.nan] * target_num_rows # Fallback for unsupported sdtypes

            generated_columns[name] = col_data

        df = pd.DataFrame(generated_columns)
        logger.info(f"Seed data generation complete. DataFrame shape: {df.shape}")
        return df

```
