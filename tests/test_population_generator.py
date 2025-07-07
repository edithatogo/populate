import pytest
import pandas as pd
import logging # Import logging for caplog

# Correct import path based on project structure
from src.synthetic_population_generator.population_generator import PopulationSynthesizer
from sdv.metadata import SingleTableMetadata

# Optional: Set a default logging level for tests in this module if needed,
# or control it via caplog.set_level in specific tests.
# logging.getLogger('src.synthetic_population_generator.population_generator').setLevel(logging.DEBUG)


@pytest.fixture
def sample_data():
    """
    Return a pandas DataFrame containing sample demographic and income data for use in tests.
    
    Returns:
        DataFrame: A DataFrame with columns 'id', 'age', 'income', and 'city' for 10 individuals.
    """
    return pd.DataFrame({
        'id': range(10),
        'age': [25, 30, 22, 45, 33, 50, 28, 35, 40, 29],
        'income': [50000, 60000, 45000, 90000, 75000, 120000, 55000, 80000, 100000, 62000],
        'city': ['A', 'B', 'A', 'C', 'B', 'A', 'C', 'B', 'A', 'C']
    })

@pytest.fixture
def sample_metadata_dict():
    """
    Return a sample SDV metadata dictionary describing columns for synthetic population data.
    
    The metadata includes columns for 'id' (primary key and PII), 'age', 'income', and 'city', with appropriate SDV data types.
    """
    md = SingleTableMetadata()
    md.add_column(column_name='id', sdtype='id', PII=True) # Example of PII, though 'id' sdtype implies it
    md.add_column(column_name='age', sdtype='numerical')
    md.add_column(column_name='income', sdtype='numerical')
    md.add_column(column_name='city', sdtype='categorical')
    md.set_primary_key(column_name='id')
    return md.to_dict()


def test_synthesizer_init_empty_metadata():
    """
    Test that initializing PopulationSynthesizer without metadata sets default model, empty metadata, and no model instance.
    """
    synthesizer = PopulationSynthesizer()
    assert synthesizer.model is None
    assert synthesizer.metadata.to_dict() == SingleTableMetadata().to_dict()
    assert synthesizer.model_name == 'FAST_ML' # Default model

def test_synthesizer_init_with_metadata(sample_metadata_dict):
    """
    Test that initializing PopulationSynthesizer with a metadata dictionary loads the metadata correctly and leaves the model unset.
    """
    synthesizer = PopulationSynthesizer(metadata_dict=sample_metadata_dict)
    assert synthesizer.model is None
    loaded_meta = SingleTableMetadata()
    loaded_meta.load_from_dict(sample_metadata_dict)
    assert synthesizer.metadata.to_dict() == loaded_meta.to_dict()

def test_synthesizer_init_with_model_name():
    """
    Test that initializing PopulationSynthesizer with a specific model name sets the model_name attribute correctly.
    """
    synthesizer = PopulationSynthesizer(model_name='GaussianCopula')
    assert synthesizer.model_name == 'GaussianCopula'

def test_synthesizer_init_with_invalid_model_name():
    """
    Test that initializing PopulationSynthesizer with an unsupported model name raises a ValueError.
    """
    with pytest.raises(ValueError, match="Unsupported model_name: 'InvalidModel'. Supported models are: .*"):
        PopulationSynthesizer(model_name='InvalidModel')

def test_synthesizer_init_with_model_kwargs():
    """
    Test that model keyword arguments are correctly stored during PopulationSynthesizer initialization.
    """
    kwargs = {'epochs': 100}
    synthesizer = PopulationSynthesizer(model_name='CTGAN', model_kwargs=kwargs)
    assert synthesizer.model_kwargs == kwargs


