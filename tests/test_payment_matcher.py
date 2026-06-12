from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.order import Order, OrderStatus
from app.models.product import Product, ProductType
from app.services.momo_parser import ParsedMoMoSms
from app.config import get_settings
from app.services.payment_matcher import match_payment


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    product = Product(
        slug="test-book",
        title="Test Book",
        description="Test",
        price_ghs=25.00,
        product_type=ProductType.ebook,
        file_path="storage/products/test.pdf",
        is_active=True,
    )
    session.add(product)
    session.commit()

    order = Order(
        product_id=product.id,
        reference_code="PP-TEST01",
        customer_phone="233241234567",
        expected_amount=25.00,
        status=OrderStatus.pending,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1),
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    yield session
    session.close()


def _parsed(
    reference="PP-TEST01",
    amount=25.00,
    tx_id="123456",
    counterparty_phone="233241234567",
):
    return ParsedMoMoSms(
        reference=reference,
        amount=amount,
        tx_id=tx_id,
        counterparty_name="Test User",
        counterparty_phone=counterparty_phone,
        is_payment_received=True,
        confidence=0.95,
    )


def test_successful_match(db):
    result = match_payment(db, _parsed(), raw_body="test sms")
    assert result.success is True
    assert result.order.status == OrderStatus.paid
    assert result.order.download_token is not None
    assert result.order.momo_tx_id == "123456"


def test_amount_mismatch_increments_attempts(db):
    result = match_payment(db, _parsed(amount=20.00), raw_body="test sms")
    assert result.success is False
    assert result.order.verification_attempts == 1
    assert result.order.status == OrderStatus.pending


def test_lock_after_three_failures(db):
    for _ in range(3):
        match_payment(db, _parsed(amount=10.00), raw_body="test sms")

    order = db.query(Order).first()
    db.refresh(order)
    assert order.status == OrderStatus.locked
    assert order.verification_attempts == 3


def test_duplicate_tx_id_on_paid_order(db):
    match_payment(db, _parsed(tx_id="999"), raw_body="first sms")
    result = match_payment(db, _parsed(tx_id="999"), raw_body="duplicate sms")
    assert result.success is True
    assert "duplicate" in result.message.lower()


def test_unknown_reference_no_order_lock(db):
    result = match_payment(db, _parsed(reference="PP-UNKNOWN"), raw_body="test sms")
    assert result.success is False
    assert result.order is None


def test_strict_phone_match_rejects_wrong_payer(db, monkeypatch):
    monkeypatch.setenv("STRICT_PHONE_MATCH", "true")
    get_settings.cache_clear()

    result = match_payment(
        db,
        _parsed(counterparty_phone="233209998877"),
        raw_body="test sms",
    )
    assert result.success is False
    assert result.order.verification_attempts == 1
    assert "phone" in result.message.lower()

    get_settings.cache_clear()


def test_strict_phone_match_accepts_matching_payer(db, monkeypatch):
    monkeypatch.setenv("STRICT_PHONE_MATCH", "true")
    get_settings.cache_clear()

    result = match_payment(db, _parsed(counterparty_phone="0241234567"), raw_body="test sms")
    assert result.success is True
    assert result.order.status == OrderStatus.paid

    get_settings.cache_clear()


def test_lenient_mode_allows_different_payer_phone(db, monkeypatch):
    monkeypatch.setenv("STRICT_PHONE_MATCH", "false")
    get_settings.cache_clear()

    result = match_payment(
        db,
        _parsed(counterparty_phone="233209998877"),
        raw_body="test sms",
    )
    assert result.success is True

    get_settings.cache_clear()


def test_phone_amount_fallback_without_reference(db):
    parsed = ParsedMoMoSms(
        reference=None,
        amount=25.00,
        tx_id="555001",
        counterparty_name="Test User",
        counterparty_phone="233241234567",
        is_payment_received=True,
        confidence=0.7,
    )
    result = match_payment(db, parsed, raw_body="test sms no ref")
    assert result.success is True
    assert result.order.status == OrderStatus.paid
    assert result.order.reference_code == "PP-TEST01"


def test_phone_amount_fallback_requires_phone_and_amount(db):
    parsed = ParsedMoMoSms(
        reference=None,
        amount=25.00,
        tx_id="555002",
        counterparty_name="Test User",
        counterparty_phone=None,
        is_payment_received=True,
        confidence=0.7,
    )
    result = match_payment(db, parsed, raw_body="test sms no ref")
    assert result.success is False
    assert "reference" in result.message.lower()


def test_phone_amount_fallback_rejects_ambiguous_orders(db):
    second = Order(
        product_id=db.query(Product).first().id,
        reference_code="PP-TEST02",
        customer_phone="233241234567",
        expected_amount=25.00,
        status=OrderStatus.pending,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1),
    )
    db.add(second)
    db.commit()

    parsed = ParsedMoMoSms(
        reference=None,
        amount=25.00,
        tx_id="555003",
        counterparty_name="Test User",
        counterparty_phone="233241234567",
        is_payment_received=True,
        confidence=0.7,
    )
    result = match_payment(db, parsed, raw_body="test sms ambiguous")
    assert result.success is False
    assert "multiple" in result.message.lower()
