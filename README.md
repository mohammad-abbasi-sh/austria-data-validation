# austria-data-validation

**Agents validate Austrian numbers by shape. Austria gives them check
digits. Use the arithmetic.**

A Claude Agent Skill + zero-dependency Python checker for the identifiers
that show up in Austrian customer, invoice, payroll, and company data:

| Identifier | The trap | The check |
|---|---|---|
| SVNR (social insurance) | check digit is the **4th** digit; month 13/14 = unknown birth date | weighted mod-11 — every single-digit typo caught |
| UID (`ATU…`, VAT) | the U is fixed; `ATU12345678` is a placeholder that fails | weighted check digit |
| IBAN (`AT…`) | 20 chars, BLZ + account | mod-97 |
| Firmenbuchnummer (`FN …`) | dropping the check letter breaks register search | format (letter required) |
| Abgabenkonto (`12-345/6789`) | swapped with UID/FN on invoices | documented check formula |
| PLZ | 5 digits in an AT file = a German PLZ | 4 digits + region |
| Phone (`+43 …`) | `+43 (0)664 …` is undialable | prefix tables, E.164 out |
| BIC | `AT` belongs in positions 5–6 | format |

## Before / after

```text
shape-only agent:  ATU13585628 ✓   01067 ✓ (PLZ)   +43 (0)732 123456 ✓
this checker:      ADV-02 ✗ check digit must be 7
                   ADV-06 ✗ 5-digit code is German, not Austrian
                   ADV-07 ✗ trunk 0 after +43 is undialable
```

## Install

**Claude Code** — copy the skill folder into your skills directory:

```bash
cp -r skills/austria-data-validation ~/.claude/skills/
```

**Claude.ai** — upload `austria-data-validation-skill.zip` (built from
`skills/austria-data-validation/`) in Settings → Skills.

**Cursor** — copy `cursor/austria-data-validation.mdc` into `.muse/rules/`.
Windsurf/Cline/Continue: see `cursor/README.md`.

**Just the tool** — no install, Python 3 stdlib only:

```bash
python3 skills/austria-data-validation/scripts/austria_data_validation.py check uid ATU13585627
python3 skills/austria-data-validation/scripts/austria_data_validation.py audit kunden.csv --json
python3 tests/test_austria_data_validation.py   # 19/19
```

## Honest limits

"Valid" means *could have been issued*. Existence/active status needs VIES
(UID), the Firmenbuch (FN), or the bank (IBAN). The FN check letter's
arithmetic is not publicly documented, so ADV-04 is a format check and is
labelled as one. Libraries like python-stdnum validate several of these
numbers too — what did not exist is the agent-facing package: one skill
that knows the traps, a CSV auditor that speaks in row/column/ADV codes,
and the same rules for Claude and Cursor.

## Roadmap

- GLN and Austrian EAN/company identifiers if demand shows up
- Finanzamt office-name lookup for the Abgabenkonto prefix
- More landline area codes

MIT licensed. Part of a series with
[german-data-validation](https://github.com/mohammad-abbasi-sh/german-data-validation)
and [turkish-data-validation](https://github.com/mohammad-abbasi-sh/turkish-data-validation).
