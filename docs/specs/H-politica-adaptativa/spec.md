# Spec: Política adaptativa

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Política adaptativa |
| Estado  | Borrador |
| Versión | 0.1 |

> **Borrador.** Es la última feature y depende por completo de lo que salga en las mediciones. Puede acabar siendo solo un ajuste de parámetros.

## Contexto

Cada estrategia funciona mejor con un tipo de contenido: los logs de tests piden recorte, las lecturas de ficheros piden quitar obsoletos, las búsquedas viejas piden enmascarar. Una política que elija la estrategia y sus parámetros según la herramienta que produjo la salida y el tamaño del contexto podría ahorrar más sin perder acierto.

**Historia de usuario:** como usuario, quiero una estrategia por defecto que funcione bien sin tener que configurar nada.

## Ideas a concretar

- Tabla de reglas por herramienta (`bash` → recortar, `read` → obsoletos, el resto → enmascarar), configurable en `sift.toml`.
- Umbrales que dependan del tamaño del contexto: cuanto más lleno, más agresivo.
- Búsqueda de parámetros con el harness (`turnos`, `umbral_tokens`…) usando pocas tareas, y validación en las demás para no sobreajustar.
- Estrategia `auto` como valor por defecto recomendado en el README.

## Cómo se medirá

- Benchmark final de la fase 8: `ninguna`, `enmascarar`, `reglas`, la mejor de F/G y `auto`, con al menos 3 repeticiones por tarea.
