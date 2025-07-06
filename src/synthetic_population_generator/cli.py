import click
import logging

from .utils import load_config, setup_logging
from .data_loader import StatsNZAPIClient
from .population_generator import PopulationSynthesizer
import pandas as pd

# It's good practice to get a logger for the CLI module itself.
# The actual setup_logging will be called by each command based on config.
logger = logging.getLogger(__name__)
import json


# Make sure IPFSynthesizer is imported
from .ipf_synthesizer import IPFSynthesizer
# Import SeedGenerator
from .seed_generator import SeedGenerator
import yaml # For loading seed parameters YAML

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
@click.version_option(package_name='synthetic-population-generator', prog_name="PopuLate CLI") # Assuming pyproject.toml name
@click.pass_context
def populate(ctx, config_file, log_level):
    """
    PopuLate: A CLI tool for generating synthetic populations.

    This tool facilitates fetching data from sources like Statistics New Zealand (StatsNZ)
    and generating synthetic datasets using the Synthetic Data Vault (SDV) library.

    Use --config-file to specify a custom configuration path.
    Use --log-level to set logging verbosity for the current command.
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

    logger.info(f"PopuLate CLI started. Effective log level: {logging.getLogger().getLevelname(logging.getLogger().getEffectiveLevel())}")
    logger.debug(f"Using configuration file: {config_file}")
    logger.debug(f"Loaded config: {config}")


@populate.command("list-collections")
@click.option('--api-key',
              default=None,
              help='StatsNZ API Key (Ocp-Apim-Subscription-Key). Overrides key from config file.',
              metavar='KEY_STRING')
@click.pass_context
def list_collections(ctx, api_key):
    """
    Lists available data collections from the StatsNZ OData API root.

    This command attempts to retrieve a list of collections directly from the API's
    base URL (typically https://api.stats.govt.nz/opendata/v1). The reliability and
    format of this list can vary by OData service.

    For a definitive list of queryable collections (EntitySets), you should always
    refer to the service's $metadata document (e.g., <SERVICE_ROOT>/$metadata).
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
    Fetches data from a specified StatsNZ OData COLLECTION_NAME and saves it to OUTPUT_FILE.

    COLLECTION_NAME is the name of the dataset as found in the StatsNZ OData service (see $metadata).

    OData parameters ($filter, $select, $top) can be used to refine the query.
    It is highly recommended to use $top for initial exploration or $filter to limit results
    from large collections.

    Example:

      populate fetch-data DPEEstimatesAndProjections -o data/population_estimates.csv \\
          --odata-top 1000 --odata-filter "Year eq 2023 and Sex eq 'Female'" \\
          --odata-select "Year,Age,PopulationCount,Region"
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
              required=True,
              help="JSON string defining filter conditions. "
                   "Example: '{\"age\":[\">\",18], \"city\":\"Auckland\"}'")
