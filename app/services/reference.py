import secrets
import string

from sqlalchemy.orm import Session

from app.models.order import Order

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_PREFIX = "PP-"


def generate_reference_code(db: Session, max_attempts: int = 10) -> str:
    for _ in range(max_attempts):
        suffix = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
        code = f"{CODE_PREFIX}{suffix}"
        exists = db.query(Order).filter(Order.reference_code == code).first()
        if not exists:
            return code
    raise RuntimeError("Failed to generate unique reference code")
