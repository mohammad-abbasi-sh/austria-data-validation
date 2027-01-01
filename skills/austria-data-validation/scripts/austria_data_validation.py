#!/usr/bin/env python3
"""Austria data validation — deterministic checks for Austrian identifiers.

Zero dependencies (Python stdlib only). Every check is arithmetic or a
published format rule; nothing here contacts a register, so "valid" means
"could have been issued", never "was issued".

Identifiers (ADV-01..ADV-08):
  ADV-01 SVNR / VSNR   social insurance number, check digit in position 4
  ADV-02 UID (ATU)     VAT number, weighted check digit
  ADV-03 IBAN (AT)     mod-97, BLZ + account split
  ADV-04 Firmenbuch    FN + up to 6 digits + check letter (format only)
  ADV-05 Abgabenkonto  tax account, 9 digits, documented check formula
  ADV-06 PLZ           4-digit postal code + region of the first digit
  ADV-07 phone         +43 / trunk 0, mobile vs landline, E.164 output
  ADV-08 BIC           Austrian BIC shape (format only)

Usage:
  austria_data_validation.py check svnr 1237 010180
  austria_data_validation.py check uid ATU13585627
  austria_data_validation.py detect "AT61 1904 3002 3457 3201"
  austria_data_validation.py format phone 0664 1234567
  austria_data_validation.py audit kunden.csv [--json]
Exit codes: 0 = valid / no problems, 1 = invalid / problems found, 2 = usage.
"""
import csv
import json
import re
import sys
from dataclasses import dataclass, field

__version__ = "1.0.0"


@dataclass
class Result:
    kind: str
    value: str
    valid: bool
    code: str
    message: str
    details: dict = field(default_factory=dict)

    def as_dict(self):
        return {"kind": self.kind, "value": self.value, "valid": self.valid,
                "code": self.code, "message": self.message,
                "details": self.details}


def _digits(s):
    return re.sub(r"[\s\-/().]", "", s.strip())


# ---------------------------------------------------------------- ADV-01 SVNR
SVNR_WEIGHTS = [3, 7, 9, 0, 5, 8, 4, 2, 1, 6]


def check_svnr(raw):
    d = _digits(raw)
    if not re.fullmatch(r"\d{10}", d):
        return Result("svnr", raw, False, "ADV-01",
                      "SVNR must be exactly 10 digits (NNNC DDMMYY).")
    if d[0] == "0":
        return Result("svnr", raw, False, "ADV-01",
                      "SVNR serial never starts with 0.")
    expected = sum(int(c) * w for c, w in zip(d, SVNR_WEIGHTS)) % 11
    if expected == 10:
        return Result("svnr", raw, False, "ADV-01",
                      "Check remainder is 10 — such a serial is never issued; "
                      "a digit is wrong.")
    if int(d[3]) != expected:
        return Result("svnr", raw, False, "ADV-01",
                      f"Check digit (4th position) is {d[3]}, arithmetic "
                      f"requires {expected}.")
    dd, mm, yy = int(d[4:6]), int(d[6:8]), d[8:10]
    details = {"serial": d[:3], "check_digit": d[3]}
    if mm in (13, 14):
        details["birth_date"] = "unknown (month 13/14 marker)"
    elif 1 <= mm <= 12 and 1 <= dd <= 31:
        details["birth_date"] = f"{dd:02d}.{mm:02d}.19{yy}/20{yy} (DDMMYY={d[4:]})"
    else:
        return Result("svnr", raw, False, "ADV-01",
                      f"Embedded birth date {d[4:6]}.{d[6:8]}.{yy} is not a "
                      "real day/month (13/14 would mean unknown).", details)
    return Result("svnr", raw, True, "ADV-01",
                  "SVNR passes the mod-11 check (digit 4) and the embedded "
                  "date is plausible.", details)


# ----------------------------------------------------------------- ADV-02 UID
def uid_check_digit(seven):
    total = 0
    for c, w in zip(seven, [1, 2, 1, 2, 1, 2, 1]):
        p = int(c) * w
        total += p - 9 if p > 9 else p
    return (96 - total) % 10


