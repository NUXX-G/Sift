# Plan: Upstream falso para pruebas

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Upstream falso para pruebas |
| Spec    | spec.md, versión 1.0 |
| Estado  | Aprobado · En revisión · Aprobado |

## Visión general

Se construye un servidor que se comporta como un endpoint de chat compatible con la API de OpenAI, alimentado por un guion JSON. La implementación consta de tres ficheros:

1. **`src/sift/falso_app.py`** — Aplicación FastAPI con las rutas `POST /v1/chat/completions`, `GET /_falso/peticiones` y `GET /v1/models`.
2. **`src/sift/falso_servidor.py`** — Lógica pura que lee el guion, avanza pasos, estima tokens y construye las respuestas. No hace I/O ni peticiones de red.
3. **`src/sift/cli.py`** — Módulo CLI que usa `argparse` para leer `--guion` y `--puerto`, levanta el servidor con `uvicorn`, y maneja la línea de comandos `sift falso`.

## Comprobación de la constitución

- [ ] **Tecnología (solo librería estándar + fastapi/uvicorn/httpx/pytest):** la app usa FastAPI + uvicorn, la CLI usa argparse (D-01).
- [ ] **Arquitectura tres capas:** las rutas (`falso_app.py`) solo llaman a la lógica pura (`falso_servidor.py`); la infraestructura es `uvicorn.run()` (D-02).
- [ ] **Transparencia:** el formato de las respuestas es idéntico al de la API de OpenAI (D-03).
- [ ] **Fallo seguro:** si el guion se agota, se devuelve un error estructurado, no una excepción sin capturar (D-04).
- [ ] **Determinismo:** con el mismo guion, mismas peticiones y reloj fijado, las respuestas son idénticas (D-05).
- [ ] **No romper la conversación:** el servidor falso no modifica mensajes ni contenido (D-06).
- [ ] **Tiempo y datos externos:** el reloj lo inyecta quien lo usa; la lógica no llama a `time()` directamente (D-07).
- [ ] **Errores:** los errores propios usan el formato OpenAI con `error.code`, `error.message`, `error.type` (D-08).
- [ ] **Seguridad:** el servidor solo escucha en `127.0.0.1`; no se escribe ningún token (D-09).

## Ficheros

| Fichero | Nuevo o modificado | Responsabilidad |
|---------|--------------------|-----------------|
| `src/sift/__init__.py` | Existente, sin cambios | Versión del paquete (D-01) |
| `src/sift/cli.py` | Nuevo | CLI: `sift falso --guion ... [--puerto ...]` |
| `src/sift/falso_app.py` | Nuevo | Aplicación FastAPI: tres rutas HTTP |
| `src/sift/falso_servidor.py` | Nuevo | Lógica pura: guion, pasos, estimación, respuestas |

## Decisiones técnicas

- D-01: Usar FastAPI como framework HTTP y `argparse` para la CLI (spec RF-11, constitución Tecnología). La CLI del proyecto (`pyproject.toml`) ya apunta a `sift.cli:main`, así que `cli.py` es el lugar natural. No se necesita un segundo entry point: la subcomando `falso` se define dentro de `main()`.
  - Descartado: crear un segundo entry point `sift-falso` en `pyproject.toml`. El principio de la constitución prohíbe añadir dependencias o modificar `pyproject.toml` sin acordarlo; además la CLI ya tiene un punto de entrada.
- D-02: Separar la lógica del guion (`falso_servidor.py`) de las rutas HTTP (`falso_app.py`) para cumplir la arquitectura de tres capas de la constitución. La lógica es pura: recibe datos y devuelve datos. El servidor HTTP es infraestructura.
  - Descartado: meter todo en un solo fichero de FastAPI. Violaría la separación de capas.
- D-03: El formato de respuesta sigue exactamente el de la API de OpenAI: `chat.completion` para no-streaming y `chat.completion.chunk` para streaming (spec RF-02, RF-04). Esto permite que cualquier cliente OpenAI use el falso sin adaptador.
  - Descartado: devolver un formato propio. Rompería la transparencia.
