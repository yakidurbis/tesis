# CHANGES

## 2026-05-14 — Dev branch init

Commit: `448cee0^..HEAD` (from `main` → new `dev` branch)

### Resumen

Reestructuración mayor del proyecto: expansión del motor de auditoría,
implementación de detección de configuration drift, persistencia en base de
datos, framework de tests, y documentación actualizada.

### Cambios realizados

#### core/checks.py — 5 tipos de check

Reescrito con arquitectura extensible. Nuevos tipos:

- **FileParameterCheck** (existente, mejorado) — key/value en archivos planos.
  Parseo robusto ignorando comentarios y blanks.
- **FileContentCheck** (nuevo) — búsqueda de patrones regex en archivos.
  Soporta `should_match` para verificar presencia/ausencia.
- **ServiceStatusCheck** (nuevo) — verifica estado de servicios systemd
  (`is-active`, `is-enabled`) mediante subprocess.
- **FilePermissionCheck** (nuevo) — verifica modo (octal), owner y group
  de archivos usando stat + pwd/grp.
- **KernelParameterCheck** (nuevo) — lee parámetros del kernel vía `sysctl -n`.

#### core/engine.py — Factory + soporte multi-check

- Añadido `CHECK_REGISTRY` con mapeo tipo→clase.
- `_map_control_to_check()` refactorizado como factory con dispatch
  explícito por tipo de control.
- Ahora incluye `type` y descripción en los resultados.

#### core/drift.py — Detección de configuration drift (nuevo)

- `compare_runs()` — compara dos listas de resultados y retorna eventos
  de drift con severidad.
- `detect_drift()` — orquesta la comparación contra el último scan en DB,
  persistiendo eventos en `drift_events`.
- Severidades: `high` (pass→fail), `info` (fail→pass o control nuevo),
  `medium` (otros cambios).
- `_build_diff()` — genera diff legible entre resultados consecutivos.

#### core/scanner.py — CLI con persistencia y drift detection

- Nuevos flags: `--db` (persistir a SQLite), `--node` (identificador de nodo),
  `--drift` (detectar drift post-scan), `--verbose`/`-v`.
- Usa `platform.node()` en vez de `os.uname()` (cross-platform).
- Flujo: escanea → persiste → detecta drift.

#### config/policy_schema.json — Validación multi-tipo

- Schema actualizado con `oneOf` para validar cada tipo de control
  (`file_parameter`, `file_content`, `service_status`,
  `file_permission`, `kernel_parameter`).
- Cada variante requiere sus campos específicos.

#### config/cis_v1.json — 14 controles CIS

Expandido de 1 a 14 controles:

| ID     | Tipo              | Descripción |
|--------|-------------------|-------------|
| 5.2.10 | file_parameter    | Deshabilitar root SSH |
| 5.2.1  | file_parameter    | SSH Protocol 2 |
| 5.2.2  | file_parameter    | SSH LogLevel INFO |
| 5.2.6  | file_parameter    | X11Forwarding no |
| 1.1.9  | file_permission   | /etc/passwd 644 root:root |
| 1.1.10 | file_permission   | /etc/shadow 640 root:shadow |
| 1.1.11 | file_permission   | /etc/group 644 root:root |
| 3.1.1  | kernel_parameter  | net.ipv4.ip_forward = 0 |
| 3.1.2  | kernel_parameter  | send_redirects deshabilitado |
| 3.1.3  | kernel_parameter  | accept_redirects deshabilitado |
| 2.1.1  | service_status    | cron active + enabled |
| 2.1.2  | service_status    | rsyslog active + enabled |
| 2.1.3  | service_status    | sshd active + enabled |
| 1.2.1  | file_content      | security.ubuntu.com en sources.list |

#### controller/db.py — Persistencia de scan results

- Nueva tabla `scan_results` con columnas: run_id, node, control_id,
  control_type, description, status, detail_json, policy_version.
- Nuevas funciones: `insert_scan_result()`, `query_scan_results()`,
  `get_latest_run_ids()`, `generate_run_id()`.
- `init_db()` ahora crea automáticamente el directorio de la DB.
- Migrado a sintaxis SQLAlchemy 2.x (`select()` sin listas, `r._asdict()`).

#### tests/ — Suite de tests (nuevo)

42 tests, 40 pasan (2 se skippean en Windows por dependencias Unix):

- **test_checks.py** — tests unitarios de cada check:
  - FileParameterCheck: parseo, compliant, non-compliant, file not found.
  - FileContentCheck: pattern found/not found, regex, should_match.
  - ServiceStatusCheck: mocks de subprocess para states.
  - FilePermissionCheck: mock de stat/pwd/grp (skipped en Windows).
  - KernelParameterCheck: mocks de sysctl.

- **test_engine.py** — tests del motor:
  - ConfigLoader: policy válida, inválida, archivo faltante.
  - CHECK_REGISTRY: tipos registrados correctamente.
  - ScannerEngine: mapeo de cada tipo de control, run con errores.

- **test_drift.py** — tests de drift:
  - _build_diff: cambios de key, sin cambios, fallback a status.
  - _severity_for: pass→fail, fail→pass, error, otros.
  - compare_runs: sin cambios, drift detectado, remediación,
    control nuevo, múltiples cambios.

#### requirements.txt

Añadidas dependencias de desarrollo: `pytest>=7.0`, `pytest-mock>=3.10`.

#### README.md — Documentación actualizada

- Roadmap corregido reflejando el estado real (items marcados como
  completados).
- Añadida sección de tipos de control soportados.
- Documentados flags `--db`, `--node`, `--drift`.
- Añadida sección de API REST.
- Estructura del proyecto actualizada.

## 2026-05-14 — Structured JSON logging

Commit: `10152fa`

### Resumen

Implementación de logging estructurado en formato JSON para todos los módulos
del proyecto, reemplazando el formato de texto plano anterior.

### Cambios realizados

#### core/log.py — Módulo de logging estructurado (nuevo)

- `JsonFormatter`: convierte cada registro de log a una línea JSON con campos:
  `timestamp` (ISO 8601 UTC), `level`, `logger`, `message`, `module`, `line`.
- `setup_logging(name, verbose)`: factory que crea y configura un logger
  con el formateador JSON.
- Soporta campos adicionales vía `extra={...}` en cada llamada de log.
- Los valores `None` se omiten automáticamente del JSON de salida.

#### core/scanner.py

- Reemplazado `setup_logging()` local por `core.log.setup_logging()`.
- Logs ahora incluyen contexto estructurado: `run_id`, `count`, `path`, `node`.
- Eliminada dependencia directa del módulo `logging`.

#### core/engine.py

- Log de errores ahora incluye `control_id` y `control_type` como campos JSON.

#### core/drift.py

- Logs reescritos con `extra=` para incluir `control_id`, `old_status`,
  `new_status`, `severity`, `node` como datos estructurados.

#### README.md

- Marcado `[x] Logging estructurado (JSON)` en Fase 2 del roadmap.
