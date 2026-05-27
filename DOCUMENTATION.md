# Documentación detallada del proyecto SCM Security

## 1. Introducción

SCM Security es una plataforma modular para auditoría, detección de drift y remediación de configuraciones de seguridad en servidores GNU/Linux. El enfoque principal es aplicar controles alineados con benchmarks CIS (Center for Internet Security) mediante políticas en JSON, con resultados persistidos en SQLite y una API REST para consulta.

El proyecto está pensado para ser usado tanto desde línea de comandos como como servicio de monitoreo continuo.

## 2. Objetivos del proyecto

- Auditar configuraciones de seguridad del sistema mediante políticas declarativas.
- Detectar desviaciones en el tiempo entre scans consecutivos (drift detection).
- Persistir resultados y eventos en base de datos para trazabilidad.
- Generar reportes de cumplimiento y tendencias.
- Ejecutar remediaciones idempotentes usando Ansible.
- Exponer resultados a través de una API REST.

## 3. Estructura del proyecto

La estructura principal es:

- `core/`
  - `scanner.py`: CLI principal para ejecutar scans.
  - `engine.py`: Motor que carga políticas y crea checks.
  - `checks.py`: Implementación de controles.
  - `drift.py`: Detección y persistencia de eventos de drift.
  - `metrics.py`: Cálculo de métricas y tendencias.
  - `reporting.py`: Generación de reportes HTML.
  - `remediation.py`: Lógica de remediación basada en Ansible.
  - `ansible_runner.py`: Wrapper de ejecución de `ansible-playbook`.
  - `log.py`: Configuración de logging JSON.
- `controller/`
  - `api.py`: API REST con FastAPI.
  - `db.py`: Modelos y acceso a base de datos SQLite.
- `config/`
  - `cis_v1.json`: Política CIS de ejemplo.
  - `policy_schema.json`: Esquema JSON para validar políticas.
- `playbooks/`
  - `remediate.yml`: Playbook principal de remediación.
  - `roles/ssh_hardening/`: Role de Ansible para remediación de SSH.
- `deploy/`
  - `controller.service`: unidad systemd para ejecutar la API.
- `README.md`: documentación general de uso.

## 4. Flujo de ejecución

### 4.1 Scanner

1. El usuario invoca `python -m core.scanner --policy config/cis_v1.json`.
2. `core.scanner` parsea los argumentos y crea un `ScannerEngine`.
3. `ScannerEngine` carga y valida la política usando `ConfigLoader`.
4. Por cada control en la política, `ScannerEngine` mapea el tipo de control a un check en `core/checks.py`.
5. Cada check evalúa el estado actual y devuelve un resultado.
6. El scanner imprime JSON con los resultados.

### 4.2 Persistencia y drift

- Si se usa `--db`, los resultados se almacenan en SQLite mediante `controller.db`.
- Si se usa `--drift`, `core.drift.detect_drift()` compara los dos últimos scans y genera eventos cuando cambia el estado de un control.
- Los eventos se guardan en la tabla `drift_events` y los resultados en `scan_results`.

### 4.3 Remediación

- Con `--remediate`, `core.remediation.remediate()` agrupa controles fallidos por role.
- Ejecuta `playbooks/remediate.yml` con `ansible-playbook` y variable `target_role`.
- El playbook incluye un role que debe aplicar los cambios necesarios.

### 4.4 API REST

- El servicio FastAPI en `controller/api.py` expone endpoints para consultar scans, métricas y drift.
- La unidad systemd `deploy/controller.service` permite ejecutar el servicio como un daemon en Linux.

## 5. Modelo de políticas

Las políticas se definen en JSON y contienen objetos de control.

Ejemplo de `config/cis_v1.json`:

```json
{
  "policy_name": "Hardening_Base_Linux",
  "version": "1.0",
  "controls": [
    {
      "id": "5.2.10",
      "type": "file_parameter",
      "description": "Deshabilitar acceso root por SSH",
      "file_path": "/etc/ssh/sshd_config",
      "parameter": "PermitRootLogin",
      "expected_value": "no",
      "remediation": { "role": "ssh_hardening" }
    }
  ]
}
```

Cada control puede incluir:

