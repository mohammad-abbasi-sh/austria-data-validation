---
name: austria-data-validation
description: Validate Austrian identifiers with real check-digit arithmetic instead of shape guessing — SVNR/VSNR social insurance number (check digit in position 4, embedded birth date, month 13/14 = unknown), UID/ATU VAT number, AT IBAN (mod-97, BLZ/account split), Firmenbuchnummer FN (check letter required), Abgabenkontonummer tax account, 4-digit PLZ with region, +43 phone numbers (mobile vs landline, E.164, the undialable +43 (0) trap), and Austrian BIC. Use whenever an agent reads, writes, cleans, or audits Austrian customer, invoice, payroll, company-register, or address data (CSV/Excel exports included), or when an Austrian number "looks right" but a form, bank, or register rejects it.
---

# Austria data validation — check the arithmetic, not the shape

Agents validate Austrian numbers by shape: 10 digits "looks like" an SVNR,
`ATU` + 8 digits "looks like" a UID. Austria gives most of these numbers
real check digits, so a shape check passes almost every typo. Run the
bundled checker (zero-dependency Python stdlib) instead of guessing:

```bash
python3 scripts/austria_data_validation.py check svnr "1237 010180"
python3 scripts/austria_data_validation.py check uid ATU13585627
python3 scripts/austria_data_validation.py detect "AT61 1904 3002 3457 3201"
python3 scripts/austria_data_validation.py format phone "0664 1234567"
python3 scripts/austria_data_validation.py audit kunden.csv --json
```

Exit code 0 = valid, 1 = invalid/problems, 2 = usage error.

## Rules the checker enforces (ADV-01..ADV-08)

- **ADV-01 SVNR**: 10 digits `NNNC DDMMYY`; the check digit is the **4th**
  digit, not the last (weights 3 7 9 · 5 8 4 2 1 6, sum mod 11; remainder
  10 is never issued). The last six digits are the birth date; month 13/14
  means "date unknown", not an error. Serial never starts with 0.
- **ADV-02 UID**: `ATU` + 8 digits. The U is fixed — `AT` + 8 digits is
  wrong. Last digit is a weighted check digit; the placeholder
  `ATU12345678` fails it. Passing arithmetic ≠ registered: confirm active
  status in VIES.
- **ADV-03 IBAN**: `AT` + 18 digits = 20 characters, mod-97, split into
  5-digit BLZ + 11-digit account.
- **ADV-04 Firmenbuchnummer**: up to 6 digits **plus a check letter**
  (`FN 123456a`). Dropping the letter breaks register searches. The
  letter's arithmetic is not publicly documented — format check only,
  labelled as such.
- **ADV-05 Abgabenkonto**: 9 digits written `12-345/6789`, documented
  check formula. This is the tax account — do not confuse it with the UID
  (VAT) or the FN (company register): three different numbers, three
  different jobs, routinely swapped on invoices.
- **ADV-06 PLZ**: exactly 4 digits, never a leading zero. A 5-digit code
  in an Austrian file is a German PLZ that wandered in. First digit gives
  the region (1 = Wien … 9 = Kärnten/Osttirol).
- **ADV-07 Phone**: `+43` drops the trunk 0 — `+43 (0)664 …` is
  undialable. 6xx prefixes are mobile; known area codes are named
  (1 Wien, 316 Graz, 732 Linz …). Output is E.164.
- **ADV-08 BIC**: 8/11 characters, `AT` in positions 5–6. Format only.

## Honesty rules

- "Valid" here means *could have been issued*. No offline tool can prove a
  number was issued or is active — say so, and point to VIES (UID), the
  Firmenbuch (FN), or the bank (IBAN) for existence.
- Never invent a check digit to "fix" a number, and never generate SVNRs:
  an SVNR identifies a person and embeds their birth date.
- A bare 8-digit number is not a UID and a bare 6-digit number is not an
  FN; `detect` refuses to guess those.
- When auditing a CSV, report row, column, value, and the ADV code; do not
  silently rewrite identifiers in place.
