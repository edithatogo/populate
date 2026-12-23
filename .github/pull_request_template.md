# Pull request

## Summary

- Summarize the problem, change, and resulting behavior.

## Verification

- [ ] `cargo fmt --all --check`
- [ ] `cargo clippy --workspace --all-targets -- -D warnings`
- [ ] `cargo test --workspace`
- [ ] JSON schemas & `.github/repository-standards.json` validated

## Guardrails

- [ ] No secrets, personal identifiers, or unverified legacy `src/` removal.
