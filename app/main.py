"""FastAPI transport layer for Shortlist Lens."""
from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import (
    APP_NAME,
    APP_VERSION,
    MAX_JD_CHARS,
    MAX_RESUME_BYTES,
    SCHEMA_VERSION,
    STATIC_DIR,
)
from app.engine.pipeline import analyze
from app.errors import AppError, error_envelope
from app.ingest import extract_resume

logger = logging.getLogger("shortlist_lens")

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)

if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _error_response(exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(exc.code, exc.message, exc.field),
    )


SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


@app.exception_handler(AppError)
async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    return _error_response(exc)


@app.exception_handler(RequestValidationError)
async def handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
    field = None
    for item in exc.errors():
        location = item.get("loc", ())
        for name in ("resume", "jd"):
            if name in location:
                field = name
                break
        if field:
            break
    message = "Please choose a resume file and paste a job description."
    if field == "resume":
        message = "Please choose a resume file in PDF or plain-text (.txt) format."
    elif field == "jd":
        message = "Please paste a job description."
    return JSONResponse(status_code=422, content=error_envelope("invalid_request", message, field))


@app.exception_handler(StarletteHTTPException)
async def handle_http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
        code, message = "not_found", "We couldn't find that page or endpoint."
    elif exc.status_code == 405:
        code, message = "method_not_allowed", "That method isn't supported for this endpoint."
    else:
        code, message = "http_error", "That request could not be completed."
    return JSONResponse(status_code=exc.status_code, content=error_envelope(code, message))


@app.exception_handler(Exception)
async def handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
    # Log only the exception class: never filenames, resume/JD text, or payloads.
    logger.error("Unexpected server error type=%s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content=error_envelope(
            "internal_error",
            "Something went wrong while analysing this pair. Please try again; no resume content was stored.",
        ),
        headers=SECURITY_HEADERS,
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", include_in_schema=False)
async def index():
    path = STATIC_DIR / "index.html"
    if not path.is_file():
        return JSONResponse(status_code=503, content=error_envelope("ui_unavailable", "The interface is not installed."))
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "version": APP_VERSION, "schema_version": SCHEMA_VERSION}


@app.post("/api/analyze")
async def analyze_endpoint(resume: UploadFile = File(...), jd: str = Form(...)):
    try:
        data = await resume.read(MAX_RESUME_BYTES + 1)
        resume_text, resume_format = extract_resume(data, resume.filename)
        jd_trimmed = jd.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not jd_trimmed:
            raise AppError(
                "empty_jd",
                "Paste a job description so we have something to compare against.",
                status_code=422,
                field="jd",
            )
        if len(jd_trimmed) > MAX_JD_CHARS:
            raise AppError(
                "jd_too_long",
                f"This job description is longer than {MAX_JD_CHARS:,} characters. Shorten it and try again.",
                status_code=413,
                field="jd",
            )
        return analyze(resume_text, jd_trimmed, resume_format)
    except AppError as exc:
        return _error_response(exc)
    finally:
        await resume.close()
