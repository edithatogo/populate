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
    """Provides sample data for testing."""
    return pd.DataFrame({
        'id': range(10),
        'age': [25, 30, 22, 45, 33, 50, 28, 35, 40, 29],
        'income': [50000, 60000, 45000, 90000, 75000, 120000, 55000, 80000, 100000, 62000],
        'city': ['A', 'B', 'A', 'C', 'B', 'A', 'C', 'B', 'A', 'C']
    })

@pytest.fixture
def sample_metadata_dict():
    """Provides sample metadata dictionary."""
    md = SingleTableMetadata()
    md.add_column(column_name='id', sdtype='id', PII=True) # Example of PII, though 'id' sdtype implies it
    md.add_column(column_name='age', sdtype='numerical')
    md.add_column(column_name='income', sdtype='numerical')
    md.add_column(column_name='city', sdtype='categorical')
    md.set_primary_key(column_name='id')
    return md.to_dict()


def test_synthesizer_init_empty_metadata():
    synthesizer = PopulationSynthesizer()
    assert synthesizer.model is None
    assert synthesizer.metadata.to_dict() == SingleTableMetadata().to_dict()
    assert synthesizer.model_name == 'FAST_ML' # Default model

def test_synthesizer_init_with_metadata(sample_metadata_dict):
    synthesizer = PopulationSynthesizer(metadata_dict=sample_metadata_dict)
    assert synthesizer.model is None
    loaded_meta = SingleTableMetadata()
    loaded_meta.load_from_dict(sample_metadata_dict)
    assert synthesizer.metadata.to_dict() == loaded_meta.to_dict()

def test_synthesizer_init_with_model_name():
    synthesizer = PopulationSynthesizer(model_name='GaussianCopula')
    assert synthesizer.model_name == 'GaussianCopula'

def test_synthesizer_init_with_invalid_model_name():
    with pytest.raises(ValueError, match="Unsupported model_name: 'InvalidModel'. Supported models are: .*"):
        PopulationSynthesizer(model_name='InvalidModel')

def test_synthesizer_init_with_model_kwargs():
    kwargs = {'epochs': 100}
    synthesizer = PopulationSynthesizer(model_name='CTGAN', model_kwargs=kwargs)
    assert synthesizer.model_kwargs == kwargs


@pytest.mark.parametrize("model_name_to_test", ['FAST_ML', 'GaussianCopula', 'CTGAN', 'TVAE'])
def test_fit_model_with_different_synthesizers(sample_data, model_name_to_test, caplog):
    """Test fitting with various supported synthesizers."""
    model_kwargs = {}
    if model_name_to_test in ['CTGAN', 'TVAE']:
        model_kwargs = {'epochs': 1} # Use minimal epochs for faster testing

    synthesizer = PopulationSynthesizer(model_name=model_name_to_test, model_kwargs=model_kwargs)

    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data)

    assert synthesizer.model is not None
    assert f"Initializing SDV model: {model_name_to_test}" in caplog.text
    assert f"Fitting SDV model ({model_name_to_test})..." in caplog.text
    assert "SDV model fitting complete." in caplog.text

    # Check that the model is of the expected type (or base type for preset)
    from sdv.lite import SingleTablePreset
    from sdv.single_table import GaussianCopulaSynthesizer, CTGANSynthesizer, TVAESynthesizer

    if model_name_to_test == 'FAST_ML':
        assert isinstance(synthesizer.model, SingleTablePreset)
    elif model_name_to_test == 'GaussianCopula':
        assert isinstance(synthesizer.model, GaussianCopulaSynthesizer)
    elif model_name_to_test == 'CTGAN':
        assert isinstance(synthesizer.model, CTGANSynthesizer)
    elif model_name_to_test == 'TVAE':
        assert isinstance(synthesizer.model, TVAESynthesizer)

def test_fit_model_default(sample_data): # Renamed from test_fit_model to be more specific
    """Test fitting the model."""
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data)
    assert synthesizer.model is not None
    assert synthesizer.metadata is not None
    # Check if metadata was detected
    assert 'age' in synthesizer.metadata.columns
    assert synthesizer.metadata.columns['age']['sdtype'] == 'numerical'
    assert 'city' in synthesizer.metadata.columns
    assert synthesizer.metadata.columns['city']['sdtype'] == 'categorical'


def test_fit_model_logs_messages(sample_data, caplog):
    """Test that fitting the model logs appropriate messages."""
    synthesizer = PopulationSynthesizer()
    with caplog.at_level(logging.INFO):
        synthesizer.fit(sample_data)

    assert "Fitting SDV model..." in caplog.text
    assert "SDV model fitting complete." in caplog.text

def test_fit_model_with_explicit_metadata(sample_data, sample_metadata_dict):
    """Test fitting the model with explicitly provided metadata."""
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data, metadata_dict=sample_metadata_dict)
    assert synthesizer.model is not None
    # Verify the used metadata is the one provided
    assert synthesizer.metadata.to_dict()['columns']['age'] == sample_metadata_dict['columns']['age']
    assert synthesizer.metadata.to_dict()['columns']['city'] == sample_metadata_dict['columns']['city']
    assert synthesizer.metadata.primary_key == 'id'


def test_fit_model_with_empty_data():
    """Test fitting with empty data."""
    synthesizer = PopulationSynthesizer()
    with pytest.raises(ValueError, match="Input data cannot be empty."):
        synthesizer.fit(pd.DataFrame())

def test_sample_before_fit():
    """Test sampling before fitting the model."""
    synthesizer = PopulationSynthesizer()
    with pytest.raises(RuntimeError, match="Model has not been fitted yet. Call fit() first."):
        synthesizer.sample(num_rows=10)

def test_sample_data(sample_data):
    """Test generating synthetic samples."""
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
    """Test that sampling data logs appropriate messages."""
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
    for col in sample_data.columns:
        if sample_data[col].dtype == 'object': # Categorical
             assert synthetic_data[col].dtype == 'object' or pd.api.types.is_categorical_dtype(synthetic_data[col])
        # Numerical types can sometimes change (e.g. int to float if model introduces NaNs)
        # This check is basic; more advanced statistical checks would be better for quality.
        # assert pd.api.types.is_numeric_dtype(synthetic_data[col]) == pd.api.types.is_numeric_dtype(sample_data[col])


def test_get_metadata(sample_data, sample_metadata_dict):
    synthesizer = PopulationSynthesizer()
    synthesizer.fit(sample_data, metadata_dict=sample_metadata_dict)
    retrieved_metadata = synthesizer.get_metadata()
    assert retrieved_metadata == sample_metadata_dict

def test_get_metadata_autodetected(sample_data):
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
