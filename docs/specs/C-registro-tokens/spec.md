# Spec: Registro y desglose de tokens

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Registro y desglose de tokens |
| Estado  | Aprobada |
| Versión | 1.1 |

## Contexto

Para saber qué comprimir hay que saber primero en qué se gasta el contexto. Esta feature hace que el proxy registre cada petición de chat con su desglose de tokens (por rol y por herramienta), el uso real que devuelve el servidor y las latencias, y añade un comando que resume esos registros. Es lo que se usa en la fase 2 para sacar la línea base del uso normal de OpenCode, y lo que lee el benchmark después.

**Historia de usuario:** como desarrollador, quiero ver en qué se gastan los tokens del contexto de mi agente, para decidir qué estrategia de compresión merece la pena.

### Estimación de tokens

No se conoce el tokenizador del modelo, así que Sift **estima**:

- `tokens(texto)` = número de caracteres del texto dividido entre `tokens.caracteres_por_token` (por defecto 4.0), redondeado hacia arriba. Un texto vacío son 0 tokens.
- Tokens de un mensaje = tokens de su texto (si `content` es una cadena, esa cadena; si es una lista de partes, la concatenación de las partes de tipo `text`; si es `null`, vacío) más, para cada `tool_calls`, los tokens de `function.name` y de `function.arguments`.
- Las estimaciones sirven para desglosar y para decidir; las cifras de coste reales son las de `usage` del servidor.

### Formato de cada línea del registro

Cada línea es un objeto JSON con exactamente estos campos:

| Campo | Tipo | Contenido |
|-------|------|-----------|
| `id` | cadena | Identificador único de la petición |
| `instante` | cadena | Hora de llegada en ISO 8601 con zona |
| `etiqueta` | cadena o null | La etiqueta del proxy |
| `estrategia` | cadena | Estrategia aplicada |
| `conversacion` | cadena | Ver RF-06 |
| `modelo` | cadena o null | Campo `model` de la petición |
| `stream` | booleano | Si se pidió streaming |
| `n_mensajes` | entero | Mensajes recibidos |
| `tokens_entrada_estimados` | entero | Estimación de `messages` antes de la estrategia |
| `tokens_salida_estimados` | entero | Estimación de `messages` después de la estrategia |
| `por_rol` | objeto | Tokens estimados antes de la estrategia por rol: `system`, `user`, `assistant`, `tool` (siempre las cuatro claves) |
| `por_herramienta` | objeto | Tokens estimados de los mensajes `tool`, agrupados por nombre de herramienta |
| `mensajes_modificados` | objeto | Número de mensajes que cambió cada estrategia, por nombre (`{}` con `ninguna`) |
| `usage` | objeto o null | `{"prompt_tokens", "completion_tokens", "cached_tokens"}` del servidor; `cached_tokens` sale de `usage.prompt_tokens_details.cached_tokens` y es null si el servidor no lo da |
| `tokens_equivalentes` | número o null | Coste en el presupuesto del centro (ver RF-12); null si `usage` es null |
| `estado_http` | entero | Código devuelto al cliente |
| `codigo_error` | cadena o null | Código de error de Sift o del servidor, si lo hay |
| `error_estrategia` | cadena o null | Mensaje si la estrategia falló y se mandó sin comprimir |
| `latencia_ms` | entero | Desde que llega la petición hasta que se manda el último byte al cliente |
| `ttft_ms` | entero o null | Solo en streaming: desde que llega la petición hasta el primer evento con contenido o llamada a herramienta |

## Requisitos funcionales