- D-04: El estado del guion (índice del siguiente paso y petición acumulada) vive dentro de un objeto `FalsoServidor` que se pasa a las rutas. No es un global mutable: se construye al iniciar la app y se inyecta.
  - Descartado: variable global. Imposible de fijar para tests.
- D-05: El reloj se inyecta como parámetro opcional (`ahora: int | None`) en la lógica pura. Si es `None`, se usa `time.time()`. Los tests pasan un valor fijo (D-07, constitución Tiempo y datos externos).
  - Descartado: que la lógica llame a `time()` directamente. Imposible de fijar para tests (AC-10).
- D-06: `cached_tokens` se pasa a través de `usage.prompt_tokens_details` como dict (spec RF-07). Aparece siempre que el paso tenga la clave `cached_tokens`, incluso si su valor es 0. Si el paso no tiene la clave, el campo no aparece.
  - Descartado: no incluirlo cuando el valor es 0. La spec dice "cuando el paso tenga cached_tokens", sin distinguir el valor.
- D-07: Los `tool_calls` usan `id="call_N"` donde N se numera secuencialmente a lo largo de todo el guion (spec RF-03). Esto requiere que el contador de llamadas a herramienta sea parte del estado del servidor, no del paso individual.
  - Descartado: reiniciar `call_N` por paso. La spec dice "se numera desde 1 a lo largo de todo el guion".
- D-08: `retraso_ms` se aplica con `asyncio.sleep(retraso_ms / 1000)` antes de construir la respuesta (spec RF-08). Esto retrasa el primer byte de la respuesta. Si no está, `retraso_ms = 0` y no hay espera.
  - Descartado: retrasar cada chunk del streaming por separado. La spec dice "antes de mandar el primer byte", no por byte.

## Firmas

```
class FalsoServidor:
    """Motor del servidor falso. Lógica pura + estado."""

    def __init__(
        guion: dict,
        reloj: Callable[[], int] | None = None,
    ) -> None:
        """Carga y valida el guion, inicializa el estado.

        Parámetros:
            guion: dict ya parseado desde JSON, con al menos "pasos".
            reloj: callable que devuelve segundos Unix como int.
                   None = reloj del sistema.

        Errores:
            ValueError: guion inválido (sin pasos, paso con tipo desconocido,
                        campos obligatorios faltantes, etc.).
        """

    def handle_chat_completion(
        self,
        cuerpo: dict,
        streaming: bool,
        incluir_usage: bool,
    ) -> dict | list[dict]:
        """Procesa una petición POST /v1/chat/completions.

        Parámetros:
            cuerpo: el JSON de la petición (dict).
            streaming: si la petición pide streaming.
            incluir_usage: si stream_options.include_usage es true.

        Devuelve:
            dict: respuesta no-streaming (chat.completion).
            list[dict]: eventos de streaming (chunks + DONE),
                        como lista para facilitar las pruebas.

        Errores:
            ValueError: guion agotado (EC-01), petición inválida
                        (EC-02, EC-03).
        """

    def listar_peticiones(self) -> list[dict]:
        """Devuelve las peticiones guardadas.

        Devuelve:
            list[dict]: lista de {"cabeceras": {...}, "cuerpo": {...}}.
        """

    def listar_modelos(self, modelo: str) -> dict:
        """Devuelve la respuesta a GET /v1/models.

        Parámetros:
            modelo: nombre del modelo del guion.

        Devuelve:
            dict: {"object": "list", "data": [{"id": ..., "object": "model"}]}.
        """
```

```
def crear_app(
    guion: dict,
    reloj: Callable[[], int] | None = None,
) -> FastAPI:
    """Crea la aplicación FastAPI para el upstream falso.

    Parámetros:
        guion: dict ya parseado desde el fichero de guion.
        reloj: callable que devuelve segundos Unix. None = sistema.

    Devuelve:
        FastAPI: la aplicación montada con las tres rutas.
    """
```

