# This module will handle the synthetic population generation using SDV.
import pandas as pd
from sdv.lite import SingleTablePreset
from sdv.metadata import SingleTableMetadata
import logging

logger = logging.getLogger(__name__)

class PopulationSynthesizer:
    def __init__(self, metadata_dict: dict = None):
        """
        Initializes the Population Synthesizer.

        Args:
            metadata_dict (dict, optional): A dictionary defining the metadata
                                            for the table. If None, metadata will be
                                            inferred from the data.
                                            Example: {'METADATA_KEY': 'value'}
        """
        self.model = None
        self.metadata = SingleTableMetadata()
        if metadata_dict:
            self.metadata.load_from_dict(metadata_dict)


    def fit(self, data: pd.DataFrame, metadata_dict: dict = None):
        """
        Fits an SDV model to the provided data.

        Args:
            data (pd.DataFrame): The input data to fit the model on.
            metadata_dict (dict, optional): If provided, this metadata will be used.
                                           Otherwise, it will be detected from data.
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
            else: # Use instance metadata if it was set during init
                current_metadata = self.metadata


        self.model = SingleTablePreset(metadata=current_metadata, name='FAST_ML') # FAST_ML is a good default
        logger.info("Fitting SDV model...")
        self.model.fit(data)
        logger.info("SDV model fitting complete.")
        self.metadata = current_metadata # Store the metadata used for fitting


    def sample(self, num_rows: int) -> pd.DataFrame:
        """
        Generates synthetic samples from the fitted model.

        Args:
            num_rows (int): The number of synthetic rows to generate.

        Returns:
            pd.DataFrame: A DataFrame containing the synthetic population.

        Raises:
            RuntimeError: If the model has not been fitted yet.
        """
        if self.model is None:
            raise RuntimeError("Model has not been fitted yet. Call fit() first.")

        logger.info(f"Generating {num_rows} synthetic samples...")
        synthetic_data = self.model.sample(num_rows=num_rows)
        logger.info("Synthetic data generation complete.")
        return synthetic_data

    def get_metadata(self) -> dict:
        """
        Returns the metadata used by the synthesizer.

        Returns:
            dict: The metadata as a dictionary.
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
    # metadata_input = SingleTableMetadata()
    # metadata_input.add_column(column_name='user_id', sdtype='id', PII=True)
    # metadata_input.add_column(column_name='age', sdtype='numerical', computer_representation='Int64')
    # metadata_input.add_column(column_name='income', sdtype='numerical', computer_representation='Float')
    # metadata_input.add_column(column_name='education_level', sdtype='categorical')
    # metadata_input.add_column(column_name='city', sdtype='categorical')
    # metadata_input.set_primary_key('user_id')
    # metadata_input_dict = metadata_input.to_dict()

    # 3. Initialize and fit the synthesizer
    synthesizer = PopulationSynthesizer() # Using auto-detected metadata for this run
    # synthesizer = PopulationSynthesizer(metadata_dict=metadata_input_dict) # Using explicit metadata

    try:
        logger.info("Attempting to fit the synthesizer...")
        synthesizer.fit(sample_df)
        logger.info("Synthesizer fitting complete.")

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