- `id`: identificador único del control.
- `type`: tipo de verificación (`file_parameter`, `file_content`, `service_status`, `file_permission`, `kernel_parameter`).
- `description`: descripción legible.
- Propiedades específicas según el tipo de control.
- `remediation`: objeto con el role de Ansible que puede corregir la falla.

### 5.1 Validación de políticas

`core.engine.ConfigLoader` valida el JSON contra `config/policy_schema.json` usando `jsonschema`.

## 6. Detalle de los checks

### 6.1 `FileParameterCheck`

- Lee archivos de configuración de línea única como `/etc/ssh/sshd_config`.
- Busca parámetros clave/valor.
- Verifica que el valor actual coincida con el esperado.

### 6.2 `FileContentCheck`

- Evalúa la presencia o ausencia de una expresión regular en un archivo.
- Útil para verificar contenido específico de configuración.

### 6.3 `ServiceStatusCheck`

- Consulta `systemctl is-active` y `systemctl is-enabled`.
- Verifica que el servicio tenga el estado y habilitación esperados.

### 6.4 `FilePermissionCheck`

- Comprueba modo, dueño y grupo de archivos sensibles.
- Utiliza `stat`, `pwd` y `grp`.

### 6.5 `KernelParameterCheck`

- Lee parámetros de sysctl con `sysctl -n`.
- Verifica que el valor actual coincida con el esperado.

## 7. Detección de drift

### 7.1 Comparación entre scans

`core.drift.compare_runs()` compara estados anteriores y actuales:

- Si un control pasa de `pass` a `fail`, se considera `high`.
- Si pasa de `fail` a `pass`, se considera `info`.
- Otros cambios reciben `medium`.

### 7.2 Persistencia de eventos

- `controller/db.py` define las tablas `scan_results` y `drift_events`.
- `drift.detect_drift()` guarda cada evento con `node`, `control_id`, `severity`, `diff` y `run_id`.

## 8. Métricas y reportes

### 8.1 Métricas

`core.metrics.compute_metrics()` calcula:

- score general de cumplimiento (porcentaje de controles `pass`).
- total de controles.
- cantidad de `passed`, `failed` y `errored`.
- desglose por categoría.

`core.metrics.compute_trend()` compara el scan actual con el anterior y reporta variación de score.

### 8.2 Reportes HTML

`core.reporting.generate_html_report()` construye un informe moderno con:

- puntuación general.
- desglose por categoría.
- tablas de controles.
- eventos de drift.

El reporte puede escribirse a archivo o devolverse como HTML en memoria.

## 9. Remediación con Ansible

### 9.1 Lógica de remediación

`core.remediation.remediate()`:

- Busca controles fallidos con `status == 'fail'`.
- Agrupa por `remediation.role`.
- Llama a `core.ansible_runner.run_playbook()`.

### 9.2 Playbook principal

`playbooks/remediate.yml` ejecuta un role en función de la variable `target_role`.

```yaml
- name: Remediation playbook for CIS controls
  hosts: all
  become: true
  gather_facts: true
  vars:
    ansible_become: true
    target_role: ssh_hardening
  tasks:
    - name: Apply remediation role
      ansible.builtin.include_role:
        name: "{{ target_role }}"
      tags: ['remediate']
```

### 9.3 Runner de Ansible

`core.ansible_runner.run_playbook()` construye el comando:

- `ansible-playbook playbook_path`
- `-i inventory` si se provee inventario.
- `--tags` para ejecutar solo tareas marcadas.
- `--extra-vars` con JSON.

Devuelve `stdout`, `stderr`, `returncode` y `success`.

## 10. API REST

`controller/api.py` expone endpoints:

- `GET /api/v1/drift`: lista eventos de drift.
- `GET /api/v1/scans`: consulta resultados de scans.
- `GET /api/v1/metrics`: métricas y tendencia para un run.
- `GET /api/v1/report`: devuelve un reporte HTML.
- `GET /api/v1/status`: estado y últimos runs.

La API usa `FastAPI` y `SQLAlchemy` para acceder a la base de datos.

## 11. Base de datos

### 11.1 Tablas

`controller/db.py` define:

- `scan_results`
  - `id`, `run_id`, `node`, `control_id`, `control_type`, `description`, `status`, `detail_json`, `policy_version`, `created_at`
- `drift_events`
  - `id`, `node`, `control_id`, `severity`, `diff`, `run_id`, `created_at`

