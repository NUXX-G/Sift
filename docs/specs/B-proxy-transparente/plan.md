# Plan: Proxy transparente

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Proxy transparente |
| Spec    | spec.md, versión 1.0 |
| Estado  | Aprobado · En revisión · Aprobado |

## Visión general

Se construye un proxy HTTP que se coloca entre un agente (por ejemplo, OpenCode) y el servidor del modelo. El proxy expone las rutas de la API de OpenAI, reenvía peticiones al upstream, aplica la estrategia `ninguna` (que no modifica nada) y devuelve la respuesta tal cual. Se implementan tres capas:

1. **Entrada:** FastAPI con rutas `/v1/chat/completions`, `/v1/models`, `/_sift/salud` y CLI `sift servir`.
2. **Lógica:** pasaje de mensajes por la estrategia (función pura que devuelve la lista sin cambios) y validación de configuración.
3. **Infraestructura:** cliente HTTP (httpx) que llama al upstream, y el bucle de streaming que reenvia eventos SSE.

El punto de entrada de la CLI ya tiene un placeholder (`_cmd_servir` en `cli.py`). El upstream falso (feature A) ya está implementado y se reutilizará en los tests con `httpx.ASGITransport`.

## Comprobación de la constitución

- [ ] **Tecnología:** Se usan solo FastAPI, httpx y uvicorn (ya en `pyproject.toml`). La configuración se lee con `tomllib` (estándar) y la CLI con `argparse` (estándar). (D-03)
- [ ] **Capas:** Entradas (FastAPI + CLI) no contienen lógica de negocio; `estr_pasaje` es una función pura; el cliente HTTP vive en infra. (D-04)
- [ ] **Transparencia (ninguna):** Con `estrategia.nombre = "ninguna"` el cuerpo que llega al upstream es idéntico al que mandó el cliente. (D-05)
- [ ] **No romper la conversación:** La estrategia `ninguna` no elimina ni modifica mensajes. (D-05)
- [ ] **Fallo seguro:** Si el proxy falla al llamar al upstream, se devuelve 502/504 con código estable; el agente no se queda tirado. (D-06)
- [ ] **Errores HTTP:** Los errores propios usan `{"error": {"code": "...", "message": "...", "type": "sift"}}`. (D-06)
- [ ] **Errores CLI:** Se escriben en `stderr` como `error: <codigo>: <mensaje>` y se sale con código 2. (D-06)
- [ ] **Token seguro:** El token solo se lee de la variable de entorno; nunca se escribe en código, registros ni respuestas. (D-01)
- [ ] **Tiempo:** La lógica no lee `time.time()` directamente; el cliente HTTP usa un timeout configurado, no el reloj del sistema. (D-02)
- [ ] **Seguridad (host):** Por defecto se escucha en `127.0.0.1`. (D-03)
- [ ] **Determinismo:** Con los mismos mensajes y configuración, el proxy devuelve lo mismo. (EC-06 con upstream determinista)
- [ ] **Pruebas:** Tests escritos con `httpx.ASGITransport`, sin puertos reales, antes del código. (Constitución)

## Ficheros

| Fichero | Nuevo o modificado | Responsabilidad |
|---------|--------------------|-----------------|
| `src/sift/proxy_app.py` | Nuevo | Aplicación FastAPI con las rutas del proxy. |
| `src/sift/estrategia_ninguna.py` | Nuevo | Estrategia `ninguna`: función pura que devuelve `messages` sin cambios. |
| `src/sift/estrategia.py` | Nuevo | Punto de entrada de estrategias: carga por nombre, pasaje de mensajes, validación. |
| `src/sift/upstream_client.py` | Nuevo | Cliente HTTP que llama al upstream (con timeout, reenvío de cabeceras, streaming). |
| `src/sift/config.py` | Nuevo | Lectura de `sift.toml` con `tomllib`, fusión con CLI, validación. |
| `src/sift/cli.py` | Modificado | Implementación completa de `_cmd_servir` con `argparse`. |
| `src/sift/__main__.py` | Nuevo | Punto de entrada: `python -m sift` carga `cli`. |
| `tests/test_B_proxy_app.py` | Nuevo | Tests HTTP del proxy con `ASGITransport` (sin streaming). |
| `tests/test_B_proxy_streaming.py` | Nuevo | Tests de streaming SSE del proxy. |
| `tests/test_B_proxy_cli.py` | Nuevo | Tests de la CLI `sift servir`. |
| `tests/test_B_config.py` | Nuevo | Tests de lectura y validación de TOML. |
| `tests/test_B_estrategia.py` | Nuevo | Tests del punto de carga de estrategias. |
| `tests/test_B_upstream_client.py` | Nuevo | Tests del cliente HTTP del upstream (mock con `ASGITransport`). |

