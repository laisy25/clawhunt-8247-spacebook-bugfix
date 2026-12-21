"""HTTP 接口定义（/api/*）。"""
from __future__ import annotations

from fastapi import APIRouter, Query, Response

from app import services
from app.schemas import BookingCreate, BookingUpdate

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/spaces")
def list_spaces() -> dict:
    return {"items": services.list_spaces()}


@router.get("/bookings")
def list_bookings(
    date: str | None = Query(default=None),
    status: str | None = Query(default=None),
    space_id: int | None = Query(default=None),
    page: int = Query(default=1),
    page_size: int = Query(default=10),
) -> dict:
    return services.list_bookings(
        date=date, status=status, space_id=space_id, page=page, page_size=page_size
    )


@router.post("/bookings", status_code=201)
def create_booking(payload: BookingCreate) -> dict:
    return services.create_booking(payload)


@router.get("/bookings/{booking_id}")
def get_booking(booking_id: int) -> dict:
    return services.get_booking(booking_id)


@router.patch("/bookings/{booking_id}")
def update_booking(booking_id: int, payload: BookingUpdate) -> dict:
    return services.update_booking(booking_id, payload)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: int) -> dict:
    return services.cancel_booking(booking_id)


@router.get("/reports/monthly")
def monthly_report(month: str = Query(...)) -> dict:
    return services.monthly_report(month)


@router.get("/export/bookings.csv")
def export_bookings(
    date: str | None = Query(default=None),
    status: str | None = Query(default=None),
    space_id: int | None = Query(default=None),
) -> Response:
    text = services.export_bookings_csv(date=date, status=status, space_id=space_id)
    return Response(
        content=text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="bookings.csv"'},
    )
