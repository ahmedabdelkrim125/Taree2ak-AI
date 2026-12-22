from typing import Any, List, Optional


class AppException(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[List[Any]] = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        super().__init__(message)


class BadRequestError(AppException):
    def __init__(self, message: str = "Invalid business request", code: str = "BAD_REQUEST", details: Optional[List[Any]] = None):
        super().__init__(400, code, message, details)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Authentication required", code: str = "UNAUTHORIZED"):
        super().__init__(401, code, message)


class ForbiddenError(AppException):
    def __init__(self, message: str = "Insufficient permissions", code: str = "FORBIDDEN"):
        super().__init__(403, code, message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND"):
        super().__init__(404, code, message)


class ConflictError(AppException):
    def __init__(self, message: str = "Conflict or invalid state transition", code: str = "CONFLICT"):
        super().__init__(409, code, message)


class PayloadTooLargeError(AppException):
    def __init__(self, message: str = "Uploaded file is too large", code: str = "FILE_TOO_LARGE"):
        super().__init__(413, code, message)


class UnsupportedMediaTypeError(AppException):
    def __init__(self, message: str = "Unsupported media type", code: str = "UNSUPPORTED_MEDIA_TYPE"):
        super().__init__(415, code, message)


class UnprocessableError(AppException):
    def __init__(self, message: str = "Invalid input data", code: str = "VALIDATION_ERROR", details: Optional[List[Any]] = None):
        super().__init__(422, code, message, details)


class RateLimitError(AppException):
    def __init__(self, message: str = "Rate limit exceeded", code: str = "RATE_LIMIT_EXCEEDED"):
        super().__init__(429, code, message)


class ServiceUnavailableError(AppException):
    def __init__(self, message: str = "External AI dependency unavailable", code: str = "SERVICE_UNAVAILABLE"):
        super().__init__(503, code, message)
