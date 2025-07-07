import pytest
import pandas as pd
import numpy as np
from uuid import UUID
from sdv.metadata import SingleTableMetadata

from src.synthetic_population_generator.seed_generator import SeedGenerator

# --- Fixtures for SeedGenerator ---
@pytest.fixture
def sample_params_config_valid():
    """
    Return a valid sample configuration dictionary for initializing a SeedGenerator with 100 rows and diverse column specifications.
    
    The configuration includes columns for sequential integer IDs, ages (Gaussian-distributed integers), gender (categorical with specified probabilities), city (categorical uniform), income (lognormal-distributed floats), event dates (uniformly distributed datetimes), and UUID IDs.
    """
    return {
        "num_rows": 100,
        "columns": [
            {
                "name": "ID", "sdtype": "id",
                "id_details": {"type": "integer_sequential", "start_value": 100}
            },
            {
                "name": "Age", "sdtype": "numerical", "computer_representation": "Int64",
                "distribution": {"type": "gaussian", "mean": 30, "std": 5},
                "constraints": {"min": 18, "max": 65}
            },
            {
                "name": "Gender", "sdtype": "categorical",
                "distribution": {"type": "categorical_probabilities", "categories": ["M", "F"], "probabilities": [0.5, 0.5]}
            },
            {
                "name": "City", "sdtype": "categorical",
                "distribution": {"type": "categorical_uniform", "categories": ["A", "B", "C"]}
            },
            {
                "name": "Income", "sdtype": "numerical", "computer_representation": "Float",
                "distribution": {"type": "lognormal", "mean": 10.0, "std": 0.5}, # log_mean, log_std
                "constraints": {"min": 1000}
            },
            {
                "name": "EventDate", "sdtype": "datetime",
                "datetime_details": {"format": "%Y-%m-%d"},
                "distribution": {"type": "uniform_datetime", "start_date": "2022-01-01", "end_date": "2022-12-31"}
            },
            {"name": "UUID_ID", "sdtype": "id", "id_details": {"type": "uuid"}}
        ]
    }

# --- Tests for __init__ ---
def test_seedgenerator_init_success(sample_params_config_valid):
    """
    Test that SeedGenerator initializes successfully with a valid configuration.
    
    Verifies that the number of rows and columns are correctly set after initialization.
    """
    generator = SeedGenerator(sample_params_config_valid)
    assert generator.num_rows == 100
    assert len(generator.params_config['columns']) == 7

def test_seedgenerator_init_invalid_config_type():
    """
    Test that initializing SeedGenerator with a non-dictionary config raises a TypeError.
    """
    with pytest.raises(TypeError, match="params_config must be a dictionary"):
        SeedGenerator("not_a_dict")

def test_seedgenerator_init_missing_columns():
    """
    Test that initializing SeedGenerator without a 'columns' list in the configuration raises a ValueError.
    """
    with pytest.raises(ValueError, match="params_config must contain a 'columns' list"):
        SeedGenerator({"num_rows": 10})

def test_seedgenerator_init_missing_num_rows():
    """
    Test that initializing SeedGenerator without a positive integer 'num_rows' in the config raises a ValueError.
    """
    with pytest.raises(ValueError, match="params_config must contain a positive integer 'num_rows'"):
        SeedGenerator({"columns": []})

def test_seedgenerator_init_invalid_num_rows():
    """
    Test that initializing SeedGenerator with a non-positive 'num_rows' raises a ValueError.
    """
    with pytest.raises(ValueError, match="params_config must contain a positive integer 'num_rows'"):
        SeedGenerator({"num_rows": 0, "columns": []})

# --- Tests for _generate_sdv_metadata ---
def test_generate_sdv_metadata(sample_params_config_valid):
    """
    Test that _generate_sdv_metadata returns a SingleTableMetadata object with correct column metadata based on the configuration.
    """
    generator = SeedGenerator(sample_params_config_valid)
    metadata = generator._generate_sdv_metadata()
    assert isinstance(metadata, SingleTableMetadata)
    assert len(metadata.columns) == 7
    assert metadata.columns["ID"]['sdtype'] == 'id'
    assert metadata.columns["ID"]['PII'] is True
    assert metadata.columns["Age"]['sdtype'] == 'numerical'
    assert metadata.columns["Age"]['computer_representation'] == 'Int64'
    assert metadata.columns["Gender"]['sdtype'] == 'categorical'
    assert metadata.columns["EventDate"]['sdtype'] == 'datetime'
    assert metadata.columns["EventDate"]['datetime_format'] == '%Y-%m-%d'

def test_generate_sdv_metadata_missing_name_sdtype(caplog):
    """
    Test that columns missing 'name' or 'sdtype' are skipped during SDV metadata generation and appropriate warnings are logged.
    """
    config = {"num_rows": 10, "columns": [{"name": "col1"}, {"sdtype": "numerical"}]}
    generator = SeedGenerator(config)
    metadata = generator._generate_sdv_metadata()
    assert len(metadata.columns) == 0
    assert "Skipping column definition due to missing 'name' or 'sdtype'" in caplog.text
    assert len(caplog.records) == 2 # Two warnings

