from pathlib import Path

from sqlalchemy.orm import Session

from app.models.product import Product, ProductType

SAMPLE_PRODUCTS = [
    {
        "slug": "faith-mini-book",
        "title": "Faith & Focus Mini-Book",
        "description": (
            "A concise guide to building daily faith habits and staying focused "
            "on your purpose. Perfect for morning devotion and reflection."
        ),
        "price_ghs": 25.00,
        "product_type": ProductType.ebook,
        "file_path": "storage/products/faith-mini-book.pdf",
        "cover_image": None,
    },
    {
        "slug": "purpose-audio-course",
        "title": "Living Your Purpose Audio Course",
        "description": (
            "A 5-part audio course on discovering and walking in your God-given "
            "purpose. Listen anywhere, anytime."
        ),
        "price_ghs": 50.00,
        "product_type": ProductType.audiobook,
        "file_path": "storage/products/purpose-audio-course.mp3",
        "cover_image": None,
    },
]


def seed_products(db: Session) -> None:
    Path("storage/products").mkdir(parents=True, exist_ok=True)

    for sample in SAMPLE_PRODUCTS:
        file_path = Path(sample["file_path"])
        if not file_path.exists():
            file_path.write_text(
                f"Placeholder for {sample['title']}. Replace with your actual digital file.",
                encoding="utf-8",
            )

        existing = db.query(Product).filter(Product.slug == sample["slug"]).first()
        if existing:
            continue

        db.add(Product(**sample))

    db.commit()
