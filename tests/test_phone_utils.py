from app.utils.phone import normalize_phone, phones_match


def test_normalize_local_format():
    assert normalize_phone("0241234567") == "233241234567"


def test_normalize_international_format():
    assert normalize_phone("233241234567") == "233241234567"


def test_phones_match_different_formats():
    assert phones_match("233241234567", "0241234567") is True


def test_phones_mismatch():
    assert phones_match("233241234567", "233209998877") is False
