from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.phone import normalize_phone
from app.schemas.common import RefOut


class WorkerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str
    pin: None = None  # Reject caller-supplied PINs; credentials are server-generated.
    department_id: int | None = None
    zone_id: int

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone(v)

class WorkerUpdate(BaseModel):
    is_active: bool | None = None
    department_id: int | None = Field(default=None, gt=0)
    zone_id: int | None = Field(default=None, gt=0)


class WorkerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    phone: str
    department: RefOut
    zone: RefOut
    is_active: bool
    active_tasks: int = 0

    @field_validator("id", mode="before")
    @classmethod
    def convert_id_to_str(cls, v: Any) -> str:
        return str(v)


class WorkerCreated(WorkerOut):
    generated_pin: str | None = None
