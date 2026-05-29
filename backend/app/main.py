import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import auth, documents, query, health
from app.core.config import settings

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Enterprise RAG system — hybrid search, streaming, multi-user.",
        version="1.0.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from app.core.middleware import LoggingMiddleware, RateLimitMiddleware
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(RateLimitMiddleware)

    prefix = "/api"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(query.router, prefix=prefix)
    app.include_router(health.router)

    @app.on_event("startup")
    async def startup():
        from pathlib import Path
        Path(settings.faiss_index_path).mkdir(parents=True, exist_ok=True)
        logging.getLogger(__name__).info(f"🚀 {settings.app_name} started [{settings.app_env}]")

    @app.get("/health", tags=["System"])
    async def health_check():
        return {"status": "ok", "env": settings.app_env, "version": "1.0.0"}

    return app


app = create_app()
