# Task 2: Data File Parser Package and CLI

An offline Python tool for the fictional Devamalai Small Tea Growers' Co-operative, following the KOLUNTHULOG KL-3 version 2.1 format in [FORMAT-SPEC.md](FORMAT-SPEC.md). All inputs are synthetic data supplied by Torodo.

## Project overview

The command reads every `.kl3` export in the selected directory in one loop and loads the grower register once. Each file is parsed line by line, with metadata taken from the headers rather than its filename. Every R record is checked against the nine validation rules in order, and only its first failure is recorded. Decimal arithmetic handles comma decimals, pounds-to-kilograms conversion, and precise quantity ranges. A previously accepted bag cancelled by an X line is removed and the original R line is moved to the reject list; unknown line types and file warnings are counted separately. The CLI writes sorted accepted records, audit-friendly rejects, and a JSON summary, and reports missing input paths without a traceback. Start the program with the command below from the project directory.

## Requirements and quick start

- Python 3.9 or newer; the parser, CLI, tests and benchmark use only Python's standard library.
- No database, network connection, credentials or third-party runtime packages are required.
- Open a terminal in this folder, where `klparse/`, `exports/` and `growers.csv` are located.

```bash
python -m klparse exports --growers growers.csv --out out
```

On Windows, if Python is registered as `py`, use `py -m klparse exports --growers growers.csv --out out`.

Optional: to install the package in an environment that already has setuptools 61 or newer, use `python -m pip install --no-build-isolation --no-deps .`; the installed console entry point is `klparse`. The direct module command above does not need installation.

### Output from the full run

```text
Read 32 files | Accepted 1738 bags (39541.94 kg) | Rejected 61 | Ignored 15 | Truncated 1 | Count mismatches 1
```

| Output file | Contents |
| --- | --- |
| [collections.jsonl](out/collections.jsonl) | Accepted records, sorted by centre, date, shift (M before E), token |
| [rejects.csv](out/rejects.csv) | Rejected/cancelled lines with original filename, physical line number, reason and stripped raw text |
| [summary.json](out/summary.json) | Exact per-reason counts, total kilograms, ignored lines and file warnings |

### Summary JSON (actual run)

```json
{
  "files_read": 32,
  "records_accepted": 1738,
  "kg_accepted": 39541.94,
  "rejected": {
    "malformed": 6,
    "bad_checksum": 12,
    "duplicate_token": 8,
    "unknown_grower": 6,
    "inactive_grower": 4,
    "qty_out_of_range": 5,
    "flc_out_of_range": 5,
    "moisture_out_of_range": 4,
    "cancelled": 11
  },
  "ignored_lines": 15,
  "truncated_files": [
    "C07_2026-11-15_E.kl3"
  ],
  "count_mismatch_files": [
    "C03_2026-11-14_E.kl3"
  ]
}
```

All 1,799 R lines are accounted for: 1,738 accepted + 61 rejected/cancelled. The 15 ignored lines are separate non-R line types.

## Implementation

- `klparse/checksum.py`: original starter XOR checksum, unchanged.
- `klparse/models.py`: original starter record/reject/output models, unchanged.
- `klparse/parser.py`: load the register, parse headers, enforce the exact field grammar and ordered checks, track duplicate tokens (even when a later validation fails), handle cancellations and warnings.
- `klparse/__main__.py`: one sorted loop over input exports, aggregation and deterministic file writing.
- `tests/`: original worked-example fixtures and tests plus added independent synthetic tests.
- `tools/check_output.py`: original checker; shape and consistency checks.
- `tools/benchmark.py`: generate a valid large export and measure parser time, allocations and profiling.
- `out/`: full-run output files included in the repository.
- `FORMAT-SPEC.md`, `START-HERE.md`, `TASK-BRIEF.md`: unchanged original instructions (the original kit README is renamed TASK-BRIEF).

The parser uses an insertion-ordered dictionary for accepted records and a set for seen tokens. This allows cancellation and duplicate detection without repeatedly scanning a list. Readings are validated before output rounding; LB quantities are converted and rounded half up before range validation, as required. Files with valid headers but no footer retain good records. Missing or invalid required headers produce a clear file-level error because their metadata cannot be safely inferred and the spec defines no record reject reason for invalid headers. Records and rejects are retained for final sorting, so memory grows with output size; the file itself is streamed.

## Test results

The initial starter test run showed the three checksum tests passing and the worked-example setup failing with `NotImplementedError: load_growers`, as expected. The supplied checksum and models were not modified.

