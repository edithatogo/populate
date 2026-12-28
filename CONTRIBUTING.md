# Contributing to `populate`

- Keep `crates/populate-core` minimal, deterministic, and domain-agnostic.
- Run `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D
  warnings`, and `cargo test --workspace` before opening a PR.
- Keep all GitHub Actions pinned to full 40-character commit SHAs and use
  Renovate (`renovate.json`) rather than Dependabot.
- Legacy Python files under `src/` remain untouched until Stage A parity
  receipts pass (see `conductor/tracks/rust_contract_core_20261223/`).

## Maintenance on the public repository

The owner can run **Local agent maintenance** on `main`. Use a public
issue, PR or Conductor task and start with the default preview. Inspect the
patch and run the checks above. To request a fresh candidate branch, turn
off `dry_run` and turn on `allow_write_branch`. The job checks Rust formatting
and the JSON contracts. It cannot approve or merge a PR. Open a normal PR
for the reviewed branch and repeat the checks on its actual commit.

**Contract schemas** covers every PR and wakes the read-only conflict
check alongside **Rust maintenance**. Run **Offline AI security** manually
only after provisioning the dedicated runner and image. The regular privacy
and standards checks still run on PRs. Keep research data out of prompts
and patches.
