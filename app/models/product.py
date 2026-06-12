import enum

from sqlalchemy import Boolean, Enum, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ProductType(str, enum.Enum):
    ebook = "ebook"
    audiobook = "audiobook"


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    price_ghs: Mapped[float] = mapped_column(Numeric(10, 2))
    product_type: Mapped[ProductType] = mapped_column(Enum(ProductType))
    file_path: Mapped[str] = mapped_column(String(500))
    cover_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    orders: Mapped[list["Order"]] = relationship(back_populates="product")