@click.pass_context
def filter_data(ctx, input_csv_path, output_file, conditions):
    """
    Filters rows from an INPUT_CSV based on specified CONDITIONS.

    CONDITIONS must be a valid JSON string.
    See 'utils.filter_dataframe' docstring or API docs for the condition format.

    Example:

      populate filter-data input.csv -o filtered.csv -c '{"age": [">", 25], "income": ["<=", 60000]}'
    """
    logger.info(f"Executing 'filter-data'. Input: {input_csv_path}, Output: {output_file}, Conditions: {conditions}")

    try:
        click.echo(f"Loading data from '{input_csv_path}'...")
        input_df = pd.read_csv(input_csv_path)
        if input_df.empty:
            # Check if the file itself was empty or just had no data rows but headers
            if input_df.columns.empty and open(input_csv_path).read(1): # File has content but no headers
                 click.secho(f"Error: Input data file '{input_csv_path}' seems to be malformed or not a valid CSV.", fg="red", err=True)
                 ctx.exit(1) # Exit with error code

            click.secho(f"Warning: Input data file '{input_csv_path}' is empty (no data rows). Output will also be empty.", fg="yellow")
            # Create an empty output file, preserving headers if they existed
            pd.DataFrame(columns=input_df.columns).to_csv(output_file, index=False)
            click.secho(f"Empty filtered data (with headers if present in input) saved to '{output_file}'.", fg="green")
            return

        click.echo(f"Loaded {len(input_df)} rows from input data.")

        try:
            conditions_dict = json.loads(conditions)
            if not isinstance(conditions_dict, dict):
                raise ValueError("Conditions JSON string must decode to a dictionary.")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON string for conditions: {conditions}. Error: {e}", exc_info=True)
            click.secho(f"Error: Invalid JSON format for --conditions value. Details: {e}", fg="red", err=True)
            ctx.exit(1)
        except ValueError as e: # For our custom check
            logger.error(f"Conditions must be a dictionary. Provided: {conditions_dict}", exc_info=True)
            click.secho(f"Error: --conditions must be a JSON object (dictionary). Details: {e}", fg="red", err=True)
            ctx.exit(1)

        click.echo(f"Applying filter conditions: {conditions_dict}")
        from .utils import filter_dataframe # filter_dataframe is already in .utils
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
# TODO: Add --model-kwargs option (e.g., as JSON string) later if complex model params needed via CLI.
@click.pass_context
def synthesize(ctx, input_path, output_file, num_rows, metadata_path, model_name):
    """
    Generates a synthetic population from an INPUT_CSV_PATH file using SDV.

    The INPUT_CSV_PATH should point to a CSV file containing the real data to model.

    If --metadata-path is not provided, SDV will attempt to auto-detect the metadata
    (column types, etc.) from the input data. For best results, providing well-defined
    metadata is often recommended.

    Example:

      populate synthesize path/to/real_data.csv -o path/to/synthetic_data.csv -n 1000

      populate synthesize real_data.csv -o synth_data.csv -n 500 --metadata-path my_metadata.json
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
        synthesizer = PopulationSynthesizer(
            metadata_dict=metadata_dict, # Will be None if not loaded
            model_name=model_name
            # model_kwargs={} # Placeholder for future CLI option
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
    Generates a synthetic population using Iterative Proportional Fitting (IPF).

    Requires a seed microdata CSV, and one or more constraint table CSVs.
    For each constraint table, you must specify the corresponding key columns
    (from the seed data) and the name of the column containing target values.
    The order of -ck and -cv options must match the order of -cc options.

    Example:

      populate synthesize-ipf --seed seed.csv \\
        -cc age_sex_constraints.csv -ck "age_group,sex" -cv "total" \\
        -cc region_constraints.csv -ck "region" -cv "target_pop" \\
        -o ipf_population.csv -n 10000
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
    Generates seed microdata based on column parameters defined in a YAML file.

    The PARAMETERS_YAML_PATH should point to a YAML file specifying column names,
    data types (sdtypes), distributions, and other generation parameters.
    See documentation for the expected format of this YAML file.

    Example:

      populate generate-seed -p config/seed_parameters.yaml -o data/generated_seed.csv -n 5000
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
# Add other pd.concat options if needed, e.g., --join (outer, inner), --sort
@click.pass_context
def combine_datasets(ctx, input_file, output_file):
    """
    Combines multiple CSV datasets (e.g., synthetic cohorts) into a single CSV file.

    Datasets are concatenated vertically. Assumes column alignment or handles
    misalignment by creating NaNs (default pandas.concat behavior).

    Example:

      populate combine-datasets -i cohort1.csv -i cohort2.csv -o combined_population.csv
    """
    logger.info(f"Executing 'combine-datasets'. Inputs: {input_file}, Output: {output_file}")

    if len(input_file) < 1: # Should be caught by required=True if it was for a single instance, but good for multiple
        click.secho("Error: At least one input file must be provided for combining.", fg="red", err=True)
        ctx.exit(1)

    try:
        dfs_to_combine = []
        click.echo(f"Loading {len(input_file)} dataset(s) for combination...")
        for i,_file_path in enumerate(input_file):
            click.echo(f"  Loading file {i+1}: '{_file_path}'")
            df = pd.read_csv(_file_path)
            if df.empty and not (df.columns.empty and open(_file_path).read(1)): # Check if it's just empty rows vs truly empty/malformed
                 logger.warning(f"Input file '{_file_path}' contains no data rows (it might only have headers or be malformed). It will be included as such if it has columns, or skipped if it has no columns.")
                 if df.columns.empty : # if no columns, it's likely not a valid CSV for concat
                     click.secho(f"Warning: Input file '{_file_path}' is empty or has no columns, skipping.", fg="yellow")
                     continue # Skip this df
            dfs_to_combine.append(df)

        if not dfs_to_combine:
            click.secho("Error: No valid DataFrames to combine after loading input files.", fg="red", err=True)
            ctx.exit(1)

        from .utils import combine_dataframes # Ensure it's imported

        click.echo(f"Combining {len(dfs_to_combine)} loaded dataset(s)...")
        combined_df = combine_dataframes(dfs_to_combine) # Uses default ignore_index=True, sort=False

        if combined_df.empty and any(not df.empty for df in dfs_to_combine):
            # This case should ideally not happen if combine_dataframes works as expected
            # unless all inputs were empty DFs with columns.
            click.secho("Warning: Combined DataFrame is empty, though some input files may have had data.", fg="yellow")

        combined_df.to_csv(output_file, index=False)
        click.secho(f"Successfully combined datasets into '{output_file}' ({len(combined_df)} rows).", fg="green")

    except Exception as e:
        logger.error(f"An unexpected error occurred during 'combine-datasets': {e}", exc_info=True)
        click.secho(f"Error: Could not combine datasets. Check logs for details.", fg="red", err=True)
        click.echo(f"Exception: {type(e).__name__}: {e}", err=True)
        ctx.exit(1)


if __name__ == '__main__':
    # This allows running the CLI directly using `python -m synthetic_population_generator.cli`
    # or for development purposes.
    # The `setup_logging` is called within the `populate` group context now.
    populate()

# --- New Command: compare-data ---
from .comparison import compare_columns # Import the comparison function

def format_comparison_results_text(results: dict) -> str:
    """Formats the comparison results into a human-readable text block."""
    output_lines = ["\n--- Column Comparison Report ---"]

    for col_name, data in results.items():
        output_lines.append(f"\nColumn: '{col_name}' (Type: {data.get('type', 'N/A')})")
        output_lines.append("-" * (len(col_name) + 18)) # Dynamic underline

        metrics1 = data.get('df1_metrics', {})
        metrics2 = data.get('df2_metrics', {})

        if 'error' in metrics1 and metrics1.get('status') != "N/A": # status N/A is default, error is specific
            output_lines.append(f"  File 1: {metrics1['error']}")
        if 'error' in metrics2 and metrics2.get('status') != "N/A":
            output_lines.append(f"  File 2: {metrics2['error']}")

        # Determine all unique metric keys from both, preferring df1_metrics if no errors
        # and then df2_metrics if no errors.
        metric_keys = []
        if 'error' not in metrics1:
            metric_keys.extend(k for k in metrics1.keys() if k not in metric_keys and k != 'status' and k != 'error')
        if 'error' not in metrics2:
            metric_keys.extend(k for k in metrics2.keys() if k not in metric_keys and k != 'status' and k != 'error')

        # Fallback if both have errors but different keys (unlikely with current structure but robust)
        if not metric_keys and ('error' in metrics1 or 'error' in metrics2):
            if 'error' in metrics1 and metrics1.get('status') != "N/A":
                 metric_keys.extend(k for k in metrics1.keys() if k not in metric_keys and k != 'status')
            if 'error' in metrics2 and metrics2.get('status') != "N/A":
                 metric_keys.extend(k for k in metrics2.keys() if k not in metric_keys and k != 'status')


        if not metric_keys and data.get('type') == 'not_found': # If column not found in either
             pass # Error messages already added

        elif not metric_keys:
            output_lines.append("  No metrics available for comparison (column might be missing or types incompatible).")


        max_key_len = max(len(k) for k in metric_keys) if metric_keys else 0

        for key in sorted(metric_keys): # Sort for consistent output
            val1_str = str(metrics1.get(key, "N/A"))
            val2_str = str(metrics2.get(key, "N/A"))
            output_lines.append(f"  {key:<{max_key_len}} : {val1_str:<15} (File1) | {val2_str:<15} (File2)")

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
    Compares specified columns between two CSV datasets (file1 and file2).

    Calculates and displays key summary statistics for numerical and categorical
    columns side-by-side. This helps in evaluating the similarity between
    the two datasets, for instance, a real dataset and a synthetic one.

    Example:

      populate compare-data --file1 real_data.csv --file2 synthetic_data.csv --columns "Age,Region,Income"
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
```
