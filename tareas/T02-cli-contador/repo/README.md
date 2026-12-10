# contar

Pequeña CLI que cuenta cosas de un fichero de texto.

## Uso

```
python contar.py <fichero> [--lineas] [--caracteres]
```

- Sin opciones, escribe el número de palabras: `palabras: <n>`.
- `--lineas` escribe además el número de líneas en una línea aparte: `lineas: <n>`. Un fichero vacío tiene 0 líneas. Si el fichero no termina en salto de línea, la última línea cuenta igual.
- `--caracteres` escribe además el número de caracteres, sin contar los saltos de línea: `caracteres: <n>`.
- El orden de salida es siempre: palabras, lineas, caracteres (solo las que se pidan, más palabras, que sale siempre).
- Si el fichero no existe, escribe en la salida de error `error: no existe <fichero>` y sale con código 1.

Las funciones de conteo viven en `contador.py`; `contar.py` solo lee los argumentos y escribe la salida.
