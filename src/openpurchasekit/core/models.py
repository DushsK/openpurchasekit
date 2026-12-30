"""Data transferred between readers, checks and reports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceRow:
    """One nonblank source row, its mapped cell text and any reading problem."""

    number: int
    values: dict[str, str | None]
    error: str = ""
