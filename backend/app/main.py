import logging
import mimetypes
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import ROOT, get_settings
from app.routers import admin, auth, bookings, catalog, qa

logger = logging.getLogger("vibranium")
DIST = ROOT / "frontend" / "dist"

FIELD_MESSAGES = {
    "missing": "Міндетті өріс",
    "string_too_long": "Мәтін тым ұзын",
    "string_pattern_mismatch": "Формат дұрыс емес",
    "int_parsing": "Бүтін сан енгізіңіз",
    "int_type": "Бүтін сан енгізіңіз",
    "literal_error": "Рұқсат етілмеген мән",
    "extra_forbidden": "Белгісіз өріс",
    "timezone_aware": "Уақыт белдеуін көрсетіңіз",
    "greater_than": "Мән рұқсат етілген аралықтан тыс",
    "greater_than_equal": "Мән рұқсат етілген аралықтан тыс",
    "less_than_equal": "Мән рұқсат етілген аралықтан тыс",
}


class SecurityHeaders:
    CSP = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "same-origin"
                if scope["path"] != "/api/docs":  # Swagger UI сыртқы CDN қолданады
                    headers["Content-Security-Policy"] = self.CSP
            await send(message)

        await self.app(scope, receive, send_with_headers if scope["type"] == "http" else send)


def _field_error(error: Any) -> dict[str, str]:
    kind = error["type"]
    context = error.get("ctx", {})
    field = ".".join(str(part) for part in error["loc"][1:]) or "body"
    if kind == "value_error":
        message = "Email дұрыс емес" if field == "email" else str(context.get("error"))
    elif kind == "string_too_short":
        message = f"Кемінде {context['min_length']} таңба енгізіңіз"
    else:
        message = FIELD_MESSAGES.get(kind, "Мән дұрыс емес")
    return {"field": field, "message": message}


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VIBRANIUM GAME HUB API",
        version="1.0.0",
        description="Компьютерлік клубты басқару және орындарды онлайн брондау",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(SecurityHeaders)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Енгізілген мәндер (мысалы, құпиясөз) жауапқа да, логқа да түспейді.
        errors = exc.errors()
        if any(e["type"] == "json_invalid" for e in errors):
            return JSONResponse({"detail": "JSON форматы бұзылған"}, status.HTTP_400_BAD_REQUEST)
        fields = [_field_error(e) for e in errors]
        return JSONResponse({"detail": fields[0]["message"], "errors": fields}, 422)

    @app.exception_handler(Exception)
    async def on_unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Күтпеген қате: %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse({"detail": "Сервердің ішкі қатесі"}, 500)

    @app.get("/api/health", tags=["Жүйе"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for module in (auth, catalog, bookings, admin, qa):
        app.include_router(module.router)

    if (DIST / "index.html").exists():
        # Кей Windows тізілімінде .js файлы text/plain деп жазылған, браузер оны іске қоспайды.
        mimetypes.add_type("text/javascript", ".js")
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Табылмады")
            return FileResponse(DIST / ("favicon.svg" if path == "favicon.svg" else "index.html"))

    return app


app = create_app()
