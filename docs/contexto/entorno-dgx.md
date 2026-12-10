# Entorno: la DGX Spark del centro

## Lo que sabemos

- El modelo corre en una **NVIDIA DGX Spark del centro**. No es nuestra: no hay acceso de administrador ni se puede tocar la configuración del servidor.
- Se accede **con un token personal** desde OpenCode.
- Solo se puede usar **en clase y en horario de clase**.
- Cada token tiene **30 millones de tokens** de límite, que se reinician **cada 3 horas aproximadamente** (por confirmar).
- El modelo es mediano: bastante capaz, pero muy lejos de los grandes modelos de pago. Las specs tienen que ser muy concretas y los tests, el juez.

## Lo que falta saber

Las preguntas están en `docs/preguntas-profesor.md`. Cuando lleguen las respuestas, se apuntan aquí:

| Dato | Valor | Fuente |
|------|-------|--------|
| URL del endpoint (compatible con OpenAI) | pendiente | |
| Modelo (nombre, tamaño, cuantización) | pendiente | |
| Contexto máximo configurado | pendiente | |
| Servidor de inferencia y versión | pendiente | |
| Caché de prefijo activa / `cached_tokens` en `usage` | pendiente | |
| Cómo se cuentan los 30M (entrada, salida, cacheados) | pendiente | |
| Reinicio (ventana deslizante u horas fijas) | pendiente | |
| Límites de concurrencia o de peticiones por minuto | pendiente | |
| Tool calling nativo y streaming | pendiente | |
| Otros modelos expuestos | pendiente | |
| Permiso para publicar resultados | pendiente | |

## Las dos funciones de la Spark en este proyecto

Los 30M tokens se reparten entre:

1. **Construir:** el OpenCode que programa Sift gasta tokens con cada turno.
2. **Medir:** el benchmark lanza el agente muchas veces.

Por eso:

- **Los tests nunca llaman al modelo real** (constitución). Si el agente lanzara `pytest` y eso hiciera peticiones reales, cada ejecución de los tests se comería la ventana.
- **No se construye y se mide en la misma ventana** (`fases.md`).
- A partir de la fase 5, el propio OpenCode que construye puede ir por Sift, ahorrando tokens y generando datos reales de uso.

## Cuentas aproximadas del benchmark

Una tarea de agente de 40 turnos con unos 30k tokens de contexto medio son unos 1,2M tokens de entrada. Con 20 tareas × 4 estrategias × 3 repeticiones = 240 ejecuciones ≈ 290M tokens, unas **10 ventanas de 3 horas**. Con 10 tareas y 2 repeticiones baja a unas 3-4 ventanas. Conclusión: tareas cortas, pocas estrategias por ronda y benchmark reanudable. Por defecto el harness para al llegar a 25M por ventana para dejar margen al uso manual.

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

## Seguridad

- El token va en `.env` (en `.gitignore`), nunca en `sift.toml` ni en `opencode.json`.
- Lo que mandas pasa por el servidor del centro, que puede guardar registros: no uses datos personales en las tareas.
- Los resultados crudos (`resultados/`) no se suben hasta que el profesor confirme que se pueden publicar.
