from pydantic import BaseModel

from app.models.product import ProductType


class ProductResponse(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    price_ghs: float
    product_type: ProductType
    cover_image: str | None

    model_config = {"from_attributes": True}
