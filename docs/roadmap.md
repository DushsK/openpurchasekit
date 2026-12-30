# Project roadmap

## v0.1.0 — Invoice Checker

Local file import for CSV and Excel, explicit validation, explainable candidate
grouping, exact decimal values and exportable review reports. CLI and Python API.

## Proposed future modules

| Area | Example contribution |
| --- | --- |
| Spend analysis | Group spend by supplier, category or period without mixing currencies |
| Supplier performance | Compute delivery lead time and on-time rate with explicit date rules |
| PO reconciliation | Compare purchase order and invoice quantities and prices |
| Invoice checking | Additional review rules, with evidence and false-positive tests |
| Reporting | Accessible report formatting and examples |

The roadmap is intentionally not a complete ERP. No automatic payment, accounting
posting, supplier portal, or cloud upload is planned for the initial release.
GUI work is deferred until the Python interfaces and their acceptance tests are
stable.

Suggested issue labels after repository creation: `good first issue`,
`help wanted`, `new-tool`, `bug`, `documentation`, and `enhancement`.
