import pytest
import pandas as pd
import numpy as np
from copy import deepcopy

from synthetic_population_generator.seed_generator import SeedGenerator
from sdv.metadata import SingleTableMetadata

# --- Test Fixtures and Helper Functions ---

@pytest.fixture
def basic_config_columns_only():
    """
    Return a minimal valid raw YAML configuration dictionary containing only column definitions for testing.
    
    The returned configuration includes columns for an integer sequential ID, a numerical integer with min/max, a categorical with two categories, and a datetime with a specified range and format.
    """
    return {
        "columns": [
            {"name": "id", "sdtype": "id", "parameters": {"id_type": "integer_sequential"}},
            {"name": "age", "sdtype": "numerical", "parameters": {"subtype": "integer", "min": 20, "max": 60}},
            {"name": "gender", "sdtype": "categorical", "parameters": {"categories": ["Male", "Female"]}},
            {"name": "event_date", "sdtype": "datetime", "parameters": {"start": "2023-01-01", "end": "2023-12-31", "format": "%Y-%m-%d"}}
        ]
    }

@pytest.fixture
def full_yaml_config_dict():
    """
    Return a comprehensive example of a raw YAML configuration dictionary for synthetic population generation.
    
    The returned dictionary includes dataset metadata and a variety of column definitions covering id, numerical (integer and float), categorical (with probabilities), and datetime types.
    """
    return {
        "dataset_name": "test_dataset",
        "description": "A test dataset configuration.",
        "num_rows": 50, # Default num_rows from YAML
        "columns": [
            {"name": "person_id", "sdtype": "id", "parameters": {"id_type": "uuid"}},
            {"name": "age", "sdtype": "numerical", "parameters": {"subtype": "integer", "min": 18, "max": 90, "distribution": "uniform"}},
            {"name": "income", "sdtype": "numerical", "parameters": {"subtype": "float", "distribution": "gaussian", "mean": 50000, "std": 10000}},
            {"name": "status", "sdtype": "categorical", "parameters": {"categories": ["A", "B", "C"], "probabilities": [0.5, 0.3, 0.2]}},
            {"name": "join_date", "sdtype": "datetime", "parameters": {"start": "2020-01-01", "end": "2022-12-31", "format": "%Y-%m-%d %H:%M:%S"}}
        ]
    }

# --- Tests for __init__ and _transform_yaml_columns_config ---

