# Evidencia de funcionamiento — Viewing Service

Servicio levantado localmente con:

```
python -m uvicorn app.main:app --port 8000
```

A continuación, una petición exitosa (y sus validaciones) por cada endpoint, ejecutadas contra el servicio en ejecución.

## 1. `GET /health`

```
$ curl -s http://127.0.0.1:8000/health
{"status":"ok","service":"viewing-service"}
```

## 2. `POST /viewings` — crear visita (201)

```
$ curl -s -X POST http://127.0.0.1:8000/viewings -H "Content-Type: application/json" \
  -d '{"lead_id":"lead-100","property_id":"prop-200","agent_id":"agent-300","scheduled_at":"2026-08-20T21:52:49.222282+00:00","duration_minutes":45,"notes":"Cliente interesado en dos dormitorios"}'

STATUS: 201
{"id":"462fd539-f008-4957-a6a3-a8b5c3b1a557","lead_id":"lead-100","property_id":"prop-200","agent_id":"agent-300",
 "scheduled_at":"2026-08-20T21:52:49.222282","duration_minutes":45,"status":"scheduled",
 "notes":"Cliente interesado en dos dormitorios",
 "created_at":"2026-08-19T21:52:49.355460","updated_at":"2026-08-19T21:52:49.355468"}
```

### Validaciones (400)

```
$ curl -s -X POST http://127.0.0.1:8000/viewings -d '{"lead_id":"lead-1"}'
STATUS: 400
{"detail":[{"type":"missing","loc":["body","property_id"],...},
           {"type":"missing","loc":["body","agent_id"],...},
           {"type":"missing","loc":["body","scheduled_at"],...}]}

$ curl -s -X POST http://127.0.0.1:8000/viewings \
  -d '{"lead_id":"lead-1","property_id":"p1","agent_id":"a1","scheduled_at":"2020-01-01T10:00:00Z"}'
STATUS: 400
{"detail":[{"type":"value_error","loc":["body","scheduled_at"],
            "msg":"Value error, scheduled_at debe ser una fecha futura", ...}]}
```

### Conflicto de agenda (409)

```
$ curl -s -X POST http://127.0.0.1:8000/viewings \
  -d '{"lead_id":"lead-999","property_id":"prop-200","agent_id":"agent-300","scheduled_at":"2026-08-20T...","duration_minutes":30}'
STATUS: 409
{"detail":"El agente o la propiedad ya tienen una visita programada que se solapa (conflicto con visita 462fd539-...)"}
```

## 3. `GET /viewings` — listar (200)

```
$ curl -s http://127.0.0.1:8000/viewings
STATUS: 200
[{"id":"462fd539-f008-4957-a6a3-a8b5c3b1a557", ... "status":"scheduled", ...}]
```

## 4. `GET /viewings/{id}` (200 / 404)

```
$ curl -s http://127.0.0.1:8000/viewings/462fd539-f008-4957-a6a3-a8b5c3b1a557
STATUS: 200
{...}

$ curl -s http://127.0.0.1:8000/viewings/no-existe
STATUS: 404
{"detail":"Visita no encontrada"}
```

## 5. `PUT /viewings/{id}` — reprogramar (200)

```
$ curl -s -X PUT http://127.0.0.1:8000/viewings/462fd539-... -d '{"scheduled_at":"2026-08-21T21:54:04.271910+00:00"}'
STATUS: 200
{"id":"462fd539-...","scheduled_at":"2026-08-21T21:54:04.271910", "status":"scheduled", ...}
```

## 6. `PATCH /viewings/{id}/status` — cambiar estado (200 / 409)

```
$ curl -s -X PATCH http://127.0.0.1:8000/viewings/462fd539-.../status -d '{"status":"completed"}'
STATUS: 200
{"...","status":"completed", ...}

$ curl -s -X PATCH http://127.0.0.1:8000/viewings/462fd539-.../status -d '{"status":"scheduled"}'
STATUS: 409
{"detail":"No se puede cambiar de 'completed' a 'scheduled'"}
```

## 7. `DELETE /viewings/{id}` (204 / 409)

```
$ curl -s -X DELETE http://127.0.0.1:8000/viewings/462fd539-...   # visita ya completada
STATUS: 409
{"detail":"No se puede eliminar una visita ya completada"}

$ curl -s -X DELETE http://127.0.0.1:8000/viewings/cbd5a320-...   # visita en estado 'scheduled'
STATUS: 204

$ curl -s http://127.0.0.1:8000/viewings/cbd5a320-...
STATUS: 404
{"detail":"Visita no encontrada"}
```

## Suite automatizada

```
$ python -m pytest tests/ -v
tests/test_viewings.py::test_health PASSED
tests/test_viewings.py::test_create_viewing_success PASSED
tests/test_viewings.py::test_create_viewing_missing_field_returns_400 PASSED
tests/test_viewings.py::test_create_viewing_past_date_returns_400 PASSED
tests/test_viewings.py::test_double_booking_same_agent_returns_409 PASSED
tests/test_viewings.py::test_get_viewing_not_found_returns_404 PASSED
tests/test_viewings.py::test_update_status_and_invalid_transition PASSED
tests/test_viewings.py::test_delete_viewing PASSED
======================== 8 passed in 2.58s ========================
```
