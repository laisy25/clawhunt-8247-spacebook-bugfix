"""请求体模型：时间与业务校验在 services 层完成，以便返回统一错误结构。"""
from __future__ import annotations

from pydantic import BaseModel


class BookingCreate(BaseModel):
    space_id: int
    customer_name: str
    start_at: str
    end_at: str


class BookingUpdate(BaseModel):
    customer_name: str | None = None
    start_at: str | None = None
    end_at: str | None = None