def check_uid(raw):
    v = re.sub(r"[\s.\-]", "", raw.strip().upper())
    if re.fullmatch(r"U\d{8}", v):
        v = "AT" + v
    if re.fullmatch(r"AT\d{8}", v):
        return Result("uid", raw, False, "ADV-02",
                      "Missing the fixed U: an Austrian UID is ATU + 8 digits, "
                      "not AT + 8 digits.")
    if not re.fullmatch(r"ATU\d{8}", v):
        return Result("uid", raw, False, "ADV-02",
                      "UID must be ATU followed by exactly 8 digits "
                      "(11 characters total).")
    expected = uid_check_digit(v[3:10])
    if int(v[10]) != expected:
        return Result("uid", raw, False, "ADV-02",
                      f"Last digit is {v[10]}, check arithmetic requires "
                      f"{expected}. A shape-only check would have passed this.")
    return Result("uid", raw, True, "ADV-02",
                  "UID passes the weighted check digit. Registration/active "
                  "status still needs VIES.", {"normalized": v})


# ---------------------------------------------------------------- ADV-03 IBAN
def check_iban(raw):
    v = re.sub(r"\s", "", raw.strip().upper())
    if not v.startswith("AT"):
        return Result("iban", raw, False, "ADV-03",
                      "Not an Austrian IBAN (must start with AT).")
    if not re.fullmatch(r"AT\d{18}", v):
        return Result("iban", raw, False, "ADV-03",
                      f"Austrian IBAN is AT + 18 digits (20 characters); "
                      f"got {len(v)} characters.")
    rearranged = v[4:] + v[:4]
    numeric = "".join(str(int(c, 36)) if c.isalpha() else c
                      for c in rearranged)
    if int(numeric) % 97 != 1:
        return Result("iban", raw, False, "ADV-03",
                      "IBAN mod-97 check fails — a digit is transposed or "
                      "mistyped.")
    return Result("iban", raw, True, "ADV-03",
                  "IBAN passes mod-97.",
                  {"blz": v[4:9], "account": v[9:],
                   "formatted": " ".join(v[i:i+4] for i in range(0, 20, 4))})


# ----------------------------------------------------------- ADV-04 Firmenbuch
def check_firmenbuch(raw):
    v = raw.strip()
    m = re.fullmatch(r"(?:FN\s*)?(\d{1,6})\s*([a-zA-Z])", v)
    if not m:
        if re.fullmatch(r"(?:FN\s*)?\d{1,6}", v):
            return Result("firmenbuch", raw, False, "ADV-04",
                          "Missing the check letter: a Firmenbuchnummer is "
                          "digits PLUS a letter (e.g. FN 123456a). Dropping "
                          "the letter breaks register searches.")
        return Result("firmenbuch", raw, False, "ADV-04",
                      "Firmenbuchnummer is up to 6 digits + one check letter, "
                      "usually written FN 123456a.")
    digits, letter = m.group(1), m.group(2).lower()
    return Result("firmenbuch", raw, True, "ADV-04",
                  "Format is right (digits + check letter). The letter's "
                  "arithmetic is not publicly documented, so this is a "
                  "format check only — verify existence in the Firmenbuch.",
                  {"normalized": f"FN {digits}{letter}"})


# -------------------------------------------------------- ADV-05 Abgabenkonto
def _q(n):
    p = 2 * n
    return p - 9 if p > 9 else p


def check_abgabenkonto(raw):
    d = _digits(raw)
    if not re.fullmatch(r"\d{9}", d):
        return Result("abgabenkonto", raw, False, "ADV-05",
                      "Abgabenkontonummer is 9 digits, written 12-345/6789 "
                      "(2-digit Finanzamt + 6 digits + check digit).")
    f, a = int(d[0]), int(d[1])
    n = [int(c) for c in d[2:8]]
    s = f + _q(a) + n[0] + _q(n[1]) + n[2] + _q(n[3]) + n[4] + _q(n[5])
    expected = (80 - s) % 10
    if int(d[8]) != expected:
        return Result("abgabenkonto", raw, False, "ADV-05",
                      f"Check digit is {d[8]}, the documented formula "
                      f"requires {expected}.")
    return Result("abgabenkonto", raw, True, "ADV-05",
                  "Abgabenkonto passes the documented check formula.",
                  {"finanzamt": d[:2],
                   "formatted": f"{d[:2]}-{d[2:5]}/{d[5:]}"})


