# Empezar (fase 0 y primera sesión)

Checklist para el primer día en clase. Tachando, que da gusto.

## Antes de abrir OpenCode

- [ ] Sube este repo a GitHub (privado hasta tener resultados, si quieres) y clónalo en el equipo de clase.
- [ ] Pregunta al profesor lo de `docs/preguntas-profesor.md` (mínimo las ⭐) y apunta las respuestas en `docs/contexto/entorno-dgx.md`.
- [ ] Crea el entorno:
  ```bash
  python -m venv .venv
  source .venv/bin/activate        # Windows: .venv\Scripts\activate
  pip install -e ".[dev]"
  python -m pytest                 # aún no hay tests: dirá «no tests ran» (código 5), es normal
  ```
- [ ] Copia la configuración local (las dos están en `.gitignore`):
  ```bash
  cp .env.example .env             # y pon tu token
  cp sift.toml.example sift.toml   # y rellena url y modelo
  ```
- [ ] Comprueba los agentes y sus permisos: `opencode debug agents`.

## Fase 1: features A, B y C

Para cada feature, en orden A → B → C, y con **una sesión nueva de OpenCode por paso** (`/new`):

1. Lee la spec (`docs/specs/<carpeta>/spec.md`). Si algo no te convence, cámbialo ahora: después cuesta más. Ya están en `Aprobada`, así que si la tocas, súbele la versión.
2. Crea la rama: `git switch -c feature/<carpeta>`.
3. `/planificar <carpeta>` → lee `plan.md` y `tasks.md`. Si te convencen, cambia su estado a `Aprobado` y haz commit.
4. `/escribir-tests <carpeta>` → comprueba que los tests fallan porque falta el código, no por un error del propio test. Commit.
5. `/implementar <carpeta> 2` (y los grupos que haya) → revisa, `python -m pytest`, commit por grupo.
6. `/validar <carpeta>` → mira la matriz de trazabilidad. Si hay huecos, vuelve al paso que toque.
7. Cambia el estado a `Implementada` en la spec y en `docs/specs/README.md`, fusiona la rama y a por la siguiente.

Pistas:

- Si el agente se lía, casi siempre es porque la spec o el plan dejan algo abierto. Arréglalo en el documento, no en el chat.
- Vigila el contador de tokens: si una ventana se está agotando, cierra el grupo de tasks en curso y para.
- Si el agente intenta llamar al modelo real desde un test, páralo: lo prohíben la constitución y `AGENTS.md`.

## Fase 2: primera medición

Con A, B y C hechas:

1. `sift servir --config sift.toml`
2. Configura OpenCode para que vaya por Sift (`docs/contexto/entorno-dgx.md`).
3. Trabaja con normalidad en otro proyecto (por ejemplo Cuco) una o dos sesiones. En una de ellas, pon `guardar_contenido = true` para ver los mensajes reales.
4. `sift informe registros/*.jsonl` y apunta el resumen en `docs/mediciones/` con la plantilla.
5. Con los mensajes guardados, resuelve las dudas de las specs D y E (nombres de herramientas, argumento de ruta, formato de las salidas) y pásalas a `Aprobada`.
6. **Borra `registros/contenido/` cuando termines**: ahí hay texto real de tus sesiones.
