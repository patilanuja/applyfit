from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.error import ErrorBody, ErrorResponse, FieldError

# Documented on every API route, so the generated client knows the error type.
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    "default": {"model": ErrorResponse, "description": "Error"}
}


class CodedHTTPException(HTTPException):
    """An HTTP error with its own code, e.g. "rate_limited" for a 429."""

    def __init__(
        self,
        status_code: int,
        code: str,
        detail: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(status_code, detail, headers)
        self.code = code


def _error(
    status_code: int,
    code: str,
    message: str,
    details: list[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(
        body.model_dump(exclude_none=True), status_code=status_code, headers=headers
    )


def http_error_response(
    status_code: int, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    """An error whose code is the status phrase: 404 -> "not_found"."""
    code = HTTPStatus(status_code).phrase.lower().replace(" ", "_")
    return _error(status_code, code, message, headers=headers)


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    if isinstance(exc, CodedHTTPException):
        return _error(exc.status_code, exc.code, str(exc.detail), headers=exc.headers)
    return http_error_response(exc.status_code, str(exc.detail), exc.headers)


def _field_name(err: dict[str, Any]) -> str:
    # loc starts with where the value came from (body, query, path); for malformed
    # JSON the rest is a character position, not a field.
    if err["type"] == "json_invalid":
        return "body"
    return ".".join(str(part) for part in err["loc"][1:]) or err["loc"][0]


def _message(err: dict[str, Any]) -> str:
    # Our own validators' messages, without Pydantic's "Value error, " prefix.
    if err["type"] == "value_error":
        return str(err["ctx"]["error"])
    return str(err["msg"])


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    details = [
        FieldError(field=_field_name(err), message=_message(err))
        for err in exc.errors()
    ]
    return _error(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "validation_error",
        "The request is not valid",
        details,
    )


async def _internal_error(request: Request, exc: Exception) -> JSONResponse:
    # Uvicorn still logs the traceback; the client gets no internals.
    return _error(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "internal_error",
        "Something went wrong on our side",
    )


def add_error_handlers(app: FastAPI) -> None:
    """Give every error response the same shape."""
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _internal_error)
