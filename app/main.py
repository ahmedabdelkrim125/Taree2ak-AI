import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Deque, Dict
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import BASE_DIR, get_settings
from app.core.database import SessionLocal, init_db
from app.core.exceptions import AppException
from app.core.logging import configure_logging, request_id_ctx
from app.services.seed_service import seed_database

logger = logging.getLogger(__name__)
STATIC_DIR = BASE_DIR / "static"

# Simple in-memory sliding-window rate limiter (use Redis in multi-replica production)
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _check_rate_limit(key: str, limit: int, window_seconds: float = 60.0) -> bool:
    now = time.monotonic()
    bucket = _rate_buckets[key]
    while bucket and (now - bucket[0]) > window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    settings = get_settings()
    init_db()
    Path(settings.media_storage_dir).mkdir(parents=True, exist_ok=True)
    if settings.seed_demo_data:
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    logger.info("%s v%s started (%s)", settings.app_name, settings.app_version, settings.environment)
    yield
    logger.info("%s shutting down", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} — Smart Road Safety API",
        version=settings.app_version,
        description=(
            "RFC-001 implementation of **Taree2ak AI**: an Egyptian Arabic conversational "
            "road-hazard reporting and tracking assistant. **Independent prototype (MVP)** — "
            "does not submit reports to government authorities or dispatch emergency services."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_and_rate_limit(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex[:12]}"
        token = request_id_ctx.set(req_id)

        if settings.rate_limit_enabled and settings.environment != "test":
            path = request.url.path
            client_ip = request.client.host if request.client else "unknown"
            limit = None
            bucket_name = None
            if path.startswith(f"{settings.api_v1_prefix}/auth/"):
                limit = settings.rate_limit_auth_per_minute
                bucket_name = "auth"
            elif path.startswith(f"{settings.api_v1_prefix}/chat/"):
                limit = settings.rate_limit_chat_per_minute
                bucket_name = "chat"
            elif path == f"{settings.api_v1_prefix}/media/upload":
                limit = settings.rate_limit_upload_per_minute
                bucket_name = "upload"

            if limit and bucket_name and not _check_rate_limit(f"{client_ip}:{bucket_name}", limit):
                request_id_ctx.reset(token)
                return JSONResponse(
                    status_code=429,
                    headers={"X-Request-ID": req_id},
                    content={
                        "success": False,
                        "error": {
                            "code": "RATE_LIMIT_EXCEEDED",
                            "message": "Too many requests. Please slow down and try again shortly.",
                            "details": [],
                        },
                    },
                )

        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            logger.info("%s %s completed in %sms", request.method, request.url.path, duration_ms)
            request_id_ctx.reset(token)

        response.headers["X-Request-ID"] = req_id
        return response

    @app.exception_handler(AppException)
    async def app_exception_handler(_request: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        details = [
            {
                "loc": [str(x) for x in err.get("loc", [])],
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "The request contains invalid fields",
                    "details": details,
                },
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                    "details": [],
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected server error occurred",
                    "details": [],
                },
            },
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/health", tags=["System"])
    def health():
        return {
            "success": True,
            "data": {
                "status": "ok",
                "app": settings.app_name,
                "version": settings.app_version,
                "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
                "ai_mode": "external_llm_api" if (settings.llm_api_key and settings.llm_api_base_url) else "local_arabic_en_adapter",
                "prototype_notice": "Independent MVP prototype; not connected to government authorities.",
            },
        }

    if STATIC_DIR.exists():
        from fastapi.responses import Response

        @app.get("/favicon.ico", include_in_schema=False)
        def favicon():
            return Response(status_code=204)

        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index():
            return FileResponse(str(STATIC_DIR / "index.html"))

    return app


app = create_app()
