import pandas as pd
import json
import logging
from sdv.evaluation import evaluate
from sdv.metadata import SingleTableMetadata
# from jinja2 import Environment, FileSystemLoader # For HTML reporting later
import os
from typing import Tuple, Dict, Any, List

# Assuming utils.py is in the same parent directory
from .utils import filter_dataframe

logger = logging.getLogger(__name__)

class EvaluationError(Exception):
    """Custom exception for errors during the evaluation process."""
    pass

def _load_sdv_metadata(metadata_path: str = None, real_df: pd.DataFrame = None) -> SingleTableMetadata:
    """
    Load SDV metadata from a JSON file or automatically detect it from a provided real DataFrame.
    
    If a metadata file path is given, attempts to load metadata from the file. If loading fails or no path is provided, and a non-empty real DataFrame is available, metadata is auto-detected from the DataFrame. Raises EvaluationError if neither a valid metadata file nor a suitable DataFrame is available.
    
    Returns:
        SingleTableMetadata: The loaded or auto-detected SDV metadata object.
    """
    metadata = SingleTableMetadata()
    if metadata_path:
        try:
            with open(metadata_path, 'r') as f:
                metadata_dict_loaded = json.load(f)
            metadata.load_from_dict(metadata_dict_loaded)
            logger.info(f"Successfully loaded SDV metadata from '{metadata_path}'.")
        except Exception as e:
            logger.error(f"Error loading metadata from {metadata_path}: {e}. Will attempt auto-detection.", exc_info=True)
            # Fallback to auto-detection if file loading fails
            if real_df is not None and not real_df.empty:
                metadata.detect_from_dataframe(data=real_df)
                logger.info("Metadata auto-detected from real_df after error loading file.")
            else:
                raise EvaluationError("Metadata file loading failed and no real_df provided for auto-detection.")
    elif real_df is not None and not real_df.empty:
        metadata.detect_from_dataframe(data=real_df)
        logger.info("SDV metadata auto-detected from real_df.")
    else:
        # This case (no metadata path and no real_df) should ideally be prevented by the caller.
        raise EvaluationError("Cannot determine metadata: No metadata path provided and real_df is missing or empty.")
    return metadata