class TestSeedGeneratorInitAndTransform:

    def test_init_successful_basic(self, basic_config_columns_only):
        """
        Test that SeedGenerator initializes successfully with a minimal configuration, applying default values for number of rows and dataset name, and correctly processes all columns.
        """
        sg = SeedGenerator(raw_yaml_config=basic_config_columns_only)
        assert sg.default_num_rows == 100 # Default if not in YAML
        assert sg.dataset_name == "synthetic_seed" # Default
        assert len(sg.processed_columns_config) == 4

    def test_init_successful_full_config(self, full_yaml_config_dict):
        """
        Test that SeedGenerator initializes correctly with a full configuration, including dataset name, description, number of rows, and all columns.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        assert sg.default_num_rows == 50
        assert sg.dataset_name == "test_dataset"
        assert sg.description == "A test dataset configuration."
        assert len(sg.processed_columns_config) == 5

    def test_init_invalid_config_no_columns(self):
        """
        Test that initializing SeedGenerator without a 'columns' key in the config raises a ValueError.
        """
        with pytest.raises(ValueError, match="raw_yaml_config must contain a 'columns' list"):
            SeedGenerator(raw_yaml_config={"num_rows": 10})

    def test_init_invalid_config_columns_not_list(self):
        """
        Test that initializing SeedGenerator with a non-list 'columns' value raises a ValueError.
        """
        with pytest.raises(ValueError, match="raw_yaml_config must contain a 'columns' list"):
            SeedGenerator(raw_yaml_config={"columns": "not_a_list"})

    def test_init_invalid_num_rows_in_yaml(self):
        """
        Test that invalid or non-integer `num_rows` values in the config cause `SeedGenerator` to default to 100 rows.
        """
        config = {"num_rows": -5, "columns": [{"name": "age", "sdtype": "numerical", "parameters": {}}]}
        sg = SeedGenerator(raw_yaml_config=config) # Should warn and use default
        assert sg.default_num_rows == 100

        config_str = {"num_rows": "abc", "columns": [{"name": "age", "sdtype": "numerical", "parameters": {}}]}
        sg_str = SeedGenerator(raw_yaml_config=config_str) # Should warn and use default
        assert sg_str.default_num_rows == 100


    def test_transform_skips_column_missing_name(self, basic_config_columns_only):
        """
        Test that columns missing the 'name' key are skipped during YAML config transformation.
        
        Ensures that the number of processed columns remains unchanged when a column without a 'name' is added to the configuration.
        """
        config = deepcopy(basic_config_columns_only)
        config["columns"].append({"sdtype": "numerical", "parameters": {}}) # Missing name
        sg = SeedGenerator(raw_yaml_config=config)
        assert len(sg.processed_columns_config) == len(basic_config_columns_only["columns"])

    def test_transform_skips_column_missing_sdtype(self, basic_config_columns_only):
        """
        Test that columns missing the 'sdtype' key are skipped during YAML config transformation.
        
        Ensures that the SeedGenerator does not include columns without an 'sdtype' in its processed configuration.
        """
        config = deepcopy(basic_config_columns_only)
        config["columns"].append({"name": "extra", "parameters": {}}) # Missing sdtype
        sg = SeedGenerator(raw_yaml_config=config)
        assert len(sg.processed_columns_config) == len(basic_config_columns_only["columns"])

    # Test transformation for each sdtype
    def test_transform_id_column(self, full_yaml_config_dict):
        """
        Tests that the transformation of an ID column with 'uuid' type in the YAML config results in the correct internal configuration.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        id_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'person_id')
        assert id_col_config['sdtype'] == 'id'
        assert id_col_config['id_details']['type'] == 'uuid'

    def test_transform_numerical_column_uniform(self, full_yaml_config_dict):
        """
        Tests that a numerical column with a uniform distribution is correctly transformed from the YAML config.
        
        Verifies that the processed configuration for the 'age' column includes the correct sdtype, distribution type and parameters, computer representation, and value constraints.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        num_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'age')
        assert num_col_config['sdtype'] == 'numerical'
        assert num_col_config['distribution']['type'] == 'uniform'
        assert num_col_config['distribution']['low'] == 18
        assert num_col_config['distribution']['high'] == 90
        assert num_col_config['computer_representation'] == 'integer'
        assert num_col_config['constraints']['min'] == 18
        assert num_col_config['constraints']['max'] == 90

    def test_transform_numerical_column_gaussian(self, full_yaml_config_dict):
        """
        Tests that a numerical column with a gaussian distribution is correctly transformed from the YAML config, verifying distribution type, mean, standard deviation, and computer representation.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        num_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'income')
        assert num_col_config['distribution']['type'] == 'gaussian'
        assert num_col_config['distribution']['mean'] == 50000
        assert num_col_config['distribution']['std'] == 10000
        assert num_col_config['computer_representation'] == 'float'

    def test_transform_categorical_column_probabilities(self, full_yaml_config_dict):
        """
        Tests that a categorical column with specified probabilities is correctly transformed in the processed configuration.
        
        Verifies that the 'status' column is recognized as categorical, uses the 'categorical_probabilities' distribution, and has the expected categories and probability values.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        cat_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'status')
        assert cat_col_config['sdtype'] == 'categorical'
        assert cat_col_config['distribution']['type'] == 'categorical_probabilities'
        assert cat_col_config['distribution']['categories'] == ["A", "B", "C"]
        assert cat_col_config['distribution']['probabilities'] == [0.5, 0.3, 0.2]

    def test_transform_categorical_column_uniform(self, basic_config_columns_only):
        """
        Tests that a categorical column without specified probabilities is transformed to use a uniform categorical distribution with the correct categories.
        """
        sg = SeedGenerator(raw_yaml_config=basic_config_columns_only)
        cat_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'gender')
        assert cat_col_config['distribution']['type'] == 'categorical_uniform'
        assert cat_col_config['distribution']['categories'] == ["Male", "Female"]
        assert 'probabilities' not in cat_col_config['distribution'] or cat_col_config['distribution']['probabilities'] is None


    def test_transform_datetime_column(self, full_yaml_config_dict):
        """
        Tests that the datetime column in the configuration is correctly transformed with the expected format and uniform datetime distribution parameters.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        dt_col_config = next(c for c in sg.processed_columns_config if c['name'] == 'join_date')
        assert dt_col_config['sdtype'] == 'datetime'
        assert dt_col_config['datetime_details']['format'] == "%Y-%m-%d %H:%M:%S"
        assert dt_col_config['distribution']['type'] == 'uniform_datetime'
        assert dt_col_config['distribution']['start_date'] == "2020-01-01"
        assert dt_col_config['distribution']['end_date'] == "2022-12-31"

