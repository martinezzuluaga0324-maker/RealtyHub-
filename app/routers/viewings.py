from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import crud, models
from ..database import get_db
from ..schemas.viewing import ViewingCreate, ViewingOut, ViewingReschedule, ViewingStatusUpdate

router = APIRouter(prefix="/viewings", tags=["viewings"])


@router.post("", response_model=ViewingOut, status_code=status.HTTP_201_CREATED)
def create_viewing(payload: ViewingCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_viewing(db, payload)
    except crud.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=list[ViewingOut])
def list_viewings(
    lead_id: Optional[str] = None,
    property_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    status_filter: Optional[models.ViewingStatus] = None,
    db: Session = Depends(get_db),
):
    return crud.list_viewings(
        db, lead_id=lead_id, property_id=property_id, agent_id=agent_id, status=status_filter
    )


@router.get("/{viewing_id}", response_model=ViewingOut)
def get_viewing(viewing_id: str, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    return viewing


@router.put("/{viewing_id}", response_model=ViewingOut)
def reschedule_viewing(viewing_id: str, payload: ViewingReschedule, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    try:
        return crud.reschedule_viewing(db, viewing, payload)
    except crud.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{viewing_id}/status", response_model=ViewingOut)
def update_status(viewing_id: str, payload: ViewingStatusUpdate, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    try:
        return crud.update_status(db, viewing, payload.status)
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/{viewing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_viewing(viewing_id: str, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    try:
        crud.delete_viewing(db, viewing)
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
