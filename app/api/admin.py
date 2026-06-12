import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.order import Order, OrderStatus
from app.models.sms_event import SmsEvent
from app.services.notifier import notify_order_paid
from app.services.payment_matcher import expire_stale_orders

router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory="app/templates")
security = HTTPBasic()


def verify_admin(credentials: HTTPBasicCredentials = Depends(security)) -> None:
    settings = get_settings()
    valid_user = secrets.compare_digest(credentials.username, "admin")
    valid_pass = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (valid_user and valid_pass):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )


@router.get("/orders", response_class=HTMLResponse)
def admin_orders(
    request: Request,
    db: Session = Depends(get_db),
    _: None = Depends(verify_admin),
):
    expire_stale_orders(db)
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    sms_events = db.query(SmsEvent).order_by(SmsEvent.received_at.desc()).limit(50).all()
    return templates.TemplateResponse(
        request,
        "admin/orders.html",
        {"orders": orders, "sms_events": sms_events},
    )


@router.post("/orders/{order_id}/fulfill")
def manual_fulfill(
    order_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verify_admin),
):
    import uuid

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status == OrderStatus.paid:
        return RedirectResponse(url="/admin/orders", status_code=303)

    order.status = OrderStatus.paid
    order.download_token = str(uuid.uuid4())
    order.paid_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(order)

    notify_order_paid(order, order.product.title)
    return RedirectResponse(url="/admin/orders", status_code=303)


@router.post("/expire-orders")
def expire_orders(
    db: Session = Depends(get_db),
    _: None = Depends(verify_admin),
):
    count = expire_stale_orders(db)
    return {"expired": count}
