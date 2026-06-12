from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.order import Order, OrderStatus

router = APIRouter(tags=["downloads"])


@router.get("/download/{token}")
def download_product(token: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.download_token == token).first()
    if not order:
        raise HTTPException(status_code=404, detail="Download not found")

    if order.status != OrderStatus.paid:
        raise HTTPException(status_code=403, detail="Order is not paid")

    settings = get_settings()
    if order.paid_at:
        expiry = order.paid_at + timedelta(hours=settings.download_token_hours)
        if datetime.now(timezone.utc).replace(tzinfo=None) > expiry:
            raise HTTPException(status_code=410, detail="Download link has expired")

    if order.download_count >= settings.download_max_count:
        raise HTTPException(status_code=403, detail="Download limit reached")

    file_path = Path(order.product.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Product file not found")

    order.download_count += 1
    db.commit()

    return FileResponse(
        path=file_path,
        filename=file_path.name,
        media_type="application/octet-stream",
    )
