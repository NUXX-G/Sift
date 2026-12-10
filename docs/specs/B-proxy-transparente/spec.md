# Spec: Proxy transparente

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Proxy transparente |
| Estado  | Aprobada |
| Versión | 1.0 |

## Contexto

Sift se coloca entre el agente y el servidor del modelo. Antes de comprimir nada, el proxy tiene que ser invisible: el agente apunta su URL a Sift y todo funciona igual que si hablara directamente con el servidor, streaming y llamadas a herramientas incluidas. El proxy añade el token del servidor, así que el agente no necesita conocerlo. Esta feature deja preparado el punto donde se aplicarán las estrategias, con una única estrategia disponible: `ninguna`.

**Historia de usuario:** como usuario de OpenCode, quiero poner Sift en medio cambiando solo la URL del proveedor, para que el agente funcione exactamente igual que sin él.

### Configuración

El proxy lee un fichero TOML (por defecto `sift.toml`) con estas claves. Los argumentos de la línea de comandos tienen prioridad sobre el fichero.

| Clave | Por defecto | Argumento |
|-------|-------------|-----------|
| `proxy.host` | `127.0.0.1` | `--host` |
| `proxy.puerto` | `8787` | `--puerto` |
| `upstream.url` | obligatoria | `--upstream` |
| `upstream.variable_token` | `SIFT_UPSTREAM_TOKEN` | — |
| `upstream.requiere_token` | `true` | — |
| `upstream.timeout_s` | `600` | — |
| `estrategia.nombre` | `ninguna` | `--estrategia` |
| — | sin etiqueta | `--etiqueta` |

## Requisitos funcionales

- RF-01: Cuando reciba `POST /v1/chat/completions`, el sistema deberá mandar la petición a `<upstream.url>/chat/completions` y devolver al cliente la respuesta del servidor.
- RF-02: El sistema deberá mandar al servidor la cabecera `Authorization: Bearer <token>`, con el token leído de la variable de entorno `upstream.variable_token`, e ignorar cualquier `Authorization` que mande el cliente. Si `upstream.requiere_token` es `false`, no manda `Authorization`.
- RF-03: El sistema deberá mandar al servidor solo las cabeceras `Content-Type`, `Accept` (si la mandó el cliente) y `Authorization` (según RF-02).
- RF-04: Mientras la estrategia sea `ninguna`, el sistema deberá mandar al servidor un cuerpo JSON igual (como objeto) al que mandó el cliente, conservando todos sus campos, también los que Sift no conoce (`tools`, `tool_choice`, `temperature`, `stream_options`…).
- RF-05: Cuando la petición no pida streaming, el sistema deberá devolver al cliente el mismo código de estado y el mismo cuerpo JSON que devolvió el servidor.
- RF-06: Cuando la petición pida streaming y el servidor responda 200, el sistema deberá reenviar al cliente cada evento SSE en cuanto lo reciba, en el mismo orden y sin esperar al final de la respuesta, con `Content-Type: text/event-stream`.
- RF-07: Cuando el servidor responda con un código 4xx o 5xx, el sistema deberá devolver al cliente ese mismo código y ese mismo cuerpo, también si se pidió streaming.
- RF-08: Cuando reciba `GET /v1/models`, el sistema deberá pedir `<upstream.url>/models` y devolver la respuesta tal cual.
- RF-09: Cuando reciba `GET /_sift/salud`, el sistema deberá responder 200 con `{"estado": "ok", "version": <versión de Sift>, "estrategia": <nombre de la estrategia activa>, "etiqueta": <etiqueta o null>}`, sin llamar al servidor.
- RF-10: Antes de mandar cada petición de chat, el sistema deberá pasar la lista `messages` por la estrategia configurada. En esta feature solo existe `ninguna`, que devuelve la lista sin cambios. El punto de aplicación debe permitir añadir estrategias nuevas sin tocar la capa de entrada.
- RF-11: El sistema deberá arrancar con `sift servir [--config <fichero>] [--host] [--puerto] [--upstream] [--estrategia] [--etiqueta]` y escribir en `stdout` una línea `Sift escuchando en http://<host>:<puerto> -> <upstream.url> (estrategia: <nombre>)`.
- RF-12: Cuando el cliente cierre la conexión a mitad de una respuesta en streaming, el sistema deberá cancelar la petición al servidor.

## Requisitos no funcionales

- RNF-01: El token no aparece nunca en las respuestas, en `stdout`, en `stderr` ni en los registros.
- RNF-02: Por defecto el proxy solo escucha en `127.0.0.1`.
- RNF-03: La latencia que añade el proxy se mide (feature C) pero no se exige un valor en esta versión.
- RNF-04: El cliente HTTP del servidor se puede sustituir en los tests (por ejemplo, por un `httpx.ASGITransport` hacia el upstream falso), de modo que los tests no abren puertos.

