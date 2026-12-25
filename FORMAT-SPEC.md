# KOLUNTHULOG KL-3 export format, version 2.1

The KL-3 is the leaf scale and quality unit used at every Devamalai leaf collection centre (fictional device). It weighs each bag of green leaf a grower brings, reads the fine leaf count (FLC) from a sample tray and measures surface moisture with a probe. At the end of each weighment round the operator copies one export file to a USB stick. The factory office receives these files every evening.

This page is the format description from the device manual, plus the cooperative's own validation rules (section 6). Your parser must follow both.

## 1. Files

- One file per centre, per date, per weighment round (shift).
- File name pattern: `<centre>_<YYYY-MM-DD>_<shift>.kl3`, for example `C03_2026-11-14_M.kl3`. The name is only a convenience. **The header lines inside the file are the source of truth.**
- Text is plain ASCII. Some centre PCs add a UTF-8 byte order mark (BOM) at the start and use Windows (CRLF) line endings. Your parser must accept both.
- Before you look at a line, strip spaces and the line ending from both ends of it. Skip blank lines.

## 2. Header lines

Header lines start with `#`. The first non-blank line must be `#KL3 2.1`.

| Line | Example | Meaning |
| --- | --- | --- |
| `#KL3 <version>` | `#KL3 2.1` | Format version. Always first. |
| `#CENTRE <id> <name>` | `#CENTRE C03 PACHAIKADU` | Centre ID and village name. |
| `#DATE <date>` | `#DATE 14-11-2026` | Collection date. Older firmware (2.0.9 and below) writes `YYYY/MM/DD`, for example `2026/11/14`. Accept both. |
| `#SHIFT <M or E>` | `#SHIFT M` | `M` = morning round, `E` = evening round. |
| `#UNIT <KG or LB>` | `#UNIT KG` | Unit of the quantity field. See section 5. |
| `#FW <version>` | `#FW 2.1.4` | Firmware version. Information only. |
| `#OPERATOR <code>` | `#OPERATOR OP-07` | Operator code. Information only. |
| `#END <count>` | `#END 0045` | Last line of a complete file. `<count>` is the number of `R` lines in the file, written with 4 digits. |

Ignore any other header line that starts with `#`.

## 3. Record lines (`R`)

One `R` line is one bag of green leaf from one grower. Fields are separated by `|`. A correct line has **exactly 9 fields**:

```
R|0012|G0315|10:21|24.06|71.5|3.3|C|0B
```

| # | Field | Format | Notes |
| --- | --- | --- | --- |
| 1 | tag | `R` | |
| 2 | token | 4 digits | Bag number inside this file, starting at `0001`. |
| 3 | grower code | `G` + 4 digits | Case does not matter: `g0315` is the same grower as `G0315`. Always output upper case. |
| 4 | time | `HH:MM` (24-hour) | Two digits each. |
| 5 | quantity | decimal number | Kilograms or pounds, see `#UNIT`. |
| 6 | FLC | decimal number | Fine leaf count: the percentage of the sample that is two leaves and a bud or finer. |
| 7 | moisture | decimal number | Surface moisture percentage (rain or dew on the leaf). |
| 8 | leaf type | `C` or `S` | `C` = clonal bushes, `S` = seedling bushes. |
| 9 | checksum | 2 hex digits | See section 4. Upper or lower case. |

Decimal numbers: firmware 2.0.11 writes a comma as the decimal separator (`12,40` means `12.40`). Accept both. A valid number is digits, optionally followed by one decimal separator and more digits. Nothing else.

## 4. Checksum

The checksum protects each `R` line against damage on the USB stick.

1. Take the stripped line.
2. Remove the last `|` and everything after it. This is the *body*.
3. XOR together the byte values of every character of the body.
4. Write the result as two hexadecimal digits.

Worked example. For the body `R|0001|G0001|10:00|1.00|70.0|4.5|C` the XOR of all bytes is `0x38`, so the full line is `R|0001|G0001|10:00|1.00|70.0|4.5|C|38`.

The starter code already contains a working `kl3_checksum()` function.

## 5. Units

Most centres weigh in kilograms (`#UNIT KG`). One centre still uses an old spring scale marked in pounds and writes `#UNIT LB`. Convert pounds to kilograms before you validate or output the quantity:

```
kg = pounds x 0.4536, rounded to 2 decimal places (round half up)
```

## 6. Other line types

- `X|<token>|<reason>` — the operator **cancelled** an earlier bag in the same file. Find the accepted record with that token and remove it from the accepted list. Write it to the rejects file with reason `cancelled` (use the line number and text of the original `R` line). If no accepted record has that token, ignore the `X` line. Operators often re-weigh the bag and enter it on a new `R` line with a new token. That new line is a normal record.
- Any other line that has a `|` and starts with something other than `R` or `X` (for example `H|10:30|88` from newer firmware) is an **unknown line type**. Ignore it, but count it.

## 7. Cooperative validation rules

Check every `R` line in this order. The **first** rule that fails is the reject reason. A line that passes all rules is accepted.

| Order | Reason code | Rule |
| --- | --- | --- |
| 1 | `malformed` | The line does not have exactly 9 fields. |
| 2 | `bad_checksum` | The checksum field does not match the checksum of the body. |
| 3 | `malformed` | Any field does not match the format in section 3 (token, grower code, time, numbers, leaf type). |
| 4 | `duplicate_token` | An earlier `R` line in the same file, which passed rules 1 to 3, has the same token. The scale re-sends bags after a power cut. Keep the first, reject the later one. |
| 5 | `unknown_grower` | The grower code is not in `growers.csv`. |
| 6 | `inactive_grower` | The grower's status in `growers.csv` is `left`. |
| 7 | `qty_out_of_range` | Kilograms (after unit conversion) are below 0.50 or above 120.00. |
| 8 | `flc_out_of_range` | Clonal: FLC below 40.0 or above 95.0. Seedling: FLC below 30.0 or above 90.0. |
| 9 | `moisture_out_of_range` | Moisture below 0.5 or above 20.0 (both leaf types). A reading below 0.5 means the probe was not in the leaf. |

All ranges include their end points: a clonal record with FLC `95.0` is accepted.

## 8. File-level warnings

These do not reject records. Report them in the summary.

- **Truncated file:** the file has no `#END` line. This happens when the power fails during export. Keep the good records you found.
- **Count mismatch:** the `#END` count is different from the number of `R` lines in the file (count every `R` line, including bad ones and duplicates).