```bash
python -m unittest discover -s tests -v
```

Actual final output (8 supplied tests plus 18 additional tests):

```text
test_one_changed_digit_changes_checksum (test_checksum.ChecksumTests.test_one_changed_digit_changes_checksum) ... ok
test_real_line_from_sample (test_checksum.ChecksumTests.test_real_line_from_sample) ... ok
test_spec_worked_example (test_checksum.ChecksumTests.test_spec_worked_example) ... ok
test_missing_input_paths (test_rules.CliTests.test_missing_input_paths) ... ok
test_output_and_morning_before_evening (test_rules.CliTests.test_output_and_morning_before_evening) ... ok
test_bad_checksum_does_not_reserve_token (test_rules.FormatRuleTests.test_bad_checksum_does_not_reserve_token) ... ok
test_bom_crlf_whitespace_and_physical_line_number (test_rules.FormatRuleTests.test_bom_crlf_whitespace_and_physical_line_number) ... ok
test_cancelled_original_and_reweighed_bag (test_rules.FormatRuleTests.test_cancelled_original_and_reweighed_bag) ... ok
test_cancelled_token_still_seen (test_rules.FormatRuleTests.test_cancelled_token_still_seen) ... ok
test_comma_decimals (test_rules.FormatRuleTests.test_comma_decimals) ... ok
test_count_mismatch_counts_all_r_lines (test_rules.FormatRuleTests.test_count_mismatch_counts_all_r_lines) ... ok
test_duplicate_token (test_rules.FormatRuleTests.test_duplicate_token) ... ok
test_inclusive_ranges_and_seedling_limit (test_rules.FormatRuleTests.test_inclusive_ranges_and_seedling_limit) ... ok
test_lb_conversion_before_range_validation (test_rules.FormatRuleTests.test_lb_conversion_before_range_validation) ... ok
test_lb_round_half_up (test_rules.FormatRuleTests.test_lb_round_half_up) ... ok
test_lowercase_grower_and_checksum (test_rules.FormatRuleTests.test_lowercase_grower_and_checksum) ... ok
test_no_end_line_keeps_valid_record (test_rules.FormatRuleTests.test_no_end_line_keeps_valid_record) ... ok
test_older_date_and_header_not_filename (test_rules.FormatRuleTests.test_older_date_and_header_not_filename) ... ok
test_rejected_token_still_seen_after_rule_three (test_rules.FormatRuleTests.test_rejected_token_still_seen_after_rule_three) ... ok
test_strict_numeric_and_date_helpers (test_rules.FormatRuleTests.test_strict_numeric_and_date_helpers) ... ok
test_validation_precedence (test_rules.FormatRuleTests.test_validation_precedence) ... ok
test_accepted_records_match_expected (test_sample.SampleFileTests.test_accepted_records_match_expected) ... ok
test_growers_loaded (test_sample.SampleFileTests.test_growers_loaded) ... ok
test_header (test_sample.SampleFileTests.test_header) ... ok
test_no_warnings_on_clean_file (test_sample.SampleFileTests.test_no_warnings_on_clean_file) ... ok
test_rejects_match_expected (test_sample.SampleFileTests.test_rejects_match_expected) ... ok

----------------------------------------------------------------------
Ran 26 tests in 0.011s

OK
```

## Output checker

```bash
python tools/check_output.py out
```

Actual output:

```text
PASS  collections.jsonl exists
PASS  rejects.csv exists
PASS  summary.json exists
PASS  every line of collections.jsonl is valid JSON
PASS  every record has exactly the agreed keys, in order
PASS  dates are YYYY-MM-DD
PASS  shift is M or E
PASS  grower codes are upper case G + 4 digits
PASS  leaf is clonal or seedling
PASS  kg, flc and moisture are JSON numbers, not strings
PASS  all kg values are inside 0.50-120.00
PASS  no two records share centre + date + shift + token
PASS  records are sorted by centre, date, shift (M first), token
PASS  rejects.csv has the agreed header
PASS  every reject has a known reason code
PASS  summary.json has exactly the agreed keys
PASS  summary records_accepted equals lines in collections.jsonl
PASS  summary rejected counts add up to the rows in rejects.csv
PASS  summary kg_accepted equals the sum of kg in collections.jsonl

All shape checks passed.
```

The checker verifies output shape and consistency; it is not an independent reference for the correct reject counts. The worked-example and rule tests separately validate the parsing logic.

