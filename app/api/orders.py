from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.limiter import limiter
from app.database import get_db
from app.models.order import Order, OrderStatus
from app.models.product import Product
from app.schemas.order import OrderCreate
from app.services.payment_matcher import expire_stale_orders
from app.utils.phone import normalize_phone, phones_match

router = APIRouter(tags=["orders"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/products/{slug}/checkout", response_class=HTMLResponse)
def checkout_form(slug: str, request: Request, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.slug == slug, Product.is_active.is_(True)).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "checkout.html",
        {
            "product": product,
            "momo_number": settings.momo_merchant_number,
            "momo_name": settings.momo_merchant_name,
        },
    )


@router.post("/orders")
@limiter.limit(lambda: get_settings().order_rate_limit)
def create_order(
    request: Request,
    order_in: OrderCreate,
    db: Session = Depends(get_db),
):
    from app.services.reference import generate_reference_code

    product = (
        db.query(Product)
        .filter(Product.slug == order_in.product_slug, Product.is_active.is_(True))
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    settings = get_settings()
    reference = generate_reference_code(db)
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
        minutes=settings.order_expiry_minutes
    )

    order = Order(
        product_id=product.id,
        reference_code=reference,
        customer_phone=normalize_phone(order_in.customer_phone),
        customer_whatsapp=(
            normalize_phone(order_in.customer_whatsapp) if order_in.customer_whatsapp else None
        ),
        expected_amount=product.price_ghs,
        status=OrderStatus.pending,
        expires_at=expires_at,
    )
    db.add(order)
    db.commit()

    return RedirectResponse(url=f"/orders/{reference}/pay", status_code=303)


@router.post("/orders/form")
@limiter.limit(lambda: get_settings().order_rate_limit)
async def create_order_form(
    request: Request,
    db: Session = Depends(get_db),
):
    form = await request.form()
    order_in = OrderCreate(
        product_slug=str(form.get("product_slug", "")),
        customer_phone=str(form.get("customer_phone", "")),
        customer_whatsapp=str(form.get("customer_whatsapp") or "") or None,
    )
    return create_order(request, order_in, db)


@router.get("/orders/{reference}/pay", response_class=HTMLResponse)
def payment_instructions(reference: str, request: Request, db: Session = Depends(get_db)):
    expire_stale_orders(db)
    order = db.query(Order).filter(Order.reference_code == reference.upper()).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "payment_instructions.html",
        {
            "order": order,
            "product": order.product,
            "momo_number": settings.momo_merchant_number,
            "momo_name": settings.momo_merchant_name,
            "expiry_minutes": settings.order_expiry_minutes,
        },
    )


@router.get("/orders/check", response_class=HTMLResponse)
def check_order_form(request: Request):
    return templates.TemplateResponse(request, "check_order.html", {})


@router.post("/orders/check")
async def check_order_lookup(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    phone = normalize_phone(str(form.get("customer_phone", "")))
    reference = str(form.get("reference_code", "")).strip().upper()

    if not phone or not reference:
        return templates.TemplateResponse(
            request,
            "check_order.html",
            {"error": "Please enter both your phone number and reference code."},
            status_code=400,
        )

    order = db.query(Order).filter(Order.reference_code == reference).first()
    if not order:
        return templates.TemplateResponse(
            request,
            "check_order.html",
            {"error": "No order found for that reference code."},
            status_code=404,
        )

    if not phones_match(order.customer_phone, phone):
        return templates.TemplateResponse(
            request,
            "check_order.html",
            {"error": "Phone number does not match this order."},
            status_code=403,
        )

    return RedirectResponse(url=f"/orders/{reference}/pay", status_code=303)


@router.get("/orders/{reference}/status", response_class=HTMLResponse)
def order_status(reference: str, request: Request, db: Session = Depends(get_db)):
    expire_stale_orders(db)
    order = db.query(Order).filter(Order.reference_code == reference.upper()).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "partials/order_status.html",
        {
            "order": order,
            "product": order.product,
            "base_url": settings.base_url.rstrip("/"),
        },
    )