```
def estimar_prompt_tokens(messages: list[dict]) -> int:
    """Calcula prompt_tokens según la spec (RF-02, RF-03).

    Parámetros:
        messages: lista de mensajes de la petición.

    Devuelve:
        int: número de caracteres del JSON serializado / 4, redondeado arriba.
    """

def estimar_completion_tokens(paso: dict) -> int:
    """Calcula completion_tokens según la spec (RF-02, RF-03).

    Parámetros:
        paso: el paso actual del guion.

    Devuelve:
        int: caracteres del contenido / 4 (texto) o concatenación
             de argumentos serializados / 4 (herramienta), redondeado arriba.
    """
```

```
def main() -> None:
    """Entry-point de la CLI: `sift falso [--guion] [--puerto]`.

    Errores:
        sys.exit(2): guion inválido (EC-04, escrito en stderr).
    """
```

```
def servir(
    guion_path: str,
    puerto: int = 8790,
) -> None:
    """Leva el servidor falso con uvicorn.

    Parámetros:
        guion_path: ruta al fichero JSON del guion.
        puerto: puerto (default 8790).

    Errores:
        sys.exit(2): guion no válido (EC-04).
    """
```

## Estrategia de pruebas

| Spec | Cómo se comprueba | Dónde |
|------|-------------------|-------|
| RF-01 | Hacer dos peticiones y verificar que se responden en orden | Tests |
| RF-02 | Verificar estructura completa de respuesta no-streaming (id, object, created, model, choices, usage) | Tests |
| RF-03 | Verificar tool_calls (id call_N, type, function.name, function.arguments, finish_reason) | Tests |
| RF-04 | Verificar streaming: chunk con role, fragmentos de tamaño <= tamano_fragmento, finish_reason, [DONE] | Tests |
| RF-05 | Verificar include_usage: evento con choices=[] y usage antes de [DONE] | Tests |
| RF-06 | Enviar paso de error (503) y verificar código, cuerpo y que el siguiente paso se usa | Tests |
| RF-07 | Paso con cached_tokens=0 → aparece usage.prompt_tokens_details.cached_tokens=0 | Tests |
| RF-07 | Paso sin clave cached_tokens → no aparece prompt_tokens_details | Tests |
| RF-08 | Verificar retraso_ms (test de tiempo) | Tests |
| RF-09 | Verificar GET /_falso/peticiones devuelve todas en orden, incluidas errores | Tests |
| RF-10 | Verificar GET /v1/models | Tests |
| RF-11 | Arrancar como ASGI en memoria (httpx.ASGITransport) y como proceso con uvicorn | Tests + CLI |
| RF-12 | Fijar reloj y verificar created en respuesta | Tests |
| RNF-01 | Verificar que no hay imports de requests/httpx en falso_servidor.py | Revisión |
| RNF-02 | Mismas entradas → mismas respuestas byte a byte (reloj fijado) | Tests |
| AC-01 a AC-10 | Casos concretos de la spec | Tests |
| EC-01 | Guion agotado → 500 + guion_agotado | Tests |
| EC-02 | JSON inválido → 400 + peticion_invalida (sin consumir paso) | Tests |
| EC-03 | JSON sin messages → 400 + peticion_invalida (sin consumir paso) | Tests |
| EC-04 | Guion inválido → exit(2) + stderr, ValueError en `__init__` | Tests |
| EC-05 | Petición de error guardada en /_falso/peticiones | Tests |
| EC-06 | Contenido vacío → role + final sin fragmentos | Tests |

## Riesgos y dudas

- El proyecto parte de cero: no hay código existente que reutilizar (solo `__init__.py` y `pyproject.toml`). `cli.py` se creará de nuevo y el `pyproject.toml` ya apunta a `sift.cli:main`, así que el entry point estará disponible desde el primer commit.
- El reloj inyectado (`Callable[[], int]`) necesita ser compatible con `time.time` para el caso real y con valores fijos para tests. La función `ahora()` que devuelve segundos Unix como int es suficiente.
