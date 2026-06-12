from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.services.momo_parser import parse_momo_sms
from app.services.notifier import notify_order_paid
from app.services.payment_matcher import match_payment

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/sms")
async def receive_sms(
    request: Request,
    db: Session = Depends(get_db),
    x_purplepay_secret: str | None = Header(default=None),
):
    settings = get_settings()
    if x_purplepay_secret != settings.webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")

    payload = await request.json()
    body = payload.get("body", "")
    sender_id = payload.get("from") or payload.get("from_")

    if not body:
        raise HTTPException(status_code=400, detail="Missing SMS body")

    parsed = parse_momo_sms(body, sender_id=sender_id)
    result = match_payment(db, parsed, raw_body=body, sender_id=sender_id)

    if result.success and result.order and result.order.status.value == "paid":
        notify_order_paid(result.order, result.order.product.title)

    return {
        "success": result.success,
        "message": result.message,
        "reference": result.order.reference_code if result.order else None,
    }
