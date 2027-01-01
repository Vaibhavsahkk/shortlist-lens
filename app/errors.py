"""Typed, recruiter-readable errors shared by ingestion and the engine."""

from __future__ import annotations


class AppError(Exception):
    """An expected failure with a safe message that may be shown to a recruiter."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 422,
        field: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field = field


def error_envelope(code: str, message: str, field: str | None = None) -> dict:
    return {"error": {"code": code, "message": message, "field": field}}
