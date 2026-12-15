# Spec: Harness de benchmark

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Harness de benchmark |
| Estado  | En revisión |
| Versión | 0.10 |

## Contexto

Una estrategia de compresión solo vale si el agente **sigue resolviendo las tareas** con menos tokens. Esta feature lanza el agente real (OpenCode) sobre un conjunto fijo de tareas con tests, una vez por cada combinación de tarea, estrategia y repetición, con Sift en medio, y guarda el resultado de cada ejecución. El modelo es compartido, tiene un límite de tokens por ventana y solo se puede usar en clase, así que el benchmark tiene que poder **pausarse y reanudarse** y **pararse solo** antes de agotar el presupuesto.

**Historia de usuario:** como desarrollador, quiero lanzar el benchmark en varias clases seguidas y obtener una tabla fiable de acierto frente a tokens por estrategia.

### Formato de una tarea

Cada tarea es una carpeta `tareas/<id>/` con:

- `tarea.toml`:
  ```toml
  id = "T01-bug-dias"                 # igual que el nombre de la carpeta
  titulo = "Corregir el cálculo de días entre fechas"
  prompt = """Texto que recibe el agente"""
  comando_verificacion = ["python", "-m", "pytest", "-q"]
  timeout_verificacion_s = 300        # opcional, por defecto 300
  etiquetas = ["python", "bug"]       # opcional
  ```
- `repo/`: el proyecto inicial que recibe el agente.
- `verificacion/` (opcional): ficheros que se copian **encima** del proyecto justo antes de verificar, sobrescribiendo lo que haya. Sirve para que el agente no pueda aprobar cambiando los tests.

### Plantilla de configuración de OpenCode

El fichero `bench/opencode.plantilla.json` es la configuración que se escribe en la carpeta de cada ejecución para que OpenCode hable con Sift. Tiene los marcadores `{url_proxy}` y `{modelo}`. Lo mantiene una persona: el harness solo sustituye los marcadores.

## Requisitos funcionales

- RF-01: El sistema deberá ofrecer `sift bench --salida <carpeta> --estrategias <e1,e2,...> [--tareas <carpeta>] [--solo <id1,id2,...>] [--repeticiones <n>] [--nota <texto>] [--config <fichero>] [--plan] [--conservar]`. Por defecto `--tareas tareas` y `--repeticiones 1`.
- RF-02: El sistema deberá identificar cada ejecución como `<id_tarea>__<estrategia>__r<repetición>` y recorrerlas en este orden: por repetición (de 1 a n), dentro de ella por tarea (orden alfabético de `id`) y dentro de ella por estrategia (en el orden de `--estrategias`). Así el ruido por la carga del servidor se reparte entre estrategias.
- RF-03: Para cada ejecución, el sistema deberá: (1) copiar `repo/` a una carpeta temporal nueva; (2) ejecutar allí `git init`, añadir todo y hacer un commit; (3) escribir `opencode.json` a partir de la plantilla; (4) arrancar una instancia de Sift con la estrategia de la ejecución, la etiqueta igual al identificador de la ejecución, la carpeta de registros `<salida>/registros/` y un puerto libre, y esperar a que `GET /_sift/salud` responda; (5) ejecutar `bench.agente_comando` en la carpeta temporal sustituyendo `{prompt}`, `{modelo_opencode}`, `{directorio}` y `{url_proxy}`, con un tiempo máximo de `bench.timeout_agente_s`, guardando `stdout` y `stderr` en `<salida>/logs/<id_ejecucion>.txt`; (6) parar Sift; (7) copiar `verificacion/` encima del proyecto si existe; (8) ejecutar `comando_verificacion` con su tiempo máximo; (9) añadir el resultado a `<salida>/ejecuciones.jsonl`; (10) borrar la carpeta temporal salvo con `--conservar`.
- RF-04: Cada línea de `ejecuciones.jsonl` deberá tener: `id`, `tarea`, `estrategia`, `repeticion`, `exito` (verificación con código 0), `motivo_fallo` (null, `verificacion_fallida`, `timeout_agente`, `timeout_verificacion` o `error_proxy`), `codigo_salida_agente`, `duracion_s`, `n_peticiones`, `prompt_tokens`, `completion_tokens`, `cached_tokens` (null si ninguna petición lo trae), `tokens_equivalentes` (suma de los de sus peticiones, feature C), `tokens_entrada_estimados`, `tokens_salida_estimados`, `ttft_medio_ms`, `inicio`, `fin` (ISO 8601) y `version_sift`. Las cifras de tokens y peticiones salen de los registros de Sift con la etiqueta de la ejecución.
- RF-05: Cuando se lance de nuevo con la misma `--salida`, el sistema deberá saltarse las ejecuciones que ya tienen línea en `ejecuciones.jsonl` y seguir con las demás.
- RF-06: Antes de cada ejecución, el sistema deberá sumar los `tokens_equivalentes` de las ejecuciones de `ejecuciones.jsonl` cuyo `fin` esté dentro de la ventana actual del gateway (ventanas fijas de `bench.ventana_horas` horas contadas desde `bench.referencia_renovacion_utc`), más una estimación de la ejecución siguiente (la media de las ejecuciones anteriores de esa misma tarea o, si no hay, `bench.estimacion_por_defecto`). Si el total supera `bench.presupuesto_tokens_ventana`, deberá parar sin empezar esa ejecución.
- RF-07: Cada vez que se lance, el sistema deberá añadir a `<salida>/invocaciones.jsonl` una línea con la hora, la versión de Sift, el commit de Git del repositorio de Sift (o null), los argumentos, la configuración del upstream sin el token, el modelo y la `--nota`.
- RF-08: Con `--plan`, el sistema deberá mostrar las ejecuciones pendientes en orden y los tokens estimados en total, sin ejecutar nada ni arrancar ningún proceso.
- RF-09: Cuando reciba una interrupción (Ctrl+C), el sistema deberá parar el agente y Sift, no escribir línea para la ejecución en curso (se repetirá al reanudar) y salir con código 130.
- RF-10: El sistema deberá ofrecer `sift bench-informe <salida>` que lea `ejecuciones.jsonl` y escriba en `stdout`, y en `<salida>/resumen.md` y `<salida>/resumen.json`: por estrategia, número de ejecuciones, éxitos, tasa de éxito (%), media y mediana de `tokens_equivalentes`, media de `prompt_tokens` y de `completion_tokens`, ahorro de `tokens_equivalentes` frente a `ninguna` (%), ahorro de `prompt_tokens` frente a `ninguna` (%), duración media, `ttft_medio_ms` medio y porcentaje de tokens cacheados; y una tabla tarea × estrategia con los éxitos (`2/3`).
- RF-11: El sistema deberá calcular cada ahorro de una estrategia frente a `ninguna` como `1 - media(X de la estrategia) / media(X de ninguna)`, con X = `tokens_equivalentes` (el ahorro que manda, porque es el coste real) o X = `prompt_tokens`, usando en las dos medias solo las tareas que tienen ejecuciones con las dos estrategias.

