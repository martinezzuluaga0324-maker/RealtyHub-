# microservicio-visitas — Viewing Service (RealtyHub)

Microservicio independiente de **programación de visitas** para RealtyHub, la plataforma de gestión inmobiliaria y CRM de propiedades. Forma parte de la arquitectura de microservicios del proyecto de fin de semestre; este repositorio contiene únicamente el **Viewing Service**, desarrollado y desplegable de forma completamente autónoma.

## Descripción del servicio

El Viewing Service programa visitas a propiedades, sincronizando la disponibilidad del agente asignado y del inmueble para **evitar visitas simultáneas** en una misma propiedad o con un mismo agente, y gestiona el ciclo de vida completo de cada visita (`scheduled → completed / cancelled / no_show`).

En la arquitectura completa de RealtyHub, este servicio:
- Consume el evento `lead.assigned` publicado por el Lead Service para habilitar la programación de visitas por parte del agente.
- Publica los eventos `viewing.scheduled` y `viewing.completed`, consumidos por el Notification Service (recordatorios/alertas) y el Analytics Service (KPIs de tiempo de cierre y conversión).

Para esta actividad, el servicio se implementó y probó como una aplicación **standalone**, sin depender de que los demás microservicios estén activos.

## Diagrama de arquitectura

![Arquitectura del Viewing Service](docs/architecture.svg)

(Archivo fuente: [`docs/architecture.svg`](docs/architecture.svg))

## Tecnologías utilizadas

| Componente          | Tecnología                                  |
|---------------------|----------------------------------------------|
| Framework backend    | Python 3.13 + FastAPI                        |
| Validación           | Pydantic v2                                  |
| ORM                  | SQLAlchemy 2.0                               |
| Base de datos propia | SQLite (`viewings.db`)                       |
| Servidor ASGI        | Uvicorn                                      |
| Pruebas              | Pytest + FastAPI `TestClient`                |
| Frontend             | HTML + CSS + JavaScript (vanilla), servido por FastAPI vía `StaticFiles` |

## Frontend (panel de visitas)

El repositorio incluye un panel web simple en [`frontend/`](frontend/) para crear, filtrar, reprogramar, cambiar de estado y eliminar visitas sin usar curl/Swagger. FastAPI lo sirve como archivos estáticos en `/ui`, en el mismo origen que la API (sin necesidad de configurar CORS para usarlo).

Con el servidor corriendo (ver sección de instalación abajo), abre:

```
http://127.0.0.1:8000/ui/
```

(o simplemente `http://127.0.0.1:8000/`, que redirige a `/ui/`).

> El stack general propuesto para RealtyHub es NestJS/Prisma/PostgreSQL (ver documento del proyecto). Para esta entrega puntual del microservicio se usó Python/FastAPI, permitido explícitamente por la consigna de la actividad ("el lenguaje y framework son libres"), manteniendo el mismo diseño por capas (API → lógica de negocio → acceso a datos) y el mismo contrato de eventos que tendría la implementación final.

## Modelo de datos

Tabla `viewings`:

| Campo              | Tipo      | Notas                                             |
|--------------------|-----------|----------------------------------------------------|
| `id`               | string    | UUID, clave primaria                               |
| `lead_id`          | string    | obligatorio                                        |
| `property_id`      | string    | obligatorio                                        |
| `agent_id`         | string    | obligatorio                                        |
| `scheduled_at`     | datetime  | obligatorio, debe ser una fecha futura             |
| `duration_minutes` | int       | opcional, por defecto 60 (1–480)                   |
| `status`           | enum      | `scheduled` \| `completed` \| `cancelled` \| `no_show` |
| `notes`            | string    | opcional                                           |
| `created_at`       | datetime  | autogenerado                                       |
| `updated_at`       | datetime  | autogenerado                                       |

## Endpoints

Base URL local: `http://127.0.0.1:8000`

### `POST /viewings`
Crea (programa) una visita. Devuelve **409** si el agente o la propiedad ya tienen una visita `scheduled` que se solapa en el tiempo.

```bash
curl -X POST http://127.0.0.1:8000/viewings \
  -H "Content-Type: application/json" \
  -d '{
    "lead_id": "lead-100",
    "property_id": "prop-200",
    "agent_id": "agent-300",
    "scheduled_at": "2026-09-01T15:00:00Z",
    "duration_minutes": 45,
    "notes": "Cliente interesado en dos dormitorios"
  }'
```

