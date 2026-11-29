"""
PriceAI — دەستپێکی Backend.

ڕاکردن (لە فۆڵدەری سەرەکیی پرۆژەکە):
    uvicorn backend.main:app --reload
پاشان بکەرەوە:  http://127.0.0.1:8000        (وێبسایت)
                 http://127.0.0.1:8000/docs   (بەڵگەنامەی API، Swagger)
"""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine, get_db
from .models import User
from .routers import admin, auth, dashboard, history, phones, predict
from .security import hash_password
from .services import iqd_rate

log = logging.getLogger("priceai")


def ensure_admin():
    """ئەگەر ADMIN_EMAIL و ADMIN_PASSWORD دانرابن، هەژماری Admin دروست دەکات."""
    if not (settings.ADMIN_EMAIL and settings.ADMIN_PASSWORD):
        return
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == settings.ADMIN_EMAIL))
        if user is None:
            db.add(User(name="Admin", email=settings.ADMIN_EMAIL,
                        password_hash=hash_password(settings.ADMIN_PASSWORD), role="admin"))
            db.commit()
            log.info("Admin account created: %s", settings.ADMIN_EMAIL)
        elif user.role != "admin":
            user.role = "admin"
            db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ensure_admin()
    try:
        from .ml.predictor import Predictor
        app.state.predictor = Predictor(data_path=settings.DATA_PATH)
        log.info("Model loaded: %s", app.state.predictor.model_name)
    except FileNotFoundError as e:
        app.state.predictor = None
        log.warning("%s", e)
    if settings.SECRET_KEY_IS_TEMPORARY:
        log.warning("SECRET_KEY is not set; using a temporary key (users are logged out on restart).")
    yield


app = FastAPI(
    title="PriceAI API",
    description="AI-Based Mobile Phone Price Prediction System",
    version="1.0.0",
    lifespan=lifespan,
)

if settings.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, phones.router, predict.router, history.router, dashboard.router, admin.router):
    app.include_router(r)


# وێبگەڕێک کە پێش ئەم وەشانە سایتەکەی کردبێتەوە، فایلی JS ـی کۆنی لە کاشدا هەیە (بەبێ no-cache).
# یەکجار (کوکی pai_cache) پێی دەڵێین کاشەکە پاک بکاتەوە. /api/config لە سەرەتای هەموو پەڕەیەکدا داوا دەکرێت.
FRONTEND_BUILD = "2026-11-30"


@app.middleware("http")
async def clear_stale_browser_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/api/config" and request.cookies.get("pai_cache") != FRONTEND_BUILD:
        response.headers["Clear-Site-Data"] = '"cache"'
        response.set_cookie("pai_cache", FRONTEND_BUILD, max_age=365 * 24 * 3600, samesite="lax", httponly=True)
    return response


class Frontend(StaticFiles):
    """
    فایلەکانی Frontend. JS/CSS/HTML: «no-cache» واتە وێبگەڕ هەموو جارێک دەپرسێت ئایا گۆڕاون
    (ئەگەر نەگۆڕابوون 304 ی بچووک دەگەڕێتەوە). بەبێ ئەمە، دوای نوێکردنەوەی پرۆژەکە وێبگەڕ
    تێکەڵەیەک لە JS ی کۆن و نوێ بەکاردەهێنێت و پەڕەکان تێکدەچن. وێنەکان وەک خۆیان کاش دەکرێن.
    """

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if path.replace("\\", "/").startswith("img/"):  # لە Windows ـدا path بە \ ـە
            response.headers.setdefault("Cache-Control", "public, max-age=604800")
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response


@app.get("/api/config", tags=["System"])
def public_config(db: Session = Depends(get_db)):
    """ڕێکخستنە گشتییەکان بۆ Frontend (پێش چوونەژوورەوە). نرخی دۆلار: Admin لە پەڕەی بەڕێوەبردن دەیگۆڕێت."""
    rate = iqd_rate(db, settings.IQD_PER_USD)
    return {"require_login": settings.REQUIRE_LOGIN, "languages": ["ku", "ar", "en"],
            "iqd_per_usd": rate["iqd_per_usd"], "iqd_updated_at": rate["updated_at"]}


@app.get("/api/health", tags=["System"])
def health():
    p = getattr(app.state, "predictor", None)
    return {"status": "ok", "model_loaded": p is not None, "model": p.model_name if p else None}


# Frontend (دەبێت لە کۆتاییدا بێت، دوای هەموو API ـەکان)
app.mount("/", Frontend(directory=settings.FRONTEND_DIR, html=True), name="frontend")
