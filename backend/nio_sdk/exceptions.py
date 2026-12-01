"""Standardized exceptions for nio_sdk."""

from typing import Optional


class NioSDKError(Exception):
    """Base error for all nio_sdk failures."""

    def __init__(self, code: str, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class NioAuthError(NioSDKError):
    """Raised when Bearer token is missing, expired, or rejected."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__("token_expired", message, status_code=status_code)


class NioSignError(NioSDKError):
    """Raised when request signature verification fails."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__("sign_expired", message, status_code=status_code)


class NioParseError(NioSDKError):
    """Raised when an API returns HTTP 200 but expected fields are missing."""

    def __init__(self, message: str) -> None:
        super().__init__("parse_error", message)


class NioNetworkError(NioSDKError):
    """Raised on transport errors or unexpected upstream responses."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__("network_error", message, status_code=status_code)


def classify_http_error(status_code: Optional[int], body_text: str) -> NioSDKError:
    """Classify a NIO HTTP/business error into a typed NioSDKError."""
    lower = (body_text or "").lower()
    if status_code in (401, 403) or "token" in lower or "unauthorized" in lower:
        return NioAuthError(
            "Bearer Token 已过期或被拒绝，请重新抓包或在设置页上传最新 .har 文件更新 Token。",
            status_code=status_code,
        )
    if "sign" in lower or "signature" in lower or "invalid_sign" in lower:
        return NioSignError(
            "请求签名 sign 校验失败（可能因蔚来 App 升级），请重新抓包并原样粘贴完整 URL。",
            status_code=status_code,
        )
    return NioNetworkError(
        f"请求蔚来接口失败 (HTTP {status_code or 'N/A'})：{body_text[:180]}",
        status_code=status_code,
    )