### 11.2 Conexión

- Se usa SQLite por defecto: `sqlite:///db/drift.db`.
- `init_db()` crea la carpeta `db/` si no existe.

## 12. Registro de eventos

`core/log.py` define un logger JSON que imprime a `stdout`.
Esto facilita integrar logs con sistemas centralizados y análisis estructurado.

## 13. Deployment

### 13.1 Servicio systemd

`deploy/controller.service` ejecuta la API con `uvicorn`:

```ini
[Unit]
Description=SCM Controller Service
After=network.target

[Service]
User=scm
Group=scm
WorkingDirectory=/opt/scm_security
ExecStart=/usr/bin/env uvicorn controller.api:app --host 0.0.0.0 --port 8000 --workers 1
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

### 13.2 Requisitos

- Python 3.10+
- Ansible instalado en el host.
- `uvicorn` y dependencias de FastAPI.
- Permisos para acceso a archivos de sistema y `systemctl`.

## 14. Instalación y requisitos

### 14.1 Dependencias de sistema

- Python 3.10 o superior
- Ansible 2.15+ (para remediación)
- Bash (para scripts)
- systemd (para servicios en Linux)

### 14.2 Dependencias Python

`requirements.txt` incluye:

- **ansible-core** ≥2.15: orquestación y ejecución de playbooks
- **ansible-runner** ≥2.0: wrapper para ejecutar playbooks desde Python
- **PyYAML** ≥6.0: parsing de archivos YAML
- **jsonschema** ≥4.0: validación de esquemas JSON para políticas
- **fastapi** ≥0.95: framework REST
- **uvicorn** ≥0.22: servidor ASGI para FastAPI
- **sqlalchemy** ≥1.4: ORM para acceso a base de datos
- **pydantic** ≥1.10: validación de esquemas
- **pytest** ≥7.0: framework de tests
- **pytest-mock** ≥3.10: mocking para tests

### 14.3 Instalación

```bash
# Clonar repositorio
git clone <repo-url>
cd scm_security

# Crear entorno virtual (opcional pero recomendado)
python3 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

## 15. Scripts y utilidades

### 15.1 `scripts/scan.sh`

Wrapper shell que facilita ejecutar el scanner desde scripts o cron jobs:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="${SCRIPT_DIR}/.."

PYTHONPATH="${ROOT_DIR}" python3 -m core.scanner "$@"
```

Uso:

```bash
./scripts/scan.sh --policy config/cis_v1.json --db --drift
```

Permite pasar todos los argumentos del scanner como argumentos al script.

## 16. Framework de tests

### 16.1 Estructura

`tests/` contiene suites de pruebas para cada componente:

- `test_checks.py`: Tests de cada tipo de check (FileParameterCheck, FileContentCheck, ServiceStatusCheck, FilePermissionCheck, KernelParameterCheck)
- `test_engine.py`: Tests del motor de auditoría y factory de checks
- `test_drift.py`: Tests de comparación de runs y detección de drift
- `test_metrics.py`: Tests de cálculo de métricas y tendencias
- `test_reporting.py`: Tests de generación de reportes HTML
- `conftest.py`: Fixtures compartidas (políticas, esquemas, contenido de archivos de configuración)

### 16.2 Ejecución de tests

```bash
# Ejecutar todos los tests
pytest

# Ejecutar con cobertura
pytest --cov=core --cov=controller

# Ejecutar tests específicos
pytest tests/test_checks.py::TestFileParameterCheck::test_run_compliant

# Modo verbose
pytest -v
```

### 16.3 Fixtures principales

`conftest.py` proporciona fixtures reutilizables:

- `sample_policy`: política JSON de prueba con un control
- `sshd_config_content`: contenido típico de `/etc/ssh/sshd_config`
- `sample_schema`: esquema JSON para validación

## 17. Servicios systemd y scheduling

### 17.1 `deploy/controller.service`

Unidad para ejecutar la API REST como servicio:

```ini
[Unit]
Description=SCM Controller Service
After=network.target

[Service]
User=scm
Group=scm
WorkingDirectory=/opt/scm_security
ExecStart=/usr/bin/env uvicorn controller.api:app --host 0.0.0.0 --port 8000 --workers 1
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Instalación:

