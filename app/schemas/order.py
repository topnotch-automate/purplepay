from datetime import datetime

from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    product_slug: str
    customer_phone: str = Field(min_length=9, max_length=15)
    customer_whatsapp: str | None = Field(default=None, max_length=15)


class OrderResponse(BaseModel):
    id: int
    reference_code: str
    customer_phone: str
    customer_whatsapp: str | None
    expected_amount: float
    status: str
    verification_attempts: int
    expires_at: datetime
    paid_at: datetime | None
    download_token: str | None
    product_title: str

    model_config = {"from_attributes": True}
