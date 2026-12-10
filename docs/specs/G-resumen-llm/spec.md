# Spec: Resumen con un modelo

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Resumen con un modelo |
| Estado  | Borrador |
| Versión | 0.1 |

> **Borrador.** Se reescribe después de la fase 6. Solo merece la pena si `reglas` deja margen de mejora: si enmascarar ya iguala la tasa de éxito de `ninguna` con mucho ahorro, esta feature tiene que demostrar algo más.

## Contexto

Las reglas tiran contenido. Un resumen hecho por un modelo puede conservar lo importante de los turnos antiguos (qué se probó, qué falló, qué decisiones se tomaron) en mucho menos espacio. A cambio, cuesta una llamada extra al modelo, que **también gasta tokens y tiempo** y hay que contarla en el benchmark para que la comparación sea honesta.

**Historia de usuario:** como usuario de un agente, quiero que los turnos antiguos se resuman en lugar de borrarse, para que el agente no pierda el hilo en tareas largas.

## Requisitos funcionales (borrador)

- RF-01: Cuando la estimación supere `resumen.umbral_tokens`, el sistema deberá sustituir el bloque de mensajes más antiguo que no esté protegido por un único mensaje `user` con el texto `[sift: resumen de la conversación anterior]` seguido del resumen.
- RF-02: El bloque nunca deberá separar un mensaje `assistant` con `tool_calls` de los mensajes `tool` que le responden.
- RF-03: El resumen deberá pedirse al modelo configurado en `resumen.url` y `resumen.modelo` (puede ser el mismo servidor o un modelo pequeño en el portátil) con un prompt fijo que forma parte de esta spec.
- RF-04: El sistema deberá guardar el resumen por `conversacion` y reutilizarlo mientras no cambie el bloque (combinable con la feature F).
- RF-05: El registro deberá incluir los tokens de entrada y salida gastados en resúmenes, y el benchmark deberá sumarlos al coste de la ejecución.
- RF-06: Si la llamada de resumen falla, el sistema deberá aplicar `enmascarar` como alternativa y anotarlo.

## Prompt de resumen (a fijar)

Pendiente. Debe pedir, en pocas líneas: objetivo de la tarea, ficheros tocados, qué se ha probado y con qué resultado, errores pendientes y próximo paso.

## Dudas abiertas

- [NECESITA ACLARACIÓN] ¿Hay un modelo pequeño expuesto en el servidor del centro, o se usa uno local en el portátil?

## Fuera de alcance

- Compresión a nivel de token (estilo LLMLingua).
