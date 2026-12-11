# Spec: Upstream falso para pruebas

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Upstream falso para pruebas |
| Estado  | Implementada |
| Versión | 1.0 |

## Contexto

El modelo real es compartido y tiene un límite de tokens por ventana, así que ningún test puede usarlo. El proyecto necesita un servidor que se comporte como un endpoint de chat compatible con la API de OpenAI y que responda siguiendo un **guion** fijo: texto, llamadas a herramientas o errores, en el orden que digan los tests. Lo usan los tests de todas las demás features, el desarrollo manual del proxy y los tests del harness de benchmark.

**Historia de usuario:** como desarrollador de Sift, quiero un servidor de modelo falso y predecible para probar el proxy y el benchmark sin gastar tokens.

### Formato del guion

Un guion es un objeto JSON:

```json
{
  "modelo": "modelo-falso",
  "tamano_fragmento": 20,
  "pasos": [
    { "tipo": "texto", "contenido": "Hola" },
    { "tipo": "herramienta", "llamadas": [ { "nombre": "read", "argumentos": { "filePath": "a.py" } } ] },
    { "tipo": "error", "estado": 503, "cuerpo": { "error": { "message": "ocupado" } } }
  ]
}
```

- `modelo` es opcional (por defecto `modelo-falso`). `tamano_fragmento` es opcional (por defecto 20).
- Cualquier paso puede llevar además `retraso_ms` (entero ≥ 0, por defecto 0) y `cached_tokens` (entero ≥ 0, opcional).

### Estimación de tokens del upstream falso

- `prompt_tokens` = número de caracteres de `messages` serializado con `json.dumps(messages, ensure_ascii=False, separators=(",", ":"))`, dividido entre 4 y redondeado hacia arriba.
- `completion_tokens` = número de caracteres del `contenido` (paso de texto) o de la concatenación de los argumentos serializados con la misma función (paso de herramienta), dividido entre 4 y redondeado hacia arriba.

## Requisitos funcionales

- RF-01: Cuando reciba `POST /v1/chat/completions`, el sistema deberá responder con el siguiente paso del guion que no se haya usado todavía, en orden, y marcarlo como usado.
- RF-02: Cuando el paso sea de tipo `texto` y la petición no pida streaming, el sistema deberá responder 200 con un objeto `chat.completion` que tenga `id` (`falso-<n>`, donde `n` es el número de respuesta empezando en 1), `object`, `created` (segundos Unix del reloj del sistema falso), `model` (el del guion), `choices[0].index` = 0, `choices[0].message` = `{"role": "assistant", "content": <contenido>}`, `choices[0].finish_reason` = `stop` y `usage` con `prompt_tokens`, `completion_tokens` y `total_tokens`.
- RF-03: Cuando el paso sea de tipo `herramienta`, el sistema deberá devolver `message.content` = `null`, `message.tool_calls` con una entrada por llamada (`id` = `call_<k>`, donde `k` se numera desde 1 a lo largo de todo el guion; `type` = `function`; `function.name`; `function.arguments` = los argumentos serializados como cadena JSON) y `finish_reason` = `tool_calls`.
- RF-04: Cuando la petición lleve `"stream": true`, el sistema deberá responder con `text/event-stream` y una secuencia de eventos `data: <json>\n\n` de tipo `chat.completion.chunk`: primero uno con `delta` = `{"role": "assistant"}`; después el contenido en fragmentos de como mucho `tamano_fragmento` caracteres (un evento por fragmento), o un evento por llamada a herramienta con `delta.tool_calls` = `[{"index": i, "id", "type", "function": {"name", "arguments"}}]`; después uno con `delta` = `{}` y su `finish_reason`; y por último `data: [DONE]\n\n`.
- RF-05: Cuando la petición en streaming lleve `"stream_options": {"include_usage": true}`, el sistema deberá mandar, justo antes de `data: [DONE]`, un evento con `choices` = `[]` y el objeto `usage`.
- RF-06: Cuando el paso sea de tipo `error`, el sistema deberá responder con el `estado` HTTP y el `cuerpo` JSON del paso, sin streaming aunque se pida.
- RF-07: Cuando el paso tenga `cached_tokens`, el sistema deberá incluir `usage.prompt_tokens_details` = `{"cached_tokens": <valor>}`.
- RF-08: Cuando el paso tenga `retraso_ms`, el sistema deberá esperar ese tiempo antes de mandar el primer byte de la respuesta.
- RF-09: El sistema deberá guardar cada petición recibida a `POST /v1/chat/completions` (cuerpo JSON y cabeceras) en el orden en que llegó, también las que acaban en error, y devolverlas en `GET /_falso/peticiones` como lista JSON de objetos `{"cabeceras": {...}, "cuerpo": {...}}`.
- RF-10: Cuando reciba `GET /v1/models`, el sistema deberá responder `{"object": "list", "data": [{"id": <modelo>, "object": "model"}]}`.
- RF-11: El sistema deberá poder usarse dentro de los tests como aplicación ASGI en memoria (sin abrir puertos) y como proceso independiente con `sift falso --guion <fichero> [--puerto <n>]` (puerto por defecto 8790, escuchando en `127.0.0.1`).
- RF-12: El sistema deberá permitir a los tests fijar el reloj que se usa para `created`.