@pytest.mark.parametrize("model_name_to_test", ['FAST_ML', 'GaussianCopula', 'CTGAN', 'TVAE'])
def test_fit_model_with_different_synthesizers(sample_data, model_name_to_test, caplog):
    """
    Test that the PopulationSynthesizer can fit using different supported SDV synthesizer models with auto-detected metadata.
    
    Verifies that the correct model is instantiated and fitted, appropriate log messages are emitted, and metadata is detected from the input data.
    """
    model_kwargs = {}
    if model_name_to_test in ['CTGAN', 'TVAE']:
        model_kwargs = {'epochs': 1}

    synthesizer = PopulationSynthesizer(model_name=model_name_to_test, model_kwargs=model_kwargs)

    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data) # Auto-detect metadata

    assert synthesizer.model is not None
    assert "No metadata provided, attempting to detect from data..." in caplog.text # Check auto-detection log
    assert f"Initializing SDV model: {model_name_to_test}" in caplog.text
    assert f"Fitting SDV model ({model_name_to_test})..." in caplog.text
    assert "SDV model fitting complete." in caplog.text

    from sdv.lite import SingleTablePreset
    from sdv.single_table import GaussianCopulaSynthesizer, CTGANSynthesizer, TVAESynthesizer

    model_type_map = {
        'FAST_ML': SingleTablePreset,
        'GaussianCopula': GaussianCopulaSynthesizer,
        'CTGAN': CTGANSynthesizer,
        'TVAE': TVAESynthesizer
    }
    assert isinstance(synthesizer.model, model_type_map[model_name_to_test])
    assert 'age' in synthesizer.metadata.columns # Check metadata was indeed detected


def test_fit_model_default_uses_autodetect(sample_data, caplog):
    """
    Test that fitting the synthesizer with default settings and no metadata triggers automatic metadata detection.
    
    Verifies that the synthesizer auto-detects column types from the input data, initializes the model, and logs the metadata detection process.
    """
    synthesizer = PopulationSynthesizer() # No metadata in __init__
    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data) # No metadata in fit()

    assert synthesizer.model is not None
    assert "No metadata provided, attempting to detect from data..." in caplog.text
    assert 'age' in synthesizer.metadata.columns
    assert synthesizer.metadata.columns['age']['sdtype'] == 'numerical'
    assert 'city' in synthesizer.metadata.columns
    assert synthesizer.metadata.columns['city']['sdtype'] == 'categorical'


def test_fit_model_uses_metadata_from_init(sample_data, sample_metadata_dict, caplog):
    """
    Verify that the fit() method uses the metadata provided at initialization when no metadata is passed to fit(), and logs the correct message.
    """
    synthesizer = PopulationSynthesizer(metadata_dict=sample_metadata_dict)
    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data) # No metadata_dict here, should use from __init__

    assert "Using existing metadata from synthesizer instance." in caplog.text
    assert synthesizer.metadata.to_dict() == sample_metadata_dict # Ensure it used the init metadata
    assert synthesizer.model is not None


def test_fit_model_metadata_arg_overrides_init_metadata(sample_data, sample_metadata_dict, caplog):
    """
    Test that passing a metadata dictionary to the `fit()` method overrides the metadata provided during initialization.
    
    Verifies that the synthesizer uses the metadata passed to `fit()`, logs the override, and updates internal metadata accordingly, including PII flags.
    """
    init_metadata = sample_metadata_dict.copy() # Original metadata for init

    # Create a different metadata for the fit method
    fit_specific_metadata_obj = SingleTableMetadata()
    fit_specific_metadata_obj.add_column(column_name='age', sdtype='numerical', PII=True) # Mark age as PII
    fit_specific_metadata_obj.add_column(column_name='income', sdtype='numerical')
    fit_specific_metadata_obj.add_column(column_name='city', sdtype='categorical')
    fit_specific_metadata_dict = fit_specific_metadata_obj.to_dict()

    synthesizer = PopulationSynthesizer(metadata_dict=init_metadata)

    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data, metadata_dict=fit_specific_metadata_dict)

    assert "Using metadata provided to fit() method." in caplog.text
    # This also implies "Overriding instance metadata..." if init_metadata was non-empty,
    # but the key is that fit_specific_metadata_dict is what's used.
    assert synthesizer.metadata.to_dict() == fit_specific_metadata_dict
    assert synthesizer.metadata.columns['age'].get('PII') is True # Check the override took effect
    assert synthesizer.model is not None


def test_fit_model_logs_fitting_messages(sample_data, caplog): # Renamed from test_fit_model_logs_messages
    """
    Verify that fitting the synthesizer logs messages indicating the start and completion of model fitting, including the model name.
    """
    synthesizer = PopulationSynthesizer()
    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data)

    assert "Fitting SDV model (FAST_ML)..." in caplog.text # Includes model name now
    assert "SDV model fitting complete." in caplog.text


def test_fit_model_with_explicit_metadata_passed_to_fit(sample_data, sample_metadata_dict, caplog): # Renamed
    """
    Test that passing metadata explicitly to the fit() method uses the provided metadata and logs the correct message.
    
    Verifies that the synthesizer uses the metadata passed to fit(), not any default or previously set metadata, and that the appropriate log message is emitted.
    """
    synthesizer = PopulationSynthesizer() # No metadata at init
    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data, metadata_dict=sample_metadata_dict)

    assert "Using metadata provided to fit() method." in caplog.text
    assert synthesizer.model is not None
    assert synthesizer.metadata.to_dict() == sample_metadata_dict


