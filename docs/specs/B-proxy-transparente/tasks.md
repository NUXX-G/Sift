# Tasks: Proxy transparente

| Campo   | Valor |
|---------|-------|
| Feature | Proxy transparente |
| Plan    | plan.md |
| Estado  | Aprobadas · Aprobadas |

## Grupo 1 · Tests de la feature

- [ ] T-01: Tests de lectura y validación de configuración (TOML + CLI)
  - Fichero: `tests/test_B_config.py`
  - Cubre: EC-09, EC-10, EC-08, RF-11 (config por defecto)
  - Terminada cuando: los tests existen y fallan por el motivo correcto (SystemExit(2), SystemExit(2), SystemExit(2), stdout contiene línea de inicio)

- [ ] T-02: Tests de la estrategia `ninguna` y punto de carga
  - Fichero: `tests/test_B_estrategia.py`
  - Cubre: RF-10, EC-08
  - Terminada cuando: los tests existen y fallan por el motivo correcto (`pasaje_mensuras` devuelve lista idéntica, `cargar("desconocida")` lanza SystemExit(2))

- [ ] T-03: Tests del cliente HTTP del upstream
  - Fichero: `tests/test_B_upstream_client.py`
  - Cubre: EC-02, EC-03, RNF-04
  - Terminada cuando: los tests existen y fallan por el motivo correcto (ConnectError → 502, ConnectTimeout → 504, inyección con ASGITransport)

- [ ] T-04: Tests HTTP del proxy sin streaming
  - Fichero: `tests/test_B_proxy_app.py`
  - Cubre: RF-01, RF-02, RF-03, RF-04, RF-05, RF-07, RF-08, RF-09, AC-01, AC-02, AC-03, AC-06, AC-07, AC-08, AC-09, EC-01, EC-02, EC-04, EC-05, EC-07
  - Terminada cuando: los tests existen y fallan por el motivo correcto (todos los valores exactos: códigos de estado, body JSON, cabeceras)

- [ ] T-05: Tests de streaming del proxy
  - Fichero: `tests/test_B_proxy_streaming.py`
  - Cubre: RF-06, RF-12, AC-04, AC-05, EC-06
  - Terminada cuando: los tests existen y fallan por el motivo correcto (eventos SSE, [DONE], cancelación, corte de conexión)

- [ ] T-06: Tests de la CLI `sift servir`
  - Fichero: `tests/test_B_proxy_cli.py`
  - Cubre: RF-11, RNF-02, EC-01, EC-08, EC-09, EC-10
  - Terminada cuando: los tests existen y fallan por el motivo correcto (stdout, exit code, stderr)

## Grupo 2 · Config y validación (D-03, D-01, D-15)

- [ ] T-02: `config.py` — lectura de TOML, fusión con CLI, validación
  - Ficheros: `src/sift/config.py`
  - Depende de: T-01
  - Terminada cuando: los tests de T-01 pasan

## Grupo 3 · Estrategia `ninguna` y punto de extensión (D-04, D-05)

- [ ] T-03: `estrategia_ninguna.py` y `estrategia.py` — pasaje de mensajes y carga por nombre
  - Ficheros: `src/sift/estrategia_ninguna.py`, `src/sift/estrategia.py`
  - Depende de: T-02
  - Terminada cuando: los tests de T-02 pasan

## Grupo 4 · Cliente HTTP del upstream (D-02, D-07, D-08)

- [ ] T-04: `upstream_client.py` — envío de peticiones y streaming
  - Ficheros: `src/sift/upstream_client.py`
  - Depende de: T-03
  - Terminada cuando: los tests de T-03 pasan

## Grupo 5 · Aplicación FastAPI del proxy (D-06, D-09, D-10, D-12, D-13)

- [ ] T-05: `proxy_app.py` — rutas `/v1/chat/completions`, `/v1/models`, `/_sift/salud`, handler 404
  - Ficheros: `src/sift/proxy_app.py`
  - Depende de: T-04
  - Terminada cuando: los tests de T-04 y T-05 pasan

## Grupo 6 · CLI `sift servir` (D-11, D-14)

- [ ] T-06: `cli.py` — implementar `_cmd_servir`, `main()`, subcomando `servir`
  - Ficheros: `src/sift/cli.py`
  - Depende de: T-05, T-04, T-03, T-02
  - Terminada cuando: los tests de T-06 pasan

## Grupo 7 · Punto de entrada y archivos adicionales (D-14, RNF-01)

- [ ] T-07: `__main__.py`, `.gitignore` para `registros/`, `resultados/`, `.env`, `sift.toml`
  - Ficheros: `src/sift/__main__.py`, `.gitignore`
  - Depende de: T-06
  - Terminada cuando: `python -m sift servir` funciona sin errores, ficheros de datos están en `.gitignore`

## Grupo 8 · Validación final

- [ ] T-08: Ejecutar `python -m pytest` completo, verificar que todo pasa y no hay regresiones en feature A
  - Ficheros: todos los tests
  - Depende de: T-07
  - Terminada cuando: `python -m pytest` en verde y feature A sigue pasando

> Punto de control: revisar los cambios, ejecutar los tests y hacer commit.
