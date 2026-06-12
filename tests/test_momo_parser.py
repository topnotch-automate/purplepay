from pathlib import Path

from app.services.momo_parser import parse_momo_sms

FIXTURES = Path(__file__).parent / "fixtures" / "sms_samples.txt"


def _load_samples() -> list[str]:
    return [line.strip() for line in FIXTURES.read_text().splitlines() if line.strip()]


def test_parse_standard_mtn_received_sms():
    sms = (
        "Payment received for GHS 25.00 from KWAME MENSAH. Current Balance: GHS 500.00. "
        "Reference: PP-A7K9M2. Transaction ID: 76712833868. Fee charged: GHS 0.00"
    )
    result = parse_momo_sms(sms, sender_id="MobileMoney")

    assert result.is_payment_received is True
    assert result.reference == "PP-A7K9M2"
    assert result.amount == 25.00
    assert result.tx_id == "76712833868"
    assert result.counterparty_name == "KWAME MENSAH"
    assert result.confidence >= 0.9


def test_parse_alternate_mtn_format_with_phone():
    sms = (
        "MTN Mobile Money: You have received GHS 50.00 from AKOSUA BOATENG (233241234567) "
        "on 2025-06-05 at 10:30:00. Your new balance is GHS 550.00. "
        "Reference: PP-B3N8K4. Transaction ID: 88123456789."
    )
    result = parse_momo_sms(sms)

    assert result.reference == "PP-B3N8K4"
    assert result.amount == 50.00
    assert result.tx_id == "88123456789"
    assert result.counterparty_phone == "233241234567"


def test_parse_sms_without_reference():
    sms = (
        "Payment received for GHS 100.00 from JOHN DOE. Current Balance: GHS 600.00. "
        "Transaction ID: 99112233445. Fee charged: GHS 0.00"
    )
    result = parse_momo_sms(sms)

    assert result.is_payment_received is True
    assert result.reference is None
    assert result.amount == 100.00
    assert result.tx_id == "99112233445"


def test_parse_non_payment_sms():
    sms = "Your MTN data bundle of 2GB has been activated successfully."
    result = parse_momo_sms(sms)

    assert result.is_payment_received is False
    assert result.reference is None
    assert result.confidence == 0.0


def test_all_fixture_samples_parse_amount_or_reference():
    samples = _load_samples()
    assert len(samples) >= 3

    for sms in samples:
        result = parse_momo_sms(sms)
        if "Payment received" in sms or "You have received" in sms:
            assert result.amount is not None
        if "PP-" in sms:
            assert result.reference is not None
