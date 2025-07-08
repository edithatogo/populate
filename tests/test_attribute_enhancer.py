import pytest
import pandas as pd
import yaml
from unittest.mock import patch, MagicMock, mock_open

from src.synthetic_population_generator.attribute_enhancer import AttributeEnhancer, AttributeEnhancerError
from src.synthetic_population_generator.population_generator import PopulationSynthesizer # For mocking

# --- Fixtures ---

@pytest.fixture
def sample_base_pop_df():
    """
    Return a sample base population DataFrame for testing, including demographic and education attributes.
    
    Returns:
        pd.DataFrame: DataFrame with columns 'id', 'age_group', 'sex', 'region', and 'education_level'.
    """
    data = {
        'id': range(5),
        'age_group': ['18-25', '26-35', '36-55', '18-25', '56+'],
        'sex': ['M', 'F', 'M', 'F', 'M'],
        'region': ['Urban', 'Rural', 'Urban', 'Rural', 'Urban'],
        'education_level': ['Bach', 'Mast', 'High', 'Bach', 'PhD'] # Existing, might be re-synthesized
    }
    return pd.DataFrame(data)

@pytest.fixture
def valid_config_dict_new_cols():
    """
    Return a configuration dictionary for synthesizing new columns using SDV, specifying base columns, columns to synthesize, and model settings.
    
    Returns:
        dict: Configuration with base columns for fitting, new columns to synthesize (`income` and `occupation`), and SDV model settings.
    """
    return {
        'base_columns_for_fitting': ['age_group', 'sex', 'region'],
        'columns_to_synthesize': [
            {'name': 'income', 'sdtype': 'numerical', 'parameters': {'subtype': 'integer', 'min': 10000}},
            {'name': 'occupation', 'sdtype': 'categorical'}
        ],
        'sdv_model_settings': {
            'model_name': 'GaussianCopula',
            'model_kwargs': {'enforce_min_max_values': True}
        }
    }

@pytest.fixture
def valid_config_dict_overwrite_cols():
    """
    Return a configuration dictionary for testing column synthesis with overwriting.
    
    This configuration specifies base columns for fitting, requests synthesis of a new column (`income`) and overwriting of an existing column (`education_level`), and sets SDV model settings to use the `FAST_ML` model.
    """
    return {
        'base_columns_for_fitting': ['age_group', 'sex', 'region', 'education_level'],
        'columns_to_synthesize': [
            {'name': 'education_level', 'sdtype': 'categorical'}, # Overwrite
            {'name': 'income', 'sdtype': 'numerical', 'parameters': {'subtype': 'integer'}}
        ],
        'sdv_model_settings': {
            'model_name': 'FAST_ML',
            'model_kwargs': {}
        }
    }

@pytest.fixture
def mock_yaml_dump(monkeypatch):
    # Utility to mock yaml.dump if we were writing configs in tests
    """
    Mocks the `yaml.dump` function for testing purposes.
    
    Replaces `yaml.dump` with a mock object using the provided `monkeypatch` fixture, allowing tests to intercept and inspect YAML serialization calls.
    
    Returns:
        MagicMock: The mock object replacing `yaml.dump`.
    """
    mock_dump = MagicMock()
    monkeypatch.setattr(yaml, "dump", mock_dump)
    return mock_dump

def mock_config_file(tmp_path, config_dict, filename="test_config.yaml"):
    """
    Create a temporary YAML configuration file from a dictionary and return its file path.
    
    Parameters:
        tmp_path: Temporary directory path for file creation.
        config_dict (dict): Configuration data to write to the YAML file.
        filename (str): Name of the YAML file to create (default is "test_config.yaml").
    
    Returns:
        str: Path to the created YAML configuration file.
    """
    config_file = tmp_path / filename
    with open(config_file, 'w') as f:
        yaml.dump(config_dict, f)
    return str(config_file)

# --- Tests for AttributeEnhancer __init__ ---

