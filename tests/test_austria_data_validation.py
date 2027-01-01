import csv
import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENGINE = ROOT / "skills/austria-data-validation/scripts/austria_data_validation.py"
spec = importlib.util.spec_from_file_location("adv", ENGINE)
adv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adv)


# ADV-01 SVNR — published worked example 1237 010180 (check digit 7)
def test_svnr_valid_example():
    r = adv.check_svnr("1237 010180")
    assert r.valid and r.details["serial"] == "123"


def test_svnr_wrong_check_digit():
    assert not adv.check_svnr("1238 010180").valid


def test_svnr_every_single_digit_typo_caught():
    base = "1237010180"
    for i in range(10):
        for d in "0123456789":
            if d == base[i]:
                continue
            mutated = base[:i] + d + base[i + 1:]
            # a mutated birth date can stay a real date, but the check
            # digit must then fail — so no single typo can pass
            assert not adv.check_svnr(mutated).valid, mutated


def test_svnr_unknown_birth_month_13():
    # build a serial whose check digit fits month 13
    for serial in range(100, 1000):
        d = f"{serial}0" + "011380"
        exp = sum(int(c) * w for c, w in zip(d, adv.SVNR_WEIGHTS)) % 11
        if exp < 10:
            cand = f"{serial}{exp}011380"
            r = adv.check_svnr(cand)
            assert r.valid and "unknown" in r.details["birth_date"]
            return
    raise AssertionError("no serial found")


def test_svnr_leading_zero_and_length():
    assert not adv.check_svnr("0127010180").valid
    assert not adv.check_svnr("123701018").valid


# ADV-02 UID — VIES-style example ATU13585627 (check digit 7)
def test_uid_valid_and_invalid():
    assert adv.check_uid("ATU13585627").valid
    assert adv.check_uid("atu 1358 5627").valid
    assert not adv.check_uid("ATU13585628").valid
    assert not adv.check_uid("ATU12345678").valid  # placeholder fails


def test_uid_missing_u_named():
    r = adv.check_uid("AT13585627")
    assert not r.valid and "U" in r.message


# ADV-03 IBAN — the standard AT example
def test_iban_valid_split():
    r = adv.check_iban("AT61 1904 3002 3457 3201")
    assert r.valid and r.details["blz"] == "19043"
    assert r.details["account"] == "00234573201"


def test_iban_transposition_caught():
    assert not adv.check_iban("AT61 1904 3002 3457 3210").valid
    assert not adv.check_iban("AT61190430023457320").valid  # 19 chars


# ADV-04 Firmenbuch — format only, letter required
def test_firmenbuch_letter_required():
    assert adv.check_firmenbuch("FN 123456a").valid
    assert adv.check_firmenbuch("508415w").valid
    r = adv.check_firmenbuch("FN 123456")
    assert not r.valid and "letter" in r.message
    assert not adv.check_firmenbuch("FN 1234567a").valid


# ADV-05 Abgabenkonto — documented example 98-123/4560
def test_abgabenkonto_documented_example():
    r = adv.check_abgabenkonto("98-123/4560")
    assert r.valid and r.details["finanzamt"] == "98"
    assert not adv.check_abgabenkonto("98-123/4561").valid


# ADV-06 PLZ
def test_plz_regions_and_german_trap():
    assert adv.check_plz("1010").details["region"].startswith("Wien")
    assert adv.check_plz("8010").details["region"] == "Steiermark"
    assert not adv.check_plz("01067").valid   # Dresden, not Austria
    assert not adv.check_plz("10115").valid   # Berlin length


# ADV-07 phone
def test_phone_mobile_landline_e164():
    r = adv.check_phone("0664 1234567")
    assert r.valid and r.details["e164"] == "+436641234567"
    assert r.details["type"] == "mobile"
    r = adv.check_phone("+43 1 5123456")
    assert r.valid and r.details["area"] == "Wien"
    assert adv.check_phone("0043 316 123456").valid


def test_phone_trunk_zero_after_country_code_rejected():
    r = adv.check_phone("+43 (0)664 1234567")
    assert not r.valid and "undialable" in r.message


# ADV-08 BIC
def test_bic():
    assert adv.check_bic("BKAUATWW").valid
    assert adv.check_bic("BKAUATWWXXX").valid
    assert not adv.check_bic("BKAUDEWW").valid
    assert not adv.check_bic("BKAUATW").valid


# detect
def test_detect_routes_and_refuses_bare_numbers():
    assert adv.detect("ATU13585627").kind == "uid"
    assert adv.detect("AT61 1904 3002 3457 3201").kind == "iban"
    assert adv.detect("1237010180").kind == "svnr"
    assert adv.detect("1010").kind == "plz"
    assert adv.detect("06641234567").kind == "phone"
    assert adv.detect("13585627").kind == "unknown"  # bare 8 digits != UID


def test_format():
    assert adv.format_value("phone", "0664 1234567").value == "+436641234567"
    assert adv.format_value("svnr", "1237010180").value == "1237 010180"
    assert adv.format_value("abgabenkonto", "981234560").value == "98-123/4560"


def test_audit_csv(tmp_path=None):
    path = ROOT / "tests/fixtures/sample-kunden.csv"
    problems = adv.audit_csv(str(path))
    codes = {(p["row"], p["code"]) for p in problems}
    assert (3, "ADV-02") in codes       # bad UID check digit
    assert (4, "ADV-06") in codes       # German PLZ in Austrian file
    assert (5, "ADV-07") in codes       # +43 (0) phone
    assert all(p["row"] != 2 for p in problems)  # clean row untouched


def test_cli_exit_codes():
    ok = subprocess.run([sys.executable, str(ENGINE), "check", "uid",
                         "ATU13585627"], capture_output=True, text=True)
    bad = subprocess.run([sys.executable, str(ENGINE), "check", "uid",
                          "ATU13585628"], capture_output=True, text=True)
    assert ok.returncode == 0 and bad.returncode == 1


if __name__ == "__main__":
    fns = [(k, v) for k, v in sorted(globals().items())
           if k.startswith("test_") and callable(v)]
    failed = 0
    for name, fn in fns:
        try:
            fn()
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(fns) - failed}/{len(fns)} tests passing")
    sys.exit(1 if failed else 0)
