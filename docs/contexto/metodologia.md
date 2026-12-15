# Metodología de medición

Cómo se mide para que los números aguanten una pregunta incómoda en una entrevista.

## Métricas

| Métrica | De dónde sale | Para qué |
|---------|---------------|----------|
| **Tasa de éxito** | Verificación de la tarea con sus tests originales | Que comprimir no rompa al agente. Es la métrica que manda |
| **Tokens equivalentes** | `(prompt − cached) + 0,1 × cached + completion`, por petición | **El coste real en el presupuesto del centro. Es la métrica de ahorro que manda** |
| **Tokens de entrada reales** | `usage.prompt_tokens` del servidor | Cuánto contexto se manda, sin tener en cuenta la caché |
| **Tokens de salida reales** | `usage.completion_tokens` | Ver si el agente compensa escribiendo más |
| **Tokens cacheados** | `usage.prompt_tokens_details.cached_tokens` (si existe) | Detectar si la compresión rompe la caché de prefijo |
| **TTFT** | Medido por Sift | Pista indirecta de la caché y del coste del prompt |
| **Duración** | Medida por el harness | Lo que nota quien usa el agente |
| **Número de peticiones** | Registros | Si el agente necesita más turnos porque le falta información |
| **Tokens estimados antes y después** | Registros | Cuánto quita cada estrategia, independientemente del servidor |

## Reglas

0. **El ahorro se mide en tokens equivalentes, no en `prompt_tokens`.** Con la caché al 10 %, una estrategia puede mandar menos tokens y aun así costar más si rompe el prefijo. Se publican los dos ahorros, pero el que cuenta es el de tokens equivalentes.
1. **La tasa de éxito manda.** Una estrategia que ahorra un 70% pero baja el acierto del 80% al 50% es peor, no mejor. Se presenta siempre la pareja ahorro + acierto.
2. **Repeticiones.** El modelo no es determinista: mínimo 2 repeticiones por tarea y estrategia, idealmente 3. Con menos, no se saca ninguna conclusión.
3. **Orden intercalado.** El harness alterna estrategias dentro de cada repetición para que la carga del servidor afecte a todas por igual.
4. **Mismas tareas.** El ahorro se calcula solo sobre las tareas que tienen ejecuciones con las dos estrategias.
5. **Mismas condiciones.** Misma versión del modelo y de la configuración de OpenCode en toda una ronda. Si el centro cambia el modelo, se empieza una ronda nueva.
6. **Coste completo.** Si una estrategia llama a un modelo (resumen), sus tokens cuentan en el coste.
7. **Tiempos con cuidado.** El servidor es compartido: los tiempos son ruidosos. Se apunta la hora de cada ronda y se usan los tokens como métrica principal.
8. **Nada de elegir los datos.** Se publican todas las ejecuciones de la ronda, también las que salen mal. Si se descarta una ejecución, se explica por qué.
9. **Las tareas no se tocan durante una ronda.** Si se cambia una tarea, se cambia su `id`.

## Qué va en el README

- Tabla final por estrategia: tasa de éxito, tokens de entrada medios, ahorro frente a `ninguna`, TTFT medio y tokens cacheados.
- Una gráfica de ahorro frente a acierto.
- Las condiciones: modelo, número de tareas, repeticiones, fechas.
- Lo que salió mal y lo que no se pudo medir.