# --- Tests for generate_seed_data ---

class TestSeedGeneratorGenerateData:

    @pytest.mark.parametrize("num_rows_gen", [1, 10, 100])
    def test_generate_data_correct_num_rows_and_columns(self, full_yaml_config_dict, num_rows_gen):
        """
        Test that generated seed data has the correct number of rows and expected columns.
        
        Verifies that the DataFrame produced by `generate_seed_data` matches the requested number of rows and contains columns as specified in the configuration.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        df = sg.generate_seed_data(num_rows=num_rows_gen)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == num_rows_gen
        expected_cols = [col['name'] for col in full_yaml_config_dict['columns']]
        assert list(df.columns) == expected_cols

    def test_generate_data_invalid_num_rows(self, basic_config_columns_only):
        """
        Test that generating seed data with zero or negative number of rows raises a ValueError.
        """
        sg = SeedGenerator(raw_yaml_config=basic_config_columns_only)
        with pytest.raises(ValueError, match="Number of rows to generate must be a positive integer"):
            sg.generate_seed_data(num_rows=0)
        with pytest.raises(ValueError, match="Number of rows to generate must be a positive integer"):
            sg.generate_seed_data(num_rows=-5)

    # ID Generation
    def test_generate_id_integer_sequential(self):
        """
        Test that sequential integer IDs are generated starting from the specified start value.
        """
        config = {"columns": [{"name": "id_col", "sdtype": "id", "parameters": {"id_type": "integer_sequential", "start_value": 10}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=5)
        assert list(df['id_col']) == [10, 11, 12, 13, 14]

    def test_generate_id_uuid(self):
        """
        Test that the SeedGenerator generates unique UUID strings for columns with id_type 'uuid'.
        """
        config = {"columns": [{"name": "uuid_col", "sdtype": "id", "parameters": {"id_type": "uuid"}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=5)
        assert df['uuid_col'].nunique() == 5 # Check all UUIDs are unique
        assert df['uuid_col'].apply(lambda x: isinstance(x, str) and len(x) == 36).all() # Basic UUID format check

    # Numerical Generation
    def test_generate_numerical_uniform_integer(self):
        """
        Tests that the SeedGenerator produces uniform integer values within the specified range for a numerical column.
        """
        min_val, max_val = 5, 10
        config = {"columns": [{"name": "n_uniform_int", "sdtype": "numerical",
                               "parameters": {"subtype": "integer", "min": min_val, "max": max_val}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=100)
        assert df['n_uniform_int'].dtype == np.int64
        assert df['n_uniform_int'].min() >= min_val
        assert df['n_uniform_int'].max() <= max_val
    
    def test_generate_numerical_uniform_float(self):
        """
        Test that uniform float numerical columns are generated within the specified min and max range and have the correct dtype.
        """
        min_val, max_val = 5.5, 10.5
        config = {"columns": [{"name": "n_uniform_float", "sdtype": "numerical",
                               "parameters": {"subtype": "float", "min": min_val, "max": max_val}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=100)
        assert df['n_uniform_float'].dtype == np.float64
        assert df['n_uniform_float'].min() >= min_val
        assert df['n_uniform_float'].max() <= max_val


    def test_generate_numerical_gaussian(self):
        """
        Tests that the SeedGenerator correctly generates a numerical column with a Gaussian (normal) distribution, verifying the data type and that the generated values have an approximate mean and standard deviation as specified in the configuration.
        """
        mean, std = 50, 5
        config = {"columns": [{"name": "n_gauss", "sdtype": "numerical",
                               "parameters": {"subtype": "float", "distribution": "gaussian", "mean": mean, "std": std}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=1000) # Larger sample for stats
        assert df['n_gauss'].dtype == np.float64
        # Check if mean and std are roughly correct (loose check for unit tests)
        assert mean - 3*std < df['n_gauss'].mean() < mean + 3*std
        assert std * 0.5 < df['n_gauss'].std() < std * 1.5

    def test_generate_numerical_lognormal(self):
        # These are params for underlying normal for numpy.random.lognormal
        """
        Tests that lognormal-distributed numerical columns are generated as non-negative float values.
        """
        log_mean, log_std = 0, 0.25
        config = {"columns": [{"name": "n_lognorm", "sdtype": "numerical",
                               "parameters": {"subtype": "float", "distribution": "lognormal", "mean": log_mean, "std": log_std}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=1000)
        assert df['n_lognorm'].dtype == np.float64
        assert df['n_lognorm'].min() >= 0 # Lognormal is non-negative

    def test_generate_numerical_with_clamping(self):
        """
        Test that numerical columns generated with a gaussian distribution and integer subtype are clamped within specified minimum and maximum bounds.
        """
        clamp_min, clamp_max = 30, 70
        config = {"columns": [{"name": "n_clamped", "sdtype": "numerical",
                               "parameters": {"subtype": "integer", "distribution": "gaussian", "mean": 50, "std": 25,
                                              "min": clamp_min, "max": clamp_max}}]} # Gaussian would go outside min/max without clamping
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=200)
        assert df['n_clamped'].min() >= clamp_min
        assert df['n_clamped'].max() <= clamp_max


    # Categorical Generation
    def test_generate_categorical_uniform(self):
        """
        Tests that the SeedGenerator produces categorical values uniformly distributed among specified categories.
        
        Verifies that all generated values are valid categories and that each category appears with approximately equal frequency.
        """
        cats = ["X", "Y", "Z"]
        config = {"columns": [{"name": "c_uniform", "sdtype": "categorical", "parameters": {"categories": cats}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=90)
        assert df['c_uniform'].isin(cats).all()
        # Check for rough uniformity (loose check)
        counts = df['c_uniform'].value_counts()
        assert all(count > 15 for count in counts) # Expect roughly 30 each

    def test_generate_categorical_probabilities(self):
        """
        Test that categorical values are generated according to specified probability distribution.
        
        Verifies that the generated column contains only the defined categories and that the observed proportions of each category approximately match the provided probabilities.
        """
        cats = ["A", "B"]
        probs = [0.8, 0.2]
        config = {"columns": [{"name": "c_probs", "sdtype": "categorical",
                               "parameters": {"categories": cats, "probabilities": probs}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=1000)
        assert df['c_probs'].isin(cats).all()
        counts = df['c_probs'].value_counts(normalize=True)
        assert np.isclose(counts["A"], probs[0], atol=0.1) # Check proportions loosely
        assert np.isclose(counts["B"], probs[1], atol=0.1)

    def test_generate_categorical_invalid_probabilities_sum(self):
        """
        Test that generating categorical data with probabilities that do not sum to 1 raises a ValueError.
        """
        config = {"columns": [{"name": "c_bad_probs", "sdtype": "categorical",
                               "parameters": {"categories": ["A", "B"], "probabilities": [0.7, 0.7]}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        with pytest.raises(ValueError, match="Probabilities for column 'c_bad_probs' do not sum to 1"):
            sg.generate_seed_data(num_rows=10)

    def test_generate_categorical_invalid_probabilities_length(self):
        """
        Test that a ValueError is raised when the number of probabilities does not match the number of categories in a categorical column.
        """
        config = {"columns": [{"name": "c_bad_probs_len", "sdtype": "categorical",
                               "parameters": {"categories": ["A", "B"], "probabilities": [0.5]}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        with pytest.raises(ValueError, match="Invalid 'probabilities' for column 'c_bad_probs_len'"):
            sg.generate_seed_data(num_rows=10)


    # Datetime Generation
    def test_generate_datetime_uniform(self):
        """
        Test that SeedGenerator generates uniformly distributed datetime values within the specified range and correct format.
        """
        start_dt_str, end_dt_str = "2023-03-15", "2023-03-20"
        dt_format = "%Y-%m-%d"
        config = {"columns": [{"name": "dt_uniform", "sdtype": "datetime",
                               "parameters": {"format": dt_format, "start": start_dt_str, "end": end_dt_str}}]}
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=100)
        assert pd.api.types.is_datetime64_any_dtype(df['dt_uniform'])
        start_dt_pd = pd.to_datetime(start_dt_str)
        end_dt_pd = pd.to_datetime(end_dt_str)
        assert df['dt_uniform'].min() >= start_dt_pd
        assert df['dt_uniform'].max() <= end_dt_pd

    def test_generate_datetime_invalid_range(self):
        """
        Test that generating datetime data with a start date after the end date raises a ValueError.
        """
        config = {"columns": [{"name": "dt_bad_range", "sdtype": "datetime",
                               "parameters": {"start": "2023-03-15", "end": "2023-03-10"}}]} # Start after end
        sg = SeedGenerator(raw_yaml_config=config)
        with pytest.raises(ValueError, match="start_date must be before end_date"):
            sg.generate_seed_data(num_rows=10)

    # Fallback for unknown sdtype
    def test_generate_unknown_sdtype(self):
        """
        Test that columns with an unknown sdtype produce all null values in the generated seed data.
        """
        config = {"columns": [{"name": "unknown_col", "sdtype": "unknown_type", "parameters": {}}]} # Added empty parameters
        sg = SeedGenerator(raw_yaml_config=config)
        df = sg.generate_seed_data(num_rows=5)
        assert df['unknown_col'].isnull().all()


# --- Tests for _generate_sdv_metadata ---
class TestSeedGeneratorSdvMetadata:

    def test_generate_sdv_metadata_structure(self, full_yaml_config_dict):
        """
        Test that the SDV metadata generated by SeedGenerator is a SingleTableMetadata object with the correct number of columns.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        metadata = sg._generate_sdv_metadata()
        assert isinstance(metadata, SingleTableMetadata)
        assert len(metadata.columns) == len(full_yaml_config_dict['columns'])

    def test_generate_sdv_metadata_column_details(self, full_yaml_config_dict):
        """
        Test that the generated SDV metadata contains correct details for each column type, including sdtype, PII flag, computer representation, and datetime format.
        """
        sg = SeedGenerator(raw_yaml_config=full_yaml_config_dict)
        metadata = sg._generate_sdv_metadata()

        # Check ID column
        id_meta = metadata.columns['person_id']
        assert id_meta['sdtype'] == 'id'
        assert id_meta['PII'] is True # Default for ID

        # Check numerical column
        age_meta = metadata.columns['age']
        assert age_meta['sdtype'] == 'numerical'
        assert age_meta['computer_representation'] == 'integer' # from subtype

        income_meta = metadata.columns['income']
        assert income_meta['sdtype'] == 'numerical'
        assert income_meta['computer_representation'] == 'float'


        # Check categorical column
        status_meta = metadata.columns['status']
        assert status_meta['sdtype'] == 'categorical'

        # Check datetime column
        dt_meta = metadata.columns['join_date']
        assert dt_meta['sdtype'] == 'datetime'
        assert dt_meta['datetime_format'] == "%Y-%m-%d %H:%M:%S"

```
