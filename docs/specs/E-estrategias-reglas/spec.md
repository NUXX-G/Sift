# Spec: Estrategias por reglas

## Metadatos

| Campo   | Valor |
|---------|-------|
| Feature | Estrategias por reglas |
| Estado  | En revisión |
| Versión | 0.9 |

## Contexto

Las salidas de herramientas son la mayor parte del contexto de un agente, y gran parte ya no sirve: logs enormes, salidas repetidas, lecturas de ficheros que luego cambiaron o salidas de hace muchos turnos. Esta feature añade cuatro estrategias baratas, deterministas y sin llamar a ningún modelo, que reemplazan ese contenido por marcadores cortos. Se pueden combinar. Son la primera cosa a medir contra `ninguna`, y la de enmascarar es la referencia que cualquier técnica más lista tiene que batir.

**Historia de usuario:** como usuario de un agente, quiero que Sift quite del contexto las salidas que ya no aportan, para gastar menos tokens sin que el agente falle más.

### Definiciones comunes

- **Estimación de tokens:** la de la feature C.
- **Texto de un mensaje:** si `content` es una cadena, esa cadena; si es una lista de partes, la concatenación de las partes de tipo `text`.
- **Nombre de herramienta de un mensaje `tool`:** el `function.name` de la llamada cuyo `id` coincide con su `tool_call_id` (feature C, RF-03), o `desconocida`.
- **Mensajes protegidos:** todos los `system`, el último `user` y los últimos `estrategia.ventana_protegida` mensajes de la lista (por defecto 6).
- **Candidatos:** los mensajes `tool` no protegidos cuyo texto no empiece por `[sift:`.
- **Turnos de antigüedad de un mensaje:** número de mensajes `assistant` que hay después de él en la lista.
- **Reemplazar:** cambiar el `content` del mensaje por el texto nuevo (una cadena), sin tocar `role`, `tool_call_id` ni ningún otro campo.

## Requisitos funcionales

### Comunes

- RF-01: El sistema deberá ofrecer las estrategias `recortar`, `deduplicar`, `obsoletos` y `enmascarar`, además de `ninguna`.
- RF-02: El sistema deberá aceptar combinaciones con `+` (por ejemplo `recortar+enmascarar`), que se aplican en el orden escrito, y el nombre `reglas` como atajo de `obsoletos+deduplicar+recortar+enmascarar`.
- RF-03: Cada estrategia deberá recibir la lista de mensajes y la configuración y devolver una lista nueva con los mismos mensajes, en el mismo orden, en la que solo puede haber cambiado el `content` de los candidatos. No deberá modificar la lista recibida.
- RF-04: Mientras la estimación total de los mensajes sea menor que `estrategia.umbral_activacion` (por defecto 0), el sistema no deberá aplicar ninguna estrategia.
- RF-05: El sistema deberá contar cuántos mensajes cambió cada estrategia y pasarlo al registro (`mensajes_modificados` de la feature C).

### recortar

- RF-06: Para cada candidato cuyo texto supere `recortar.umbral_tokens` (por defecto 1000), el sistema deberá partir el texto en líneas por `\n` y quedarse con las `lineas_inicio` primeras (por defecto 40), las `lineas_final` últimas (por defecto 40) y, de las líneas intermedias, como mucho las `max_lineas_patron` primeras (por defecto 60) que contengan alguno de los `patrones` (expresiones regulares sin distinguir mayúsculas; por defecto `error`, `fail`, `exception`, `traceback`, `assert`, `warning`).
- RF-07: Si se conserva alguna línea intermedia, el texto nuevo deberá ser, separado por `\n`: las líneas del inicio, la línea `[sift: se omitieron <O> de <M> líneas intermedias; se conservan <R> que parecen errores]`, las líneas conservadas en su orden original, la línea `[sift: fin del recorte]` y las líneas del final. `M` es el número de líneas intermedias, `R` el de conservadas y `O` = `M` − `R`.
- RF-08: Si no se conserva ninguna línea intermedia, el texto nuevo deberá ser: las líneas del inicio, la línea `[sift: se omitieron <M> líneas]` y las líneas del final.
- RF-09: Si el texto supera el umbral pero tiene `lineas_inicio + lineas_final` líneas o menos, el sistema deberá recortar por caracteres: los `C` primeros caracteres, la línea `[sift: se omitieron <N> caracteres]` y los `C` últimos, con `C` = `umbral_tokens × caracteres_por_token ÷ 2` redondeado hacia abajo y `N` los caracteres quitados.

### deduplicar

- RF-10: Para cada grupo de candidatos con el mismo texto (comparado sin espacios al principio ni al final) y con al menos `deduplicar.minimo_tokens` tokens (por defecto 200), el sistema deberá reemplazar todos menos el último de la lista por `[sift: salida idéntica a otra posterior de <nombre>]`. El último del grupo se mira entre todos los mensajes `tool`, aunque esté protegido.

### obsoletos

- RF-11: El sistema deberá considerar **lectura** cada llamada a herramienta cuyo nombre esté en `obsoletos.herramientas_lectura` y **escritura** cada llamada cuyo nombre esté en `obsoletos.herramientas_escritura`. La ruta de una llamada es el valor del primer argumento de `obsoletos.argumentos_ruta` que exista en sus argumentos (JSON).
- RF-12: Para cada candidato que responde a una lectura de la ruta `P`, si en un mensaje `assistant` posterior hay otra lectura o una escritura de la misma ruta `P` (comparación exacta de cadenas), el sistema deberá reemplazarlo por `[sift: contenido de <P> obsoleto; el fichero se volvió a leer o se modificó después]`.

