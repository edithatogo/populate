# This module will handle the synthetic population generation using SDV.
import pandas as pd
from sdv.lite import SingleTablePreset
from sdv.metadata import SingleTableMetadata
from sdv.single_table import GaussianCopulaSynthesizer, CTGANSynthesizer, TVAESynthesizer
import logging

logger = logging.getLogger(__name__)

SUPPORTED_MODELS = {
    'FAST_ML': SingleTablePreset, # Will be used with name='FAST_ML'
    'GaussianCopula': GaussianCopulaSynthesizer,
    'CTGAN': CTGANSynthesizer,
    'TVAE': TVAESynthesizer
}

class PopulationSynthesizer:
    def __init__(self, metadata_dict: dict = None, model_name: str = 'FAST_ML', model_kwargs: dict = None):
        """
        Initialize a PopulationSynthesizer for generating synthetic data using a specified SDV single-table model.
        
        Parameters:
            metadata_dict (dict, optional): Table metadata to use for the synthesizer. If not provided, metadata will be inferred during fitting.
            model_name (str, optional): Name of the SDV model to use ('FAST_ML', 'GaussianCopula', 'CTGAN', or 'TVAE'). Defaults to 'FAST_ML'.
            model_kwargs (dict, optional): Additional keyword arguments for the SDV model constructor.
        
        Raises:
            ValueError: If an unsupported model name is provided.
        """
        self.model_name = model_name
        self.model_kwargs = model_kwargs if model_kwargs is not None else {}
        self.model = None
        self.metadata = SingleTableMetadata() # Initialize an empty metadata object

        if metadata_dict:
            logger.info(f"Loading provided metadata into synthesizer.")
            self.metadata.load_from_dict(metadata_dict)

        if self.model_name not in SUPPORTED_MODELS:
            raise ValueError(
                f"Unsupported model_name: '{self.model_name}'. "
                f"Supported models are: {list(SUPPORTED_MODELS.keys())}"
            )
        logger.info(f"PopulationSynthesizer initialized with model_name='{self.model_name}'.")


    def fit(self, data: pd.DataFrame, metadata_dict: dict = None):
        """
        Fit the SDV synthesizer model to the provided DataFrame using specified or detected metadata.
        
        Parameters:
            data (pd.DataFrame): The input data to fit the model on.
            metadata_dict (dict, optional): Metadata to use for fitting. If not provided, metadata is detected from the data.
        
        Raises:
            ValueError: If the input data is empty.
        """
        if data.empty:
            raise ValueError("Input data cannot be empty.")

        current_metadata = SingleTableMetadata()
        if metadata_dict:
            current_metadata.load_from_dict(metadata_dict)
        else:
            # Detect metadata if not provided or if instance metadata is empty
            if not self.metadata.columns: # Check if instance metadata is empty
                 current_metadata.detect_from_dataframe(data)
            else: # Use instance metadata if it was set or populated during __init__
                current_metadata = self.metadata

        # Ensure metadata is updated with detected columns from data if it was initially empty or partially filled
        if not current_metadata.columns and not metadata_dict: # Only detect if no metadata provided at all
            logger.info("No metadata provided, attempting to detect from data...")
            current_metadata.detect_from_dataframe(data)
            logger.info("Metadata detection complete.")
        elif not current_metadata.columns and metadata_dict: # User provided metadata_dict to fit()
            logger.info("Using metadata provided to fit() method.")
            # current_metadata is already loaded if metadata_dict was passed to fit()
        elif current_metadata.columns: # Metadata was already present (from __init__ or previous fit)
            logger.info("Using existing metadata from synthesizer instance.")
            # Potentially, one might want to re-detect or update if data schema changes,
            # but for now, we assume if metadata exists, it's the one to use.
            # If metadata_dict is passed to fit(), it overrides instance metadata.
            if metadata_dict: # This case should be covered by the first `if metadata_dict:`
                 logger.info("Overriding instance metadata with metadata_dict passed to fit().")
                 current_metadata.load_from_dict(metadata_dict)


        logger.info(f"Initializing SDV model: {self.model_name}")
        ModelClass = SUPPORTED_MODELS[self.model_name]

        model_constructor_args = self.model_kwargs.copy()
        model_constructor_args['metadata'] = current_metadata

        if self.model_name == 'FAST_ML':
            # SingleTablePreset uses 'name' argument for presets like 'FAST_ML'
            model_constructor_args['name'] = 'FAST_ML'
            # It also accepts other general args like 'locales' but we use model_kwargs for that
            # Remove 'name' from model_kwargs if it was passed, as it's handled specifically
            self.model_kwargs.pop('name', None)

        self.model = ModelClass(**model_constructor_args)

        logger.info(f"Fitting SDV model ({self.model_name})...")
        self.model.fit(data)
        logger.info("SDV model fitting complete.")
        self.metadata = current_metadata # Store the metadata that was actually used for fitting


    def sample(self, num_rows: int) -> pd.DataFrame:
        """
        Generate a synthetic population of the specified size using the fitted SDV model.
        
        Parameters:
            num_rows (int): Number of synthetic rows to generate.
        
        Returns:
            pd.DataFrame: DataFrame containing the generated synthetic samples.
        
        Raises:
            RuntimeError: If called before the model has been fitted.
        """
        if self.model is None:
            raise RuntimeError("Model has not been fitted yet. Call fit() first.")

        logger.info(f"Generating {num_rows} synthetic samples...")
        synthetic_data = self.model.sample(num_rows=num_rows)
        logger.info("Synthetic data generation complete.")
        return synthetic_data

    def get_metadata(self) -> dict:
        """
        Return the synthesizer's metadata as a dictionary.
        
        Returns:
            dict: The metadata describing the data schema used for synthesis.
        """
        return self.metadata.to_dict()

