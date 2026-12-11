# Índice de features

El estado de cada feature lo cambia una persona. Si no coincide con el de su `spec.md`, manda la spec.

Las features siguen el orden de las fases de `docs/contexto/fases.md`: cada bloque de construir termina en una fase de medir antes de empezar el siguiente.

| # | Feature | Carpeta | Fase | Estado |
|---|---------|---------|------|--------|
| A | Upstream falso para pruebas | A-upstream-falso/ | 1 · Construir | ✅ Implementada |
| B | Proxy transparente | B-proxy-transparente/ | 1 · Construir | 🔜 Aprobada |
| C | Registro y desglose de tokens | C-registro-tokens/ | 1 · Construir | 🔜 Aprobada |
| D | Harness de benchmark | D-harness-benchmark/ | 3 · Construir | 👀 En revisión |
| E | Estrategias por reglas | E-estrategias-reglas/ | 5 · Construir | 👀 En revisión |
| F | Modo estable para la caché de prefijo | F-modo-estable/ | 7 · Construir | 📝 Borrador |
| G | Resumen con un modelo | G-resumen-llm/ | 7 · Construir | 📝 Borrador |
| H | Política adaptativa | H-politica-adaptativa/ | 7 · Construir | 📝 Borrador |

Notas:

- D y E están escritas, pero tienen dudas marcadas con [NECESITA ACLARACIÓN] que se resuelven con las respuestas del profesor (`docs/preguntas-profesor.md`) y con los registros de la fase 2. Se aprueban cuando estén resueltas.
- F, G y H dependen de lo que salga en las mediciones de las fases 4 y 6. Se reescriben con esos datos antes de pasarlas a revisión.
