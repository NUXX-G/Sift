# Fases: construir y medir

El proyecto alterna fases de **construir** (el agente programa) y de **medir** (se usa lo construido contra el modelo real y se apuntan los números). Cada fase se cierra antes de empezar la siguiente.

| Fase | Tipo | Qué se hace | Termina cuando |
|------|------|-------------|----------------|
| 0 | Preparar | Responder `preguntas-profesor.md`, rellenar `entorno-dgx.md`, crear `.env` y `sift.toml`, comprobar `opencode debug agents` | Se conocen al menos el endpoint, el modelo y si hay tool calling |
| 1 | Construir | Features **A**, **B** y **C** | Las tres en `Implementada` y `python -m pytest` en verde |
| 2 | Medir | Usar OpenCode con normalidad a través de Sift (estrategia `ninguna`), con `guardar_contenido = true` en alguna sesión para ver los mensajes reales. Sacar `sift informe` | Hay registros de al menos 2 sesiones reales, se sabe en qué se gasta el contexto y se resuelven las dudas de las specs D y E |
| 3 | Construir | Feature **D** y las tareas del benchmark (`tareas/`) | El harness pasa sus tests y `sift bench --plan` lista las ejecuciones |
| 4 | Medir | Benchmark con `ninguna` | Línea base con al menos 2 repeticiones por tarea |
| 5 | Construir | Feature **E** (y a partir de aquí, el OpenCode que construye va por Sift con `reglas`) | E en `Implementada` |
| 6 | Medir | Benchmark con `enmascarar`, `recortar`, `reglas` frente a `ninguna` | Tabla de ahorro y acierto por estrategia |
| 7 | Construir | Reescribir y construir **F**, **G** y **H** según los datos | Las que tengan sentido, en `Implementada` |
| 8 | Medir | Benchmark final y gráficas para el README | README con resultados reales |

## Reglas

- **Una fase de construir no se cierra** hasta que todos sus tests pasan contra el upstream falso, sin gastar tokens del modelo real.
- **En una fase de medir no se toca código.** Si aparece un bug, se apunta en el resumen de la medición y se arregla en la siguiente fase de construir. Así los números de cada ronda son limpios y comparables.
- **No se construye y se mide en la misma ventana de 3 horas.**
- **Cada medición deja un resumen** en `docs/mediciones/` con fecha, versión de Sift (commit), modelo y condiciones (hora, carga aparente del servidor, incidencias).
- **Los resultados malos también se apuntan.** Si una estrategia no ahorra o empeora el acierto, es un resultado.

## Flujo SDD dentro de una fase de construir

Para cada feature, en una sesión nueva de OpenCode por paso:

1. Revisar la spec y pasarla a `Aprobada` (lo haces tú, en un commit).
2. `/planificar <carpeta>` → revisar y aprobar `plan.md` y `tasks.md`.
3. `/escribir-tests <carpeta>` → revisar que fallan por el motivo correcto.
4. `/implementar <carpeta> <grupo>` → revisar, ejecutar tests, commit. Repetir por grupo.
5. `/validar <carpeta>` → revisar la matriz de trazabilidad.
6. Pasar la feature a `Implementada` en la spec y en el índice.
