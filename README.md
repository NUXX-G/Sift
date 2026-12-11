# Sift 🗜️

**Un proxy que comprime el contexto de los agentes de IA antes de que llegue al modelo, y un benchmark para demostrar si sirve de algo.**

Se pone entre tu agente (OpenCode o cualquier cliente compatible con la API de OpenAI) y el servidor del modelo, quita la paja del historial (logs de tests de 2.000 líneas, el mismo fichero leído cuatro veces, versiones viejas de ficheros ya editados) y mide si el agente sigue acertando igual gastando menos tokens.

Spoiler: todavía no lo sé. Para eso está el benchmark.

## Por qué

Un agente de programación reenvía **todo** el historial en cada turno. En una tarea larga, la mayor parte de ese historial son salidas de herramientas que ya no sirven. Con un modelo local mediano eso significa:

- **Peor calidad**: el modelo se pierde con contextos largos.
- **Más lento**: procesar el prompt cuesta tiempo en cada turno.
- **Más caro**: en mi caso, la DGX Spark del centro tiene un límite de tokens por ventana de 3 horas, compartido entre construir y medir.

Más detalle en [docs/contexto/investigacion.md](docs/contexto/investigacion.md).

## Cómo funciona

```
OpenCode ──► Sift (127.0.0.1:8787) ──► servidor del modelo (DGX Spark)
               │
               ├─ aplica la estrategia de compresión
               ├─ añade el token (el agente no lo necesita)
               └─ registra tokens, caché y latencias
```

| Estrategia | Qué hace |
|------------|----------|
| `ninguna` | Pasa todo tal cual. La línea base |
| `recortar` | Deja el principio, el final y las líneas con pinta de error de las salidas enormes |
| `deduplicar` | Si la misma salida aparece varias veces, se queda con la última |
| `obsoletos` | Quita lecturas de ficheros que luego se volvieron a leer o se editaron |
| `enmascarar` | Sustituye las salidas de hace muchos turnos por un marcador |
| `reglas` | Las cuatro anteriores, en orden |
| modo estable, resumen, `auto` | En diseño: dependen de los resultados |

### La trampa de la caché

Los servidores como vLLM reutilizan el cálculo del principio del prompt si no cambia. Si comprimes mal, mandas **menos tokens pero vas más lento**, porque rompes esa caché. Por eso Sift mide `cached_tokens` y el tiempo hasta el primer token, no solo cuántos tokens se ahorran.

## Resultados

Aún no hay números. Esta sección se rellena en las fases de medir, con todas las ejecuciones, también las que salgan mal. Metodología en [docs/contexto/metodologia.md](docs/contexto/metodologia.md).

## Construido 100% por un agente

El código de Sift lo escribe un agente (OpenCode con el modelo local de la DGX Spark del centro) siguiendo **Spec-Driven Development**. Yo escribo y apruebo las specs, los planes y los tests; el agente implementa.

- [constitution.md](constitution.md): reglas que no se negocian.
- [docs/specs/](docs/specs/README.md): una spec por feature, en notación EARS, con su plan y sus tasks.
- [docs/contexto/fases.md](docs/contexto/fases.md): el proyecto alterna fases de **construir** y de **medir**, porque el presupuesto de tokens es compartido.
- Los tests nunca llaman al modelo real: todo se prueba contra un upstream falso.

La parte interesante no es solo el proxy: es ver hasta dónde llega un modelo local mediano con buenas specs y un buen juez. El historial de commits y `docs/mediciones/` lo cuentan.

La estructura SDD (constitución, agentes `arquitecto`, `probador` e `implementador`, comandos y plantillas) parte de la plantilla del curso [fpftoro/SDD_IA_2627](https://github.com/fpftoro/SDD_IA_2627).

## Uso

> Disponible cuando estén implementadas las features A, B y C.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env                 # tu token
cp sift.toml.example sift.toml   # URL y modelo del servidor

sift servir --config sift.toml   # proxy en http://127.0.0.1:8787
sift informe registros/*.jsonl     # en qué se te va el contexto
sift bench --salida resultados/ronda1 --estrategias ninguna,reglas --repeticiones 2
sift bench-informe resultados/ronda1
```

## Estado

| Feature | Estado |
|---------|--------|
| A · Upstream falso | ✅ Implementada |
| B · Proxy transparente | 🔜 Aprobada |
| C · Registro de tokens | 🔜 Aprobada |
| D · Harness de benchmark | 👀 En revisión |
| E · Estrategias por reglas | 👀 En revisión |
| F · Modo estable | 📝 Borrador |
| G · Resumen con un modelo | 📝 Borrador |
| H · Política adaptativa | 📝 Borrador |

El índice al día está en [docs/specs/README.md](docs/specs/README.md).

## Estructura

```
├── constitution.md        reglas del proyecto
├── AGENTS.md              guía para el agente
├── opencode.json          configuración y permisos de OpenCode
├── .opencode/             agentes (arquitecto, probador, implementador) y comandos
├── docs/
│   ├── prd.md             qué problema resuelve
│   ├── EMPEZAR.md         checklist para arrancar
│   ├── preguntas-profesor.md
│   ├── contexto/          investigación, entorno, fases y metodología
│   ├── specs/             una carpeta por feature
│   ├── plantillas/        spec, plan y tasks
│   └── mediciones/        resumen de cada ronda de medición
├── bench/                 plantilla de OpenCode para el benchmark
├── tareas/                tareas del benchmark (el juez)
├── src/sift/            código
└── tests/                 tests
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
