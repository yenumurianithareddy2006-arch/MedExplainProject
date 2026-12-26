from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.routers import (
    auth_router,
    chat_router,
    compare_router,
    dashboard_router,
    medicines_router,
    reports_router,
)
from app.services.gemini_service import gemini_service
from app.services.rag_service import rag_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("medexplain")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Auto-seeding ChromaDB trusted medical knowledge base...")
    rag_service.initialize()
    logger.info("Checked env file at: %s (exists=%s)", settings.ENV_PATH, settings.ENV_PATH.exists())
    if settings.groq_configured:
        logger.info(
            "GROQ_API_KEY detected (%s) — live Groq mode enabled (text=%s, vision=%s).",
            settings.groq_key_masked,
            settings.GROQ_TEXT_MODEL,
            settings.GROQ_VISION_MODEL,
        )
    else:
        logger.warning(
            "GROQ_API_KEY not detected in %s — running in educational fallback/mock mode.",
            settings.ENV_PATH,
        )
    yield
    logger.info("MedExplain backend shutting down.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_SUBTITLE,
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(dashboard_router.router)
app.include_router(reports_router.router)
app.include_router(chat_router.router)
app.include_router(compare_router.router)
app.include_router(medicines_router.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "ai": gemini_service.get_status(),
        "rag": rag_service.status(),
    }
