"""Endpoint nghiệp vụ công khai của Delivery (qua Gateway), chỉ dành cho admin."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.clients.order import OrderClient, get_order_client
from app.database import get_db
from app.deps import CurrentUser, require_role
from app.domain import ShipmentStatus
from app.schemas import Page, PageParams, ShipmentOut, UpdateStatusRequest, UpdateStatusResponse
from app.services import shipments

router = APIRouter(tags=["shipments"])


@router.get("/shipments", response_model=Page[ShipmentOut])
def list_shipments(
    status: ShipmentStatus | None = Query(default=None),
    params: PageParams = Depends(),
    _: CurrentUser = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Danh sách shipment (mới nhất trước), lọc theo ?status=."""
    rows, total = shipments.list_shipments(db, params, status)
    return Page(items=rows, total=total, page=params.page, page_size=params.page_size)


@router.patch("/shipments/{shipment_id}/status", response_model=UpdateStatusResponse)
def update_shipment_status(
    shipment_id: int,
    body: UpdateStatusRequest,
    _: CurrentUser = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    order: OrderClient = Depends(get_order_client),
) -> UpdateStatusResponse:
    """Admin cập nhật trạng thái theo đúng thứ tự CREATED, PICKING_UP, DELIVERING, DELIVERED.

    `order_sync` = FAILED nghĩa là đã lưu nhưng chưa báo được cho Order: gửi lại đúng trạng thái hiện tại để báo lại.
    """
    shipment, sync = shipments.update_status(
        db, shipment_id, ShipmentStatus(body.status), body.note, order
    )
    return UpdateStatusResponse(id=shipment.id, status=shipment.status, order_sync=sync)
