"""Parse KOLUNTHULOG KL-3 exports using the ordered rules in FORMAT-SPEC.md."""
from __future__ import annotations

import csv
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

from .checksum import kl3_checksum, split_body_and_checksum
from .models import FileResult, Record, Reject

TOKEN = re.compile(r"[0-9]{4}")
GROWER = re.compile(r"[Gg][0-9]{4}")
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)?")
CENT = Decimal("0.01")
TENTH = Decimal("0.1")
LB_TO_KG = Decimal("0.4536")
QTY_RANGE = (Decimal("0.50"), Decimal("120.00"))
FLC_RANGES = {"C": (Decimal("40.0"), Decimal("95.0")),
              "S": (Decimal("30.0"), Decimal("90.0"))}
MOISTURE_RANGE = (Decimal("0.5"), Decimal("20.0"))


def load_growers(path: str | Path) -> dict[str, str]:
    """Read the grower register once, indexed by upper-case grower code."""
    with open(path, encoding="utf-8-sig", newline="") as stream:
        return {row["grower_code"]: row["status"] for row in csv.DictReader(stream)}


def parse_date(text: str) -> str:
    """Accept the two exact device date formats; return ISO YYYY-MM-DD."""
    if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", text):
        fmt = "%d-%m-%Y"
    elif re.fullmatch(r"[0-9]{4}/[0-9]{2}/[0-9]{2}", text):
        fmt = "%Y/%m/%d"
    else:
        raise ValueError(f"Invalid KL-3 date: {text!r}")
    return datetime.strptime(text, fmt).date().isoformat()


def to_decimal(text: str) -> Decimal:
    """Accept ASCII digits with an optional decimal point or comma."""
    if not NUMBER.fullmatch(text):
        raise ValueError(f"Invalid KL-3 number: {text!r}")
    return Decimal(text.replace(",", "."))


def _kilograms(quantity: Decimal, unit: str) -> Decimal:
    if unit == "LB":
        # Preserve exact multiplication for arbitrarily precise input before
        # applying the device's required half-up conversion.
        with localcontext() as context:
            context.prec = max(context.prec, len(quantity.as_tuple().digits) + 5)
            return (quantity * LB_TO_KG).quantize(CENT, rounding=ROUND_HALF_UP)
    return quantity


def _validate_record(line: str, line_no: int, result: FileResult,
                     growers: dict[str, str], seen: set[str]) -> Record | str:
    """Return the first failed rule, or an accepted record."""
    fields = line.split("|")
    # Rules 1 and 2. Never normalize fields before checking the raw checksum.
    if len(fields) != 9:
        return "malformed"
    body, checksum = split_body_and_checksum(line)
    if checksum.upper() != kl3_checksum(body):
        return "bad_checksum"

    # Rule 3: all field formats, including a valid 24-hour time.
    _, token, code, time, qty_text, flc_text, moisture_text, leaf, _ = fields
    if (not TOKEN.fullmatch(token) or not GROWER.fullmatch(code)
            or not TIME.fullmatch(time) or leaf not in FLC_RANGES):
        return "malformed"
    try:
        qty, flc, moisture = map(to_decimal, (qty_text, flc_text, moisture_text))
    except ValueError:
        return "malformed"

    # Rule 4 remembers every token passing rules 1–3, even if a later
    # rule fails or the original accepted record is cancelled.
    if token in seen:
        return "duplicate_token"
    seen.add(token)

    # Rules 5–9, in specification order.
    if code[0] == "g":
        code = code.upper()
    if code not in growers:
        return "unknown_grower"
    if growers[code] == "left":
        return "inactive_grower"
    kg = _kilograms(qty, result.unit)
    if not QTY_RANGE[0] <= kg <= QTY_RANGE[1]:
        return "qty_out_of_range"
    lower, upper = FLC_RANGES[leaf]
    if not lower <= flc <= upper:
        return "flc_out_of_range"
    if not MOISTURE_RANGE[0] <= moisture <= MOISTURE_RANGE[1]:
        return "moisture_out_of_range"

    return Record(
        centre_id=result.centre_id, date=result.date, shift=result.shift,
        token=token, grower_code=code, time=time,
        kg=kg.quantize(CENT, rounding=ROUND_HALF_UP),
        flc=flc.quantize(TENTH, rounding=ROUND_HALF_UP),
        moisture=moisture.quantize(TENTH, rounding=ROUND_HALF_UP),
        leaf="clonal" if leaf == "C" else "seedling",
        source_file=result.source_file, line_no=line_no,
    )


def parse_file(path: str | Path, growers: dict[str, str]) -> FileResult:
    """Parse a file in physical line order without reading the whole file at once."""
    path = Path(path)
    result = FileResult(source_file=path.name)
    seen: set[str] = set()
    # Dict insertion order preserves accepted record order, and cancellation
    # is a constant-time lookup rather than a repeated list scan.
    accepted: dict[str, tuple[Record, str]] = {}
    r_count = 0
    end_count: int | None = None
    first_line = True
    required_headers = {"#CENTRE", "#DATE", "#SHIFT", "#UNIT"}
    headers_seen: set[str] = set()

    # Replace corrupted non-ASCII bytes with a replacement character;
    # the raw checksum/format checks can then reject the affected R line.
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for line_no, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line:
                continue
            if first_line:
                first_line = False
                if line != "#KL3 2.1":
                    raise ValueError(f"{path.name}:{line_no}: expected #KL3 2.1")
                continue
            if line.startswith("#"):
                parts = line.split()
                header = parts[0]
                try:
                    if header == "#CENTRE":
                        result.centre_id = parts[1]
                    elif header == "#DATE":
                        result.date = parse_date(parts[1])
                    elif header == "#SHIFT":
                        result.shift = parts[1]
                        if result.shift not in ("M", "E"):
                            raise ValueError("invalid shift")
                    elif header == "#UNIT":
                        result.unit = parts[1]
                        if result.unit not in ("KG", "LB"):
                            raise ValueError("invalid unit")
                    elif header == "#END":
                        end_count = int(parts[1])
                    if header in required_headers:
                        headers_seen.add(header)
                except (IndexError, ValueError) as exc:
                    raise ValueError(f"{path.name}:{line_no}: invalid {header} header") from exc
                continue

            tag = line.partition("|")[0]
            if tag == "R":
                if not required_headers <= headers_seen:
                    raise ValueError(f"{path.name}:{line_no}: missing required header(s)")
                r_count += 1
                item = _validate_record(line, line_no, result, growers, seen)
                if isinstance(item, str):
                    result.rejects.append(Reject(path.name, line_no, item, line))
                else:
                    accepted[item.token] = (item, line)
            elif tag == "X":
                parts = line.split("|")
                if len(parts) == 3:
                    cancelled = accepted.pop(parts[1], None)
                    if cancelled is not None:
                        record, original = cancelled
                        result.rejects.append(Reject(path.name, record.line_no, "cancelled", original))
            elif "|" in line:
                result.ignored_lines += 1

    if first_line or not required_headers <= headers_seen:
        raise ValueError(f"{path.name}: missing required KL-3 header(s)")
    result.records = [record for record, _ in accepted.values()]
    result.rejects.sort(key=lambda reject: reject.line_no)
    result.truncated = end_count is None
    result.count_mismatch = end_count is not None and end_count != r_count
    return result