## Decisiones técnicas

- D-01: Separación de config y token (RF-02, EC-01, RNF-01). El token se lee **solo** de la variable de entorno indicadad en `upstream.variable_token`. La función que lo hace no devuelve el token a memoria viva; lo pasa directamente al cliente HTTP. El nombre de la variable se muestra en el mensaje de error de EC-01 pero el valor nunca.
  - Descartado: leer el token desde el TOML o pasar la variable de entorno por nombre en logs.

- D-02: Cliente HTTP configurable para tests (RNF-04). La app FastAPI recibirá el cliente HTTP como dependencia inyectada (FastAPI `Depends`). En producción se usa `httpx.AsyncClient` con `HTTPTransport(upstream)`. En tests se inyecta `ASGITransport` hacia el servidor falso. La inyección se hace via factory en FastAPI, no como variable global.
  - Descartado: usar una variable global o un módulo con `httpx` directo.

- D-03: TOML con `tomllib` (estándar) + CLI con `argparse` (RF-11). Se crea un módulo `config.py` que lee el TOML con `tomllib` (Python 3.11+), lo fusiona con los argumentos de CLI (que tienen prioridad) y valida. Los valores por defecto se definen en un diccionario constante.
  - Descartado: usar `pydantic` o `toml` de terceros (no hay en `pyproject.toml`).

- D-04: Estrategia como punto de extensión, no como plugin real (RF-10, fuera de alcance). El módulo `estrategia.py` expone `cargar(nombre: str) -> Estrategia` que devuelve una función pura `pasaje(mensajes: list[dict]) -> list[dict]`. Para la feature B solo existe `ninguna`, registrada por nombre. Se añade `estrategia_ninguna.py` con la función pura.
  - Descartado: import dinámico de módulos, sistema de entry-points de Python, o clases.

- D-05: La estrategia `ninguna` es una función pura en su propio fichero (RF-04, RF-08, constitución). Recibe `messages: list[dict]` y devuelve `list[dict]` sin modificar nada. No lee hora, ni ficheros, ni red.
  - Descartado: poner `ninguna` dentro de `estrategia.py` o como método de una clase.

- D-06: El flujo de proxy (RF-01, RF-05, RF-07) es síncrono dentro de la ruta FastAPI pero el cliente HTTP es asíncrono. La ruta llama al upstream con `asyncio` y devuelve la respuesta directamente. FastAPI maneja el async internamente. Para streaming, se usa un `StreamingResponse` con un async generator que itera chunks del cliente.
  - Descartado: usar un servidor WSGI (no soporta streaming).

- D-07: Streaming SSE (RF-06, RF-12, EC-06). Se usa `httpx.AsyncClient` con `stream="text/event-stream"`. El async generator lee línea por línea y la envía al cliente. Si el cliente cierra la conexión, `httpx` lanzará `BrokenPipeError` (o similar), que se captura y se cierra la respuesta. El `CancelledError` de httpx se maneja para cancelar la petición upstream.
  - Descartado: buffer completo y reenviar al final (no sería streaming real).

- D-08: Cabeceras (RF-03). Se reenvían **solo** `Content-Type`, `Accept` (si el cliente la mandó) y `Authorization` (según RF-02). Todas las demás se ignoran. Esto se implementa filtrando la lista de cabeceras de entrada.
  - Descartado: reenviar todas las cabeceras excepto algunas (`Authorization` personalizada, `Host`, `Connection`).

- D-09: Rutas conocidas vs desconocidas (EC-07). FastAPI por defecto devuelve 404 genérico. Se añade un handler de 404 personalizado que devuelve el formato de error de Sift: `{"error": {"code": "ruta_desconocida", "message": "Ruta no soportada por Sift", "type": "sift"}}`.
  - Descartado: listar explícitamente todas las rutas permitidas y dejar que FastAPI haga el 404.