class TestAttributeEnhancerInit:
    def test_init_success(self, sample_base_pop_df, valid_config_dict_new_cols, tmp_path):
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        assert enhancer.config == valid_config_dict_new_cols
        assert len(enhancer.base_pop_df) == 5
        assert enhancer.num_base_rows == 5

    def test_init_empty_base_pop_df(self, valid_config_dict_new_cols, tmp_path):
        """
        Test that initializing AttributeEnhancer with an empty DataFrame raises an AttributeEnhancerError.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        with pytest.raises(AttributeEnhancerError, match="Input base_pop_df must be a non-empty Pandas DataFrame."):
            AttributeEnhancer(base_pop_df=pd.DataFrame(), config_path=config_path)

    def test_init_config_file_not_found(self, sample_base_pop_df):
        """
        Test that initializing AttributeEnhancer with a nonexistent config file raises AttributeEnhancerError.
        """
        with pytest.raises(AttributeEnhancerError, match="Configuration file 'nonexistent.yaml' not found."):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path="nonexistent.yaml")

    def test_init_invalid_yaml_config(self, sample_base_pop_df, tmp_path):
        """
        Test that initializing AttributeEnhancer with an invalid YAML config file raises AttributeEnhancerError with an appropriate error message.
        """
        config_file = tmp_path / "invalid.yaml"
        config_file.write_text("this: is: not: valid: yaml")
        with pytest.raises(AttributeEnhancerError, match="Error parsing YAML"):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=str(config_file))

    def test_init_empty_yaml_config(self, sample_base_pop_df, tmp_path):
        """
        Test that initializing AttributeEnhancer with an empty YAML config file raises AttributeEnhancerError.
        """
        config_file = tmp_path / "empty.yaml"
        config_file.write_text("") # Empty file
        with pytest.raises(AttributeEnhancerError, match="Configuration file .* is empty or not valid YAML."):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=str(config_file))


    @pytest.mark.parametrize("missing_key", ['base_columns_for_fitting', 'columns_to_synthesize', 'sdv_model_settings'])
    def test_init_missing_required_config_key(self, sample_base_pop_df, valid_config_dict_new_cols, tmp_path, missing_key):
        """
        Test that initializing AttributeEnhancer with a config missing a required key raises AttributeEnhancerError.
        
        Parameters:
            missing_key (str): The configuration key to remove for this test case.
        """
        config_dict = valid_config_dict_new_cols.copy()
        del config_dict[missing_key]
        config_path = mock_config_file(tmp_path, config_dict)
        with pytest.raises(AttributeEnhancerError, match=f"Missing required key '{missing_key}'"):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)

    def test_init_invalid_base_columns_type(self, sample_base_pop_df, tmp_path):
        """
        Test that initializing AttributeEnhancer with a non-list 'base_columns_for_fitting' raises an AttributeEnhancerError.
        """
        config_dict = {"base_columns_for_fitting": "not_a_list", "columns_to_synthesize": [], "sdv_model_settings": {"model_name":"f"}}
        config_path = mock_config_file(tmp_path, config_dict)
        with pytest.raises(AttributeEnhancerError, match="'base_columns_for_fitting' must be a non-empty list."):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)

    def test_init_base_column_not_in_df(self, sample_base_pop_df, tmp_path):
        """
        Test that initializing AttributeEnhancer with a base column not present in the DataFrame raises an AttributeEnhancerError.
        """
        config_dict = {
            "base_columns_for_fitting": ["age_group", "non_existent_column"],
            "columns_to_synthesize": [{"name": "income", "sdtype": "numerical"}],
            "sdv_model_settings": {"model_name": "FAST_ML"}
        }
        config_path = mock_config_file(tmp_path, config_dict)
        with pytest.raises(AttributeEnhancerError, match="Column 'non_existent_column' listed in 'base_columns_for_fitting' not found"):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)

    def test_init_invalid_columns_to_synthesize_format(self, sample_base_pop_df, tmp_path):
        """
        Test that initializing AttributeEnhancer with an invalid 'columns_to_synthesize' format raises an AttributeEnhancerError.
        
        Verifies that if any item in 'columns_to_synthesize' is missing the required 'sdtype' key, an appropriate error is raised during initialization.
        """
        config_dict = {
            "base_columns_for_fitting": ["age_group"],
            "columns_to_synthesize": [{"name": "income"}], # Missing sdtype
            "sdv_model_settings": {"model_name": "FAST_ML"}
        }
        config_path = mock_config_file(tmp_path, config_dict)
        with pytest.raises(AttributeEnhancerError, match="Each item in 'columns_to_synthesize' must be a dictionary with 'name' and 'sdtype'."):
            AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)

# --- Tests for _construct_sdv_metadata ---
class TestAttributeEnhancerMetadata:
    def test_construct_metadata_new_cols(self, sample_base_pop_df, valid_config_dict_new_cols, tmp_path):
        """
        Test that SDV metadata construction includes all base and new columns with correct sdtype and subtype detection.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        metadata = enhancer._construct_sdv_metadata()

        assert 'columns' in metadata
        # Expecting base_columns + new columns_to_synthesize
        expected_cols = set(valid_config_dict_new_cols['base_columns_for_fitting'] +
                            [c['name'] for c in valid_config_dict_new_cols['columns_to_synthesize']])
        assert set(metadata['columns'].keys()) == expected_cols

        assert metadata['columns']['age_group']['sdtype'] == 'categorical' # Auto-detected
        assert metadata['columns']['income']['sdtype'] == 'numerical'
        assert metadata['columns']['income']['computer_representation'] == 'integer'
        assert metadata['columns']['occupation']['sdtype'] == 'categorical'

    def test_construct_metadata_overwrite_cols(self, sample_base_pop_df, valid_config_dict_overwrite_cols, tmp_path):
        """
        Test that SDV metadata construction correctly handles overwriting existing columns with new settings from the configuration.
        
        Verifies that the overwritten column's `sdtype` is set as specified in the config and that config parameters take precedence over inferred or existing metadata.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_overwrite_cols)
        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        metadata = enhancer._construct_sdv_metadata()

        assert metadata['columns']['education_level']['sdtype'] == 'categorical' # Explicitly set
        # Check if parameters from config are preferred for overwritten column
        # (current _construct_sdv_metadata will use the one from columns_to_synthesize)
        assert 'computer_representation' not in metadata['columns']['education_level'] # No subtype in this config example

# --- Tests for enhance method ---
@patch('src.synthetic_population_generator.attribute_enhancer.PopulationSynthesizer', autospec=True)
class TestAttributeEnhancerEnhance:

    def test_enhance_success_new_columns(self, mock_pop_synth_class, sample_base_pop_df, valid_config_dict_new_cols, tmp_path):
        """
        Test that the `enhance` method successfully adds new synthesized columns to the DataFrame when provided with a valid configuration.
        
        Verifies that the enhanced DataFrame contains the new columns with values from the SDV sample output, preserves original columns, and maintains the correct number of rows.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        mock_synthesizer_instance = mock_pop_synth_class.return_value

        # SDV sample output
        sampled_data = {
            'age_group': ['18-25', '26-35', '36-55', '18-25', '56+'], # from fit_df
            'sex': ['M', 'F', 'M', 'F', 'M'],                         # from fit_df
            'region': ['Urban', 'Rural', 'Urban', 'Rural', 'Urban'],   # from fit_df
            'income': [20000, 30000, 40000, 50000, 60000],           # new
            'occupation': ['Student', 'Employed', 'Employed', 'Retired', 'Employed'] # new
        }
        mock_synthesizer_instance.sample.return_value = pd.DataFrame(sampled_data)

        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        enhanced_df = enhancer.enhance()

        mock_pop_synth_class.assert_called_once() # Check PopulationSynthesizer was initialized
        mock_synthesizer_instance.fit.assert_called_once()
        mock_synthesizer_instance.sample.assert_called_once_with(num_rows=len(sample_base_pop_df))

        assert 'income' in enhanced_df.columns
        assert 'occupation' in enhanced_df.columns
        assert len(enhanced_df) == len(sample_base_pop_df)
        assert list(enhanced_df['income']) == sampled_data['income']
        assert list(enhanced_df['id']) == list(sample_base_pop_df['id']) # Original columns preserved

    def test_enhance_success_overwrite_column(self, mock_pop_synth_class, sample_base_pop_df, valid_config_dict_overwrite_cols, tmp_path):
        """
        Test that the enhance method correctly overwrites an existing column and adds new columns as specified in the configuration.
        
        Verifies that the overwritten column's values differ from the original and that new synthesized columns are present in the enhanced DataFrame.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_overwrite_cols)
        mock_synthesizer_instance = mock_pop_synth_class.return_value

        new_education_levels = ['PhD', 'PhD', 'Bach', 'Mast', 'Bach']
        new_incomes = [1,2,3,4,5] # Simplified for test
        sampled_data = {
            'age_group': sample_base_pop_df['age_group'].tolist(),
            'sex': sample_base_pop_df['sex'].tolist(),
            'region': sample_base_pop_df['region'].tolist(),
            'education_level': new_education_levels, # This will be used to overwrite
            'income': new_incomes
        }
        mock_synthesizer_instance.sample.return_value = pd.DataFrame(sampled_data)

        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        enhanced_df = enhancer.enhance()

        assert 'income' in enhanced_df.columns
        assert list(enhanced_df['education_level']) == new_education_levels # Check overwrite
        assert not enhanced_df['education_level'].equals(sample_base_pop_df['education_level']) # Ensure it changed
        assert list(enhanced_df['income']) == new_incomes

    def test_enhance_column_to_synthesize_not_in_sample(self, mock_pop_synth_class, sample_base_pop_df, tmp_path, caplog):
        """
        Tests that when a column specified in 'columns_to_synthesize' is missing from the SDV sample output, a warning is logged and the column is not added to the enhanced DataFrame.
        """
        config_dict = {
            'base_columns_for_fitting': ['age_group', 'sex'],
            'columns_to_synthesize': [{'name': 'non_generated_col', 'sdtype': 'categorical'}],
            'sdv_model_settings': {'model_name': 'FAST_ML'}
        }
        config_path = mock_config_file(tmp_path, config_dict)
        mock_synthesizer_instance = mock_pop_synth_class.return_value
        # Sample does not contain 'non_generated_col'
        mock_synthesizer_instance.sample.return_value = sample_base_pop_df[['age_group', 'sex']].copy()

        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        with caplog.at_level(logging.WARNING):
            enhanced_df = enhancer.enhance()

        assert "Column 'non_generated_col' specified in 'columns_to_synthesize' was not found in the SDV sample output." in caplog.text
        assert 'non_generated_col' not in enhanced_df.columns # It should not have been added

    def test_enhance_sdv_fit_error(self, mock_pop_synth_class, sample_base_pop_df, valid_config_dict_new_cols, tmp_path):
        """
        Test that an SDV model fitting error during enhancement raises an AttributeEnhancerError with the correct message.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        mock_synthesizer_instance = mock_pop_synth_class.return_value
        mock_synthesizer_instance.fit.side_effect = ValueError("SDV fitting problem")

        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        with pytest.raises(AttributeEnhancerError, match="SDV model fitting failed: SDV fitting problem"):
            enhancer.enhance()

    def test_enhance_sdv_sample_error(self, mock_pop_synth_class, sample_base_pop_df, valid_config_dict_new_cols, tmp_path):
        """
        Test that AttributeEnhancer.enhance raises AttributeEnhancerError when SDV model sampling fails with a RuntimeError.
        """
        config_path = mock_config_file(tmp_path, valid_config_dict_new_cols)
        mock_synthesizer_instance = mock_pop_synth_class.return_value
        mock_synthesizer_instance.sample.side_effect = RuntimeError("SDV sampling problem")

        enhancer = AttributeEnhancer(base_pop_df=sample_base_pop_df, config_path=config_path)
        with pytest.raises(AttributeEnhancerError, match="SDV model sampling failed: SDV sampling problem"):
            enhancer.enhance()

```
