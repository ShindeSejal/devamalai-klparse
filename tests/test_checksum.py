"""These tests pass from the start. Keep them passing."""
import unittest

from klparse.checksum import kl3_checksum, split_body_and_checksum


class ChecksumTests(unittest.TestCase):
    def test_spec_worked_example(self):
        self.assertEqual(kl3_checksum("R|0001|G0001|10:00|1.00|70.0|4.5|C"), "38")

    def test_real_line_from_sample(self):
        body, chk = split_body_and_checksum("R|0001|G0026|10:05|16.64|63.6|3.9|C|03")
        self.assertEqual(chk, "03")
        self.assertEqual(kl3_checksum(body), "03")

    def test_one_changed_digit_changes_checksum(self):
        self.assertNotEqual(
            kl3_checksum("R|0004|G0133|10:09|12.08|86.8|2.0|C"),
            kl3_checksum("R|0004|G0133|10:09|12.01|86.8|2.0|C"),
        )


if __name__ == "__main__":
    unittest.main()
