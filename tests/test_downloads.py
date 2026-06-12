import uuid
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.api.downloads import download_product
from app.models.order import Order, OrderStatus
from app.models.product import Product, ProductType


@pytest.fixture
def db(tmp_path, monkeypatch):
    product_file = tmp_path / "book.pdf"
    product_file.write_bytes(b"pdf-content")

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    product = Product(
        slug="test-book",
        title="Test Book",
        description="Test",
        price_ghs=25.00,
        product_type=ProductType.ebook,
        file_path=str(product_file),
        is_active=True,
    )
    session.add(product)
    session.commit()

    token = str(uuid.uuid4())
    order = Order(
        product_id=product.id,
        reference_code="PP-DLTEST",
        customer_phone="233241234567",
        expected_amount=25.00,
        status=OrderStatus.paid,
        download_token=token,
        download_count=0,
        paid_at=datetime.now(timezone.utc).replace(tzinfo=None),
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1),
    )
    session.add(order)
    session.commit()

    monkeypatch.setenv("DOWNLOAD_MAX_COUNT", "3")
    from app.config import get_settings

    get_settings.cache_clear()
    yield session, token
    get_settings.cache_clear()
    session.close()


def test_download_allows_up_to_max_count(db):
    session, token = db

    for _ in range(3):
        response = download_product(token, db=session)
        assert response.path.exists()

    order = session.query(Order).first()
    assert order.download_count == 3

    with pytest.raises(HTTPException) as exc:
        download_product(token, db=session)
    assert exc.value.status_code == 403
    assert exc.value.detail == "Download limit reached"
