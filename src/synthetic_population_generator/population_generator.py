# This module will handle the synthetic population generation using SDV.
import pandas as pd
from sdv.lite import SingleTablePreset
from sdv.metadata import SingleTableMetadata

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
        print("Fitting SDV model...")
        self.model.fit(data)
        print("SDV model fitting complete.")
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

        print(f"Generating {num_rows} synthetic samples...")
        synthetic_data = self.model.sample(num_rows=num_rows)
        print("Synthetic data generation complete.")
        return synthetic_data

    def get_metadata(self) -> dict:
        """
        Returns the metadata used by the synthesizer.

        Returns:
            dict: The metadata as a dictionary.
        """
        return self.metadata.to_dict()

if __name__ == '__main__':
    # Example Usage
    # 1. Create sample data (replace with data from StatsNZAPIClient)
    sample_data_dict = {
        'age': [25, 30, 22, 45, 33, 50, 28, 35, 40, 29],
        'income': [50000, 60000, 45000, 90000, 75000, 120000, 55000, 80000, 100000, 62000],
        'education_level': ['Bachelors', 'Masters', 'High School', 'PhD', 'Bachelors', 'Masters', 'Bachelors', 'PhD', 'Masters', 'Bachelors'],
        'household_size': [1, 2, 1, 3, 2, 2, 1, 4, 3, 2]
    }
    sample_df = pd.DataFrame(sample_data_dict)

    # 2. Define metadata (optional, SDV can auto-detect)
    # For this example, we'll let SDV detect it.
    # metadata_input = {
    #     "columns": {
    #         "age": {"sdtype": "numerical"},
    #         "income": {"sdtype": "numerical"},
    #         "education_level": {"sdtype": "categorical"},
    #         "household_size": {"sdtype": "numerical"}
    #     }
    # }

    # 3. Initialize and fit the synthesizer
    synthesizer = PopulationSynthesizer()

    print("Sample Data:")
    print(sample_df)

    try:
        synthesizer.fit(sample_df) # Pass data, metadata will be auto-detected
        print("\nFitted model metadata:")
        print(synthesizer.get_metadata())

        # 4. Generate synthetic population
        synthetic_population = synthesizer.sample(num_rows=100)
        print("\nGenerated Synthetic Population (first 5 rows):")
        print(synthetic_population.head())

        # Example of using pre-defined metadata
        # synthesizer_with_meta = PopulationSynthesizer(metadata_dict=metadata_input)
        # synthesizer_with_meta.fit(sample_df) # No need to pass metadata_dict again if set in constructor
        # synthetic_population_2 = synthesizer_with_meta.sample(num_rows=50)
        # print("\nGenerated Synthetic Population with predefined metadata (first 5 rows):")
        # print(synthetic_population_2.head())

    except ValueError as ve:
        print(f"ValueError: {ve}")
    except RuntimeError as re:
        print(f"RuntimeError: {re}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
