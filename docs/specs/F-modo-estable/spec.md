# Spec: Modo estable para la caché de prefijo

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Modo estable para la caché de prefijo |
| Estado  | Borrador |
| Versión | 0.1 |

> **Borrador, prioridad alta.** Confirmado por Fernando (14/12/2026): vLLM tiene la caché de prefijo activada y los tokens leídos de caché cuentan un 10 % en el presupuesto. Sin esta feature, las estrategias de la feature E pueden salir más caras que no comprimir. Se reescribe con los datos de las fases 4 y 6.

## Contexto

Los servidores de inferencia como vLLM reutilizan el cálculo del principio del prompt cuando es idéntico al de la petición anterior (caché de prefijo). Las estrategias de la feature E reescriben mensajes antiguos y, como un mensaje que antes estaba entero ahora aparece recortado (o al revés), el prefijo cambia de una petición a la siguiente y la caché deja de servir. Resultado posible: menos tokens, pero **más lento**. Esta feature hace que la compresión sea **por bloques y congelada**: se comprime de golpe cuando el contexto crece mucho, y lo ya comprimido se manda siempre igual en las peticiones siguientes.

**Historia de usuario:** como usuario de un agente, quiero que la compresión no rompa la caché del servidor, para no perder en velocidad lo que gano en tokens.

## Requisitos funcionales (borrador)

- RF-01: El sistema deberá recordar, por `conversacion` (feature C), la última lista de mensajes que mandó al servidor y la lista original de la que salió.
- RF-02: Cuando llegue una petición cuyos primeros mensajes coinciden con la lista original recordada, el sistema deberá mandar para esa parte exactamente los mismos mensajes comprimidos que la vez anterior, y añadir los nuevos sin comprimir.
- RF-03: Cuando la estimación de lo que se va a mandar supere `estable.umbral_recompactacion`, el sistema deberá volver a aplicar la estrategia a toda la lista y congelar el resultado.
- RF-04: El sistema deberá olvidar las conversaciones sin peticiones en `estable.olvidar_tras_min` minutos.
- RF-05: El registro deberá indicar en cada petición si hubo recompactación.

## Cómo se medirá

- Mismo benchmark que E: `reglas` frente a `reglas` con modo estable, comparando `prompt_tokens`, `cached_tokens`, `ttft_ms` y tasa de éxito.

## Dudas abiertas

- Resuelto: sí tiene caché de prefijo y devuelve `cached_tokens` dentro de `prompt_tokens`. Va por bloques y es compartida entre usuarios, así que el acierto nunca será del 100 %.
- [NECESITA ACLARACIÓN] Valores de `umbral_recompactacion` a probar: se eligen con los datos de la fase 2.

## Fuera de alcance

- Persistir la memoria de conversaciones entre reinicios del proxy.