- D-10: `/_sift/salud` no llama al upstream (RF-09). La ruta devuelve directamente el JSON con `estado`, `version`, `estrategia` y `etiqueta`. La versión se lee de `sift.__version__`. No se lee la hora ni se llama a red.

- D-11: `--etiqueta` se pasa por CLI pero no se guarda en config TOML (tabla de spec). Es un string opcional que se almacena en la app y se devuelve en `/ _sift/salud`. Se inicializa a `None` si no se pasa.

- D-12: Error de body JSON inválido (EC-04). Se usa `request.body()` dentro de un `try/except` para detectar JSON inválido antes de validar `messages`. Si falla el parseo, se devuelve 400 inmediatamente.
  - Descartado: dejar que Pydantic haga la validación (no es compatible con cuerpo genérico de OpenAI).

- D-13: Error de `messages` faltante (EC-05). Tras parsear JSON, se verifica que `messages` exista y sea una lista. Si no, se devuelve 400 sin llamar al upstream.
  - Descartado: validar con un modelo Pydantic.

- D-14: `sift.__main__.py` como punto de entrada estándar. Permite `python -m sift servir`. El archivo importa `cli` y llama a `main()`.
  - Descartado: poner `if __name__ == "__main__"` solo en `cli.py`.

- D-15: Reutilización del upstream falso (RNF-04). Los tests inyectan `ASGITransport` hacia el servidor falso (feature A) como transporte del cliente HTTP del proxy. No se usan puertos reales. `falso_app.crear_app()` se llama con el guion adecuado y se pasa como transporte.

## Firmas

```python
# src/sift/config.py

def leer_configuracion(ruta_fichero: str | None = None) -> dict:
    """
    Lee el TOML de ruta_fichero (o 'sift.toml' por defecto),
    lo fusiona con valores por defecto y devuelve un dict validado
    con las claves: proxy.host, proxy.puerto, upstream.url,
    upstream.variable_token, upstream.requiere_token,
    upstream.timeout_s, estrategia.nombre, etiqueta.

    Lanza SystemExit(2) si:
      - El fichero no existe o no es TOML válido → "configuracion_invalida: <motivo>"
      - Falta upstream.url y no se puede superar con CLI (aquí solo TOML) → "configuracion_invalida: Falta upstream.url"
    """

def fusionar_con_cli(config: dict, args: argparse.Namespace) -> dict:
    """
    Sobrescribe config con los valores presentes en args.
    args tiene prioridades: --host, --puerto, --upstream,
    --estrategia, --etiqueta, --config.
    Devuelve config modificada.
    """

def validar_config(config: dict) -> dict:
    """
    Valida que upstream.url esté presente y que el token
    (si requiere_token es True) exista en la variable de entorno.

    Lanza SystemExit(2) si:
      - Falta upstream.url → "configuracion_invalida: Falta upstream.url"
      - requires_token=True y la variable no existe/está vacía → "token_no_configurado: Falta la variable de entorno <NOMBRE> con el token del upstream"
    """


# src/sift/estrategia.py

def cargar(nombre: str) -> Callable[[list[dict]], list[dict]]:
    """
    Dado un nombre de estrategia, devuelve una función pura.
    Solo acepta 'ninguna' (feature B).

    Lanza SystemExit(2) si:
      - El nombre no existe → "estrategia_desconocida: La estrategia <nombre> no existe"
    """

def pasaje_mensajes(estrategia: Callable[[list[dict]], list[dict]],
                    messages: list[dict]) -> list[dict]:
    """
    Aplica la estrategia a la lista de mensajes. Función pura.
    Devuelve la lista resultante (con 'ninguna', idéntica).
    """


# src/sift/estrategia_ninguna.py

def pasaje_ninguna(messages: list[dict]) -> list[dict]:
    """
    Estrategia 'ninguna': devuelve messages sin cambios.
    Función pura.
    """


# src/sift/upstream_client.py

async def enviar_peticion(cliente: httpx.AsyncClient,
                          url: str,
                          cabeceras: dict[str, str],
                          cuerpo: dict,
                          timeout_s: float = 600.0) -> httpx.Response:
    """
    Envía POST a url con las cabeceras y el cuerpo (como dict serializado).
    Devuelve la Response de httpx.

    Lanza httpx.ConnectTimeout si no conecta a tiempo (timeout_s).
    Lanza httpx.ConnectError si no se puede conectar.
    """

async def *stream_upstream(cliente: httpx.AsyncClient,
                           url: str,
                           cabeceras: dict[str, str],
                           cuerpo: dict,
                           timeout_s: float = 600.0):
    """
    Async generator que itera chunks de la respuesta streaming.
    Cada chunk es un bytes o str (SSE).

    Si el cliente cierra la conexión, se genera StopIteration (el generator se cierra).
    Si la conexión se corta a mitad, se lanza y se propaga sin enviar [DONE].
    """


# src/sift/proxy_app.py

def crear_app(estrategia: Callable[[list[dict]], list[dict]],
              etiqueta: str | None = None,
              upstream_url: str = "",
              upstream_timeout_s: float = 600.0,
              token: str | None = None,
              cliente: httpx.AsyncClient | None = None) -> FastAPI:
    """
    Crea la aplicación FastAPI del proxy.
    - POST /v1/chat/completions: reenvía al upstream, aplica estrategia.
    - GET /v1/models: reenvía al upstream.
    - GET /_sift/salud: responde sin llamar al upstream.

    Parámetros:
      estrategia: función pura de pasaje de mensajes.
      etiqueta: string opcional devuelto en salud.
      upstream_url: URL base del upstream (sin ruta).
      upstream_timeout_s: timeout en segundos.
      token: valor de Authorization Bearer (si no es None).
      cliente: cliente httpx para tests (inyectado).
    """


# src/sift/cli.py (modificado)

def _cmd_servir(args: argparse.Namespace) -> int:
    """
    Manejador del subcomando 'servir'. Carga config, valida,
    crea la app, arranca uvicorn en 127.0.0.1:8787 (o config).

    Escribe en stdout: "Sift escuchando en http://<host>:<puerto> -> <url> (estrategia: <nombre>)"

    Retorna 0 en éxito, 2 en error de validación.
    Lanza SystemExit(2) en errores de validación (token, config, estrategia).
    """

def main() -> int:
    """
    Parsea CLI con argparse (subcomandos: servir, falso).
    Llama al manejador correspondiente.
    Retorna código de salida.
    """


# src/sift/__main__.py (nuevo)

if __name__ == "__main__":
    from sift.cli import main
    main()
```

