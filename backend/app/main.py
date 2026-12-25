"""ASGI entrypoint cho Uvicorn."""

from copy import deepcopy
from contextlib import asynccontextmanager
import logging
from threading import Lock

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute

from app.api.health import router as health_router
from app.api.jobs import router as jobs_router
from app.api.reindex import router as reindex_router
from app.core.config import Settings
from app.core.errors import install_error_handlers
from app.core.rate_limit import SearchRateLimiter, build_search_rate_limiter
from app.core.request_logging import RequestLoggedFastAPI
from app.api.mock import router as mock_router
from app.api.mock import list_router as mock_list_router
from app.api.mock import text_router as mock_text_router
from app.api.mock import image_router as mock_image_router
from app.api.image_search import router as image_search_router
from app.api.feedback import router as feedback_router
from app.api.assets import router as assets_router
from app.api.text_search import router as text_search_router
from app.services.mock_api import MockStore
from app.services.text_search import TextSearchService


def create_app(settings: Settings | None = None, *, text_search_service: TextSearchService | None = None,
               image_search_service=None, reindex_operation=None,
               rate_limiter: SearchRateLimiter | None = None) -> FastAPI:
    if settings is None:
        settings = Settings()
    if settings.c5_search_enabled and (text_search_service is not None or image_search_service is not None):
        raise ValueError("C5 builds one shared runtime; per-route service injection is not supported.")

    @asynccontextmanager
    async def lifespan(application):
        try:
            if settings.c5_search_enabled:
                from starlette.concurrency import run_in_threadpool
                from app.services.c5_search_runtime import build_c5_search_service
                shared = await run_in_threadpool(build_c5_search_service, settings)
                application.state.text_search_service = shared
                application.state.image_search_service = shared
            elif settings.text_search_source == "service" and application.state.text_search_service is None:
                from starlette.concurrency import run_in_threadpool
                from app.services.text_search_runtime import build_text_search_service
                application.state.text_search_service = await run_in_threadpool(build_text_search_service, settings)
            if not settings.c5_search_enabled and settings.image_search_source == "service" and application.state.image_search_service is None:
                from starlette.concurrency import run_in_threadpool
                from app.services.image_search_runtime import build_image_search_service
                application.state.image_search_service = await run_in_threadpool(build_image_search_service, settings)
            search_ready = (
                settings.text_search_source == "service" and application.state.text_search_service is not None
                or settings.image_search_source == "service" and application.state.image_search_service is not None
            )
            if search_ready and application.state.db_engine is None:
                from starlette.concurrency import run_in_threadpool
                from app.db.session import create_db_engine
                try:
                    # Initialize the dialect/driver before the first search.
                    # Engine construction does not open a database connection.
                    application.state.db_engine = await run_in_threadpool(create_db_engine, settings)
                except Exception as exc:
                    # Preserve liveness and the existing per-request DB error path.
                    logging.getLogger(__name__).error("Search database bootstrap unavailable: %s", type(exc).__name__)
            yield
        finally:
            if application.state.reindex_manager is not None:
                from starlette.concurrency import run_in_threadpool
                await run_in_threadpool(application.state.reindex_manager.close)
            try:
                # Service instance is reused for this app's lifetime. Future adapter
                # may expose close() to release its Qdrant client on shutdown.
                try:
                    close = getattr(application.state.text_search_service, "close", None)
                    if callable(close):
                        close()
                finally:
                    close = getattr(application.state.image_search_service, "close", None)
                    if callable(close):
                        close()
            finally:
                if application.state.db_engine is not None:
                    application.state.db_engine.dispose()

    application = RequestLoggedFastAPI(
        title=settings.name, debug=settings.debug,
        description=("Danh sách/chi tiết asset đọc PostgreSQL. Search được chọn theo cấu hình text/image; chế độ service dùng CLIP/Qdrant và lưu event PostgreSQL. Dependency chưa sẵn sàng trả 503. Feedback chọn PostgreSQL hoặc mock theo cấu hình."
                     if settings.text_search_source == "service" or settings.image_search_source == "service"
                     or settings.feedback_source == "database" else
                     "Danh sách và chi tiết asset đọc PostgreSQL. Search/feedback hiện là mock phục vụ phát triển; chưa semantic search."),
        lifespan=lifespan,
    )
    if settings.text_search_source == "service" and settings.text_search_mode == "rrf":
        application.description = "Text search CLIP+E5/RRF opt-in; provenance hai nguồn và event PostgreSQL durable. Image search giữ contract CLIP cosine; không fallback khi nguồn lỗi."
    application.state.settings = settings
    application.state.db_engine = None
    application.state.db_engine_lock = Lock()
    application.state.text_search_service = text_search_service
    application.state.image_search_service = image_search_service
    application.state.reindex_manager = None
    application.state.reindex_operation = reindex_operation
    application.state.rate_limiter = rate_limiter if rate_limiter is not None else build_search_rate_limiter(settings)
    install_error_handlers(application)
    application.include_router(health_router)
    application.include_router(jobs_router)
    application.include_router(reindex_router)
    mocks_enabled = settings.mock_api_enabled and settings.env != "production"
    list_router = mock_list_router if (
        mocks_enabled and settings.asset_list_source == "fixture"
        and settings.text_search_source != "service" and settings.image_search_source != "service"
        and settings.feedback_source != "database"
    ) else assets_router
    application.include_router(list_router)
    from app.api.rrf_text_search import router as rrf_text_router
    live_text_router = rrf_text_router if settings.text_search_mode == "rrf" else text_search_router
    selected_text_router = live_text_router if settings.text_search_source == "service" else (
        mock_text_router if mocks_enabled else None
    )
    if selected_text_router is not None:
        application.include_router(selected_text_router)
    selected_image_router = image_search_router if settings.image_search_source == "service" else (
        mock_image_router if mocks_enabled else None
    )
    if selected_image_router is not None:
        application.include_router(selected_image_router)
    selected_feedback_router = feedback_router if settings.feedback_source == "database" else (
        mock_router if mocks_enabled else None
    )
    if selected_feedback_router is not None:
        application.include_router(selected_feedback_router)
    if mocks_enabled:
        application.state.mock_store = MockStore()
    def openapi_contract():
        if application.openapi_schema is None:
            schema = get_openapi(
                title=application.title, version=application.version,
                description=application.description, routes=application.routes,
            )
            for path, operations in schema["paths"].items():
                if path.startswith("/api/v1/"):
                    for operation in operations.values():
                        operation.get("responses", {}).pop("422", None)
            for name in ("HTTPValidationError", "ValidationError"):
                schema.get("components", {}).get("schemas", {}).pop(name, None)
            # FastAPI excludes None while encoding OpenAPI metadata. Preserve
            # explicit nulls in examples: frontend requires nullable keys present.
            for route in [*reindex_router.routes, *jobs_router.routes, *list_router.routes, *(selected_text_router.routes if selected_text_router else []),
                          *(selected_image_router.routes if selected_image_router else []),
                          *(selected_feedback_router.routes if selected_feedback_router else [])]:
                if not isinstance(route, APIRoute):
                    continue
                for method in route.methods:
                    operation = schema["paths"].get(route.path, {}).get(method.lower())
                    if operation is None:
                        continue
                    for status, metadata in route.responses.items():
                        example = metadata.get("content", {}).get("application/json", {}).get("example")
                        if example is not None:
                            operation["responses"][str(status)]["content"]["application/json"]["example"] = deepcopy(example)
            application.openapi_schema = schema
        return application.openapi_schema

    application.openapi = openapi_contract
    return application


app = create_app()