# --- Tests for generate_seed_data ---
def test_generate_seed_data_correct_rows_cols(sample_params_config_valid):
    """
    Test that `generate_seed_data` produces a DataFrame with the correct number of rows and columns, and supports overriding the number of rows.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data()
    assert len(df) == sample_params_config_valid['num_rows']
    assert list(df.columns) == [c['name'] for c in sample_params_config_valid['columns']]

    # Test num_rows override
    df_override = generator.generate_seed_data(num_rows=50)
    assert len(df_override) == 50

def test_generate_seed_data_id_integer_sequential(sample_params_config_valid):
    """
    Test that the SeedGenerator generates a sequential integer ID column starting at the specified value.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=5)
    expected_ids = pd.Series([100, 101, 102, 103, 104], name="ID")
    pd.testing.assert_series_equal(df["ID"], expected_ids, check_dtype=False)

def test_generate_seed_data_id_uuid(sample_params_config_valid):
    """
    Test that the SeedGenerator generates a UUID ID column with unique and valid UUID values.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=5)
    assert df["UUID_ID"].nunique() == 5 # Check for uniqueness
    for val in df["UUID_ID"]:
        assert isinstance(UUID(val), UUID) # Check if valid UUIDs

def test_generate_seed_data_numerical_gaussian(sample_params_config_valid):
    """
    Test that the 'Age' numerical column generated with a Gaussian distribution has correct dtype, mean, standard deviation, and value constraints.
    """
    generator = SeedGenerator(sample_params_config_valid)
    num_rows = 1000 # Larger sample for better statistical check
    df = generator.generate_seed_data(num_rows=num_rows)
    age_col = df["Age"]
    assert age_col.dtype == np.int64
    assert age_col.mean() == pytest.approx(30, abs=2) # Wider tolerance for smaller samples
    assert age_col.std() == pytest.approx(5, abs=1.5)
    assert age_col.min() >= 18
    assert age_col.max() <= 65

def test_generate_seed_data_numerical_uniform(sample_params_config_valid):
    # Modify config for uniform
    """
    Test that a numerical column with a uniform distribution and float representation is generated correctly.
    
    Verifies that the generated column has float dtype, values within the specified range, and an average near the midpoint.
    """
    config = sample_params_config_valid.copy()
    config['columns'][1]['distribution'] = {"type": "uniform", "low": 20, "high": 50}
    config['columns'][1]['computer_representation'] = 'Float' # test float output
    generator = SeedGenerator(config)
    df = generator.generate_seed_data(num_rows=1000)
    age_col = df["Age"]
    assert age_col.dtype == np.float64
    assert age_col.min() >= 20
    assert age_col.max() <= 50
    assert 30 < age_col.mean() < 40 # Expect mean around 35

def test_generate_seed_data_numerical_lognormal(sample_params_config_valid):
    """
    Test that the 'Income' column generated with a lognormal distribution has the correct minimum value and that its log-transformed values have the expected mean and standard deviation.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=1000)
    income_col = df["Income"]
    assert income_col.min() >= 1000
    # Check if log of data is approx normal with given log_mean, log_std
    log_income = np.log(income_col.replace(0, 1e-9)) # Avoid log(0) if min wasn't effective enough
    assert log_income.mean() == pytest.approx(10.0, abs=0.5)
    assert log_income.std() == pytest.approx(0.5, abs=0.3)


def test_generate_seed_data_categorical_probabilities(sample_params_config_valid):
    """
    Test that categorical columns with specified probabilities generate values with approximately correct proportions.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=1000)
    gender_col = df["Gender"]
    counts = gender_col.value_counts(normalize=True)
    assert counts['M'] == pytest.approx(0.5, abs=0.1)
    assert counts['F'] == pytest.approx(0.5, abs=0.1)
    assert all(item in ["M", "F"] for item in gender_col.unique())


def test_generate_seed_data_categorical_uniform(sample_params_config_valid):
    """
    Test that the 'City' categorical column is generated with approximately uniform probabilities for each category.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=1000)
    city_col = df["City"]
    counts = city_col.value_counts(normalize=True)
    expected_prob = 1/3
    assert counts['A'] == pytest.approx(expected_prob, abs=0.1)
    assert counts['B'] == pytest.approx(expected_prob, abs=0.1)
    assert counts['C'] == pytest.approx(expected_prob, abs=0.1)

def test_generate_seed_data_datetime_uniform(sample_params_config_valid):
    """
    Test that the SeedGenerator generates a datetime column with uniform distribution within the specified date range.
    
    Verifies that the generated 'EventDate' column is of datetime type and all values fall between the configured start and end dates.
    """
    generator = SeedGenerator(sample_params_config_valid)
    df = generator.generate_seed_data(num_rows=100)
    date_col = df["EventDate"]
    assert pd.api.types.is_datetime64_any_dtype(date_col)
    start_date = pd.to_datetime("2022-01-01")
    end_date = pd.to_datetime("2022-12-31")
    assert date_col.min() >= start_date
    assert date_col.max() <= end_date