## Requisitos no funcionales

- RNF-01: El harness no lee ni escribe el token: lo hereda la instancia de Sift por la variable de entorno.
- RNF-02: Los tests del harness usan un **agente falso** (un script de los tests que hace peticiones al proxy y edita ficheros) y el **upstream falso**: ningún test lanza OpenCode ni llama al modelo real.
- RNF-03: Las ejecuciones son secuenciales: nunca hay dos agentes a la vez contra el modelo compartido.
- RNF-04: Los porcentajes se redondean a un decimal.
- RNF-05: El harness respeta los límites del gateway (60 peticiones por minuto, 500.000 tokens por minuto, 6 en paralelo) ejecutando una sola ejecución cada vez. Si el agente recibe un 429, el reintento es cosa del agente; el harness no reintenta la ejecución entera.
- RNF-06: Todas las ejecuciones de una misma `--salida` usan el mismo modelo. Si el modelo de la invocación no coincide con el de `invocaciones.jsonl`, el harness para con `error: modelo_distinto: La salida <carpeta> se empezó con <modelo>` y código 2.

## Criterios de aceptación

- AC-01: Mientras haya 2 tareas (T01 y T02), cuando se ejecute con `--estrategias ninguna,reglas --repeticiones 2 --plan`, el sistema deberá listar 8 ejecuciones en este orden: `T01__ninguna__r1`, `T01__reglas__r1`, `T02__ninguna__r1`, `T02__reglas__r1`, `T01__ninguna__r2`, `T01__reglas__r2`, `T02__ninguna__r2`, `T02__reglas__r2`.
- AC-02: Mientras el agente falso deje el proyecto de forma que la verificación salga con código 0, cuando termine la ejecución, la línea deberá tener `exito` = true y `motivo_fallo` = null.
- AC-03: Mientras el agente falso modifique los tests para que pasen sin arreglar el código y la tarea tenga `verificacion/` con los tests originales, cuando termine la ejecución, la línea deberá tener `exito` = false y `motivo_fallo` = `verificacion_fallida`.
- AC-04: Mientras el agente falso haga 3 peticiones al proxy y el upstream falso devuelva `usage`, cuando termine la ejecución, la línea deberá tener `n_peticiones` = 3 y `prompt_tokens` igual a la suma de los `prompt_tokens` de esas 3 peticiones.
- AC-05: Mientras `ejecuciones.jsonl` ya tenga la línea de `T01__ninguna__r1`, cuando se lance de nuevo con la misma salida, el sistema no deberá repetir esa ejecución.
- AC-06: Mientras el presupuesto sea 1000 tokens, la ventana de 3 horas, las ejecuciones de la última hora sumen 900 y la estimación de la siguiente sea 200, cuando vaya a empezar la siguiente, el sistema deberá parar con el error `presupuesto_agotado` y código de salida 3.
- AC-07: Mientras haya ejecuciones de `ninguna` con media de 1000 `tokens_equivalentes` y de `reglas` con media de 600 en las mismas tareas, cuando se ejecute `bench-informe`, el ahorro de `tokens_equivalentes` de `reglas` deberá ser 40.0.
- AC-10: Mientras `reglas` tenga menos `prompt_tokens` que `ninguna` pero más `tokens_equivalentes` (porque rompe la caché), cuando se ejecute `bench-informe`, su ahorro de `prompt_tokens` deberá salir positivo y su ahorro de `tokens_equivalentes`, negativo.
- AC-08: Mientras el agente falso tarde más que `timeout_agente_s`, cuando se alcance ese tiempo, el sistema deberá pararlo, no ejecutar la verificación y escribir `exito` = false con `motivo_fallo` = `timeout_agente`.
- AC-09: Cuando se ejecute con `--plan`, no deberá crearse ninguna carpeta temporal ni lanzarse ningún proceso.

