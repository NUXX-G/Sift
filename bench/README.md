# bench/

`opencode.plantilla.json` es la configuración de OpenCode que el harness (feature D) escribe en la carpeta de cada ejecución. El harness solo sustituye `{url_proxy}` y `{modelo}`.

**Antes de la fase 4, revísala a mano** con la versión de OpenCode del centro:

1. Que el formato del proveedor es el correcto para esa versión (`opencode --version` y su documentación).
2. Que `opencode run --model sift/<modelo> "di hola"` funciona sin interacción en una carpeta con esta configuración.
3. Qué permisos hay que añadir para que el agente edite ficheros y ejecute comandos sin pararse a preguntar. Ojo: en las ejecuciones del benchmark el agente trabaja en una carpeta temporal desechable, pero aun así no le des permiso fuera de ella.
4. Si OpenCode compacta el contexto por su cuenta, cómo se desactiva aquí (o apúntalo en la metodología si no se puede).

Lo que descubras va a las dudas abiertas de la spec D.