Respuesta `201`:
```json
{
  "id": "462fd539-f008-4957-a6a3-a8b5c3b1a557",
  "lead_id": "lead-100",
  "property_id": "prop-200",
  "agent_id": "agent-300",
  "scheduled_at": "2026-09-01T15:00:00",
  "duration_minutes": 45,
  "status": "scheduled",
  "notes": "Cliente interesado en dos dormitorios",
  "created_at": "2026-08-19T21:52:49.355460",
  "updated_at": "2026-08-19T21:52:49.355468"
}
```

### `GET /viewings`
Lista visitas, con filtros opcionales `?lead_id=`, `?property_id=`, `?agent_id=`, `?status_filter=`.

```bash
curl "http://127.0.0.1:8000/viewings?agent_id=agent-300"
```

### `GET /viewings/{id}`
Obtiene una visita. `404` si no existe.

```bash
curl http://127.0.0.1:8000/viewings/462fd539-f008-4957-a6a3-a8b5c3b1a557
```

### `PUT /viewings/{id}`
Reprograma una visita (`agent_id`, `property_id`, `scheduled_at`, `duration_minutes`, `notes`, todos opcionales). Solo permitido si la visita está `scheduled`; devuelve `409` si hay conflicto de agenda o si la visita ya no está en `scheduled`.

```bash
curl -X PUT http://127.0.0.1:8000/viewings/462fd539-f008-4957-a6a3-a8b5c3b1a557 \
  -H "Content-Type: application/json" \
  -d '{"scheduled_at": "2026-09-02T15:00:00Z"}'
```

### `PATCH /viewings/{id}/status`
Cambia el estado de la visita según transiciones válidas (`scheduled → completed/cancelled/no_show`). Devuelve `409` ante una transición inválida.

```bash
curl -X PATCH http://127.0.0.1:8000/viewings/462fd539-f008-4957-a6a3-a8b5c3b1a557/status \
  -H "Content-Type: application/json" \
  -d '{"status": "completed"}'
```

### `DELETE /viewings/{id}`
Elimina una visita. Devuelve `409` si ya está `completed`, `404` si no existe, `204` si se elimina con éxito.

```bash
curl -X DELETE http://127.0.0.1:8000/viewings/462fd539-f008-4957-a6a3-a8b5c3b1a557
```

### `GET /health`
Endpoint de salud del servicio.

Más ejemplos de petición/respuesta reales (incluyendo los casos `400`/`404`/`409`) en [`docs/evidencia-funcionamiento.md`](docs/evidencia-funcionamiento.md).

## Instalación y ejecución local

Requisitos: Python 3.11+

```bash
# 1. Clonar el repositorio
git clone <url-del-repositorio>
cd microservicio-visitas

# 2. Crear entorno virtual e instalar dependencias
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac
pip install -r requirements.txt

# 3. Levantar el servicio (crea viewings.db automáticamente)
python -m uvicorn app.main:app --reload --port 8000
```

El servicio queda disponible en `http://127.0.0.1:8000`. Documentación interactiva autogenerada en `http://127.0.0.1:8000/docs` (Swagger UI). Panel web en `http://127.0.0.1:8000/ui/`.

### Ejecutar las pruebas

```bash
python -m pytest tests/ -v
```

## Estructura del proyecto

```
microservicio-visitas/
├── app/
│   ├── main.py              # Punto de entrada, manejo global de errores
│   ├── database.py          # Configuración de SQLAlchemy / SQLite
│   ├── models.py            # Modelo ORM Viewing
│   ├── crud.py               # Lógica de negocio (solapes, transiciones de estado)
│   ├── routers/
│   │   └── viewings.py       # Endpoints REST (capa API/controladores)
│   └── schemas/
│       └── viewing.py        # Esquemas Pydantic (validación de entrada/salida)
├── tests/
│   └── test_viewings.py      # Pruebas automatizadas (pytest)
├── frontend/
│   ├── index.html             # Panel web (servido en /ui)
│   ├── styles.css
│   └── app.js
├── docs/
│   ├── architecture.svg      # Diagrama de arquitectura
│   └── evidencia-funcionamiento.md
├── requirements.txt
├── .gitignore
└── README.md
```
