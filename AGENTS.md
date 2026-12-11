# AGENTS.md

Sift es un proxy compatible con la API de OpenAI que se pone entre un agente (OpenCode) y el servidor del modelo, comprime el contexto antes de mandarlo y mide si el agente sigue acertando igual con menos tokens. Los principios están en `constitution.md`, el porqué del producto en `docs/prd.md` y el contexto técnico en `docs/contexto/`.

## Al empezar una sesión

- Lee `docs/specs/README.md` para saber qué features están hechas y cuál toca.
- Si vas a planificar, lee también `docs/contexto/investigacion.md` y `docs/contexto/entorno-dgx.md`.

## Comandos

- Crear el entorno: `python -m venv .venv` y activarlo (`source .venv/bin/activate` en Linux/macOS, `.venv\Scripts\activate` en Windows).
- Instalar dependencias: `pip install -e ".[dev]"`
- Tests: `python -m pytest`  ← el mismo que figura en `constitution.md`
- Arrancar el proxy (cuando exista la feature B): `sift servir --config sift.toml`
- Arrancar el upstream falso (cuando exista la feature A): `sift falso --guion <fichero.json>`

## Estructura

- `src/sift/`: código. Organízalo por capas (`entrada/`, `logica/`, `infra/`) según decida el plan de cada feature.
- `tests/`: tests con pytest. Los guiones de ejemplo del upstream falso que usen los tests van en `tests/datos/`.
- `tareas/`: tareas del benchmark. **Son el juez: no se modifican nunca desde una feature.**
- `docs/specs/<letra>-<nombre>/`: `spec.md`, `plan.md` y `tasks.md` de cada feature.
- `docs/plantillas/`: plantillas de spec, plan y tasks.
- `docs/contexto/`: investigación, entorno de la DGX Spark, fases y metodología de medición.
- `docs/mediciones/`: resumen de cada ronda de medición (lo escribe una persona).

## Flujo

- Spec aprobada → `/planificar` → `/escribir-tests` → `/implementar` → `/validar`.
- Una feature por rama: `feature/<carpeta>`.
- El proyecto alterna **fases de construir** y **fases de medir** (`docs/contexto/fases.md`). En una fase de medir no se toca código.

## Prohibiciones

- No llames al modelo real desde ningún test ni script de desarrollo: usa el upstream falso.
- No escribas el token, ni uno de ejemplo que parezca real, en ningún fichero.
- No añadas dependencias sin consultarlo (no edites `pyproject.toml`).
- No modifiques una spec aprobada: propón el cambio.
- No cambies el estado de una spec ni del índice: lo cambia una persona.
- No modifiques los tests para que pasen.
- No modifiques nada dentro de `tareas/`.
- No parchees librerías (monkey-patching) ni en src/ ni en tests/.
- Los tests no acceden a atributos privados (que empiezan por _) de otros módulos.
- No crees scripts auxiliares para escribir ficheros: edita los ficheros directamente.
- Si un test parece mal escrito, para y explícalo. Nunca adaptes el código a un test incorrecto.
