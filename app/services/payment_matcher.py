import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.order import Order, OrderStatus, VerificationAttempt
from app.models.sms_event import SmsEvent
from app.services.momo_parser import ParsedMoMoSms
from app.utils.phone import normalize_phone, phones_match

MAX_ATTEMPTS = 3


class MatchResult:
    def __init__(self, success: bool, message: str, order: Order | None = None):
        self.success = success
        self.message = message
        self.order = order


def _log_attempt(
    db: Session,
    order: Order | None,
    source: str,
    reason: str,
) -> None:
    db.add(
        VerificationAttempt(
            order_id=order.id if order else None,
            source=source,
            reason=reason,
        )
    )


def _increment_failure(db: Session, order: Order | None, reason: str) -> MatchResult:
    if order is None:
        return MatchResult(False, reason)

    order.verification_attempts += 1
    _log_attempt(db, order, "sms", reason)

    if order.verification_attempts >= MAX_ATTEMPTS:
        order.status = OrderStatus.locked
        db.commit()
        return MatchResult(False, f"Order locked after {MAX_ATTEMPTS} failed attempts", order)

    db.commit()
    return MatchResult(
        False,
        f"{reason}. Attempt {order.verification_attempts}/{MAX_ATTEMPTS}",
        order,
    )


def expire_stale_orders(db: Session) -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    stale = (
        db.query(Order)
        .filter(Order.status == OrderStatus.pending, Order.expires_at < now)
        .all()
    )
    for order in stale:
        order.status = OrderStatus.expired
    if stale:
        db.commit()
    return len(stale)


def _amounts_match(expected: float, received: float) -> bool:
    return abs(expected - received) <= 0.01


def _find_order_by_phone_amount(db: Session, parsed: ParsedMoMoSms) -> tuple[Order | None, str]:
    if parsed.amount is None or not parsed.counterparty_phone:
        return None, "no_reference"

    pending = db.query(Order).filter(Order.status == OrderStatus.pending).all()
    matches = [
        order
        for order in pending
        if _amounts_match(float(order.expected_amount), float(parsed.amount))
        and phones_match(order.customer_phone, parsed.counterparty_phone)
    ]

    if not matches:
        return None, "no_reference_phone_amount"
    if len(matches) > 1:
        return None, "ambiguous_phone_amount"

    return matches[0], "phone_amount_fallback"


def _resolve_order(db: Session, parsed: ParsedMoMoSms) -> tuple[Order | None, str]:
    if parsed.reference:
        order = (
            db.query(Order)
            .filter(Order.reference_code == parsed.reference.upper())
            .first()
        )
        if not order:
            return None, "order_not_found"
        return order, "reference"

    return _find_order_by_phone_amount(db, parsed)


def _confirm_payment(
    db: Session,
    order: Order,
    parsed: ParsedMoMoSms,
    sms_event: SmsEvent,
    match_source: str,
) -> MatchResult:
    sms_event.matched_order_id = order.id

    if order.status == OrderStatus.paid:
        if parsed.tx_id and order.momo_tx_id == parsed.tx_id:
            sms_event.match_result = "duplicate_sms"
            db.commit()
            return MatchResult(True, "Payment already confirmed (duplicate SMS)", order)
        sms_event.match_result = "already_paid"
        db.commit()
        return MatchResult(False, "Order already paid", order)

    if order.status == OrderStatus.locked:
        sms_event.match_result = "locked"
        db.commit()
        return MatchResult(False, "Order is locked due to too many failed attempts", order)

    if order.status == OrderStatus.expired:
        sms_event.match_result = "expired"
        db.commit()
        return MatchResult(False, "Order has expired", order)

    if order.status != OrderStatus.pending:
        sms_event.match_result = f"invalid_status_{order.status.value}"
        db.commit()
        return MatchResult(False, f"Order status is {order.status.value}", order)

    if parsed.tx_id:
        existing = db.query(Order).filter(Order.momo_tx_id == parsed.tx_id).first()
        if existing and existing.id != order.id:
            return _increment_failure(db, order, "Transaction ID already used by another order")

    if parsed.amount is None:
        return _increment_failure(db, order, "Could not parse payment amount from SMS")

    settings = get_settings()
    if settings.strict_phone_match:
        if not parsed.counterparty_phone:
            return _increment_failure(
                db,
                order,
                "Could not verify payer phone from SMS",
            )
        if not phones_match(order.customer_phone, parsed.counterparty_phone):
            return _increment_failure(
                db,
                order,
                "Payer phone does not match order phone",
            )

    expected = float(order.expected_amount)
    received = float(parsed.amount)
    if not _amounts_match(expected, received):
        return _increment_failure(
            db,
            order,
            f"Amount mismatch: expected GHS {expected:.2f}, received GHS {received:.2f}",
        )

    order.status = OrderStatus.paid
    order.momo_tx_id = parsed.tx_id
    order.download_token = str(uuid.uuid4())
    order.paid_at = datetime.now(timezone.utc).replace(tzinfo=None)
    sms_event.match_result = (
        "success_phone_amount_fallback" if match_source == "phone_amount_fallback" else "success"
    )
    _log_attempt(db, order, "sms", "Payment matched successfully")
    db.commit()
    db.refresh(order)
    return MatchResult(True, "Payment confirmed", order)


def match_payment(
    db: Session,
    parsed: ParsedMoMoSms,
    raw_body: str,
    sender_id: str | None = None,
) -> MatchResult:
    expire_stale_orders(db)

    sms_event = SmsEvent(
        raw_body=raw_body,
        sender_id=sender_id,
        parsed_reference=parsed.reference,
        parsed_amount=parsed.amount,
        parsed_tx_id=parsed.tx_id,
        parsed_sender_phone=(
            normalize_phone(parsed.counterparty_phone)
            if parsed.counterparty_phone
            else None
        ),
        match_result="pending",
    )
    db.add(sms_event)
    db.flush()

    if not parsed.is_payment_received:
        sms_event.match_result = "not_payment_received"
        db.commit()
        return MatchResult(False, "SMS is not a payment received notification")

    order, match_source = _resolve_order(db, parsed)

    if not order:
        if match_source == "order_not_found":
            sms_event.match_result = "order_not_found"
            db.commit()
            return MatchResult(False, f"No order found for reference {parsed.reference}")
        if match_source == "ambiguous_phone_amount":
            sms_event.match_result = "ambiguous_phone_amount"
            db.commit()
            return MatchResult(
                False,
                "Multiple pending orders match payer phone and amount",
            )
        sms_event.match_result = match_source
        db.commit()
        return MatchResult(False, "No reference code found in SMS")

    return _confirm_payment(db, order, parsed, sms_event, match_source)
