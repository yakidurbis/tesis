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

## 2026-05-14 — Motor de remediación automática

Commit: `2ba22b0`

### Resumen

Implementación del motor de remediación automática que ejecuta roles Ansible
para corregir controles CIS con estado `fail`, cerrando el ciclo
escanear → detectar → corregir.

### Cambios realizados

#### core/remediation.py — Motor de remediación (nuevo)

- `_group_failing_controls()`: filtra resultados con `status: fail`, los agrupa
  por `remediation.role` definido en la política.
- `remediate()`: para cada rol único ejecuta el playbook de Ansible con
  `target_role=<rol>`. Soporta dry-run, inventory personalizado y logging
  estructurado.
- Retorna resumen con `total`, `remediated`, `failed`, `skipped` y detalle
  por rol.

#### core/ansible_runner.py — Refactorizado

- Ahora retorna un dict estructurado (`returncode`, `stdout`, `stderr`,
  `success`) en vez de solo `int`.
- Soporta parámetro `tags` para filtrar tasks específicas del playbook.
- Usa `capture_output=True` para recolectar stdout/stderr.

#### playbooks/remediate.yml — Playbook dinámico

- Ahora usa `{{ target_role }}` como variable para incluir el rol
  correspondiente, permitiendo un solo playbook para todos los roles.

#### Roles Ansible (nuevos)

- **kernel_hardening**: configura sysctl para deshabilitar IP forwarding,
  send_redirects y accept_redirects usando `ansible.posix.sysctl`.
- **file_permissions**: corrige permisos de `/etc/passwd` (0644 root:root),
  `/etc/shadow` (0640 root:shadow), `/etc/group` (0644 root:root).
- **service_hardening**: asegura que cron, rsyslog y sshd estén running y
  enabled.

#### config/policy_schema.json

- Añadida definición `$defs.remediation` con campos `role` (string, required)
  y `playbook` (string, optional).
- Cada variante de control (`oneOf`) ahora incluye `remediation` como campo
  opcional.

#### config/cis_v1.json

- 13 de 14 controles ahora tienen `remediation.role` mapeado al rol Ansible
  correspondiente:
  - Controles SSH (5.2.x) → `ssh_hardening`
  - Controles de permisos (1.1.x) → `file_permissions`
  - Controles kernel (3.1.x) → `kernel_hardening`
  - Controles de servicios (2.1.x) → `service_hardening`

#### core/scanner.py — Nuevos flags CLI

- `--remediate`: ejecuta remediación automática post-scan.
- `--remediate-playbook`: ruta al playbook (default: `playbooks/remediate.yml`).
- `--remediate-inventory`: inventario Ansible personalizado.
- `--dry-run`: simula la remediación sin ejecutar Ansible.

#### tests/test_remediation.py (nuevo — 7 tests)

- `TestGroupFailingControls` (4 tests): grouping por rol, sin fails,
  controles sin remediation, sin role.
- `TestRemediate` (3 tests): dry-run retorna skipped, sin controles
  fallando, dry-run muestra roles y control_ids.

#### README.md

- Marcado `[x] Motor de remediación automática` en Fase 3 del roadmap.
- Añadida documentación de remediación automática y dry-run.
- Añadidos flags `--remediate`, `--dry-run` en ejemplos de uso.

## 2026-05-14 — Ejecución periódica

Commit: `50f98cf`

### Resumen

Implementación de ejecución periódica del scanner mediante systemd timer
y modo continuo (`--watch`) para monitoreo constante de configuración.

### Cambios realizados

#### deploy/scanner.service (nuevo)

- Unidad systemd tipo `oneshot` que ejecuta el scanner con persistencia
  (`--db`) y detección de drift (`--drift`).
- Usa `%H` como identificador de nodo automático.
- Logs enviados a journald.

#### deploy/scanner.timer (nuevo)

- Timer systemd que activa `scanner.service` cada hora
  (`OnCalendar=hourly`).
