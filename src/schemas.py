from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
)

MAX_ID = 2**63 - 1
Identifier = Annotated[int, Field(gt=0, le=MAX_ID)]
State = Literal["pending", "confirmed", "cancelled"]


def valid_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Недопустимый символ")
    return value


def iso_string(value):
    if not isinstance(value, str) or "T" not in value.upper():
        raise ValueError("Ожидается дата со временем")
    return value


Timestamp = Annotated[AwareDatetime, BeforeValidator(iso_string)]
Text = Annotated[str, AfterValidator(valid_text)]


class TokenRequest(BaseModel):
    username: Text = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class CreateResourceRequest(BaseModel):
    name: Text = Field(min_length=1, max_length=120)
    capacity: int = Field(strict=True, ge=1, le=500)
    is_active: bool = Field(default=True, strict=True)


class Resource(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    capacity: int
    is_active: bool
    created_at: datetime


class CreateBookingRequest(BaseModel):
    resource_id: Identifier = Field(strict=True)
    starts_at: Timestamp
    ends_at: Timestamp
    comment: Text | None = Field(default=None, max_length=500)


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    resource_id: int
    user_id: int
    starts_at: datetime
    ends_at: datetime
    status: State
    comment: str | None
    created_at: datetime
    calendar_data_stale: bool


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


class Page[T](BaseModel):
    data: list[T]
    pagination: Pagination


class AvailabilitySlot(BaseModel):
    starts_at: datetime
    ends_at: datetime


class AvailabilityResponse(BaseModel):
    resource_id: int
    date: date
    slots: list[AvailabilitySlot]


EquipmentKind = Literal["projector", "whiteboard", "video"]


class AddEquipmentRequest(BaseModel):
    kind: EquipmentKind


class EquipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    resource_id: int
    kind: EquipmentKind
    created_at: datetime