- RF-01: Cuando termine una petición a `POST /v1/chat/completions`, con éxito o con error, el sistema deberá añadir una línea al fichero `<registro.carpeta>/<AAAA-MM-DD>.jsonl`, con la fecha del reloj del sistema en el momento de la llegada.
- RF-02: Cada línea deberá tener exactamente los campos de la tabla «Formato de cada línea del registro».
- RF-03: El sistema deberá calcular `por_herramienta` buscando, para cada mensaje `tool`, la llamada del mensaje `assistant` anterior cuyo `id` coincide con su `tool_call_id`, y usar el `function.name` de esa llamada.
- RF-04: Cuando la petición no pida streaming, el sistema deberá sacar `usage` del cuerpo de la respuesta del servidor.
- RF-05: Mientras `registro.forzar_usage_en_stream` sea `true`, cuando la petición pida streaming sin `stream_options.include_usage`, el sistema deberá añadir `"stream_options": {"include_usage": true}` al cuerpo que manda al servidor, sacar `usage` del evento que lo trae y **no reenviar ese evento** al cliente. Si el cliente sí lo pidió, el evento se reenvía como siempre. Esta es la única excepción a la transparencia del RF-04 de la feature B.
- RF-06: El sistema deberá calcular `conversacion` como los 16 primeros caracteres hexadecimales del SHA-256 de la concatenación del contenido del primer mensaje `system` y del primer mensaje `user` de la petición (cadena vacía si alguno no existe).
- RF-07: Mientras `registro.guardar_contenido` sea `true`, el sistema deberá guardar además los `messages` que se mandaron al servidor en `<registro.carpeta>/contenido/<id>.json`. Por defecto es `false`.
- RF-08: El sistema deberá ofrecer `sift informe <fichero.jsonl> [<fichero.jsonl> ...] [--etiqueta <e>] [--formato texto|json]` que lea los registros y muestre: número de peticiones (y cuántas con error), suma de `usage.prompt_tokens`, `usage.completion_tokens` y `cached_tokens` (solo de las líneas que lo traen), suma de `tokens_equivalentes`, porcentaje de `prompt_tokens` leídos de caché, suma de `tokens_entrada_estimados` y de `tokens_salida_estimados`, porcentaje de cada rol sobre el total estimado, las 10 herramientas con más tokens (nombre, tokens y porcentaje sobre el total de tokens de los mensajes `tool`; a igualdad de tokens, por orden alfabético), latencia media y `ttft_ms` en mediana y percentil 95.
- RF-09: Con `--etiqueta`, el informe deberá tener en cuenta solo las líneas con esa etiqueta.
- RF-10: Con `--formato json`, el informe deberá escribir en `stdout` un único objeto JSON con las mismas cifras, con estas claves: `peticiones`, `peticiones_con_error`, `prompt_tokens`, `completion_tokens`, `cached_tokens`, `tokens_equivalentes`, `porcentaje_cache`, `tokens_entrada_estimados`, `tokens_salida_estimados`, `porcentaje_por_rol`, `top_herramientas` (lista de `{"nombre", "tokens", "porcentaje"}`), `latencia_media_ms`, `ttft_mediana_ms`, `ttft_p95_ms`, `lineas_corruptas`.
- RF-11: El registro deberá escribirse sin bloquear la respuesta al cliente más allá de lo necesario para escribir una línea.
- RF-12: El sistema deberá calcular `tokens_equivalentes` = (`prompt_tokens` − `cached_tokens`) + 0,1 × `cached_tokens` + `completion_tokens`, tomando `cached_tokens` como 0 si es null, y redondeado a un decimal. Es como cuenta el presupuesto el gateway del centro (`docs/contexto/entorno-dgx.md`).

## Requisitos no funcionales

- RNF-01: El token nunca aparece en el registro.
- RNF-02: Con `guardar_contenido` en `false`, el registro no contiene ningún texto de los mensajes.
- RNF-03: Los porcentajes se redondean a un decimal.

## Criterios de aceptación