- `Persistent=true`: ejecuta scans atrasados después de boot.
- `RandomizedDelaySec=60`: evita picos de carga.

#### core/scanner.py — Refactorizado para modo continuo

- `parse_args()` extraída como función independiente para testabilidad.
- `run_scan()` extraída como función reutilizable que ejecuta un ciclo
  completo de scan + persistencia + drift + remediación.
- Nuevo flag `--watch`: ejecuta `run_scan()` en bucle infinito.
- Nuevo flag `--interval`: segundos entre scans (default 3600).
- La DB se inicializa una sola vez al entrar en watch mode.

#### controller/api.py — Nuevos endpoints

- `GET /api/v1/scans`: consulta resultados de escaneos, filtrable por
  `run_id` y `node`.
- `GET /api/v1/status`: estado del nodo (hostname, últimos run_ids).

#### README.md

- Marcado `[x] Ejecución periódica (systemd timer + watch mode)` en
  Fase 4 del roadmap.
- Añadida sección de `Ejecución periódica` con documentación de watch
  mode e instalación de systemd timer.
- Añadidos endpoints `/api/v1/scans` y `/api/v1/status` en sección API.

## 2026-05-14 — Métricas de cumplimiento y reportes HTML

Commit: `da32e1a`

### Resumen

Implementación de métricas de cumplimiento CIS (score, categorías, tendencia)
y generación de dashboard HTML autónomo, completando la Fase 5 del roadmap.

### Cambios realizados

#### core/metrics.py — Motor de métricas (nuevo)

- `compute_metrics()`: calcula score CIS (pass / evaluable), total/pass/fail/error,
  y breakdown por categoría con labels descriptivos.
- `compute_trend()`: compara score contra el run anterior en DB (mismo nodo),
  retorna cambio y dirección (up/down/stable).
- Los errores se excluyen del score (solo evaluables = pass + fail).

#### core/reporting.py — Dashboard HTML (nuevo)

- `generate_html_report()`: produce HTML autónomo (~5.7 KB) con:
  - Score gauge tipo dona (conic-gradient CSS, sin librerías).
  - Cards de resumen (passed, failed, errors, total).
  - Tabla de controles con badges de estado.
  - Breakdown por categoría con barra de progreso.
  - Sección de eventos de drift con severidad.
  - Sección de tendencia vs run anterior.
- Soporta dos modos: retorna string si `output_path=None`, escribe archivo
  si se da ruta.

#### controller/api.py — Endpoints de métricas y reporte

- `GET /api/v1/metrics?run_id=...`: devuelve JSON con score, categorías y
  tendencia. Si no se da `run_id`, usa el último.
- `GET /api/v1/report?run_id=...`: devuelve dashboard HTML completo con
  métricas, tendencia y eventos de drift.
- Eliminado `os.uname()` en `/api/v1/status` (no disponible en Windows).

#### core/scanner.py — Flag `--report`

- Nuevo flag `--report <path>`: genera reporte HTML post-scan.
- Calcula métricas y tendencia automáticamente si hay DB disponible.

#### tests/test_metrics.py (nuevo — 8 tests)

- `TestCategoryFor` (3 tests): mapeo type, fallback control_type, unknown.
- `TestComputeMetrics` (6 tests): all pass, mixed, all error, categories,
  labels, empty.

#### tests/test_reporting.py (nuevo — 5 tests)

- `TestGenerateHtmlReport`: HTML string output, file output, drift events,
  empty results, trend data.

#### README.md

- Marcados `[x] Métricas de cumplimiento (CIS score)` y
  `[x] Dashboard o reporte avanzado (HTML)` en Fase 5.
- Añadido ejemplo de `--report` en sección de uso.
- Añadidos endpoints `/api/v1/metrics` y `/api/v1/report` en API.
- Añadidos `core/metrics.py` y `core/reporting.py` en estructura del proyecto.
