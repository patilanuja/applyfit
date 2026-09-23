from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    # Only on validation errors: what is wrong with each field.
    details: list[FieldError] | None = None


class ErrorResponse(BaseModel):
    """The body of every error response: {"error": {"code": ..., "message": ...}}."""

    error: ErrorBody