```bash
sudo cp deploy/controller.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable controller.service
sudo systemctl start controller.service
```

### 17.2 `deploy/scanner.service`

Unidad para ejecutar el scanner de forma aislada (Type=oneshot):

```ini
[Unit]
Description=SCM Security Scanner Service
After=network.target

[Service]
Type=oneshot
User=scm
Group=scm
WorkingDirectory=/opt/scm_security
ExecStart=/usr/bin/env python -m core.scanner \
    --policy /opt/scm_security/config/cis_v1.json \
    --db --node %H --drift
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

### 17.3 `deploy/scanner.timer`

Timer para ejecutar el scanner periódicamente (cada hora):

```ini
[Unit]
Description=SCM Security Scanner — periodic execution (every hour)

[Timer]
OnCalendar=hourly
Persistent=true
RandomizedDelaySec=60

[Install]
WantedBy=timers.target
```

Instalación:

```bash
sudo cp deploy/scanner.service deploy/scanner.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable scanner.timer
sudo systemctl start scanner.timer
```

Verificar ejecuciones:

```bash
sudo systemctl list-timers scanner.timer
sudo journalctl -u scanner.service -n 50
```

## 18. API REST — Endpoints detallados

### 18.1 Endpoints disponibles

#### GET `/api/v1/scans`

Lista resultados de escaneos.

Query parameters:
- `run_id` (opcional): filtrar por ID de run
- `node` (opcional): filtrar por nombre de nodo
- `limit` (opcional, default=100): máximo de resultados

Response:
```json
{
  "scans": [
    {
      "id": 1,
      "run_id": "abc123def456",
      "node": "server01",
      "control_id": "5.2.10",
      "control_type": "file_parameter",
      "description": "Deshabilitar acceso root por SSH",
      "status": "pass",
      "detail_json": "{...}",
      "policy_version": "1.0",
      "created_at": "2026-05-14T10:30:00Z"
    }
  ]
}
```

#### GET `/api/v1/drift`

Lista eventos de drift detectados.

Query parameters:
- `node` (opcional): filtrar por nodo
- `severity` (opcional): filtrar por severidad (high/medium/info)
- `limit` (opcional, default=100): máximo de eventos

Response:
```json
{
  "drift_events": [
    {
      "id": 1,
      "node": "server01",
      "control_id": "5.2.10",
      "severity": "high",
      "diff": "PermitRootLogin: yes → no",
      "run_id": "abc123def456",
      "created_at": "2026-05-14T10:30:00Z"
    }
  ]
}
```

#### GET `/api/v1/metrics`

Retorna métricas de cumplimiento para un run.

Query parameters:
- `run_id`: ID del run a analizar
- `node` (opcional): filtrar por nodo

Response:
```json
{
  "run_id": "abc123def456",
  "node": "server01",
  "score": 85.5,
  "total_controls": 20,
  "passed": 17,
  "failed": 2,
  "errored": 1,
  "by_category": {
    "ssh_hardening": {"score": 90, "passed": 9, "failed": 1},
    "file_permissions": {"score": 80, "passed": 8, "failed": 2}
  },
  "trend": {
    "previous_score": 80,
    "delta": 5.5,
    "direction": "up"
  }
}
```

#### GET `/api/v1/report`

Retorna un reporte HTML completo.

Query parameters:
- `run_id`: ID del run a reportar

Response:
```html
<!DOCTYPE html>
<html>
  <head>...</head>
  <body>
    <!-- Dashboard con métricas, tablas de controles, gráficos de drift -->
  </body>
</html>
```

#### GET `/api/v1/status`

Retorna estado general del sistema y últimos runs.

Response:
```json
{
  "status": "healthy",
  "last_scan": "2026-05-14T10:30:00Z",
  "last_runs": [
    {"run_id": "abc123def456", "node": "server01", "timestamp": "2026-05-14T10:30:00Z", "score": 85.5},
    {"run_id": "def456ghi789", "node": "server02", "timestamp": "2026-05-14T10:35:00Z", "score": 92.0}
  ],
  "nodes": ["server01", "server02"]
}
```

### 18.2 Códigos HTTP

- `200 OK`: Solicitud exitosa
- `400 Bad Request`: Parámetros inválidos
- `404 Not Found`: Recurso no encontrado
- `500 Internal Server Error`: Error en el servidor

## 19. Logging y auditoría

### 19.1 Sistema de logging

`core/log.py` configura logging en formato JSON que facilita integración con sistemas centralizados (ELK Stack, Splunk, etc.):

```python
import logging
from core.log import setup_logging

