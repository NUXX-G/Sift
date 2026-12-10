# Tareas del benchmark

Cada carpeta es una tarea que el agente tiene que resolver. **Las tareas son el juez**: ningún agente las modifica (lo prohíbe `AGENTS.md`), y si una tarea cambia, cambia su `id`.

El formato está en la spec D (`docs/specs/D-harness-benchmark/spec.md`):

```
tareas/<id>/
├── tarea.toml        # id, titulo, prompt, comando_verificacion, timeout_verificacion_s, etiquetas
├── repo/             # proyecto inicial que recibe el agente
└── verificacion/     # (opcional) ficheros que se copian encima antes de verificar
```

## Tareas incluidas

| id | Qué pide | Por qué está |
|----|----------|--------------|
| `T01-bug-fechas` | Corregir dos bugs en funciones de fechas | Tarea corta: comprueba que el circuito funciona |
| `T02-cli-contador` | Añadir dos opciones a una CLI siguiendo su README | Obliga a leer y editar varios ficheros |
| `T03-precios-log-largo` | Corregir el parseo de precios con una batería grande de tests | La salida de `pytest` es enorme: es donde `recortar` debería lucirse |

## Criterios para añadir más

La meta es llegar a **10-20 tareas** antes de la fase 4. Una buena tarea:

- Se verifica con un comando que sale con 0 solo si está bien resuelta, y sus tests originales van en `verificacion/`.
- Se puede resolver en 10-40 turnos de agente: ni trivial ni eterna.
- Genera contexto de verdad: leer varios ficheros, ejecutar tests varias veces, salidas largas.
- No depende de internet ni de instalar nada fuera de la librería estándar y `pytest`.
- Está en Python (o en lo que el agente del centro maneje bien) y no tiene datos personales.
- Mezcla tipos: bugs, features pequeñas, refactors, tareas con logs largos y tareas que obligan a releer ficheros que cambian.

Antes de añadir una tarea, comprueba a mano que su verificación **falla** con el `repo/` tal cual y **pasa** con una solución correcta.