def test_fit_model_with_empty_data():
    """
    Test that fitting the synthesizer with an empty DataFrame raises a ValueError indicating that input data cannot be empty.
    """
    synthesizer = PopulationSynthesizer()
    with pytest.raises(ValueError, match="Input data cannot be empty."):
        synthesizer.fit(pd.DataFrame())

def test_sample_before_fit():
    """
    Verify that calling `sample()` before fitting the synthesizer raises a `RuntimeError`.
    """
    synthesizer = PopulationSynthesizer()
    with pytest.raises(RuntimeError, match="Model has not been fitted yet. Call fit() first."):
        synthesizer.sample(num_rows=10)

def test_sample_data(sample_data):
    """
    Test that the synthesizer generates a DataFrame of synthetic samples with the correct number of rows and matching columns after fitting.
    """
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data)

    num_samples = 50
    synthetic_data = synthesizer.sample(num_rows=num_samples)

    assert isinstance(synthetic_data, pd.DataFrame)
    assert len(synthetic_data) == num_samples
    assert list(synthetic_data.columns) == list(sample_data.columns)
    # Basic check: synthetic data types should match original after fitting
    # SDV might alter types slightly (e.g. int64 to float64 if NaNs are possible)

def test_sample_data_logs_messages(sample_data, caplog):
    """
    Verify that the `sample` method logs informative messages during synthetic data generation.
    
    This test fits the synthesizer on sample data, generates synthetic samples, and asserts that log messages indicating the start and completion of data generation are present. It also checks that the number of generated samples matches the requested amount.
    """
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data)

    num_samples = 10
    with caplog.at_level(logging.INFO):
        synthetic_data = synthesizer.sample(num_rows=num_samples)

    assert f"Generating {num_samples} synthetic samples..." in caplog.text
    assert "Synthetic data generation complete." in caplog.text
    assert len(synthetic_data) == num_samples


def test_get_metadata(sample_data, sample_metadata_dict):
    # For more robust checks, one might compare distributions or use SDV's evaluation tools.
    """
    Checks that the metadata returned by the synthesizer after fitting matches the original metadata dictionary.
    
    Fits the PopulationSynthesizer with provided sample data and metadata, retrieves the metadata using `get_metadata()`, and asserts that it is equal to the original metadata dictionary.
    """
    for col in sample_data.columns:
        if sample_data[col].dtype == 'object': # Categorical
             assert synthetic_data[col].dtype == 'object' or pd.api.types.is_categorical_dtype(synthetic_data[col])
        # Numerical types can sometimes change (e.g. int to float if model introduces NaNs)
        # This check is basic; more advanced statistical checks would be better for quality.
        # assert pd.api.types.is_numeric_dtype(synthetic_data[col]) == pd.api.types.is_numeric_dtype(sample_data[col])


def test_get_metadata(sample_data, sample_metadata_dict):
    """
    Test that `get_metadata()` returns the metadata dictionary provided during fitting.
    
    Verifies that after fitting the synthesizer with explicit metadata, the retrieved metadata matches the original input.
    """
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data, metadata_dict=sample_metadata_dict)
    retrieved_metadata = synthesizer.get_metadata()
    assert retrieved_metadata == sample_metadata_dict

def test_get_metadata_autodetected(sample_data):
    """
    Test that metadata is correctly auto-detected after fitting the synthesizer on sample data.
    
    Verifies that the retrieved metadata includes expected columns and their SDV data types.
    """
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data) # auto-detect metadata
    retrieved_metadata = synthesizer.get_metadata()

    # Check some auto-detected properties
    assert 'columns' in retrieved_metadata
    assert 'age' in retrieved_metadata['columns']
    assert retrieved_metadata['columns']['age']['sdtype'] == 'numerical'
    assert 'city' in retrieved_metadata['columns']
    assert retrieved_metadata['columns']['city']['sdtype'] == 'categorical'
    # SDV might not set a primary key by default if not specified or clearly an 'id' sdtype
    # assert retrieved_metadata.get('primary_key') is None or isinstance(retrieved_metadata.get('primary_key'), str)


if __name__ == "__main__":
    pytest.main()
