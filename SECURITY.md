# Security policy

OpenPurchaseKit v0.1.0 is a development release. It is intended for local review
of procurement data, not for authorizing payments or making automated audit
decisions. Review findings manually and keep source files and reports protected.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting feature through the repository's
Security tab if it is available. Otherwise, contact the maintainer, Mohamed
Nabel, privately through a
[LinkedIn message](https://www.linkedin.com/in/mohamed-nabel-abdeldayem-b80174a5).
Do not disclose exploitable details in public issues before a fix can be
coordinated.

Please include the affected version, environment, expected and actual behavior,
and a minimal reproducible example using completely synthetic data. Never send
real supplier records, personal information, credentials or customer files.

## Data handling

The tool is designed to process files locally and create separate reports. It
does not require a cloud service. Treat procurement data and generated reports
as sensitive, use a trusted local environment, install dependencies from trusted
sources, and never commit real data to the repository. Git ignore rules are a
convenience, not an access-control mechanism.

No independent security certification is claimed. Security reports and fixes
are reviewed according to their impact and reproducibility.
