from fastapi import APIRouter, Response

from src.dependencies import Actor, Database, Limit, Offset
from src.schemas import (
    AddEquipmentRequest,
    EquipmentKind,
    EquipmentResponse,
    Identifier,
    Page,
    Resource,
)
from src.services import equipment

router = APIRouter()


@router.get("/equipment/{kind}/resources", response_model=Page[Resource])
async def matching_rooms(
    db: Database,
    user: Actor,
    kind: EquipmentKind,
    is_active: bool | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return await equipment.matching_rooms(db, kind, is_active, limit, offset)


@router.get("/resources/{resource_id}/equipment", response_model=list[EquipmentResponse])
async def list_items(db: Database, user: Actor, resource_id: Identifier):
    return await equipment.list_items(db, resource_id)


@router.post(
    "/resources/{resource_id}/equipment", status_code=201, response_model=EquipmentResponse
)
async def add(
    db: Database,
    user: Actor,
    resource_id: Identifier,
    data: AddEquipmentRequest,
    response: Response,
):
    item = await equipment.add(db, user, resource_id, data.kind)
    response.headers["Location"] = f"/api/v1/resources/{resource_id}/equipment/{item.kind}"
    return item


@router.delete("/resources/{resource_id}/equipment/{kind}", status_code=204)
async def remove(db: Database, user: Actor, resource_id: Identifier, kind: EquipmentKind):
    await equipment.remove(db, user, resource_id, kind)


@router.get("/resources/{resource_id}/equipment/{kind}", response_model=EquipmentResponse)
async def get_item(db: Database, user: Actor, resource_id: Identifier, kind: EquipmentKind):
    return await equipment.get_item(db, resource_id, kind)
