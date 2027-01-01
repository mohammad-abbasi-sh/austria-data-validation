# Worked examples (all numbers are published/synthetic examples)

```bash
$ python3 scripts/austria_data_validation.py check svnr "1237 010180"
OK  ADV-01 svnr: SVNR passes the mod-11 check (digit 4) ...

$ python3 scripts/austria_data_validation.py check uid ATU12345678
BAD ADV-02 uid: Last digit is 8, check arithmetic requires 5. ...

$ python3 scripts/austria_data_validation.py check phone "+43 (0)664 1234567"
BAD ADV-07 phone: Trunk 0 must be dropped after +43 ... undialable.

$ python3 scripts/austria_data_validation.py audit tests/fixtures/sample-kunden.csv
row 3 [UID] 'ATU13585628' ADV-02: ...
row 4 [PLZ] '01067' ADV-06: ... a German PLZ ...
row 5 [Telefon] '+43 (0)732 123456' ADV-07: ...
```

Before/after: a shape-only agent accepts `ATU13585628`, `01067` as an
Austrian PLZ, and `+43 (0)732 …` as a phone number. All three are rejected
downstream (VIES, Post, dialer). The checker catches them at the desk.
