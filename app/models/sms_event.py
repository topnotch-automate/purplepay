from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SmsEvent(Base):
    __tablename__ = "sms_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    raw_body: Mapped[str] = mapped_column(Text)
    sender_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    parsed_reference: Mapped[str | None] = mapped_column(String(20), nullable=True)
    parsed_amount: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    parsed_tx_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    parsed_sender_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    matched_order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    match_result: Mapped[str] = mapped_column(String(50))
    received_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
