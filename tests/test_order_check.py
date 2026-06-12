from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models.order import Order, OrderStatus
from app.models.product import Product, ProductType


def _seed_order():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    existing = db.query(Order).filter(Order.reference_code == "PP-CHECK1").first()
    if existing:
        db.close()
        return

    product = Product(
        slug="check-book",
        title="Check Book",
        description="Test",
        price_ghs=20.00,
        product_type=ProductType.ebook,
        file_path="storage/products/check.pdf",
        is_active=True,
    )
    db.add(product)
    db.commit()

    order = Order(
        product_id=product.id,
        reference_code="PP-CHECK1",
        customer_phone="233241234567",
        expected_amount=20.00,
        status=OrderStatus.pending,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1),
    )
    db.add(order)
    db.commit()
    db.close()


def test_check_order_form_renders():
    with TestClient(app) as client:
        response = client.get("/orders/check")
    assert response.status_code == 200
    assert "Check Your Order" in response.text


def test_check_order_lookup_redirects_on_match():
    _seed_order()
    with TestClient(app) as client:
        response = client.post(
            "/orders/check",
            data={"customer_phone": "0241234567", "reference_code": "PP-CHECK1"},
            follow_redirects=False,
        )
    assert response.status_code == 303
    assert response.headers["location"] == "/orders/PP-CHECK1/pay"


def test_check_order_lookup_rejects_wrong_phone():
    _seed_order()
    with TestClient(app) as client:
        response = client.post(
            "/orders/check",
            data={"customer_phone": "0249999888", "reference_code": "PP-CHECK1"},
        )
    assert response.status_code == 403
    assert "does not match" in response.text