# ----------------------------------------------------------------- ADV-06 PLZ
PLZ_REGIONS = {
    "1": "Wien (Vienna)", "2": "Niederösterreich (north/east)",
    "3": "Niederösterreich (west)", "4": "Oberösterreich",
    "5": "Salzburg", "6": "Tirol / Vorarlberg", "7": "Burgenland",
    "8": "Steiermark", "9": "Kärnten / Osttirol",
}


def check_plz(raw):
    d = raw.strip()
    if re.fullmatch(r"A-\d{4}", d.upper()):
        d = d[2:]
    if not re.fullmatch(r"\d{4}", d):
        return Result("plz", raw, False, "ADV-06",
                      "Austrian PLZ is exactly 4 digits (e.g. 1010 Wien). "
                      "A 5-digit code is German, not Austrian.")
    if d[0] == "0":
        return Result("plz", raw, False, "ADV-06",
                      "Austrian PLZ never starts with 0 (that is a German "
                      "PLZ with its leading zero).")
    return Result("plz", raw, True, "ADV-06", "PLZ format is right.",
                  {"region": PLZ_REGIONS[d[0]]})


# ---------------------------------------------------------------- ADV-07 phone
MOBILE_PREFIXES = {"650", "660", "663", "664", "665", "676", "677", "678",
                   "680", "681", "688", "690", "699"}
LANDLINE_AREAS = {"1": "Wien", "316": "Graz", "732": "Linz", "662": "Salzburg",
                  "512": "Innsbruck", "463": "Klagenfurt", "5574": "Bregenz",
                  "2622": "Wiener Neustadt", "2742": "St. Pölten",
                  "4632": "Villach", "7242": "Wels"}


def check_phone(raw):
    v = re.sub(r"[\s\-/().]", "", raw.strip())
    if v.startswith("0043"):
        v = "+43" + v[4:]
    if v.startswith("+43"):
        national = v[3:]
        if national.startswith("0"):
            return Result("phone", raw, False, "ADV-07",
                          "Trunk 0 must be dropped after +43: +43 664 …, "
                          "never +43 (0)664 … — that form is undialable.")
    elif v.startswith("0"):
        national = v[1:]
    else:
        return Result("phone", raw, False, "ADV-07",
                      "Austrian number must start with +43, 0043, or trunk 0.")
    if not national.isdigit() or not (7 <= len(national) <= 12):
        return Result("phone", raw, False, "ADV-07",
                      "National part must be 7–12 digits.")
    kind, area = "unknown", None
    for p in sorted(MOBILE_PREFIXES, key=len, reverse=True):
        if national.startswith(p):
            kind, area = "mobile", p
            break
    if kind == "unknown":
        for p in sorted(LANDLINE_AREAS, key=len, reverse=True):
            if national.startswith(p):
                kind, area = "landline", LANDLINE_AREAS[p]
                break
    if kind == "unknown" and national.startswith("6"):
        kind = "mobile (unlisted 6xx prefix — verify)"
    return Result("phone", raw, True, "ADV-07",
                  f"Dialable Austrian {kind} number.",
                  {"e164": "+43" + national, "type": kind, "area": area})


# ----------------------------------------------------------------- ADV-08 BIC
def check_bic(raw):
    v = raw.strip().upper()
    if not re.fullmatch(r"[A-Z]{4}AT[A-Z0-9]{2}([A-Z0-9]{3})?", v):
        return Result("bic", raw, False, "ADV-08",
                      "Austrian BIC is 8 or 11 characters with AT in "
                      "positions 5–6 (e.g. BKAUATWW).")
    return Result("bic", raw, True, "ADV-08",
                  "BIC shape is right (format only; no register lookup).",
                  {"bank_code": v[:4], "location": v[6:8]})


CHECKS = {"svnr": check_svnr, "uid": check_uid, "iban": check_iban,
          "firmenbuch": check_firmenbuch, "fn": check_firmenbuch,
          "abgabenkonto": check_abgabenkonto, "plz": check_plz,
          "phone": check_phone, "bic": check_bic}


