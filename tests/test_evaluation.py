import pytest
import pandas as pd
import json
from unittest.mock import patch, MagicMock, mock_open
from sdv.metadata import SingleTableMetadata
import os

from src.synthetic_population_generator.evaluation import (
    generate_evaluation_report,
    _load_sdv_metadata,
    _run_sdv_evaluation_on_dfs,
    _load_cohort_definitions,
    EvaluationError
)
from src.synthetic_population_generator.utils import filter_dataframe # Used by cohort logic

# --- Fixtures ---

@pytest.fixture
def sample_real_df():
    """
    Return a sample pandas DataFrame representing real data with numerical and categorical columns for testing purposes.
    
    Returns:
        DataFrame: A DataFrame with columns 'col_A' (integers), 'col_B' (categorical strings), and 'col_C' (floats).
    """
    return pd.DataFrame({
        'col_A': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        'col_B': ['a', 'b', 'a', 'c', 'b', 'a', 'c', 'a', 'b', 'c'],
        'col_C': [1.1, 2.2, 3.3, 4.4, 5.5, 1.1, 2.2, 3.3, 4.4, 5.5]
    })

@pytest.fixture
def sample_synthetic_df():
    """
    Return a pandas DataFrame simulating synthetic data with numerical and categorical columns for testing purposes.
    """
    return pd.DataFrame({
        'col_A': [2, 3, 4, 5, 6, 7, 8, 9, 10, 1], # Slightly different
        'col_B': ['b', 'a', 'c', 'a', 'b', 'c', 'a', 'b', 'c', 'a'], # Different distribution
        'col_C': [1.5, 2.5, 3.5, 4.5, 5.5, 1.5, 2.5, 3.5, 4.5, 5.5]
    })

@pytest.fixture
def sample_metadata_dict():
    """
    Create and return a dictionary representation of table metadata with three columns: two numerical and one categorical.
    
    Returns:
        dict: Metadata dictionary describing columns 'col_A' (integer), 'col_B' (categorical), and 'col_C' (float).
    """
    md = SingleTableMetadata()
    md.add_column('col_A', sdtype='numerical', computer_representation='Int64')
    md.add_column('col_B', sdtype='categorical')
    md.add_column('col_C', sdtype='numerical', computer_representation='Float')
    return md.to_dict()

@pytest.fixture
def sample_cohort_definitions():
    """
    Return a dictionary defining sample cohort selection criteria for testing.
    
    Returns:
        dict: Cohort definitions mapping cohort names to column-based selection conditions.
    """
    return {
        "cohort1_A_low": {"col_A": ["<", 5]},
        "cohort2_B_b": {"col_B": "b"}
    }

# --- Tests for _load_sdv_metadata ---

def test_load_sdv_metadata_from_file(tmp_path, sample_metadata_dict, sample_real_df):
    metadata_file = tmp_path / "metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(sample_metadata_dict, f)

    metadata_obj = _load_sdv_metadata(metadata_path=str(metadata_file), real_df=sample_real_df)
    assert isinstance(metadata_obj, SingleTableMetadata)
    assert metadata_obj.to_dict()['columns'].keys() == sample_metadata_dict['columns'].keys()

def test_load_sdv_metadata_auto_detect(sample_real_df):
    metadata_obj = _load_sdv_metadata(real_df=sample_real_df)
    assert isinstance(metadata_obj, SingleTableMetadata)
    assert 'col_A' in metadata_obj.columns # Check if columns were detected

def test_load_sdv_metadata_file_not_found(sample_real_df, caplog):
    # File not found, should fallback to auto-detection if real_df provided
    with caplog.at_level(logging.ERROR):
        metadata_obj = _load_sdv_metadata(metadata_path="nonexistent.json", real_df=sample_real_df)
    assert "Error loading metadata from nonexistent.json" in caplog.text
    assert "Metadata auto-detected from real_df after error loading file." in caplog.text
    assert 'col_A' in metadata_obj.columns

def test_load_sdv_metadata_invalid_json_file(tmp_path, sample_real_df, caplog):
    """
    Test that loading SDV metadata from a file with invalid JSON logs an error, falls back to auto-detection from the real DataFrame, and returns a valid metadata object.
    """
    metadata_file = tmp_path / "invalid_metadata.json"
    metadata_file.write_text("this is not json")
    with caplog.at_level(logging.ERROR):
         metadata_obj = _load_sdv_metadata(metadata_path=str(metadata_file), real_df=sample_real_df)
    assert f"Error loading metadata from {metadata_file}" in caplog.text
    assert "Metadata auto-detected from real_df after error loading file." in caplog.text
    assert 'col_A' in metadata_obj.columns


def test_load_sdv_metadata_no_path_no_df_raises_error():
    with pytest.raises(EvaluationError, match="Cannot determine metadata: No metadata path provided and real_df is missing or empty."):
        _load_sdv_metadata(real_df=None)
    with pytest.raises(EvaluationError, match="Cannot determine metadata: No metadata path provided and real_df is missing or empty."):
        _load_sdv_metadata(real_df=pd.DataFrame())


