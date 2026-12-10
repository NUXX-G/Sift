# PRD: Sift

## Problema

Cuando un agente de programación (OpenCode, Aider, Claude Code…) trabaja en una tarea larga, el contexto que manda al modelo en cada turno se llena sobre todo de salidas de herramientas: logs de tests de miles de líneas, el mismo fichero leído varias veces, versiones de ficheros que ya se editaron o salidas de `ls` y `grep` que ya no sirven para nada.

Con un modelo local mediano eso duele el doble:

- El modelo **rinde peor** con contextos largos: se pierde en lo que queda en medio y se olvida de lo importante.
- Cada petición **tarda más**, porque procesar el prompt cuesta tiempo aunque la respuesta sea corta.
- Se **gasta presupuesto**: en la DGX Spark del centro hay un límite de tokens por ventana de tiempo, y cada turno del agente reenvía todo el historial.

## Usuarios

- **Quien usa un agente contra un modelo local o con límite de tokens** (empezando por el autor, en clase): quiere que el agente haga lo mismo gastando menos tokens y tardando menos, sin cambiar de herramienta.
- **Quien quiere evaluar técnicas de gestión de contexto**: quiere comparar estrategias con datos reales en las mismas tareas y con el mismo modelo.

## Alcance

- Un **proxy** compatible con la API de chat de OpenAI que se coloca entre el agente y el servidor del modelo, sin que el agente tenga que cambiar nada salvo la URL.
- Un **registro** de cada petición con el desglose de tokens (por rol y por herramienta), el uso real que devuelve el servidor y las latencias.
- **Estrategias de compresión** que se pueden combinar: recortar salidas largas, quitar duplicados, quitar lecturas obsoletas, enmascarar salidas viejas y resumir con un modelo.
- Un **benchmark** reproducible y reanudable que lanza el agente en un conjunto fijo de tareas con tests, con y sin compresión, y mide tasa de acierto, tokens, tiempo y uso de la caché.
- Un **upstream falso** para desarrollar y probar todo sin gastar ni un token del modelo real.

## Fuera de alcance

- Entrenar o afinar modelos.
- Servir modelos: Sift no sustituye a vLLM, llama.cpp ni a ningún servidor de inferencia.
- APIs que no sean la de chat compatible con OpenAI (embeddings, imágenes, audio). La API de Anthropic queda como posible ampliación futura, fuera de esta versión.
- Interfaz gráfica. Los resultados se ven en la terminal y en ficheros Markdown y JSON.
- Uso multiusuario o expuesto a internet: Sift corre en la máquina de quien lo usa.

## Cómo sabremos que funciona

- Con la estrategia `ninguna`, el agente funciona igual con Sift en medio que sin él.
- Existe al menos una estrategia que, en el benchmark, **reduce los tokens de entrada de forma clara sin bajar la tasa de acierto** frente a `ninguna`, con varias repeticiones por tarea.
- Si ninguna estrategia lo consigue, también se publica: el resultado negativo, bien medido, es un resultado.
