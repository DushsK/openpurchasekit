# OpenPurchaseKit development guidance

OpenPurchaseKit is a local-first procurement toolkit. Keep changes within the
discussed issue and preserve the existing Python package layout and MIT license.

- Use Python 3.12+, clear English identifiers, type hints for public functions, and
  the repository's Ruff and pytest configuration.
- Prefer independent, testable tools and small, focused modules. Keep business
  rules independent of any user interface. Avoid new dependencies without a
  demonstrated need.
- Handle monetary values using exact decimal values or explicit integer minor
  units. Do not use binary floating point for financial calculations or silently
  round excess precision.
- Preserve source data. Default to review and reporting rather than destructive
  actions. Validate inputs, handle expected failures, and document limitations.
- Use only synthetic fixtures and authorized code. Never include real supplier
  records, invoices, credentials, production data or private information in
  commits, issues, logs, screenshots or examples.
- Add tests for new behavior, failures and regressions. Run `ruff check .`,
  `ruff format --check .`, and `pytest`; report actual results and untested areas.
- Respect contributor ownership of existing changes. Do not modify unrelated
  files or publish without maintainer authorization.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the contribution workflow and
[SECURITY.md](SECURITY.md) for responsible disclosure.
