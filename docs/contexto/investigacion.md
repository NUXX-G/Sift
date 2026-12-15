# Investigación: gestión del contexto en agentes

Lo que hay que saber para planificar las features de Sift. Las referencias marcadas con ⚠️ están citadas de memoria: compruébalas antes de citarlas en el README.

## 1. El problema

Un agente de programación funciona en bucle: el modelo pide una herramienta (leer un fichero, ejecutar un comando, buscar), el agente la ejecuta y añade la salida al historial, y vuelve a mandar **todo** el historial al modelo. En cada turno se reenvía todo lo anterior. Con 40 turnos y 30k tokens de contexto medio, una sola tarea mueve más de un millón de tokens de entrada.

Y la mayor parte de ese contexto son salidas de herramientas que ya no sirven:

| Tipo de basura | Ejemplo | Estrategia que lo ataca |
|----------------|---------|-------------------------|
| Salidas enormes | Un `pytest` con 2.000 líneas de las que importan 15 | `recortar` |
| Repetidas | El mismo `git status` cinco veces | `deduplicar` |
| Obsoletas | Leer `main.py`, editarlo y seguir arrastrando la versión vieja | `obsoletos` |
| Viejas | Un `ls` de hace 20 turnos | `enmascarar` |
| Turnos enteros | El razonamiento de una vía que ya se descartó | resumen (G) |

## 2. Por qué duele más con un modelo local

- **Calidad:** los modelos rinden peor con contextos largos aunque quepan. Pierden lo que está en medio y se distraen con lo irrelevante. Con modelos medianos se nota antes que con los grandes de pago.
- **Velocidad:** procesar el prompt (prefill) cuesta tiempo en cada turno. Menos contexto = primer token antes.
- **Memoria:** cada token del contexto ocupa caché KV en la GPU. En una máquina compartida eso limita cuántas peticiones caben a la vez.
- **Presupuesto:** en la DGX Spark del centro hay un límite de tokens por ventana de tiempo.

## 3. La trampa de la caché de prefijo

Los servidores de inferencia (vLLM, SGLang y otros) guardan el cálculo de los prompts recientes. Si la petición nueva **empieza igual** que una anterior, se ahorran recalcular esa parte (caché de prefijo, *prefix caching*). En un agente, cada turno es el anterior más un trozo nuevo, así que la caché acierta casi siempre.

Si Sift reescribe mensajes antiguos de forma distinta en cada petición, el prefijo cambia y la caché deja de acertar. Puede pasar que se manden **menos tokens** pero el agente vaya **más lento**. Por eso:

- Las estrategias de la feature E son **deterministas**: el mismo historial da siempre el mismo resultado.
- Aun así, un mensaje que hoy está entero y mañana cruza el umbral de `enmascarar` cambia el prefijo desde ese punto. La feature F (modo estable) intenta comprimir por bloques y congelar lo comprimido.
- Hay que **medir** `cached_tokens` y `ttft_ms`, no solo tokens. Si el servidor no da `cached_tokens`, el `ttft_ms` es la pista indirecta.

**En el centro esto tiene precio:** el gateway cuenta los tokens leídos de caché al 10 % (`entorno-dgx.md`). Romper la caché no solo es más lento: multiplica por diez el coste de esa parte del contexto.

Esto es lo que más luce en una entrevista: demuestra que entiendes cómo funciona la inferencia por dentro, no solo cómo llamar a una API.

## 4. Qué hacen otros (para comparar y citar)

- **Compactación de los propios agentes:** OpenCode y Claude Code resumen la conversación cuando se acerca al límite de contexto. ⚠️ Comprobar cómo se configura en la versión de OpenCode del centro (feature D, dudas abiertas).
- **Enmascarar observaciones frente a resumir:** un trabajo de JetBrains Research de 2025 (⚠️ *The Complexity Trap*, Lindenbauer et al., comprobar título y autores) comparó en agentes de software reemplazar las salidas viejas por un marcador con resumirlas con un modelo, y encontró que lo simple rendía parecido a menor coste. Por eso `enmascarar` es la línea base a batir.
- **Compresión de prompts a nivel de token:** LLMLingua y LongLLMLingua (Microsoft) eliminan tokens poco informativos con un modelo pequeño. Queda fuera de alcance, pero se puede citar como alternativa.
- **Edición de contexto en APIs comerciales:** ⚠️ Anthropic tiene en su API una función para borrar resultados de herramientas antiguos del contexto. Es la misma idea que `enmascarar`, hecha en el servidor.

## 5. Decisiones de diseño ya tomadas

| Decisión | Motivo | Alternativa descartada |
|----------|--------|------------------------|
| Proxy HTTP en lugar de plugin de OpenCode | Funciona con cualquier agente compatible con OpenAI y no depende de la versión de OpenCode | Plugin: más acoplado y menos reutilizable |
| Proxy en el portátil, no en la Spark | No hay acceso de administrador a la Spark | Desplegar en el servidor: imposible |
| Python + FastAPI + httpx | El modelo local lo domina mejor, y el streaming SSE con httpx es directo | Rust: más vistoso, pero un modelo mediano se atasca más |
| Estimar tokens con caracteres ÷ 4 | No se conoce el tokenizador y no se quieren dependencias pesadas | Tokenizador real: se puede añadir cuando se confirme el modelo |
| Reemplazar contenido, nunca borrar mensajes | Borrar un mensaje `tool` rompe el emparejamiento con su `tool_call` y el servidor rechaza la petición | Borrar mensajes: más ahorro, pero rompe conversaciones |
| Los tests nunca llaman al modelo real | El presupuesto es compartido y limitado | Tests de integración contra el servidor: caros y no deterministas |
| Benchmark secuencial y reanudable | Servidor compartido, solo en horario de clase y con límite por ventana | Paralelo: molesta a los compañeros y agota el presupuesto |

## 6. Glosario rápido

- **Upstream:** el servidor del modelo al que Sift reenvía las peticiones.
- **SSE (*server-sent events*):** el formato del streaming: líneas `data: {...}` separadas por una línea en blanco y terminadas en `data: [DONE]`.
- **TTFT (*time to first token*):** tiempo hasta el primer trozo de respuesta. Mide sobre todo el coste de procesar el prompt.
- **Prefill / decode:** las dos fases de la inferencia: procesar el prompt y generar la respuesta token a token.
- **Caché KV:** memoria de la GPU donde el servidor guarda el cálculo del contexto.
