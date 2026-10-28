"""Uniform error responses.

Business rules raise plain ``DomainError`` subclasses; the DRF exception handler
below renders every error - domain errors as well as DRF's own authentication,
permission and validation errors - in one envelope:

    {"code": "SLOT_ALREADY_BOOKED", "detail": "This slot was just booked ..."}
    {"code": "VALIDATION_ERROR", "detail": "Validation failed.", "errors": {"start_at": ["..."]}}
"""
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """A broken business rule. Plain exception: the service layer never depends on DRF."""

    code = "DOMAIN_ERROR"
    http_status = 400
    default_message = "The request could not be processed."

    def __init__(self, message=None, *, code=None, **extra):
        super().__init__(message or self.default_message)
        self.message = message or self.default_message
        if code:
            self.code = code
        self.extra = extra


class Forbidden(DomainError):
    code = "FORBIDDEN"
    http_status = 403
    default_message = "You are not allowed to perform this action."


class NotFound(DomainError):
    code = "NOT_FOUND"
    http_status = 404
    default_message = "Resource not found."


class Conflict(DomainError):
    code = "CONFLICT"
    http_status = 409
    default_message = "The request conflicts with the current state of the resource."


class Unprocessable(DomainError):
    code = "UNPROCESSABLE"
    http_status = 422
    default_message = "The request could not be processed."


DRF_CODE_OVERRIDES = {
    "not_authenticated": "NOT_AUTHENTICATED",
    "authentication_failed": "AUTHENTICATION_FAILED",
    "token_not_valid": "INVALID_TOKEN",
    "invalid_token": "INVALID_TOKEN",
    "permission_denied": "PERMISSION_DENIED",
    "not_found": "NOT_FOUND",
    "method_not_allowed": "METHOD_NOT_ALLOWED",
    "throttled": "RATE_LIMITED",
}


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response({"code": exc.code, "detail": exc.message, **exc.extra}, status=exc.http_status)

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # not an API error: let Django log it and return a 500

    data = response.data
    if isinstance(data, dict) and "detail" in data:
        drf_code = getattr(data["detail"], "code", "error")
        payload = {"code": DRF_CODE_OVERRIDES.get(drf_code, str(drf_code).upper()), "detail": str(data["detail"])}
    else:  # serializer validation errors
        payload = {"code": "VALIDATION_ERROR", "detail": "Validation failed.", "errors": data}
    response.data = payload
    return response
