from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import crud, models
from ..database import get_db
from ..schemas.viewing import ViewingCreate, ViewingOut, ViewingReschedule, ViewingStatusUpdate

router = APIRouter(prefix="/viewings", tags=["viewings"])

# El servicio normaliza los errores de validación de payload a 400 (ver
# validation_exception_handler en app/main.py), en vez del 422 que FastAPI
# documenta por defecto. Este dict sobreescribe esa entrada en el schema
# OpenAPI para que /docs refleje el comportamiento real.
_VALIDATION_400 = {
    status.HTTP_400_BAD_REQUEST: {
        "description": "Payload inválido (campo faltante, tipo incorrecto o regla de negocio violada)"
    },
    # FastAPI agrega 422 por defecto a todo endpoint con parámetros; en este
    # servicio nunca se devuelve porque validation_exception_handler lo
    # normaliza a 400. Se sobreescribe solo para que /docs no sea engañoso.
    status.HTTP_422_UNPROCESSABLE_CONTENT: {
        "description": "No se usa: los errores de validación se responden como 400 (ver arriba)"
    },
}
_NOT_FOUND_404 = {status.HTTP_404_NOT_FOUND: {"description": "Visita no encontrada"}}
_CONFLICT_409 = {status.HTTP_409_CONFLICT: {"description": "Conflicto de agenda o transición de estado inválida"}}
_NO_VALIDATION_422 = {
    status.HTTP_422_UNPROCESSABLE_CONTENT: {
        "description": "No se usa: los errores de validación se responden como 400"
    }
}


@router.post(
    "",
    response_model=ViewingOut,
    status_code=status.HTTP_201_CREATED,
    responses={**_VALIDATION_400, **_CONFLICT_409},
)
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


@router.get("/{viewing_id}", response_model=ViewingOut, responses={**_NOT_FOUND_404, **_NO_VALIDATION_422})
def get_viewing(viewing_id: str, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    return viewing


@router.put(
    "/{viewing_id}",
    response_model=ViewingOut,
    responses={**_VALIDATION_400, **_NOT_FOUND_404, **_CONFLICT_409},
)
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


@router.patch(
    "/{viewing_id}/status",
    response_model=ViewingOut,
    responses={**_VALIDATION_400, **_NOT_FOUND_404, **_CONFLICT_409},
)
def update_status(viewing_id: str, payload: ViewingStatusUpdate, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    try:
        return crud.update_status(db, viewing, payload.status)
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete(
    "/{viewing_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**_NOT_FOUND_404, **_CONFLICT_409, **_NO_VALIDATION_422},
)
def delete_viewing(viewing_id: str, db: Session = Depends(get_db)):
    viewing = crud.get_viewing(db, viewing_id)
    if viewing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita no encontrada")
    try:
        crud.delete_viewing(db, viewing)
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
