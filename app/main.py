import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import admin, downloads, orders, products, webhooks
from app.limiter import limiter
from app.database import Base, SessionLocal, engine
from app.seed import seed_products
from app.services.payment_matcher import expire_stale_orders

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def _expire_orders_loop() -> None:
    while True:
        await asyncio.sleep(300)
        db = SessionLocal()
        try:
            count = expire_stale_orders(db)
            if count:
                logger.info("Expired %d stale orders", count)
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    Path("storage/products").mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        seed_products(db)
    finally:
        db.close()

    expiry_task = asyncio.create_task(_expire_orders_loop())
    logger.info("PurplePay started")
    yield
    expiry_task.cancel()


app = FastAPI(title="PurplePay", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(products.router)
app.include_router(orders.router)
app.include_router(webhooks.router)
app.include_router(downloads.router)
app.include_router(admin.router)


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    if request.url.path.startswith("/api") or "application/json" in request.headers.get("accept", ""):
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    from fastapi.templating import Jinja2Templates

    templates = Jinja2Templates(directory="app/templates")
    return templates.TemplateResponse(request, "404.html", status_code=404)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
