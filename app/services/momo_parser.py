import re
from dataclasses import dataclass


@dataclass
class ParsedMoMoSms:
    reference: str | None
    amount: float | None
    tx_id: str | None
    counterparty_name: str | None
    counterparty_phone: str | None
    is_payment_received: bool
    confidence: float


RECEIVED_PATTERNS = [
    re.compile(
        r"Payment received for GHS (?P<amount>[\d,]+\.?\d*)"
        r"(?: from (?P<name>[A-Z][A-Z '`-]+))?(?:\s*\((?P<phone>\d+)\))?"
        r".*?Reference:\s*(?P<reference>[^.\n]+)"
        r".*?Transaction ID:\s*(?P<tx_id>\d+)",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"You have received GHS (?P<amount>[\d,]+\.?\d*)"
        r" from (?P<name>[A-Z][A-Z '`-]+)(?:\s*\((?P<phone>\d+)\))?"
        r".*?Reference:\s*(?P<reference>[^.\n]+)"
        r".*?Transaction ID:\s*(?P<tx_id>\d+)",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"Payment received for GHS (?P<amount>[\d,]+\.?\d*)"
        r".*?Transaction ID:\s*(?P<tx_id>\d+)",
        re.IGNORECASE | re.DOTALL,
    ),
]

REFERENCE_ONLY = re.compile(r"Reference:\s*(?P<reference>PP-[A-Z0-9]+)", re.IGNORECASE)
AMOUNT_ONLY = re.compile(r"(?:received for|have received) GHS (?P<amount>[\d,]+\.?\d*)", re.IGNORECASE)
TX_ID_ONLY = re.compile(r"Transaction ID:\s*(?P<tx_id>\d+)", re.IGNORECASE)


def _parse_amount(value: str | None) -> float | None:
    if not value:
        return None
    return float(value.replace(",", ""))


def _clean_reference(value: str | None) -> str | None:
    if not value:
        return None
    return value.strip().upper()


def parse_momo_sms(body: str, sender_id: str | None = None) -> ParsedMoMoSms:
    text = body.strip()
    is_received = "payment received" in text.lower() or "you have received" in text.lower()

    for pattern in RECEIVED_PATTERNS:
        match = pattern.search(text)
        if match:
            groups = match.groupdict()
            return ParsedMoMoSms(
                reference=_clean_reference(groups.get("reference")),
                amount=_parse_amount(groups.get("amount")),
                tx_id=groups.get("tx_id"),
                counterparty_name=(groups.get("name") or "").strip() or None,
                counterparty_phone=groups.get("phone"),
                is_payment_received=is_received,
                confidence=0.95,
            )

    ref_match = REFERENCE_ONLY.search(text)
    amount_match = AMOUNT_ONLY.search(text)
    tx_match = TX_ID_ONLY.search(text)

    if ref_match or amount_match or tx_match:
        return ParsedMoMoSms(
            reference=_clean_reference(ref_match.group("reference") if ref_match else None),
            amount=_parse_amount(amount_match.group("amount") if amount_match else None),
            tx_id=tx_match.group("tx_id") if tx_match else None,
            counterparty_name=None,
            counterparty_phone=None,
            is_payment_received=is_received,
            confidence=0.7,
        )

    return ParsedMoMoSms(
        reference=None,
        amount=None,
        tx_id=None,
        counterparty_name=None,
        counterparty_phone=None,
        is_payment_received=is_received,
        confidence=0.0,
    )
