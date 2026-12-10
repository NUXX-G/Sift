# Constitución del proyecto

Las reglas que **no se negocian** en Sift. Todos los agentes las leen en cada sesión. Solo cambia por decisión de una persona, y en un commit propio.

## Tecnología

- **Lenguaje y entorno:** Python 3.12 o superior, con un entorno virtual en `.venv/`.
- **Librerías de ejecución:** `fastapi`, `uvicorn` y `httpx`. La configuración se lee con `tomllib` (librería estándar) y la línea de comandos usa `argparse` (librería estándar).
- **Librerías de desarrollo:** `pytest`. Los tests asíncronos usan el plugin de `anyio`, que ya viene con `httpx` (marca `@pytest.mark.anyio`).
- **Cómo se ejecutan los tests:** `python -m pytest`.
- **Dónde viven los tests:** `tests/`.
- **Dónde vive el código:** `src/sift/`.
- **Cómo se guardan los datos:** ficheros JSONL en `registros/` (peticiones del proxy) y `resultados/` (benchmarks), y configuración en `sift.toml`. No hay base de datos.
- No se añaden dependencias sin acordarlo antes. Las dependencias viven en `pyproject.toml` y solo las cambia una persona.

## Arquitectura

Tres capas. Cada una solo llama a la de abajo:

1. **Entrada:** rutas HTTP (FastAPI) y la línea de comandos (`sift ...`). Convierte lo que llega en datos, llama a la lógica y devuelve la respuesta. **No contiene reglas de negocio.**
2. **Lógica:** estrategias de compresión, estimación y desglose de tokens, cálculo de métricas y planificación del benchmark. Siempre que se pueda son **funciones puras**: reciben datos (por ejemplo, una lista de mensajes) y devuelven datos. No hacen peticiones de red, no leen ni escriben ficheros y no lanzan procesos.
3. **Infraestructura:** cliente HTTP del servidor del modelo, escritura de registros, sistema de ficheros y lanzamiento de procesos (el agente, el proxy dentro del benchmark).

## Principios del proxy

- **Transparencia:** con la estrategia `ninguna`, el cuerpo JSON que llega al servidor del modelo es igual al que mandó el cliente. Las únicas excepciones son las que permita una spec de forma explícita (por ejemplo, pedir el `usage` en streaming).
- **No romper la conversación:** una estrategia nunca elimina mensajes ni cambia los nombres o argumentos de las llamadas a herramientas. Solo reemplaza **contenido**, salvo lo que diga explícitamente la spec de esa estrategia. Nunca toca los mensajes `system`, el último mensaje `user` ni los mensajes de la ventana protegida.
- **Fallo seguro:** si una estrategia falla, el proxy manda la petición **sin comprimir** y lo deja registrado. El agente del usuario nunca se queda tirado por culpa de Sift.
- **Determinismo:** con los mismos mensajes y la misma configuración, una estrategia devuelve siempre exactamente lo mismo. Sin esto no hay caché de prefijo ni tests fiables.

## Presupuesto de tokens

- El modelo real es compartido y tiene un límite de tokens por ventana de tiempo. **Ningún test llama al modelo real.** Todos usan el upstream falso (feature A), dentro del propio proceso o en local.
- Solo el uso manual del proxy y el comando `sift bench` contra el servidor real llegan al modelo de verdad.

## Errores

- Un error de las reglas se devuelve con un **código estable** (`upstream_no_disponible`) y un **mensaje** para personas. Los tests comprueban el código.
- En HTTP, los errores propios de Sift usan el formato de la API de OpenAI: `{"error": {"code": "<código>", "message": "<mensaje>", "type": "sift"}}`.
- En la línea de comandos, los errores se escriben en `stderr` como `error: <código>: <mensaje>` y el proceso sale con un código distinto de 0 (lo fija cada spec).
- Los errores inesperados no muestran trazas internas a quien usa el sistema.

## Tiempo y datos externos

- La lógica **no lee la hora del sistema directamente**: la recibe o la pide a un reloj que los tests puedan fijar. Lo mismo con los identificadores aleatorios: se generan en un componente que los tests puedan sustituir.

## Pruebas

- Los tests salen de la **spec**, no del código, y se escriben **antes** que el código.
- Cada criterio de aceptación y cada *edge case* tiene al menos un test.
- El nombre de cada test empieza por la letra de la feature y el identificador de la spec: `B-EC-02: devuelve 502 si el upstream no responde`.
- Los tests comprueban los **valores exactos** de la spec (códigos de error, mensajes, textos de los marcadores, orden).
- Los tests no abren puertos de red reales siempre que se pueda: usan `httpx.ASGITransport` para hablar con las aplicaciones en memoria.
- Quien implementa no modifica los tests: si cree que uno está mal, para y lo explica.

## Seguridad

- El token del servidor del modelo **solo** se lee de la variable de entorno que indique la configuración. Nunca se escribe en el código, en ficheros del repositorio, en los registros ni en las respuestas.
- `.env` y `sift.toml` están en `.gitignore`. Los ejemplos (`.env.example`, `sift.toml.example`) solo llevan valores de relleno.
- Por defecto el proxy escucha solo en `127.0.0.1`.
- Por defecto los registros **no guardan el contenido** de los mensajes, solo métricas.
- Los datos que llegan de fuera (peticiones, guiones, ficheros de tareas) se validan antes de usarlos.

## Notación de las specs

- Requisitos y *edge cases* en **EARS** (*El sistema deberá…*, *Cuando…*, *Si… entonces…*). Criterios de aceptación también en EARS: **Mientras** (situación), **cuando** (acción), el sistema **deberá** (resultado observable).
- Identificadores: `RF-nn`, `RNF-nn`, `AC-nn`, `EC-nn`; `D-nn` en el plan y `T-nn` en las tasks.

## Lista de comprobación de la revisión

- [ ] Las rutas HTTP y la CLI no contienen reglas de negocio.
- [ ] Las estrategias son funciones puras y deterministas.
- [ ] Ningún test llama al modelo real.
- [ ] El token no aparece en el código, en los registros ni en los tests.
- [ ] Cada RF, AC y EC de la spec tiene un test con su identificador.
- [ ] Los tests comprueban valores exactos, no solo que no falla.
- [ ] No hay código ni dependencias que no pida la spec.
- [ ] Ningún test se ha modificado para que pase.