def _run_sdv_evaluation_on_dfs(
    real_data_subset: pd.DataFrame,
    synthetic_data_subset: pd.DataFrame,
    sdv_metadata: SingleTableMetadata
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    """
    Evaluate the quality of synthetic data against real data subsets using SDV, returning overall and per-column metrics.
    
    Parameters:
        real_data_subset (pd.DataFrame): Subset of the real dataset to evaluate against.
        synthetic_data_subset (pd.DataFrame): Subset of the synthetic dataset to be evaluated.
        sdv_metadata (SingleTableMetadata): Metadata describing the table structure for SDV evaluation.
    
    Returns:
        Tuple[Dict[str, Any], pd.DataFrame]: A tuple containing a dictionary of overall quality scores (with key 'sdv_quality_score') and a DataFrame of per-column evaluation metrics. If either subset is empty or evaluation fails, returns empty results.
    """
    if real_data_subset.empty or synthetic_data_subset.empty:
        logger.warning("One or both data subsets are empty. Skipping SDV evaluation for this subset.")
        return {}, pd.DataFrame()

    overall_scores = {}
    column_details_df = pd.DataFrame()

    try:
        logger.debug(f"Running sdv.evaluation.evaluate (aggregate=True) on subset of size "
                     f"(real: {len(real_data_subset)}, synthetic: {len(synthetic_data_subset)})")
        # For overall score, SDV's QualityReport is more comprehensive
        # For now, let's use evaluate(aggregate=True) as a placeholder for a single score.
        # A more detailed approach would use sdv.reports.QualityReport
        quality_score_series = evaluate(
            synthetic_data_subset,
            real_data_subset,
            metadata=sdv_metadata,
            aggregate=True
        )
        # sdv.evaluate with aggregate=True returns a Series. Let's make it a dict.
        # This often just has one value, the "Quality Score"
        if isinstance(quality_score_series, pd.Series) and not quality_score_series.empty:
            overall_scores['sdv_quality_score'] = quality_score_series.iloc[0]
        elif isinstance(quality_score_series, float): # Sometimes it's just a float
             overall_scores['sdv_quality_score'] = quality_score_series
        else:
            overall_scores['sdv_quality_score'] = None # Or handle as error/warning
            logger.warning(f"sdv.evaluate(aggregate=True) did not return a recognizable score. Type: {type(quality_score_series)}")


        logger.debug("Running sdv.evaluation.evaluate (aggregate=False) for column details.")
        column_details_df = evaluate(
            synthetic_data_subset,
            real_data_subset,
            metadata=sdv_metadata,
            aggregate=False
        )
        logger.debug(f"Column details shape: {column_details_df.shape}")

    except Exception as e:
        logger.error(f"Error during SDV evaluation: {e}", exc_info=True)
        # Return empty results but don't stop the whole process for one cohort
        # The main function can decide if this is critical.

    # Placeholder for more detailed diagnostic scores and figures
    # diagnostic_results = {"Column Shapes": "TODO", "Column Pair Trends": "TODO"}
    # figure_results = {"column_shapes_plots": {}, "correlation_heatmap": None}

    return overall_scores, column_details_df #, diagnostic_results, figure_results


def _load_cohort_definitions(cohort_definitions_path: str = None) -> Dict[str, Any]:
    """
    Load cohort definitions from a JSON file, returning them as a dictionary.
    
    If no file path is provided, returns an empty dictionary. Raises EvaluationError if the file is missing, contains invalid JSON, or does not contain a dictionary.
    """
    if not cohort_definitions_path:
        return {}
    try:
        with open(cohort_definitions_path, 'r') as f:
            cohort_defs = json.load(f)
        if not isinstance(cohort_defs, dict):
            raise EvaluationError("Cohort definitions file must contain a JSON object (dictionary).")
        logger.info(f"Successfully loaded {len(cohort_defs)} cohort definitions from '{cohort_definitions_path}'.")
        return cohort_defs
    except FileNotFoundError:
        raise EvaluationError(f"Cohort definitions file not found: '{cohort_definitions_path}'.")
    except json.JSONDecodeError as e:
        raise EvaluationError(f"Error decoding JSON from cohort definitions file '{cohort_definitions_path}': {e}.")
    except Exception as e:
        raise EvaluationError(f"Unexpected error loading cohort definitions file '{cohort_definitions_path}': {e}.")


def generate_evaluation_report(
    real_df: pd.DataFrame,
    synthetic_df: pd.DataFrame,
    sdv_metadata_path: str = None,
    cohort_definitions_path: str = None,
    report_html_path: str = None,
    output_json_metrics_path: str = None
) -> Dict[str, Any]:
    """
    Generate a comprehensive evaluation report comparing synthetic data to real data using SDV metrics, with optional cohort-based analysis and report outputs.
    
    This function validates input dataframes, loads or auto-detects SDV metadata, and performs a full-dataset evaluation of synthetic data quality. If cohort definitions are provided, it evaluates each cohort separately by filtering both datasets and recording results or reasons for skipping. The function can save detailed metrics to a JSON file and generates a placeholder HTML report if requested. It returns a summary dictionary with the overall quality score and cohort evaluation counts.
    
    Parameters:
        real_df (pd.DataFrame): The real data to use as the reference for evaluation.
        synthetic_df (pd.DataFrame): The synthetic data to be evaluated.
        sdv_metadata_path (str, optional): Path to SDV metadata JSON file. If not provided, metadata is auto-detected from real_df.
        cohort_definitions_path (str, optional): Path to JSON file defining cohorts for subgroup analysis.
        report_html_path (str, optional): Path to save an HTML report (currently a placeholder).
        output_json_metrics_path (str, optional): Path to save detailed evaluation metrics as a JSON file.
    
    Returns:
        Dict[str, Any]: Summary metrics including overall quality score and cohort evaluation counts.
    """
    logger.info("Starting synthetic data evaluation process...")
    if real_df.empty:
        raise EvaluationError("Real data DataFrame is empty.")
    if synthetic_df.empty:
        raise EvaluationError("Synthetic data DataFrame is empty.")

    # 1. Load/Detect SDV Metadata
    sdv_full_metadata = _load_sdv_metadata(sdv_metadata_path, real_df)

    all_metrics = {
        "evaluation_timestamp": pd.Timestamp.now().isoformat(),
        "dataset_info": {
            "real_data_rows": len(real_df),
            "synthetic_data_rows": len(synthetic_df),
            "metadata_source": sdv_metadata_path if sdv_metadata_path else "auto-detected from real_df"
        },
        "full_dataset_evaluation": {},
        "cohort_evaluations": {} # Will be populated if cohort_definitions_path is provided
    }

    # 2. Full Dataset Evaluation
    logger.info("Performing evaluation on the full dataset...")
    full_overall_scores, full_column_details = _run_sdv_evaluation_on_dfs(
        real_df, synthetic_df, sdv_full_metadata
    )
    all_metrics["full_dataset_evaluation"] = {
        "overall_scores": full_overall_scores,
        "column_details": full_column_details.to_dict(orient='records') if not full_column_details.empty else []
        # "diagnostic_reports": full_diagnostics,
        # "figures": full_figures # Paths or base64 once implemented
    }
    logger.info("Full dataset evaluation complete.")

    # 3. Cohort-Specific Evaluations
    cohort_definitions = _load_cohort_definitions(cohort_definitions_path)
    if cohort_definitions:
        logger.info(f"Found {len(cohort_definitions)} cohort definitions. Starting cohort evaluations...")
        for cohort_name, filter_conditions in cohort_definitions.items():
            logger.info(f"Evaluating cohort: '{cohort_name}' with conditions: {filter_conditions}")
            try:
                real_cohort_df = filter_dataframe(real_df, filter_conditions)
                synthetic_cohort_df = filter_dataframe(synthetic_df, filter_conditions)

                if real_cohort_df.empty or synthetic_cohort_df.empty:
                    logger.warning(f"Cohort '{cohort_name}' resulted in an empty subset for real data ({len(real_cohort_df)} rows) "
                                   f"or synthetic data ({len(synthetic_cohort_df)} rows). Skipping evaluation for this cohort.")
                    all_metrics["cohort_evaluations"][cohort_name] = {
                        "status": "skipped",
                        "reason": "Empty data subset after filtering.",
                        "real_data_rows_in_cohort": len(real_cohort_df),
                        "synthetic_data_rows_in_cohort": len(synthetic_cohort_df)
                    }
                    continue

                # Metadata for cohort: For now, assume full metadata is fine.
                # If columns are dropped by filtering (not typical), this might need adjustment.
                cohort_overall_scores, cohort_column_details = _run_sdv_evaluation_on_dfs(
                    real_cohort_df, synthetic_cohort_df, sdv_full_metadata
                )
                all_metrics["cohort_evaluations"][cohort_name] = {
                    "status": "evaluated",
                    "real_data_rows_in_cohort": len(real_cohort_df),
                    "synthetic_data_rows_in_cohort": len(synthetic_cohort_df),
                    "overall_scores": cohort_overall_scores,
                    "column_details": cohort_column_details.to_dict(orient='records') if not cohort_column_details.empty else []
                    # "diagnostic_reports": cohort_diagnostics,
                    # "figures": cohort_figures
                }
                logger.info(f"Evaluation for cohort '{cohort_name}' complete.")

            except Exception as e:
                logger.error(f"Error during evaluation of cohort '{cohort_name}': {e}", exc_info=True)
                all_metrics["cohort_evaluations"][cohort_name] = {
                    "status": "error",
                    "reason": str(e)
                }
    else:
        logger.info("No cohort definitions provided. Skipping cohort-specific evaluation.")

    # 4. Save JSON Metrics (if path provided)
    if output_json_metrics_path:
        try:
            with open(output_json_metrics_path, 'w') as f:
                json.dump(all_metrics, f, indent=2, default=str) # default=str for non-serializable items like Timestamp
            logger.info(f"Detailed evaluation metrics saved to '{output_json_metrics_path}'.")
        except Exception as e:
            logger.error(f"Error saving JSON metrics to '{output_json_metrics_path}': {e}", exc_info=True)
            # Continue even if saving fails, as we might still generate HTML or console output

    # 5. Generate HTML Report (if path provided) - Placeholder for now
    if report_html_path:
        logger.info(f"HTML report generation to '{report_html_path}' is a TODO/placeholder.")
        # _generate_html_report(all_metrics, report_html_path)
        # For now, create a dummy file to indicate it was called
        try:
            with open(report_html_path, 'w') as f:
                f.write("<html><body><h1>Evaluation Report (Placeholder)</h1>")
                f.write("<p>Detailed HTML report generation is pending implementation.</p>")
                f.write("<pre>" + json.dumps(all_metrics, indent=2, default=str) + "</pre>")
                f.write("</body></html>")
            logger.info(f"Placeholder HTML report saved to '{report_html_path}'.")
        except Exception as e:
            logger.error(f"Error saving placeholder HTML report to '{report_html_path}': {e}", exc_info=True)


    # 6. Return summary (e.g., for console output by CLI if no file paths given)
    summary_metrics = {
        "overall_quality_score": all_metrics["full_dataset_evaluation"].get("overall_scores", {}).get("sdv_quality_score")
    }
    if cohort_definitions:
        summary_metrics["cohorts_evaluated_count"] = sum(1 for c in all_metrics["cohort_evaluations"].values() if c.get("status") == "evaluated")
        summary_metrics["cohorts_skipped_count"] = sum(1 for c in all_metrics["cohort_evaluations"].values() if c.get("status") == "skipped")
        summary_metrics["cohorts_error_count"] = sum(1 for c in all_metrics["cohort_evaluations"].values() if c.get("status") == "error")


    logger.info("Evaluation process finished.")
    return summary_metrics

# Placeholder for HTML generation function
# def _generate_html_report(all_metrics: dict, report_html_path: str):
#     # This would use Jinja2 or similar to render a template
#     # For now, just a conceptual placeholder
#     template_dir = os.path.join(os.path.dirname(__file__), 'templates') # Assuming templates are colocated
#     env = Environment(loader=FileSystemLoader(template_dir))
#     try:
#         template = env.get_template('evaluation_report_template.html') # Need to create this template
#         html_content = template.render(metrics=all_metrics)
#         with open(report_html_path, 'w', encoding='utf-8') as f:
#             f.write(html_content)
#         logger.info(f"HTML evaluation report generated at {report_html_path}")
#     except Exception as e:
#         logger.error(f"Failed to generate HTML report: {e}", exc_info=True)
#         # Fallback or just log error
```
