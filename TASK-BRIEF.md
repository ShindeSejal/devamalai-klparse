# Task 2: Data File Parser Package and CLI

> **For your certificate you only need the steps in START-HERE.md.** This file describes the full project. It is optional.

**Field:** Python Development · **Level:** Foundation · **Time:** about 12 hours

## The situation

Devamalai Small Tea Growers' Co-operative (fictional) is owned by about 500 small tea growers in eight hill villages of western Tamil Nadu. Growers pluck green leaf and bring it in bags to a village leaf collection centre twice a day, at the morning and evening weighment rounds. At each centre a KOLUNTHULOG KL-3 leaf scale (a fictional device) weighs each bag, reads its fine leaf count (FLC) and measures surface moisture. At the end of each round, the operator copies an export file to a USB stick. The co-operative's factory pays growers on these numbers.

Right now an accounts clerk opens these files in Notepad and types the numbers into a spreadsheet. Mistakes are common. Files are sometimes damaged. Growers get paid on these numbers, so every kilogram matters.

The two-person tech team at the factory office wants a small Python tool that reads all export files, checks every line, and produces one clean data file plus a list of rejected lines with reasons. You are building that tool.

## What is in this kit

| Path | What it is |
| --- | --- |
| `FORMAT-SPEC.md` | The export format and the cooperative's validation rules. **Read this first.** Your parser must follow it exactly. |
| `exports/` | 32 real-looking export files: 8 centres × 2 days (14 and 15 November 2026) × 2 weighment rounds. About 1,800 bag lines. Some files have problems. Finding and handling them is part of the task. |
| `growers.csv` | The grower register: `grower_code`, `centre_id`, `status` (`active` or `left`). 504 growers. |
| `starter/` | Starter code. Copy this folder's contents into your own repository. |
| `starter/klparse/checksum.py` | A working checksum function. Do not change it. |
| `starter/klparse/models.py` | Data classes `Record`, `Reject`, `FileResult`. Complete. |
| `starter/klparse/parser.py` | `load_growers()` and `parse_file()` with TODOs. **You write these.** |
| `starter/klparse/__main__.py` | Command-line tool. Arguments are wired; you finish `run()`. |
| `starter/tests/test_checksum.py` | 3 tests that already pass. |
| `starter/tests/test_sample.py` | 5 tests on a small worked example. They fail until your parser works. |
| `starter/tests/data/` | The worked example file `C01_2026-11-13_M.kl3`, its expected output (`.expected.jsonl`, `.expected_rejects.csv`) and a copy of `growers.csv`. |
| `tools/check_output.py` | Checks the **shape** of your output folder. It does not tell you whether your counts are right. |

You only need Python 3.9 or newer. No extra packages. Use only the standard library (`csv`, `json`, `decimal`, `datetime`, `pathlib`, `argparse`, `re`, `unittest`).

## What you will build

A package called `klparse` that you run like this:

```
python -m klparse exports --growers growers.csv --out out
```

It reads every `.kl3` file and writes three files into `out/`:

1. `collections.jsonl` — one JSON object per accepted bag. The shape is fixed by `Record.to_json_dict()` in `models.py`. Sort by centre, date, shift (morning first), then token.
2. `rejects.csv` — header `source_file,line_no,reason,raw_line`. One row per rejected or cancelled line, sorted by file name and then line number. Reason codes are listed in `FORMAT-SPEC.md`, section 7.
3. `summary.json` — exactly these keys:

```json
{
  "files_read": 32,
  "records_accepted": 0,
  "kg_accepted": 0.0,
  "rejected": {
    "malformed": 0, "bad_checksum": 0, "duplicate_token": 0, "unknown_grower": 0,
    "inactive_grower": 0, "qty_out_of_range": 0, "flc_out_of_range": 0,
    "moisture_out_of_range": 0, "cancelled": 0
  },
  "ignored_lines": 0,
  "truncated_files": [],
  "count_mismatch_files": []
}
```

The numbers above are placeholders. Your tool fills in the real ones. `kg_accepted` is the total kilograms of accepted records, rounded to 2 decimal places.

