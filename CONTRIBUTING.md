# Contributing to populate

populate generates synthetic population data using IPF and SDV-based methods. Read the [README](README.md), [agent development instructions](agents.md), and existing configuration before changing synthesis, data access, or evaluation behavior.

## Before you start

Search existing issues and pull requests before starting, and discuss substantial changes or new dependencies in an issue. Use an issue template when one is offered. For a bug, include the affected commit or version, environment, a minimal reproduction, and expected versus observed behavior; remove sensitive information from logs and screenshots.

## Development and validation

The README documents installation from [requirements.txt](requirements.txt) and [requirements-dev.txt](requirements-dev.txt). [pyproject.toml](pyproject.toml) declares package metadata, style and coverage settings; keep dependency declarations consistent.

The intended checks are the `tests`, `lint`, and `mypy` sessions described in [noxfile.py](noxfile.py) and `agents.md`. Inspect and use the current checkout's task definitions. If a task cannot load or its dependencies cannot be installed, report that failure explicitly rather than treating the check as passed. Preserve existing coverage thresholds.

For algorithm changes, add reproducible synthetic fixtures with known marginals or expected outputs. Cover empty and invalid inputs, random seeds, API failures, and output schemas as relevant. Follow existing type-hint and documentation conventions, and update the changelog and affected usage documentation.

## Pull requests

Work on a focused branch from the current default branch. Open a pull request explaining the problem, the resulting behavior, and any compatibility or data-format changes. Link the relevant issue and complete any existing PR template.

Add focused regression coverage for changed behavior and update affected examples or documentation. Describe the checks actually run, their results, and any checks you could not run. For documentation-only changes, verify links, examples, and rendered formatting. Use the repository's existing checks and review/merge process; preserve required checks and resolve actionable feedback without weakening the checks.

## Security and sensitive information

Follow the [account security policy](https://github.com/edithatogo/.github/blob/main/SECURITY.md). Report vulnerabilities privately through the repository's **Report a vulnerability** option if available; otherwise request a private reporting contact without posting exploit details. Never include credentials, personal information, restricted datasets, or confidential records in issues, commits, fixtures, or diagnostic output.

## Licensing and conduct

The repository's [license](LICENSE) continues to apply. Be respectful and constructive, and follow the [account code of conduct](https://github.com/edithatogo/.github/blob/main/CODE_OF_CONDUCT.md). Preserve attribution and third-party notices. Contribute only material you are entitled to share; resolve unclear permissions before adding third-party content. This guide does not change licensing terms or introduce a CLA or DCO requirement.

## References

- [GitHub contribution guideline conventions](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/setting-guidelines-for-repository-contributors)
- [OpenSSF contribution and quality criteria](https://www.bestpractices.dev/en/criteria)
