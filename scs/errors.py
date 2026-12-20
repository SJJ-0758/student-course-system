"""统一的业务异常。"""

from __future__ import annotations

from typing import Any


class BusinessError(Exception):
    """可向用户展示的业务错误，code 用于程序判断。"""

    def __init__(self, code: str, message: str, *, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.extra = extra or {}


class EnrollmentError(BusinessError):
    pass


class AuthError(BusinessError):
    pass


class AdminError(BusinessError):
    pass
