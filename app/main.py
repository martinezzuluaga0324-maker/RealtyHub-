from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .database import Base, engine
from .routers import viewings

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Viewing Service - RealtyHub",
    description=(
        "Microservicio de Visitas de RealtyHub: programa visitas a propiedades, "
        "sincroniza la disponibilidad del agente y del inmueble para evitar visitas "
        "simultáneas, y gestiona el ciclo de vida de cada visita."
    ),
    version="1.0.0",
)

app.include_router(viewings.router)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": jsonable_encoder(exc.errors())},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Error interno del servidor"},
    )


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": "viewing-service"}
