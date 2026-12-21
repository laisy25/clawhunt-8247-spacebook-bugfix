"""业务错误类型：统一由 main.py 渲染为 {"detail": {"code": ..., "message": ...}}。"""
from __future__ import annotations


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
