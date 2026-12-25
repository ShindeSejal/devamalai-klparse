"""Data classes shared by the parser and the command-line tool. This module is complete."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

REJECT_REASONS = (
    "malformed",
    "bad_checksum",
    "duplicate_token",
    "unknown_grower",
    "inactive_grower",
    "qty_out_of_range",
    "flc_out_of_range",
    "moisture_out_of_range",
    "cancelled",
)


@dataclass
class Record:
    """One accepted bag of green leaf."""

    centre_id: str
    date: str          # ISO format, e.g. "2026-11-14"
    shift: str         # "M" or "E"
    token: str         # 4 characters, e.g. "0007"
    grower_code: str   # upper case, e.g. "G0315"
    time: str          # "HH:MM"
    kg: Decimal        # after unit conversion, 2 decimal places
    flc: Decimal       # fine leaf count %, 1 decimal place
    moisture: Decimal  # surface moisture %, 1 decimal place
    leaf: str          # "clonal" or "seedling"
    source_file: str   # file name only, e.g. "C03_2026-11-14_M.kl3"
    line_no: int       # 1-based physical line number in the file

    def to_json_dict(self) -> dict:
        """The exact shape of one line in collections.jsonl."""
        return {
            "centre_id": self.centre_id,
            "date": self.date,
            "shift": self.shift,
            "token": self.token,
            "grower_code": self.grower_code,
            "time": self.time,
            "kg": float(self.kg),
            "flc": float(self.flc),
            "moisture": float(self.moisture),
            "leaf": self.leaf,
            "source_file": self.source_file,
            "line_no": self.line_no,
        }


@dataclass
class Reject:
    """One rejected or cancelled line."""

    source_file: str
    line_no: int
    reason: str        # one of REJECT_REASONS
    raw_line: str      # the stripped line text

    def to_row(self) -> list:
        return [self.source_file, self.line_no, self.reason, self.raw_line]


@dataclass
class FileResult:
    """Everything the parser learned from one export file."""

    source_file: str
    centre_id: str = ""
    date: str = ""
    shift: str = ""
    unit: str = "KG"
    records: list[Record] = field(default_factory=list)
    rejects: list[Reject] = field(default_factory=list)
    ignored_lines: int = 0
    truncated: bool = False
    count_mismatch: bool = False
