import logging

import httpx

from app.config import get_settings
from app.models.order import Order

logger = logging.getLogger(__name__)


from app.utils.phone import normalize_phone as _normalize_phone


def build_download_url(order: Order) -> str:
    settings = get_settings()
    return f"{settings.base_url.rstrip('/')}/download/{order.download_token}"


def send_sms(phone: str, message: str) -> bool:
    settings = get_settings()
    if not settings.africastalking_api_key or not settings.africastalking_username:
        logger.warning("Africa's Talking not configured; SMS not sent: %s", message)
        return False

    url = "https://api.africastalking.com/version1/messaging"
    headers = {
        "apiKey": settings.africastalking_api_key,
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }
    data = {
        "username": settings.africastalking_username,
        "to": _normalize_phone(phone),
        "message": message,
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post(url, headers=headers, data=data)
            response.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        logger.error("Failed to send SMS: %s", exc)
        return False


def send_whatsapp(phone: str, message: str) -> bool:
    settings = get_settings()
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        logger.warning("WhatsApp not configured; message not sent: %s", message)
        return False

    url = (
        f"https://graph.facebook.com/v21.0/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    headers = {
        "Authorization": f"Bearer {settings.whatsapp_access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": _normalize_phone(phone),
        "type": "text",
        "text": {"body": message},
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        logger.error("Failed to send WhatsApp message: %s", exc)
        return False


def notify_order_paid(order: Order, product_title: str) -> None:
    download_url = build_download_url(order)
    message = (
        f"Your PurplePay order for '{product_title}' is confirmed. "
        f"Download here: {download_url}"
    )
    send_sms(order.customer_phone, message)
    if order.customer_whatsapp:
        send_whatsapp(order.customer_whatsapp, message)
