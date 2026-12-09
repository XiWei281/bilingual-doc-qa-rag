import hmac
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import conversations, documents, health
from app.config import get_settings
from app.errors import AppError, not_found
from app.services.ingestion import resume_unfinished


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # A malformed id in the path is just "not found" for the user.
    if any(err["loc"][0] == "path" for err in exc.errors()):
        return await app_error_handler(request, not_found())
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "VALIDATION_ERROR", "message": "Dữ liệu gửi lên không hợp lệ"}},
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Documents interrupted by a restart would stay `processing` forever otherwise.
    threading.Thread(target=resume_unfinished, daemon=True).start()
    yield


def create_app() -> FastAPI:
    settings = get_settings()  # fails fast if GEMINI_API_KEY is missing
    app = FastAPI(title="Bilingual Doc Q&A RAG", lifespan=lifespan)

    @app.middleware("http")
    async def require_access_key(request: Request, call_next):
        key = get_settings().access_key
        open_path = request.method == "OPTIONS" or request.url.path == "/api/health"
        given = request.headers.get("x-access-key", "")
        if key and not open_path and not hmac.compare_digest(given.encode(), key.encode()):
            return await app_error_handler(
                request, AppError(401, "UNAUTHORIZED", "Mã truy cập không đúng")
            )
        return await call_next(request)

    # Added after the access check so CORS wraps it and 401s still carry CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.include_router(health.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(conversations.router, prefix="/api")
    return app


app = create_app()
