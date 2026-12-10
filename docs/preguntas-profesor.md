# Preguntas para el profesor sobre la DGX Spark

Ordenadas por importancia. Las marcadas con ⭐ son imprescindibles para empezar. Cuando tengas las respuestas, apúntalas en `docs/contexto/entorno-dgx.md`.

1. ⭐ **¿Qué modelo es exactamente?** Nombre, tamaño, cuantización y contexto máximo configurado.
2. ⭐ **¿Cuál es la URL del endpoint y es compatible con la API de OpenAI** (`/v1/chat/completions`)?
3. **¿Qué servidor de inferencia usa?** vLLM, llama.cpp, Ollama, SGLang… y la versión si puede ser.
4. ⭐ **¿Tiene activada la caché de prefijo?** ¿La respuesta trae `cached_tokens` en `usage`?
5. ⭐ **¿Cómo se cuentan los 30M tokens?** ¿Entrada + salida? ¿Los tokens cacheados cuentan igual? ¿Se reinicia cada 3 horas en ventana deslizante o a horas fijas?
6. ⭐ **¿Soporta tool calling nativo y streaming?**
7. **¿Hay límite de peticiones simultáneas o por minuto** con cada token?
8. **¿Hay otros modelos expuestos?** Uno pequeño para resumir o uno de embeddings.
9. **¿Puedo lanzar benchmarks largos** (1-2 horas seguidas, una petición cada vez) sin perjudicar a los demás? ¿Hay alguna franja más tranquila?
10. **¿Se va a cambiar el modelo o la configuración durante el curso?**
11. **¿Hay un endpoint de métricas de solo lectura** (por ejemplo `/metrics` de vLLM)?
12. **¿Se guardan registros de los prompts y quién los ve?**
13. ⭐ **¿Puedo publicar los resultados en un repositorio público** de GitHub mencionando la infraestructura del centro?
