"""Worked example: these tests FAIL until parse_file() works.

The sample file tests/data/C01_2026-11-13_M.kl3 has three planted problems:
a damaged line, a re-sent bag and a cancelled bag that was re-weighed.
The expected results were prepared by head office by hand.
"""
import csv
import json
import unittest
from pathlib import Path

from klparse import load_growers, parse_file

DATA = Path(__file__).resolve().parent / "data"
SAMPLE = DATA / "C01_2026-11-13_M.kl3"


class SampleFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.growers = load_growers(DATA / "growers.csv")
        cls.result = parse_file(SAMPLE, cls.growers)

    def test_growers_loaded(self):
        self.assertEqual(self.growers["G0026"], "active")
        self.assertGreater(len(self.growers), 400)

    def test_header(self):
        r = self.result
        self.assertEqual((r.centre_id, r.date, r.shift, r.unit), ("C01", "2026-11-13", "M", "KG"))

    def test_accepted_records_match_expected(self):
        expected = [json.loads(line) for line in (DATA / "C01_2026-11-13_M.expected.jsonl").read_text().splitlines()]
        got = [rec.to_json_dict() for rec in self.result.records]
        self.assertEqual(got, expected)

    def test_rejects_match_expected(self):
        with open(DATA / "C01_2026-11-13_M.expected_rejects.csv", newline="") as f:
            expected = [[row[0], int(row[1]), row[2], row[3]] for row in list(csv.reader(f))[1:]]
        got = [rej.to_row() for rej in self.result.rejects]
        self.assertEqual(got, expected)

    def test_no_warnings_on_clean_file(self):
        self.assertFalse(self.result.truncated)
        self.assertFalse(self.result.count_mismatch)
        self.assertEqual(self.result.ignored_lines, 0)


if __name__ == "__main__":
    unittest.main()
