"""Synthetic, independent examples for the specification's edge cases."""
from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from pathlib import Path

from klparse import kl3_checksum, parse_file
from klparse.__main__ import run
from klparse.parser import parse_date, to_decimal

GROWERS = {"G0001": "active", "G0002": "left"}


def record(token="0001", grower="G0001", time="10:00", qty="12.40",
           flc="70.0", moisture="4.5", leaf="C"):
    body = f"R|{token}|{grower}|{time}|{qty}|{flc}|{moisture}|{leaf}"
    return f"{body}|{kl3_checksum(body)}"


def export_text(lines, *, unit="KG", date="14-11-2026", end=True,
                count=None, shift="M"):
    if count is None:
        count = sum(line.split("|", 1)[0] == "R" for line in lines)
    header = ["#KL3 2.1", "#CENTRE C01 TEST", f"#DATE {date}", f"#SHIFT {shift}",
              f"#UNIT {unit}", "#FW 2.1.4", "#OPERATOR OP-01"]
    return "\n".join(header + list(lines) + ([f"#END {count:04d}"] if end else [])) + "\n"


class FormatRuleTests(unittest.TestCase):
    def parse(self, lines, *, bom=False, crlf=False, **kwargs):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "unrelated_filename.kl3"
            content = export_text(lines, **kwargs)
            if crlf:
                content = content.replace("\n", "\r\n")
            path.write_bytes(content.encode("utf-8-sig" if bom else "utf-8"))
            return parse_file(path, GROWERS)

    def test_comma_decimals(self):
        r = self.parse([record(qty="12,40", flc="70,5", moisture="4,5")])
        self.assertEqual((r.records[0].kg, r.records[0].flc, r.records[0].moisture),
                         (Decimal("12.40"), Decimal("70.5"), Decimal("4.5")))

    def test_lb_conversion_before_range_validation(self):
        r = self.parse([record(qty="200.00"), record(token="0002", qty="300")], unit="LB")
        self.assertEqual(r.records[0].kg, Decimal("90.72"))
        self.assertEqual([x.reason for x in r.rejects], ["qty_out_of_range"])

    def test_lb_round_half_up(self):
        r = self.parse([record(qty="6.25")], unit="LB")
        self.assertEqual(r.records[0].kg, Decimal("2.84"))

    def test_bom_crlf_whitespace_and_physical_line_number(self):
        r = self.parse(["", "  " + record() + "  "], bom=True, crlf=True)
        self.assertEqual(r.records[0].line_no, 9)

    def test_older_date_and_header_not_filename(self):
        r = self.parse([record()], date="2026/11/14", shift="E")
        self.assertEqual((r.date, r.centre_id, r.shift), ("2026-11-14", "C01", "E"))

    def test_lowercase_grower_and_checksum(self):
        line = record(grower="g0001")
        body, chk = line.rsplit("|", 1)
        r = self.parse([body + "|" + chk.lower()])
        self.assertEqual(r.records[0].grower_code, "G0001")

    def test_cancelled_original_and_reweighed_bag(self):
        original = record()
        r = self.parse([original, "X|0001|RE-WEIGH", "X|0999|NO SUCH BAG", record(token="0002")])
        self.assertEqual([item.token for item in r.records], ["0002"])
        self.assertEqual(r.rejects[0].to_row()[1:], [8, "cancelled", original])

    def test_duplicate_token(self):
        r = self.parse([record(), record(qty="13")])
        self.assertEqual(len(r.records), 1)
        self.assertEqual(r.rejects[0].reason, "duplicate_token")

    def test_rejected_token_still_seen_after_rule_three(self):
        r = self.parse([record(grower="G9999"), record()])
        self.assertEqual([x.reason for x in r.rejects], ["unknown_grower", "duplicate_token"])

    def test_bad_checksum_does_not_reserve_token(self):
        line = record()
        corrupted = line.replace("|70.0|", "|71.0|")
        r = self.parse([corrupted, line])
        self.assertEqual([x.reason for x in r.rejects], ["bad_checksum"])
        self.assertEqual(len(r.records), 1)

    def test_cancelled_token_still_seen(self):
        r = self.parse([record(), "X|0001|CANCEL", record()])
        self.assertEqual([x.reason for x in r.rejects], ["cancelled", "duplicate_token"])

    def test_no_end_line_keeps_valid_record(self):
        r = self.parse([record()], end=False)
        self.assertTrue(r.truncated)
        self.assertFalse(r.count_mismatch)
        self.assertEqual(len(r.records), 1)

    def test_count_mismatch_counts_all_r_lines(self):
        r = self.parse([record(), record(), "R|broken", "H|10:30|88"], count=3)
        self.assertFalse(r.count_mismatch)
        self.assertEqual(r.ignored_lines, 1)
        self.assertEqual([x.reason for x in r.rejects], ["duplicate_token", "malformed"])
        self.assertTrue(self.parse([record()], count=2).count_mismatch)

    def test_validation_precedence(self):
        bad_checksum = record(time="24:30")[:-2] + "ZZ"
        r = self.parse(["R|0001|bad", bad_checksum, record(time="24:30"),
                        record(grower="G9999", qty="999"),
                        record(token="0002", grower="G0002", qty="999"),
                        record(token="0003", qty="999", flc="100", moisture="0"),
                        record(token="0004", flc="100", moisture="0"),
                        record(token="0005", moisture="0")])
        self.assertEqual([x.reason for x in r.rejects],
                         ["malformed", "bad_checksum", "malformed", "unknown_grower",
                          "inactive_grower", "qty_out_of_range", "flc_out_of_range",
                          "moisture_out_of_range"])

    def test_inclusive_ranges_and_seedling_limit(self):
        r = self.parse([record(qty="0.50", flc="95.0", moisture="20.0"),
                        record(token="0002", qty="120.00", flc="30.0", moisture="0.5", leaf="S"),
                        record(token="0003", flc="92.0", leaf="S"),
                        record(token="0004", qty="120.001")])
        self.assertEqual(len(r.records), 2)
        self.assertEqual([x.reason for x in r.rejects], ["flc_out_of_range", "qty_out_of_range"])

    def test_strict_numeric_and_date_helpers(self):
        for invalid in ("-3", "+3", "1e2", "1.", ".5", "1,2.3", "12.4O", "", "1 2", "１２"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                to_decimal(invalid)
        for invalid in ("31-02-2026", "2026-11-14", "1-11-2026"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_date(invalid)


class CliTests(unittest.TestCase):
    def test_missing_input_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for exports in (root / "missing", root):
                with self.subTest(exports=exports):
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        status = run(exports, root / "missing.csv", root / "out")
                    self.assertEqual(status, 1)
                    self.assertEqual(len(stderr.getvalue().splitlines()), 1)
                    self.assertIn("not found", stderr.getvalue())

    def test_output_and_morning_before_evening(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "growers.csv").write_text("grower_code,centre_id,status\nG0001,C01,active\n")
            (root / "a.kl3").write_text(export_text([record(), record()], shift="E"))
            (root / "b.kl3").write_text(export_text([record()], shift="M"))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run(root, root / "growers.csv", root / "out"), 0)
            rows = [json.loads(line) for line in (root / "out/collections.jsonl").read_text().splitlines()]
            self.assertEqual([row["shift"] for row in rows], ["M", "E"])
            with (root / "out/rejects.csv").open(newline="") as stream:
                self.assertEqual(list(csv.DictReader(stream))[0]["reason"], "duplicate_token")
            summary = json.loads((root / "out/summary.json").read_text())
            self.assertEqual(summary["files_read"], 2)
            self.assertEqual(summary["records_accepted"], 2)
            self.assertEqual(summary["kg_accepted"], 24.8)


if __name__ == "__main__":
    unittest.main()
