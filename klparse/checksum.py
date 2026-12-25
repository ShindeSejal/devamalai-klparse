"""KL-3 line checksum (see FORMAT-SPEC.md, section 4). This module is complete."""
from __future__ import annotations


def kl3_checksum(body: str) -> str:
    """Return the two-digit upper-case hex checksum of a record body.

    ``body`` is the stripped line without the last ``|`` and the checksum.

    >>> kl3_checksum("R|0001|G0001|10:00|1.00|70.0|4.5|C")
    '38'
    """
    value = 0
    for byte in body.encode("ascii", errors="replace"):
        value ^= byte
    return f"{value:02X}"


def split_body_and_checksum(line: str) -> tuple[str, str]:
    """Split a stripped record line into (body, checksum_field)."""
    body, _, checksum = line.rpartition("|")
    return body, checksum