## Missing folder handling

```bash
python -m klparse missing_exports --growers growers.csv --out out
```
Actual output and process exit status:

```text
Error: exports folder not found: missing_exports
Exit code: 1
```

The CLI also returns exit code 1 for a missing grower register.

## Running from a different directory

Use the installed package or set `PYTHONPATH` to the project root, and pass absolute paths. For example, on Windows PowerShell (replace the example path with your real project location):

```powershell
$root = "C:\projects\devamalai-klparse"
$env:PYTHONPATH = $root
Set-Location $env:TEMP
python -m klparse "$root/exports" --growers "$root/growers.csv" --out "$root/out"
```

Verified from `/tmp` on Linux using an absolute `PYTHONPATH`, absolute input paths and a separate output directory. Actual result:

```text
Read 32 files | Accepted 1738 bags (39541.94 kg) | Rejected 61 | Ignored 15 | Truncated 1 | Count mismatches 1
All three output files match byte-for-byte.
```

## Problems I found in the files

The following examples are from the supplied files, using 1-based physical line numbers. The reason is the first failed rule, not every possible failure.

| Reject reason | Example file:line | What happened |
| --- | --- | --- |
| `malformed` | `C01_2026-11-15_M.kl3`:56 | FLC is `--`, not a decimal. |
| `bad_checksum` | `C02_2026-11-14_E.kl3`:32 | Checksum does not match the unmodified record body. |
| `duplicate_token` | `C01_2026-11-14_E.kl3`:30 | A previously seen token is encountered again. |
| `unknown_grower` | `C03_2026-11-14_M.kl3`:33 | Grower code is absent from the register. |
| `inactive_grower` | `C02_2026-11-15_M.kl3`:11 | The grower has status `left`. |
| `qty_out_of_range` | `C01_2026-11-15_E.kl3`:48 | Quantity of 199.99 kg exceeds the 120.00 kg maximum. |
| `flc_out_of_range` | `C01_2026-11-15_E.kl3`:26 | Clonal FLC of 96.5 exceeds the allowed 95.0. |
| `moisture_out_of_range` | `C02_2026-11-14_M.kl3`:22 | Moisture of 0.3 is below the 0.5 minimum. |
| `cancelled` | `C01_2026-11-14_E.kl3`:21 | An X line cancels this original bag record. |
| Truncated file (warning) | `C07_2026-11-15_E.kl3`:57 | The file ends in an incomplete R line, with no #END. Valid earlier bags are retained. |
| Count mismatch (warning) | `C03_2026-11-14_E.kl3`:62 | #END reports 55 R lines, but the file contains 54. |
| Unknown line type (ignored) | `C08_2026-11-14_E.kl3`:20 | P power-status line is ignored and counted. |
| Unknown line type (ignored) | `C08_2026-11-14_M.kl3`:61 | H humidity line is ignored and counted. |

### Firmware differences handled (not errors)

| Example file:line | Difference |
| --- | --- |
| `C01_2026-11-14_E.kl3`:8 | Blank line skipped (physical numbering retained). |
| `C02_2026-11-14_E.kl3`:3 | Older YYYY/MM/DD date format. |
| `C02_2026-11-14_E.kl3`:9 | Lower-case checksum accepted. |
| `C03_2026-11-14_E.kl3`:10 | Lower-case grower code normalized after verifying checksum. |
| `C04_2026-11-14_E.kl3`:1 | UTF-8 BOM and CRLF line endings. |
| `C05_2026-11-14_E.kl3`:8 | Comma decimal separators. |
| `C06_2026-11-14_E.kl3`:5 | Pounds instead of kilograms. |

## Large files

The benchmark selects the largest input by byte size, cycles its accepted record bodies, assigns unique four-digit tokens, regenerates checksums and writes a correct footer. It retains the source unit and header. The resulting large export is generated locally and excluded from version control via `.gitignore`.

Create and benchmark the file:

```bash
python -m tools.benchmark --file .bench/large.kl3 --generate
```

Repeat measurements on the same file:

```bash
python -m tools.benchmark --file .bench/large.kl3
```

The measurements below were taken on Python 3.12.16, Linux x86_64. Wall-clock time is the median of seven unprofiled parser runs; memory is the peak traced Python allocations in a separate run (not whole-process RSS). The profiler is run separately to avoid instrumentation affecting those time measurements.

