import nox
import os

# Default Python versions to test against
PYTHON_VERSIONS = ["3.8", "3.9", "3.10", "3.11", "3.12"]
LINT_PATHS = ["src", "tests", "noxfile.py"]

# Determine if running in GitHub Actions
CI_ENVIRONMENT = "GITHUB_ACTIONS" in os.environ

nox.options.sessions = ["lint", "mypy", "tests"]


@nox.session(python=PYTHON_VERSIONS[-1]) # Run linting with the latest Python version
def lint(session):
    """
    Run code quality linters on the codebase using flake8 and black in check mode.
    """
    session.install("flake8", "black")
    session.run("flake8", *LINT_PATHS)
    session.run("black", "--check", *LINT_PATHS)

@nox.session(python=PYTHON_VERSIONS[-1])
def format(session):
    """
    Formats code in the specified paths using Black.
    """
    session.install("black")
    session.run("black", *LINT_PATHS)

@nox.session(python=PYTHON_VERSIONS)
def mypy(session):
    """
    Run the mypy static type checker on the synthetic_population_generator source directory across all specified Python versions.
    
    Installs required type stubs and project dependencies before running type checks.
    """
    session.install("mypy", "pandas-stubs", "requests-stubs") # Add stubs for libraries
    session.install("-r", "requirements.txt")
    # It's often better to install project dependencies if mypy needs to understand them
    # session.install(".") # This would install the current project
    session.run("mypy", "src/synthetic_population_generator")


@nox.session(python=PYTHON_VERSIONS)
def tests(session):
    """
    Run the test suite using pytest with all required dependencies installed.
    
    Installs both runtime and development dependencies, then executes pytest. Additional arguments can be passed to pytest via the session.
    """
    session.install("-r", "requirements.txt")
    session.install("-r", "requirements-dev.txt") # pytest, pytest-cov, requests-mock
    # If your project is installable, you might do:
    # session.install(".[dev]")

    # For local development, you might want to install the package itself
    # session.install("-e", ".")

    session.run("pytest", *session.posargs) # Pass extra arguments to pytest


@nox.session(python=PYTHON_VERSIONS[-1])
def docs(session):
    """
    Builds the project's HTML documentation using Sphinx if the configuration file exists.
    
    Skips documentation generation if `docs/conf.py` is missing.
    """
    session.install("-r", "requirements-dev.txt") # For Sphinx and theme
    session.install("-r", "requirements.txt") # For autodoc to import the package
    session.install(".") # Install the package itself so Sphinx can find it

    # Check if docs directory and conf.py exist
    if not os.path.exists("docs/conf.py"):
        session.log("Skipping docs build: docs/conf.py not found. Run `sphinx-quickstart` in `docs` folder.")
        return

    session.run("sphinx-build", "docs", "docs/_build/html")

@nox.session(python=PYTHON_VERSIONS[-1])
def coverage(session):
    """
    Generate a code coverage report and HTML output, enforcing a minimum coverage threshold of 80%.
    
    Assumes that tests have already been run with coverage enabled.
    """
    session.install("coverage")
    session.run("coverage", "report", "--fail-under=80") # Example: fail if below 80%
    session.run("coverage", "html")
    session.log(f"Coverage HTML report: file://{os.path.abspath('htmlcov/index.html')}")

# Example for pre-commit, if you use it
# @nox.session(python=PYTHON_VERSIONS[-1])
# def pre_commit_hooks(session):
#     """Run pre-commit hooks."""
#     session.install("pre-commit")
#     session.run("pre-commit", "run", "--all-files")


if CI_ENVIRONMENT:
    # In CI, we might want to ensure black formatting is strictly applied
    nox.options.sessions.insert(0, "format_check") # Add a format check session for CI

    @nox.session(python=PYTHON_VERSIONS[-1], name="format_check")
    def format_check(session):
        """
        Checks code formatting using Black in check and diff mode, intended for use in continuous integration environments.
        """
        session.install("black")
        session.run("black", "--check", "--diff", *LINT_PATHS)

# To run a specific session: nox -s tests
# To run with a specific python version: nox -s tests --python 3.9
# To list sessions: nox -l
```