# --- Tests for _load_cohort_definitions ---
def test_load_cohort_definitions_success(tmp_path, sample_cohort_definitions):
    cohort_file = tmp_path / "cohorts.json"
    with open(cohort_file, 'w') as f:
        json.dump(sample_cohort_definitions, f)

    loaded_defs = _load_cohort_definitions(str(cohort_file))
    assert loaded_defs == sample_cohort_definitions

def test_load_cohort_definitions_no_path():
    assert _load_cohort_definitions(None) == {}

def test_load_cohort_definitions_file_not_found():
    with pytest.raises(EvaluationError, match="Cohort definitions file not found"):
        _load_cohort_definitions("nonexistent_cohorts.json")

def test_load_cohort_definitions_invalid_json(tmp_path):
    cohort_file = tmp_path / "invalid_cohorts.json"
    cohort_file.write_text("not a valid json")
    with pytest.raises(EvaluationError, match="Error decoding JSON from cohort definitions file"):
        _load_cohort_definitions(str(cohort_file))

def test_load_cohort_definitions_json_not_dict(tmp_path):
    cohort_file = tmp_path / "list_cohorts.json"
    with open(cohort_file, 'w') as f:
        json.dump([1,2,3], f) # JSON array, not object
    with pytest.raises(EvaluationError, match="Cohort definitions file must contain a JSON object"):
        _load_cohort_definitions(str(cohort_file))


# --- Tests for _run_sdv_evaluation_on_dfs ---
@patch('src.synthetic_population_generator.evaluation.evaluate') # Patch sdv.evaluation.evaluate
def test_run_sdv_evaluation_on_dfs_success(mock_sdv_evaluate, sample_real_df, sample_synthetic_df):
    """
    Test that `_run_sdv_evaluation_on_dfs` returns correct overall scores and column details when SDV evaluation succeeds.
    
    Verifies that the SDV evaluation function is called for both aggregate and column-level metrics, and that the returned results contain the expected quality score and column metrics.
    """
    mock_sdv_evaluate.side_effect = [
        pd.Series({'Quality Score': 0.85}), # For aggregate=True
        pd.DataFrame({'Column': ['col_A'], 'Metric': ['KSComplement'], 'Score': [0.9]}) # For aggregate=False
    ]
    metadata = SingleTableMetadata()
    metadata.detect_from_dataframe(sample_real_df)

    overall_scores, col_details = _run_sdv_evaluation_on_dfs(sample_real_df, sample_synthetic_df, metadata)

    assert mock_sdv_evaluate.call_count == 2
    assert 'sdv_quality_score' in overall_scores
    assert overall_scores['sdv_quality_score'] == 0.85
    assert not col_details.empty
    assert col_details.iloc[0]['Column'] == 'col_A'

def test_run_sdv_evaluation_on_dfs_empty_input(sample_real_df):
    """
    Test that `_run_sdv_evaluation_on_dfs` returns empty results when the real DataFrame is empty.
    """
    metadata = SingleTableMetadata()
    metadata.detect_from_dataframe(sample_real_df)
    overall_scores, col_details = _run_sdv_evaluation_on_dfs(pd.DataFrame(), sample_real_df, metadata)
    assert overall_scores == {}
    assert col_details.empty

# --- Tests for generate_evaluation_report ---
@patch('src.synthetic_population_generator.evaluation._load_sdv_metadata')
@patch('src.synthetic_population_generator.evaluation._run_sdv_evaluation_on_dfs')
@patch('src.synthetic_population_generator.evaluation._load_cohort_definitions')
@patch('src.synthetic_population_generator.evaluation._generate_html_report') # Placeholder
@patch('builtins.open', new_callable=mock_open) # For JSON metrics saving
@patch('json.dump')
def test_generate_evaluation_report_full_dataset_only(
    mock_json_dump, mock_file_open, mock_gen_html, mock_load_cohorts,
    mock_run_sdv_eval, mock_load_metadata,
    sample_real_df, sample_synthetic_df, sample_metadata_dict, tmp_path
):
    """
    Test that `generate_evaluation_report` correctly evaluates only the full dataset, saves metrics to JSON, and does not generate an HTML report when no cohorts or HTML path are provided.
    """
    mock_load_metadata.return_value = SingleTableMetadata.load_from_dict(sample_metadata_dict)
    mock_run_sdv_eval.return_value = ({'sdv_quality_score': 0.9}, pd.DataFrame({'col':['A']}))
    mock_load_cohorts.return_value = {} # No cohorts

    json_metrics_path = str(tmp_path / "metrics.json")

    summary = generate_evaluation_report(
        sample_real_df, sample_synthetic_df,
        sdv_metadata_path="dummy_meta.json", # Path used by _load_sdv_metadata mock
        output_json_metrics_path=json_metrics_path
    )

    assert 'full_dataset_evaluation' in summary_metrics # summary_metrics is the return of generate_evaluation_report
    assert summary_metrics['overall_quality_score'] == 0.9
    mock_run_sdv_eval.assert_called_once() # Called for full dataset
    mock_json_dump.assert_called_once() # Check JSON metrics saved
    # args, _ = mock_json_dump.call_args
    # assert args[0]['full_dataset_evaluation']['overall_scores']['sdv_quality_score'] == 0.9
    mock_gen_html.assert_not_called() # No HTML path provided

