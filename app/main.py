from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import viewings

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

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

# El panel en /ui llama a la API en el mismo origen; el CORS abierto es solo
# por si alguien abre frontend/index.html directamente (origen "null").
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(viewings.router)

if FRONTEND_DIR.exists():
    app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse(url="/ui/")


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
