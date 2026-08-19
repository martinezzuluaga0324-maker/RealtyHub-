from datetime import timedelta
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from . import models
from .schemas.viewing import ViewingCreate, ViewingReschedule


class ConflictError(Exception):
    """Se lanza cuando una visita se solapa con otra o una transición de estado no es válida."""


class InvalidTransitionError(Exception):
    """Se lanza cuando se intenta una transición de estado o edición no permitida."""


VALID_TRANSITIONS: dict[models.ViewingStatus, set[models.ViewingStatus]] = {
    models.ViewingStatus.SCHEDULED: {
        models.ViewingStatus.COMPLETED,
        models.ViewingStatus.CANCELLED,
        models.ViewingStatus.NO_SHOW,
    },
    models.ViewingStatus.COMPLETED: set(),
    models.ViewingStatus.CANCELLED: set(),
    models.ViewingStatus.NO_SHOW: set(),
}


def _find_overlap(
    db: Session,
    *,
    agent_id: str,
    property_id: str,
    start,
    end,
    exclude_id: Optional[str] = None,
) -> Optional[models.Viewing]:
    """Evita visitas simultáneas: mismo agente ocupado o misma propiedad ya visitada en ese rango."""
    query = db.query(models.Viewing).filter(
        models.Viewing.status == models.ViewingStatus.SCHEDULED,
        or_(models.Viewing.agent_id == agent_id, models.Viewing.property_id == property_id),
    )
    if exclude_id:
        query = query.filter(models.Viewing.id != exclude_id)

    for existing in query.all():
        existing_start = existing.scheduled_at
        existing_end = existing_start + timedelta(minutes=existing.duration_minutes)
        if start < existing_end and existing_start < end:
            return existing
    return None


def create_viewing(db: Session, data: ViewingCreate) -> models.Viewing:
    start = data.scheduled_at
    end = start + timedelta(minutes=data.duration_minutes)

    conflict = _find_overlap(db, agent_id=data.agent_id, property_id=data.property_id, start=start, end=end)
    if conflict is not None:
        raise ConflictError(
            f"El agente o la propiedad ya tienen una visita programada que se solapa (conflicto con visita {conflict.id})"
        )

    viewing = models.Viewing(
        lead_id=data.lead_id,
        property_id=data.property_id,
        agent_id=data.agent_id,
        scheduled_at=data.scheduled_at,
        duration_minutes=data.duration_minutes,
        notes=data.notes,
    )
    db.add(viewing)
    db.commit()
    db.refresh(viewing)
    return viewing


def get_viewing(db: Session, viewing_id: str) -> Optional[models.Viewing]:
    return db.get(models.Viewing, viewing_id)


def list_viewings(
    db: Session,
    *,
    lead_id: Optional[str] = None,
    property_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    status: Optional[models.ViewingStatus] = None,
) -> list[models.Viewing]:
    query = db.query(models.Viewing)
    if lead_id:
        query = query.filter(models.Viewing.lead_id == lead_id)
    if property_id:
        query = query.filter(models.Viewing.property_id == property_id)
    if agent_id:
        query = query.filter(models.Viewing.agent_id == agent_id)
    if status:
        query = query.filter(models.Viewing.status == status)
    return query.order_by(models.Viewing.scheduled_at).all()


def reschedule_viewing(db: Session, viewing: models.Viewing, data: ViewingReschedule) -> models.Viewing:
    if viewing.status != models.ViewingStatus.SCHEDULED:
        raise InvalidTransitionError("Solo se pueden reprogramar visitas en estado 'scheduled'")

    new_agent = data.agent_id or viewing.agent_id
    new_property = data.property_id or viewing.property_id
    new_start = data.scheduled_at or viewing.scheduled_at
    new_duration = data.duration_minutes or viewing.duration_minutes
    new_end = new_start + timedelta(minutes=new_duration)

    conflict = _find_overlap(
        db,
        agent_id=new_agent,
        property_id=new_property,
        start=new_start,
        end=new_end,
        exclude_id=viewing.id,
    )
    if conflict is not None:
        raise ConflictError(
            f"El agente o la propiedad ya tienen una visita programada que se solapa (conflicto con visita {conflict.id})"
        )

    viewing.agent_id = new_agent
    viewing.property_id = new_property
    viewing.scheduled_at = new_start
    viewing.duration_minutes = new_duration
    if data.notes is not None:
        viewing.notes = data.notes

    db.commit()
    db.refresh(viewing)
    return viewing


def update_status(db: Session, viewing: models.Viewing, new_status: models.ViewingStatus) -> models.Viewing:
    allowed = VALID_TRANSITIONS.get(viewing.status, set())
    if new_status not in allowed:
        raise InvalidTransitionError(f"No se puede cambiar de '{viewing.status.value}' a '{new_status.value}'")
    viewing.status = new_status
    db.commit()
    db.refresh(viewing)
    return viewing


def delete_viewing(db: Session, viewing: models.Viewing) -> None:
    if viewing.status == models.ViewingStatus.COMPLETED:
        raise InvalidTransitionError("No se puede eliminar una visita ya completada")
    db.delete(viewing)
    db.commit()