def test_generate_evaluation_report_with_cohorts(
    mock_json_dump, mock_file_open, mock_gen_html, mock_load_cohorts,
    mock_run_sdv_eval, mock_load_metadata,
    sample_real_df, sample_synthetic_df, sample_metadata_dict, sample_cohort_definitions, tmp_path
):
    """
    Test that `generate_evaluation_report` runs SDV evaluation for the full dataset and each cohort, and writes the HTML report file.
    
    Verifies that the evaluation function is called once per cohort plus the full dataset, and that the HTML report file is opened for writing.
    """
    mock_load_metadata.return_value = SingleTableMetadata.load_from_dict(sample_metadata_dict)
    # Full eval + 2 cohorts
    mock_run_sdv_eval.side_effect = [
        ({'sdv_quality_score': 0.8}, pd.DataFrame({'col':['full']})), # Full
        ({'sdv_quality_score': 0.7}, pd.DataFrame({'col':['c1']})),   # Cohort 1
        ({'sdv_quality_score': 0.6}, pd.DataFrame({'col':['c2']}))    # Cohort 2
    ]
    mock_load_cohorts.return_value = sample_cohort_definitions

    html_report_path = str(tmp_path / "report.html")

    summary = generate_evaluation_report(
        sample_real_df, sample_synthetic_df,
        sdv_metadata_path="dummy_meta.json",
        cohort_definitions_path="dummy_cohorts.json",
        report_html_path=html_report_path
    )
    assert mock_run_sdv_eval.call_count == 3 # Full + 2 cohorts
    # mock_gen_html.assert_called_once() # Placeholder HTML generation
    # Check that the HTML file was at least attempted to be written by placeholder
    mock_file_open.assert_any_call(html_report_path, 'w')


def test_generate_evaluation_report_console_summary(
    mock_json_dump, mock_file_open, mock_gen_html, mock_load_cohorts,
    mock_run_sdv_eval, mock_load_metadata,
    sample_real_df, sample_synthetic_df, sample_metadata_dict, capsys
):
    """
    Test that `generate_evaluation_report` returns a summary dictionary with the overall quality score when no output paths are provided.
    """
    mock_load_metadata.return_value = SingleTableMetadata.load_from_dict(sample_metadata_dict)
    mock_run_sdv_eval.return_value = ({'sdv_quality_score': 0.9123}, pd.DataFrame({'col':['A']}))
    mock_load_cohorts.return_value = {} # No cohorts

    # No output paths provided, so summary should be in return value
    summary = generate_evaluation_report(
        sample_real_df, sample_synthetic_df, sdv_metadata_path="dummy_meta.json"
    )
    assert summary['overall_quality_score'] == 0.9123


def test_generate_evaluation_report_empty_real_df(sample_synthetic_df):
    """
    Test that `generate_evaluation_report` raises an EvaluationError when the real DataFrame is empty.
    """
    with pytest.raises(EvaluationError, match="Real data DataFrame is empty."):
        generate_evaluation_report(pd.DataFrame(), sample_synthetic_df)

# Placeholder test for HTML generation - would need more complex setup with Jinja
@patch('src.synthetic_population_generator.evaluation.json.dump') # To avoid file writing for json
def test_html_report_generation_called(mock_json_dump, sample_real_df, sample_synthetic_df, tmp_path):
    """
    Test that the HTML report generation function is called and writes the expected placeholder content when generating an evaluation report with an HTML output path.
    """
    html_path = str(tmp_path / "report.html")
    # Use a simplified version of generate_evaluation_report's logic for this test
    # We are only testing if _generate_html_report (placeholder) is called

    # Mock _run_sdv_evaluation_on_dfs to return minimal valid data
    with patch('src.synthetic_population_generator.evaluation._run_sdv_evaluation_on_dfs') as mock_run_eval:
        mock_run_eval.return_value = ({'sdv_quality_score': 0.5}, pd.DataFrame())

        # Mock _load_sdv_metadata
        with patch('src.synthetic_population_generator.evaluation._load_sdv_metadata') as mock_load_meta:
            mock_meta_obj = SingleTableMetadata()
            mock_meta_obj.detect_from_dataframe(sample_real_df)
            mock_load_meta.return_value = mock_meta_obj

            # Mock _load_cohort_definitions
            with patch('src.synthetic_population_generator.evaluation._load_cohort_definitions') as mock_load_cohorts:
                mock_load_cohorts.return_value = {} # No cohorts for simplicity

                # Call the function that should eventually call the HTML report generation
                generate_evaluation_report(sample_real_df, sample_synthetic_df, report_html_path=html_path)

                # Verify that the placeholder HTML content was written
                assert os.path.exists(html_path)
                with open(html_path, 'r') as f:
                    content = f.read()
                    assert "<h1>Evaluation Report (Placeholder)</h1>" in content
```
