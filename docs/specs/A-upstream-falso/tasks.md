# Tasks: Upstream falso para pruebas

| Campo   | Valor |
|---------|-------|
| Feature | Upstream falso para pruebas |
| Plan    | plan.md |
| Estado  | Aprobadas · Aprobadas |

## Grupo 1 · Tests de la feature

- [x] T-01: Tests de la lógica pura del servidor falso (`falso_servidor.py`)
  - Fichero: `tests/test_falso_servidor.py`
  - Cubre: AC-01, AC-02, AC-03, RF-02, RF-03, RF-07, AC-07, RF-07 (cached_tokens=0 sin clave), EC-06, EC-02, EC-03, RF-08 (estructura)
  - Terminada cuando: los tests existen y fallan por el motivo correcto

- [x] T-02: Tests de streaming (sin y con `include_usage`)
  - Fichero: `tests/test_falso_streaming.py`
  - Cubre: AC-04, RF-04, AC-05, RF-05, AC-06, EC-06 (streaming)
  - Terminada cuando: los tests existen y fallan por el motivo correcto

- [x] T-03: Tests de las rutas HTTP (`falso_app.py`) con `httpx.ASGITransport`
  - Fichero: `tests/test_falso_app.py`
  - Cubre: RF-01, RF-02, RF-03, RF-04, RF-06, RF-09, RF-10, AC-08, AC-09, AC-10, EC-01, EC-02, EC-03, EC-05, RF-08 (tiempo real)
  - Terminada cuando: los tests existen y fallan por el motivo correcto

- [x] T-04: Tests de la CLI (`cli.py`)
  - Fichero: `tests/test_cli.py`
  - Cubre: EC-04, RF-11 (modo proceso, puerto por defecto 8790)
  - Terminada cuando: los tests existen y fallan por el motivo correcto

- [x] T-05: Tests determinismo y reloj
  - Fichero: `tests/test_falso_reloj.py`
  - Cubre: RNF-02, AC-10, RF-12
  - Terminada cuando: los tests existen y fallan por el motivo correcto

## Grupo 2 · Lógica pura: estimación de tokens y `FalsoServidor` (D-05 a D-08)

- [ ] T-06: Funciones puras de estimación de tokens (`estimar_prompt_tokens`, `estimar_completion_tokens`)
  - Ficheros: `src/sift/falso_servidor.py`
  - Depende de: T-01
  - Terminada cuando: las dos funciones calculan correctamente y T-01 pasa

- [ ] T-07: Clase `FalsoServidor` con validación de guion, estado y `handle_chat_completion` (texto, herramienta, error, cached_tokens, retraso_ms, contador tool_calls)
  - Ficheros: `src/sift/falso_servidor.py`
  - Depende de: T-06
  - Terminada cuando: `handle_chat_completion` devuelve respuestas correctas en todos los tipos de paso y T-01, T-02 pasan

> Punto de control: revisar los cambios, ejecutar los tests de T-01 y T-02, hacer commit.

## Grupo 3 · Aplicación FastAPI y streaming SSE (D-02 a D-03)

- [ ] T-08: Rutas `POST /v1/chat/completions` y `GET /v1/models` en la app FastAPI
  - Ficheros: `src/sift/falso_app.py`
  - Depende de: T-07
  - Terminada cuando: las dos rutas devuelven respuestas correctas y T-03 pasa

- [ ] T-09: Streaming SSE (fragmentos, tool_calls, `include_usage`, `data: [DONE]`)
  - Ficheros: `src/sift/falso_app.py`
  - Depende de: T-08
  - Terminada cuando: el streaming pasa todos los casos y T-02 pasa

- [ ] T-10: Ruta `GET /_falso/peticiones` y registro de todas las peticiones (incluidas errores)
  - Ficheros: `src/sift/falso_app.py`
  - Depende de: T-08
  - Terminada cuando: el registro devuelve todas las peticiones en orden y T-03 pasa

> Punto de control: revisar los cambios, ejecutar los tests de T-03, hacer commit.

## Grupo 4 · CLI (`sift falso`) e integración final (D-01, D-08)

- [ ] T-11: Subcomando `falso` con `--guion` y `--puerto` en `cli.py`
  - Ficheros: `src/sift/cli.py`
  - Depende de: T-07
  - Terminada cuando: `argparse` parsea correctamente y T-04 pasa

- [ ] T-12: Validación del guion JSON (EC-04: invalid JSON, no pasos, tipo desconocido, campos faltantes → exit(2) + stderr)
  - Ficheros: `src/sift/cli.py`
  - Depende de: T-11
  - Terminada cuando: los errores de guion se manejan y T-04 pasa

- [ ] T-13: `servir()` con `uvicorn.run(host="127.0.0.1", port=puerto)` y flujo completo CLI → FastAPI → FalsoServidor
  - Ficheros: `src/sift/cli.py`, `src/sift/falso_app.py`
  - Depende de: T-09, T-12
  - Terminada cuando: `sift falso --guion datos.json` arranca y sirve correctamente

> Punto de control: revisar los cambios, ejecutar todos los tests (T-01 a T-05), hacer commit.