## Criterios de aceptación

- AC-01: Mientras el upstream falso tenga un paso de texto «Hola», cuando el cliente haga una petición sin streaming al proxy, el cliente deberá recibir 200 con `choices[0].message.content` = «Hola».
- AC-02: Mientras el token configurado sea «abc», cuando el cliente mande la cabecera `Authorization: Bearer otro`, el upstream falso deberá recibir `Authorization: Bearer abc`.
- AC-03: Cuando el cliente mande un cuerpo con `messages`, `tools`, `temperature` = 0.2 y un campo desconocido `"x_extra": 1`, el upstream falso deberá recibir un cuerpo igual como objeto JSON.
- AC-04: Mientras el upstream falso tenga un paso de texto y `tamano_fragmento` = 5, cuando el cliente pida streaming, el cliente deberá recibir los mismos eventos SSE, en el mismo orden, que el upstream falso devolvería sin proxy, terminando en `data: [DONE]`.
- AC-05: Mientras el upstream falso tenga un paso de herramienta, cuando el cliente pida streaming, el cliente deberá recibir el evento con `delta.tool_calls` sin cambios.
- AC-06: Mientras el upstream falso tenga un paso de error 429 con un cuerpo, cuando el cliente haga una petición, el cliente deberá recibir 429 y ese mismo cuerpo.
- AC-07: Cuando el cliente pida `GET /v1/models`, deberá recibir la lista de modelos del upstream falso.
- AC-08: Mientras la estrategia sea `ninguna` y la etiqueta «prueba-1», cuando el cliente pida `GET /_sift/salud`, deberá recibir `estrategia` = `ninguna` y `etiqueta` = «prueba-1», y el upstream falso no deberá recibir ninguna petición.
- AC-09: Mientras `requiere_token` sea `false`, cuando el cliente haga una petición, el upstream falso no deberá recibir cabecera `Authorization`.

## Edge cases y comportamiento ante errores

- EC-01: Si `requiere_token` es `true` y la variable de entorno del token no existe o está vacía, entonces el sistema no deberá arrancar: escribe en `stderr` `error: token_no_configurado: Falta la variable de entorno <NOMBRE> con el token del upstream` y sale con código 2.
- EC-02: Si no se puede conectar con el servidor, entonces el sistema deberá responder 502 con el código `upstream_no_disponible` y el mensaje «No se puede conectar con el servidor del modelo».
- EC-03: Si el servidor no responde antes de `upstream.timeout_s`, entonces el sistema deberá responder 504 con el código `upstream_timeout` y el mensaje «El servidor del modelo no ha respondido a tiempo».
- EC-04: Si el cuerpo de la petición no es JSON válido, entonces el sistema deberá responder 400 con el código `peticion_invalida` y el mensaje «La petición no es JSON válido», sin llamar al servidor.
- EC-05: Si el cuerpo no tiene una lista `messages`, entonces el sistema deberá responder 400 con el código `peticion_invalida` y el mensaje «La petición no tiene una lista de mensajes», sin llamar al servidor.
- EC-06: Si la conexión con el servidor se corta a mitad de una respuesta en streaming, entonces el sistema deberá cerrar la respuesta al cliente sin mandar `data: [DONE]`.
- EC-07: Si se pide una ruta que no existe, entonces el sistema deberá responder 404 con el código `ruta_desconocida` y el mensaje «Ruta no soportada por Sift».
- EC-08: Si `--estrategia` o `estrategia.nombre` tiene un nombre que no existe, entonces el sistema no deberá arrancar: escribe `error: estrategia_desconocida: La estrategia <nombre> no existe` y sale con código 2.
- EC-09: Si el fichero de configuración indicado con `--config` no existe o no es TOML válido, entonces el sistema no deberá arrancar: escribe `error: configuracion_invalida: <motivo>` y sale con código 2. Si no se pasa `--config` y no existe `sift.toml`, usa los valores por defecto y los argumentos.
- EC-10: Si falta `upstream.url` y no se pasa `--upstream`, entonces el sistema no deberá arrancar: escribe `error: configuracion_invalida: Falta upstream.url` y sale con código 2.

## Fuera de alcance

- Las estrategias de compresión (features E, F, G y H).
- El registro de peticiones (feature C).
- La API de Anthropic, embeddings y otros endpoints.
- Reintentos automáticos ante errores del servidor: el agente decide.