## Edge cases y comportamiento ante errores

- EC-01: Si una carpeta de `tareas/` no tiene `tarea.toml`, o le faltan `id`, `prompt` o `comando_verificacion`, o el `id` no coincide con el nombre de la carpeta, entonces el sistema deberá saltársela escribiendo `aviso: tarea_invalida: <carpeta>: <motivo>`.
- EC-02: Si alguna estrategia de `--estrategias` no existe, entonces el sistema deberá escribir `error: estrategia_desconocida: La estrategia <nombre> no existe` y salir con código 2 antes de empezar.
- EC-03: Si el primer elemento de `bench.agente_comando` no se encuentra como programa, entonces el sistema deberá escribir `error: agente_no_encontrado: No se encuentra <programa>` y salir con código 2 antes de empezar.
- EC-04: Si Sift no responde a `/_sift/salud` en 10 segundos, entonces la ejecución deberá registrarse con `exito` = false y `motivo_fallo` = `error_proxy`. Si pasa en 3 ejecuciones seguidas, el sistema deberá parar con `error: proxy_no_arranca: Sift no arranca en 3 ejecuciones seguidas` y código 4.
- EC-05: Si la verificación supera su tiempo máximo, entonces `exito` = false y `motivo_fallo` = `timeout_verificacion`.
- EC-06: Si el agente sale con un código distinto de 0, entonces el sistema deberá guardarlo en `codigo_salida_agente` y ejecutar la verificación igualmente.
- EC-07: Si `--solo` nombra una tarea que no existe, entonces el sistema deberá escribir `error: tarea_desconocida: No existe la tarea <id>` y salir con código 2.
- EC-08: Si `bench-informe` recibe una salida sin `ejecuciones.jsonl` o vacía, entonces deberá escribir `Sin ejecuciones que mostrar` y salir con código 0.
- EC-09: Si no hay ejecuciones de `ninguna`, entonces el ahorro deberá aparecer como `—` en `resumen.md` y `null` en `resumen.json`.
- EC-10: Si `bench/opencode.plantilla.json` no existe, entonces el sistema deberá escribir `error: plantilla_no_encontrada: Falta bench/opencode.plantilla.json` y salir con código 2 antes de empezar.

## Dudas abiertas

- [NECESITA ACLARACIÓN] Comprobar con la versión de OpenCode del centro que `opencode run --model <proveedor/modelo> "<prompt>"` funciona sin interacción y qué permisos hay que darle en la plantilla para que no se pare a preguntar (`opencode run --help`).
- [NECESITA ACLARACIÓN] Comprobar si OpenCode compacta el contexto por su cuenta y cómo se desactiva en la plantilla. Si no se puede desactivar, se anota en la metodología y se mide con ella activa en todas las estrategias.
- Resuelto (Fernando, 14/12/2026): el presupuesto cuenta tokens equivalentes, con la caché al 10 %, en ventanas fijas de 3 horas con la renovación en UTC.

## Fuera de alcance

- Lanzar ejecuciones en paralelo.
- Gráficas (se harán a partir de `resumen.json`).
- Crear las tareas: las escribe y aprueba una persona (`tareas/README.md`).