if __name__ == '__main__':
    # Import for example execution
    from src.synthetic_population_generator.utils import setup_logging

    # Setup basic logging for the example
    setup_logging(level=logging.INFO) # Use logging.DEBUG for more detailed SDV messages

    logger.info("--- PopulationSynthesizer Example Start ---")
    # 1. Create sample data (replace with data from StatsNZAPIClient or other source)
    sample_data_dict = {
        'user_id': range(1, 11),
        'age': [25, 30, 22, 45, 33, 50, 28, 35, 40, 29],
        'income': [50000, 60000, 45000, 90000, 75000, 120000, 55000, 80000, 100000, 62000],
        'education_level': ['Bachelors', 'Masters', 'High School', 'PhD', 'Bachelors', 'Masters', 'Bachelors', 'PhD', 'Masters', 'Bachelors'],
        'city': ['Auckland', 'Wellington', 'Auckland', 'Christchurch', 'Wellington', 'Auckland', 'Christchurch', 'Wellington', 'Auckland', 'Dunedin']
    }
    sample_df = pd.DataFrame(sample_data_dict)
    logger.info(f"Sample DataFrame created with {len(sample_df)} rows.")
    logger.debug(f"Sample Data Head:\n{sample_df.head()}")

    # 2. Define metadata (optional, SDV can auto-detect).
    #    For this example, we'll let SDV detect it initially.
    #    Example of explicit metadata:
    # metadata_input_obj = SingleTableMetadata()
    # metadata_input_obj.add_column(column_name='user_id', sdtype='id', PII=True)
    # metadata_input_obj.add_column(column_name='age', sdtype='numerical', computer_representation='Int64')
    # metadata_input.add_column(column_name='income', sdtype='numerical', computer_representation='Float')
    # metadata_input.add_column(column_name='education_level', sdtype='categorical')
    # metadata_input.add_column(column_name='city', sdtype='categorical')
    # metadata_input.set_primary_key('user_id')
    # metadata_input_dict = metadata_input_obj.to_dict() # Corrected variable name

    # 3. Initialize and fit the synthesizer
    # Try different models by changing model_name
    # model_to_test = 'FAST_ML'
    # model_to_test = 'GaussianCopula'
    model_to_test = 'CTGAN' # CTGAN and TVAE can be slow for first run due to torch
    # model_to_test = 'TVAE'

    # Example model_kwargs for CTGAN (refer to SDV docs for specifics)
    model_specific_kwargs = {}
    if model_to_test == 'CTGAN':
        model_specific_kwargs = {'epochs': 5, 'verbose': True} # Small epochs for quick example
    elif model_to_test == 'TVAE':
        model_specific_kwargs = {'epochs': 5}


    logger.info(f"--- Testing with model: {model_to_test} ---")
    # Using auto-detected metadata for this run for simplicity
    # synthesizer = PopulationSynthesizer(model_name=model_to_test, metadata_dict=metadata_input_dict, model_kwargs=model_specific_kwargs)
    synthesizer = PopulationSynthesizer(model_name=model_to_test, model_kwargs=model_specific_kwargs)

    try:
        logger.info(f"Attempting to fit the synthesizer with model: {model_to_test}...")
        synthesizer.fit(sample_df) # Let fit handle metadata detection if not passed in constructor
        logger.info(f"Synthesizer ({model_to_test}) fitting complete.")

        retrieved_metadata = synthesizer.get_metadata()
        logger.info(f"Fitted model metadata (detected/used):")
        # Pretty print the metadata dictionary for better readability if complex
        import json
        logger.info(json.dumps(retrieved_metadata, indent=2))

        # 4. Generate synthetic population
        num_synthetic_rows = 50
        logger.info(f"Attempting to generate {num_synthetic_rows} synthetic samples...")
        synthetic_population = synthesizer.sample(num_rows=num_synthetic_rows)
        logger.info(f"Synthetic population generated with {len(synthetic_population)} rows.")
        logger.info(f"Generated Synthetic Population (first 5 rows):\n{synthetic_population.head()}")

    except ValueError as ve:
        logger.error(f"ValueError during synthesis example: {ve}", exc_info=True)
    except RuntimeError as re:
        logger.error(f"RuntimeError during synthesis example: {re}", exc_info=True)
    except Exception as e:
        logger.error(f"An unexpected error occurred during synthesis example: {e}", exc_info=True)

    logger.info("--- PopulationSynthesizer Example End ---")