## Estrategia de pruebas

| Spec | Cómo se comprueba | Dónde |
|------|-------------------|-------|
| RF-01 | POST /v1/chat/completions con ASGITransport → 200 con `content="Hola"` | test_B_proxy_app.py |
| RF-02 | Enviar `Authorization: Bearer otro` → upstream recibe `Bearer abc` | test_B_proxy_app.py |
| RF-03 | Verificar cabeceras reenviadas al upstream (solo Content-Type, Accept, Authorization) | test_B_proxy_app.py |
| RF-04 | Cuerpo con `tools`, `temperature`, campo desconocido → upstream recibe mismo JSON | test_B_proxy_app.py |
| RF-05 | Petición sin streaming → mismo código y cuerpo que upstream | test_B_proxy_app.py |
| RF-06 | Streaming SSE → recibir mismos eventos, en orden, `Content-Type: text/event-stream` | test_B_proxy_streaming.py |
| RF-07 | Error 4xx/5xx → reenviar código y cuerpo, también en streaming | test_B_proxy_app.py, test_B_proxy_streaming.py |
| RF-08 | GET /v1/models → recibir lista de modelos del upstream falso | test_B_proxy_app.py |
| RF-09 | GET /_sift/salud → JSON con estado, version, estrategia, etiqueta | test_B_proxy_app.py |
| RF-10 | Pasaje por `ninguna` → messages sin cambios | test_B_estrategia.py |
| RF-11 | `sift servir --host 127.0.0.1 --puerto 8787 --upstream ...` → línea stdout | test_B_proxy_cli.py |
| RF-12 | Cerrar conexión en streaming → cancelar petición upstream | test_B_proxy_streaming.py |
| RNF-01 | Token no aparece en stdout, stderr, registros ni respuestas | test_B_proxy_app.py |
| RNF-02 | Escuchar en 127.0.0.1 por defecto | test_B_proxy_cli.py |
| RNF-04 | Tests sin puertos reales (ASGITransport) | todos los tests |
| AC-01 | Petición sin streaming → `choices[0].message.content="Hola"` | test_B_proxy_app.py |
| AC-02 | Token "abc", cliente envía "otro" → upstream recibe "abc" | test_B_proxy_app.py |
| AC-03 | Cuerpo con `tools`, `temperature`, campo desconocido → igual como objeto | test_B_proxy_app.py |
| AC-04 | Streaming con fragmento=5 → eventos SSE iguales, terminar con `data: [DONE]` | test_B_proxy_streaming.py |
| AC-05 | Streaming con herramienta → evento `delta.tool_calls` sin cambios | test_B_proxy_streaming.py |
| AC-06 | Upstream error 429 → recibir 429 y mismo cuerpo | test_B_proxy_app.py |
| AC-07 | GET /v1/models → lista de modelos del upstream | test_B_proxy_app.py |
| AC-08 | GET /_sift/salud con etiqueta → `estrategia=ninguna`, `etiqueta=prueba-1` | test_B_proxy_app.py |
| AC-09 | `requiere_token=false` → sin `Authorization` al upstream | test_B_proxy_app.py |
| EC-01 | Sin variable de token → stderr, exit 2 | test_B_proxy_cli.py, test_B_config.py |
| EC-02 | Upstream no responde → 502, `upstream_no_disponible` | test_B_proxy_app.py |
| EC-03 | Timeout upstream → 504, `upstream_timeout` | test_B_upstream_client.py |
| EC-04 | Body no JSON → 400, `peticion_invalida` | test_B_proxy_app.py |
| EC-05 | Sin `messages` → 400, `peticion_invalida` | test_B_proxy_app.py |
| EC-06 | Conexión cortada en streaming → sin `data: [DONE]` | test_B_proxy_streaming.py |
| EC-07 | Ruta desconocida → 404, `ruta_desconocida` | test_B_proxy_app.py |
| EC-08 | Estrategia inválida → stderr, exit 2 | test_B_proxy_cli.py, test_B_config.py |
| EC-09 | Config inválida → stderr, exit 2 | test_B_config.py |
| EC-10 | Sin `upstream.url` → stderr, exit 2 | test_B_config.py |
| — (regla 1) | Todos los tests que hablan con una app son `async def` con `@pytest.mark.anyio`, usan `httpx.AsyncClient` con `transport=httpx.ASGITransport(app=...)` y `await` en cada llamada. Se reutiliza la fixture `anyio_backend` de `tests/conftest.py` de feature A. | todos los tests HTTP |
| — (regla 2) | El servidor del modelo en los tests es el upstream falso de la feature A (`sift.falso_app` y `sift.falso_servidor`). No se crea otro servidor. El proxy recibe su cliente HTTP por inyección, de modo que en los tests habla con el upstream falso a través de `ASGITransport`, sin abrir puertos. | todos los tests HTTP |
| — (regla 3) | Los tests que lanzan subprocesos usan `sys.executable`, nunca `'python'`. | test_B_proxy_cli.py |
| — (regla 4) | Cada grupo de tasks solo crea o modifica los ficheros que figuran en sus tasks. | todos los grupos |

## Riesgos y dudas

- D-16: EC-06 — corte del servidor a mitad de streaming (RF-06, EC-06). El test inyecta un `ASGITransport` hacia el upstream falso y simula que la conexión se corta a mitad (el servidor cierra el socket sin mandar `[DONE]`). El proxy debe propagar la interrupción al cliente sin añadir `data: [DONE]`. Se mide con `httpx.AsyncClient` sobre `ASGITransport(falso_app)` y un guion que envía solo un fragmento de texto antes de cerrar.
- D-17: RF-12 — desconexión del cliente a mitad de streaming (RF-06, RF-12). El test inyecta un `ASGITransport` hacia el upstream falso y cierra la conexión del cliente a mitad. `httpx` detecta la desconexión y lanza un error que el async generator del proxy propaga, cancelando la petición al upstream (`response.aclose()`). Se verifica que no se reciban más eventos ni `[DONE]`.
- R-01: Reutilización del upstream falso (RNF-04). Los tests no abren puertos ni crean nuevos servidores: usan el mismo `falso_app.crear_app()` + `falso_servidor.py` de la feature A inyectado vía `httpx.ASGITransport`.
