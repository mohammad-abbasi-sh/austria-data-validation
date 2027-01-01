# Austrian identifiers — reference

| Code | Identifier | Shape | Check | Existence proof |
|---|---|---|---|---|
| ADV-01 | SVNR / VSNR | `NNNC DDMMYY` (10 digits) | mod-11, digit 4 | social insurance carrier |
| ADV-02 | UID (VAT) | `ATU` + 8 digits | weighted mod-10 | VIES |
| ADV-03 | IBAN | `AT` + 18 digits | mod-97 | bank |
| ADV-04 | Firmenbuchnummer | `FN` + ≤6 digits + letter | format only* | Firmenbuch / JustizOnline |
| ADV-05 | Abgabenkonto | `12-345/6789` (9 digits) | documented formula | Finanzamt |
| ADV-06 | PLZ | 4 digits | region of 1st digit | Post |
| ADV-07 | Phone | `+43 …` / `0…` | prefix tables | carrier |
| ADV-08 | BIC | 8/11 chars, `AT` at 5–6 | format only | bank directory |

*The FN check letter's computation is not publicly documented; this tool
checks the format and says so instead of pretending.

## The three company numbers people swap

- **FN** (Firmenbuchnummer) identifies the legal entity in the commercial
  register — digits + letter, printed in the Impressum.
- **UID** (`ATU…`) is the VAT number for EU trade — check digit included.
- **Abgabenkonto** (`12-345/6789`) is the tax-office account for payments.

An invoice that puts the FN where the UID belongs (or drops the FN letter,
or the UID's U) will be rejected by exactly the systems that check.

## SVNR details

Weights `3 7 9 0 5 8 4 2 1 6` over all ten digits, sum mod 11 equals the
4th digit. Remainder 10 ⇒ serial never issued. Because 11 is prime and no
weight is a multiple of 11, every single-digit typo is caught (verified
exhaustively in the test suite). Months 13 and 14 encode an unknown birth
date. The number is personal data — treat it like one.