logger = setup_logging('scm_security')
logger.info("Iniciando escan", extra={"policy": "cis_v1.json", "node": "server01"})
logger.error("Fallo en check", extra={"control_id": "5.2.10", "reason": "File not found"})
```

Cada log contiene:

- `timestamp`: marca de tiempo ISO 8601
- `level`: DEBUG, INFO, WARNING, ERROR, CRITICAL
- `message`: mensaje del evento
- `context`: dict con información adicional (control_id, node, etc.)

### 19.2 Logging de escaneos

El scanner produce salida JSON con:

- `run_id`: UUID único del escaneo
- `timestamp`: cuándo se ejecutó
- `node`: nodo donde se ejecutó
- `controls`: array de resultados por control
- `summary`: métricas agregadas

Ejemplo:

```json
{
  "run_id": "abc123def456",
  "timestamp": "2026-05-14T10:30:00Z",
  "node": "server01",
  "policy_version": "1.0",
  "summary": {
    "total": 20,
    "passed": 17,
    "failed": 2,
    "errored": 1
  },
  "controls": [
    {
      "id": "5.2.10",
      "type": "file_parameter",
      "description": "Deshabilitar acceso root por SSH",
      "status": "pass",
      "actual": "no",
      "expected": "no"
    }
  ]
}
```

## 20. Historial de cambios (CHANGES.md)

### 20.1 Rama dev (commit 448cee0^..HEAD)

**Reestructuración mayor** del proyecto con:

- **5 tipos de check**: FileParameterCheck, FileContentCheck, ServiceStatusCheck, FilePermissionCheck, KernelParameterCheck
- **Factory pattern** en engine.py con CHECK_REGISTRY
- **Drift detection**: compare_runs(), detect_drift() con severidades (high/info/medium)
- **Persistencia**: SQLite con tablas scan_results y drift_events
- **Scanner mejorado**: flags --db, --node, --drift, --verbose
- **Framework de tests**: pytest con fixtures compartidas

## 21. Uso de CLI avanzado

### 21.1 Opciones del scanner

```bash
python -m core.scanner [OPTIONS]

Options:
  --policy FILE           Ruta a archivo de política JSON [requerido]
  --db                    Persistir resultados en SQLite
  --node NODE_NAME        Identificador del nodo (default: hostname)
  --drift                 Detectar drift post-scan
  --remediate             Ejecutar remediación de fallos
  --dry-run               Remediación sin aplicar cambios
  --report FILE           Generar reporte HTML en archivo
  --verbose, -v           Modo verbose (debug logging)
  --help, -h              Mostrar ayuda
```

### 21.2 Casos de uso comunes

**Auditoría simple (solo stdout):**
```bash
python -m core.scanner --policy config/cis_v1.json
```

**Auditoría con persistencia:**
```bash
python -m core.scanner --policy config/cis_v1.json --db --node prod-server-01
```

**Detección de drift:**
```bash
python -m core.scanner --policy config/cis_v1.json --db --drift
```

**Remediación en modo seco:**
```bash
python -m core.scanner --policy config/cis_v1.json --remediate --dry-run
```

**Remediación (aplicar cambios):**
```bash
python -m core.scanner --policy config/cis_v1.json --remediate
```

**Auditoría completa con reporte HTML:**
```bash
python -m core.scanner --policy config/cis_v1.json --db --drift --report report.html
```

**Con debug logging:**
```bash
python -m core.scanner --policy config/cis_v1.json --db --verbose
```

## 22. Conclusión y posibles ampliaciones

SCM Security es un proyecto de auditoría y cumplimiento que une:

- políticas declarativas en JSON,
- un motor extensible de checks,
- persistencia de resultados,
- detección de drift,
- generación de reportes,
- remediación automática con Ansible,
- y una API REST para monitoreo.

Para una tesis, pueden explorarse temas como:

- extensión de políticas y tipos de controles,
- integración con sistemas de orquestación,
- análisis de tendencias históricas,
- dashboard visual en tiempo real,
- implementación de pruebas unitarias y de integración.