# --- Error Handling Tests for generate_seed_data ---
def test_generate_seed_data_invalid_num_rows_arg():
    """
    Test that generate_seed_data raises ValueError when num_rows argument is zero.
    """
    generator = SeedGenerator({"num_rows": 10, "columns": []})
    with pytest.raises(ValueError, match="Number of rows to generate must be positive"):
        generator.generate_seed_data(num_rows=0)

def test_generate_seed_data_unsupported_id_type():
    """
    Test that generate_seed_data raises a ValueError for an unsupported ID type in the column configuration.
    """
    config = {"num_rows": 1, "columns": [{"name": "ID", "sdtype": "id", "id_details": {"type": "bad_type"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Unsupported id_type 'bad_type' for column 'ID'"):
        generator.generate_seed_data()

def test_generate_seed_data_unsupported_numerical_dist():
    """
    Test that generating seed data with an unsupported numerical distribution type raises a ValueError.
    """
    config = {"num_rows": 1, "columns": [{"name": "Age", "sdtype": "numerical", "distribution": {"type": "weibull"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Unsupported numerical distribution type 'weibull' for column 'Age'"):
        generator.generate_seed_data()

def test_generate_seed_data_missing_categories():
    """
    Test that generate_seed_data raises a ValueError when a categorical column is missing a valid 'categories' list in its distribution configuration.
    """
    config = {"num_rows": 1, "columns": [{"name": "Gender", "sdtype": "categorical", "distribution": {"type": "categorical_probabilities"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Missing or invalid 'categories' list for categorical column 'Gender'"):
        generator.generate_seed_data()

def test_generate_seed_data_mismatched_probs():
    """
    Test that a ValueError is raised when the number of probabilities does not match the number of categories in a categorical column configuration.
    """
    config = {"num_rows": 1, "columns": [{
        "name": "Gender", "sdtype": "categorical",
        "distribution": {"type": "categorical_probabilities", "categories": ["M", "F"], "probabilities": [0.4]}
    }]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Invalid 'probabilities' for column 'Gender'"):
        generator.generate_seed_data()

def test_generate_seed_data_probs_not_sum_to_one():
    """
    Test that a ValueError is raised if categorical probabilities do not sum to 1 in the column configuration.
    """
    config = {"num_rows": 1, "columns": [{
        "name": "Gender", "sdtype": "categorical",
        "distribution": {"type": "categorical_probabilities", "categories": ["M", "F"], "probabilities": [0.4, 0.7]}
    }]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Probabilities for column 'Gender' do not sum to 1."):
        generator.generate_seed_data()

def test_generate_seed_data_unsupported_categorical_dist():
    """
    Test that generating seed data with an unsupported categorical distribution type raises a ValueError.
    """
    config = {"num_rows": 1, "columns": [{"name": "City", "sdtype": "categorical", "distribution": {"type": "poisson", "categories": ["A"]}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Unsupported categorical distribution type 'poisson' for column 'City'"):
        generator.generate_seed_data()

def test_generate_seed_data_datetime_missing_dates():
    """
    Test that a ValueError is raised when a datetime column with uniform distribution is missing 'start_date' or 'end_date' in the configuration.
    """
    config = {"num_rows": 1, "columns": [{"name": "DT", "sdtype": "datetime", "distribution": {"type": "uniform_datetime"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Missing 'start_date' or 'end_date' for uniform_datetime column 'DT'"):
        generator.generate_seed_data()

def test_generate_seed_data_datetime_invalid_date_format():
    """
    Test that generate_seed_data raises a ValueError when the datetime column's start or end date has an invalid format.
    """
    config = {"num_rows": 1, "columns": [{"name": "DT", "sdtype": "datetime", "distribution": {"type": "uniform_datetime", "start_date":"invalid", "end_date":"2023-01-01"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="Invalid date format for start/end_date in column 'DT'"):
        generator.generate_seed_data()

def test_generate_seed_data_datetime_start_after_end():
    """
    Test that generate_seed_data raises a ValueError when the start_date is after the end_date in a datetime column configuration.
    """
    config = {"num_rows": 1, "columns": [{"name": "DT", "sdtype": "datetime", "distribution": {"type": "uniform_datetime", "start_date":"2023-01-01", "end_date":"2022-01-01"}}]}
    generator = SeedGenerator(config)
    with pytest.raises(ValueError, match="start_date must be before end_date for column 'DT'"):
        generator.generate_seed_data()

def test_generate_seed_data_unknown_sdtype(caplog):
    """
    Test that generating seed data with an unknown sdtype logs a warning and produces a column of null values with the correct length.
    """
    config = {"num_rows": 2, "columns": [{"name": "Mystery", "sdtype": "unknown_type"}]}
    generator = SeedGenerator(config)
    with caplog.at_level(logging.WARNING):
        df = generator.generate_seed_data()
    assert "SDType 'unknown_type' for column 'Mystery' not directly supported" in caplog.text
    assert df["Mystery"].isnull().all()
    assert len(df["Mystery"]) == 2

```