- Largest source: `C03_2026-11-14_M.kl3` (2,899 bytes).
- Generated input: 289,903 bytes (100.00× the source), 7,464 unique R lines.
- Both versions accepted all 7,464 records, with no rejects or warnings.

| Measurement | Before optimization | After optimization |
| --- | ---: | ---: |
| Median parse time | 0.060862 s | 0.056942 s |
| Peak traced allocations | 6.311 MiB | 6.311 MiB |
| _validate_record cumulative cProfile time | 0.130 s | 0.118 s |

The hottest worker was `_validate_record` (besides its caller `parse_file`). I removed a per-record nested rejection-function allocation, avoided uppercasing already-uppercase grower codes, and changed tag extraction from list-producing split to partition. Rejection objects are now created by the caller only on failure. The observed median time decreased by 6.4% on this run; peak allocations stayed the same at the reported precision. All 26 tests and all checker checks passed after the change. These are local measurements, not a general performance guarantee; preserving the verified checksum and Decimal correctness is more important than further micro-optimization.

<details>
<summary>Raw benchmark output (before)</summary>


```text
Source: C03_2026-11-14_M.kl3 (2899 bytes)
Generated: .bench/large.kl3 (289903 bytes; 100.00x; 7464 R lines)
Python 3.12.16 on Linux x86_64
Input: 289903 bytes
Accepted: 7464; rejected: 0
Median parse time (7 unprofiled runs): 0.060862 s
Peak traced Python allocations: 6.311 MiB
cProfile: top 10 by cumulative time
         224129 function calls in 0.150 seconds

   Ordered by: cumulative time
   List reduced from 73 to 10 due to restriction <10>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.015    0.015    0.152    0.152 parser.py:116(parse_file)
     7464    0.051    0.000    0.130    0.000 parser.py:60(_validate_record)
    22392    0.017    0.000    0.030    0.000 parser.py:43(to_decimal)
    44785    0.017    0.000    0.017    0.000 {method 'fullmatch' of 're.Pattern' objects}
     7464    0.011    0.000    0.014    0.000 checksum.py:5(kl3_checksum)
    22392    0.010    0.000    0.010    0.000 {method 'quantize' of 'decimal.Decimal' objects}
     7464    0.003    0.000    0.005    0.000 checksum.py:19(split_body_and_checksum)
    14936    0.005    0.000    0.005    0.000 {method 'split' of 'str' objects}
    22392    0.004    0.000    0.004    0.000 {method 'replace' of 'str' objects}
    14928    0.003    0.000    0.003    0.000 {method 'upper' of 'str' objects}
```

</details>

<details>
<summary>Raw benchmark output (after)</summary>


```text
Python 3.12.16 on Linux x86_64
Input: 289903 bytes
Accepted: 7464; rejected: 0
Median parse time (7 unprofiled runs): 0.056942 s
Peak traced Python allocations: 6.311 MiB
cProfile: top 10 by cumulative time
         216991 function calls in 0.138 seconds

   Ordered by: cumulative time
   List reduced from 74 to 10 due to restriction <10>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.014    0.014    0.140    0.140 parser.py:114(parse_file)
     7464    0.045    0.000    0.118    0.000 parser.py:60(_validate_record)
    22392    0.018    0.000    0.030    0.000 parser.py:43(to_decimal)
    44785    0.016    0.000    0.016    0.000 {method 'fullmatch' of 're.Pattern' objects}
     7464    0.010    0.000    0.012    0.000 checksum.py:5(kl3_checksum)
    22392    0.010    0.000    0.010    0.000 {method 'quantize' of 'decimal.Decimal' objects}
     7464    0.002    0.000    0.004    0.000 checksum.py:19(split_body_and_checksum)
    22392    0.004    0.000    0.004    0.000 {method 'replace' of 'str' objects}
     7464    0.003    0.000    0.003    0.000 {method 'partition' of 'str' objects}
     7472    0.002    0.000    0.002    0.000 {method 'split' of 'str' objects}
```

</details>

## Verification questions

- A changed FLC digit with the old checksum is rejected as `bad_checksum`, before checking the FLC range.
- For LB files, compare **converted, half-up rounded kilograms** against 120.00 kg.
- Clonal FLC 95.0 is accepted (assuming every other check passes); seedling FLC 92.0 is rejected.
- Cancelling a bag removes the accepted R line from collections and adds the original line to rejects with `cancelled`. The token remains reserved.
- The tool works from other directories as verified above.

Data notice: the cooperative, device, centres and grower codes are fictional; all kit data is synthetic.
