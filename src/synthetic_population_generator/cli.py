import click
import logging

from .utils import load_config, setup_logging
from .data_loader import StatsNZAPIClient
from .population_generator import PopulationSynthesizer
import pandas as pd

# It's good practice to get a logger for the CLI module itself.
# The actual setup_logging will be called by each command based on config.
logger = logging.getLogger(__name__)
import json # Moved to top
import yaml # For loading seed parameters YAML

# Make sure IPFSynthesizer is imported
from .ipf_synthesizer import IPFSynthesizer
# Import SeedGenerator
from .seed_generator import SeedGenerator
import yaml # For loading seed parameters YAML
from .data_loader import ABSApiClient, ABSApiClientError # Added ABS imports

@click.group(context_settings=dict(help_option_names=['-h', '--help']))
@click.option('--config-file',
              default='config.yaml',
              help='Path to the YAML configuration file. Default: ./config.yaml',
              type=click.Path(dir_okay=False),
              show_default=True)
@click.option('--log-level',
              default=None,
              help='Override log level from config file. Options: DEBUG, INFO, WARNING, ERROR, CRITICAL.',
              type=click.Choice(['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], case_sensitive=False))
@click.version_option(package_name='synthetic-population-generator', prog_name="populate CLI") # Assuming pyproject.toml name
@click.pass_context
def populate(ctx, config_file, log_level):
    """
    Initializes the populate CLI context by loading configuration and setting up logging.
    
    Loads configuration from the specified YAML file and configures logging based on the provided log level or configuration settings. Prepares the CLI context for use by all subcommands.
    """
    ctx.ensure_object(dict)

    # Load configuration
    config = load_config(config_path=config_file)
    ctx.obj['CONFIG'] = config

    # Determine and setup logging level
    # CLI option for log_level overrides config file, which overrides default in setup_logging()
    final_log_level_str = log_level # From CLI option
    if final_log_level_str is None: # Not set via CLI, try config
        final_log_level_str = config.get("logging", {}).get("level", "INFO")

    setup_logging(log_level_str=final_log_level_str)

    logger.info(f"populate CLI started. Effective log level: {logging.getLogger().getLevelname(logging.getLogger().getEffectiveLevel())}")
    logger.debug(f"Using configuration file: {config_file}")
    logger.debug(f"Loaded config: {config}")

# Import AttributeEnhancer
from .attribute_enhancer import AttributeEnhancer, AttributeEnhancerError
# Import Evaluation components
from .evaluation import generate_evaluation_report, EvaluationError


@populate.command("list-collections")
@click.option('--api-key',
              default=None,
              help='StatsNZ API Key (Ocp-Apim-Subscription-Key). Overrides key from config file.',
              metavar='KEY_STRING')
@click.pass_context
def list_collections(ctx, api_key):
    """
    List available data collections from the StatsNZ OData API root.
    
    Attempts to retrieve and display collections/entities directly from the API's base URL. The output includes each collection's name, kind, and URL if available. If no collections are found or the response is unexpected, a message is shown. For a complete list of queryable collections, users are advised to consult the service's $metadata document.
    """
    config = ctx.obj['CONFIG']

    # Resolve API key: command-line option > config file > None
    final_api_key = api_key if api_key is not None else config.get("statsnz_api", {}).get("api_key")

    logger.info("Attempting to list collections...")
    try:
        client = StatsNZAPIClient(api_key=final_api_key, config=config) # Pass full config for future use
        collections = client.list_collections()

        if collections:
            click.echo("Available collections/entities found at the service root:")
            for i, coll in enumerate(collections):
                name = coll.get('name', 'N/A')
                kind = coll.get('kind', 'N/A')
                url = coll.get('url', 'N/A')
                click.echo(f"  {i+1}. Name: {name:<40} Kind: {kind:<15} URL: {url}")
        else:
            click.echo("No collections listed directly at the service root, or the response structure was unexpected.")
        click.echo(f"\nFor a definitive list of queryable collections (EntitySets), please inspect the $metadata document: "
                   f"{StatsNZAPIClient.STATS_NZ_ODATA_API_BASE_URL}/$metadata") # Access class variable

    except Exception as e:
        logger.error(f"Error listing collections: {e}", exc_info=True)
        click.echo(f"Error: Could not list collections. Check logs for details. Exception: {e}", err=True)

@populate.command("fetch-data")
@click.argument('collection_name', type=str, metavar='COLLECTION_NAME')
@click.option('--output-file', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              help="Path to save the fetched data (CSV format). Example: data/my_data.csv",
              metavar='FILEPATH', show_default=True)
@click.option('--odata-filter', default=None, help="OData $filter query string. Example: \"Year eq 2023 and Region eq 'Auckland'\"", metavar='\"QUERY\"')
@click.option('--odata-select', default=None, help="OData $select query string (comma-separated columns). Example: \"Year,AgeGroup,Value\"", metavar='\"COLUMNS\"')
@click.option('--odata-top', default=None, type=int, help="OData $top query option (number of records to fetch).", metavar='N')
@click.option('--api-key', default=None, help='StatsNZ API Key. Overrides key from config file.', metavar='KEY_STRING')
@click.pass_context
def fetch_data(ctx, collection_name, output_file, odata_filter, odata_select, odata_top, api_key):
    """
    Fetches data from a specified StatsNZ OData collection and saves it as a CSV file.
    
    Parameters:
        collection_name (str): The name of the StatsNZ OData collection to fetch data from.
        output_file (str): Path to the CSV file where the fetched data will be saved.
        odata_filter (str): Optional OData $filter expression to restrict rows.
        odata_select (str): Optional OData $select expression to specify columns.
        odata_top (int): Optional OData $top value to limit the number of rows.
        api_key (str): Optional API key to override the default configuration.
    
    If the query returns data, it is saved to the specified output file in CSV format. If no data is returned, a warning is displayed. Errors during data fetching or saving are logged and reported to the user.
    """
    config = ctx.obj['CONFIG']
    effective_api_key = api_key
    logger.info(f"Executing 'fetch-data' for collection '{collection_name}'. Output: {output_file}")

    odata_query_params = {}
    if odata_filter:
        odata_query_params['$filter'] = odata_filter
    if odata_select:
        odata_query_params['$select'] = odata_select
    if odata_top is not None:
        odata_query_params['$top'] = str(odata_top)

    logger.debug(f"OData query parameters: {odata_query_params if odata_query_params else 'None'}")

    try:
        client = StatsNZAPIClient(api_key=effective_api_key, config=config)
        if client.api_key:
            logger.info("Using API key for data fetching.")
        else:
            logger.info("Fetching data without an API key.")

        click.echo(f"Fetching data from '{collection_name}'...")
        df = client.get_data_from_collection(collection_name, odata_query_params=odata_query_params)

        if not df.empty:
            df.to_csv(output_file, index=False)
            click.secho(f"Successfully fetched {len(df)} rows and saved to '{output_file}'.", fg="green")
        else:
            click.secho(f"No data returned from collection '{collection_name}' with the given parameters.", fg="yellow")

    except Exception as e:
        logger.error(f"An error occurred during 'fetch-data': {e}", exc_info=True)
        click.secho(f"Error: Could not fetch data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)

@populate.command("filter-data")
@click.argument('input_csv_path',
                type=click.Path(exists=True, dir_okay=False, readable=True),
                metavar='INPUT_CSV')
@click.option('--output-file', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              help="Path to save the filtered data (CSV format).",
              metavar='OUTPUT_CSV', show_default=True)
@click.option('--conditions', '-c',
              type=str,
              default=None, # No longer required, one of conditions or conditions_file must be used
              help="JSON string defining filter conditions. Example: '{\"age\":[\">\",18], \"city\":\"Auckland\"}'."
                   " Use either this or --conditions-file.")
@click.option('--conditions-file', '-cf',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              default=None,
              help="Path to a JSON file defining filter conditions. Use either this or --conditions.")
@click.pass_context
def filter_data(ctx, input_csv_path, output_file, conditions, conditions_file):
    """
    Filters rows from a CSV file based on JSON-defined conditions provided either as a string or from a file, and saves the filtered data to a new CSV file.
    
    Conditions can be provided either as a direct JSON string via --conditions or from a JSON file via --conditions-file.
    One of these two options must be provided.

    Parameters:
        input_csv_path (str): Path to the input CSV file to be filtered.
        output_file (str): Path where the filtered CSV will be saved.
        conditions (str, optional): JSON string specifying filter conditions as a dictionary.
        conditions_file (str, optional): Path to a JSON file specifying filter conditions.
    
    The conditions (from string or file) must be a valid JSON object where each key is a column name
    and each value is a filter operation and value (e.g., '{"age": [">", 25]}').
    If the input file is empty or malformed, an empty output file is created or an error is reported.
    """
    if not conditions and not conditions_file:
        msg = "Error: Either --conditions or --conditions-file must be provided."
        logger.error(msg)
        click.secho(msg, fg="red", err=True)
        ctx.exit(1)
    if conditions and conditions_file:
        msg = "Error: Use either --conditions or --conditions-file, not both."
        logger.error(msg)
        click.secho(msg, fg="red", err=True)
        ctx.exit(1)

    logger.info(f"Executing 'filter-data'. Input: {input_csv_path}, Output: {output_file}")
    if conditions:
        logger.info(f"Using conditions from string: {conditions}")
    if conditions_file:
        logger.info(f"Using conditions from file: {conditions_file}")

    conditions_dict = None
    try:
        if conditions_file:
            with open(conditions_file, 'r') as f:
                conditions_dict = json.load(f)
        elif conditions: # conditions string must be present if conditions_file is not
            conditions_dict = json.loads(conditions)

        if not isinstance(conditions_dict, dict):
            # This should ideally be caught by json.load or json.loads if JSON is not an object
            # but as an extra check if it somehow decodes to non-dict.
            raise ValueError("Conditions JSON (from string or file) must decode to a dictionary object.")

    except json.JSONDecodeError as e:
        source = f"file '{conditions_file}'" if conditions_file else "string"
        logger.error(f"Invalid JSON format for conditions from {source}. Error: {e}", exc_info=True)
        click.secho(f"Error: Invalid JSON format for conditions from {source}. Details: {e}", fg="red", err=True)
        ctx.exit(1)
    except FileNotFoundError: # Should be caught by click.Path for conditions_file
        logger.error(f"Conditions file not found: {conditions_file}", exc_info=True)
        click.secho(f"Error: Conditions file '{conditions_file}' not found.", fg="red", err=True)
        ctx.exit(1)
    except ValueError as e: # For our custom dict check or other value errors during loading
        logger.error(f"Error processing conditions: {e}", exc_info=True)
        click.secho(f"Error: {e}", fg="red", err=True)
        ctx.exit(1)


    try:
        click.echo(f"Loading data from '{input_csv_path}'...")
        input_df = pd.read_csv(input_csv_path)
        if input_df.empty:
            if input_df.columns.empty and open(input_csv_path).read(1):
                 click.secho(f"Error: Input data file '{input_csv_path}' seems to be malformed or not a valid CSV.", fg="red", err=True)
                 ctx.exit(1)
            click.secho(f"Warning: Input data file '{input_csv_path}' is empty (no data rows). Output will also be empty.", fg="yellow")
            pd.DataFrame(columns=input_df.columns).to_csv(output_file, index=False)
            click.secho(f"Empty filtered data (with headers if present in input) saved to '{output_file}'.", fg="green")
            return

        click.echo(f"Loaded {len(input_df)} rows from input data.")
        click.echo(f"Applying filter conditions: {conditions_dict}")
        from .utils import filter_dataframe
        filtered_df = filter_dataframe(input_df, conditions_dict)

        click.echo(f"Filtering complete. {len(filtered_df)} rows remaining out of {len(input_df)}.")

        filtered_df.to_csv(output_file, index=False)
        click.secho(f"Filtered data saved to '{output_file}'.", fg="green")

    except pd.errors.EmptyDataError:
        logger.error(f"Input data file is empty or unreadable: {input_csv_path}", exc_info=True)
        click.secho(f"Error: Input data file '{input_csv_path}' is empty or contains no valid CSV data.", fg="red", err=True)
        ctx.exit(1)
    except ValueError as ve:
        logger.error(f"Error during filtering: {ve}", exc_info=True)
        click.secho(f"Error applying filters: {ve}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'filter-data': {e}", exc_info=True)
        click.secho(f"Error: Could not filter data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

@populate.command("fetch-abs-data")
@click.option('--dataflow-id', required=True, type=str, help="ID of the ABS dataflow (e.g., 'ABS_ANNUAL_ERP_ASGS2021').")
@click.option('--output-file', '-o', type=click.Path(dir_okay=False, writable=True, resolve_path=True), required=True,
              help="Path to save the fetched data (CSV format).")
@click.option('--agency-id', default="ABS", show_default=True, type=str, help="Agency ID for the dataflow.")
@click.option('--series-key', default="all", show_default=True, type=str,
              help="Series key to filter dimensions (e.g., 'AUS.MALE.15-19'). Use 'all' for all series.")
@click.option('--start-period', type=str, help="Start period for data (e.g., '2020', '2021-Q1', '2022-06').")
@click.option('--end-period', type=str, help="End period for data.")
@click.option('--updated-after', type=str, help="Filter for data updated after a date (YYYY-MM-DD).")
@click.option('--first-n-observations', type=int, help="Return only the first N observations.")
@click.option('--last-n-observations', type=int, help="Return only the last N observations.")
@click.option('--dimension-at-observation', default="AllDimensions", show_default=True, type=str,
              help="Specifies how dimensions are represented, 'AllDimensions' for flat CSV.")
@click.option('--detail', default="dataonly", show_default=True, type=str,
              help="Level of detail: 'dataonly', 'serieskeysonly', 'full'.")
@click.option('--output-format', '-fmt', type=click.Choice(['csv', 'json'], case_sensitive=False),
              default='csv', show_default=True, help="Desired output format (csv or json).")
@click.pass_context
def fetch_abs_data(ctx, dataflow_id, output_file, agency_id, series_key,
                   start_period, end_period, updated_after,
                   first_n_observations, last_n_observations,
                   dimension_at_observation, detail, output_format):
    """
    Fetches data from a specified Australian Bureau of Statistics (ABS) dataflow.
    """
    config = ctx.obj['CONFIG']
    logger.info(f"Executing 'fetch-abs-data' for dataflow '{dataflow_id}'. Output: {output_file}, Format: {output_format}")

    abs_query_params = {}
    if start_period: abs_query_params['startPeriod'] = start_period
    if end_period: abs_query_params['endPeriod'] = end_period
    if updated_after: abs_query_params['updatedAfter'] = updated_after
    if first_n_observations is not None: abs_query_params['firstNObservations'] = first_n_observations
    if last_n_observations is not None: abs_query_params['lastNObservations'] = last_n_observations
    if dimension_at_observation: abs_query_params['dimensionAtObservation'] = dimension_at_observation
    if detail: abs_query_params['detail'] = detail

    # The 'format' and 'labels' params for CSV are handled by ABSApiClient.get_data based on output_format.

    logger.debug(f"ABS query parameters: {abs_query_params if abs_query_params else 'None'}")

    try:
        abs_client = ABSApiClient(config=config)

        click.echo(f"Fetching data from ABS dataflow '{dataflow_id}', series key '{series_key}'...")
        df = abs_client.get_data(
            dataflow_id=dataflow_id,
            series_key=series_key,
            agency_id=agency_id,
            query_params=abs_query_params,
            output_format=output_format
        )

        if not df.empty:
            if output_format == 'csv':
                df.to_csv(output_file, index=False)
                click.secho(f"Successfully fetched {len(df)} rows and saved to '{output_file}' as CSV.", fg="green")
            elif output_format == 'json':
                # If get_data returns a DataFrame for JSON (e.g. from a simple list of records)
                # For now, get_data for JSON might raise NotImplementedError or return a less structured DataFrame.
                # This part assumes a DataFrame is returned; if raw JSON dict, adjust saving.
                try:
                    df.to_json(output_file, orient='records', indent=2)
                    click.secho(f"Successfully fetched data and saved to '{output_file}' as JSON.", fg="green")
                except AttributeError: # If df is not a DataFrame (e.g. raw dict from basic JSON parsing)
                     with open(output_file, 'w') as f:
                        json.dump(df, f, indent=2) # df is actually json_data here
                     click.secho(f"Successfully fetched JSON data and saved to '{output_file}'.", fg="green")

        else:
            click.secho(f"No data returned from dataflow '{dataflow_id}' with the given parameters.", fg="yellow")

    except ABSApiClientError as abs_e:
        logger.error(f"ABS API Client error: {abs_e}", exc_info=True)
        click.secho(f"Error fetching data from ABS: {abs_e}", fg="red", err=True)
        ctx.exit(1)
    except NotImplementedError as nie: # Specifically for JSON parsing not implemented
        logger.error(f"Functionality not implemented: {nie}", exc_info=True)
        click.secho(f"Error: {nie}. Consider using CSV format for now.", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'fetch-abs-data': {e}", exc_info=True)
        click.secho(f"Error: Could not fetch ABS data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)


@populate.command("synthesize")
@click.argument('input_path',
                type=click.Path(exists=True, dir_okay=False, readable=True),
                metavar='INPUT_CSV_PATH')
@click.option('--output-file', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              help="Path to save the generated synthetic data (CSV format).",
              metavar='FILEPATH', show_default=True)
@click.option('--num-rows', '-n',
              type=int,
              required=True,
              help="Number of synthetic rows/records to generate.",
              metavar='N')
@click.option('--metadata-path',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              default=None,
              help="Path to a JSON file containing SDV metadata. If not provided, metadata will be auto-detected by SDV.",
              metavar='METADATA_JSON_PATH', show_default=True)
@click.option('--model-name', '-m',
              type=click.Choice(['FAST_ML', 'GaussianCopula', 'CTGAN', 'TVAE'], case_sensitive=False),
              default='FAST_ML',
              help="Name of the SDV synthesizer model to use.",
              show_default=True)
@click.option('--model-kwargs', type=str, default=None,
              help="JSON string of keyword arguments for the SDV model constructor (e.g., '{\"epochs\": 100}'). "
                   "Ensure proper escaping if providing directly on the command line.")
@click.pass_context
def synthesize(ctx, input_path, output_file, num_rows, metadata_path, model_name, model_kwargs):
    """
    Generate a synthetic dataset from real data using an SDV model.
    
    Loads real data from a CSV file, optionally applies user-provided metadata, and fits the specified SDV synthesizer model with optional model keyword arguments. Produces a synthetic dataset with the requested number of rows and saves it to the specified output CSV file.
    
    Parameters:
        input_path (str): Path to the input CSV file containing real data.
        output_file (str): Path to save the generated synthetic CSV data.
        num_rows (int): Number of synthetic rows to generate.
        metadata_path (str or None): Optional path to a JSON file specifying metadata for the synthesizer. If not provided, metadata is auto-detected.
        model_name (str): Name of the SDV model to use for synthesis.
        model_kwargs (str or None): Optional JSON string of keyword arguments for the SDV model constructor.
    """
    logger.info(f"Executing 'synthesize'. Input: {input_path}, Output: {output_file}, Model: {model_name}, Rows: {num_rows}, Metadata: {metadata_path if metadata_path else 'Auto-detect'}") # Added model_name to log

    try:
        click.echo(f"Loading real data from '{input_path}'...")
        real_data_df = pd.read_csv(input_path)
        if real_data_df.empty:
            click.secho(f"Error: Input data file '{input_path}' is empty.", fg="red", err=True)
            return # Or raise click.Abort()

        click.echo(f"Loaded {len(real_data_df)} rows from input data.")

        metadata_dict = None
        if metadata_path:
            click.echo(f"Loading metadata from '{metadata_path}'...")
            try:
                # Ensure json is imported
                import json # Moved import here, or ideally at top of file
                with open(metadata_path, 'r') as f:
                    metadata_dict = json.load(f)
                click.echo("Metadata loaded successfully.")
            except Exception as e:
                logger.error(f"Error loading metadata JSON from {metadata_path}: {e}", exc_info=True)
                click.secho(f"Error: Could not load or parse metadata file '{metadata_path}'. Exception: {e}", fg="red", err=True)
                return
        else:
            click.echo("No metadata file provided. SDV will attempt to auto-detect metadata.")

        # Pass model_name to the synthesizer. model_kwargs could be added later.
        parsed_model_kwargs = {}
        if model_kwargs:
            try:
                parsed_model_kwargs = json.loads(model_kwargs)
                if not isinstance(parsed_model_kwargs, dict):
                    raise ValueError("--model-kwargs must be a JSON object/dictionary.")
                logger.info(f"Using model_kwargs: {parsed_model_kwargs}")
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON string for --model-kwargs: {model_kwargs}. Error: {e}", exc_info=True)
                click.secho(f"Error: Invalid JSON format for --model-kwargs. Details: {e}", fg="red", err=True)
                ctx.exit(1)
            except ValueError as e: # Catch our custom error
                logger.error(str(e), exc_info=True)
                click.secho(f"Error: {e}", fg="red", err=True)
                ctx.exit(1)

        synthesizer = PopulationSynthesizer(
            metadata_dict=metadata_dict, # Will be None if not loaded
            model_name=model_name,
            model_kwargs=parsed_model_kwargs
        )

        click.echo(f"Fitting SDV model ({model_name}) to the data... (This may take some time)")
        synthesizer.fit(real_data_df) # metadata_dict is not passed here, relies on constructor or auto-detect within fit
        click.secho("SDV model fitting complete.", fg="green")

        click.echo(f"Generating {num_rows} synthetic rows using {model_name} model...")
        synthetic_df = synthesizer.sample(num_rows=num_rows)
        click.secho(f"Synthetic data generation complete ({len(synthetic_df)} rows generated).", fg="green")

        synthetic_df.to_csv(output_file, index=False)
        click.secho(f"Synthetic data saved to '{output_file}'.", fg="green")

    except FileNotFoundError:
        logger.error(f"Input data file not found: {input_path}", exc_info=True) # Should be caught by click.Path exists=True
        click.secho(f"Error: Input data file '{input_path}' not found.", fg="red", err=True)
    except pd.errors.EmptyDataError:
        logger.error(f"Input data file is empty: {input_path}", exc_info=True)
        click.secho(f"Error: Input data file '{input_path}' is empty or unreadable.", fg="red", err=True)
    except Exception as e:
        logger.error(f"An error occurred during 'synthesize': {e}", exc_info=True)
        click.secho(f"Error: Could not synthesize data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)


@populate.command("synthesize-ipf")
@click.option('--seed-csv', type=click.Path(exists=True, dir_okay=False, readable=True), required=True,
              help="Path to the seed microdata CSV file.")
@click.option('--constraint-csv', '-cc', type=click.Path(exists=True, dir_okay=False, readable=True),
              multiple=True, required=True, help="Path to a constraint table CSV file. Can be used multiple times.")
@click.option('--constraint-keys', '-ck', type=str, multiple=True, required=True,
              help="Comma-separated list of key column names from seed_csv for each constraint table, in order. "
                   "Example: -ck 'age_grp,sex' -ck 'region'")
@click.option('--constraint-values', '-cv', type=str, multiple=True, required=True,
              help="Name of the value column in each constraint table, in order. Example: -cv target_pop -cv hh_count")
@click.option('--output-file', '-o', type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True, help="Path to save the IPF-generated synthetic population (CSV).")
@click.option('--num-rows', '-n', type=int, required=True, help="Number of synthetic rows to generate.")
@click.option('--max-iterations', type=int, default=100, show_default=True, help="Max iterations for IPF.")
@click.option('--tolerance', type=float, default=1e-4, show_default=True, help="Convergence tolerance for IPF.")
@click.option('--total-pop-target', type=float, default=None, help="Optional target total population to scale weights to.")
@click.pass_context
def synthesize_ipf(ctx, seed_csv, constraint_csv, constraint_keys, constraint_values,
                   output_file, num_rows, max_iterations, tolerance, total_pop_target):
    """
                   Generate a synthetic population using Iterative Proportional Fitting (IPF) based on seed microdata and one or more constraint tables.
                   
                   Loads a seed dataset and multiple constraint tables, applies IPF to fit the seed data to the constraints, and outputs a synthetic population of the specified size to a CSV file. Each constraint table must have corresponding key columns and a value column, with the order of keys and values matching the order of constraint tables.
                   
                   Parameters:
                       seed_csv (str): Path to the seed microdata CSV file.
                       constraint_csv (list of str): Paths to one or more constraint table CSV files.
                       constraint_keys (list of str): Comma-separated column names (per constraint) used as keys for matching constraints.
                       constraint_values (list of str): Column names (per constraint) containing the target values.
                       output_file (str): Path to save the generated synthetic population CSV.
                       num_rows (int): Number of synthetic records to generate.
                       max_iterations (int): Maximum number of IPF iterations.
                       tolerance (float): Convergence tolerance for IPF.
                       total_pop_target (int or None): Optional total population target for scaling.
                   
                   Raises:
                       Exits the CLI with an error message if input files are missing, empty, or if the number of constraints, keys, and values do not match.
                   """
    logger.info(f"Executing 'synthesize-ipf'. Seed: {seed_csv}, Constraints: {len(constraint_csv)} tables, Output: {output_file}")

    if not (len(constraint_csv) == len(constraint_keys) == len(constraint_values)):
        msg = "Error: The number of --constraint-csv, --constraint-keys, and --constraint-values options must match."
        logger.error(msg)
        click.secho(msg, fg="red", err=True)
        ctx.exit(1)

    parsed_constraint_keys = []
    for k_str in constraint_keys:
        keys = [k.strip() for k in k_str.split(',')]
        if not all(keys): # Check for empty strings after split if k_str was just "," or had empty parts
            msg = f"Error: Invalid format in --constraint-keys '{k_str}'. Column names cannot be empty."
            logger.error(msg)
            click.secho(msg, fg="red", err=True)
            ctx.exit(1)
        parsed_constraint_keys.append(keys)

    logger.debug(f"Parsed constraint keys: {parsed_constraint_keys}")
    logger.debug(f"Constraint value columns: {constraint_values}")

    try:
        click.echo(f"Loading seed data from '{seed_csv}'...")
        seed_df = pd.read_csv(seed_csv)
        if seed_df.empty:
            click.secho(f"Error: Seed data file '{seed_csv}' is empty.", fg="red", err=True)
            ctx.exit(1)
        click.echo(f"Loaded {len(seed_df)} seed records.")

        constraint_dfs = []
        for i, c_path in enumerate(constraint_csv):
            click.echo(f"Loading constraint table {i+1} from '{c_path}'...")
            c_df = pd.read_csv(c_path)
            if c_df.empty:
                click.secho(f"Error: Constraint data file '{c_path}' is empty.", fg="red", err=True)
                ctx.exit(1)
            constraint_dfs.append(c_df)
            click.echo(f"Loaded {len(c_df)} rows from constraint table {i+1}.")

        click.echo("Initializing IPF Synthesizer...")
        ipf_synth = IPFSynthesizer(
            seed_df=seed_df,
            constraint_dfs=constraint_dfs,
            constraint_keys=parsed_constraint_keys,
            constraint_value_cols=list(constraint_values),
            max_iterations=max_iterations, # Direct CLI options take precedence
            tolerance=tolerance,           # Direct CLI options take precedence
            total_population_target=total_pop_target,
            config=ctx.obj['CONFIG'] # Pass the global config for default IPF params
        )

        click.echo("Running IPF fitting process... (This may take some time)")
        ipf_synth.fit()
        if ipf_synth.converged_:
            click.secho(f"IPF process converged in {ipf_synth.iterations_done_} iterations.", fg="green")
        else:
            click.secho(f"IPF process did not converge within {ipf_synth.max_iterations} iterations.", fg="yellow")

        click.echo(f"Sampling {num_rows} synthetic records...")
        synthetic_df = ipf_synth.sample(num_rows)
        click.secho(f"Synthetic data generation complete ({len(synthetic_df)} rows generated).", fg="green")

        synthetic_df.to_csv(output_file, index=False)
        click.secho(f"IPF-generated synthetic population saved to '{output_file}'.", fg="green")

    except FileNotFoundError as e: # Should be caught by click.Path for seed/constraints
        logger.error(f"File not found: {e.filename}", exc_info=True)
        click.secho(f"Error: File not found - {e.filename}", fg="red", err=True)
        ctx.exit(1)
    except pd.errors.EmptyDataError as e:
        # This might be redundant if individual file checks are robust
        logger.error(f"A CSV file is empty or unreadable: {e}", exc_info=True)
        click.secho(f"Error: A CSV file is empty or unreadable. Please check input files.", fg="red", err=True)
        ctx.exit(1)
    except ValueError as ve: # Catch ValueErrors from IPFSynthesizer init or fit
        logger.error(f"ValueError during IPF synthesis: {ve}", exc_info=True)
        click.secho(f"Error during IPF setup or execution: {ve}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'synthesize-ipf': {e}", exc_info=True)
        click.secho(f"Error: Could not complete IPF synthesis. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

@populate.command("generate-seed")
@click.option('--parameters', '-p',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              help="Path to the YAML file defining seed generation parameters.",
              metavar='PARAMS_YAML_PATH')
@click.option('--output-seed', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              help="Path to save the generated seed data CSV file.",
              metavar='OUTPUT_CSV_PATH')
@click.option('--num-rows', '-n',
              type=int,
              default=None, # Default is None, will take from params file if not given
              help="Number of seed records to generate. Overrides 'num_rows' in the parameters file.",
              metavar='N')
@click.pass_context
def generate_seed(ctx, parameters, output_seed, num_rows):
    """
    Generate seed microdata as a CSV file using column parameters defined in a YAML configuration.
    
    Loads column definitions, data types, and distributions from a YAML file, then generates synthetic seed data with the specified or overridden number of rows and saves it to the provided output path. Handles YAML parsing errors, file issues, and generation errors with user-friendly messages.
    """
    logger.info(f"Executing 'generate-seed'. Parameters file: {parameters}, Output: {output_seed}, Num_rows override: {num_rows if num_rows is not None else 'N/A'}")

    try:
        click.echo(f"Loading seed parameters from '{parameters}'...")
        try:
            with open(parameters, 'r') as f:
                params_config = yaml.safe_load(f)
            if not params_config:
                click.secho(f"Error: Parameters file '{parameters}' is empty or not valid YAML.", fg="red", err=True)
                ctx.exit(1)
            click.echo("Seed parameters loaded successfully.")
        except yaml.YAMLError as ye:
            logger.error(f"Error parsing seed parameters YAML file '{parameters}': {ye}", exc_info=True)
            click.secho(f"Error: Could not parse YAML from '{parameters}'. Details: {ye}", fg="red", err=True)
            ctx.exit(1)
        except Exception as e:
            logger.error(f"Error reading seed parameters file '{parameters}': {e}", exc_info=True)
            click.secho(f"Error: Could not read parameters file '{parameters}'. Details: {e}", fg="red", err=True)
            ctx.exit(1)

        # Initialize SeedGenerator
        click.echo("Initializing SeedGenerator...")
        seed_gen = SeedGenerator(params_config=params_config)

        # Generate data (CLI num_rows overrides config if provided)
        final_num_rows = num_rows if num_rows is not None else seed_gen.num_rows
        click.echo(f"Generating {final_num_rows} seed data records...")

        synthetic_seed_df = seed_gen.generate_seed_data(num_rows=final_num_rows) # Pass override if present

        if synthetic_seed_df.empty and final_num_rows > 0:
             click.secho(f"Warning: Seed generation resulted in an empty DataFrame despite requesting {final_num_rows} rows.", fg="yellow")

        # Save to CSV
        synthetic_seed_df.to_csv(output_seed, index=False)
        click.secho(f"Successfully generated {len(synthetic_seed_df)} seed records and saved to '{output_seed}'.", fg="green")

    except FileNotFoundError: # Should be caught by click.Path for parameters file
        logger.error(f"Parameters file not found: {parameters}", exc_info=True)
        click.secho(f"Error: Parameters file '{parameters}' not found.", fg="red", err=True)
        ctx.exit(1)
    except ValueError as ve: # Catch ValueErrors from SeedGenerator init or generate
        logger.error(f"ValueError during seed generation: {ve}", exc_info=True)
        click.secho(f"Error during seed generation setup or execution: {ve}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'generate-seed': {e}", exc_info=True)
        click.secho(f"Error: Could not generate seed data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

@populate.command("combine-datasets")
@click.option('--input-file', '-i',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              multiple=True, required=True,
              help="Path to an input CSV file to combine. Use this option multiple times for multiple files.",
              metavar='INPUT_CSV')
@click.option('--output-file', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              help="Path to save the combined data CSV file.",
              metavar='OUTPUT_CSV')
@click.option('--add-source-column', type=str, default=None,
              help="Optional. If provided, add a new column with this name, indicating the 0-based "
                   "index of the input file for each row (e.g., 'source_id').")
# Add other pd.concat options if needed, e.g., --join (outer, inner), --sort
@click.pass_context
def combine_datasets(ctx, input_file, output_file, add_source_column):
    """
    Combine multiple CSV files into a single CSV by vertical concatenation.
    
    Each input file is loaded as a DataFrame and combined. If --add-source-column is used,
    a new column is added indicating the origin of each row based on the input file's order (0-indexed).
    Missing values are filled with NaN where columns do not align. Files with no columns are skipped.
    The resulting combined dataset is saved to the specified output file.
    """
    logger.info(f"Executing 'combine-datasets'. Inputs: {len(input_file)} files, Output: {output_file}, Source Column: {add_source_column if add_source_column else 'No'}")

    if len(input_file) < 1:
        click.secho("Error: At least one input file must be provided for combining.", fg="red", err=True)
        ctx.exit(1)

    try:
        dfs_to_combine = []
        click.echo(f"Loading {len(input_file)} dataset(s) for combination...")
        for i, _file_path in enumerate(input_file):
            click.echo(f"  Loading file {i+1}: '{_file_path}'")
            try:
                df = pd.read_csv(_file_path)
                if df.empty and df.columns.empty: # Truly empty or unparseable to get columns
                    if open(_file_path).read(1): # File has content but pandas couldn't parse columns
                        logger.warning(f"Input file '{_file_path}' might be malformed or not a CSV. Skipping.")
                        click.secho(f"Warning: Skipping file '{_file_path}' as it might be malformed or not a CSV.", fg="yellow")
                        continue
                    else: # File is 0 bytes or just whitespace pandas ignores
                        logger.warning(f"Input file '{_file_path}' is empty. Skipping.")
                        click.secho(f"Warning: Skipping empty file '{_file_path}'.", fg="yellow")
                        continue
                elif df.empty and not df.columns.empty: # Has headers but no data rows
                    logger.warning(f"Input file '{_file_path}' has headers but no data rows. It will be included in the combination (potentially affecting dtypes if it's the first).")
                dfs_to_combine.append(df)
            except pd.errors.EmptyDataError:
                logger.warning(f"Input file '{_file_path}' is empty or contains no valid CSV data. Skipping.")
                click.secho(f"Warning: Skipping empty or invalid CSV file '{_file_path}'.", fg="yellow")
                continue
            except Exception as e_read:
                logger.error(f"Error reading input file '{_file_path}': {e_read}", exc_info=True)
                click.secho(f"Error: Could not read file '{_file_path}'. Skipping. Details: {e_read}", fg="red", err=True)
                continue


        if not dfs_to_combine:
            click.secho("Error: No valid DataFrames to combine after attempting to load input files.", fg="red", err=True)
            ctx.exit(1)

        from .utils import combine_dataframes # Ensure it's imported

        click.echo(f"Combining {len(dfs_to_combine)} loaded dataset(s)...")
        combined_df = combine_dataframes(dfs_to_combine, source_column_name=add_source_column)

        if combined_df.empty and any(not df.empty for df in dfs_to_combine):
            click.secho("Warning: Combined DataFrame is empty, though some input files may have had data.", fg="yellow")

        combined_df.to_csv(output_file, index=False)
        click.secho(f"Successfully combined datasets into '{output_file}' ({len(combined_df)} rows).", fg="green")

    except Exception as e:
        logger.error(f"An unexpected error occurred during 'combine-datasets': {e}", exc_info=True)
        click.secho(f"Error: Could not combine datasets. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

@populate.command("enhance-attributes")
@click.option('--input-pop',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              metavar='INPUT_CSV_PATH',
              help="Path to the base input population CSV file (e.g., output from IPF).")
@click.option('--config', '-cfg',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              metavar='SDV_ENHANCE_CONFIG_YAML',
              help="Path to the YAML configuration file defining SDV model settings, "
                   "base columns for fitting, and attributes to synthesize.")
@click.option('--output-pop', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              required=True,
              metavar='OUTPUT_CSV_PATH',
              help="Path to save the output CSV file with enhanced attributes.")
@click.pass_context
def enhance_attributes(ctx, input_pop, config, output_pop):
    """
    Enhances an existing population dataset by synthesizing additional attributes or
    re-synthesizing existing ones using SDV models.

    This command takes a base population CSV (e.g., from IPF), and a YAML
    configuration file that specifies:
    1. Which columns from the base population to use for fitting an SDV model.
    2. Which columns to synthesize (these can be new columns or existing ones to be overwritten).
    3. SDV model settings (model name and keyword arguments).

    The output is a new CSV file containing the original population with the
    newly synthesized/enhanced attributes.
    """
    logger.info(f"Executing 'enhance-attributes'. Input population: {input_pop}, Config: {config}, Output: {output_pop}")

    try:
        click.echo(f"Loading base population from '{input_pop}'...")
        base_pop_df = pd.read_csv(input_pop)
        if base_pop_df.empty:
            click.secho(f"Error: Input population file '{input_pop}' is empty.", fg="red", err=True)
            ctx.exit(1)
        click.echo(f"Loaded {len(base_pop_df)} records from base population.")

        click.echo(f"Initializing AttributeEnhancer with config '{config}'...")
        enhancer = AttributeEnhancer(base_pop_df=base_pop_df, config_path=config)

        click.echo("Starting attribute enhancement process... (This may take some time for complex SDV models)")
        enhanced_df = enhancer.enhance()
        click.secho("Attribute enhancement process complete.", fg="green")

        enhanced_df.to_csv(output_pop, index=False)
        click.secho(f"Enhanced population data saved to '{output_pop}'.", fg="green")

    except FileNotFoundError as e: # Should be caught by click.Path for input_pop/config
        logger.error(f"File not found: {e.filename}", exc_info=True)
        click.secho(f"Error: File not found - {e.filename}", fg="red", err=True)
        ctx.exit(1)
    except pd.errors.EmptyDataError as e:
        logger.error(f"Input population file '{input_pop}' is empty or unreadable: {e}", exc_info=True)
        click.secho(f"Error: Input population file '{input_pop}' is empty or contains no valid CSV data.", fg="red", err=True)
        ctx.exit(1)
    except AttributeEnhancerError as ae_err:
        logger.error(f"AttributeEnhancerError: {ae_err}", exc_info=True)
        click.secho(f"Error during attribute enhancement: {ae_err}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'enhance-attributes': {e}", exc_info=True)
        click.secho(f"Error: Could not enhance attributes. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

@populate.command("evaluate")
@click.option('--real-data',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True, metavar='REAL_DATA_CSV',
              help="Path to the CSV file containing the real (ground truth) data.")
@click.option('--synthetic-data',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True, metavar='SYNTHETIC_DATA_CSV',
              help="Path to the CSV file containing the synthetic data to be evaluated.")
@click.option('--metadata', '-m',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              default=None, metavar='SDV_METADATA_JSON',
              help="Optional path to an SDV metadata JSON file corresponding to the real data. "
                   "If not provided, metadata will be auto-detected.")
@click.option('--cohort-definitions', '-cd',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              default=None, metavar='COHORT_DEF_JSON',
              help="Optional path to a JSON file defining cohorts for targeted evaluation. "
                   "Format: a dictionary where keys are cohort names and values are filter condition dicts.")
@click.option('--report-html', '-rh',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              default=None, metavar='HTML_REPORT_PATH',
              help="Optional path to save the detailed evaluation report as an HTML file.")
@click.option('--output-json-metrics', '-ojm',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              default=None, metavar='JSON_METRICS_PATH',
              help="Optional path to save all computed evaluation metrics as a JSON file.")
@click.pass_context
def evaluate(ctx, real_data, synthetic_data, metadata, cohort_definitions,
             report_html, output_json_metrics):
    """
    Evaluates the quality of synthetic data against real data using SDV metrics.

    Compares a synthetic dataset to a real dataset, optionally using provided SDV
    metadata. It can generate an HTML report with detailed metrics and visualizations,
    save raw metrics to a JSON file, and perform cohort-specific evaluations if
    cohort definitions are provided. If no output file paths are specified, a summary
    of key overall scores is printed to the console.
    """
    logger.info(f"Executing 'evaluate'. Real data: {real_data}, Synthetic data: {synthetic_data}")
    if metadata: logger.info(f"Using metadata file: {metadata}")
    if cohort_definitions: logger.info(f"Using cohort definitions file: {cohort_definitions}")
    if report_html: logger.info(f"HTML report will be saved to: {report_html}")
    if output_json_metrics: logger.info(f"JSON metrics will be saved to: {output_json_metrics}")

    try:
        click.echo("Loading real data...")
        real_df = pd.read_csv(real_data)
        if real_df.empty:
            click.secho(f"Error: Real data file '{real_data}' is empty.", fg="red", err=True)
            ctx.exit(1)

        click.echo("Loading synthetic data...")
        synthetic_df = pd.read_csv(synthetic_data)
        if synthetic_df.empty:
            click.secho(f"Error: Synthetic data file '{synthetic_data}' is empty.", fg="red", err=True)
            ctx.exit(1)

        click.echo("Starting data evaluation process...")
        summary_metrics = generate_evaluation_report(
            real_df=real_df,
            synthetic_df=synthetic_df,
            sdv_metadata_path=metadata, # Pass path, evaluation module handles loading
            cohort_definitions_path=cohort_definitions, # Pass path
            report_html_path=report_html,
            output_json_metrics_path=output_json_metrics
        )

        if not report_html and not output_json_metrics:
            click.echo("\n--- Evaluation Summary ---")
            if summary_metrics.get("overall_quality_score") is not None:
                click.echo(f"Overall SDV Quality Score: {summary_metrics['overall_quality_score']:.4f}")
            else:
                click.echo("Overall SDV Quality Score: Not available (check logs for details).")

            if "cohorts_evaluated_count" in summary_metrics:
                click.echo(f"Cohorts Evaluated: {summary_metrics['cohorts_evaluated_count']}")
            if "cohorts_skipped_count" in summary_metrics and summary_metrics['cohorts_skipped_count'] > 0:
                click.echo(f"Cohorts Skipped (due to empty data): {summary_metrics['cohorts_skipped_count']}")
            if "cohorts_error_count" in summary_metrics and summary_metrics['cohorts_error_count'] > 0:
                click.echo(f"Cohorts with Evaluation Errors: {summary_metrics['cohorts_error_count']}")
            click.echo("\nFor detailed metrics, use --report-html and/or --output-json-metrics options.")

        click.secho("Evaluation process finished successfully.", fg="green")

    except FileNotFoundError as e: # Should be caught by click.Path for main data/config files
        logger.error(f"File not found: {e.filename}", exc_info=True)
        click.secho(f"Error: File not found - {e.filename}", fg="red", err=True)
        ctx.exit(1)
    except pd.errors.EmptyDataError as e: # If files become empty after initial check by Click
        logger.error(f"One of the data files is empty or unreadable: {e}", exc_info=True)
        click.secho(f"Error: A data file is empty or contains no valid CSV data. Details: {e}", fg="red", err=True)
        ctx.exit(1)
    except EvaluationError as eval_err:
        logger.error(f"EvaluationError: {eval_err}", exc_info=True)
        click.secho(f"Error during evaluation: {eval_err}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'evaluate': {e}", exc_info=True)
        click.secho(f"Error: Could not complete evaluation. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)


if __name__ == '__main__':
    # This allows running the CLI directly using `python -m synthetic_population_generator.cli`
    # or for development purposes.
    # The `setup_logging` is called within the `populate` group context now.
    populate()

# --- New Command: compare-data ---
from .comparison import compare_columns as compare_columns_util # Import the comparison function

def format_comparison_results_text(results: dict) -> str:
    """
    Format column comparison results into a readable text report.
    """
    output_lines = ["\n--- Column Comparison Report ---"]

    for col_name, data in results.items():
        output_lines.append(f"\nColumn: '{col_name}' (Comparison Type: {data.get('comparison_type', 'N/A')})")
        output_lines.append("-" * (len(col_name) + 30)) # Dynamic underline

        metrics1 = data.get('df1_metrics', {})
        metrics2 = data.get('df2_metrics', {})

        # Print Dtypes first
        dtype1 = metrics1.get('dtype', 'N/A')
        dtype2 = metrics2.get('dtype', 'N/A')
        output_lines.append(f"  DataType          : {dtype1:<15} (File1) | {dtype2:<15} (File2)")


        if 'error' in metrics1:
            output_lines.append(f"  File 1 Metrics    : {metrics1['error']}")
        else:
            # Determine all unique metric keys from both, excluding 'dtype' and 'error'
            metric_keys = sorted(list(set(metrics1.keys()) | set(metrics2.keys()) - {'dtype', 'error'}))

            max_key_len = max(len(k) for k in metric_keys) if metric_keys else 10 # Default length

            for key in metric_keys:
                val1_str = str(metrics1.get(key, "N/A"))
                val2_str = str(metrics2.get(key, "N/A"))
                output_lines.append(f"  {key:<{max_key_len}} : {val1_str:<15} (File1) | {val2_str:<15} (File2)")

        # If only df2 had an error and df1 didn't (so keys might not be populated from df2_metrics)
        if 'error' in metrics2 and 'error' not in metrics1 :
             output_lines.append(f"  File 2 Metrics    : {metrics2['error']}")


    output_lines.append("\n--- End of Report ---")
    return "\n".join(output_lines)

@populate.command("compare-data")
@click.option('--file1',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              help="Path to the first CSV file for comparison (e.g., baseline or real data).")
@click.option('--file2',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              help="Path to the second CSV file for comparison (e.g., synthetic data).")
@click.option('--columns', '-cols',
              type=str,
              required=True,
              help="Comma-separated list of column names to compare. Example: 'Age,Income,City'")
# Future: Add --output-format (text, json, csv), --output-file options
@click.pass_context
def compare_data(ctx, file1, file2, columns):
    """
    Compare specified columns between two CSV files and display summary statistics side by side.
    
    Loads two CSV datasets and computes key summary metrics for the given columns, allowing evaluation of similarities or differences between datasets (e.g., real vs. synthetic data). Results are formatted for human-readable output. Handles empty files and malformed input gracefully.
    
    Parameters:
        file1 (str): Path to the first CSV file.
        file2 (str): Path to the second CSV file.
        columns (str): Comma-separated list of column names to compare.
    """
    logger.info(f"Executing 'compare-data'. File1: {file1}, File2: {file2}, Columns: {columns}")

    try:
        cols_list = [col.strip() for col in columns.split(',') if col.strip()]
        if not cols_list:
            click.secho("Error: No valid column names provided in --columns option.", fg="red", err=True)
            ctx.exit(1)

        logger.debug(f"Columns to compare: {cols_list}")

        click.echo(f"Loading data from File 1: '{file1}'...")
        df1 = pd.read_csv(file1)
        click.echo(f"Loading data from File 2: '{file2}'...")
        df2 = pd.read_csv(file2)

        if df1.empty and df2.empty:
            click.secho("Warning: Both input files are empty. No comparison to perform.", fg="yellow")
            return
        elif df1.empty:
            click.secho(f"Warning: File 1 ('{file1}') is empty.", fg="yellow")
        elif df2.empty:
            click.secho(f"Warning: File 2 ('{file2}') is empty.", fg="yellow")

        click.echo("Performing column comparison...")
        comparison_results = compare_columns(df1, df2, cols_list)

        # Format and print results
        formatted_output = format_comparison_results_text(comparison_results)
        click.echo(formatted_output)

        # logger.debug(f"Raw comparison results: {json.dumps(comparison_results, indent=2, default=str)}")


    except FileNotFoundError as e: # Should be caught by click.Path exists=True
        logger.error(f"File not found: {e.filename}", exc_info=True)
        click.secho(f"Error: File not found - {e.filename}", fg="red", err=True)
        ctx.exit(1)
    except pd.errors.EmptyDataError as e:
        # This can happen if a file exists but is truly empty (0 bytes) or unparseable as CSV
        logger.error(f"Pandas EmptyDataError: {e} for one of the files.", exc_info=True)
        click.secho(f"Error: One of the input files is empty or not valid CSV. Details: {e}", fg="red", err=True)
        ctx.exit(1)
    except ValueError as ve:
        logger.error(f"ValueError during data comparison: {ve}", exc_info=True)
        click.secho(f"Error during data comparison: {ve}", fg="red", err=True)
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'compare-data': {e}", exc_info=True)
        click.secho(f"Error: Could not compare data. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)

# --- New Command: plot-column ---
from . import visualization as vis
import matplotlib.pyplot as plt

@populate.command("plot-column")
@click.option('--input-file', '-i',
              type=click.Path(exists=True, dir_okay=False, readable=True),
              required=True,
              help="Path to the input CSV data file.")
@click.option('--column-name', '-c',
              type=str,
              required=True,
              help="Name of the column to plot.")
@click.option('--plot-type', '-pt',
              type=click.Choice(['hist', 'bar', 'kde'], case_sensitive=False),
              default='hist', show_default=True,
              help="Type of plot to generate.")
@click.option('--output-file', '-o',
              type=click.Path(dir_okay=False, writable=True, resolve_path=True),
              default=None,
              help="Path to save the plot image. If not provided, plot will be shown interactively (requires GUI backend).")
@click.option('--title', '-t', default=None, type=str, help="Custom title for the plot.")
@click.option('--bins', default=30, show_default=True, type=int, help="Number of bins (for histogram).")
@click.option('--normalize/--no-normalize', default=True, show_default=True, help="Normalize bar plot (proportions vs. counts).")
@click.pass_context
def plot_column(ctx, input_file, column_name, plot_type, output_file, title, bins, normalize):
    """
    Generate and display/save a plot for a specified column from a CSV file.
    """
    logger.info(f"Executing 'plot-column'. File: {input_file}, Column: {column_name}, Type: {plot_type}, Output: {output_file if output_file else 'Display'}")

    try:
        click.echo(f"Loading data from '{input_file}'...")
        df = pd.read_csv(input_file)
        if df.empty:
            click.secho(f"Warning: Input file '{input_file}' is empty. Cannot generate plot.", fg="yellow")
            return

        if column_name not in df.columns:
            click.secho(f"Error: Column '{column_name}' not found in '{input_file}'.", fg="red", err=True)
            ctx.exit(1)

        series_to_plot = df[column_name]
        click.echo(f"Generating {plot_type} plot for column '{column_name}'...")

        fig = None
        plot_title = title if title else f"{plot_type.capitalize()} of {column_name}"

        if plot_type == 'hist':
            fig = vis.plot_histogram_comparison(series1=series_to_plot, column_name=column_name, bins=bins, title=plot_title, save_path=output_file if output_file else None)
        elif plot_type == 'bar':
            fig = vis.plot_categorical_bar_comparison(series1=series_to_plot, column_name=column_name, title=plot_title, normalize=normalize, save_path=output_file if output_file else None)
        elif plot_type == 'kde':
            fig = vis.plot_kde_comparison(series1=series_to_plot, column_name=column_name, title=plot_title, save_path=output_file if output_file else None)

        if fig and not output_file:
            try:
                plt.show()
                click.echo("Plot displayed. Close plot window to continue.")
            except Exception as e: # Catch errors if plt.show() fails (e.g. no GUI backend)
                logger.error(f"Could not display plot interactively: {e}", exc_info=True)
                click.secho(f"Warning: Could not display plot. Your environment might not support GUI output for plots. "
                            f"Consider using the --output-file option to save the plot. Error: {e}", fg="yellow")
        elif output_file:
            click.secho(f"Plot saved to '{output_file}'.", fg="green")

        if fig: # Close the figure to free memory, especially if not shown or saved by vis function itself
             plt.close(fig)


    except FileNotFoundError: # Should be caught by click.Path
        logger.error(f"Input file not found: {input_file}", exc_info=True)
        click.secho(f"Error: Input file '{input_file}' not found.", fg="red", err=True)
        ctx.exit(1)
    except pd.errors.EmptyDataError:
        logger.error(f"Input file '{input_file}' is empty or unreadable.", exc_info=True)
        click.secho(f"Error: Input file '{input_file}' is empty or contains no valid CSV data.", fg="red", err=True)
        ctx.exit(1)
    except KeyError: # Already handled above, but as a safeguard
        logger.error(f"Column '{column_name}' not found in '{input_file}'.", exc_info=True)
        click.secho(f"Error: Column '{column_name}' not found.", fg="red", err=True) # Redundant due to above check
        ctx.exit(1)
    except Exception as e:
        logger.error(f"An unexpected error occurred during 'plot-column': {e}", exc_info=True)
        click.secho(f"Error: Could not generate plot. Check logs for details. Error: {e}", fg="red", err=True)
        ctx.exit(1)
```