### enmascarar

- RF-13: Para cada candidato con `enmascarar.turnos` turnos de antigüedad o más (por defecto 8), el sistema deberá reemplazarlo por `[sift: salida de <nombre> omitida (~<N> tokens); vuelve a ejecutar la herramienta si la necesitas]`, con `N` la estimación de su texto original.

## Requisitos no funcionales

- RNF-01: Todas las estrategias son deterministas: la misma entrada y la misma configuración dan exactamente la misma salida.
- RNF-02: Todas son idempotentes: aplicar una estrategia dos veces da lo mismo que aplicarla una.
- RNF-03: Ninguna hace red, lee ficheros ni consulta la hora.
- RNF-04: Ninguna tarda más de 50 ms con 200 mensajes y 2 MB de texto en total en el portátil de desarrollo (se mide, no se testea).

## Criterios de aceptación

- AC-01: Mientras la ventana protegida sea 2, cuando se aplique `enmascarar` con `turnos` = 1 a `[system, user, assistant(llama a bash), tool(salida de bash), assistant, user]`, el sistema deberá reemplazar solo el mensaje `tool` por `[sift: salida de bash omitida (~<N> tokens); vuelve a ejecutar la herramienta si la necesitas]` y dejar el resto igual.
- AC-02: Cuando se aplique cualquier estrategia, los mensajes `system`, el último `user` y los de la ventana protegida deberán salir idénticos.
- AC-03: Mientras `lineas_inicio` = 2, `lineas_final` = 2 y `umbral_tokens` = 10, cuando se aplique `recortar` a una salida de 10 líneas `L1` … `L10` de 100 caracteres cada una, donde solo `L5` contiene «Error», el texto nuevo deberá ser `L1\nL2\n[sift: se omitieron 5 de 6 líneas intermedias; se conservan 1 que parecen errores]\nL5\n[sift: fin del recorte]\nL9\nL10` (cada `Lk` es la línea completa).
- AC-04: Con la misma configuración, cuando ninguna línea intermedia contenga un patrón, el texto nuevo deberá ser `L1\nL2\n[sift: se omitieron 6 líneas]\nL9\nL10`.
- AC-05: Mientras `minimo_tokens` = 1, cuando haya tres mensajes `tool` candidatos de `bash` con el mismo texto, el sistema deberá reemplazar los dos primeros por `[sift: salida idéntica a otra posterior de bash]` y dejar el tercero.
- AC-06: Cuando haya una lectura de `src/a.py` con su respuesta y, después, una llamada `edit` sobre `src/a.py`, `obsoletos` deberá reemplazar la respuesta de la lectura por `[sift: contenido de src/a.py obsoleto; el fichero se volvió a leer o se modificó después]`.
- AC-07: Cuando haya una lectura de `src/a.py` y, después, una escritura de `src/b.py`, `obsoletos` no deberá cambiar nada.
- AC-08: Cuando se aplique `recortar+enmascarar` a una lista, el resultado deberá ser igual que aplicar `recortar` y, al resultado, `enmascarar`.
- AC-09: Cuando se aplique una estrategia dos veces seguidas, el segundo resultado deberá ser igual al primero.
- AC-10: Mientras `umbral_activacion` sea 100000, cuando llegue una lista estimada en 5000 tokens, `reglas` deberá devolverla sin cambios.
- AC-11: Mientras el proxy use `reglas`, cuando el agente mande una petición, el upstream falso deberá recibir los mensajes ya transformados y el registro deberá tener `tokens_salida_estimados` menor o igual que `tokens_entrada_estimados` y `mensajes_modificados` con una clave por estrategia.
- AC-12: Cuando un candidato tenga como `content` una lista de partes `text`, la estrategia deberá trabajar con su texto concatenado y, si lo reemplaza, dejar `content` como cadena.

## Edge cases y comportamiento ante errores

- EC-01: Si una estrategia lanza un error inesperado, entonces el proxy deberá mandar los mensajes originales sin ninguna estrategia y anotar el error en `error_estrategia` del registro (constitución, fallo seguro).
- EC-02: Si los argumentos de una llamada no son JSON válido o no tienen ningún argumento de ruta, entonces `obsoletos` deberá ignorar esa llamada.
- EC-03: Si el texto recortado no es más corto que el original, entonces `recortar` no deberá cambiar ese mensaje.
- EC-04: Si un candidato tiene `content` = `null` o vacío, entonces ninguna estrategia deberá cambiarlo.
- EC-05: Si un patrón de `recortar.patrones` no es una expresión regular válida, entonces el proxy no deberá arrancar: `error: configuracion_invalida: Patrón no válido en estrategia.recortar.patrones: <patrón>` y código 2.
- EC-06: Si una combinación contiene un nombre que no existe (`recortar+magia`), entonces el proxy no deberá arrancar: `error: estrategia_desconocida: La estrategia magia no existe` y código 2.

## Dudas abiertas

- [NECESITA ACLARACIÓN] Los nombres reales de las herramientas de lectura y escritura de OpenCode y de su argumento de ruta. Los valores por defecto (`read`; `edit`, `write`, `patch`; `filePath`, `path`) son una suposición: se confirman con los registros con contenido de la fase 2 antes de aprobar esta spec.
- [NECESITA ACLARACIÓN] Si OpenCode manda las salidas de herramientas como mensajes `tool` o de otra forma. Se confirma también con la fase 2.

## Fuera de alcance

- Resumir con un modelo (feature G).
- Mantener estable el prefijo entre peticiones (feature F).
- Comprimir mensajes `user` o `assistant`.
