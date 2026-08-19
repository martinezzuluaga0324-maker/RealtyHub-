from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models import ViewingStatus


def _is_past(v: datetime) -> bool:
    """Trata las fechas sin zona horaria como UTC para comparar de forma consistente."""
    now = datetime.now(timezone.utc)
    reference = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    return reference <= now


def _to_naive_utc(v: datetime) -> datetime:
    """SQLite no conserva tzinfo: todo se normaliza a UTC naive antes de persistir/comparar."""
    if v.tzinfo:
        return v.astimezone(timezone.utc).replace(tzinfo=None)
    return v


class ViewingCreate(BaseModel):
    lead_id: str = Field(..., min_length=1)
    property_id: str = Field(..., min_length=1)
    agent_id: str = Field(..., min_length=1)
    scheduled_at: datetime
    duration_minutes: int = Field(default=60, gt=0, le=480)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def must_be_future(cls, v: datetime) -> datetime:
        if _is_past(v):
            raise ValueError("scheduled_at debe ser una fecha futura")
        return _to_naive_utc(v)


class ViewingReschedule(BaseModel):
    property_id: Optional[str] = Field(default=None, min_length=1)
    agent_id: Optional[str] = Field(default=None, min_length=1)
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(default=None, gt=0, le=480)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def must_be_future(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is None:
            return v
        if _is_past(v):
            raise ValueError("scheduled_at debe ser una fecha futura")
        return _to_naive_utc(v)


class ViewingStatusUpdate(BaseModel):
    status: ViewingStatus


class ViewingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lead_id: str
    property_id: str
    agent_id: str
    scheduled_at: datetime
    duration_minutes: int
    status: ViewingStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
