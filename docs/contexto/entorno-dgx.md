# Entorno: la DGX Spark del centro

Datos confirmados por Fernando (profesor) por correo el 14/12/2026, salvo donde se indique otra fuente.

## Hardware

| Dato | Valor |
|------|-------|
| Máquina | NVIDIA DGX Spark (DGX OS 7.5.0) |
| GPU | NVIDIA GB10 (compute capability 12.1) |
| CPU | ARM Cortex-X925 |

## Modelo

| Dato | Valor |
|------|-------|
| Modelo | **Qwen3.6-35B-A3B-NVFP4** (`nvidia/Qwen3.6-35B-A3B-NVFP4`), licencia Apache 2.0 |
| Arquitectura | MoE con atención híbrida: unos 35.000 millones de parámetros totales, unos 3.000 millones activos por token |
| Cuantización | NVFP4 (NVIDIA Model Optimizer); no todos los tensores son de 4 bits |
| Memoria | Pesos: 19,52 GiB. Caché KV disponible: 36,88 GiB, en fp8 |
| Contexto máximo del modelo | 262.144 tokens |
| **Contexto en este despliegue** | **65.536 tokens, entrada y salida juntas**. Fernando quiere probar a subirlo a 128K; avisará si cambia |
| Salida máxima | 8.192 tokens en `spark-coding` (Build) y 16.384 en `spark-reasoning` (Plan) |
| Spark Coding y Spark Reasoning | **El mismo modelo**. Reasoning añade muy poco texto al prompt para activar el razonamiento |
| Modalidad | Solo texto (`--language-model-only`) |
| Servidor | vLLM con `--enable-prefix-caching` y `--enable-prompt-tokens-details`, detrás de un gateway LiteLLM que aplica los límites por alumno |
| Cambio previsto | A Qwen 4 en Navidad. Fernando podría dejar los dos modelos a la vez durante las pruebas. **No se mezclan mediciones de dos modelos en una misma ronda** |

## Endpoint

- URL base compatible con OpenAI: va en `sift.toml` (`upstream.url`). Es una IP interna del centro: **no se publica en el repositorio**.
- Consumo propio: `GET <host del gateway>/key/info` con `Authorization: Bearer <token>`. Campos útiles: `spend`, `max_budget` (30) y `budget_reset_at`. `spend` se actualiza con algo de retraso.
- Es posible que `/spend/logs` (detalle por petición) no esté permitido para el rol de alumno. Si hace falta, Fernando puede pasar el histórico.

## Límites por alumno

| Límite | Valor |
|--------|-------|
| Presupuesto | 30.000.000 de **tokens equivalentes** por ventana (equivale a `max_budget` = 30) |
| Ventana | 3 horas **fijas**. La hora de renovación está en UTC (puede haber un desfase horario en el contador; Fernando lo está revisando) |
| Tokens por minuto (TPM) | 500.000 |
| Peticiones por minuto (RPM) | 60 |
| Peticiones en paralelo | 6 |

## Cómo se cuentan los tokens

| Tipo de token | Cuenta en el presupuesto como |
|---------------|-------------------------------|
| Entrada nueva | 1 token |
| Salida (incluido el razonamiento) | 1 token |
| **Entrada leída de caché** | **0,1 tokens (10 %)** |

Fórmula de tokens equivalentes (la que tiene que calcular Sift):

```
equivalentes = (prompt_tokens − cached_tokens) + 0,1 × cached_tokens + completion_tokens
spend × 1.000.000 = equivalentes
```

Detalles de la caché de prefijo:

- `cached_tokens` está **dentro** de `prompt_tokens`, no se suma aparte.
- En streaming, `usage` solo llega en el último fragmento si se pide `"stream_options": {"include_usage": true}` (Sift lo pide por su cuenta, feature C).
- Solo hay acierto si el prefijo es **idéntico desde el primer token**. La caché va por bloques, así que la cifra suele ser algo menor que el prefijo compartido.
- La caché es **común a todos los usuarios** y, con mucha carga, se descartan bloques.
- Fernando quiere saber si nuestras cifras cuadran con la fórmula: si no cuadran, puede que el descuento de caché no se esté aplicando. **Sift puede servir para validarlo.**

## Qué implica para Sift

1. **La métrica de coste no son los `prompt_tokens`, son los tokens equivalentes.** Un agente que reenvía casi el mismo historial en cada turno acierta mucho en la caché y paga sobre todo el 10 %. Si una estrategia reescribe mensajes antiguos y rompe el prefijo, convierte tokens que costaban 0,1 en tokens que cuestan 1. **Comprimir puede salir más caro que no comprimir.** Esto es el centro del proyecto, no un detalle.
2. **La feature F (modo estable para la caché) sube de prioridad.** Sin ella, es probable que las estrategias de la feature E empeoren el coste aunque reduzcan los tokens.
3. **Con 65.536 tokens de contexto total** (y hasta 8.192 de salida), al agente le quedan unos 57K de entrada. OpenCode compactará a menudo en tareas largas: es justo el problema que ataca Sift y conviene medirlo.
4. **El benchmark mide con un solo modelo por ronda.** Si en Navidad entra Qwen 4, las rondas posteriores van aparte.

## Las dos funciones de la Spark en este proyecto

El presupuesto se reparte entre:

1. **Construir:** el OpenCode que programa Sift gasta tokens con cada turno.
2. **Medir:** el benchmark lanza el agente muchas veces.

Por eso:

- **Los tests nunca llaman al modelo real** (constitución). Si el agente lanzara `pytest` y eso hiciera peticiones reales, cada ejecución de los tests se comería la ventana.
- **No se construye y se mide en la misma ventana** (`fases.md`).
- A partir de la fase 5, el propio OpenCode que construye puede ir por Sift, ahorrando tokens y generando datos reales de uso.

## Cuentas aproximadas del benchmark

Una tarea de agente de 40 turnos con unos 30K tokens de contexto medio son unos 1,2M `prompt_tokens`. Si la caché acierta en un 90 %, eso son unos 0,23M tokens equivalentes, más la salida. Las cuentas reales se sacan en la fase 2 con `sift informe`. Por defecto el harness para al llegar a 25M equivalentes por ventana, para dejar margen al uso manual.

## Poner Sift delante de OpenCode (uso manual, fase 2)

1. Arranca Sift apuntando al endpoint del centro: `sift servir --config sift.toml`.
2. Añade a la configuración de OpenCode un proveedor que apunte a Sift. Ejemplo orientativo (comprobar el formato con la documentación de la versión instalada):

   ```json
   {
     "$schema": "https://opencode.ai/config.json",
     "provider": {
       "sift": {
         "npm": "@ai-sdk/openai-compatible",
         "name": "Sift",
         "options": { "baseURL": "http://127.0.0.1:8787/v1", "apiKey": "sift" },
         "models": { "NOMBRE_DEL_MODELO": { "name": "NOMBRE_DEL_MODELO" } }
       }
     }
   }
   ```

3. El `apiKey` puede ser cualquier cosa: Sift lo ignora y usa el token de tu `.env`.
4. Elige el modelo `sift/NOMBRE_DEL_MODELO` en OpenCode y trabaja con normalidad. Sift irá llenando `registros/`.

## Seguridad y publicación

- El token va en `.env` (en `.gitignore`), nunca en `sift.toml` ni en `opencode.json`.
- La IP del endpoint va en `sift.toml` (en `.gitignore`), no en la documentación pública.
- Lo que mandas pasa por el servidor del centro, que puede guardar registros: no uses datos personales en las tareas.
- **Publicar está permitido**, mencionando que se ha usado una NVIDIA DGX Spark del centro.