## Steps

1. Create a public GitHub repository called `devamalai-klparse` (or similar). Copy the contents of `starter/` into it. Copy `exports/`, `growers.csv` and `tools/` into it as well.
2. Read `FORMAT-SPEC.md` twice. Open three or four export files from different centres in a text editor and compare them with the spec. Note what is different between centres.
3. Run the tests from your repository folder: `python -m unittest discover -s tests -v`. The three checksum tests pass. The sample tests stop with `NotImplementedError`. That is expected.
4. Write `load_growers()`, `parse_date()` and `to_decimal()` in `parser.py`. Then write `parse_file()`. Work until all 8 provided tests pass.
5. Finish `run()` in `__main__.py` so it writes the three output files and prints a short summary. If the exports folder or the growers file is missing, print one clear sentence and return exit code 1. No traceback.
6. Run the tool on the full `exports/` folder. Then run `python tools/check_output.py out` and fix anything marked FAIL.
7. Write **at least 8 new tests of your own** in a new file, `tests/test_rules.py`. Each test must build its own small `.kl3` text (use `tempfile` or `tmp_path`) and check one rule. Cover at least: comma decimals, an `LB` file, a file with a byte order mark, the `YYYY/MM/DD` date format, a lower-case grower code, a cancelled bag, a duplicate token and a file with no `#END` line.
8. Commit the `out/` folder from your full run. Write your repository `README.md` (see Deliverables).

## Deliverables

One public GitHub repository link. The repository must contain:

- The `klparse` package and the `tests/` folder (the provided tests plus your `tests/test_rules.py`).
- The `out/` folder from your run on the full kit: `collections.jsonl`, `rejects.csv`, `summary.json`.
- A `README.md` with:
  - the exact command you ran, and the summary your tool printed;
  - the output of `python -m unittest discover -s tests -v` (pasted as text);
  - the output of `python tools/check_output.py out` (pasted as text);
  - what your tool prints when the exports folder does not exist;
  - a short "Problems I found in the files" section: one line per kind of problem, with one example file name and line number for each.

## Also part of this project: A very large file

Make a test file about 100 times larger than the largest one by repeating valid records. Measure time and memory, find the slowest part with cProfile, and improve it once or explain why it is good enough.

- **Hand in:** A section "Large files" in the README with the numbers before and after and the command that makes the file
- **Your reviewer checks:** The large file is made by a command and not stored in the repository, and time and memory were measured and not guessed.

## How to submit

Make sure the repository is **public**. Open it in a private browser window to check. Then paste the repository link (for example `https://github.com/your-name/devamalai-klparse`) into the Task 2 submission box on your Torodo dashboard. Do not upload files anywhere else. A person reviews every submission within 24 hours.

## Acceptance criteria

Your submission is accepted when all of these are true:

1. The repository link opens without a login and has the files listed under Deliverables.
2. `out/summary.json` has the correct number of accepted records, the correct count for every reject reason, and the correct truncated and count-mismatch file names. `kg_accepted` is within 0.05 of the correct total.
3. `tools/check_output.py out` shows only PASS lines.
4. All provided tests pass, and `tests/test_rules.py` has at least 8 meaningful tests that cover the 8 situations listed in step 7.
5. The rules come from the spec, not from the data. There is no code that checks a specific file name, line number or grower code to get the right answer.
6. A missing exports folder gives a clear one-line message and exit code 1, with no traceback.

## Before you submit, check yourself

- If you change one digit in the FLC field of a good line, does your parser reject it with `bad_checksum`?
- In an `LB` file, which do you compare with 120.00: the number written in the file, or the kilograms after conversion?
- A clonal record has FLC `95.0`. Is it accepted? A seedling record has FLC `92.0`. Is it accepted?
- When a bag is cancelled by an `X` line, where does that bag end up in your output?
- Does your tool still work if you run it from a different folder?
- Is every number in your README copied from a real run, not typed by hand?

Data notice: all data is synthetic and created for Torodo. The co-operative, villages, device, people and grower codes are fictional.