- AC-01: Mientras el reloj esté en el 10 de diciembre de 2026, cuando el proxy atienda una petición sin streaming, el sistema deberá añadir una línea a `registros/2026-12-10.jsonl` con `stream` = false y `estado_http` = 200.
- AC-02: Mientras `caracteres_por_token` sea 4.0, cuando llegue una petición con un mensaje `system` de 8 caracteres, uno `user` de 10, uno `assistant` con una llamada a `read` (nombre de 4 caracteres y argumentos de 18) y uno `tool` de 401 caracteres que responde a esa llamada, el registro deberá tener `por_rol` = `{"system": 2, "user": 3, "assistant": 6, "tool": 101}` y `por_herramienta` = `{"read": 101}`.
- AC-03: Mientras el upstream falso devuelva `cached_tokens` = 50, cuando se haga una petición sin streaming, el registro deberá tener `usage.cached_tokens` = 50.
- AC-04: Mientras `forzar_usage_en_stream` sea `true`, cuando el cliente pida streaming sin `include_usage`, el upstream falso deberá recibir `stream_options.include_usage` = true, el registro deberá tener `usage` con valores, y el cliente no deberá recibir ningún evento con `choices` = `[]`.
- AC-05: Mientras `forzar_usage_en_stream` sea `true`, cuando el cliente pida streaming con `include_usage`, el cliente sí deberá recibir el evento de `usage`.
- AC-06: Mientras el upstream falso tenga `retraso_ms` = 200 en un paso de texto, cuando se pida streaming, el registro deberá tener `ttft_ms` ≥ 200.
- AC-07: Mientras el upstream falso devuelva un paso de error 503, cuando se haga una petición, el registro deberá tener `estado_http` = 503.
- AC-08: Cuando dos peticiones tengan el mismo primer `system` y el mismo primer `user` y distinto resto, las dos líneas deberán tener el mismo `conversacion`.
- AC-09: Mientras un fichero de registro tenga 3 líneas con etiqueta «a» y 2 con etiqueta «b», cuando se ejecute `sift informe <fichero> --etiqueta a --formato json`, `peticiones` deberá ser 3.
- AC-10: Mientras un fichero de registro tenga herramientas `read` (300 tokens), `bash` (600) y `grep` (100), cuando se ejecute el informe, `top_herramientas` deberá estar en el orden `bash`, `read`, `grep` con porcentajes 60.0, 30.0 y 10.0.
- AC-11: Mientras `guardar_contenido` sea `false`, cuando se atienda una petición cuyo mensaje `user` es «secreto-123», ningún fichero de `registros/` deberá contener «secreto-123».
- AC-12: Mientras el upstream falso devuelva `prompt_tokens` = 1000, `cached_tokens` = 800 y `completion_tokens` = 50, cuando se atienda la petición, el registro deberá tener `tokens_equivalentes` = 330.0 (200 + 80 + 50).

## Edge cases y comportamiento ante errores

- EC-01: Si la carpeta de registros no se puede crear o escribir, entonces el proxy deberá seguir atendiendo peticiones y escribir una sola vez en `stderr` `aviso: registro_no_disponible: No se puede escribir en <carpeta>`.
- EC-02: Si un mensaje `tool` no tiene una llamada con su `tool_call_id`, entonces sus tokens deberán contarse en `por_herramienta` bajo el nombre `desconocida`.
- EC-03: Si el servidor no devuelve `usage`, entonces `usage` deberá ser null en el registro.
- EC-04: Si `sift informe` recibe un fichero que no existe, entonces deberá escribir `error: fichero_no_encontrado: No existe <ruta>` y salir con código 2.
- EC-05: Si una línea del fichero no es JSON válido o le faltan campos, entonces el informe deberá saltársela y contarla en `lineas_corruptas` (en formato texto, una línea `Líneas corruptas ignoradas: <n>`).
- EC-06: Si no queda ninguna línea después de filtrar, entonces el informe deberá escribir `Sin peticiones que mostrar` (o el JSON con `peticiones` = 0 y el resto de cifras a 0 o null) y salir con código 0.
- EC-07: Si la petición se rechaza antes de llamar al servidor (EC-04 o EC-05 de la feature B), entonces la línea deberá tener `usage` = null, `tokens_entrada_estimados` = 0 si no hay mensajes y el `codigo_error` correspondiente.

## Fuera de alcance

- Usar el tokenizador real del modelo (posible mejora si se confirma qué modelo es).
- Gráficas: se hacen más adelante a partir del JSON del informe.
- Borrar o rotar registros antiguos.