## Requisitos no funcionales

- RNF-01: El upstream falso no hace ninguna petición de red hacia fuera.
- RNF-02: Con el mismo guion y las mismas peticiones, las respuestas son idénticas byte a byte (con el reloj fijado).

## Criterios de aceptación

- AC-01: Mientras el guion tenga un único paso de texto «Hola», cuando se haga una petición sin streaming, el sistema deberá responder 200 con `choices[0].message.content` = «Hola», `choices[0].message.role` = `assistant` y `finish_reason` = `stop`.
- AC-02: Mientras el guion tenga dos pasos de texto, «uno» y «dos», cuando se hagan dos peticiones seguidas, el sistema deberá responder «uno» a la primera y «dos» a la segunda.
- AC-03: Mientras el guion tenga un paso de herramienta con una llamada a `read` con argumentos `{"filePath": "a.py"}`, cuando se haga una petición, el sistema deberá responder con `message.content` = `null`, un único `tool_calls` con `id` = `call_1`, `function.name` = `read`, `function.arguments` = `{"filePath":"a.py"}` y `finish_reason` = `tool_calls`.
- AC-04: Mientras el guion tenga un paso de texto de 37 caracteres «Hola mundo, esto es una prueba larga.» y `tamano_fragmento` = 20, cuando se haga una petición con streaming, el sistema deberá mandar, en este orden, el evento con `role`, un fragmento «Hola mundo, esto es », otro «una prueba larga.», el evento final con `finish_reason` = `stop` y `data: [DONE]`.
- AC-05: Mientras el guion tenga un paso de texto, cuando se haga una petición con streaming y `include_usage`, el penúltimo evento deberá tener `choices` = `[]` y un `usage` con `prompt_tokens` calculado según la estimación de esta spec.
- AC-06: Mientras el guion tenga un paso de error con estado 503, cuando se haga una petición, el sistema deberá responder 503 con el cuerpo del paso, y la siguiente petición deberá usar el paso siguiente del guion.
- AC-07: Mientras el guion tenga un paso con `cached_tokens` = 100, cuando se haga una petición, el sistema deberá devolver `usage.prompt_tokens_details.cached_tokens` = 100.
- AC-08: Cuando se hayan hecho tres peticiones, `GET /_falso/peticiones` deberá devolver tres elementos con los cuerpos en el mismo orden en que se mandaron.
- AC-09: Mientras el guion tenga `modelo` = «qwen-falso», cuando se pida `GET /v1/models`, el sistema deberá devolver un único modelo con `id` = «qwen-falso».
- AC-10: Mientras el reloj esté fijado en 1765000000, cuando se haga una petición, la respuesta deberá tener `created` = 1765000000.

## Edge cases y comportamiento ante errores

- EC-01: Si llega una petición y no quedan pasos en el guion, entonces el sistema deberá responder 500 con `{"error": {"code": "guion_agotado", "message": "El guion no tiene más pasos", "type": "sift_falso"}}`.
- EC-02: Si el cuerpo de la petición no es JSON válido, entonces el sistema deberá responder 400 con el código `peticion_invalida` y el mensaje «La petición no es JSON válido», sin consumir ningún paso.
- EC-03: Si el cuerpo es JSON pero no tiene una lista `messages`, entonces el sistema deberá responder 400 con el código `peticion_invalida` y el mensaje «La petición no tiene una lista de mensajes», sin consumir ningún paso.
- EC-04: Si el guion no es JSON válido, no tiene una lista `pasos`, tiene un paso con un `tipo` desconocido o le falta un campo obligatorio a un paso, entonces el sistema deberá negarse a cargarlo con el código `guion_invalido` y el mensaje «El guion no es válido: <motivo>». Por línea de comandos, escribe el error en `stderr` y sale con código 2.
- EC-05: Si la petición acaba en error (EC-01, EC-02, EC-03 o un paso de error), entonces el sistema deberá guardarla igualmente en `/_falso/peticiones`.
- EC-06: Si el contenido de un paso de texto está vacío, entonces en streaming el sistema deberá mandar el evento con `role` y el evento final, sin eventos de contenido.

## Fuera de alcance

- Generar respuestas que dependan del contenido de la petición: el guion manda siempre.
- Endpoints de embeddings, completions clásicos, imágenes o audio.
- La API de Anthropic.