def detect(raw):
    """Guess the identifier type from its shape; ambiguous shapes say so."""
    v = raw.strip()
    compact = re.sub(r"[\s\-/().]", "", v.upper())
    if compact.startswith("ATU") or re.fullmatch(r"U\d{8}", compact):
        return check_uid(v)
    if compact.startswith("AT") and len(compact) >= 15:
        return check_iban(v)
    if re.match(r"(?i)^FN\b", v) or re.fullmatch(r"\d{1,6}[a-zA-Z]", compact):
        return check_firmenbuch(v)
    if re.fullmatch(r"[A-Z]{4}AT[A-Z0-9]{2}([A-Z0-9]{3})?", compact):
        return check_bic(v)
    if compact.startswith(("+43", "0043")) or re.match(r"^0[1-9]", compact):
        # 10-digit starting 0 could be phone; SVNR never starts with 0
        return check_phone(v)
    if re.fullmatch(r"\d{10}", compact):
        return check_svnr(v)
    if re.fullmatch(r"\d{9}", compact):
        return check_abgabenkonto(v)
    if re.fullmatch(r"\d{4}", compact):
        return check_plz(v)
    return Result("unknown", raw, False, "ADV-00",
                  "Shape matches no Austrian identifier I know. A bare "
                  "8-digit number is NOT a UID (the U matters) and a bare "
                  "6-digit number is NOT a Firmenbuchnummer (the letter "
                  "matters).")


def format_value(kind, raw):
    r = CHECKS[kind](raw) if kind in CHECKS else detect(raw)
    if not r.valid:
        return r
    d = r.details
    pretty = (d.get("formatted") or d.get("normalized") or d.get("e164")
              or raw.strip())
    if r.kind == "svnr":
        digs = _digits(raw)
        pretty = f"{digs[:4]} {digs[4:]}"
    return Result(r.kind, pretty, True, r.code, "Formatted.", d)


HEADER_HINTS = [
    ("svnr", ("svnr", "vsnr", "sozialversicherung", "e-card", "ecard")),
    ("uid", ("uid", "atu", "vat", "umsatzsteuer")),
    ("iban", ("iban",)),
    ("firmenbuch", ("firmenbuch", "fn", "register")),
    ("abgabenkonto", ("abgabenkonto", "steuernummer", "finanzamt")),
    ("plz", ("plz", "postleitzahl", "zip")),
    ("phone", ("telefon", "phone", "handy", "mobil", "tel")),
    ("bic", ("bic", "swift")),
]


def audit_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(fh, dialect=dialect))
    if not rows:
        return []
    columns = {}
    for col in rows[0].keys():
        if col is None:
            continue
        low = col.strip().lower()
        for kind, hints in HEADER_HINTS:
            if any(h in low for h in hints):
                columns[col] = kind
                break
    problems = []
    for i, row in enumerate(rows, start=2):
        for col, kind in columns.items():
            val = (row.get(col) or "").strip()
            if not val:
                continue
            r = CHECKS[kind](val)
            if not r.valid:
                problems.append({"row": i, "column": col, "kind": kind,
                                 "value": val, "code": r.code,
                                 "message": r.message})
    return problems


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "check" and len(rest) >= 2 and rest[0] in CHECKS:
        r = CHECKS[rest[0]](" ".join(rest[1:]))
    elif cmd == "detect" and rest:
        r = detect(" ".join(rest))
    elif cmd == "format" and len(rest) >= 2:
        r = format_value(rest[0], " ".join(rest[1:]))
    elif cmd == "audit" and rest:
        problems = audit_csv(rest[0])
        if as_json:
            print(json.dumps(problems, ensure_ascii=False, indent=2))
        elif problems:
            for p in problems:
                print(f"row {p['row']} [{p['column']}] {p['value']!r} "
                      f"{p['code']}: {p['message']}")
        else:
            print("No problems found in the recognised identifier columns.")
        return 1 if problems else 0
    else:
        print(__doc__)
        return 2
    if as_json:
        print(json.dumps(r.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"{'OK ' if r.valid else 'BAD'} {r.code} {r.kind}: {r.message}")
        for k, v in r.details.items():
            if v is not None:
                print(f"    {k}: {v}")
    return 0 if r.valid else 1


if __name__ == "__main__":
    sys.exit(main())
